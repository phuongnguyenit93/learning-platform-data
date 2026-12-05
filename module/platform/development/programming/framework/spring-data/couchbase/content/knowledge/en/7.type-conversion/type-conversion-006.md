# Distinguishing Single-Field Conversion from Whole-Document Restructuring

## 1. Problem Statement

In the **SPRING_DATA_COUCHBASE** module, the access layer persists Java entities into JSON documents, operable via repositories, `CouchbaseTemplate`, or reactive APIs, and searchable via SQL++. When new requirements emerge, teams often ask: "Can we write a custom converter to transform the stored data?". Before writing code, you must determine the **scope of change**.

There are two fundamentally different problems:

- **Single-value/field conversion**: keeps the document structure and field names intact, changing only how a property's value is represented. For instance, Java `SkuCode` is stored as a JSON string.
- **Whole-document representation change**: redistributes data across multiple fields, changes nesting/flattening, adds a discriminator/schema version, changes the document key, or even splits one document into several. These must be treated as schema and data-access-path changes.

A converter handling `Money → String` can change the `total` field from an object to a string, but it **does not automatically split `total` into two top-level fields `total_minor` and `currency`**. That is why value conversion must be distinguished from document transformation.

After this lesson, you will be able to:

1. Distinguish **type-based conversion**, **property-based conversion**, and **document-level mapping**.
2. Choose `Converter<S,T>` / `CouchbaseCustomConversions` when changing the representation of a value type.
3. Choose `PropertyValueConverter` when only one specific property has custom read/write rules, in supported Spring Data Couchbase versions.
4. Choose persistence DTOs + mappers or controlled restructuring workflows when changing the whole document schema.
5. Evaluate the impact of changes on `@Id`, `@Version`/CAS, TTL, `_class`, SQL++, indexes, transactions, and reactive/SDK clients.
6. Design migrations and round-trip tests without unintentionally corrupting legacy data.

## 2. Understanding the Three Conversion Levels

| Change Level | Unit Affected | Typical Mechanism | Example |
| --- | --- | --- | --- |
| **Type-based** | Every property matching a source/target type pair in the mapping pipeline | `@WritingConverter`, `@ReadingConverter`, `CouchbaseCustomConversions` | Every `SkuCode` is written as a JSON string |
| **Property-based** | One specifically declared/registered property | `PropertyValueConverter`, `@ValueConverter`, or property conversion registration depending on version | Only `Customer.secretCode` is encrypted/transformed with a custom rule |
| **Document-level** | Multi-field structure, metadata, and document contract | Persistence DTO + mapper, controlled lifecycle, or root mapping mechanism if supported; with raw SDK, handle relevant parts manually | `total.amountMinor` + `total.currency` become `total_minor` + `currency` |

**Naming warning:** "Single-field conversion" does not mean using a `Converter<A,B>` affects **only one single property**. A converter registered by **type** can affect every matching field, collection element, or nested object. If you want to target only one property, you need a property-based mechanism or a dedicated persistence model/mapper.

### 2.1. Overall Decision Flow

```mermaid
flowchart TD
    A["Domain object"] --> B{"Change document structure?"}
    B -->|"No"| C{"Same rule for every property of same type?"}
    C -->|"Yes"| D["Type-based Converter + CustomConversions"]
    C -->|"No"| E["PropertyValueConverter or dedicated DTO field"]
    B -->|"Yes"| F["Persistence DTO + mapping / migration"]
    D --> G["MappingCouchbaseConverter"]
    E --> G
    F --> G
    G --> H["CouchbaseDocument → JSON in Couchbase"]
```

`MappingCouchbaseConverter` handles mapping between entities and `CouchbaseDocument`. `CouchbaseCustomConversions` supplies type-based conversions and offers property-based converter registration in supported versions. `CouchbaseDocument` is an intermediate representation; it is not an SDK operation, and converter `write` is not `repository.save`.

## 3. Starting Example: How Is an Order Stored?

Suppose the domain model is:

```java
public record Money(long amountMinor, String currency) {
    public Money {
        if (currency == null || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency");
        }
    }
}

public record SkuCode(String value) {
    public SkuCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
    }
}

public record Order(
    String id,
    SkuCode sku,
    Money total,
    String note
) {}
```

