from importlib import resources
import json
from typing import Dict, List

import chardet
import docx2txt
from html2text import HTML2Text
import nltk
from nltk.stem import PorterStemmer
from nltk.tokenize import word_tokenize
from PyPDF2 import PdfReader
import requests

def decode_text(text: str) -> str:
    detect = chardet.detect(text)
    encoding = detect["encoding"] if detect["confidence"] > 0.8 else "utf8"
    return text.decode(encoding, errors = "ignore")

stemmer = PorterStemmer()

class TSHD:
    @staticmethod
    def _parse_document(
        text_or_filepath: str, 
        extension: str = "string", 
        use_browser: bool = False
    ) -> List[tuple[int,str]]:
        
        if extension == "url":
            return TSHD._parse_url(
                text_or_filepath, 
                use_browser = use_browser
            )
        
        parser_methods = {
            "string" : TSHD._parse_string,
            "txt" : TSHD._parse_text_file,
            "html" : TSHD._parse_html,
            "docx" : TSHD._parse_docx,
            "pdf" : TSHD._parse_pdf,
        }
        if extension not in parser_methods:
            raise Exception(f"Extension {extension} can not be parsed")
        return parser_methods[extension](text_or_filepath)

    @staticmethod
    def _parse_string(text: str) -> List[tuple[int,str]]:
        
        lines = text.split("\n")
        return [
            (x, lines[x].strip())
            for x in range(len(lines))
        ]

    @staticmethod
    def _parse_url(url: str, use_browser: bool = False) -> List[tuple[int, str]]:
        
        content = ""
        if use_browser:
            pass
        else:
            r = requests.get(url)
            content = r.text
        return TSHD._parse_html()

    @staticmethod
    def _parse_text_file(filepath: str) -> List[tuple[int, str]]:
        
        content = ""
        with open(filepath, 'r') as f:
            content = f.read()
        return TSHD._parse_string(content)

    @staticmethod
    def _parse_html(filepath: str) -> List[tuple[int, str]]:
        
        html_parser = HTML2Text()
        html_parser.ignore_links = True
        html_parser.ignore_anchors = True
        html_parser.ignore_images = True
        html_parser.ignore_emphasis = True
        html_parser.ignore_tables = True

        with open(filepath, "rb") as f:
            content = f.read()
            content = decode_text(content)
        content = parser.handle(content, "utf-8")
        return TSHD._parse_string(content)

    @staticmethod
    def _parse_pdf(filepath: str) -> List[tuple[int, str]]:
        
        reader = PdfReader(filename)
        num_pages = len(reader.pages)
        content = "\n".join([
            reader.pages[x].extract_text()
            for x in range(num_pages)
        ])
        return TSHD._parse_string(content)

    @staticmethod
    def _parse_docx(filepath: str) -> List[tuple[int, str]]:
        
        content = docx2txt.process(filepath)
        return TSHD._parse_string(content)

    @staticmethod
    def _load_cues(cue_filename: str = "resume") -> dict:
        
        with resources.open_text("pytshd.cues", f"{cue_filename}.json") as f:
            return json.load(f)

    @staticmethod
    def _find_headings(
        refined_enumerates: List[tuple[int, str]], 
        cue_words: Dict[str,str], 
        cue_phrases: Dict[str,str]
    ) -> Dict[str, int]:
        
        D = {}

        #Detect bigrams
        for line_idx, line in refined_enumerates:
            words = word_tokenize(line.lower())
            bigrams = list(nltk.bigrams(words))
            for w1, w2 in bigrams:
                stemmed_phrase = f"{stemmer.stem(w1)} {stemmer.stem(w2)}"
                if stemmed_phrase in cue_phrases:
                    unified_heading = cue_phrases[stemmed_phrase]
                    if unified_heading not in D:
                        D[unified_heading] = line_idx

        #Detect unigrams
        for line_idx, line in refined_enumerates:
            words = word_tokenize(line.lower())
            for word in words:
                stemmed_word = stemmer.stem(word)
                if stemmed_word in cue_words:
                    unified_heading = cue_words[stemmed_word]
                    if unified_heading != "others":
                        if unified_heading not in D and line_idx not in D.values():
                            D[unified_heading] = line_idx
                    else:
                        if stemmed_word not in D and line_idx not in D.values():
                            D[stemmed_word] = line_idx
        return D


    @staticmethod
    def _create_segments(
        refined_enumerates: List[tuple[int,str]],
        headings_dictionary: Dict[str,str]
    ) -> Dict[str,str]:
        
        idx2heading = {idx : heading for heading, idx in headings_dictionary.items()}
        segment_text = {heading: [] for heading in headings_dictionary.keys()}
        if -1 not in idx2heading:
            idx2heading[-1] = "NOTINSEGMENT"
            segment_text["NOTINSEGMENT"] = []

        for line_idx, line in refined_enumerates:
            closest_heading = idx2heading[max(k for k in idx2heading.keys() if k <= line_idx)]
            segment_text[closest_heading].append(line)

        return segment_text

    @staticmethod
    def segment(
        text_or_filepath: str,
        cue_filename: str = "resume",
        cue_words: Dict[str,str] = None, 
        cue_phrases: Dict[str,str] = None,
        extension: str = "string",
        use_browser: bool = False
    ) -> Dict[str,str]:
        
        if cue_words != None and cue_phrases != None:
            cue_dict = {
                "cue_words" : cue_words,
                "cue_phrases" : cue_phrases
            }
        else:
            cue_dict = TSHD._load_cues(cue_filename = cue_filename)
        enumerates = TSHD._parse_document(
            text_or_filepath, 
            extension = extension,
            use_browser = use_browser
        )
        headings = TSHD._find_headings(
            enumerates, 
            cue_dict["cue_words"], 
            cue_dict["cue_phrases"]
        )
        segments = TSHD._create_segments(
            enumerates, 
            headings
        )
        resulting_segments = {}
        for segment, sentences in segments.items():
            resulting_segments[segment] = ' '.join([
                sentence 
                for sentence in sentences if sentence != ''
            ])
        return resulting_segments




