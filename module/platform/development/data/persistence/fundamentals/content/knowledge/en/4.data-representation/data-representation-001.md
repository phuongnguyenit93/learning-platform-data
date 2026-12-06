# Logical Data and Physical Byte Representation

A Java application may work with an order that has ID `42`, quantity `3`, amount `125000.50`, and item name `"Cà phê"`. To a developer, these are **values with business meaning**. However, when transmitting them over a network or saving them to a file, the system must convert those values into a **sequence of bytes**. A database must also organize information onto storage media according to a specific physical representation.

These two perspectives answer two different questions:

- **What is logical data?** Which value is being represented, what type does it have, and what meaning and constraints apply to it?
- **What is physical byte representation?** Into which bytes is that value encoded, how are its boundaries delimited, and by what rules is it reinterpreted?

This lesson belongs to the **Data Representation** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. Understanding this distinction helps learners design data models and schemas, understand query and index choices, handle serialization, design persistence boundaries in Java, and prepare for topics such as transactions, concurrency control, schema evolution, security, backup, and performance.

## 1. The Same Data Has Multiple Representation Layers

Consider a product:

~~~text
Product ID:  42
Name:        Cà phê
Quantity:    3
Unit price:  125000.50 VND
~~~

At the business layer, the system might describe the product through a structure:

~~~java
import java.math.BigDecimal;

public record Product(
    long id,
    String name,
    int quantity,
    BigDecimal unitPrice
) {}
~~~

A version exchanged over an API might be JSON:

~~~json
{
  "id": 42,
  "name": "Cà phê",
  "quantity": 3,
  "unitPrice": "125000.50"
}
~~~

JSON is text that can be UTF-8 encoded into bytes to send over a network or write to a file. Placing `unitPrice` as a string is **an API contract decision** to avoid certain decimal issues when the receiving side uses floating-point numbers; other systems may use a JSON number along with exact decimal handling rules.

In a relational database, we might declare:

~~~sql
CREATE TABLE products (
    id         BIGINT PRIMARY KEY,
    name       VARCHAR(200) NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    unit_price DECIMAL(19, 2) NOT NULL CHECK (unit_price >= 0)
);
~~~

These three forms can represent **the same product logically**, yet they **do not share the same byte layout**. Java stores objects according to its runtime mechanism, JSON uses text, and the database engine decides how rows, columns, indexes, pages, and logs are represented on disk.

~~~mermaid
flowchart TD
    A["Business meaning: product 42"] --> B["Logical model: ID, name, quantity, unit price"]
    B --> C["Java object"]
    B --> D["Row in SQL table"]
    B --> E["JSON / data transfer format"]
    C --> F["JVM internal representation"]
    D --> G["Data pages, indexes, and logs managed by DB"]
    E --> H["UTF-8 bytes or binary format"]
    F --> I["Computer memory"]
    G --> J["Files / storage devices"]
    H --> K["Network or storage devices"]
~~~

A logical schema does not uniquely determine a physical representation. Two database management systems can produce the exact same result for a `SELECT` query while having completely different page formats, indexes, and write-ahead logs.

## 2. Logical Data: Values, Types, Relationships, and Invariants

**Logical data** describes data in terms of values and rules that are meaningful to the application, without depending directly on byte locations in RAM or on disk.

For the `Product` object, the logical elements include:

| Component | Logical Meaning | Example |
| --- | --- | --- |
| Identifier | Distinguishes products | `id = 42` |
| Text | Displayable name for users | `name = "Cà phê"` |
| Integer | Number of units | `quantity = 3` |
| Decimal | Monetary amount requiring decimal precision | `unitPrice = 125000.50` |
| Constraint | Valid business values | Non-negative quantity and unit price |
| Relationship | Links to orders, categories, inventory | Product ID referenced from order lines |

A value cannot be fully understood solely from its bytes. The byte sequence `00 00 00 2A` may mean the integer **42** when read as a 32-bit big-endian integer, or it may be four binary bytes of an identifier, part of an image, or compressed data.

