# Key Byte-Length Limits and Unicode Data in Spring Data Couchbase

## 1. Why Must Document Keys Be Measured in Bytes?

In Couchbase, a **document ID (document key)** uniquely identifies a document within a **collection**. Key-value (KV) operations such as `get`, `insert`, `replace`, and `remove` require the exact document ID and the exact collection. Spring Data Couchbase maps this key through the `@Id` property; repositories can read with `findById(id)` when the application already knows the ID.

A constraint that must be checked before saving is: **a Couchbase document ID must not exceed 250 bytes**. The unit here is **bytes in UTF-8 encoding**, not visible character count, Unicode code point count, or Java's `String.length()`.

For example, a multi-tenant training application has keys:

```text
course::acme::JAVA-101
course::acme::lập-trình-java
course::acme::khóa-học-🎓
```

All of these IDs can be represented in Unicode, yet Vietnamese diacritics and emojis typically take more bytes than ASCII characters. A key that looks short can still exceed the limit if it contains many Unicode characters, has a long prefix, or has gone through encoding.

**Lesson goal:** measure length accurately, choose a consistent Unicode policy, prevent collisions caused by normalization or key assembly, and implement checks right at the Spring Data Couchbase access layer.

## 2. Distinguishing Visible Characters, Code Points, UTF-16, and UTF-8

Java stores `String` values as **UTF-16 code units**. `String.length()` returns the number of UTF-16 code units, not the number of Unicode code points and certainly not the UTF-8 byte size of the document ID.

To avoid confusion, distinguish four measurements:

| Concept | Meaning | How to check in Java |
| --- | --- | --- |
| User-perceived character (*grapheme cluster*) | A display unit that may span multiple code points | Requires an appropriate Unicode segmentation library/algorithm |
| Unicode code point | A Unicode scalar/code value such as U+00E9 or U+1F600 | `s.codePointCount(0, s.length())` |
| UTF-16 code unit | Unit of a Java `String` | `s.length()` |
| UTF-8 bytes | Encoded string size in UTF-8 | `s.getBytes(StandardCharsets.UTF_8).length` |

A few illustrative examples:

| String | UTF-16 code units | Code points | UTF-8 bytes | Explanation |
| --- | ---: | ---: | ---: | --- |
| `A` | 1 | 1 | 1 | ASCII |
| `é` (U+00E9) | 1 | 1 | 2 | Precomposed character |
| `e` + U+0301 | 2 | 2 | 3 | Letter `e` plus combining accent |
| `ắ` (U+1EAF) | 1 | 1 | 3 | Precomposed Vietnamese letter |
| `a` + U+0306 + U+0301 | 3 | 3 | 5 | Decomposed spelling of `ắ` |
| `😀` (U+1F600) | 2 | 1 | 4 | Non-BMP emoji using a UTF-16 surrogate pair |

Two representations of `é` can look identical, yet Java and Couchbase can receive **different byte sequences** if the application does not normalize consistently. Likewise, `ắ` can be represented as a single code point U+1EAF or in decomposed form as **`a` + breve (U+0306) + acute (U+0301)**. Inspect code points and normalization forms rather than comparing visually.

### 2.1. A Java Program to Observe Byte Counts

```java
import java.nio.charset.StandardCharsets;

public class UnicodeLengthDemo {
    public static void main(String[] args) {
        report("A");
        report("\u00E9");       // precomposed é, NFC
        report("e\u0301");      // e + combining acute accent
        report("\u1EAF");       // precomposed ắ
        report("a\u0306\u0301"); // a + breve + acute
        report("\uD83D\uDE00"); // 😀, a code point outside the BMP
    }

    private static void report(String s) {
        System.out.printf(
            "UTF16=%d, codePoints=%d, UTF8Bytes=%d%n",
            s.length(),
            s.codePointCount(0, s.length()),
            s.getBytes(StandardCharsets.UTF_8).length
        );
    }
}
```

In practice, how an emoji or accented letter renders can depend on fonts and renderers. **Only the UTF-8 byte count of the final document ID** is the quantity compared against the 250-byte limit.

