# Entity, Collection, and Natural-ID Cache Regions

Hibernate can reduce database round-trips by retaining previously read data in a cache. However, saying "enable caching for an entity" is not enough to understand what the system will store, which key it uses, or whether that cache helps queries involving collections or natural IDs.

In the **second-level cache (L2 cache)**, Hibernate distinguishes **cache regions** with different responsibilities:

1. **Entity region:** stores the persistent state of an entity so it can be loaded by **primary key** without always executing a SQL SELECT.
2. **Collection region:** stores the state of a collection association by **collection role and owner key**; for collections of entities, the data primarily identifies **which elements belong to the collection**.
3. **Natural-id region:** stores the mapping from a **natural key** (e.g., SKU, ISBN) to the entity's **primary key** to optimize lookups by business key.

For example:

~~~text
Product has:
    id  = 42
    sku = "BOOK-001"
    name = "Hibernate Fundamentals"
    category_id = 7

Entity region:
    (Product, 42) -> state for name, sku, category_id, ...

Natural-id region:
    (Product, "BOOK-001") -> 42

Collection region:
    (Category.products, 7) -> [42, 51, 89, ...]
~~~

These three regions do not substitute for one another. The natural-id region **does not contain the full Product**, the collection region **does not necessarily hold all Product attributes**, and the entity region **does not automatically know the list of Products belonging to Category 7**.

This lesson belongs to the **Caching** chapter in the *Data Persistence Relational Access ORM Hibernate* module. We will distinguish the three region types, learn how to mark caches with annotations, see how caching coordinates with the persistence context, examine data consistency strategies, update scenarios, performance pitfalls, and observability in deployment.

Examples use Jakarta Persistence (`jakarta.persistence.*`), Hibernate ORM 6.x/7.x, and standard SQL syntax. Some APIs are Hibernate-specific or cache-provider-dependent; these cases are explicitly noted.

## 1. What problem does caching solve?

Suppose 10,000 requests need details for the same popular product. If each request opens its own Session and runs:

~~~sql
SELECT id, sku, name, category_id
FROM products
WHERE id = 42;
~~~

the database must serve thousands of nearly identical reads. If the entity is eligible for L2 caching and the backend holds valid data, subsequent requests can materialize the entity from cached state, reducing round-trips.

However, another request wants the product list for Category 7:

~~~sql
SELECT id
FROM products
WHERE category_id = 7;
~~~

Even if every individual `Product` is cached by ID, Hibernate **cannot infer all Products belonging to Category 7** from previously stored Product entries. That is a collection membership problem, or a separate query result.

Similarly, a request knows SKU `BOOK-001` but not ID 42:

~~~sql
SELECT id
FROM products
WHERE sku = 'BOOK-001';
~~~

The entity region is only looked up by ID, so an extra step to resolve SKU to ID may be required. The natural-id region serves precisely this step.

**The three region types address three distinct lookup patterns:**

| Question | Appropriate region type |
| --- | --- |
| "What attributes does Product ID 42 have?" | Entity region |
| "Which Products belong to Category ID 7?" | Collection region |
| "Which Product ID corresponds to SKU BOOK-001?" | Natural-id region |

## 2. First-level cache and second-level cache are not the same

Before discussing cache regions, distinguish the two levels:

~~~text
Application code
       |
       v
Hibernate Session / EntityManager
       |
       +── First-level cache (Persistence Context)
       |      Entity ID -> managed Java object
       |
       v
SessionFactory / EntityManagerFactory
       |
       +── Second-level cache (shared backend)
       |      Entity regions
       |      Collection regions
       |      Natural-id regions
       |
       v
Database
~~~

### First-level cache (L1)

L1 is the persistence context bound to a single `Session` or `EntityManager`. It stores managed entity instances and tracking state needed for dirty checking.

~~~java
Product first = session.find(Product.class, 42L);
Product second = session.find(Product.class, 42L);

System.out.println(first == second); // true within the same Session.
~~~

Within the same persistence context, an entity identity is represented by the same managed instance. Without a special refresh request, the second `find` generally does not need to re-read entity state from the database.

Characteristics of L1:

- Exists automatically with the persistence context; does not need `@Cache`.
- Is not shared directly across Sessions.
- Manages Java objects, identity, dirty checking, and entity lifecycle.
- `clear()`/`detach()` affect managed state in L1.
- L1 can still hold objects read/updated in a transaction even if L2 has been evicted.

### Second-level cache (L2)

L2 is coordinated by `SessionFactory` and a cache backend. It can share cached data across multiple Sessions of the same `SessionFactory`. If the provider supports distribution, data can be shared across multiple nodes per configuration.

Characteristics:

- Does not automatically cache every entity/collection just because it is mapped.
- Requires configuring a region factory/provider and marking eligible entities/collections.
- Stores data as cache entries, **does not store and share the same managed Java instance** across Sessions.
- Cache eviction/TTL/concurrency are coordinated at the region and cache provider level.
- Carries stale data risks if data is modified outside Hibernate.

**An L2 hit does not mean two Sessions share the same Java object.** Each Session still creates/manages its own entity instance inside its L1.

## 3. What is a "region"?

A cache region is a logical namespace in the L2 cache. Hibernate uses region names to group cache entries belonging to the same entity hierarchy, collection role, or natural-id mapping.

A provider can configure each region independently for:

- Maximum capacity and eviction policy.
- TTL/time-to-idle.
- Memory/disk tiers.
- Local vs. distributed caching.
- Replication/invalidation policies across nodes.
- Serialization and object copying.
- Transaction/concurrency support.
- Monitoring and hit/miss/put counts.

Example region naming in a catalog:

~~~text
catalog.product            entity region for Product
catalog.category           entity region for Category
catalog.category.products  collection region for Category.products
catalog.product-natural    natural-id region for Product.sku
~~~

These names are chosen by the application. They are not mandatory table names or database schemas.

If no region name is specified, Hibernate applies default naming rules based on entity name or collection role. For natural IDs, the default name is typically shaped like `EntityName##NaturalId`; verify against your actual version/provider.

**A region is a boundary for cache configuration and lookup, not a new table in the database.**

## 4. Visualizing the contents of the three region types

Suppose the data is:

~~~sql
INSERT INTO categories(id, code, name)
VALUES (7, 'JAVA', 'Java Books');

INSERT INTO products(id, sku, name, category_id)
VALUES
    (42, 'BOOK-001', 'Hibernate Fundamentals', 7),
    (51, 'BOOK-002', 'JPA Patterns', 7),
    (89, 'BOOK-003', 'SQL Design', 7);
~~~

Logical cache layout:

~~~text
Entity: Product
  cache key: (Product, id=42)
  value:    persistent attributes of Product 42
            (sku, name, category association key, ...)

Entity: Category
  cache key: (Category, id=7)
  value:    code="JAVA", name="Java Books", ...

Collection: Category.products
  cache key: (role="Category.products", ownerId=7)
  value:    [42, 51, 89]  // membership per mapping

Natural ID: Product
  cache key: (Product, sku="BOOK-001")
  value:    id=42
~~~

This is a **logical model**, not a binary/serialization format mandated for all providers. Providers/versions can optimize cache entry layouts differently.

### Why must each region be evaluated separately?

- `Product` entities may be read by ID very frequently.
- `Category.products` may change when products are added or removed.
- `SKU` may be immutable; natural-id lookups can save an extra SELECT.
- If the catalog updates constantly, invalidation costs may outweigh the benefits.
- If very few requests access the same data repeatedly, caching may merely consume memory.

Do not pick a cache strategy solely on whether data is a "master table" or "transaction table". Examine **read/write ratio, cardinality, staleness tolerance, and access pattern**.

## 5. Configuring L2 cache: annotations are not enough

Merely adding:

~~~java
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
@Entity
public class Product {
    // ...
}
~~~

does not guarantee the application has a working L2 cache backend.