Note that `amountMinor` means the count of the **smallest currency unit** according to each currency's rules. Never assume every currency has 100 minor units per major unit; scale and rounding rules need an explicit contract.

The persistence layer can begin with a mapped entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record OrderDocument(
    @Id String id,
    @Field SkuCode sku,
    @Field Money total,
    @Field String note
) {}
```

If default mapping treats `SkuCode` and `Money` as nested objects, an illustrative JSON body is:

```json
{
  "_class": "com.example.orders.OrderDocument",
  "sku": { "value": "BOOK-01" },
  "total": {
    "amountMinor": 155000,
    "currency": "VND"
  },
  "note": "Deliver during business hours"
}
```

`_class` in the example is the type hint under typical configuration, while the document key `order::42` sits outside the body. Real JSON may include nested type hints or aliases depending on mapping context/configuration, so inspect `CouchbaseDocument.export()` in your application.

Now consider three different requirements:

1. "Every `SkuCode` must be stored as a string" → **type-based**.
2. "Only the `legacySku` property must use a special format; the remaining `sku` stays unchanged" → **property-based**.
3. "Split `total` into `total_minor` and `currency` at the same level as `sku`, and add `schema_version`" → **document-level**.

Each requirement calls for a different extension point.

## 4. Level 1 — Type-Based Conversion of a Single Value

A `SkuCode` value object can be mapped to a string using two converters:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class SkuWriteConverter
        implements Converter<SkuCode, String> {

    @Override
    public String convert(SkuCode source) {
        return source.value();
    }
}

@ReadingConverter
public final class SkuReadConverter
        implements Converter<String, SkuCode> {

    @Override
    public SkuCode convert(String source) {
        return new SkuCode(source);
    }
}
```

Register them explicitly in a configuration extending `AbstractCouchbaseConfiguration`:

```java
@Override
protected void additionalConverters(List<Object> converters) {
    converters.add(new SkuWriteConverter());
    converters.add(new SkuReadConverter());
}
```

This override belongs **inside the configuration class**; import `java.util.List` and verify that the configuration is active in the Spring context. Declaring the two classes alone is not enough for the mapping converter to discover them automatically.

After registration and verification, the desired JSON is:

```json
{
  "sku": "BOOK-01",
  "total": {
    "amountMinor": 155000,
    "currency": "VND"
  },
  "note": "Deliver during business hours"
}
```

### 4.1. What Changes and What Stays the Same

**Changes:** the JSON type of the `sku` **value** changes from object to string.

**Unchanged by `SkuCode → String`:** field name `sku`, field `total`, field `note`, ID, TTL, CAS, or the overall structure of the document. Those continue to be governed by mapping, the entity, and the access API.

**Impact scope:** the converter applies based on the type pair, so other `SkuCode` properties—even on other entities—can also change representation. This is still "single-value conversion", but **not necessarily single-field**.

### 4.2. Why Avoid Overly Broad Converters?

A `Converter<String, String>` written solely to normalize `note` can affect numerous other strings, such as customer codes, addresses, URLs, or secrets. A `Converter<String, Long>` risks stripping leading zeros from identifiers. Having simple storage types on both ends also creates directional ambiguity; always consider `@ReadingConverter`/`@WritingConverter` and narrow source/target types.

**Selection rule:** if a rule holds for **every value of a domain type**, a type-based converter fits. If it holds for **only one property**, switch to a property-based mechanism.

## 5. Level 2 — Property-Based Conversion for a Specific Field

Spring Data provides the `PropertyValueConverter<DV,SV,C>` interface to convert the value of a selected property in **both directions**. Unlike a type-based converter, it also receives a conversion context bound to the property; beyond `read` and `write`, it includes `readNull`/`writeNull` hooks.

Modern versions of Spring Data Couchbase provide `CouchbaseConversionContext` and `CouchbasePropertyValueConverterFactory`; `CouchbaseCustomConversions.CouchbaseConverterConfigurationAdapter` exposes `configurePropertyConversions(...)` and `setPropertyValueConversions(...)` extension points.

This mechanism is meant for **fields with individual rules**; do not use it as an invisible way to restructure multiple unrelated properties.

