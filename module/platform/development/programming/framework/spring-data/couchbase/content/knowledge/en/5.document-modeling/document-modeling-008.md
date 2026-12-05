# Constructors, @PersistenceCreator, and Immutable Entity Instantiation in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **two mapping phases** from a Couchbase document to a Java entity: instance creation and populating remaining properties.
2. Choose the right constructor or factory method according to Spring Data's rules, using `@PersistenceCreator` to disambiguate multiple creation paths.
3. Design **immutable entities** with `final` fields, full constructors, static factories, and copy-returning methods instead of setters.
4. Use `@Id`, `@Field`, `@Version`, records/value objects, and immutable collections while keeping repository read–write support intact.
5. Diagnose missing parameter names, incompatible JSON types, newly added fields, constructors with side effects, and updates against stale CAS values.
6. Know when to test mapping against real Couchbase, including when using `CouchbaseTemplate`, transactions, or reactive APIs.

This lesson belongs to the **Document Modeling** chapter of the **SPRING_DATA_COUCHBASE** module. Spring Data Couchbase maps Java objects with JSON in Couchbase and supports repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection, CAS, TTL, transactions, and reactive APIs. Among these capabilities, **the constructor used to construct an entity from stored data** is an easily overlooked detail that directly impacts correctness, maintainability, and schema evolution safety.

## 1. Why Do Constructors Matter for Document Mapping?

An API reading a product from Couchbase often looks very simple:

~~~java
Product product = productRepository.findById("product::coffee250")
    .orElseThrow();
~~~

However, after Couchbase returns the JSON body and metadata, Spring Data must:

1. Determine the **Java type to construct**, based on what the repository/template expects and type-mapping metadata if needed.
2. Select a **constructor or static factory method** to create the instance.
3. Map each constructor argument from the corresponding field in the document, including custom `@Field` names. Special properties such as `@Id` and `@Version` are populated from document key/CAS metadata.
4. Populate any persistent properties **not consumed by the constructor** via the appropriate property population mechanism.
5. Return the materialized entity to the service.

~~~mermaid
flowchart LR
    A["Couchbase\nkey + CAS + JSON"] --> B["Mapping context"]
    B --> C["Select constructor\nor factory"]
    C --> D["Create instance"]
    D --> E["Populate remaining properties"]
    E --> F["Java entity"]
~~~

If an entity has **setters** and a no-arg constructor, the final step can assign each field after instantiation. If an entity has **`final` fields**, a constructor taking all required data creates a complete instance from the start. This is why Spring Data recommends immutable models and full constructors when they fit the domain design.

Key distinction: JSON **does not contain constructors**, and `@Document` **does not automatically select a specific constructor** when a class defines multiple creation paths. The framework must choose according to its documented mapping rules.

## 2. Spring Data Rules for Selecting Creation Paths

According to current Spring Data Couchbase/Spring Data Commons documentation, creation path selection follows these cases (precedence order matters):

| Case | Selected Creation Path | Points to Note |
| --- | --- | --- |
| Exactly **one static factory method** annotated with `@PersistenceCreator` | That factory method | Factory parameters must be resolvable from persisted data |
| Class has only **one constructor** | That single constructor | Can be used even without a no-arg constructor |
| Multiple constructors, with **one constructor** annotated with `@PersistenceCreator` | The annotated constructor | Resolves ambiguity between business constructors and persistence constructors |
| Java `record` | **Canonical constructor** | Component names correspond to property names |
| Has a no-arg constructor and no higher-precedence path applies | No-arg constructor | Remaining fields are populated afterward; other constructors may be ignored |

If multiple constructors exist with no clear choice under these rules, mapping may fail to find a suitable constructor or behave unexpectedly. Avoid designs relying on guesswork: annotate explicitly or consolidate constructors.

**Import `@PersistenceCreator` from the right package:**

~~~java
import org.springframework.data.annotation.PersistenceCreator;
~~~

Do not confuse it with JPA's `@PersistenceContext`; older Spring Data codebases may show the formerly used `@PersistenceConstructor`. In modern code, use `@PersistenceCreator` and check your actual dependency version.

### A Single Constructor: No Need for a No-Arg Constructor

~~~java
public class Category {
    private final String code;
    private final String label;

