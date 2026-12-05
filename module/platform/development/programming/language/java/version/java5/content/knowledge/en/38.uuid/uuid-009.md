# Choosing UUID Representations for Storage and Serialization

## 1. A UUID can be represented in multiple ways

A UUID is a 128-bit identifier. In Java, the standard type `java.util.UUID` represents that identifier as two 64-bit long values. When storing or transmitting across systems, the same UUID can be encoded in multiple forms:

- Standard hyphenated string, for example `550e8400-e29b-41d4-a716-446655440000`.
- A 16-byte array in an agreed byte order.
- A database's native UUID type.
- A Base64/Base64 URL-safe string defined by a separate protocol.

These forms can carry the exact same 128 bits, yet they are not automatically interchangeable if two sides do not agree on format, byte order, spelling, and parsing rules.

This lesson focuses on choosing the right representation for storage and serialization in modern Java. UUID and `java.util.UUID` have existed since Java 5 and remain standard APIs in use today.

## 2. Standard UUID strings use the 8-4-4-4-12 format

The common text form represents 128 bits with 32 hexadecimal digits divided into five groups:

```text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
```

- Each hex digit represents 4 bits.
- There are 32 hex digits in total, corresponding to 128 bits.
- Hyphens separate groups and carry no additional data.
- Hex letters can be written in uppercase or lowercase; systems usually normalize output to lowercase.

Example:

```text
550e8400-e29b-41d4-a716-446655440000
```

The canonical string is 36 ASCII characters long, easy to read, easy to log, easy to copy, and well suited for JSON, REST APIs, configuration, or URL paths. The cost of this form is its larger size compared to 16 binary bytes and the need to parse/format when converting.

## 3. Creating a UUID and obtaining its string form in Java

`UUID.toString()` returns the standard text representation of a UUID. `UUID.fromString(String)` reconstructs a UUID from its text representation:

```java
import java.util.UUID;

public class UuidTextExample {
    public static void main(String[] args) {
        UUID id = UUID.randomUUID();

        String text = id.toString();
        UUID parsed = UUID.fromString(text);

        System.out.println(text);
        System.out.println(id.equals(parsed)); // true
    }
}
```

`UUID.randomUUID()` creates a version 4 UUID. Use `toString()` when sending an identifier to logs, JSON, or string-accepting APIs.

For external data, do not treat any arbitrary string as a valid UUID merely because it can be passed into the parser. Define the format accepted by the protocol and validate according to that exact contract.

## 4. Validating canonical format before parsing

A system may require strictly 36 characters in 8-4-4-4-12 groups. You can check the string shape with a regex before calling `UUID.fromString`:

```java
import java.util.UUID;
import java.util.regex.Pattern;

public final class UuidParser {
    private static final Pattern CANONICAL = Pattern.compile(
            "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
          + "[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
          + "[0-9a-fA-F]{12}");

    public static UUID parseCanonical(String value) {
        if (value == null || !CANONICAL.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid UUID format");
        }

        return UUID.fromString(value);
    }
}
```

This regex verifies the character groups and hyphens. It does not enforce a specific version or variant; that is intentional if the system accepts multiple valid UUID types.

If the protocol requires lowercase, you can check additionally or normalize the input. If the protocol only requires case-insensitive canonical form, the regex above allows both forms.

## 5. Canonical format does not mean a business-valid version

A string with the exact 8-4-4-4-12 shape does not necessarily belong to a version allowed by the application. Two bit groups hold version and variant with distinct meanings.

`UUID.version()` returns the version; `UUID.variant()` returns the layout variant. For example, if a field only accepts UUID v4:

```java
static UUID parseV4(String text) {
    UUID id = UuidParser.parseCanonical(text);

    if (id.version() != 4 || id.variant() != 2) {
        throw new IllegalArgumentException("Expected an IETF UUID v4");
    }

    return id;
}
```

Variant number 2 corresponds to the IETF RFC UUID layout. Only apply the version check if the business schema genuinely specifies it. Do not reject UUID v7 or another version just because an older example used v4.

