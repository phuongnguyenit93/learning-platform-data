# Generating Random UUIDs with randomUUID

## 1. Objectives and scope

A UUID (*Universally Unique Identifier*) is a 128-bit identifier designed to have an extremely low probability of duplication when multiple independent processes or systems generate IDs simultaneously. Java has provided the `java.util.UUID` class since Java 5; the factory `UUID.randomUUID()` creates a version 4 random UUID (UUIDv4).

In the `JAVA_VERSION_JAVA5` module, this lesson places this API in a modern context: how to generate IDs, validate and convert representations, store them, handle collision probability, and choose the right type of UUID for application requirements. `UUID.randomUUID()` remains a standard, concise API applicable in modern Java.

After this lesson, you can:

1. Generate a UUIDv4 with a single call to `UUID.randomUUID()`.
2. Understand the 128-bit structure, version, variant, and standard string form.
3. Use `UUID` as a data type in the domain instead of treating IDs as arbitrary strings.
4. Parse, validate, and store UUIDs properly.
5. Evaluate collision probability without confusing "very unlikely to collide" with "impossible to collide".
6. Avoid mistakes regarding ID lifecycle, security, sort order, and testing.
7. Distinguish UUIDv4 from UUIDv7 in modern JDKs.

## 2. Generating a random UUID with randomUUID()

Basic usage only requires importing `java.util.UUID` and calling the static factory:

```java
import java.util.UUID;

public class UuidDemo {
    public static void main(String[] args) {
        UUID id = UUID.randomUUID();

        System.out.println(id);
        System.out.println("version = " + id.version());
        System.out.println("variant = " + id.variant());
    }
}
```

A possible output:

```text
8b6f7c2a-9d14-4e51-8c32-4b5a6d7e8f90
version = 4
variant = 2
```

The specific value changes on each run. The example only illustrates the format; do not treat a fixed UUID in documentation as if it were a required result.

`UUID.randomUUID()` has important characteristics:

- Returns a new, immutable `UUID` object.
- Generates a version 4 UUID, meaning a UUID created from pseudo-random data.
- The Java API specifies the generation source as a cryptographically strong pseudo random number generator.
- Does not require manually assembling timestamps, sequence numbers, machine addresses, or random segments.
- Takes no arguments and does not need to register a shared ID counter across processes.

This API has existed since Java 5 (Java 1.5), so it can be used in code targeting Java 5 and above. In modern applications, it is still best to keep the `UUID` type in the domain and only convert to a string at boundaries where a text representation is required.

## 3. How is a UUID structured?

A UUID is 128 bits long, equivalent to 16 bytes. The standard text form typically consists of 32 hexadecimal digits split into five groups, separated by four hyphens:

```text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
```

- Each `x` character represents one hexadecimal digit.
- The third group contains the version field; for UUIDv4, the version nibble is `4`.
- The variant field determines how the layout is interpreted. For the IETF/RFC 9562 variant used by Java, the first two bits of this field are `10`; the corresponding hexadecimal character at the start of the fourth group is one of `8`, `9`, `a`, or `b`.
- The string produced by `UUID.toString()` is lowercase, for example `xxxxxxxx-xxxx-4xxx-8xxx-xxxxxxxxxxxx`.

The canonical form has 36 characters: 32 hexadecimal characters and 4 hyphens. Hyphens are only a representation format; the underlying UUID value is still 128 bits.

### 3.1. Version and variant are not the same concept

These two fields have different roles:

| Field | Meaning | Value for UUIDv4 created by randomUUID |
| --- | --- | --- |
| Version | How the UUID is generated or layout type by version | `4` |
| Variant | Layout/interpretation family of the UUID bits | `2` in the Java API |

Do not confuse version 4 with variant 2. You can check directly:

```java
UUID id = UUID.randomUUID();

if (id.version() != 4) {
    throw new IllegalStateException("Expected UUID version 4");
}

if (id.variant() != 2) {
    throw new IllegalStateException("Expected IETF UUID variant");
}
```

