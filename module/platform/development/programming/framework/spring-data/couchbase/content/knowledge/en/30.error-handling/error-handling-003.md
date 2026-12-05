# Mapping Errors, Conversion Errors, and Invalid Data in Spring Data Couchbase

> **Goal:** Distinguish JSON decoding errors, document-to-entity mapping errors, type conversion errors, and validation errors; pinpoint where failures arise when using Spring Data Couchbase Repositories, `CouchbaseTemplate`, SQL++, or the direct SDK; and design entities, custom converters, schema versioning, corrupt-document workflows, logging, and tests without hiding broken data or unintentionally overwriting documents.

In the **SPRING_DATA_COUCHBASE** module, the data access layer maps Couchbase documents to Java via **document mapping**, Repositories, `CouchbaseTemplate`, and **SQL++** (formerly N1QL) queries. Data is organized by **bucket/scope/collection**, with ID, CAS, and TTL. When evolving schemas, introducing new enums, or changing data types, errors can occur **after Couchbase Server has already returned the document successfully**. These are not necessarily connectivity failures, missing indexes, missing documents, or version conflicts.

An error like "Unable to read Product" can stem from distinct situations:

- Couchbase returned a **non-JSON body** or JSON that cannot be decoded in the format the SDK expects.
- The JSON is valid, yet a field like `price` holds the string `"unknown"` while the entity expects a `Long`.
- The JSON is valid and field types match, yet the Java constructor/`record` rejects `null` or misses a required argument.
- Data maps into Java **without technical errors**, yet violates business invariants: `price < 0`, `stock < 0`, or invalid `tenantId`.
- SQL++ returned a **projection lacking sufficient metadata** to hydrate a full entity with `@Id`/`@Version`.
- A document created via SDK/Workbench carries a type discriminator (`_class` or another configured field) that is **incompatible** with the Spring Data mapper.

**Core principle:** **"Readable JSON" does not mean "constructible entity"; "constructible entity" does not mean "business-valid data"**. Each boundary needs its own diagnostic and recovery strategy.

## 1. Diagram of Document Read/Write Stages

```mermaid
flowchart TD
    A["KV get or SQL++ Query"] --> B["SDK receives document bytes / query row"]
    B --> C{"JSON / transcoder decode succeeded?"}
    C -->|No| C1["Serialization / decoding / payload error"]
    C -->|Yes| D["JsonObject / CouchbaseDocument"]
    D --> E{"MappingCouchbaseConverter builds entity?"}
    E -->|No| E1["Constructor / property / conversion / type alias error"]
    E -->|Yes| F["Java Product"]
    F --> G{"Validation / invariants / permissions valid?"}
    G -->|No| G1["Validation / domain error"]
    G -->|Yes| H["Service processes data safely"]
```

On the write path, the flow reverses:

```text
Java entity
   → configured validation/callbacks
   → MappingCouchbaseConverter / custom writing converters
   → JSON/transcoder
   → Couchbase SDK
   → bucket.scope.collection
```

Reads may succeed while writes fail, or vice versa. For instance, a custom `@ReadingConverter` might handle a special legacy string while lacking a symmetric converter to write back the new type.

| Stage | Task | Failure modes to consider |
| --- | --- | --- |
| Source selection | Bucket/scope/collection, ID, or SQL++ `FROM` | Wrong keyspace, permissions, missing document |
| SDK decode | Bytes → JSON/`JsonObject`/POJO | Non-JSON payload, wrong serializer/transcoder |
| Spring Data mapping | JSON + metadata → entity | Wrong field name, type alias, constructor, field type |
| Value conversion | JSON value → Java type | Incompatible `String`/`Number`/`Enum`/`UUID`/value object |
| Validation | Entity/DTO → business rules | Missing required fields, negative numbers, cross-field rules |
| Document write | Entity → JSON bytes | Failing writing converter, unserializable value |
| SQL++ projection | Query row → DTO/entity | Aliases, missing ID/CAS, unexpected result shape |

## 2. Sample Dataset Used Throughout This Guide

Suppose an application sells products with bucket `catalog`, scope `commerce`, and collection `products`. **Standard document** for ID `product::KB-101`:

```json
{
  "_class": "catalog-product",
  "schemaVersion": 2,
  "sku": "KB-101",
  "name": "TKL Mechanical Keyboard",
  "priceMinor": 1450000,
  "stock": 12,
  "active": true,
  "tenantId": "shop-a",
  "tags": ["mechanical", "gaming"],
  "specs": {
    "connection": "wired",
    "layout": "TKL"
  }
}
```

Suppose the system also holds legacy or broken documents:

**ID `product::KB-OLD` — legacy `price` field stored as a string:**

```json
{
  "_class": "catalog-product",
  "schemaVersion": 1,
  "sku": "KB-OLD",
  "name": "Old keyboard",
  "price": "850000",
  "stock": 6,
  "active": true,
  "tenantId": "shop-a"
}
```

**ID `product::MS-BAD` — data type errors:**

```json
{
  "_class": "catalog-product",
  "schemaVersion": 2,
  "sku": "MS-BAD",
  "name": "Input-error mouse",
  "priceMinor": "unknown",
  "stock": "many",
  "active": true,
  "tenantId": "shop-a"
}
```

**ID `product::HS-INVALID` — valid JSON, business violation:**

```json
{
  "_class": "catalog-product",
  "schemaVersion": 2,
  "sku": "HS-INVALID",
  "name": "Test headset",
  "priceMinor": -50000,
  "stock": -1,
  "active": true,
  "tenantId": "shop-a"
}
```

These examples use synthetic data. Here `_class` illustrates the discriminator Spring Data may store via `@TypeAlias`; actual type keys, aliases, and mapping behavior must be verified against your project's **converter/version**. When a document is inserted via SDK/Workbench, it **does not automatically run through** Spring Data's mapping callbacks or validation.

### Entity matching the current schema

```java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
@TypeAlias("catalog-product")
@Scope("commerce")
@Collection("products")
public class Product {
    @Id
    private String id;

    @Version
    private long version;

    private Integer schemaVersion;
    private String sku;
    private String name;

    @Field("priceMinor")
    private Long priceInMinorUnits;

    private Integer stock;
    private Boolean active;
    private String tenantId;
    private List<String> tags;
    private ProductSpecs specs;

    public Product() {}

    public String getId() { return id; }
    public Long getPriceInMinorUnits() { return priceInMinorUnits; }
    public Integer getStock() { return stock; }
    public String getTenantId() { return tenantId; }
    // Add getters/setters or constructors per project conventions.
}

public class ProductSpecs {
    private String connection;
    private String layout;
    public ProductSpecs() {}
    // Getters/setters.
}
```

**Note on the Java snippet:** `Product` and `ProductSpecs` are two separate top-level `public class` declarations, so in a real project they must live in **two Java files** or one should be a suitable `static` nested class. `@Field("priceMinor")` maps the **JSON field name** to property `priceInMinorUnits`—it does not convert `"850000"` from the legacy `price` field into a number in `priceMinor`.

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {
}
```

**Goal of the new schema:** `priceMinor` is an integer in the smallest currency unit to avoid currency ambiguity. When dealing with fractional currency units, define conversion, rounding, and range rules explicitly; never use `double` as the source of truth for exact money.

## 3. SDK JSON Decoding Errors Differ from Spring Data Mapping Errors

Couchbase Server stores documents by key. The Java SDK can read the body as a `JsonObject` or via another serializer/transcoder. Spring Data adds a mapping layer to construct Java entities.

### Reading raw JSON with the Couchbase Java SDK

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

Collection products = cluster.bucket("catalog")
    .scope("commerce")
    .collection("products");

GetResult result = products.get("product::MS-BAD");
JsonObject raw = result.contentAsObject();

System.out.println(raw.get("priceMinor"));
System.out.println(raw.get("stock"));
```

If the body is indeed a JSON object, `contentAsObject()` can read it **even when field values have types incompatible with `Product`**. In this example, the SDK returns raw strings `"unknown"` and `"many"`; it has not yet attempted to coerce them into `Long`/`Integer`. If the application calls `raw.getLong("priceMinor")` or `getInt("stock")`, the type mismatch fails inside the SDK getter itself.

### When the body is not a JSON object

If the collection holds **binary/non-JSON** data or a JSON array/scalar instead of an object, `contentAsObject()` can fail due to a **transcoder/shape contract mismatch**. That is neither a SQL++ syntax error nor a `@Version` error. Inspect the content type and codec rather than trying to "tweak `@Field`" to cure undecodable payloads.

### SDK succeeds while Repository fails

```java
// SDK inspects the raw document.
JsonObject raw = products.get("product::MS-BAD")
    .contentAsObject();

// Spring Data attempts to build a Product from the same document.
Product mapped = productRepository.findById("product::MS-BAD")
    .orElseThrow();
```

If no converter supports converting `"unknown"` into `Long`, the Repository step throws a conversion or mapping exception; **no single exception class is guaranteed** across all versions. Conversely, for `product::HS-INVALID`, the mapper can still build a `Product` because `-50000` is a valid Java number, even though business rules forbid negative prices.

### Summary of causes by layer

| Scenario | SDK `contentAsObject` | Repository `findById` | Business validation |
| --- | --- | --- | --- |
| Standard JSON `KB-101` | Normally succeeds | Normally succeeds | Succeeds |
| Invalid string price `MS-BAD` | Can read raw string | May fail conversion or mapping | Never reaches validation |
| `priceMinor = -50000` | Succeeds | May map to `Long` | Must raise domain error |
| Document no longer exists | SDK `DocumentNotFoundException` on `get` | Normally `Optional.empty()` | No object |
| Body is not a JSON object | May fail decode/shape | Typically cannot construct target entity | No object |