    public Category(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public String getCode() { return code; }
    public String getLabel() { return label; }
}
~~~

If Spring Data needs to materialize `Category` as a nested object and this is the sole constructor with mapped parameters, it can instantiate the object directly from `code` and `label`. You **do not have to add a no-arg constructor just because you are working with JSON**.

However, binding the right values requires **constructor parameter names** to be discoverable; this is an easy detail to miss in build configuration.

## 3. Constructor Parameter Names and @Field

Constructor arguments bind to **Java property names**, and the mapping context resolves the corresponding Couchbase field names. Consider:

~~~java
@Field("display_name")
private final String displayName;

@Field("price_vnd")
private final long priceVnd;

@PersistenceCreator
public Product(String displayName, long priceVnd) {
    this.displayName = displayName;
    this.priceVnd = priceVnd;
}
~~~

JSON contains:

~~~json
{
  "display_name": "Coffee Beans",
  "price_vnd": 150000
}
~~~

- The Java parameter names are **`displayName`** and **`priceVnd`**, matching the Java property names.
- The mapper knows `displayName` corresponds to JSON key `display_name` because of `@Field`.
- Renaming the Java parameter to `name` with no matching property may prevent Spring Data from resolving the argument.
- If legacy documents use different JSON names, the constructor does not act as a migration itself.

For Java parameter names to survive into bytecode, compile with **`-parameters`** or supply metadata via `@ConstructorProperties`:

~~~java
import java.beans.ConstructorProperties;

@ConstructorProperties({"displayName", "priceVnd"})
public Product(String displayName, long priceVnd) {
    this.displayName = displayName;
    this.priceVnd = priceVnd;
}
~~~

The snippet above only illustrates metadata; in real classes choose one consistent configuration approach. If the project uses Spring Boot/Maven/Gradle, verify that the compiler emits parameter metadata rather than assuming it just because parameter names appear in source code.

**Do not name parameters after JSON names if the Java property name differs.** `@Field("display_name")` handles storage naming differences; the constructor should match the `displayName` property.

## 4. Starting from a Mutable POJO: Familiar Yet Prone to Invalid States

A conventional entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Product {
    @Id
    private String id;

    @Field("display_name")
    private String displayName;

    @Field("price_vnd")
    private long priceVnd;

    protected Product() {}

    public Product(String id, String displayName, long priceVnd) {
        this.id = id;
        this.displayName = displayName;
        this.priceVnd = priceVnd;
    }

    public void setDisplayName(String name) {
        this.displayName = name;
    }
}
~~~

Spring Data can instantiate via the no-arg constructor and populate properties afterward. Yet while the object is being constructed, it is not yet in a complete domain state; exposing public setters also lets application code bypass rules like "price cannot be negative" or "SKU cannot be blank."

Mutable styles remain practical in simple cases, especially when other libraries expect certain conventions. However, when you want an entity to always uphold basic invariants, you can switch to a **full-args constructor and copy-on-change methods**.

## 5. Core Example: Immutable Product Entity

Suppose products reside in bucket `shop`, scope `catalog`, collection `products`. The bucket is configured via connection settings; scope and collection are specified on the entity.

This example uses **Java 17+** and modern Spring Data Couchbase. `Product` has `final` fields and no setters; the ID is assigned prior to saving to avoid generating and mutating an ID on an immutable object later.

~~~java
package com.example.shop.catalog;

import java.util.List;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public final class Product {

    @Id
    private final String id;

    @Version
    private final Long version;

    @Field("display_name")
    private final String displayName;

    @Field("price_vnd")
    private final long priceVnd;

    @Field
    private final Packaging packaging;

    @Field
    private final List<String> tags;

    // Constructor for Spring Data: contains all persistent properties.
    @PersistenceCreator
    public Product(
            String id,
            Long version,
            String displayName,
            long priceVnd,
            Packaging packaging,
            List<String> tags) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid ID");
        }
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Invalid product name");
        }
        if (priceVnd < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }
        this.id = id;
        this.version = version;
        this.displayName = displayName;
        this.priceVnd = priceVnd;
        this.packaging = Objects.requireNonNull(packaging, "packaging");
        this.tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }

    // Business factory: invoked with required data on creation.
    public static Product create(
            String sku, String displayName,
            long priceVnd, Packaging packaging) {
        if (sku == null || !sku.matches("[a-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        return new Product(
            "product::" + sku,
            null, // CAS not yet read from Couchbase
            displayName, priceVnd, packaging, List.of()
        );
    }

    // Mutations return a new object, preserving the loaded ID and CAS.
    public Product rename(String newName) {
        return new Product(
            id, version, newName, priceVnd, packaging, tags
        );
    }

    public Product changePrice(long newPriceVnd) {
        return new Product(
            id, version, displayName, newPriceVnd, packaging, tags
        );
    }

    public Product addTag(String tag) {
        if (tag == null || !tag.matches("[a-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid tag");
        }
        if (tags.contains(tag)) {
            return this;
        }
        if (tags.size() >= 20) {
            throw new IllegalStateException("Too many tags");
        }
        var next = new java.util.ArrayList<>(tags);
        next.add(tag);
        return new Product(
            id, version, displayName, priceVnd, packaging, next
        );
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getDisplayName() { return displayName; }
    public long getPriceVnd() { return priceVnd; }
    public Packaging getPackaging() { return packaging; }
    public List<String> getTags() { return tags; }
}
~~~

Four noteworthy design decisions:

1. **`@Id` on `final String id`:** this is the Couchbase document key. The constructor accepts an ID already created by the service/factory, so on reload Spring Data can pass the key into the constructor.
2. **`@Version` on `final Long version`:** this is the CAS managed by Couchbase. The constructor accepts CAS to restore the exact version; never increment `version` manually like a counter.
3. **`@Field` and constructor parameters:** Java uses `displayName`, JSON uses `display_name`; Spring Data resolves this via mapping metadata.
4. **`List.copyOf(tags)`:** keeps an unmodifiable collection copy behind the getter; if elements were mutable objects, element immutability would also be needed.

`@PersistenceCreator` in the example explicitly documents the constructor to use. Since the class has only one constructor, the annotation is optional, yet helpful for readers and safe if another constructor is added later. An even cleaner option is **keeping just one all-args constructor and multiple unannotated static factories**; Spring Data normally picks the sole constructor automatically.

### 5.1. Nested Value Object Using a Record

~~~java
package com.example.shop.catalog;

import org.springframework.data.couchbase.core.mapping.Field;

public record Packaging(
    @Field("weight_grams") int weightGrams,
    @Field String material
) {
    public Packaging {
        if (weightGrams <= 0 || material == null || material.isBlank()) {
            throw new IllegalArgumentException("Invalid packaging");
        }
    }
}
~~~

`record` suits small, immutable value objects with a canonical constructor matching their components. Spring Data supports selecting a Java record's canonical constructor during materialization; `@Field("weight_grams")` specifies a JSON name different from the Java component name. Verify annotations on record components with your active Java/Spring Data version via real write–read tests.

When saving a `Product` with key `product::coffee250`, an illustrative JSON body is:

~~~json
{
  "_class": "com.example.shop.catalog.Product",
  "display_name": "Coffee Beans 250 g",
  "price_vnd": 150000,
  "packaging": {
    "weight_grams": 250,
    "material": "paper"
  },
  "tags": ["coffee", "organic"]
}
~~~

`_class` may be stored in the body by Spring Data's type mapper depending on configuration. `id` is the document key and `version` represents CAS metadata, so the example omits both from the JSON body.

## 6. Using Repositories with Immutable Entities

~~~java
package com.example.shop.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {
}
~~~

The service must capture the **new instance** returned by `rename` or `changePrice`:

~~~java
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final ProductRepository products;

    public CatalogService(ProductRepository products) {
        this.products = products;
    }

    public Product createProduct() {
        Product product = Product.create(
            "coffee250",
            "Coffee Beans 250 g",
            150000,
            new Packaging(250, "paper")
        );
        return products.save(product);
    }

    public Product rename(String id, String name) {
        Product current = products.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        Product next = current.rename(name);
        return products.save(next);
    }
}
~~~