### 2.2. 250-Byte Boundary Example

```java
import java.nio.charset.StandardCharsets;

String a = "\u00E9".repeat(125);
String b = "\u00E9".repeat(126);

System.out.println(a.length()); // 125 UTF-16 code units
System.out.println(a.getBytes(StandardCharsets.UTF_8).length); // 250
System.out.println(b.getBytes(StandardCharsets.UTF_8).length); // 252
```

String `a` hits exactly 250 bytes if **the entire string is used as the ID**. But adding the prefix `course::acme::` pushes the total past the limit. Never check only the business component and forget the namespace or delimiters.

## 3. Calculating the Byte Budget for the Full Composite Key

A key may consist of components:

```text
<type>::<tenant>::<stable-id>
```

If all segments are ASCII, the size is simply the sum of bytes of each component and delimiter. For example:

```text
order::acme::<uuid>
     ^^    ^^
```

- `order`: 5 bytes.
- Two `::` delimiters: 4 bytes.
- `acme`: 4 bytes.
- Standard UUID in string form: 36 bytes.
- **Total: 49 bytes** for `order::acme::<uuid>` when the UUID is 36 ASCII characters.

Thus, the fixed part `order::acme::` takes **13 bytes**, leaving at most **237 bytes** for the dynamic ID segment if no other components exist.

An easy formula to apply:

```text
totalKeyBytes = UTF8_BYTES(prefixes + delimiters + encodedComponents + suffixes)

totalKeyBytes <= 250
```

The crucial point is to **measure after all transformations**: Unicode normalization, escaping, encoding, and inserting prefixes, suffixes, and delimiters.

### 3.1. Emojis Expose Bugs in `String.length()` Checks

```java
import java.nio.charset.StandardCharsets;

String prefix = "order::acme::"; // 13 bytes
String emoji = "\uD83D\uDE00";   // 😀, 4 UTF-8 bytes

String fits = prefix + emoji.repeat(59);     // 13 + 59*4 = 249 bytes
String tooLong = prefix + emoji.repeat(60);  // 13 + 60*4 = 253 bytes

System.out.println(fits.getBytes(StandardCharsets.UTF_8).length);    // 249
System.out.println(tooLong.getBytes(StandardCharsets.UTF_8).length); // 253
```

Both strings have fewer than 250 UTF-16 code units. A function that checks only `key.length() <= 250` will mistakenly accept the invalid `tooLong` string.

### 3.2. Encoding Makes the ID Segment Longer

If the application encodes a Unicode component into URL-safe Base64 to avoid delimiter characters, the encoded ID size can be **larger** than the original UTF-8 bytes. Base64 typically requires roughly four ASCII characters per three input bytes, depending on remainder bytes and whether `=` padding is included.

Consequently, you cannot allocate a 237-byte budget to **raw input** and assume Base64 still fits the limit; you must measure **the final ID string**. If ASCII-only keys are required, URI encoding or other escaping schemes carry similar expansion overhead that must be accounted for.

## 4. Unicode Normalization: Visually Identical Strings Can Differ in Bytes

Unicode allows several characters to be represented in more than one way. For instance:

```text
café          // precomposed é: U+00E9
cafe + ◌́     // character e and combining acute accent: U+0065 U+0301
```

In Java:

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

String composed = "caf\u00E9";
String decomposed = "cafe\u0301";

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.getBytes(StandardCharsets.UTF_8).length);   // 5
System.out.println(decomposed.getBytes(StandardCharsets.UTF_8).length); // 6