Hibernate integrates cache providers through `RegionFactory` and libraries like Hibernate JCache integration. In a real deployment, you need to:

1. Add the appropriate Hibernate cache integration dependency.
2. Provide a cache backend/provider (e.g., a compatible JCache provider).
3. Configure `RegionFactory` and the cache manager/provider.
4. Configure region creation, size/TTL, and concurrency policies.
5. Mark entities/collections to be cached.
6. Confirm L2 is genuinely active rather than accidentally using a no-op cache region factory.

Directional Hibernate JCache example:

~~~properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.region.factory_class=org.hibernate.cache.jcache.internal.JCacheRegionFactory
hibernate.generate_statistics=true
~~~

These properties are an **illustrative skeleton**, not a standalone runnable config. You need the `hibernate-jcache` dependency and an actual provider, along with a config file for the JCache manager/regions.

Class names, bootstrapping config, and alias settings can vary by Hibernate version. Do not copy them verbatim into every project and expect caching to work.

### Is caching enabled by default?

The first-level cache is always bound to the persistence context. By contrast, the second-level cache requires a backend and opt-in per entity/collection mapping. Hibernate does not automatically place every database row into a default L2 cache.

JPA provides `@Cacheable` for entities, while Hibernate-specific `@Cache` also specifies region and concurrency usage. How `@Cacheable` and `shared-cache-mode` interact depends on JPA/provider configuration. Do not equate `@Cacheable(true)` with having a configured backend.

## 6. Entity region: storing entity state by primary key

An entity region enables Hibernate to find cached state when the application loads an entity by ID.

~~~java
Product product = session.find(Product.class, 42L);
~~~

If the Session does not yet have Product 42 in L1, Hibernate can check the L2 entity region. When the cache has a valid entry, the provider can construct a managed `Product` for the current Session without needing a SQL SELECT for that entity.

Pseudo-flow:

~~~mermaid
flowchart TD
    A["session.find(Product, 42)"] --> B{"Does L1 have entity ID 42?"}
    B -- "Yes" --> C["Return existing managed object"]
    B -- "No" --> D{"Does Product entity region have state?"}
    D -- "Yes" --> E["Hydrate managed entity in Session"]
    D -- "No" --> F["SQL SELECT products WHERE id=42"]
    F --> G["Create managed entity; optionally put into L2"]
    E --> H["Return managed entity"]
    G --> H
~~~

This is a conceptual diagram and does not cover every case: lock modes, cache modes, refresh, deleted state, versioning, inheritance, and cache providers can alter the path.

### Entity cache does not retain the same Java object

L2 normally stores **dehydrated/disassembled persistent state**, not a reference to a single managed object shared across all Sessions.

Example with Session A and B:

~~~java
Product a;
Product b;

try (Session sessionA = sessionFactory.openSession()) {
    a = sessionA.find(Product.class, 42L);
}

try (Session sessionB = sessionFactory.openSession()) {
    b = sessionB.find(Product.class, 42L);
}

System.out.println(a == b); // Typically false.
~~~

The two objects can represent the same database row yet were instantiated in two different Sessions. They are not the same instance, even though loading `b` may have used cached state from L2.

**Do not mutate an attribute on one object and expect a managed object in another Session to update immediately via a shared reference.** Hibernate synchronizes state via transactions and cache concurrency policies, not by sharing managed Java objects in that manner.

## 7. Declaring entity cache with `@Cache`

Suppose `Product` is read frequently with controlled updates:

~~~java
package com.example.catalog.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Table(name = "products")
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.product"
)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "name", nullable = false)
    private String name;

    @Version
    private long version;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }
}
~~~

Here:

- `@Entity`: `Product` is a persistent entity.
- `@Cache`: allows the entity to participate in Hibernate L2 cache with the `READ_WRITE` strategy.
- `region = "catalog.product"`: explicitly chosen entity cache region name.
- `@Version`: supports optimistic locking at the ORM layer; cache update interaction depends on concurrency strategy.
- `@ManyToOne(fetch=LAZY)`: determines how `Category` is loaded when reading `Product`, independent of whether `Product` has an entity cache.

Hibernate does not create a `catalog.product` database table; this region lives in the cache provider, not in the database.

### When is an entity region helpful?

- Repeatedly loading an entity by ID.
- The entity has a read-heavy access pattern.
- Reading the entity does not require strong locking on every request.
- Data does not change too frequently.
- The cache backend has enough memory and suitable eviction.
- Multiple Sessions within the same `SessionFactory` access the same IDs.

### When should an entity NOT be cached?

- Data mutates constantly with frequent invalidation.
- Data is sensitive to freshness and hard to coordinate across multiple nodes.
- Most IDs are read only once.
- The region has huge cardinality where memory cost outweighs benefits.
- Data is frequently modified outside Hibernate with no invalidation mechanism.
- Queries mostly need aggregates/projections and do not load entities by ID.

## 8. Entity regions in an inheritance hierarchy

Hibernate generally manages entity cache regions by **entity hierarchy**, rather than arbitrarily assigning a separate region to every subclass.

Example:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "accounts"
)
public abstract class Account {
    @Id
    private Long id;
}

@Entity
public class BusinessAccount extends Account {
    // ...
}
~~~

Depending on the mapping and version, `@Cache` is declared on the root of the inheritance hierarchy. Do not assume every subclass gets a completely independent region and then apply conflicting configurations.

The key is understanding how Hibernate identifies the entity hierarchy, how cache keys encode entity type/identifier, and which region is actually used.

**Do not treat child table names as region names just because `JOINED` inheritance is used.** Regions belong to the entity hierarchy's metadata, not individual SQL tables.

## 9. Collection region: storing association membership

An entity region answers: "What attributes does Product 42 have?"

A collection region answers: "Which elements belong to `Category.products` for Category 7?"

Example:

~~~java
@Entity
@Table(name = "categories")
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.category"
)
public class Category {

    @Id
    private Long id;

    @Column(name = "name", nullable = false)
    private String name;

    @OneToMany(
        mappedBy = "category",
        fetch = FetchType.LAZY
    )
    @Cache(
        usage = CacheConcurrencyStrategy.READ_WRITE,
        region = "catalog.category.products"
    )
    private Set<Product> products = new HashSet<>();

    protected Category() {
    }

    public Set<Product> getProducts() {
        return products;
    }
}
~~~

`@Cache` on the class defines the **entity region for Category**. `@Cache` on the `products` field defines the **collection region for the `Category.products` role**.

These are two separate regions. Caching only the `Category` entity does not automatically cache the `products` collection.

### What is a collection role?

A collection role is typically tied to the owning entity name and the collection attribute name:

~~~text
com.example.catalog.domain.Category.products
~~~

Hibernate uses this role to identify a persistent collection mapping. An explicit region name can be `catalog.category.products`.

A collection's cache key typically involves **collection role + owner identifier** (plus contextual details like tenant in multi-tenant mappings). Example:

~~~text
(role=Category.products, ownerId=7) -> [Product IDs 42, 51, 89]
~~~

A collection cache is not a global `productId -> ProductState` dictionary. It focuses on the **structure/membership** of the collection belonging to the owner.

## 10. Why collection caching does not replace entity caching

Suppose Category 7 has three Products.

~~~text
Collection region:
  Category.products / ownerId=7
      -> [42, 51, 89]

Entity region:
  Product / 42 -> ("BOOK-001", "Hibernate Fundamentals", ...)
  Product / 51 -> ("BOOK-002", "JPA Patterns", ...)
  Product / 89 -> ("BOOK-003", "SQL Design", ...)
~~~

When `category.getProducts()` is initialized, Hibernate can:

1. Use the collection region to determine element membership/identifiers.
2. Check the `Product` entity region to get state for any Product not already in L1.
3. On a `Product` entity cache miss, fetch state from the database.
4. Construct managed `Product` instances in the Session.

If you cache only the collection without caching `Product`, you may avoid SQL to find membership yet still emit SQL to load `Product` state. Depending on batch fetching and cache hit rates, that might not be worthwhile.