**Types and schemas provide the context to interpret bytes.** At a minimum, you must know the encoding, length, byte order, field identification rules, and format version.

It is also important to distinguish:

- **Domain model:** objects and rules such as "sold quantity must not exceed available stock."
- **Logical data model:** structures, field types, keys, relationships, and constraints.
- **Physical representation:** bytes, ordering, pages, storage records, and access mechanisms.

A logical constraint can be enforced across multiple layers: Java validation, business checks, and database `CHECK` or foreign keys. Choosing how bytes are stored does not by itself guarantee that the constraint always holds.

## 3. What Is a Byte, and Why Are Decoding Rules Required?

A **byte** is an information unit consisting of **8 bits** in most modern computing systems; a single byte has 256 possible bit patterns, from `00000000` to `11111111`. These patterns are commonly written concisely in **hexadecimal (base 16)**:

~~~text
Binary:  0010 1010
Hex:     2A
Decimal: 42 (if interpreted as an 8-bit unsigned integer)
~~~

Bytes themselves **do not carry labels saying "this is a name," "this is a price," or "this is a timestamp."** A program needs conventions to read the data.

For example:

~~~text
Bytes: 34 32
ASCII/UTF-8 decoding: string "42"
16-bit big-endian integer decoding: number 13362
~~~

The two bytes `34 32` in hex are the characters `'4'` and `'2'` when read as ASCII/UTF-8. However, when combined as an unsigned 16-bit big-endian integer, they represent `0x3432 = 13362`. Meaning depends on the **decoding contract**, not on where the bytes were stored.

### Bits, Bytes, and File Formats

A file is simply a sequence of bytes from the perspective of the reading program. Extensions like `.json`, `.png`, or `.bin` suggest a format but do not guarantee valid content. To read accurately, you need to:

1. Know or detect the **format**.
2. Know the **format version**.
3. Determine **field lengths and boundaries**.
4. Decode according to **charset/endianness/data type**.
5. Verify **integrity and constraints** before passing data into business processing.

Some formats have **magic bytes** at the beginning to identify the file type; other formats use external metadata. There is no universal layout that applies to every storage system.

## 4. Integers: Same Value, Multiple Byte Encodings

The logical value **42** can be represented in multiple formats:

| Representation | Illustrative Bytes | Size | Notes |
| --- | --- | ---: | --- |
| ASCII/UTF-8 text `"42"` | `34 32` | 2 bytes | Two digit characters |
| 8-bit unsigned integer | `2A` | 1 byte | Value range 0–255 |
| 32-bit big-endian integer | `00 00 00 2A` | 4 bytes | Most significant byte first |
| 32-bit little-endian integer | `2A 00 00 00` | 4 bytes | Least significant byte first |
| 64-bit big-endian integer | `00 00 00 00 00 00 00 2A` | 8 bytes | Wider bit width |

In Java, `byte` is an **8-bit signed integer** (range `-128` to `127`). `int` is understood at the language level as a **32-bit signed integer**, and `long` is **64-bit signed**. The rules for encoding into a byte sequence outside the JVM must be explicitly specified rather than inferred from declaring `int`.

### Endianness: Byte Order

For the integer `0x01020304`:

~~~text
Big-endian:     01 02 03 04
Little-endian:  04 03 02 01
~~~

In big-endian, the most significant byte comes first; little-endian places the least significant byte first. If one side writes little-endian and the receiver reads big-endian, the decoded value will differ.

Java's `ByteBuffer` allows explicit control over byte order:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.HexFormat;

int value = 0x01020304;

byte[] big = ByteBuffer.allocate(Integer.BYTES)
    .order(ByteOrder.BIG_ENDIAN)
    .putInt(value)
    .array();

byte[] little = ByteBuffer.allocate(Integer.BYTES)
    .order(ByteOrder.LITTLE_ENDIAN)
    .putInt(value)
    .array();

System.out.println(HexFormat.of().formatHex(big));    // 01020304
System.out.println(HexFormat.of().formatHex(little)); // 04030201

