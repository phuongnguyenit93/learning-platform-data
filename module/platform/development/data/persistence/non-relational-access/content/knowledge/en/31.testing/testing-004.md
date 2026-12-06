# Verifying Round-Trip Serialization for Numbers, Dates/Times, Nulls, and Nested Objects

A Java object written to NoSQL and read back without throwing an exception can still contain **corrupted data**: an amount `1234567890123456.78` becomes an approximate number, a timestamp `2026-05-18T13:24:30.123456789Z` loses its nanoseconds, a `null` field disappears, or a nested address is reconstructed missing an attribute. These discrepancies often go undetected in tests that only assert "write succeeded" or "record found."

In the **Testing** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we build **round-trip (write-then-read)** tests for Java applications accessing NoSQL datastores: **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column), and **Neo4j** (graph). This lesson focuses on numeric types, date/time types, null/missing values, and nested objects, while showing when data must be normalized before comparison.

## 1. What Must a Round-Trip Test Verify?

A complete test passes through every conversion step:

~~~text
Original Java object
       |
       v
Serializer / codec / Java driver
       |
       v
Value stored in MongoDB / Redis / Cassandra / Neo4j
       |
       v
Driver / deserializer / object mapper
       |
       v
Java object read back
       |
       v
Compared against data contract (type, value, precision, structure)
~~~

Mental formula:

~~~text
actual = decode(read(write(encode(input))))
assert actual == normalize(input, storage_contract)
~~~

Here `normalize` **is not a workaround applied after a bug occurs**; it describes transformations designed and accepted upfront—such as BSON Date or Cassandra `timestamp` retaining precision only to milliseconds. If the business requires preserving nanoseconds, losing nanoseconds must **FAIL**; never silently change the expectation just to keep a test green.

Round-trip tests must distinguish:

| Aspect | What to verify | Commonly missed defects |
| --- | --- | --- |
| **Value** | Numbers, dates/times, strings, booleans remain accurate after reading | `0.1` turns into an approximate binary value |
| **Type** | Read back as `Long`, `BigDecimal`, `Instant`, DTO, etc., per contract | `Long` gets converted into `Double` |
| **Precision** | Decimal digits and temporal resolution are preserved | Nanoseconds get truncated to milliseconds |
| **Presence** | Distinguish missing field, field present with `null`, and empty collection | `null` gets stripped during serialization |
| **Structure** | Nested objects, arrays/lists, and elements keep order/types | Nested object gets flattened or loses a field |
| **Semantics** | Business state remains unchanged across a write-read cycle | Currency, timezone, list, and update state are misinterpreted |

This is an **integration** test of the codec and the real datastore. A mock repository returning the exact input object only tests application flow; it does not test BSON/CQL/Bolt/JSON or real database behavior. Serializer unit tests remain useful, but cannot replace round-trip integration tests.

## 2. Design the Data Contract Before Writing Tests

Suppose a Java application stores an order with quantity, money, order timestamp, and address:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderSnapshot(
        String orderId,
        long quantity,
        BigDecimal unitPrice,
        Instant createdAt,
        Address address,
        String note,
        List<String> labels) {
}

record Address(
        String city,
        String postalCode,
        GeoPoint location) {
}

record GeoPoint(
        BigDecimal latitude,
        BigDecimal longitude) {
}
~~~

Using dedicated DTOs makes clear **the exact types the application needs**, rather than just comparing raw `Map<String, Object>`. When implementing the repository, decide the representation on each engine:

| Field | Java type | Example storage contract |
| --- | --- | --- |
| `quantity` | `long` | 64-bit integer; must not pass through floating point |
| `unitPrice` | `BigDecimal` | Exact decimal or governed decimal string; never default through `double` |
| `createdAt` | `Instant` | UTC, declared resolution: ms or ns depending on engine/schema |
| `address.postalCode` | `String` | Preserves leading zeros, e.g., `"00123"` |
| `address.location` | Nested object | Embedded document, UDT, JSON, or graph relationship as specified |
| `note` | Nullable `String` | Must define when to store `null`, omit the field, or delete the field |
| `labels` | `List<String>` | Ordered list; distinguish empty list from missing value if supported by engine |