### 5.1. Example: Only One Property Needs a Prefixed Storage Code

Suppose Java uses `ReferenceCode` on two properties:

- `normalCode` must be stored verbatim.
- `externalCode` must be stored with prefix `EXT:` for compatibility with an external system.

Using a type-based `ReferenceCode → String` that adds the prefix would alter both properties. Instead, define a property converter:

```java
public record ReferenceCode(String value) {
    public ReferenceCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid reference code");
        }
    }
}
```

```java
import org.springframework.data.convert.PropertyValueConverter;
import org.springframework.data.couchbase.core.convert.CouchbaseConversionContext;

public final class ExternalReferenceConverter
        implements PropertyValueConverter<
            ReferenceCode, String, CouchbaseConversionContext> {

    @Override
    public ReferenceCode read(
            String stored, CouchbaseConversionContext context) {
        if (!stored.startsWith("EXT:")) {
            throw new IllegalArgumentException("Missing EXT prefix");
        }
        return new ReferenceCode(stored.substring(4));
    }

    @Override
    public String write(
            ReferenceCode value, CouchbaseConversionContext context) {
        return "EXT:" + value.value();
    }
}
```

Example using the `@ValueConverter` annotation on the field needing the custom rule:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.convert.ValueConverter;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class ReferenceDocument {
    @Id
    private String id;

    @Field
    private ReferenceCode normalCode;

    @Field("external_code")
    @ValueConverter(ExternalReferenceConverter.class)
    private ReferenceCode externalCode;

    // Constructor and getters/setters for entity mapping.
}
```

Here, the class snippet illustrates field configuration; add constructors/accessors as needed for your entity model. When the mapping version enables property converter support and the converter factory recognizes `@ValueConverter`, `externalCode` applies the prefixed conversion while `normalCode` continues following default rules or another registered type converter.

Because `normalCode` is a value object, if you want it stored as scalar `"ABC-42"`, you still need a rule for it (such as a non-prefixing type-based converter or another property converter). Do not infer from `@ValueConverter` on `externalCode` that the framework automatically knows how to handle every other `ReferenceCode` property.

### 5.2. Simulated Output

Given both Java codes equal to `"ABC-42"`, the desired document when **both properties are properly configured** can be:

```json
{
  "normalCode": "ABC-42",
  "external_code": "EXT:ABC-42"
}
```

Results are only trustworthy after verifying against your exact Spring Data Couchbase version and conversion configuration. `@ValueConverter` is a Spring Data Commons annotation, while annotation discovery and converter instantiation depend on the store's factory/configuration.

### 5.3. Conversion Context and Null Handling

`PropertyValueConverter` can inspect property metadata via `CouchbaseConversionContext`. However, using the context to mutate sibling fields or document-level metadata creates hard-to-control coupling; multi-field operations belong in a document mapper.

Unlike a plain `Converter<S,T>`, a property converter provides `readNull`/`writeNull` hooks. That **does not mean every `MISSING` field is automatically passed to the converter as null**: whether a property exists in JSON and how the entity is materialized also depend on the mapping pipeline. Test `MISSING`, JSON `null`, and actual values separately.

### 5.4. When to Register Programmatically?

In addition to annotations, property conversions can be configured via `CouchbaseCustomConversions.create(adapter -> adapter.configurePropertyConversions(...))`. This API allows registering converters by property path, though exact method signatures can vary across Spring Data branches. Use it only after checking the API documentation for your project's version and wiring the resulting custom conversions bean into the mapping converter actually used by repositories/templates.

The benefit of programmatic registration is centralizing conversion rules without forcing domain classes to depend on store annotations, at the cost of more complex setup. For simple rules, a persistence DTO with a string property is also a clean option.

## 6. Level 3 — Changing the Representation of the **Entire Document**

Suppose the business wants to migrate from schema V1:

```json
{
  "sku": "BOOK-01",
  "total": {
    "amountMinor": 155000,
    "currency": "VND"
  },
  "note": "Deliver during business hours"
}
```

to schema V2:

```json
{
  "schema_version": 2,
  "sku": "BOOK-01",
  "total_minor": 155000,
  "currency": "VND",
  "note": "Deliver during business hours"
}
```

This change is not merely "the type of `total`". Two fields `total_minor` and `currency` are created at the root level; the `total` field is removed; `schema_version` is added. A `Converter<Money,String>` or `Converter<Money,Long>` cannot distribute values across **two related fields**.

This is a **document-level transformation** that must be modeled as a schema change, with versioning, migration, and updates to query/index paths.

### 6.1. Safe Approach: Persistence DTO + Explicit Mapper

Create a persistence entity matching the new storage structure:

```java
package com.example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record OrderRecordV2(
    @Id String id,
    @Field("schema_version") int schemaVersion,
    @Field("sku") String sku,
    @Field("total_minor") long totalMinor,
    @Field("currency") String currency,
    @Field("note") String note
) {}
```

Define a mapper from the domain model `Order` to the persistence DTO:

```java
public final class OrderRecordMapper {
    private OrderRecordMapper() {}