int restored = ByteBuffer.wrap(big)
    .order(ByteOrder.BIG_ENDIAN)
    .getInt();

System.out.println(restored == value); // true
~~~

`ByteBuffer` uses big-endian by default, but declaring it explicitly lets readers know the contract and prevents mistakes when integrating with other systems.

### Negative Numbers and Overflow

Java signed integers use **two's complement representation**. In a 32-bit representation, `-1` has the bits `11111111` repeated across four bytes, commonly written in hex as `FF FF FF FF`. If those same bytes are read as a 32-bit unsigned integer, the result is `4,294,967,295`. This is another example showing **same bytes, different type and meaning**.

When choosing a numeric type, you must control:

- Value range and the possibility of overflow during calculations.
- Signed/unsigned semantics when interfacing with non-Java binary formats.
- Bit width and byte order.
- Rules for representing nonexistent or invalid values.

Do not arbitrarily use a special value such as `-1` to signify `NULL` if the data contract has not explicitly specified it, because `-1` may be valid data in another domain.

## 5. Decimals: Do Not Confuse Monetary Values with Binary Floating-Point

Many business domains require **exact** decimal numbers, such as money, taxes, unit prices, or measured quantities. Java's `float` and `double` types use IEEE 754 binary floating-point; many decimal numbers like `0.1` cannot be represented finitely and exactly in this binary form.

~~~java
System.out.println(0.1 + 0.2); // 0.30000000000000004
~~~

For money, consider:

- **`BigDecimal` in Java**, constructed from a decimal string or an appropriate factory method; do not use `new BigDecimal(0.1)` if you want to represent the exact decimal value 0.1.
- **`DECIMAL(p, s)` / `NUMERIC` in SQL** to express decimal numbers with managed precision and scale.
- **Smallest-unit integers** (for example, dong or cents) if the unit, range, and arithmetic operations are clearly defined.

Example:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal price = new BigDecimal("125000.50");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = price.multiply(quantity)
    .setScale(2, RoundingMode.UNNECESSARY);

System.out.println(total.toPlainString()); // 375001.50
~~~

If designing your own binary format, you can represent a value as **unscaled integer + scale**. For example:

~~~text
Logical value:  125000.50
Unscaled value: 12500050
Scale:          2
Decoding:       12500050 × 10^(-2) = 125000.50
~~~

That is only **one convention**; how a database physically stores `DECIMAL` may differ and should not be guessed from how Java stores `BigDecimal`. You also need to specify rounding rules, currency units, and how value range overflow is handled.

## 6. Character Strings: Unicode, Charset, and Byte Count

The logical string `"Cà phê"` consists of Unicode characters. To store or transmit it, we must choose a **character encoding** such as UTF-8.

UTF-8 represents each Unicode code point using 1–4 bytes. Therefore, **the number of characters does not necessarily equal the number of bytes**. For example:

| Logical Value | UTF-8 Bytes (hex) | Size |
| --- | --- | ---: |
| `"A"` | `41` | 1 byte |
| `"é"` (U+00E9) | `C3 A9` | 2 bytes |
| `"ắ"` (U+1EAF) | `E1 BA AF` | 3 bytes |
| `"😀"` (U+1F600) | `F0 9F 98 80` | 4 bytes |

In Java:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

String value = "Cà phê";
byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);

System.out.println(utf8.length);                      // Number of UTF-8 bytes
System.out.println(HexFormat.of().formatHex(utf8));  // Binary data in hex form

String restored = new String(utf8, StandardCharsets.UTF_8);
System.out.println(restored.equals(value));          // true
~~~

Java's `String.length()` counts **UTF-16 code units**, not Unicode code points and not UTF-8 bytes. For example, the emoji `"😀"` occupies **2 UTF-16 code units**, **1 code point**, and **4 UTF-8 bytes**.

~~~java
String emoji = "😀";

System.out.println(emoji.length()); // 2 UTF-16 code units
System.out.println(emoji.codePointCount(0, emoji.length())); // 1 code point
System.out.println(emoji.getBytes(StandardCharsets.UTF_8).length); // 4 bytes
~~~

