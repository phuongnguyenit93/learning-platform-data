# Structure of a 128-Bit UUID

A UUID (Universally Unique Identifier) is a 128-bit identifier commonly used to identify records, resources, or events across multiple processes and distributed systems. A UUID can be represented as a standard hexadecimal string consisting of 32 hex digits and 4 hyphens, or as 16 binary bytes.

A UUID is not just a long random number. Its bit structure has fields reserved for version and variant; how a UUID is generated also determines whether the remaining bits carry random data, a timestamp, or a name hash value. Understanding the 128-bit layout helps in reading UUIDs, checking the UUID type, converting accurately between text and binary, and storing them consistently across Java and databases or other services.

Java has provided the `java.util.UUID` class since Java 5. Core APIs such as `randomUUID()`, `fromString()`, `toString()`, `version()`, and `variant()` are still used in modern Java.

## 1. A UUID has 128 bits

A UUID has exactly 128 bits, equivalent to 16 bytes. When represented in hexadecimal, each hex digit represents 4 bits, so 32 hex digits are required:

\[
128\text{ bit} = 16\text{ byte} = 32\text{ hexadecimal digits}
\]

The standard string representation has 5 groups, separated by 4 hyphens:

```text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
```

Example:

```text
123e4567-e89b-42d3-a456-426614174000
```

The groups have the following lengths:

| Group | Hex digits | Bits |
| --- | ---: | ---: |
| Group 1 | 8 | 32 |
| Group 2 | 4 | 16 |
| Group 3 | 4 | 16 |
| Group 4 | 4 | 16 |
| Group 5 | 12 | 48 |
| **Total** | **32** | **128** |

Hyphens only help humans read and split fields. They do not occupy bits in the UUID and are not stored in the 16-byte binary form.

## 2. Where are version and variant located?

Two important positions in a UUID according to the RFC layout are:

- **Version:** the highest 4 bits of the third group in the canonical string.
- **Variant:** the highest bits of the fourth group, used to determine the UUID layout/standard group.

It can be viewed in general form:

```text
xxxxxxxx-xxxx-Vxxx-Rxxx-xxxxxxxxxxxx
            ^    ^
            |    +-- Variant field bắt đầu tại bit cao của nhóm 4
            +------- Version nibble (4 bit)
```

In the example string `123e4567-e89b-42d3-a456-426614174000`:

- The digit `4` at the start of the third group indicates version 4.
- The digit `a` at the start of the fourth group has its two highest bits as `10`, identifying the IETF/RFC variant.

Version describes how the UUID is generated or how its data is laid out. Variant describes how the layout is interpreted. These two concepts are not interchangeable.

### 2.1. Common variants

In the Java API, `UUID.variant()` returns a variant code:

| Return value | Meaning |
| ---: | --- |
| 0 | NCS backward compatibility |
| 2 | IETF variant, used for RFC-compliant UUIDs |
| 6 | Microsoft compatibility |
| 7 | Reserved for future definition |

Modern applications typically work with the IETF variant. Do not infer that a UUID is valid just because a string has 36 characters; if you need to accept a specific profile, check the variant and version according to the data contract.

### 2.2. Common versions in modern systems

RFC 9562 describes the current UUID layouts. Some common versions:

| Version | Formation | Use case |
| ---: | --- | --- |
| 3 | Hash name with MD5 along with namespace | Deterministic identifier when namespace and name are the same |
| 4 | Random data | Independent identifier, no time ordering needed |
| 5 | Hash name with SHA-1 along with namespace | Deterministic identifier when namespace and name are the same |
| 7 | Unix timestamp in milliseconds combined with remaining data | Identifier that tends to sort by creation time |
| 8 | Custom layout according to an agreed profile | Systems needing custom UUID formats per RFC |

