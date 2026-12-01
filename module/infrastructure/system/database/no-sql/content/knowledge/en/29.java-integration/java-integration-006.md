# Mapping Identifiers, Exact Numbers, Dates/Times, and Nested Data

## 1. Why Can Mapping a Single Data Type Wrong Break Business Logic?

Suppose a Java application stores orders in NoSQL. The Java object has these fields:

~~~java
record Order(
    String orderId,
    BigDecimal totalAmount,
    Instant createdAt,
    ShippingAddress shippingAddress
) {}
~~~

After writing and reading back, the system hits four bugs:

1. The ID in the API is a string, whereas in MongoDB it is an `ObjectId`; looking up by string fails to find the record.
2. The total amount is `999999999999.99`, yet an intermediate layer converts it to `double`, losing precision.
3. An order creation date in UTC renders as a different calendar day in the user's timezone.
4. A nested address omits the `province` field; the mapper assumes the address is absent and overwrites the entire object with `null`.

These are not Java syntax errors. They are failures in the **data mapping contract** across layers:

~~~text
HTTP JSON
   |
   v
Java DTO / domain model
   |
   v
NoSQL driver / mapper / serializer
   |
   v
BSON / JSON / attribute values / CQL / bytes
   |
   v
Storage
~~~

Each layer has its own type system and conversion rules. The **Java Integration** chapter of the **NoSQL Database** module requires developers to preserve data semantics across all of those boundaries.

### Learning Objectives

After this lesson, you will be able to:

- Choose and map **identifiers**: `ObjectId`, `UUID`, `String`, `long`, compound keys, and business keys.
- Store **exact numbers**: `BigDecimal`, BSON `Decimal128`, decimal strings, minor-unit integers, and handle scale/rounding.
- Distinguish **`Instant`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime`**, choosing how to store dates/times with timezone, precision, and query rules.
- Map **nested data**: objects, arrays, maps, lists, sets, embedded documents, UDTs, and JSON.
- Distinguish **`null`, absent fields, empty objects, empty lists**, and default values.
- Write illustrative Java code for MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and Jackson without assuming every driver shares identical types.
- Establish schema evolution, validation, serialization, indexing, and migration rules for existing data.
- Test round-trips, Unicode, timezones, large numbers, duplicate IDs, and subtle edge cases.

## 2. A Correct Mapping Must Preserve Semantics, Not Just Compile

### 2.1. Preserve Value

If Java holds `12345678901234567890.12`, writing and reading it back must return the exact value to the precision required by business logic.

If an intermediate step converts it to a Java `double`, the value read back can genuinely change.

### 2.2. Preserve Type and Units

Two values:

~~~text
Amount: 100
Currency: VND
~~~

and

~~~text
Amount: 100
Currency: USD
~~~

share the same number yet carry different meanings. `BigDecimal` preserves decimal digits; it does not tell you the currency, unit, or rounding rule.

### 2.3. Preserve Temporal Meaning

A timestamp represents **an absolute instant in time**; a birth date is simply **a calendar date**. You should not collapse both into a single Java `Date` and treat them as having the same meaning.

### 2.4. Preserve Structure

A nested JSON object:

~~~json
{
  "shipping": {
    "address": {
      "city": "Hanoi",
      "postalCode": "100000"
    }
  }
}
~~~

differs from a string containing serialized JSON text. How it is stored determines field-level querying, indexing, partial updates, and validation.

### 2.5. Preserve Schema Lifecycle

An old document has a missing field, a new document has `null`, and another has an empty object. If all three deserialize into the same default value, the next update can silently destroy information.

### 2.6. Preserve Contracts When Switching Drivers

A model working cleanly with a MongoDB POJO codec is not automatically compatible with the DynamoDB Enhanced Client or Jackson just because it is a Java record or class.

For each serializer/driver, verify:

- Supported types.
- Field names and annotations.
- `null`/missing conversions.
- Numeric range and precision.
- Timezone and time precision.
- Polymorphic/nested types.
- Record/class instantiation rules.

## 3. Start from Each NoSQL Engine's Type Contract

| System | Identifiers | Numbers and decimals | Dates/times | Nested data |
|---|---|---|---|---|
| MongoDB/BSON | `ObjectId`, `String`, binary `UUID`, numbers, document keys | `Int32`, `Int64`, `Double`, `Decimal128` | BSON `DateTime` is UTC epoch milliseconds | Embedded document, array |
| DynamoDB | `PK`/`SK` from String/Number/Binary; IDs per app convention | `Number` represented as decimal string within service limits | No native scalar timestamp; typically ISO String or epoch Number | `Map`, `List`, `Set` |
| Cassandra/ScyllaDB | `uuid`, `timeuuid`, `text`, `bigint`, compound primary key | `int`, `bigint`, `varint`, `decimal`, `float`, `double` | `timestamp`, `date`, `time`; other types per engine | collections, `frozen` values, UDT, `tuple` |
| Core Redis | App-defined byte/string keys | Numeric strings + atomic integer commands, float semantics per command | No native universal timestamp type | String/Hash/List/Set/Sorted Set/Stream; JSON via encoding/module |
| HTTP JSON | Usually `String` IDs | JSON numbers, risking precision loss if consumers use binary floats | Usually ISO-8601 strings | Object, array, `null` |

### 3.1. Wire Data Is Not Java Types

Example JSON:

~~~json
{
  "id": "507f1f77bcf86cd799439011",
  "amount": 123.45,
  "createdAt": "2026-11-14T08:30:00Z"
}
~~~

JSON itself does not say whether `id` is a MongoDB `ObjectId`, whether `amount` requires `BigDecimal`, or whether `createdAt` carries nanosecond precision. The **schema/API contract** must specify this explicitly.

### 3.2. Avoid "Everything Is a String"

Strings travel easily between systems, yet lose type-level validation and break sorting and range queries.

~~~text
"100" < "20" in string order
100   > 20  in numeric order
~~~

Strings fit identifiers, postal codes, and codes that must preserve exact characters, whereas numbers used for math or range queries need proper numeric encoding and schemas.

### 3.3. Avoid "Everything Is Object"

A `Map<String, Object>` conveniently holds dynamic JSON, yet can yield:

~~~text
123 -> Integer on read path A
123 -> Long on read path B
123 -> BigDecimal on read path C
~~~

When business logic needs deterministic types, use explicit domain DTOs/codecs instead of ad-hoc casting.

## 4. Identifiers Play Different Roles

### 4.1. Technical ID

An ID generated by the database or application to identify a record, such as a MongoDB `ObjectId`.

### 4.2. Business ID

An ID carrying business meaning:

~~~text
orderNumber = "ORD-2026-000123"
invoiceNumber = "INV-VN-2026-000345"
tenantId = "T17"
~~~

Business IDs have their own formats, namespaces, uniqueness scopes, lifecycles, or legal requirements.

### 4.3. Idempotency Key

Identifies an **operation intent** so retries do not duplicate effects:

~~~text
operationId = "PAY-REQ-8d12"
~~~

Do not reuse a database row ID as an idempotency key when one logical command can create multiple records or its outcome is unknown after a timeout.

### 4.4. Partition/Shard Key

Governs data locality and queryability:

~~~text
PK = TENANT#T17
SK = ORDER#O101
~~~

A business ID may act as a partition key or simply an attribute. Never assume every ID makes a good shard key: a massive tenant can create a hot partition.

### 4.5. Correlation/Trace ID

An ID linking logs and traces across a request or workflow is not a business identity. Never use `traceId` to enforce order uniqueness if each retry generates a new trace.

### 4.6. A Solid ID Convention

Define:

- Namespace/tenant scope.
- Data type and encoding.
- Who generates it and when.
- Whether the ID is mutable.
- Unique per tenant or globally.
- Whether time ordering is required.
- Whether it contains PII or requires redaction.
- Whether it stays stable across retries and migrations.

## 5. MongoDB `ObjectId` and Java

MongoDB commonly uses BSON `ObjectId` for `_id`, though `_id` can use many BSON types; not every collection is forced to use `ObjectId`.

### 5.1. `ObjectId` Is Not `String`

Document:

~~~javascript
{
  _id: ObjectId("507f1f77bcf86cd799439011"),
  name: "An"
}
~~~

differs in type from:

~~~javascript
{
  _id: "507f1f77bcf86cd799439011",
  name: "An"
}
~~~

A hex string that looks like an `ObjectId` is still a `String` if stored as a `String`.

### 5.2. Using the MongoDB Java Driver at the `Document` Level

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.types.ObjectId;

ObjectId id = new ObjectId();
Document order = new Document("_id", id)
        .append("orderNumber", "ORD-2026-000123")
        .append("customerId", "U101");

MongoCollection<Document> collection = database.getCollection("orders");
collection.insertOne(order);

Document found = collection.find(
        new Document("_id", id)
).first();
~~~

This snippet assumes `database` is already initialized via the MongoDB Java Driver.

### 5.3. Parse Hex Strings at the Boundary

~~~java
import org.bson.types.ObjectId;

public static ObjectId parseObjectId(String raw) {
    if (raw == null || !ObjectId.isValid(raw)) {
        throw new IllegalArgumentException("Invalid ObjectId");
    }
    return new ObjectId(raw);
}
~~~

If an API path accepts a `String`, parse and validate it before querying an `ObjectId` `_id`. Do not pass raw strings directly into queries expecting the driver to coerce them automatically in every case.

### 5.4. Auto-Generated IDs Should Not Casually Expose Internals

`ObjectId` encodes a timestamp component plus random/counter bytes. While an approximate creation time can be derived from it:

- It is not a reliable business `createdAt` timestamp.
- It does not guarantee strict total write ordering across machines.
- It does not replace a source event sequence.
- Unpredictability of an ID should never be treated as authorization.

If you need an exact creation timestamp, store `createdAt` explicitly.

### 5.5. Keep `_id` Types Consistent

If a migration leaves a collection mixing `ObjectId` and `String` `_id`s, a `GET` by ID can miss records. Establish a canonical representation, adapters for legacy reads, and a verified conversion plan.

## 6. UUID: `String` or Binary?

Java provides:

~~~java
import java.util.UUID;

UUID customerId = UUID.randomUUID();
String apiValue = customerId.toString();
UUID restored = UUID.fromString(apiValue);
~~~

### 6.1. Advantages

- Requires no global auto-increment counter.
- Easy to generate in the application.
- Identifies the same entity across multiple stores.
- Has a universal standard string representation.

### 6.2. UUID Versions Are Not Equivalent

UUID v4 is typically random. Other versions carry time-based or ordering encodings/semantics. Never assume "every UUID sorts chronologically" or "UUID v4 gives `createdAt`."

### 6.3. UUIDs in MongoDB

MongoDB BSON stores binary UUIDs with different subtypes/representations, where legacy encodings use different byte ordering than `STANDARD`.

When using Java `UUID` with the MongoDB driver, choose an explicit UUID representation matching your deployment—such as `STANDARD` for new designs following the standard format.

**Warning:** A UUID with the same text string encoded in legacy vs `STANDARD` will not match the same binary value. Migrating from legacy requires compatibility reads/conversion, not just flipping the driver setting.

### 6.4. UUIDs as `String`

~~~json
{
  "customerId": "550e8400-e29b-41d4-a716-446655440000"
}
~~~

Storing as `String` eases cross-system interoperability and debugging, though storage size and index characteristics differ from binary. Keep a consistent contract across the entire collection.

### 6.5. UUIDs in Cassandra

CQL provides `uuid` and `timeuuid`; **`timeuuid`** carries time-based semantics per its UUID version and is often used for time-ordered data in specific designs. UUID v4 is not time-ordered.

Do not store UUID strings into a `uuid` column without binding the proper typed value through the driver per schema.

## 7. String IDs and Codes That Must Preserve Exact Characters

### 7.1. Postal Codes, Phone Numbers, and Customer Codes

~~~text
postalCode = "00120"
phone = "+84901234567"
customerCode = "0000001234567890"
~~~

These are **identifiers**, not quantities for arithmetic.

Converting to `long`:

~~~text
"00120" -> 120
~~~

strips leading zeros.

### 7.2. Never Use `double` for Very Large Numeric IDs

A JavaScript consumer or JSON parser using binary floating-point cannot represent every 64-bit integer accurately. Long numeric IDs in JSON risk getting corrupted before reaching Java.

When a value is strictly an identifier, declaring it as a `String` in the API contract is far safer than a massive JSON number.

### 7.3. Canonicalization

Should two usernames:

~~~text
Alice
alice
~~~

be treated as identical? Define a business contract for case sensitivity, Unicode normalization, and trimming. Never blindly lowercase technical IDs—`ObjectId` hex and UUID text have their own rules—while emails/usernames need domain-specific canonicalization.

### 7.4. Delimiters in Compound Keys

A key such as:

~~~text
TENANT#T17#ORDER#O101
~~~

can only be parsed safely if components never contain the delimiter or are escaped/length-prefixed per contract.

### 7.5. Composite Identity

In multi-tenant applications:

~~~text
(tenantId, orderId)
~~~

may be the true identity. If `orderId` is only unique within a tenant, never look up or delete by `orderId` alone.

## 8. Auto-Increment IDs and Distributed Systems

### 8.1. Sequence Bottlenecks

~~~text
GLOBAL_ORDER_NUMBER = GLOBAL_ORDER_NUMBER + 1
~~~

If every order requires a globally contiguous sequential number, the sequence allocator becomes a bottleneck requiring coordinated consensus.

### 8.2. Separate Technical IDs from Display Numbers

You can separate:

~~~text
technicalId = UUID
invoiceNumber = INVOICE-2026-000045
~~~

The technical ID serves partitioning and distributed writes; the invoice number follows legal/sequence rules.

### 8.3. Do Not Assume Gap-Free Sequences

Many sequence generators leave gaps due to rollbacks, crashes, or preallocated ranges. If business rules strictly forbid gaps, model that workflow and its constraints explicitly rather than arbitrarily picking UUID or auto-increment.

### 8.4. Server-Generated IDs and Retries

If a client `POST` creates a record without a stable `operationId`, a response timeout can cause a retry to generate a second ID and create two orders. An idempotency key is distinct from the server generating a unique `_id`.

## 9. ID Types in Java Domain Models

One way to prevent mix-ups:

~~~java
import java.util.UUID;

public record CustomerId(UUID value) {
    public CustomerId {
        if (value == null) {
            throw new IllegalArgumentException("customer ID required");
        }
    }
}

public record OrderNumber(String value) {
    public OrderNumber {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("order number required");
        }
    }
}
~~~

When `CustomerId` and `OrderNumber` are distinct types in the model, it is hard to pass an `orderNumber` string into a function expecting a `customerId`.

However, drivers and serializers do not automatically support custom wrapper records. Write explicit codecs, converters, or mappers at the persistence boundary.

## 10. Choosing ID Types by Access Pattern

| Question | Guidance |
|---|---|
| Is the ID a business code with leading zeros? | Store as `String` |
| Should the API stay independent of storage? | Expose an opaque ID in the API, map in the repository |
| Does the MongoDB collection use `ObjectId`? | Parse `String` at the boundary, query with `ObjectId` |
| Multi-language / multi-store data? | Standardize UUID representation or `String` contract |
| Need global uniqueness? | Pick an appropriate generator/namespace and enforce via key/constraints |
| Need chronological ordering? | Use `createdAt` or an ID with an ordering contract, not UUID v4 |
| One tenant has many orders? | Consider a composite key `(tenantId, orderId)` |
| Retrying record creation? | Use a stable `operationId`/idempotency key |
| Data spans many shards? | Avoid sequential or hot partition keys unless necessary |

**Takeaway:** A proper ID is not just a pretty string. It participates in uniqueness, lookups, partitioning, API compatibility, and retry recovery.

## 11. Why Is `double` Unsuitable for Exact Money?

### 11.1. Decimal Fractions and Binary Floating-Point

In Java:

~~~java
double a = 0.1;
double b = 0.2;
System.out.println(a + b); // 0.30000000000000004
~~~

Many decimal fractions have no finite binary representation. `double` works well for scientific math or approximations, yet is unsuitable when totals and reconciliation must be exact to the smallest currency unit.

### 11.2. `BigDecimal`

~~~java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
BigDecimal sum = a.add(b);

System.out.println(sum.toPlainString()); // 0.3
~~~

`BigDecimal` represents decimal values with explicit precision and scale. Yet using `BigDecimal` in Java **is not enough** if the serializer writes it as a `double` or a consumer in another language parses JSON numbers into binary floats.

### 11.3. Avoid Constructing `BigDecimal` from an Already-Approximated `double`

~~~java
BigDecimal risky = new BigDecimal(0.1);
BigDecimal expected = new BigDecimal("0.1");
~~~

`risky` captures the exact binary floating-point value of `0.1`, which is a long decimal fraction different from `0.1`.

Construct from a trusted decimal `String` or a parser that maps numeric literals directly into `BigDecimal`. `BigDecimal.valueOf(double)` differs from the `double` constructor, yet still cannot recover precision already lost upstream.

### 11.4. `BigDecimal` Does Not Define Currency

Two `BigDecimal` values equal to `100` could mean 100 VND or 100 USD. Always store currency alongside rules for minor units and rounding.

## 12. Scale, Precision, and Comparing `BigDecimal`

### 12.1. Precision and Scale

~~~text
BigDecimal "123.4500":
  precision = 7
  scale     = 4
  numeric value = 123.45
~~~

Precision is the total number of significant digits; scale is the number of digits after the decimal point in Java's representation.

### 12.2. `equals` Differs from `compareTo`

~~~java
BigDecimal x = new BigDecimal("1.0");
BigDecimal y = new BigDecimal("1.00");

System.out.println(x.equals(y));     // false
System.out.println(x.compareTo(y));  // 0
~~~

**`equals`** checks both value and scale; **`compareTo`** compares numeric magnitude. When business rules require numeric equality, use `compareTo`; when contracts mandate fixed scale, validate scale explicitly.

### 12.3. Hash Keys and `BigDecimal`

Two values `x` and `y` with `compareTo == 0` but `equals == false` become distinct keys in a `HashMap` or `HashSet`. Never mix numeric equality with object equality without canonicalizing first:

~~~java
BigDecimal canonical =
        amount.setScale(2, java.math.RoundingMode.UNNECESSARY);
~~~

`RoundingMode.UNNECESSARY` requires `amount` to already fit exactly at scale 2; otherwise it throws `ArithmeticException`. This is a clean way to **reject** inputs with excess fractional digits rather than silently rounding.

### 12.4. Division Requires Rules

~~~java
BigDecimal amount = new BigDecimal("10.00");
BigDecimal share = amount.divide(
        new BigDecimal("3"),
        2,
        java.math.RoundingMode.HALF_EVEN
);
~~~

Here each share is `3.33`, yet three shares of `3.33` sum to `9.99`. When splitting money, define a **remainder allocation policy** rather than naive division alone.

### 12.5. `MathContext` Differs from `scale`

`MathContext` controls total precision and rounding during arithmetic; `setScale` controls decimal places. Do not pass a low-precision `MathContext` to monetary calculations and assume all digits are preserved.

## 13. The `Money` Model: Amount and Currency Belong Together

A Java value object:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        if (amount == null || currency == null) {
            throw new IllegalArgumentException("amount and currency required");
        }
        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits < 0) {
            throw new IllegalArgumentException("unsupported currency fraction digits");
        }
        amount = amount.setScale(fractionDigits, RoundingMode.UNNECESSARY);
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("currency mismatch");
        }
        return new Money(amount.add(other.amount), currency);
    }
}
~~~

This is a simple value-object illustration. In production:

- ISO currency default fraction digits do not always cover cash rounding, custom tokens, or provider-specific rules.
- Unit prices may need higher scale than settlement amounts.
- Certain currencies or business rules require specialized rounding.
- Never add amounts in two different currencies by summing raw numbers.

### 13.1. Storing Decimal Amounts

~~~json
{
  "amount": "123.45",
  "currency": "USD"
}
~~~

Decimal strings prevent JSON-number rounding across consumers, though querying, sorting, or aggregating numerically requires appropriate converters, schemas, or indexes.

### 13.2. Storing Minor Units

~~~json
{
  "amountMinor": 12345,
  "currency": "USD"
}
~~~

Under the convention 1 USD = 100 minor units, `amountMinor=12345` equals 123.45 USD. Remember that not every currency has two decimal places.

### 13.3. Pick One Canonical Representation

A service may store decimals in the database and expose minor units in the API, or vice versa. What matters is a **tested conversion rule**—never mix `amount`, `amountCent`, and `amountMinor` loosely under ambiguous names.

## 14. Storing Money as `long` Minor Units

Java:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public static long toMinorUnits(BigDecimal amount, int scale) {
    BigDecimal scaled = amount
            .setScale(scale, RoundingMode.UNNECESSARY)
            .movePointRight(scale);
    return scaled.longValueExact();
}

public static BigDecimal fromMinorUnits(long minorUnits, int scale) {
    return BigDecimal.valueOf(minorUnits, scale);
}
~~~

### 14.1. Why `longValueExact`?

~~~java
BigDecimal tooLarge = new BigDecimal("999999999999999999999");
~~~

Calling plain `longValue()` silently truncates/wraps values outside the 64-bit range. `longValueExact()` throws on overflow, letting the app **reject overflow** instead of silently corrupting money.

### 14.2. Never Hardcode `scale = 2`

Different currencies and digital assets use different decimal scales. Derive scale from the currency/business contract and rule version—especially for historical records.

### 14.3. Guard Against Overflow When Adding

~~~java
long total = Math.addExact(amountMinorA, amountMinorB);
~~~

`Math.addExact` detects `long` overflow. If larger ranges are required, use `BigInteger`/`BigDecimal` per store and API contracts.

### 14.4. Minor Units in JSON

If an integer exceeds JavaScript's safe integer range, web clients can round it when parsing JSON. For very large quantities, APIs can encode `amountMinor` as a **decimal integer string** and parse it into `BigInteger`/`long` with range checks in Java.

## 15. MongoDB `Decimal128` and Java `BigDecimal`

MongoDB BSON provides `Decimal128` for exact decimals within the IEEE 754 decimal128 format. `Decimal128` has fixed precision and exponent bounds, whereas Java `BigDecimal` can represent values outside those bounds.

### 15.1. Writing `Decimal128`

~~~java
import java.math.BigDecimal;
import org.bson.Document;
import org.bson.types.Decimal128;

BigDecimal amount = new BigDecimal("123456789012345.67");
Document payment = new Document("amount", new Decimal128(amount))
        .append("currency", "VND");
collection.insertOne(payment);
~~~

### 15.2. Reading Back as `BigDecimal`

~~~java
Document stored = collection.find().first();
if (stored != null) {
    Decimal128 raw = stored.get("amount", Decimal128.class);
    BigDecimal restored = raw.bigDecimalValue();
}
~~~

### 15.3. Never Write via `Double`

Wrong for exact money:

~~~java
Document bad = new Document("amount", 123456789012345.67d);
~~~

This writes a BSON `Double`, not `Decimal128`. Reading it back into `BigDecimal` cannot reliably recover the original decimal.

### 15.4. `Decimal128` Limits

`Decimal128` supports up to **34 significant digits** and a bounded decimal128 exponent range. A `BigDecimal` exceeding 34 significant digits or outside the exponent range will fail conversion or be rejected.

Validate range and test conversions; never assume every `BigDecimal` fits into `Decimal128`.

### 15.5. Special `Decimal128` Values

The `Decimal128` format can represent `NaN` and `Infinity`. These are not valid monetary amounts; domain validators must reject them from untrusted inputs.

### 15.6. Beware of Legacy Schemas

If a collection has:

~~~text
Old amount field: BSON Double
New amount field: BSON Decimal128
~~~

read and migrate legacy data under an auditable rule. Never silently cast a `Double` to `Decimal128` and claim historical figures are exact.

## 16. DynamoDB `Number` and Java `BigDecimal`

DynamoDB represents `Number` values as **decimal strings** in the `AttributeValue` API. The Java SDK maps them to `BigDecimal`/`BigInteger` within service limits instead of forcing `double`.

### 16.1. AWS SDK for Java v2, Low-Level `AttributeValue`

~~~java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import java.math.BigDecimal;
import java.util.Map;

BigDecimal total = new BigDecimal("1234567890.12");

Map<String, AttributeValue> item = Map.of(
    "pk", AttributeValue.builder().s("ORDER#O101").build(),
    "total", AttributeValue.builder()
            .n(total.toPlainString()).build(),
    "currency", AttributeValue.builder().s("USD").build()
);
~~~

### 16.2. Reading with Validation

~~~java
AttributeValue raw = item.get("total");
BigDecimal restored = new BigDecimal(raw.n());
~~~

Never write:

~~~java
double restored = Double.parseDouble(raw.n());
~~~

when business logic requires exact decimals.

### 16.3. Precision and Range Limits

DynamoDB `Number` supports up to **38 digits of precision** and a finite exponent range per service rules. Arbitrary-size `BigDecimal` values will not always fit.

For huge numbers, consider a `String` schema or split components per business contract, while understanding the impact on sorting, filtering, and aggregation.

### 16.4. Empty Strings and `null`

In SDK v2, an `AttributeValue` can carry `S`, `N`, `BOOL`, `NULL`, `M`, `L`, or `SS`/`NS`/`BS`; distinguish an omitted attribute from an attribute set to `NULL`. Empty strings carry specific semantics and restrictions depending on key/attribute role; never use an empty string as a partition key.

### 16.5. Enhanced Client

The DynamoDB Enhanced Client maps Java beans/immutable models using converters. If your domain uses `BigDecimal`, `LocalDate`, or nested value objects, configure the proper converters/schemas. Never assume every Java type maps natively to `AttributeValue`.

## 17. Cassandra/ScyllaDB: `decimal`, `varint`, `int`, and `bigint`

CQL provides multiple numeric types:

| CQL | Common Java type | Notes |
|---|---|---|
| `int` | `int` / `Integer` | Signed 32-bit |
| `bigint` | `long` / `Long` | Signed 64-bit |
| `varint` | `BigInteger` | Arbitrary-precision integer by type; still bounded by engine/resource limits |
| `decimal` | `BigDecimal` | Exact decimal |
| `float` | `float` / `Float` | Binary floating-point |
| `double` | `double` / `Double` | Binary floating-point |

### 17.1. CQL `decimal`

~~~sql
CREATE TABLE payments_by_id (
  tenant_id text,
  payment_id uuid,
  amount decimal,
  currency text,
  PRIMARY KEY ((tenant_id, payment_id))
);
~~~

Illustrative Java driver usage:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

BigDecimal amount = new BigDecimal("120000.50");
UUID paymentId = UUID.randomUUID();

session.execute(
    session.prepare(
        "INSERT INTO payments_by_id " +
        "(tenant_id, payment_id, amount, currency) VALUES (?, ?, ?, ?)"
    ).bind("T17", paymentId, amount, "VND")
);
~~~

This illustrates a Java CQL driver supporting typed `prepare`/`bind`; exact API details vary by driver version.

### 17.2. Avoid Lossy Conversions

If the mapper stores a CQL `decimal` yet accepts a Java `double` from the API, precision is already lost before binding. Use `BigDecimal` starting from the DTO and validator.

### 17.3. Money and Counters

Cassandra `counter` columns have specialized semantics and restrictions; never use counters for monetary balances or records requiring strong transactional invariants. Exact `decimal` alone does not make multi-step updates atomic.

### 17.4. Decimal Equality and Scale

CQL encoding, sorting, and comparison rules must not be inferred from Java `BigDecimal.equals`. Define domain rules for scale, rounding, and comparison before embedding amounts into unique business identifiers.

## 18. Redis: Numbers as Strings and Operational Limits

Redis typically stores strings as byte sequences and offers integer commands such as `INCRBY`/`DECRBY`:

~~~text
INCRBY page:views 1
~~~

These operations operate over signed 64-bit integers per command semantics.

### 18.1. Storing Money in Minor Units

~~~text
SET invoice:O101:totalMinor 12345
SET invoice:O101:currency USD
~~~

Still, confirm separately whether Redis is the authoritative store for invoices or merely a cache. If Redis is a cache, never rely on cached figures for final settlement.

### 18.2. Avoid Floating-Point Increments for Money

Floating-point operations or string-to-float conversions are unsuitable as the sole basis for a money ledger needing exact decimals. A String key holding `"123.45"` does not provide exact decimal addition.

### 18.3. RedisJSON / Hash Mapping

You can store amounts inside JSON strings or Hash fields, yet serialization and scale belong to the application. Redis Hashes and JSON do not create a domain `Money` type or cross-provider transactions.

### 18.4. Redis `INCRBY` and Transaction Safety

`INCRBY` is atomic for a single executed Redis command, yet retrying the same logical increment after a timeout can increment twice. Add idempotency whenever duplicate effects are unacceptable.

## 19. JSON/Jackson and `BigDecimal` Across HTTP APIs

A DTO:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record PaymentDto(
    String paymentId,
    BigDecimal amount,
    String currency,
    Instant capturedAt
) {}
~~~

### 19.1. JSON Numbers and Consumers

Jackson can deserialize a JSON numeric literal directly into `BigDecimal`:

~~~json
{
  "paymentId": "PAY-101",
  "amount": 123456789012345.67,
  "currency": "USD",
  "capturedAt": "2026-11-14T08:30:00Z"
}
~~~

However, a JavaScript consumer may parse `amount` as a `Number` and lose precision, or an API gateway may pass it through a `double` before reaching Java.

### 19.2. JSON Decimal String Contracts

For APIs serving multiple languages and very large numbers:

~~~json
{
  "amount": "123456789012345.67",
  "currency": "USD"
}
~~~

The contract should declare `amount` as a decimal string; DTOs and serializers must apply corresponding converters and validation. Never switch a live API from JSON numbers to strings without a backward-compatibility plan.

### 19.3. Preserve Scale for Auditing

An API may specify that `amount` always carries two fractional digits. Normalize with `setScale`/validation prior to serialization rather than letting arbitrary formatters output `1.0` vs `1.00`.

### 19.4. Never Serialize Non-Finite Floating Values

`NaN` and `Infinity` are invalid JSON numbers. Reject or represent them separately per contract if present upstream—never treat them as valid amounts.

## 20. Numeric Type Selection Table

| Use case | Java | NoSQL storage | Notes |
|---|---|---|---|
| View counts | `long` if range suffices | Integer/`bigint`/`Number` | Atomic increment and retries |
| Product prices | `BigDecimal`/`Money` | `Decimal128`/`decimal`/`Number`/decimal `String` | Scale, currency, conversions |
| Payment amounts | `long` minor units or `Money` | `Int64`/`bigint`/`Number` | Overflow, currency fraction digits |
| Sensor measurements | `double` if approximate is fine | `Double`/`float` | Measurement error and thresholds |
| Exact tax rates | `BigDecimal` | `decimal`/`Decimal128` | Rounding policy |
| 20-digit IDs | `String` | `String`/`text` | Never parse as `Number` |
| Very large integers | `BigInteger` | `varint`/`String` per engine | Range, size, indexing |
| Search ranking scores | `double`/`float` for approximate models | Search numeric | Not money |

**Takeaway:** `BigDecimal` protects precision inside Java, yet only delivers end-to-end safety when every surrounding layer preserves decimal semantics and defines currency, scale, and overflow rules.

## 21. Dates and Times Are More Than Just a Timestamp String

Consider these facts:

~~~text
Order created at:         2026-11-14T08:30:00Z
User birthday:            1998-03-05
Meeting at local time:    2026-11-14 15:30 Asia/Ho_Chi_Minh
Subscription expires on:  2026-11-30 (the business date)
~~~

Each carries a distinct meaning.

### 21.1. `Instant`: A Point on the Timeline

~~~java
import java.time.Instant;

Instant createdAt = Instant.parse("2026-11-14T08:30:00Z");
~~~

`Instant` carries no display timezone. It is a UTC point on the timeline, ideal for `createdAt`, `committedAt`, `capturedAt`, and `eventOccurredAt` when recording real event timestamps.

### 21.2. `LocalDate`: A Calendar Date

~~~java
import java.time.LocalDate;

LocalDate birthday = LocalDate.parse("1998-03-05");
~~~

A birthday does not need a `00:00 UTC` timestamp. Turning a birth date into midnight UTC and rendering it in a negative UTC offset shifts the calendar day.

### 21.3. `LocalTime`: Time of Day Without Date or Zone

~~~java
import java.time.LocalTime;

LocalTime storeOpensAt = LocalTime.parse("09:00");
~~~

If a store opens at 09:00 daily local time, store the **store's `ZoneId`** separately to interpret it on any real calendar date.

### 21.4. `LocalDateTime`: Date and Time Without Zone or Offset

~~~java
import java.time.LocalDateTime;

LocalDateTime meetingLocal =
        LocalDateTime.parse("2026-11-14T15:30:00");
~~~

By itself, it does not identify an `Instant`. For meetings across countries, you need a zone or offset before converting to a globally comparable timestamp.

### 21.5. `OffsetDateTime`

~~~java
import java.time.OffsetDateTime;

OffsetDateTime withOffset =
        OffsetDateTime.parse("2026-11-14T15:30:00+07:00");
Instant at = withOffset.toInstant();
~~~

The offset `+07:00` captures the UTC offset at that moment; **it does not replace timezone rules** for multi-year recurring schedules.

### 21.6. `ZonedDateTime`

~~~java
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime display = at.atZone(zone);
~~~

`ZonedDateTime` retains zone rules for conversion and display. For future schedules in DST regions, store the IANA `ZoneId` (e.g., `Europe/Paris`) rather than only today's offset.

## 22. Java `Date` and `java.time`: Do Not Use One Pattern for Every Temporal Fact

### 22.1. `java.util.Date`

`Date` represents an instant at millisecond precision, yet its legacy API and name often trick readers into thinking it is a calendar date.

~~~java
import java.time.Instant;
import java.util.Date;

Instant instant = Instant.parse("2026-11-14T08:30:00Z");
Date legacyDate = Date.from(instant);
Instant restored = legacyDate.toInstant();
~~~

### 22.2. Precision Truncation

~~~java
Instant original =
        Instant.parse("2026-11-14T08:30:00.123456789Z");
Date storedAsDate = Date.from(original);
Instant restored = storedAsDate.toInstant();
~~~

`Date` holds only milliseconds, so `restored` loses sub-millisecond nanoseconds. Do not assert exact nanosecond round-trip equality through `Date`.

### 22.3. `java.sql.Timestamp`

This is a legacy Java SQL/JDBC type with idiosyncratic nanosecond and `equals()` behavior. Do not pick it as a default simply because a NoSQL field is named `timestamp`. In modern Java, prefer `java.time` with explicit converters.

### 22.4. Calendar/Timezone Defaults

Never let conversions depend implicitly on `ZoneId.systemDefault()`. A UTC container and a developer laptop in another timezone can produce different dates for identical input.

## 23. BSON `DateTime` and the MongoDB Java Driver

MongoDB BSON `DateTime` stores a 64-bit integer representing **milliseconds since the UTC Unix epoch**. It stores neither timezone names nor nanoseconds.

### 23.1. Writing `Instant` via `Date`

~~~java
import java.time.Instant;
import java.util.Date;
import org.bson.Document;

Instant createdAt = Instant.parse("2026-11-14T08:30:00.123Z");

Document doc = new Document("createdAt", Date.from(createdAt))
        .append("status", "CREATED");

collection.insertOne(doc);
~~~

### 23.2. Reading Back

~~~java
Document stored = collection.find().first();
if (stored != null) {
    Date bsonDate = stored.getDate("createdAt");
    Instant restored = bsonDate.toInstant();
}
~~~

### 23.3. Do Not Store a String and Expect Mongo Date Range Indexes

~~~json
{
  "createdAt": "2026-11-14T08:30:00Z"
}
~~~

This is a BSON `String`, not BSON `DateTime`. Range queries, indexes, and collations follow string semantics; never expect the driver to auto-convert every string to a date.

### 23.4. Date-Only Fields

For calendar birth dates or `expiryDate`, store a canonical `yyyy-MM-dd` string or another schema-defined representation. If stored as UTC midnight BSON `DateTime`, enforce explicit rules so rendering in another timezone never shifts the day.

### 23.5. Timestamps with Nanoseconds

If business logic truly requires microsecond or nanosecond precision, BSON `DateTime` is insufficient. Options:

- Store epoch seconds + nanosecond adjustment.
- Store epoch microseconds in `Int64` if within range.
- Store fixed-precision timestamp strings.
- Use an engine/type supporting the required precision.

Every approach requires consistent query/index design, migrations, and Java converters—never silently truncate to milliseconds.

## 24. DynamoDB: Storing Time as `String` or `Number`

DynamoDB has no native scalar `DateTime` type. Common choices:

### 24.1. UTC ISO-8601 Strings

~~~json
{
  "createdAt": "2026-11-14T08:30:00.123Z"
}
~~~

Advantages:

- Easy to read, log, and debug.
- Works as a lexicographical sort key **if the format is standardized**.
- Cross-language friendly.

### 24.2. Epoch Milliseconds

~~~json
{
  "createdAtEpochMs": 1794645000123
}
~~~

This illustrates representing a timestamp in epoch milliseconds; real numeric values must be computed via Java `Instant.toEpochMilli()` from the target `Instant` rather than copying an example literal.

### 24.3. Crucial Rules for String Sort Keys

Use string comparison for chronological ordering only when:

- Always UTC.
- Fixed length and identical fractional-seconds formatting.
- Identical format with zero-padded year/month/day/hour.
- Never mixing `+07:00`, `Z`, and offset-less strings.

Example:

~~~text
2026-11-14T08:30:00.000Z
2026-11-14T08:30:00.001Z
2026-11-14T08:30:00.100Z
~~~

These share a fixed layout and sort chronologically across standard 4-digit years.

### 24.4. `ISO_INSTANT` Is Not Always Fixed-Width Fractional

Some formatters omit `.000` when fractional seconds are zero, producing:

~~~text
2026-11-14T08:30:00Z
2026-11-14T08:30:00.001Z
~~~

which fails byte-level chronological sorting because `.` sorts before `Z`. When using a string sort key, build a formatter with **fixed-width fractional seconds**.

### 24.5. Java Formatter with Fixed UTC Milliseconds

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

public static final DateTimeFormatter SORTABLE_UTC =
        DateTimeFormatter.ofPattern("uuuu-MM-dd'T'HH:mm:ss.SSS'Z'")
                .withZone(ZoneOffset.UTC);

String sortValue = SORTABLE_UTC.format(
        Instant.parse("2026-11-14T08:30:00.123Z")
);
~~~

If data has sub-millisecond precision or years outside four digits, define truncation/representation rules before adopting this format domain-wide.

### 24.6. TTL in DynamoDB

DynamoDB TTL expects a `Number` representing **Unix epoch seconds** in the configured TTL attribute—unlike `createdAtEpochMs`.

~~~text
createdAtEpochMs = eventInstant.toEpochMilli()
expiresAtEpochSeconds = expiryInstant.getEpochSecond()
~~~

Never pass milliseconds as TTL seconds or mistake TTL for an exact instant deletion guarantee; TTL deletion is asynchronous per service behavior.

## 25. Cassandra/ScyllaDB: `timestamp`, `date`, and `time`

CQL provides:

- `timestamp`: an instant with millisecond precision by type.
- `date`: a calendar date.
- `time`: time of day with CQL nanosecond-resolution representation.

### 25.1. Common Java Mapping

| CQL | Common Java type | Meaning |
|---|---|---|
| `timestamp` | `Instant` | Point in time, millisecond precision |
| `date` | `LocalDate` | Calendar date |
| `time` | `LocalTime` | Time of day |
| `text` for timezone | `String`/`ZoneId` converter | Business timezone ID |

### 25.2. CQL Example

~~~sql
CREATE TABLE sessions_by_user (
  tenant_id text,
  user_id uuid,
  session_id uuid,
  created_at timestamp,
  birth_date date,
  preferred_time time,
  timezone_id text,
  PRIMARY KEY ((tenant_id, user_id), session_id)
);
~~~

### 25.3. Do Not Confuse `timestamp` Columns with Cassandra's Internal Write Timestamp

A CQL `timestamp` column stores application data. It is distinct from the internal write timestamp (`WRITETIME`) used for cell conflict resolution. Sharing the word "timestamp" does not mean they share purpose or precision.

### 25.4. Dates in Partition Keys

If partitioning by date:

~~~text
PK=(deviceId, activityDay)
~~~

standardize whether `activityDay` uses UTC, device timezone, or business timezone. If service A computes in UTC while service B uses `America/New_York`, the same event lands in different partitions.

## 26. When Should You Store Timezone Alongside a Timestamp?

### 26.1. Past Events

An audit log recording order creation:

~~~text
createdAt = Instant
~~~

is usually enough for ordering and auditing. Store a display zone additionally only if required by UX or regulation.

### 26.2. Future Local Appointments

~~~text
meetingLocalTime = 09:00
meetingLocalDate = 2027-04-12
zoneId = Europe/Paris
~~~

Storing only an offset like `+01:00` computed when booking fails if DST rules apply on the appointment date. Store the `ZoneId` to resolve local wall time accurately even if timezone laws change.

### 26.3. Business-Date Subscriptions

~~~text
expiresOn = 2026-11-30
businessZone = Asia/Ho_Chi_Minh
~~~

An expiration date may mean "until the end of Nov 30 in the business timezone," not `00:00Z`. Make inclusive/exclusive boundaries explicit in the contract.

### 26.4. Never Store Only Local Wall Time If Global Comparison Is Needed

~~~text
2026-11-14 15:30
~~~

Without a zone, it is impossible to tell where `15:30` occurred. To log and sort events across regions, store `Instant` or enough zone/offset data to resolve it.

## 27. DST, Non-Existent Local Times, and Repeated Local Times

### 27.1. Non-Existent Times (Gaps)

When clocks spring forward from winter to summer time, local time skips an hour. A local time such as `02:30` on a spring-forward transition day **does not exist**.

### 27.2. Repeated Times (Overlaps)

When clocks fall back, the same local time `01:30` or `02:30` occurs twice with two different offsets.

### 27.3. Never Convert `LocalDateTime` Blindly

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

LocalDateTime local =
        LocalDateTime.parse("2026-10-25T02:30:00");
ZoneId zone = ZoneId.of("Europe/Paris");
ZonedDateTime resolved = local.atZone(zone);
~~~

Java applies default rules for gaps and overlaps. However, if scheduling requires the user to choose between "the first 02:30 or the second 02:30," validate `ZoneRules` and require an explicit offset/choice rather than silently accepting defaults.

### 27.4. Use Half-Open Intervals for Date Ranges

To query a calendar day in a business timezone:

~~~java
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.Instant;

LocalDate day = LocalDate.parse("2026-11-14");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();

// Query: timestamp >= start && timestamp < end
~~~

The half-open interval `[start, end)` avoids hardcoding `23:59:59.999` and handles DST days that are 23 or 25 hours long cleanly.

## 28. Time Precision: Seconds, Milliseconds, Microseconds, Nanoseconds

### 28.1. Units Table

| Unit | Example value within one second | Resolution |
|---|---|---|
| seconds | `08:30:00` | 1 second |
| milliseconds | `08:30:00.123` | 1/1,000 second |
| microseconds | `08:30:00.123456` | 1/1,000,000 second |
| nanoseconds | `08:30:00.123456789` | 1/1,000,000,000 second |

### 28.2. Differences in Java

`Instant` carries nanosecond adjustments, yet stores like BSON `DateTime` and CQL `timestamp` normally keep only milliseconds. Make conversions **intentional**; if sub-millisecond ordering is required, never rely on millisecond timestamps as unique keys.

### 28.3. Java Conversion

~~~java
Instant at = Instant.parse("2026-11-14T08:30:00.123456Z");

long epochSeconds = at.getEpochSecond();
long epochMillis = at.toEpochMilli();
int nanos = at.getNano();
~~~

`getNano()` returns the nanoseconds **within the current second**, not total nanoseconds since epoch.

### 28.4. Epoch Millis vs Seconds

Wrong:

~~~text
Store expiresAt = epochMillis
TTL expects epochSeconds
~~~

They differ by a factor of 1,000. Include units in field names and write dedicated converters.

### 28.5. Overflow and Range

`Instant` covers a wider span than signed 64-bit millisecond or nanosecond encodings. `toEpochMilli()` and time multiplications can throw or overflow on extreme timestamps. Validate ranges on external timestamp inputs.

## 29. Jackson and `java.time` Types

Jackson mapping for `java.time` typically requires the JSR-310 module:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
~~~

### 29.1. DTO with `Instant` and `LocalDate`

~~~java
import java.time.Instant;
import java.time.LocalDate;

public record CustomerDto(
    String id,
    LocalDate birthday,
    Instant registeredAt
) {}
~~~

With proper formatter configuration, an API can emit:

~~~json
{
  "id": "U101",
  "birthday": "1998-03-05",
  "registeredAt": "2026-11-14T08:30:00Z"
}
~~~

### 29.2. Do Not Force `birthday` to `00:00 UTC`

Serializing `LocalDate` as `yyyy-MM-dd` preserves the calendar date. Using `Date`/`Instant` in the DTO forces every consumer to handle timezone offsets and risks shifting the date by a day.

### 29.3. Never Let Parsers Rely on Server Default Timezone

A `LocalDateTime` string without an offset can be interpreted differently depending on machine defaults. Enforce a contract: require offset/UTC for event timestamps, or store local + `ZoneId` for schedules.

### 29.4. Different Mappers Can Produce Different JSON

Direct drivers, Spring Data converters, Jackson API serializers, and custom codecs each follow their own rules. Seeing a field render properly in REST does not prove it is stored properly in BSON/NoSQL.

## 30. Time Representation Rules by Requirement

| Temporal fact | Java | Storage options | What to preserve |
|---|---|---|---|
| `createdAt` / `updatedAt` | `Instant` | BSON `DateTime`/CQL `timestamp`/epoch ms | UTC, millisecond truncation if storage-limited |
| Birthday | `LocalDate` | CQL `date`/String `yyyy-MM-dd` | Calendar date, never coerce to UTC |
| Business expiry date | `LocalDate` + `ZoneId` | Date String + `businessZone` | Inclusive/exclusive boundary |
| Appointment in specific zone | `LocalDateTime` + `ZoneId` or `ZonedDateTime` | Local fields + IANA zone | DST gap/overlap |
| Payment `capturedAt` | `Instant` | Source timestamp | Durability, ordering, provenance |
| Search sort `createdAt` | `Instant` | Epoch number or canonical UTC String | Consistent units and width |
| Session TTL | `Instant`/`Duration` | Epoch seconds per engine | TTL semantics, clock skew |
| Event time-series | `Instant` | Timestamp + ID/bucket | Precision, late-arrival policy |

**Takeaway:** Storing the right temporal concept and unit matters far more than pushing a `Date` object into every database.

## 31. Nested Data: Objects, Arrays, Maps, and Documents

An Order has a shipping address and a list of items:

~~~json
{
  "orderId": "O101",
  "shipping": {
    "recipient": "An",
    "address": {
      "country": "VN",
      "city": "Ho Chi Minh City",
      "postalCode": "700000"
    }
  },
  "items": [
    {
      "productId": "P501",
      "quantity": 2,
      "unitPriceMinor": 1200000
    }
  ],
  "attributes": {
    "channel": "mobile",
    "campaign": "NOVEMBER"
  }
}
~~~

Corresponding Java model:

~~~java
import java.util.List;
import java.util.Map;

public record Address(
        String country,
        String city,
        String postalCode
) {}

public record Shipping(
        String recipient,
        Address address
) {}

public record OrderLine(
        String productId,
        int quantity,
        long unitPriceMinor
) {}

public record Order(
        String orderId,
        Shipping shipping,
        List<OrderLine> items,
        Map<String, String> attributes
) {}
~~~

### 31.1. Embedded Objects vs References

- **Embedded:** `Shipping`/`Address` lives inside the `Order` document.
- **Reference:** `Order` stores only `addressId` and queries `Address` from another document.

Embedding cuts round trips and preserves locality; updates, document size limits, historical snapshots, and reuse carry trade-offs.

### 31.2. Shipping Address Snapshots

`ShippingAddress` in an `Order` is typically a point-in-time snapshot at checkout and must not mutate simply because `Customer.profile.address` changes later.

### 31.3. `List` Is Ordered; What About `Set`?

Java `List` preserves order and allows duplicates. `Set` forbids duplicates per equality semantics and lacks guaranteed iteration order by default. NoSQL arrays and sets have distinct semantics; never convert `List<OrderLine>` to `Set` just to deduplicate if duplicate lines carry meaning.

### 31.4. Map Keys Are Data

With `Map<String, String> attributes`, keys may originate from user input. Validate allowlists, sizes, encodings, and characters to prevent field explosion and query injection.

### 31.5. Nested Arrays Can Become Expensive

If an `Order` accumulates hundreds of thousands of line items, an embedded list can breach document size limits or cause heavy document rewrites on every update. Consider a separate collection/table with explicit line identity and ordering.

## 32. Java MongoDB Driver: Nested Documents

### 32.1. Writing Embedded Documents

~~~java
import org.bson.Document;
import java.util.List;

Document address = new Document("country", "VN")
        .append("city", "Ho Chi Minh City")
        .append("postalCode", "700000");

Document shipping = new Document("recipient", "An")
        .append("address", address);

Document line = new Document("productId", "P501")
        .append("quantity", 2)
        .append("unitPriceMinor", 1200000L);

Document order = new Document("_id", "O101")
        .append("shipping", shipping)
        .append("items", List.of(line));

collection.insertOne(order);
~~~

### 32.2. Reading Embedded Documents Safely

~~~java
Document found = collection.find(
        new Document("_id", "O101")
).first();

if (found != null) {
    Document storedShipping =
            found.get("shipping", Document.class);
    if (storedShipping != null) {
        Document storedAddress =
                storedShipping.get("address", Document.class);
        if (storedAddress != null) {
            String city = storedAddress.getString("city");
        }
    }
}
~~~

If legacy data stored `shipping` as a `String`, typed getters throw `ClassCastException`. Under schema evolution, inspect and convert legacy types before casting.

### 32.3. Partial Updates with Dot Notation

~~~java
import com.mongodb.client.model.Updates;
import com.mongodb.client.model.Filters;

collection.updateOne(
        Filters.eq("_id", "O101"),
        Updates.set("shipping.address.city", "Da Nang")
);
~~~

This updates a single nested path rather than replacing the entire `shipping` object—preserving `country` and `postalCode` while changing `city`.

### 32.4. Whole-Object Replacement Can Drop Fields

An update like:

~~~text
SET shipping = {recipient:"An", address:{city:"Da Nang"}}
~~~

erases `country` and `postalCode` unless all sibling fields are included.

### 32.5. Array Updates

Array update operators such as positional operators and `arrayFilters` follow engine-version query semantics. Never read an array index at time `t1` and update that index at `t2` if concurrent writers can insert, delete, or reorder elements.

When each item needs stable identity, assign a `lineId` or extract lines into separate documents.

### 32.6. Document Size Limits

MongoDB enforces a BSON document size limit (commonly 16 MiB), so embedding a customer's entire unbounded event history into one document does not scale. Weigh access patterns, growth, and write amplification.

## 33. MongoDB POJO Codecs, Jackson, and Spring Data Are Not the Same Mapper

### 33.1. Three Boundaries

~~~text
REST JSON <-- Jackson --> Java DTO
Java domain <-- custom mapping --> Persistence model
Persistence model <-- MongoDB codecs --> BSON
~~~

Spring Data MongoDB has its own converters and annotations, while the MongoDB Java Driver has codec registries and POJO codecs. A Jackson annotation does not guarantee MongoDB handles that field identically.

### 33.2. Decouple Public IDs from Storage IDs

A REST DTO:

~~~java
public record OrderResponse(
        String id,
        String orderNumber
) {}
~~~

A persistence model:

~~~java
import org.bson.types.ObjectId;

public record StoredOrder(
        ObjectId id,
        String orderNumber
) {}
~~~

The repository or mapper converts `ObjectId` ↔ `String` at the boundary. Frameworks may require specific configuration or constructors for records; do not assume this record compiles into automatic universal POJO mapping everywhere.

### 33.3. Custom Value Converters

To keep `CustomerId(UUID)` in the domain while storing a BSON `String`, build a bidirectional custom converter:

~~~text
write: CustomerId(UUID) -> UUID canonical String
read:  UUID canonical String -> CustomerId(UUID)
~~~

Migrating from BSON Binary UUID to `String` requires verified legacy-read support; never flip converters abruptly and break ID lookups.

### 33.4. Do Not Let HTTP Mappers Implicitly Dictate Persistence Contracts

Jackson's `@JsonProperty("order_id")` does not necessarily rename the BSON field in MongoDB. Add explicit mappings/annotations for the actual persistence framework and test round-trips.

## 34. DynamoDB: `Map`, `List`, `Set`, and `AttributeValue` Types

DynamoDB `AttributeValue` supports multiple types:

- `S`: String.
- `N`: Number represented as a numeric string in the API.
- `B`: Binary.
- `BOOL`: Boolean.
- `NULL`: Null marker.
- `M`: Map.
- `L`: List.
- `SS`/`NS`/`BS`: String/Number/Binary Sets.

### 34.1. AWS SDK for Java v2 Constructing Nested Maps

~~~java
import java.util.Map;
import java.util.List;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

AttributeValue address = AttributeValue.builder()
        .m(Map.of(
                "country", AttributeValue.builder().s("VN").build(),
                "city", AttributeValue.builder().s("Ho Chi Minh City").build(),
                "postalCode", AttributeValue.builder().s("700000").build()
        ))
        .build();

AttributeValue item1 = AttributeValue.builder()
        .m(Map.of(
                "productId", AttributeValue.builder().s("P501").build(),
                "quantity", AttributeValue.builder().n("2").build()
        ))
        .build();

Map<String, AttributeValue> order = Map.of(
        "PK", AttributeValue.builder().s("ORDER#O101").build(),
        "address", address,
        "items", AttributeValue.builder().l(List.of(item1)).build()
);
~~~

### 34.2. Reading Nested Values

~~~java
AttributeValue rawAddress = order.get("address");
String city = rawAddress.m().get("city").s();

AttributeValue rawItems = order.get("items");
String firstProductId = rawItems.l()
        .get(0).m().get("productId").s();
~~~

This assumes valid schema and non-empty lists. In production, validate types, key presence, and list bounds before dereferencing.

### 34.3. `List` Differs from `Set`

`List` is ordered and allows duplicates; a DynamoDB `Set` deduplicates elements and restricts empty sets per API rules.

If `orderLine` A and `orderLine` B share the same `productId` as two separate lines, never convert them to a String Set just to save space.

### 34.4. DynamoDB `Map` Can Hold Heterogeneous Values

`Map` supports nested `AttributeValue`s within service limits. That flexibility does not excuse skipping validation; define required fields and schema versions.

### 34.5. Partial Updates

DynamoDB `UpdateExpression` can update nested map paths, provided expression attribute names/values and parent map initialization obey API rules. Never build paths from unvalidated raw field names.

### 34.6. Nested Objects and Item Size Limits

DynamoDB enforces an item size limit (typically 400 KB/item). Never stuff a 100,000-event `List` into a single item just for convenient object mapping.

## 35. Cassandra/ScyllaDB: Collections, Tuples, and UDTs

Wide-column engines support:

- `list<text>`: ordered list.
- `set<text>`: set.
- `map<text, text>`: map.
- User-Defined Type (`UDT`): structured object with named fields.
- `tuple`: fixed-length positional values.

### 35.1. UDT for Addresses

~~~sql
CREATE TYPE shipping_address (
  country text,
  city text,
  postal_code text
);

CREATE TABLE orders_by_id (
  tenant_id text,
  order_id uuid,
  shipping frozen<shipping_address>,
  tags set<text>,
  attributes map<text, text>,
  PRIMARY KEY ((tenant_id, order_id))
);
~~~

Exact syntax depends on your keyspace and schema; this illustrates modeling only.

### 35.2. Frozen UDTs

A `frozen` UDT is treated as an indivisible value in many operations, meaning updating one inner field usually requires rewriting the entire frozen value—affecting concurrent updates and write amplification.

### 35.3. Never Embed Unbounded Growing Collections

A large collection holding tens of thousands of events heats up the partition/row and makes updates expensive. Extract into a dedicated query-driven table:

~~~text
events_by_order((tenantId,orderId), occurredAt,eventId)
~~~

### 35.4. Map/Set Ordering

Never rely on `Map` or `Set` iteration order in Java or CQL for business sequencing. When order matters, store an explicit sort key or sequence number.

### 35.5. UDT Evolution

Adding or altering UDT fields requires checking compatibility across drivers, schemas, cluster nodes, and older records. Do not assume a new Java field causes old stored rows to populate sensible defaults automatically.

## 36. Redis: Nested Data via Hash, JSON, and Serialization Contracts

### 36.1. Redis Hash

~~~text
HSET order:O101 status CONFIRMED totalMinor 1200000 currency VND
~~~

Hashes store field/value pairs per Redis encoding; no Java record schema is enforced automatically.

### 36.2. JSON Strings

~~~text
SET order:O101 "{\"status\":\"CONFIRMED\",\"items\":[]}"
~~~

This is a String containing JSON. With a RedisJSON module, nested path operations differ and require module-specific commands.

### 36.3. Whole-JSON Updates

Two writers reading the same value, editing different nested fields, and calling `SET` with the full JSON overwrite each other's updates:

~~~text
Writer A reads v7, changes address.
Writer B reads v7, changes status.
Writer A SET v8/address.
Writer B SET v8/status, restoring old address.
~~~

Prevent this using conditional versions/CAS, transactions/Lua, or separate fields aligned with access patterns.

### 36.4. Serialization Compatibility

Storing Java-serialized binary objects makes older data brittle across class changes and unreadable to other languages. Prefer explicit versioned schemas unless strictly controlled.

### 36.5. Redis Cache Is Not Automatically the System of Record

For a cached `OrderSummary`, rebuild from the authoritative `Order` store on cache miss rather than restoring the authoritative database from a potentially stale JSON string in Redis.

## 37. Nested Data: `null`, Missing, Empty, and Default Are Four Different Cases

Examples:

~~~json
{"orderId":"O101"}
~~~

~~~json
{"orderId":"O101","shipping":null}
~~~

~~~json
{"orderId":"O101","shipping":{}}
~~~

~~~json
{"orderId":"O101","items":[]}
~~~

### 37.1. Missing

The field does not exist: could indicate an older schema version, an unset field, or an optional attribute.

### 37.2. Explicit `null`

The field exists with value `null`: may signify "cleared/unknown/not applicable," depending on contract.

### 37.3. Empty Object

An empty object is not `null`: it represents an initialized structure with zero populated fields.

### 37.4. Empty List

An empty list explicitly means "zero items"—unlike an unloaded list or a field absent in a legacy schema.

### 37.5. Java Primitives vs Boxed Types

~~~java
int quantity;      // default 0
Integer quantity;  // nullable
~~~

If JSON omits `quantity` and the mapper defaults it to `0`, the application cannot distinguish missing data from an actual quantity of zero.

### 37.6. MongoDB `null` Queries

In MongoDB, comparing a field to `null` can match both explicit `null` and missing fields depending on the operator. When business logic must distinguish them, use explicit existence/type predicates instead of assuming equality to `null` means explicit-null-only.

### 37.7. DynamoDB `NULL` Differs from Absent

`AttributeValue` `NULL` is an explicit marker; an omitted attribute is absent. `ConditionExpression` has distinct semantics for `attribute_exists`, `attribute_not_exists`, and type checks—define them explicitly in business contracts.

## 38. PATCH: Missing Fields Differ from Requests to Delete a Field

A profile update API request:

~~~json
{
  "displayName": "An"
}
~~~

means update `displayName` only and leave `phone` untouched.

Meanwhile:

~~~json
{
  "phone": null
}
~~~

may mean "delete `phone`" or "invalid input," depending on the API contract.

### 38.1. Avoid Ambiguous `null` DTO Fields

If a Java DTO sets `phone = null` for both missing JSON keys and explicit `null` values, the repository cannot tell whether to keep or delete the field.

### 38.2. Modeling Tri-State Values

~~~java
public record PatchValue<T>(boolean present, T value) {
    public static <T> PatchValue<T> absent() {
        return new PatchValue<>(false, null);
    }
    public static <T> PatchValue<T> of(T value) {
        return new PatchValue<>(true, value);
    }
}
~~~

The parser/deserializer must detect whether the key appeared in JSON—e.g., via `JsonNode.has()`—to construct the right `PatchValue`. Defining this record alone does not make Jackson distinguish missing vs explicit `null` automatically.

### 38.3. `PUT` and `PATCH` Are Not Identical by Default

By API convention, `PUT` replaces the representation while `PATCH` applies selective changes. Document exact semantics, especially for nested objects and arrays.

### 38.4. Deleting Nested Fields

MongoDB uses `$unset`; DynamoDB uses `REMOVE path`; CQL and Redis have their own operations. Setting `null` is not universally equivalent to removing a field.

### 38.5. Optimistic Concurrency

When two clients modify different parts of a nested object, use versions/CAS or atomic path updates to prevent lost updates—avoid replacing the entire document from a stale snapshot.

## 39. Polymorphic Nested Values and Security

### 39.1. Heterogeneous Payloads

An activity may be:

~~~text
PaymentEvent
ShipmentEvent
CustomerEvent
~~~

In JSON/BSON, use an explicit discriminator:

~~~json
{
  "kind": "PAYMENT_CAPTURED",
  "schemaVersion": 2,
  "data": {
    "paymentId": "P101",
    "amountMinor": 1200000
  }
}
~~~

### 39.2. Never Let Raw Payloads Pick Arbitrary Classes

Never enable polymorphic deserialization that lets untrusted input specify arbitrary Java class names. Maintain an allowlist of known event kinds and dedicated converters.

### 39.3. Unknown Kind

If an older consumer receives a newer event kind, define an explicit policy:

- Preserve or skip per contract.
- Quarantine to a dead-letter queue.
- Upgrade the consumer.

Never deserialize blindly and silently drop business-critical events.

### 39.4. Dynamic Field Keys

User-supplied map keys containing dots, special characters, or query-operator names can corrupt update paths or queries.

Validate keys against a schema and never concatenate untrusted keys into MongoDB update operators or NoSQL expressions. Engines handle special field names differently; verify exact API rules instead of assuming every string is a safe path.

## 40. Embed or Reference? Selection Rules

| Question | Embedded object | Reference / separate collection |
|---|---|---|
| Read together with parent nearly always? | Usually good | Adds extra round trips |
| Small and bounded in size? | Good fit | Optional |
| Large or unbounded growth? | Risks hitting item/doc limits | Usually better |
| Very frequent independent updates? | Risks write contention | Scales more easily by separate key |
| Historical snapshot needed? | Embedding matches semantics | Requires historical versions/lookups |
| Edited by multiple owners? | Risk of blurred ownership | Clarifies domain boundaries |
| Queried independently on child fields? | Depends on index/engine | Often fits well |
| Atomic invariant with parent? | Great if engine supports atomic doc/item | Cross-key may require transactions |

**Takeaway:** Nested object mapping must reflect access patterns and data ownership, not just Java class hierarchies.

## 41. End-to-End Example: A `Payment` Document Covering All Four Type Groups

Suppose MongoDB is the system of record for payment metadata in a Payment Service. Each record needs:

- Technical ID as `ObjectId`.
- Business ID and tenant ID as `String`.
- Exact amount as `BigDecimal`/`Decimal128`.
- Timestamp as `Instant`/BSON `DateTime`.
- Nested `Address` document.
- Tags as `List<String>`.

### 41.1. Java Persistence Object

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import org.bson.types.ObjectId;

public record PaymentDocument(
        ObjectId id,
        String tenantId,
        String paymentId,
        BigDecimal amount,
        String currency,
        Instant createdAt,
        Address billingAddress,
        List<String> tags
) {}
~~~

### 41.2. Mapping Java → BSON `Document`

~~~java
import java.util.Date;
import org.bson.Document;
import org.bson.types.Decimal128;

public static Document toBson(PaymentDocument p) {
    Document address = new Document("country", p.billingAddress().country())
            .append("city", p.billingAddress().city())
            .append("postalCode", p.billingAddress().postalCode());

    return new Document("_id", p.id())
            .append("tenantId", p.tenantId())
            .append("paymentId", p.paymentId())
            .append("amount", new Decimal128(p.amount()))
            .append("currency", p.currency())
            .append("createdAt", Date.from(p.createdAt()))
            .append("billingAddress", address)
            .append("tags", p.tags());
}
~~~

This example assumes `billingAddress` is non-null, `amount` fits within `Decimal128` range, and `createdAt` precision matches expectations. Validate these invariants in the domain/repository.

### 41.3. BSON `Document` → Java

~~~java
import java.util.Date;
import java.util.List;
import org.bson.Document;
import org.bson.types.Decimal128;
import org.bson.types.ObjectId;

public static PaymentDocument fromBson(Document d) {
    Document a = d.get("billingAddress", Document.class);
    if (a == null) {
        throw new IllegalArgumentException("billing address required");
    }

    List<?> rawTags = d.getList("tags", Object.class);
    if (rawTags == null) {
        throw new IllegalArgumentException("tags required");
    }
    List<String> tags = rawTags.stream()
            .map(value -> {
                if (!(value instanceof String s)) {
                    throw new IllegalArgumentException("tag must be String");
                }
                return s;
            })
            .toList();

    return new PaymentDocument(
            d.get("_id", ObjectId.class),
            d.getString("tenantId"),
            d.getString("paymentId"),
            d.get("amount", Decimal128.class).bigDecimalValue(),
            d.getString("currency"),
            d.getDate("createdAt").toInstant(),
            new Address(
                    a.getString("country"),
                    a.getString("city"),
                    a.getString("postalCode")
            ),
            tags
    );
}
~~~

This snippet uses modern Java features (`instanceof` pattern matching and `Stream.toList()`). Production code must handle nullable/legacy types, validation, and structured exceptions rather than exposing raw `NullPointerException`s.

### 41.4. Another API Boundary

The API can expose a `String` ID:

~~~java
public record PaymentResponse(
        String id,
        String paymentId,
        String amount,
        String currency,
        String createdAt
) {}
~~~

The repository/controller maps `PaymentDocument` to DTO without exposing that BSON `_id` is an `ObjectId` if the API promises opaque string IDs.

### 41.5. Never Round Silently

If `amount` arrives with 8 decimal places while the business contract restricts scale to 2, the converter must not silently truncate to 2 unless a rounding policy is explicitly defined. Validate and reject, or apply the defined business rounding rule.

### 41.6. Never Corrupt `createdAt`

If `p.createdAt()` carries nanoseconds, `Date.from` drops sub-millisecond precision. If business requirements demand nanoseconds, change the storage model—no API response formatter can recover lost digits.

## 42. DTO, Domain Model, Persistence Model: Should You Use One Class?

### 42.1. One Class Can Suffice for Simple Apps

For small CRUD services, sharing one DTO/POJO across API and storage reduces boilerplate.

### 42.2. Yet Boundaries Exist for Good Reasons

Systems with multiple clients or active migrations often separate:

~~~text
API DTO
  id: String
  amount: decimal String
  birthday: yyyy-MM-dd

Domain
  id: PaymentId
  amount: Money
  createdAt: Instant

Persistence
  _id: ObjectId
  amount: Decimal128
  createdAt: BSON DateTime
~~~

Mappers make conversions explicit. Keeping MongoDB `ObjectId` out of the domain model eases storage swaps and consistent business IDs across services.

### 42.3. Cost of Multiple Models

Extra mappers add code, yet pay off when:

- Public APIs diverge from storage schemas.
- Domain invariants need strict protection.
- Legacy records exist.
- Multiple providers/drivers are used.
- Migrating backends incrementally.

Never create three identical classes purely for ceremony; draw boundaries for concrete technical reasons.

### 42.4. Mappings Must Be Deterministic

Identical valid inputs and schema versions must produce identical outputs; avoid injecting current time, default timezones, or random IDs implicitly inside read mappers.

When a new `createdAt` or ID is needed, generate it once at the command creation boundary and persist it—never regenerate on deserialization.

## 43. Schema Evolution: Old and New Documents Coexisting

NoSQL collections frequently contain mixed document schemas:

~~~json
{"_id":"O101","amount":120.5}
~~~

~~~json
{
  "_id": "O102",
  "amount": "120.50",
  "currency": "USD",
  "schemaVersion": 2
}
~~~

~~~json
{
  "_id": "O103",
  "totalMinor": 12050,
  "currency": "USD",
  "schemaVersion": 3
}
~~~

### 43.1. A Single Mapper Cannot Blindly Cast

Code like:

~~~java
long total = doc.getLong("totalMinor");
~~~

fails when the field is absent or stored under an older type. Dispatch mapping by `schemaVersion`/shape with an explicit migration policy.

### 43.2. Read Old, Write New

During an upgrade:

1. New readers handle both v1 and v2 schemas.
2. New writers emit only schema v2.
3. Backfill legacy records with checkpoints.
4. Track remaining legacy record counts.
5. Remove legacy compatibility converters once no old clients or records remain.

### 43.3. Never Silently "Repair" Numbers That Already Lost Precision

If v1 stored a `Double`, converting to `Decimal128` in v2 cannot recover the user's original decimal input. Define auditable conversion rules and reconcile against invoices or ledgers if available.

### 43.4. Field Renames

~~~text
v1: shipTo.city
v2: shipping.address.city
~~~

During migration, readers can check both fields, while writers use one canonical representation so conflicting values never compete to drive business logic.

### 43.5. Schema Version Is Not Business Version

`schemaVersion=3` denotes document format v3; `aggregateVersion=12` denotes 12 business state transitions. Never conflate the two.

### 43.6. Records Missing New Fields

An optional new field `shippingInstructions` may be missing from old documents. Never assume an absent field means the same thing as a user explicitly clearing instructions to `null`.

## 44. Identifier Migration: `ObjectId`, `String`, `UUID`

Suppose an app originally exposed `ObjectId` and wants to migrate its public API to `UUID`. Risks:

- External clients store hex `ObjectId`s.
- Cross-service references use the old ID.
- Search documents key by the old ID.
- Cache keys and idempotency records depend on the old format.
- Some records already have mixed `_id` types.

### 44.1. Never Rewrite Primary IDs En Masse Without Mapping References

Add a stable `publicId`:

~~~json
{
  "_id": {"$oid":"507f1f77bcf86cd799439011"},
  "publicId": "550e8400-e29b-41d4-a716-446655440000"
}
~~~

Then build a unique index/lookup on `publicId` and transition APIs gradually per a migration plan. Note that `{"$oid": ...}` is Extended JSON illustrating an `ObjectId`, not a literal nested JSON object stored as `_id`.

### 44.2. Preserve One-to-One Mapping

If a bug assigns the same `publicId` to two `ObjectId`s, API lookups will misroute. Backfills must verify unique constraints and resolve duplicates before cutover.

### 44.3. Do Not Arbitrarily Mutate `_id` Types

In MongoDB, a document's `_id` is immutable. Changing `_id` from `ObjectId` to `String`/`UUID` requires inserting new documents or using a dedicated migration strategy, updating all references, and ensuring two copies are never both treated as authoritative.

### 44.4. IDs and Shard Placement

Changing ID types alters data distribution, index size, and sort semantics. A UUID text string has different size and locality than an `ObjectId`; benchmark against real access patterns.

## 45. Monetary Migration: `Double` → `Decimal128` or Minor Units

A system currently has:

~~~text
amount: BSON Double
~~~

and wants to migrate to:

~~~text
amountDecimal: BSON Decimal128
currency: String
schemaVersion: 2
~~~

### 45.1. Find the Authoritative Source

If a payment provider ledger or original invoice holds exact numbers, reconcile from that authoritative source rather than treating stored `Double` values as infallible.

### 45.2. Define a Rounding Policy

When old data cannot be fully recovered:

- Flag with `legacyConversion`.
- Record `sourceOriginal`/provenance per policy.
- Apply business-approved rounding.
- Reconcile totals and investigate discrepancies.

### 45.3. Temporary Dual Fields

Read `amountDecimal` when present, falling back to legacy `amount` for unmigrated records. Set a clear migration deadline; never keep two competing authoritative fields indefinitely.

### 45.4. Queries and Indexes

Filtering `amount > 100` on a field mixing BSON `Double` and `Decimal128` can yield subtle behavior. Write to the new field, reindex and rewrite queries, and verify precision before cutover.

## 46. Temporal Migration: Strings or Seconds → UTC Milliseconds

Legacy source:

~~~text
created_at = "2026-11-14 15:30:00"
timezone not stored
~~~

Target:

~~~text
createdAtEpochMs = ...
~~~

### 46.1. You Cannot Infer a Missing Timezone

If historical records omitted zone/offset, you cannot know with certainty whether the string meant UTC, Hanoi time, or another region. Gather evidence from logs, deployment configs, and business records, and mark uncertain records explicitly.

### 46.2. Distinguish Epoch Units

A field storing epoch seconds is roughly 1,000x smaller than epoch milliseconds. Never guess purely by digit length when historical/far-future dates exist; verify via schema and source contracts.

### 46.3. Batched Backfills

Partition records by key/range, write the new `schemaVersion`, checkpoint progress, verify source consistency, and replay mutations occurring during the backfill window.

### 46.4. Watch TTL Attributes

If `expiresAt` switches from epoch millis to epoch seconds while one job lags behind, records may expire prematurely or far too late. Temporal schema changes must coordinate all consumers.

## 47. Schema Validation Differs from Business Validation

### 47.1. Structural Validation

Verify:

- `id` is non-null and well-formatted.
- `amount` has valid decimal representation and range.
- `createdAt` is valid with proper precision.
- `shipping.address.country` is a valid `String`.
- `items` is a `List` whose elements conform to schema.

### 47.2. Business Validation

Verify:

- `amount` is non-negative if refunds are modeled separately.
- `currency` is supported.
- `quantity > 0`.
- Reservation has not expired.
- Tenant/user is authorized.
- An `Order` rejects duplicate `lineId`s violating invariants.

### 47.3. Multi-Layer Data Validation

- API boundaries reject malformed inputs early.
- Domain models protect invariants.
- Repository converters protect storage types.
- Database constraints/conditional writes protect concurrency within engine scope.

Never rely solely on REST annotations, because background consumers and migrations write via other paths.

### 47.4. Bound Nested Payload Sizes

An input containing a map with 100,000 keys or a list of 1 million nested items exhausts RAM/CPU and breaches item limits. Enforce limits on array lengths, map key counts, nesting depth, and total payload bytes.

## 48. Indexes and Queries Depend on the Exact Stored Type

### 48.1. ID Type Mismatches

MongoDB `_id` stored as `ObjectId` queried with a hex `String` → fails to match the expected record.

### 48.2. Numeric Types and Sorting

Storing prices as `String` sorts lexicographically instead of numerically. If a decimal `String` is mandatory, define query/sort rules or maintain a verified numeric sort field.

### 48.3. Time Strings and Sorting

UTC strings lacking fixed-width fractional seconds sort inaccurately byte-wise. Store BSON `DateTime`, numeric epoch, or fixed-width canonical ISO strings.

### 48.4. Nested Path Indexes

MongoDB indexes on `shipping.address.city` and subfields accelerate matching queries, while arrays and multikey indexes carry specific semantics; design indexes around real queries.

### 48.5. DynamoDB Access Patterns

A nested `Map` does not replace `PK`/`SK` and GSI design. Nested attributes can be updated or filtered in certain APIs, yet efficient DynamoDB queries still require the right partition key.

### 48.6. Cassandra Primary Keys

UDTs, lists, and maps do not replace partition and clustering keys. If queries look up orders by `customerId + date`, design a query-driven table rather than expecting relational-style scans over nested fields.

## 49. Pre-Release Checklist for a New Mapper

### 49.1. Identifiers

- Are `ObjectId`/`String`/UUID representations documented explicitly?
- Do business IDs preserve leading zeros?
- Are API IDs opaque and stable?
- Are tenant scope and uniqueness enforced?
- Do retries use a stable `operationId`?

### 49.2. Exact Numbers

- Is money coerced through `double` anywhere?
- Do `Decimal128`/DynamoDB `Number` cover required precision and range?
- Are currency, minor units, and scale explicit?
- Are rounding policies and overflow checks enforced?
- Can JSON consumers parse large numbers safely?

### 49.3. Dates and Times

- Is `createdAt` an `Instant` rather than `LocalDateTime`?
- Are business dates protected from accidental UTC midnight shifts?
- Are epoch seconds vs milliseconds named explicitly?
- Does storage drop microsecond/nanosecond precision unintentionally?
- Do local recurring events store `ZoneId` and DST policies?

### 49.4. Nested Data

- Are missing/`null`/empty semantics explicit?
- Does `PATCH` preserve or delete omitted fields properly?
- Do nested arrays enforce size limits and stable IDs?
- Does the mapper handle legacy schema versions?
- Do partial updates protect against concurrent writes?

### 49.5. Operations

- Are type-conversion failures and legacy reads tracked via metrics?
- Is there a rollback plan if schema migration fails?
- Do consumers and indexers understand the new representation?
- Are data lineage and PII deletion policies in place?

## 50. Exercise 1 — `ObjectId` and `String` IDs

MongoDB stores:

~~~javascript
{ _id: ObjectId("507f1f77bcf86cd799439011"), customerId:"U101" }
~~~

The application receives:

~~~text
GET /customers/507f1f77bcf86cd799439011
~~~

Tasks:

1. Explain why querying `_id` with a `String` fails to find the record.
2. Write Java code parsing `ObjectId` with `isValid` validation.
3. Propose a public API DTO that avoids coupling consumers to BSON.
4. Explain why knowing the hex string does not grant access; authorization is still required.
5. If legacy data mixes `String` and `ObjectId` `_id`s, propose an adapter/migration plan.

## 51. Exercise 2 — UUID Representation

A legacy MongoDB system stored UUIDs using legacy binary representation, while a new Java service switches to `STANDARD`.

1. Can `UUID.toString()` match on both sides while binary queries fail to match?
2. What inventory/configuration checks are needed before switching the driver UUID representation?
3. Should you convert all UUIDs to `String` in a single release?
4. Design a migration using shadow reads and mismatch counters.
5. Contrast UUID v4 with `timeuuid` for chronological ordering.

## 52. Exercise 3 — Preserving Leading Zeros

Values:

~~~text
customerCode = "00000123"
postalCode   = "00120"
phone        = "+84901234567"
invoiceNo    = "INV-000045"
~~~

1. Which fields should be `String`?
2. If `postalCode` is converted to `int` and saved, what information is lost?
3. If a JSON consumer parses `customerCode` as a `Number`, can the original string always be recovered?
4. Why should `double` never be used for these IDs?
5. Propose format and namespace validators.

## 53. Exercise 4 — `BigDecimal` and Binary Floating-Point

Code:

~~~java
double a = 0.1;
double b = 0.2;
BigDecimal x = new BigDecimal(0.1);
BigDecimal y = new BigDecimal("0.1");
~~~

Tasks:

1. Predict the printed output of `a + b`.
2. Explain the difference between `x` and `y`.
3. Write `0.1 + 0.2` using `BigDecimal`.
4. Explain why serializing `BigDecimal` as a JSON number and parsing in JavaScript `Number` can lose precision.
5. Propose a decimal-string `amount` contract for multi-language APIs.

## 54. Exercise 5 — Scale and Equality

~~~java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");
~~~

1. What does `a.equals(b)` return?
2. What does `a.compareTo(b)` return?
3. What happens if `a` and `b` are keys in a `HashSet`?
4. Write validation accepting scale 2 exactly without rounding.
5. If a currency has 0 fraction digits, how does the policy change?

## 55. Exercise 6 — Money in Minor Units

A service receives:

~~~text
amount = 123.45 USD
~~~

1. Convert to `amountMinor` under USD = 2 fraction digits.
2. Write Java using `BigDecimal.movePointRight` and `longValueExact`.
3. If `amount = 123.456`, what does `RoundingMode.UNNECESSARY` signal?
4. If `amount` exceeds signed `long`, how is overflow detected?
5. If `amountMinor` exceeds JavaScript `Number`'s safe integer range, how should the API represent it?
6. Why must `scale = 2` never be hardcoded for every currency?

## 56. Exercise 7 — BSON `Decimal128`

A MongoDB collection contains:

~~~text
Payment A amount = BSON Double
Payment B amount = BSON Decimal128
~~~

1. Can a typed Java getter expecting `Decimal128` read A directly?
2. Why can't converting `Double` to `BigDecimal` reliably recover the original decimal?
3. Write code storing a `BigDecimal` as `new Decimal128(amount)`.
4. State the 34-significant-digit limit.
5. Propose a migration using a payment-ledger reconciliation source and a `legacyConversion` flag.

## 57. Exercise 8 — DynamoDB `Number` and `Map`

An `AttributeValue` item:

~~~text
PK: S("ORDER#O101")
total: N("12345678901234567890.12")
address: M(
  country: S("VN")
  postalCode: S("700000")
)
~~~

1. Parse `total` with `BigDecimal` in Java (hint: `new BigDecimal(raw.n())`).
2. Why does `Double.parseDouble` break exactness requirements?
3. Contrast `S("700000")` vs `N("700000")` for `postalCode`.
4. Write code reading `city` safely when the field is optional.
5. Contrast `M`, `L`, and `SS` when modeling order items.

## 58. Exercise 9 — Cassandra `decimal` and `timestamp`

A table:

~~~sql
CREATE TABLE payment_by_id (
  tenant_id text,
  payment_id uuid,
  amount decimal,
  captured_at timestamp,
  PRIMARY KEY ((tenant_id, payment_id))
);
~~~

1. Choose appropriate Java types for all four columns.
2. Why are Java `BigDecimal` and `Instant` better than `double` and `LocalDateTime`?
3. What precision does CQL `timestamp` store for `captured_at`?
4. If exact nanoseconds are required, does this schema suffice directly?
5. Does UUID v4 sort payments by creation time automatically?

## 59. Exercise 10 — `Instant` and `LocalDate`

Someone was born on `1998-03-05` in `UTC-08:00`. A system stores `birthday` as `DateTime` `1998-03-05T00:00:00Z`.

1. When rendered in `UTC-08:00`, what date can appear?
2. Why should a birth date be modeled as `LocalDate`?
3. Conversely, should `payment.capturedAt` use `LocalDate` or `Instant`?
4. If a client sends `createdAt` without an offset, what contract is required?
5. Give an example storing a business expiry date and `businessZone`.

## 60. Exercise 11 — DST and Business Dates

A scheduling system operates in `Europe/Paris` on a DST transition date.

1. Why can local `02:30` either not exist or occur twice depending on the transition?
2. Why is an `OffsetDateTime` with today's offset insufficient for future recurring schedules?
3. Choose `LocalDateTime + ZoneId` vs `Instant` for future user-scheduled appointments.
4. Write Java computing `start` and `end` `Instant`s for a `LocalDate` in the store's `ZoneId`.
5. Why is querying `[start, end)` superior to querying up to `23:59:59.999`?

## 61. Exercise 12 — DynamoDB Timestamp Sort Keys

Two strings:

~~~text
2026-11-14T08:30:00Z
2026-11-14T08:30:00.001Z
~~~

1. Under lexicographical byte comparison, which string comes first?
2. Does that match true chronological order?
3. Write a `DateTimeFormatter` with fixed three-digit fractional seconds in UTC.
4. If existing data mixes `+07:00` and `Z`, how should migration/normalization work?
5. Choose between ISO `String` and numeric epoch for sorting/range queries by workload.

## 62. Exercise 13 — Epoch Seconds and Milliseconds

A job writes `expiresAt` using `Instant.toEpochMilli()`, while DynamoDB TTL interprets that attribute as epoch seconds.

1. By what factor do the two units differ?
2. What is the impact on TTL?
3. Write the right converter using `Instant.getEpochSecond()`.
4. Why should TTL deletion not be used as an immediate synchronous business trigger?
5. How should `createdAtEpochMs` and `expiresAtEpochSeconds` be named to prevent mistakes?

## 63. Exercise 14 — Nested Objects and Partial Updates

Current document:

~~~json
{
  "_id": "O101",
  "shipping": {
    "recipient": "An",
    "address": {
      "city": "Ho Chi Minh City",
      "country": "VN",
      "postalCode": "700000"
    }
  }
}
~~~

The client wants to change only `city` to Da Nang.

1. Why does replacing all of `shipping` with an object containing only `city` lose data?
2. Write MongoDB `Updates.set` for `shipping.address.city`.
3. If two writers modify `country` and `city` from stale snapshots, what is the lost-update risk?
4. Propose version/CAS or atomic nested-path updates.
5. Should updating `Customer.profile` automatically overwrite historical `Order` shipping snapshots?

## 64. Exercise 15 — `null`, Missing, and `PATCH`

Three JSON requests:

~~~json
{}
~~~

~~~json
{"phone": null}
~~~

~~~json
{"phone": ""}
~~~

1. Propose clear semantics for missing, explicit `null`, and empty string.
2. Why does Java `String phone = null` fail to distinguish the first two cases?
3. Design a tri-state `PatchValue` or `JsonNode` presence check.
4. When updating MongoDB, when should you use `$unset` vs `$set` `null`?
5. If an older API did not distinguish missing vs `null`, what compatibility plan is needed to change the contract?

## 65. Exercise 16 — Nested Data in Cassandra

An application uses a CQL UDT `shipping_address` and `frozen<shipping_address>` in an order row.

1. How does a `frozen` UDT affect partial field updates?
2. If the address object gains fields over time, what schema/version planning is needed?
3. Why should you not store an entire unbounded order event history in one huge list?
4. If users search orders by city, what access pattern design is needed?
5. If moving addresses to a separate table, what risks arise around business snapshots and consistency?

## 66. Exercise 17 — Full Round-Trip Mapping

Design a Java `Order` aggregate with:

~~~text
orderId: UUID
tenantId: String
total: Money(BigDecimal + currency)
createdAt: Instant
expectedDeliveryDate: LocalDate
shipping: Address
items: List<OrderLine>
metadata: Map<String,String>
schemaVersion: int
~~~

Requirements:

1. Choose a storage schema on MongoDB or DynamoDB.
2. Write the mapper from domain to storage representation.
3. Write the reverse mapper checking `null`, missing, and legacy types.
4. Define timezone/precision and scale/rounding rules.
5. Define a consistent String/binary UUID representation.
6. Design round-trip tests from original object through serialization and deserialization.
7. Add tests for Unicode, large amounts, nanoseconds, and empty nested lists.

## 67. Exercise 18 — Multi-Type Data Migration

A legacy system has:

~~~text
_id: String containing ObjectId hex
amount: BSON Double
createdAt: String without timezone
shippingAddress: JSON string
~~~

The new system wants:

~~~text
_id: ObjectId or publicId UUID per decision
amount: Decimal128
createdAt: BSON DateTime UTC
shippingAddress: embedded BSON Document
schemaVersion: 2
~~~

1. For each field, what information may already be unrecoverably lost?
2. Which reconciliation sources should be consulted before migration?
3. Design read-old/write-new with backfill checkpoints.
4. Explain why MongoDB `_id` cannot be mutated in place arbitrarily.
5. If search/caches reference the old ID, how do you cut over without breaking lookups?
6. If legacy `createdAt` lacks a timezone, how should the app flag uncertainty?
7. On rollback, how are records already written in schema v2 handled?

## 68. Exercise 19 — Concurrency and Idempotency

A client creates an Order; the server generates an `ObjectId` and commits, yet the response is lost. The client retries with a fresh request.

1. Does a unique `ObjectId` prevent two orders from being created?
2. Where should the stable `operationId`/idempotency key be generated?
3. Why should timestamps not be used for uniqueness claims?
4. If the domain `orderId` is a UUID generated client-side before the request, what are the pros and cons?
5. If `Order` has nested `items` and `totalMinor`, how do you preserve the total invariant across retries?

## 69. Exercise 20 — Building a Serialization Test Matrix

Build an input → storage → expected-readback test table for:

| Group | Suggested input | What to verify |
|---|---|---|
| ID | `ObjectId` hex and `String` with same characters | No BSON type confusion |
| UUID | Legacy binary vs `STANDARD` | Reads exact representation |
| `BigDecimal` | `1.0` and `1.00` | Numeric equality/scale |
| `Decimal128` | 34 vs 35 significant digits | Range and rejection |
| Minor units | Values near `long` limits | Overflow detection |
| `LocalDate` | `1998-03-05` | No date shift on display |
| `Instant` | With nanoseconds | Intentional storage precision loss |
| Timezone | DST gap/overlap | Conflict policy |
| JSON | Missing/`null`/empty | Semantics preserved |
| Nested | `Map`/`List` with Unicode | Structural round-trip |
| PATCH | Update a single field | Sibling fields preserved |
| Migration | v1/v2 records | Reader selects right schema |

Do not merely assert deserialization throws no exceptions. Verify **exact values and business semantics** for every case.

## 70. Summary

Mapping Java data to NoSQL is not just converting a Java object to BSON, JSON, or `AttributeValue`. **Every storage type decision directly affects correctness, queryability, updates, migrations, and recovery.**

Core principles:

1. **Identifiers need explicit contracts.** `ObjectId` is not `String`; binary UUIDs have representations; business codes and postal codes must preserve leading zeros; tenant scopes and compound keys define uniqueness.
2. **Never use `double` for exact money.** Use `BigDecimal`, `Decimal128`, `decimal`, or minor units with explicit currency, scale, rounding, and overflow policies.
3. **Verify storage bounds.** Java `BigDecimal` does not automatically fit into BSON `Decimal128` or DynamoDB `Number` for all values.
4. **Distinguish temporal types.** `Instant` for points in time, `LocalDate` for calendar dates, `LocalDateTime + ZoneId` for future local schedules and DST.
5. **Keep timezones and precision explicit.** BSON `DateTime` and CQL `timestamp` normally hold milliseconds; epoch seconds differ from milliseconds; sortable time strings require UTC and fixed formatting.
6. **Nested data needs clear semantics.** Embedded objects differ from references; `List` differs from `Set`; missing, `null`, empty object, and empty list are all distinct.
7. **Keep partial updates safe.** Never replace an entire nested object to change one field when it risks losing siblings or concurrent updates.
8. **Mappers are not your only validation.** Enforce types, units, and invariants across API, domain, repository, and storage boundaries.
9. **Schema evolution is normal in NoSQL.** Readers must handle older versions; numeric/ID/temporal migrations need provenance, checkpoints, reconciliation, and cutover plans.
10. **Round-trips must preserve meaning, not just compile.** Verify exact readback of IDs, money, timestamps, nested values, and retry semantics.
11. **Drivers and frameworks have separate converters.** Jackson, MongoDB codecs, DynamoDB Enhanced Client, and CQL drivers do not handle every Java type identically by default.
12. **Value objects help, yet never replace business logic.** `Money`, `CustomerId`, `Address`, and `Instant` clarify code; authorization, idempotency, and transactions still require explicit design.

Before persisting any Java model into NoSQL, ask yourself:

> **"Have I explicitly classified every field as an identifier, exact quantity, calendar date, absolute instant, or nested structure—and if written and read back across every driver, JSON API, cache, and migration, will every value still preserve its original meaning?"**