### Unicode Normalization: Looking Identical Does Not Guarantee Identical Bytes

The character **é** can be represented by a single code point U+00E9 or by the letter `e` U+0065 combined with the acute accent U+0301. They may render identically yet have different code point sequences and different UTF-8 bytes.

~~~java
import java.text.Normalizer;

String composed = "\u00E9";       // U+00E9
String decomposed = "e\u0301";    // U+0065 + U+0301

System.out.println(composed.equals(decomposed)); // false
System.out.println(
    Normalizer.normalize(decomposed, Normalizer.Form.NFC)
        .equals(composed)
); // true
~~~

This matters when comparing strings, generating keys, computing hashes, checking duplicates, or generating digital signatures. How a database compares strings also depends on **collation** and configuration; never assume every database treats both encodings as equal.

### Encoding Errors and Security

If one side uses UTF-8 while the receiver guesses a different charset, Vietnamese names can suffer character corruption (*mojibake*). For untrusted data, you must define a policy for handling invalid byte sequences: report an error or replace characters. Arbitrary binary data **should not be converted into a `String` using the default charset** with the expectation of lossless recovery.

If you need to represent arbitrary bytes as text, you can use **hex** or **Base64** according to an established contract; Base64 is a **representation encoding**, not compression or security encryption.

## 7. Field Boundaries: How Many Bytes Make Up a Value?

Suppose you have bytes representing:

~~~text
Product(id=42, name="Cà phê", quantity=3)
~~~

If `id`, `name`, and `quantity` are written back-to-back, the receiver must know:

- How many bytes long is `id`?
- How many bytes long is `name`?
- Can any field be absent or `NULL`?
- Which field comes first, and which comes next?
- Does the format change between old and new versions?

Common delimiting approaches:

| Approach | Example | Advantages / Limitations |
| --- | --- | --- |
| **Fixed length** | `id` is always 8 bytes | Fast to read, but unsuitable for variable-length strings |
| **Length prefix** | Byte count of string + UTF-8 bytes of string | Exact boundaries known; must reject negative/excessive lengths |
| **Delimiter** | Newline between text records | Human-readable; requires escaping if data contains the delimiter |
| **Tag–length–value** | Field tag + length + content | Allows flexible field additions if well-designed |
| **External schema** | Avro/Protobuf with schema | Structured with versioning rules; requires schema coordination |
| **Standard file structures** | JSON, CSV, XML, Parquet | Existing rules and tooling; still requires encoding/type control |

For a custom-built format, you must publish at a minimum the **endianness, field widths, charset, NULL representation, size limits, versioning, and extension rules**. Missing any of these can render data written today unreadable in the future.

## 8. Java Example: Encoding a Logical Record into a Versioned Byte Sequence

Let us design an **illustrative format** for an inventory record:

~~~text
ProductStock(id: long, quantity: int, name: String)
~~~

The chosen byte layout, in order:

| Field | Length | Interpretation |
| --- | ---: | --- |
| Magic `DPF1` | 4 bytes | Identifies the data type |
| Format version | 2 bytes | 16-bit big-endian integer, currently `1` |
| ID | 8 bytes | 64-bit big-endian integer |
| Quantity | 4 bytes | 32-bit big-endian integer |
| Name length | 4 bytes | UTF-8 byte count of the name, not character count |
| Name bytes | `name length` bytes | UTF-8 encoded name string |

This is a **custom application-defined format** for illustration; it is not the storage layout of PostgreSQL, MySQL, or default Java serialization.

