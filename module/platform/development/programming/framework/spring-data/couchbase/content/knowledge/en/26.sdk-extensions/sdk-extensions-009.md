# Mapping SDK Results to Application Data Models

In **Spring Data Couchbase**, Repository and `CouchbaseTemplate` typically hide many conversion details: Java entities carry `@Document`, `@Id`, `@Field`, `@Version`, custom conversions, and read/write conventions. When extending directly with the **Couchbase Java SDK**, the application receives several distinct result types: `GetResult`, `QueryResult`, `AnalyticsResult`, `SearchResult`, `LookupInResult`, `CounterResult`, and their reactive counterparts.

Each result carries **its own data shape and metadata**. A document read via KV differs from a `SELECT` row, a `GROUP BY` group is not an entity, and a Search hit is primarily **ID + score + optional stored fields**. Converting them by naive casting or passing partial projections to `repository.save(...)` can drop fields, bypass CAS, expose another tenant's data, or misinterpret money and timestamps.

This lesson belongs to the **Extending with the SDK** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer with document mapping, Repository, `CouchbaseTemplate`, and SQL++; and understanding buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to balance performance, consistency, and operability.

> **Principle:** **SDK result ≠ domain entity ≠ API response.** Build an adapter/mapper layer with an explicit contract: read raw results, separate metadata, normalize data types, validate invariants and access rights, and return meaningful **read models/DTOs**. Only use full entities for write flows when all required fields and the matching version are actually present.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **KV documents**, **SQL++ rows**, **Analytics aggregates**, **Search hits**, **sub-document results**, and **counter results**.
2. Read `GetResult.contentAsObject()`, `contentAs(Class<T>)`, and `cas()`; understand why ID and CAS do not necessarily live inside the JSON body.
3. Read `QueryResult.rowsAsObject()`, `rowsAs(Class<T>)`, `rowsAs(TypeRef<T>)`, and `metaData()`.
4. Map aliased `SELECT`, `SELECT RAW`, nested fields, projections, and `GROUP BY` results into appropriate DTOs.
5. Distinguish SDK `JsonSerializer`/`Transcoder` from Spring Data `CouchbaseConverter`/`@Field`/`@Version`.
6. Handle `MISSING`, `NULL`, JSON numbers, unknown enums, date/time strings, and currencies without silently altering meaning.
7. Map `SearchResult` into hit DTOs and decide when to hydrate current documents via KV.
8. Map `AnalyticsResult` into summary reports without attempting to turn rows into CAS-tracked entities.
9. Combine mappers with `Flux`/`Mono` without blocking the event loop or buffering unbounded data.
10. Design decode/validation errors, tenant authorization, schema evolution, pagination, and contract integration tests.
11. Separate API DTOs, domain models, persistence entities, and diagnostic metadata so code stays easy to change.

## 2. One Data Source, Multiple Result Shapes

Suppose the operational collection is:

~~~text
Bucket: shop
Scope: catalog
Collection: products

Key: product::tenant-01::sku-1001
~~~

JSON body:

~~~json
{
  "tenantId": "tenant-01",
  "type": "product",
  "sku": "sku-1001",
  "name": "Da Lat Natural Roast Coffee",
  "priceCents": 145000,
  "currency": "VND",
  "active": true,
  "category": "COFFEE",
  "createdAt": "2026-11-24T02:30:00Z"
}
~~~

From this data, the application might need:

- **Entity for editing**: complete fields plus CAS/version.
- **Search card**: `id`, `name`, `priceCents`, `currency`, without all internal metadata.
- **Category report**: one row per category with total product count.
- **Search hit**: ID, relevance score, highlights, then hydrated if current price is required.
- **Public API response**: only the attributes clients are permitted to view.

These models must not be crammed into **a single `Product` class**.

## 3. Map of Java SDK Result Types

| Source | SDK Object | Primary Data | Metadata to Distinguish | Suitable Target |
| --- | --- | --- | --- | --- |
| KV `get` | `GetResult` | Single document body | `cas()`, expiry if requested | Entity snapshot, DTO |
| KV replica get | `GetReplicaResult` | Active or replica copy | `isReplica()`, CAS | Possibly stale preview |
| SQL++ | `QueryResult` | List of JSON rows | `QueryMetaData`, warnings, metrics | DTO / projection |
| Analytics | `AnalyticsResult` | Analytical rows | `AnalyticsMetaData` | Report DTO |
| Full-Text Search | `SearchResult` | Search hits, scores | `SearchMetaData`, partial errors | Search hit DTO |
| Sub-document lookup | `LookupInResult` | Values at requested paths | CAS, spec index | Field DTO |
| KV binary counter | `CounterResult` | Post-mutation number | Mutation CAS | Scalar result |
| KV mutation | `MutationResult` | Not an entity body | CAS, mutation token if available | Acknowledgement |

**There is no universal conversion rule** like "call `contentAsObject()` and cast to an entity" across all these APIs.

## 4. Separating Four Model Layers

~~~text
Couchbase Server (source JSON / KV metadata)
          |
          v
Java SDK result (GetResult / QueryResult / SearchResult)
          |
          v
Persistence adapter + mapper (type conversion + validation + auth)
          |
          +----> Persistence snapshot (full body + CAS, for writes)
          |
          +----> Application read model (ProductCard, RevenueByCategory)
          |
          +----> Query diagnostics (requestId, elapsed, warnings)
          |
          v
Application service / filtered API response
~~~

A clean architecture might define:

~~~java
public record ProductCard(
        String id,
        String name,
        long priceCents,
        String currency) {}

public record ProductForEdit(
        String id,
        String name,
        long priceCents,
        String currency,
        long cas) {}

public record CategorySummary(
        String category,
        long productCount) {}
~~~

These records are **application read/write models**, not automatic `@Document` entities. Validation can live in constructors, factories, or domain services. Moving from persistence to the HTTP layer **may call for yet another DTO** if the public contract differs.

## 5. Reading KV via `GetResult.contentAsObject()`

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

public ProductCard getCard(
        Collection products, String id) {

    GetResult result = products.get(id);
    JsonObject body = result.contentAsObject();

    return new ProductCard(
            id,
            body.getString("name"),
            body.getLong("priceCents"),
            body.getString("currency"));
}
~~~

This is a minimal example and needs validation before production.

Key points:

- `Collection.get(id)` reads the document from the **exact bucket/scope/collection**.
- `id` is supplied to KV get; the document key does not have to live inside the JSON body.
- `GetResult.contentAsObject()` decodes a JSON object body.
- `getLong(...)` returns boxed `Long`; if missing or null, unboxing to `long` throws `NullPointerException`.
- If the body is a JSON array, scalar, or non-JSON document, `contentAsObject()` is the wrong decoder.
- `getString`/`getLong` follow stored JSON field semantics—they do not automatically apply Java entity `@Field` annotations.
- An SDK result is a **point-in-time snapshot at get time**; it does not lock the document against other writers.

Extract mapping into a dedicated method so unit tests do not require a live Couchbase server.

## 6. Separating Pure Mappers from I/O Operations

A testable mapper:

~~~java
import com.couchbase.client.java.json.JsonObject;

public final class ProductCardMapper {

    public ProductCard fromJson(
            String id,
            JsonObject body) {

        String name = requireText(body, "name");
        long cents = requireLong(body, "priceCents");
        String currency = requireText(body, "currency");

        if (cents < 0) {
            throw new IllegalArgumentException(
                    "Invalid priceCents");
        }

        return new ProductCard(
                id, name, cents, currency);
    }

    private static String requireText(
            JsonObject body, String field) {

        String value = body.getString(field);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Required field missing: " + field);
        }
        return value;
    }

    private static long requireLong(
            JsonObject body, String field) {

        Long value = body.getLong(field);
        if (value == null) {
            throw new IllegalArgumentException(
                    "Required field missing: " + field);
        }
        return value;
    }
}
~~~

This is **minimal validation** and does not yet guard fully against non-integer JSON numbers or rounding; later sections tighten numeric validation.

SDK adapter:

~~~java
public ProductCard findCard(
        Collection products,
        String id,
        ProductCardMapper mapper) {

    GetResult result = products.get(id);
    return mapper.fromJson(
            id, result.contentAsObject());
}
~~~

Pure mappers can be tested using `JsonObject.create()`, catching field aliases, `NULL`, numbers, and enums without running a server.

## 7. `GetResult.contentAs(Class<T>)` and POJO Mapping Limits

The SDK supports:

~~~java
GetResult result = products.get(id);

ProductBody body =
        result.contentAs(ProductBody.class);
~~~

Assuming:

~~~java
public record ProductBody(
        String tenantId,
        String sku,
        String name,
        Long priceCents,
        String currency,
        Boolean active) {}
~~~

With a serializer supporting Java records and a matching JSON schema, the SDK can deserialize the body straight into a record or POJO, reducing manual mapping boilerplate.

**However, do not assume:**

1. ID is populated from the document key if the body lacks an `id` field.
2. CAS is populated into a `@Version` property.
3. Spring Data `@Field("product_name")` maps the JSON field onto a `name` property automatically.
4. Spring Data auditing, callbacks, or custom converters ran.
5. Domain validation was enforced automatically.
6. Nullable fields are safe when the DTO uses primitive types.
7. The SDK serializer matches your configured Spring Boot `ObjectMapper` identically.

When ID and CAS are required, wrap them in a **snapshot record** built from `GetResult` and the key rather than forcing everything into the body.

## 8. CAS and Document Keys Belong to Metadata, Not the JSON Body

`GetResult.cas()` returns the document's CAS token at read time:

~~~java
public record ProductSnapshot(
        String id,
        ProductBody body,
        long cas) {}

public ProductSnapshot readSnapshot(
        Collection products, String id) {

    GetResult result = products.get(id);

    return new ProductSnapshot(
            id,
            result.contentAs(ProductBody.class),
            result.cas());
}
~~~

Meaning:

- `id` identifies the document inside the collection.
- `cas` enables optimistic locking on conditional writes.
- `body` holds the JSON payload and can be an immutable DTO.
- CAS is **not** a cross-document timestamp or sequence clock.
- When returning DTOs via an API, consider an opaque version/ETag per policy rather than exposing internal details unnecessarily.

Update example:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

products.replace(
        snapshot.id(),
        updatedFullBody,
        replaceOptions().cas(snapshot.cas()));
~~~

This is a **conditional full-document replace**. If the body came from a partial projection missing fields, never pass it as `updatedFullBody` or omitted data will be lost.

## 9. TTL Metadata Is Available Only When Requested Properly

SDK `GetResult` can return `expiryTime()`, but expiry metadata **does not appear automatically on every `get`**.

~~~java
import static com.couchbase.client.java.kv.GetOptions.getOptions;

GetResult result = products.get(
        id,
        getOptions().withExpiry(true));

Optional<Instant> expiresAt =
        result.expiryTime();
~~~

Details:

- `withExpiry(true)` requests expiry metadata when supported.
- `Optional.empty()` must be handled per SDK semantics and current expiry—never treat absent metadata as 1970 or "now."
- TTL is not a mandatory JSON field named `expiresAt`.
- Reading expiry and writing back requires evaluating `preserveExpiry` or mutation expiry options if business logic preserves lifetime.
- If the document expires or is deleted between GET and WRITE, CAS/version checks and error handling remain essential.

For simple card displays, skip reading TTL; fetch expiry metadata only when the application actually uses it.

## 10. SDK Serializer/Transcoder vs. Spring Data Converter

There are **two distinct layers**:

| Layer | Component | Responsibility |
| --- | --- | --- |
| Couchbase Java SDK | `Transcoder`, `JsonSerializer` | Converts bytes/JSON to Java types and back |
| Spring Data Couchbase | `CouchbaseConverter`, mapping context, custom conversions | Entity mapping, annotations, ID/CAS, Spring Data lifecycle |
| Application | Mapper / assembler / domain factory | Validation, authorization, business representation |
| HTTP / API | Web framework JSON serializer | Serializes API DTOs into HTTP JSON responses |

By default, the SDK uses `JsonTranscoder` and a JSON serializer; configuring a compatible Jackson `ObjectMapper` supports POJOs and records. Still, **that does not mean the SDK shares all conversion rules** with Spring Data.

Entity example:

~~~java
@Document
@Scope("catalog")
@Collection("products")
public class ProductEntity {

    @Id
    private String id;

    @Version
    private Long version;

    @Field("product_name")
    private String name;

    private String tenantId;
}
~~~

If the stored JSON body contains `product_name`, raw SDK reads:

~~~java
String storedName =
        result.contentAsObject()
                .getString("product_name");
~~~

**Not** by default:

~~~java
String wrong =
        result.contentAsObject().getString("name");
~~~

To reuse Spring Data conversions, use official version-verified mapping APIs or stay on Repository/Template paths; **never guess** `MappingCouchbaseConverter.read(...)` signatures or confuse `ObjectMapper` with domain conversion.

## 11. Direct SDK Path in a Spring-Managed Application

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import org.springframework.stereotype.Component;

@Component
public final class ProductSdkReadAdapter {

    private final Collection products;
    private final ProductCardMapper mapper;

    public ProductSdkReadAdapter(
            Cluster cluster,
            ProductCardMapper mapper) {

        this.products = cluster.bucket("shop")
                .scope("catalog")
                .collection("products");

        this.mapper = mapper;
    }

    public ProductCard getCard(String id) {
        GetResult result = products.get(id);
        return mapper.fromJson(
                id, result.contentAsObject());
    }
}
~~~

`Cluster` is managed by Spring Boot/Spring Data or application configuration. Never call `Cluster.connect(...)` per request and never call `disconnect()` inside the adapter.

Ensure the collection handle points to the exact **bucket/scope/collection**. The same document key in a different collection is a different document; a mapper with exact field names reading the wrong collection will still yield wrong or leaked data.

In this example, `ProductCardMapper` must be registered as a Spring bean (e.g. `@Component`) or provided via configuration, since the adapter constructor injects it.

## 12. SQL++ Result Shape: `SELECT` Differs from KV Document Bodies

Query:

~~~sql
SELECT META(p).id AS id,
       p.name AS name,
       p.priceCents AS priceCents,
       p.currency AS currency
FROM `shop`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.active = TRUE
ORDER BY p.name ASC, META(p).id ASC
LIMIT $limit;
~~~

A SQL++ result row:

~~~json
{
  "id": "product::tenant-01::sku-1001",
  "name": "Da Lat Natural Roast Coffee",
  "priceCents": 145000,
  "currency": "VND"
}
~~~

SDK:

~~~java
QueryResult result =
        cluster.query(statement, queryOptions()
                .parameters(params)
                .readonly(true));

List<JsonObject> rows = result.rowsAsObject();
~~~

These are **query-constructed rows**, not raw KV document bodies. `META(p).id AS id` is an **explicit projection** bringing the document key into the row. It does not carry CAS unless explicitly projected and handled.

Never assume an `id` alias exists just because the source document has a key.

## 13. SQL++ Aliases Are Part of the Mapper Contract

If the query selects:

~~~sql
SELECT p.name AS displayName,
       p.priceCents AS amount
FROM `shop`.`catalog`.`products` AS p
LIMIT 10;
~~~

the result shape is:

~~~json
{
  "displayName": "Da Lat Natural Roast Coffee",
  "amount": 145000
}
~~~

Reading code:

~~~java
String label = row.getString("displayName");
Long amount = row.getLong("amount");
~~~

Do not read:

~~~java
String wrong = row.getString("name");
~~~

because `name` is absent from the projection even though the source document has `name`.

Choose stable aliases so mappers stay insulated if source JSON fields change. Whenever aliases change, update **the SQL++ statement, mapper, DTO contract, and integration tests** together.

## 14. `SELECT p`, `SELECT RAW p`, and Flat Projections

Three SQL++ forms produce distinct JSON shapes:

~~~sql
-- Object with field "p", containing the document body.
SELECT p
FROM `shop`.`catalog`.`products` AS p
LIMIT 1;
~~~

