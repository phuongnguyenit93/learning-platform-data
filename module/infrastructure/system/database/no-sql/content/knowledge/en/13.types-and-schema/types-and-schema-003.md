# Strings, Unicode, Binary Data, and Value Normalization

In NoSQL databases, seemingly simple fields such as `name`, `email`, `sku`, or `payload` can lead to subtle bugs if the engineering team does not agree on **how values are represented, compared, stored, and queried**. Two strings that look identical on screen do not necessarily contain the same sequence of Unicode code points; two values encoded as different bytes may carry the same logical meaning; and arbitrary binary data cannot simply be decoded as UTF-8 text without corrupting its contents.

Because many NoSQL engines have flexible schemas, these discrepancies surface easily as data passes across multiple applications, programming languages, API versions, or ingestion sources. One service writes a user key as `"Nguyễn Văn A"`, while another looks it up using a decomposed combining-mark variant; the result can be **record not found**, even though the UI displays nearly the same characters. Another service stores images as Base64 inside JSON without size limits, causing documents to bloat, bandwidth to spike, and database item limits to be exceeded.

This lesson presents a four-layer approach to data design:

1. **Logical value:** what business meaning does a field carry?
2. **String and Unicode representation:** how are characters encoded and normalized?
3. **Binary representation:** are bytes stored natively, encoded for transport, or placed in object storage?
4. **Canonicalization, validation, and query rules:** how do all read/write paths follow the same contract?

The goal is not to normalize every field with a single blanket formula, but to **choose the right rules for each kind of data and keep those rules consistent from the API down to keys, indexes, and stored records**.

## 1. Technical Data Types Differ from Business Semantics

Suppose a document contains:

~~~json
{
  "userId": "000123",
  "displayName": "Nguyễn An",
  "email": "An@example.com",
  "postalCode": "07000",
  "phone": "+84901234567",
  "balance": "125000.50",
  "createdAt": "2026-11-14T08:00:00Z"
}
~~~

Although many fields are represented as JSON strings, their semantics differ significantly:

| Field | Meaning | What to avoid |
|---|---|---|
| `userId` | Stable identifier, may have leading zeros | Casting to number `123` and losing `000` |
| `displayName` | User-chosen display string | Automatically lowercasing or stripping accents from the original |
| `email` | Contact address with specific rules | Assuming every part of an email is case-insensitive |
| `postalCode` | Geographic identifier | Casting to a number and losing leading zeros |
| `phone` | Phone number parsed under telecom rules | Just stripping spaces and treating all numbers as normalized |
| `balance` | Monetary amount requiring precision rules | Using binary floating-point and exact equality comparison |
| `createdAt` | Point on a timeline | Comparing strings with arbitrary timezones or formats |

Good schema design distinguishes **storage type** from **domain rules**. Storing a field as a string does not mean it should be trimmed, lowercased, or accent-folded the same way as every other string.

### 1.1. Flexible NoSQL Schemas Do Not Mean Arbitrary Data

A document collection might allow:

~~~json
{"userId": "U-1", "age": 23}
~~~

and elsewhere:

~~~json
{"userId": "U-2", "age": "23"}
~~~

Numeric `23` and string `"23"` can produce different results when filtering, sorting, or computing. Similarly, a `payload` field that is sometimes a string and sometimes binary makes semantics hard for readers to determine.

Therefore, beyond the database schema, the application needs a **data contract**: types, bounds, meaning, normalization rules, comparison rules, and handling for invalid data.

## 2. Strings in Computers Are Not Simple Sequences of “Characters”

Unicode standardizes assigning **code points** to characters and text symbols. However, to store them, a system also needs an **encoding** such as UTF-8 or UTF-16. For users to view and type text, the concept of a **grapheme cluster** (a user-perceived writing unit that can consist of multiple code points) comes into play.

It is essential to distinguish:

- **Byte:** the unit of storage and transmission; one byte has 8 bits.
- **Code unit:** the unit of an encoding, such as a byte in UTF-8 or a 16-bit unit in UTF-16.
- **Code point:** a Unicode scalar/value, typically written as `U+XXXX`.
- **Grapheme cluster:** a character as perceived by a user, which may contain multiple code points.

### 2.1. One Character Can Occupy Multiple UTF-8 Bytes

Examples:

| Content | Illustrative code point | UTF-8 bytes |
|---|---|---:|
| `A` | U+0041 | 1 |
| `é` | U+00E9 | 2 |
| `ắ` | U+1EAF | 3 |
| `😀` | U+1F600 | 4 |

These counts apply to the **single-code-point form listed**. If the same letter is represented as a base character plus combining marks, the code point count and byte length can differ.

Therefore:

~~~text
Visible characters ≠ code points ≠ UTF-16 code units ≠ UTF-8 bytes
~~~

If a NoSQL engine limits keys, documents, string attributes, or requests by **bytes**, you cannot simply check “string has fewer than 100 characters” and assume it is safe.

### 2.2. Java `String.length()` Does Not Count User-Perceived Characters

In Java, `String` uses **UTF-16 code units** for operations such as `length()`. Symbols outside the Basic Multilingual Plane are typically represented as surrogate pairs.

~~~java
import java.nio.charset.StandardCharsets;

public class UnicodeLengths {
    public static void main(String[] args) {
        String text = "A😀";

        System.out.println(text.length()); // 3 UTF-16 code units
        System.out.println(
            text.codePointCount(0, text.length())
        ); // 2 Unicode code points
        System.out.println(
            text.getBytes(StandardCharsets.UTF_8).length
        ); // 5 bytes: A (1) + 😀 (4)
    }
}
~~~

Even `codePointCount()` does not count all visible characters. A letter with combining marks or an emoji using a **zero-width joiner (ZWJ)** can render as a single cluster while comprising multiple code points.

### 2.3. A Grapheme Cluster Can Consist of Multiple Code Points

Example:

