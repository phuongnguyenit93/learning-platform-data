# Distinguishing Document Keys from a JSON Body `id` Field in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **document key** managed by Couchbase from an **`id`** field inside the JSON body.
2. Explain how Spring Data Couchbase's `@Id` maps the document key and when to add a separate business property whose JSON name is `id`.
3. Read documents via Key-Value, repositories, or `CouchbaseTemplate`; write SQL++ using `META().id` and `document.id` accurately.
4. Design stable keys and avoid key collisions, wrong collections, and broken synchronization between keys and business codes.
5. Understand implications for indexes, references, CAS, TTL, transactions, migrations, reactive APIs, and testing.

This topic belongs to the **Document Modeling** chapter of the **SPRING_DATA_COUCHBASE** module. Spring Data Couchbase provides document mapping, repositories, `CouchbaseTemplate`, and SQL++; all of these tools need to know the **actual storage identifier** of a document. In Couchbase, the word *ID* can appear in several places, yet they do not share the same meaning.

## 1. The Right Mental Model: Document Key and JSON Body Are Two Separate Layers

Couchbase stores each item as a **key–value pair** inside a collection:

- **Document key** is the key string identifying an item within a collection. Couchbase uses this key for Key-Value (KV) commands like `get`, `insert`, `replace`, and `remove`.
- **Value (JSON body)** is application-defined content. Any field in JSON can be named `id`, `productId`, `sku`, `externalCode`, or there may be no identifier field at all.
- **Metadata** includes the key, CAS, and expiry information. SQL++ provides the `META()` function to inspect metadata.
- Some fields added to the JSON body by **Spring Data**, such as `_class` under standard mapping configuration, are still body data; do not confuse them with Couchbase-managed key/CAS metadata.

Suppose a document lives in:

~~~text
Bucket:       shop
Scope:        catalog
Collection:   products
Document key: product::coffee250
~~~

While the body looks like:

~~~json
{
  "id": "SKU-ARABICA-250",
  "display_name": "Arabica Coffee 250 g",
  "price_vnd": 175000
}
~~~

**The two values `product::coffee250` and `SKU-ARABICA-250` are independent.** The former identifies the document during KV calls, whereas the latter is JSON data, potentially representing a partner system's product code.

~~~mermaid
flowchart TB
    D["A document in shop.catalog.products"]
    D --> M["Metadata managed by Couchbase"]
    D --> B["JSON body"]
    M --> K["Document key = product::coffee250"]
    M --> C["CAS and expiry"]
    B --> I["Field id = SKU-ARABICA-250"]
    B --> N["display_name, price_vnd, ..."]
~~~

If you inspect only the body with a JSON export tool, you might not see the document key. If you inspect only the document key in an admin UI, you might mistake it for a body `id` field. Both conclusions can be wrong.

## 2. Three Common Cases: Absent, Matching, or Differing Values

Couchbase **does not require** the JSON body to have an `id` field.

| Case | Document Key | JSON Body | Meaning |
| --- | --- | --- | --- |
| No `id` in body | `product::a1` | `{"name":"Coffee"}` | Completely valid; uses metadata key only for identity |
| `id` in body matches key | `product::a1` | `{"id":"product::a1","name":"Coffee"}` | Copy of key stored in JSON by explicit app decision |
| `id` in body differs from key | `product::a1` | `{"id":"SKU-250","name":"Coffee"}` | `id` is a business code or external data, independent of the key |

For instance, if two documents store:

~~~json
{"id": "SKU-250", "name": "Product A"}
~~~

and:

~~~json
{"id": "SKU-250", "name": "Product B"}
~~~

Couchbase can still store both **if their document keys differ**. The uniqueness of the **key** does not automatically make a body `id` field unique.