~~~json
{
  "p": {
    "tenantId": "tenant-01",
    "name": "Da Lat Natural Roast Coffee"
  }
}
~~~

~~~sql
-- Raw body, without the "p" wrapper.
SELECT RAW p
FROM `shop`.`catalog`.`products` AS p
LIMIT 1;
~~~

~~~json
{
  "tenantId": "tenant-01",
  "name": "Da Lat Natural Roast Coffee"
}
~~~

~~~sql
-- Flat projection with explicit aliases.
SELECT META(p).id AS id,
       p.name AS name
FROM `shop`.`catalog`.`products` AS p
LIMIT 1;
~~~

~~~json
{
  "id": "product::tenant-01::sku-1001",
  "name": "Da Lat Natural Roast Coffee"
}
~~~

With `SELECT p`, the mapper must unwrap `row.getObject("p")`. With `SELECT RAW p`, the mapper reads `row.getString("name")` directly. With a flat projection, it reads the declared aliases.

**Never switch between these three query forms without updating the mapper**, as doing so changes the data contract.

## 15. `SELECT RAW` Scalars Are Not `JsonObject`s

Example:

~~~sql
SELECT RAW COUNT(1)
FROM `shop`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId;
~~~

The result is a **numeric value** (scalar), not a `{"count": ...}` object. The SDK supports deserializing rows directly to that type:

~~~java
QueryResult result = cluster.query(
        countStatement,
        queryOptions().parameters(params));

List<Long> totals = result.rowsAs(Long.class);

long count = totals.isEmpty() ? 0L : totals.get(0);
~~~

`COUNT(1)` without `GROUP BY` normally returns one row; in production, assert expected row count/shape per contract instead of silently defaulting an empty list to 0 across all failure modes.

If you prefer an object row with an explicit alias:

~~~sql
SELECT COUNT(1) AS total
FROM `shop`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId;
~~~

~~~java
Long count = result.rowsAsObject()
        .get(0).getLong("total");
~~~

The two forms have different shapes; pick one and test it explicitly.

## 16. `GROUP BY` Produces Aggregate DTOs, Not Entities

~~~sql
SELECT p.category AS category,
       COUNT(1) AS productCount
FROM `shop`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
GROUP BY p.category
ORDER BY productCount DESC, category ASC;
~~~

Example rows:

~~~json
[
  { "category": "COFFEE", "productCount": 82 },
  { "category": "TEA", "productCount": 31 }
]
~~~

Mapper:

~~~java
public record CategorySummary(
        String category,
        long productCount) {}

List<CategorySummary> summaries =
        result.rowsAsObject().stream()
                .map(row -> new CategorySummary(
                        row.getString("category"),
                        row.getLong("productCount")))
                .toList();
~~~

Each row is **a group**, not a source document. A group has no single ID or CAS to `repository.save(...)` back into a `Product` entity.

`QueryMetaData.metrics().resultCount()` (if enabled) reports the query's result row count, **not the total documents aggregated across groups**. To read total products, read the `productCount` alias or run an appropriate count query.

## 17. `MISSING` and `NULL` Should Not Collapse Silently

JSON and SQL++ distinguish several states:

- Field **absent** from the object (`MISSING`).
- Field present with **JSON `null`**.
- Field with a valid value (including `0`, `false`, or `""`).
- Field with an invalid type, such as `"145000"` as a string instead of a number.

With SDK `JsonObject`:

~~~java
boolean exists = row.containsKey("discountCents");
Object raw = row.get("discountCents");
~~~

| `containsKey` | `get` | Meaning |
| --- | --- | --- |
| false | null | Field absent |
| true | null or JSON-null representation depending on decoder | Field present with JSON null; verify per SDK/serializer |
| true | Number | Numeric value present |
| true | String | String value present; not automatically money |

When using SDKs with `JsonValue.NULL`/`JsonNull` constants, inspect the decoded runtime type rather than assuming `raw == null` distinguishes absent from null. `containsKey` distinguishes **key present** from **key absent**.

**Do not** write:

~~~java
long discount = row.getLong("discountCents") == null
        ? 0L
        : row.getLong("discountCents");
~~~

if 0, missing, and null mean different things. Defaulting to 0 is a **domain decision**: only do so when the schema contract specifies an absent field means zero discount.

If you need to distinguish "unknown discount," use nullable `Long` or a dedicated state value object instead of hiding missing data in a primitive `long`.

## 18. Numeric Validation: `getLong` Can Silently Truncate

SDK `JsonObject.getLong(...)` returns `Long` and can convert from other JSON numeric types; documentation notes that certain conversions can **truncate or round**.

Dangerous example:

~~~json
{
  "priceCents": 145000.75
}
~~~

Reading directly as `long` without schema validation can silently truncate or round an invalid cents amount.

For money, quotas, or billing, verify:

1. Source JSON stores an **integer** when the field contract is cents.
2. Values stay within `Long.MIN_VALUE...Long.MAX_VALUE` and business bounds.
3. No fractional parts, `NaN`, or `Infinity`.
4. Numeric strings are not accepted via implicit coercion.
5. Cents fields are never mixed with decimal currency amounts.
6. Sums never overflow silently.

A stricter mapper should inspect the raw numeric type during validation before calling `getLong`.

## 19. Currencies: Separate Storage Units from Display Formatting

Example stored entity:

~~~json
{
  "priceCents": 145000,
  "currency": "VND"
}
~~~

Here `priceCents` is a **system-defined integer minor unit**; do not assume every currency uses two decimal places.

A value object:

~~~java
public record Money(
        long minorUnits,
        String currency) {

    public Money {
        if (minorUnits < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Missing currency");
        }
    }
}
~~~

DTO:

~~~java
public record ProductPrice(
        String productId,
        Money amount) {}
~~~

To convert minor units into `BigDecimal` for display, look up the **currency exponent** per agreed policy (VND differs from USD). Never blindly call `BigDecimal.valueOf(cents, 2)` for every currency.

With SQL++ `SUM`/Analytics aggregations, validate types/overflow and **group by currency or convert using rates with provenance**; never sum multiple currencies together and call it valid revenue.

## 20. Dates and Timezones: Storage Differs from Display

JSON:

~~~json
{
  "createdAt": "2026-11-24T02:30:00Z"
}
~~~

When the contract stores ISO-8601 UTC strings, the mapper:

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;

public Instant requireInstant(
        JsonObject row, String field) {

    String value = row.getString(field);
    if (value == null) {
        throw new IllegalArgumentException(
                "Missing timestamp: " + field);
    }

    try {
        return Instant.parse(value);
    } catch (DateTimeParseException ex) {
        throw new IllegalArgumentException(
                "Invalid timestamp: " + field, ex);
    }
}
~~~

Pitfalls:

- Never use the pod's default timezone to interpret an offset-less local date.
- `Instant` represents an absolute instant in time, not a user's display timezone.
- If sources store epoch millis, convert with the **exact unit**—never mix seconds and milliseconds.
- `createdAt` and `updatedAt` may carry legacy system formats; version formats when changing them.
- Dates used for daily grouping must specify the exact timezone.
- On large reactive streams, timestamp parsing is client CPU work; benchmark without sacrificing validation.

## 21. Unknown Enums and Schema Evolution

Suppose `category` currently stores `COFFEE`/`TEA`, and later adds `MATCHA`.

Dangerous:

~~~java
Category category = Category.valueOf(
        row.getString("category"));
~~~

An unrecognized enum throws `IllegalArgumentException`, failing the whole stream if unhandled by policy.

Strategies:

1. **Fail fast**: when a domain field must belong to a closed set (such as transaction statuses).
2. **`UNKNOWN` fallback**: reasonable for analytics or UI previews when the contract permits it.
3. **Preserve raw string**: keep a string in the read model for forward compatibility.
4. **Versioned enum**: map according to the document's `schemaVersion`.
5. **Quarantine** malformed documents in batch imports with data-quality alerts.

**Never default an unknown payment status to `PAID` or `ACTIVE`.** Defaults are valid only when explicitly defined by the domain.

## 22. Nested JSON and Arrays: Preserve the Shape

Document:

~~~json
{
  "name": "Natural Roast Coffee",
  "seller": {
    "id": "seller-10",
    "displayName": "Farm A"
  },
  "tags": ["arabica", "da-lat"]
}
~~~

`JsonObject` exposes:

~~~java
JsonObject seller = body.getObject("seller");
JsonArray tags = body.getArray("tags");
~~~

A DTO:

~~~java
public record SellerView(
        String id, String displayName) {}

public record ProductDetail(
        String name,
        SellerView seller,
        List<String> tags) {}
~~~

When mapping:

- Verify `seller` exists and is an object.
- For `tags`, validate each element is a string (do not blindly cast a `JsonArray` to `List<String>` unchecked).
- Avoid exposing entire nested objects if they contain internal fields.
- Bound large arrays for response size and heap safety.
- Foreign-key document ID relationships **are not auto-hydrated** by SDK `contentAsObject()`.
- With SQL++ `UNNEST`, one document can produce multiple rows; do not confuse row count with document count.

Application mappers define expected shapes clearly and convert schema gaps into diagnosable errors.

## 23. Direct SQL++ Row Mapping via `rowsAs(Class<T>)`

When aliases match Java properties, the SDK can deserialize directly:

~~~java
public record ProductCard(
        String id,
        String name,
        long priceCents,
        String currency) {}
~~~

~~~sql
SELECT META(p).id AS id,
       p.name AS name,
       p.priceCents AS priceCents,
       p.currency AS currency
FROM `shop`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.active = TRUE
LIMIT $limit;
~~~

~~~java
List<ProductCard> cards =
        result.rowsAs(ProductCard.class);
~~~

Benefits: minimal boilerplate, explicit field names, well suited for small DTOs with stable schemas.

Yet verify:

1. Does the SDK `JsonSerializer` support your Java records, constructors, and annotations?
2. Do aliases `id`, `name`, `priceCents`, and `currency` match Java property names?
3. How are missing/null fields handled with primitive `long`?
4. Could out-of-range or decimal numeric values appear?
5. Does the DTO constructor validate invariants, or can the serializer instantiate invalid states?
6. How does the serializer treat extra or unknown fields?
7. `Date`/`Instant`/enum conversions follow SDK configuration—do not assume they match Spring's converter.

`rowsAs(Class<T>)` performs **deserialization**, not **business validation**. For financial or security-critical data, manual mapping with explicit validation can be safer and easier to test.

## 24. Using `TypeRef<T>` When Java Generics Matter

The SDK supports `TypeRef` for generic targets:

~~~java
import com.couchbase.client.java.codec.TypeRef;
import java.util.Map;

List<Map<String, Object>> rows = result.rowsAs(
        new TypeRef<Map<String, Object>>() {});
~~~

Note that `rowsAs` always returns **a `List` of rows**; here `TypeRef<Map<String, Object>>` is **the per-row type**, not `TypeRef<List<Map<...>>>` for the entire response.

Similarly for a KV JSON array:

~~~java
GetResult result = collection.get(id);

List<String> tags = result.contentAs(
        new TypeRef<List<String>>() {});
~~~

The second example works only when **the entire KV body** is a JSON array of strings. If the body is `{"tags": [...]}`, use a DTO object or read `contentAsObject().getArray("tags")`.

Avoid decoding into raw generic `Map` and deep-casting unchecked; Java type erasure and JSON number representations easily trigger delayed `ClassCastException` bugs in business logic.

## 25. SQL++ Joins, `SELECT` Objects, and Nested Results

A query joining `Product` and `Seller` might return:

~~~sql
SELECT META(p).id AS productId,
       p.name AS productName,
       s.name AS sellerName
FROM `shop`.`catalog`.`products` AS p
LEFT JOIN `shop`.`catalog`.`sellers` AS s
  ON KEYS p.sellerId
WHERE p.tenantId = $tenantId
LIMIT 20;
~~~

Result row:

~~~json
{
  "productId": "product::tenant-01::sku-1001",
  "productName": "Natural Roast Coffee",
  "sellerName": "Farm A"
}
~~~

A mapper:

~~~java
public record ProductWithSeller(
        String productId,
        String productName,
        String sellerName) {}

ProductWithSeller convert(JsonObject row) {
    return new ProductWithSeller(
            row.getString("productId"),
            row.getString("productName"),
            row.getString("sellerName"));
}
~~~

With `LEFT JOIN`, `sellerName` can be `MISSING` or null if no matching Seller exists. Decide per business rules whether to display `"Unknown"` or raise an error; never coerce this DTO into a `Product` or `Seller` entity and save it.

Any JOIN can multiply rows if join keys are non-unique; mapping one row to one DTO does not fix cardinality bugs, duplicates, missing records, or Seller-side tenant isolation. Enforce tenant/authorization predicates on **every source**.

## 26. Search Hits: ID and Score Are Not Entities

The Search Service returns `SearchResult` containing hits (`SearchRow`). Each hit provides:

- `id()`: indexed document key.
- `score()`: query relevance score.
- `index()`: Search index name.
- `fieldsAs(JsonObject.class)`: requested stored fields.
- `fragments()`: highlights if requested.
- Dedicated `SearchMetaData`, potentially containing partial errors.

Example:

~~~java
import com.couchbase.client.java.search.SearchResult;
import com.couchbase.client.java.search.result.SearchRow;
import com.couchbase.client.java.json.JsonObject;

public record ProductSearchHit(
        String id,
        double score,
        String name) {}

public List<ProductSearchHit> mapHits(
        SearchResult result) {

    if (!result.metaData().errors().isEmpty()) {
        throw new IllegalStateException(
                "Search results may be incomplete");
    }

    return result.rows().stream()
            .map(hit -> {
                JsonObject fields =
                        hit.fieldsAs(JsonObject.class);

                return new ProductSearchHit(
                        hit.id(),
                        hit.score(),
                        fields.getString("name"));
            })
            .toList();
}
~~~

**Prerequisite:** the Search query must request `fields("name")` and the Search index mapping must enable **store** on `name`. Otherwise `fieldsAs(...)` will not fetch `name` from KV automatically.

`score` can change across queries and index states. Never use it as CAS, a timestamp, a permanent sequence number, or an absolute business priority. `fragments()` are for display only—never write them back as document bodies.

## 27. Search Stored Fields Must Be Treated as Potentially Stale

A Search hit may hold `priceCents=145000` in stored fields while the source Product was already updated to 150000 and the Search index has not ingested the mutation yet.

For UI previews where brief staleness is fine, stored fields save KV gets. When displaying **checkout prices**, always verify current pricing from the authoritative business path before committing.

Two strategies:

| Strategy | Pros | Tradeoffs |
| --- | --- | --- |
| Use stored fields from Search only | Fewer KV gets, fast responses | Potentially stale; fields must be stored |
| Search for IDs, then KV hydrate | Verifies current body and authorization | N+1 KV gets; race between the two steps |
| Search + hydrate only critical fields | Balances cost | More complex mapping; must define authoritative fields clearly |

Never treat a Search hit as a complete `ProductEntity` simply because the index stores `name`, `price`, and `category`. A Search index carries none of Spring Data's annotations, CAS, or lifecycle.

## 28. Hydrating Search IDs into Current DTOs

Flow:

~~~text
Search query -> [ProductHit(id, score), ...]
                   |
                   +-- KV get(id) / Repository findById(id)
                   |
                   +-- Check active, tenant, document type
                   |
                   +-- Map ProductCard + attach score
                   |
                   v
              Search response
~~~

A record:

~~~java
public record RankedProductCard(
        String id,
        String name,
        long priceCents,
        String currency,
        double score) {}
~~~

Synchronous hydration **with bounded hit count**:

~~~java
public List<RankedProductCard> hydrateHits(
        Collection products,
        SearchResult search,
        ProductCardMapper mapper) {

    List<RankedProductCard> cards = new ArrayList<>();

    for (SearchRow hit : search.rows()) {
        GetResult current = products.get(hit.id());
        ProductCard card = mapper.fromJson(
                hit.id(), current.contentAsObject());

        cards.add(new RankedProductCard(
                card.id(),
                card.name(),
                card.priceCents(),
                card.currency(),
                hit.score()));
    }

    return cards;
}
~~~