~~~text
é:
  U+00E9               (one code point)

é:
  U+0065 U+0301        (letter e + combining acute accent)
~~~

The two forms may render almost identically yet are two distinct code point sequences.

A family emoji or skin-tone modifier emoji can contain many code points and special joiners. Counting code points to enforce a “10 visible characters” limit can yield results users do not expect.

**Tip:** When length limits must match user input experience, clarify whether the limit is measured in **grapheme clusters** or bytes. Grapheme segmentation algorithms have their own Unicode rules; libraries and Java versions vary in support for complex emoji sequences. For applications requiring full extended grapheme cluster support, verify an appropriate Unicode library on real data.

## 3. Unicode Normalization: One Content, Multiple Representations

Unicode allows certain equivalent text contents to be represented by different code point sequences. **Unicode normalization** converts those variants into a deterministic canonical form.

### 3.1. Canonical Equivalence: NFC and NFD

Consider the letter `é`:

~~~text
Precomposed:
  U+00E9                 é

Decomposed:
  U+0065 U+0301          e + combining acute accent
~~~

In many contexts, these two strings are textually equivalent. However, direct comparison by code units or bytes can yield different results.

Common normalization forms:

- **NFC (Normalization Form C):** canonical decomposition followed by composition per Unicode rules; often suitable as a standard form for general text when policy requires normalization.
- **NFD (Normalization Form D):** canonical decomposition, used in certain character/diacritic processing pipelines.
- **NFKC (Normalization Form KC):** compatibility decomposition followed by composition; merges additional compatibility presentation forms.
- **NFKD (Normalization Form KD):** compatibility decomposition without composition.

For example, NFC converts `e` + combining acute accent into code point U+00E9. In Vietnamese, a character such as `ắ` can likewise be represented as a base letter plus combining marks. Thus, users can enter the **same visible name** while the database receives **different bytes** without consistent normalization rules.

### 3.2. Java Example: Two Strings That Look Identical

~~~java
import java.text.Normalizer;
import java.nio.charset.StandardCharsets;

public class UnicodeNormalizeDemo {
    public static void main(String[] args) {
        String composed = "\u00E9";
        String decomposed = "e\u0301";

        System.out.println(composed.equals(decomposed)); // false

        String a = Normalizer.normalize(
            composed, Normalizer.Form.NFC
        );
        String b = Normalizer.normalize(
            decomposed, Normalizer.Form.NFC
        );

        System.out.println(a.equals(b)); // true
        System.out.println(
            a.getBytes(StandardCharsets.UTF_8).length
        );
        System.out.println(
            b.getBytes(StandardCharsets.UTF_8).length
        );
    }
}
~~~

Note that standard Unicode normalization does not turn every pair of “similar-looking” characters into the same value. For example, Latin `a` and Cyrillic `а` are two distinct code points and can form **confusables/homoglyphs**. NFC alone does not solve spoofing of usernames, domain names, or identifiers via visually similar characters.

### 3.3. NFKC Can Collapse Meaningful Distinctions

Unlike NFC, **NFKC** also performs compatibility transformations, such as fullwidth characters or special presentation symbols. That is useful when generating search keys or canonical identifiers under an explicit policy, yet it can erase distinctions that users or the business want to preserve.

For example:

~~~text
Display string:         ＡＢＣ
NFKC search key:        ABC
~~~

Do not apply NFKC to every raw input field and overwrite what the user entered. For legal documents, product names that preserve exact styling, artistic content, or identifiers with specific rules, compatibility transformations may not be permitted.

### 3.4. What to Store: Original Value or Normalized Value?

A useful strategy is storing both:

~~~json
{
  "displayName": "Nguyễn An",
  "displayNameSearchKey": "nguyễn an",
  "normalizationVersion": 2
}
~~~

In this example:

- `displayName` preserves the content chosen for display.
- `displayNameSearchKey` is derived data computed under a defined policy.
- `normalizationVersion` identifies which rule produced the key in case the system plans to change it later.

**Do not assume the search key in this example is a single built-in Unicode normalization form.** It may be the result of NFC, a case policy, whitespace handling, and an analyzer; every step must be documented.

## 4. Unicode Normalization Differs from Case Conversion and Accent Folding

These three operations may appear together, yet they are distinct:

1. **Unicode normalization:** aligns equivalent code point representations.
2. **Case conversion / case folding:** handles uppercase/lowercase equivalence according to policy.
3. **Accent folding / transliteration:** strips or maps diacritics and may alter spelling.

Example person names:

~~~text
Nguyễn
NGUYỄN
Nguyen
~~~

They may be related for search, yet **must not be assumed to be the exact same identifier**. Accented and unaccented names are distinct display values; search can relax matching conditions per product requirements.

### 4.1. Casing Depends on Language and Purpose

Lowercasing is not complete case-insensitive comparison across all languages. A classic example is the letter `I` and Turkish variants; locale-specific rules can differ from locale-independent rules.

For a **technical key defined as case-insensitive**, the team must choose an explicit algorithm and locale. In Java, when using `toLowerCase()` for technical keys, specify an appropriate locale, typically `Locale.ROOT` for language-independent rules. Even then, lowercasing does not fully substitute for **Unicode case folding** in all cases.

~~~java
import java.text.Normalizer;
import java.util.Locale;

public class SearchKey {
    public static String makeKey(String input) {
        String nfc = Normalizer.normalize(
            input, Normalizer.Form.NFC
        );
        return nfc.toLowerCase(Locale.ROOT);
    }
}
~~~

The function above only performs **NFC + ROOT lowercasing**. It does not handle whitespace, accent folding, length limits, confusable characters, or product-specific rules. Do not treat it as a universal canonicalizer for usernames, emails, phone numbers, and arbitrary text.

### 4.2. Accent Folding Fits Only Certain Search Use Cases