String normalized = Normalizer.normalize(decomposed, Normalizer.Form.NFC);
System.out.println(composed.equals(normalized)); // true
```

Without a normalization policy, an application can store two documents under two different IDs while users see the exact same name. Couchbase should not be assumed to automatically normalize Unicode components the way your application expects.

### 4.1. NFC and NFD

- **NFC** (*Normalization Form C*): prefers canonically composed representations where possible.
- **NFD** (*Normalization Form D*): canonically decomposes into base characters and combining marks.

Both are **canonically equivalent** Unicode forms, yet their resulting byte sequences differ. Choose **one policy** and apply it at every point where document keys are created, read, updated, or deleted.

For example, if the business domain treats both forms of `café` as the same code, NFC normalization is a suitable choice. If identifiers come from an external system where **exact byte-for-byte identity** defines identity, never normalize without agreement: transforming bytes could erase distinctions that the source system considers different IDs.

### 4.2. Be Careful with NFKC and Case Folding

**NFKC** is compatibility normalization: it converts compatibility characters into canonical forms, altering more inputs than NFC. Applying NFKC, lowercasing, stripping accents, or stripping whitespace can merge two codes that were originally distinct.

For example:

```text
SKU-A   and   sku-a
a-b     and   ab
```

Do not assume these pairs are equivalent. If business rules require case-insensitive matching, publish an explicit canonicalization rule and check for data conflicts before applying it; if codes are case-sensitive, preserve case.

**A good policy is versioned and testable**, not silent "cleanup" steps that can introduce collisions.

### 4.3. Visually Similar Characters Are Not Necessarily Unicode Equivalent

Some characters from different scripts look identical or nearly identical. NFC/NFD **does not** collapse all lookalike characters into one value. If identifiers allow multiple scripts, define strict input acceptance rules and check for spoofing/confusables when needed; never rely on "looking the same" as a uniqueness constraint.

## 5. Choosing How to Represent Unicode in Keys

Three options are common depending on data sources and access needs.

| Option | Example | Advantages | Risks or trade-offs |
| --- | --- | --- | --- |
| **Stable ASCII ID** | `course::acme::<uuid>` | Easy to size, few Unicode issues | Finding by display name/code requires a query or lookup mapping |
| **Direct Unicode** | `course::acme::lập-trình` | Readable in logs | Must normalize, escape delimiters, and check bytes |
| **Encoded Unicode component** | `course::acme::<base64url(UTF8(NFC(code)))>` | Unambiguous delimiters with a clear rule | Increases length, harder to read, Base64 does not hide sensitive data |

For **personal data** such as emails, phone numbers, or people's names, prefer a stable technical ID instead of embedding it directly into the key. Base64 is merely reversible representation encoding, **not security encryption**; sensitive data can still be recovered from logs or URLs.

### 5.1. How Do Delimiters and Unicode Interact?

Suppose `::` is the delimiter, yet a business component also contains `::`:

```text
["course", "acme::school", "JAVA-101"]
["course", "acme", "school::JAVA-101"]
```

With direct string concatenation, both yield:

```text
course::acme::school::JAVA-101
```

This is a **formatting collision**, regardless of how many bytes Unicode takes. It can be solved by:

1. Allowing only internal identifiers from a character set that excludes `:`.
2. Or encoding each component with a one-to-one mapping before joining.
3. Or using an explicit length-prefixed format for every component and a matching parser.

Using *unpadded* URL-safe Base64 for each component yields only alphanumeric characters, `-`, and `_`; `:` will never appear inside an encoded component. However, every component must be encoded consistently, and the complete key must still pass the byte check.

## 6. Writing a Strict UTF-8 Check in Java

For IDs already verified as valid Unicode, the common measurement is:

```java
int bytes = key.getBytes(StandardCharsets.UTF_8).length;
```

However, in Java, a `String` can technically hold **unpaired surrogates**. `String.getBytes(StandardCharsets.UTF_8)` can silently substitute replacement bytes during encoding. If you need an ID contract that never silently collapses invalid sequences into the same byte array, use `CharsetEncoder` in **REPORT** mode:

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class Utf8KeyLengths {
    public static final int MAX_DOCUMENT_KEY_BYTES = 250;

    private Utf8KeyLengths() {}

    public static byte[] encodeStrict(String value) {
        if (value == null) {
            throw new IllegalArgumentException("Document ID must not be null");
        }

        try {
            ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(value));

            byte[] bytes = new byte[encoded.remaining()];
            encoded.get(bytes);
            return bytes;
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException(
                "Document ID contains an invalid Unicode sequence", ex);
        }
    }

    public static String requireValidDocumentKey(String key) {
        int bytes = encodeStrict(key).length;

        if (bytes == 0) {
            throw new IllegalArgumentException(
                "Document ID must not be empty");
        }
        if (bytes > MAX_DOCUMENT_KEY_BYTES) {
            throw new IllegalArgumentException(
                "Document ID is " + bytes + " bytes, exceeding the 250-byte limit");
        }
        return key;
    }
}
```