Versions 4 and 7 are often considered for new identifiers: v4 prioritizes randomness; v7 places the timestamp at the front to support time ordering. Versions 3 and 5 are useful when deterministic results from a namespace and name are needed. Do not use name-based UUIDs as an authentication mechanism or security signature.

The UUID class available since Java 5 directly provides v4 and name-based v3 generators. Generating UUID v7 depends on modern JDK APIs or libraries supporting RFC 9562; do not infer that every Java 5 runtime has a v7 generator just because both are represented by the 128-bit UUID class.

## 3. The two 64-bit halves in java.util.UUID

The `java.util.UUID` class represents 128 bits via two `long` values:

- `getMostSignificantBits()` returns the high 64 bits.
- `getLeastSignificantBits()` returns the low 64 bits.

These two values are two 64-bit patterns. Because `long` in Java is signed, one half may be printed as a negative number; that does not mean the UUID is a negative number as an identifier concept.

With the canonical string, the boundary between the two halves lies after the third group:

```text
xxxxxxxx-xxxx-xxxx | xxxx-xxxxxxxxxxxx
      64 bit cao   |    64 bit thấp
```

Example reading the two halves:

```java
UUID id = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

long most = id.getMostSignificantBits();
long least = id.getLeastSignificantBits();

System.out.println(Long.toHexString(most));
System.out.println(Long.toHexString(least));
```

Do not use arithmetic operations such as absolute value to interpret the two `long` values. Treat them as bit patterns and use bitwise operations or hexadecimal when inspection is needed.

## 4. Reading version and variant in Java

UUID accessors help read metadata from the bit structure without writing masks manually:

```java
UUID id = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

System.out.println(id.version()); // 4
System.out.println(id.variant()); // 2
```

`version()` returns the version nibble. `variant()` returns the variant code according to Java's convention. Both methods only read existing bits; they do not prove that the UUID generation source is trustworthy or that the UUID has not been forged.

When receiving a UUID from outside, check the version/variant if the application only accepts one profile. For example, a data field defined to accept only UUID v4 should not silently accept any other version.

## 5. Generating and parsing UUIDs with the Java 5 API

The `UUID` class has existed since Java 5. These foundational APIs remain useful:

| API | Purpose |
| --- | --- |
| `UUID.randomUUID()` | Generates a version 4 UUID using a random source |
| `UUID.nameUUIDFromBytes(byte[])` | Generates a version 3 UUID from name bytes |
| `UUID.fromString(String)` | Parses a string UUID representation |
| `uuid.toString()` | Produces the canonical string representation |
| `uuid.version()` | Reads the version |
| `uuid.variant()` | Reads the variant |
| `uuid.getMostSignificantBits()` | Gets the high 64 bits |
| `uuid.getLeastSignificantBits()` | Gets the low 64 bits |

Example generating a v4 UUID and converting via string:

```java
UUID id = UUID.randomUUID();
String text = id.toString();
UUID parsed = UUID.fromString(text);

System.out.println(id.equals(parsed)); // true
```

`randomUUID()` returns a version 4 UUID. The bits reserved for version and variant are set according to the corresponding layout; the remaining bits are generated from the JDK's random source.

`nameUUIDFromBytes()` generates a version 3 UUID using MD5 from the input bytes. When using this API, the application must define the encoding and how to combine the namespace with the name so that systems produce the same result. Do not pass strings using the machine's default charset because results can differ across environments.

## 6. Structure of UUID version 4

UUID v4 reserves most bits for random data:

| Component | Bits |
| --- | ---: |
| Version | 4 |
| Variant | 2 |
| Random bits | 122 |
| **Total** | **128** |

Version and variant occupy 6 fixed bits according to the layout; the remaining 122 bits are randomly generated. This is why UUID v4 has a very large value space.

In Java:

```java
UUID id = UUID.randomUUID();

if (id.version() != 4) {
    throw new IllegalStateException("Expected UUID v4");
}
```

UUID v4 does not encode a directly readable timestamp in its layout. Do not rely on the lexicographical order of UUID v4 to infer creation order.