When building a search field for a list of locations, an application may want searching `"Ha Noi"` to match `"Hà Nội"`. However, for display names or exact identifiers, stripping diacritics can cause two distinct valid names to collide.

A search pipeline might do:

~~~text
display value -> NFC -> tokenizer -> lowercase
                                  -> accent folding (if product requires)
                                  -> tokens in search index
~~~

Keep the display value untouched. Tokenizers and collations should be designed for the specific use case rather than applying one fixed pipeline to every collection.

### 4.3. Zero-Width and Control Characters

Unicode includes control characters, formatting characters, and characters with no visible width. A string may look normal while containing:

- Zero-width joiners used legitimately in certain character clusters or emojis.
- Bidirectional text control characters.
- Different whitespace characters.
- Combining marks in unusual positions.

Blindly stripping all “invisible” characters can break valid content; accepting them unconditionally can enable confusion or abuse in identifiers. The right approach is **per-field policy**: display fields may allow a broader character set than technical identifier fields; sensitive fields need spoofing/confusable detection or display-ambiguity checks.

## 5. There Is No Universal `normalize()` Function for All Data

For each field, lock down its **intended use** before transforming it:

| Data | Value stored for display | Comparison / query key | Policy guidance |
|---|---|---|---|
| Display name | Preserve valid content | Optional separate search key | NFC if contract requires; do not strip accents on the original |
| Username | Per product naming rules | Versioned canonical ID | Restrict character set, case policy, uniqueness |
| SKU | Code per catalog rules | Exact match or canonical SKU | Only change case/whitespace if specification permits |
| Email | Verified address string | Application and email system rules | Do not assume all parts are case-insensitive |
| Phone | Number per country/region | Canonical form from telecom library | Requires country context, not just stripping `+` |
| Postal code | Code string | Per-country policy | Preserve leading zeros, never cast to number |
| Free text | Original content | Dedicated search index/analyzer | Avoid altering original content when optimizing search |
| Password | Secret value per login contract | Do not use normal search keys | Never arbitrarily trim, lowercase, or NFKC; store via proper password hashing |
| Binary object | Intact byte sequence | ID/hash if used | Never interpret as text without knowing encoding |

### 5.1. Usernames Need Uniqueness Rules

Suppose a product treats `"AN123"` and `"an123"` as the same username. You can store:

~~~json
{
  "userId": "U-123",
  "usernameDisplay": "An123",
  "usernameKey": "an123",
  "usernameKeyVersion": 1
}
~~~

However, **uniqueness must be enforced at the database or within a concurrent write protocol**, not by querying first and then inserting:

~~~text
Request A: lookup usernameKey="an123" -> not found
Request B: lookup usernameKey="an123" -> not found
Request A: insert
Request B: insert
~~~

If both succeed, two accounts share the same logical identifier. You need a unique index, conditional put, compare-and-set, or product-equivalent mechanism. A separate reservation record for `usernameKey` can be used if the data model requires it; that operation must also have clear idempotency and recovery handling.

### 5.2. Emails Need Their Own Policy

An email has a local part before `@` and a domain part after `@`, with different rules. The domain can be normalized according to domain-name rules; the local part has standard cases involving case sensitivity and internationalization.

Therefore, do not automatically conclude `email.toLowerCase()` is universally correct across the entire system. If the application chooses email as a case-insensitive login identifier, that is a **product decision** that must be implemented consistently across email verification, uniqueness constraints, historical data, and internationalized addresses.

### 5.3. Phone Numbers Are Not Just Digit Strings

Inputs `090 123 4567` and `+84 90 123 4567` may refer to the same number within the right country context, yet that cannot be deduced simply by stripping spaces. Phone number normalization requires region context, country code, extensions, trunk prefixes, and a dedicated telecom library.

Postal codes like `"07000"` or IDs like `"000123"` must remain strings whenever leading zeros are meaningful.

## 6. Comparison, Sorting, and Collation in NoSQL

A string can be compared under multiple mechanisms:

- Binary byte comparison.
- Code point / code unit comparison.
- Case-insensitive comparison.
- Locale-aware **collation** comparison.
- Search via analyzers/tokenizers that transform terms.

These mechanisms are not equivalent.

### 6.1. Binary Equality vs. Canonical Equality

Suppose two variants of `é` are stored with different bytes. A direct byte/string **exact match** query may fail to return both. If the application wants them treated as the same key, it must standardize normalization before both writes and queries, or use a verified collation mechanism.

Key takeaway: **do not assume the database automatically applies NFC**, as each engine has its own semantics and an index may use binary equality.

### 6.2. Language-Aware Sorting Differs from Byte Sorting

A list of Vietnamese names such as `"An"`, `"Ánh"`, `"Anh"`, `"Ân"` can sort differently depending on collation rules. UTF-8 byte order does not match the Vietnamese alphabetical order users expect.

When designing list screens, specify:

1. Which locale applies?
2. Is sorting case- and accent-sensitive?
3. Should embedded numbers sort numerically, e.g., `item2` before `item10`?
4. Is a deterministic tie-breaker needed for pagination?
5. Does the index use the exact same collation as the query?

### 6.3. Collation and Index Must Match

A document database may support collation on indexes and queries; another product may only support byte comparison or require a separate normalized key field.

Conceptual example:

~~~text
Index:
    key = (tenantId, usernameKey)

Query:
    tenantId = T-1
    usernameKey = normalizeUsername(input)
~~~

If an index is built on the original field while the application queries a lowercased value, the query may fail to use the index as expected or return different results. Design from access patterns, inspect query plans, and verify exactly how the DB handles collation.

### 6.4. Unicode and Collation Versions Can Change

Unicode and collation libraries receive updates over time. When a service or database upgrades versions, edge cases can change segmentation, comparison, or sort order. For keys with uniqueness constraints or cursor pagination based on sort keys, such upgrades must be managed like a **schema migration**, not a harmless dependency bump.