These checks are useful in tests or when verifying the UUID type. They do not prove that a string sent by a client was actually generated with a secure random number generator; a sender can craft a value carrying the corresponding version/variant bits.

## 4. Why does UUIDv4 have 122 random bits?

A UUID has 128 bits. For UUIDv4 per RFC 9562:

- 4 bits are reserved for the version field and set to value 4.
- 2 bits are reserved for the variant field and set according to the IETF layout.
- The remaining 122 bits are random or pseudo-random data.

Therefore, UUIDv4 should not be described as having a full 128 random bits. The effective random value space has size \(2^{122}\).

UUIDv4 does not encode creation time in its structure. You cannot infer a timestamp, generating machine, or creation order from an ordinary UUIDv4. The version/variant bits are format metadata, not time data.

## 5. Using UUID as an ID for business objects

An ID should be generated once per logical entity and remain unchanged throughout that entity's lifecycle:

```java
import java.util.UUID;

public final class Invoice {
    private final UUID id;
    private final String invoiceNumber;

    public Invoice(String invoiceNumber) {
        this(UUID.randomUUID(), invoiceNumber);
    }

    // Constructor nhận ID có sẵn hữu ích cho việc khôi phục dữ liệu và test.
    public Invoice(UUID id, String invoiceNumber) {
        if (id == null) {
            throw new IllegalArgumentException("id must not be null");
        }
        if (invoiceNumber == null) {
            throw new IllegalArgumentException(
                    "invoiceNumber must not be null");
        }

        this.id = id;
        this.invoiceNumber = invoiceNumber;
    }

    public UUID getId() {
        return id;
    }

    public String getInvoiceNumber() {
        return invoiceNumber;
    }
}
```

Organizing it this way ensures:

- The ID is created exactly once when initializing the entity.
- The getter only returns the existing ID and does not generate a new ID.
- Objects can be reconstructed from IDs read from the database.
- Tests can pass a deterministic UUID instead of depending on random values.
- The domain data type clearly expresses that this is a UUID, not an arbitrary string.

Do not write a getter like this:

```java
public UUID getId() {
    return UUID.randomUUID(); // Sai: mỗi lần gọi lại trả một ID khác.
}
```

Also do not regenerate an ID on every retry of the same logical operation. If a request already has an ID used as an idempotency key, keep and resend that exact ID across retries.

## 6. Converting UUID to string and parsing back

### 6.1. toString()

Use `toString()` when putting a UUID into logs, JSON, URLs, messages, or UIs:

```java
UUID id = UUID.randomUUID();
String text = id.toString();

System.out.println(text);
```

There is no need to write manual code to join hexadecimal groups. `toString()` already provides the API's standard representation.

### 6.2. fromString()

Use `UUID.fromString(String)` to reconstruct the object from its standard representation:

```java
String text = "8b6f7c2a-9d14-4e51-8c32-4b5a6d7e8f90";
UUID id = UUID.fromString(text);

System.out.println(id.equals(UUID.fromString(id.toString())));
```

If the string does not match a UUID representation accepted by the API, the method throws `IllegalArgumentException`. An application receiving external data should catch errors at the parsing boundary and return an appropriate validation response; do not let invalid input propagate into internal processing errors.

### 6.3. Validating canonical representation and version

If an API requires strictly the 8-4-4-4-12 canonical form, you can parse and compare round-trip. If an endpoint only accepts IETF variant UUIDv4, check version and variant as well:

```java
public static UUID parseCanonicalV4(String value) {
    if (value == null) {
        throw new IllegalArgumentException("UUID must not be null");
    }

    UUID id = UUID.fromString(value);

    // Cho phép chữ hexadecimal viết hoa hoặc viết thường,
    // nhưng không chấp nhận dạng rút gọn hay có khoảng trắng.
    if (!id.toString().equalsIgnoreCase(value)) {
        throw new IllegalArgumentException("UUID is not canonical");
    }

    if (id.version() != 4 || id.variant() != 2) {
        throw new IllegalArgumentException("Expected an IETF UUIDv4");
    }

    return id;
}
```

