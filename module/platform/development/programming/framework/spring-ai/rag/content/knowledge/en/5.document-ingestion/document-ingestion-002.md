# Reading Text and Managing Charsets, Unicode, and Vietnamese Diacritics

In a Retrieval-Augmented Generation (RAG) pipeline, retrieval quality starts at the data reading step. If a file's bytes are decoded with the wrong charset, Vietnamese content can turn into garbled character sequences like `Tiáº¿ng Viá»‡t`. If text loses diacritics, contains replacement characters, or is normalized inconsistently, embeddings and search results are also affected.

The application must determine the source's encoding, decode bytes into Unicode strings properly, handle BOMs, and apply controlled text normalization before creating `Document` objects, chunking, and embedding. These steps must preserve enough information to inspect and cite back to the original content.

This lesson belongs to the **Document Ingestion** chapter of the **SPRING_AI_RAG** module. The module teaches how to build Retrieval-Augmented Generation applications with Spring AI, combining document loading and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. The content emphasizes answer quality evaluation, source citation, data protection, pipeline observability, and cost optimization.

After this lesson, learners can:

- Distinguish between bytes, charsets, Unicode code points, and Java strings.
- Choose the right charset for a text source and decode data safely.
- Recognize BOMs, mojibake errors, and different Unicode encodings of Vietnamese text.
- Normalize Unicode and newlines while preserving source traceability.
- Process text from files, HTTP, CSV, JSON, and binary documents before passing it into Spring AI.
- Build text quality validation before chunking and generating embeddings.

## 1. From Bytes to Text Usable by RAG

Computers store file data as bytes. To turn bytes into characters, a program must know their encoding rules. That rule is called a **charset** or character encoding. The decoded output is typically represented by the application as a Unicode string.

A text reading pipeline can be described as follows:

```text
File or response bytes
    -> Determine charset from format and source metadata
    -> Decode bytes into Unicode text
    -> Handle BOM, newlines, and Unicode normalization
    -> Validate quality and structure
    -> Create Document
    -> Chunking -> Embedding -> Vector store
```

Key concepts to distinguish:

| Concept | Meaning | Example |
|---|---|---|
| Byte | Unit of data stored or transmitted | `E1 BA BF` |
| Charset / encoding | Rule mapping bytes to characters | UTF-8, UTF-16LE, Windows-1258 |
| Unicode | Shared character encoding system across many languages | The character `ế` has code point U+1EBF in precomposed form |
| Code point | Numeric value identifying a Unicode character | `U+1EBF` |
| Java `String` | Sequence of UTF-16 code units in the JVM | `String text = "Tiếng Việt";` |

A charset is the rule for decoding bytes. Unicode defines the characters after decoding. Therefore, `UTF-8` and `Unicode` are not opposing choices: UTF-8 is one way of encoding Unicode characters into bytes.

If UTF-8 bytes are decoded as Windows-1252 or ISO-8859-1, the program can produce mojibake. If bytes are invalid for the chosen charset, some APIs may replace the malformed bytes with `�` (U+FFFD). Once characters have been replaced, the original information may no longer be recoverable from the resulting string.

## 2. UTF-8 and Vietnamese

UTF-8 is the appropriate default choice for most new text data, including Vietnamese. UTF-8 encodes code points using one to four bytes. Vietnamese characters with diacritics can occupy multiple bytes; that is normal and does not mean the content is corrupted.

For example, the string `Tiếng Việt` is represented by Unicode characters. When written as UTF-8, each character is encoded into bytes according to UTF-8 rules. If the same string is written as UTF-8 but read back using a different charset, the bytes remain the same while the displayed characters will be wrong.

Some legacy sources may use other encodings:

| Encoding | Likely Scenario | Notes |
|---|---|---|
| UTF-8 | Modern text files and APIs | Should be the default for new data when both writer and reader are controlled |
| UTF-8 with BOM | Some files created by office tools or editors | Strip the leading BOM if the parser does not remove it automatically |
| UTF-16LE / UTF-16BE | Some text files exported from legacy apps or systems | Determine endianness from BOM or source specification |
| Windows-1258 | Some Vietnamese data on older Windows systems | Use only when the source confirms the encoding and the runtime supports that charset |
| TCVN3 / VNI | Legacy Vietnamese documents | Requires an appropriate transcoder; cannot default to decoding as UTF-8 |