When changing a canonicalization algorithm, version it and plan how to handle keys that were previously distinct but now collide.

## 7. Value Normalization: Broader Than Unicode

“Value normalization” in a NoSQL system is not limited to converting text to NFC. It also means **choosing one stable representation for a single business concept**, so systems do not store mismatched types or units.

### 7.1. Numbers, Money, and Precision

Suppose two services write prices:

~~~json
{"amount": 125000.5, "currency": "VND"}
~~~

and:

~~~json
{"amount": "125000.50", "currency": "VND"}
~~~

Those are two different JSON types. If one system uses binary floating-point, summing money can introduce representation error. A better choice is **integer minor units** or a fixed-precision decimal type, depending on currency and business rules.

~~~json
{
  "amountMinor": 12500050,
  "currency": "VND",
  "scale": 2
}
~~~

This example using scale 2 is purely a hypothetical contract; there is no rule that every currency uses two decimal places. Choose units and precision per the business domain and use an appropriate DB storage type.

### 7.2. Very Large Integers in JSON

JSON only specifies number syntax; it does not require every runtime to preserve the same precision. Some environments use IEEE-754 binary64 floats for JSON numbers, which cannot accurately represent all integers above the 53-bit safe limit.

If IDs or counters can grow very large, establish a consistent contract between client and server—for instance, storing **string IDs** or using typed integers/decimals with appropriate serializers. Avoid converting identifiers like `"00123"` into numbers, which drops leading zeros.

### 7.3. Time and Timezones

The strings:

~~~text
2026-11-14T08:00:00Z
2026-11-14T15:00:00+07:00
~~~

represent **the same instant** on the UTC timeline. However, mechanically comparing two character strings can still fail if they use different offsets, sub-second precision, or formatting.

For timestamps requiring instant comparisons, store a native timestamp type or an agreed canonical UTC format, alongside a timezone field if business logic needs the originating zone. For recurring local appointments, storing only UTC may not suffice to preserve “9:00 AM in the venue's local timezone” when schedules are recalculated.

### 7.4. Null, Missing, and Empty Strings

In a NoSQL document, three states can have distinct meanings:

~~~json
{"nickname": null}
~~~

~~~json
{}
~~~

~~~json
{"nickname": ""}
~~~

**Null** may mean “known to have none”, **missing** may mean “not provided or absent in this schema version”, while an empty string is an explicit string value. Exact semantics depend on the domain, yet they must be defined so validation, indexing, and migrations do not unintentionally conflate all three.

### 7.5. Whitespace and Input Forms

Automatic trimming can help for certain human-entered names or codes, yet it must not be applied unconditionally to free-form text, passwords, codes where spaces are valid, or binary data.

Even “whitespace” encompasses multiple Unicode code points. If policy collapses runs of whitespace into a single space, specify exactly which whitespace characters are normalized and confirm no meaningful information is lost.

## 8. Binary Data Is Not a String

**Binary data** is a byte sequence interpreted by the application according to a specific format: images, PDFs, audio files, compressed payloads, ciphertext, protobuf, or custom binary protocols.

Not every byte sequence forms a valid UTF-8 string. Attempting to decode arbitrary bytes as text can trigger errors, insert replacement characters, or corrupt data upon re-encoding.

### 8.1. Distinguish Text and Bytes

~~~text
Text:
    "Xin chào"

Encoding:
    UTF-8

Bytes:
    the byte sequence representing that text in UTF-8
~~~

Conversely, a PNG file contains binary headers and pixel data and must never be read as plain text. Even if the entire file is encoded as a Base64 string, the data remains inherently **binary**, not ordinary text.

### 8.2. Use Native Binary Types When the Database Supports Them

Depending on the product, the type may be named `blob`, `bytes`, `Binary`, or equivalent. For example:

- A CQL engine provides a `blob` type.
- A BSON document database has a dedicated binary type.
- A key–value/document service may support binary attributes.

Product item/document size limits still apply, and binary fields may carry separate restrictions. Do not assume having a binary type means you can store multi-gigabyte files inside a single record.

### 8.3. JSON Has No Native Byte-Array Type

JSON provides string, number, boolean, null, array, and object; it defines no native binary primitive. When transmitting bytes over a JSON API, an **encoding convention** is needed—most commonly Base64:

~~~json
{
  "objectId": "F-91",
  "contentType": "image/png",
  "encoding": "base64",
  "data": "iVBORw0KGgoAAAANSUhEUg..."
}
~~~

The string above only illustrates a partial payload, not a complete PNG file. The client must inspect the `encoding` field and decode it exactly once.

### 8.4. Base64 Is Neither Compression Nor Encryption

Base64 encodes every 3-byte group into 4 ASCII characters (plus optional padding). For large payloads, size increases by roughly **33%** before other overheads:

~~~text
100 binary bytes -> 4 × ceil(100 / 3) = 136 Base64 characters
~~~

Storing Base64 inside JSON and persisting that string in the database inflates document size, bandwidth, and processing cost. Base64 **provides no security encryption**: anyone with the payload can decode the original bytes trivially.

### 8.5. Java Example: Converting Properly Between String and Bytes

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Base64;

public class BinaryRoundTrip {
    public static void main(String[] args) {
        String original = "Tiếng Việt: ắ 😀";

        byte[] utf8 = original.getBytes(
            StandardCharsets.UTF_8
        );

        String base64 = Base64.getEncoder()
            .encodeToString(utf8);

        byte[] decoded = Base64.getDecoder()
            .decode(base64);

        String restored = new String(
            decoded, StandardCharsets.UTF_8
        );

        System.out.println(Arrays.equals(utf8, decoded)); // true
        System.out.println(original.equals(restored));     // true
    }
}
~~~

This example works because the initial bytes were **explicitly produced from a UTF-8 String**. For images or ciphertext, preserve raw bytes as-is; never convert them to a `String` and back without knowing an appropriate encoding.

