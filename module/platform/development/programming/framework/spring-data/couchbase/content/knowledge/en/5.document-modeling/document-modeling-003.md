# Mapping Field Names with @Field and Excluding Fields with @Transient in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Explain how a **Java property name** and a **JSON field name in Couchbase** can match or differ.
2. Use `@Field` to mark persisted fields and rename JSON fields without renaming properties in code.
3. Use Spring Data's `@Transient` to exclude properties from mapping and document persistence/loading.
4. Distinguish `@Transient` from Java's `transient` keyword, Jackson's `@JsonIgnore`, `@Id`, and `@Version`.
5. Choose the right field names when writing SQL++, designing indexes, verifying CRUD, and planning field renames on existing data.

In the **Document Modeling** section of the **SPRING_DATA_COUCHBASE** module, field mapping is the bridge between the Java model and the JSON that Couchbase stores in a bucket/scope/collection. Choosing the right mapping lets repositories, `CouchbaseTemplate`, SQL++ queries, and operational workflows read the same data under one consistent convention.

## 1. Two Names for the Same Property

Consider a Java class with `displayName` while system conventions require `display_name` in JSON. Without explicit configuration, Spring Data Couchbase typically uses the **Java property name** as the JSON field name. The `@Field("display_name")` annotation specifies a different persisted field name.

~~~java
import org.springframework.data.couchbase.core.mapping.Field;

@Field("display_name")
private String displayName;
~~~

When mapped into a document body:

~~~json
{
  "display_name": "Arabica Coffee 250 g"
}
~~~

Names used in each context:

| Context | Name Used | Example |
| --- | --- | --- |
| Fields and getters/setters in Java | Java name | `displayName`, `getDisplayName()` |
| Field name in JSON body | Couchbase name from `@Field` | `display_name` |
| Hand-written SQL++ | **Actual JSON name** | `p.display_name` |
| Derived repository query | Java entity property name | `findByDisplayName(...)` |
| SQL++ index | **Actual JSON name** | `CREATE INDEX ... (display_name)` |

Note: `@Field` does not rename the document key. The key is mapped via `@Id` and managed by Couchbase outside the JSON body. `@Version` holds CAS metadata for optimistic locking and is likewise not a regular JSON field.

## 2. Annotations Used in This Lesson

| Annotation / Keyword | Import / Source | Effect on Persistence |
| --- | --- | --- |
| `@Document` | `org.springframework.data.couchbase.core.mapping.Document` | Marks the root entity mapped to a Couchbase document |
| `@Id` | `org.springframework.data.annotation.Id` | Maps the document key |
| `@Field` | `org.springframework.data.couchbase.core.mapping.Field` | Marks a persisted property; optionally specifies a JSON name different from Java |
| `@Transient` | `org.springframework.data.annotation.Transient` | Excludes a property from Spring Data's persistence model |
| `@Version` | `org.springframework.data.annotation.Version` | Maps CAS metadata to help prevent concurrent overwrites |
| Java `transient` | Java keyword, no import | Belongs to Java Serialization; **do not use as a substitute** for Spring Data `@Transient` |
| Jackson `@JsonIgnore` | `com.fasterxml.jackson.annotation.JsonIgnore` | Controls JSON via Jackson, typically HTTP requests/responses; does not exclude a field from Couchbase mapping |

**Key takeaway:** `@Field` is optional for many properties. However, explicitly declaring `@Field` on an entity often makes persistence intent clear and makes it easy to locate where the schema is defined. In the example below, bare `@Field` and `@Field("...")` appear side by side to show the difference.

## 3. Example: From Java Entity to Actual JSON

Suppose the application stores products in bucket `shop`, scope `catalog`, collection `products`. The bucket is configured in the connection settings; `@Scope` and `@Collection` below select the default storage location for the entity.

~~~java
package com.example.shop.catalog;

