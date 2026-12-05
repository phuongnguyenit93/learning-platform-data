# Reading Plain Text and Normalizing Character Encoding

In a data loading pipeline for semantic search, text must be read accurately before chunking and generating embeddings. A file might render properly on an editor's machine yet turn into garbled characters when the application reads it with a different charset. Text can also contain a BOM, line endings using different conventions, or equivalent Unicode forms with different code representations. If unnormalized data is passed into EmbeddingModel, the system may produce inconsistent content that is hard to search and hard to trace back to the source.

For the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, reading plain text is the entry point of the workflow that creates **Document** objects, splits chunks, generates embeddings, and stores them in **VectorStore**. The application must determine the encoding according to the data contract, decode bytes into Unicode strings properly, normalize necessary representational differences, and preserve meaningful content such as Vietnamese diacritics, source code, numeric values, and punctuation.

## 1. Flow from File Bytes to Document

Text files are stored as bytes. The application needs to know the encoding rules to convert bytes into characters. After decoding, it can perform Unicode and line-ending normalization, validate the data, and then package it into a Document.

~~~mermaid
flowchart TD
    A["Plain text file"] --> B["Read bytes"]
    B --> C["Determine charset via contract/BOM"]
    C --> D["Decode bytes to Unicode"]
    D --> E["Handle BOM and Unicode normalization"]
    E --> F["Normalize line endings and inspect content"]
    F --> G["Create Document"]
    G --> H["Split chunks"]
    H --> I["EmbeddingModel"]
    I --> J[("VectorStore")]
~~~

These steps address distinct concerns:

- **Read bytes:** retrieve raw data from the file or storage source.
- **Decode charset:** determine which character each byte sequence maps to.
- **Unicode normalization:** unify equivalent representations into a canonical form.
- **Text normalization:** handle BOM, line endings, and agreed-upon formatting rules.
- **Create Document:** attach the extracted content to source metadata.

Do not collapse all of these into a single character-replacement operation. If decoding is wrong, Unicode normalization cannot accurately recover the original content.

## 2. Charset and Unicode Are Two Different Concepts

### 2.1. Charset Determines How Bytes Are Decoded

A charset (character set/character encoding) defines how text is represented as bytes and how bytes are decoded into characters. UTF-8 is a widespread choice for modern text data because it supports Unicode and has broad compatibility.

Some legacy systems may export files using Windows-1258, Windows-1252, ISO-8859-1, or another encoding. If a file was created in Windows-1258 but the application reads it as UTF-8, some accented Vietnamese characters can become garbled or trigger decoding errors.

The application must obtain the encoding from the source contract, import configuration, or trusted metadata. Do not rely on the default charset of the host machine running the application because defaults can differ across development environments, servers, and containers.

~~~java
// Do not rely on the JVM default charset:
String text = new String(bytes);

// Explicitly specify the encoding agreed upon with the source:
String text = new String(bytes, StandardCharsets.UTF_8);
~~~

The second snippet makes the encoding explicit, though the `String` constructor can replace invalid byte sequences with replacement characters. For pipelines that need to detect mis-encoded data for handling or routing to an error queue, use `CharsetDecoder` in reporting mode rather than silently substituting characters.

### 2.2. Unicode Is a Character Representation System

Unicode assigns code points to characters across many languages. UTF-8, UTF-16, and UTF-32 are schemes for encoding those Unicode code points into bytes. Thus, UTF-8 is not a separate character set apart from Unicode; it is a Unicode encoding form.

An accented Vietnamese character can be represented by a precomposed code point or by a base character combined with combining marks. Two strings may render identically while having different code point sequences.

For example, the letter “ế” can be stored as a single precomposed character or as a sequence of “e”, a combining circumflex, and a combining acute accent. This difference can affect string comparison, duplicate detection, hashing, text analysis, and string-based processing steps.

### 2.3. Charset Normalization Does Not Replace Unicode Normalization

Proper UTF-8 decoding converts bytes into a Unicode string. However, the decoded string may still use multiple equivalent representations. Unicode normalization resolves differences at the character-sequence level.

Therefore, the pipeline should execute in order:

1. Decode bytes using the right charset.
2. Handle BOM if present.
3. Normalize Unicode according to the form chosen by the application.
4. Apply text rules such as line-ending normalization.

If a file was decoded incorrectly—for instance, a Vietnamese string already turned into mojibake characters—NFC normalization only normalizes those corrupted characters; it cannot infer the original text.

## 3. Selecting and Validating Encoding

### 3.1. Prefer Explicit Data Contracts

If the application controls both the producer and consumer, mandate that text files use UTF-8. Document the encoding in integration specs or source metadata so components do not have to guess.