This class measures **UTF-8 bytes** accurately and fails fast if a string cannot be encoded cleanly. This is the technical validation layer; the application must still enforce business semantics, allowed character sets, tenant authorization, delimiters, normalization form, and uniqueness.

A document key of exactly **250 bytes** is within the limit; **251 bytes** is invalid. Do not artificially lower the cap to 250 *characters* and never truncate long IDs.

## 7. A Unicode KeyFactory for Spring Data Couchbase

Build a factory with an explicit contract:

- `kind` is fixed to `course`.
- `tenantId` is a normalized internal ASCII ID already authorized before the call.
- `courseCode` may contain Vietnamese diacritics or emojis and is defined by the application as **NFC business-equivalent**.
- Each `courseCode` is converted strictly to UTF-8, then encoded as *unpadded* URL-safe Base64 to avoid delimiters.
- The entire key is checked against the byte limit after assembly.

```java
import java.text.Normalizer;
import java.util.Base64;
import java.util.Objects;
import java.util.regex.Pattern;

public final class CourseDocumentKeys {
    private static final Pattern TENANT =
        Pattern.compile("[a-z0-9][a-z0-9-]{0,39}");

    private CourseDocumentKeys() {}

    public static String byCode(String authorizedTenantId,
                                String courseCode) {
        Objects.requireNonNull(authorizedTenantId, "tenantId");
        Objects.requireNonNull(courseCode, "courseCode");

        if (!TENANT.matcher(authorizedTenantId).matches()) {
            throw new IllegalArgumentException(
                "tenantId is unnormalized or invalid");
        }
        if (courseCode.isBlank()) {
            throw new IllegalArgumentException("courseCode must not be blank");
        }
        if (courseCode.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException(
                "courseCode must not contain control characters");
        }

        // Illustrative business policy: canonically equivalent forms share the same key.
        String canonical = Normalizer.normalize(
            courseCode, Normalizer.Form.NFC);

        byte[] payload = Utf8KeyLengths.encodeStrict(canonical);
        String safeComponent = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(payload);

        String documentId =
            "course::" + authorizedTenantId + "::" + safeComponent;

        return Utf8KeyLengths.requireValidDocumentKey(documentId);
    }
}
```

The checks here **illustrate one concrete policy**. Do not automatically NFC-normalize every external code if the source system requires preserving exact input strings. If a course code can change, use an immutable UUID for the course ID and keep `courseCode` as a queryable attribute.

For identical inputs after canonicalization, the factory always returns the same string. For example:

```java
String first = CourseDocumentKeys.byCode("acme", "caf\u00E9");
String second = CourseDocumentKeys.byCode("acme", "cafe\u0301");

System.out.println(first.equals(second)); // true under NFC policy
System.out.println(first); // course::acme::Y2Fmw6k
```

**Why the same ID?** The application **deliberately declared** both Unicode forms to be the same business code via NFC normalization. This is an identity decision; before adopting it on existing data, check whether two distinct raw strings were ever used for **two different entities**.

### 7.1. Checking Before vs. After Encoding

Do not measure only:

```java
int rawBytes = Utf8KeyLengths.encodeStrict(courseCode).length;
```

because prefixes and Base64 can make the final ID longer. In `CourseDocumentKeys`, `requireValidDocumentKey(documentId)` runs **after** normalization, encoding, and assembling all components. That is the right place for the check.

If your domain uses raw Unicode IDs instead of Base64, you must still validate after joining delimiters while rejecting or escaping delimiters so no two component tuples produce the same key.

### 7.2. When Should You Use Direct Unicode?