**Caution:** "domain-invalid" data without automated validation can pass straight through the Repository and fail later inside a service. A safe system specifies explicitly where validation runs rather than expecting the converter to know every business invariant.

## 4. `MappingCouchbaseConverter` and Entity Construction Mechanics

Spring Data Couchbase uses `MappingCouchbaseConverter`, mapping metadata, and registered converters to turn documents into domain objects. Reading is more than arbitrarily copying a JSON string into a POJO by field name.

```text
Document key, CAS, expiry metadata
                  │
           JSON body + type key
                  │
      CouchbaseMappingContext
                  │
      MappingCouchbaseConverter
           ├─ resolve entity/type alias
           ├─ select constructor/factory
           ├─ read properties from JSON fields
           ├─ convert data types
           └─ populate ID/CAS and properties
                  │
               Product
```

Key steps:

1. **Resolve domain type:** type info in JSON and the target class (`Product.class`) are evaluated by the mapper per configuration.
2. **Instantiate:** uses constructors, factory methods, or property population supported by Spring Data Commons.
3. **Read properties:** locates matching fields, honoring `@Field` and mapping metadata.
4. **Convert values:** transforms JSON types into `String`, `Long`, enums, collections, nested objects, or value objects.
5. **Finalize metadata:** populates document ID and CAS when mapping entities with `@Id`/`@Version`.

On failure, the stack trace may show `MappingCouchbaseConverter`/Spring Data mapping classes even when the root cause is simply **one incompatible JSON value**.

### Distinguishing mapping errors from connectivity errors

| Signal | Where to investigate |
| --- | --- |
| SDK `get` and `contentAsObject` succeed, Repository read fails | Entity mapping, constructors, type conversions, discriminator |
| SDK `get` reports not found | ID, keyspace, TTL, race with delete |
| SDK reports timeout/endpoint unavailable | Network, cluster, deadlines, retries |
| SQL++ `@Query` returns empty | `WHERE` predicates, type filter, index freshness, keyspace |
| SQL++ returns rows, DTO/entity mapping fails | Projection shape, aliases, metadata, or conversion |
| Entity `save` fails before touching SDK | Writing converter, validation/callbacks, or Java code |

Never handle every read error with a single "document not found" branch. A converter failure does not mean the document was deleted; returning HTTP `404` hides broken data and invites another API call to overwrite the same key.

## 5. `@Field`: When the JSON Field Name Differs from the Java Property Name

A common mistake is renaming a Java property and expecting old documents to rename themselves:

```java
@Field("priceMinor")
private Long priceInMinorUnits;
```

This annotation states that **property `priceInMinorUnits` reads/writes JSON field `priceMinor`**. It does not look up the legacy `price` field, nor does it convert `"850000"` into `850000L` without explicit conversion logic.

### Schema upgrade challenge

| Document generation | Actual JSON | Current Java property |
| --- | --- | --- |
| v1 | `"price": "850000"` | `priceInMinorUnits` expects `priceMinor` |
| v2 | `"priceMinor": 1450000` | `@Field("priceMinor")` |
| Broken v2 | `"priceMinor": "unknown"` | No valid price to convert |

If Spring Data reads v1, `priceInMinorUnits` may stay unassigned because **`priceMinor` is missing**, resulting in `null` for `Long`. That is "silent data loss" at the object layer: the converter does not necessarily fail merely because a property is absent in JSON. If the service then substitutes a default `0` and `save`s the entire entity, it can accidentally corrupt the legacy schema.

### Do not assume field aliases are inferred from property names

If an entity declares:

```java
private Long price;
```

while the document stores `unitPrice`, Spring Data will not guess `price == unitPrice`. You must:

- use `@Field("unitPrice")` if the Java property keeps a different name while reading the stored field;
- migrate documents when genuinely changing schemas;
- use a custom converter with a **verified conversion contract** when supporting legacy schemas.

### Nested object types

For the `specs` field:

```json
{
  "specs": {
    "connection": "wireless",
    "layout": "75%"
  }
}
```

The mapper needs to instantiate `ProductSpecs`. If `specs` suddenly holds a string `"wireless"` or an array, the structural shape mismatches the Java object. Depending on the converter, the failure surfaces in nested mapping rather than directly in the `Product` constructor.

Using a boundary DTO variant can help validate structure before constructing domain objects:

```java
public record ProductSpecsDto(
    String connection,
    String layout
) {}
```

**Do not assume Java records automatically solve mapping errors.** Records have canonical constructors and immutable fields; if values are missing/null/wrongly typed, you still need compatibility/validation rules.

## 6. Type Discriminator `_class` and `@TypeAlias`

When a collection stores multiple domain types, Spring Data Couchbase may write a type discriminator field—commonly `_class` by default, or another configured name. Entities can use:

```java
@Document
@TypeAlias("catalog-product")
@Scope("commerce")
@Collection("products")
public class Product {
    // Product fields.
}
```

Document:

```json
{
  "_class": "catalog-product",
  "sku": "KB-101",
  "priceMinor": 1450000
}
```

### Scenarios leading to errors or empty results

- Documents inserted via the SDK lack `_class`; `@Query` with `#{#n1ql.filter}` may **fail to match them**.
- Documents use a legacy alias differing from the current alias; the mapper may not recognize a compatible type.
- The converter's type key was configured to a different name, such as `documentType`; queries hardcoding `_class` break.
- JSON carries type info pointing to an unexpected class; the converter may reject it or map the wrong type.

**Never "fix" this by blindly dropping `#{#n1ql.filter}`.** When a collection holds both `Product` and `Promotion` sharing fields like `sku` and `category`, removing the discriminator can make the Repository attempt to map another document type as `Product`.

### Do not treat the type key as authorization

The type discriminator lets Spring Data distinguish entity types; it **does not prove** the caller is allowed to read the data. A `Product` belonging to tenant `shop-b` is still a `Product`. Tenant queries require explicit tenant predicates and service-level authorization checks, even when every document carries a valid `_class`.

### Warning about untrusted type information

In environments ingesting JSON from multiple sources, never allow external callers to dictate which Java class gets instantiated via an arbitrary type key field. Restrict mapping to application-approved aliases, lock down write permissions, and validate before processing. For legacy documents or unfamiliar type names, run controlled migrations instead of trying to "load any class name" from the body.

## 7. `@Id`, `@Version`, and Non-Body JSON Metadata

A `Product` has:

```java
@Id
private String id;

@Version
private long version;
```

`@Id` represents the document key, while `@Version` typically maps Couchbase **CAS** for optimistic locking. Neither has to be stored as JSON fields named `id` and `version`.

### Why does the SDK see JSON while the Repository entity misses its ID?

SDK:

```java
GetResult current = products.get("product::KB-101");
long cas = current.cas();
JsonObject body = current.contentAsObject();
```

The body may not contain `id`, yet the SDK knows the ID from the `get` argument and CAS from `GetResult`.

When using Spring Data Repository `findById`, the mapper obtains metadata via the KV path. But if you manually write:

```sql
SELECT p.sku, p.priceMinor
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

and attempt to map it into a full `List<Product>`, the query lacks the ID/CAS projection or aliases Spring Data expects.

### Prefer `#{#n1ql.selectEntity}` when returning full entities

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

// Declared inside ProductRepository.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category")
List<Product> findByCategory(
    @Param("category") String category
);
```

`#{#n1ql.selectEntity}` generates `SELECT/FROM` with the entity's required projection; `#{#n1ql.filter}` supplies the type predicate. `$category` is a value parameter binding, **distinct from SpEL `#{...}`**.

If an API only needs SKU/price, use an appropriate DTO/projection rather than relying on a full entity missing metadata. Also do not assume `SELECT *` in SQL++ yields the exact shape expected by `MappingCouchbaseConverter`.

### Risk of re-saving an entity missing ID/CAS

If a partial DTO missing ID or CAS is passed back into `save` as a `Product`, it may be treated as a new document or bypass a required optimistic locking check depending on mapping/new-state detection. Never treat "successfully read a few fields" as sufficient to use an object for updates.

**CAS is an opaque token**, not an edit count, timestamp, or manually incrementable version number. When saving a document based on a prior read, use an API/mapping that preserves CAS explicitly, and handle `OptimisticLockingFailureException`/SDK `CasMismatchException` separately from conversion errors.

## 8. Constructors, Immutable Entities, and `@PersistenceCreator`

Spring Data Commons follows rules to pick a **persistence constructor/factory method** when instantiating entities. A frequent pitfall when migrating from a mutable no-arg class to an immutable class or Java `record` is **failing to align parameter names and order**.

### Simple mutable entity

```java
public class ProductDraft {
    private String sku;
    private Long priceMinor;

    public ProductDraft() {}

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }
    public Long getPriceMinor() { return priceMinor; }
    public void setPriceMinor(Long priceMinor) {
        this.priceMinor = priceMinor;
    }
}
```

For ordinary mutable classes, the mapper can instantiate the object and populate fields afterward. However, when `priceMinor` is absent, `Long` becomes `null` while instantiation still succeeds. **Never equate successful instantiation with successful validation.**

### Java record using its canonical constructor

```java
public record ProductSummary(
    String sku,
    Long priceMinor
) {
    public ProductSummary {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (priceMinor == null || priceMinor < 0) {
            throw new IllegalArgumentException(
                "priceMinor must be non-negative"
            );
        }
    }
}
```