If using `BigDecimal.equals`, `1.0` and `1.00` are **different** because their scales differ; `compareTo` treats them as numerically equal. The contract must decide whether scale carries business meaning (for instance, currency representation). Never pick a comparison method simply because it makes a failing test pass.

### Three-Level Comparison

1. **Exact value equality:** `long`, boolean, strings, codes, element order in lists. Use `assertEquals`.
2. **Equality after pre-defined normalization:** timestamps bounded to milliseconds, decimal numbers normalized in scale. Compute expected from the contract and compare.
3. **Representation correctness:** distinguish missing vs. explicit null, BSON `int64` vs. `double`, `Decimal128` vs. text, UDT vs. JSON string. Also read the raw representation or native API.

Include at least one **native representation** check at the datastore. If encoding and decoding share the same bug, comparing input DTO to output DTO can still fail to detect data stored in the wrong schema or unreadable by other applications.

## 3. Edge-Case Matrix for Numeric Types

Java has `int`, `long`, `float`, `double`, and `BigDecimal`; NoSQL stores and JSON do not always preserve the same characteristics. For example, a `long` greater than `2^53 - 1` can lose precision if a step converts it to a JavaScript Number or IEEE-754 double.

| Case | Test value | Expectation to verify |
| --- | --- | --- |
| Small integers | `0`, `1`, `-1` | No sign flip, no confusion between `null` and `0` |
| 64-bit boundaries | `Long.MIN_VALUE`, `Long.MAX_VALUE` | Read back as exact 64-bit integers |
| Exceeds double safe integer | `9007199254740993L` | Not rounded through JSON client/JS Number |
| Standard decimal | `new BigDecimal("0.10")` | Exact value; decide whether scale 2 is preserved |
| High-digit decimal | `new BigDecimal("1234567890123456.789012")` | Does not pass through `double`; check precision/range limits |
| Negative and tiny numbers | `-0.000001`, `0.00000001` | Does not turn into 0 due to casting or formatting |
| Binary float | `0.1d`, `-0.0d` | Define approximate or bitwise comparison; avoid expecting "exact decimal" |
| Special values | `NaN`, `+Infinity`, `-Infinity` | If allowed, test engine/serializer explicitly; standard JSON lacks these numeric values |

**Typical design mistakes:**

- Calling `new BigDecimal(0.1)` constructs a BigDecimal from an already approximate `double`. For monetary values, use `new BigDecimal("0.1")` or `BigDecimal.valueOf(...)` according to input and parsing policy.
- Converting `BigDecimal` to `double` before writing to "make serialization easier" loses digits or range.
- Using `Double` for IDs or 64-bit integers risks rounding `9007199254740993`.
- For `-0.0`, `0.0` and `-0.0` are equal under `==` but differ bitwise; only check bit patterns if the contract truly requires preserving negative zero.
- Casting `Decimal128` or `decimal` to `double` on read stops testing decimal precision.

Example of intent-driven assertions:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;

BigDecimal expected = new BigDecimal("1.2300");
BigDecimal actual = new BigDecimal("1.23");

// Compare numeric value only; differing scales are accepted:
assertEquals(0, expected.compareTo(actual));

// When scale is part of the contract, these two values differ:
assertNotEquals(expected, actual); // scale 4 vs. scale 2.
~~~

In an actual round-trip test, if scale is part of the contract, use `assertEquals(expected, actualFromStorage)` and let the test fail when storage drops scale. The example above illustrates two **mutually exclusive** policies; choose the right policy and write matching expectations.

## 4. Date and Time: Instant, Offset, Timezone, and Resolution

Time is a common source of round-trip bugs because Java has multiple temporal types:

| Java type | Meaning | Testing recommendation |
| --- | --- | --- |
| `Instant` | An absolute point on the UTC timeline | Preferred for event timestamps; check precision and same instant |
| `OffsetDateTime` | Date-time + fixed offset at that moment | If original offset must be kept, store offset separately when DB stores only instant |
| `ZonedDateTime` | Date-time with IANA `ZoneId`, subject to DST rules | If business needs original zone, check zone ID separately, not just instant |
| `LocalDate` | Calendar date, no time/timezone | Do not auto-convert to UTC midnight unless contract specifies |
| `LocalTime` | Time of day, no date or timezone | Check sub-second resolution per storage type |
| `LocalDateTime` | Local date-time, does not specify an instant | Do not infer UTC without an explicit zone/offset |

Example of a timestamp with nanoseconds:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant original = Instant.parse("2026-05-18T13:24:30.123456789Z");
Instant millisecondStorage = original.truncatedTo(ChronoUnit.MILLIS);

// Data stored at millisecond resolution:
// expected = 2026-05-18T13:24:30.123Z
assertEquals(
        Instant.parse("2026-05-18T13:24:30.123Z"),
        millisecondStorage);
~~~

### Resolution by Engine/Schema

| Storage | What to know during round-trip |
| --- | --- |
| **MongoDB BSON Date** | Milliseconds since UTC epoch; using BSON Date for `Instant` loses sub-ms precision. If ns is needed, add a remainder field or another encoding with an explicit contract |
| **Redis** | Values are usually bytes/strings; precision depends on the codec. ISO-8601 strings and Jackson Java Time can preserve ns if configured; epoch milliseconds will not |
| **Cassandra CQL `timestamp`** | Stores timestamps at millisecond precision. CQL `date` is for dates, `time` is for time-of-day with nanosecond precision; check per schema |
| **Neo4j temporal properties** | Supports `date`, `time`, `datetime`, `localdatetime` and nanosecond fractions depending on stored value/type. Verify Java driver mapping and zone/offset |

Test cases should cover: near UTC midnight, leap day Feb 29, before/after DST transitions in DST regions, pre-1970 epochs, timestamps with `.123456789`, `.999999999`, and zero fractional seconds. For `Instant`, verify **the same absolute point in time**; for `ZonedDateTime`, if preserving the original `ZoneId` is required, compare `getZone()` as well.

For example, `2026-05-18T20:24:30+07:00` and `2026-05-18T13:24:30Z` represent the same instant, but **not the same offset**. A BSON Date or CQL timestamp preserves only the instant at millisecond precision; a test losing the offset must FAIL if the business contract mandates preserving `+07:00`.

Avoid using `ZoneId.systemDefault()` in serializers, repositories, or tests unless the contract specifies the system timezone. Exposing the default timezone can make tests pass on a developer machine and fail when containers run in UTC.

## 5. Null, Missing Fields, and Empty Collections

These are three distinct states:

~~~text
1) Missing field:            {}
2) Field present = null:     {"note": null}
3) Field with empty content: {"note": ""}

For collections:
4) Missing:                  {}
5) Null:                     {"labels": null}
6) Empty:                    {"labels": []}
~~~

The distinction matters during partial updates (PATCH), when reading older schema versions, applying default values, or interpreting client intent:

- **Missing:** the sender did not supply the attribute; may mean "keep existing value."
- **Explicit null:** may mean "clear the value" or a stored state, depending on schema.
- **Empty string/list/object:** present, valid, and empty—distinct from missing/null when required by business rules.

Semantics by datastore:

| Engine | What must be verified |
| --- | --- |
| **MongoDB** | A document can contain a field with BSON `null` or omit the field. Use `containsKey` (on Document) to distinguish them. A standard `{field: null}` query matches both null and missing; to distinguish, use appropriate `$exists` conditions |
| **Redis** | `GET` returns nil/null for a **nonexistent key**; if storing JSON `{"note":null}` as the value, null is part of the JSON payload. A nonexistent key differs from JSON value `null` and from an empty string. TTL can cause keys to vanish between write and read |
| **Cassandra** | An unset column reads back as null. In `UPDATE`, binding **UNSET** means leaving the column unchanged, whereas setting `NULL` performs a delete/tombstone. You cannot always distinguish "column never written" from "null written" from the returned row alone |
| **Neo4j** | Node/relationship properties do not store `null` as a normal property value; setting a property to `null` removes the property. Use `IS NULL`/existence conditions per query semantics, and a separate convention if "explicit null" state must be preserved |

Never write a test requiring "all four engines must return an existing `null` field" if the storage structure does not support it. Instead, define a **representable** contract and its mapping. If the business must distinguish missing from null in Neo4j/Cassandra, use a presence flag, a related node, an explicit state type, or a versioned JSON envelope.

### Testing Partial Updates

Design at least three updates against the same record: (a) omit `note` and require it to stay unchanged; (b) send `note: null` to clear or mark null per contract; (c) send `note: ""` to set an empty string. Verify **final state after each read-back**, not just HTTP 200.

With Cassandra, specifically test proper use of UNSET in prepared statements; if a repository calls `setToNull` for every omitted field, a PATCH can accidentally wipe data. With MongoDB, distinguish `$unset` updates from `$set: {note: null}`.

## 6. Nested Objects, Arrays, Maps, and Graphs

In the `OrderSnapshot` example, address contains a `GeoPoint` and `labels` contains multiple elements. Not every engine stores a nested object directly in the same way:

| Engine | Reasonable representation | Risks to test |
| --- | --- | --- |
| **MongoDB** | Embedded document containing sub-document, array, Decimal128 | Mapper instantiates wrong subclass; keys renamed; array loses order; numeric types change |
| **Redis** | JSON/text/binary payload via Jackson, JSON library, or versioned codec | Type loss, nulls dropped by config, missing time module, schema changes unreadable by older clients |
| **Cassandra** | UDT/frozen UDT, list, set, map, or application-managed relational tables | UDT schema changes, nulls inside UDT, list ordering, collection updates, partition size limits |
| **Neo4j** | Nodes and relationships for structured objects; scalar or appropriate array properties; JSON string if specified | Cannot arbitrarily store nested maps as node properties; missing relationships on read, wrong edge direction, row multiplication during traversal |

Example test data:

~~~json
{
  "orderId": "ORD-004",
  "quantity": 9007199254740993,
  "unitPrice": "19.9900",
  "createdAt": "2026-05-18T13:24:30.123456789Z",
  "address": {
    "city": "Huế",
    "postalCode": "00123",
    "location": { "latitude": "16.4637", "longitude": "107.5909" }
  },
  "note": null,
  "labels": ["new", "priority"]
}
~~~

In the example above, `unitPrice` and latitude/longitude are represented as **decimal strings** to avoid precision loss when a JSON client decodes numbers as `double`. Quantity `9007199254740993` is an integer exceeding JavaScript Number's safe threshold; if JSON passes through JavaScript, define the schema to use **decimal strings or a safe integer codec** rather than default numbers. This is a **contract-illustrating fixture**, not a claim that every engine stores this JSON verbatim.

Verify:

1. Reading back returns exactly two elements in `labels`, preserving the order `new`, `priority`.
2. `address` is an object of the right target type, not the string `"[object Object]"` or a map stripped of metadata.
3. `postalCode = "00123"` stays a string, not turning into the number `123`.
4. `location` preserves decimal numbers according to the chosen rules.
5. Adding a new field in the nested object makes old clients behave according to the defined compatibility policy (ignore, preserve, or reject with an error).

**Testing depth and malformed data:** test empty nested objects, null child fields, empty lists, lists with duplicate values, Unicode in strings, and payloads exceeding defined size limits. For graphs, verify actual node and relationship counts, unique IDs, direction, edge types, and avoid misreading a single record as multiple DTOs when a query returns multiple paths.