Only apply the version 4 check if the contract genuinely requires UUIDv4. An API accepting a general UUID may validly receive other versions. Do not automatically restrict all UUIDs to UUIDv4 just because another endpoint uses v4.

## 7. Common methods of java.util.UUID

| Method | Purpose | Notes |
| --- | --- | --- |
| `randomUUID()` | Generates a random UUIDv4 | Main factory of this lesson |
| `fromString(String)` | Parses a UUID string | May throw `IllegalArgumentException` |
| `toString()` | Gets the text representation | Hyphenated hexadecimal form |
| `version()` | Reads the version | UUIDv4 returns 4 |
| `variant()` | Reads the variant | Standard IETF UUID returns 2 |
| `equals(Object)` | Compares UUID values | Do not compare strings manually |
| `hashCode()` | Computes hash code | A hash code is not a unique ID |
| `compareTo(UUID)` | Compares by UUID value | Not creation-time order |
| `getMostSignificantBits()` | Gets the high 64 bits | Mainly useful when binary representation is needed |
| `getLeastSignificantBits()` | Gets the low 64 bits | Mainly useful when binary representation is needed |

The `UUID` class is immutable and implements `Serializable` and `Comparable`. It can be used as a key in a `HashMap` or an element in a `HashSet`. Use `equals()` to compare two UUID values; do not use `hashCode()` as an identifier because hash codes can collide.

### 7.1. Do not read timestamp from UUIDv4

The methods `timestamp()`, `clockSequence()`, and `node()` only have meaning for time-based version 1 UUIDs per the API contract. Calling these methods on UUIDv4 throws `UnsupportedOperationException`.

Do not use `timestamp()` to guess the creation time of a UUIDv4. If the business logic needs creation time, store the timestamp as a separate field.

## 8. Collision probability and uniqueness

UUIDv4 has 122 random bits, so the number of possible values is \(2^{122}\), approximately \(5.3 \times 10^{36}\). For `n` independently generated UUIDs, when collision probability is still small, the birthday bound approximation is:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2 \cdot 2^{122}}
\]

Illustrative examples:

| Number of UUIDs generated | Approximate collision probability |
| ---: | ---: |
| \(10^6\) | \(9.4 \times 10^{-26}\) |
| \(10^9\) | \(9.4 \times 10^{-20}\) |
| \(10^{12}\) | \(9.4 \times 10^{-14}\) |

These figures are approximations assuming a good random source and independent generation calls. They show that collisions are very unlikely in most systems, but they do not turn UUID into an absolute uniqueness guarantee.

### 8.1. A unique constraint is still needed

If a UUID is used as a primary key, declare a unique constraint in the database. Uniqueness must be enforced at the authoritative storage layer, not merely assumed by probability.

When an insert encounters a duplicate key:

1. Identify which constraint was violated.
2. If it is indeed a conflict on the UUID column due to collision, a new UUID can be generated and retried under a bounded policy.
3. If the conflict is on a business code or another constraint, do not treat it as a UUID collision and retry blindly.
4. Log the error and stop if the retry limit is exceeded.

Do not invent UUIDs like `timestamp + counter` or `random + machine id` to try to self-guarantee uniqueness; that introduces coordination state and edge cases that `randomUUID()` already avoids.

## 9. Storing UUIDs in databases and passing over APIs

There are three common storage approaches, depending on the database and driver:

| Storage approach | Advantages | Considerations |
| --- | --- | --- |
| Database native UUID type | Properly typed representation, usually more compact than strings | Needs suitable driver/ORM mapping support |
| 16-byte binary | Does not store hyphens, fixed size | Must agree on byte order and mapping |
| 36-character canonical string | Easy to read, debug, and widely compatible | Uses more storage than binary and requires string indexing |

Prefer the native UUID type if the database and driver support it reliably. If storing as binary, RFC 9562 specifies network byte order as big-endian when no other protocol dictates otherwise; avoid manually splitting the two long values and writing them with an inconsistent byte order.