When receiving files from external systems, you can apply this order:

1. Use the charset declared in the source's metadata or contract if that information is trustworthy.
2. Inspect BOM to detect encodings that include an identifying marker.
3. If no information is available, apply a documented default policy such as UTF-8 and decode in strict mode.
4. If decoding fails, flag the file for remediation rather than cycling through encodings and picking whatever looks readable.

Arbitrary byte sequences do not always allow reliable charset detection. Some single-byte encodings can decode nearly any byte sequence, so “no error thrown” does not prove the selected encoding is correct.

### 3.2. What Is BOM?

A Byte Order Mark (BOM) is a marker at the beginning of a byte stream that can help identify the encoding or byte order in certain encodings. UTF-8 can have a three-byte BOM (`EF BB BF`); UTF-8 is also frequently saved without a BOM.

When decoding UTF-8 with a BOM, some APIs may retain the BOM as the `U+FEFF` character at the start of the string. If this leading character is not stripped from the start of the text, it can corrupt titles, search keys, or displayed content.

Do not delete every `U+FEFF` appearing at arbitrary positions. In a file-reading pipeline, strip the BOM only at the beginning of the content according to the chosen convention. Other characters in the body should be kept or handled per content policy.

### 3.3. Handling Legacy Files

If a source must use a legacy encoding, declare the specific charset for that source and record the choice in metadata. Do not blindly convert files to another encoding by directly swapping bytes. The proper process is to decode using the source charset into Unicode, and then, if outputting a file is necessary, encode Unicode into the target charset.

For data of uncertain origin, keep the original file, the chosen encoding, validation results, and processing status for investigation. Do not overwrite the source file merely to fix rendering in the pipeline.

## 4. Unicode and Text Content Normalization

### 4.1. NFC and NFD

Unicode has several normalization forms. Two commonly mentioned forms are:

- **NFC:** canonical composition, preferring precomposed characters when possible.
- **NFD:** canonical decomposition, splitting characters into base characters and combining marks.

NFC is usually the practical choice for storing and processing text in applications because it gives equivalent strings a consistent representation. What matters is applying the exact same rule across documents, queries, comparison keys, and hashing steps.

Java provides **java.text.Normalizer**:

~~~java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
        text,
        Normalizer.Form.NFC
);
~~~

NFC normalization does not remove Vietnamese diacritics and does not turn accented text into unaccented text. Do not strip combining marks as a default step because tone marks and diacritics alter meaning.

### 4.2. NFKC Can Alter Compatibility Characters

NFKC and NFKD additionally apply compatibility normalization. They can transform presentation forms or compatibility characters into different canonical equivalents. This helps in certain search tasks, but can change the representation of symbols, numbers, or domain-specific content.

Do not apply NFKC across all data without evaluation. For technical knowledge bases, original text normalized with NFC is typically a safer starting point. If you want an extra compatibility-normalized search field, preserve the original content and test the impact separately.

### 4.3. Line-Ending Normalization

Text files may use:

- LF (\n), common on Linux and macOS.
- CRLF (\r\n), common on Windows.
- CR (\r) in some legacy files.

To keep content consistent across platforms, CRLF and CR can be converted to LF. This preserves line boundaries while avoiding different representations of identical content solely due to the operating system.

Do not remove all newlines or collapse all whitespace. Blank lines, paragraphs, lists, and text structure can carry important signals for chunking. Whitespace-collapsing rules should be a separate option, evaluated per document type.

### 4.4. Preserving Meaningful Content

For Vietnamese text and technical documentation, preserve:

- Vietnamese tone marks and letter diacritics.
- Meaningful punctuation, brackets, and mathematical symbols.
- Class names, method names, packages, URLs, and error codes.
- Numbers, units of measurement, versions, and business identifiers.
- Blank lines or paragraph boundaries needed for chunking.

Do not lowercase all text, strip diacritics, remove punctuation, or trim every line unless you have a well-defined goal. Those operations can corrupt source code, API names, list structures, or sentence semantics.

## 5. Safely Reading UTF-8 Files in Java

The following example reads a text file under a UTF-8 contract, strips a leading UTF-8 BOM if present, decodes in strict mode, normalizes to NFC, and converts newlines to LF. If the bytes are not valid UTF-8, the method throws an error so the pipeline handles the failed file explicitly.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;

public final class PlainTextReader {

    private static final byte[] UTF8_BOM = {
            (byte) 0xEF, (byte) 0xBB, (byte) 0xBF
    };

    private PlainTextReader() {
    }