**Why must you use `return products.save(...)`?** An immutable entity cannot mutate persistence-managed fields via setters. Depending on the API/version, the save operation can return a new instance carrying refreshed metadata such as the new CAS. Always use the instance returned by the repository for subsequent updates, and verify round-trips on real Couchbase.

Incorrect usage:

~~~java
Product current = products.findById(id).orElseThrow();
current.rename("New Name"); // Discarded result: current is unchanged.
products.save(current);    // May overwrite with stale data.
~~~

Correct usage:

~~~java
Product current = products.findById(id).orElseThrow();
Product renamed = current.rename("New Name");
Product saved = products.save(renamed);
~~~

`findById(id)` normally goes through KV by document key, needing no secondary index. Repository queries like `findByDisplayName(...)` use SQL++ on JSON attributes and require suitable indexes; being immutable or mutable **does not change** those access paths.

### 6.1. CAS and Immutable Versions

Suppose two requests concurrently load `Product` at CAS A:

- Request 1 creates a copy via `changePrice(155000)` carrying version A and saves successfully; Couchbase issues a new CAS.
- Request 2 creates a copy via `rename(...)` also carrying version A and saves. With optimistic locking via `@Version`, it receives `OptimisticLockingFailureException`.
- Request 2 **must reload the current document**, create a new copy, re-validate business rules, and save again if still valid.