## 7. Real Integration Example: JUnit 5 + MongoDB Testcontainers

The following example verifies the write/read round-trip of **numeric types, temporal types, null, nested documents, and arrays**. It requires JUnit Jupiter, the MongoDB Java sync driver, Testcontainers MongoDB + JUnit Jupiter, and a working Docker/container engine. The example uses `org.testcontainers.containers.MongoDBContainer` from Testcontainers **1.x**; other major versions may change packages/APIs, so update imports to match your project version.

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.types.Decimal128;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Date;
import java.util.List;
import java.util.UUID;

import static com.mongodb.client.model.Filters.eq;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class MongoRoundTripTest {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer("mongo:7.0");

    @Test
    void writesAndReadsNumbersDatesNullAndNestedDocuments() {
        String id = UUID.randomUUID().toString();
        Instant originalInstant =
                Instant.parse("2026-05-18T13:24:30.123456789Z");
        BigDecimal amount = new BigDecimal("1234567890123456.789012");
        BigDecimal longitude = new BigDecimal("107.5909");

        Document address = new Document("city", "Huế")
                .append("postalCode", "00123")
                .append("location", new Document(
                        "longitude", new Decimal128(longitude)));
        Document input = new Document("_id", id)
                .append("quantity", 9007199254740993L)
                .append("amount", new Decimal128(amount))
                // BSON Date stores at millisecond precision.
                .append("createdAt", Date.from(originalInstant))
                .append("address", address)
                .append("note", null)
                .append("labels", List.of("new", "priority"))
                .append("emptyLabels", List.of())
                .append("emptyObject", new Document());

        try (MongoClient client =
                     MongoClients.create(mongo.getReplicaSetUrl())) {
            MongoCollection<Document> collection =
                    client.getDatabase("roundtrip_test")
                          .getCollection("orders");
            collection.insertOne(input);

            Document actual = collection.find(eq("_id", id)).first();
            assertNotNull(actual);

            // Greater than 2^53, still exact because it is written as BSON int64.
            assertEquals(9007199254740993L,
                         actual.getLong("quantity"));
            assertEquals(0,
                    amount.compareTo(actual.get("amount",
                                Decimal128.class).bigDecimalValue()));

            // Normalized expectation matches BSON Date (epoch ms).
            assertEquals(
                    Instant.ofEpochMilli(originalInstant.toEpochMilli()),
                    actual.getDate("createdAt").toInstant());

            Document actualAddress = actual.get("address", Document.class);
            assertNotNull(actualAddress);
            assertEquals("Huế", actualAddress.getString("city"));
            assertEquals("00123", actualAddress.getString("postalCode"));
            Document actualLocation =
                    actualAddress.get("location", Document.class);
            assertEquals(0, longitude.compareTo(
                    actualLocation.get("longitude",
                            Decimal128.class).bigDecimalValue()));

            // Explicit BSON null differs from an omitted field.
            assertTrue(actual.containsKey("note"));
            assertNull(actual.get("note"));
            assertFalse(actual.containsKey("neverWritten"));

            assertEquals(List.of("new", "priority"),
                         actual.getList("labels", String.class));
            assertEquals(List.of(),
                         actual.getList("emptyLabels", Object.class));
            assertTrue(actual.get("emptyObject",
                                  Document.class).isEmpty());
        }
    }
}
~~~

Here `Document` is used intentionally to inspect the actual BSON types. In a real project, add **POJO/record mapping** tests through the active codec to verify that `OrderSnapshot` is reconstructed properly; testing raw `Document` alone is not enough to prove the application's mapper layer does not corrupt data.

### Cases to Expand From This Example