### 8.6. Endianness and Serialization

For binary formats containing integers, floating-point numbers, or multi-field structs, both programs must also agree on **endianness, lengths, signed/unsigned semantics, version, and field layout**.

Example:

~~~text
Payload:
  version: 1 byte
  temperatureScaled: 4 bytes, signed, big-endian
  measuredAtEpochMillis: 8 bytes, signed, big-endian
~~~

This is purely a hypothetical design. If one service reads little-endian while another writes big-endian, bytes are decoded into wrong values even when zero bytes are lost in transit. Schema-versioned formats like Protobuf or Avro address part of this, yet still require contract management and version compatibility.

## 9. Store Binary Files Inline in Documents or in Object Storage?

A small avatar of a few kilobytes can be stored directly as binary in some systems if limits and workloads allow. However, larger images, videos, audio recordings, or documents usually warrant evaluating an external **object storage** service alongside the database.

### 9.1. Inline Storage

~~~json
{
  "attachmentId": "ATT-1",
  "fileName": "avatar.png",
  "contentType": "image/png",
  "byteLength": 28192,
  "binaryPayload": "<native binary field in DB>"
}
~~~

Advantages: one record holds both metadata and bytes; lifecycle management can be simpler for small objects.

Trade-offs: larger documents, read/write amplification, replication, backup, and size limits; APIs needing only metadata may suffer when co-located with large files.

### 9.2. Object Reference Storage

~~~json
{
  "attachmentId": "ATT-1",
  "ownerId": "U-42",
  "storageKey": "tenant/T-1/attachments/ATT-1",
  "contentType": "image/png",
  "byteLength": 28192,
  "sha256": "6fbf...example...3d2a",
  "status": "READY",
  "createdAt": "2026-11-14T08:00:00Z"
}
~~~

Bytes reside in object storage; the document holds metadata, ID, status, and the reference key. The `sha256` value here is only an illustrative checksum placeholder, not a real digest.

~~~mermaid
flowchart LR
    CLIENT["Client upload"] --> UP["Upload service"]
    UP --> STORE[("Object storage: bytes")]
    UP --> META[("NoSQL: attachment metadata")]
    API["Attachment read API"] --> META
    API --> AUTH["Authorization check"]
    AUTH --> STORE
~~~

New questions arise:

- How do you guarantee metadata never points to an object that failed to upload?
- If upload succeeds but writing metadata fails, how are orphaned objects cleaned up?
- When metadata is deleted, are the object and any copies/thumbnails cleaned up?
- Who has permission to read the file, and do download URLs expire?
- How are actual file size, content format, and malware checked?

### 9.3. A Stateful Upload Workflow

~~~text
1. Create Attachment metadata: status = PENDING.
2. Upload bytes to object storage under a stable objectId.
3. Verify checksum, size, and content policies.
4. Transition Attachment to READY via a safe atomic operation.
5. Reconciliation job cleans up expired PENDING records and orphaned objects.
~~~

Without a distributed transaction spanning NoSQL and object storage, the workflow needs **idempotency, durable state, retries, and controlled garbage collection**. Never claim two systems commit atomically merely because they are called within a single HTTP request.

### 9.4. Content Type Is Not Proof of a Safe File

Client-supplied MIME types or file extensions can be wrong or spoofed. When handling uploads, check magic bytes/file format, size, access permissions, malware policies, and safe download headers. A hash such as SHA-256 verifies byte integrity; a hash alone does not prove content is benign or satisfies security requirements.

## 10. Hashing, Canonical Keys, and Identifier Correctness

Some systems use normalized strings as a **partition key**, **unique key**, or input to a hash. Every version of the normalization algorithm then directly affects where data is stored and how it is queried.

### 10.1. Hash the Bytes of the Canonicalized Value

When using a string as hash input:

~~~text
input
  -> field-specific validation
  -> field-specific canonicalization
  -> encode as UTF-8
  -> hash bytes
~~~

Both services must execute the exact same steps to produce the same hash. If one service uses NFC and another uses NFD, hashes can differ even though the displayed text looks identical.

### 10.2. Hashing Does Not Replace Comparison and Uniqueness

Hashes can theoretically collide depending on algorithm and digest length. In many systems, when a hash serves as a bucket or lookup key, you still need the canonical value or an equivalent verification step to confirm the exact record. If the key is sensitive data like an email address, direct hashing does not necessarily protect against guessing over small input spaces; follow a data protection design aligned with your threat model.

### 10.3. Canonicalization Policies Must Be Versioned

Example:

~~~json
{
  "userId": "U-42",
  "usernameOriginal": "An123",
  "usernameKey": "an123",
  "usernameKeyPolicy": "username-v1"
}
~~~

When upgrading from rule v1 to v2, two previously distinct usernames may produce the same key. Silently overwriting normalized values can cause collisions, broken access control, or keys routing to different partitions.

A policy change workflow must detect and resolve collisions, migrate indexes, support dual-read/cutover if needed, and ensure all services agree on the active version.

### 10.4. Confusables Must Be Handled According to the Threat Model

Unicode contains visually similar characters across scripts. For example, Latin `a` and Cyrillic `а` can make one name look like another. NFC/NFKC is not a complete anti-spoofing defense.

For usernames, domains, tenant slugs, or security-sensitive identifiers, enforce allowed script rules, mixed-script/confusable detection, or moderation as appropriate. Do not apply such restrictions arbitrarily to valid free-form user text.

## 11. Data Contracts for Strings and Binary Data

Every important field should have an **explicit contract**:

~~~text
Field: username
Type: string
Required: true
Normalization: NFC + domain-specific case policy
Allowed characters: documented set
Maximum length: measured in code points and UTF-8 bytes
Equality: canonical usernameKey
Uniqueness: enforced at storage/conditional write boundary
Display value: preserved separately
Policy version: username-v2
~~~