import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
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

    @Field("display_name")
    private String displayName;

    @Field("price_vnd")
    private long priceVnd;

    @Field
    private boolean active;

    @Field
    private List<String> tags = new ArrayList<>();

    @Version
    private Long version;

    @Transient
    private String requestTraceId;

    @Transient
    private String displayHintCache;

    protected Product() {
        // Used by Spring Data when instantiating an object from a document.
    }

    public Product(String sku, String displayName, long priceVnd) {
        if (sku == null || !sku.matches("[a-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (displayName == null || displayName.isBlank() || priceVnd < 0) {
            throw new IllegalArgumentException("Invalid product data");
        }
        this.id = "product::" + sku;
        this.displayName = displayName;
        this.priceVnd = priceVnd;
        this.active = true;
    }

    public String getId() { return id; }
    public String getDisplayName() { return displayName; }
    public long getPriceVnd() { return priceVnd; }
    public boolean isActive() { return active; }
    public List<String> getTags() { return List.copyOf(tags); }

    public void changeDisplayName(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.displayName = newName;
        this.displayHintCache = null;
    }

    public void addTag(String tag) {
        if (tag == null || tag.isBlank()) {
            throw new IllegalArgumentException("Invalid tag");
        }
        this.tags.add(tag);
    }

    public void attachRequestTraceId(String traceId) {
        this.requestTraceId = traceId;
    }

    public String displayHint() {
        if (displayHintCache == null) {
            displayHintCache = displayName + " • " + priceVnd + " VND";
        }
        return displayHintCache;
    }
}
~~~

This example uses `long` to represent integer VND prices and keep code readable. Real applications need dedicated currency rules, input validation, and rounding policies. Here `requestTraceId` illustrates ephemeral per-request processing data, not business data that should be persisted.

After saving the product with ID `product::coffee250`, the JSON body can look like this:

~~~text
Bucket:      shop
Scope:       catalog
Collection:  products
Document ID: product::coffee250
~~~

~~~json
{
  "_class": "com.example.shop.catalog.Product",
  "display_name": "Arabica Coffee 250 g",
  "price_vnd": 175000,
  "active": true,
  "tags": ["coffee", "arabica"]
}
~~~

Under standard mapping, Spring Data may add `_class` as object type metadata in the body; the name or presence of this type metadata can change depending on mapper configuration. There is **no** `id`, `version`, `requestTraceId`, or `displayHintCache` in the sample body:

- `id` is the **document key**, not a JSON `id` field.
- `version` represents **CAS metadata**.
- The two `@Transient` fields do not participate in persistence.
- The names `display_name` and `price_vnd` come directly from `@Field("...")`.

### What Comes Back When Reading?

Spring Data uses the JSON body to populate `displayName`, `priceVnd`, `active`, and `tags`; the document key/CAS populate their respective properties. The two `@Transient` properties **are not restored from the document**, so on a newly loaded object they will be `null` or whatever default value constructor/field initialization sets.

For `displayHintCache`, calling `displayHint()` the first time recomputes the string. This fits data derivable from persisted fields. For `requestTraceId`, the service must re-attach it from the request context if still needed, rather than expecting the repository to load it from Couchbase.

## 4. @Field: Renaming, Keeping Names, and Naming Strategies

### 4.1. Renaming JSON While Keeping Java Names

~~~java
@Field("display_name")
private String displayName;

@Field("price_vnd")
private long priceVnd;
~~~

The benefit is using natural camelCase in Java while standardizing on snake_case for JSON and SQL++. The name in `@Field("...")` must match **exact** spelling and casing of the name stored in Couchbase.

### 4.2. Using the Default Name

~~~java
@Field
private boolean active;
~~~

The default JSON field is `active`. Omitting the annotation can still map according to Spring Data Couchbase's default convention. However, **do not assume** that any field without `@Field` automatically disappears from the document: by default, many entity properties are still persisted.

### 4.3. Nested Fields

A value object can be embedded in the same document, and its child fields can still define custom JSON names:

~~~java
public class Packaging {
    @Field("weight_grams")
    private int weightGrams;

    @Field
    private String material;

    protected Packaging() {}

    public Packaging(int weightGrams, String material) {
        this.weightGrams = weightGrams;
        this.material = material;
    }
}
~~~

If the `Product` entity has `@Field private Packaging packaging;`, the body can contain:

~~~json
{
  "packaging": {
    "weight_grams": 250,
    "material": "paper"
  }
}
~~~

`Packaging` is a child value object and does not need its own `@Document` and `@Id` when its lifecycle is tied to `Product`. When an object has independent write permissions, lifecycle, and invariants, consider storing it as a separate aggregate and referencing it by ID.

### 4.4. FieldNamingStrategy

Spring Data provides `FieldNamingStrategy` to govern how field names are derived when no explicit name is declared. The default strategy keeps Java property names; systems can customize it globally in the mapping context.

Even so, an explicit name specified via `@Field("...")` remains an important schema contract. When a project has multiple service teams or existing data, prefer **verifiable conventions** rather than changing a global naming strategy without checking its impact on existing documents.

## 5. @Transient: Fields Outside Persisted State