When a mapping path uses a record and its constructor, the record can **actively reject invalid data**. However, when a constructor throws `IllegalArgumentException`, Spring Data may wrap it inside an instantiation/mapping exception; **do not catch only one fixed Java class without inspecting the cause chain**.

A record suited as a DTO may not replace an entity requiring `@Id`/`@Version` or lifecycle callbacks. Choose the model based on access contracts rather than simply minimizing getters/setters.

### Multiple constructors and `@PersistenceCreator`

```java
import org.springframework.data.annotation.PersistenceCreator;

public class ProductSnapshot {
    private final String sku;
    private final Long priceMinor;

    @PersistenceCreator
    public ProductSnapshot(String sku, Long priceMinor) {
        this.sku = sku;
        this.priceMinor = priceMinor;
    }

    public ProductSnapshot(String sku) {
        this(sku, null);
    }

    public String getSku() { return sku; }
    public Long getPriceMinor() { return priceMinor; }
}
```

This annotation tells Spring Data which constructor to use for persistence when multiple candidates exist. Constructor parameters must match properties reliably; Java build flags like `-parameters`, `@ConstructorProperties`, mapping metadata, and property names all affect parameter resolution.

**Common pitfalls:**

- The constructor chosen by Spring Data lacks parameter name metadata.
- Java parameter names do not match property names.
- Constructor requires non-null `Long` while legacy documents lack the field.
- Non-static inner classes require an outer instance and cannot be instantiated like standalone POJOs.
- Immutable fields are omitted from the persistence constructor, leaving the mapper no way to populate them.
- Business constructors trigger side effects or remote calls, failing during document reads.

**Recommendation:** persistence constructors should focus on constructing a valid object from provided data; avoid network queries, event publishing, or writes inside constructors so reads never trigger unexpected side effects.

## 9. `NULL`, `MISSING`, and Java `null`

Couchbase JSON distinguishes between **a missing field** and **a field present with value `null`**:

```json
{
  "sku": "KB-A",
  "discount": null
}
```

vs.

```json
{
  "sku": "KB-B"
}
```

In the first document, `discount` exists as JSON `null`; in the second, `discount` is **MISSING**. When mapped to a Java reference property, both cases **may yield Java `null`** depending on converter/defaults, erasing the distinction inside the object.

### Standard SQL++ comparisons

```sql
SELECT META(p).id AS id, p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS NULL;
```

```sql
SELECT META(p).id AS id, p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS MISSING;
```

```sql
SELECT META(p).id AS id, p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS VALUED;
```

`IS VALUED` targets values that are neither `NULL` nor `MISSING`. Never write `discount = NULL` to check `IS NULL`; SQL++ three-valued logic for unknown/null/missing does not behave like ordinary number/string equality.

### Java primitives carry default-value risks

| Java type | When field is absent | Risk |
| --- | --- | --- |
| `Long` | May be `null` | Must check before arithmetic |
| `long` | May default to `0` or fail when constructor requires a value | Confuses "missing price" with "price 0" |
| `Boolean` | May be `null` | Distinguishes unknown from `false` |
| `boolean` | May default to `false` | Confuses missing legacy flag with disabled |
| `Integer` | May be `null` | Avoid assuming `stock = 0` when data is undefined |
| `int` | May default to `0` | Can silently mask invalid data |

Exact behavior depends on constructors/mapping; **do not assume primitives never throw errors**. For fields that must distinguish *missing/unknown* from legitimate `0/false`, use wrapper or explicit domain types, explicit validation, and schema migrations.

### When to use `Optional<T>` on fields?

`Optional` fits **search result** boundaries (`repository.findById`). Do not assume every entity property should be `Optional<T>` or that all converters handle it uniformly. For long-lived JSON schemas, prefer nullable fields with explicit contracts or value objects, converting to DTOs with explicit absence semantics in the service layer.

## 10. Number/String/Boolean Type Mismatches and Overflow

Couchbase stores numbers as JSON numbers; Java has multiple numeric types with distinct bounds. Some converters may coerce numeric strings into numbers, yet you should not **rely** on that as a canonical schema.

| JSON value | Java target | Risk |
| --- | --- | --- |
| `1450000` | `Long` | Usually works within range |
| `"1450000"` | `Long` | Converter may coerce, but schema is inconsistent |
| `"unknown"` | `Long` | Conversion error |
| `1.75` | `Integer` | Truncation, rejection, or unexpected conversion rules |
| Oversized number | `Integer`/`Long` | Overflow / range error |
| `true` | `Boolean` | Works |
| `"true"` | `Boolean` | Should not be relied on as canonical schema |
| `[]` | `String` | Structure/type error |
| `{"amount":100}` | `Long` | Cannot coerce an object into a scalar number |

### Validation at the API boundary

If an HTTP client sends `priceMinor`:

```java
public record CreateProductRequest(
    String sku,
    Long priceMinor,
    Integer stock
) {}
```

Deserializing HTTP JSON into the DTO is the web serializer's responsibility. Then the service validates invariants:

```java
public static void validateCreateProduct(CreateProductRequest request) {
    if (request.sku() == null || request.sku().isBlank()) {
        throw new IllegalArgumentException("sku is required");
    }
    if (request.priceMinor() == null || request.priceMinor() < 0) {
        throw new IllegalArgumentException("invalid price");
    }
    if (request.stock() == null || request.stock() < 0) {
        throw new IllegalArgumentException("invalid stock");
    }
}
```

**Never pass HTTP DTOs straight to the Repository assuming Couchbase will reject negative prices.** Couchbase as a document store has no built-in knowledge of `Product` domain invariants. Apply an equivalent validation boundary to messages consumed from queues or batch imports.

### Never use `double` for exact money

`double` is binary floating point and introduces decimal representation errors. For money, prefer one of:

1. Store **integer minor units** (e.g., VND per application convention) as a JSON number within `Long` range.
2. Store decimals using an explicit string schema or supported representation backed by `BigDecimal` and a verified converter, with defined rounding/scale rules.

If v1 stored `price` as `"850000"` and v2 stores `priceMinor` as a number, execute a **`schemaVersion`-driven migration** rather than assuming a global converter can guess formats across every entity.

## 11. Stale Enums in Legacy Data

Suppose the Java schema defines:

```java
public enum ProductStatus {
    DRAFT,
    ACTIVE,
    ARCHIVED
}
```

New JSON stores:

```json
{
  "status": "ACTIVE"
}
```

Yet legacy JSON stored `"PUBLISHED"`, a value no longer in the enum. If name-based enum conversion does not recognize the old value, mapping can fail (for example with `IllegalArgumentException`/a conversion exception in the cause chain).

### Never map all unknown values to `ACTIVE`

```java
// Easy way to break business semantics: every unknown string becomes ACTIVE.
ProductStatus value = ProductStatus.ACTIVE;
```

If legacy statuses are not well understood, defaulting to active can put discontinued products back on sale on the storefront. Choose an evidence-based policy:

- Migrate `PUBLISHED` → `ACTIVE` if genuinely domain-equivalent.
- Migrate `DISCONTINUED` → `ARCHIVED` if specified by the new contract.
- For unrecognized values, reject cleanly or route to a quarantine queue instead of defaulting to the most permissive state.

### When an enum comes from API input

If a client submits an unrecognized status, return a validation error (`400`) listing valid public values. If data **already stored in the database** holds an unrecognized enum, that is an **internal schema/data-quality incident**, not a `400` error to blame on a caller reading the Product.

## 12. Dates, Times, and Timezones in Converters

Projects may store `createdAt` as epoch milliseconds, ISO 8601 strings, or converter-defined formats. If a Java property changes to `Instant`/`LocalDateTime`, verify which timezone legacy records carry.

For example:

```json
{
  "createdAt": "2026-11-25T08:00:00Z"
}
```

compared with:

```json
{
  "createdAt": "2026-11-25T08:00:00"
}
```

The first string has an explicit UTC offset, while the second is a local datetime **without an offset**. Using a converter that implicitly falls back to `ZoneId.systemDefault()` can turn identical JSON into different instants across containers/hosts running in different timezones.

### Recommendations

- Standardize timestamps as **UTC `Instant`** or an explicit, consistent epoch unit.
- Distinguish **absolute instants** from **business local wall-clock times** (e.g., a store opens at 08:00 in its local timezone).
- Pick converters matching the stored representation and test across multiple timezones.
- When changing time schemas, write a migration instead of configuring a converter to "guess" legacy strings against today's date.

**Note:** Spring Data provides default time converters; do not assume all Java time types serialize identically if your project overrides converters or uses a custom SDK serializer. Verify against your exact runtime version and configuration.

## 13. Custom Converters: Use in the Right Place, Never Hide Broken Data

Spring Data supports custom conversions to map between **domain types** and **storage types**. In Spring Data Couchbase, `CouchbaseCustomConversions` registers converters, and `@ReadingConverter` / `@WritingConverter` clarify **conversion direction**.

A well-designed converter has:

1. **Specific source and target types**, avoiding broad capture of every `String`/`Number` in the application.
2. **Deterministic conversion rules**; never make HTTP calls or depend on external state.
3. **Validation of invalid values**, failing clearly at the domain/conversion boundary.
4. **Appropriate round-trip symmetry** when reading and re-writing the same type.
5. **Tests covering legacy data**, null/missing, malformed inputs, overflow, and Unicode.

### Example: `ProductCode` value object

Suppose Product SKU is stored as a JSON string while the domain uses a value object:

