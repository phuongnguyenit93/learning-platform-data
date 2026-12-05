# Java Records and Limits to Verify When Entities Have Changing Metadata in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a `record` fits **value objects** well and can serve as a **Couchbase root entity** under certain conditions.
2. Map a record via `@Document`, `@Id`, `@Field`, `@Version`, and Java's canonical constructor.
3. Distinguish **immutable data inside a Java object** from **mutable metadata after writes** in Couchbase, especially CAS and expiry.
4. Design mutating operations by **creating a new record**, preserving the loaded document key and CAS version; capture the returned instance after `save`.
5. Identify what must be verified when using generated IDs, versions, nested collections, schema evolution, SQL++ projections, and reactive APIs.
6. Write read–write and concurrent-write tests to decide whether a **record**, an immutable class, or a mutable entity is the right choice.

This lesson belongs to the **Document Modeling** chapter of the **SPRING_DATA_COUCHBASE** module. The module uses Spring Data to map Java documents, interact via repositories/`CouchbaseTemplate`, run SQL++ queries, and operate Couchbase with bucket/scope/collection, indexes, TTL, CAS, transactions, or reactive APIs. Records do not alter these capabilities; they change **how Java objects are instantiated and how the application receives new state**.

## 1. Nature of Records: Reference Immutability, Not System-Wide Immutability

A Java `record` is a special kind of class designed to model data. Components generate `private final` fields, accessors, a canonical constructor, along with `equals`, `hashCode`, and `toString`.

Example:

~~~java
public record ProductSummary(String sku, String displayName, long priceVnd) {
    public ProductSummary {
        if (sku == null || sku.isBlank()
                || displayName == null || displayName.isBlank()
                || priceVnd < 0) {
            throw new IllegalArgumentException("Invalid ProductSummary");
        }
    }
}
~~~

You read fields via `summary.sku()` rather than `summary.getSku()` by default. There are no setters because components cannot be reassigned after construction.

However, this **only guarantees shallow immutability**:

~~~java
public record Basket(List<String> skus) {}

List<String> source = new ArrayList<>(List.of("coffee250"));
Basket basket = new Basket(source);

source.add("cup01");       // May mutate the contents of basket.skus().
basket.skus().add("tea01"); // May also mutate the list if it is an ArrayList.
~~~

For mutable collections, a record only holds an immutable reference. To guard against mutation through the reference, perform a defensive copy in the compact constructor:

~~~java
public record Basket(List<String> skus) {
    public Basket {
        skus = List.copyOf(Objects.requireNonNull(skus, "skus"));
    }
}
~~~

`List.copyOf` produces a list that forbids adding/removing elements and rejects `null` elements. If elements are mutable objects, choose immutable value objects or deep-copy when truly needed.

**Crucial limit:** records do not make JSON in Couchbase immutable. Another process can still update the document via SDK/SQL++; CAS changes even though your Java record was untouched. That is why **object state** must be separated from **persistence metadata**.

## 2. Distinguishing Records, Entities, and Couchbase Metadata

A Couchbase document has:

- **Document key:** identifies a document in a collection, used for KV commands.
- **JSON body:** business domain fields; can be mapped to record components.
- **CAS:** an opaque version token managed by Couchbase that changes when the document mutates; Spring Data can map it via `@Version`.
- **Expiry / TTL:** expiration time or retention policy of the document; not a Java record component by default.
- **Type mapping info:** e.g., `_class` in the JSON body if written by Spring Data's type mapper; distinct from document key/CAS.

~~~mermaid
flowchart LR
    R["Java record Product\nid, cas, name, price"] -->|"save"| K["Couchbase document"]
    K --> M["Metadata: key / CAS / expiry"]
    K --> B["JSON body: display_name / price_vnd / _class"]
    K -->|"read + mapping"| R2["New Product record"]
    R2 -->|"rename() creates copy"| R3["New record, keeps key/CAS"]
    R3 -->|"save, CAS checked"| K
~~~

For an entity record, annotations decide where each component maps:

| Record Component | Annotation | Source/Target |
| --- | --- | --- |
| `String id` | Spring Data `@Id` | Document key (metadata), **not automatically a JSON field** |
| `Long cas` | `@Version` | CAS (metadata), used for optimistic locking |
| `String displayName` | `@Field("display_name")` | JSON field `display_name` |
| `long priceVnd` | `@Field("price_vnd")` | JSON field `price_vnd` |
| `List<String> tags` | `@Field` | JSON array `tags` |
| `Instant createdAt` | `@Field("created_at")` | JSON field formatted by converter |

**Do not use `@Version` as a schema version.** A JSON field `schema_version` describes the data structure version managed by the application; CAS describes the physical write version of *one document*. Re-saving a record under the same key receives a new CAS even when the schema has not changed.

## 3. When Is a Record a Good Choice?