A system may stipulate that `body.id` always equals the key, but that is an **application convention**, not something Couchbase enforces automatically. If you must prevent duplicates of a business code distinct from the key, design a dedicated mechanism (such as using that code itself as the key, maintaining a unique reservation document, or a conditional write flow); standard secondary indexes do not enforce value uniqueness.

## 3. Scope, Length, and Immutability of Document Keys

### 3.1. Keys Are Unique Within One Collection

A document's full identity comprises **keyspace + document key**, for example:

~~~text
shop.catalog.products + product::coffee250
~~~

The same string `product::coffee250` can exist in another collection, such as `shop.archive.products`, without referring to the same document. When Spring Data Couchbase is configured with the wrong scope or collection, `findById` may return empty even though you see that key string elsewhere.

**Never call a key string a cluster-wide identifier** without specifying its bucket/scope/collection.

### 3.2. Keys Cannot Be Changed In-Place

Couchbase does not support renaming an existing key by editing a JSON field. When a product changes its name or item code, updating `display_name` or `body.id` **does not change the document key**.

If you truly must move a document from `product::old` to `product::new`, the application must create a document under the new key, update relevant references, and delete the old key only once the transition is verified. This workflow may require transactions or idempotent steps depending on system constraints.

### 3.3. Keys Have Byte Limits and Must Be Normalized

Current Couchbase Server documentation specifies a **246-byte** limit for standard keys, with up to **250 bytes** when accessing the default collection in legacy compatibility mode. Some other SDK/Spring Data documentation still quotes 250 bytes in general. Therefore, verify the rules for your **Server version and collection access mode**, and keep keys well below the limit.

Length is measured in **bytes**, not Unicode characters: a string with Vietnamese diacritics can take more UTF-8 bytes than visible characters. Avoid building keys from usernames, emails, tokens, phone numbers, or sensitive data; use stable IDs normalized at system boundaries.

### 3.4. Intentional Key Patterns

| Object | Example Key | Assessment |
| --- | --- | --- |
| Product | `product::coffee250` | Good if code `coffee250` is stable and unique |
| Order | `order::5f7d...` | Stable generated ID, independent of order status |
| Customer | `customer::u100` | Independent of mutable email/phone number |
| Temporary Cart | `cart::session-a18` | Needs TTL policy and session handling |
| Product using name as key | `product::best-coffee-ever` | Risky if product name can change |

Prefixes like `product::` and `order::` are merely human-readable conventions; Couchbase does not infer entity type, collection, or permissions from prefixes.

## 4. Spring Data Couchbase: @Id Is the Document Key

To let Spring Data know the key, declare `@Id` from the right package:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Product {
    @Id
    private String documentKey;

    @Field("display_name")
    private String displayName;
}
~~~

`@Id` maps `documentKey` to Couchbase's **document key**. The Java property does not have to be named `id`, though Spring Data docs recommend `id` for clarity. The Java field name is a design choice; **key semantics come from the annotation**.

Important: an `@Id` property **does not automatically create an `id` field in the JSON body**. When Spring Data writes the document, it passes the `@Id` value as the key of the KV operation. Some versions/configurations support explicitly writing the ID value into the body via additional mapping configuration; do not treat that as default behavior. If you want the body to contain an `id` field with a distinct meaning, represent it with a separate domain property.

### 4.1. Example with Both @Id and JSON id

The example below illustrates keeping **documentKey** as the storage key and `externalSku` as a JSON field named `id`:

~~~java
package com.example.shop.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public class Product {

    @Id
    private String documentKey;

    @Field("id")
    private String externalSku;

    @Field("display_name")
    private String displayName;

    @Field("price_vnd")
    private long priceVnd;

    @Version
    private Long version;

    protected Product() {
        // Constructor for Spring Data to materialize the entity.
    }

    public Product(
            String documentKey, String externalSku,
            String displayName, long priceVnd) {
        if (documentKey == null || documentKey.isBlank()
                || externalSku == null || externalSku.isBlank()
                || displayName == null || displayName.isBlank()
                || priceVnd < 0) {
            throw new IllegalArgumentException("Invalid Product");
        }
        this.documentKey = documentKey;
        this.externalSku = externalSku;
        this.displayName = displayName;
        this.priceVnd = priceVnd;
    }

    public String getDocumentKey() { return documentKey; }
    public String getExternalSku() { return externalSku; }
    public String getDisplayName() { return displayName; }
    public long getPriceVnd() { return priceVnd; }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.displayName = newName;
    }

    public void changeExternalSku(String newSku) {
        if (newSku == null || newSku.isBlank()) {
            throw new IllegalArgumentException("Invalid external code");
        }
        this.externalSku = newSku;
    }
}
~~~

The application uses bucket `shop` supplied by connection configuration; `@Scope` and `@Collection` specify the entity's default storage location.

Instantiation:

~~~java
Product product = new Product(
    "product::coffee250",
    "SKU-ARABICA-250",
    "Arabica Coffee 250 g",
    175000
);
~~~

When `ProductRepository.save(product)` succeeds, an illustrative JSON body is:

~~~json
{
  "_class": "com.example.shop.catalog.Product",
  "id": "SKU-ARABICA-250",
  "display_name": "Arabica Coffee 250 g",
  "price_vnd": 175000
}
~~~

Outside the JSON, the document key is `product::coffee250`. `_class` may appear in the body from Spring Data's default type mapper; it is not the Couchbase document key. `version` is mapped by `@Version` from **CAS metadata**, not `schema_version` or a JSON field in the example.

If you call `product.changeExternalSku("SKU-NEW")` and save the **same entity**, the document key remains `product::coffee250`. The JSON `id` field changes to `SKU-NEW`; hence, never rely on `body.id` to determine the KV lookup path unless that is a verified application convention.

### 4.2. When Should Both Values Match?

Some systems expose public APIs requiring the JSON response's `id` to equal the document key. That **does not mean** you are forced to persist an extra `id` inside Couchbase.

You can assemble a response DTO from both sources:

~~~java
public record ProductResponse(
    String id,
    String externalSku,
    String displayName,
    long priceVnd
) {}

public ProductResponse toResponse(Product product) {
    return new ProductResponse(
        product.getDocumentKey(),
        product.getExternalSku(),
        product.getDisplayName(),
        product.getPriceVnd()
    );
}
~~~

This way, the API returns `id = product::coffee250` while the Couchbase body keeps `id = SKU-ARABICA-250`; or if no `id` field is needed in the body, omit `externalSku` and expose only `getDocumentKey()` in the DTO. **HTTP JSON serialized by Jackson does not have to mirror the Couchbase JSON body.**

If legacy compatibility forces duplicating the key inside the body, define reconciliation rules, round-trip tests, and explicit migration policies. Duplicated data is the application's maintenance responsibility.

## 5. Repositories: findById Uses @Id, Not body.id

Repository declaration:

~~~java
package com.example.shop.catalog;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository extends CouchbaseRepository<Product, String> {
    List<Product> findByExternalSku(String externalSku);
}
~~~

These two calls have different meanings:

~~~java
// Correct: argument is the Couchbase document key.
Product fromKey = products.findById("product::coffee250")
    .orElseThrow();

// This is a derived query by externalSku (JSON field named "id").
List<Product> fromBodyField =
    products.findByExternalSku("SKU-ARABICA-250");
~~~

| Call | Value Searched | Typical Mechanism | Secondary Index Needed? |
| --- | --- | --- | --- |
| `findById("product::coffee250")` | Document key | KV | No |
| `findByExternalSku("SKU-ARABICA-250")` | JSON field `id` | SQL++ | Yes, tailored to query |
| `deleteById("product::coffee250")` | Document key | KV | No |
| `existsById("product::coffee250")` | Document key | KV | No |