## 6. Storing UUIDs as strings

The canonical string form is convenient when direct data inspection is needed:

```java
UUID id = UUID.randomUUID();

String databaseValue = id.toString();
String messageValue = id.toString();
```

Advantages:

- Human-readable and easy to cross-check.
- Easy to copy between logs, APIs, config files, and admin tools.
- Easy to inspect manually during incident troubleshooting.
- No need to coordinate a separate byte order across languages.

Disadvantages:

- Uses 36 bytes if stored in ASCII/UTF-8, before column-type and index overhead.
- Parsing/formatting consumes extra CPU.
- Requires consistent letter casing, collation, and validation rules.
- String indexes can be larger than native UUID or binary indexes.

For systems prioritizing readability and compatibility, canonical strings are often a practical choice.

## 7. Storing UUIDs using a database's native UUID type

Some database management systems have a dedicated UUID type. For example, PostgreSQL has the `uuid` type, which stores a 128-bit identifier and displays it in canonical form.

```sql
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    customer_id uuid NOT NULL,
    created_at timestamptz NOT NULL
);
```

Advantages:

- The schema clearly expresses UUID semantics.
- The database can validate and handle UUIDs as a specialized data type.
- Avoids storing 36 text characters in every row.
- Enables using database-provided UUID operators, indexes, and functions.

Check support across the database, JDBC driver, ORM, and migration tools. One database's native type is not automatically compatible with another database's native type.

When migrating data across database systems, using canonical strings or a documented 16-byte convention as an intermediate format helps reduce confusion.

## 8. Storing UUIDs using BINARY(16) or VARBINARY(16)

If the database lacks a native UUID type, you can store exactly 16 bytes:

```sql
CREATE TABLE events (
    id BINARY(16) PRIMARY KEY,
    event_type VARCHAR(80) NOT NULL
);
```

The exact column type name depends on the database. For fixed-length binary types, ensure every value is always 16 bytes. If using a variable-length binary type, add a constraint or validation to reject any length other than 16.

Advantages:

- More compact than the 36-character string form.
- Unaffected by uppercase/lowercase collation.
- Well suited for high-throughput systems or large indexes.
- Maps easily to binary protocols.

Disadvantages:

- Not directly human-readable in SQL tools.
- Both sides must agree on byte order.
- Debugging requires converting to canonical strings.
- Some databases/drivers have their own UUID byte-order rules.

Do not store UUIDs as 16 bytes without clearly defining the byte order in the schema and integration documentation.

## 9. Converting a UUID to 16 bytes with ByteBuffer

Java UUID provides two 64-bit parts via `getMostSignificantBits()` and `getLeastSignificantBits()`. You can write the two longs in big-endian order to produce a 16-byte array:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

public final class UuidBytes {
    public static byte[] toBytes(UUID id) {
        return ByteBuffer.allocate(16)
                .order(ByteOrder.BIG_ENDIAN)
                .putLong(id.getMostSignificantBits())
                .putLong(id.getLeastSignificantBits())
                .array();
    }
}
```

`ByteBuffer` defaults to big-endian, yet specifying `ByteOrder.BIG_ENDIAN` explicitly makes the contract easy to read and avoids relying on a misunderstood default.

This order writes the high 64 bits first, then the low 64 bits. It matches the octet byte order of the UUID representation defined in the RFC, provided the other system uses the same convention.

## 10. Converting 16 bytes back into a UUID

To read it back, require the input to be exactly 16 bytes and use the same big-endian order:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

public final class UuidBytes {
    public static UUID fromBytes(byte[] bytes) {
        if (bytes == null || bytes.length != 16) {
            throw new IllegalArgumentException("UUID requires 16 bytes");
        }

        ByteBuffer buffer = ByteBuffer.wrap(bytes)
                .order(ByteOrder.BIG_ENDIAN);

        long most = buffer.getLong();
        long least = buffer.getLong();

        return new UUID(most, least);
    }
}
```

