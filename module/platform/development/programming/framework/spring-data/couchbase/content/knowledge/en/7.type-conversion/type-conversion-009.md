# Testing Bidirectional Mapping and Detecting Unconvertible Data

## 1. The Problem: Successful Writes Do Not Guarantee Readable Data

In the **SPRING_DATA_COUCHBASE** module, applications use Spring Data Couchbase to map Java entities to JSON documents, access them via repositories or `CouchbaseTemplate`, and run SQL++ queries. A completed `save` operation only tells you that the **write** path succeeded under the current configuration. It **does not prove** the data can be read back by every application version, from every query, or after schema changes.

For example, a domain type `SkuCode` written as a string:

```json
{
  "sku": "BOOK-2026-01",
  "status": "PAID",
  "amount_minor": 1999
}
```

Another application or historical document might contain:

```json
{
  "sku": { "value": "BOOK-2026-01" },
  "status": "REFUNDED",
  "amount_minor": "1999"
}
```

Both are valid JSON. Yet the current Java class may only accept `sku` as a string, `status` as an enum without `REFUNDED`, and `amount_minor` as a `long`. Reading the second document then risks failure, regardless of how smoothly writing the first document succeeded.

**Bidirectional mapping (round-trip) testing** must answer at least three questions:

1. **Does writing satisfy the JSON contract?** Are field names, JSON types, precision, discriminators, and units all right?
2. **Does reading restore accurate Java semantics?** Is any value, scale, subtype, time zone, immutability invariant, or essential metadata lost?
3. **Is data outside the new write path handled deliberately?** Legacy documents, missing/wrong-typed JSON, documents written by other SDKs, projections missing fields, and unknown enum/type alias versions.

The objective of this lesson is to design a testing pyramid from isolated converters up to integration tests, detect unconvertible data, isolate failures, and build schema compatibility strategies.

## 2. Understanding the Spring Data Couchbase Mapping Flow

`MappingCouchbaseConverter` and related components map between Java entities and `CouchbaseDocument`; Spring Data uses metadata from the mapping context and rules from `CouchbaseCustomConversions`.

```mermaid
flowchart LR
    A["Java Entity"] --> B["MappingCouchbaseConverter.write"]
    C["CustomConversions / metadata"] -.-> B
    B --> D["CouchbaseDocument"]
    D --> E["Couchbase JSON on server"]
    E --> F["CouchbaseDocument"]
    F --> G["MappingCouchbaseConverter.read"]
    C -.-> G
    G --> H["Java Entity"]
```

`CouchbaseDocument` is an intermediate representation; calling `write/read` directly is not a KV operation, creates no indexes, and does not verify CAS, TTL, or SQL++ query consistency. Likewise, reactive APIs change the I/O model without automatically enabling a converter to read a data type that the blocking path could not read.

### 2.1. What Error Boundaries Exist?

| Boundary | Typical Failure | How to Detect |
| --- | --- | --- |
| Domain → write converter | Wrong scale, enum code, null, or exception | Unit tests on converters and value objects |
| Write converter → `CouchbaseDocument` | Wrong field type, missing `@Field`, unregistered converter | Test `write` and inspect `export()` |
| `CouchbaseDocument` → server JSON | Different serializer or ID/TTL/CAS metadata | Read raw JSON via SDK after `save` |
| JSON → read converter | Type mismatch, unknown enum, unresolvable type hint | Read tests against old/malformed JSON fixtures |
| Read converter → domain | Constructor invariants, primitive defaults, validation | Compare domain objects after round-trip and test failure cases |
| SQL++ → projection | Missing `_class`, `@Id`, required fields | Test real queries/projections |
| Across multiple services | Different schema versions, SDKs, locales/time zones | Multi-reader/writer contract tests |

**Rule:** Diagnose errors boundary by boundary. Do not rush to patch a converter when the cause is a SQL++ projection dropping a field, or tweak a query when raw JSON was written with the wrong unit in the first place.

## 3. Round-Trips Have Two Directions and Multiple Levels of Equivalence

Let `E(x)` denote mapping a Java value to its stored representation and `D(j)` denote mapping JSON back to Java.

### 3.1. Java → JSON → Java

Typical expectation:

\[
D(E(x)) \equiv x
\]

The `≡` symbol represents **equivalence under the business contract**, not necessarily identical object references in memory. For instance:

- For `SkuCode`, both value objects must hold the same code.
- For `Money`, amount, currency, and scale must satisfy invariants.
- For `Instant` stored in milliseconds, if the system intentionally drops microseconds, round-trips only preserve **committed precision**.
- For `@Version` and CAS, post-`save` values carry updated metadata; never equate domain equality with full persistence-object equality in all contexts.

### 3.2. JSON → Java → JSON

Also verify:

\[
E(D(j)) \approx j
\]

The `≈` symbol permits **documented normalization**, such as upgrading an old enum code to a new stable code or adding `schema_version`. Without a deliberate normalization policy, reading and rewriting a JSON document might drop fields undeclared on the entity, alter timestamp formats, or strip type metadata; that constitutes data loss.