    public static OrderRecordV2 toRecord(Order source) {
        return new OrderRecordV2(
            source.id(),
            2,
            source.sku().value(),
            source.total().amountMinor(),
            source.total().currency(),
            source.note()
        );
    }

    public static Order toDomain(OrderRecordV2 source) {
        if (source.schemaVersion() != 2) {
            throw new IllegalArgumentException(
                "Unsupported schema version: " + source.schemaVersion());
        }
        return new Order(
            source.id(),
            new SkuCode(source.sku()),
            new Money(source.totalMinor(), source.currency()),
            source.note()
        );
    }
}
```

The service/repository adapter invokes `OrderRecordMapper.toRecord(order)` before calling the `OrderRecordV2` repository, and `toDomain(record)` after reading. Unlike a global converter, this mapper makes the **layout and relationship of multiple fields** explicit.

**Note:** `schemaVersion` is an application-managed data version, **distinct from** Couchbase's `@Version`/CAS used for optimistic locking. Never use CAS as a schema version.

### 6.2. Benefits and Costs of a Persistence DTO

Benefits:

- Document structure, field names, currency units, and schema version are all explicit in code.
- Keeps the domain model independent of storage formats and persistence annotations.
- Easy to write separate V1/V2 mappers and test migrations and rollbacks.
- Repositories/templates continue managing standard entity persistence metadata.

Costs:

- Must maintain bidirectional mappers and verify every field.
- When the domain model changes, the mapper must be updated accordingly.
- Requires testing both domain ↔ DTO and DTO ↔ Couchbase JSON mappings.

For complex restructurings or schemas shared with non-Java clients, this cost is usually well worth the explicit contract.

## 7. Can a Custom Converter Be Used for an Entire Entity?

Spring Data Couchbase documentation allows converters to emit **simple types, maps/lists, or `CouchbaseDocument`/`CouchbaseList`** compatible with its translation mechanism. That opens the door for structured conversions when genuinely needed. However, **do not assume that merely registering `Converter<Order, JsonObject>` makes the repository apply it as a root serializer while preserving all Spring Data metadata**.

When transforming an entire entity, verify the following:

1. Is the converter invoked for the root entity, or only when mapping a nested value?
2. Are `@Id`, key generation, `@Version`/CAS, and expiry/TTL rules still applied properly?
3. Are `_class` or `@TypeAlias` type hints written/read adequately to reconstruct subtypes?
4. Do lifecycle callbacks/events, auditing, dirty checks, and optimistic locking still behave as expected?
5. Are both new and legacy fields mapped bidirectionally and queried/indexed accurately?
6. Is there a compatible read path for documents not yet migrated?

For multi-field structural changes, **persistence DTO + mapper** is usually the more transparent choice. Root custom converters should only be used when you fully understand and have verified the contract of your current framework version.

### 7.1. Why Not Manipulate `CouchbaseDocument` Directly Everywhere?

`CouchbaseDocument` is an intermediate structure holding body fields and metadata, not merely a `Map<String,Object>`. Adjusting a field with a converter does not mean you can freely alter ID/CAS/expiry or serialize arbitrarily. With `CouchbaseTemplate` and repositories, the metadata layer also participates when persisting documents on the server.

Using SDK `JsonObject` directly gives you complete control over building JSON, but in return **you are responsible for** generating document keys, selecting collections, TTL/CAS rules, validation, schema versioning, handling duplicates, and read/write compatibility. Spring Data annotations on entities do not automatically apply when calling the raw SDK directly.

## 8. Boundary Between Document Body and Couchbase Metadata

| Information | Typical Location | Managed By |
| --- | --- | --- |
| `sku`, `total_minor`, `currency` | JSON body | Entity mapping, converters, and business schema. |
| `schema_version` | JSON body | Application-defined schema version. |
| `_class` | JSON body when type mapper is active | Spring Data type mapping / alias. |
| Document key | Collection metadata/identifier | `@Id` and KV/template/repository operations. |
| CAS | Server metadata | Couchbase and `@Version` when using optimistic locking. |
| Expiry/TTL | Server metadata | Couchbase, `@Document`/operation options. |
| Bucket, scope, collection | Storage location | Configuration and access API. |
| SQL++ index | Cluster index structure | Query design and operations, not created by converters. |

If you only change one property's type, there is normally no reason to change the document key, collection, TTL, or CAS. If you restructure the whole document, explicitly decide what stays the same and what changes, and **never mix body conversion with metadata without understanding the consequences**.

For example, writing a V2 document with raw SDK `upsert` does not automatically apply the same CAS/TTL policies as `repository.save`. By contrast, mapping to V2 and saving via a repository still lets Spring Data manage metadata per configuration.

## 9. Impact on SQL++ Queries and Indexes

Suppose bucket `shop`, scope `sales`, and collection `orders` contain legacy data.

### 9.1. Before the Schema Change

```sql
SELECT META(o).id AS orderId,
       o.total.amountMinor AS amountMinor,
       o.total.currency AS currency