| Object | Should You Use Record? | Rationale and Constraints |
| --- | --- | --- |
| Embedded value objects: `Dimensions`, `Money`, `AddressSnapshot` | **Great fit** | Small values, initialized completely, no store-mutated metadata |
| DTO/API responses, SQL++ projections | **Good fit** | Transfers read data, no `@Id`/`@Version` lifecycle needed |
| Root entity with pre-assigned ID, copy-on-write updates | **Possible** | Must verify how mapper loads/returns CAS and persists immutable entities |
| Root entity needing auto-generated key after save | **Test thoroughly** | `id` is final; framework must create a new instance or use immutable property population |
| Aggregate with frequent state mutations | **Consider carefully** | Every change allocates a new record; easy to drop CAS if copied incorrectly |
| Object extending a stateful base class | **Not directly suitable** | Records are final and cannot extend another business class |
| Entity with mutable fields needing in-place setter edits | **Incompatible with that style** | No setters; update design must change |

There is no rule that "Spring Data requires mutable POJOs" or "every entity should become a record." For roots with metadata **mutated on save** and special operational constraints, evaluate your active Spring Data Couchbase version via integration tests rather than assuming compile-time compatibility suffices.

## 4. Root Entity Record Example: App-Assigned ID, Couchbase-Issued CAS

Suppose products live in bucket `shop`, scope `catalog`, collection `products`. The bucket is configured at the connection layer; scope/collection are declared on the entity.

### 4.1. Product.java

~~~java
package com.example.shop.catalog;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public record Product(
    @Id String id,
    @Version Long cas,
    @Field("display_name") String displayName,
    @Field("price_vnd") long priceVnd,
    @Field List<String> tags,
    @Field("created_at") Instant createdAt
) {
    // Compact canonical constructor: runs both on creation and when reading a document.
    public Product {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid document key");
        }
        if (displayName == null || displayName.isBlank() || priceVnd < 0) {
            throw new IllegalArgumentException("Invalid product information");
        }
        Objects.requireNonNull(createdAt, "createdAt");
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }

    // BUSINESS factory: only used when creating a new product.
    public static Product create(
            String sku, String name, long priceVnd) {
        if (sku == null || !sku.matches("[a-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        return new Product(
            "product::" + sku,
            null, // No CAS returned from Couchbase yet.
            name,
            priceVnd,
            List.of(),
            Instant.now()
        );
    }

    public Product rename(String newName) {
        return new Product(id, cas, newName, priceVnd, tags, createdAt);
    }

    public Product changePrice(long newPriceVnd) {
        return new Product(id, cas, displayName, newPriceVnd, tags, createdAt);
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
        var next = new ArrayList<>(tags);
        next.add(tag);
        return new Product(id, cas, displayName, priceVnd, next, createdAt);
    }
}
~~~

**Key decisions:**

1. `@Id` binds **document key** from `id`. The constructor does not generate IDs on reads; the factory creates `product::` + SKU only on creation.
2. `@Version` marks **CAS**. Use `Long` so an unsaved state is represented as `null`; never invent arbitrary CAS values.
3. `rename`, `changePrice`, and `addTag` create copies **preserving `id` and `cas`** from the loaded snapshot. Incrementing `cas` or stamping a timestamp breaks optimistic locking.
4. `createdAt` is part of the canonical constructor. Do not call `Instant.now()` every time an old document is materialized.
5. `tags = List.copyOf(tags)` makes a defensive copy against accidental mutation. Elements here are immutable `String`s.
6. The constructor rejects invalid data; that is beneficial, yet means reading **older documents missing fields** can fail until migrated.

**Limit to verify:** how Spring Data Couchbase handles record components with `@Id`/`@Version`, restores CAS, and returns a copy with the refreshed CAS after writes depends on mapper compatibility in your active framework version. This code illustrates a design needing integration tests, not a guarantee that every Spring Data Couchbase version supports this full lifecycle identically.

### 4.2. Document and Metadata After Saving

With `Product.create("coffee250", "Coffee Beans 250 g", 150000)`, the JSON body can look like:

~~~text
Bucket:        shop
Scope:         catalog
Collection:    products
Document key:  product::coffee250
CAS:           Issued by Couchbase after mutation
~~~

~~~json
{
  "_class": "com.example.shop.catalog.Product",
  "display_name": "Coffee Beans 250 g",
  "price_vnd": 150000,
  "tags": [],
  "created_at": "2026-11-25T03:15:00Z"
}
~~~

`_class` illustrates type mapper metadata in JSON; it can vary by configuration. `created_at` here shows ISO-8601 form; verify actual timestamp formatting with the active converter. `id` and `cas` do not appear in the body because they belong to document key and CAS metadata.

Upon reading back, data is represented in Java as a **new record instance**, with `id() = "product::coffee250"` and `cas()` holding the CAS converted to `Long` by Spring Data.

## 5. Canonical Constructor: Benefits and Risks During Materialization

A Java record has a **canonical constructor** matching its components exactly. Spring Data Commons prioritizes a record's canonical constructor when resolving persistence instantiation. You do not need to add a no-arg constructor; records also cannot use setter-based population like mutable POJOs.

Example:

~~~java
public record Dimensions(int widthMm, int heightMm, int depthMm) {
    public Dimensions {
        if (widthMm <= 0 || heightMm <= 0 || depthMm <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }
    }
}
~~~

When JSON provides `widthMm`, `heightMm`, and `depthMm`, the mapper uses the canonical constructor to instantiate the child object. If data lacks `heightMm`, the constructor may receive a default or fail conversion depending on the mapper; the `> 0` checks in the example catch missing/corrupt data instead of silently creating nonsensical dimensions.

### 5.1. Is @PersistenceCreator Needed on Records?

You do not need `@PersistenceCreator` on the canonical constructor just for Spring Data to recognize a standard record. When designing complex constructors or factories, Spring Data also supports `@PersistenceCreator`:

~~~java
import org.springframework.data.annotation.PersistenceCreator;
~~~

However, never place that annotation on a **creation-only** factory, such as one generating random IDs or reading current time. If persistence materializes via that factory, loading records from Couchbase will corrupt their meaning.

For root records, the most predictable pattern is usually:

- Canonical constructor taking all **persistent components**.
- Business static factory creating new objects, including initial ID and timestamp.
- Mutating methods returning new records while keeping loaded metadata.
- Queries/projections returning payloads sufficient for the mapper to invoke the canonical constructor.

### 5.2. Java Names and JSON Names

~~~java
public record ProductView(
    @Field("display_name") String displayName,
    @Field("price_vnd") long priceVnd
) {}
~~~

The constructor component uses the **Java name** `displayName`, whereas the persisted field in Couchbase uses `display_name`. Spring Data maps via `@Field` metadata. Records preserve component names in Java bytecode metadata; still verify compiler/module access configuration and converters in your runtime environment.

`@Field` here is `org.springframework.data.couchbase.core.mapping.Field`, not MongoDB's or JPA's annotation. Jackson rules used for HTTP JSON may differ; a response DTO does not inherently mirror the Couchbase document body.

## 6. Repositories: `save` Returns New State, Old Record Stays Unchanged

Declare a repository for the root:

~~~java
package com.example.shop.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository extends CouchbaseRepository<Product, String> {
}
~~~

Illustrative service:

~~~java
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product create(String sku, String name, long priceVnd) {
        Product newProduct = Product.create(sku, name, priceVnd);
        return products.save(newProduct);
    }

    public Product rename(String key, String newName) {
        Product current = products.findById(key)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        Product next = current.rename(newName);
        return products.save(next);
    }
}
~~~

Do not do this:

~~~java
Product loaded = products.findById(key).orElseThrow();
loaded.rename("New Name");       // DISCARDED RESULT: loaded is unchanged.
products.save(loaded);          // May overwrite with stale state.
~~~

Correct approach:

~~~java
Product loaded = products.findById(key).orElseThrow();
Product next = loaded.rename("New Name");
Product saved = products.save(next);
~~~

**Why does this matter?** Couchbase's CAS changes on every mutation, while `cas` is a final record component. The framework cannot call `setCas(...)` on the old instance. Verify whether the **instance returned by `save`** holds refreshed metadata and whether it is a different reference from the passed-in instance; never assume the framework mutates a record in place.

On some write paths, the safest way to be sure of the fresh CAS is to **re-read the document by key**; measure the overhead and verify how your repo/template version returns metadata. Never fabricate a new CAS in Java.

### 6.1. Lifecycle of Record Instances

| Moment | `id()` | `cas()` | Java Object |
| --- | --- | --- | --- |
| Created by factory | `product::coffee250` | `null` | New record, unsaved |
| After successful `save` | Same key | New CAS (verify returned value) | Potentially a new instance |
| Reloaded via `findById` | Same key | Actual document CAS | Newly materialized record |
| `rename` on loaded copy | Same key | Keeps current CAS | New copy, unsaved |
| `save` copy | Same key | Uses old CAS to check, Couchbase issues new CAS | Capture result or reload |
| Another writer edits first | Same key | Your CAS is stale | May raise optimistic locking error |

This is a **logical lifecycle to verify**, not a claim that `save` must return a distinct reference in every version. What is guaranteed is that **the old record cannot have its component values mutated in place**.

### 6.2. Do Not Confuse `save` with Insert-Only

`save` carries create/update semantics depending on entity state and persistence version. If business rules require "an SKU may be created strictly once," use an **insert-only** operation and handle key-already-exists errors. With `@Version Long cas`, `cas == null` can signal "unsaved"; never fill in an arbitrary CAS to force the framework to treat it as an update.

## 7. CAS / @Version: Records Do Not Solve Concurrent Writes

Suppose two requests read the same document at CAS A:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Couchbase
    participant B as Request B
    A->>DB: get(product::coffee250)
    B->>DB: get(product::coffee250)
    DB-->>A: Product CAS=A
    DB-->>B: Product CAS=A
    A->>DB: save(rename, expected CAS=A)
    DB-->>A: Success, CAS=B
    B->>DB: save(changePrice, expected CAS=A)
    DB-->>B: CAS mismatch / conflict