If business codes come from a small, normalized character set with tight length bounds, a readable key like `course::acme::lập-trình` can be convenient. However, it requires:

- An explicit allowlist of permitted characters.
- A unified NFC/NFD policy if normalization is chosen.
- Unambiguous delimiter rules.
- Byte checks after adding all prefixes and suffixes.
- A migration plan if the policy changes later.

In systems receiving codes from many uncontrolled sources, a surrogate ID is usually simpler in the long run.

## 8. Entity Mapping and Repositories in Spring Data Couchbase

When a custom Unicode encoding step is needed, the easiest approach to control is **assigning the document ID explicitly** from the factory rather than expecting `@GeneratedValue(USE_ATTRIBUTES)` to apply your application's normalization/Base64 pipeline automatically.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class CourseDocument {
    @Id
    private String id;

    private String tenantId;
    private String courseCode;
    private String normalizedCourseCode;
    private String displayName;

    @Version
    private Long version;

    protected CourseDocument() {}

    public CourseDocument(String id,
                          String tenantId,
                          String courseCode,
                          String normalizedCourseCode,
                          String displayName) {
        this.id = id;
        this.tenantId = tenantId;
        this.courseCode = courseCode;
        this.normalizedCourseCode = normalizedCourseCode;
        this.displayName = displayName;
    }

    public String getId() { return id; }
}
```

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseRepository
        extends CouchbaseRepository<CourseDocument, String> {
}
```

A service can construct the key before saving:

```java
import java.text.Normalizer;
import java.util.Optional;

public final class CourseService {
    private final CourseRepository repository;

    public CourseService(CourseRepository repository) {
        this.repository = repository;
    }

    public CourseDocument prepareNewCourse(
            String authorizedTenantId,
            String courseCode,
            String displayName) {

        String key = CourseDocumentKeys.byCode(
            authorizedTenantId, courseCode);
        String canonical = Normalizer.normalize(
            courseCode, Normalizer.Form.NFC);

        return new CourseDocument(
            key, authorizedTenantId, courseCode, canonical, displayName);
    }

    public Optional<CourseDocument> findByCode(
            String authorizedTenantId,
            String courseCode) {

        String key = CourseDocumentKeys.byCode(
            authorizedTenantId, courseCode);
        return repository.findById(key);
    }
}
```

The service uses `prepareNewCourse` to illustrate the **ID construction phase**. When actually persisting a new document, the application must also choose the right write semantics; `repository.save(...)` should not be assumed to prevent duplicate creation in all situations.

Note that `normalizedCourseCode` in the body can support lookup/reporting; on writes or updates, ensure it is computed with the **exact same NFC policy** as the key. If `courseCode` is the immutable identifier, do not mutate it in the body while keeping the old key. If business rules allow changing the code, pick a surrogate ID or design a migration.

### 8.1. What About `@GeneratedValue(USE_ATTRIBUTES)`?

Spring Data Couchbase can concatenate fields annotated with `@IdPrefix`, `@IdAttribute`, and `@IdSuffix` when using `@GeneratedValue(strategy = GenerationStrategy.USE_ATTRIBUTES)`. For example:

```java
@Id
@GeneratedValue(strategy = GenerationStrategy.USE_ATTRIBUTES,
                delimiter = "::")
private String id;

@IdPrefix(order = 0)
private String kind = "course";

@IdAttribute(order = 0)
private String tenantId;

@IdAttribute(order = 1)
private String courseCode;
```

This works well when the key policy is expressed directly by the framework's components and delimiter. **Do not assume** the framework performs the same Unicode normalization, escaping, or URL-safe Base64 encoding as a custom factory. If writes use annotations while reads use an encoded factory, run integration tests against your real Spring Data Couchbase version; ideally choose one unified contract and verify writes and reads match.

Even when using annotations, you still need to check the **final ID size in UTF-8** before sending it to Couchbase. Never assume short individual fields guarantee the total fits.

## 9. When a Key Is Too Long: How Should You Handle It?

If the final ID exceeds 250 bytes, several options exist:

| Option | When to use | Notes |
| --- | --- | --- |
| Bound input length | Business codes are allowed to be short by contract | Bound in **bytes after full encoding**, verify error messages |
| Use UUID / surrogate ID | Names or external codes can be long or volatile | Store the external code in the body for queries |
| Use a stable token / digest | Must derive a deterministic key from long input | Choose algorithm, size, namespace, collision handling, and security bounds |
| Redesign the identity segment | Overly long prefix or unnecessary attributes | Never drop tenant/type if doing so breaks uniqueness |

**Never truncate** a document key to 250 bytes. For example, two names starting with the same long prefix and differing only at the end would collapse into the exact same key after truncation.

If using a digest such as SHA-256 encoded as hex/Base64url, keep in mind:

- A digest is a **derived value**, not reversible encryption.
- Theoretically collision probability still exists; the design must choose an adequate digest size and detect business-level conflicts.
- For emails or guessable inputs, an unkeyed hash **does not protect confidentiality**; HMAC with a secret key and a clear key-rotation policy may be needed.
- Always store the original/canonical code in the body to verify whether the ID truly belongs to the same entity.
- Never change the hash algorithm or digest length casually, as changing ID outputs requires migrating data.

### 9.1. Why Shouldn't You Rely Solely on Server Errors?

If a request reaches Couchbase only to be rejected for an oversized ID, error handling depends on SDK exceptions, logs, and retry loops. Checking early in the service layer produces meaningful input errors, simplifies boundary testing, and avoids retrying operations that can never succeed.

Client/application validation does not eliminate the need for SDK error handling or write-time concurrency control. Each layer has its own responsibility.

## 10. Byte-Level Uniqueness, Idempotency, and Concurrent Writes

The same logical Unicode key can become multiple document IDs if two code paths apply different policies:

```text
Writer A: key from "café" in NFC form
Writer B: key from "cafe\u0301" in NFD form
```

If they produce two different byte keys, `insert` for both can succeed inside the same collection. That creates a **business duplicate** without violating physical document ID uniqueness.

Conversely, if two distinct inputs are collapsed into the same key by overly aggressive canonicalization, they can unexpectedly **contend** on the same document.

Preventive steps:

1. Define the canonicalization policy based on business identity semantics.
2. Build keys through **one shared factory** across every read/write path.
3. Validate structure, byte length, and ambiguity before calling Couchbase.
4. Use `insert-if-absent` for create-new actions when overwrites are forbidden.
5. When `DocumentExistsException` occurs, distinguish a retry of the same request from two different entities contending on the same ID.

Example with the Couchbase Java SDK:

```java
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public void createCourseIfAbsent(Collection collection,
                                 String authorizedTenantId,
                                 String courseCode) {
    String id = CourseDocumentKeys.byCode(
        authorizedTenantId, courseCode);

    JsonObject body = JsonObject.create()
        .put("tenantId", authorizedTenantId)
        .put("courseCode", courseCode);

    try {
        collection.insert(id, body);
    } catch (DocumentExistsException ex) {
        throw new IllegalStateException(
            "A course with this code already exists", ex);
    }
}
```

This is a **standalone SDK example** illustrating `insert`. When mixing the SDK with Spring Data, keep body/metadata compatible with repository mapping; do not assume minimal JSON written via the SDK maps cleanly across all Spring Data configurations.

Also note: if a retried request generates a **new** UUID each time, different IDs allow both `insert` calls to succeed. Idempotency therefore requires an ID or `requestId` that stays **stable across retries**. For existing documents, `@Version`/CAS protects concurrent updates on matching mapping paths; it does not change ID encoding rules. TTL allows documents to expire and the same ID to be reused afterward.

## 11. SQL++ and Indexes for Unicode Search

When the document key is a UUID or a Base64url token, APIs may not know the ID when given only a display name or code. Store the lookup attribute in the body and design a SQL++ index.

Suppose the application needs to find a course by NFC-normalized code within a tenant:

```sql
-- Bucket learning, scope academy, collection courses are examples.
CREATE INDEX ix_course_tenant_normalized_code
ON `learning`.`academy`.`courses`(
    tenantId, normalizedCourseCode
);
```