- Add `Long.MIN_VALUE`, `Long.MAX_VALUE`, `BigDecimal("0.00000001")`, negative numbers, and amounts exceeding Decimal128's range to test **intentional rejection/conversion policies**.
- Use `$set: {note: null}` and `$unset: {note: ""}` and read back to confirm explicit null vs. missing for documents.
- Verify read-after-write according to the chosen read preference/read concern/write concern. Reading from a secondary while requiring freshness needs a dedicated consistency scenario.
- Add DTO mapping, schema changes (adding a field, renaming a field), unknown fields, optional nested properties, and empty collections.
- Isolate/clean up data using unique IDs or dedicated collections between tests; prevent old fixtures from affecting results.

## 8. Applying the Same Contract to Redis, Cassandra, and Neo4j

### 8.1. Redis: Checking Bytes/JSON and TTL

Redis does not natively know that a value is an `OrderSnapshot`. If the application chooses JSON, **the JSON codec is the component under test**. With Jackson and Java Time, configure explicitly:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();

// Inside an integration test with a real Redis client:
String raw = mapper.writeValueAsString(orderSnapshot);
redisConnection.sync().set(testKey, raw);

String stored = redisConnection.sync().get(testKey);
assertNotNull(stored);
OrderSnapshot restored =
        mapper.readValue(stored, OrderSnapshot.class);

assertEquals(orderSnapshot.orderId(), restored.orderId());
assertEquals(0, orderSnapshot.unitPrice()
        .compareTo(restored.unitPrice()));
assertEquals(orderSnapshot.createdAt(), restored.createdAt());
assertEquals(orderSnapshot.address(), restored.address());

redisConnection.sync().del(testKey);
~~~

`redisConnection`, `testKey`, and `orderSnapshot` are fixtures supplied by the test setup; the snippet illustrates the core logic, not a standalone runnable test class. Testcontainers Redis can use `GenericContainer` and Lettuce/Jedis. For DTO records, Java and the Jackson version must support records/Java Time as configured.

Additional assertions needed for Redis:

- Verify the JSON contains `"note":null` if the contract requires explicit null; configuring `JsonInclude.NON_NULL` will drop the field.
- Verify the key exists before reading; `GET` on a nonexistent key is not equivalent to JSON null content.
- Test TTL or expiration policies separately; avoid running basic round-trip tests with short-TTL keys that make tests flaky.
- For `BigDecimal`, deserialize into `BigDecimal` in a DTO; deserializing JSON into `Map<String, Object>` may produce `Double` unless decimal number handling is configured.
- If the system uses Redis Hash instead of a JSON value, each field is a string/byte array per the codec; define how missing/null is written and test it separately.

### 8.2. Cassandra: Checking CQL Types and UDTs

Illustrative schema example:

~~~sql
CREATE TYPE sample_address (
    city text,
    postal_code text
);

CREATE TABLE roundtrip_orders (
    id uuid PRIMARY KEY,
    quantity bigint,
    unit_price decimal,
    created_at timestamp,
    local_day date,
    local_clock time,
    note text,
    address frozen<sample_address>,
    labels list<text>
);
~~~

With DataStax/Apache Cassandra Java Driver 4.x, typical mappings are:

| CQL | Java type when binding/reading | What to test |
| --- | --- | --- |
| `bigint` | `long`/`Long` | Exact across 64-bit boundaries |
| `decimal` | `BigDecimal` | Exact numeric value and scale per contract |
| `timestamp` | `Instant` | Millisecond precision, do not assume ns preserved |
| `date` | `LocalDate` | Calendar date unaffected by timezone |
| `time` | `LocalTime` | Time of day, nanosecond part if stored |
| UDT | `UdtValue` or application mapper | Correct sub-fields, nullable fields, and schema |
| `list<text>` | `List<String>` | Element order and type |

When using prepared statements, test **binding the proper types** and reading from rows with matching getters (e.g., `setBigDecimal`/`getBigDecimal`, `setInstant`/`getInstant`, `setUdtValue`/`getUdtValue`). Do not cast everything to strings and compare objects. For `frozen` UDTs, updates typically replace the UDT value as a unit; test update operation semantics.