Do not try multiple charsets sequentially and pick whichever result "looks right" in production pipelines. Prioritize trustworthy metadata from the source, file format, or data exchange contract. Heuristics should only be a fallback with logging and validation, because a string can look valid even after being decoded incorrectly.

## 3. Decoding Text Files in Java

### 3.1. Declare the Charset Explicitly

For files specified as UTF-8, always pass the charset explicitly when reading. Do not rely on the operating system or JVM default charset.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String text = Files.readString(path, StandardCharsets.UTF_8);
```

With line-by-line reading APIs:

```java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    StringBuilder content = new StringBuilder();
    String line;

    while ((line = reader.readLine()) != null) {
        content.append(line).append('\n');
    }

    String text = content.toString();
}
```

`readLine()` strips line terminators, so the example explicitly appends `\n`. If character, line, or byte offsets serve as the basis for source citations, define and store the newline convention before modifying the content.

### 3.2. Strict Decoding When Detecting Malformed Bytes

Some decoding constructors silently replace malformed bytes with replacement characters. In an ingestion pipeline, that can hide source errors. When you need to detect invalid data, create a `CharsetDecoder` with `REPORT` mode:

```java
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUtf8Strict(Path path) throws IOException {
    var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

    try (Reader reader = new InputStreamReader(
            Files.newInputStream(path), decoder)) {
        StringBuilder result = new StringBuilder();
        char[] buffer = new char[4096];
        int count;

        while ((count = reader.read(buffer)) != -1) {
            result.append(buffer, 0, count);
        }

        return result.toString();
    }
}
```

With `REPORT` mode, invalid bytes cause the decoder to throw an error instead of silently substituting `�`. The application can mark the document as failed, retain the source for investigation, and request charset confirmation. Do not automatically discard malformed bytes or switch to another charset without recording that decision.

`Files.readString(path, StandardCharsets.UTF_8)` is also a concise option for files that fit in memory; choose streaming reads for large files. Specifying the charset explicitly remains necessary in both cases.

### 3.3. Legacy Charsets Must Be Confirmed

If the source system confirms that a file uses Windows-1258, you can retrieve the charset by name if supported by the running JDK:

```java
import java.nio.charset.Charset;

Charset legacyCharset = Charset.forName("windows-1258");
String text = Files.readString(path, legacyCharset);
```

Charset names and runtime support must be verified in the target environment. For TCVN3 or VNI, a dedicated library or transcoding step may be required. Do not fix encoding by replacing characters in a string after an incorrect decode; go back to the raw bytes and decode with the right codepage.

## 4. BOM and Leading File Characters

A BOM (Byte Order Mark) is a marker at the beginning of a byte stream that can indicate encoding or byte order. UTF-8 does not need a BOM to indicate byte order, yet some tools still prepend three bytes `EF BB BF` at the start of a file. When decoded as UTF-8, the BOM can appear in a Java `String` as U+FEFF.

If a parser does not handle it automatically, this character can corrupt the first CSV column header, Markdown heading, JSON key, or the first chunk's content. You can strip a single leading UTF-8 BOM after decoding properly:

```java
static String removeLeadingBom(String text) {
    if (!text.isEmpty() && text.charAt(0) == '\uFEFF') {
        return text.substring(1);
    }
    return text;
}
```

Only handle U+FEFF at the start of the stream according to format rules. Do not blindly delete all U+FEFF characters in the middle of text, as this character can carry meaning in certain content.

For UTF-16, a BOM can help identify little-endian or big-endian byte order. If there is no BOM, rely on the source specification or metadata; do not guess byte order arbitrarily.

## 5. Unicode and Representations of Vietnamese Diacritics

Unicode allows a visual character to be represented by multiple canonically equivalent code point sequences. For example, the letter `ế` can be represented as a single precomposed code point U+1EBF, or as the letter `e` combined with combining marks.

Two strings can look identical visually while having different sequences of code points. This affects string comparisons, exact matching, hash calculation, and certain text processing operations.

Common normalization forms:

| Form | How It Works | Use Case |
|---|---|---|
| NFC | Composes sequences that can form precomposed characters canonically | Common choice for storing and indexing uniform text |
| NFD | Decomposes characters into component sequences canonically | Certain analysis or diacritic-processing workflows requiring decomposed form |
| NFKC | Compatibility normalization; may merge characters equivalent under compatibility rules | Use only when business requirements clearly specify it, as it can lose formatting distinctions |
| NFKD | Compatibility decomposition | Used in specialized search or transformation workflows, requiring control |

For Vietnamese content in RAG, NFC is usually the right choice to unify text before chunking and embedding:

```java
import java.text.Normalizer;

