# Character Encoding, Unicode, and Charset Selection

> **Chapter:** Data Representation  
> **Module:** DATA_PERSISTENCE_FUNDAMENTALS  
> **Scope:** Representing, storing, and retrieving text in Java applications, from Unicode and byte encoding to schema design, querying, indexing, security, recovery, and data evolution.

## 1. Real-World Problem: Data Still Exists, but Text Is Corrupted

A Java application receives the customer name **"Nguyễn Thị Ánh"**, writes it to a file, and imports it into a database. In the input UI, the name displays properly; after exporting a CSV report, some characters turn into question marks or gibberish. At the same time, another customer enters a name containing an emoji and encounters a data-saving error.

Such incidents can occur even when the application uses a database management system capable of durable storage. Persistence solves **retaining data over time**; data representation determines **which characters the bytes are interpreted as** when written and read back.

For instance, the character `é` is represented in UTF-8 by the two bytes `C3 A9`. If these bytes are misread as Windows-1252, they may appear as `Ã©`. The original data may still reside in the file, but the decoding step used the wrong charset.

A reliable storage system must satisfy both goals:

1. **Durability:** data acknowledged as successfully written can be recovered according to the system's guarantees.
2. **Representational integrity:** text is encoded, transmitted, stored, and decoded consistently, preserving the exact content the business intends to retain.

After this lesson, learners will be able to:

- Explain the difference between **character**, **Unicode code point**, **UTF-16 code unit**, **grapheme cluster**, **charset**, and **encoding**.
- Distinguish UTF-8, UTF-16, UTF-32, and legacy charsets; choose an appropriate charset for files, APIs, and databases.
- Use Java APIs that specify charsets explicitly when reading/writing bytes, detect invalid encoded data, and normalize Unicode when needed.
- Understand how Unicode affects string comparison, uniqueness constraints, field lengths, indexes, and search.
- Pinpoint where mojibake originates, plan data migrations, and test across the full persistence path.

## 2. Unicode Is a Character Set; UTF-8 Is an Encoding to Bytes

**Unicode** is a standard that assigns numeric identifiers to text characters and symbols. Those identifiers are called **code points**, usually written as `U+XXXX` or `U+XXXXX`.

Examples:

| Text | Unicode Code Point | Notes |
| --- | --- | --- |
| `A` | `U+0041` | Latin letter A |
| `á` | `U+00E1` | Precomposed lowercase a with acute |
| `ắ` | `U+1EAF` | Precomposed lowercase a with breve and acute |
| `€` | `U+20AC` | Euro sign |
| `😀` | `U+1F600` | Emoji outside the Basic Multilingual Plane |

Unicode does not mandate that every code point occupy exactly one, two, or four bytes across all systems. To store or transmit text, we pick a **Unicode Transformation Format** such as UTF-8 or UTF-16 to convert a sequence of code points into code units and then into bytes.

> **Key takeaway:** `U+1F600` is the Unicode identifier of the emoji. The byte sequence `F0 9F 98 80` is how UTF-8 encodes that emoji. These belong to two distinct conceptual layers.

### 2.1. A Visible Character Is Not Always One Code Point

A user sees a **display character** (*grapheme cluster*), yet it may consist of multiple code points. For example, the letter `ắ` can be stored in two canonically equivalent Unicode forms:

~~~text
Precomposed form:
    U+1EAF  LATIN SMALL LETTER A WITH BREVE AND ACUTE

Decomposed form:
    U+0061  LATIN SMALL LETTER A
    U+0306  COMBINING BREVE
    U+0301  COMBINING ACUTE ACCENT
~~~

Both forms can render as the same letter "ắ", yet **their code point sequences and byte sequences differ**. A family or flag emoji can consist of even more combined code points.

Therefore, we must distinguish:

| Unit | What Is It Used For? | Is It "User-Perceived Characters"? |
| --- | --- | --- |
| **Byte** | Storing, transmitting, calculating data size | No |
| **Code unit** | Encoding unit of UTF-8/UTF-16/UTF-32 | No |
| **Code point** | Unicode identifier | Not necessarily |
| **Grapheme cluster** | Group of code points forming one visible character | Closer to what users perceive |

In Java, `String.length()` returns the **number of UTF-16 code units**, not the number of visible characters.

## 3. Charsets and Common Encodings

A **charset** is a character set together with a mapping between characters and their encoded representation. When we say "read text as UTF-8," we instruct the decoder to apply UTF-8 rules to interpret a byte sequence as text.

