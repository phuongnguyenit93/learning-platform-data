# Registering Read and Write Converters with `CouchbaseCustomConversions`

## 1. Why Are Custom Converters Needed?

In **SPRING_DATA_COUCHBASE**, Spring Data maps Java entities to Couchbase JSON documents. Numbers, booleans, and strings have direct JSON representations; meanwhile, domain value types such as `SkuCode`, `Money`, `EmailAddress`, or a specialized time format may require explicit conversion rules.

For example, the domain wants to use `SkuCode` to validate product codes, while the system stores and queries SKUs as **strings**:

```json
{
  "sku": "BOOK-2026-01",
  "quantity": 2
}
```

If the framework treats `SkuCode` as a nested object, the JSON could instead look like `{"sku":{"value":"BOOK-2026-01"}}`. The two representations lead to different SQL++ field names, indexes, and data contracts. `CouchbaseCustomConversions` lets you register rules converting **Java value → JSON-compatible value** and **JSON-compatible value → Java**.

After this lesson, you will be able to:

1. Write `@WritingConverter` and `@ReadingConverter` in the proper direction.
2. Register them via `AbstractCouchbaseConfiguration.additionalConverters` for Spring Data to use.
3. Understand the roles of `CouchbaseCustomConversions`, `MappingCouchbaseConverter`, and `CouchbaseDocument`.
4. Verify behavior via round-trip tests in the Spring context and through repositories/templates.
5. Handle ambiguous native types, legacy schemas, `null`, SQL++ queries, and multi-service operations.

## 2. Where `CouchbaseCustomConversions` Fits in the Pipeline

Spring Data Couchbase uses metadata from `CouchbaseMappingContext` to know properties, `@Field`, constructors, and type hints. `MappingCouchbaseConverter` performs entity reading and writing; `CouchbaseCustomConversions` holds registered conversions so the main converter can apply them when needed.

```mermaid
flowchart LR
    A["Java Entity"] --> B["MappingCouchbaseConverter.write"]
    B --> C["Property conversion"]
    X["CouchbaseCustomConversions"] -. "write rules" .-> C
    C --> D["CouchbaseDocument"]
    D --> E["SDK → Couchbase JSON"]
    E --> F["Read JSON → CouchbaseDocument"]
    F --> G["MappingCouchbaseConverter.read"]
    X -. "read rules" .-> G
    G --> H["Java Entity"]
```

| Component | Responsibility |
| --- | --- |
| `CouchbaseMappingContext` | Entity and property metadata, field names, instantiation strategy, type information. |
| `CouchbaseCustomConversions` | Registered set of converters and conversion direction information. |
| `MappingCouchbaseConverter` | Maps back and forth between entities and `CouchbaseDocument` using metadata/conversions. |
| `Converter<S,T>` | Converts a value of type `S` into type `T`. |
| `@ReadingConverter` | Marks a conversion from stored type to Java type. |
| `@WritingConverter` | Marks a conversion from Java type to stored type. |
| `CouchbaseDocument` | Intermediate representation; performs no network I/O itself. |

**Important boundary:** `MappingCouchbaseConverter.write` is data conversion, not `repository.save`. Choosing bucket/scope/collection, executing KV/SQL++, creating indexes, CAS, TTL, transactions, and durability belong to other layers. Reactive APIs change how I/O is orchestrated, without automatically altering an entity's JSON contract.

## 3. Two Conversion Directions and Ambiguity

Rules for determining direction:

| Direction | Signature of `Converter<S,T>` | Meaning |
| --- | --- | --- |
| Writing | `Converter<SkuCode, String>` | Java value object → JSON string. |
| Reading | `Converter<String, SkuCode>` | JSON string → Java value object. |

When one side is a custom domain type and the other is a simple storage type, Spring Data can infer the direction. However, if **both sides are types directly supported by the data store**, such as `Converter<String, Long>`, direction can be ambiguous. `@WritingConverter` and `@ReadingConverter` prevent converters from being registered in the wrong direction.

An overly broad converter between `String` and `Long` can affect many entities: a customer code `"00042"` could be misinterpreted as the number `42`, or a non-numeric string field could break reading. Prefer dedicated domain types as source/target instead of altering conversion rules for core Java types globally.

**Converters must be registered explicitly.** Spring Data Commons documentation emphasizes that converters are not picked up automatically via classpath/container scanning, because doing so risks unintended side effects on the conversion service. Merely creating a class, adding annotations, or marking it `@Component` does not prove `CouchbaseCustomConversions` actually uses it.

## 4. End-to-End Example: Storing `SkuCode` as a String

### 4.1. Defining the Value Object