~~~java
// Conflict handling pattern at HTTP/service layer, illustrative code:
try {
    Product current = products.findById(id).orElseThrow();
    return products.save(current.rename(newName));
} catch (org.springframework.dao.OptimisticLockingFailureException ex) {
    throw new IllegalStateException(
        "Product has changed, please reload", ex
    );
}
~~~

Retries can apply to idempotent operations after **re-reading and re-evaluating**. Never retry infinitely, and never place payments or notifications inside retryable blocks without idempotency controls. `@Version` protects conflicts at the **document level**, not per individual field.

### 6.2. Unique Creation Is Not Unconditional `save`

A stable `id` enables fast reads, yet `save` is not an "insert-only" contract in every situation. If you must prevent overwrites when two requests create the same `Product` simultaneously, use an insert operation with create-only semantics and handle key-already-exists errors. Verify how repositories/templates behave in your specific version; when explicit KV insert control is required, use the appropriate template/SDK API.

## 7. When Is @PersistenceCreator Truly Needed?

### 7.1. Multiple Constructors Serving Two Purposes

A class often needs a **concise** constructor for domain code and a **full** constructor for persistence. Never leave the choice to framework guesswork.

~~~java
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class Customer {
    @Id
    private final String id;
    private final String fullName;
    private final boolean active;

    // Business constructor.
    public Customer(String id, String fullName) {
        this(id, fullName, true);
    }

    // Constructor used by Spring Data to restore persisted data.
    @PersistenceCreator
    public Customer(String id, String fullName, boolean active) {
        if (id == null || id.isBlank() ||
                fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Invalid Customer data");
        }
        this.id = id;
        this.fullName = fullName;
        this.active = active;
    }

    public String getId() { return id; }
    public String getFullName() { return fullName; }
    public boolean isActive() { return active; }
}
~~~

Without `@PersistenceCreator`, adding a no-arg constructor or multiple overloads can cause materialization to pick an unintended path. When using `@PersistenceCreator`, annotate strictly **one creation path**.

### 7.2. Using Static Factories to Avoid Constructor Overloads

An easier-to-manage design keeps a single full constructor while expressing domain variations as static factories:

~~~java
@Document
public class Coupon {
    @Id private final String id;
    private final String code;
    private final boolean enabled;

    public Coupon(String id, String code, boolean enabled) {
        this.id = id;
        this.code = code;
        this.enabled = enabled;
    }

    public static Coupon create(String code) {
        return new Coupon("coupon::" + code, code, true);
    }
}
~~~

Spring Data has one constructor for materialization, while application code calls `Coupon.create(...)` for new instances. This avoids needing `@PersistenceCreator` merely to disambiguate constructors.

### 7.3. @PersistenceCreator on a Static Factory Method

Spring Data can also use a **static factory method annotated with `@PersistenceCreator`**. For example:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class Warehouse {
    @Id
    private final String id;
    private final String region;

    private Warehouse(String id, String region) {
        this.id = id;
        this.region = region;
    }

    @PersistenceCreator
    public static Warehouse fromStoredState(String id, String region) {
        return new Warehouse(id, region);
    }

    public static Warehouse create(String code, String region) {
        return new Warehouse("warehouse::" + code, region);
    }
}
~~~