The constructor `new UUID(long, long)` accepts the high and low bit parts. Do not reverse the order of the two longs and do not change endianness between encoding and decoding.

Test the round-trip:

```java
UUID original = UUID.randomUUID();

byte[] bytes = UuidBytes.toBytes(original);
UUID decoded = UuidBytes.fromBytes(bytes);

if (!original.equals(decoded)) {
    throw new AssertionError("UUID round-trip failed");
}
```

Round-trip testing within a single codebase is not enough to prove cross-system compatibility. Add fixed test vectors shared with implementations in other languages or databases.

## 11. Byte order is part of the data contract

A UUID has 128 bits, yet systems can interpret byte order differently when storing in binary form. For example, one library might write 16 bytes in network/big-endian order, while a database function might reorder certain fields to optimize indexes.

A binary contract must explicitly specify:

1. Whether bytes 0 to 7 represent the high or low 64 bits.
2. Whether bytes 8 to 15 represent the remaining part.
3. The byte order inside each long.
4. Whether UUID fields are swapped or not.
5. Whether prefixes, version bytes, or padding are added.

Never write just "UUID is stored as 16 bytes". That description is insufficient for two independent implementations to exchange data accurately.

## 12. Beware of database-specific byte-swapping rules

Some databases or utility functions offer an option to swap fields inside a UUID to improve index locality for certain older UUID versions. When that option is enabled, the 16 bytes in the database are no longer the canonical octet sequence in standard order.

If one system writes with swap mode enabled while another reads using standard byte order, the UUID will be transformed into a different identifier.

Rules:

- Choose a single byte-order convention for the entire system.
- If a database requires swapping, document the swap mode explicitly in the schema and adapter.
- When exporting/importing, convert in the correct direction.
- Do not arbitrarily apply swapping to UUID v7; the v7 layout already places the timestamp at the front to support time ordering.

When cross-platform compatibility is needed, the RFC canonical octet order is usually easier to exchange than a database-specific convention.

## 13. Representing UUIDs in JSON and REST APIs

JSON has no native UUID type. The most widely compatible approach is sending UUIDs as canonical strings:

```json
{
  "orderId": "550e8400-e29b-41d4-a716-446655440000",
  "customerId": "7d444840-9dc0-11d1-b245-5ffdce74fad2"
}
```

On the Java side, it can be parsed into a `UUID` after validation. When returning responses, use `toString()` or a consistently configured serializer.

Do not send a 128-bit UUID as a JSON number. Many JavaScript runtimes represent numbers as IEEE-754 doubles and cannot accurately preserve every 128-bit integer. String representation avoids losing bits and does not depend on client numeric precision.

Field names, nullability, casing, and version rules should be documented in the API schema.

## 14. UUIDs in URLs and headers

Canonical UUIDs can be used in path or query parameters:

```text
GET /api/orders/550e8400-e29b-41d4-a716-446655440000
```

Advantages are readability, easy copying, and no special encoding needed beyond URL syntax. Using a consistent lowercase form keeps logs, cache keys, and string comparisons predictable.

If a UUID is passed in a header or message metadata, specify the header name, format, whitespace handling, and missing/invalid cases.

Do not replace hyphens with another character in an API and expect standard parsers to understand it. If a compact format is desired, define a new encoding and version the contract.

## 15. Using URL-safe Base64 when shorter strings are needed

A UUID has 16 bytes. Unpadded URL-safe Base64 can represent 16 bytes in 22 characters, shorter than the 36 canonical characters. This is a custom protocol encoding, not the canonical UUID string form.

Java 8 and above includes `java.util.Base64`:

```java
import java.util.Base64;
import java.util.UUID;

UUID id = UUID.randomUUID();
byte[] bytes = UuidBytes.toBytes(id);

String compact = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(bytes);

byte[] decodedBytes = Base64.getUrlDecoder().decode(compact);
UUID restored = UuidBytes.fromBytes(decodedBytes);

System.out.println(id.equals(restored)); // true
```

If using this encoding in URLs, explicitly specify URL-safe Base64, no padding, exactly 16 bytes after decoding, and do not parse with `UUID.fromString`.