```java
public record ProductCode(String value) {
    public ProductCode {
        if (value == null || !value.matches("[A-Z0-9-]{2,40}")) {
            throw new IllegalArgumentException(
                "Invalid product code"
            );
        }
    }
}
```

Reading converter:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class ProductCodeReadConverter
        implements Converter<String, ProductCode> {

    @Override
    public ProductCode convert(String source) {
        return new ProductCode(source);
    }
}
```

Writing converter:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class ProductCodeWriteConverter
        implements Converter<ProductCode, String> {

    @Override
    public String convert(ProductCode source) {
        return source.value();
    }
}
```

If an entity declares a `ProductCode` property, the registered converters read and write the JSON string representation as supported by Spring Data. Inputs where `sku` is a number/array or invalid string require explicit handling rather than silently coercing into a valid SKU.

### Registering converters with Couchbase

In modern Spring Data Couchbase APIs, you can construct custom conversions like this:

```java
import java.util.List;
import org.springframework.data.couchbase.core.convert.CouchbaseCustomConversions;

public final class ProductConversionFactory {
    private ProductConversionFactory() {}

    public static CouchbaseCustomConversions create() {
        return new CouchbaseCustomConversions(
            List.of(
                new ProductCodeReadConverter(),
                new ProductCodeWriteConverter()
            )
        );
    }
}
```