    public static String readUtf8(Path path) throws IOException {
        byte[] bytes = Files.readAllBytes(path);
        int offset = hasUtf8Bom(bytes) ? UTF8_BOM.length : 0;

        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        String decoded;
        try {
            decoded = decoder.decode(
                    ByteBuffer.wrap(bytes, offset, bytes.length - offset)
            ).toString();
        } catch (CharacterCodingException exception) {
            throw new IOException(
                    "File is not valid UTF-8: " + path,
                    exception
            );
        }

        return normalize(decoded);
    }

    private static boolean hasUtf8Bom(byte[] bytes) {
        if (bytes.length < UTF8_BOM.length) {
            return false;
        }

        for (int i = 0; i < UTF8_BOM.length; i++) {
            if (bytes[i] != UTF8_BOM[i]) {
                return false;
            }
        }
        return true;
    }

    private static String normalize(String text) {
        String withoutLeadingBom = !text.isEmpty() && text.charAt(0) == 0xFEFF
                ? text.substring(1)
                : text;

        String nfc = Normalizer.normalize(
                withoutLeadingBom,
                Normalizer.Form.NFC
        );

        return nfc.replace("\r\n", "\n").replace('\r', '\n');
    }
}
~~~

Points to note:

1. The encoding is explicitly set to UTF-8, independent of host configuration.
2. The UTF-8 BOM is only stripped at the start of the byte stream.
3. The decoder uses **REPORT**, so invalid bytes trigger an error instead of silently producing replacement characters.
4. The string is normalized to NFC after decoding.
5. Newlines are unified to LF while line boundaries are preserved.

The example uses **Files.readAllBytes**, which suits moderately sized files under controlled size limits. For large files, use buffered streams or readers with a similar decoder so you do not have to hold all bytes and strings in memory simultaneously.

## 6. Packaging Extracted Text into a Document

After reading and normalizing, the application can create a **Document** to pass downstream to chunking or a vector store. Metadata should record the source and traceable properties such as encoding and normalization rules.

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class TextIngestionService {

    private final VectorStore vectorStore;

    public TextIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void ingest(Path path) throws IOException {
        String content = PlainTextReader.readUtf8(path);
        if (content.isBlank()) {
            throw new IllegalArgumentException(
                    "Text file contains no meaningful content: " + path
            );
        }

        Document document = new Document(
                content,
                Map.of(
                        "source", path.getFileName().toString(),
                        "charset", "UTF-8",
                        "unicodeNormalization", "NFC",
                        "lineEnding", "LF"
                )
        );

        vectorStore.add(List.of(document));
    }
}
~~~

This example illustrates wrapping a text file into a single Document. For long documents, split content into chunks before calling the vector store so each vector represents a focused contextual segment. Each chunk's metadata should maintain links to the source document, position, or chunk key.

The filename is used here solely as illustrative metadata. In production systems, use a stable source ID to identify documents; filenames can change and are not unique keys.

If the application needs to invoke **EmbeddingModel** directly to inspect results, it can generate embeddings from the normalized content before saving. With a **VectorStore** adapter configured with a model, the `add` operation typically coordinates embedding generation and vector storage. Verify the exact behavior of the adapter you are using.

## 7. Handling Encoding Errors and Anomalous Data

Not every file with a `.txt` extension is valid UTF-8 text. The pipeline should distinguish file read errors, decoding errors, empty content, and malformed content.

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Vietnamese characters turn into strange sequences | Wrong charset selected during decoding | Verify source encoding and re-read from original bytes |
| Decoder reports malformed input | Bytes invalid for selected charset or corrupted file | Mark file as failed, inspect source, and do not silently substitute |
| Unexpected character appears at file start | BOM not handled according to convention | Check for BOM and strip only leading stream BOM |
| Strings look identical but compare unequal | Different Unicode code point forms | Normalize to NFC before comparison or hashing |
| Search behaves differently between Windows and Linux | Different newline conventions | Normalize CRLF/CR to LF |
| Text loses diacritics | Pipeline stripped combining marks or used wrong conversion | Restore from original source and keep diacritics in canonical text |
| File is empty or whitespace-only | Source has no useful content or extraction failed | Validate and mark with an appropriate status |
| Large file causes out-of-memory error | Loading entire file into byte array and String | Use streaming, enforce size limits, and process in segments |

### 7.1. Do Not Automatically Try Every Encoding

A strategy that tries UTF-8, Windows-1252, and Windows-1258 in sequence and picks whichever looks “readable” easily produces corrupted text undetected. Many charsets can decode the same byte sequence into technically valid strings with different meanings.

If multiple encodings must be supported, configure them per source or require submitters to declare the encoding. You can build quality checks such as replacement character ratios, unexpected control characters, or mojibake indicators, but these heuristics are only review signals and do not prove a charset.