**Common mistake with `findById`:** this is a reserved Spring Data repository method that always queries the ID property annotated with `@Id`, even if that Java property is named `documentKey` or `pk`. It does not automatically switch to querying a JSON `id` field.

If an entity actually has a Java property named `id` that is **not** annotated with `@Id`, declaring a custom method named `findById` easily collides with the reserved name. When querying a business property, choose a clear name like `findByExternalSku` or another derived method name that avoids reserved ID APIs.

### 5.1. CouchbaseTemplate Also Uses Keys

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public Product loadByDocumentKey(
        CouchbaseTemplate template, String key) {
    return template.findById(Product.class).one(key);
}
~~~

`CouchbaseTemplate` relies on entity metadata to resolve scope, collection, and `@Id`. The argument to `one(key)` is the **document key**, not a JSON `id` field.

Using a template or repository **does not automatically synchronize** `documentKey` and `externalSku`; they are two properties mapped to two distinct locations. Under reactive APIs, materialization and ID semantics remain identical; reactive only changes non-blocking I/O orchestration.

### 5.2. Reading via the Raw Couchbase Java SDK

The SDK makes the boundary between metadata and body clear:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

// cluster is created and managed at the connection layer.
Collection collection = cluster.bucket("shop")
    .scope("catalog").collection("products");

String documentKey = "product::coffee250";
GetResult result = collection.get(documentKey);

JsonObject body = result.contentAsObject();
String bodyId = body.getString("id"); // "SKU-ARABICA-250"
long cas = result.cas();

System.out.println(documentKey); // "product::coffee250"
System.out.println(bodyId);      // "SKU-ARABICA-250"
System.out.println(cas);         // Current CAS
~~~

The SDK does not need an `id` field inside the body to locate a document. `collection.get(key)` gets both location and key from the call; `contentAsObject()` decodes only the JSON body. This snippet omits lifecycle/shutdown management to focus on distinguishing IDs.

## 6. SQL++: META(p).id and p.id Are Two Different Expressions

In SQL++, `META(p).id` returns the **document key** of source `p`, while `p.id` accesses the **`id` field inside the JSON body**.

Example querying a document with a known key in `shop.catalog.products`:

~~~sql
SELECT META(p).id AS documentKey,
       p.`id` AS bodyId,
       p.display_name AS displayName
FROM `shop`.`catalog`.`products` AS p
USE KEYS "product::coffee250";
~~~

Expected result when the body has `"id": "SKU-ARABICA-250"`:

~~~json
[
  {
    "documentKey": "product::coffee250",
    "bodyId": "SKU-ARABICA-250",
    "displayName": "Arabica Coffee 250 g"
  }
]
~~~

`USE KEYS` selects documents by Couchbase key. In `META(p).id`, `p` is the **keyspace alias**, not a Java variable name.

### 6.1. What If the JSON Body Does Not Contain `id`?

For example, another document has key `product::tea100` and body:

~~~json
{
  "display_name": "Green Tea 100 g",
  "price_vnd": 99000
}
~~~

When running:

~~~sql
SELECT META(p).id AS documentKey,
       p.`id` AS bodyId
FROM `shop`.`catalog`.`products` AS p
USE KEYS "product::tea100";
~~~

`documentKey` is still `product::tea100`. The expression `p.id` evaluates to **MISSING**; in a standard SQL++ projection, the `bodyId` property may **be omitted** from the result row rather than appearing as `null`. `MISSING` differs from both `NULL` and an empty string.

### 6.2. Two Different Ways to Filter

By storage key:

~~~sql
SELECT META(p).id AS documentKey, p.display_name
FROM `shop`.`catalog`.`products` AS p
USE KEYS $documentKey;
~~~

By business code inside JSON:

~~~sql
SELECT META(p).id AS documentKey,
       p.`id` AS externalSku,
       p.display_name
FROM `shop`.`catalog`.`products` AS p
WHERE p.`id` = $externalSku;
~~~