**Note:** instantiating `CouchbaseCustomConversions` only **builds the converter list**; it does not automatically wire it into the mapping pipeline. Register it via the **Spring Data Couchbase configuration hook appropriate for your version** (`AbstractCouchbaseConfiguration` or your project's auto-configuration mechanism), rather than creating an orphan instance or slapping `@Component` on converters expecting automatic discovery.

In some versions, the `customConversions()` configuration hook may return `CustomConversions` (superclass of `CouchbaseCustomConversions`) or use another adapter. Check the exact version's source/API and avoid unintentionally overriding Spring Data's default beans/settings.

### Why never register a global `Converter<String, Long>` to read legacy prices?

A risky design example:

```java
// Warning: do not register globally without scoping analysis.
class EverythingStringToLong
        implements Converter<String, Long> {
    @Override
    public Long convert(String raw) {
        return Long.parseLong(raw);
    }
}
```

This converter is far too **broad** and can apply to unrelated `String→Long` properties, altering mapping behavior application-wide and masking schema-drifted source data.

Better solutions for migrating legacy `price` to `priceMinor`:

- Out-of-band migration keyed by **`schemaVersion`**.
- A dedicated adapter handling **v1 documents** that explicitly converts `price` into minor units with range checks.
- Keep the v2 entity mapping simple, type-safe, and explicit.
- Only use global entity/field custom converters after verifying their scope and semantics in your Spring Data version.

### A working read converter does not prove the write converter is right

A value object might read cleanly from `"KB-101"`, yet if the writing converter accidentally serializes `{"value":"KB-101"}` instead of a string, existing SQL++ queries like `WHERE sku = "KB-101"` will stop matching.

For new converters, test both directions:

```text
Canonical JSON
    └─ read → Java value object
                   └─ write → Canonical JSON
```

Round-tripping must preserve **domain semantics**, not necessarily byte-for-byte JSON, while keeping field names, types, and versions aligned with the contract.

## 14. Validation: API Inputs, Entities, and Stored Data

Bean Validation can guard the HTTP boundary:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;

public record CreateProductRequest(
    @NotBlank String sku,
    @NotBlank String name,
    @NotNull @PositiveOrZero Long priceMinor,
    @NotNull @PositiveOrZero Integer stock
) {}
```

Spring MVC controller:

```java
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {
    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @PostMapping("/products")
    public ProductResponse create(
            @Valid @RequestBody CreateProductRequest request) {
        return service.create(request);
    }
}
```

`ProductService` and `ProductResponse` are application-defined types; this controller illustrates **where validation sits**. In Spring Boot, ensure the corresponding Bean Validation dependency/configuration is present; placing `@NotBlank` without a validator or activation at the call site creates no real barrier.

### What Bean Validation does NOT automatically guarantee

- Does not run when calling SDK `collection.upsert(id, JsonObject)`.
- Does not guarantee legacy documents read through a Repository will **automatically trigger constraint validation**, unless explicit callbacks/validators are configured.
- Does not enforce SKU uniqueness across concurrent documents.
- Does not replace **authorization/tenant** checks.
- Does not protect against type errors if Jackson/HTTP deserialization fails before the validator runs.
- Does not block direct SQL++ DML updates from writing invalid values unless queries check invariants.

### Distinguish client input errors from corrupt stored data

| Where detected | Example | Usually appropriate error response |
| --- | --- | --- |
| HTTP JSON parser | `priceMinor: "abc"` when DTO expects `Long` | `400 Bad Request` |
| Bean Validation at HTTP | `priceMinor: -1` | `400` naming valid public fields |
| Service authorization | Client belongs to another tenant | `403` or non-disclosure policy |
| Spring Data converter on DB read | DB contains `"priceMinor":"unknown"` | Internal data incident; do not blame HTTP caller |
| Domain validation after DB read | `stock = -1` from legacy data | Data quality / domain invariant; fix at source |
| SDK timeout/cluster unavailable | DB unreachable | `5xx` per infrastructure policy |

Never return `400` for a completely valid `GET` request simply because **the stored DB document holds a malformed value**. That is a server-side/data-quality bug requiring internal remediation without exposing raw documents to the user.

### Do not wrap everything in `IllegalArgumentException`

If a converter throws `IllegalArgumentException` while reading an old document, Spring Data may wrap it inside a mapping exception. At the API layer, never blindly catch `IllegalArgumentException` and return `400` without inspecting origin: an error from **internal stored data** differs fundamentally from validation failures on a client DTO.

A clean design separates errors in adapters:

```text
HTTP input invalid → InvalidProductRequest
Stored document invalid → CorruptProductDocument
Mapping configuration invalid → ProductMappingFailure
Infrastructure unavailable → ProductStorageUnavailable
```

These are **application/domain error categories**, not default Spring Data class names.

## 15. Schema Versioning and Migration: Handling Legacy Properly

Document stores like Couchbase do not enforce one uniform schema across every document. Long-lived applications frequently have multiple schema versions coexisting.

```text
v1: price       = "850000" (String)
v2: priceMinor  = 850000   (Number)
v3: priceMinor  = 850000, currency = "VND"
```

A solid migration workflow includes:

1. **Data inventory:** count documents by `schemaVersion`/type/keyspace, including records missing a version.
2. **Define source/target mapping:** what currency unit does v1 `price` use; are there thousands separators or currency symbols?
3. **Validate before transforming:** reject blank strings, overflows, invalid negatives, or non-standard formats.
4. **Make migrations idempotent:** if a document is already v2, do not convert it again.
5. **Handle concurrent writes:** use CAS/transactions or verified dual-write strategies.
6. **Preserve TTL/expiry:** avoid inadvertently altering document lifetimes.
7. **Reconcile post-migration:** counts, checksums/aggregates, sampling, and Repository read tests.
8. **Plan rollback/reconciliation:** decide how to repair records that fail conversion.

### Example v1 → v2 JSON transformation logic

```java
import com.couchbase.client.java.json.JsonObject;

public final class ProductSchemaMigration {
    private ProductSchemaMigration() {}

    public static JsonObject upgradeV1(JsonObject raw) {
        Integer version = raw.getInt("schemaVersion");
        if (version != null && version >= 2) {
            return raw; // Do not re-convert newer documents.
        }

        String oldPrice = raw.getString("price");
        if (oldPrice == null || !oldPrice.matches("[0-9]{1,18}")) {
            throw new IllegalArgumentException(
                "Invalid legacy price representation"
            );
        }

        long converted = Long.parseLong(oldPrice);
        raw.removeKey("price");
        raw.put("priceMinor", converted);
        raw.put("schemaVersion", 2);
        return raw;
    }
}
```

This example assumes v1 stored prices already in **minor units** as non-negative numeric strings. If v1 used major units or another currency, apply explicit scaling and rounding—never blindly append/strip zeros. Note that the method accepts a `JsonObject` and **mutates the passed instance**, so in production either copy the body or document mutability clearly to avoid altering original values before checks finish.

**Never persist migration outputs via unconditional `upsert`** on documents that other writers may update concurrently. For each record, read CAS, build the upgraded body, and run `replace(...cas(expected))` or an appropriate transaction API; on stale CAS, re-read and check whether migration is still needed.

### Unmigratable records

For `product::MS-BAD`, `priceMinor = "unknown"` cannot be validly converted to a number. Never turn it into `0` because a zero price carries real business impact. Record the **error code, masked/hashed document ID, and schemaVersion** into an investigation queue without emitting sensitive bodies to logs.

When records arrive via imports/queues, route invalid payloads to a **dead-letter queue/quarantine collection** with separate access controls and retention/TTL. Do not delete the source document before remediation finishes.

## 16. Exception Classes Encountered During Mapping/Conversion

Exact exception classes depend on the **API path**, Spring Data/Spring Framework/Couchbase SDK versions, and how the mapper wraps `cause`. The table below serves as a **classification guide**, not a claim that malformed JSON always yields one exact exception.

| Exception / family | Layer | Typical context |
| --- | --- | --- |
| `MappingInstantiationException` | Spring Data Commons `org.springframework.data.mapping.model` | Cannot instantiate entity via selected constructor/factory |
| `MappingException` | Spring Data mapping | Invalid or inconsistent metadata/property mapping |
| `ConversionFailedException` | Spring Framework `org.springframework.core.convert` | Converter found, yet value conversion failed |
| `ConverterNotFoundException` | Spring Framework `org.springframework.core.convert` | No converter registered for the source/target type pair |
| `IllegalArgumentException` | Java/domain or root cause inside converter | Value object/enum/validator rejected a value |
| `DataAccessException` | Spring data access abstraction | Certain errors translated by Spring Data |
| SDK `CouchbaseException` or serialization error | Couchbase Java SDK | JSON decode/encode/transcode or KV/Query failure |
| `MethodArgumentNotValidException` | Spring Web MVC | `@Valid` request DTO check failed |
| `HttpMessageNotReadableException` | Spring Web MVC | HTTP body could not be parsed into DTO |
| `ConstraintViolationException` | Bean Validation | Triggered constraint check failed |

**Do not equate `org.springframework.dao.DataAccessException` with every `RuntimeException` thrown in the mapper.** Some conversion paths fail directly, while others are wrapped by Repository/Template. Preserve `cause` and verify what class each catch block handles.

### Constructor failure example

```java
import org.springframework.data.mapping.model.MappingInstantiationException;

try {
    Product product = repository.findById(id).orElseThrow();
} catch (MappingInstantiationException ex) {
    // Log entity type, constructor, and cause chain internally.
    throw new CorruptProductDocumentException(
        "Cannot materialize stored Product", ex
    );
}
```

If an outer data-access layer wrapped the exception, catching `MappingInstantiationException` directly may miss that branch. Real adapters should **safely** inspect the cause chain rather than scanning message strings like `contains("cannot create")` or hardcoding wrapper order.

### Conversion failure example

```java
import org.springframework.core.convert.ConversionFailedException;

try {
    Product product = repository.findById(id).orElseThrow();
} catch (ConversionFailedException ex) {
    // May originate from value types, enums, numbers, dates/times...
    throw new CorruptProductDocumentException(
        "Stored Product has incompatible value", ex
    );
}
```

This snippet illustrates one specific branch, not an exhaustive catch block. **Do not label every `IllegalArgumentException` as corrupt DB data**, because callers can also pass bad arguments or code can assert an invalid condition.

### Classify by operation context

An adapter knows its own context:

- It is **reading a stored Product**, so an internal body converter error is not a new HTTP client input error.
- It is **receiving a `CreateProductRequest`**, so parse/Bean Validation errors belong to the input contract.
- It is **reading a SQL++ projection**, so result shape/aliases must be checked before modifying entities.
- It is **writing directly via SDK**, so serialization/transcoding cannot be assumed to trigger Spring Data entity callbacks.

Consequently, an exception class alone cannot dictate HTTP status or retry policy without context.

## 17. Write-Path Errors: Converters, Callbacks, and Unserializable Data

In Spring Data Repository/Template paths, entities may pass through callbacks and mapping converters before reaching Couchbase.

### Pre-conversion callbacks

Spring Data Couchbase offers `BeforeConvertCallback<T>`, invoked before converting a domain object into its stored representation:

```java
import org.springframework.data.couchbase.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public class ProductBeforeConvertCallback
        implements BeforeConvertCallback<Product> {

    @Override
    public Product onBeforeConvert(
            Product product, String collection) {

        // Illustration: verify fields that must not be saved invalid.
        if (product.getPriceInMinorUnits() == null
                || product.getPriceInMinorUnits() < 0) {
            throw new InvalidProductStateException(
                "Invalid product price"
            );
        }
        return product;
    }
}
```

`InvalidProductStateException` is an application-defined class. Callbacks can guard invariants along **Spring Data paths**; they **do not block** SDK `collection.upsert(...)`, SQL++ `UPDATE`, or external writers outside Spring Data.

**Caution:** callbacks may run multiple times across save flows or retries, so never send emails, charge payments, or perform non-idempotent external work inside `onBeforeConvert`. Tenant/authorization checks must still run in the service; callbacks do not gain full security context merely from running in the mapping pipeline.

### Writing converters can also fail

Suppose `ProductCodeWriteConverter` only accepts valid `ProductCode` instances. If a `ProductCode` was constructed via a path bypassing validation or a converter rejects an invalid format, `repository.save` can fail **before the SDK dispatches any mutation**.

Not every `save` failure modified the document, yet **never assume no write occurred when hitting an SDK ambiguous timeout**. Separate purely local pre-serialization errors from post-dispatch network/mutation errors.

### Direct SDK writes bypass Spring Data converters

```java
import com.couchbase.client.java.json.JsonObject;

JsonObject invalid = JsonObject.create()
    .put("sku", "MS-BAD")
    .put("priceMinor", "unknown")
    .put("stock", "many");

products.upsert("product::MS-BAD", invalid);
```

This demonstrates how **bad data can be persisted if applications skip validation**—not something to run in production. SDK JSON operations do not enforce that `Product.priceInMinorUnits` is a `Long`. If multiple writers exist (batches, imports, microservices), enforce a **shared schema/validation contract** across all writers or route writes through a unified gateway.

### Never conflate TTL, CAS, and callbacks

A price-validation callback only answers "is the price valid?"; it does not:

- preserve TTL/expiry per document policy;
- guard concurrent updates with CAS when the write path omits `@Version`;
- prevent other services using SQL++ from breaking schema invariants;
- provide multi-document transactions;
- stop another application's SDK code from inserting malformed JSON.

Validation, concurrency, expiry, and transactions are **independent concerns** that must be verified on every write path.

## 18. SDK JSON Errors and Custom Serialization Errors

The Couchbase Java SDK supports JSON transcoding/serialization, including reading/writing `JsonObject`/`JsonArray` and configuring custom serializers/transcoders.

### Shape mismatch example

```java
GetResult read = products.get(id);
JsonObject object = read.contentAsObject();
```

This call expects the payload to be a **JSON object**. If the stored document is actually a JSON array:

```json
[
  { "sku": "KB-101" },
  { "sku": "KB-202" }
]
```

use an API/decoder suited for **JSON arrays**; do not try to force-cast it into a single `Product`.

### `contentAs` with POJOs

The SDK supports decoding bodies into classes via its serializer:

```java
GetResult read = products.get(id);
ProductPayload payload = read.contentAs(ProductPayload.class);
```

`ProductPayload` must be compatible with the **SDK serializer**. Whether `contentAs(ProductPayload.class)` succeeds or fails does not prove Spring Data's `MappingCouchbaseConverter` behaves identically: they are **two separate pipelines** with distinct annotations, constructor rules, type handling, and settings.

If SDK POJOs use Jackson `@JsonProperty` while Spring Data entities use `@Field`, one field can map cleanly in one path and fail in the other. Never treat those annotations as interchangeable.

### Binary documents

If an application writes binary payloads with a custom transcoder, do not read them via `JsonObject` or Spring Data entity mapping unless explicit decoding/conversion rules exist. A document store can hold varied payload formats, yet **JSON entity mapping cannot decode arbitrary non-JSON payloads**.

### Plan for handling decode errors

1. Verify the keyspace, document ID, and payload type.
2. Inspect the transcoder/serializer configured on the read path.
3. Use an authorized tool to inspect shape/metadata; avoid dumping raw payloads into logs or tickets.
4. Distinguish corrupted JSON documents from valid binary documents belonging to another workflow.
5. Fix the consumer or migrate the source safely; never "try/catch and return an empty Product".

## 19. Error Handling in Services and HTTP APIs

For **corrupt stored data**, map failures to **meaningful internal error codes** instead of leaking SDK/converter stack traces to callers:

```java
public class CorruptProductDocumentException
        extends RuntimeException {

    public CorruptProductDocumentException(
            String message, Throwable cause) {
        super(message, cause);
    }
}

public class InvalidProductStateException
        extends RuntimeException {

    public InvalidProductStateException(String message) {
        super(message);
    }
}
```

These are two **project-defined exceptions** that belong in separate Java files. They distinguish:

- `CorruptProductDocumentException`: existing stored data **cannot be reliably mapped** (mapping/conversion failure).
- `InvalidProductStateException`: data/object **is already in Java form** yet violates domain rules.

### HTTP `400` or `500`?

| Error source | Example | Usually appropriate boundary handling |
| --- | --- | --- |
| Unparseable request input | `priceMinor = "abc"` | `400` |
| Request input violates validation | `priceMinor = -1` | `400` |
| Stored DB document has wrong type | `priceMinor = "unknown"` | `500` or internal error per policy, with trace ID |
| Post-deploy schema mismatch | New constructor/alias rejects legacy | `500` + migration/rollback plan |
| Query Service/index unavailable | Query cannot execute | `5xx` per infrastructure category |
| Document does not exist | KV `findById` returns empty | `404` if contract requires |
| Version conflict on save | Stale CAS/`@Version` | `409`/`412` per HTTP contract |

Never turn all data errors into `404`/`400`: users cannot fix a schema-broken DB document by changing query parameters.

### Safe `ProblemDetail`

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ProductDataErrorHandler {

    @ExceptionHandler(CorruptProductDocumentException.class)
    public ProblemDetail corrupt(CorruptProductDocumentException ex) {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        problem.setTitle("Product data unavailable");
        problem.setDetail(
            "The product could not be loaded. Contact support."
        );
        return problem;
    }
}
```

**Never** write `problem.setDetail(ex.getMessage())` for converter/SDK errors: messages/causes can leak document IDs, field values, queries, class names, and backend internals. A complete error handler also handles HTTP validation, not-found, conflicts, timeouts, and unknown-outcome failures.

### Does retrying help when data is already corrupt?

Most **deterministic schema/field conversion errors** never resolve by retrying the same request: re-reading `"priceMinor": "unknown"` will keep failing until the document or schema is fixed.

Never retry infinitely just because an exception is a `RuntimeException` or `DataAccessException`. Retry only when there is **evidence of a transient failure** and the operation is safe; for corrupt data, the remedy is quarantine, migration, or source repair.

## 20. Reactive Repositories: Mapping Failures Are Error Signals

With `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate`, reads and writes execute in Reactor pipelines. **Document not found** and **entity construction failed** produce different outcomes:

- No document for ID → Publisher completes **empty**.
- Document exists yet converter fails → Publisher emits an **error signal**.

### Reactive Repository example

```java
import reactor.core.publisher.Mono;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {
}
```

```java
public Mono<Product> requireProduct(String id) {
    return reactiveProductRepository.findById(id)
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException(id)
        ));
}
```

`ProductNotFoundException` is a domain exception defined in the application; Reactor does not provide it automatically.

### Anti-pattern: swallowing all errors as empty

```java
// NOT recommended: disguises mapping errors as "document missing".
return reactiveProductRepository.findById(id)
    .onErrorResume(ex -> Mono.empty());
```

If `product::MS-BAD` has valid JSON whose `priceMinor` fails conversion, this pipeline returns **empty**, tricking the API into reporting the document does not exist. That corrupts both data semantics and diagnostics.

### Record errors while preserving the error signal

```java
import reactor.core.publisher.Mono;

public Mono<Product> loadWithDiagnostics(String id) {
    return reactiveProductRepository.findById(id)
        .doOnError(ex -> logger.warn(
            "product_read_failed errorType={}",
            ex.getClass().getSimpleName()
        ))
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException(id)
        ));
}
```

`logger` is the application logger. `doOnError` records an observational side effect without **recovering from the error**. Never log raw bodies, access tokens, full query parameters, or sensitive values.

### Reading a stream of multiple documents

When `Flux<Product>` receives many rows, a single unmappable row can **terminate the whole stream with onError**. Do not assume `onErrorContinue` offers a universally safe "skip bad rows" strategy; operator behavior varies and can break pipeline ordering or state.

For batch systems needing per-record quarantine, prefer:

1. Read **intermediate raw JSON/DTOs in batches** with ID and version.
2. Validate/convert each record inside a controlled step.
3. On success → forward into the business pipeline.
4. On failure → record error code and masked identifier to DLQ/quarantine.
5. Maintain checkpoints and idempotency so replays do not duplicate work.

Never call `block()` inside a WebFlux request loop, as blocking the event loop raises latency and causes cascading timeouts.

### Reactive SDK differs from reactive Spring Data

Reading raw JSON via the reactive SDK and mapping entities via reactive Spring Data are **two separate pipelines**. The same `MS-BAD` document can decode as a `JsonObject` in the reactive SDK while failing mapping inside a Reactive Repository. Never assume both raise the same exception class.

## 21. Schema Errors in Batches, Imports, and Event-Driven Pipelines

Data errors often affect **isolated records** rather than whole batches. A batch of 10,000 records with 7 records having `stock = "unknown"` should not force discarding all 9,993 valid records.

### Classify by recoverability

| Record category | Example | Workflow |
| --- | --- | --- |
| Valid and conforms to schema | `priceMinor = 1450000` | Process normally |
| Legacy with deterministic rule | `price = "850000"` v1, unit verified | Migrate idempotently |
| Missing optional field | Absent `tags` | Apply intentional default |
| Missing required field | Absent `sku` | Quarantine or reject |
| Uninferable type mismatch | `priceMinor = "unknown"` | Quarantine and fix at source |
| Domain invalid | `stock = -1` | Reject, audit, investigate |
| Record from unauthorized tenant | `tenantId` violates authorization | Security incident/reject; never auto-reassign tenant |

### Per-record processing frame

```java
public enum ImportStatus {
    ACCEPTED,
    MIGRATED,
    REJECTED
}

public record ImportOutcome(
    String recordKey,
    ImportStatus status,
    String publicReasonCode
) {}
```

A converter/migration function returns success only after **validating** the data; never silently replace `null` with `0` when `0` is a meaningful business value.

```text
read raw record
    |
    +-- invalid JSON/shape ------> REJECTED / quarantine
    |
    +-- legacy schema ----------> validate -> MIGRATED
    |
    +-- current schema ---------> validate -> ACCEPTED
    |
    +-- authorization mismatch -> reject + security audit
```

### DLQ/quarantine must be secured

A DLQ may store payloads containing customer data. Enforce separate access controls, TTL/retention, and masking policies. Never dump raw documents into unrestricted logs/tickets or let end users inspect them through error codes.

Rejected records should not be deleted automatically from the source before safe handling is confirmed. On import queues, define ack/retry semantics so corrupt records never spin in infinite retry loops.

## 22. Observing and Diagnosing Broken Data in Production

### Recommended metrics

| Suggested metric | Meaning |
| --- | --- |
| `document_decode_error_total` | SDK/serializer failed to decode payload |
| `document_mapping_error_total` | Converter/constructor/property mapping failed |
| `document_validation_error_total` | Domain validation failed |
| `document_schema_version_count` | Document distribution by schemaVersion |
| `migration_failure_total` | Records that failed schema upgrade |
| `quarantine_backlog` | Records awaiting remediation |
| `document_repair_success_total` | Records verified and successfully repaired |
| `query_projection_error_total` | SQL++ result mismatched DTO/entity contract |
| `custom_converter_failure_total` | Custom converter failure |

These are **suggested metric names**, not defaults built into the Couchbase SDK/Spring Boot. Never put raw document IDs, SKUs, `tenantId`s, or full exception messages in **labels** due to cardinality and sensitive-data risks.

### Minimum diagnostic log

```text
traceId       = 85c0...
operation     = repository.findById
entityType    = Product
schemaVersion = 2
errorCategory = CONVERSION_FAILED
jsonPath      = priceMinor
documentRef   = hash-or-redacted-id
status        = investigation_required
```

An exception message can embed field values; never blindly log `ex.getMessage()` or full `ErrorContext` in production. Record **error category**, public field/path name, `schemaVersion`, trace ID, and a masked/hashed reference traceable via authorized tooling.

### Preserve `cause` while restricting read access

```java
try {
    return productRepository.findById(id).orElseThrow();
} catch (RuntimeException ex) {
    // Illustrates only an adapter that already identified a mapping failure.
    throw new CorruptProductDocumentException(
        "Stored Product mapping failed", ex
    );
}
```

**Never copy this broad catch verbatim into an application**: `findById` can throw timeouts, auth errors, or programming bugs—not all of which are corrupt documents. Classify the exception/cause chain and context before wrapping. `cause` belongs only in controlled internal logs; HTTP responses use public messages.

### 7-step triage workflow

1. **Source:** which ID, bucket/scope/collection? Does the raw document still exist?
2. **Decode:** can the SDK read a `JsonObject`, or is the payload non-JSON?
3. **Schema:** are `schemaVersion`, type key, `@Field`, and aliases right?
4. **Mapping:** do constructors, properties, generic collections, and custom converters match?
5. **Domain:** is the constructed entity valid on price, stock, status, and tenant?
6. **Projection:** if via SQL++, does the query return ID/CAS/aliases and the right type filter?
7. **Action:** source repair, migration, quarantine, deployment rollback, or converter fix—with tests and monitoring in place?

If SDK raw reads work fine, raising timeouts or adding indexes will not fix a constructor bug. If the Repository returns an empty list because the type discriminator mismatches, you will not see a conversion stack trace either.

## 23. Testing Converters, Schemas, and Data Quality

Combine **unit tests for conversion/validation logic** with **real Spring Data Couchbase mapping integration tests**, because mocking does not verify that Spring Data registered your converters into the pipeline.

### Unit test for a value object

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ProductCodeTest {
    @Test
    void acceptsCanonicalSku() {
        ProductCode code = new ProductCode("KB-101");
        assertEquals("KB-101", code.value());
    }

    @Test
    void rejectsInvalidSku() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ProductCode("lower case")
        );
    }
}
```

### Bidirectional converter unit test

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ProductCodeConverterTest {
    @Test
    void convertsBidirectionally() {
        ProductCodeReadConverter reader =
            new ProductCodeReadConverter();
        ProductCodeWriteConverter writer =
            new ProductCodeWriteConverter();

        ProductCode entityValue = reader.convert("KB-101");
        assertEquals(
            "KB-101",
            writer.convert(entityValue)
        );
    }

    @Test
    void rejectsCorruptValue() {
        ProductCodeReadConverter reader =
            new ProductCodeReadConverter();
        assertThrows(
            IllegalArgumentException.class,
            () -> reader.convert("bad value")
        );
    }
}
```