For files:

~~~text
Field: attachment
Type: binary object reference
Required: optional
Maximum size: enforced by upload service
Content type: validated after upload
Checksum: SHA-256 over original bytes
Storage: object storage
Metadata status: PENDING / READY / FAILED
Retention: policy per owner/content category
Access: checked through application authorization
~~~

### 11.1. Layered Validation

Checks must be consistent across layers:

- **API boundary:** decode encoding properly, validate types and sizes, return clear errors.
- **Domain layer:** enforce business semantics and per-field canonicalization.
- **Storage layer:** enforce uniqueness/atomicity, document size limits, and supported constraints.
- **Ingestion/background jobs:** apply the same policy; prevent imports from bypassing validation.
- **Read/query layer:** normalize query inputs under the exact same policy before key lookup.

Validating only in the UI is insufficient: imports, jobs, consumers, and other services can write directly to NoSQL.

### 11.2. Step Ordering Can Change Results

A pipeline might be:

~~~text
Raw input
    |
    v
Decode UTF-8 with error checking
    |
    v
Basic field validation
    |
    v
Normalize Unicode per policy
    |
    v
Domain-specific canonicalization
    |
    v
Validate post-transform length
    |
    v
Unique/conditional write
    |
    v
Store original + canonical value
~~~

Some fields need checks **both before and after** normalization. For instance, bound request byte size first to reject oversized payloads before expensive work; after normalization, verify canonical key length and allowed characters. Exact ordering depends on the domain, yet must be specified and tested.

### 11.3. Never Silently Mutate Sensitive Data

For legal text, passwords, API keys, signatures, or digitally signed bytes, normalization can alter the value and break verification. Apply transformations only when the contract permits them; otherwise validate and reject invalid inputs rather than silently modifying them.

## 12. Java Example: Normalization, Byte Measurement, and Binary Handling

The Java snippet below illustrates a simple key-derivation helper following a **defined policy**, not a universal normalizer for all data types.

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;

public final class UserKeyPolicy {
    private static final int MAX_KEY_BYTES = 128;

    private UserKeyPolicy() {}

    public static String canonicalize(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("username is required");
        }

        String nfc = Normalizer.normalize(
            raw, Normalizer.Form.NFC
        );
        String canonical = nfc.toLowerCase(Locale.ROOT);

        if (canonical.isEmpty()) {
            throw new IllegalArgumentException("username is empty");
        }

        int bytes = canonical.getBytes(
            StandardCharsets.UTF_8
        ).length;

        if (bytes > MAX_KEY_BYTES) {
            throw new IllegalArgumentException(
                "username key exceeds byte limit"
            );
        }

        return canonical;
    }
}
~~~

This function intentionally **does not trim, accent-fold, or restrict character sets** to emphasize that every such step must come from explicit policy. If the product forbids whitespace or control characters, add specific validation. If full Unicode case folding is needed, use an appropriate library/algorithm rather than treating `Locale.ROOT` lowercasing as equivalent to case folding for every language.

### 12.1. String Measurements

~~~java
import java.nio.charset.StandardCharsets;

public class StringMeasurements {
    public static void main(String[] args) {
        String s = "ắ😀";

        int utf16Units = s.length();
        int codePoints = s.codePointCount(0, s.length());
        int utf8Bytes = s.getBytes(
            StandardCharsets.UTF_8
        ).length;

        System.out.println("UTF-16 units: " + utf16Units);
        System.out.println("Code points: " + codePoints);
        System.out.println("UTF-8 bytes: " + utf8Bytes);
    }
}
~~~

For the two illustrative code points, the measurements are **3 UTF-16 units**, **2 code points**, and **7 UTF-8 bytes**. These counts do not necessarily equal the grapheme cluster count for more complex strings.

### 12.2. Binary Encoding Preserves Original Bytes

~~~java
import java.util.Base64;
import java.util.Arrays;

public class BytePayload {
    public static void main(String[] args) {
        byte[] data = new byte[] {
            (byte) 0x00, (byte) 0xFF, (byte) 0x10
        };

        String encoded = Base64.getEncoder()
            .encodeToString(data);

        byte[] decoded = Base64.getDecoder()
            .decode(encoded);

        System.out.println(encoded);
        System.out.println(Arrays.equals(data, decoded)); // true
    }
}
~~~

This binary example intentionally includes byte `0xFF`, which cannot be decoded standalone as valid UTF-8. Never pass arbitrary bytes through a `String` using a guessed encoding.

## 13. Case Study: User Accounts, Lookup, and Avatars

Suppose an application requires:

- Users choose a display name with Vietnamese diacritics.
- Usernames are used for login, case-insensitive per product policy.
- Display names are searchable with or without accents.
- Each user has a replaceable avatar.
- Legacy data is imported from an older system.
- Multiple requests can concurrently try to register the same username.

### 13.1. Proposed Data Model

~~~json
{
  "userId": "U-42",
  "usernameDisplay": "An123",
  "usernameKey": "an123",
  "usernameKeyVersion": 1,
  "displayName": "Nguyễn An",
  "displayNameNfc": "Nguyễn An",
  "avatarAttachmentId": "ATT-91",
  "createdAt": "2026-11-14T08:00:00Z",
  "schemaVersion": 2
}
~~~

Each field serves a distinct purpose:

- `userId` is the stable identifier, independent of display name.
- `usernameKey` serves exact lookup and uniqueness.
- `displayName` serves display using accepted user text.
- `displayNameNfc` holds the normalized form if policy requires it.
- Accent-insensitive search uses a dedicated search index rather than altering the display value.
- `avatarAttachmentId` references file metadata rather than embedding raw bytes inside `User`.

### 13.2. Username Registration

~~~text
Client submits username
  -> validate format, length, and policy
  -> derive usernameKey
  -> create User and enforce unique usernameKey
     via appropriate transaction/conditional write
  -> return userId