Crucially, the **parameters of the persistence factory** must still match mapped data rather than arbitrary creation logic. Never mark a factory that reads current wall-clock time, makes network calls, or generates fresh IDs as the persistence creator; reading legacy documents would mutate state unintentionally.

## 8. Records, Final Classes, and True Immutability

`record` streamlines constructors and value semantics:

~~~java
public record GeoPoint(double latitude, double longitude) {
    public GeoPoint {
        if (!Double.isFinite(latitude) || !Double.isFinite(longitude)
                || latitude < -90 || latitude > 90
                || longitude < -180 || longitude > 180) {
            throw new IllegalArgumentException("Invalid coordinates");
        }
    }
}
~~~

For nested value objects inside entities, records are usually very clean. Using a record as a **root entity** can also work since Spring Data picks its canonical constructor; however, roots involve `@Id`, `@Version`, store-managed metadata, and state transitions that should be verified against your actual converter/repository version. If a record holds a `List` or `Map`, make a **defensive copy** to prevent external mutation.

Immutability is **not synonymous** with putting `final` on every field:

~~~java
private final List<OrderLine> lines;
~~~

If the constructor assigns `this.lines = lines` directly, callers holding a reference to an `ArrayList` can still append items after the entity is constructed. A safer approach:

~~~java
this.lines = List.copyOf(lines);
~~~

Even then, if `OrderLine` itself is mutable, element contents can still change; use records or immutable child classes and guard the aggregate lifecycle.

## 9. Constructors with Missing Data and Schema Evolution

Couchbase has a flexible schema. An older document may **lack a field** newly added to the Java class.

For example, version 1:

~~~json
{
  "display_name": "Coffee 250 g",
  "price_vnd": 150000
}
~~~

Version 2 adds:

~~~java
@Field
private final String currency;
~~~

If the persistence constructor requires `currency` and checks `currency != null`, loading legacy documents will fail. If `currency` is a primitive or relies on an unverified default, the application may silently materialize wrong values.

**Safe workflow when adding a required field:**

1. Audit documents missing the field or containing `NULL`/mismatched types.
2. Define a justified business default (e.g., default `"VND"` only if every legacy price is guaranteed to be VND).
3. Either run **data migration** before deploying the new constructor, or ship a backward-compatible reader phase via converters/constructors that handle legacy records.
4. Update write paths so all new writes include the field.
5. Verify readbacks, search queries, exports, and rollback using representative documents from older versions.

If a legacy value is legitimately optional, model it with explicit wrapper/optional semantics in the domain rather than assuming every missing field can be ignored as `null`.

### 9.1. Constructors Supplying Live Defaults: What to Avoid

~~~java
// Design bug: recomputes createdAt every time the document is read.
public Order(String id, String status) {
    this.id = id;
    this.status = status;
    this.createdAt = java.time.Instant.now();
}
~~~

Creation timestamp is historical data. If the persistence constructor regenerates it, every read of an old document can produce a new `createdAt`, corrupting reports and business state. Instead:

- Include `createdAt` in the full constructor and map the persisted value.
- Use a business static factory `create(...)` to stamp the timestamp **when creating a new document**.
- Run an explicit migration for documents missing `createdAt` instead of defaulting to current time on read.

This principle also covers IDs, default statuses, totals, and finalized values: **materialization must restore state, never execute a new business transaction**.

### 9.2. @Transient and Derived Values

A `@Transient` property is not loaded from JSON by Spring Data. Even if a constructor accepts it, the value coming from persistence will be null/default. Avoid making transient fields mandatory parameters of the persistence constructor without dedicated handling.

~~~java
@Transient
private String displayLabelCache;
~~~

Compute `displayLabelCache` from `displayName` and `priceVnd` on demand or via pure helper methods. Do not confuse `org.springframework.data.annotation.Transient` with Java's `transient` keyword or Jackson's `@JsonIgnore`: those belong to different serialization contexts.

## 10. Generated IDs, @Version, and Withers on Immutable Objects