~~~

Without `@Version` or an appropriate CAS mechanism, a writer saving a stale snapshot can **overwrite changes** made by another writer. With `@Version`, Spring Data Couchbase can use CAS for optimistic locking; on conflict, the application layer catches `OptimisticLockingFailureException`.

Illustrative **conflict reporting** pattern:

~~~java
import org.springframework.dao.OptimisticLockingFailureException;

public Product renameSafely(String key, String name) {
    try {
        Product current = products.findById(key).orElseThrow();
        Product changed = current.rename(name);
        return products.save(changed);
    } catch (OptimisticLockingFailureException conflict) {
        throw new IllegalStateException(
            "Product was updated by another request", conflict
        );
    }
}
~~~

If **retrying**, re-read the document, rebuild the record, re-evaluate business conditions, and cap retry attempts. Never retry by calling `save(staleRecord)` repeatedly. Avoid repeating side effects like sending emails, charging payments, or publishing events without idempotency.

### 7.1. Why Watch Auto-Generated `equals`/`hashCode` on Records?

A record generates `equals` and `hashCode` from **all components**, including `cas`, lists, price, and name. Two records with the same document key but different CAS values will **not be equal** under `equals`.

~~~java
// Same id but different version or displayName:
boolean sameIdentity = first.id().equals(second.id());
// sameIdentity can be true while first.equals(second) is false.
~~~

Therefore:

- Do not use `record.equals()` to check **same entity identity** when entities have changing metadata or state.
- Avoid using root records as **keys in a `HashMap`/`HashSet` spanning multiple saves** if code relies on document-key identity.
- When comparing entities after updates, check `id()` for identity and compare state/CAS explicitly.

This is not a bug in records: it is the difference between **value equality** and **entity identity**.

## 8. Generated IDs and @Version Need the Most Verification

### 8.1. If ID Is Assigned Before `save`

The least complex pattern has the application build a stable key in a factory:

~~~java
Product p = Product.create("coffee250", "Coffee Beans", 150000);
// p.id() = "product::coffee250"; p.cas() = null
Product saved = repository.save(p);
~~~

No waiting for the store to populate a final field with an ID. `@Id` merely marks the component acting as the document key; it **does not auto-generate** keys without an explicit mechanism.

### 8.2. If Using Spring Data Couchbase's @GeneratedValue

Spring Data Couchbase provides `@GeneratedValue` and key generation strategies. For a root record with a final `@Id String id`, the mapper must **create a new record containing the generated ID** or use immutable property population. There is no setter to assign an ID onto the old instance.

Therefore, before pairing records with generated IDs, verify:

1. Key generation behavior on your **exact** Spring Data Couchbase version.
2. Whether the record's canonical constructor can accept the generated ID/CAS.
3. Whether `save` returns the instance with the generated ID or requires reloading.
4. Whether `isNew` detection distinguishes create vs. update properly with nullable `@Version`.
5. Whether repositories, templates, and reactive APIs behave consistently under that configuration.

If a case is not cleanly supported by your framework version, do not hack around `final` with reflection. Instead, **generate the ID in the service before building the record**, use an immutable class with `withId`/`withVersion` methods and verify mapping, or switch to a controlled mutable entity.

### 8.3. For Records, CAS Also Requires a New Copy

Even with a pre-assigned ID, `@Version Long cas` is mutable metadata. A record cannot update its `cas` component in place. To perform consecutive updates, the service must keep the record **with refreshed CAS returned via the mapper** or reload from the store.

Do not do this:

~~~java
// Wrong: manually incrementing CAS like a business version.
Product fakeNewVersion = new Product(
    old.id(), old.cas() + 1,
    old.displayName(), old.priceVnd(), old.tags(), old.createdAt()
);
~~~

CAS is an opaque token managed by Couchbase, **not a `+1` counter** incremented by application code. The snippet above will also throw if `old.cas() == null`.

### 8.4. TTL Is Metadata Outside the Record

When declaring `@Document(expiry = 3600)` on an expiring entity, expiration applies to the **document**, requiring no `expiry` JSON field. Adding an `expiresAt` component to a record has **business** meaning; it does not automatically set Couchbase TTL unless you configure or apply expiry through the appropriate API.

If TTL refreshes on writes, a materialized record will not contain the full expiry context if the application only maps `@Id` and `@Version`. Systems needing exact expiration timestamps must explicitly read/write expiry via SDK/template and test it, rather than inferring from Java immutability.

## 9. Nested Value-Object Records Are Usually Simpler Than Root Records

Records shine brightest when they **do not directly carry metadata mutated by Couchbase**:

~~~java
package com.example.shop.catalog;

import org.springframework.data.couchbase.core.mapping.Field;

public record Dimensions(
    @Field("width_mm") int widthMm,
    @Field("height_mm") int heightMm,
    @Field("depth_mm") int depthMm
) {
    public Dimensions {
        if (widthMm <= 0 || heightMm <= 0 || depthMm <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }
    }
}
~~~