~~~

When two concurrent requests send `"AN123"` and `"an123"`, both must normalize under the same policy. Uniqueness enforcement must sit at the storage boundary, not rely on a separate “check if username exists” query beforehand.

### 13.3. Display Name Search

A user searching `"Nguyen An"` may expect to find `"Nguyễn An"`, yet the profile screen must still display the original accented name.

You can use:

~~~text
displayName
  -> Unicode normalization
  -> tokenizer
  -> lowercase
  -> accent folding (if permitted)
  -> search index tokens
~~~

Do not use this search key to determine user uniqueness if username policy differs. **Fuzzy/search matching** and **identity equality** are two separate checks.

### 13.4. Avatar

`User` stores only `attachmentId`. Attachment metadata stores validated content type, byte length, checksum, storage key, and `READY` status. Bytes live in object storage with access control and a replace/delete workflow.

Replacing an avatar can upload a new object, update the reference on `User`, and enqueue the old object for cleanup. If metadata writes or object storage fail partway, statuses and reconciliation jobs prevent orphaned files or broken references.

### 13.5. Design Outcome

We cleanly separate:

1. Display value preserving the user's language.
2. Stable username key for lookups and uniqueness enforcement.
3. Search index tuned for matching without mutating identity.
4. Binary avatar with its own lifecycle and limits.

This illustrates how **data types, normalization, access patterns, and data invariants** must be designed together.

## 14. Migrating Legacy Data When Normalization Rules Change

Changing normalization on a field used as a key/index is a **data migration**, not just editing a Java function.

Suppose the system previously stored raw usernames with case-sensitive comparison, and now requires case-insensitive usernames. Two accounts `"An123"` and `"an123"` were previously distinct, yet now map to the same canonical key.

### Step 1: Lock Down the New Policy

Document the Unicode normalization form, case policy, character set, byte limit, tenant uniqueness scope, policy version, and invalid-input behavior.

### Step 2: Measure Current Data Distribution

Inventory records by schema/field type, identify invalid strings, binary data mistakenly stored as text, missing fields, and Unicode variants. Do not blindly mutate them immediately, as that could alter user identities.

### Step 3: Compute New Keys and Detect Collisions

For each record, compute the v2 key and group records sharing the same canonical key. Colliding groups must be resolved via business/ownership workflows rather than letting one record overwrite another.

### Step 4: Prepare New Indexes and Write Paths

Create a `usernameKeyV2` field or a new table/index, ensuring all new writers use the same policy. If migrating under live traffic, prevent new writes from colliding with unbackfilled legacy records.

### Step 5: Idempotent Backfill

Recompute keys in batches with progress tracking and retry handling. Do not overwrite display names or original data when the task only needs a new normalized key.

### Step 6: Reconcile and Cut Over

Verify record counts, resolved collisions, lookup hit rates, Unicode diacritic edge cases, and query/index differences. Cut over reads and writes once both recent and legacy data are handled properly.

### Step 7: Clean Up Legacy Fields and Indexes

Remove old artifacts only after all services no longer rely on the old policy, a suitable rollback plan exists, and retention allows it. Record the canonicalization algorithm version in code and operational runbooks.

~~~mermaid
flowchart TD
    OLD["Stored values v1"] --> CALC["Compute canonical values v2"]
    CALC --> COLL{"Collision?"}
    COLL -->|Yes| RESOLVE["Resolve per business rules"]
    COLL -->|No| INDEX["Populate v2 index"]
    RESOLVE --> INDEX
    INDEX --> CHECK["Reconcile + shadow reads"]
    CHECK --> CUT["Cut over readers and writers"]
~~~

## 15. Observability and Operations

Representation and normalization bugs often accumulate silently for years before causing failures. Monitor:

| Metric or alert | Purpose |
|---|---|
| UTF-8 decode error rate | Detect sources sending invalid bytes |
| Records with contract type mismatches | Detect schema drift |
| String size in bytes p95/p99/max | Prevent exceeding key, item, or document limits |
| Canonical-key collision count | Evaluate policy changes and duplicate data |
| Unique/conditional write failure rate | Detect concurrency and conflicting inputs |
| Lookup misses across normalization variants | Detect apps using inconsistent policies |
| Base64 / inline binary sizes | Catch document bloat and bandwidth spikes |
| Expired PENDING/FAILED uploads | Clean up orphaned objects and incomplete metadata |
| Checksum / content-type validation errors | Catch corrupted or invalid file formats |
| Search index lag and mismatch | Track divergence between primary store and projections |

In multi-region or polyglot setups, ensure services run compatible canonicalization algorithms. A Java service and a Node.js service may differ in library versions or Unicode/collation behavior.

### 15.1. Do Not Log Sensitive Data Just for Debugging

When investigating a “username looks identical but cannot be found” bug, you may need to print code points, byte lengths, or a trace ID. Never log passwords, tokens, private images, or full emails/phone numbers at unredacted debug levels.

Follow access controls, masking, and log retention policies. Diagnostic encoding data can itself contain personal information.

## 16. Common Pitfalls

### “`String.length()` Is the Number of Visible Characters”

In Java, it returns UTF-16 code units. Emojis can require surrogate pairs; one grapheme can contain multiple code points. If enforcing byte limits, measure bytes after encoding.

### “If Two Strings Look Identical, the Database Key Will Definitely Match”

Unicode permits multiple canonically equivalent code point sequences. When keys use byte/string equality, lookups can fail without consistent normalization.

### “NFC Also Performs Lowercasing and Accent Removal”

NFC handles canonical representation, not accent removal or case-insensitive matching. Design separate steps per purpose.

### “NFKC Is Always Better Than NFC”

NFKC applies compatibility mappings that can erase distinctions the business needs to preserve. Use it only when policy explicitly permits it.

### “Every String Field Should Be Trimmed and Lowercased”