The canonical form remains easier to interoperate with common tools and APIs. Use Base64 only when length genuinely matters and both sides control the schema.

## 16. Mapping UUIDs via JDBC

If the database has a native UUID type and the JDBC driver supports mapping `java.util.UUID`, you can use `setObject` and `getObject` with the target type:

```java
UUID id = UUID.randomUUID();

try (PreparedStatement statement =
        connection.prepareStatement(
                "INSERT INTO orders(id) VALUES (?)")) {
    statement.setObject(1, id);
    statement.executeUpdate();
}

try (PreparedStatement statement =
        connection.prepareStatement(
                "SELECT id FROM orders WHERE id = ?")) {
    statement.setObject(1, id);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            UUID loaded = result.getObject(1, UUID.class);
        }
    }
}
```

Support depends on the database and JDBC driver. Do not assume every driver maps UUIDs identically.

If the driver does not support UUID objects, use canonical strings via `setString`/`getString` and parse with validation, or use a byte array per the application's binary contract.

## 17. JDBC with string columns

When a column is CHAR/VARCHAR holding a canonical UUID, exchange Strings explicitly:

```java
UUID id = UUID.randomUUID();

try (PreparedStatement statement =
        connection.prepareStatement(
                "INSERT INTO orders(id) VALUES (?)")) {
    statement.setString(1, id.toString());
    statement.executeUpdate();
}

try (PreparedStatement statement =
        connection.prepareStatement(
                "SELECT id FROM orders WHERE id = ?")) {
    statement.setString(1, id.toString());

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            UUID loaded = UuidParser.parseCanonical(
                    result.getString(1));
        }
    }
}
```

PreparedStatement avoids directly concatenating SQL strings from input data. Application-layer validation is still necessary to return clear errors and keep the schema consistent.

If a column uses CHAR(36), check whether the database pads whitespace on reads. You can use VARCHAR(36), native UUID, or an adapter handling padding according to the database's exact behavior.

## 18. JDBC with 16-byte binary columns

For binary columns, pass byte arrays in the agreed byte order:

```java
UUID id = UUID.randomUUID();
byte[] bytes = UuidBytes.toBytes(id);

try (PreparedStatement statement =
        connection.prepareStatement(
                "INSERT INTO events(id) VALUES (?)")) {
    statement.setBytes(1, bytes);
    statement.executeUpdate();
}

try (PreparedStatement statement =
        connection.prepareStatement(
                "SELECT id FROM events WHERE id = ?")) {
    statement.setBytes(1, bytes);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            UUID loaded = UuidBytes.fromBytes(result.getBytes(1));
        }
    }
}
```

Verify the 16-byte length on both reads and writes. If the database driver or schema uses a custom byte order, the adapter must convert explicitly; do not directly use the big-endian helper in that case.

## 19. UUIDs in message brokers and event schemas

For events or messages, choose the representation based on the ecosystem and schema:

| Payload type | Representation | Points to standardize |
|---|---|---|
| JSON | Canonical string | Casing, format, nullability |
| Avro | String or fixed 16-byte | Schema and logical type if used |
| Protocol Buffers | string or bytes | 16-byte convention and byte order |
| Message header | Canonical string or 16 bytes | Encoding and header version |
| Custom binary | 16 bytes | Byte order, version, and framing |

If messages are consumed by multiple languages, canonical strings usually reduce endianness risks. Binary payloads are more compact yet require byte-order documentation and shared test vectors.

Do not change a field from String to bytes in a published schema without a versioning and migration plan for consumers.

## 20. UUID version affects index and data choices

UUIDs have multiple versions with different identifier generation goals. Some common forms:

- Version 4: random; Java `UUID.randomUUID()` creates this form.
- Version 3: deterministic from namespace and name using MD5 hash; Java has `UUID.nameUUIDFromBytes()` for the corresponding name-based type.
- Version 5: name-based using SHA-1 per RFC.
- Version 7: contains a Unix timestamp in milliseconds at the front and random/sequence data in the remainder per RFC 9562.