At the Java layer, keep the property as `UUID` if the framework/driver supports it. Only convert to `String` at boundaries such as JSON, URLs, or text formats. JSON contracts usually represent UUIDs as canonical strings; both sides must agree on parsing and validation.

Example payload:

```json
{
  "invoiceId": "8b6f7c2a-9d14-4e51-8c32-4b5a6d7e8f90"
}
```

Do not use a UUID string as a place to embed business info, usernames, timestamps, or secret data. A UUID is an identifier, not a structure for storing multiple attributes.

## 10. UUIDv4 in distributed systems

UUIDv4 fits well when multiple services, nodes, or processes need to independently generate IDs without calling a central sequence server:

- Services can generate IDs before writing to the database.
- Messages can carry stable IDs across multiple components.
- Independent batches or workers can generate IDs without sharing a counter.
- When importing data from multiple sources, UUIDs reduce the need to remap IDs due to local sequence collisions.

However, UUIDs do not solve every distributed-systems problem. They do not replace idempotency keys, transactions, access control, or data synchronization mechanisms.

For example, if a message is reprocessed, the consumer should use the message's ID or a defined idempotency key to identify the same operation. Do not generate a new UUID on every retry and treat it as a different operation if the business logic requires exactly-once processing.

## 11. A UUID is an identifier, not an automatic access credential

`UUID.randomUUID()` uses a cryptographically strong pseudo-random number generator per the Java API. That makes UUIDv4 harder to guess than a simple sequential ID, yet it does not mean knowing the UUID grants access to the resource.

Security principles:

- Always check the caller's permissions on the resource after looking it up by UUID.
- Do not use ID unpredictability as a substitute for authorization.
- Do not put sensitive information into a UUID or treat a UUID as encrypted data.
- Limit logging tokens or identifiers capable of correlating users into public logs.
- If a UUID is used as a bearer secret, separately evaluate entropy, exposure via logs/URLs/referrers, expiration, revocation, single-use, and storage. For dedicated security tokens, design an explicit token lifecycle instead of assuming a business ID is a token.

Checking `version() == 4` only checks the version bits. It does not authenticate the origin or prove the value was generated by a CSPRNG.

## 12. Choosing UUIDv4 or UUIDv7 in modern Java?

UUIDv4 and UUIDv7 both belong to the IETF UUID variant family, but have different goals:

| Criterion | UUIDv4 | UUIDv7 |
| --- | --- | --- |
| Main components | 122 random bits | Unix millisecond timestamp and random portion |
| Time ordering | No | Approximately sorted by time |
| Timestamp in ID | No | Yes |
| Suitable for | Random IDs, no time ordering required | IDs needing locality/sorting close to creation time |
| Java API | `UUID.randomUUID()` since Java 5 | `UUID.ofEpochMillis(long)` since Java 26 |

### 12.1. UUIDv4 remains a good default when time ordering is not needed

`UUID.randomUUID()` does not depend on the system clock to form the ID structure. Distributedly generated UUIDs are not automatically sorted by time. This is often appropriate for opaque identifiers where the primary requirement is extremely low collision probability.

One consequence is that UUIDv4 keys distribute randomly in indexes. In some databases with clustered indexes, random inserts can reduce locality and increase page splits/cache misses compared to nearly sequential keys. Measure on the real workload before changing key strategies.

### 12.2. UUIDv7 with Java 26

Since Java 26, `java.util.UUID` has a factory:

```java
import java.util.UUID;

UUID timeOrderedId = UUID.ofEpochMillis(System.currentTimeMillis());

System.out.println(timeOrderedId);
System.out.println(timeOrderedId.version()); // 7
```

`UUID.ofEpochMillis(long)` creates a UUIDv7 from a Unix timestamp in milliseconds. The timestamp occupies the first 48 bits; version/variant occupy the format bits; the remainder is generated from random data by a cryptographically strong generator. This API is noted as available since Java 26.