FROM `shop`.`sales`.`orders` AS o
WHERE o.total.currency = "VND"
  AND o.total.amountMinor >= 100000;
```

Illustrative index for schema V1:

```sql
CREATE INDEX ix_orders_total_v1
ON `shop`.`sales`.`orders`(
    total.currency,
    total.amountMinor
);
```

### 9.2. After the Schema Change

```sql
SELECT META(o).id AS orderId,
       o.total_minor AS amountMinor,
       o.currency AS currency
FROM `shop`.`sales`.`orders` AS o
WHERE o.currency = "VND"
  AND o.total_minor >= 100000;
```

Illustrative index for schema V2:

```sql
CREATE INDEX ix_orders_total_v2
ON `shop`.`sales`.`orders`(
    currency,
    total_minor
);
```

SQL++ queries see **actual JSON fields and values**. They do not know that Java `Money` has an `amountMinor` field. When changing from a nested object to flat fields, every query, index, projection, ETL job, and dashboard may need updating.

### 9.3. Detecting Mixed-Schema Documents

```sql
SELECT META(o).id AS orderId,
       TYPE(o.total) AS oldTotalType,
       TYPE(o.total_minor) AS newAmountType,
       o.schema_version AS schemaVersion
FROM `shop`.`sales`.`orders` AS o
WHERE o.schema_version IS MISSING
   OR o.schema_version != 2;