Byte-for-byte JSON string comparison is not required. Key order does not determine JSON object semantics; `_class` or framework metadata may vary across configurations. However, **JSON values and types defined by the contract must be preserved**.

### 3.3. "Readable" Differs from "Read Correctly"

If a Java entity declares `int quantity`, data lacking `quantity` might receive a default or fail depending on entity instantiation mechanics. A read that throws no exception **is not enough**: silently reading `quantity = 0` can be far more dangerous than failing fast when data was actually missing.

For money, timestamps, payment statuses, or transaction subtypes, results must be verified for **semantic correctness** and must never silently round or substitute arbitrary fallback states.

## 4. Building a Consistent Test Example

Suppose the system uses value object `SkuCode`, enum `OrderStatus`, and monetary amounts finalized in minor units.

### 4.1. Value Object with Invariants

```java
package com.example.orders;

public record SkuCode(String value) {
    public SkuCode {
        if (value == null ||
                !value.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
    }
}
```

Validation helps both on data ingestion and when reading historical documents or data from other SDKs. Never bypass validation just so a repository can return an object.

### 4.2. Business Enum

```java
package com.example.orders;

public enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED
}
```

In this example, the storage contract for `status` uses `"CREATED"`, `"PAID"`, or `"CANCELLED"`. If a newer writer emits `"REFUNDED"` unknown to an older reader, the reader needs a compatibility strategy or explicit failure rather than coercing it to `PAID`.

### 4.3. Persistence Entity

```java
package com.example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record OrderDocument(
    @Id String id,
    @Field("sku") SkuCode sku,
    @Field("status") OrderStatus status,
    @Field("amount_minor") long amountMinor,
    @Field("currency") String currency
) {}
```

Test sample data:

```java
OrderDocument sample = new OrderDocument(
    "order::1001",
    new SkuCode("BOOK-2026-01"),
    OrderStatus.PAID,
    1999L,
    "USD"
);
```

In this example, `1999` represents business-verified **minor units**; real systems must define scale by currency and transaction type.

## 5. Writing and Registering Bidirectional Converters

The goal is to store `SkuCode` as a JSON string instead of a nested `{"value":...}` object.

### 5.1. Writing Converter

```java
package com.example.orders;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class SkuCodeWritingConverter
        implements Converter<SkuCode, String> {

    @Override
    public String convert(SkuCode source) {
        return source.value();
    }
}
```

### 5.2. Reading Converter

```java
package com.example.orders;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class SkuCodeReadingConverter
        implements Converter<String, SkuCode> {

    @Override
    public SkuCode convert(String source) {
        return new SkuCode(source);
    }
}
```

### 5.3. Registering in the Active Configuration

For applications extending `AbstractCouchbaseConfiguration`, add to the active configuration class:

```java
import java.util.List;

@Override
protected void additionalConverters(List<Object> converters) {
    converters.add(new SkuCodeWritingConverter());
    converters.add(new SkuCodeReadingConverter());
}
```

This override belongs inside a **configuration class**, not a standalone Java file. If your application bootstraps differently, register converters via the corresponding `CouchbaseCustomConversions` and verify that the `MappingCouchbaseConverter` bean used by repositories/templates receives that configuration.

Adding `@ReadingConverter` / `@WritingConverter` specifies direction; **they do not mean the converter is auto-registered** merely because the class exists in source code. Isolated converter unit tests can pass while the Spring context does not use the converter at all.

### 5.4. Expected JSON

```json
{
  "_class": "com.example.orders.OrderDocument",
  "sku": "BOOK-2026-01",
  "status": "PAID",
  "amount_minor": 1999,
  "currency": "USD"
}
```

`_class` is the type hint under typical configuration; it may differ when using `@TypeAlias` or a custom type mapper. Document ID `order::1001` lives in the key, not necessarily as an `id` field in the body. Avoid brittle assertions on `_class` when a test only verifies the SKU converter; have separate tests for type alias contracts.

## 6. Test Layer 1 — Unit Testing Converter Logic

A unit test runnable without a Couchbase server:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SkuCodeConverterTest {

    private final SkuCodeWritingConverter writer =
        new SkuCodeWritingConverter();

    private final SkuCodeReadingConverter reader =
        new SkuCodeReadingConverter();

    @Test
    void roundTripValidSku() {
        SkuCode original = new SkuCode("BOOK-2026-01");

        String stored = writer.convert(original);
        SkuCode restored = reader.convert(stored);

        assertEquals("BOOK-2026-01", stored);
        assertEquals(original, restored);
    }

    @Test
    void rejectInvalidSku() {
        assertThrows(
            IllegalArgumentException.class,
            () -> reader.convert("book with spaces")
        );
    }
}
```

This unit test proves the **conversion function** and value object invariants; it does not prove Spring Data applies the converter to the `sku` field.

### 6.1. Test Invariants, Not Only Happy Paths

For `SkuCode`:

| Case | Expected Outcome |
| --- | --- |
| `BOOK-2026-01` | Written as string and read back as an equivalent value object. |
| `book-2026-01` | Rejected if the contract requires uppercase only. |
| Empty string | Rejected. |
| Whitespace or disallowed characters | Rejected. |
| String longer than 32 characters | Rejected. |
| `null` | Handled per null/required-field contract; never assume the reading converter is always invoked. |
| JSON object instead of string | New read path must have a compatibility policy or fail clearly. |

A solid test suite covers **boundary and invalid inputs**, not merely calling conversion on one well-formed SKU.

## 7. Test Layer 2 — In-Memory `MappingCouchbaseConverter.write/read`

Once converters are configured, use the **real bean from the Spring context** instead of manually instantiating a bare converter lacking mapping metadata.

Illustrative code inside a test method with `CouchbaseConverter` or `MappingCouchbaseConverter` injected:

```java
import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;

