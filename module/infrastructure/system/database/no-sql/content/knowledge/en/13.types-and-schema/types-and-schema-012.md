# Serialization, Deserialization, and Mapping to Java Types

In a Java system backed by NoSQL, data passes through multiple shapes before reaching storage: an HTTP request may carry **JSON**, the in-memory object is a **Java record/class**, the driver converts it into **BSON**, **`AttributeValue`**, **CQL columns**, or a **byte array**, and on read the application reconstructs Java objects from stored bytes.

Without explicit conversion rules, bugs become hard to detect: monetary value **1,390,000** gets turned into an imprecise float; **`expiresAt`** loses its timezone; an absent field is mistaken for **`null`**; legacy-version documents become unreadable; or a read–modify–write deletes newly introduced fields in the database.

**Serialization** transforms an object or state into a transmissible or storable representation. **Deserialization** reads that representation and restores program data types. **Mapping** adds the contract covering fields, types, identity, relationships, schema versions, and behavior on unexpected inputs.

In **NoSQL Databases → Data Types and Schema**, we move from designing data contracts to Java examples with Jackson, MongoDB BSON, DynamoDB, Redis, and Cassandra; then address null/missing semantics, dates/times, money, migrations, security, and testing.

> **Scope:** Java examples use common types and APIs to illustrate data flows. Specific drivers, frameworks, and versions may apply custom codec or annotation rules. Standalone snippets are not complete production configurations and do not claim identical mapper behavior across all NoSQL engines.

## 1. Distinguishing Serialization, Deserialization, Mapping, and Validation

A product payload might begin as JSON:

~~~json
{
  "productId": "P-42",
  "name": "Office desk",
  "priceMinor": 1390000,
  "currency": "VND",
  "createdAt": "2026-11-14T08:00:00Z",
  "active": true
}
~~~

Once the API receives the request, Java may construct a record:

~~~java
import java.time.Instant;

public record Product(
        String productId,
        String name,
        long priceMinor,
        String currency,
        Instant createdAt,
        boolean active
) {}
~~~

When persisted to NoSQL, values are not necessarily stored in identical types:

- **MongoDB:** timestamps can be **BSON Date**, 64-bit integers are **BSON Int64**, and the default document identifier field is **`_id`**.
- **DynamoDB:** numeric attributes are represented as type **`N`** with decimal string values in the API; timestamp format is chosen by the application.
- **Redis:** values are strings or byte arrays depending on commands and serializers; Redis does not intrinsically know a byte array represents a Java record.
- **Cassandra:** columns are declared with **CQL** types such as `text`, `bigint`, `timestamp`, `uuid`, and `decimal`.

All can express the same **business semantics** while having different physical shapes.

| Concept | Function | Example |
| --- | --- | --- |
| **Serialization** | Object → JSON/BSON/bytes/AttributeValue | `Product` → BSON document |
| **Deserialization** | JSON/BSON/bytes/AttributeValue → object | BSON Date → `Instant` |
| **Mapping** | Specifies which stored field corresponds to which attribute, type, and version | `product_id` → `productId`, `price_minor` → `long` |
| **Validation** | Verifies structural and business validity | `priceMinor >= 0`, non-empty `currency` |
| **Migration / Upcasting** | Converts legacy-schema records to the new shape safely | V1 `priceVnd` → V2 `priceMinor` + `currency` |

A serializer can encode a **business-invalid** value into completely valid bytes. Therefore, “serialization succeeded” never implies “the data is valid.”

## 2. Visualizing the End-to-End Data Path

~~~mermaid
flowchart TD
    C["HTTP client / event producer"] --> J["JSON / message payload"]
    J --> D["Deserialize into Java DTO"]
    D --> V["Validate input and domain"]
    V --> M["Map to persistence model"]
    M --> S["Driver codec / serializer"]
    S --> N[("NoSQL store")]
    N --> R["Driver decode"]
    R --> P["Persistence model"]
    P --> U["Map to domain / response DTO"]
    U --> O["Serialize JSON / event"]
    O --> C
~~~

These arrows represent **contract boundaries**:

1. **External contract:** how clients send JSON (snake_case vs. camelCase, timestamp formats, etc.).
2. **Domain contract:** how prices, statuses, identity, and invariants behave in Java.
3. **Persistence contract:** document/column names and types, and which fields indexes target.
4. **Message contract:** whether emitted events remain readable by older consumers.

You do not always need a separate Java class for every arrow in a small application. However, when API, domain, and database contracts **evolve at different rates**, sharing one class causes changes in one layer to break the others.

### 2.1. Distinguishing DTOs from Storage Models

A create-product request **must not dictate every stored field**:

~~~json
{
  "name": "Office desk",
  "priceMinor": 1390000,
  "currency": "VND"
}
~~~

The application supplies:

~~~text
productId      ← server-generated
createdAt      ← server-recorded
version        ← initialized to 1
active         ← false per workflow
tenantId       ← from authenticated caller identity
~~~

Deserializing a request directly into a persistence entity and saving it as-is lets clients accidentally or maliciously supply **`tenantId`, `status`, `isAdmin`, or `version`** without authorization. Explicitly restrict accepted fields and **map deliberately**.

## 3. JSON Does Not Align One-to-One with Java's Type System

Standard JSON has basic types:

- Object.
- Array.
- String.
- Number.
- Boolean.
- Null.

JSON **has no native types** for `UUID`, `Instant`, `Decimal128`, binary data, 64-bit integers distinct from floats, or Java enums. Those semantics must be carried via **data conventions** and mapping.

Example:

~~~json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "createdAt": "2026-11-14T08:00:00Z",
  "amount": 1390000.25,
  "contentBase64": "AQIDBA=="
}
~~~

At the JSON level, this is still merely **two strings, one number, and another string**. Java code may map them to:

~~~text
id            → java.util.UUID
createdAt     → java.time.Instant
amount        → java.math.BigDecimal
contentBase64 → byte[]
~~~

Differing conventions between services cause the same payload to be interpreted differently. For example, a timestamp lacking an offset may be treated as UTC in service A yet local server time in service B.

### 3.1. Java `Map<String, Object>` Is Not a Stable Schema

When parsing JSON into **`Map<String, Object>`**, libraries may instantiate **`Integer`**, **`Long`**, **`Double`**, **`BigDecimal`**, **`List`**, or **`Map`** depending on configuration and runtime values.

~~~java
Map<String, Object> payload = ...;
Object amount = payload.get("amount");
~~~

Direct casting:

~~~java
long amount = (Long) payload.get("amount");
~~~

can throw **`ClassCastException`** if the parser instantiated **`Integer`**, even for an ordinary JSON number. When payloads follow a known contract, use strongly typed DTOs or **`JsonNode`** with controlled conversions.

For genuinely dynamic payloads, `Map` remains useful, provided you explicitly handle integer widths, decimals, missing fields, and nested objects—never treat `Map` as a way to bypass schema discipline.

## 4. Common Data Type Mapping Reference