Distinguish clearly:

- `UUID.randomUUID()` is always the UUIDv4 factory; it does not automatically switch to v7 in Java 26.
- `UUID.ofEpochMillis(...)` is a separate API that creates UUIDv7.
- If monotonicity is needed, the caller must ensure the passed timestamp increases according to the application's policy. Multiple calls within the same millisecond or backward clock jumps do not automatically guarantee strict ordering.
- UUIDv7 exposes the approximate creation time; weigh privacy requirements and the threat model.
- If the target runtime is lower than Java 26, do not call `ofEpochMillis`. Use a maintained, RFC 9562-compliant UUIDv7 library if truly needed, rather than hand-rolling bit-level algorithms.

Choose v4 or v7 based on ordering, database indexing, and tolerance for time exposure requirements. Do not replace v4 with v7 solely because v7 is newer.

## 13. Testing UUID generation code

Do not assert that a random UUID equals a fixed literal. Test the guaranteed properties:

```java
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class UuidTest {
    @Test
    void randomUUIDHasExpectedVersionAndVariant() {
        UUID id = UUID.randomUUID();

        assertNotNull(id);
        assertEquals(4, id.version());
        assertEquals(2, id.variant());
        assertEquals(36, id.toString().length());
        assertEquals(id, UUID.fromString(id.toString()));
    }
}
```

Test groups that should be included:

- A UUID generated by `randomUUID()` has version 4 and variant 2.
- The `toString()` string parses back to the same value.
- Malformed strings are rejected at the boundary.
- If an endpoint requires canonical v4, strings with wrong version/variant are rejected.
- Entities retain their ID across getters, serialization, and retries.
- The database unique constraint is actually enforced.
- Two distinct objects are not compared using `hashCode()` instead of `equals()`.

Do not write a test asserting that two calls to randomUUID are guaranteed to differ. Collision probability is tiny, yet the exact contract is not a mathematical guarantee that any two calls are always distinct.

If business logic needs testing with a fixed ID, pass the UUID via constructor or inject an ID-generating component. Avoid mocking a static factory just to make tests deterministic if constructor injection is already simple enough.

## 14. Common mistakes and fixes

| Mistake | Why it is wrong | Proper approach |
| --- | --- | --- |
| Manually combining timestamp and random numbers | Lacks uniqueness guarantees or good distribution | Use `UUID.randomUUID()` |
| Thinking UUIDv4 contains a timestamp | V4 is random-based, not time-based | Store timestamp separately or choose v7 if suitable |
| Calling randomUUID in a getter | Returns a new ID on every read | Generate once and store in a field |
| Generating a new ID on every retry | One logical operation turns into multiple IDs | Keep the ID/idempotency key across retries |
| Treating UUID as absolutely unique | Collision probability is not zero | Use unique constraints and handle duplicates |
| Using hashCode as an ID | Hash codes can collide | Use UUID and equals |
| Accepting any string without validation | Bad input leaks into domain or queries | Parse at the boundary, validate contract |
| Checking only version to verify random source | Version bits can be forged | Verify permissions and trust boundaries independently |
| Using UUID as authorization | Knowing an ID does not mean having permission | Check access policy for each resource |
| Calling timestamp() on UUIDv4 | Method has no meaning for v4 | Store creation time separately |
| Thinking compareTo is creation order | V4 does not encode time | Use createdAt or UUIDv7 when needed |
| Manually serializing two longs without byte-order agreement | Systems may read differently | Use native UUID or standardize big-endian |
| Using v7 API when targeting Java 5/25 | `ofEpochMillis` is only available since Java 26 | Check target runtime or pick a suitable library |

## 15. Self-assessment exercises

### Exercise 1. Generating an ID

Write a code snippet that creates a random UUID and prints its standard representation.

**Answer:** Import `java.util.UUID`, call `UUID.randomUUID()`, then print the object or call `toString()`.

### Exercise 2. Version and variant