// converter: actual Spring Data Couchbase configured bean.
OrderDocument original = new OrderDocument(
    "order::1001",
    new SkuCode("BOOK-2026-01"),
    OrderStatus.PAID,
    1999L,
    "USD"
);

CouchbaseDocument document = new CouchbaseDocument();
converter.write(original, document);

System.out.println(document.export());
// Observe "sku" is a String, "amount_minor" is a number,
// "status" is a String, and field names match @Field.

OrderDocument restored =
    converter.read(OrderDocument.class, document);

assert restored.sku().equals(original.sku());
assert restored.status() == original.status();
assert restored.amountMinor() == original.amountMinor();
assert restored.currency().equals(original.currency());
```

This snippet is **illustrative** inside a test method; without bean injection and full imports it is not a standalone file. This mapping test **writes nothing to the server**. Depending on configuration, `@Id` metadata may be handled via separate document key/metadata; therefore, do not rely on ID equality in in-memory conversion tests as a substitute for KV integration tests.

### 7.1. What to Check in `CouchbaseDocument.export()`?

- `sku`: JSON string `"BOOK-2026-01"`, not `{"value":"BOOK-2026-01"}`.
- `status`: string `"PAID"`, matching the enum contract.
- `amount_minor`: JSON number `1999`, not string `"1999"`.
- `currency`: string `"USD"`.
- `@Field`: uses `amount_minor` instead of Java name `amountMinor`.
- `_class`: if written, alias/FQCN matching the type mapper configuration.

Avoid asserting against a long raw JSON string sensitive to field ordering. Better yet, assert **type and value per key** using version-appropriate APIs, or parse `export()` output into a JSON tree for semantic comparison.

### 7.2. Why Also Test Reading from Independent Fixtures?

If `write` and `read` share symmetric bugs, `read(write(x))` round-trips can still pass. For example:

- Writer multiplies money by 100 twice, reader divides by 100 twice: the object round-trips identically, yet stored JSON violates the contract.
- Writer emits `"paid"` and reader accepts `"paid"`, even though the cross-service contract specifies `"PAID"`.
- Writer emits a custom type hint understood by the reader, while another SDK does not understand the discriminator.

Therefore, tests must compare output JSON against an **independent expected fixture**, and also read an **independently authored JSON fixture** conforming to the agreed contract.

## 8. Test Layer 3 — Integration Testing Against Real Couchbase

In-memory mapping tests do not verify server/SDK behaviors:

- Whether the document key is assigned and retrieved via `@Id`.
- Whether data lands in the intended bucket, scope, and collection.
- Whether `save/findById` use the right converter and serializer.
- Whether CAS/`@Version` work under concurrent writes.
- Whether operational TTL/expiry policies are preserved.
- Whether SQL++ queries observe new data at the required consistency level.

Example inside an integration test with an injected repository:

```java
OrderDocument input = new OrderDocument(
    "order::test::1001",
    new SkuCode("BOOK-2026-01"),
    OrderStatus.PAID,
    1999L,
    "USD"
);

repository.save(input);

OrderDocument loaded = repository
    .findById("order::test::1001")
    .orElseThrow();