## 7. Structure of UUID version 7

UUID v7 is defined by RFC 9562 for cases where identifiers ordered close to creation time are desired. Main fields:

| Component | Bits |
| --- | ---: |
| Unix timestamp milliseconds | 48 |
| Version | 4 |
| Rand A | 12 |
| Variant | 2 |
| Rand B | 62 |
| **Total** | **128** |

The 48-bit timestamp sits at the beginning of the UUID. Therefore, when stored or compared in standard byte order, UUID v7 tends to sort by time. The remaining bits can contain random data or a monotonic increment mechanism depending on the RFC-compliant implementation.

Do not infer that all UUID v7 values have a strict global total order:

- Multiple UUIDs can be generated within the same millisecond.
- System clocks can be adjusted or drift across machines.
- Implementations of the remaining bits may vary.
- Database commit order does not necessarily match UUID generation order.

V7 is suitable when reducing time-based data dispersion in indexes or supporting sorting close to creation time. If you only need identifiers without a timestamp, UUID v4 remains a simple choice.

## 8. Name-based UUIDs and namespaces

UUID v3 and v5 are generated from a namespace together with an input name. The same namespace and the same input byte sequence will produce the same UUID:

- V3 uses MD5.
- V5 uses SHA-1.

This is a deterministic property, useful when multiple systems need to reproduce the same identifier from a canonical name. However, the result depends strictly on the input bytes, not merely the string display form:

```java
static UUID customerId(UUID namespace, String name)
        throws UnsupportedEncodingException {
    byte[] nameBytes = name.getBytes("UTF-8");

    ByteBuffer input = ByteBuffer.allocate(16 + nameBytes.length);
    input.order(ByteOrder.BIG_ENDIAN);
    input.putLong(namespace.getMostSignificantBits());
    input.putLong(namespace.getLeastSignificantBits());
    input.put(nameBytes);

    return UUID.nameUUIDFromBytes(input.array());
}
```

The code concatenates the 16 bytes of the namespace before the name bytes in big-endian order, uses UTF-8 explicitly, and declares the checked exception of `getBytes(String)`. In a real class, you need to import `java.io.UnsupportedEncodingException`, `java.nio.ByteBuffer`, `java.nio.ByteOrder`, and `java.util.UUID`. For v3, Java's standard method applies MD5 over all concatenated bytes. If the system requires UUID v5, implement it according to the specification or use an appropriate library; do not substitute v5 with `nameUUIDFromBytes()` because that Java method generates v3.

A name-based UUID is not a password hash, authentication token, or MAC. MD5/SHA-1 in name-based formats serve compatible naming rules and do not provide confidentiality or attack resistance for security purposes.

## 9. Converting a UUID to 16 bytes

When transmitting over binary protocols or storing in binary columns, a UUID is usually converted to exactly 16 bytes. Specify the byte order clearly. With big-endian order, the most significant byte of each `long` half is written first:

```java
static byte[] toBytes(UUID uuid) {
    ByteBuffer buffer = ByteBuffer.allocate(16);
    buffer.order(ByteOrder.BIG_ENDIAN);
    buffer.putLong(uuid.getMostSignificantBits());
    buffer.putLong(uuid.getLeastSignificantBits());
    return buffer.array();
}
```

Reading it back:

```java
static UUID fromBytes(byte[] bytes) {
    if (bytes == null || bytes.length != 16) {
        throw new IllegalArgumentException(
                "A UUID must contain exactly 16 bytes");
    }

    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    buffer.order(ByteOrder.BIG_ENDIAN);

    long most = buffer.getLong();
    long least = buffer.getLong();
    return new UUID(most, least);
}
```

`ByteBuffer` uses big-endian by default, but setting it explicitly makes the byte order contract easy to read and avoids relying on maintainer assumptions. Both functions use APIs available in Java 5.