A Java class using standard JDK APIs:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class StockCodec {
    private static final int MAGIC = 0x44504631; // ASCII "DPF1"
    private static final short VERSION = 1;
    private static final int MAX_NAME_BYTES = 1024;
    private static final int HEADER_BYTES =
        Integer.BYTES + Short.BYTES + Long.BYTES
        + Integer.BYTES + Integer.BYTES;

    public record ProductStock(long id, int quantity, String name) {}

    public static byte[] encode(ProductStock stock) {
        if (stock == null || stock.name() == null
                || stock.quantity() < 0) {
            throw new IllegalArgumentException("Invalid record");
        }

        byte[] nameBytes =
            stock.name().getBytes(StandardCharsets.UTF_8);

        if (nameBytes.length > MAX_NAME_BYTES) {
            throw new IllegalArgumentException("Name too long");
        }

        ByteBuffer buffer = ByteBuffer
            .allocate(HEADER_BYTES + nameBytes.length)
            .order(ByteOrder.BIG_ENDIAN);

        buffer.putInt(MAGIC);
        buffer.putShort(VERSION);
        buffer.putLong(stock.id());
        buffer.putInt(stock.quantity());
        buffer.putInt(nameBytes.length);
        buffer.put(nameBytes);

        return buffer.array();
    }

    public static ProductStock decode(byte[] data)
            throws CharacterCodingException {
        if (data == null || data.length < HEADER_BYTES) {
            throw new IllegalArgumentException("Missing header");
        }

        ByteBuffer buffer = ByteBuffer.wrap(data)
            .order(ByteOrder.BIG_ENDIAN);

        if (buffer.getInt() != MAGIC) {
            throw new IllegalArgumentException("Invalid magic");
        }

        if (buffer.getShort() != VERSION) {
            throw new IllegalArgumentException("Unsupported version");
        }

        long id = buffer.getLong();
        int quantity = buffer.getInt();
        int nameLength = buffer.getInt();

        if (quantity < 0 || nameLength < 0
                || nameLength > MAX_NAME_BYTES
                || nameLength != buffer.remaining()) {
            throw new IllegalArgumentException("Invalid data");
        }

        byte[] nameBytes = new byte[nameLength];
        buffer.get(nameBytes);

        String name = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(nameBytes))
            .toString();

        return new ProductStock(id, quantity, name);
    }
}
~~~

Sample invocation:

~~~java
StockCodec.ProductStock original =
    new StockCodec.ProductStock(42L, 3, "Cà phê");

byte[] encoded = StockCodec.encode(original);
StockCodec.ProductStock restored = StockCodec.decode(encoded);

System.out.println(original.equals(restored)); // true
System.out.println(encoded.length); // Header + UTF-8 length of name
~~~

**Understanding the scope of the example:**

1. `encode()` creates **bytes in RAM**. No persistence occurs until those bytes are written to an appropriate storage location.
2. `decode()` reads and validates the layout, version, length, and invalid UTF-8. However, deep business rule validation and security policies are still needed.
3. `MAX_NAME_BYTES` bounds allocation to prevent certain oversized allocations from input. Real systems must bound both total message size and processing resources.
4. The format does not yet include a **checksum**, **signature**, **encryption**, **schema evolution**, or long-term data integrity verification. Do not treat this example as a complete production protocol.
5. `getBytes(StandardCharsets.UTF_8)` handles Java strings containing invalid surrogates using the default encoder policy; if invalid text data must be strictly rejected, use a `CharsetEncoder` with `CodingErrorAction.REPORT` when encoding.

### From Bytes in RAM to Persistence

Suppose you want to save the encoded record to a file:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("stock-42.bin");
byte[] encoded = StockCodec.encode(original);

Files.write(
    file,
    encoded,
    StandardOpenOption.CREATE_NEW
);

byte[] readBack = Files.readAllBytes(file);
StockCodec.ProductStock restored = StockCodec.decode(readBack);
~~~

`CREATE_NEW` fails if the file already exists. Reading back checks compatibility between the written data and the codec, but **does not prove durability against power loss**, nor does it provide atomic replacement, file locking, backup, or recovery. For critical business records, durability and concurrency requirements must be designed explicitly.

Similarly, this byte sequence can be stored in a binary column such as `BYTEA` or `VARBINARY` depending on the database, but then the database only sees an **opaque binary payload** unless the application builds additional metadata/schema and query mechanisms. Fields like `quantity` or `name` inside the blob will be harder to filter, index, or constrain compared to dedicated typed columns.