```sql
SELECT META(c).id AS documentId,
       c.courseCode,
       c.displayName
FROM `learning`.`academy`.`courses` AS c
WHERE c.tenantId = $tenantId
  AND c.normalizedCourseCode = $normalizedCode;
```

`$normalizedCode` must be computed with the **same canonicalization policy** used on writes and bound through the query API, never concatenated into SQL++ strings from user input.

SQL++ and indexes serve search, pagination, and sorting. They **do not enforce business-code uniqueness**. If a code must belong to at most one course, you need an ID/write model with existence checks or a properly synchronized reservation mechanism.

Likewise, a key prefixed with `course::acme::` does not create a KV API to scan all courses by prefix. SQL++ queries need matching body fields and indexes, and scan consistency must be chosen if just-written data must be visible immediately. When the exact ID is already known, KV `findById` is usually the cleaner read path.

## 12. Changing the Unicode Policy Changes the ID Contract

A system might initially store raw Unicode directly:

```text
course::acme::café
course::acme::cafe◌́
```

Later the team decides to **NFC-normalize and use Base64url**. Changing only the factory leaves old documents under the old keys; `findById` using the new key will miss them.

A migration process requires:

1. Inventorying existing data under the old policy, especially codes that differed in bytes but become equivalent after normalization.
2. Defining how to resolve two old documents that map to **the same new key**; never silently overwrite and lose data.
3. Choosing a cutover window or coordinating writers/readers to avoid writing data under two policies simultaneously.
4. Writing documents under the new keys, migrating bodies, and updating references, caches, events, and idempotency records.
5. Ensuring TTL/document lifetimes and CAS/transaction semantics are handled properly during migration.
6. Verifying all new read paths before deleting old keys.
7. Keeping test vectors for both old and new policies during any compatibility window.

If only the Unicode representation of a **display** field changes, keep the technical ID stable and update the body; never force key changes every time a learner name or course title is edited.

## 13. Testing Byte Boundaries and Unicode