### Schema migration unit test

```java
import static org.junit.jupiter.api.Assertions.*;
import com.couchbase.client.java.json.JsonObject;
import org.junit.jupiter.api.Test;

class ProductMigrationTest {
    @Test
    void upgradesLegacyPriceOnce() {
        JsonObject legacy = JsonObject.create()
            .put("schemaVersion", 1)
            .put("price", "850000");

        JsonObject current =
            ProductSchemaMigration.upgradeV1(legacy);

        assertEquals(2, current.getInt("schemaVersion"));
        assertEquals(850000L, current.getLong("priceMinor"));
        assertFalse(current.containsKey("price"));

        JsonObject twice =
            ProductSchemaMigration.upgradeV1(current);

        assertEquals(850000L, twice.getLong("priceMinor"));
    }

    @Test
    void refusesUnknownLegacyValue() {
        JsonObject corrupt = JsonObject.create()
            .put("schemaVersion", 1)
            .put("price", "unknown");

        assertThrows(
            IllegalArgumentException.class,
            () -> ProductSchemaMigration.upgradeV1(corrupt)
        );
    }
}
```

### Integration tests with Couchbase

1. Write a v2 Product via Repository, read it back, verify field names, type alias, and ID/CAS.
2. Write raw legacy v1 JSON into a **test collection**, read via SDK, attempt Repository mapping, and verify designed behavior.
3. Run v1→v2 migration with CAS, read back via Repository, verify both numeric values and `schemaVersion`.
4. Test `priceMinor = "unknown"` and confirm the error is not turned into `Optional.empty()` or HTTP `404`.
5. Test `priceMinor = -1` and confirm domain validation fires at the right boundary.
6. Verify `@Field("priceMinor")` matches the JSON field and confirm v1 does not rename itself.
7. Test JSON missing `tags`, missing `priceMinor`, `priceMinor: null`, and wrongly typed nested `specs`.
8. Test unknown enums, unknown `_class`, and documents lacking a discriminator per agreed policy.
9. Test `@Query` with `#{#n1ql.selectEntity}` against DTO projections selecting only `sku`.
10. Test timestamps across two distinct timezone environments if custom time conversion is used.
11. Confirm raw SDK writers cannot inadvertently bypass ingress validation.
12. Test rollback after converter errors so old documents are not overwritten; verify TTL/CAS after migration.