## 9. NULL, Optional Fields, and Missing Data

**`NULL`** in SQL represents a missing/unknown value in the SQL model. It is not identical to:

- The number `0`.
- The empty string `""`.
- The byte `00`.
- A field not yet present in a schema version.
- Java's `null` reference in every context.

If you create your own byte format, you must decide how to represent optionality. For example, you could use:

~~~text
hasDescription: 1 byte (00 = absent, 01 = present)
descriptionLength: 4 bytes (present only if hasDescription = 01)
description: N bytes UTF-8
~~~

Another format uses `length = -1` to distinguish `NULL` from length `0` for an empty string. Both are valid choices **if clearly documented in the contract** and checked by the parser.

When passing data from Java into SQL, do not convert all `null` values into empty strings by convention. Use the appropriate JDBC method and column type, such as `PreparedStatement.setNull(index, Types.VARCHAR)`, when passing SQL NULL is required.

## 10. The Logical Data Layer Is Not Identical to How the Database Stores Bytes

In a relational database, the application operates on **tables, columns, rows, keys, and SQL types**. Meanwhile, the database management system handles many underlying physical structures depending on the implementation:

| Logical Concept | Related Physical Mechanisms |
| --- | --- |
| Data row | Record/tuple placed in a storage page; has headers and metadata |
| `INTEGER` / `DECIMAL` column | Engine-specific encoding for the corresponding type |
| Text value | Charset/encoding, length, collation, engine-specific metadata |
| Primary key or index | B-tree, hash, or other index structures depending on the engine |
| Written transaction | Transaction log, WAL/redo, checkpoint, flush |
| Concurrent access | Locks, MVCC versions, or other control mechanisms |

Consider the query:

~~~sql
SELECT id, name, quantity
FROM products
WHERE id = 42;
~~~

The application receives values via data types and retrieval APIs. It **does not need** and **should not** assume that the numeric value `42` in the database's internal files is stored as the exact four bytes `00 00 00 2A`.

A database management system may use proprietary storage formats, page structures, record versions, and optimizations such as compression. Physical structures can change across engine versions, data types, or configurations. Internal data files are not a portable interchange protocol for applications to decode on their own.

### Logical Layout and Physical Ordering

There is no guarantee that rows are stored on disk in `INSERT` order or primary key order. To receive sorted results, the query must specify `ORDER BY`.

~~~sql
SELECT id, name
FROM products
ORDER BY id;
~~~

An index can improve retrieval for matching predicates, but it does not automatically make returned data ordered when the query does not request ordering. Actual byte layout and index usage are decisions made by the engine and query planner.

## 11. Where Do Serialization, Object Mapping, and Persistence Fit?

These three concepts often appear together, yet each holds a distinct responsibility:

| Concept | Core Question | Example |
| --- | --- | --- |
| **Object mapping** | How do we convert between models with different structures? | `ProductEntity` → `ProductResponse` |
| **Serialization** | How do we convert values into a transmittable/storable representation? | `ProductResponse` → UTF-8 JSON or protobuf bytes |
| **Persistence** | How do we save and restore data across process lifetimes as required? | Writing SQL rows, writing files, or sending data to a durable store |

A Java `record` holds logical fields; the serializer decides the bytes for JSON or a binary format; the repository/DAO layer decides the operations on the data store; the database decides the physical format of tables and logs. **Converting an object into bytes does not mean the bytes have been durably persisted.**

Example using Jackson to produce UTF-8 JSON:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;

ObjectMapper mapper = new ObjectMapper();

Product product = new Product(
    42L,
    "Cà phê",
    3,
    new BigDecimal("125000.50")
);

byte[] bytes = mapper.writeValueAsBytes(product);
String json = new String(bytes, StandardCharsets.UTF_8);
~~~

This snippet assumes Jackson and the `Product` type from earlier in the lesson. The resulting `bytes` still live only in memory. Sending the bytes over HTTP, writing them to a file, or storing them as a blob requires a subsequent I/O step; controlling transactions requires a separate contract.