| Charset/Encoding | Representation | Strengths, Scope, and Notes |
| --- | --- | --- |
| **UTF-8** | 1–4 bytes per Unicode scalar value | ASCII-compatible for ASCII characters; suitable for most APIs, JSON, files, and modern systems |
| **UTF-16LE / UTF-16BE** | 1 or 2 16-bit code units for valid code points | Has little/big endian byte order; non-BMP code points require surrogate pairs |
| **UTF-32LE / UTF-32BE** | Each code point encoded in one 32-bit unit | Easy code point indexing, but typically space-heavy for common text |
| **US-ASCII** | 1 byte, limited character set | Cannot encode full Vietnamese or emoji |
| **ISO-8859-1 / Windows-1252 and legacy encodings** | Typically 1 byte with restricted character repertoires | Requires knowing exact code page when importing legacy data; unsuitable as default for new Unicode data |

**UTF-8 is usually the default choice for text data stored and exchanged across systems.** It encodes every valid Unicode scalar value, has no endianness dependency, and preserves identical bytes for the ASCII range.

UTF-8 is not synonymous with ASCII: an ASCII-only file produces identical bytes under UTF-8, whereas a file containing Vietnamese or emoji requires additional bytes.

### 3.1. Byte Size Examples

| Text | UTF-8 (hex) | UTF-8 Byte Count | UTF-16 Code Unit Count |
| --- | --- | ---: | ---: |
| `A` | `41` | 1 | 1 |
| `á` | `C3 A1` | 2 | 1 |
| `ắ` (NFC form) | `E1 BA AF` | 3 | 1 |
| `😀` | `F0 9F 98 80` | 4 | 2 |
| `a + ◌̆ + ◌́` (decomposed form of "ắ") | `61 CC 86 CC 81` | 5 | 3 |

Note: the visible character "ắ" in the last two related rows may look identical, yet their lengths and byte sequences differ. The numbers in the table apply specifically to the described code point sequences.

### 3.2. Byte Order Mark (BOM)

A **BOM** is a marker at the beginning of some text streams that indicates byte order or helps identify the format. UTF-16 generally needs **LE/BE** specified unless the source has an explicit contract. UTF-8 does not need a BOM to determine byte order; when present, a UTF-8 BOM is the sequence `EF BB BF`.

When importing CSV or text files:

- A UTF-8 file **with a BOM** may cause a reader to treat `U+FEFF` as part of the first column header if unhandled.
- A UTF-8 file **without a BOM** is still a valid UTF-8 file.
- Do not add or strip a BOM haphazardly; define the input format, reader behavior, and validation rules consistently.

## 4. Java String: Code Units, Code Points, and Bytes

Java's `String` API uses **UTF-16 code unit indexing semantics**. Code points outside the Basic Multilingual Plane are represented by **surrogate pairs** in Java character operations.

Java 17+ example:

~~~java
import java.nio.charset.StandardCharsets;

public class UnicodeMeasure {
    public static void main(String[] args) {
        String text = "Aắ😀";

        System.out.println(text.length()); // 4 UTF-16 code units
        System.out.println(text.codePointCount(0, text.length())); // 3
        System.out.println(text.getBytes(StandardCharsets.UTF_8).length); // 8 bytes

        text.codePoints()
                .mapToObj(cp -> String.format("U+%04X", cp))
                .forEach(System.out::println);
        // U+0041, U+1EAF, U+1F600
    }
}
~~~

In `"Aắ😀"`, the letter A takes 1 UTF-8 byte, "ắ" takes 3 bytes, and the emoji takes 4 bytes; totaling **8 bytes**. At the `String.length()` level, the emoji uses two UTF-16 code units so the value is **4**, while the code point count is **3**.

**Do not use `substring(i, i + 1)` to slice "one user-visible character" assuming each character is one code unit**: doing so can split in the middle of a surrogate pair or between a base letter and its combining marks. For handling display characters, you need grapheme segmentation according to the appropriate standard; counting code points is also insufficient for all scripts/emojis.

How the JVM stores strings internally on the heap may be optimized across versions, yet **`String`'s API contract remains based on UTF-16 code units**. Never assume a Java `char` always corresponds to a full Unicode character.

## 5. The Journey of Text Through a Java Application

A web request saving a customer name may cross multiple encoding boundaries:

