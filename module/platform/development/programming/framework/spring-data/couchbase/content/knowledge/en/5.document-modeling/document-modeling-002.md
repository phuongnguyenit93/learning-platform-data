# Mapping Java Classes with @Document and @Id in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `@Document`, `@Id`, and `@Field` when mapping a Java object to a Couchbase document.
2. Distinguish the **document key** in Couchbase metadata from attributes in the **JSON body**.
3. Create an entity with a stable key, field name mappings, nested objects, and scope/collection configuration.
4. Save, read, and update an entity via a Spring Data Couchbase repository; understand when Key-Value (KV) and SQL++ are used.
5. Recognize common pitfalls related to IDs, entity lifecycle, `@Version` (CAS), TTL, and indexes.

In the **SPRING_DATA_COUCHBASE** module, the purpose of document mapping is to convert Java classes into JSON structures for working with repositories, `CouchbaseTemplate`, and SQL++ queries. This is the foundation before optimizing buckets/scopes/collections, indexes, consistency, or choosing reactive APIs.

## 1. From Java Class to Couchbase Document

In Couchbase, a document has two parts that must be kept distinct:

- **Document key (ID):** identifies a document within a collection; used for KV operations such as get, upsert, replace, and remove.
- **JSON body:** application data fields such as name, price, status, and attribute lists. Couchbase also manages metadata such as CAS and expiry.

Spring Data Couchbase provides the mapping mechanism between a Java entity and the JSON body; `@Id` maps a Java property to the **document key**. Fields in the entity are written to JSON according to mapping rules, except for special fields such as the ID, CAS version, or fields marked with `@Transient`.

~~~mermaid
flowchart LR
    A["Java Product\n@Id id\n@Field displayName\npriceVnd"] -->|"Spring Data mapping"| B["Couchbase collection"]
    B --> K["Metadata\nKey: product::coffee250\nCAS, expiry"]
    B --> J["JSON body\ndisplay_name\npriceVnd\n_class"]
    B -->|"read by key"| A
~~~

One annotation does not replace the function of another:

| Annotation | Import | Meaning |
| --- | --- | --- |
| `@Document` | `org.springframework.data.couchbase.core.mapping.Document` | Marks a class as a mapped Couchbase entity; should be declared explicitly even though the framework may recognize some entities without it |
| `@Id` | `org.springframework.data.annotation.Id` | Designates a property as the **document key**; required for Couchbase entities |
| `@Field` | `org.springframework.data.couchbase.core.mapping.Field` | Declares a data field and optionally renames the field in JSON; not mandatory on every property |
| `@Scope`, `@Collection` | `org.springframework.data.couchbase.core.mapping` | Specifies the default scope/collection for the entity, which can be overridden by configuration or specific calls |
| `@Version` | `org.springframework.data.annotation.Version` | Maps CAS metadata to support optimistic locking |
| `@Transient` | `org.springframework.data.annotation.Transient` | Excludes that property from being persisted to the document |

**Common point of confusion:** Couchbase's `@Document` is different from Spring Data MongoDB's `@Document`; Spring Data's `@Id` is different from `jakarta.persistence.Id` used in JPA. Reading the exact package import matters more than matching annotation names.

## 2. Complete Example: Product Entity

Suppose a store persists products in bucket **shop**, scope **catalog**, collection **products**. The bucket is configured at the connection layer; the scope and collection are chosen on the entity.

~~~java
package com.example.shop.catalog;

import java.util.ArrayList;
import java.util.List;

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
    private String id;

    @Field
    private String sku;

    @Field("display_name")
    private String displayName;

    @Field
    private long priceVnd;

    @Field
    private List<String> tags = new ArrayList<>();

    @Version
    private Long version;

    protected Product() {
        // Constructor for Spring Data when materializing the entity.
    }

    public Product(String sku, String displayName, long priceVnd) {
        if (sku == null || !sku.matches("[a-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (displayName == null || displayName.isBlank() || priceVnd < 0) {
            throw new IllegalArgumentException("Invalid product information");
        }
        this.id = "product::" + sku;
        this.sku = sku;
        this.displayName = displayName;
        this.priceVnd = priceVnd;
    }

    public String getId() { return id; }
    public String getSku() { return sku; }
    public String getDisplayName() { return displayName; }
    public long getPriceVnd() { return priceVnd; }
    public List<String> getTags() { return List.copyOf(tags); }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.displayName = newName;
    }

    public void changePrice(long newPriceVnd) {
        if (newPriceVnd < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }
        this.priceVnd = newPriceVnd;
    }
}
~~~

This is a minimal learning example: the SKU is normalized to lowercase letters/digits/hyphens before creating `Product`; real applications need key conventions and validation at API boundaries. Using integer `long` is an illustrative choice for the VND unit to avoid floating-point rounding issues; multi-currency systems require dedicated money types and calculation rules.