On an entity:

~~~java
@Field
private Dimensions dimensions;
~~~

The JSON body can contain:

~~~json
{
  "dimensions": {
    "width_mm": 90,
    "height_mm": 160,
    "depth_mm": 55
  }
}
~~~

`Dimensions` is not a root document and needs no `@Document`, `@Id`, or `@Version`. To change `widthMm`, the application creates `new Dimensions(...)` and saves the `Product` holding the new value object. CAS still belongs to the root `Product`, not `Dimensions`.

### 9.1. List and Map Inside Records

If a record contains `List<OrderLine>` or `Map<String, String>`, guard against mutable references:

~~~java
public record CartSnapshot(
    List<CartLine> lines,
    Map<String, String> notes
) {
    public CartSnapshot {
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
        notes = Map.copyOf(Objects.requireNonNull(notes, "notes"));
    }
}

public record CartLine(String sku, int quantity) {
    public CartLine {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid CartLine");
        }
    }
}
~~~

Place the two `public` records in **two separate Java files** (or use appropriate nested records). `Map.copyOf` does not guarantee iteration order; if entry order matters to the UI, choose an ordered representation like `List`.

JSON structure remains arrays/objects just like POJOs. Records do not cause converters to enforce element uniqueness or apply separate TTLs to nested items.

## 10. Schema Evolution: Immutable Constructors Can Reject Legacy Data

Couchbase allows multiple JSON versions to coexist. A record is a fixed type whose canonical constructor expects the exact component count; this makes required contracts explicit, yet introduces **materialization risks** when schemas evolve.

Example legacy document:

~~~json
{
  "display_name": "Coffee Beans 250 g",
  "price_vnd": 150000,
  "created_at": "2026-11-20T01:00:00Z"
}
~~~

A new record requires `tags`:

~~~java
public Product {
    tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
}
~~~

If legacy JSON omits `tags`, the mapper may pass `null` into the constructor and throw. **Do not call that a Couchbase bug**; it is a mismatch between old data and the new object contract.

Handling options:

| Approach | When to Apply | Precautions |
| --- | --- | --- |
| Migrate JSON before deployment | Batch transformation possible and writers controlled | Verify counts/missing fields; never overwrite newer writes |
| Canonical constructor with valid defaults | New field is genuinely optional and default is meaningful | Distinguish missing, JSON null, and invalid data |
| Multi-schema compatible reading converter | Old data has variants requiring normalization on read | Test every version and mapping metadata |
| Read old DTO, convert to new domain model | Need decoupling between persistence schema and immutable model | Maintain clear conversion layer and retirement plan for old schema |

Example **only when domain rules permit** defaulting to an empty list:

~~~java
public Product {
    if (id == null || id.isBlank() || priceVnd < 0) {
        throw new IllegalArgumentException("Invalid Product");
    }
    tags = tags == null ? List.of() : List.copyOf(tags);
    Objects.requireNonNull(createdAt, "createdAt");
}
~~~

Be careful: `null` can originate from JSON `null` **or** a missing field, depending on the converter. If both cases require different semantics, do not collapse both into an empty list without distinguishing them in the data layer.

### 10.1. Renaming Fields with @Field Does Not Auto-Migrate

~~~java
@Field("display_name") String displayName
~~~

Does not automatically transform legacy JSON `"displayName": "..."` into `"display_name": "..."`. When a new record requires non-null values, an unmigrated field rename causes immediate read failures. Prepare compatible readers or migrations and verify SQL++/indexes against actual field names.

### 10.2. Primitives vs. Boxed Types

`long priceVnd` cannot represent "no price yet" as `null`. Under some mappings, missing numeric fields cause errors or default to `0`; if `0` is a valid price, data corruption becomes hard to spot.

For optional fields, consider `Long` or domain types with explicit rules. For required fields, migrations and validation must verify existing data before tightening constructors.

### 10.3. Do Not Regenerate Timestamps or Keys on Reads

Wrong:

~~~java
public Product {
    id = id == null ? "product::" + UUID.randomUUID() : id;
    createdAt = Instant.now();
}
~~~

The canonical constructor runs when **reloading** documents. Recomputing IDs or timestamps here makes the Java object diverge from the actual key and history in Couchbase.

Right: factories generate new keys/`createdAt` values, while the canonical constructor restores persisted values. If legacy data lacks `createdAt`, run a justified migration instead of defaulting to read time.

## 11. SQL++, Repository Projections, and Record DTOs

Records are great for **read projections** since they have no metadata-update lifecycle:

~~~java
public record ProductListItem(
    String documentKey,
    String displayName,
    long priceVnd
) {}
~~~

Illustrative SQL++ query for a catalog screen:

~~~sql
SELECT META(p).id AS documentKey,
       p.display_name AS displayName,
       p.price_vnd AS priceVnd
FROM `shop`.`catalog`.`products` AS p
WHERE p.price_vnd > 100000
ORDER BY p.price_vnd ASC
LIMIT 20;
~~~