| Business concept | Java type to consider | JSON API | MongoDB BSON | DynamoDB / Redis / Cassandra |
| --- | --- | --- | --- | --- |
| Identifier | `String` or `UUID` | String | String / Binary UUID per codec | `S`/`B`, bytes, `uuid`/`text` |
| Small count | `int`/`Integer` | Number | `Int32`/`Int64` per mapping | `N`, string/bytes, `int` |
| Large count | `long`/`Long` | Number | `Int64` | `N`, string/bytes, `bigint` |
| Money in minor units | `long` or `BigInteger` if truly needed | Number or String per contract | `Int64`/`Decimal128` per domain | `N`, string/bytes, `bigint`/`decimal` |
| Exact decimal | `BigDecimal` | Number or String per contract | `Decimal128` | `N`, formatted string, `decimal` |
| Approximate measurement | `double`/`Double` | Number | `Double` | `N`, string/bytes, `double` |
| Absolute instant | `Instant` | ISO 8601 with offset | `Date` (milliseconds) | App-chosen `S`/`N`, bytes, `timestamp` |
| Calendar date without time | `LocalDate` | `YYYY-MM-DD` | String / Date per convention | `S`, string, `date` |
| Boolean flag | `boolean`/`Boolean` | Boolean | Boolean | `BOOL`, string/bytes, `boolean` |
| Bounded enum | `enum` | String | String | `S`, string, `text` |
| Binary data | `byte[]` / `ByteBuffer` | Base64 if JSON | `Binary` | `B`, bytes, `blob` |
| List | `List<T>` | Array | Array | `L`, JSON/bytes, `list<T>` |
| Nested structure | `record`/`class`/`Map` | Object | Embedded document | `M`, JSON/bytes, `UDT`/`map` per schema |

**This table is a conceptual mapping, not automatic conversion.** For example, DynamoDB has no native timestamp type matching **`Instant`**; applications typically store ISO 8601 strings or epoch numbers by convention. Cassandra has `timestamp`, yet precision and driver encoding must still be verified.

Choices like **`String` vs. `UUID`**, **`long` vs. `BigDecimal`**, and **`Instant` vs. `LocalDate`** must rest on data semantics, query/index support, and compatibility requirements.

## 5. Numeric Mapping: Avoiding Precision Loss and Overflow

### 5.1. Money Must Not Arbitrarily Use `double`

Binary floating-point cannot represent every decimal fraction exactly. Example:

~~~java
double a = 0.1;
double b = 0.2;
System.out.println(a + b == 0.3); // false
~~~

For money and exact figures, two common strategies exist:

**A. Integer Minor Units**

~~~java
long priceMinor = 1_390_000L; // VND per example contract
long subtotalMinor = Math.multiplyExact(priceMinor, 3);
~~~

Arithmetic stays in exact integers, easy to compare and store. However, you must **specify units**, FX/rounding rules, and overflow checks. Never assume all currencies share the same decimal scale.

**B. `BigDecimal`**

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal unitPrice = new BigDecimal("1390000.25");
BigDecimal quantity = new BigDecimal("3");
BigDecimal subtotal = unitPrice.multiply(quantity);
BigDecimal rounded = subtotal.setScale(2, RoundingMode.HALF_UP);
~~~

Construct `BigDecimal` from **decimal strings** or equally exact representations—never **`new BigDecimal(0.1)`** when intending exact decimal `"0.1"`.

### 5.2. `BigDecimal` Differs from `Decimal128`

**Java's `BigDecimal`** supports precision and scale ranges that differ from **BSON `Decimal128`**. Converting `BigDecimal` to `Decimal128` can fail if the value exceeds `Decimal128`'s limits. Similarly, DynamoDB `N` imposes service-specific precision and magnitude limits.

MongoDB Java driver example:

~~~java
import java.math.BigDecimal;
import org.bson.types.Decimal128;

BigDecimal amount = new BigDecimal("1390000.25");
Decimal128 bsonAmount = new Decimal128(amount);
BigDecimal restored = bsonAmount.bigDecimalValue();
~~~

**Not every `BigDecimal` maps cleanly into `Decimal128`.** Validate ranges and rounding before persisting; never let a driver silently narrow precision without application awareness.

### 5.3. JSON Numbers and JavaScript Limits

A Java **`long`** can exceed the safe integer range accurately representable by JavaScript **`Number`**. When APIs pass large numeric IDs or huge integer values to frontends, use **decimal strings** in JSON per contract rather than forcing clients to parse into `Number`.

Example:

~~~json
{
  "eventId": "9223372036854775807",
  "count": 120
}
~~~

**`eventId`** is an identifier string, not an arithmetic quantity. Applying string representation must stay **consistent** across APIs, events, and database mappings; switching from number to string is not automatically compatible for every consumer.

## 6. Temporal Mapping: `Instant`, `LocalDate`, and Timezones

A field named **`createdAt`** usually denotes **an absolute instant** on the UTC timeline; in Java, **`Instant`** is the right type.

A field named **`checkInDate`** may denote only a **calendar date at a venue**; **`LocalDate`** fits better. An appointment at 09:00 in a city's timezone needs **`LocalDateTime` + `ZoneId`** or full timezone rules.

| Question | Usually appropriate type |
| --- | --- |
| When did the server commit the event? | `Instant` |
| What is the birthdate or check-in date? | `LocalDate` |
| Meeting at 09:00 in a specific timezone? | `ZonedDateTime` or `LocalDateTime` with `ZoneId` |
| Timestamp with offset in API? | `OffsetDateTime`, or `Instant` after normalization |
| Elapsed time span? | `Duration` |

Example:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant createdAt = Instant.parse("2026-11-14T08:00:00Z");
LocalDate checkInDate = LocalDate.parse("2026-12-01");

ZonedDateTime localDisplay =
        createdAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

### 6.1. MongoDB BSON `Date` and Precision

**BSON `Date`** stores instants in **milliseconds since the Unix epoch**. Java **`Instant`** supports nanosecond precision; converting to BSON `Date` drops sub-millisecond components.

~~~java
import java.time.Instant;
import java.util.Date;

Instant input = Instant.parse("2026-11-14T08:00:00.123456789Z");
Date bsonDateRepresentation = Date.from(input);
Instant restored = bsonDateRepresentation.toInstant();
// restored is typically at millisecond resolution:
// 2026-11-14T08:00:00.123Z
~~~

**Round-tripping does not preserve nanoseconds** when the target storage format keeps only milliseconds. That difference can impact event keys, sorting, deduplication, or fine-grained latency measurements.

### 6.2. Never Store Absolute Instants as `LocalDateTime` Without a Timezone

~~~text
2026-11-14T08:00:00
~~~

This string **does not state** whether it is 08:00 UTC, Vietnam time, or another server's zone. If one service defaults to UTC while another defaults to machine timezone, values diverge by hours.

Best practices:

- Send **ISO 8601 with offset or `Z`** for absolute instants.
- Store **`Instant`** in the domain where appropriate.
- Store business schedule timezones separately.
- Never trust untrusted client timestamps as authoritative security/transaction commit times.
- Verify precision across JSON, BSON, CQL, and APIs.

### 6.3. Distinguish Event Time from Persistence Time

~~~text
eventTime        : sensor measured at 09:00
serverAcceptedAt : server received at 09:30
committedAt      : persisted at 09:30:01
expiresAt        : business expiration instant
~~~

These fields mean different things. Mixing them during serialization or deriving `expiresAt` from `eventTime` without a clear contract breaks TTL and retention, especially for late-arriving data.

## 7. UUIDs, IDs, and Binary Encoding

Java provides **`UUID`**:

~~~java
import java.util.UUID;

UUID id = UUID.fromString(
    "550e8400-e29b-41d4-a716-446655440000"
);
String text = id.toString();
~~~

A UUID is a **128-bit** value with a canonical 36-character text form. In NoSQL, you can store it as:

- **String:** human-readable, easy to inspect and exchange over JSON.
- **Native binary/UUID:** saves bytes and suits certain indexes/drivers.

However, binary storage requires specifying **byte order, UUID representation, endianness, and codecs**. Two systems reading the same 16 bytes may reconstruct different UUIDs if they disagree on byte-order conventions.

In the MongoDB Java driver, **`UUID` representation** and BSON binary subtypes are critical configuration settings when reading legacy records or data written by other clients. Never change UUID encoding in production without round-trip testing against **historical records**.

### 7.1. API IDs Need Not Match Physical Storage Keys

An API returns:

~~~json
{
  "orderId": "550e8400-e29b-41d4-a716-446655440000"
}
~~~

While storage persists:

~~~text
partitionKey = "TENANT#shop-42"
sortKey      = "ORDER#550e8400-e29b-41d4-a716-446655440000"
~~~

**Public ID**, **partition key**, and **sort key** do not need identical types or single-field structures. Mappers may construct and parse composite keys from multiple attributes.

Keep **public IDs immutable** when refactoring storage layouts; if mappers leak physical keys into APIs, migrations can force breaking every client.

## 8. Null, Missing, and Default Values

NoSQL documents distinguish three states:

~~~json
{ "productId": "P-42" }
~~~

~~~json
{ "productId": "P-42", "description": null }
~~~

~~~json
{ "productId": "P-42", "description": "" }
~~~

Above:

- **Missing**: field is absent.
- **Null**: field is present with value `null`.
- **Empty string**: a valid string of zero length.

These can mean different things in a `PATCH` API:

~~~json
{}
~~~

may mean **change nothing**;

~~~json
{ "description": null }
~~~

may mean **clear the description**;

~~~json
{ "description": "" }
~~~

may mean **set description to an empty string**.

**Never assume mappers automatically preserve missing vs. null.** A Java record with **`String description`** evaluates to `null` for both missing and explicit `null` unless presence metadata is captured separately.

### 8.1. Primitives and Wrappers Differ

~~~java
record ProductA(boolean active, long stock) {}
record ProductB(Boolean active, Long stock) {}
~~~

Primitives **`boolean`** and **`long`** cannot represent `null`; they default to `false` and `0` in default initialization contexts. Wrappers **`Boolean`** and **`Long`** are nullable.

If a legacy record **lacks `active`**, silently mapping it to `false` can mark active products as discontinued. That is a business logic change, not a minor technical detail.

Sensible choices:

- For **required** fields, check presence at DB/DTO boundaries and reject missing values.
- For fields with **business-valid defaults**, document the default and when it applies.
- For **PATCH**, use a representation distinguishing **absent/null/value** (e.g., JSON tree, patch operations, or tri-state wrappers), rather than inferring from a plain nullable field.
- For historical records, write **upcasters/migrations** to upgrade old schemas deterministically.

### 8.2. `Optional` Alone Does Not Solve Every Case

**`Optional<T>`** expresses optionality in certain Java APIs, yet does not inherently distinguish **field absent** from **explicit JSON `null`**. Mappers also require specific modules or rules to serialize `Optional` properly.

In persistence models and update DTOs, pick representations matching the contract rather than sprinkling `Optional` across every field as a universal fix.

## 9. Hands-On Example with Jackson and Java 21

**Jackson** is a widely used library for converting between JSON and Java objects. The example below uses **`record`** and **`java.time.Instant`**.

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import java.io.IOException;
import java.time.Instant;

public class JacksonProductExample {

    public record ProductDto(
            String productId,
            String name,
            long priceMinor,
            String currency,
            Instant createdAt
    ) {}

    public static void main(String[] args) throws IOException {
        ObjectMapper mapper = new ObjectMapper()
                .registerModule(new JavaTimeModule())
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        String json = """
                {
                  "productId": "P-42",
                  "name": "Office desk",
                  "priceMinor": 1390000,
                  "currency": "VND",
                  "createdAt": "2026-11-14T08:00:00Z"
                }
                """;

        ProductDto product = mapper.readValue(json, ProductDto.class);
        String serializedAgain = mapper.writeValueAsString(product);

        System.out.println(product.priceMinor());
        System.out.println(serializedAgain);
    }
}
~~~

**Key points to understand:**

- **`JavaTimeModule`** enables Jackson support for **`java.time`** types including `Instant`. Include the matching dependency in the project.
- **`WRITE_DATES_AS_TIMESTAMPS = false`** formats timestamps as ISO strings rather than numeric timestamps or arrays.
- **`FAIL_ON_UNKNOWN_PROPERTIES`** rejects unexpected fields in strict contracts, though it may be unsuitable for events needing forward extensibility.
- **`ObjectMapper`** is reusable once configured; avoid recreating it per request.

This snippet performs only parsing/serialization. It **does not validate** negative `priceMinor`, allowed currencies, or whether the caller owns `productId`.

### 9.1. Different Field Naming Between JSON and Java

When an API uses **`snake_case`**:

~~~json
{
  "product_id": "P-42",
  "price_minor": 1390000
}
~~~

use annotations:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public record ProductApiDto(
        @JsonProperty("product_id") String productId,
        @JsonProperty("price_minor") long priceMinor
) {}
~~~

Or configure a consistent naming strategy across the API if contracted. **Never mix naming strategies inconsistently** between APIs and database models; NoSQL indexes and queries must match actual stored field names.

### 9.2. When Should Unknown Fields Be Ignored?

For multi-consumer events, a new field in the payload:

~~~json
{
  "productId": "P-42",
  "priceMinor": 1390000,
  "promotionBadge": "SALE"
}
~~~

can break old consumers if they reject unknown fields. To support **forward compatibility**, configure **ignore unknown** on the appropriate event/DTO layer:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record ProductUpdatedEvent(
        String productId,
        long priceMinor
) {}
~~~

However, **ignoring unknown fields has risks**: if a client misspells **`priceMnor`**, the mapper may drop the typo and default **`priceMinor=0`**. Therefore:

- **Write APIs from untrusted clients:** generally use strict validation to catch unexpected fields per contract.
- **Cross-service events:** may use looser forward compatibility, while still validating required fields and `schemaVersion`.
- **Historical DB records:** use upcasters rather than silently dropping data.

No single unknown-field setting fits every boundary.

### 9.3. `JsonNode` Helps Distinguish Missing vs. Null

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
JsonNode root = mapper.readTree(
        "{\"description\": null}"
);

boolean present = root.has("description"); // true for explicit null
boolean isNull = root.path("description").isNull(); // true
boolean missing = root.path("other").isMissingNode(); // true
~~~

This preserves **presence** metadata when handling `PATCH` or multi-version payloads. Still apply **controlled type conversion** and validation before persisting—never pipe untrusted `JsonNode` trees straight into database update commands.

## 10. MongoDB: Java Objects, `Document`, BSON, and POJO Codecs

MongoDB stores **BSON documents**, not raw JSON text. BSON provides native types such as **`ObjectId`, `Int32`, `Int64`, `Double`, `Decimal128`, `Date`, `Binary`, `Boolean`, `Array`, `Embedded Document`**.

### 10.1. Manual Mapping Makes Types Explicit

Example constructing a **`Document`** in Java:

~~~java
import org.bson.Document;
import org.bson.types.Decimal128;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Date;

Instant now = Instant.parse("2026-11-14T08:00:00Z");