### Decoding the Annotations in the Example

- `@Document` explicitly marks this as the root entity persisted as a document.
- `@Id private String id` holds the Couchbase key, e.g., `product::coffee250`; this `id` field is **not** a regular JSON field.
- `@Field("display_name")` maps the `displayName` property to the name `display_name` in JSON.
- `sku`, `priceVnd`, and `tags` are business data in the body. `List<String>` maps to a JSON array.
- `@Version Long version` is used by Spring Data with CAS to detect whether the record was modified by another process; do not set or increment `version` manually.
- `@Scope("catalog")` and `@Collection("products")` select the storage target on the entity definition. They **do not create** the scope/collection and do not configure the `shop` bucket.

With `new Product("coffee250", "Coffee Beans 250 g", 120000)`, you can visualize the saved document as follows:

~~~text
Bucket: shop
Scope: catalog
Collection: products
Document key: product::coffee250
~~~

~~~json
{
  "_class": "com.example.shop.catalog.Product",
  "sku": "coffee250",
  "display_name": "Coffee Beans 250 g",
  "priceVnd": 120000,
  "tags": []
}
~~~

The JSON above **illustrates default mapping**: `_class` is entity type information used by Spring Data in certain mapping/query operations; you should not assume it is always present if the system customizes the type mapper. The `id` and `version` fields are managed via the document key and CAS metadata respectively, so they do not need to appear as two JSON fields in the example.

## 3. Designing @Id: Durable and Unique Keys

`@Id` defines the KV access key. Two documents in the **same collection** cannot coexist under the same document key; the same key string in a different collection belongs to a different identifier namespace. Couchbase keys are strings up to **250 bytes**.

Examples of intentional key design:

| Object | Key Example | Assessment |
| --- | --- | --- |
| Product | `product::coffee250` | Easy to reconstruct from an immutable SKU |
| Order | `order::01JXZ8...` | Data type prefix plus stable order ID |
| Temporary Cart | `cart::session-7a29` | Must be paired with TTL and security rules |
| Product using name as ID | `product::coffee-beans` | Renaming easily forces key changes; avoid if names change often |

Principles:

1. **Stability:** an entity's key should not change during its lifecycle; update business attributes without changing `@Id`.
2. **Consistency:** decide whether to use prefixed keys, random IDs, or domain IDs and apply the convention uniformly at creation and read sites.
3. **Safety:** do not directly concatenate PII, tokens, passwords, or unvalidated/unnormalized client-supplied strings.
4. **Collision avoidance:** in multi-tenant systems, consider separate collections or explicit key partitioning schemes.
5. **Operation choice:** if the exact key is known, KV access is fast and requires no secondary index for that attribute.

### Application-Assigned Keys

In the `Product` example, the constructor builds `id = "product::" + sku`. This works well when SKU is an immutable domain identifier: to view a product by SKU, simply construct the key and call `findById`.

If the ID is random, it can be generated in the service when creating the entity:

~~~java
String id = "order::" + java.util.UUID.randomUUID();
~~~

In this design, the `Order` entity should accept `id` via its constructor, and the service should handle persistence/idempotency per business requirements; never generate a new ID when updating an existing document.

### Generating Keys with Annotations When Needed

Spring Data Couchbase provides `@GeneratedValue` in package `org.springframework.data.couchbase.core.mapping.id`. A minimal example using attributes:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.id.GeneratedValue;
import org.springframework.data.couchbase.core.mapping.id.GenerationStrategy;
import org.springframework.data.couchbase.core.mapping.id.IdAttribute;

@Document
class Customer {
    @Id
    @GeneratedValue(strategy = GenerationStrategy.USE_ATTRIBUTES)
    private String id;

    @IdAttribute
    private String customerCode;

    // Constructor and other fields...
}
~~~

When `id` has no value yet, Spring Data can generate the key from properties annotated with `@IdAttribute`. `@IdPrefix`, `@IdSuffix`, and delimiter options are also available if composite keys are needed; generation is skipped when `id` is already assigned. **Evaluate stability and collisions before using on real data**. `GenerationStrategy.UNIQUE` also exists, but official documentation recommends it mainly for testing/scaffolding. Do not confuse this `@GeneratedValue` with JPA's ID strategies or SQL auto-increment.

## 4. Reading, Saving, and Updating Entities via Repository

Declare a repository matching the entity and key types:

~~~java
package com.example.shop.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository extends CouchbaseRepository<Product, String> {
    // CRUD by document key inherited from the interface.
}
~~~

Using it in a service (assuming Couchbase connection and storage target are configured):