assert loaded.sku().equals(input.sku());
assert loaded.status() == input.status();
assert loaded.amountMinor() == input.amountMinor();
assert loaded.currency().equals(input.currency());
```

The test requires a repository declared for `OrderDocument`, a live test Couchbase connection, and an isolated collection/key namespace to avoid overwriting real documents. After `save`, **read the raw JSON with the SDK** or SQL++ to verify the body, rather than trusting only the re-converted Spring Data entity.

When verifying with SQL++ immediately after a KV write, consider **query consistency / index visibility**. A KV `get` and a secondary-index query can see updates at different times depending on consistency settings. Do not blame mapping just because an index query has not yet observed a freshly written document. For read-after-write query tests, pick appropriate consistency options and check `EXPLAIN` when needed.

### 8.1. Reactive Paths Must Verify Terminal Outcomes Too

With reactive repositories, the I/O pipeline uses `Mono`/`Flux`. Conversion behavior fundamentally follows the same JSON contract. However, a test that merely constructs a `Mono` without subscribing/verifying may never execute the operation.

In reactive tests, verify emitted items and completion/error signals (such as with `StepVerifier` when `reactor-test` is available). Never treat building a publisher as proof that a document was written.

## 9. Classifying Unconvertible Data by Root Cause

A document can fail at multiple layers. Classify clearly before choosing a fix:

| Error Category | Example JSON | Impact |
| --- | --- | --- |
| **Wrong JSON type** | `"amount_minor":"1999"` instead of number | `long` converter lacks a compatible path or data is misinterpreted. |
| **Invalid value** | `"sku":"bad sku!"` | Constructor/value object rejects it. |
| **Unknown enum** | `"status":"REFUNDED"` on older code | Cannot map to enum without a compatibility policy. |
| **Missing field** | No `currency` | Entity may receive null/default or fail instantiation. |
| **JSON null** | `"currency":null` | Distinct from `MISSING`; business validation must decide. |
| **Overflow** | Number exceeds `long` range | Precision loss or conversion failure. |
| **Lost decimals** | Monetary value passed through `double` | May read cleanly yet carry the wrong amount. |
| **Timestamp unit mismatch** | Epoch seconds read as milliseconds | No exception, yet off by decades. |
| **Unresolvable type hint** | `"_class":"old.pkg.Order"` | Cannot reconstruct expected class/subtype. |
| **Nested subtype missing discriminator** | `payment` interface without hint/`kind` | Cannot tell which subtype to instantiate. |
| **Legacy schema version** | `sku` object while new code expects string | Needs migration or compatible reader. |
| **Projection missing fields** | Selecting only `status` into full entity | Missing required fields. |

**Note:** not every failure throws an exception; some surface as wrong values while code keeps running. Testing must specifically guard against silent corruption: monetary units, time zones, scales, primitive defaults, or rounded types.

## 10. `MISSING`, `NULL`, and Required Fields

In JSON, a field can be present with `null` or completely absent:

```json
{
  "status": "PAID",
  "currency": null
}
```

```json
{
  "status": "PAID"
}
```

The first has `currency = NULL`, while the second has `currency IS MISSING` in SQL++. They differ at the data layer, yet both can become Java `null` without special handling.

For primitive `long amountMinor`, never assume a missing field always fails. Depending on entity instantiation, a default may be assigned or materialization may fail. Write tests asserting the **intended business behavior**.

### 10.1. Distinguishing Required, Optional, and Legacy Fields

| Field | Suggested Contract | When Missing/Invalid |
| --- | --- | --- |
| `sku` | Required, matches pattern | Reject or flag document for remediation. |
| `status` | Required, in supported enum/version set | Never arbitrarily coerce to a valid status. |
| `amount_minor` | Required, integer at expected scale | Reject on missing/overflow/unit mismatch. |
| `currency` | Required, supported code | Never default to `USD` without proof. |
| `note` | Optional | Null/missing allowed per contract. |
| `schema_version` | Required from new version onward | Route to defined V1 reader or report unsupported. |

Spring Data Couchbase typically omits `null` Java properties when writing under default rules; external SDKs or imports may write explicit JSON `null`. A reading converter is not guaranteed to be invoked with `null`, because null/missing handling also depends on mapping and constructors. Test both cases.

## 11. Testing Enums and Polymorphic Data

With `OrderStatus` containing `CREATED`, `PAID`, `CANCELLED`, a document containing:

```json
{ "status": "REFUNDED" }
```

may be unreadable by an older enum version. Three handling options:

1. **Fail fast:** suited for sensitive states like payment or fulfillment.
2. **Unknown state:** use an `UNKNOWN` enum or preserve the raw code if the domain tolerates unrecognized values, without coercing it to `PAID`.
3. **Compatible reader:** before writers emit new codes, deploy readers understanding both old and new codes, or store status as `String` in a persistence DTO and interpret in domain logic.

For polymorphic value objects:

```json
{
  "payment": {
    "_class": "wallet-payment",
    "provider": "PAY_WALLET",
    "transactionRef": "TX-42"
  }
}
```

If an entity declares an interface-typed property, `@TypeAlias("wallet-payment")` only enables reading when the mapping context **knows the subtype** and the type mapper uses aliases. Renaming packages or classes when legacy documents store FQCNs can break type hint resolution. Test fixtures containing **aliases, legacy FQCNs, and unknown types**.

Do not treat adding `@TypeAlias` as an automatic migration. When non-Java clients exist, a business discriminator `payment.kind` aids interoperability, though Spring Data does not automatically use `kind` to pick a Java subtype without explicit mapping logic.

## 12. Numeric Precision, Date/Time, and Business Values

### 12.1. Money

JSON:

```json
{
  "amount_minor": 1999,
  "currency": "USD",
  "minor_unit_scale": 2
}
```

If Java uses `long`, check range/overflow; if using `BigDecimal`, avoid passing through `double`. If JavaScript clients read integers above `2^53 - 1` into `Number` and write them back, values can be rounded.

A `BigDecimal` round-trip test should not use only `10.00`. Test `0.01`, negative refunds per business rules, very large numbers, many decimal places, varying scales, and verify both **numeric value** and **scale** when scale is part of the contract.

### 12.2. Date and Time

JSON may store timestamps as ISO-8601 strings or epoch milliseconds; align on **unit, time zone, and precision**:

```json
{
  "created_at_epoch_ms": 1735689600000,
  "delivery_date": "2025-01-03"
}
```

A reader expecting epoch milliseconds that receives epoch seconds can construct a valid `Instant` that is **off by decades**. Nor should `LocalDate` be treated as midnight UTC when only a calendar date is meant.

Test across UTC day boundaries, differing time zones, DST overlaps/gaps for local schedules, fractional seconds, and timestamps near the epoch. Do not merely assert that parsing throws no exception.

### 12.3. Codes with Leading Zeros

`"000123"` is a product or customer code, not the number 123. Once stored as a JSON number, formatting is lost and leading zeros cannot be reliably restored without a fixed-width rule. Tests must assert **exact string equality** in both directions.

## 13. Scanning Schema Violations with SQL++

Before migrating, SQL++ can locate documents violating the contract. Example collection `shop`.`sales`.`orders` storing orders:

### 13.1. Classifying Stored Field Types

```sql
SELECT META(o).id AS orderId,
       TYPE(o.sku) AS skuType,
       TYPE(o.status) AS statusType,
       TYPE(o.amount_minor) AS amountType,
       TYPE(o.currency) AS currencyType