Maintain **unit tests for the factory/encoding** and **integration tests for Spring Data/Couchbase operations**.

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class DocumentKeyUnicodeTest {

    @Test
    void acceptsExactly250Utf8Bytes() {
        String key = "\u00E9".repeat(125);
        assertEquals(250, key.getBytes(StandardCharsets.UTF_8).length);
        assertEquals(key, Utf8KeyLengths.requireValidDocumentKey(key));
    }

    @Test
    void rejects251OrMoreBytes() {
        String key = "a".repeat(251);
        assertThrows(IllegalArgumentException.class,
            () -> Utf8KeyLengths.requireValidDocumentKey(key));
    }

    @Test
    void countsEmojiAsFourBytes() {
        String prefix = "order::acme::";
        String emoji = "\uD83D\uDE00";
        assertEquals(249, (prefix + emoji.repeat(59))
            .getBytes(StandardCharsets.UTF_8).length);
        assertEquals(253, (prefix + emoji.repeat(60))
            .getBytes(StandardCharsets.UTF_8).length);
    }

    @Test
    void canonicalUnicodeFormsProduceSameKeyByPolicy() {
        assertEquals(
            CourseDocumentKeys.byCode("acme", "caf\u00E9"),
            CourseDocumentKeys.byCode("acme", "cafe\u0301"));
    }

    @Test
    void tenantSeparatesNamespaces() {
        assertNotEquals(
            CourseDocumentKeys.byCode("acme", "JAVA-101"),
            CourseDocumentKeys.byCode("globex", "JAVA-101"));
    }

    @Test
    void illegalTenantAndEmptyCourseCodeAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> CourseDocumentKeys.byCode("acme::sales", "JAVA-101"));
        assertThrows(IllegalArgumentException.class,
            () -> CourseDocumentKeys.byCode("acme", "  "));
    }
}
```

These unit tests verify application logic. Additional integration tests should verify that Spring Data/Couchbase accepts keys right at the boundary, rejects keys past the limit, and reads documents back with `findById` from the right collection.

### 13.1. Error Matrix to Test

| Input | What to verify |
| --- | --- |
| 250 UTF-8 bytes | Accepted at the limit |
| 251 UTF-8 bytes | Rejected before saving |
| 125 precomposed `é` characters | Equals 250 bytes without prefix |
| 60 `😀` emojis after `order::acme::` | Exceeds the 250-byte limit |
| NFC/NFD equivalents | Same key **if policy chooses NFC** |
| Two distinct IDs after canonicalization | Do not accidentally collide due to accent stripping / lowercasing |
| Component containing `::` | Does not cause composite-key collision |
| Malformed Unicode / unpaired surrogates | Rejected by strict encoder |
| Input containing control characters | Rejected by policy |
| Base64url of very long input | Size checked **after encoding** |
| Longer prefix or tenant | Included in total byte budget |
| Two tenants with the same course code | Two distinct keys |
| Changing a live policy | Migration and duplicate-key resolution in place |

## 14. Case Study Exercise: Multilingual Course Codes

An online learning platform lets administrators define course codes containing Vietnamese characters and emojis. Tenants share the `courses` collection. APIs create and look up courses by `tenantId + courseCode`. A course can change its **display name**, whereas `courseCode` is defined as immutable.

Tasks:

1. Design a key with a tenant namespace.
2. Explain why checking `courseCode.length() <= 200` is insufficient.
3. Define the policy when `courseCode` arrives in NFC or NFD form.
4. Propose how to prevent collisions if `courseCode` contains the delimiter.
5. Specify the right write operation when two requests create the same course concurrently and how to handle codes exceeding 250 bytes after encoding.

**Suggested solution:** use `CourseDocumentKeys.byCode(tenantId, courseCode)` with an NFC policy, URL-safe Base64 of UTF-8, and a total length check. If the final ID is too long, reject the code or switch the design to a surrogate ID and query by `normalizedCourseCode`. Use `insert-if-absent` to prevent two creators from overwriting each other; for retries, recognize the already-processed request reliably. Display name resides in the body, so updating it does not change the ID.

## 15. Production Readiness Checklist

1. Are document IDs checked in **UTF-8 bytes**, never solely with `String.length()`?
2. Are prefixes, tenant, delimiters, suffixes, and **encoded segments** all included before comparing against 250 bytes?
3. Is the Unicode policy (preserve as-is, NFC, NFD, or other) decided **based on business semantics**?
4. Is that policy shared across create, read, update, delete, background jobs, and integrated services?
5. Do you reject invalid inputs, malformed surrogates, control characters, and ambiguous delimiters?
6. Do you avoid arbitrarily stripping accents, truncating keys, or lowercasing where uniqueness could be lost?
7. Are input sizes bounded early to avoid wasting work on overly long inputs?
8. If using Base64url, is it clear that it is not security encryption and that byte expansion is accounted for?
9. Do you keep PII/secrets and mutable fields out of keys whenever a stable identifier option exists?
10. Do `@Id` and all key factories enforce a single contract; if using `@GeneratedValue`, have output and byte limits been verified?
11. Do repositories, `CouchbaseTemplate`, and KV SDK calls point to the exact same collection?
12. Do creates enforce existence checks, updates use CAS/`@Version` when needed, and retries handle idempotency explicitly?
13. Do Unicode search needs have body fields and SQL++ indexes aligned with canonicalization?
14. Are there tests for NFC/NFD, emojis, 250/251 bytes, delimiters, and policy migration?

## Conclusion

In Spring Data Couchbase, the **250-byte UTF-8** document key limit makes byte-accurate Unicode key design essential. Java's `String.length()`, code point counts, and visible character counts cannot substitute for UTF-8 byte measurement. Choose an explicit Unicode policy, normalize or encode under an unambiguous contract, validate **the entire assembled ID**, and keep identity immutable throughout the document lifecycle. Then combine `@Id`, repositories/`CouchbaseTemplate`, KV `insert`, CAS, TTL, and SQL++/indexes to ensure accurate, consistent, and long-term operable data access.