This illustrates **shape mapping** only; it still needs handling for:

- Deleted or TTL-expired hits → `DocumentNotFoundException`.
- Products that switched to `active=false` or changed tenant/schema → must re-check.
- Multi-collection Search indexes → `hit.id()` alone does not identify which collection to hydrate.
- One KV get per hit → N+1 reads requiring bounded concurrency when hit counts grow.
- If KV gets fail, the API must define partial-result vs. fail behavior instead of dropping errors.
- Never trust an index score or ID as authorization proof.

With async hydration, preserve **relevance order** using `flatMapSequential`/`concatMap` when required by the UI; `flatMap` can reorder by completion time.

## 29. Analytics Rows Are Analytical Results, Not Entities

Analytics SDK:

~~~java
import com.couchbase.client.java.analytics.AnalyticsResult;

AnalyticsResult result = cluster.analyticsQuery(
        """
        SELECT o.channel AS channel,
               COUNT(*) AS orderCount,
               SUM(o.totalCents) AS revenueCents
        FROM `shop`.sales.orders AS o
        WHERE o.tenantId = $tenantId
          AND o.status = "PAID"
        GROUP BY o.channel
        ORDER BY revenueCents DESC, channel ASC
        """,
        analyticsOptions().parameters(
                JsonObject.create()
                        .put("tenantId", tenantId)));
~~~

Mapper:

~~~java
public record ChannelRevenue(
        String channel,
        long orderCount,
        long revenueCents) {}

List<ChannelRevenue> reports =
        result.rowsAsObject().stream()
                .map(row -> new ChannelRevenue(
                        row.getString("channel"),
                        row.getLong("orderCount"),
                        row.getLong("revenueCents")))
                .toList();
~~~

A `ChannelRevenue` represents **one group** in an analytical query and has no shared ID or CAS for source Orders. `AnalyticsMetaData` describes query execution—it does not turn an aggregate row into a saveable entity.

`AnalyticsResult.rowsAs(ChannelRevenue.class)` is also available when serializer and schema align. Even then, validate currencies, large numbers, `NULL`/`MISSING`, group types, and tenant isolation.

**Analytics ingestion can lag** behind the Data Service. Mapping to a DTO does not make data instantaneously fresh, and `AnalyticsScanConsistency` does not create an immutable snapshot across multiple reports by default.

## 30. Sub-Document `lookupIn` Returns Paths by Spec Position

Couchbase sub-document lookup reads partial JSON documents—for example, only `name` and `active`:

~~~java
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import java.util.List;

LookupInResult result = products.lookupIn(
        id,
        List.of(
                LookupInSpec.get("name"),
                LookupInSpec.get("active")));

String name = result.contentAs(0, String.class);
Boolean active = result.contentAs(1, Boolean.class);
long cas = result.cas();
~~~

Notes:

1. Indexes `0` and `1` refer to **spec positions in the request**, not field names.
2. `LookupInResult` does not build a full `Product` entity.
3. For missing paths, check `LookupInResult.exists(index)` or path-error semantics for your SDK version.
4. `result.cas()` is the document's CAS at lookup time, not a per-field CAS.
5. Sub-document lookup shrinks payload, yet bypasses Spring converters and annotations.
6. Never pass a two-field result as a full body to `repository.save(...)`.

Sub-document mutations (`mutateIn`) also return results indexed by spec position, but those are **mutation results** with their own semantics—do not confuse them with `LookupInResult`.

## 31. KV Counters and Binary Results Are Scalars, Not JSON Objects

Example:

~~~java
import static com.couchbase.client.java.kv.IncrementOptions.incrementOptions;

long after = counters.binary()
        .increment(
                "visits::tenant-01::2026-11-25",
                incrementOptions().initial(1).delta(1))
        .content();
~~~

`CounterResult.content()` returns the post-mutation numeric value. Full-document KV counters are non-JSON under Couchbase semantics; never call `contentAsObject()` or map them to `@Document` JSON entities.

Remember:

- Full-document counters use an **unsigned 64-bit** range on the server.
- Signed Java `long` displays very large unsigned values as negative numbers.
- When unsigned representation is needed, use `Long.toUnsignedString(raw)` with explicit range policies.
- KV full-document `decrement` clamps at 0, unlike signed JSON sub-document counters.
- Single-key counter atomicity does not ensure exactly-once event counting across timeouts/retries.
- A scalar counter holds no `tenant`, `createdAt`, or metadata fields inside a JSON body.

An appropriate DTO:

~~~java
public record VisitCount(
        String counterKey,
        String unsignedValue) {}
~~~

`unsignedValue` holds a decimal string when the domain needs the full unsigned range; if values are bounded below `Long.MAX_VALUE`, `long` with explicit validation works cleanly.

## 32. Never Mix Query Metadata Thoughtlessly into Business DTOs

With SQL++:

~~~java
QueryResult result = cluster.query(statement, options);

var rows = result.rowsAsObject();
var metadata = result.metaData();
~~~

`QueryMetaData` provides `requestId`, `clientContextId`, `status`, `warnings`, `metrics()`, and profiling depending on options.

These fields serve:

- Monitoring query latency and throughput.
- Tracing requests in logs.
- Analyzing indexes and query plans.
- Classifying warnings and errors.
- Correlating consistency and trace context.

They **do not belong inside `ProductCard` or `ChannelRevenue`**. A wrapper design might look like:

~~~java
public record QueryEnvelope<T>(
        List<T> items,
        String requestId,
        int warningCount) {}
~~~

Only expose metadata to controllers/APIs if the contract explicitly demands it. Public APIs normally return business DTOs plus safe metadata (like pagination), while routing `requestId` and diagnostics to internal logs and traces.

On SDK errors or timeouts, **no successful `QueryMetaData`** may exist; handle exceptions and `ErrorContext` separately without assuming an envelope is always available.

## 33. Pagination: `items`, `hasNext`, and `total` Differ

A Search/SQL++ query using `LIMIT 21` for `pageSize=20` may return 21 rows. Mapper:

~~~java
public record SliceWindow<T>(
        List<T> items,
        boolean hasNext) {}

public <T> SliceWindow<T> toSlice(
        List<T> fetched,
        int pageSize) {

    if (pageSize < 1) {
        throw new IllegalArgumentException("Invalid size");
    }

    boolean hasNext = fetched.size() > pageSize;
    List<T> content = fetched.subList(
            0, Math.min(pageSize, fetched.size()));

    return new SliceWindow<>(
            List.copyOf(content), hasNext);
}
~~~

**Prerequisite**: the query must actually request `LIMIT pageSize + 1` with OFFSET/keyset calculated from the original `pageSize`. `hasNext` reflects **the current read only**, not a cross-page snapshot.

If you need the total count matching a filter, run a separate `COUNT` query. `QueryMetrics.resultCount()` counts returned rows, not total matching items. With `GROUP BY`, the total for `Page<AggregateDto>` is the number of groups, not source documents.

Never construct `PageImpl<>(items, pageable, result.metaData().metrics().resultCount())` as though `resultCount` were total source documents.

## 34. When to Return `Optional` vs. Explicit Outcomes

A DAO may encounter:

1. Document key genuinely does not exist.
2. Document exists but omits an optional field.
3. Document exists with a JSON `null` field.
4. Document has a mistyped field.
5. SDK read fails due to network or permissions.
6. Query returns 0 valid rows.
7. Search returns hits alongside partial errors.
8. Analytics index has not yet ingested a source mutation.

Never collapse all of these into `Optional.empty()`.

| Scenario | Suitable Application Representation |
| --- | --- |
| KV not found, endpoint allows absence | `Optional<ProductCard>` or domain NotFound |
| Optional field missing/null | Nullable field / explicit field state per policy |
| Schema mismatch | Mapping/validation exception, quarantine |
| SDK timeout/permission | Classified technical failure |
| Query with 0 rows | Valid empty list |
| Search partial errors | Labeled partial result or fail per completeness contract |
| Stale Analytics | Dedicated freshness/`asOf` policy, never fake 404 |