File `SkuCode.java`:

```java
package com.example.catalog;

public record SkuCode(String value) {
    public SkuCode {
        if (value == null || !value.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
    }
}
```

Constructing `new SkuCode("BOOK-2026-01")` ensures the code has a valid format. Value objects help domain APIs avoid confusing SKUs with arbitrary strings.

### 4.2. Declaring the Spring Data Couchbase Entity

File `ProductDocument.java`:

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record ProductDocument(
    @Id String id,
    @Field("sku") SkuCode sku,
    @Field("quantity") int quantity
) {}
```

In the application:

```java
ProductDocument product = new ProductDocument(
    "product::42",
    new SkuCode("BOOK-2026-01"),
    2
);
```

Expected JSON body after registering the converters:

```json
{
  "_class": "com.example.catalog.ProductDocument",
  "sku": "BOOK-2026-01",
  "quantity": 2
}
```

Key `product::42` is the document ID stored outside the JSON body. `_class` illustrates Spring Data's default type information; it may vary depending on type mapper or alias settings. `@Field("sku")` determines the **field name**, and the converter determines the **value representation** of that field.

### 4.3. Writing Converter: `SkuCode → String`

File `SkuCodeWritingConverter.java`:

```java
package com.example.catalog;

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

This converter returns a simple string. It does not generate JSON itself, decide the document ID, open server connections, or touch CAS/TTL. Those concerns belong to mapping metadata and the access layer.

### 4.4. Reading Converter: `String → SkuCode`

File `SkuCodeReadingConverter.java`:

```java
package com.example.catalog;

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

The reading converter goes through the constructor and leverages the value object's validation. If a document has `"sku": "bad sku!"`, reading fails with an appropriate conversion/instantiation error rather than silently creating an invalid SKU.

**Bidirectional rule:** if an entity must be written and then read back, both converters must describe the same contract. Having only `SkuCode → String` will not guarantee `SkuCode` reconstruction when queries or repositories read the document.

## 5. Registering via `AbstractCouchbaseConfiguration`

For applications configuring Spring Data Couchbase via a subclass of `org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration`, the supported extension point is:

```java
import java.util.List;

// Place inside a configuration class extending AbstractCouchbaseConfiguration.
@Override
protected void additionalConverters(List<Object> converters) {
    converters.add(new SkuCodeWritingConverter());
    converters.add(new SkuCodeReadingConverter());
}
```

This is an override snippet **inside an active configuration class**, not a standalone runnable Java file. That class must also provide required configuration methods such as `getConnectionString()`, `getUserName()`, `getPassword()`, and `getBucketName()` for the version in use.

Spring Data uses the additional list when creating custom conversions and wires them into the mapping context/converter managed by the configuration. Benefits of this approach:

- Uses the exact extension point provided by the framework.
- Retains default converters and other mapping settings.
- Centralizes conversion pairs in the configuration class.
- Avoids rebuilding `MappingCouchbaseConverter` manually just to add two conversions.

**Do not simply put `@Component` on converters and expect automatic registration.** Verify that `additionalConverters` runs in your active Spring configuration and that the converter bean used by repositories/templates receives the list.

### 5.1. How Is `CouchbaseCustomConversions` Created?

`CouchbaseCustomConversions` is a specialization of Spring Data's `CustomConversions` preconfigured with types directly storable in JSON and Couchbase-specific converters. Its API allows construction from a list of converters:

```java
import java.util.List;
import org.springframework.data.couchbase.core.convert.CouchbaseCustomConversions;

CouchbaseCustomConversions conversions =
    new CouchbaseCustomConversions(List.of(
        new SkuCodeWritingConverter(),
        new SkuCodeReadingConverter()
    ));
```

Modern APIs also offer a functional builder style:

```java
CouchbaseCustomConversions conversions =
    CouchbaseCustomConversions.create(adapter -> {
        adapter.registerConverter(new SkuCodeWritingConverter());
        adapter.registerConverter(new SkuCodeReadingConverter());
    });
```

Both snippets **only construct a conversions object**. If the application wires beans manually, you must connect that object to the exact mapping converter used by repositories/templates. Creating a detached instance or an unreferenced bean will have no effect on documents.

When using `AbstractCouchbaseConfiguration`, start with `additionalConverters`. Only replace `customConversions` entirely when you control the full bean lifecycle and know how to preserve built-in converters.

### 5.2. Notes on Spring Boot Configuration

There is no single override recipe for every Spring Boot bootstrap setup. An application may rely on auto-configuration or supply its own `AbstractCouchbaseConfiguration`. Identify **which Couchbase configuration is actually active** before adding methods. If multiple conversion/mapping beans come from different sources, behavior may differ from expectations.

The best proof is the actual values **in `CouchbaseDocument.export()` and the persisted JSON** after application startup. Simply having an `additionalConverters` method in source code does not prove the converter was selected.

## 6. Round-Trip Testing in the Spring Context

The example below assumes `converter` is a `CouchbaseConverter` or `MappingCouchbaseConverter` bean injected into a test method.

```java
import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;