FROM `shop`.`sales`.`orders` AS o
WHERE o.sku IS MISSING
   OR o.sku IS NULL
   OR TYPE(o.sku) != "string"
   OR o.status IS MISSING
   OR TYPE(o.status) != "string"
   OR o.amount_minor IS MISSING
   OR TYPE(o.amount_minor) != "number"
   OR o.currency IS MISSING
   OR TYPE(o.currency) != "string";
```

This is an **illustrative audit query**, not an exhaustive check for enum values, bounds, valid currency codes, or integer scale. Add rules matching your contract. SQL++ distinguishes `NULL` from `MISSING`; null comparisons follow specific semantics, so prefer explicit `IS NULL`/`IS MISSING`.

### 13.2. Finding Unknown Enums

```sql
SELECT META(o).id AS orderId,
       o.status
FROM `shop`.`sales`.`orders` AS o
WHERE o.status NOT IN [
  "CREATED", "PAID", "CANCELLED"
];
```

This finds values outside the list where comparable; for thorough auditing, combine with `IS MISSING`, `IS NULL`, and `TYPE(...)`. Do not assume `NOT IN` automatically treats missing or null states the way your report intends.

### 13.3. Counting Type Hints Before Migration

```sql
SELECT o._class AS storedType,
       COUNT(1) AS countDocuments