Null scenarios must distinguish **UNSET** (leave column untouched in `UPDATE`) from **NULL** (clear column value). On `SELECT`, Cassandra cannot reliably recover the difference between "field never provided" and "set to null" from the row alone, so if this is a business requirement, design an additional representation.

Set consistency levels intentionally. A read-after-write from another replica under weak consistency may temporarily see stale values; that belongs to consistency testing, not a codec changing types. Separate **serialization round-trip** tests from **replica visibility** tests and verify the committed semantics.

### 8.3. Neo4j: Properties and Nested Objects via Graph

Neo4j stores properties on nodes/relationships using property types supported by the graph engine; it **does not** store an arbitrary nested `Map<String,Object>` directly as a node property. One option is modeling the address as a linked node:

~~~cypher
// total_text is a decimal string to preserve BigDecimal accurately.
CREATE (o:RoundTripOrder {
  id: $id,
  quantity: $quantity,
  total_text: $totalText,
  created_at: datetime($isoTimestamp)
})
CREATE (o)-[:SHIPS_TO]->(a:RoundTripAddress {
  city: $city,
  postal_code: $postalCode
});

MATCH (o:RoundTripOrder {id: $id})-[:SHIPS_TO]->(a:RoundTripAddress)
RETURN o.id AS id,
       o.quantity AS quantity,
       o.total_text AS totalText,
       o.created_at AS createdAt,
       a.city AS city,
       a.postal_code AS postalCode;
~~~

In Java, bind parameters with the Neo4j Java Driver, read `Value` with matching getters, and reconstruct the DTO. If decimals are stored as `total_text`, parse `new BigDecimal(totalText)` and also check scale normalization. `created_at` uses Neo4j's temporal type; compare instant and zone/offset per contract rather than assuming string dates are UTC timestamps.

**Null:** setting a property to `null` removes the property, so tests must expect `null`/missing per graph semantics or encode extra state. **Nested:** for the address node, verify exactly one `SHIPS_TO` relationship, correct ID/attributes, and no duplicate nodes on retry. If an object is stored as a JSON string by design, test the JSON codec and schema evolution similarly to Redis.

## 9. Structuring the Test Suite by Layer and Edge Cases

You do not need to run every combination on every commit, but you need a strategy for representative and regression cases. A practical test matrix:

| Group | Normal cases | Edge or failure cases to check |
| --- | --- | --- |
| **Long/decimal** | Positive, negative, `19.9900` | `Long.MIN/MAX`, `2^53+1`, out-of-range decimal, different scales |
| **Time** | UTC Instant, LocalDate | Sub-ms/ns, leap day, pre-epoch, DST, different zones/offsets |
| **Null/optional** | Populated fields | Missing, explicit null if supported, empty string/list/object |
| **Nested object** | One object and short list | Multi-level nesting, null child fields, Unicode, empty lists, unknown fields |
| **Schema evolution** | Reading same version | Reading old-version data, added fields, renamed fields, removed fields |
| **Read/write path** | Write then read per configured settings | Retries, timeouts, duplicate writes, reading lagging replicas, eventual consistency |
| **Boundary protocol** | Direct typed driver | JSON gateway, mappers, JS REST clients, versioned binary codecs |

### Organizing Test Layers

~~~text
Unit codec test
    encode/decode DTO via serializer
           |
           v
Integration round-trip test
    write/read real DB via driver
           |
           v
Repository contract test
    business rules + mapping + null/update semantics
           |
           v
End-to-end API test
    Java API -> storage -> API response
           |
           v
Consistency / fault test
    failover, replica lag, retry, partial failure
~~~

**Unit codec tests:** very fast, run on every commit; catch misconfigured Jackson, serializers, or converters. **Integration tests:** run against real databases (typically via Testcontainers); verify codecs and driver round-trip behavior. **Repository contract tests:** verify application semantics (preserving fields on PATCH, reading nested DTOs accurately, handling missing data). **End-to-end:** detect unintended REST/JSON type conversions. **Consistency/fault:** isolate behaviors caused by topology and consistency levels, avoiding confusion with serialization bugs.