Conversely, caching only `Product` without caching `Category.products` means Hibernate may still need SQL to query collection membership whenever accessing the collection, even though each Product's state is in the entity cache.

**To maximize cache hits across an entire entity collection traversal, you usually need to evaluate both the collection region and the elements' entity region.**

## 11. Collection caching with `@ElementCollection`

Not every collection holds entities with their own primary keys. An entity can contain a collection of value types:

~~~java
@Entity
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.product"
)
public class Product {

    @Id
    private Long id;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "product_tags",
        joinColumns = @JoinColumn(name = "product_id")
    )
    @Column(name = "tag")
    @Cache(
        usage = CacheConcurrencyStrategy.READ_WRITE,
        region = "catalog.product.tags"
    )
    private Set<String> tags = new HashSet<>();
}
~~~

The `tags` collection holds `String` values rather than a `ProductTag` entity. For value collections, the cache can store the **element values** by collection owner/role, because there is no separate entity region for `String` elements.

Comparison:

| Collection | What the collection region typically represents |
| --- | --- |
| `Category.products` (`OneToMany<Product>`) | Identifiers/membership of `Product` |
| `Article.tags` (`ManyToMany<Tag>`) | Identifiers of `Tag` and association structure |
| `Product.tags` (`ElementCollection<String>`) | Element values of the collection |
| `Order.addresses` (`ElementCollection<Embeddable>`) | State of element values per mapping |
| `List` with `@OrderColumn` | Collection data along with required positions/indexes |
| Persistent mapped `Map` | Keys/values required by the mapping structure |

The exact storage format depends on the Hibernate version and persistent collection type. Do not write application logic relying on the binary layout of cache entries.

### Collection fetch strategy remains independent

~~~java
@ElementCollection(fetch = FetchType.LAZY)
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
private Set<String> tags;
~~~

`LAZY` indicates Hibernate can defer accessing the collection. `@Cache` indicates that when the collection needs loading, it can consult the L2 region.

Cache annotations **do not turn `LAZY` into `EAGER`**. Nor is a collection cached just because it was `JOIN FETCH`ed in another query.

## 12. Which SQL queries can a collection region reduce?

Suppose Session A loaded Category 7 and `products`, and the cache backend holds the collection entry after valid operations.

Session B:

~~~java
try (Session session = sessionFactory.openSession()) {
    Category category =
        session.find(Category.class, 7L);

    int size = category.getProducts().size();

    System.out.println(size);
}
~~~

If the collection region has a valid entry, Hibernate can use cached membership and reduce or avoid the SELECT needed to find Products in Category 7. However, the exact SQL count still depends on:

- Whether `Product` entities are already in L1 or L2.
- Proxies and fetch strategy.
- Collection mapping, extra-lazy behavior, or batch fetching.
- Cache concurrency strategy.
- Transaction/cache mode.
- Hibernate version and cache provider.

Do not claim "a collection cache hit means zero SQL for the entire collection access" in all scenarios. A membership entry may still require loading individual `Product` states from the database.

## 13. When a collection changes, the cache region must stay in sync

Suppose we add a Product to Category 7:

~~~java
category.addProduct(product);
~~~

If Hibernate manages both sides of the relationship properly and the transaction commits, Hibernate has mechanisms to update/invalidate affected collection cache entries according to mapping and cache strategy.

However, there are two risks:

**Risk 1 — Updating only the inverse side**

~~~java
category.getProducts().add(product);
// product.setCategory(category) was not called.
~~~

If `Category.products` uses `mappedBy="category"`, `Product.category` is usually the owning side holding the foreign key. Adding only to the Java collection does not ensure the FK actually updates as expected.

Use a helper keeping both sides consistent:

~~~java
public void addProduct(Product product) {
    products.add(product);
    product.assignCategory(this);
}
~~~

**Risk 2 — Changes outside Hibernate**

Another program or direct JDBC executes:

~~~sql
UPDATE products
SET category_id = 8
WHERE id = 42;
~~~

Hibernate does not automatically know that the collection regions for Category 7 and Category 8 changed. Cached membership can go stale unless evicted/updated through an integration mechanism.

**Collection regions are especially sensitive to relationship changes**, not just updates to Product's scalar fields.

## 14. Collection cache is not query cache

Two different questions:

- "What are the elements of `Category.products` for owner ID 7?" — collection region.
- "What are the Products returned by `select p from Product p where p.price > :price`?" — query result cache.

Query example:

~~~java
List<Product> products = session.createQuery(
    "select p from Product p where p.price > :minimum",
    Product.class
)
.setParameter("minimum", new BigDecimal("100000"))
.getResultList();
~~~

Caching only `Product` entity state does not store the list of IDs matching arbitrary `:minimum` values.

If the query cache is enabled and the query is marked cacheable, Hibernate can store a separate result-set representation; this is **a different cache layer** from the three primary regions of this lesson.

~~~java
List<Product> products = session.createQuery(
    "select p from Product p where p.price > :minimum",
    Product.class
)
.setParameter("minimum", new BigDecimal("100000"))
.setCacheable(true)
.setCacheRegion("catalog.query.expensive-products")
.getResultList();
~~~

`setCacheable(true)` is a Hibernate-specific API; query caching must be enabled with a compatible backend.

**Do not enable the query cache merely because you already have an entity cache.** The query cache incurs invalidation overhead and can perform poorly with highly varied predicates or frequently updated data.

## 15. Natural ID: a business key that is not the primary key

Primary key is the primary identifier in the table:

~~~text
Product.id = 42
~~~

A Natural ID is a domain-meaningful value that can uniquely identify an entity:

~~~text
Product.sku = "BOOK-001"
~~~

Other examples:

- ISBN + edition of a book copy.
- ISO country code, if the domain guarantees uniqueness.
- Unique employee code within an organization.
- `(tenantId, username)` pair in a multi-tenant application.
- Supplier code or stable business code.

Natural IDs should be designed around actual domain invariants. Email is not always suited as an immutable natural ID because users can change emails. Likewise, a field named `code` does not automatically become a unique business key unless the database/domain enforces uniqueness.

A Hibernate Natural ID is declared with:

~~~java
@NaturalId
@Column(name = "sku", unique = true, nullable = false)
private String sku;
~~~

`@NaturalId` is a Hibernate-specific annotation, distinct from JPA `@Id` or `@Column(unique=true)`.

### Why is a primary key still needed?

Natural IDs can be long, change per business rules, or span multiple attributes. Database schemas often use a stable numeric/UUID primary key for FKs and entity identity management.

Natural IDs serve business-key lookups, while primary keys continue to serve identity and core ORM mechanisms.

## 16. Natural-id region: mapping business key to primary key

When looking up a Product by SKU:

~~~java
Product product = session
    .bySimpleNaturalId(Product.class)
    .load("BOOK-001");
~~~

Hibernate must resolve the ID from the natural ID:

~~~text
"BOOK-001" -> Product ID 42
~~~

If the natural-id cache is enabled and holds a valid entry:

~~~text
Natural-id region:
  ("BOOK-001") -> 42
~~~

Once ID 42 is known, Hibernate can consult L1/Entity region for the Product state. If entity state is not cached, a SQL SELECT may still be required to load the Product.

Diagram:

~~~mermaid
flowchart TD
    A["bySimpleNaturalId(Product).load(BOOK-001)"] --> B{"Does Session have natural-id resolution?"}
    B -- "Yes" --> C["Get primary key 42"]
    B -- "No" --> D{"Does natural-id L2 region have mapping?"}
    D -- "Yes" --> C
    D -- "No" --> E["SQL lookup by SKU / natural key"]
    E --> F["Receive Product ID 42; optionally cache resolution"]
    F --> C
    C --> G{"Does L1/L2 have state for Product 42?"}
    G -- "Yes" --> H["Return managed Product"]
    G -- "No" --> I["SQL SELECT Product by ID"]
    I --> H