ProductDocument original = new ProductDocument(
    "product::42",
    new SkuCode("BOOK-2026-01"),
    2
);

CouchbaseDocument stored = new CouchbaseDocument();
converter.write(original, stored);

System.out.println(stored.export());
// Expect sku to be a String, not an object with a value field.

ProductDocument restored =
    converter.read(ProductDocument.class, stored);

assert original.id().equals(restored.id());
assert original.sku().equals(restored.sku());
assert original.quantity() == restored.quantity();
```

This verifies **in-memory mapping** and does not perform a `save` against a cluster. For live data, also test a full cycle:

```java
ProductDocument saved = repository.save(original);
ProductDocument loaded = repository.findById(saved.id())
    .orElseThrow();

assert loaded.sku().equals(original.sku());
```

The repository snippet assumes a repository is defined for `ProductDocument` and a test Couchbase connection is available. Also inspect the raw JSON body, because two Java objects might match even if a serialization path used a different schema.

### 6.1. Three Layers to Compare

| Layer | Expected SKU Value |
| --- | --- |
| Java before write | `new SkuCode("BOOK-2026-01")` |
| `CouchbaseDocument.export()` and Couchbase JSON | `"sku": "BOOK-2026-01"` |
| Java after read | `new SkuCode("BOOK-2026-01")` |

Unit tests calling `SkuCodeWritingConverter.convert()` and `SkuCodeReadingConverter.convert()` directly can pass even without registration. Tests using the converter from the Spring context verify both **configuration and logic**. Repository/template tests additionally verify the server interaction layer.

## 7. Common Registration Pitfalls

### 7.1. Converter Selected in the Wrong Direction

`Converter<String, Long>` has native types on both ends, making direction ambiguous. Use `@ReadingConverter` / `@WritingConverter` to clarify direction. Better yet, when modeling phone numbers or customer codes, use dedicated value objects instead of writing global converters between core types.

### 7.2. Overly Broad Global Converter Registration

A `Converter<SkuCode, String>` may apply to every `SkuCode` property, including nested objects or lists, depending on the mapping path. If only a single property needs special formatting, consider **property-level conversion** in supported versions or a dedicated persistence DTO.

Do not register an overly broad converter just to solve one special case. Fields across unrelated entities could unexpectedly change schema upon deployment.

### 7.3. Custom Converters Overriding Default Behavior

Some `java.time` types already have built-in Spring Data Couchbase converters. If you also register `Instant ↔ String`, check converter precedence and JSON representation on the **deployed framework version**. Adding a custom converter can shift storage from number to string, requiring SQL++ and index updates.

### 7.4. Code Using the SDK Directly

The Couchbase Java SDK using `JsonObject` or its own serializer is unaware of Spring Data annotations and registered converters. If a repository saves `"sku": "BOOK-2026-01"` while direct SDK writes `{"sku":{"value":"BOOK-2026-01"}}`, the same collection ends up with two schemas. Align the JSON contract across all producers.

### 7.5. Projections or Queries Returning Incomplete Data

If SQL++ returns a scalar, DTO, or subset of fields, entity reconstruction may lack enough data to build the object. Type hints such as `_class` and ID metadata may also be missing from the result depending on the query. The converter cannot reconstruct fields that were omitted.

## 8. Null, Missing, and Validation Errors

Three situations must be distinguished when reading a document:

```json
{"sku": "BOOK-2026-01"}
```

```json
{"sku": null}
```

```json
{}
```

The first is a valid JSON string. The second has the `sku` field with value `null`; the third omits the field completely. In SQL++, the last case is `MISSING`, distinct from `NULL`.

Spring Data Couchbase typically omits Java properties with `null` values when **writing entities** under default mapping. However, data created by SDK/imports may explicitly contain JSON `null`. A reading converter is not necessarily invoked with a `null` source; behavior also depends on entity instantiation, constructors, and metadata.

If `SkuCode` is required, define a clear policy:

1. Are legacy entities missing `sku` migrated or rejected?
2. Does the constructor/record validate `sku != null`?
3. Should invalid strings fail the read, and do logs include enough document ID context to investigate?
4. Are there cases that should return a business error rather than throwing a parsing exception?

Never silently replace every malformed SKU with `"UNKNOWN"` if doing so could associate products incorrectly in inventory.

## 9. Schema Evolution: From Object to String

Suppose `SkuCode` was previously stored as a nested object:

```json
{ "sku": { "value": "BOOK-2026-01" } }
```

After registering custom conversions, new data becomes:

```json
{ "sku": "BOOK-2026-01" }
```

This is a **storage schema** change. Both JSON shapes are valid, but they cannot be read identically if the reading converter only accepts `String`. Deploying the new converter alone does not automatically convert existing documents in Couchbase.

Transition workflow:

1. Audit existing data: how many documents store SKU as an object, how many as a string, and how many lack the field.
2. Define the target schema and validation rules.
3. Deploy a backward-compatible read path for the transition window or backfill old data before enabling the new writer.
4. Run repeatable/idempotent migrations, monitor errors, and use CAS/transactions appropriately to avoid overwriting concurrent updates.
5. Synchronize other writers (direct SDK, other services, import jobs).
6. Update SQL++ queries, indexes, ETL, and reports to the new path.
7. After verifying all readers, retire legacy compatibility on schedule.

When multiple services share a collection, deployment order is critical. A new writer can emit a schema that breaks old readers even when the writer's own API functions normally.

## 10. SQL++ Queries and Indexes Matching Actual Representation

If `sku` is stored as a string, SQL++ filters on the string field:

```sql
SELECT META(p).id AS productId, p.sku, p.quantity
FROM `shop`.`catalog`.`products` AS p
WHERE p.sku = "BOOK-2026-01";
```

Example index:

```sql
CREATE INDEX ix_products_sku
ON `shop`.`catalog`.`products`(sku);
```

If the legacy schema stored an object, the predicate is `p.sku.value = "BOOK-2026-01"` and the index may need to target `sku.value`. Java converters do not update indexes automatically; evaluate query plans, filters, and real workloads before creating indexes.

Detecting mixed schemas:

```sql
SELECT META(p).id AS productId,
       TYPE(p.sku) AS skuType