~~~mermaid
flowchart LR
    A["Keyboard / Browser"] --> B["HTTP / JSON bytes"]
    B --> C["Decode per protocol"]
    C --> D["Java String"]
    D --> E["JDBC / Driver"]
    E --> F[("Database")]
    F --> G["Driver reads and decodes"]
    G --> H["Java String on retrieval"]
    H --> I["API / CSV / UI"]
~~~

What must be preserved is **text meaning at every boundary**:

1. HTTP/JSON requests share a consistent text format (JSON exchanged between systems per RFC 8259 uses UTF-8).
2. The application's decoder reads the exact bytes and detects invalid data.
3. Java logic processes `String` using defined comparison/normalization rules.
4. The JDBC driver and database connection exchange text under the proper encoding.
5. The database, schema, and collation store and compare data per the contract.
6. When exporting CSV, XML, or writing logs, the output encoding must be explicitly specified.

**Storing the right bytes but decoding them wrong** corrupts display; **re-encoding from an already corrupted string** can turn the corruption into newly persisted data. Therefore, detecting errors early is far more valuable than trying to "fix text" after overwriting the original data.

## 6. Reading and Writing Text Files with an Explicit Charset

In Java, you can use `StandardCharsets.UTF_8` to avoid implicitly depending on the environment's default charset.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class TextFileDemo {
    public static void main(String[] args) throws IOException {
        Path file = Path.of("data", "customer-name.txt");
        Files.createDirectories(file.getParent());

        String original = "Nguyễn Thị Ánh 😀";
        Files.writeString(file, original, StandardCharsets.UTF_8);

        String restored = Files.readString(file, StandardCharsets.UTF_8);
        System.out.println(restored);
        System.out.println(original.equals(restored)); // true
    }
}
~~~

This example demonstrates a **character round trip** assuming the file is uncorrupted and unmodified by external actors. `Files.writeString` does not automatically provide transactions or full crash consistency guarantees: partial writes, hardware failure, multi-process contention, or power loss must still be addressed per persistence requirements.

For large files, use `Files.newBufferedReader(path, StandardCharsets.UTF_8)` and `Files.newBufferedWriter(...)`; process via streaming rather than always loading the entire file into a single `String`. For binary data such as images, PDFs, or compressed files, **do not arbitrarily decode into a String**; use byte streams and an explicit format contract.

### 6.1. Default Charset Is Not a Data Contract

Some older APIs use the default charset when no parameter is passed. Across Java versions and environments, the default charset can vary; Java 18+ standardizes the default to UTF-8 in most typical configurations under JEP 400, though exceptions and overrides still exist.

Therefore, durable data-handling code should explicitly specify `StandardCharsets.UTF_8` at **text ↔ byte** conversion points. This tells anyone reading the code the exact file contract without guessing from the operating system or host machine.

## 7. Invalid Decoding: Fail Fast Instead of Silently Replacing Characters

If a byte stream is not valid UTF-8, some decoding APIs may **replace bad bytes** with the replacement character `` (`U+FFFD`). Replacement allows display to continue but can destroy the ability to recover the original content.

When importing data that requires accuracy, configure the decoder to **report errors**:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class StrictUtf8Decode {
    static String decodeUtf8(byte[] bytes) throws CharacterCodingException {
        return StandardCharsets.UTF_8
                .newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }

    public static void main(String[] args) throws Exception {
        byte[] valid = "Tiếng Việt".getBytes(StandardCharsets.UTF_8);
        System.out.println(decodeUtf8(valid)); // Tiếng Việt

        byte[] invalid = {(byte) 0xC3, (byte) 0x28};
        try {
            decodeUtf8(invalid);
        } catch (CharacterCodingException ex) {
            System.out.println("Invalid UTF-8");
        }
    }
}
~~~

The two bytes `C3 28` are not a valid UTF-8 sequence: the byte following `C3` is not a required continuation byte. If the system silently substitutes `U+FFFD` and saves it, corrupted input has been legitimized as new text.

For critical data, an ingestion pipeline should:

- Determine the charset from the **source contract** or trusted metadata.
- Decode with an explicitly decided error policy: reject, quarantine the record, or replace under controlled rules.
- Retain the original bytes safely if investigation/recovery is needed, along with error codes and source origin.
- Never cycle blindly through multiple code pages and accept whatever result "looks right" without verification.

Statistical encoding detection algorithms only **guess**. A byte sequence can be valid under multiple charsets while carrying completely different meanings.