When mapping batch reads, return per-key outcomes instead of swallowing `DocumentNotFoundException` and all other errors into `Mono.empty()`.

## 35. Reactive Mapping: Use `Flux` Properly Without `block()`

With Spring WebFlux:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.query.ReactiveQueryResult;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Flux;

public Flux<ProductCard> streamCards(
        Cluster cluster,
        String statement,
        JsonObject params,
        ProductCardMapper mapper) {

    return cluster.reactive()
            .query(
                    statement,
                    queryOptions()
                            .parameters(params)
                            .readonly(true))
            .flatMapMany(ReactiveQueryResult::rowsAsObject)
            .map(row -> mapper.fromJson(
                    row.getString("id"), row));
}
~~~

Requirements:

- `statement` must already enforce **`LIMIT` or a controlled dataset bound** when returning API lists.
- `mapper.fromJson` must be lightweight and synchronous—never call `block()` or network I/O inside it.
- If the mapper throws a validation exception, the stream emits `onError`; callers must define a clear policy.
- Reactive execution does not turn SQL++ into a transaction or snapshot.
- Never call `collectList()` on millions of rows.
- For small client-facing lists, `collectList()` can make sense after a server-side limit.
- Never call `subscribe()` inside a service and return early before results arrive.

### Reactive Query Metadata

`ReactiveQueryResult.metaData()` returns `Mono<QueryMetaData>`. Metadata is normally ready **only after rows are consumed**. When a small response needs both rows and metadata, consume rows first and read metadata afterward—never demand metadata beforehand.

## 36. Reactive Hydration of Search Hits Must Preserve Order

When Search returns hits ranked by relevance:

~~~text
A(score=3.9), B(score=3.2), C(score=2.4)
~~~

and you write:

~~~java
Flux.fromIterable(hits)
        .flatMap(hit -> getCurrentCard(hit.id()), 16);
~~~

KV GETs can return B and C before A, destroying UI relevance order.

Use:

~~~java
Flux<RankedProductCard> ordered =
        Flux.fromIterable(hits)
                .flatMapSequential(
                        hit -> getCurrentCard(hit.id())
                                .map(card -> new RankedProductCard(
                                        card.id(), card.name(),
                                        card.priceCents(),
                                        card.currency(), hit.score())),
                        16);
~~~

`getCurrentCard(...)` is an **application helper** returning `Mono<ProductCard>`, not a built-in SDK method.

Notes:

- `flatMapSequential` preserves **output ordering**, not a snapshot across KV reads.
- When an ID was deleted, decide whether to skip or log/error; do not let one 404 break the whole stream if UI tolerates partial hits.
- When a Product belongs to another tenant or is inactive, fail closed or filter out per contract.
- If a Search index spans multiple collections, route hydration by trusted keyspace, not ID alone.
- Bound concurrency and hit counts; a 20-hit page must never fan out thousands of requests.
- Never treat stale Search fields as source of truth for prices or permissions.

## 37. Mappers Must Never Bypass Access Boundaries

Suppose the SDK reads body:

~~~json
{
  "tenantId": "tenant-01",
  "name": "Coffee",
  "priceCents": 145000,
  "costPriceCents": 90000,
  "internalNotes": "Private-contract supplier"
}
~~~

The public DTO should expose only:

~~~java
public record PublicProduct(
        String id,
        String name,
        long priceCents) {}
~~~

Returning raw `JsonObject` straight from a controller leaks `costPriceCents` and `internalNotes` even though the SQL++/SDK read succeeded.

Rules:

1. Extract the tenant from the authenticated context—never trust a request-supplied `tenantId`.
2. Queries must filter by tenant, and key-based gets must also authorize access.
3. Mappers project **allowlisted fields**—never serialize raw document bodies.
4. Never call `row.toMap()` and return the full map unfiltered.
5. Never expose Search highlights or stored fields belonging to another tenant.
6. Never mix diagnostic metadata, PII, or sensitive errors into public DTOs.
7. Never let users pick arbitrary field names or sort expressions without an allowlist.
8. Even when the app uses a broad SDK service account, business authorization remains mandatory.
9. Test keys with valid format that belong to a different tenant.

**Data mapping is a security enforcement boundary**, not merely a technical conversion step.

## 38. Schema Evolution and Versioned Mappers

Stored JSON may contain:

~~~json
{
  "schemaVersion": 1,
  "product_name": "Coffee",
  "priceCents": 145000
}
~~~

or:

~~~json
{
  "schemaVersion": 2,
  "name": "Coffee",
  "priceCents": 145000,
  "currency": "VND"
}
~~~

If the application supports both:

~~~java
public ProductCard mapVersioned(
        String id,
        JsonObject row) {

    Integer version = row.getInt("schemaVersion");

    if (version == null || version == 1) {
        return mapV1(id, row);
    }
    if (version == 2) {
        return mapV2(id, row);
    }
    throw new IllegalArgumentException(
            "Unsupported product schemaVersion");
}
~~~

`mapV1`/`mapV2` are **application mappers** that must be implemented and tested, not SDK APIs.

Avoid scattering fallbacks like `getString("name") != null ? ... : getString("product_name")` across the codebase; doing so can mistake valid null values for missing fields or mask incomplete migrations.

Centralize versioned translation in one place, maintain test fixtures covering all versions, and plan retirement of legacy schemas. Whenever Spring Data `@Field` mappings change, update raw SDK mappers too.

## 39. When to Choose a Custom Serializer vs. Manual Mapper

Two main approaches:

**A. Explicit mapper in the adapter**

Best when:

- Results contain just a few fields or aliases.
- DTOs differ from entities.
- Strict validation is needed for money, dates, or statuses.
- Versioning or schema evolution is required.
- One service reads KV, SQL++, and Search hits with varied shapes.
- Tight control over exposed fields and per-item errors is critical.

**B. Custom SDK `JsonSerializer`/`Transcoder`**

Best when:

- Many DTOs/POJOs share uniform JSON serialization conventions.
- Support for Java time, custom modules, or an alternate JSON library is needed.
- Non-JSON documents or raw byte formats are required.
- Profiling proves serialization is a real bottleneck.
- The team can govern serializer configuration across the cluster/environment.

A custom SDK serializer **still does not replace Spring Data entity mapping** or callbacks. Never write a custom serializer just to bypass adapter validation; serializers handle bytes and objects, while **domain semantics** belong in the application layer.

## 40. Non-JSON Documents and `RawJsonTranscoder`

Couchbase can store non-JSON strings and binary payloads. The SDK supports custom transcoders:

~~~java
import com.couchbase.client.java.codec.RawJsonTranscoder;

GetResult result = collection.get(
        id,
        getOptions()
                .transcoder(RawJsonTranscoder.INSTANCE));

String json = result.contentAs(String.class);
~~~

`RawJsonTranscoder` requires data stored with the **JSON common flag** and returns raw JSON text; decode and validate the string with an appropriate serializer if a DTO is needed.

For raw binary:

~~~java
import com.couchbase.client.java.codec.RawBinaryTranscoder;

GetResult result = collection.get(
        id,
        getOptions()
                .transcoder(RawBinaryTranscoder.INSTANCE));

byte[] bytes = result.contentAs(byte[].class);
~~~

Never call `contentAsObject()` on binary data expecting a JSON object. SQL++, Search, and Analytics primarily operate on JSON data and do not automatically make raw binary documents searchable or queryable.

**Do not adopt `RawJsonTranscoder` to "speed up" every entity** without verifying flags, serializers, and system mappings. Using the wrong transcoder can break decoding or silently alter storage format on writes.

## 41. Mapping Errors: Never Turn Failures into Empty Lists

Possible failure modes:

| Layer | Example | Proper Handling |
| --- | --- | --- |
| KV | `DocumentNotFoundException` | NotFound per contract |
| KV/SQL++ | Timeout / permission error | Technical failure; never pretend data is absent |
| SDK decoding | `DecodingFailureException` | Mapping / schema error |
| JSON shape | `SELECT p` while mapper expects top-level `name` | Fix SQL++ or mapper |
| Numeric | `priceCents` is decimal or overflows | Validation failure |
| Date | Timestamp has invalid format/timezone | Validation failure |
| Enum | Unsupported new value | Version policy or quarantine |
| Search | Hit lacks stored field | Fix index mapping or hydrate |
| Search | Non-empty `metaData().errors()` | Potentially incomplete result; follow explicit policy |
| Analytics | Ingestion lag | Freshness policy; do not confuse with mapping error |
| Security | Row from another tenant | Fail closed and audit |
| Reactive | Mapper throws | Propagate pipeline error; never swallow with global `Mono.empty()` |

Dangerous:

~~~java
try {
    return result.rowsAsObject().stream()
            .map(mapper::map)
            .toList();
} catch (Exception ignored) {
    return List.of();
}
~~~

An empty response can be a legitimate business result. Swallowing all exceptions disguises schema or permission bugs as "zero rows" and makes reconciliation nearly impossible.

If business rules permit skipping malformed records (best-effort import), emit **per-row outcomes** with source key/row index, error category, and quarantine/checkpointing—never drop records silently.

## 42. Performance and Memory During Conversion

`QueryResult.rowsAsObject()`/`rowsAs(...)` in the **blocking SDK** returns a `List` and materializes all rows on the client. For small bounded APIs this is convenient; for multi-million-row reports:

- Enforce `LIMIT`, paging, or batching in the query where appropriate.
- Use reactive `rowsAsObject()`/`rowsAs(Class<T>)` to stream rows.
- Never call `collectList()` on an unbounded stream.
- Keep mappers pure and lightweight; if calling KV inside, bound concurrency.
- Use slim projections to avoid decoding unused fields.
- Avoid redundant conversions (`JsonObject` → map → JSON string → POJO → API JSON).
- When choosing direct `rowsAs(Class<T>)`, benchmark actual allocation savings rather than assuming it is always faster.
- For money and large numbers, prioritize correctness ahead of micro-optimizations.
- Logging large JSON bodies risks PII leaks and adds CPU/I/O overhead.

### Locating Bottlenecks

| Where Is Slowness Observed? | What to Inspect |
| --- | --- |
| Query server | GSI/indexes, `EXPLAIN`, metrics, scan consistency |
| JSON decoding | Serializer/mapper CPU, allocations, GC |
| Hydration | KV get count, concurrency, not-found rate |
| Reactive stream | Backpressure, slow consumers, cancellations |
| HTTP response | JSON serialization, payload bytes, client network |
| Search | Index lag, scoring/facets cost, partial errors |
| Analytics | Ingestion lag, query compute, datasets |

Never swap SDK serializers to fix a full-scan query, and never raise concurrency indefinitely when the bottleneck is a hotspot or oversized payload.

## 43. Table-Driven Mapper Unit Tests

For `ProductCardMapper`, test fixtures such as:

| Case | JSON Input | Expected Outcome |
| --- | --- | --- |
| Standard | string `name`, integer `priceCents`, string `currency` | Valid DTO |
| Missing name | No `name` | Validation error |
| Null name | `"name":null` | Validation error |
| Empty name | `"name":""` | Validation error per policy |
| Missing price | No `priceCents` | Validation error |
| Fractional price | `"priceCents":10.5` | Rejected, not rounded |
| Numeric string | `"priceCents":"100"` | Rejected if numeric contract enforced |
| Negative price | `"priceCents":-1` | Rejected |
| Unknown currency | `"currency":"XYZ"` | Verify policy |
| Unknown category | `"category":"MATCHA"` | Version/enum policy |
| Invalid date | `"createdAt":"tomorrow"` | Validation error |
| V1/V2 schema | Different field names | Handled by versioned mapper |
| Extra sensitive field | `internalNotes` present | Omitted from public API DTO |

Direct unit test example:

~~~java
@Test
void mapsNormalProductCard() {
    JsonObject json = JsonObject.create()
            .put("name", "Coffee")
            .put("priceCents", 145000L)
            .put("currency", "VND");

    ProductCard card = new ProductCardMapper()
            .fromJson("product::1", json);

    assertEquals("product::1", card.id());
    assertEquals(145000L, card.priceCents());
}
~~~

Adapt JUnit/SDK imports and class declarations to your project layout. Mapper unit tests **do not require Couchbase Server**, yet do not replace full converter/SDK integration tests.

## 44. Integration Tests for SDK, Spring Data, and JSON Schema

The suite should include:

1. **KV**: insert a Product JSON, read via SDK `get` → correct DTO, ID from key, CAS from `GetResult`.
2. **Spring Repository**: save an entity with `@Field("product_name")`, verify raw field via SDK, read back via Repository and confirm domain property matches.
3. **Optimistic locking**: SDK snapshot CAS → concurrent writer updates → replace with stale CAS must conflict.
4. **Expiry**: when needed, read with `withExpiry(true)` and verify explicit expiry metadata mapping.
5. **SQL++**: aliased `SELECT`, `SELECT p`, `SELECT RAW p`, `SELECT RAW COUNT`, and `GROUP BY` return expected shapes.
6. **Numeric**: JSON integers, decimals, and overflows; no silent precision loss from unboxing or coercion.
7. **Nested**: optional seller/tags, `NULL`/`MISSING`, JSON arrays, and unknown enums.
8. **Search**: index with stored fields maps ID/score; index without stored fields triggers hydration policy.
9. **Search freshness**: after updating `active`/price, Search may return stale hits while KV hydration enforces live state.
10. **Analytics**: aggregate DTOs and ingestion lag distinct from Query Service.
11. **Multi-tenant**: key exists in another tenant; mapper never leaks data.
12. **Reactive**: rows convert to `Flux` in contracted order and mapper errors propagate cleanly.
13. **Metadata**: Query, Analytics, and Search are never forced into one shared metadata schema.
14. **Wrong keyspace**: identical IDs across two collections never cross-read.
15. **Errors**: timeouts and permission failures never turn into empty DTOs.

Run tests against real Couchbase with pinned versions to verify SDK serializers and Spring mappings—never rely solely on Java mapper unit tests to claim end-to-end correctness.

## 45. Case Study: Data Loss from Saving a Projection as an Entity

Suppose a service stores:

~~~json
{
  "tenantId": "tenant-01",
  "name": "Coffee",
  "priceCents": 145000,
  "currency": "VND",
  "description": "Natural roast",
  "inventory": 99
}
~~~

To save bandwidth, a developer queries:

~~~sql
SELECT META(p).id AS id,
       p.name AS name,
       p.priceCents AS priceCents
FROM `shop`.`catalog`.`products` AS p
WHERE META(p).id = $id;
~~~

Then constructs a `ProductEntity` with those three fields and calls:

~~~java
repository.save(partialEntity);
~~~

**Risk:** `currency`, `description`, and `inventory` were absent from the projection and can be wiped or overwritten depending on converter/save semantics. CAS/version may also be missing or mismatched.

Better design:

- Map projections to **ProductCard / read-only DTOs**—never save them.
- When editing is needed, load the **full** entity with `@Version` via Repository/Template, then apply domain updates.
- Or use SDK `mutateIn` for specific paths, or full-body CAS replace with full validation.
- Enforce tenant authorization at mutation time.
- Test concurrent updates and fields absent from the UI.

**Lesson:** Projection optimization is a **read-path** optimization. It never turns a partial view into a valid write aggregate/entity.

## 46. Code Review Checklist

### Result Definitions

- [ ] Clearly distinguishes KV `GetResult`, SQL++ `QueryResult`, Analytics `AnalyticsResult`, and Search `SearchResult`.
- [ ] DTOs have clear names and scopes; aggregates and Search hits are never forced into entities.
- [ ] ID, CAS, expiry, and query diagnostics come from the proper metadata sources.
- [ ] `SELECT` aliases and DTO fields are tested together.
- [ ] `SELECT RAW` scalars, objects, and arrays decode per their exact shape.
- [ ] Mappers handle null, missing, and defaults explicitly without unsafe unboxing.
- [ ] Money, decimals, timezones, and enums are validated per domain rules.
- [ ] Nested JSON and relationships have explicit schemas and authorization checks.

### Spring Data and Write Safety