~~~

This is a conceptual view: actual cache lookup order, provider SQL optimizations, managed object states, and cache modes can be more intricate.

**The natural-id cache is not an entity cache.** It only assists the key-resolution step; to avoid round-trips altogether when reading entities by SKU, entity state should also be cacheable.

## 17. Declaring `@NaturalIdCache` alongside entity cache

Example `Product` with an immutable SKU:

~~~java
package com.example.catalog.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;
import org.hibernate.annotations.NaturalId;
import org.hibernate.annotations.NaturalIdCache;

@Entity
@Table(name = "products")
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.product"
)
@NaturalIdCache(region = "catalog.product-natural")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NaturalId
    @Column(
        name = "sku",
        nullable = false,
        unique = true,
        updatable = false
    )
    private String sku;

    @Column(name = "name", nullable = false)
    private String name;

    @Version
    private long version;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }
}
~~~

Meaning:

- `@NaturalId` marks SKU as the natural key of Product.
- `@NaturalIdCache` allows natural-id-to-PK resolution to participate in L2 cache.
- `@Cache` allows Product entity state to participate in the L2 entity region.
- `region` on each annotation names **two independent regions**.
- `@Version` supports Hibernate optimistic locking in normal entity update flows.
- `updatable=false` is an appropriate mapping constraint for an immutable SKU; the database should also have an actual unique constraint.

In modern Hibernate, `@NaturalIdCache` does not syntactically require the entity to have `@Cache`, though the natural-id cache yields little value if after resolving the ID it must always SELECT entity state from the database.

### Natural IDs are immutable by default

With Hibernate `@NaturalId`, the default is an **immutable** natural ID. The provider may detect invalid changes at flush time.

If a business key truly can change, declare it explicitly:

~~~java
@NaturalId(mutable = true)
private String email;
~~~

Do not mark it mutable just in case you want to edit the field in the future; it adds synchronization/invalidation overhead and alters the domain contract.

## 18. Using `bySimpleNaturalId` and `byNaturalId`

If an entity has **one** natural-id attribute:

~~~java
Product product = session
    .bySimpleNaturalId(Product.class)
    .load("BOOK-001");
~~~

This is a simple lookup by natural key.

If an entity has **multiple** natural-id attributes, use the `byNaturalId` API with each attribute.

Example:

~~~java
@Entity
@Table(
    name = "application_users",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_user_tenant_username",
        columnNames = {"tenant_id", "username"}
    )
)
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "identity.user"
)
@NaturalIdCache(region = "identity.user-natural")
public class ApplicationUser {

    @Id
    private Long id;

    @NaturalId
    @Column(name = "tenant_id", nullable = false, updatable = false)
    private String tenantId;

    @NaturalId
    @Column(name = "username", nullable = false, updatable = false)
    private String username;

    // ...
}
~~~

Lookup:

~~~java
ApplicationUser user = session
    .byNaturalId(ApplicationUser.class)
    .using("tenantId", tenantId)
    .using("username", username)
    .load();
~~~

The `(tenantId, username)` pair forms a composite natural ID in this model. The database unique constraint must match the business invariant.

Looking up only `username` without `tenantId` is not necessarily unique. A natural ID is only well-defined when the attribute set forms a unique identifier in the domain.

### `load()` and `getReference()`

Hibernate offers natural-id lookup APIs for cases needing a loaded entity or merely a reference. Proxy/initialization rules may differ by version and context state. Do not rely on `getReference()` to confirm a row exists at reference-acquisition time if the provider can defer the SELECT.

## 19. Natural-id resolution cache in Session and L2 are two separate levels

Even when the shared natural-id cache is off, Hibernate can maintain a **cross-reference between natural ID and entity ID inside the Session**.

Example:

~~~java
try (Session session = sessionFactory.openSession()) {
    Product a = session
        .bySimpleNaturalId(Product.class)
        .load("BOOK-001");

    Product b = session
        .bySimpleNaturalId(Product.class)
        .load("BOOK-001");

    System.out.println(a == b);
}
~~~

If the entity is already managed and natural-id resolution knows the mapping, the Session can reuse data and the object instance. This is persistence-context/session-local behavior and does not prove the L2 natural-id region is effective.

To observe shared caching, compare across **different Sessions** under an appropriately configured provider/cache.

Do not confuse natural-id cache keys with a hand-rolled Java `Map<String, Product>` in a service. Hibernate manages resolution per entity metadata and context scope; the cache provider must also handle concurrency and invalidation.

## 20. Mutable natural IDs: the synchronization problem

Suppose `email` is marked:

~~~java
@NaturalId(mutable = true)
@Column(name = "email", unique = true)
private String email;
~~~

Within a Session:

~~~java
ApplicationUser user = session
    .bySimpleNaturalId(ApplicationUser.class)
    .load("old@example.test");

user.changeEmail("new@example.test");
~~~

Before flush, the Java object has the new email while the database may still store the old email. The Session also holds a natural-id cross-reference; without checking synchronization, a lookup by old/new email might use an outdated mapping.

Hibernate provides a synchronization mechanism for mutable natural IDs when performing natural-id lookups. Common API:

~~~java
ApplicationUser result = session
    .bySimpleNaturalId(ApplicationUser.class)
    .setSynchronizationEnabled(true)
    .load("new@example.test");
~~~

For mutable natural IDs, synchronization is usually enabled by default and incurs the cost of inspecting/checking relevant managed entities.

It can be disabled:

~~~java
.setSynchronizationEnabled(false)
~~~

but only when you are sure there are no unsynchronized mutable natural-id changes in the Session. Disabling it wrongly can cause lookups to return stale results or fail to find the entity.

### Why are mutable natural IDs hard to cache?

When a business key changes:

~~~text
Before: old@example.test -> User ID 9
After:  new@example.test -> User ID 9
~~~

The natural-id region must remove or update the old mapping, create the new mapping, and coordinate entity region/invalidation with the transaction.

If emails change frequently, the natural-id cache may experience high churn and perform worse than expected. Evaluate caching based on real access patterns rather than assuming every natural ID benefits.

## 21. Collection roles and natural IDs differ in keys

A common design mistake is treating a collection region as a "lookup by business key" cache.

Incorrect:

~~~text
categoryCode = "JAVA"
    => products collection cache looks up directly by "JAVA"
~~~

Normally, collection caches use the **owner entity ID**:

~~~text
(Category.products, ownerId=7) -> [42, 51, 89]
~~~

If the application only knows `Category.code = "JAVA"`, it must resolve the Category via ID or natural-id lookup first, then access the collection by owner ID.

They can work together:

~~~text
Category natural ID:
    "JAVA" -> 7

Category entity region:
    7 -> Category state

Category.products collection region:
    7 -> [42, 51, 89]

Product entity region:
    42 -> Product state
    51 -> Product state
    89 -> Product state
~~~

Each layer performs one clear job. If one region is missing, the other layers can still work, though certain steps may hit the database.

## 22. Real-world scenario: opening a Category page by code

Suppose an endpoint:

~~~text
GET /categories/JAVA
~~~

must return:

~~~text
Category "JAVA"
  - Product BOOK-001
  - Product BOOK-002
  - Product BOOK-003
~~~

If the mapping includes Category's natural ID, Category entity region, `Category.products` collection region, and Product entity region:

1. Look up Category by code `JAVA`.
2. Natural-id region can resolve `JAVA -> 7`.
3. Entity region can supply Category 7 state.
4. When accessing `Category.products`, the collection region can provide the Product IDs.
5. Product entity region can supply the state for Products 42, 51, and 89.

When all regions have valid hits, many SQL SELECTs can be avoided.

However, if any of them misses:

- Natural-id miss: may need a query by code.
- Category entity miss: may need a query for Category by ID.
- Collection miss: may need a query for Product IDs by category FK.
- Product entity miss: may need queries for the corresponding Product states.