This maps to a **DTO/projection**, not a full `Product` entity. Queries omitting `tags`, `created_at`, and CAS/type metadata fail to materialize the full root record or produce incomplete state. When using `@Query` to return entities, follow Spring Data Couchbase's field/metadata selection rules rather than fetching only three UI columns.

`findById("product::coffee250")` normally goes via KV by key and requires no secondary index. Queries on `display_name`/`price_vnd` use SQL++ and need workload-aligned indexes. **Records do not change KV vs. SQL++ routing**, only how converters construct results.

A DTO record used for HTTP JSON with Jackson also **does not automatically match** the JSON document written by Spring Data Couchbase. Use dedicated response classes to control security fields, display names, and API contracts.

## 12. When Is an Immutable Class Better Than a Record?

Records are concise, yet have limits:

- **Cannot extend a class** holding state/behavior; records are final.
- No arbitrary instance fields outside record components; important persistence metadata must appear as components or live elsewhere.
- `equals`/`hashCode` spans all state, which sometimes conflicts with key-based entity identity.
- No setters; the framework must support re-instantiation when IDs/CAS are generated or updated.
- Schema changes force the canonical constructor to handle new components; legacy data may not conform.
- Nested objects still need defensive copies if they hold mutable elements.
- Some specific mapping/converter/version mechanisms may not be thoroughly tested with records in your active version.

A regular **immutable class** can offer `withId`, `withVersion`, explicit `@PersistenceCreator` constructors, or domain-based identity `equals`. It gives greater control over property population and lifecycle:

~~~java
@Document
public final class ProductEntity {
    @Id
    private final String id;

    @Version
    private final Long version;

    private final String name;

    public ProductEntity(String id, Long version, String name) {
        this.id = id;
        this.version = version;
        this.name = name;
    }

    public ProductEntity withId(String newId) {
        return new ProductEntity(newId, version, name);
    }

    public ProductEntity withVersion(Long newVersion) {
        return new ProductEntity(id, newVersion, name);
    }
}
~~~

These `with...` methods are **copy-returning methods by design**, not a guarantee that every Spring Data Couchbase version invokes them automatically. Run integration tests if expecting the framework to populate ID/CAS that way.

With mutable entities, internal field updates and invariant-enforcing domain methods remain straightforward. Choose the simplest model that preserves **lifecycle correctness**, rather than forcing records purely for shorter syntax.

## 13. Metadata Mutations Differ from Business State Transitions

This is the easiest point to confuse when designing immutable entities:

| Change Type | Written to JSON Body? | Approach |
| --- | --- | --- |
| `displayName` changed | Yes | Create new record, keep old ID/CAS, save under same key |
| `priceVnd` changed | Yes | Validate business rules, copy-on-write, CAS |
| CAS changed after mutation | No, metadata | Receive via mapper/SDK, **never compute manually** |
| Expiry changed | Document metadata | Configure TTL/SDK/template appropriately |
| Document key changed | Cannot just edit a JSON field | Create new document key and handle references/migration |
| `schema_version` incremented | If used, JSON business/format field | Controlled schema upgrade/migration |
| `_class`/type alias changed | Type mapping in JSON body | Requires compatible reader or migration |
| Added required field | New JSON body | Migrate legacy data before new constructor rejects it |

**Example:** when `displayName` changes, reconstructing the record is purely in Java. Yet the new CAS only exists after writing to Couchbase; failing to capture the refreshed CAS causes the next update to fail. Conversely, adding `@Field("expiry") Instant expiresAt` only creates a business JSON field, not an actual Couchbase TTL.

## 14. Mandatory Integration Tests for Record Roots

Do not stop at unit tests calling `new Product(...)`. The goal is to confirm **your project's version of Spring Data Couchbase actually maps, persists, loads, and refreshes metadata accurately**.

### 14.1. Minimum Test Matrix

| Scenario | How to Test | Expected Outcome |
| --- | --- | --- |
| Save new Product | Factory `cas=null`, `repository.save` | Correct key, valid JSON body, no dropped fields |
| Reload Product | `findById` | Constructor receives ID and CAS, `tags` non-null |
| Metadata after save | Compare `saved.cas()` and reloaded record | Do not rely on stale record; verify how current CAS is obtained |
| Rename/price update | `saved.rename` then `save` | Same key, new state, CAS changes |
| Concurrent writes | Two copies from same CAS both save | CAS conflict raised when `@Version` is supported |
| Legacy doc missing tags | Insert old JSON into test collection | Default/migration or intentional error |
| Legacy doc wrong type | `price_vnd` as string or null | Clear error, no silent zeroing |
| Nested records | Product with Dimensions or List of value records | Nested values write and read back accurately |
| Generated ID (if used) | Save record with unassigned ID | New ID and CAS retrieved cleanly |
| TTL | Set short expiry on test entity | Document expires per policy, not just a JSON field |
| Reactive API (if used) | Save/get/update via reactive repository | Mapping and CAS match blocking path |