- [ ] Team accounts for differences between SDK serializers and Spring `CouchbaseConverter`.
- [ ] `@Field`, `@Version`, auditing, and TTL are never assumed to auto-run on raw SDK calls.
- [ ] Partial projections are never saved as full entities.
- [ ] Conditional writes use CAS or transactions per invariants.
- [ ] Raw `JsonObject` containing internal fields is never returned from APIs.
- [ ] Tenant authorization is enforced on both queries and KV hydration.
- [ ] Decoding and permission errors are never swallowed into empty lists.

### Reactive, Observability, and QA

- [ ] Reactive mapping never blocks the event loop.
- [ ] Queries/streams enforce server-side limits or batching strategies.
- [ ] Async hydration preserves relevance order when needed.
- [ ] Search partial errors and freshness are handled explicitly.
- [ ] Analytics ingestion lag is never mistaken for a mapping bug.
- [ ] Metrics never attach PII or document IDs as high-cardinality labels.
- [ ] Unit tests cover schema variants and integration tests run against real Couchbase.
- [ ] Compatibility tests cover your pinned serializer, SDK, and Spring Data versions.

## 47. Hands-On Exercise

**Part A — KV Mapper**

1. Create `shop.catalog.products` and seed at least 10 Products with Vietnamese names, VND currency, and UTC `createdAt`.
2. Build `ProductCardMapper` validating name, price, and currency.
3. Use the Spring-managed `Cluster` and `Collection.get(id)`.
4. Return `ProductCard`, taking the ID from the document key rather than a non-existent body field.
5. Build `ProductSnapshot` containing body and CAS; test conditional replace with CAS.
6. Test documents missing name/price, containing null fields, or having decimal prices.
7. Read expiry metadata via `withExpiry(true)` if supported by your deployment.
8. Compare raw SDK mapping with Spring Data `@Field`/`@Version`.

**Part B — SQL++ and Analytics**

1. Write a projection query including `META(p).id AS id`.
2. Map via `rowsAsObject()` and compare with `rowsAs(ProductCard.class)`.
3. Compare `SELECT p`, `SELECT RAW p`, and a flat projection.
4. Use `SELECT RAW COUNT(*)` and decode the scalar rather than a `JsonObject`.
5. Run `GROUP BY category` returning `CategorySummary`, not an entity.
6. Run an Analytics aggregate; document ingestion freshness and the report DTO.
7. Confirm `QueryMetrics.resultCount` is not the business total.

**Part C — Search and Hydration**

1. Create an FTS index with stored field `name` and query 20 hits.
2. Map hits to `ProductSearchHit(id, score, name)`.
3. Remove `name` from stored fields and implement KV hydration.
4. Simulate a stale index after updating `active`/price; hydrate current bodies and re-check permissions.
5. Use reactive `flatMapSequential` to preserve Search relevance order.
6. Check partial Search errors whenever completeness is required.
7. Never insert HTML `fragments` into the DOM without sanitization.

**Part D — Quality and Security Testing**

1. Write a table-driven test suite covering missing/null/number/enum/timezone cases.
2. Build a `schemaVersion` V1/V2 mapper and test migration.
3. Test a key belonging to another tenant and verify it is never returned.
4. Verify public DTOs omit `costPrice` and `internalNotes`.
5. Test a SQL++ query with a wrong alias and observe the mapping failure.
6. Test differing SDK vs. Spring Data decoders/serializers.
7. Run large queries and observe heap/GC under blocking vs. reactive execution.
8. Write an ADR deciding between explicit mappers and direct SDK DTO mapping per use case.

### Self-Check Questions

1. In what components does KV `GetResult` differ from SQL++ `QueryResult`?
2. Why do document ID and CAS not necessarily live inside the JSON body?
3. Does `contentAs(ProductBody.class)` automatically apply Spring Data `@Field`/`@Version`?
4. How do `SELECT p` and `SELECT RAW p` differ in JSON shape?
5. When should you use `rowsAsObject()` vs. `rowsAs(Class<T>)`?
6. What does `TypeRef<Map<String, Object>>` represent in `rowsAs`?
7. Why cannot `SELECT RAW COUNT(1)` be read with `getLong("total")` on a `JsonObject`?
8. How do `MISSING` and `NULL` differ inside a mapper?
9. How can `getLong` be dangerous if a JSON number contains decimals?
10. Why should `BigDecimal.valueOf(cents, 2)` never be applied blindly to every currency?
11. Why must a pod's local timezone never govern business date bucketing?
12. Where does Search `fieldsAs(JsonObject.class)` obtain its fields?
13. Does a Search hit contain an entity CAS ready for `repository.save`?
14. Why must KV hydration after Search re-verify `active`, tenant, and price?
15. Does Analytics `GROUP BY` emit one row per document or one row per group?
16. Where does `LookupInResult.contentAs(index, ...)` read from?
17. Is `CounterResult.content()` a JSON object?
18. Does reactive `flatMap` hydration preserve relevance ordering?
19. Why does `collectList()` on large results cause memory pressure?
20. Should mapping errors be turned into empty lists?
21. How does `schemaVersion` help manage migrations and unknown fields?
22. Why must partial projections never be passed to `repository.save(...)`?
23. What tests ensure direct SDK reads never leak another tenant's data?
24. When should you prefer a custom SDK serializer over an application mapper?

## 48. Official Documentation and Version Cross-Check

- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `GetResult`, CAS, expiry, and document reads.
- [Java SDK API — GetResult](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/GetResult.html): `contentAsObject`, `contentAs(Class)`, `contentAs(TypeRef)`, `cas`, and `expiryTime`.
- [Java SDK API — JsonObject](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/json/JsonObject.html): `getLong`, `getString`, `containsKey`, null, and JSON type conversions.
- [Couchbase Java SDK — Transcoders and Non-JSON Documents](https://docs.couchbase.com/java-sdk/current/howtos/transcoders-nonjson.html): `JsonTranscoder`, `JsonSerializer`, `RawJsonTranscoder`, custom Jackson, and binary formats.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `QueryResult`, parameterized queries, query options, and reactive rows.
- [Java SDK API — QueryResult](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryResult.html): `rowsAsObject`, `rowsAs(Class)`, `rowsAs(TypeRef)`, and `metaData`.
- [Java SDK API — TypeRef](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/codec/TypeRef.html): generic JSON deserialization.
- [Couchbase Java SDK — Analytics](https://docs.couchbase.com/java-sdk/current/howtos/analytics-using-sdk.html): `AnalyticsResult`, `rowsAs`, and Analytics metadata.
- [Couchbase Java SDK — Search](https://docs.couchbase.com/java-sdk/current/howtos/full-text-searching-with-sdk.html): `SearchResult`, `SearchRow`, `fieldsAs`, highlights, and partial errors.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `LookupInResult`, path indexes, and CAS.
- [Couchbase Java SDK — Async and Reactive APIs](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html): reactive queries, streaming, backpressure, and bounded KV fan-out.
- [Spring Data Couchbase — Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): document/entity mapping, metadata, and annotations.
- [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): entity reads, optimistic locking, and lifecycle.
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `CouchbaseTemplate` and mapping when lower-level APIs are needed.

**Version notes:** Examples target **Couchbase Java SDK 3.x** with compatible Spring Data Couchbase releases. Package/class names, deserialization behavior, `@Field`/converters, `GetOptions.withExpiry`, and `LookupInResult` depend on your pinned dependencies and Server version. Before adopting in production, verify imports, JSON schemas, serializers, RBAC, and integration tests on a real deployment. Technical/editorial Content QA takes place in the testing phase after authoring.

> **Key Takeaway:** Never convert every SDK result into an entity. For KV, take **ID and CAS from metadata**; for SQL++, understand **aliases and `SELECT RAW` shapes**; for Analytics, map **aggregate DTOs**; for Search, keep **hit IDs/scores** and hydrate when live state is needed. Distinguish SDK serialization from Spring Data conversion, validate missing/null/numeric/timezone values, never save partial projections, never expose sensitive fields, and never swallow mapping errors. **A clean adapter is the boundary keeping data accurate and applications maintainable.**