The second query is an **attribute query**, so it needs an appropriate index when executed frequently over large datasets:

~~~sql
CREATE INDEX ix_products_external_sku
ON `shop`.`catalog`.`products`(`id`);
~~~

This is a simple index example; if additional status filters, tenant scopes, or sorting apply, design it around the workload and check `EXPLAIN`.

**An index does not turn a JSON field into a document key.** Even after creating the index, `collection.get("SKU-ARABICA-250")` still looks up by key using that exact string and will not locate `product::coffee250`. Likewise, a regular index does not enforce uniqueness on `p.id`.

### 6.3. Selecting IDs in Projections

When exporting data for files, API responses, or SQL++ reads, decide which ID you want:

~~~sql
SELECT META(p).id AS storageKey,
       p.`id` AS externalCode,
       p.display_name AS displayName
FROM `shop`.`catalog`.`products` AS p
WHERE p.price_vnd > 0
LIMIT 20;
~~~

Using `SELECT p.*` to export body fields alone can omit the storage key. Selecting only `p.id` can cause an importer to mistake an external code for the Couchbase key. When materializing a **Spring Data entity** via custom query, the SELECT must also include all fields and ID/type metadata required by the mapper; the projection above is read-only data, not automatically a complete `Product`.

### 6.4. Do Not Update `body.id` Expecting to Rename the Key

Example JSON field mutation:

~~~sql
UPDATE `shop`.`catalog`.`products` AS p
USE KEYS "product::coffee250"
SET p.`id` = "SKU-ARABICA-NEW"
RETURNING META(p).id AS documentKey, p.`id` AS bodyId;
~~~

If this succeeds, `documentKey` **is still** `product::coffee250`. This is purely a JSON body mutation. If an entity is already loaded with `@Version`, mutating outside Spring Data changes the document's CAS; a subsequent `save` with the stale version will be rejected.

In real projects, changing a business code requires checking uniqueness constraints, update permissions, and dependent systems before issuing an UPDATE query; the statement above only illustrates the distinction between the two IDs.

## 7. Cross-Document References Must Use the Actual Key

Suppose an `Order` has:

~~~json
{
  "order_code": "SO-125",
  "customerId": "customer::u100",
  "lines": [
    {
      "productId": "product::coffee250",
      "externalSkuAtPurchase": "SKU-ARABICA-250",
      "quantity": 2
    }
  ]
}
~~~

Here:

- `productId` is the **Product document key** per application convention.
- `externalSkuAtPurchase` is a **display code/historical snapshot** stored with the Order.
- The two values may match or differ; the application must define them clearly.

A lookup join by key:

~~~sql
SELECT META(o).id AS orderKey,
       META(p).id AS productKey,
       p.display_name
FROM `shop`.`sales`.`orders` AS o
USE KEYS "order::125"
LEFT JOIN `shop`.`catalog`.`products` AS p
ON KEYS o.lines[0].productId;
~~~

This example inspects only the **first line** to illustrate `JOIN ON KEYS` syntax. When an `Order` has multiple lines, design array queries or bounded multi-key KV reads; do not assume a single-element join expression returns every `Product`.

If you save `productId = "SKU-ARABICA-250"` while the real key is `product::coffee250`, a key lookup **cannot find the document**. If you must store an external code as a reference, add a mapping step from external code to key via an index or lookup table, or redesign to use the stable external code itself as the key from the start.

Couchbase does not create foreign keys from fields named `productId` or `customerId`; the application manages validity, consistency goals, deletions, and missing references.

## 8. When Should You Copy the Key into the JSON Body?

Normally, if the entire application works through Spring Data/Couchbase SDK and obtains keys via metadata, **there is no need to duplicate** the document key into the body. However, intentional duplication makes sense in specific cases:

| Scenario | Store in Body? | Rationale |
| --- | --- | --- |
| CRUD using `@Id` and `findById` | Usually unnecessary | Key already lives in metadata |
| Exporting JSON to systems accepting payloads without key metadata | Possibly needed | External consumers need identity; DTO/exporter can inject key at export time |
| Storing a business code distinct from the key | Yes | Domain data such as `externalSku` or `order_code` |
| SQL++ filtering by business code | Yes | Field needed for query/index unless that code is the key and queried by key |
| Returning ID in HTTP responses | Not required | Can build DTO from `@Id` |
| Shared across services with independent schemas | Depends on contract | Pick clear field names and synchronization rules |

If you are forced to keep `body.id` equal to the key, designate **one source of truth**, validate consistency on writes, and prepare migrations for mismatched records. Never allow two fields to be edited independently assuming the framework keeps them aligned.

**One way to reduce confusion:** when the JSON body holds a business code, name it explicitly like `externalSku`, `businessId`, `orderCode`, or `legacyId` instead of a generic `id`. In this lesson, a JSON `id` field was kept deliberately to highlight the boundary and support pre-existing external schemas.

## 9. Changing Document Keys and Migrating Legacy Data

Suppose an older version stored `Product` with:

~~~text
Key:   coffee250
Body:  {"id":"SKU-ARABICA-250", "display_name":"Coffee"}
~~~

The new version requires the convention:

~~~text
Key:   product::coffee250
Body:  {"id":"SKU-ARABICA-250", "display_name":"Coffee"}
~~~

This is a **key change**, not editing the JSON `id` field. Plan the rollout carefully:

1. **Audit:** count documents under old/new keys, inspect references, indexes, TTLs, mapped classes, and active writers.
2. **Compatibility strategy:** readers temporarily check the new key and fall back to the old key; new writers follow a single rule to avoid split sources of truth.
3. **Conditional copy:** create documents under the new key using non-overwriting insert semantics, handle conflicts/concurrent writes, and decide how to preserve expiry; never assume the old document's CAS becomes the new document's CAS.
4. **Repoint references:** update `productId` fields pointing to old keys, or maintain a time-bounded alias/lookup.
5. **Reconcile:** verify counts, business values, reference links, permissions, and error logs.
6. **Retire old keys and clean up:** only after all callers have migrated and rollback plans are ready.

If the copy–update–delete flow must be atomic per business rules and document counts permit, a properly configured multi-document transaction can be used. If scale or latency makes that unsuitable, use an idempotent workflow with retries, transition tracking, and compensating steps.

**Do not treat updating the `id` field via SQL++ as a key migration.** Using `SET p.id = ...` in SQL++ only edits JSON content; the document stays under the old key.

### The Reverse Case: Migrating from a JSON `id` to a Document Key

When importing JSON from another system:

~~~json
{"id":"SKU-ARABICA-250", "display_name":"Coffee"}
~~~

you must decide the document key **at write time**. You can use an application-generated `product::coffee250` while keeping `id` as an external code, or choose `product::SKU-ARABICA-250` if the external code is genuinely stable. Never assume Couchbase automatically extracts an `id` field as the key when you send a JSON body without specifying a key or key-generation strategy.

Spring Data Couchbase's `@GeneratedValue` can build keys from properties or other strategies, but it is an **explicit configuration**; it does not mean JSON automatically generates keys from any field named `id`.

## 10. How Do CAS, TTL, Indexes, Transactions, and Reactive APIs Relate?

| Mechanism | Belongs To | Practical Consequence |
| --- | --- | --- |
| **Document key** | Metadata, unique in collection | Used by KV/Repository `findById`; immutable for an existing document |
| **CAS** | Metadata for document state | `@Version` enables optimistic locking; not a body `id` field |
| **TTL / expiry** | Document | Expiration deletes the document by key regardless of body `id` |
| **Type hint `_class`** | Mapper metadata in JSON body | Helps select entity class; not a Couchbase key |
| **SQL++ secondary index** | Index over query fields/expressions | Filtering on body `id` needs an index; KV by key does not |
| **Transactions** | Multi-document mutation coordination | Does not alter identity rules; needed when atomic multi-doc commit is required |
| **Reactive API** | I/O execution model | Does not turn `body.id` into a key or fix broken references |
| **Bucket/scope/collection** | Storage namespace and permissions | Same key string in another collection is a different document |