FROM `shop`.`catalog`.`products` AS p
WHERE TYPE(p.sku) != "string"
   OR p.sku IS MISSING;
```

Bucket `shop`, scope `catalog`, and collection `products` are illustrative; queries require the appropriate collection, indexes, and permissions. `TYPE()` inspects the actual JSON type and cannot determine which Java class produced the value.

## 11. Should You Use a Converter or a Nested Object?

Not every domain type should be flattened into a scalar.

| Case | Reasonable Storage | Reason |
| --- | --- | --- |
| `SkuCode`, postal codes, customer codes | JSON string | Preserves formatting and leading zeros; easy equality filtering. |
| `Money(amountMinor, currency)` | JSON object | Keeps currency unit alongside amount; easy to query subfields. |
| `DateRange(start, end)` | JSON object | Needs explicit time zone and inclusive/exclusive boundaries. |
| `Instant` with ISO-8601 contract | String via custom conversion or persistence DTO | Requires consistent UTC and precision; check range queries. |
| `Instant` with epoch milliseconds | JSON number with explicit unit | Suited to numeric range filtering; note loss of micro/nanoseconds. |
| Single field needing custom formatting | Property-level conversion or DTO | Avoids altering all occurrences of a type across entities. |

Using a custom converter to store `Money` as `"155000 VND"` complicates numeric comparisons or SQL++ aggregations. Base representation choices on query/index requirements and operability rather than brevity of converter code.

## 12. Notes on Collections, Maps, and Reactive APIs

An entity with nested collection/map properties:

```java
@Document
public record CartDocument(
    @Id String id,
    @Field List<SkuCode> skuList,
    @Field Map<String, SkuCode> relatedSkus
) {}
```

Desired JSON might look like:

```json
{
  "skuList": ["BOOK-2026-01", "PEN-2026-02"],
  "relatedSkus": {
    "bonus": "NOTE-2026-03"
  }
}
```

However, do not assume every collection, generic type, or map key converts identically across all versions. Verify the actual structure with `CouchbaseDocument.export()` and a round-trip read.

Repositories and `CouchbaseTemplate` use the Spring Data mapping pipeline when operating on entities. Reactive repositories/templates change asynchronous dispatch and result delivery; conversions still require complete configuration and testing. Running an operation on `Mono` or `Flux` does not automatically resolve schema conflicts or legacy read failures.

## 13. Common Troubleshooting Table

| Symptom | Root Causes to Check | Resolution |
| --- | --- | --- |
| Wrote converter class but JSON did not change | Not registered in `CouchbaseCustomConversions` or wrong config active | Check `additionalConverters` and actual mapping bean. |
| Unit tests pass, repository read fails | Only tested `convert()` manually; missing wiring or read direction | Test `MappingCouchbaseConverter` from the Spring context and `save/findById`. |
| SKU stored as `{"value":...}` object | Writing converter not selected | Inspect conversion list and active mapping configuration. |
| SKU reads back as `null` | JSON lacks field, holds `null`, or constructor mishandles missing data | Compare raw JSON against required-field rules. |
| Old data fails to read after deploy | Schema changed from object to string | Migrate/backfill or implement a compatible reader. |
| Unrelated properties converted accidentally | Overly broad converter between native types | Use value objects and directional annotations. |
| Direct SDK writes differ from repository | SDK bypasses the Spring mapping pipeline | Align JSON contract and serializers. |
| SQL++ fails to filter SKU properly | Query uses `sku.value` while new JSON uses `sku` | Update predicates, indexes, and projections. |
| Date/time converter shifts timestamps | Wrong time zone, format, or converter precedence | Verify JSON, epoch units, UTC, and round-trips. |
| Reactive and blocking reads differ | Possibly different configuration or query paths | Inspect beans, projections, and source JSON before blaming reactive. |

Reliable debugging flow: **input entity → `write` → `CouchbaseDocument.export()` → JSON body on server → `read` → output entity**. The step where the discrepancy first appears usually tells you whether to fix the converter, wiring, serializer, migration, or query.

## 14. Practice Exercises

### Exercise 1 — Bidirectional Registration

1. Create `SkuCode`, `ProductDocument`, and the two converters from Section 4.
2. Register them via `additionalConverters` in an active Couchbase configuration.
3. Write a `ProductDocument` into a `CouchbaseDocument` using the Spring converter bean.
4. Confirm `sku` is a JSON string with no nested `value`.
5. Read it back and compare the value object with the original.

### Exercise 2 — Missing One Direction

1. Register only the writing converter in an isolated test configuration.
2. Write an entity and try reading it back.
3. Observe the actual behavior in your Spring Data version.
4. Add the reading converter and verify the round-trip.

### Exercise 3 — Legacy Data and Invalid Data

1. Prepare a JSON object `{"sku":{"value":"BOOK-2026-01"}}` matching the legacy schema.
2. Prepare an invalid JSON string `{"sku":"bad sku!"}`.
3. Verify read behavior, record errors, and propose migration and default rules.
4. Try SQL++ `TYPE(sku)` to classify documents prior to backfill.

### Exercise 4 — Comparing Spring Data and SDK Paths

1. Persist an entity via repository or `CouchbaseTemplate`.
2. Read the raw JSON with the Couchbase SDK and compare structures.
3. Write a raw document via the SDK and read it through the repository.
4. If using a reactive repository, confirm conversions behave identically.
5. Verify SQL++ queries and indexes target the new JSON field.

### Self-Check Questions

1. How do `CouchbaseCustomConversions` and `MappingCouchbaseConverter` differ in responsibility?
2. Is `Converter<SkuCode, String>` a reading or writing converter?
3. What ambiguity do `@ReadingConverter` / `@WritingConverter` resolve?
4. Why are `@Component` or directional annotations alone insufficient to guarantee a converter is used?
5. Which configuration class declares `additionalConverters(List<Object>)`?
6. When would you instantiate `CouchbaseCustomConversions` directly via its constructor or `create`?
7. Why does testing `convert()` directly not prove that Spring configuration works?
8. Which distinct parts of the JSON do `@Field("sku")` and a writing converter control?
9. What is the impact on SQL++ and indexes when changing SKU from a nested object to a string?
10. Do converters handle CAS, TTL, transactions, or SQL++ consistency automatically?
11. Why must documents with `null`, missing fields, or legacy formats be tested separately?
12. When should a multi-part value object remain a JSON object?

## References

- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): explicit conversion registration, directional annotations, and system converters.
- [`AbstractCouchbaseConfiguration` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/config/AbstractCouchbaseConfiguration.html): `additionalConverters(List<Object>)`.
- [`CouchbaseCustomConversions` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/convert/CouchbaseCustomConversions.html): list constructor and `create(adapter -> ...)`.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, JSON mapping.
- [Spring Data Commons — Object Mapping](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): persistent entity constructors and metadata.
- [Couchbase Server — SQL++ Type Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/typefun.html): inspecting actual JSON types.

> **Remember:** Converters need **explicit direction, registration with the real mapping pipeline, and bidirectional verification**. Changing how a converter stores a value object alters the schema of every affected document and impacts repositories, SQL++, indexes, and all services sharing the collection.