Having a factory generate `@Id` upfront on immutable entities is simple. However, some systems rely on **persistence-generated IDs**. In that case, a `final` field cannot be updated via a conventional setter.

Spring Data Commons supports several ways to materialize/populate values on immutable objects:

- Full constructor accepting the generated ID;
- **`withId(...)`**-style methods returning a copy with the new ID;
- Property population returning a copy through the persistence constructor when supported.

Example `withId` pattern:

~~~java
@Document
public class Ticket {
    @Id
    private final String id;

    private final String title;

    public Ticket(String id, String title) {
        this.id = id;
        this.title = title;
    }

    public Ticket withId(String newId) {
        return new Ticket(newId, title);
    }

    public String getId() { return id; }
    public String getTitle() { return title; }
}
~~~

This is merely a **copy-creation helper**, not an ID generation strategy itself. To have Spring Data Couchbase generate keys, configure `@GeneratedValue` per Spring Data Couchbase's API or generate keys in the service. Never assume naming a field `id` triggers automatic key generation.

Similarly, `@Version Long` receives CAS; in immutable entities, the full constructor must accept the store-managed version. In the `Product` example above, `rename` and `changePrice` preserve the old CAS for optimistic locking checks on save, and callers **must keep the instance returned by `save`** for further edits.

**Never alter CAS manually** to bypass conflict errors. Re-read the document, re-verify rules, and perform a valid update against the fresh version.

## 11. Performance and Technical Limits of Instantiation Strategies

Per Spring Data guidelines, **constructor-only materialization** can reduce property assignment overhead compared to empty instantiation followed by field-by-field population. Spring Data also generates instantiators/property accessors to cut reflection cost when classes meet eligibility criteria.

Factors that may force reflection fallbacks or limit optimization:

- The class is a **non-static inner class** holding an implicit outer instance reference.
- The persistence constructor is private or the class is incompatible with generated instantiators.
- Types, structure, or access modifiers prevent using generated property accessors.
- Java module/JPMS boundaries disallow required reflection access.
- Constructor parameter names are missing or JSON values cannot convert to parameter types.

Treat these as criteria to **verify**, not reasons to break encapsulation or distort public APIs arbitrarily. Reflection fallbacks still work in many cases; mapping correctness and data compatibility come first. If optimizing, measure latency and CPU under real workloads instead of assuming `final` automatically speeds everything up.

### When Should You Choose a Mutable POJO?

| Situation | Recommendation |
| --- | --- |
| Aggregate has complex invariants and few valid setters | Prefer immutable entity + copy-returning domain methods |
| Small value objects like address, dimensions, money | Record / immutable class |
| Legacy codebase with many convention-based converters/constructors | Keep mutable POJOs for compatibility, then migrate incrementally |
| Required fields change frequently during imports/migrations | Design compatible schema and explicit converters before locking down constructors |
| Very large document with many writers hitting one subfield | Re-evaluate aggregate boundaries, CAS, and sub-doc; Java immutability alone does not solve hot documents |

## 12. Do CouchbaseTemplate, SQL++, Transactions, or Reactive Change Constructor Behavior?

Both `CouchbaseTemplate` and repositories go through Spring Data's mapping layer when handling entities:

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public Product loadProduct(CouchbaseTemplate template, String id) {
    return template.findById(Product.class).one(id);
}
~~~

When the document key is known, the KV path normally applies without needing secondary indexes to fetch a single document by ID. When querying by `display_name` or other attributes, SQL++ with suitable indexes is used, and results must contain **sufficient metadata/fields for entity mapping**.

Example projection for a list view:

~~~sql
SELECT META(p).id AS documentKey,
       p.display_name AS displayName,
       p.price_vnd AS priceVnd
FROM `shop`.`catalog`.`products` AS p
WHERE p.price_vnd > 100000
ORDER BY p.price_vnd ASC
LIMIT 20;
~~~

This is a **projection**, not a full payload capable of materializing the `Product` above because it lacks `Packaging`, `tags`, CAS/type metadata, and matching aliases. Use DTOs/projections for list screens; if materializing full entities via custom repository queries, follow Spring Data's mapping requirements.