**This is a suggested practice checklist, not test results executed while writing this guide.**

## 24. Hands-On Exercises with Answers

Exercises use sample records `KB-101`, `KB-OLD`, `MS-BAD`, and `HS-INVALID` from section 2. When running write exercises, use an **isolated lab collection**. Outcomes in the answers are deduced from the described data, not executed against production Couchbase.

### Exercise 1 — Classify errors across three documents

**Requirement:** Classify `KB-OLD`, `MS-BAD`, and `HS-INVALID` by schema/type/domain.

**Answer:**

| Document | Primary issue | Action |
| --- | --- | --- |
| `KB-OLD` | Legacy schema v1; field name and stored type differ from v2 | Migrate after confirming currency unit |
| `MS-BAD` | `priceMinor`/`stock` contain strings unconvertible to valid numbers | Quarantine/repair; never default to 0 |
| `HS-INVALID` | Valid JSON numbers, yet price and stock are negative | Domain validation; fix at source |

`HS-INVALID` does not necessarily throw a conversion exception: `-50000L` maps cleanly to `Long` yet still violates invariants.

### Exercise 2 — Is `@Field` a migration?

**Prompt:** An entity renames `price` to `priceInMinorUnits` with `@Field("priceMinor")`. Old documents still have `"price": "850000"`.

**Answer:** `@Field("priceMinor")` only changes **which JSON field the Java property targets**; it does not convert the v1 field. You need a migration or a verified v1 adapter. If a `Long` property becomes `null` because the new field is missing, never default it to 0 and save it back as valid data.

### Exercise 3 — SDK reads cleanly while Repository fails

**Prompt:** `products.get("product::MS-BAD").contentAsObject()` succeeds, yet `repository.findById("product::MS-BAD")` fails.

**Answer:** The SDK only decoded the JSON object; the Repository must map `priceMinor` to `Long` and `stock` to `Integer`. String values `"unknown"` and `"many"` cause converter failures. Classify this as a **mapping/conversion error**, not key-not-found or a Query Service error without evidence.

### Exercise 4 — JSON `NULL` vs. `MISSING`

**Requirement:** Find Products where `discount` is JSON null and Products lacking the `discount` field using SQL++.

**Answer:**

```sql
SELECT META(p).id AS documentId
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS NULL;
```

```sql
SELECT META(p).id AS documentId
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS MISSING;
```

The two predicates return different result sets. In Java, a `Long` property may receive `null` in both cases, losing the distinction unless the mapper adds extra tracking.

### Exercise 5 — Why is primitive `long` misleading?

**Prompt:** An entity declares `private long priceMinor`. v1 documents lack this new field. Why is this dangerous?

**Answer:** One mapping path may leave the primitive at default `0` or fail constructor binding depending on instantiation mechanics. Either way, `0` must never be treated as a real price. For schemas needing to separate "unknown" from "free", use a missing-capable type like `Long` paired with explicit validation/migration.

### Exercise 6 — Legacy enum values

**Prompt:** The new Java enum has `DRAFT/ACTIVE/ARCHIVED`, while old documents store `"PUBLISHED"`.

**Answer:** If business confirms `PUBLISHED` equals `ACTIVE`, migrate values in a controlled rollout. If uncertain, quarantine or consult the domain owner. Never default every unfamiliar enum to `ACTIVE`, which could re-list unsellable products on the storefront.

### Exercise 7 — Scoping converters properly

**Requirement:** The application needs to map `sku` from JSON string to `ProductCode`. Should we add a global `Converter<String, Long>` to fix legacy `price` simultaneously?

**Answer:** No. Create a dedicated `Converter<String, ProductCode>` and `Converter<ProductCode, String>` pair with `@ReadingConverter`/`@WritingConverter`, registered via `CouchbaseCustomConversions` using your version's hook. For legacy prices, run a `schemaVersion`-driven migration so unrelated `String→Long` fields remain unaffected.

### Exercise 8 — Constructor catching errors from DB data

**Prompt:** Record `ProductSummary` throws `IllegalArgumentException` when `priceMinor < 0`. A GET controller receives `MappingInstantiationException` after reading `HS-INVALID`.

**Answer:** The error arose while Spring Data materialized an object from a **stored document**, not because the GET request sent a negative price. Classify it as a stored-data/constructor error, keep `cause` internal, and return a safe API error—never a `400` against the GET caller.

### Exercise 9 — Problem when mapping `SELECT *` to entities

**Prompt:** `@Query("SELECT p.sku, p.priceMinor FROM ...")` returns `List<Product>`, and `save` is later called on a `Product` missing `@Id`/CAS.

**Answer:** The projection lacks metadata required for a full entity. Use `#{#n1ql.selectEntity}` with `#{#n1ql.filter}` when mapping full entities, or use a DTO/projection with only the fields the UI needs. Never pass a partial DTO back into `save` as a full entity.

### Exercise 10 — Type discriminator mismatch

**Prompt:** Workbench `SELECT` sees the document, yet `@Query` with `#{#n1ql.filter}` returns no rows.

**Answer:** Inspect `_class`/configured type key, `@TypeAlias`, documents inserted via SDK, keyspace, and scan consistency. This is likely a **filter mismatch**, not a converter crash. Do not drop the discriminator if multiple entity types share the collection.

### Exercise 11 — Where should validation live?

**Prompt:** The controller places `@Valid` on `CreateProductRequest`, yet a batch job using the SDK still writes `priceMinor = -50000` into the collection.

**Answer:** Controller `@Valid` does not protect SDK writers. Establish shared validators, schema contracts, gateways, or import-worker checks across all writers. If batches run SQL++ DML, enforce invariants and tenant/permission checks there as well.

### Exercise 12 — Never silently replace broken prices with 0

**Prompt:** A migration hits `"priceMinor":"unknown"` and a developer proposes:

```java
try {
    return Long.parseLong(rawPrice);
} catch (NumberFormatException ex) {
    return 0L;
}
```

**Answer:** That is **domain-unsafe**: a price of 0 means free, causing revenue loss. Reject in a controlled way, log an error code and masked record reference, and route to a repair workflow. Allow fallbacks only under explicit, tested business rules.

### Exercise 13 — Migration ordering and CAS

**Prompt:** While migrating `KB-OLD` from v1 to v2, an employee edits the document concurrently. How do you avoid overwriting the newer edit?

**Answer:** Read the document with its CAS, verify `schemaVersion`, build the complete v2 body, and `replace` using expected CAS. On `CasMismatchException`, re-read and check if migration is still needed—never unconditionally upsert a prebuilt v1 body. Preserve TTL per policy and record migration outcomes.

### Exercise 14 — Timezone of `createdAt`

**Prompt:** JSON `"2026-11-25T08:00:00"` lacks an offset, and the converter interprets it as local time on each server.

**Answer:** The same string can represent different instants depending on host timezone. Standardize on UTC `Instant`/ISO 8601 with `Z` or epoch timestamps, keeping local wall-clock schedules separate where needed. Test the converter with the JVM running in at least two timezones.

### Exercise 15 — Reactive pipeline dropping data errors

**Prompt:**

```java
return reactiveProductRepository.findById(id)
    .onErrorResume(ex -> Mono.empty());
```

**Answer:** The code swallows conversion failures as empty. Distinguish **`Mono.empty()` (document absent)** from **`Mono.error(...)` (read/mapping failure)**. Use `switchIfEmpty` for not found and `doOnError`/`onErrorMap` for defined error groups; never convert arbitrary errors into empty.

### Exercise 16 — Classifying HTTP statuses

**Prompt:** On `GET /products/{id}`, one request supplies a missing ID, while another hits an existing document with `"priceMinor": "unknown"`.

**Answer:** Missing ID returns `404` per contract. An existing document that fails conversion is an **internal data error**, typically returning `5xx` with a safe error code/trace ID—not `404` or `400`, since the caller supplied valid parameters.