RFC 9562 is the current standard describing UUIDs. Not every generator or database supports all versions.

`nameUUIDFromBytes(byte[])` takes pre-prepared bytes and produces a version 3 UUID. To follow RFC name-based rules, the caller must manually combine the namespace UUID bytes with the name bytes in the defined encoding; the method does not accept a namespace as a separate parameter. Do not use MD5/UUID v3 for security or signatures.

`java.util.UUID` provides representation and common operations such as `version()`, `variant()`, and parse/format; `randomUUID()` generates v4. Do not assume `randomUUID()` generates v7. If v7 is needed, pick a well-documented generator and check compatibility across storage/serialization systems.

## 21. UUID v4 and UUID v7 in databases

UUID v4 distributes randomly across the key space. When used as a B-tree primary key, inserts can scatter across many index regions, reducing locality compared to monotonically increasing keys in some workloads.

UUID v7 places a timestamp at the front of the UUID, so values generated over time tend to cluster together in canonical byte order. This can improve index locality in many databases.

However:

- Not all UUID v7 values are generated by the same clock or the same sequence rule.
- Multiple generators can produce the same millisecond timestamp.
- Database byte ordering/collation must be verified.
- Java `UUID.compareTo` or database sort order should not be used instead of a business time contract if the system mixes versions or encodings.
- UUID v7 exposes the approximate creation time.

Benchmark performance using real workloads and real databases. Do not pick a version solely on the assumption that every index will be faster.

## 22. A UUID is not a secret or authorization mechanism

A UUID is an identifier, not automatically a credential. UUID v4 has a large random component, yet applications must not treat key unpredictability as an access-control mechanism.

An endpoint receiving a UUID must still verify whether the caller is authorized to access the corresponding resource. Do not expose data simply because the ID looks hard to guess.

UUID v7 exposes an approximate timestamp. UUID v4 carries less time metadata, yet still does not replace dedicated authentication tokens.

If a UUID appears in URLs, logs, or events, evaluate identifier exposure according to the threat model and data access permissions.

## 23. Comparing representations

| Representation | Base data size | Readability | Cross-system compatibility |
|---|---:|---|---|
| Canonical string | 36 ASCII characters | High | High |
| Binary | 16 bytes | Low | High if byte order is standardized |
| Database native UUID | 128 logical bits | Tool-dependent | Depends on DB/driver |
| Unpadded URL-safe Base64 | 22 characters | Medium/low | Only when schema defines it explicitly |

The sizes above exclude object, row, index, encoding, and protocol overhead. Benchmark actual storage/index usage if UUIDs serve as keys in high-volume datasets.

## 24. Deciding representation at each boundary

An application can use multiple representations while converting at explicit adapters:

| Boundary | Usually suitable choice | Reason |
|---|---|---|
| Java domain model | `UUID` | Strongly typed, immutable |
| REST/JSON | Canonical String | Readable and compatible |
| URL | Canonical String | Easy to copy and debug |
| PostgreSQL with uuid type | Native UUID | Schema expresses exact type |
| Database without native UUID, prioritizing compactness | 16-byte binary | Saves storage space |
| Logs and traces | Canonical String | Inspectable by humans |
| Multi-language binary messages | 16 bytes with RFC byte order | Compact payload with explicit contract |
| URLs requiring short identifiers | URL-safe Base64 | 22 characters, requires dedicated schema |

There is no need to force the entire application to have only one physical representation. What matters is having a single adapter at each boundary, tested encode/decode rules, and keeping the original 128 bits unaltered.

## 25. Writing centralized conversion adapters

Do not scatter byte-order and validation logic across multiple repositories or services. Encapsulate conversions into a utility class with a clear contract:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;
import java.util.regex.Pattern;

public final class UuidCodec {
    private static final Pattern TEXT = Pattern.compile(
            "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
          + "[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
          + "[0-9a-fA-F]{12}");

    private UuidCodec() {
    }