Document stored = new Document("_id", "P-42")
        .append("name", "Office desk")
        .append("price", new Decimal128(new BigDecimal("1390000.25")))
        .append("currency", "VND")
        .append("createdAt", Date.from(now))
        .append("schemaVersion", 2);

String id = stored.getString("_id");
BigDecimal price =
        stored.get("price", Decimal128.class).bigDecimalValue();
Instant createdAt = stored.getDate("createdAt").toInstant();
~~~

**Note:** `Document` is an in-memory Java representation. On write, **codecs** convert Java types to BSON; on read, codecs decode BSON back to Java values. Building a `Document` in memory **does not prove** it persisted or matches database validation rules. Integration tests must verify round-trips through the actual driver and server.

### 10.2. `ObjectId` Is Not Interchangeable with `String`

MongoDB defaults **`_id`** to `ObjectId` when the application supplies none. In Java:

~~~java
import org.bson.types.ObjectId;

ObjectId id = new ObjectId();
String textId = id.toHexString();
ObjectId restored = new ObjectId(textId);
~~~

If an API accepts a hex string while the database stores **`ObjectId`**, querying with a `String` **will not match** because BSON `String` differs from `ObjectId`. Mappers must convert to the right type **before building queries**. Conversely, if the app deliberately stores `_id` as `String`, never coerce IDs into `ObjectId`.

### 10.3. POJO Codecs and Framework Mapping

**MongoDB POJO codecs** or frameworks like **Spring Data MongoDB** map classes/records ↔ documents via annotations and conventions. These reduce boilerplate, yet you must verify:

- Field names and **`_id`** mapping.
- BSON types for numbers, dates/times, UUIDs, and decimals.
- Immutable class/record constructor instantiation.
- Polymorphism, enums, and nested collection types.
- Handling missing/null fields, renamed fields, and legacy mistyped data.
- Default values and custom converters.

Never assume a **Jackson JSON-layer** annotation automatically controls field names in a **MongoDB document codec**. Each mapping layer has its own annotations and rules; keep boundaries explicit in the codebase.

### 10.4. Full Document Replacement Can Drop Fields

Suppose service V2 saves:

~~~json
{
  "_id": "P-42",
  "name": "Office desk",
  "priceMinor": 1390000,
  "searchBoost": 12
}
~~~

Service V1 knows only **`_id`, `name`, `priceMinor`**, reads the record, and runs **`replaceOne`** with its V1 object. Unless the serializer preserves unknown fields, **`searchBoost` vanishes**.

Contextual solutions:

- For price-only edits, use **`$set`** on just the changed field instead of replacing the whole document.
- Use **versioning / optimistic concurrency** to prevent concurrent overwrites.
- Plan schema rollouts so older writers do not erase newer fields.
- When full read–modify–write is necessary, retain unknown extension fields deliberately and validate carefully.

**Serializers do not arbitrate concurrent updates.** A clean object round-trip still loses data if the object omits fields present in the current stored record.

## 11. DynamoDB: `AttributeValue` and Java Type Mapping

AWS DynamoDB uses **`AttributeValue`** with types such as **`S`, `N`, `B`, `BOOL`, `NULL`, `L`, `M`** and set types. In AWS SDK for Java v2, building an item with the low-level API:

~~~java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import java.util.Map;

Map<String, AttributeValue> item = Map.of(
        "PK", AttributeValue.builder().s("PRODUCT#P-42").build(),
        "SK", AttributeValue.builder().s("PROFILE").build(),
        "name", AttributeValue.builder().s("Office desk").build(),
        "priceMinor", AttributeValue.builder().n("1390000").build(),
        "active", AttributeValue.builder().bool(true).build(),
        "createdAt",
        AttributeValue.builder().s("2026-11-14T08:00:00Z").build()
);
~~~

**Common pitfalls:**

- Type **`N`** accepts numeric values encoded as **decimal strings in the API**, yet it is a **DynamoDB Number**, not a String `S`.
- **`S("1390000")`** and **`N("1390000")`** differ in comparison and sorting.
- There is no native **`Instant`** type; storing timestamps under `S` or `N` requires a consistent convention.
- **`PK`/`SK`** are physical access keys, not necessarily identical to public entity IDs.
- Never assume Java **`null`** fields become `AttributeValue` `NULL`; mappers may skip, remove, or write `NULL` depending on configuration.

Reading values:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

String name = item.get("name").s();
long priceMinor = Long.parseLong(item.get("priceMinor").n());
Instant createdAt = Instant.parse(item.get("createdAt").s());

// If using decimals with fractional parts:
BigDecimal amount = new BigDecimal("1390000.25");
String dynamoNumber = amount.toPlainString();
~~~

When an item might omit **`priceMinor`**, check **`item.get("priceMinor") != null`** before calling **`n()`** and handle per schema. The snippet above assumes a valid item.

### 11.1. Enhanced Client and Automated Mappers

In larger apps, **DynamoDB Enhanced Client** and table schemas reduce manual `AttributeValue` map construction. You still must specify:

- **Partition key / sort key** and index attributes.
- Converters for **`Instant`, `UUID`, enums, `BigDecimal`** per chosen policy.
- Behavior for **`null` fields** in `PutItem`/`UpdateItem`.
- Nested object mapping and schema versioning.
- Conditional writes to guard versions and uniqueness.

Never assume a **`Long`** property always serializes to `N` with identical overflow handling across SDK versions. Run round-trip tests with your exact converter setup.

### 11.2. String Timestamps Sort Correctly Only Under Strict Rules

When storing ISO 8601 timestamps inside a **sort key**, standardize:

- Timezone (typically UTC).
- Fixed length, fractional-second digit count, and formatting.
- Escaping rules for composite key components.

For example, strings representing the same instant with different offsets:

~~~text
2026-11-14T08:00:00Z
2026-11-14T15:00:00+07:00
~~~

do not sort identically under string comparison despite representing the exact same instant. To sort chronologically, normalize representations or use fixed-order epoch encodings.

## 12. Redis: Byte Values Have No Intrinsic Domain Types

A Java application can store the same product in Redis in several ways:

~~~text
SET product:P-42 "{...JSON...}"
SET product:P-42 <binary codec output>
HSET product:P-42 name "Office desk" priceMinor "1390000"
~~~

Redis supports data structures like strings, hashes, lists, sets, and sorted sets, yet **Java object semantics and field encodings are chosen by the application**. For string/blob values:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = ...; // unified configuration

byte[] bytes = mapper.writeValueAsBytes(productDto);
// redisClient.set(keyBytes, bytes); // transport illustration

ProductDto restored =
        mapper.readValue(bytes, ProductDto.class);
~~~

This illustrates the **JSON ↔ `byte[]` path**, not a specific Redis client API. With Spring Data Redis, Lettuce, Jedis, or other clients, configure serializers for both **keys and values** and ensure all services read the exact same format.

### 12.1. Never Swap Serializers Silently

If keys previously held UTF-8 JSON and a new deploy switches to a binary codec, old cached entries throw deserialization exceptions. Rollout strategies:

- **Versioned keys:** `product:v1:P-42`, `product:v2:P-42`.
- **Versioned payloads** with readers supporting legacy versions.
- Controlled cache eviction when data is regenerable, paired with warm-up/rate limits.
- Dual-read during transitions if needed.

For data that **is not regenerable cache**, mass key deletion is never a safe migration strategy.

### 12.2. TTL Does Not Live Inside JSON Unless Modeled Explicitly

When a Redis key has a 300-second TTL, the expiration deadline is **key metadata**, not automatically inside the JSON payload.