If updating both `body.id` and other fields on the **same document**, a single document mutation writes them atomically. However, updating `Product` and all `Order`s pointing to its key spans multiple documents and requires a dedicated consistency design.

With SQL++ via secondary indexes, queried data may lag behind KV writes due to asynchronous index updates. If you write a document and must immediately observe it via `body.id`, evaluate scan consistency; the most direct read when the key is known remains KV by key.

## 11. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| `findById("SKU-ARABICA-250")` returns empty | Passed body `id` instead of document key | Inspect actual key in UI/SDK or `META(p).id` |
| `p.id` in SQL++ is MISSING | Body has no `id` field | Query `META(p).id`; inspect JSON body |
| Two documents have identical `body.id` | Body `id` uniqueness is not enforced | Design key/domain uniqueness, not just an index |
| Updated `body.id` yet key stayed the same | `UPDATE` only edits JSON | Key changes require creating a new doc and updating references |
| API returns ID even though body lacks `id` | DTO/Jackson reads ID from entity metadata | Inspect response mapper rather than guessing from HTTP payload |
| `findById` reads wrong data or misses | Wrong collection, scope, or bucket | Verify keyspace and exact call key |
| SQL++ `SELECT p.*` omits key | Query only selects body fields | Add `META(p).id AS documentKey` |
| Product reference breaks after migration | Order holds old key while Product moved keys | Audit and update references or keep aliases |
| Concurrent writes throw `OptimisticLockingFailureException` | CAS changed after read | Re-read, re-check business rules, bounded retry |
| Confusion over key length limits | Varies by Server version/collection and measured in bytes | Check target Server docs; keep normalized keys short |
| Queries on body `id` are slow | Missing index or suboptimal query | Create workload-aligned index, check `EXPLAIN` |
| Legacy data missing after changing `@Id` logic | Changed app key derivation without migrating | Plan compatibility, copy, and reference updates |

## 12. Practice: Distinguishing Three Order Identifiers

**Prompt:** an e-commerce system stores `Order` in `shop.sales.orders`. Users see the **order code** `SO-2026-125`, the payment gateway has a **transaction reference** `PAY-8821`, while Couchbase stores the document under key `order::125`.

Design the Java entity, JSON, key-based read, order-code lookup, and a SQL++ query distinguishing the identifiers.

### 12.1. Proposed Entity

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class Order {
    @Id
    private String documentKey;

    @Field("order_code")
    private String orderCode;

    @Field("payment_reference")
    private String paymentReference;

    @Field
    private String status;

    @Version
    private Long version;

    protected Order() {}

    public Order(
            String documentKey,
            String orderCode,
            String paymentReference) {
        if (documentKey == null || documentKey.isBlank()
                || orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException("Invalid identifier");
        }
        this.documentKey = documentKey;
        this.orderCode = orderCode;
        this.paymentReference = paymentReference;
        this.status = "NEW";
    }

    public String getDocumentKey() { return documentKey; }
    public String getOrderCode() { return orderCode; }
    public String getPaymentReference() { return paymentReference; }
}
~~~

An illustrative JSON body:

~~~json
{
  "_class": "com.example.shop.sales.Order",
  "order_code": "SO-2026-125",
  "payment_reference": "PAY-8821",
  "status": "NEW"
}
~~~

**The document key `order::125` lives in metadata and is absent from the sample body.** Order code and payment reference are separate business fields that can change per business policy without altering the document key. If `Order` lives in a different package in practice, `_class` may hold that class name or be customized.