Spring Data's `@Transient` indicates that a property is not considered a persistent property. Consequently, it is neither written to the body nor populated from the body when the entity is materialized through Spring Data.

Suitable use cases:

- **Computed caches:** formatted display strings or temporary results that can be recomputed from source fields.
- **Request metadata:** correlation/trace IDs or attributes useful only within a single execution pass.
- **UI state:** notifications, display hints, or temporary workflow flags.
- **Derived values:** subtotals recomputable from item lists, if business rules do not require persisting a snapshot of the total.

The clearest example:

~~~java
@Field("unit_price_vnd")
private long unitPriceVnd;  // must be persisted

@Transient
private String formattedPrice; // can be recomputed: "175,000 VND"
~~~

### @Transient Is Not an API Secret-Protection Tool

A field excluded from Couchbase can still appear in HTTP JSON if Jackson uses getters or separate serialization rules. For example, `getRequestTraceId()` can be picked up by Jackson even if the field is annotated with `@Transient`.

Do not treat `@Transient` as a guarantee that contents will not leak to APIs or logs. To control API responses, use **dedicated DTOs** or appropriate Jackson controls (such as `@JsonIgnore`). If sensitive data is unnecessary, do not keep it on the entity at all.

### Why Not Use Java's `transient` Keyword?

~~~java
// Not sufficient to instruct Spring Data persistence:
private transient String requestTraceId;

// Clear intent, proper Spring Data annotation:
@Transient
private String requestTraceId;
~~~

The `transient` keyword belongs to **Java Serialization**; Spring Data documentation emphasizes that mapping does not rely on that keyword to determine excluded properties. Also avoid confusing `org.springframework.data.annotation.Transient` with JPA's `jakarta.persistence.Transient` or Jackson's `@JsonIgnore`.

### Not Written, Yet Potentially Still Present in Old Data

Suppose legacy JSON documents already contain `requestTraceId`. After adding `@Transient`:

- Spring Data **no longer reads or writes this property** in the new entity model.
- **Legacy documents are not automatically bulk-migrated** simply because code changed an annotation.
- A future full-body replacement may drop the old field, whereas partial/SQL++ writes or untouched documents may retain it.

If the old field must be removed for security or storage reduction, execute a separate migration plan with data auditing, backups, and thorough verification.

## 6. @Field Determines Names in SQL++ and Indexes

Using `@Field("price_vnd")` means SQL++ queries must reference **`price_vnd`**, even though Java calls it `priceVnd`. Assuming bucket/scope/collection is `shop.catalog.products`:

~~~sql
CREATE INDEX ix_products_active_price
ON `shop`.`catalog`.`products`(active, price_vnd);
~~~

Querying for active products priced at most 200,000 VND:

~~~sql
SELECT META(p).id AS documentId,
       p.display_name AS displayName,
       p.price_vnd AS priceVnd
FROM `shop`.`catalog`.`products` AS p
WHERE p.active = TRUE
  AND p.price_vnd <= 200000
ORDER BY p.price_vnd ASC
LIMIT 20;
~~~

Here `displayName` and `priceVnd` **after `AS`** are only projection return column aliases; in `WHERE`, `ORDER BY`, and `CREATE INDEX`, you must use the actual stored field names.

Mapping table to verify queries:

| Java Entity | Actual JSON | SQL++ Syntax |
| --- | --- | --- |
| `displayName` | `display_name` | `p.display_name` |
| `priceVnd` | `price_vnd` | `p.price_vnd` |
| `active` | `active` | `p.active` |
| `id` with `@Id` | Couchbase document key, outside JSON body | `META(p).id` |
| `requestTraceId` with `@Transient` | Not persisted | Do not use as a query predicate on new data |

**Do not create an index on a `@Transient` field expecting data to filter on.** Indexes only inspect the actual persisted JSON; a field absent from the body will not hold the value you expect from the Java object.

When using derived repository queries, write the **Java property** name, for example:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository extends CouchbaseRepository<Product, String> {
    List<Product> findByDisplayName(String displayName);
}
~~~

Spring Data maps the known property to its persisted field in the generated query. However, if you write a manual SQL++ `@Query`, you must use the JSON name such as `display_name` and ensure the SELECT clause matches entity mapping requirements, including document ID and type metadata when required by the mapper. For multi-document queries, create suitable indexes and check `EXPLAIN`; `findById(...)` typically goes through KV by key and needs no secondary index.