- **CAS:** belongs to document metadata and maps into `@Version`; preserve the exact version in immutable instances.
- **TTL:** applies to the entire document and does not alter constructor selection. If expired, `findById` finds no data to materialize.
- **Transactions:** coordinate multiple documents when business rules require it; constructors do not turn two `save` calls into an atomic transaction.
- **Reactive repository/template:** uses non-blocking I/O, yet still materializes entities via constructors/converters and still requires optimistic locking handling.
- **Bucket/scope/collection:** must target the right storage space; constructors cannot locate documents in another collection.

Never put side effects inside a persistence constructor assuming it runs only on record creation. Every load, query, or conversion can invoke that constructor; side effects cause duplicate execution and impure queries.

## 13. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Spring Data picks the wrong constructor | Multiple constructors without `@PersistenceCreator`, or a stray no-arg constructor | Annotate the intended constructor, or keep one all-args constructor plus static factories |
| Constructor arguments stay unpopulated | Missing `-parameters`/name metadata or mismatch with Java property names | Check compiler flags, `@ConstructorProperties`, and Java property names |
| JSON has `display_name` yet Java receives null | `@Field` mismatches JSON, or legacy data not migrated | Compare body against annotations; run verified migration |
| Reading old documents throws `IllegalArgumentException` | New constructor requires a previously absent field | Migrate data, build compatible reader, or apply justified defaults |
| `createdAt` changes on every read | Persistence constructor calls `Instant.now()` | Store timestamp in JSON and stamp new ones only in business factories |
| Called `rename` yet `save` did not change name | Immutable entity returned a new instance that was ignored | Use the returned `current.rename(...)` and `save(...)` |
| `final` List can still be mutated externally | Final reference without defensive copy | Use `List.copyOf` and immutable elements |
| Loading and updating hits conflict | `@Version` detected changed CAS | Re-read, re-check business rules, bounded retry |
| Reading records or nested classes fails | Constructor/record mapping, converter, or non-static inner class | Use top-level or static nested types; run round-trip tests |
| `findById` returns empty despite valid constructor | Wrong document key or bucket/scope/collection | Check keyspace, actual ID, and permissions |
| Query projection fails to build entity | Missing constructor-required fields or metadata | Use DTO/projection or SELECT matching mapper requirements |
| Generated ID missing on old instance | Immutable entity needs the new instance returned after save/ID generation | Capture returned result; use matching constructor or wither |
| `@Transient` is always null after read | Transient fields do not participate in persistence | Recompute or re-attach from request context rather than treating as persisted |

## 14. Practice Exercise: Immutable Order with CAS

Design `Order` in `shop.sales.orders` with these requirements:

- Document key `order::125`, VND total amount, status `DRAFT` or `CONFIRMED`.
- Up to 50 order lines, each with `sku`, `unitPriceVnd`, and `quantity`.
- The persistence constructor must restore **all states** including `CONFIRMED`; a business factory creates a new draft order with an empty list.
- Adding a line returns a **new Order**; the total amount must match the line list.
- Use `@Version` to prevent overwriting an `Order` concurrently edited by someone else.