~~~java
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product create(String sku, String name, long priceVnd) {
        Product product = new Product(sku, name, priceVnd);
        return products.save(product);
    }

    public Product getBySku(String sku) {
        return products.findById("product::" + sku)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));
    }

    public Product rename(String sku, String newName) {
        Product product = getBySku(sku);
        product.rename(newName);
        return products.save(product);
    }
}
~~~

This is a simplified service example without logic distinguishing *create if absent* from *update if present*. **`save` does not automatically enforce unique creation semantics** in all cases: if the system must strictly prevent duplicate SKU creation, use an insert operation with create-only semantics and handle key-already-exists errors; if write operations may repeat due to retries, design appropriate idempotency.

Distinguish data paths:

| Operation | Typical Path | Secondary Index Needed? |
| --- | --- | --- |
| `findById("product::coffee250")` | KV by document key | No |
| `save(product)` / `deleteById(id)` | KV for a single keyed document | No |
| `findByDisplayName("...")` (if declared) | SQL++ by JSON attribute | Yes, requires a matching index |
| Return product list filtered by price/sorted | SQL++ | Yes, requires suitable index and query |

For reads by SKU, prefixed keys avoid querying `sku`. If many users search by `display_name`, you need an index on the exact JSON field `display_name` and should inspect the queries Spring Data generates. `@Document` and `@Field` alone **do not create SQL++ query indexes**.

### Finding with CouchbaseTemplate

Besides repositories, `CouchbaseTemplate` supports entity CRUD and flexible queries. Example direct read by ID:

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public Product loadProduct(CouchbaseTemplate template, String id) {
    return template.findById(Product.class).one(id);
}
~~~

The template API can dynamically specify scope/collection when needed depending on configuration; verify exact usage against your Spring Data Couchbase version. Repositories and templates share the same entity/key/mapping concepts; switching to reactive repositories/templates changes the I/O processing model, **not** the meaning of `@Document` or `@Id`.

## 5. Constructors, Nested Fields, and JSON Mapping

### How Spring Data Reconstructs Entities

Spring Data must re-instantiate objects when reading documents. For mutable POJOs, the clearest approach is a no-arg constructor (which can be `protected`) with fields mapped by the framework. If a single constructor taking all fields is needed, Spring Data can select it; when multiple complex constructors exist, use `@PersistenceCreator` and configure parameter name metadata appropriately.

**Do not put logic that changes IDs or calls external services inside constructors used for materialization.** The constructor in the `Product` example initializes a new entity through business logic; the empty constructor is for the framework to load existing data.

### Child Objects Inside the Same JSON

For example, product dimensions can be a value object:

~~~java
public record Dimensions(int widthCm, int heightCm, int depthCm) {}
~~~

If you add `@Field private Dimensions dimensions;` to `Product` with appropriate mapping, the JSON can contain:

~~~json
{
  "dimensions": {
    "widthCm": 12,
    "heightCm": 18,
    "depthCm": 8
  }
}
~~~

Child objects do not need their own `@Document` and `@Id` if they are **values living inside the same document**. For relationships with independent lifecycles or writes, store a document key reference to the other entity instead of automatically embedding the entire object graph. `Map`, `List`, `String`, numbers, and booleans map naturally; special types such as money or timestamps require verifying their JSON representation and corresponding converters before deployment.

### Differences Between Java Names and JSON Names

~~~java
@Field("display_name")
private String displayName;
~~~

In SQL++ you must reference `display_name`, whereas in Java code you use `displayName`. Changing this annotation on live data is a **logical schema change**: existing documents with field `displayName` will not automatically transform into `display_name`. Plan a migration or backward-compatible reading when renaming fields.

## 6. Metadata: CAS, TTL, Durability, and Collections

Although the core focus is `@Document` and `@Id`, you need to know the boundaries connecting to operations.

**CAS with `@Version`:** Couchbase assigns a CAS value to a document and updates it whenever the document mutates. When loading `Product`, Spring Data populates CAS into the `version` field; when saving, the framework uses it to support optimistic locking. If two concurrent requests read and modify the same document, the later one can receive `OptimisticLockingFailureException` instead of silently overwriting. Re-read, re-check business rules, and retry the entire cycle with a bounded limit, or return a conflict error to the client; do not modify `version` manually.

**TTL via `@Document`:** temporary documents can use `@Document(expiry = 3600)` to set an expiration duration in seconds after a mutation, or `expiryExpression` from configuration. Do not apply TTL to `Product` or `Order` documents meant to be retained long-term without a clear retention policy.

**Durability:** write durability levels can be requested via configuration/`@Document` depending on version, e.g., `durabilityLevel = DurabilityLevel.MAJORITY`. This criterion ensures writes are acknowledged across a number of replicas, which is **distinct** from optimistic locking, TTL, and index query consistency.