String normalized = Normalizer.normalize(text, Normalizer.Form.NFC);
```

Do not arbitrarily strip Vietnamese diacritics in the main content. `ma`, `má`, `mà`, and `mã` can carry completely different meanings. Stripping diacritics degrades search quality and alters quoted content. If a product requires accent-insensitive search, create a secondary field dedicated to that purpose, preserve the canonical content as evidence, and evaluate retrieval quality separately.

NFKC should also not be used as a default "cleanup" step for every document. It can transform compatibility-equivalent characters and alter content the source intended to preserve. Choose a normalization form based on explicit requirements and apply it consistently to both indexed data and queries.

## 6. Normalizing Newlines, Whitespace, and Control Characters

Text can originate from Windows (`CRLF`), Unix (`LF`), or legacy systems (`CR`). Unifying newlines helps chunkers behave more reliably, though it can affect line numbers used in citations.

Example newline normalization:

```java
static String normalizeNewlines(String text) {
    return text.replace("\r\n", "\n")
               .replace('\r', '\n');
}
```

Do not strip all whitespace or collapse every line into a single paragraph. Line breaks can represent headings, lists, tables, code blocks, or paragraph boundaries. Understand the source structure before normalizing.

Certain control characters or zero-width characters can appear in copy/pasted data, OCR output, or HTML. Measure and handle them against an allowlist for the source format. Do not bulk-delete Unicode characters just because they are non-printing; you risk stripping combining marks, language characters, or valid text structure.

## 7. Reading Text from HTTP and APIs

When fetching content over HTTP, inspect the `Content-Type` header, for example:

```http
Content-Type: text/plain; charset=UTF-8
```

The charset in the header signals how to decode the response body. Applications should follow the API contract and media type rules while validating data for anomalies. Do not ignore the header and decode every response with the machine's default charset.

Example of reading a UTF-8 text response using the Java HTTP Client:

```java
HttpResponse<byte[]> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofByteArray()
);

if (response.statusCode() / 100 != 2) {
    throw new IOException("Unable to download document: HTTP " + response.statusCode());
}

String contentType = response.headers()
    .firstValue("Content-Type")
    .orElse("");

// This example applies when the source contract confirms the response is UTF-8.
String text = new String(response.body(), StandardCharsets.UTF_8);
```

The snippet above assumes the source has agreed on UTF-8; it is not a full parser for every `Content-Type`. In production applications, parse the media type and charset, limit response size, and check status, timeouts, redirects, and allowed content types. If the charset is unknown or unsupported, log an error instead of guessing.

For HTML, the charset can be specified by the HTTP header or declared inside the document. A proper HTML parser should handle HTML encoding rules and DOM structure. Avoid splitting text manually with regex while ignoring encoding and markup.

## 8. CSV, JSON, and Binary Documents

Not every source should be treated as a plain text file.

| Format | Approach |
|---|---|
| TXT, Markdown | Read with the specified charset; handle BOM and newlines; preserve heading and code block structure |
| CSV | Use a CSV parser; verify charset, delimiter, quoting, and BOM; inspect Vietnamese headers |
| JSON | Use a JSON parser; follow encoding per spec and API contract; do not split strings manually |
| HTML | Use an HTML parser; check HTTP charset and in-document declarations; strip markup by rules |
| PDF | Use a PDF text extractor; PDF is a binary format and may contain font mappings or scanned content |
| DOCX / XLSX / PPTX | Use appropriate parsers such as Apache POI or suitable integrations; do not decode Office file bytes as UTF-8 |
| Scanned images | Use OCR with Vietnamese language support when needed; inspect diacritic recognition and layout errors |

With CSV, a UTF-8 BOM can turn the first column name into `\uFEFFemployeeId` if the parser does not handle it. With JSON, let the parser handle structure and escape sequences. With PDF or Office documents, text extraction must understand the binary format; only apply text normalization rules after extraction.

Vietnamese OCR requires dedicated verification. A character like `ộ` can be misrecognized as `o`, `ô`, or another glyph; without checking, those errors get embedded and stored in the vector store as if they were valid content. Use confidence scores, sample checks, or review workflows for critical documents.

## 9. Putting Processed Text into a Spring AI `Document`

After decoding and normalization, the application can construct a `Document` containing the text and source metadata. Reading and normalization should precede chunking, embedding, and vector storage.

Simple example:

```java
String rawText = Files.readString(path, StandardCharsets.UTF_8);
String withoutBom = removeLeadingBom(rawText);
String normalized = Normalizer.normalize(
    normalizeNewlines(withoutBom),
    Normalizer.Form.NFC
);