**Regarding freshness:** indexes update via Couchbase's indexing pipeline; SQL++ queries can have different observable latency than direct KV reads. Read-your-own-writes requirements must be designed with appropriate scan consistency or key-based reads.

## 7. Testing Write, Read, and Recomputing Transient Fields

The service below illustrates creating an entity, attaching ephemeral request metadata, and saving via repository:

~~~java
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(String sku, String name, long priceVnd, String traceId) {
        Product product = new Product(sku, name, priceVnd);
        product.addTag("new");
        product.attachRequestTraceId(traceId);
        return repository.save(product);
    }

    public Product load(String sku) {
        return repository.findById("product::" + sku)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));
    }
}
~~~

Example invocation:

~~~java
Product created = service.create(
    "coffee250", "Arabica Coffee 250 g", 175000, "req-8392"
);
Product reloaded = service.load("coffee250");

System.out.println(reloaded.getDisplayName()); // Arabica Coffee 250 g
System.out.println(reloaded.displayHint());     // Computed from persisted fields
~~~

Because `requestTraceId` has no getter in the full example, the service does not expose it on the entity's public API; even if a getter existed, `requestTraceId` after reloading would not retain `req-8392` because persistence does not store it. A transient field initialized upfront or computed in a getter may yield a new value; that does not mean it was persisted.

This is a learning model, not an API guaranteeing *create-only* semantics. `save` must be used with an understanding of upsert semantics, CAS, and retry behavior; if strict duplicate-key prevention is required, use an insert operation with create-only semantics and handle conflicts.

## 8. Renaming Fields When Data Already Exists: The Migration Problem

Suppose an earlier version stored:

~~~json
{
  "displayName": "Arabica Coffee 250 g",
  "priceVnd": 175000
}
~~~

A newer version changes the mapping to:

~~~java
@Field("display_name")
private String displayName;

@Field("price_vnd")
private long priceVnd;
~~~

**Changing the annotation alone does not rename JSON keys in already-saved documents.** When reading legacy data, `display_name` may be treated as missing, leaving Java `displayName == null`; primitive `priceVnd` may default to `0`. This is a dangerous bug because the program keeps running with silently wrong data.

Safe workflow for renaming fields:

1. **Audit:** count documents using the old and new names; identify which clients or jobs still read/write the old names.
2. **Define compatibility:** either deploy a reader accepting both formats during transition or run a controlled migration before enabling new code.
3. **Migrate data:** update JSON in batches, preserve document keys, account for CAS/concurrent writes, and avoid missing documents created during rollout.
4. **Sync queries/indexes:** update field names in SQL++, indexes, exports, dashboards, and downstream services.
5. **Verify:** compare document counts, missing-field rates, and values, and ensure rollback readiness; then gradually retire compatibility code.

An **illustrative one-time migration** SQL++ example—run only in a test environment after preparing backups and a rollout plan:

~~~sql
UPDATE `shop`.`catalog`.`products` AS p
SET p.display_name = p.displayName,
    p.price_vnd = p.priceVnd
UNSET p.displayName,
      p.priceVnd
WHERE p.display_name IS MISSING
  AND p.displayName IS NOT MISSING
  AND p.price_vnd IS MISSING
  AND p.priceVnd IS NOT MISSING;
~~~

The predicate above only covers documents that have **both** old fields and lack **both** new fields. Real datasets may contain partially migrated documents or missing fields; segment them and migrate separately rather than treating the sample query as a universal fix. SQL++ mutations can also conflict with active writers; schedule, measure, and validate before scaling up.

### When Removing a Field Turned @Transient

Changing a property from `@Field` to `@Transient` is also a **data contract change**. Audit code, queries, and indexes, and decide whether to purge the old data from documents or keep it temporarily for rollback support. For fields containing sensitive data, deletion policies must cover replicas, backups, read models, and relevant logs per system requirements.