## 8. Unicode Normalization: Same Appearance, Different Code Sequences

In long-term storage, the same name or identifier may be entered from different devices or operating systems. One produces precomposed Unicode, while another produces base letters with combining marks.

**Unicode normalization** is the process of transforming strings into a consistent form.

| Form | Meaning | Cautious Usage |
| --- | --- | --- |
| **NFC** | Canonical composition; prefers precomposed forms where available | Generally reasonable for unifying stored and matched Unicode text |
| **NFD** | Canonical decomposition | Useful for diacritic analysis or compatibility with certain sources |
| **NFKC** | Compatibility decomposition followed by composition | Can merge characters with distinct semantic/presentational roles; assess business requirements |
| **NFKD** | Compatibility decomposition | Can lose stylistic character distinctions; not a default for raw source data |

Java example:

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public class NormalizeDemo {
    public static void main(String[] args) {
        String nfc = "ắ";
        String nfd = Normalizer.normalize(nfc, Normalizer.Form.NFD);

        System.out.println(nfc.equals(nfd)); // false
        System.out.println(nfc.codePointCount(0, nfc.length())); // 1
        System.out.println(nfd.codePointCount(0, nfd.length())); // 3
        System.out.println(nfc.getBytes(StandardCharsets.UTF_8).length); // 3
        System.out.println(nfd.getBytes(StandardCharsets.UTF_8).length); // 5

        String canonical = Normalizer.normalize(nfd, Normalizer.Form.NFC);
        System.out.println(nfc.equals(canonical)); // true
    }
}
~~~

**Not all visually similar characters are canonically equivalent.** A Latin letter "a" and a similar-looking character from another script have different code points and are not merged by NFC. NFC normalization also does **not** perform case folding or accent stripping for search.

### 8.1. When Should You Normalize?

It depends on the type of data:

- **Display names:** can be stored in NFC to unify representation; still preserve exact user intent if required by the product.
- **Search / canonical keys:** explicitly define normalization, case folding, and rule versions; compute the key in one consistent place.
- **Technical identifiers:** consider restricting the allowed character set (e.g., ASCII IDs) if business requirements allow.
- **Passwords or signed/hashed data:** do not normalize arbitrarily without an agreed rule; changing bytes alters verification results.
- **Legal text or originals requiring byte evidence:** keep the raw source bytes separately if bit-level integrity is required, alongside decoded text for search.

If data already exists, changing normalization rules can cause two previously distinct keys to collide. Migrations must detect collisions and resolve them at the business level before adding uniqueness constraints.

## 9. String Comparison, Locale, and Collation Are Not UTF-8's Job

Encoding answers **how to store as bytes**. **Collation** answers **how to compare and sort strings**. Two strings with different bytes may be considered equal or ordered near each other depending on collation rules, language, and DBMS configuration.

For example, a name lookup system might want:

- Case-insensitive search: `An` and `an` match together.
- Accent-sensitive search: `ma`, `má`, `mà` are distinct words.
- Names sorted by the user's language rules, not by raw UTF-8 byte order.
- Account key uniqueness independent of display name formatting.

Each goal must be defined separately. Do not assume "storing UTF-8" automatically provides accent-insensitive matching or Vietnamese dictionary ordering.

### 9.1. Java-Side Comparison

`String.equals` compares the string's character units, so two canonically equivalent unnormalized strings can return `false`.

`String.equalsIgnoreCase` applies basic case-ignoring rules, yet it is **not a complete solution for all languages, full case folding, normalization, and collation**. For locale-sensitive display sorting, Java provides `java.text.Collator`; its behavior and locale data should be tested against the application's actual vocabulary.

For business keys requiring uniqueness, define an explicit, tested canonicalization policy that does not implicitly depend on the host machine's default locale.

### 9.2. Database-Side Comparison

Databases can apply collation at the database, table, column, expression, or index level depending on the product. Collation affects:

- `ORDER BY` results, comparisons, and string filters.
- `UNIQUE` constraint behavior for certain types/collations.
- Index usage plans and changes to collation/indexes across versions.

Do not assume all databases handle Unicode, case, and diacritics identically. If an application checks duplicates in Java while the database uses a different comparison rule, the two layers can conflict.

**Safe design:** clearly define the original content for display, the normalized search key (if needed), and matching database constraints; rely on the database itself to enforce uniqueness under concurrent writes.

## 10. How Unicode Affects Field Length and Storage Size