### Exercise 17 — Test doubles vs. integration tests

**Prompt:** A Mockito test verifies `ProductCodeReadConverter.convert("KB-101")` succeeds. The team concludes the Repository now maps `sku` properly.

**Answer:** Insufficient. That unit test only exercises the converter method; it does not prove registration in `MappingCouchbaseConverter`, field binding, or query result shapes. Add an integration test using real entities and JSON bodies in a test collection.

### Exercise 18 — Should GET auto-repair JSON?

**Prompt:** On `GET` of a v1 Product, the service spots legacy `price` and calls `upsert` with a v2 body without CAS.

**Answer:** This can overwrite concurrent updates, alter TTL, or introduce unexpected side effects on a read path. If lazy migration is ever required, govern it with explicit policy, valid CAS/expiry preservation, observability, and idempotency; dedicated batch migrations are usually far easier to control. `GET` should not silently mutate data.

## 25. Self-Check Questions

1. **Does SDK reading a `JsonObject` prove `Product` mapping will succeed?** No.
2. **Does a negative JSON number `-1` always fail `Long` conversion?** No; it may map cleanly yet violate domain rules.
3. **Does `@Field("priceMinor")` read a legacy `price` field?** Not automatically.
4. **What is `@TypeAlias` used for?** Providing a type alias for the discriminator per Spring Data configuration.
5. **Does the discriminator replace tenant authorization?** No.
6. **Is `@Id` stored as a JSON `id` field?** Not necessarily; it maps to the document key.
7. **What does `@Version` represent in Couchbase?** CAS metadata for optimistic locking.
8. **Why is `SELECT p.sku` insufficient to hydrate a full entity?** It may lack ID/CAS metadata and required fields.
9. **What does `MappingInstantiationException` typically indicate?** Failure to construct an entity via the selected constructor/factory.
10. **Does `ConversionFailedException` prove HTTP input was bad?** No; check whether it occurred on API ingress or stored DB reads.
11. **Why distinguish `NULL` from `MISSING`?** A field present with `null` differs from an absent field; domain and SQL++ logic can diverge.
12. **What risk comes from using `long` instead of `Long`?** It can mask missing fields as default `0` or cause constructor errors.
13. **Will string `"850000"` always convert reliably into money?** No; schema, currency units, and converters matter.
14. **Why not default unknown enums to `ACTIVE`?** It may reactivate unsellable products against business rules.
15. **What do `@ReadingConverter` and `@WritingConverter` clarify?** Conversion direction in the custom conversions system.
16. **Does defining a converter class automatically register it with Spring Data?** No; configure it in custom conversions.
17. **Does HTTP Bean Validation protect raw SDK writers?** No.
18. **When should a migration use CAS?** Whenever other writers might modify documents during migration.
19. **Will retrying the same query fix a deterministically corrupt document?** No, unless the source data is repaired.
20. **Is `onErrorResume(... Mono.empty())` safe for all reactive errors?** No.
21. **Can the Jackson SDK serializer and Spring Data mapper interpret the same JSON differently?** Yes.
22. **Why avoid logging raw field values on converter errors?** They may contain sensitive data and leak information.
23. **Does changing `@Field`/constructors migrate existing documents?** No.
24. **Does SQL++ `UPDATE` trigger Spring Data `BeforeConvertCallback`?** No.

## 26. Comprehensive Case Study: Renaming a Price Field Turned Legacy Products "Free"

### Before the schema change

Version v1 stored Products as:

```json
{
  "_class": "catalog-product",
  "schemaVersion": 1,
  "sku": "KB-OLD",
  "price": "850000",
  "stock": 6
}
```

Version v2 changed the Java property from `String price` to:

```java
@Field("priceMinor")
private Long priceInMinorUnits;
```

The team assumed Spring Data would automatically convert the legacy price string, yet v1 JSON **lacked `priceMinor`**. The mapper left the new property `null`. Meanwhile, the service contained:

```java
// Anti-pattern: masking missing data with a free price.
long amount = product.getPriceInMinorUnits() == null
    ? 0L
    : product.getPriceInMinorUnits();
```

The API listed legacy products at 0 VND. Worse, if a workflow later called `save` after editing the product name, the new body risked persisting an invalid `priceMinor` while dropping the legacy representation per converter behavior, making recovery even harder.

### Root causes

| Misconception | Reality |
| --- | --- |
| `@Field` is a schema migration tool | It remaps field names; it does not move or convert data |
| `null` means price 0 | `null` can mean missing or unknown |
| Entity read succeeded means data is valid | Validation does not run automatically on every read path |
| Retries will fix it | Schema mismatches repeat on every read of the same document |
| `upsert` offers a quick fix | It can overwrite bodies/TTL and destroy legacy data |

### Proper remediation

1. **Stop displaying 0 via an unfounded fallback** when price is a required business field.
2. **Branch on `schemaVersion`**: read v1 documents with an explicit adapter/migration, and v2 with the new entity.
3. Verify the unit, parsing rules, and overflow/rounding rules for v1 `price`.
4. Migrate v1→v2 using **CAS** to avoid overwriting concurrent writers, preserving TTL per policy.
5. Reject or quarantine values like `"unknown"` instead of coercing them to 0.
6. Test across KV SDK, Spring Data Repository, full-entity `@Query`, and DTO projections.
7. Monitor `schemaVersion` distribution, mapping errors, conversion errors, and migration backlogs.
8. Only remove compatibility code per rollout plan once legacy document counts reach 0.

### Invariants to uphold

- Product price must never be negative or undefined where business logic requires a concrete price.
- Schema updates must preserve CAS/ID/tenant/type discriminator.
- Never coerce corrupt data into bogus valid records.
- Never allow cross-tenant access merely because a type alias matches.
- Never mark a migration "successful" when required fields remain missing.

## 27. Checklist Before Releasing a New Schema or Converter

- [ ] Identify the **source of truth** for JSON field names/types and `schemaVersion`.
- [ ] Verify `@Field` matches actual JSON names rather than guessing from Java names.
- [ ] Preserve `@Id`/`@Version` and test CAS behavior.
- [ ] Verify type keys/`@TypeAlias` across legacy and v2 documents.
- [ ] Confirm constructors/factories/records handle missing or null optional fields.
- [ ] Never use primitive defaults (`0`/`false`) to mask missing required fields.
- [ ] Provide explicit compatibility tables or quarantine for legacy enums.
- [ ] Standardize currency units and timestamp timezones.
- [ ] Write bidirectional tests for `@ReadingConverter`/`@WritingConverter` and verify real registration.
- [ ] Never register overly broad converters like `String → Long` globally without verification.
- [ ] Run validation across HTTP, message consumers, batches, and write paths.
- [ ] Ensure raw SDK/SQL++ writers cannot bypass data contracts.
- [ ] Ensure `@Query` full-entity queries project ID/CAS properly and DTOs match result shapes.
- [ ] Implement migrations with CAS, idempotency, TTL policies, and rollback/reconciliation.
- [ ] Define handling for corrupt documents: reject/quarantine/repair, never overwrite with fake values.
- [ ] Ensure reactive pipelines do not convert mapping errors into `Mono.empty()`.
- [ ] Ensure HTTP returns meaningful public error codes without leaking stacks/bodies/`ErrorContext`.
- [ ] Ensure metrics/logs separate decode, mapping, conversion, and validation failures.
- [ ] Run unit tests and integration tests against the exact Spring Data/Couchbase SDK versions deployed.

## Official References

- [Spring Data Couchbase — MappingCouchbaseConverter API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/convert/MappingCouchbaseConverter.html): reading/writing entities, type keys, metadata mapping.
- [Spring Data Couchbase — @Field API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/mapping/Field.html): mapping JSON field names that differ from property names.
- [Spring Data Couchbase — CouchbaseCustomConversions API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/convert/CouchbaseCustomConversions.html): registering domain type converters.
- [Spring Data Commons — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): `@ReadingConverter`, `@WritingConverter`, converter registration.
- [Spring Data Commons — Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): constructors, `@PersistenceCreator`, property population, Java records.
- [Spring Data Commons — MappingInstantiationException API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/model/MappingInstantiationException.html): entity instantiation errors.
- [Spring Framework — ConverterNotFoundException API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/core/convert/ConverterNotFoundException.html): missing converter errors.
- [Spring Data Couchbase — BeforeConvertCallback API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/BeforeConvertCallback.html): callback before converting an entity for storage.
- [Couchbase Java SDK — KV Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `JsonObject`/`JsonArray`, `contentAs`, `get`/`replace`, and CAS.
- [Couchbase Java SDK — Client Settings](https://docs.couchbase.com/java-sdk/current/ref/client-settings.html): serializers/transcoders and SDK settings.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): query rows, parameters, and consistency.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `Mono.empty`, `onError`, `onErrorResume`, `doOnError`.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail` at the HTTP boundary.

**Key takeaway:** With Spring Data Couchbase, **a document can exist and decode as JSON cleanly yet still fail entity mapping**, or map cleanly yet violate business rules. `@Field` and `@TypeAlias` are mapping metadata, **not automatic data migrations**. `MappingCouchbaseConverter`, custom converters, and persistence constructors need verified schemas; HTTP `@Valid` does not guard raw SDK/SQL++ writers. When reading legacy or corrupt documents, **classify errors accurately, preserve `cause` internally, never substitute misleading defaults, and never swallow reactive errors into empty**. Evolve schemas through CAS/TTL/idempotency-controlled migrations and test end-to-end across KV, Repository, SQL++, and reactive paths before release.