Passwords, legal content, case-sensitive identifiers, and digitally signed payloads can be corrupted by unintended mutation. Normalize per field.

### “Normalizing Only on Write Is Enough”

If query inputs do not apply the same policy, exact lookups can still fail. Every writer, reader, importer, and consumer must follow the same contract.

### “Once Normalized, a Unique Constraint Is Unnecessary”

Two requests can concurrently check the same canonical key and both write. Uniqueness must be enforced at the storage/concurrency boundary.

### “Base64 Makes Files Smaller and More Secure”

Base64 inflates size by roughly one-third and can be decoded trivially. It is neither compression nor encryption.

### “Any Arbitrary Bytes Can Round-Trip Through a String”

Binary data is not guaranteed to be valid UTF-8. Guessing an encoding loses information, especially on bytes like `0xFF`.

### “If Binary Type Exists, Embed Whole Videos in Documents”

Item/document size limits, replication, query cost, and backups make this unsuitable. Large files generally belong in object storage with reference metadata.

### “Client-Sent Content-Type Proves the File Is an Image”

MIME types and file extensions can be forged. Validate format, size, permissions, checksums, and security policies.

### “Changing a Normalize Function Does Not Affect the Schema”

When normalized values serve as keys, unique indexes, or hashes, changing the policy can introduce collisions, shift access paths, and impact existing records. Versioned migration and reconciliation are required.

## 17. Data Type and Normalization Design Checklist

Before adding a string or binary field to NoSQL:

1. **Define meaning:** is this display text, identifier, search key, money, timestamp, or raw bytes?
2. **Choose type and encoding:** native string/binary/decimal/timestamp or API representation; standardize on UTF-8 for text exchange.
3. **Define normalization:** NFC/NFKC, case policy, whitespace, accent folding only when genuinely needed.
4. **Separate original and canonical:** when content must be preserved, store the original and derived field separately.
5. **Choose comparison semantics:** exact equality, collation, or full-text search; specify locale and version.
6. **Design keys/indexes:** canonical values must be computed identically across all read/write paths; uniqueness must be atomic.
7. **Set bounds:** byte length, code points/graphemes if UX-relevant, binary size, document and request limits.
8. **Normalize other value types:** money, large integers, timestamps, missing/null, codes with leading zeros.
9. **Design byte storage:** inline binary vs. object storage, metadata, checksums, permissions, and retention.
10. **Plan migrations:** schema/policy versions, backfill, collisions, cutover, and rollback.
11. **Test internationalization and edge cases:** Vietnamese diacritics, decomposed strings, emojis, mixed scripts, empty/missing, invalid binary.
12. **Monitor:** encoding errors, mistyped records, sizes, collisions, lookup misses, and orphaned uploads.

## 18. Practice Exercises

### Exercise 1 — Unicode and Length

Given three values:

~~~text
"A"
"é" (U+00E9)
"e" + U+0301
~~~

Tasks:

1. Compare the code point counts and UTF-8 byte lengths.
2. Explain why the two forms of `é` may not match under byte comparison.
3. Write a Java function applying NFC normalization before comparison.
4. Explain why NFC does not solve all confusables.

### Exercise 2 — Case-Insensitive Usernames

A system has two legacy accounts `"AN123"` and `"an123"`; the new version requires case-insensitive usernames.

Design the canonical key, uniqueness index, collision detection during migration, and remediation workflow for affected users.

### Exercise 3 — Vietnamese Search

A locations screen must match `"Hà Nội"` when the user types `"Ha Noi"`, while preserving the display text and keeping technical identifiers distinct.

Design the original field, search analyzer pipeline, and criteria for when accent folding is permitted. Why should search keys not serve as unique IDs?

### Exercise 4 — Base64 File Size

An image file is 3,000,000 bytes. An API proposes embedding it directly as Base64 inside a JSON document.

Estimate the Base64 character count, analyze the overhead and document limits, and propose an appropriate object storage + metadata model.

### Exercise 5 — Binary Round-Trip

Given a byte array containing `0x00`, `0xFF`, `0x10`. Write Java code to encode to Base64, decode back to bytes, and verify with `Arrays.equals`. Explain why you should not construct a UTF-8 `String` directly from those three bytes.

### Exercise 6 — Schema Drift

A collection contains `amount` stored as both string and number, `createdAt` sometimes with `Z` and sometimes with offsets, and `postalCode` occasionally cast to a number.

Design a new data contract, identify which data cannot be automatically recovered if leading zeros were lost, and propose a safe backfill plan.

### Exercise 7 — Unicode in Partition Keys

One service applies NFC before hashing a username, while another uses raw UTF-8. A user's name includes characters with combining marks.

Analyze why records may be written and read under different keys, how to detect and migrate them, and why policy changes require coordinated rollout across services.

### Exercise 8 — Uploads Without a Shared Transaction

An API uploads a file to object storage and then writes metadata to NoSQL. The upload succeeds, yet writing metadata fails.

Propose `PENDING`/`READY` statuses, idempotent retries, checksums, authorization checks, and an orphan-object cleanup job. If an account is deleted, which data must be inventoried to satisfy retention?

### Exercise 9 — Collation and Pagination

An API sorts user names using a Vietnamese locale and paginates 20 results per cursor. A collation library upgrade changes the sort order of some names.

Explain the risks to existing cursors, indexes, and displayed results. Propose how to version sort policies and use a stable tie-breaker.

---

**Conclusion:** Strings, Unicode, and binary data are more than storage type choices. They determine **whether values compare equal, whether keys look up accurately, whether indexes behave consistently, and whether data stays intact across system boundaries**. Solid NoSQL design distinguishes bytes, code points, and graphemes; chooses per-field normalization; preserves original values when needed; enforces identical canonicalization policies across all read/write paths; and never confuses Base64 with native binary storage or security. Treating these rules as part of the schema and versioning them alongside migrations prevents silent, costly data corruption.