`VARCHAR(100)` should not simply be interpreted as "up to 100 bytes" across all DBMSs. Length limits may be measured in characters/code points or bytes depending on the product, column type, and charset.

PostgreSQL example on a UTF-8 encoded database:

~~~sql
SELECT
    char_length('ắ') AS characters,
    octet_length('ắ') AS bytes;
-- characters = 1; bytes = 3 in UTF-8
~~~

Even character/code-point limits do not always match **100 visible characters** because one grapheme cluster can contain multiple code points. If a product enforces a UI limit by user-perceived characters, it needs a verified grapheme segmentation mechanism and consistent rules between client and server.

### 10.1. Why Measure in Bytes?

Bytes govern limits such as:

- API payload sizes and message queue limits.
- File, record, index sizes, and network bandwidth.
- Memory footprint during serialization/deserialization and logging.
- Key/value size limits in certain storage engines.

For example, a field of 100 ASCII characters takes 100 UTF-8 bytes, whereas 100 simple emojis like `😀` take 400 UTF-8 bytes—before even accounting for JSON escaping, record framing, index overhead, and compression.

Never size messages or storage columns using only `String.length()`. If a protocol enforces a byte limit, measure **bytes after encoding with the target charset and wire format**.

### 10.2. Indexes on Text

Indexes on names, search keys, or descriptions can grow larger when text uses multi-byte encodings, and applying collation can change comparison rules and costs. Accent-insensitive or full-text search may require specialized indexes or search structures depending on the database.

Avoid indexing every text column indiscriminately just because they store Unicode. Choose indexes based on **actual read/write patterns**, verify query plans, and measure write overhead.

## 11. Database Charsets and JDBC Connections

When using a database, you must understand at least three layers:

1. **Data in Java:** `String` represents text, accessed via UTF-16 code units.
2. **Connection protocol/driver:** the driver encodes and decodes text exchanged with the DB.
3. **Database storage configuration:** charset, column types, collation, and conversion rules.

### 11.1. PostgreSQL

PostgreSQL configures both database and client encoding. In international applications, the database encoding is typically set to `UTF8` to store full supported Unicode.

You can inspect it with:

~~~sql
SHOW server_encoding;
SHOW client_encoding;

SELECT char_length('Tiếng Việt') AS characters,
       octet_length('Tiếng Việt') AS bytes;
~~~

Client and server encoding settings interact via connection transcoding; never try to "switch charsets" manually by taking UTF-8 bytes and casting them into a Latin-1 string before sending over JDBC. Use `PreparedStatement.setString(...)` and let the driver handle text exchange under the proper configuration.

Illustrative example:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

void saveCustomerName(Connection connection, long id, String name)
        throws SQLException {
    String sql = "UPDATE customers SET display_name = ? WHERE id = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        statement.setLong(2, id);
        if (statement.executeUpdate() != 1) {
            throw new SQLException("Record to update not found");
        }
    }
}
~~~

This snippet is an illustrative method inside a Java class and will not compile standalone outside an enclosing class. The system must also manage transactions, connections, update permissions, and business input validation.

### 11.2. MySQL/MariaDB

In versions of MySQL/MariaDB that distinguish between `utf8mb3` and `utf8mb4`, **`utf8mb4`** is the choice needed to store full Unicode characters whose UTF-8 representation can be up to four bytes, including many emojis. Three-byte encodings cannot represent code points outside the BMP.

Depending on the version and product, inspect:

- Charset and collation of the database, tables, and individual columns.
- Charset on the client/driver connection.
- Constraint and index behavior under the active collation.
- Legacy data stored in other charsets and length/index limits during conversion.

Do not rely on an ambiguous `utf8` configuration name if your specific version interprets it differently; specify `utf8mb4` explicitly per the documentation and deployment environment.

### 11.3. Reading Bytes as Text or Text as Bytes?

Text fields should be stored in appropriate text column types and passed through the driver's text APIs. Binary fields (images, compressed files, encrypted payloads, hash bytes) should use `BLOB`/`BYTEA` or the equivalent binary type.

If an application takes binary bytes, calls `new String(bytes, UTF_8)`, and stores the result, invalid byte sequences may get replaced, corrupting the data. Conversely, when storing text, do not turn it into hex or Base64 display strings unless a business requirement calls for it.

## 12. JSON, HTTP, CSV, and Cross-System Exchange

### 12.1. JSON/HTTP