## 12. Schema Evolution and Ability to Read Legacy Data

Long-term storage formats often outlive a single application version. Suppose version 1 has `id`, `quantity`, `name`; version 2 adds `category` or renames a field. If the v1 reader only expects fixed lengths and v2 inserts bytes in the middle, old or new data can be misread.

Basic strategies:

1. **Attach a version to the format.** When decoding, select the matching rules or fail explicitly if the version is unsupported.
2. **Design for skipping unknown fields.** Use tag–length–value or a format with backward/forward compatibility rules where appropriate.
3. **Keep encoding rules stable.** Charset, endianness, widths, units, scale, and time interpretation must be documented.
4. **Define default policies for new fields.** Old records lacking `category` may need a default value or a migration; do not guess arbitrarily.
5. **Test reading old data with new code.** Maintain representative byte fixtures for each version and verify round-trips as needed.
6. **Manage database schemas independently from APIs.** Changing a SQL column should not automatically force a JSON change; maintain explicit mappings/migrations at the boundary.

### Time Also Needs Semantics, Not Just Bytes

A value `1700000000` could be epoch seconds, epoch milliseconds, a day count, a session ID, or a plain integer. Without metadata, its meaning cannot be deduced.

In Java, an absolute point in time can be represented by `Instant`. When transmitting or storing as an epoch value, specify the **unit** (`seconds`, `milliseconds`, `microseconds`), **epoch origin**, **value range**, and how time zones are handled on display.

~~~java
import java.time.Instant;

Instant createdAt = Instant.parse("2025-01-02T03:04:05Z");
long epochMillis = createdAt.toEpochMilli();

Instant restored = Instant.ofEpochMilli(epochMillis);
System.out.println(restored.equals(createdAt)); // true
~~~

This example has millisecond precision, so a millisecond round-trip loses no nanoseconds. For an `Instant` with nanoseconds not divisible by a millisecond, converting to `epochMillis` loses sub-millisecond precision. When mapping to a SQL timestamp, check the timezone and precision rules of the driver and database.

## 13. Impact of Byte Representation on Security, Performance, and Backup

### Size and I/O Speed

Text formats like JSON are easy to inspect visually, but may contain repeated field names and multi-digit numeric text. A well-designed binary format can reduce size or parsing cost for certain workloads, yet it is **not automatically faster in every application**. Results depend on data size, schema, compression, random access, CPU, network, and query patterns.

For example, typed SQL columns generally support filtering and indexing better than a self-packaged binary JSON blob. Conversely, columnar formats like Parquet suit certain analytical queries thanks to columnar storage and compression; they are not meant to replace all small transactional operations.

### Compression, Encryption, and Checksums Are Not Synonymous

- **Encoding:** converts values to bytes by rule, such as UTF-8 or big-endian `int32`.
- **Compression:** reduces byte count by exploiting structure/repetition; requires decompression before interpreting in the original format if dictated by the protocol.
- **Encryption:** protects data confidentiality using keys and algorithms; does not by itself provide full integrity guarantees without proper authentication.
- **Checksum/hash:** helps detect changes or corruption, but an unkeyed checksum does not replace authentication against intentional tampering.

Design must distinguish these goals. Passing sensitive data through Base64 **is not security encryption**. Writing bytes to disk does not automatically create checksums, backups, or access controls.

### Backup and Recovery

Backups can contain bytes of data tables, files, indexes, logs, and metadata. However, **having only the byte sequences is not enough** to restore meaningful logical data without the format, version, encryption keys, schema, and consistency mechanisms.

When planning backup/restore:

- Identify the physical components and metadata that must be restored together.
- Ensure version compatibility across the engine and restore tools.
- Manage encryption keys separately and securely.
- Test restoration to confirm logical data is readable, constraints are satisfied, and RPO/RTO targets are achievable.
- Avoid copying live changing data files without using a consistent backup mechanism supported by the DBMS.

## 14. Common Misconceptions