**A cache hit in one region does not guarantee zero SQL across the whole endpoint.** To evaluate properly, inspect SQL counts and cache hits/misses across the entire workflow.

## 23. What are cache concurrency strategies?

Hibernate supports several strategies for using L2 regions when concurrent sessions read and write data.

| Strategy | Goal | Typical situation | Caveat |
| --- | --- | --- | --- |
| `READ_ONLY` | Data does not change via ORM | Immutable catalogs | Unsuitable for mutable data |
| `NONSTRICT_READ_WRITE` | Allows a window where data may be stale | Rarely changing data without strict consistency requirements | Must tolerate stale reads |
| `READ_WRITE` | Coordinates reads/writes with cache locks/soft locks | Mutable entities needing caching | Overhead and consistency limits depend on provider |
| `TRANSACTIONAL` | Integrates cache with transactions when supported by provider | Special transactional consistency needs | Requires compatible backend/transaction manager |

Not every cache provider supports all strategies with identical semantics. `READ_WRITE` using soft-locking/invalidation in the cache does not equate to absolute distributed ACID transactions between database and cache in every configuration.

### `READ_ONLY` example

~~~java
@Entity
@org.hibernate.annotations.Immutable
@Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.country"
)
public class Country {
    @Id
    private String isoCode;

    private String displayName;
}
~~~

`Country` data should be managed as immutable or via release migrations with explicit invalidation. If the database is modified externally, a `READ_ONLY` cache can stay stale indefinitely until evicted or expired by provider TTL.

`@Immutable` is a Hibernate annotation distinct from `@Cache(READ_ONLY)`; one defines entity mutation semantics, the other the cache concurrency strategy. Combining them clearly expresses read-only intent.

### `READ_WRITE` example

~~~java
@Entity
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.product"
)
public class Product {
    @Id
    private Long id;

    @Version
    private long version;

    // ...
}
~~~

`Product` can be updated in normal transactions. The `READ_WRITE` strategy is designed to reduce stale cache risk when the Hibernate application updates entities, though transaction behavior and external writes must still be assessed.

### Choosing a strategy by how data changes

If a piece of data updates every second and every request must see the latest value, L2 cache may be unsuitable even with a stronger strategy. Some workloads are safer and faster with direct database/index/query optimizations.

## 24. Natural-id regions generally align with the entity's policy

`@NaturalIdCache` specifies a region for caching natural-id-to-PK mappings. It does not take a `usage = CacheConcurrencyStrategy...` parameter like `@Cache` on an entity.

How Hibernate handles concurrency/invalidation for a natural-id region relies on entity metadata and the region provider mechanism. Therefore, do not write:

~~~java
@NaturalIdCache(
    usage = CacheConcurrencyStrategy.READ_WRITE
)
~~~

because `usage` is not an attribute of `@NaturalIdCache`.

Correct example:

~~~java
@Entity
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "identity.user"
)
@NaturalIdCache(region = "identity.user-natural")
class ApplicationUser {
    @Id
    Long id;

    @NaturalId
    String username;
}
~~~

When changing a mutable natural ID or deleting an entity, rely on proper Hibernate/provider update/invalidation mechanisms and test behavior under corresponding transaction concurrency.

## 25. What the entity cache typically stores — and does not store

The L2 entity cache stores persistent state in an ORM-optimized form. It is not an automatically serialized full object graph with every association pre-initialized.

Example `Product`:

~~~java
@Entity
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
public class Product {
    @Id
    Long id;

    String name;

    @ManyToOne(fetch = FetchType.LAZY)
    Category category;

    @OneToMany(mappedBy = "product")
    List<Review> reviews;
}
~~~

Product's cached state may include scalar fields and Category's identifier, **not the entire Category object and all Reviews**.

Reasons:

- Associations have independent lifecycles, fetch plans, and regions.
- Collection membership can change independently.
- Hibernate cannot treat an entire object graph as a single immutable atomic block.
- Caching huge graphs increases memory usage and complicates invalidation.

To optimize a Product + Category + Reviews screen, evaluate the relevant entity regions, collection region, query fetch plan, and DTO projections. Putting `@Cache` on `Product` alone is insufficient.

## 26. L2 cache does not solve N+1 by itself

Suppose:

~~~java
List<Product> products = session.createQuery(
    "select p from Product p",
    Product.class
).getResultList();

for (Product p : products) {
    System.out.println(p.getCategory().getName());
}
~~~

If `Category` is `LAZY`, each `Product` can trigger a lazy lookup when accessing `getCategory()`.

L2 entity caching on `Category` can satisfy many ID lookups from cache, reducing SQL. However:

- On a cold cache, many SQL queries may still run.
- If each Product belongs to a different Category, the lookup count stays high.
- Root queries and collection memberships do not magically turn into a JOIN.
- Raising hit rates with cache does not fix a query structure lacking a proper fetch plan.

One option is:

~~~java
List<Product> products = session.createQuery(
    "select p from Product p " +
    "left join fetch p.category",
    Product.class
).getResultList();
~~~

Or use an Entity Graph, DTO projection, or batch fetching.

**Caching optimizes data reuse; fetch plans optimize how a specific use case retrieves associations.** The two complement rather than fully replace each other.

## 27. Entity graphs, collection caches, and query caches can participate together

Suppose a page needs a Category and its Products:

~~~java
Category category = session.createQuery(
    "select distinct c from Category c " +
    "left join fetch c.products " +
    "where c.id = :id",
    Category.class
)
.setParameter("id", 7L)
.getSingleResult();
~~~

Because the query requests `JOIN FETCH`, Hibernate can load the collection in that query. If the entities/collections are cache-eligible and the cache mode permits, the loaded data can populate cache state per the provider's mechanism. Still, do not assume every fetch-join query produces the exact same cache puts per entry.

Another query:

~~~java
Category category = session.find(Category.class, 7L);
int size = category.getProducts().size();
~~~

can utilize the entity region + collection region. The first query optimizes a specific fetch plan; the second can leverage cached membership when accessing a `LAZY` collection.

Do not flip every association to `EAGER` simply because a region is cached. Loading unnecessary data still costs CPU, memory, and object hydration even if most data comes from cache.

## 28. Query result cache: distinguish from the three primary regions

A query cache entry typically pairs with query string/parameters/pagination and invalidation metadata. In modern Hibernate, its layout may store shallow/identifier representations or full fetched data depending on configuration and provider.

Hence the generalization "query cache only stores IDs" may be inaccurate across Hibernate versions and query shapes. Yet the core distinction remains:

- Entity region serves identity lookups.
- Collection region serves persistent collection roles.
- Natural-id region serves natural-key-to-PK resolution.
- Query cache serves **the result of a specific query**.

The query cache also requires tracking/invalidation when underlying tables change. The query results region and the timestamps/update-tracking region can be separate.

Example:

~~~properties
hibernate.cache.use_query_cache=true
~~~

Enabling query caching globally does not cache every query automatically. Queries generally must be marked cacheable.

### Choosing query cache selectively

Consider it for queries with few condition variations, high repetition, and rarely updated data. Avoid indiscriminate use on queries with countless parameter combinations, frequently changing data, or very large result sets.

In many applications, entity/natural-id caching offers more predictable gains than query caching. Still, this depends on the actual workload.

## 29. Eviction: removing a cache entry does not delete a database row

Hibernate provides cache APIs to evict entries when needed.

~~~java
SessionFactory sessionFactory = // ...

sessionFactory.getCache()
    .evictEntityData(Product.class, 42L);
~~~

This removes the cache entry for Product 42 from its entity region; it **does not DELETE the Product row from the database**.

In JPA:

~~~java
EntityManagerFactory emf = // ...

emf.getCache().evict(Product.class, 42L);
~~~

The JPA cache API allows evicting entity entries. Fine-grained management of collection regions and natural-id regions usually requires Hibernate-specific APIs.

### Evicting an entire entity region