### 7.2. Distinguishing Decoding Errors from Content Errors

A file can decode as valid UTF-8 yet still have corrupted content because the source wrote mojibake text beforehand. Conversely, a file can be valid UTF-8 yet contain OCR errors, unescaped HTML entities, or truncated paragraphs.

Therefore, encoding validation and content quality validation are separate steps. When issues are detected, retain the original file, save source metadata, and log which step failed for reprocessing.

## 8. Normalization and Pipeline-Wide Consistency

Normalization only helps when applied consistently. If documents are normalized to NFC while queries are not normalized with the same rules in steps requiring string matching, some filtering, hashing, or keyword lookup operations may fail to match.

Define a text contract for the pipeline covering:

- Supported input charsets and how charsets are declared.
- BOM handling policy.
- Unicode normalization form.
- Newline rules.
- Rules for preserving or handling tabs, spaces, and control characters.
- Handling of empty files, oversized files, and invalid bytes.
- Normalization pipeline version if rule changes can impact content hashes or chunk IDs.

For content fed into embeddings, maintain a canonical decoded and normalized text copy. If you also need simplified, accent-free, or compatibility-normalized versions for keyword search, store them as purpose-specific representations while keeping the canonical text for provenance.

## 9. Performance and Operations When Reading Text

Reading text is the first step of the pipeline, yet it can significantly impact throughput when ingesting thousands of files.

### 9.1. Size Limits and Streaming

For small and medium files, reading the entire file is simple and easy to manage. For large files, you should:

- Set input size limits per application policy.
- Use buffered readers or streams to process sequentially.
- Split segments at content boundaries whenever possible.
- Avoid creating multiple full copies of the same string in memory.
- Place reading and embedding tasks into a concurrency-bounded pipeline.

Streaming must be designed alongside chunking so you do not split across a multi-byte Unicode character. Use charset-aware decoders/readers instead of splitting a byte array at fixed byte counts.

### 9.2. Recording Processing Metadata

To support investigation and reprocessing, the pipeline can record:

| Field | Purpose |
|---|---|
| `sourceId` | Identifies the source document |
| `sourceVersion` | Identifies the source version |
| `charset` | Encoding used for decoding |
| `unicodeNormalization` | Unicode normalization rule |
| `normalizationVersion` | Normalization pipeline version |
| `contentHash` | Detects when canonical content changes |
| `byteSize` | Tracks input file size |
| `ingestionStatus` | Processing status |

Not every operational field needs to be sent in metadata to the vector store. Detailed tracking can live in a manifest database, while Documents only carry fields required for filtering or provenance.

### 9.3. Recomputing Embeddings When Normalization Rules Change

If decoding, Unicode normalization, or content handling changes, the text passed to the model may change. Consequently, content hashes, chunks, and embeddings may differ from before. Treat normalization pipeline changes as versioned data changes.

Store the normalization version in the manifest. When upgrading rules, run tests on a representative document set, compare normalized text, chunk counts, and retrieval quality before rolling out broadly. If canonical text changes significantly, plan to regenerate embeddings and update the vector store.

## 10. Implementation Checklist

- Define input encoding explicitly, preferring UTF-8 for new data.
- Do not depend on the JVM or OS default charset.
- Use strict decoders when invalid bytes must be detected.
- Handle leading BOM according to the confirmed charset.
- Decode to Unicode before normalizing content.
- Apply NFC normalization consistently across documents and related processing steps.
- Preserve Vietnamese diacritics, API names, error codes, numbers, and meaningful punctuation.
- Normalize CRLF/CR to LF if required by the pipeline.
- Do not mechanically strip all whitespace, newlines, or diacritical marks.
- Check for empty files, oversized files, and extraction errors.
- Record charset and normalization version in the manifest.
- Create Documents from canonical content, then chunk and generate embeddings.

## 11. Conclusion

Properly reading plain text is the first prerequisite for an embeddings pipeline to produce reliable data. Charset governs how bytes decode to Unicode; BOM and newlines must follow consistent conventions; Unicode normalization like NFC keeps equivalent representations uniform.

In Spring AI applications, text after reading and normalization is packaged into **Document** objects and flows through chunking, **EmbeddingModel**, and **VectorStore**. Applications should preserve Vietnamese diacritics, API names, and meaningful structure while recording encoding and normalization versions for traceability and reprocessing.

With clear encoding contracts, strict decoders, consistent normalization rules, and transparent error handling, the system lowers the risk of corrupt data, avoids generating embeddings from broken text, and improves semantic search quality.