**"Logical data is the bytes written to disk."** No. Logical data consists of meaningful values and rules; bytes are merely one representation used to store or transmit those values.

**"If two strings look the same, their UTF-8 bytes must be the same."** No. Unicode normalization can produce different code point sequences that render similarly.

**"`String.length()` is the byte count of a name."** No. Java counts UTF-16 code units; you must encode with a specific charset to get the byte count.

**"The integer `42` is always `00 00 00 2A`."** No. It could be text `34 32`, a 64-bit integer, little-endian, varint, or another format.

**"Once you have `@Entity`, you can read the database file to find the bytes of a Java field."** No. ORMs operate through relational models and database engines; internal database files depend on engine-specific implementations.

**"`0.1` as a `double` is as exact as the decimal number 0.1."** No. Binary floating-point has representation limits; choose an appropriate type for the business domain.

**"Once serialized, the data survives an application restart."** No. Serialization produces a representation; persistence requires storing and recovering it under a durability contract.

**"Having a checksum means the data is secure."** No. Checksums generally detect accidental corruption; access control, encryption, and authentication are separate requirements.

**"Adding a field to a byte format is always readable by older programs."** No. Compatibility depends on layout and field-skipping/versioning rules.

## 15. Self-Check Questions and Practice Exercises

**Question 1.** Are the two bytes `34 32` the integer 42 or the string `"42"`?

**Answer:** From the bytes alone, you cannot conclude. Under UTF-8/ASCII, it is the string `"42"`. As a 16-bit unsigned big-endian integer, it is `13362`. You must know the schema and encoding.

**Question 2.** A Java program sends the `int` `0x01020304` over the network in big-endian. The receiver uses little-endian. What happens?

**Answer:** The receiver will decode the wrong value if it interprets the same four bytes as little-endian; both sides must agree on byte order per the protocol.

**Question 3.** Why is `"😀".length()` equal to 2 even though UTF-8 represents a single emoji?

**Answer:** Java's `String.length()` counts UTF-16 code units; this emoji is a code point outside the BMP and therefore occupies two UTF-16 code units, encoded as four UTF-8 bytes.

**Question 4.** A system uses `DECIMAL(19,2)` in SQL and `BigDecimal` in Java. Can we assume the bytes stored by the database match the bytes of Java's `BigDecimal`?

**Answer:** No. The logical data types may be equivalent in value, but physical representation and internal structure are decided by each runtime/database.

**Question 5.** A system adds a `category` field to version 2 records. When reading a version 1 file, what should the program do?

**Answer:** Identify the version, read according to the v1 format, and apply a defined conversion/default policy; do not read past existing bytes or guess field meaning.

**Question 6.** `StockCodec.encode(stock)` has been called and returned a `byte[]` in Java. Has a file on disk been created yet?

**Answer:** Not yet. `encode` only creates an in-memory representation. Separate I/O operations and appropriate durability guarantees are required.

**Exercise A — Reading bytes:** Encode the number `258` as a 16-bit unsigned integer in big-endian and little-endian. Expected: big-endian `01 02`, little-endian `02 01`. Write a `ByteBuffer` check for both.

**Exercise B — Codec design:** Extend `StockCodec` to store a nullable `description` field. Define a `null` representation distinct from an empty string, increment the version, enforce a length limit, and write v1/v2 read cases. Test feeding truncated bytes, negative lengths, unsupported versions, or invalid UTF-8 to observe the decoder rejecting bad input.

**Exercise C — Connecting to persistence:** For a `Product` object with a decimal price, compare three storage approaches: (1) typed SQL columns; (2) UTF-8 JSON in a file; (3) a custom binary blob. State how price-based querying, migrations, data validation requirements, backup/restore capability, and maintenance costs differ for each approach.

When working with persistence, always separate two layers: **the meaning and constraints of values** at the logical layer, and **the rules for converting values into bytes and reading them back** at the representation layer. Byte choices affect compatibility, storage footprint, performance, and recovery; yet bytes only have meaning when paired with clear types, schemas, and data contracts.