What are the values of `version()` and `variant()` for a UUID generated by `UUID.randomUUID()`?

**Answer:** Version is 4; the IETF variant used by Java has value 2.

### Exercise 3. Text representation

Why does a standard UUID string have 36 characters instead of 32?

**Answer:** The 32 hexadecimal characters are split into five groups and separated by four hyphens.

### Exercise 4. Parsing input data

Which method converts a string into a UUID, and what exception can occur when the string is invalid?

**Answer:** `UUID.fromString(String)`; the method throws `IllegalArgumentException` when the string does not match an accepted representation.

### Exercise 5. Uniqueness

UUIDv4 has 128 bits but only 122 random bits. Why?

**Answer:** 4 bits are reserved for version and 2 bits for variant; the remaining 122 bits carry random data.

### Exercise 6. Database

Why is a unique constraint still needed when UUIDv4 collision probability is tiny?

**Answer:** The probability is not zero. The constraint protects uniqueness at the authoritative storage layer and also guards against other data/application bugs.

### Exercise 7. Retry

An invoice creation request is retried due to a timeout. Should a new UUID be created for the same invoice on the retry?

**Answer:** No if it is the same logical operation. Keep the original ID or idempotency key so retries do not create duplicate records.

### Exercise 8. Choosing v4 or v7

A system needs keys that can be sorted approximately by creation time and is running Java 26. Which standard API generates UUIDv7?

**Answer:** `UUID.ofEpochMillis(long)`. `UUID.randomUUID()` still generates UUIDv4. Callers must manage timestamps if strictly increasing order is required.

## 16. Production checklist for UUIDs

1. Is the ID created once per logical entity?
2. Do domain fields use the `UUID` type instead of arbitrary strings?
3. Is `UUID.randomUUID()` used instead of a custom hand-assembled ID algorithm?
4. Is it understood that v4 has 122 random bits and carries no timestamp?
5. Do APIs accepting strings parse and validate at the boundary?
6. Are version/variant checked only when the contract genuinely requires them?
7. Does the database have a unique constraint on the UUID key?
8. Do retries preserve the operation's ID/idempotency key?
9. Has native UUID, binary, or text storage been chosen according to driver and database?
10. If using binary, has the byte order been standardized?
11. Is authorization independent of knowing the UUID?
12. Are sensitive tokens kept out of logs and public exposure?
13. Do tests verify properties instead of fixed random literals?
14. Has the index impact of random keys been measured before optimizing?
15. If UUIDv7 is needed, does the runtime support the API or an RFC 9562-compliant library?
16. If monotonicity is needed, is the timestamp policy enforced at the caller?

## 17. Conclusion

`UUID.randomUUID()` has been the standard factory since Java 5 for generating UUIDv4. A UUID has 128 bits, of which v4 has 122 random bits and the remaining bits are reserved for version/variant. The Java API uses a cryptographically strong pseudo-random generator; the result is an immutable `UUID` object ready to use directly in the domain.

In production, create IDs once, preserve them across retries, parse at boundaries, store with an appropriate type, and still set unique constraints. A UUID is an identifier, not an access permission, timestamp, or creation-order guarantee. When approximate time ordering is needed, Java 26 adds `UUID.ofEpochMillis(long)` for UUIDv7; that choice has its own requirements and trade-offs and does not change the behavior of `randomUUID()`.

## 18. References

- [Java SE 26 API — UUID](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/UUID.html): contract of `UUID`, `randomUUID()`, `fromString()`, version/variant, and `ofEpochMillis(long)` (Java 26).
- [RFC 9562 — Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562.html): 128-bit format, variant, version 4, version 7, byte order, and security considerations.
- [Java SE 26 Documentation](https://docs.oracle.com/en/java/javase/26/): current Java platform and API documentation.

**Key takeaway:** `UUID.randomUUID()` creates a UUIDv4, not a UUID with a timestamp or a sequential ID. Use UUID as an immutable identifier value, keep it unchanged across the entity lifecycle, enforce unique constraints, and control access permissions independently.