JSON exchanged between open systems per RFC 8259 must use UTF-8. For JSON requests/responses, standardize on UTF-8 bytes across browsers, clients, gateways, and backends; let the JSON framework perform standard escaping and decoding.

Characters such as double quotes, backslashes, and control characters must be escaped according to JSON rules. **JSON escaping is distinct from charset:** a JSON string may contain `\uXXXX` escapes while the transmitted JSON document bytes remain UTF-8 encoded.

When accepting untrusted input, enforce limits on byte size, JSON nesting depth, and string length, and validate content after decoding. Avoid treating "JSON parsed successfully" as proof that business data is valid.

### 12.2. CSV and Integration Files

CSV has no single universal charset convention across all systems and tools. When exchanging CSV, specify explicitly:

| Property | Example Exchange Contract |
| --- | --- |
| Charset | UTF-8 |
| BOM | No BOM or BOM included per reader requirement |
| Delimiter | Agreed comma or semicolon |
| Quoting rules | Proper escaping of delimiters, quotes, and newlines |
| Newline | LF or CRLF per contract |
| Number/date formatting | Locale-independent format for machine-to-machine exchange |
| Import validation | Detect invalid bytes, missing columns, unexpected control characters |

A CSV exported for spreadsheet software may differ from a CSV fed into an automated pipeline. If records contain values starting with characters that spreadsheets interpret as formulas, apply appropriate export protections against **CSV formula injection**; choosing UTF-8 does not mitigate this risk.

### 12.3. Logs and Backups

Logs are also persisted text data in many systems. Standardize loggers and log collectors on UTF-8 where possible, preserve errors with proper context, and redact sensitive information.

Backup/restore must preserve both the **data bytes** and the **metadata required to decode them**, such as encoding, collation, and schema version. A dump that "has the data" but restores under different settings causing garbled text is still a data integrity incident.

## 13. Mojibake Errors and How to Diagnose Them

**Mojibake** occurs when text turns into garbled characters because bytes were interpreted using the wrong encoding, sometimes across multiple encode/decode passes.

A common failure path:

~~~text
Original character:      é
Unicode:                 U+00E9
UTF-8 encoding:          C3 A9
Misread as Windows-1252: Ã©
Re-saved "Ã©" as UTF-8:  C3 83 C2 A9
~~~

At the final step, the file already contains a different text string. Simply changing a `"charset=utf-8"` header will not automatically turn `Ã©` back into `é`.

Common symptoms and causes:

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| `Ã©` or similar sequences | UTF-8 decoded as a single-byte charset | Inspect raw bytes and charset at the read boundary |
| `` appears | Invalid byte sequence replaced during decoding | Locate where `U+FFFD` was introduced; find preserved source bytes |
| Characters turn into `?` | Target charset cannot represent character, or replacement occurred | Check writer encoding and encoder error policy |
| Emojis fail to save | Charset/column/connection lacks non-BMP support | Inspect encoding and DB/driver configuration |
| Visually identical names miss queries | Different normalization forms, collation, or confusable characters | Compare code points, NFC/NFD, and search rules |
| First CSV header has strange characters | BOM read as data | Check for leading `EF BB BF` bytes in the file |
| Characters corrupt after export/import | Systems use mismatched charsets | Check export boundary, intermediate files, and import boundary |

### Step-by-Step Investigation Process

1. **Isolate:** does the error appear in the API response, UI, database, CSV, or logs? Compare the same record across each point.
2. **Capture a reproducible sample:** Vietnamese names, combining marks, emojis; record expected vs. observed output.
3. **Preserve raw input bytes if permitted:** inspect in hex alongside source metadata; never overwrite the corrupted copy before backing it up.
4. **Check charsets at every boundary:** HTTP input, CSV library, Java `String`, driver and DB settings, output exporter.
5. **Inspect code points:** determine whether the data changed semantically or merely differs in normalization/collation.
6. **Find the first wrong conversion:** fix the boundary where corruption originated rather than piling on compensating encode/decode steps.
7. **Test recovery on a copy:** evaluate whether the original can be reversed from the raw bytes or was irreversibly replaced.
8. **Add round-trip tests** covering actual languages and formats used.

**Never run blind find-and-replace on `Ã` across an entire database.** Valid data may legitimately contain those sequences; bulk replacement will corrupt clean records.

## 14. How Does Charset Relate to Security?

Encoding bugs do not only break display; they can cause different application layers to **interpret the same input differently**.