FROM `shop`.`sales`.`orders` AS o
GROUP BY o._class
ORDER BY countDocuments DESC;
```

If a collection holds multiple type hints from class/package refactors, audit both root and necessary nested fields. Documents from direct SDK writes may omit `_class`; that is not automatically an error if the SDK path's schema does not require Spring Data type hints.

### 13.4. Queries Do Not Replace Java Tests

SQL++ sees actual JSON types/values, yet knows nothing about constructor validation, Java enum mappings, custom converters, or business invariants. Conversely, Java tests do not automatically prove a query uses the right JSON field name or index. You need **both SQL++ audits and mapping tests**.

For large datasets, consider indexes supporting audit/production queries when workloads justify them and inspect `EXPLAIN`; never add indexes solely because a converter changed a field.

## 14. Separating Data Errors, Configuration Errors, and Query Errors

When `read` fails, causes generally fall into three categories:

### 14.1. Source Data Errors

- Missing properties or contract-violating JSON `null`.
- Unrecognized enum strings.
- Numeric strings instead of numbers; values overflowing `long`.
- Legacy nested objects where the new converter expects a scalar.
- Wrong timestamp units or unparseable formats.
- Legacy type hints or unregistered aliases.

Resolution: inspect raw JSON and producer source, then decide on migration, quarantine, or compatible readers.

### 14.2. Mapping Registration Errors

- `@ReadingConverter` exists but was not added to `CouchbaseCustomConversions`.
- Writing converter implemented without a corresponding reading converter.
- Repository/template uses a different mapping converter bean than the test.
- `@Field` renamed the field, yet test/query code still reads the old name.
- Mapping context does not know the `@TypeAlias` subtype.
- Overly broad custom converter causing unintended conversions.

Resolution: test `MappingCouchbaseConverter` from the **real Spring context**, inspecting `additionalConverters`, type aliases, and emitted JSON.

### 14.3. Query or Access-Path Errors

- SQL++ projection omits required fields or type hints.
- Query filters by Java property name instead of Couchbase JSON field name.
- Raw SDK writes bypass Spring Data conversion.
- Index query misses recent KV writes due to query consistency.
- Reactive publisher was never subscribed/verified.
- Repository targets the wrong collection or document ID key.

Resolution: compare direct KV get against SQL++ query results, checking raw result shape, collection, consistency, and converters on each path.

## 15. Useful Exceptions and Error Messages

Custom converters can throw `IllegalArgumentException` on invalid data; the mapping layer may wrap it in a conversion, instantiation, or persistence exception. **Avoid hard-coding a single exception class** across every version and access path unless backed by an explicit contract.

In unit tests of a custom converter, asserting the exact exception is appropriate:

```java
assertThrows(
    IllegalArgumentException.class,
    () -> new SkuCodeReadingConverter()
        .convert("invalid sku!")
);
```

In integration tests, prioritize verifying:

1. The read failure is clearly observable.
2. The cause or error category identifies the field, invalid value, and error type.
3. The application does not continue processing it as a valid order.
4. Logs/metrics record document ID, field name, schema version, and correlation ID where appropriate.
5. No personal data, secrets, card numbers, or full sensitive payloads are leaked into logs.

Distinguish **data contract violations** from infrastructure errors like timeouts, service unavailability, permissions, or query consistency. Never lump all exceptions into a single "corrupt data" branch that misleads retry/quarantine logic.

## 16. Strategies for Handling Unconvertible Data

When encountering a document that violates the contract, options include:

| Policy | When Appropriate | What to Avoid |
| --- | --- | --- |
| **Fail fast** | Financial records, fulfillment state, critical invariants | Ignoring errors and proceeding with dangerous defaults. |
| **Quarantine / flag errors** | Batch imports, ETL, data quality pipelines | Saving broken records without error reasons/tracking logs. |
| **Compatible reader** | V1/V2 migrations with known legacy shapes | Guessing via ambiguous heuristics that corrupt money/timestamps. |
| **Backfill / migration** | Large volume of documents with known legacy schema | Updating all of production without CAS, batching, or monitoring. |
| **Fallback preserving raw value** | New code produced by another service while data must be retained | Coercing unknown codes into an arbitrary valid enum. |
| **Reject at ingest** | When you control all producers | Assuming historical data needs no validation. |

Never "rescue" an unreadable payment record by setting `amount = 0`, `currency = USD`, or `status = PAID`. That fabricates data and corrupts financial reconciliation.

## 17. Designing Bidirectional-Compatible Migrations

Example V1 schema storing SKU as an object:

```json
{
  "sku": { "value": "BOOK-2026-01" },
  "status": "PAID",
  "amount": 19.99
}
```

V2 schema storing SKU as a string and amounts in minor units:

```json
{
  "schema_version": 2,
  "sku": "BOOK-2026-01",
  "status": "PAID",
  "amount_minor": 1999,
  "currency": "USD",
  "minor_unit_scale": 2
}
```

Required steps:

1. **Inventory live data:** V1/V2 counts, field names, JSON types, type hints, and missing data.
2. **Define V2 contract:** types, units, scales, allowed values, nullability, type aliases, and unknown-value handling.
3. **V1 and V2 read paths:** read by explicit version or verified shape, never inferring currency units purely from number magnitude.
4. **Unified V2 write path:** new services emit conforming JSON; other SDKs/ETLs are updated.
5. **Controlled backfill:** batching, idempotency, error metrics, audit logs, and CAS guards against concurrent updates when needed.
6. **Update SQL++/indexes:** prevent V2 queries from silently skipping V1 records.
7. **Verify old readers, new readers, and rollback:** deployment ordering before/after enabling new writers.
8. **Retire V1 compatibility:** only once remaining legacy data ratios and active clients are verified.

In the example above, V1 `amount = 19.99` may have passed through `double`. If precision was lost historically, migration **cannot always reconstruct the exact original amount**; reconcile against source invoices or authoritative systems. Never blindly run `Math.round(amount * 100)` across legacy records and declare them exact.

### 17.1. Schema Version Is Not CAS Version

The `schema_version` field is application-defined for selecting parsers/mappers. `@Version` in Spring Data Couchbase normally backs optimistic locking via server CAS. The two versions serve completely different purposes.

A migration reading V1 and writing V2 without checking CAS can overwrite concurrent updates. Use conditional writes, retries that re-evaluate current data, or appropriate transactions. Never treat custom converters as multi-document update coordinators.

### 17.2. TTL and Document Keys Must Be Preserved Deliberately

If a V1 record has an expiry/TTL, modifying the body or using a different write API can affect expiry depending on options/version. Document keys sit outside the JSON body and do not change automatically with `@Field`. During backfill, verify keys, TTL, CAS, type hints, metadata, and target collection routing.

## 18. Minimum Round-Trip Test Matrix

| Category | Input / Condition | Expectation |
| --- | --- | --- |
| Happy path | Valid SKU, valid enum, valid minor units | Java → JSON → Java preserves values. |
| JSON contract | `sku` string, `amount_minor` number | JSON has exact contract types and field names. |
| Invalid SKU | String violating pattern | Intentional error; no fake valid object created. |
| Unknown enum | `"status":"REFUNDED"` on old reader | Explicit compatibility policy or clear rejection. |
| Missing field | Missing `currency` | No arbitrary default supplied without basis. |
| JSON null | `currency: null` | Handled per nullability contract. |
| Wrong type | `amount_minor` as string | Type mismatch caught or handled by controlled compatible reader. |
| Overflow | Amount exceeding `long` | No silent rounding or overflow. |
| Money precision | Fractional digits, large numbers | Round-trips at specified unit/scale. |
| Epoch mismatch | Seconds vs. milliseconds | Tests catch timestamp shift even if parsing succeeds. |
| Root type hint | Recognized FQCN/alias | Correct class restored. |
| Nested subtype | Polymorphic object missing hint | Clear failure or explicit mapper handling. |
| Historical document | V1 object, V2 string | Version-aware reader/migration works. |
| Collection/map | `List<SkuCode>`, map with nested objects | No lost elements, nulls, or type mismatches. |
| Raw SDK document | External SDK writes body | Spring Data reads per documented contract. |
| SQL++ projection | Query returns subset of fields | Appropriate DTO used; no partial full-entity construction. |
| Concurrent update | Two writers with CAS | Conflict detected; no blind overwrite. |
| Reactive write/read | Publisher subscribed/verified | JSON and values match blocking path. |
| Rollback | Old reader reads new writer output | Compatibility plan exists or new writer stays gated. |

For property-level converters with `readNull`/`writeNull`, add tests distinguishing **fields holding `null`** from **`MISSING` fields**: null hooks do not mean the framework always invokes the converter for absent fields.

## 19. Automated Testing and Cross-Version Contract Checks

### 19.1. Golden JSON Fixtures

Store sample fixtures in your **application's test suite** (not as separate files in this lesson):

- A valid V1 document.
- A valid V2 document.
- A document with an old type alias.
- A document with missing and null fields.
- A document with wrong types or unknown enums.
- A document with boundary amounts/timestamps.

Fixtures must be authored/reviewed from an **independent contract**, not merely copied from the writer under test. If you only take JSON produced by the current writer, a matching bug in the reader can let tests pass while data remains wrong.

### 19.2. Property-Based Testing

When a converter handles a wide domain of inputs, property-based testing helps:

- Generate valid SKUs to verify `decode(encode(x)) == x`.
- Generate invalid strings to verify failure.
- Generate amounts across the `long` range and scale policies.
- Generate timestamps around DST transitions and UTC midnight.
- Generate multi-element nested collections and contract-allowed nulls.

For canonicalized values (uppercased codes, rescaled money), define an explicit **equivalence relation** so assertions do not fail falsely where Java `BigDecimal.equals` is scale-sensitive.

### 19.3. Writer-Reader Contract Tests

If service A writes and service B reads the same collection, test the full matrix:

| Writer | Reader | Goal |
| --- | --- | --- |
| V1 | V1 | No regression to current behavior. |
| V1 | V2 | New reader handles legacy data. |
| V2 | V2 | New data flow conforms to contract. |
| V2 | V1 | Verify rollback safety or rollout gating policy. |
| Non-Spring SDK | V2 | Raw JSON matches contract and maps accurately to entities/domain. |

When a V2 writer introduces new enums or type aliases unknown to V1 readers, you may need to **deploy compatible readers first**. Cross-version tests uncover issues missed by isolated single-service unit tests.

## 20. Impact on SQL++, Indexes, and Consistency

`MappingCouchbaseConverter` does not create indexes or rewrite SQL++ predicates when a field changes type or name. If `sku` moves from object `sku.value` to scalar `sku`, old queries must be updated:

```sql
-- V1:
SELECT META(o).id AS orderId
FROM `shop`.`sales`.`orders` AS o
WHERE o.sku.value = "BOOK-2026-01";