~~~java
sessionFactory.getCache()
    .evictEntityData(Product.class);
~~~

This has a broader scope than evicting a single ID and can force many subsequent requests to re-read Product state from the database.

### Evicting a collection region

With Hibernate, APIs exist for collection regions by role:

~~~java
sessionFactory.getCache()
    .evictCollectionData(
        "com.example.catalog.domain.Category.products"
    );
~~~

This illustrates evicting a collection region. The role must match the actual mapping; when possible, use class/mapping-based APIs supported by your Hibernate version to avoid typos.

### Evicting a natural-id region

~~~java
sessionFactory.getCache()
    .evictNaturalIdData(Product.class);
~~~

This Hibernate-specific API invalidates cached natural-id resolutions for the corresponding entity type; specific versions may support additional overloads by key.

**Do not evict Product entity state and assume related collection memberships or natural-id mappings are automatically evicted the way you expect.** When modifying data outside Hibernate, determine which regions are actually stale.

## 30. Evicting L2 does not make an open Session forget the entity

Suppose:

~~~java
Product product = session.find(Product.class, 42L);

sessionFactory.getCache()
    .evictEntityData(Product.class, 42L);

Product again = session.find(Product.class, 42L);

System.out.println(product == again); // true in the same Session.
~~~

The entity is still managed in L1. Eviction from L2 does not force the Session to refresh an existing managed object.

To refresh a managed entity from the database:

~~~java
session.refresh(product);
~~~

Or end the current persistence context and load in a new Session.

### Beware pending changes

`session.clear()` detaches all entities. If there are unflushed changes, clearing can prevent those changes from synchronizing as intended. `refresh(product)` can overwrite unsaved local Java state.

Do not use `clear`/`refresh` as a blanket fix for every cache issue without understanding transactions and dirty checking.

## 31. Data modified outside Hibernate: the biggest risk

The L2 cache does not automatically receive notifications from every database writer.

For example, an ETL tool runs:

~~~sql
UPDATE products
SET name = 'New Catalog Name'
WHERE id = 42;
~~~

If Product 42 is cached in the entity region, a new Hibernate Session may receive the old name from cache, depending on TTL/concurrency and entry state.

If the ETL changes the SKU:

~~~sql
UPDATE products
SET sku = 'BOOK-NEW'
WHERE id = 42;
~~~

this can simultaneously affect:

- Product 42 entity region.
- Natural-id region mapping old/new SKUs.
- Query cache entries filtering by SKU.
- Collection regions if the ETL also changes category FKs or linked rows.

Strategies to consider:

1. Route mutations through Hibernate where appropriate so the provider handles cache consistency.
2. Evict affected regions/entries after external writes.
3. Design suitable TTLs if brief stale reads are acceptable.
4. Provide integration/event invalidation when multiple writers exist.
5. Do not cache data that strictly requires strong freshness if invalidation is unreliable.

**TTL is not a transaction consistency guarantee.** It only bounds lifetime per cache policy; stale reads can still occur before expiration.

## 32. SQL bulk updates/deletes also need attention

A Hibernate application might run an HQL bulk mutation:

~~~java
int changed = session.createMutationQuery(
    "update Product p " +
    "set p.name = :name " +
    "where p.category.id = :categoryId"
)
.setParameter("name", "New Name")
.setParameter("categoryId", 7L)
.executeUpdate();
~~~

Bulk HQL updates/deletes do not pass through per-entity lifecycle callbacks/dirty checking like modifying a managed instance and flushing.

Hibernate has cache invalidation mechanisms for ORM-aware bulk operations, but bulk mutations must not be treated identically to entity-by-entity updates. Within the same Session, managed `Product` objects may retain old state; `clear`/`refresh` may be needed depending on the workflow.

Native JDBC/SQL from outside Hibernate is even harder because the ORM does not automatically know query spaces, affected tables/rows, or natural-id changes.

**After a bulk operation**, evaluate L1 state, L2 entity/collection/natural-id regions, and query cache individually; do not just ask "did the SQL succeed?".

## 33. Multi-node consistency and cache providers

An application with two nodes:

~~~text
Node A ── SessionFactory A ── Cache A
   |
   +--------------------------- Database
   |
Node B ── SessionFactory B ── Cache B
~~~

If Cache A and Cache B are independent local caches, Node A updating the database and its own cache does not guarantee Node B knows to invalidate its cached entry.

A distributed cache provider or event-based invalidation can partially solve this, provided you design for:

- Topology/replication/invalidation.
- Staleness tolerance.
- Network partitions.
- Transaction coordination.
- Failover and cache warm-up.
- Schema/version compatibility of serialized entries.
- Consistent cache region naming across nodes.
- Upgrade/rolling deployment compatibility.

`READ_WRITE` in a mapping does not turn two independent local cache backends into a cluster-consistent system.

### Caching does not replace isolation/locking

If the business involves high contention on balances or inventory, you need appropriate database constraints, optimistic/pessimistic locking, and transaction isolation. The cache must never be the sole source of truth governing critical financial updates.

## 34. Sizing and lifetime per region

Different region types have different access patterns:

| Region | Typical cardinality | Choosing TTL/size |
| --- | --- | --- |
| Entity Country/Reference | Small, rarely changes | Can stay longer if invalidation/migration is clear |
| Entity Product | Medium/large, updated | Bound size; consider churn |
| Collection `Category.products` | One entry per loaded owner; value can be large | Consider collection size and update frequency |
| Natural-ID `Product.sku` | Roughly one entry per SKU-queried Product | Needs memory for key→ID; payoff depends on lookup rate |
| Query cache Search | Many parameter combinations | Prone to churn; usually stricter TTL/size |

Do not assume collection regions are always smaller than entity regions. A massive collection can create a huge entry. Conversely, a natural-id region stores compact mappings yet may accumulate millions of keys.

Policies such as expiry and eviction are configured **in the cache provider**, not solely via `@Cache(region=...)`.

### Hot keys and cache pressure

An extremely popular Category may be read heavily, making caching helpful. Yet if the collection changes constantly as products are added/removed, the cached membership will be invalidated and re-put repeatedly.

Low hit rates, high churn, and frequent evictions can turn caching into net overhead instead of a performance win.

## 35. Measuring cache hits/misses with Hibernate Statistics

Hibernate provides statistics when enabled:

~~~properties
hibernate.generate_statistics=true
~~~

Example:

~~~java
SessionFactory sf = // ...

Statistics stats = sf.getStatistics();
stats.clear();

long beforeHits =
    stats.getSecondLevelCacheHitCount();

long beforeMisses =
    stats.getSecondLevelCacheMissCount();

long beforePuts =
    stats.getSecondLevelCachePutCount();

// Run a read workflow in a new Session.

long hitDelta =
    stats.getSecondLevelCacheHitCount() - beforeHits;

long missDelta =
    stats.getSecondLevelCacheMissCount() - beforeMisses;

long putDelta =
    stats.getSecondLevelCachePutCount() - beforePuts;
~~~

Requires importing `org.hibernate.stat.Statistics`. Statistic counters are scoped to the `SessionFactory` and reflect concurrent activity across the entire application; isolate workloads in tests to interpret them accurately.

### Metrics to observe

| Metric | Meaning |
| --- | --- |
| L2 cache hit | Data retrieval satisfied from cache |
| L2 cache miss | No valid entry found; may need DB query |
| L2 cache put | Hibernate puts data into cache |
| Query cache hit/miss | Applies only when query cache is used |
| JDBC SQL count | How many SQL queries actually executed |
| Entity load/fetch count | Entities loaded/fetched per statistics |
| Collection load/fetch count | Collection loading and lazy fetches |
| Cache provider eviction/expiration | Data evicted/expired |
| Query latency | Real impact on request time |
| Memory/network use | Cache costs beyond SQL savings |

**A high cache hit count alone does not prove an endpoint is faster.** Evaluate latency, cache lookup overhead, and memory footprint.