## 9. Diagnosing Common Issues

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Java field reads as `null` despite JSON having data | JSON stores `displayName` while mapping expects `display_name` | Inspect raw body, compare with `@Field` and migration status |
| Query by price returns no rows | SQL++ uses `priceVnd` instead of `price_vnd` | Compare actual field names, fix query/index, and run `EXPLAIN` |
| Ephemeral data disappears after `findById` | Field annotated with `@Transient` is not persisted | Recompute/re-attach in service if still needed |
| Field without `@Field` still appears in JSON | Default mapping still persists properties | Add `@Transient` if intentionally excluding from document |
| Added Java `transient` keyword yet field is still saved | Confused Java Serialization with Spring Data persistence | Use `org.springframework.data.annotation.Transient` |
| Transient field appears in HTTP response | Jackson is a separate serialization system | Use response DTOs or appropriate Jackson rules |
| Old documents still contain `@Transient` field | Changing code annotation does not scan and migrate existing data | Run a verified migration if old data must be purged |
| New document unreadable via repository | Wrong ID or scope/collection | Check `@Id`, `@Scope`, `@Collection`, and actual key |
| Concurrent writes throw `OptimisticLockingFailureException` | `@Version` detected CAS change | Re-read, re-validate business rules, and perform bounded retry |
| Renaming Java property breaks queries | Derived methods use Java names; SQL++ uses JSON names | Inspect every query path and mapping |

In particular, do not conflate three distinct actions: `@Field` **renames in persistence**, `@Transient` **excludes from persistence**, and `@JsonIgnore` **controls a separate serialization channel**. Apply the right annotation for the problem at hand.

## 10. Guided Practice Exercise

An e-commerce system has a `Customer` entity with these requirements:

- Stored in `shop.crm.customers`, key `customer::u100`.
- Java properties are `fullName`, `email`, `active`; JSON needs `full_name`, `email`, `active`.
- Field `lastViewedPage` is only for per-session UI polish.
- Field `supportCorrelationId` is only for correlating logs within the current request.
- When `fullName` changes, the new data must be saved; the two ephemeral fields must not be saved.

**Suggested solution:**

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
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

    @Field("full_name")
    private String fullName;

    @Field
    private String email;

    @Field
    private boolean active;

    @Version
    private Long version;

    @Transient
    private String lastViewedPage;

    @Transient
    private String supportCorrelationId;

    protected Customer() {}

    public Customer(String customerCode, String fullName, String email) {
        this.id = "customer::" + customerCode;
        this.fullName = fullName;
        this.email = email;
        this.active = true;
    }

    public String getId() { return id; }
    public String getFullName() { return fullName; }

    public void rename(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.fullName = name;
    }

    public void attachSupportCorrelationId(String id) {
        this.supportCorrelationId = id;
    }
}
~~~

When persisting this entity, the default JSON body contains `full_name`, `email`, `active`, and potentially `_class` type metadata; document key `customer::u100` sits outside the body. The `@Transient` fields are not saved. Reading via repository by ID reloads persisted properties; session-scoped data must be re-attached from context.

### Self-Check

1. **Does `@Field("full_name")` rename the Java field `fullName`?** No; it only specifies the persisted name.
2. **Does omitting `@Field` mean a field is not persisted?** No; many properties are still mapped by default convention.
3. **Does adding `@Transient` delete that field from all existing documents?** No; migration must be accounted for.
4. **Can a `@Transient` field be serialized by Jackson into an API response?** Possibly, depending on getters and Jackson configuration; use DTOs when control is needed.
5. **Should SQL++ queries filter on `fullName` or `full_name`?** `full_name`, because that is the actual JSON field.
6. **Is an index needed for `findById("customer::u100")`?** No secondary index is required for KV access by key.
7. **For a computed cache field, should you store it in Couchbase or mark it `@Transient`?** If it can be recomputed and is not a business snapshot that must be preserved, `@Transient` is usually appropriate; if historical accuracy or long-term synchronization is required, design an explicitly persisted field.

## 11. Checklist for Production Projects

- [ ] Clearly distinguish Java names, JSON names, and document keys.
- [ ] Import Spring Data Couchbase's `@Field` and Spring Data's `@Transient`.
- [ ] Define a naming convention and avoid arbitrary field renames after data exists.
- [ ] Only use `@Transient` for state that does not need to be restored from the document.
- [ ] Separate persistence control from HTTP JSON, logging, and security controls.
- [ ] Write SQL++/indexes using persisted field names; write derived queries using Java property names.
- [ ] Verify CRUD on real documents and compare JSON bodies before/after save and load.
- [ ] Account for CAS, TTL, transactions, and other writers before migrations or bulk edits.
- [ ] Plan compatibility and test legacy data when renaming or removing fields.

## References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entity structure, `@Field`, `@Transient`, constructors, and object mapping principles.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): derived queries and ID/query access paths.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): `@Scope`, `@Collection`, and determining storage targets.
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): transactions, optimistic locking, and write consistency.
- [Couchbase — SQL++ CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): indexes on actual JSON fields.
- [Spring Data Commons — Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): property mapping rules and distinguishing `@Transient` from Java `transient`.