### 9.1. Do not mix byte orders across systems

Some libraries or platforms have different conventions for storing UUID bytes, especially when mapping historical fields as integers. If Java writes 16 big-endian bytes while another service interprets certain fields as little-endian, the same UUID may display as a different string.

An integration contract should clearly specify:

- Whether the UUID is transmitted as canonical text or 16 bytes.
- If binary, the byte order of the 16 bytes.
- The order of the two 64-bit halves.
- How to convert between binary and canonical text.
- Fixed test vectors for both sides to verify identical results.

Do not rely on type names like GUID or UUID to guess a driver's or database's byte order. Check the documentation of the library being used and verify with test vectors.

## 10. Storing UUIDs in a database

Systems store UUIDs in one of two common forms:

| Storage form | Logical size | Characteristics |
| --- | ---: | --- |
| 16-byte binary | 16 bytes | Compact, requires agreed byte order |
| Canonical text | 36 characters | Easy to read and exchange, takes more space |

If the database has a native UUID type, prefer that type when the driver and ecosystem support the right semantics. If using binary, define the byte order; if using text, standardize letter casing and canonical format at the system boundary.

UUID v4 scatters random values across the key space. UUID v7 has a leading timestamp portion so it can improve time-based index locality, but it must be evaluated on the actual database and workload. Do not pick a version based solely on a generic performance assumption.

## 11. Reading and validating canonical strings

A canonical string has 36 characters: 32 hex digits and 4 hyphens at fixed positions. Example:

```java
String text = "123e4567-e89b-42d3-a456-426614174000";
UUID id = UUID.fromString(text);

System.out.println(id.toString());
System.out.println(id.version()); // 4
System.out.println(id.variant()); // 2
```

`fromString()` parses the UUID representation according to the JDK's contract. If the application requires input to be strictly in the 36-character canonical form, you can validate the canonical form separately at the API boundary, then parse:

```java
static UUID parseCanonicalUuid(String text) {
    if (text == null || text.length() != 36) {
        throw new IllegalArgumentException("Invalid UUID length");
    }

    UUID id = UUID.fromString(text);
    if (!id.toString().equalsIgnoreCase(text)) {
        throw new IllegalArgumentException("UUID is not canonical");
    }
    return id;
}
```

This check accepts uppercase or lowercase hex letters but requires canonical grouping. If the protocol requires strictly lowercase, replace the check with `id.toString().equals(text)`.

## 12. A UUID is not an integer for arbitrary arithmetic

A UUID can be viewed as 128 bits, but its meaning is an identifier. Avoid:

- Adding or subtracting UUIDs like sequence numbers.
- Truncating half of a UUID to use as a new ID without a specification.
- Using part of a UUID as an access permission.
- Assuming all versions contain a timestamp or random data.
- Arithmetic comparison on the two signed `long`s as a substitute for the defined UUID ordering.

If ordering is needed, clearly define whether you are comparing canonical text, 16 bytes in a specific byte order, or a comparator following a specific version's structure. If an incrementing sequence is needed, a UUID does not automatically replace a database sequence generator.

## 13. Collision and the meaning of 128 bits

The UUID space has `2^128` total bit patterns, though a version reserves some bits for metadata so the number of usable values is smaller. With UUID v4, the remaining 122 bits are random according to the standard layout.

The large space makes collision probability very low in typical systems, yet not zero. Systems storing UUIDs as primary keys should still have a unique constraint and handle duplicate-key inserts with an appropriate retry mechanism.