    public static UUID parse(String value) {
        if (value == null || !TEXT.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid UUID text");
        }
        return UUID.fromString(value);
    }

    public static byte[] encode(UUID id) {
        if (id == null) {
            throw new IllegalArgumentException("UUID is required");
        }

        return ByteBuffer.allocate(16)
                .order(ByteOrder.BIG_ENDIAN)
                .putLong(id.getMostSignificantBits())
                .putLong(id.getLeastSignificantBits())
                .array();
    }

    public static UUID decode(byte[] bytes) {
        if (bytes == null || bytes.length != 16) {
            throw new IllegalArgumentException("Expected 16 bytes");
        }

        ByteBuffer buffer = ByteBuffer.wrap(bytes)
                .order(ByteOrder.BIG_ENDIAN);

        return new UUID(buffer.getLong(), buffer.getLong());
    }
}
```

This class centralizes canonical string format and byte order in one place. In real projects, add fixed test vectors, handle null per the API contract, and test interoperability with databases/consumers.

## 26. Testing compatibility with fixed test vectors

Using a fixed UUID lets multiple implementations verify the exact same byte sequence:

```java
UUID id = UUID.fromString(
        "550e8400-e29b-41d4-a716-446655440000");

byte[] bytes = UuidCodec.encode(id);

if (bytes.length != 16) {
    throw new AssertionError("Wrong UUID length");
}

UUID decoded = UuidCodec.decode(bytes);

if (!id.equals(decoded)) {
    throw new AssertionError("UUID conversion mismatch");
}

System.out.println(id);
```

In cross-system testing, record all three expected pieces of data:

- Canonical string.
- 16 bytes in hex according to the specified byte order.
- Two high/low longs if the system uses the UUID constructor.

Do not test encode/decode of only a single library, because an identical byte-swapping bug in both directions can still pass a round-trip test.

For the sample UUID in this lesson, the expected big-endian byte sequence is:

```text
55 0e 84 00 e2 9b 41 d4 a7 16 44 66 55 44 00 00
```

You can fix the test vector in Java:

```java
import java.util.Arrays;
import java.util.UUID;

UUID sample = UUID.fromString(
        "550e8400-e29b-41d4-a716-446655440000");

byte[] expected = {
        0x55, 0x0e, (byte) 0x84, 0x00,
        (byte) 0xe2, (byte) 0x9b, 0x41, (byte) 0xd4,
        (byte) 0xa7, 0x16, 0x44, 0x66,
        0x55, 0x44, 0x00, 0x00
};