### Beware hit ratio illusions

Common formula:

\[
\text{Hit rate} =
\frac{\text{hits}}{\text{hits}+\text{misses}}
\]

If a workload has 1 hit and 0 misses, the hit rate is 100%, yet the sample is far too small to conclude the cache is effective. If the cache was pre-warmed or L1 always hits within the same Session, L2 statistics must also be interpreted in the right scope.

## 36. Scenario observing three regions across multiple Sessions

Suppose the mapping is:

- `Category` has `@NaturalId(code)` and `@NaturalIdCache`.
- `Category` has an entity cache.
- `Category.products` has a collection cache.
- `Product` has an entity cache.

Pseudo-workflow:

~~~java
void openCategoryPage(SessionFactory sessionFactory) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        try {
            Category category = session
                .bySimpleNaturalId(Category.class)
                .load("JAVA");

            if (category == null) {
                throw new IllegalArgumentException(
                    "Category does not exist"
                );
            }

            for (Product product : category.getProducts()) {
                System.out.println(
                    product.getSku() + " - " +
                    product.getName()
                );
            }

            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
~~~

If invoked twice in two different Sessions:

~~~java
openCategoryPage(sessionFactory); // Cold or un-warmed cache.
openCategoryPage(sessionFactory); // May hit regions if eligible.
~~~

On the first pass, Hibernate may query Category by code, retrieve Product membership, and load Product state; eligible entries can be put into L2.

On the second pass, if entries remain valid and the cache provider is working, Hibernate can:

- Resolve `JAVA -> categoryId` from the natural-id region.
- Load Category state from the entity region.
- Load collection membership from the collection region.
- Load Product state from the Product entity region.

Exact results depend on loading strategy, cache configuration, transaction handling, and cache state. Measure Statistics/SQL to verify actual effects.

This is **an illustrative scenario**, not a test executed while authoring this Markdown document.

## 37. Cache keys and tenant isolation

With multi-tenancy, two tenants can both have Product ID 42 or SKU `BOOK-001` representing two completely different records.

The cache must distinguish tenants so data is never mixed:

~~~text
Tenant A:
  Product 42 -> "A's Product"
  SKU BOOK-001 -> ID 42

Tenant B:
  Product 42 -> "B's Product"
  SKU BOOK-001 -> ID 42
~~~

Hibernate has tenant-aware cache keys when multi-tenancy is properly configured. Still, application code should never build shared cache areas keyed solely by `sku` or `id` while forgetting the tenant dimension.

Aspects to evaluate:

- `SessionFactory` multi-tenancy strategy.
- Entity/collection/natural-id cache keys per provider.
- Region naming and cache isolation.
- Tenant eviction policies.
- Direct SQL access not bypassing tenant filters/schemas.
- Application-built object/DTO caches carrying proper tenant scope.

**Do not use performance caching in a way that weakens security boundaries between tenants.**

## 38. Cache regions and JPA Entity Graphs are two different things

An `EntityGraph` specifies which associations to fetch in a use case:

~~~java
EntityGraph<Product> graph =
    em.createEntityGraph(Product.class);

graph.addAttributeNodes("category");

Product product = em.find(
    Product.class,
    42L,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
~~~

It does not create a new region or change cache concurrency strategies. If `Product`/`Category` are cache-eligible, the provider can leverage L2 during loading steps; however, the graph itself is a **fetch plan**, not a cache policy.

Similarly:

~~~jpql
select p
from Product p
join fetch p.category
~~~

is a request to fetch `Category` alongside `Product` in the query, not a directive to "store both in the same single cache entry".

Keep three decisions separate:

1. **Fetch plan:** which related data does the use case need?
2. **Cache eligibility:** are the entity/collection/natural ID worth caching?
3. **Cache consistency:** how do reads/writes/TTLs/invalidation behave?

## 39. Common mistakes

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Added `@Cache` yet still SELECTs every time | Backend unconfigured, L2 off, entry miss | `RegionFactory`, provider, statistics |
| Second `find` in one Session emits no SQL | L1 hit, not necessarily L2 | Test with a separate Session |
| Cached `Product`, yet loading `Category.products` still SELECTs | Entity cache does not hold collection membership | `@Cache` on collection role |
| Cached collection, yet still SELECTs many Products | Product entity region uncached or missing | Element caching, fetch/batch |
| Natural-id lookup still SELECTs by SKU | Missing `@NaturalIdCache`/region miss/provider | Mapping and stats |
| Natural-id hit, yet still SELECTs Product by ID | Natural-id cache only holds key→PK | Product entity cache |
| Enabled `@NaturalIdCache` without caching entity | Lookup step may be faster, state still loads from DB | Consider entity `@Cache` |
| Cache returns old Product name after ETL | External JDBC write bypassed invalidation | Evict/TTL/event strategy |
| Collection cache stale after changing FK | Collection membership was not invalidated | Owning side and external changes |
| `READ_ONLY` cache throws errors on update | Entity is not truly immutable | Switch to `READ_WRITE` or remove cache |
| Low cache hit rate despite many entries | High churn or queries rarely reuse IDs | Review access pattern, TTL/size |
| L2 hits yet API still suffers N+1 | Unoptimized fetch plan/lazy loading | `JOIN FETCH`, batch fetching, DTO |
| `session.clear()` lost pending changes | Clear detaches managed entities | Flush first if valid |
| Evicted L2 yet `find` still returns old object | Object still in L1 | Refresh/new Session |
| Different nodes see different data | Unsynchronized local caches | Distributed invalidation/topology |
| Query cache not working | `use_query_cache` off or query not cacheable | Config and query flags |
| Mutable natural ID changed, lookup wrong | Cross-reference out of sync or sync disabled | Mutable natural-id synchronization |
| Cache region grows too large | Missing suitable eviction/TTL/size | Cache provider config |
| Multi-tenant data mixed | Cache key or app cache missing tenant | Tenant isolation design |
| `@Cacheable` present but no backend | JPA eligibility does not create a provider | `SharedCacheMode`/`RegionFactory` |

## 40. Choosing regions by domain

### `Country` catalog — virtually immutable data

~~~java
@Entity
@Immutable
@Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.country"
)
public class Country {
    @Id
    String isoCode;

    String name;
}
~~~

`READ_ONLY` can work well when `Country` only changes via controlled deployment/migration processes that clear the cache at the right time.

### `Product` — frequently read, occasionally updated

~~~java
@Entity
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.product"
)
@NaturalIdCache(region = "catalog.product-natural")
public class Product {
    @Id
    Long id;

    @NaturalId
    String sku;

    @Version
    long version;
}
~~~

Entity region accelerates ID lookups. Natural-id region accelerates SKU lookups. Tune TTL and invalidation according to edit frequency.

### `Category.products` — collection membership

~~~java
@OneToMany(mappedBy = "category")
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.category.products"
)
private Set<Product> products;
~~~

If collection membership is viewed frequently and changes rarely, the region can be helpful. However, if the collection contains tens of thousands of products and changes often, caching membership can burden memory and invalidation.

### `InventoryBalance` — continuously changing data

An entity representing inventory quantities changing every second may not suit L2 if freshness is critical and invalidation occurs constantly.

Instead of defaulting to `READ_WRITE`, examine workload, database locking/versioning, queries, and consistency requirements.

## 41. Scenario exercises

**Exercise 1 — Two Sessions reading the same Product ID.**

Session A reads Product 42 and closes. Session B reads Product 42. How can the L2 entity region help?

**Answer:** If `Product` is cacheable and the region holds a valid entry, Session B can hydrate Product state without emitting a SELECT for that entity. The two Sessions do not share the same Java object.

**Exercise 2 — One Session calls `find` twice.**

Can we conclude L2 hit?

**Answer:** No. The L1 persistence context can satisfy the second call; multiple Sessions are needed to observe L2 independently.

**Exercise 3 — Category entity is cached, but `products` is not.**