Document sourceText = Document.builder()
    .id("policy-042:v2:source-text")
    .text(normalized)
    .metadata(Map.of(
        "sourceDocumentId", "policy-042",
        "sourceVersion", "v2",
        "sourceCharset", "UTF-8",
        "unicodeNormalization", "NFC"
    ))
    .build();
```

This illustrates the data model. For large or structured documents, the parser should produce multiple `Document` objects or an intermediate structure retaining pages, headings, and positions before chunking. Having a single `Document` containing the entire source text in the example does not mean all content should go straight into the vector store as a single chunk.

Metadata such as `sourceCharset` and `unicodeNormalization` aid data investigation. Also store source ID, version, content type, location, and permission info according to your application design. Do not write credentials, secrets, or sensitive content into metadata or logs merely for debugging.

## 10. Preserving Source Provenance During Normalization

Unicode and newline normalization can change the number of code points or character offsets within a string. For example, one precomposed character in NFC may become multiple code points in NFD. If the system stores `startOffset` and `endOffset`, offsets on the normalized string may no longer match offsets on the initially extracted text.

To preserve verifiability:

- Retain the original file or an immutable reference to the authoritative source.
- Store the raw extracted text before normalization if the workflow requires auditing.
- Record the parser version, charset, and Unicode normalization form applied.
- Prefer locating by page, heading, table ID, or record ID when the source is structured.
- If character offsets are needed, maintain a mapping from normalized segments back to positions in the raw extracted text.
- When generating citations, pull locations from verified metadata; do not infer page or line numbers solely from chunk index.

Normalization must not sever the link between a chunk and its original document. An answer with accurate content that cites the wrong page or wrong version remains hard to verify.

## 11. Detecting Mojibake and Vietnamese Text Errors

Common symptoms:

| Symptom | Likely Cause | Remediation |
|---|---|---|
| `Tiáº¿ng Viá»‡t` instead of `Tiếng Việt` | UTF-8 bytes decoded with a single-byte charset such as Windows-1252 or ISO-8859-1 | Return to source bytes and decode as UTF-8 if source confirms UTF-8 |
| Frequent `�` characters | Malformed bytes or decoder substituted error bytes | Use strict decode mode, check charset and source |
| Vietnamese text missing diacritics | OCR, transcoding, or cleanup step stripped accents | Inspect data before each step; re-fetch source if information is lost |
| Strange characters at start of first CSV column | Unhandled BOM | Check for leading U+FEFF and use a BOM-aware parser |
| Two visually identical strings fail equality checks | Different Unicode NFC/NFD forms | Normalize consistently before comparison and indexing |
| Accented text scrambled or wrong letters | Wrong legacy charset such as TCVN3, VNI, Windows-1258, or others | Confirm original encoding and transcode using an appropriate tool |

Do not fix mojibake using string replacements such as replacing `Ã` with `ă` or `áº` with a Vietnamese character. Corrupted sequences can arise from multiple encodings; manual replacements often corrupt valid data and fail to address the root cause.

## 12. Quality Validation Before Indexing

Before chunking, include a validation step to catch bad data early. Useful checks include:

1. **Decoding:** does the source have a defined charset; did the decoder report errors; are there anomalous bytes or replacement characters?
2. **BOM:** is there a leading BOM; did the parser handle it properly?
3. **Unicode:** is text normalized under a consistent rule; are there abnormal combining marks or invalid sequences?
4. **Language and diacritics:** do Vietnamese text samples retain diacritics; is there mojibake or widespread accent loss?
5. **Structure:** are headings, paragraphs, tables, lists, and code blocks still in proper order?
6. **Completeness:** are page counts, line counts, record counts, or extracted sizes reasonable relative to the source?
7. **Empty/duplicate content:** did the parser generate empty content, repeated headers/footers, or identical duplicates?
8. **Traceability:** are document ID, version, charset, and source location available for investigation?

For example, a simple validator can detect replacement characters and empty content:

```java
static void validateExtractedText(String text) {
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Extracted content is empty");
    }

    if (text.indexOf('\uFFFD') >= 0) {
        throw new IllegalArgumentException(
            "Content contains replacement character U+FFFD; check charset"
        );
    }
}
```

This is only a baseline check. Not every document containing U+FFFD was caused by a decode error in the current run; the character may already exist in the source. Conversely, improperly decoded text might still contain no U+FFFD. Therefore, combine automated validation with visual spot checks, per-source statistics, and extraction quality checks.

## 13. Impact on Embeddings, Retrieval, and Cost

Encoding errors or lost diacritics alter the input sent to the embedding model. When a query has Vietnamese diacritics while the indexed document has mojibake or stripped accents, vector distances may not accurately reflect semantic relationships. This bug is often hard to catch at query time because the vector store still returns results—just poorly relevant ones.

Consistent normalization reduces unnecessary variance across sources. However, normalization cannot recover lost or misdecoded content. If the source text is already corrupted, go back to the source and reprocess before generating embeddings.

Text reading quality also affects cost:

- Corrupted characters or repeated headers/footers increase token counts without adding useful evidence.
- Parsers that misread structure can produce too many or oversized chunks.
- Re-ingesting entire documents when only a small section changed increases embedding calls.
- Inconsistent normalization can create near-duplicate content entries in the vector store.

Record source byte count, post-decode character/code point count, chunk count, estimated token count, and parser errors per ingest run. These metrics help spot when a source suddenly yields an unusual volume of text or loses diacritics compared to the previous version. Logs should contain only necessary metadata, avoiding full dumps of sensitive content.

## 14. Example: Processing a Vietnamese Policy File

Suppose the system receives `quy-trinh-hoan-tien.txt` from an internal document repository. The source contract specifies that the file is UTF-8 encoded. The pipeline can do the following:

1. Store the raw bytes and identifier `refund-policy`, version `v4`.
2. Read using a strict UTF-8 decoder to detect malformed bytes.
3. Strip one leading UTF-8 BOM if present.
4. Normalize newlines to LF and Unicode to NFC.
5. Check for empty content, U+FFFD, headings, and Vietnamese diacritics.
6. Preserve charset, normalization, page, or source heading metadata.
7. Create `Document` objects, chunk by policy section, and generate embeddings.
8. Store vectors along with metadata for retrieval and citation.

If the strict decoder throws an error, the pipeline marks the ingest run as failed and retains the source bytes for investigation. The operations team confirms whether the source truly uses UTF-8. If the source is Windows-1258 or TCVN3, the team selects the corresponding decoder or transcoder and re-runs from the raw bytes. Never patch garbled strings directly after an incorrect decode.

When a user asks about refund conditions, the answer should use the validated chunk content and cite the exact `v4` version. If a new version is published, the pipeline re-ingests and switches index status according to the document versioning workflow.

## 15. Text Reading and Normalization Checklist

- [ ] Identified source format and charset from a contract or reliable metadata.
- [ ] Specified the charset explicitly in Java.
- [ ] Enabled malformed-byte detection for sources requiring high reliability.
- [ ] Handled BOM according to format rules without arbitrary character deletion.
- [ ] Standardized newline and Unicode normalization rules.
- [ ] Avoided arbitrarily stripping Vietnamese diacritics or altering original content.
- [ ] Processed PDF, Office, and image files with appropriate parsers/OCR rather than decoding bytes as plain text.
- [ ] Checked for mojibake, replacement characters, empty content, and lost structure.
- [ ] Preserved charset, parser version, source, version, and required location metadata.
- [ ] Able to trace chunks back to the original source and reprocess from raw bytes or source files.

Reading text with the right charset and handling Unicode consistently form the foundation of the ingest stage. For Vietnamese data, preserve diacritics, detect mojibake, handle BOMs, and apply controlled Unicode normalization before chunking and embedding. In Spring AI, only pass validated content into `Document` objects, while preserving source, version, and location metadata so RAG answers can be retrieved and verified.