if (!Arrays.equals(expected, UuidCodec.encode(sample))) {
    throw new AssertionError("Unexpected UUID byte order");
}
```

## 27. Migrating from string to binary or native UUID

When an existing schema stores UUIDs as strings and you want to migrate to binary/native:

1. Identify the current format and check for malformed data.
2. Write a migration reading canonical strings, parsing into UUID, and writing the new column.
3. Compare row counts, nulls, duplicates, and values after round-trip.
4. Create new indexes and benchmark queries on representative data.
5. Update writers/readers in phases, using versioning or dual-write if needed.
6. Drop the old column only after consumers and backups have been verified.

Do not change byte order during the same migration without test vectors. A single wrong representation change can make all foreign keys or events point to a different UUID.

If UUIDs are emitted outside the system, keep the wire format contract stable or version the API/message schema.

## 28. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Saying only "store 16-byte UUID" | Both sides may swap bytes differently | Specify big-endian/network order and test vectors |
| Sending UUID as a JSON number | Clients may lose bits due to precision limits | Use canonical string |
| Calling `UUID.fromString` without schema validation | Accepts out-of-contract formats or raises hard-to-control errors | Validate canonical shape and version if needed |
| Defaulting every UUID to v4 | Rejects other valid versions | Only check version when business rules require it |
| Thinking `randomUUID()` creates UUID v7 | Confuses version and index characteristics | This API generates UUID v4 |
| Using DB-specific byte order while exporting in standard order | Identifier gets altered | Explicit conversion adapter and documentation |
| Using CHAR(36) while ignoring padding/collation | Inconsistent comparison and parsing | Choose native/VARCHAR or handle padding |
| Converting to binary without checking length | Corrupted or truncated data | Require exactly 16 bytes |
| Using Base64 while still parsing as UUID text | Parse failure | Define a dedicated codec |
| Using UUID as an authorization token | Leaked IDs can lead to unauthorized access | Check authorization independently |
| Assuming UUID v7 always strictly increases | Clock skew or different generators break order | Use separate business timestamp/sequence when needed |
| Changing schema without versioning messages | Old consumers misread data | Planned migration and schema evolution |

## 29. Practice exercises

**Scenario:** A Java service generates order IDs, saves them to a database, and sends events to multiple consumers. One consumer uses Java, while another uses a language whose runtime does not preserve 128-bit integers accurately.

### Exercise A — Canonical string form

1. Generate a UUID using `UUID.randomUUID()`.
2. Call `toString()`.
3. Parse back using `UUID.fromString()`.
4. Write a validator checking the 8-4-4-4-12 groups.
5. Check version and variant per specific requirements.

### Exercise B — Binary form

1. Convert the UUID into 16 bytes using the two longs.
2. Specify big-endian for the 16 bytes.
3. Convert back into a UUID.
4. Use a fixed test vector to verify the byte sequence.
5. Try an implementation in another language and confirm identical results.

### Exercise C — Database and JDBC

1. Create a table using native UUID if the database supports it.
2. Create a 16-byte binary column variant.
3. Use setObject/getObject with a driver supporting UUID.
4. Use setBytes/getBytes for the binary schema.
5. Measure index size and query time on sample data.

### Exercise D — REST and events

1. Design the JSON UUID field as a string.
2. Pass the UUID through a URL path.
3. Design event schemas using String and bytes.
4. Verify consumers do not convert the UUID into a number.
5. Version the schema if changing representations.

### Exercise E — Version, ordering, and privacy

1. Generate a UUID v4 with randomUUID.
2. Read version and variant.
3. Study UUID v7 per RFC 9562 and the generator in use.
4. Check byte/index ordering in an actual database.
5. Analyze time metadata and verify access authorization independently of UUID.

**Completion criteria:** choose the right representation for each boundary, convert all 128 bits accurately, standardize byte order, map JDBC/JSON safely, check version per business rules, and maintain cross-system test vectors.

## 30. Key takeaways

- A UUID is a 128-bit identifier; Java uses `java.util.UUID` with two 64-bit long parts.
- Canonical strings have 32 hex digits, hyphens in 8-4-4-4-12 groups, and length 36 characters.
- Use `toString()` to output canonical text and `fromString()` to parse; validate format per the communication contract.
- Binary UUIDs have exactly 16 bytes; specify byte order, high/low order, and test vectors.
- `ByteBuffer.BIG_ENDIAN` with most-significant bits before least-significant bits provides a clear byte-order codec.
- Prefer native UUID types when the database/driver supports them; otherwise choose VARCHAR/CHAR or BINARY(16) as needed.
- JSON/REST should use canonical strings; do not send UUIDs as JSON numbers.
- JDBC `setObject/getObject(UUID.class)` depends on the driver; fall back to String or byte[] per schema.
- Unpadded URL-safe Base64 is a custom encoding, not canonical UUID text.
- `UUID.randomUUID()` generates UUID v4; do not assume it is UUID v7.
- UUID v7 per RFC 9562 has a timestamp at the front, which can aid index locality while exposing approximate creation time.
- Do not assume sort order across every database, byte encoding, and UUID.compareTo shares the same time contract.
- A UUID is an identifier, not a secret or authorization mechanism.
- Any representation change requires adapters, migrations, schema versioning, and test vectors.

### Standard references

- [Java SE API — UUID](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html)
- [Java SE API — ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html)
- [Java SE API — ByteOrder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteOrder.html)
- [Java SE API — Base64](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Base64.html)
- [Java SE API — JDBC PreparedStatement](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html)
- [RFC 9562 — Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562.html)