Across all layers, use fixtures with **unique IDs**, per-test isolated data, execution-order independence, locked timezone/locale where needed, and resource cleanup (connections, cursors, containers). Testcontainers may require Docker and must declare project-compatible images/versions. Do not rely on `Thread.sleep` to "wait for eventual consistency" without bounded timeouts and explicit wait conditions.

## 10. Practice: A Round-Trip Suite That Misses No Silent Bugs

**Context:** A Java order management service uses MongoDB to store order documents, Redis to cache orders, and a component querying a Neo4j graph. Cassandra is used for event logs or partitioned records. The goal is to ensure the same data contract is represented accurately in each store within its declared limits.

**Implementation requirements:**

1. Write a mapping table between every DTO field and the storage type of **each engine actually used**. Declare numeric precision, temporal precision, null semantics, and nested data storage before testing.
2. Create a fixture suite containing `Long.MAX_VALUE`, `9007199254740993L`, `BigDecimal("19.9900")`, an `Instant` with nanoseconds, `null`, missing fields, empty lists, nested objects with Unicode, and postal codes starting with 0.
3. Write at least one integration test with a real database: **write → read → assert** both the typed DTO **and** the raw representation. If using MongoDB BSON Date, verify expected `truncatedTo(MILLIS)`; if business requires ns, let the test FAIL and change the schema.
4. Write an UPDATE/PATCH test distinguishing missing from explicit null according to engine capabilities. Ensure partial updates do not accidentally erase other fields.
5. Test reading data written by an older schema version, with newly added fields or removed old fields; state clearly whether fallback/default or explicit error is expected.
6. Verify the suite can run repeatedly with isolated data, cleaned-up database state, no reliance on default timezone, and no arbitrary sleeps.

**Example evaluation results table:**

| Case | Expected | Actual | Conclusion |
| --- | --- | --- | --- |
| BSON int64 `2^53+1` | Preserves `9007199254740993` | Exact `long` | PASS |
| Decimal via `double`-using codec | `1234567890123456.789012` | Lost trailing digits | FAIL: fix codec |
| BSON Date `.123456789Z` | `.123Z` per ms contract | `.123Z` | PASS if ms accepted |
| `note: null` field in MongoDB | Field present, value null | Field omitted | FAIL if contract distinguishes missing |
| Neo4j nested address via relationship | One `SHIPS_TO` with right address | Two relationships after retry | FAIL: handle idempotency |

Values in the table illustrate how to classify results; in practice, `Actual` must come from running tests against real databases. A test is **PASS** when all selected cases satisfy the exact contract, asserting both accepted transformations and defects that must be caught.

### Self-Check Questions

1. Why does a unit test returning the exact written object from a mock repository fail to prove data is stored accurately in NoSQL?
2. When is `BigDecimal.compareTo` the right comparison, and when must `equals` be used to check scale as well?
3. What happens to an `Instant` with nanoseconds when stored as a BSON Date or Cassandra `timestamp`?
4. How does MongoDB distinguish missing from explicit BSON null? Why do Cassandra and Neo4j need different contracts?
5. Why can a JSON number passing through JavaScript corrupt a large `long`, while MongoDB BSON int64 keeps it exact?
6. For Neo4j, when reading back a nested address object, what must you test on nodes and relationships?
7. How do you distinguish a serializer bug from reading a replica that has not yet seen a new write due to consistency?
8. Why must tests check raw representations rather than only comparing before-and-after DTOs?

A meaningful round-trip test must completely answer: **what is written, under what type it is stored, under what type it is read back, how much transformation is allowed, and what counts as data loss**. By defining the contract first and testing against real storage, Java teams can catch discrepancies in numbers, dates/times, nulls, and nested objects early—before they surface in business operations or during driver and schema upgrades.