### Reference Solution

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public final class Order {
    @Id
    private final String id;

    @Version
    private final Long version;

    @Field
    private final String status;

    @Field("total_amount_vnd")
    private final long totalAmountVnd;

    @Field
    private final List<OrderLine> lines;

    @PersistenceCreator
    public Order(
            String id, Long version, String status,
            long totalAmountVnd, List<OrderLine> lines) {
        if (id == null || id.isBlank() ||
                (!"DRAFT".equals(status) && !"CONFIRMED".equals(status)) ||
                totalAmountVnd < 0 || lines == null || lines.size() > 50) {
            throw new IllegalArgumentException("Invalid Order state");
        }
        this.id = id;
        this.version = version;
        this.status = status;
        this.totalAmountVnd = totalAmountVnd;
        this.lines = List.copyOf(lines);
    }

    public static Order draft(String id) {
        return new Order(id, null, "DRAFT", 0, List.of());
    }

    public Order addLine(OrderLine line) {
        if (!"DRAFT".equals(status) || line == null || lines.size() == 50) {
            throw new IllegalStateException("Cannot add line");
        }
        long nextTotal = Math.addExact(
            totalAmountVnd,
            Math.multiplyExact(line.unitPriceVnd(), line.quantity())
        );
        var nextLines = new ArrayList<>(lines);
        nextLines.add(line);
        return new Order(id, version, status, nextTotal, nextLines);
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getStatus() { return status; }
    public long getTotalAmountVnd() { return totalAmountVnd; }
    public List<OrderLine> getLines() { return lines; }
}

// Place OrderLine in its own file (or as a static nested type).
public record OrderLine(String sku, long unitPriceVnd, int quantity) {
    public OrderLine {
        if (sku == null || sku.isBlank() ||
                unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}
~~~

This is a minimal example. In a real project, add `@Scope("sales")`/`@Collection("orders")` if targeting that collection, verify the total amount upon materialization as well (not just when adding lines), and include tax/discount/currency rules. `Math.addExact`/`multiplyExact` catch integer overflow; complex payment flows require dedicated monetary types and precision rules.

With `OrderRepository extends CouchbaseRepository<Order, String>`:

~~~java
Order order = Order.draft("order::125")
    .addLine(new OrderLine("coffee250", 150000, 2));

Order saved = repository.save(order);
Order reloaded = repository.findById(saved.getId()).orElseThrow();

Order revised = reloaded.addLine(
    new OrderLine("cup01", 50000, 1)
);
Order updated = repository.save(revised);
~~~

Each step uses the **new instance**, especially after `save` to avoid reusing a stale CAS.

### Self-Check

1. **Does an entity with a single full constructor need a no-arg constructor?** No, provided Spring Data can resolve its parameters.
2. **Why is the constructor parameter `displayName` even though JSON uses `display_name`?** Arguments bind to Java properties; `@Field` handles the storage name.
3. **When is `@PersistenceCreator` most useful?** When multiple constructors exist or a dedicated factory method is designated for persistence.
4. **Why do `record`s fit value objects well?** They offer a canonical constructor and component-level immutability, though internal collections still require defensive copies.
5. **Does calling `product.rename("A")` and ignoring the return value update the old object?** No.
6. **Is `@Version Long` a schema version?** No; it represents CAS for optimistic locking checks.
7. **If an older document lacks `currency` while a new constructor requires non-null, what happens?** A materialization error; migration or compatible reading is required.
8. **Should a persistence constructor generate a new ID on every read?** No. Existing IDs must be restored; creation factories generate keys for new entities.
9. **Does using a reactive repository change which constructor is selected?** No; mapping still follows entity rules.
10. **Is a secondary index needed for `findById("order::125")`?** No, that is a key-based KV lookup.

## 15. Implementation Checklist

- [ ] Clearly identify root classes (`@Document`) and nested value objects.
- [ ] Review constructor counts; place `@PersistenceCreator` properly or keep a single all-args constructor.
- [ ] Ensure constructor parameter names have metadata (`-parameters`/`@ConstructorProperties`) and match Java properties.
- [ ] When `@Field("...")` is present, verify JSON names against Java properties and legacy data.
- [ ] Restore ID, CAS, creation timestamps, and statuses from persisted data; let business factories set initial values for new entities.
- [ ] Use `final`, defensive copies, and immutable value objects when true immutability is desired.
- [ ] Ensure all mutating operations on immutable entities return new instances, and services capture results returned by `save`.
- [ ] Test constructors against documents with missing fields, wrong types, nulls, and older schema versions.
- [ ] Handle `OptimisticLockingFailureException` and bound retries on concurrent updates.
- [ ] Choose repositories, templates, SQL++, and reactive APIs based on workload; each path must materialize entities consistently.
- [ ] Verify full bucket/scope/collection keyspace, type metadata, and indexes for non-ID queries.
- [ ] Run **real write–read** tests covering POJOs, annotated constructors, records, and immutable collections.

## Official References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): constructor resolution, `@PersistenceCreator`, immutability, property population, and Couchbase mapping.
- [Spring Data Commons — Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): constructor resolution, records, withers, parameter metadata, and optimization criteria.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): accessing entities by key and queries.
- [Spring Data Couchbase — Auto-generating Keys](https://docs.spring.io/spring-data/couchbase/reference/couchbase/autokeygeneration.html): generating IDs for entities.
- [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): scope/collection mapping.
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): multi-document coordination and consistency requirements.