**Bucket/scope/collection:** assuming bucket `shop` is configured, an entity with `@Scope("catalog") @Collection("products")` points to `shop.catalog.products`. Annotations can also be placed on repositories, and templates can specify scope/collection per call; precedence depends on the override mechanism. Therefore, when data "goes to the wrong collection," inspect configuration, repositories, and templates before blaming `@Document`.

## 7. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `findById` returns empty even though JSON is visible in UI | Different key, different scope/collection, or different bucket config | Verify full `bucket.scope.collection` and exact document key |
| New entity lacks a valid ID | Forgot `@Id` or failed to assign/generate ID | Use a single `@Id` field and standardize key generation before saving |
| Entity read is missing attributes | JSON field name mismatches mapping, rename without migration | Compare JSON body and `@Field("...")`, audit legacy data |
| Search by attribute errors/times out | SQL++ query missing index or mismatched index | Create an index matching WHERE/ORDER BY predicates and run EXPLAIN |
| Concurrent writes throw `OptimisticLockingFailureException` | CAS changed after read | Re-read and re-validate business rules; bounded retry or report conflict |
| Manual JSON inspection shows `_class` | Type metadata stored by Spring Data per mapping | Understand its purpose; do not delete manually if mapping/queries depend on it |
| Document disappears after some time | TTL, expiry expression, or bucket/collection policy | Inspect expiry settings and retention policies |
| Used JPA `@Id` but mapping behaves unexpectedly | Wrong package import | Use `org.springframework.data.annotation.Id` |
| Changing SKU breaks links | Key was built from SKU while business allows changing SKU | Keep SKU immutable or use an independent ID as key with SKU as a constrained attribute |

Another note: a Couchbase ID is not a *foreign key* like in a relational database; mapping annotations do not automatically guarantee referenced documents still exist. Handle that in business services or data workflows.

## 8. Practice: Map a Customer Yourself

**Requirement:** design a `Customer` entity stored in bucket `shop`, scope `crm`, collection `customers`; key `customer::u100`; body containing `email`, `full_name`, `active`. Reads by ID must require no secondary index, and when two requests modify concurrently, one receives a conflict signal.

**Reference solution:**

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id
    private String id;

    @Field
    private String email;

    @Field("full_name")
    private String fullName;

    @Field
    private boolean active;

    @Version
    private Long version;

    protected Customer() {}

    public Customer(String userId, String email, String fullName) {
        this.id = "customer::" + userId;
        this.email = email;
        this.fullName = fullName;
        this.active = true;
    }

    public String getId() { return id; }
    public String getEmail() { return email; }
    public String getFullName() { return fullName; }

    public void updateName(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.fullName = name;
    }
}
~~~

Access via `CustomerRepository extends CouchbaseRepository<Customer, String>` and call `findById("customer::u100")`. When designing a *create* operation, guard against duplicate IDs; when updating, read the entity with its CAS before saving.

**Self-check questions:**

1. If Customer JSON has no `id` field, can the repository read it with `findById`? **Yes**, because the key lives outside the JSON body.
2. Does changing `@Field("full_name")` to `@Field("name")` automatically migrate existing data? **No**, a migration or compatibility strategy is required.
3. Does `@Document` automatically create an index on `email`? **No**. Querying by email requires an appropriately designed index.
4. Should you assign `version = version + 1` when modifying? **No**, CAS is managed by Couchbase and Spring Data.
5. When switching to a reactive repository, do the ID and JSON structure change? **No**; the difference is the asynchronous access API and I/O handling.

## 9. Checklist Before Putting an Entity into Production

- [ ] Identify root entities and actual collections to persist; annotate only roots with `@Document`.
- [ ] Import the correct Spring Data `@Id`, verify keys are stable and within byte limits.
- [ ] Design durable JSON field names; use `@Field` when differing from Java names.
- [ ] Configure the correct bucket, scope, collection, and repository/template.
- [ ] Configure data type/constructor mapping, and `@Version` if concurrent writes occur.
- [ ] Separate KV operations by key from SQL++ queries by attributes; create indexes for queries.
- [ ] Verify saving/reading a single document, concurrent updates, legacy field compatibility, and TTL policies.

## Official References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, object mapping, and optimistic locking.
- [Spring Data Couchbase — Auto generating keys](https://docs.spring.io/spring-data/couchbase/reference/couchbase/autokeygeneration.html): document key generation strategies and related annotations.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): `@Scope`, `@Collection`, and configuration precedence.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): ID-based operations and SQL++ queries.
- [Couchbase — Key-Value Operations](https://docs.couchbase.com/server/current/guides/kv-operations.html): accessing documents by key.