~~~text
key: product:P-42
value: {"productId":"P-42","priceMinor":1390000}
TTL: 300 seconds
~~~

An application deserializing only the value does not learn the remaining TTL. If business logic needs expiration such as **`tokenExpiresAt`**, store and verify that field under its own contract; never infer authorization validity solely from key presence across caches.

### 12.3. Binary Payloads and Internal Codecs

Codecs like JSON, MessagePack, CBOR, Protobuf, or custom serializers trade off compactness, speed, readability, and compatibility. Compact binary formats shrink payloads yet:

- Are harder to inspect directly when debugging.
- Require strict versioning and schema definitions.
- Depend on library codecs and unknown-field handling.
- Risk tight coupling to internal Java classes, complicating migrations.

Never use **Java native `ObjectInputStream` serialization** as a long-term cross-service contract just because it serializes objects automatically; it carries severe security risks on untrusted inputs, class-compatibility fragility, and operational pain.

## 13. Cassandra CQL and HBase: Column and Byte Mapping

### 13.1. Cassandra Has Declared Column Types

Example CQL table:

~~~sql
CREATE TABLE telemetry.events_by_device (
    device_id text,
    event_time timestamp,
    event_id uuid,
    amount decimal,
    PRIMARY KEY ((device_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

The Java driver maps:

~~~text
device_id  text      ↔ String
event_time timestamp ↔ Instant
event_id   uuid      ↔ UUID
amount     decimal   ↔ BigDecimal
~~~

Java driver example (assuming an initialized **`session`**):

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

CqlSession session = ...;

PreparedStatement prepared = session.prepare("""
        INSERT INTO telemetry.events_by_device
        (device_id, event_time, event_id, amount)
        VALUES (?, ?, ?, ?)
        """);

BoundStatement bound = prepared.bind(
        "device-42",
        Instant.parse("2026-11-14T08:00:00Z"),
        UUID.fromString("550e8400-e29b-41d4-a716-446655440000"),
        new BigDecimal("1390000.25")
);

session.execute(bound);
~~~

Key points:

- **CQL `timestamp`** has its own semantics and resolution; verify behavior when mapping nanosecond `Instant`s.
- **CQL `decimal`** supports arbitrary decimals with rules different from BSON `Decimal128`; never assume identical bounds.
- **CQL `list`/`set`/`map`/UDTs** require exact element types; Java generics and codecs must match.
- Partition and clustering key fields must preserve exact types and formats so queries route to the right partitions.

Never map every column to **`String`** just to avoid writing codecs, especially when numeric comparisons, range queries, or timestamp sorting are needed. Strings **`"100"`** and **`"20"`** sort opposite to numeric order.

### 13.2. HBase Requires Explicit Byte Rules

In HBase, row keys, column families, qualifiers, and values are raw byte sequences. Applications need an explicit contract:

~~~text
Row key: deviceId + day + reverseTime + eventId
Family:  m
Qualifier: temperature
Value:   24.3 encoded with an agreed codec
~~~

Number-to-byte encoders must match the engine's byte-order comparison rules:

- 64-bit numbers require a fixed endianness.
- Composite row keys need fixed segment lengths or unambiguous delimiters.
- To time-scan in byte order, encode timestamps so **lexicographic byte order** preserves chronological order.
- Changing row-key encoding normally requires data migration, not just editing a Java class.

**More important than library choice** is ensuring every producer and consumer on the table uses the exact same encode–decode spec, verified with byte-level tests.

## 14. Separating Domain Models from Persistence Models When Helpful

A domain model might look like:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record Product(
        ProductId id,
        ProductName name,
        Money price,
        Instant createdAt
) {}

public record ProductId(String value) {}
public record ProductName(String value) {}
public record Money(BigDecimal amount, String currency) {}
~~~

The domain model uses **value objects** to express IDs, names, and money clearly. MongoDB and DynamoDB do not inherently know how to persist these wrappers.

A persistence document can be simpler:

~~~java
public record ProductDocumentV2(
        String id,
        String name,
        String amountDecimal,
        String currency,
        String createdAt,
        int schemaVersion
) {}
~~~

Here storing **`amountDecimal`** and **`createdAt`** as Strings is **purely an illustrative example**, not a blanket recommendation: if the database needs range queries or sorting by price and time, native `Decimal128`/`Date`/`N` types fit better. Pick storage types based on queries, precision, and driver support.

Mappers perform controlled conversion:

~~~text
Domain Product
  ProductId("P-42")         → document.id = "P-42"
  Money(1390000.25, "VND")  → document.amountDecimal = "1390000.25"
  Instant(createdAt)       → document.createdAt = ISO-8601 UTC

On read:
  document.schemaVersion → choose decode path
  parse money and timestamp
  validate domain invariants
  construct Product
~~~

Separating models ensures:

- The domain stays free of database annotations and codecs.
- APIs can rename fields without altering DB columns/indexes.
- Historical data can be upcast before entering the domain.
- Persistence models explicitly manage keys, TTLs, and technical fields.

The trade-off is extra mapping code and classes; smaller apps may map directly while remaining conscious of the coupling.

## 15. Serialization Schemas Are Versioned Contracts

NoSQL stores retain data **far longer than a single deployment**. A document written by Java V1 may be read by V5 months later. Consumers can trail producers by one or more versions.

Example schema V1:

~~~json
{
  "schemaVersion": 1,
  "productId": "P-42",
  "priceVnd": 1390000
}
~~~

Schema V2:

~~~json
{
  "schemaVersion": 2,
  "productId": "P-42",
  "priceMinor": 1390000,
  "currency": "VND"
}
~~~

Changing from **`priceVnd`** to **`priceMinor` + `currency`** is a semantic change. Never decode V1 with V2 logic and blindly default every legacy record's currency to VND if legacy data actually held multiple currencies.

### 15.1. Three Migration Strategies

**Read old / write new (upcaster):**

- Readers know how to decode both V1 and V2.
- On load into domain, upcast V1 to the unified model.
- All new writes use V2.
- Optionally backfill later to eliminate legacy debt.

**Database backfill:**

- Scan legacy documents in batches.
- Transform schemas once rules are verified.
- Maintain checkpoints/idempotency and track failures.
- Enable strict validators after legacy records and old writers are retired.

**Time-bounded dual-read / dual-write:**

- Helpful while multiple reader/writer versions coexist.
- Risks two fields diverging; specify **which field is authoritative** and when transition ends.

### 15.2. Schema Evolution Compatibility Table

| Change | Can old readers read it? | Risk |
| --- | --- | --- |
| Add optional field | Possibly, if readers tolerate unknown fields | Strict readers reject it |
| Add required field | New readers may fail on old records | Needs valid default or migration |
| Rename field | Usually breaking without aliases/upcasters | Readers miss the value |
| Change number → string | Often breaking | Query/index and parsing break |
| Change unit VND → cents | Semantically breaking | Wrong financial totals even when parsing succeeds |
| Add enum value | Old consumers may not know it | Enum parser throws or mis-maps |
| Remove field | Old readers may depend on it | Required field becomes missing |
| Change UUID/row-key encoding | Records may become unfindable | Migration or dual-lookup required |

A responsible workflow stores **`schemaVersion`** where needed, verifies **reader and writer compatibility** before rollout, and preserves a path to read historical records.

## 16. Upcasting Legacy Data: Java Example

Suppose the system verified that **every V1 `Product`** used VND with no other currencies. You can upcast V1 to the current model:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.math.BigDecimal;

public record ProductCurrent(
        String productId,
        BigDecimal amount,
        String currency
) {}

public final class ProductUpcaster {
    public static ProductCurrent read(JsonNode node) {
        int version = node.path("schemaVersion").asInt(-1);
        String id = requiredText(node, "productId");

        return switch (version) {
            case 1 -> {
                if (!node.path("priceVnd").isIntegralNumber()) {
                    throw new IllegalArgumentException("invalid V1 price");
                }
                yield new ProductCurrent(
                        id,
                        new BigDecimal(node.get("priceVnd").asText()),
                        "VND"
                );
            }
            case 2 -> {
                if (!node.path("priceMinor").isIntegralNumber()) {
                    throw new IllegalArgumentException("invalid V2 price");
                }
                yield new ProductCurrent(
                        id,
                        new BigDecimal(node.get("priceMinor").asText()),
                        requiredText(node, "currency")
                );
            }
            default -> throw new IllegalArgumentException(
                    "unsupported schemaVersion: " + version
            );
        };
    }

    private static String requiredText(JsonNode node, String field) {
        JsonNode value = node.get(field);
        if (value == null || !value.isTextual() || value.asText().isBlank()) {
            throw new IllegalArgumentException("missing/invalid " + field);
        }
        return value.asText();
    }
}
~~~

In this example, **`currency=VND`** for V1 is a **verified assumption**. Without proof, defaulting currency corrupts semantics. Likewise, reading numbers via **`asText()`** is safe only after validating numeric types and bounds per contract; a production upcaster also checks value caps, currencies, and business rules.

### 16.1. Unknown Schema Versions Must Have Explicit Behavior

When a V2 consumer receives **`schemaVersion=3`**:

- It may **reject and route to a DLQ** if it cannot interpret the semantics.
- It may **continue reading** if the format is explicitly designed and proven compatible.
- You may need to **deploy new readers before producers emit V3**.

Never silently coerce a V3 event into a V2 object if doing so drops critical fields or alters value meanings.

## 17. Event Schemas Differ from Stored Document Schemas

A system may emit events to update read projections:

~~~json
{
  "eventId": "evt-091",
  "eventType": "ProductPriceChanged",
  "schemaVersion": 2,
  "aggregateId": "P-42",
  "aggregateVersion": 18,
  "payload": {
    "newPriceMinor": 1390000,
    "currency": "VND"
  }
}
~~~

At least three distinct versions exist:

1. **Event `schemaVersion`:** message payload structure and types.
2. **`aggregateVersion`:** product state sequence used to handle duplicates/reordering.
3. **Persistence `schemaVersion`:** stored database document layout.

These three versions **do not have to match**. An event under schema V2 can describe `Product` aggregate version 18 and be saved into a document under schema V3.

### 17.1. Full-State vs. Delta Events Have Different Mappings

**Full-state events** carry all state required for a projection. If version 18 arrives before 17, consumers can apply **conditional upsert-if-newer** in suitable designs and ignore 17.

**Delta events** carry only incremental changes:

~~~json
{
  "aggregateId": "inventory:SKU-8",
  "aggregateVersion": 18,
  "quantityDelta": -2
}
~~~

If version 17 has not arrived yet, consumers generally **cannot jump straight** from state 16 to 18 without losing delta 17. Checkpoints, gap detection, replay, or snapshot fetches are required.

Serializers/deserializers do not solve **idempotency, ordering, and atomicity**. Event mapping contracts must pair with an explicit consumption strategy.

## 18. Type Coercion Must Be Controlled at Boundaries

Some libraries enable automatic **coercion**:

~~~json
{
  "stock": "10",
  "active": "true",
  "priceMinor": 1390000.5
}
~~~

These fields might coerce into numbers/booleans depending on settings, yet that convenience carries risks:

- Input string **`"10"`** being accepted does not mean the database wants a `String`.
- **`1390000.5`** must not be silently truncated to `long` `1390000` if it represents money.
- **`"true"`** and boolean **`true`** are different JSON types.
- A misspelled enum might coerce to `null`/default and trigger unintended state.

Define explicitly:

- Which coercions are permitted, and on which APIs?
- Which fields require strict exact types?
- Will precision loss or overflow be **rejected** or rounded per business policy?
- Should warnings/metrics fire when legacy inputs need conversion?

**“Parseable data” is not equivalent to “right type and right meaning.”**

### 18.1. Enums Should Not Rely on Ordinals

~~~java
enum OrderStatus {
    PENDING, CONFIRMED, CANCELLED
}
~~~

If stored by **ordinal 0/1/2**, inserting a new enum constant in the middle causes old stored data to decode as the wrong status. Always persist **stable string codes** or explicitly managed numeric codes decoupled from Java enum declaration order.

When readers encounter an unknown status:

- For business-critical decisions, **reject or handle the unknown state explicitly**.
- For non-critical UI display, map to an explicit `UNKNOWN` state per contract.
- Never silently map unfamiliar values to `PENDING` or `CANCELLED`.

## 19. Generic Collections and Nested Types in Java

A list of items:

~~~json
[
  {"sku": "BOOK-1", "quantity": 2},
  {"sku": "PEN-3", "quantity": 1}
]
~~~

When deserializing JSON into **`List<OrderLine>`**, preserve generic type info because Java uses **type erasure**:

~~~java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;

public record OrderLine(String sku, int quantity) {}

ObjectMapper mapper = new ObjectMapper();
String json = """
    [
      {"sku": "BOOK-1", "quantity": 2},
      {"sku": "PEN-3", "quantity": 1}
    ]
    """;

List<OrderLine> lines = mapper.readValue(
        json,
        new TypeReference<List<OrderLine>>() {}
);
~~~

Deserializing into raw **`List.class`** yields **`List<Map<String,Object>>`** instead of `List<OrderLine>`, causing `ClassCastException` later at runtime.

For nested structures, also verify:

- Are `null` elements allowed?
- How do empty arrays `[]` differ from missing array fields?
- Are element counts and document sizes capped?
- Are Map keys Strings, and can special characters break queries/indexes?
- Can deeply recursive object graphs occur?

Enforce schemas on critical nested payloads—never assume “flexible documents” means arrays and Maps need no validation.

## 20. Serialization and Schemas Directly Impact Queries and Indexes

Two documents that look identical in a UI yet differ in storage type:

~~~json
{ "price": 100 }
~~~

~~~json
{ "price": "100" }
~~~

When filtering **`price > 90`** or sorting by price, engines behave differently per type and comparison rules. Using strings for numbers yields lexicographic order:

~~~text
"100" < "20" in lexicographical string order
100 > 20 in numeric order
~~~

For timestamps:

~~~text
"2026-11-14T08:00:00Z"
"2026-11-14T15:00:00+07:00"
~~~

represent the same instant yet differ as strings. If storing timestamps as strings in a sort key, standardize on one **canonical format**.

For **partition/shard keys**, serializers also affect **routing**:

- Hashing different byte encodings routes to different shards.
- Numeric **`tenantId=42`** differs from string **`tenantId="42"`** when engines distinguish types.
- Changing a date key from date string to epoch number changes key space and range queries.
- Changing UUID binary encoding makes existing records unfindable by old IDs.

Therefore, any serializer change on **indexed or key fields** must be treated as a **data model change**, backed by migrations and benchmarks.

## 21. Preserving Atomicity and Preventing Lost Updates During Mapping

Consider two writers:

~~~text
Writer A (old version) reads Product v7: id, name, price
Writer B (new version) adds to Product v8: searchBoost=12
Writer A serializes its old Product and replaces the whole document
=> searchBoost vanishes even though A only meant to edit name
~~~

This bug stems from **incomplete-object round-tripping**, not JSON syntax. Safeguards:

1. **Partial updates:** modify only changed fields.
2. **Optimistic versioning:** update conditioned on the expected version.
3. **Controlled schema migrations:** keep old and new writers compatible during rollouts.
4. **Domain/DB validation:** reject states missing required fields.
5. **Field ownership:** each service updates only the fields it owns.

Pseudocode:

~~~text
update Product
where productId = "P-42"
  and version = 7
set name = "Desk A", version = 8

If no match → handle conflict/retry per business rules
~~~

**Never treat a serializer as a concurrency manager.** Serializing a well-typed object does not stop two concurrent requests from overwriting each other; guards belong at the write boundary.

## 22. Security When Deserializing Untrusted Data

Deserialization is an attack surface: a client payload may try to make the application:

- Instantiate unauthorized classes.
- Allocate huge nested structures exhausting RAM/CPU.
- Overwrite privileged fields such as **`role`**, **`tenantId`**, **`balance`**.
- Pass negative numbers, overflows, or huge strings.
- Inject keys handled unexpectedly by parsers or mappers.

### 22.1. Never Enable Arbitrary Polymorphic Deserialization

Some polymorphic mapping features let payloads name concrete Java classes. Enabling **default typing** or accepting arbitrary class names from untrusted JSON without strict allowlists can expose severe deserialization vulnerabilities depending on libraries and classpath.

Prefer:

- Dedicated DTOs per endpoint.
- **Allowlisted** enum/type discriminators with explicit mappers.
- Never letting client payloads select arbitrary Java classes.
- Keeping serialization libraries patched and up to date.

Never use **`ObjectInputStream`** on untrusted user bytes to parse API payloads.

### 22.2. Enforce Resource and Data Limits

Place bounds at the appropriate layers:

- Request/message payload size and document size.
- JSON nesting depth and array element counts.
- String lengths, regex complexity, and dynamic field/tag counts.
- Out-of-range large integers and extreme decimal scales/precisions.
- Parse timeouts, conversion counts, and decompression ratios on compressed payloads.
- Error logging **without leaking tokens, passwords, payment details, or personal data**.

Even after deserialization succeeds, enforce **authentication, authorization, and business validation** before writing. Never trust a `tenantId` from JSON merely because it mapped cleanly to a `String`.

## 23. Performance: More Than Just Picking the Smallest Format

Serialization costs CPU, memory allocations, garbage collection, network bytes, and storage/index size. Every format involves trade-offs:

| Format | Strengths | Costs to consider |
| --- | --- | --- |
| JSON text | Human-readable, easy to debug, broad language support | Repeated keys, parsing/allocation cost, weak schema if unchecked |
| BSON | Native document types suited to MongoDB | Engine-specific types/codecs; not a universal JSON API replacement |
| Protobuf/Avro | Explicit schema, compact across many workloads | Requires schema evolution management and codegen/registries |
| CBOR/MessagePack | Compact binary tree format, rich types | Harder to inspect visually; app must manage schemas |
| CQL typed columns | Storage-aligned types and queries | Tied to Cassandra schemas and limits |
| Redis raw bytes | Flexible, potentially very compact | App must manage codecs and versioning itself |

When benchmarking, never benchmark **`ObjectMapper.writeValueAsString`** in a tight loop and conclude the API is faster overall:

- How much latency is network/DB vs. serialization?
- Do payloads contain huge fields or long arrays?
- Are compression or TLS enabled, and does compression spike CPU?
- How many objects does one request serialize?
- Are mappers/codecs being recreated per call?
- Is reflection/codegen, metadata caching, or allocation creating GC pressure?
- Are you decoding whole documents when only a few fields are needed?

High-impact optimizations usually include **right-sizing payloads, reusing properly configured mappers, bounding schemas, and querying projections**, measured against real CPU, GC, and p99 latency.

### 23.1. Canonicalization When Hashing or Signing Data

Two JSON strings with identical logical content can have different bytes:

~~~json
{"a":1,"b":2}
~~~

~~~json
{"b":2,"a":1}
~~~

If a system **hashes raw JSON bytes** for deduplication or digital signatures, both strings produce different hashes despite having identical fields and values. When hashing or signing by content, define:

- Canonical serialization (field ordering, number/string encoding, normalization).
- Algorithm and format version.
- Rules for ignored fields, null/missing, and timestamps.
- Distinction between **content hashes** and business-meaningful **idempotency keys**.

Never rely on incidental `Map` or serializer field ordering for security or distributed coordination contracts.

## 24. Round-Trip and Schema Compatibility Testing

Serialization test suites should answer two distinct questions:

1. **Round-trip:** Java value → storage format → Java preserves exact meaning?
2. **Compatibility:** New readers decode data written by old writers, and vice versa per contract?

### 24.1. Test Case Matrix

| Category | Inputs | What to verify |
| --- | --- | --- |
| Money | `0`, huge amounts, fractional scales, negatives | No precision loss/overflow; domain rejects invalid inputs |
| Date/time | UTC, non-UTC offsets, nano/milli boundaries | Correct instant; document any precision truncation |
| ID | String/binary UUID, `ObjectId`, large numeric IDs | Byte representation intact; queries use exact type |
| Missing/null | Absent field, `null`, empty string | Matches DTO/PATCH contract |
| Enum | Old, new, and unknown values | Never silently maps into a valid state |
| Nested array | Empty, `null` elements, multi-element | Generic types and element rules preserved |
| Unknown fields | Event with newly added fields | Accepted or rejected per compatibility rules |
| Schema V1/V2 | Historical and current records | Upcaster builds valid domain objects |
| JSON → BSON → JSON | Money, dates, UUIDs, binary | No silent type/precision drift |
| Data update | Old writer reads and updates new document | Does not strip new fields unexpectedly |
| Invalid payload | Too deep, too large, wrong type, invalid numbers | Controlled error without resource exhaustion |
| Cross-language | Java and JS/Go/Python | Shared schemas, units, timezones, byte order |

### 24.2. Example Jackson Round-Trip Test

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductJsonTest {
    record Price(BigDecimal amount, String currency) {}
    record Product(String id, Price price, Instant createdAt) {}

    @Test
    void roundTripPreservesDomainValues() throws Exception {
        ObjectMapper mapper = new ObjectMapper()
                .registerModule(new JavaTimeModule());

        Product original = new Product(
                "P-42",
                new Price(new BigDecimal("1390000.25"), "VND"),
                Instant.parse("2026-11-14T08:00:00Z")
        );

        byte[] json = mapper.writeValueAsBytes(original);
        Product restored = mapper.readValue(json, Product.class);

        assertEquals(original.id(), restored.id());
        assertEquals(original.price(), restored.price());
        assertEquals(original.createdAt(), restored.createdAt());
    }
}
~~~

This is a **JSON/Jackson unit test**; it does not prove BSON `Date`, DynamoDB `N`, or CQL `decimal` preserve types on persistence. Write **integration tests through the real driver and database** for storage-dependent rules—especially precision, indexes, and ID types.

### 24.3. Golden Fixtures and Migration Tests

Maintain an anonymized real-world or handcrafted fixture set:

~~~text
fixtures/
  product-v1.json
  product-v2.json
  event-v1.json
  event-v2.json
~~~

On every serializer or schema change:

1. New readers decode all supported older versions.
2. New writers emit exact published formats.
3. Required fields are never dropped.
4. Boundary cases for money, dates/times, Unicode, binary, and IDs remain intact.
5. Any breaking format has a clear rollout and migration plan.

Golden fixtures are **proof of data compatibility**, not just internal unit tests. Never update all fixtures at once and lose coverage of historical records.

## 25. Workflow for Designing Mapping for a NoSQL Entity

When introducing a new entity, follow these steps:

1. **Define data semantics:** IDs, values, states, timestamps, currencies, ownership.
2. **List queries:** lookup by ID, time-range scans, numeric filters, search, TTL.
3. **Pick Java domain types:** `Instant`, `BigDecimal`/`long`, `UUID`/`String`, enums, value objects.
4. **Pick NoSQL types and structures:** BSON `Date`/`Decimal128`, DynamoDB `N`/`S`, CQL `timestamp`/`decimal`, Redis codecs.
5. **Define versioned schemas:** field names, required/optional, null/missing, valid defaults, nested shapes.
6. **Separate DTOs if needed:** accept only client-authorized fields; server owns system fields.
7. **Design serializers/converters:** never silently drop precision, timezones, or ID representations.
8. **Define legacy behavior:** aliases, upcasters, backfills, and unknown versions.
9. **Design safe updates:** partial updates, conditional versions, no blind replacements.
10. **Test round-trips and compatibility:** JSON, DB drivers, caches, and events.
11. **Monitor mapping errors:** track deserialization failures, incompatible schemas, bad data, and migration lag.
12. **Measure performance:** CPU, payload bytes, API p95/p99, GC, query/index efficiency, and storage cost.

### 25.1. Sample Data Contract

~~~yaml
entity: Product
schemaVersion: 2
externalApi:
  productId: string
  priceMinor: integer
  createdAt: iso8601_utc
domainJava:
  productId: ProductId
  price: Money
  createdAt: Instant
persistence:
  id: native_id_or_string_by_contract
  priceMinor: numeric_type_by_database
  createdAt: native_timestamp_or_canonical_string
fields:
  required:
    - productId
    - priceMinor
    - currency
    - createdAt
  nullable: []
compatibility:
  reads:
    - 1
    - 2
  writes: 2
  unknownFieldPolicy: define_per_boundary
concurrency:
  versionField: version
  fullReplaceAllowed: false
~~~

This is an **illustrative contract document**, not an executable schema tool config. Replace placeholders like **`numeric_type_by_database`** with concrete types and converters before implementation.

## 26. Practice Lab: Writing and Reading Orders Across NoSQL Stores

An ordering system uses Java 21 and MongoDB as the Order Store, Redis to cache order details, and DynamoDB for a customer-keyed read model. The API receives:

~~~json
{
  "customerId": "C-17",
  "currency": "VND",
  "items": [
    {"sku": "BOOK-1", "quantity": 2, "unitPriceMinor": 79000},
    {"sku": "PEN-3", "quantity": 1, "unitPriceMinor": 12000}
  ],
  "requestedAt": "2026-11-14T08:00:00+00:00"
}
~~~

Requirements:

- **`orderId`** is server-generated and stays identical across retries of the same operation.
- **`requestedAt`** is client-proposed time; **`createdAt`** is server-stamped.
- **`quantity`** is a positive integer; **`unitPriceMinor`** is non-negative.
- Totals are computed accurately in minor units; never use `double`.
- Orders carry **`schemaVersion`** and **`version`** for migrations and concurrency.
- Caches have TTLs, yet stale cache entries must never authorize payment decisions.
- Future versions may add **`discountMinor`** and **`taxMinor`**.

### Part A — Java DTO and Domain Design

Propose types for:

~~~text
CreateOrderRequest:
    customerId, currency, items, requestedAt

OrderItem:
    sku, quantity, unitPriceMinor

Order:
    orderId, customerId, createdAt, requestedAt,
    items, totalMinor, status, version
~~~

Pick Java types for each field. Why should **`createdAt`** use `Instant`? Why must clients not supply **`totalMinor`, `status`, `version`** and persist directly without checks?

### Part B — Mapping to MongoDB

Proposed document:

~~~json
{
  "_id": "O-901",
  "schemaVersion": 2,
  "version": 1,
  "customerId": "C-17",
  "currency": "VND",
  "createdAt": "<BSON Date>",
  "items": [
    {"sku": "BOOK-1", "quantity": 2, "unitPriceMinor": 79000},
    {"sku": "PEN-3", "quantity": 1, "unitPriceMinor": 12000}
  ],
  "totalMinor": 170000,
  "status": "PENDING"
}
~~~

The **`<BSON Date>`** placeholder here is illustrative: pure JSON cannot express BSON `Date` directly, and real documents store driver-serialized date values. Specify the validator/type rules and a version-conditioned update operation.

### Part C — Cache and Read Model

Propose a Redis key carrying version or payload carrying **`schemaVersion`**:

~~~text
redis key: order:v2:O-901
value: JSON bytes with schemaVersion=2
TTL: 300 seconds
~~~

What steps must Redis reads take when JSON has wrong types or an unsupported `schemaVersion`? When switching cache codecs from JSON to binary, how do you prevent V2 readers from misreading V1 bytes?

For the customer-keyed DynamoDB read model:

~~~text
PK = CUSTOMER#C-17
SK = ORDER#2026-11-14T08:00:00.000Z#O-901
~~~

Explain how to guarantee **consistent timestamp encoding**, why customer IDs and order IDs in keys need escaping rules, and why the read model may lag behind Order Store commits.

### Part D — Schema Evolution

Order V1 lacked `discountMinor`. Order V2 adds `discountMinor` and `taxMinor`. Tasks:

1. Identify when **`default=0`** is business-valid.
2. Write an upcaster reading V1 and V2.
3. Explain how old readers handle the new fields.
4. Explain the risk when a V1 writer **replaces** an entire V2 Order.
5. Sketch an **Expand → Migrate → Enforce** plan.

### Part E — Testing

Build a test matrix covering:

- Multi-item totals, overflows, and negative values.
- `Instant` with offsets and millisecond boundary values.
- Missing/null/empty and unknown fields.
- Reading V1 records with V2 readers.
- Round-tripping BSON dates and numbers.
- Decoding stale or corrupted Redis bytes.
- Retrying the same `operationId` without creating duplicate orders.
- Two concurrent writers on the same version not overwriting each other.

**Solution hint:** DTOs accept only client-permitted inputs; domain computes **`2 × 79,000 + 1 × 12,000 = 170,000`** with overflow-safe integer math, validates quantities, and snapshots locked-in prices. MongoDB stores declared BSON types; Redis uses versioned payloads or versioned keys; DynamoDB read models use `AttributeValue` and consistently formatted sort keys. On read, decoders handle older schemas via upcasters, while payment decisions and lost-update protection still rely on **the authoritative write store, conditional updates, and idempotency**.

**Conclusion:** Serialization and deserialization in NoSQL are more than converting JSON into Java objects and back. They enforce **the data contract across APIs, domains, databases, caches, and events**. Good mapping preserves **meaning, types, precision, time, identity, null/missing semantics, schema versions, and update conditions**. Regardless of format, run round-trip tests against historical records and real drivers, and guard ingress boundaries so the system **reads old data without silently corrupting new data**.