Can accessing `category.getProducts()` still require SQL?

**Answer:** Yes. The Category entity region does not automatically contain collection membership.

**Exercise 4 — Collection region holds Product IDs.**

If the Product entity region lacks state, is traversing the collection guaranteed to emit no SQL?

**Answer:** No. Hibernate may still need to load Product attributes by ID.

**Exercise 5 — Looking up a Product by SKU.**

Which region handles `"BOOK-001" -> 42`?

**Answer:** The natural-id region, not the entity region.

**Exercise 6 — Natural-id cache hit, but Product entity cache miss.**

What can happen?

**Answer:** Hibernate knows the primary key, yet it may still SELECT Product state from the database.

**Exercise 7 — SKU changes every day.**

Should you cache it as an immutable natural ID?

**Answer:** If the SKU genuinely changes, the mapping must reflect a mutable natural ID or pick another business key. Caching a mutable natural ID incurs extra invalidation/synchronization cost and is not automatically beneficial.

**Exercise 8 — External JDBC `UPDATE Product.name`.**

Does Hibernate L2 know automatically?

**Answer:** Not guaranteed. You need cache eviction/invalidation/TTL or to route mutations through the ORM.

**Exercise 9 — Evicted entity L2, yet open Session still returns stale Product.**

Why?

**Answer:** Product is still managed in L1. Evicting L2 does not refresh that instance.

**Exercise 10 — Enabling query cache for every query.**

Is it always faster?

**Answer:** No. The query cache has its own keys/invalidations, consumes memory, and often performs poorly with many parameter combinations or frequent updates.

**Exercise 11 — `READ_ONLY` region for a frequently edited entity.**

What is the risk?

**Answer:** Wrong concurrency strategy; can throw errors or leave stale data. Use an appropriate policy or skip caching.

**Exercise 12 — L2 cache and N+1.**

Does entity caching eliminate N+1?

**Answer:** Caching can reduce SQL on hits, yet the query shape still performs many lazy lookups; fetch plans/batch loading are still needed.

**Exercise 13 — A Product is moved to another Category by external SQL.**

Which regions can go stale?

**Answer:** Product entity region and collection memberships of both the old and new Categories; the query cache may also go stale if dependent query results were cached.

**Exercise 14 — Two tenants share the same SKU.**

May the natural-id cache be keyed solely by SKU?

**Answer:** No, doing so leaks data across tenants. Cache keys/isolation must match the multi-tenancy configuration.

**Exercise 15 — 95% cache hit rate, yet memory doubled and requests remain slow.**

Should you keep the cache just because the hit rate is high?

**Answer:** No. Measure latency, cache overhead, GC, DB query counts, and memory pressure; optimize for total cost.

## 42. Cache region decision flow

~~~mermaid
flowchart TD
    A["Application wants to reduce database reads"] --> B{"L1 or L2 layer?"}
    B -- "Within one Session" --> C["L1 already exists; review entity lifecycle"]
    B -- "Across Sessions" --> D{"What is the access pattern?"}
    D -- "By primary key" --> E["Entity region"]
    D -- "By collection owner" --> F["Collection region"]
    D -- "By business/natural key" --> G["Natural-id region + entity region"]
    D -- "By query and parameters" --> H["Consider separate query cache"]
    E --> I{"Is data updated often?"}
    F --> I
    G --> I
    H --> I
    I -- "Rarely changes" --> J["READ_ONLY/READ_WRITE per domain"]
    I -- "Changes often" --> K["Evaluate churn, consistency, and whether to cache"]
    J --> L["Configure backend, TTL, size, and region"]
    K --> L
    L --> M["Observe SQL, hit/miss/put, latency, and memory"]
~~~

This diagram does not replace real system analysis. It emphasizes **choosing regions based on data access patterns**, then deciding concurrency, expiry, and invalidation.

## 43. Checklist before enabling cache

- **Do multiple Sessions truly re-read the same data?** If repetition only occurs within a single Session, L1 already handles identity reuse.
- **Do you need lookup by ID, collection owner, or natural key?** Pick the right region type.
- **Is the entity immutable?** Consider `READ_ONLY` only if truly never updated.
- **Do entity and collection regions depend on each other?** Membership caching may need element entity caching to minimize SQL.
- **Is the natural ID unique and stable?** Enforce via mapping and database constraints.
- **Is the cache provider active?** Annotations alone are not enough.
- **Are there writers outside Hibernate?** Must have proper invalidation/TTL.
- **Are there multiple application nodes?** Need cross-node topology/invalidation.
- **Are there multiple tenants?** Cache keys and region isolation must be accurate.
- **Is query caching involved?** Do not confuse entity caching with query result caching.
- **Are updates frequent?** Churn/invalidation can make caching counterproductive.
- **Is the region too large?** Design max size and eviction.
- **Is bulk SQL or direct JDBC used?** Audit L1/L2 and query cache staleness.
- **Are Statistics/metrics monitored?** Measure before and after.
- **Does caching cut SQL at the expense of higher GC/heap?** Watch total cost.
- **Does your Hibernate/provider version support the chosen policy?** Never assume all providers behave identically.

## 44. Summary

**Hibernate's second-level cache is not a single cache holding entire object graphs.** It consists of multiple **regions** with specialized roles:

- **Entity region:** stores persistent state by primary key, supporting entity loads by ID across Sessions.
- **Collection region:** stores membership or element values of a persistent collection by collection role and owner key.
- **Natural-id region:** stores natural ID → primary key mappings, supporting business-key lookups; usually most effective when entity state is also cached.

Key principles:

1. **L1 differs from L2:** L1 belongs to a Session and holds managed objects; L2 belongs to a shared cache backend scoped to `SessionFactory`/cluster when configured.
2. **Entity caching does not include collections:** caching Product by ID does not automatically cache the list of Products in a Category.
3. **Collection caching does not replace entity caching:** a membership hit may still emit SELECTs to load entity state.
4. **Natural-id caching only resolves keys:** resolving SKU → ID does not ensure entity state is cached.
5. **`@Cache` and `@NaturalIdCache` are Hibernate-specific:** they require an active provider and proper region policies.
6. **`READ_ONLY`/`READ_WRITE`/`NONSTRICT`/`TRANSACTIONAL` differ:** choose based on update model and consistency requirements.
7. **L2 does not detect all external writes:** direct JDBC, ETL, and other apps require explicit invalidation strategies.
8. **Evicting L2 does not refresh L1:** open Sessions holding managed objects can still read stale state.
9. **Query cache is a separate layer:** do not confuse query results with entity, collection, and natural-ID regions.
10. **Caching does not fix N+1 or suboptimal fetch plans:** Entity Graphs, `JOIN FETCH`, batch fetching, and projections remain vital.
11. **Measure both cache statistics and SQL/latency/memory:** cache hit rate alone is insufficient.
12. **Natural keys and tenant isolation must be sound:** caching does not replace database constraints and authorization.

A good design does not stop at asking **"should we turn caching on?"**—it asks **"by which key does each request look up data, which region holds it, who invalidates caches when data changes, and if the cache misses, how much SQL remains?"**. Answering those questions lets Hibernate caching boost performance without sacrificing data control.

## References

- [Hibernate ORM 7.2 User Guide — Caching](https://docs.hibernate.org/orm/7.2/userguide/html_single/)
- [Hibernate ORM 7.2 — A Short Guide: Second-level cache and caching by natural id](https://docs.hibernate.org/orm/7.2/introduction/html_single/)
- [Hibernate ORM 6.6 User Guide — Natural ID, mutable natural IDs and cache](https://docs.hibernate.org/orm/6.6/userguide/html_single/)
- [Hibernate ORM 7.0 Javadocs — NaturalIdCache](https://docs.hibernate.org/orm/7.0/javadocs/org/hibernate/annotations/NaturalIdCache.html)
- [Hibernate ORM 6.6 Javadocs — Cache API](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Cache.html)