```

This condition is a starting point for spotting **documents that need review**. Adjust it if valid documents omit `schema_version` or use a different data type. `MISSING` differs from JSON `null`; metadata `META(o).id` is queried from Couchbase rather than a body property named `id`.

If a collection holds both V1 and V2 documents, pure V2 queries will skip or return incomplete V1 records. Use a `schemaVersion`-aware compatible read path or migrate data before retiring old queries; avoid writing endlessly complex predicates just to hide an unfinished schema change.

## 10. Can Property-Level Conversion Cause a Schema Change?

Yes. "Converting one field" does not automatically mean the change is harmless. For example, `sku` was previously an object:

```json
{ "sku": { "value": "BOOK-01" } }
```

After a converter writes it as a string:

```json
{ "sku": "BOOK-01" }
```

The field name did not change, yet **the JSON type and query path** changed. The old query `WHERE sku.value = "BOOK-01"` and an index on `sku.value` no longer fit. Other SDK clients may also expect the old object.

Comparing impact levels:

| Change | Typical Impact | Example |
| --- | --- | --- |
| Normalizing value while keeping JSON type | Value contract changes; equality queries may shift | `"abc"` → `"ABC"` |
| Changing a field's JSON type | Converter, SQL++, indexes, clients need updates | Object `sku` → string `sku` |
| Renaming a field | Queries, indexes, DTOs/projections need updates | `customerName` → `customer_name` |
| Changing nesting/flattening across fields | Broader mapper/schema version and migration | `total.amountMinor` → `total_minor` |
| Changing document key or collection | Affects access paths, uniqueness, relations, and ops | `order::42` → `tenant::7::order::42` |
| Changing TTL/CAS policy | Affects data lifetime and concurrency | New writes do not preserve prior expiry |

Evaluate **data impact**, not just the size of the converter class.

## 11. Null, Missing, and Default Values

A field has three distinct JSON states:

```json
{"note": "Deliver during business hours"}
```

```json
{"note": null}
```

```json
{}
```

In SQL++, these correspond to string, `NULL`, and `MISSING`. Spring Data Couchbase typically skips `null` Java properties when writing entities under default mapping; documents written via SDK/imports may contain explicit `null`.

With `PropertyValueConverter`, the interface provides `readNull`/`writeNull`, but **it does not automatically guarantee `MISSING` fields are routed through those hooks like JSON `null`**. With a DTO mapper, the author must decide defaults and migration rules for both `null` and `missing`.

**Case requiring care:** when changing `Money total` into `total_minor` and `currency`, an old document missing `total.currency` should not silently default to `"VND"` if the data source can contain multiple currencies. Missing values with business significance must be audited or migrated in a controlled manner.

## 12. Migrating When Restructuring the Whole Document

A major schema change needs a clear roadmap. Recommended steps:

1. **Audit live data.** Count V1/V2 documents, `total` types, missing fields, invalid currency values, and active readers on the collection.
2. **Finalize the V2 contract.** Define `schema_version`, field names, currency units, required/nullable fields, type hints, document keys, and TTL policy.
3. **Deploy a compatible reader.** Support reading V1 and V2 via separate mappers. Readers should fail clearly on unknown versions rather than guessing monetary values.
4. **Deploy the V2 writer.** Write new records via V2 DTOs; ensure other producers (SDK/raw imports/non-Java services) follow the same schema.
5. **Run idempotent backfills.** Migrate V1 documents in batches, logging errors, retrying safely, and protecting concurrent updates with CAS or appropriate transactions.
6. **Update queries and indexes.** Create V2 indexes before cutting over old read paths if volume demands; measure `EXPLAIN` and latency.
7. **Monitor in production.** Track remaining V1 document ratio, read errors, and timeouts, and reconcile monetary totals before/after.
8. **Retire legacy paths on schedule.** Remove V1 readers/indexes only after all clients and rollback plans are ready.

**Especially important:** `@Version` uses CAS for optimistic locking, whereas `schema_version` distinguishes JSON payload shapes. These two versions are independent.

### 12.1. Conversion and Atomicity

If data remains in **one document** in the same collection using an appropriate KV update operation, writing the V2 body can be atomic at the document level. If migrating data across **multiple documents or collections**, business consistency becomes more complex and may require transactions, idempotency, or other synchronization strategies. Never assume a custom converter creates transactions automatically.

Under concurrent updates, reading V1, transforming to V2, and writing back without checking CAS can overwrite a concurrent change. Use APIs supporting optimistic locking/versioning or SDK concurrency controls depending on the access path.

## 13. Testing at the Right Conversion Scope

### 13.1. Testing Property/Value Conversion

When converting `SkuCode` to a string:

- Test `SkuCode → String` and `String → SkuCode` converters.
- Use the actually configured `MappingCouchbaseConverter` bean for `write/read`.
- Inspect `CouchbaseDocument.export()`: confirm `sku` is a string.
- Test legacy documents where `sku` is an object, `null`, or `MISSING`.
- Confirm other properties **do not change structure**, if this is a property converter.
- Check another entity that also uses `SkuCode` to catch unintended type-wide conversion.

### 13.2. Testing Document-Level Transformation

With DTO V2:

- Domain `Order` → `OrderRecordV2`: verify ID, amount, currency, sku, note, and schemaVersion.
- DTO V2 → JSON: confirm **exact presence of flat fields** and absence of old `total` field.
- JSON → DTO V2 → domain: verify exact value restoration and re-execution of validation.
- V1 document → migration → V2: compare monetary totals and currencies before/after.
- Verify `_class`, ID, CAS, TTL, and update behavior via repository/template.
- Test SQL++ across V1, V2, and mixed datasets; measure real index usage.
- Test rollback: how will older readers handle V2?

### 13.3. In-Memory Mapping Verification Example

```java
// converter is a Spring-configured MappingCouchbaseConverter bean.
OrderRecordV2 persisted = OrderRecordMapper.toRecord(order);