- **Validation before vs. after decoding:** filters operating on raw bytes may miss characters revealed after decoding or normalization.
- **Spoofed identifiers:** characters from different scripts can look identical (homoglyphs/confusables); NFC does not automatically catch all of them.
- **Uniqueness:** if a service treats two usernames as distinct while the database considers them equal under its collation, requests can fail unpredictably or collide.
- **Locale-dependent casing:** case conversion rules vary by language; never rely on implicit machine-locale defaults for security keys without testing.
- **Signatures and hashes:** if one party signs bytes before normalization and another verifies bytes after normalization, signatures may fail to match.
- **Logs:** control characters and newlines can forge log entries; encode/escape properly when logging.

For identifier-grade data, a sound pipeline typically follows:

1. Decode input using the specified charset and explicit error policy.
2. Canonicalize according to **that field's specific rules**, if allowed by the business domain.
3. Validate character set, length, format, and authorization.
4. Persist original/normalized values as designed and enforce uniqueness at the database.
5. Keep canonicalization rules/versions stable enough that application versions agree with one another.

This does not mean every field should be normalized or stripped of accents. Personal names, passwords, free-form text, and technical codes have distinct requirements; decide explicitly per data type.

## 15. Charset Migration for Existing Data

Migrating a legacy system to UTF-8 takes more than changing a config setting. If historical data was previously misdecoded, changing a column's charset can **preserve corrupted content** or make it worse.

A safe migration procedure:

1. **Survey sources:** identify systems, actual encodings, file origins, tables, and text columns; collect representative Vietnamese, international, and special-character samples.
2. **Back up and verify restore:** ensure rollback to the original state is possible; preserve raw bytes and metadata for analysis.
3. **Classify anomalies:** clean data in legacy encoding, raw bytes under wrong charset, mojibake already stored as text, characters already replaced by `?` or ``.
4. **Define reproducible conversion rules:** each data category needs specific handling; never apply one global string replacement across all sources.
5. **Run a trial migration:** convert on a copy and compare content, row counts, keys, long fields, collation, and constraints.
6. **Evaluate uniqueness/collisions:** names or keys may collide under new normalization/collation rules and require business resolution policies.
7. **Cut over applications synchronously:** JDBC config, APIs, exporters, importers, and schemas must read/write under the same contract.
8. **Monitor after cutover:** track decoding error rates, newly introduced replacement characters, data lengths, and query/index performance.

When migrating from a legacy charset to Unicode, distinguish **transcoding** from **repairing previously misinterpreted data**. Where original bytes were lost and replaced with question marks, exact character recovery may be impossible; communicate this limitation clearly.

### 15.1. Schema Evolution Alongside Migration

Changing charsets/collations can impact indexes, sort orders, search matching, and column length limits. When deploying across multiple application versions, plan compatibility between old and new releases, validate against representative data volumes, and maintain a rollback plan.

Do not consider a migration complete merely because the schema `ALTER` statement succeeded. Test **reading back all affected data layers**, including APIs, file exports, and background jobs.

## 16. Performance and Cost Considerations in Charset Selection

UTF-8 uses variable-length bytes; predominantly ASCII text is compact. However, real-world footprint also depends on content, compression, indexes, and record framing.

Metrics to measure:

| Component | Metrics to Watch | Impact |
| --- | --- | --- |
| DB text fields | Average/max bytes, growth rate | Disk, buffer cache, and backup size |
| Text indexes | Index size, selectivity, query plan | Lookup speed and insert/update cost |
| JSON APIs | Payload bytes, encode/decode time | Network and CPU |
| Java services | Allocations, GC, byte ↔ String conversions | Latency and memory |
| Export/import | Throughput, decode errors, file size | Batch planning, checkpointing |
| Locale-aware search | Collation/normalization overhead | CPU, indexes, and result consistency |

Never optimize by "stripping Vietnamese diacritics to save bytes": that destroys business information. If a system handles large text volumes, measure compression, data structures, and query patterns to choose optimizations that preserve content.

## 17. Minimum Test Suite

To confirm data survives intact from API to database and back, include at least these cases:

| Test Case | Test Value | Goal |
| --- | --- | --- |
| ASCII | `Order-123` | Baseline string compatibility |
| Precomposed Vietnamese | `Nguyễn Thị Ánh` | No diacritic loss on round trip |
| Combining marks | `ắ` in NFC and NFD | Check normalization, equality, and length |
| Non-BMP characters | `😀` | Four-byte UTF-8, UTF-16 surrogate pairs |
| Non-Latin scripts | `日本語 / العربية` | No assumption of Latin-only input |
| Composite emoji | Multi-code-point emoji | No splitting inside a grapheme cluster |
| Control characters | Tabs, newlines, quotes | Proper JSON/CSV/log escaping |
| Invalid UTF-8 bytes | `C3 28` | Reject or handle errors per contract |
| UTF-8 BOM | Leading `EF BB BF` in file | Handled per import format rules |
| Long strings | Text near column and payload limits | Verify byte count, length, and truncation |
| Case/collation | `An` vs. `an` | Consistent search and uniqueness behavior |
| Export/import | DB write → CSV → re-import | No unintended data or metadata mutation |

A **round-trip** test can: construct input string → persist via repository → commit → read back on a separate connection/session → export via API/file → re-import → compare per the chosen contract (exact match or post-normalization match). Also test rollback/write-failure paths so data integrity bugs are not confused with encoding bugs.

### 17.1. Exercise 1: Counting Bytes and Code Points

Given the Java string `"Aắ😀"`. Without running the program, compute:

1. `String.length()`.
2. `codePointCount(0, length())`.
3. UTF-8 byte count.

**Answer hint:** **4 code units**, **3 code points**, and **8 bytes**, respectively. The emoji uses two code units and four UTF-8 bytes.

### 17.2. Exercise 2: Two Identical-Looking Strings

One record stores "ắ" as `U+1EAF`; another stores it as `U+0061 U+0306 U+0301`. Explain why `String.equals` can return `false`, then use `Normalizer.normalize(..., Normalizer.Form.NFC)` to check canonical equivalence.

**Hint:** normalize both strings to NFC before comparing per application rules; do not use this alone as a substitute for DB collation/uniqueness requirements.

### 17.3. Exercise 3: Transcoding Error

A file contains bytes `C3 A9`, yet the reader displays `Ã©`. Identify the encodings likely used on write and read, and explain why re-saving `"Ã©"` as UTF-8 alters the data.

**Hint:** the original bytes are UTF-8 for `é`, misread as Windows-1252; re-writing creates the UTF-8 encoding of the corrupted string.

### 17.4. Exercise 4: Designing a Username Field

An application allows case-insensitive Unicode usernames. Determine: whether confusable characters are allowed, which normalization form to use, what case-folding/collation policy applies, where canonical keys and uniqueness constraints are stored, and how to handle collisions during migration.

**Hint:** a single consistent rule must span both application and database; you cannot rely solely on `String.toLowerCase()` with the default locale and assume all duplicates are caught.

## 18. Checklist for Charset Selection and Text Persistence Design

- [ ] Every **byte ↔ text** boundary specifies an explicit charset (preferring UTF-8 where appropriate).
- [ ] `String.length()` is understood to count UTF-16 code units; byte and grapheme limits are handled separately.
- [ ] Policies exist for invalid bytes, `U+FFFD`, and BOM during import/export.
- [ ] Normalization needs are chosen per data type, distinguishing NFC/NFD from NFKC/NFKD.
- [ ] Comparison/ordering/case-folding/collation rules fit business needs and align between Java and DB.
- [ ] Database, driver, connection, and column types support the full required character repertoire, including non-BMP characters if needed.
- [ ] Uniqueness constraints, schemas, and indexes are tested with representative Unicode data.
- [ ] Binary data is never passed through `String`; JSON/CSV/log data is properly escaped and encoded.
- [ ] Migration, backup, restore, and collision-detection plans exist for charset/collation changes.
- [ ] End-to-end round-trip tests pass from API to database, across restarts, file exports, and re-imports.
- [ ] Byte footprint, query/index performance, allocations, and encode/decode error rates are measured under realistic volumes.

## 19. Summary

**Unicode provides text with a character identification system; a charset determines how those characters are represented as bytes.** In Java applications, `String` operates on UTF-16 code units, whereas exchanged and persisted data should generally follow an explicit UTF-8 encoding contract.

Proper persistence design ensures that **reading data back yields the exact data written**: no misdecoding, no lost diacritics, no confusion between code points and visible characters, and no silent key uniqueness shifts from collation or normalization. Combining charset selection with schema, query, index, transaction, security, backup, and end-to-end testing keeps Java application text data durable, intact, and safely evolvable over time.