### 14.2. JUnit Pseudocode for Round-Trip and CAS

Assume the app has `ProductRepository`, isolated Couchbase test configuration, and unique test fixture IDs:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

// Assumption: @SpringBootTest with connected test Couchbase,
// repository injected and test fixture uses an isolated key.
@Test
void productRecordRoundTripAndCas() {
    Product inserted = repository.save(
        Product.create("coffee-test-01", "Test Coffee", 150000)
    );

    Product loaded = repository.findById(inserted.id()).orElseThrow();

    assertEquals("Test Coffee", loaded.displayName());
    assertEquals(150000, loaded.priceVnd());
    assertEquals(List.of(), loaded.tags());
    assertNotNull(loaded.cas());

    Product copy1 = repository.findById(inserted.id()).orElseThrow();
    Product copy2 = repository.findById(inserted.id()).orElseThrow();

    Product updated = repository.save(copy1.rename("New Coffee"));
    assertEquals("New Coffee", updated.displayName());

    assertThrows(
        OptimisticLockingFailureException.class,
        () -> repository.save(copy2.changePrice(160000))
    );
}
~~~

This is an **integration test sketch**, not a standalone runnable test without test environment setup, `List` import, fixture cleanup, and repository injection. Use Testcontainers or an isolated test Couchbase instance to avoid touching production data. If `save` does not return the refreshed CAS in your framework version, verify via reload; that signals the record/root model needs adjustment rather than pretending CAS refreshed automatically.

### 14.3. Inspecting JSON/Metadata with the SDK

The same key can be inspected with the Couchbase Java SDK for verification:

~~~java
var collection = cluster.bucket("shop")
    .scope("catalog")
    .collection("products");

var result = collection.get("product::coffee-test-01");
var body = result.contentAsObject();

System.out.println(body.getString("display_name"));
System.out.println(result.cas());
~~~

`result.cas()` is document metadata, while `body.getString("display_name")` is a JSON field. The document key is passed via `get(...)`, **requiring no `id` field in the body**.

Compare the CAS read by the SDK with the CAS populated into the record's `@Version` to verify mapping behavior in your active version.

## 15. Common Errors and How to Fix Them

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Record compiles yet `save`/read fails | Mapper/constructor/version unsupported in scenario | Check versions, converters, and integration tests; consider immutable class |
| `cas()` stays null after save | Old record cannot mutate; mapper did not return CAS-populated instance | Capture `save` result, reload, verify `@Version` mapping |
| Second save hits conflict | Reused record holding stale CAS | Reload, copy fresh state, and handle concurrency |
| Rename has no effect | Discarded return value from `rename` | Save the new record instead of the old one |
| `tags` values change unexpectedly | Only `final` reference, no defensive copy | Use `List.copyOf` and immutable elements |
| Legacy doc fails in compact constructor | Missing `tags` or `created_at` field | Migration or schema compatibility |
| `@Version` treated as schema version | Confused CAS with business field | Separate `schemaVersion` as a JSON field |
| ID changes upon reload | Generated ID inside canonical constructor | Generate only in creation factory |
| Test comparing two records with same key is false | `equals` includes CAS and other fields | Compare `id()` for entity identity |
| Using SQL++ projection to construct Product root | Missing constructor fields/CAS | Use DTO record for projections or SELECT per mapper rules |
| Missing data for new record component | Schema changed without migration | Define justified defaults or reading converter |
| Record needs setter for store-generated ID | No setter and no copy-population mechanism | Pre-generate ID, use immutable class/wither, or mutable entity |
| TTL expires even though record didn't change | Expiry lives in Couchbase metadata | Inspect TTL policies rather than Java objects |
| Using `record.equals` as map key across updates | Value equality shifts with state/CAS | Use `String` document key as the map key |

## 16. Practice Exercise: Immutable Cart Snapshot with CAS

**Prompt:** an application stores carts in `shop.sales.carts` under key `cart::u100`. A cart has `customerId`, a list of `CartLine`s, creation time, and CAS. Carts have a 1-hour TTL; adding lines must not mutate the original record. Two requests concurrently reading and editing the cart must trigger conflict detection using `@Version`.

Design:

1. Record `CartLine` with validated `sku` and `quantity`.
2. Root record `Cart` with `@Document(expiry = 3600)`, `@Id`, `@Version`, `@Scope`, `@Collection`.
3. Creation factory and `addLine` returning a new record preserving key and CAS.
4. Flow for `save` → `findById` → `addLine` → `save` and testing two concurrent writers.

### Suggested Solution

~~~java
package com.example.shop.sales;

public record CartLine(String sku, int quantity) {
    public CartLine {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid cart line");
        }
    }
}
~~~