CouchbaseDocument target = new CouchbaseDocument();
converter.write(persisted, target);

System.out.println(target.export());
// Verify "total_minor", "currency", "schema_version".
// Nested property "total" is no longer present.

OrderRecordV2 restored =
    converter.read(OrderRecordV2.class, target);

Order domainAgain = OrderRecordMapper.toDomain(restored);
```

This test demonstrates **in-memory conversion**; add integration tests through repositories/templates against real Couchbase if you need to verify CAS, TTL, queries/indexes, and server-side state.

## 14. Identifying Common Errors

| Symptom | Possible Causes | Diagnostic Direction |
| --- | --- | --- |
| Adding a converter changes every `SkuCode` field | `Converter<SkuCode,String>` is type-based | Use `PropertyValueConverter` or a separate DTO field if only one property should change. |
| `@ValueConverter` has no effect | Store/version/converter factory does not pick up annotation or another config is active | Check version APIs, wiring, and `CouchbaseDocument.export()`. |
| Unrelated properties change unexpectedly | Overly broad global converter like `String → Long` | Narrow to domain types or property-specific conversion. |
| Wanted to split an object into two fields, but converter outputs one string | Value converter returns only a single value representation | Use persistence DTO + mapper or a verified custom root mapping. |
| New entity reads fine, but old query finds nothing | JSON field/path changed, index not updated | Inspect raw JSON, SQL++ predicates, and `EXPLAIN`. |
| V2 writer breaks V1 reader | Schema incompatibility | Deploy a `schemaVersion`-aware compatible reader before enabling V2 writer. |
| Changing document key breaks links | Key lives outside body and belongs to storage API | Build dedicated key/collection migration; do not delegate this to field converters. |
| CAS conflict or overwrites during backfill | Missing optimistic locking/conditional writes | Use CAS/retry/idempotency and monitor conflicts. |
| `schema_version` confused with CAS | Mixing up data-contract version with server metadata | Distinguish `schema_version` from `@Version`. |
| Raw SDK writes differ from repository | SDK bypasses Spring Data mapping | Standardize JSON contract across all producers. |
| Reactive repository returns different data | Different queries/projections/schemas or config | Compare JSON payloads and active converters on each path. |
| Direct converter test passes, runtime fails | Converter not registered or repository uses another mapping bean | Test converter bean from Spring context and repository round-trips. |

A useful debugging workflow is inspecting **domain → persistence DTO (if any) → `CouchbaseDocument.export()` → server JSON → SQL++ projection → DTO/domain after read**. Pinpoint the first layer where divergence appears so you do not patch SQL++ when the bug is in the mapper, or patch the mapper when the issue is legacy data.

## 15. Project Decision Rules

Apply these decision questions:

1. **Only changing one Java type's representation, and the rule applies everywhere?** Use type-based `@ReadingConverter`/`@WritingConverter` registered via `CouchbaseCustomConversions`.
2. **Only one field needs a custom rule?** Use a property converter with `@ValueConverter`/property-level registration if supported, or an appropriate persistence DTO.
3. **Need to rename, split/merge fields, change nesting, or add discriminators?** Use persistence DTO + mapper and migration.
4. **Need to change IDs, collections, or TTL policy?** Design at the repository/template/SDK layer and run migrations, rather than treating it as single-value conversion.
5. **Need multi-language/multi-client compatibility?** Publish an explicit JSON schema and test from at least two read/write paths.
6. **Legacy data already exists?** Build a compatible reader/backfill before enabling the new writer.

### Summary Decision Matrix

| Need | Recommendation |
| --- | --- |
| `SkuCode` always stored as string | Bidirectional type converter. |
| Only `externalCode` carries prefix `EXT:` | Property converter / separate persistence field. |
| `Money` stays `{amountMinor,currency}` object | Default nested object mapping. |
| `Money` split into two root-level fields | Persistence DTO + mapper. |
| Moving Order V1 to V2 with `schemaVersion` | V1/V2 DTOs, migration, corresponding queries/indexes. |
| Moving document ID/collection | Access-layer storage and migration strategy. |
| Writing raw JSON with SDK | Enforce schema and metadata manually; test Spring Data compatibility. |

## 16. Practice Exercises

### Exercise 1 — Type Converter or Property Converter?

Create `ReferenceCode` and an entity with two fields `normalCode` and `externalCode`. Require `normalCode` to store `"ABC-42"` and `externalCode` to store `"EXT:ABC-42"`. Try registering a general type converter and observe why it falls short. Then use property conversion for `externalCode`; test both directions and missing-data behavior.

### Exercise 2 — From Nested Object to Scalar

Create `SkuCode` with V1 JSON `{"sku":{"value":"BOOK-01"}}`. Register `SkuCode ↔ String` converters and write V2 `{"sku":"BOOK-01"}`. Write the two corresponding SQL++ queries, inspect legacy documents still present, and propose a lossless migration.

### Exercise 3 — Whole-Document Restructuring

Create `Order`, `OrderRecordV2`, and `OrderRecordMapper` per Section 6. Save via repository into a test collection and inspect the flat JSON, schema version, and ID. Read back and compare amount and currency. Test an unmigrated V1 document and handle the version error explicitly.

### Exercise 4 — Impact on Indexes and Concurrency

With both V1 and V2 data in one collection, write a query filtering VND orders totaling at least 100000 minor units. Compare old/new indexes with `EXPLAIN`. Simulate two threads updating the same document concurrently, design CAS/retry for backfill, and explain why a converter does not automatically resolve this conflict.

### Self-Check Questions

1. Does a type-based converter affect only a single field?
2. How does `PropertyValueConverter` differ from `Converter<S,T>` in scope and context?
3. Why does `@ValueConverter` depend on store converter factory/configuration support?
4. Does a `Money → String` converter automatically split into two fields `total_minor` and `currency`?
5. Which metadata outside the JSON body should not be treated as ordinary business fields?
6. How do `schema_version` and CAS-backed `@Version` differ?
7. How does changing the JSON type of `sku` while keeping the same field name still affect SQL++?
8. Why does a persistence DTO make schemas with interrelated fields clearer?
9. When are V1/V2 migrations and compatible readers necessary?
10. Why does a converter passing unit tests not guarantee the repository uses it?
11. Why can raw SDK JSON and `CouchbaseRepository` produce different document bodies?
12. If using a reactive repository, does the JSON contract change automatically because of reactive streams?

## References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entity mapping, property reading/writing, and custom conversion boundaries.
- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): type-based converters, explicit registration, and read/write directionality.
- [`CouchbaseCustomConversions` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/convert/CouchbaseCustomConversions.html): Couchbase converter configuration.
- [`CouchbaseConverterConfigurationAdapter` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/convert/CouchbaseCustomConversions.CouchbaseConverterConfigurationAdapter.html): `configurePropertyConversions` and `setPropertyValueConversions`.
- [`PropertyValueConverter` API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/convert/PropertyValueConverter.html): property-level conversion, context, and `readNull`/`writeNull` hooks.
- [`CouchbaseConversionContext` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/convert/CouchbaseConversionContext.html): Couchbase conversion context.
- [`CouchbasePropertyValueConverterFactory` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/convert/CouchbasePropertyValueConverterFactory.html): property-level converter support.
- [Couchbase Server — SQL++ Data Types](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datatypes.html) and [CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): JSON representation, queries, and indexes.

> **Remember:** Choose the extension point according to the **scope of change in the data contract**: a single value, a single property, or the entire document structure. When touching multiple fields, metadata, or queries/indexes, design migrations and round-trip tests as a true schema change rather than expecting a simple converter to handle everything.