### 12.2. Two Read Paths

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository extends CouchbaseRepository<Order, String> {
    List<Order> findByOrderCode(String orderCode);
}
~~~

~~~java
Order order = orderRepository.findById("order::125")
    .orElseThrow();  // KV by document key

List<Order> byBusinessCode =
    orderRepository.findByOrderCode("SO-2026-125");
// Query by JSON field order_code; requires an appropriate index.
~~~

### 12.3. SQL++ Distinguishing Key and Order Code

~~~sql
SELECT META(o).id AS documentKey,
       o.order_code AS orderCode,
       o.payment_reference AS paymentReference
FROM `shop`.`sales`.`orders` AS o
USE KEYS "order::125";
~~~

Index for lookups by order code:

~~~sql
CREATE INDEX ix_orders_code
ON `shop`.`sales`.`orders`(order_code);
~~~

This index supports `order_code` queries when chosen by the optimizer; it does not enforce uniqueness of an order code. If order codes must be unique, enforce constraints in the identifier generator or write workflow.

### 12.4. Self-Check Questions

1. **If a JSON body has no `id` field, is the document valid?** Yes. The key exists independently in metadata.
2. **Does `@Id private String documentKey` force creating a `documentKey` field in JSON?** No; it binds to the document key.
3. **Does `findById("SO-2026-125")` automatically search `order_code`?** No; the argument is the Couchbase key.
4. **Are `META(o).id` and `o.id` the same?** Not by default. One reads the key; the other reads a JSON field if present.
5. **When updating `o.id` with SQL++, does the document's key change?** No.
6. **Will Couchbase automatically reject two documents with the same `body.id`?** No, as long as they have different keys in the same collection.
7. **How does `@Version` relate to `body.id`?** `@Version` maps CAS metadata for optimistic concurrency control; it does not define identity.
8. **How do you include keys when exporting data from SQL++?** Select `META(alias).id AS documentKey`.
9. **Why might a JSON payload not show the key when read?** Because the API may return only the body; the key belongs to metadata/KV calls.
10. **Does using a reactive repository change ID storage?** No; it changes the I/O interface, not key-mapping rules.

## 13. Pre-Deployment Checklist

- [ ] Distinguish document key, Java `@Id` property, JSON `id` field, business codes, and CAS.
- [ ] Verify bucket/scope/collection before concluding whether a key exists.
- [ ] Choose short, stable keys free of sensitive data; confirm byte limits for your Server version.
- [ ] Import `@Id` from the right Spring Data package and specify explicit key generation rules.
- [ ] Store a JSON `id` field only intentionally; avoid unnecessary key duplication.
- [ ] Use `findById`/KV by key; use SQL++/indexes when querying a body field.
- [ ] In SQL++, distinguish `META(p).id` from `p.id`; handle `MISSING` and `NULL`.
- [ ] Store and resolve references using actual keys, not external codes by mistake.
- [ ] When changing keys, plan new document creation, reference updates, idempotency, and cleanup.
- [ ] Measure p95 latency and index consistency on body-ID query paths.
- [ ] Run round-trip tests from entity to real document, reading via SDK, repository, and SQL++.

## Official References

- [Couchbase Server — Data: Items, Keys, and Values](https://docs.couchbase.com/server/current/learn/data/data.html): key–value identity, collection scope, key limits by version, and metadata.
- [Couchbase Server — SQL++ META()](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/metafun.html): `META().id`, CAS, and metadata properties.
- [Couchbase Server — SQL++ USE KEYS](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/hints.html): selecting documents by known keys.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Document`, and mapping between Java and JSON.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): KV by ID and SQL++ for property queries.
- [Spring Data Couchbase — Auto generating keys](https://docs.spring.io/spring-data/couchbase/reference/couchbase/autokeygeneration.html): explicit document key generation.
- [Spring Data Couchbase — Query Methods and Reserved Names](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html): reserved semantics of `findById` and ID-based methods.