~~~java
package com.example.shop.sales;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document(expiry = 3600)
@Scope("sales")
@Collection("carts")
public record Cart(
    @Id String id,
    @Version Long cas,
    @Field String customerId,
    @Field List<CartLine> lines,
    @Field("created_at") Instant createdAt
) {
    public Cart {
        if (id == null || id.isBlank()
                || customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid cart identifier");
        }
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
        Objects.requireNonNull(createdAt, "createdAt");
    }

    public static Cart create(String customerId) {
        return new Cart(
            "cart::" + customerId,
            null,
            customerId,
            List.of(),
            Instant.now()
        );
    }

    public Cart addLine(CartLine line) {
        if (line == null || lines.size() >= 30) {
            throw new IllegalArgumentException("Cannot add line");
        }
        var updated = new ArrayList<>(lines);
        updated.add(line);
        return new Cart(id, cas, customerId, updated, createdAt);
    }
}
~~~

This is a learning example: normalize/bound `customerId`, decide how to merge two lines with the same SKU, and avoid placing sensitive data in document keys. `@Document(expiry = 3600)` is a **document-level** TTL; it does not make an individual `CartLine` expire after 1 hour. If each write refreshes expiry, verify actual behavior for your API/version rather than inferring from Java code.

Repository and operation flow:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CartRepository extends CouchbaseRepository<Cart, String> {
}

// Create (or use insert-only if overwriting the key is disallowed).
Cart inserted = carts.save(Cart.create("u100"));

// Read to obtain the CAS supplied by Couchbase.
Cart current = carts.findById(inserted.id()).orElseThrow();

// Create a new record, preserve current CAS, and save.
Cart updated = carts.save(
    current.addLine(new CartLine("coffee250", 2))
);
~~~

**Two-writer case:** read `Cart a` and `Cart b` from the same key before any write; after `save(a.addLine(...))`, attempt `save(b.addLine(...))`. Expect a conflict when `@Version`/CAS works properly on your Spring Data Couchbase version. If no conflict occurs, inspect mapping and write strategy; **never assume** records automatically supply optimistic locking.

### Self-Check

1. **Does a record have a setter for `cas`?** No; a new instance must be materialized when metadata changes.
2. **Is `@Id` stored in the JSON body or in metadata?** It is the Couchbase-managed document key, not automatically a JSON field.
3. **Can you manually increment `cas` to update a record?** No. CAS is issued by Couchbase and acts as a concurrency check token.
4. **Why is `List.copyOf` needed in the compact constructor?** To prevent an external mutable `List` from mutating the record's data.
5. **Why does `Cart.create` use `Instant.now()` while the canonical constructor does not?** The factory creates new objects; the persistence constructor must restore persisted timestamps.
6. **Do two records with the same ID and different CAS compare equal with `equals`?** Not necessarily; records compare all components.
7. **Does Cart's TTL expire individual CartLines separately?** No, TTL is document-level metadata.
8. **When needing generated IDs after save, what must be tested?** Whether the framework returns/builds a record copy containing the new ID and CAS.
9. **Can a three-column SQL++ projection construct a six-component root record?** Do not assume so; use a DTO or SELECT matching mapper requirements.
10. **Does a reactive repository eliminate CAS/immutability caveats?** No; it only changes I/O execution.

## 17. Checklist for Adopting Record Entities

- [ ] Classify whether the record is a **value object**, **DTO**, or **root entity** with metadata lifecycle.
- [ ] Verify your Java and Spring Data Couchbase versions support mapping the record components and annotations used.
- [ ] For roots, apply `@Id` and `@Version` properly when CAS is needed; never confuse `version` with schema version.
- [ ] Prefer application-generated IDs if generated IDs on immutable records have not been verified.
- [ ] Never generate IDs, creation timestamps, or side effects inside the canonical constructor.
- [ ] Use defensive copies for List/Map/Set and immutable nested value objects.
- [ ] Ensure every state-changing method returns a new record and **preserves ID + CAS**.
- [ ] Always use the `save` result or reload to get current metadata before the next update.
- [ ] Test CAS conflicts with two independent snapshots and valid retry handling.
- [ ] Test documents with missing fields, JSON nulls, wrong types, `@Field` renames, and old schemas.
- [ ] Never rely on `record.equals` for entity identity across versions.
- [ ] Treat TTL as document metadata, not a default JSON field.
- [ ] Use DTO records for SQL++ projections; do not force partial projections into root entities.
- [ ] Create indexes only for attribute queries; `findById` via KV needs no secondary index.
- [ ] If mapper/lifecycle behavior is unpredictable, consider immutable classes with withers or controlled mutable POJOs.

## Official References

- [Java Language Specification — Record Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10): canonical constructors, final components, and record rules.
- [Spring Data Commons — Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): constructor resolution, Java records, immutable property population, withers, and mapping.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Version`, `@Field`, type metadata, and entity lifecycle.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): KV access by ID, queries, and entity saving.
- [Spring Data Couchbase — Auto Generating Keys](https://docs.spring.io/spring-data/couchbase/reference/couchbase/autokeygeneration.html): key generation strategies and limits to test with immutable IDs.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): bucket/scope/collection mapping.
- [Couchbase — Key-Value Operations](https://docs.couchbase.com/server/current/guides/kv-operations.html): document keys, CAS, mutations, and expiry.