-- V2:
SELECT META(o).id AS orderId
FROM `shop`.`sales`.`orders` AS o
WHERE o.sku = "BOOK-2026-01";
```

With mixed V1/V2 data, a query targeting only the V2 path can skip legacy documents. Plan the transition window and query/backfill strategy.

An illustrative index for the V2 contract:

```sql
CREATE INDEX ix_orders_sku_status
ON `shop`.`sales`.`orders`(sku, status);
```

Evaluate indexes based on real workloads, cardinality, and `EXPLAIN`; never add indexes simply because a custom converter changed a field.

For queries immediately following `save`, verify query consistency before treating missing results as a mapping bug. KV reads by document ID and GSI queries have different visibility guarantees; functional tests must select the consistency level appropriate to their assertions.

## 21. Practical Debugging Workflow

When discovering an unreadable document, follow these steps:

1. **Locate the exact document:** collection and document ID; distinguish KV not-found from conversion failure.
2. **Read the raw body:** via SDK or SQL++; inspect actual types of `sku`, `status`, `amount_minor`, `currency`, `_class`.
3. **Identify schema/version and producer:** which version, SDK, or import wrote the document?
4. **Inspect mapping metadata:** `@Field`, `@Id`, `@TypeAlias`, record constructor, property types.
5. **Inspect converter registration:** are both directions registered in `CouchbaseCustomConversions`? Which bean do templates/repositories actually use?
6. **Run in-memory `write/read`:** build a fixture matching the raw JSON and isolate the exception.
7. **Compare against the JSON contract:** pinpoint whether mismatch is field/type/value/precision/type hint or projection.
8. **Decide remediation:** reject, quarantine, compatible reader, or controlled migration.
9. **Verify production path:** queries/indexes/consistency, reactive subscriptions, CAS/TTL, and monitoring.
10. **Add regression tests:** golden fixture + edge failure case so it never recurs.

### 21.1. Symptom and Cause Matrix

| Symptom | Suspects | First Check |
| --- | --- | --- |
| Writer test passes, reader test fails | Missing reading converter or output mismatches expected type | Raw JSON and custom conversions |
| Mapping test passes, repository read fails | Different bean config, ID metadata, old server data | Context wiring and raw JSON |
| SDK reads JSON fine, Spring Data fails | Incompatible type/constructor contract | Property types and exception cause |
| Enum fails on read | Unknown code or casing mismatch | Raw `status` value |
| Read succeeds, wrong amount | Wrong scale, double rounding, overflow | Source calculation and JSON number |
| Some documents fail after refactor | Legacy `_class` FQCN, alias unknown to context | Count type hints |
| Null turns into default | Constructor/primitive mapping | Null/`MISSING` fixtures |
| SQL++ misses freshly written document | Query consistency/index or wrong predicate | KV get, raw JSON, `EXPLAIN` |
| Query projection fails to build subtype | Missing discriminator/fields | Shape of `SELECT` output |
| Another SDK writes wrong format | Bypasses Spring Data converters | Multi-client contract tests |
| Errors spike after migration | Mixed V1/V2, concurrent update races | `schemaVersion`, CAS, audit logs |
| Reactive test appears to pass with no data | Publisher never verified/subscribed | Completion signal and KV read |

## 22. Practice Exercises

### Exercise 1 — Bidirectional Converters

Build `SkuCode`, both converters, and `OrderDocument` from the examples. Write unit tests verifying `SkuCode("BOOK-2026-01")` converts to a string. Test empty strings and invalid patterns and verify failure. Do not start Couchbase for this exercise.

### Exercise 2 — Testing Mapping in the Spring Context

Register converters via `additionalConverters`. Obtain the `MappingCouchbaseConverter` bean from the Spring context and invoke `write/read` on an entity. Inspect the JSON from `CouchbaseDocument.export()` and verify field types/names; compare `OrderStatus` and `amountMinor` after reading.

### Exercise 3 — Intentionally Creating Unconvertible Data

Prepare JSON bodies with: legacy `sku` object, unknown enum `REFUNDED`, string `amount_minor`, missing `currency`, and `currency:null`. Read each fixture, record results/exceptions, and classify whether the cause is data, converter, or constructor. Define a policy for each failure.

### Exercise 4 — Repository and SDK Integration Tests

In a test collection, save via repository and read raw JSON via the SDK. Then write a raw V2 document via the SDK and read it back via the repository. Verify the document ID and handle query consistency if using SQL++ immediately after writes.

### Exercise 5 — V1/V2 Migration

Create a dataset containing V1 and V2 documents and write queries classifying them by `sku`, `amount_minor`, and `schema_version`. Design a compatible reader, CAS-guarded backfill, and logging for unrecoverable records. Run the V1/V2 contract matrix and verify rollback.

### Self-Check Questions

1. Why does a successful `save` not prove data can be read back?
2. Why must JSON output be compared against independent fixtures beyond `read(write(x))`?
3. How do `MappingCouchbaseConverter.write/read` differ from `repository.save/findById`?
4. Why does an isolated converter unit test not prove Spring registered the converter?
5. How does a JSON `MISSING` field differ from `NULL`?
6. Why can a primitive `long` conceal a missing field?
7. Why should an unknown enum never be coerced automatically into `PAID`?
8. When is `@TypeAlias` insufficient to read documents storing legacy FQCNs?
9. What can happen to subtype instantiation when a projection omits `_class`?
10. When can `BigDecimal` read back numerically equal yet return `false` for `equals`?
11. Why can epoch seconds be parsed into a wrong `Instant` without throwing an error?
12. If a non-Java SDK writes the wrong `sku` shape, should you patch the converter or align the producer contract?
13. Why is a GSI query missing a newly written KV record not necessarily a conversion bug?
14. What two distinct problems do `schema_version` and CAS solve?
15. When should invalid data be quarantined instead of forcing Java object creation?
16. How can a migration loop accidentally break TTL/metadata if the wrong write API is chosen?
17. When using reactive repositories, which signals must tests verify?
18. Why are negative tests just as important as valid-data round-trips?

## 23. References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): mapping Java entities, metadata, type hints, and JSON values.
- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): registering converters and distinguishing read/write directions.
- [Spring Data Couchbase — MappingCouchbaseConverter API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/convert/MappingCouchbaseConverter.html): `read/write` and mapping APIs.
- [Spring Data Couchbase — CouchbaseDocument API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/CouchbaseDocument.html): intermediate representation and `export()`.
- [Spring Data Commons — Object Mapping](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): entity instantiation, metadata, and constructors.
- [Couchbase Server — SQL++ Data Types](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datatypes.html): numbers, strings, `NULL`, and `MISSING`.
- [Couchbase Server — SQL++ Type Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/typefun.html): `TYPE()`.
- [Couchbase Java SDK — JSON Modelling](https://docs.couchbase.com/java-sdk/current/howtos/json.html): JSON serialization and SDK interaction.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): verifying publishers with `StepVerifier` in reactive tests.

> **Conclusion:** Testing type conversion does not stop at `read(write(x))` returning a Java object. You must verify **JSON types, business semantics, historical/invalid data, real access paths, and cross-version readers**. Precision loss or silent defaults are often far more dangerous than explicit exceptions; catch them early with independent fixtures, negative tests, and inspecting live data on the server.