A 128-bit length also does not automatically make a UUID a secret. An identifier can be observed in URLs, logs, telemetry, or network messages. Resource access permissions must be checked independently of whether the caller knows the UUID.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking a UUID string has 36 bytes of data | Confusing hyphens with identifier bits | Distinguish 36-character text from 16-byte binary |
| Thinking version and variant are the same field | Misreading layout or accepting the wrong profile | Check `version()` and `variant()` separately |
| Thinking the two longs are ordinary signed numbers | Misinterpreting when one half is negative | Treat them as 64-bit bit patterns |
| Assuming UUID v4 has a timestamp | Wrongly inferring creation order | V4 uses random bits, does not encode a timestamp |
| Thinking UUID v7 always has strict global ordering | Fails on same-millisecond creation or clock skew | Treat as time-ordered by design, not a replacement for sequences |
| Using `nameUUIDFromBytes()` to generate UUID v5 | Generates version 3 instead of version 5 | Choose the algorithm matching the version and specification |
| Using default charset for name-based UUID | Same name can become different bytes across machines | Choose UTF-8 or the specified encoding |
| Not agreeing on byte order | Two systems read different UUIDs | Specify big-endian/field order and test vectors |
| Using UUID as an authentication secret | Exposed identifier can be reused as a credential | Use a separate secret token and authorization |
| Assuming 128 bits completely eliminates collisions | Missing unique constraint handling | Keep unique constraints and controlled retries |
| Trusting any parseable string matches the accepted version | Accepting wrong-profile UUIDs | Check canonical form, variant, and version per contract |

## 15. Practice exercises

### Exercise 1 — UUID size

How many bits, how many bytes, and how many hex digits does a UUID have in a canonical string?

**Answer:** 128 bits, 16 bytes, 32 hex digits; the canonical string is 36 characters long due to the 4 added hyphens.

### Exercise 2 — Identifying version and variant

For the string `123e4567-e89b-42d3-a456-426614174000`, what are the version and variant in Java?

**Answer:** version is 4; variant is 2 (IETF/RFC variant).

### Exercise 3 — The two long halves

Which two UUID methods return the high 64 bits and the low 64 bits?

**Answer:** `getMostSignificantBits()` returns the high 64 bits; `getLeastSignificantBits()` returns the low 64 bits.

### Exercise 4 — Converting to binary

How many bytes is a UUID stored as? Why must byte order be specified?

**Answer:** 16 bytes. Both sides must agree on the byte order to reconstruct the exact same two bit halves and the same canonical UUID.

### Exercise 5 — Version 4

How many bits are dedicated to randomness in UUID v4 per the standard layout?

**Answer:** 122 bits; 4 version bits and 2 variant bits are reserved for metadata.

### Exercise 6 — Version 7

How many bits does the UUID v7 timestamp occupy and where is it located?

**Answer:** 48 bits of Unix timestamp in milliseconds located at the beginning of the UUID, supporting approximate time ordering.

### Exercise 7 — Java API

Which kind of name-based UUID does `UUID.nameUUIDFromBytes()` generate? Is it an API for creating v5?

**Answer:** This API generates a version 3 UUID using MD5; it is not an API for creating version 5.

### Exercise 8 — Input validation

An endpoint only accepts IETF variant UUID v4. What should be checked after parsing?

**Answer:** check `version() == 4` and `variant() == 2`, and also apply canonical form validation if required by the API contract.

## Key takeaways

- A UUID has 128 bits = 16 bytes = 32 hex digits; the canonical form has 36 characters because of 4 added hyphens.
- Version is in the highest 4 bits of the third group; variant is in the highest bits of the fourth group.
- `java.util.UUID` represents 128 bits using two `long`s: most significant and least significant.
- `version()` and `variant()` read layout metadata, not generation source or access permissions.
- `randomUUID()` creates UUID v4; `nameUUIDFromBytes()` creates UUID v3. Do not confuse the v3 API with v5.
- UUID v4 has 122 random bits; UUID v7 places a 48-bit timestamp at the front and supports approximate time ordering.
- When converting to binary, use 16 bytes and specify byte order clearly; do not assume all drivers use the same order.
- A UUID does not replace business sequences, secret credentials, or authorization checks.
- Validate canonical form, version, and variant per contract; maintain unique constraints to handle collisions.
