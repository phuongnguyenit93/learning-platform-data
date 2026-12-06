# ORM First-Level Cache and Persistence Context Scope

> **Chapter:** Query Caching  
> **Module:** `DATA_CACHING`

## 1. Why Do Two `findById` Calls Not Necessarily Issue Two SQL Queries?

A Spring Boot application using Spring Data JPA and Hibernate has a service:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public ProductSummary readTwice(String id) {
        Product a = repository.findById(id).orElseThrow();
        Product b = repository.findById(id).orElseThrow();
        return new ProductSummary(a.getId(), a.getName(), a == b);
    }
}
```

Inside a normal **persistence context**, the first read of an unmanaged `Product` may execute an SQL `SELECT`; the second lookup for **the same entity class and primary key** can retrieve the already-managed entity directly. The expression `a == b` usually evaluates to `true` because JPA/Hibernate preserves **entity identity** within the same persistence context.

This does **not** mean:

- Hibernate has enabled a "query cache" for all SQL statements.
- A lookup in the next request will automatically hit this cache.
- Every JPQL/SQL query reading the same table will skip execution.
- The entity in memory always reflects the latest database version.
- The first-level cache shares data across JVMs or replaces Redis/Caffeine.

**The ORM first-level cache (L1)** is primarily an **identity map and set of managed entities inside one persistence context**, serving the **unit of work**, dirty checking, and entity relationships. It is an intrinsic part of JPA/Hibernate runtime behavior rather than an optional TTL-bounded cache region.

In the **DATA_CACHING** module, caching aims to reduce latency and origin load while maintaining correctness, freshness, and capacity budgets. This lesson places ORM L1 in context alongside **query caching**, **Spring Cache**, **Caffeine**, and **Redis**, along with TTL, invalidation, concurrency, and observability considerations.

### Learning Objectives

After studying this lesson, you will be able to:

1. Describe the relationships among `EntityManager`, Hibernate `Session`, persistence context, and the first-level cache.
2. Explain the identity map keyed by **entity type + identifier**, managed/detached states, and entity lifecycles.
3. Distinguish `EntityManager.find` from JPQL, native SQL, projections, and query-result caches.
4. Identify when `@Transactional` creates or shares a persistence context, and recognize the impact of **Open Session in View**.
5. Explain dirty checking, `flush`, `commit`, `clear`, `detach`, `refresh`, and bulk DML risks.
6. Recognize memory bounds, lazy loading, thread safety, and bugs from passing entities across async boundaries.
7. Compare L1 with Hibernate L2, Hibernate query cache, and Spring Cache backed by Caffeine/Redis.
8. Write tests proving identity, SQL counts, and stale states, and build an operational checklist.

## 2. Four Concepts to Distinguish

| Concept | Primary role | Default scope to remember |
| --- | --- | --- |
| JPA `EntityManager` | API to manage entities, run queries, flush, detach/refresh | One persistence context bound to the active `EntityManager` |
| Hibernate `Session` | Corresponding native Hibernate API managing the unit of work | Hibernate's session/persistence context |
| **Persistence context / ORM L1** | Identity map, managed entities, state/snapshots for change tracking | **One context**, not application-wide |
| Database transaction | Commit/rollback and data isolation boundary | Scoped to DB transaction; **not strictly identical** to persistence context |

A Spring application can use multiple `EntityManager`s across different times, transactions, or persistence units. They do not share L1 simply because they connect to the same database.

```mermaid
flowchart TB
    REQ[Request / service invocation] --> TX[Spring transaction boundary]
    TX --> EM[EntityManager / Hibernate Session]
    EM --> PC[Persistence context - L1 identity map]
    PC -->|Entity not yet managed| SQL[(Database)]
    PC -->|Entity already managed| RET[Return existing Java object]
    EM --> Q[JPQL / Criteria / native query]
    Q --> SQL
    SQL -->|Hydrate entity| PC
```

**Note:** this diagram shows the common transaction-scoped setup. With an extended persistence context or Open Session in View (OSIV), context lifetime can **exceed a single transaction boundary**.

### 2.1. An identity map is not a query-result cache

An identity map answers the question:

> Within this context, does a managed object already exist for entity `Product` with ID `P42`?

A **query-result cache**, by contrast, answers:

> Was the result set for this query with these specific parameters/sort/pagination already computed, and is it still valid?

Those are two different things. L1 does not automatically remember "the query for products in category C returned 120 results," even if many of those returned entities already live in the context.

### 2.2. ORM L1 is enabled as a foundational behavior

In JPA/Hibernate, the persistence context retains managed entities and preserves identity. You do not configure Spring `@Cacheable` or Caffeine to get this behavior. A managed entity can stay in the context until the context closes, the entity is detached/cleared, or another lifecycle event intervenes.

**There is no Caffeine-style default TTL or `maximumSize` governing all of JPA L1.** For long-running work, you must manage scope and memory explicitly.

## 3. What Does a Persistence Context Store?

Conceptually, a context holds:

```text
Entity identity:
  (Product.class, "P42") → Java Product object #A
  (Product.class, "P43") → Java Product object #B

Meanwhile, the ORM may also manage:
  - Entity/proxy status and dirty flags
  - Snapshots for dirty checking (depending on mapping/mode)
  - Collection wrappers and managed associations
  - Queued inserts/updates/deletes awaiting flush
  - Metadata for cascades, versions, and lifecycle callbacks
```

This is a **mental model**, not a specification of internal `Map` structures or exact memory footprint across all Hibernate versions.

### 3.1. Identity by primary key, not by arbitrary filter predicates

Within one persistence context:

```java
Product first = entityManager.find(Product.class, "P42");
Product second = entityManager.find(Product.class, "P42");

assert first == second;
```

Both lookups yield the same entity identity. Yet if you search by name:

```java
List<Product> rows = entityManager
    .createQuery(
        "select p from Product p where p.name = :name",
        Product.class)
    .setParameter("name", "Study Desk")
    .getResultList();
```

the ORM normally still **executes the query to discover which IDs match the name predicate**, even if `Product P42` is already managed. If the result rows include `P42`, Hibernate can reuse the managed object `#A` when hydrating rows.

### 3.2. What counts as the same identity?

For ordinary entity identity, consider:

- **Entity type/hierarchy** in JPA mappings;
- **Mapped primary key**;
- **The actual active persistence context**.

Two entities of different classes both having string ID `"P42"` do not share identity by default. The same Java class and ID in two distinct persistence contexts can be **two distinct Java objects** holding different values/versions.

With Hibernate multi-tenancy and DB partitioning, tenant/persistence unit also forms part of system-level routing/identification. Never treat an identity map in one tenant as permission to read another tenant's data.

## 4. Entity Lifecycle: Transient, Managed, Detached, Removed

Common states:

| State | Example | L1-related behavior |
| --- | --- | --- |
| New/transient | `new Product(...)` | Not yet attached to any persistence context |
| Managed | After `persist`, `find`, or entity query | Tracked for identity and modifications |
| Detached | After `detach`/`clear`/context close | Object remains in memory but is no longer tracked by the context |
| Removed | `remove(managedEntity)` | Entity is marked for deletion per lifecycle/flush |

```mermaid
flowchart LR
    NEW[Transient] -->|persist| MAN[Managed]
    DB[Database entity] -->|find/query| MAN
    MAN -->|detach/clear/close| DET[Detached]
    DET -->|merge, returns managed copy| MAN
    MAN -->|remove| REM[Removed]
    MAN -->|flush| SQL[SQL write may occur]
    SQL -->|commit| COMMIT[DB transaction committed]
```

**`flush` does not mean `commit`.** Flushing synchronizes pending changes as SQL within the transaction; committing finalizes the transaction in the DB. A rollback after flush can undo the transaction's SQL effects.

### 4.1. A managed entity is not an immutable snapshot

```java
Product p = entityManager.find(Product.class, "P42");
p.setName("New Study Desk");

Product again = entityManager.find(Product.class, "P42");
assert "New Study Desk".equals(again.getName());
```

The second `find` returns the mutated managed object **before any SQL UPDATE is sent or the transaction commits**. That is consistency **within the unit of work**, not proof that another request sees the new value in the DB.

### 4.2. Never treat detached entities as the latest source of truth

Once the context closes, object `p` may keep `v7` in the Java heap. It does not automatically update when another transaction writes `v8`. `detach` does not mean "this copy is permanently valid"; it simply disconnects the object from that context's management.

When returning DTOs across service boundaries, **explicitly map managed entities into immutable DTOs** while the context is still open and all needed data is loaded.

## 5. `find` by ID: The Classic ORM L1 Hit

Reading by ID within a context:

```mermaid
sequenceDiagram
    participant S as Service
    participant EM as EntityManager
    participant L1 as Persistence context L1
    participant DB as Database
    S->>EM: find(Product, P42)
    EM->>L1: Is P42 managed?
    L1-->>EM: No
    EM->>DB: SELECT Product P42 (if needed)
    DB-->>EM: Row P42 v7
    EM->>L1: Register Product P42 as managed
    EM-->>S: Product object #A
    S->>EM: find(Product, P42) second time
    EM->>L1: Is P42 managed?
    L1-->>EM: Yes #A
    EM-->>S: Return #A; skip second SELECT for P42
```

This is the typical path for an initially unmanaged entity when the provider is not forced to refresh/lock/retrieve from origin via other mechanisms. Never claim *every* first `find` emits a `SELECT` (already-managed entities, freshly `persist`ed entities, proxies, L2 caches, flush/lock modes, etc. all affect behavior).

### 5.1. Hibernate `Session.get` and `getReference`

Hibernate `Session.get(Product.class, id)` / JPA `EntityManager.find` follow standard managed identity lookup. `EntityManager.getReference` can return a proxy/reference **without querying SQL immediately**, yet accessing unloaded state later triggers SQL or fails if the entity does not exist.

Never measure "cache hits" purely by how many times an object is returned while ignoring subsequent **lazy initialization**.

### 5.2. A single `find` can still trigger extra SQL

If mappings include lazy associations:

```java
Product p = entityManager.find(Product.class, "P42");
String categoryName = p.getCategory().getName();
```

`find` loads the product, while `getCategory().getName()` can emit a **separate SQL query** if category is unloaded. Thus:

```text
find Product by ID:    1 SELECT
access lazy Category:  +1 SELECT (depending on mapping/context)
```

ORM L1 avoids reloading **the same entity identity**, not N+1 queries caused by associations and access patterns. When multiple associations are needed, design appropriate fetch plans, join fetches, entity graphs, or projections.

## 6. Repeated JPQL/Criteria Is Not an Automatic Query Cache Hit

Example:

```java
String jpql = """
    select p
    from Product p
    where p.category.code = :categoryCode
    order by p.id
    """;

List<Product> first = entityManager
    .createQuery(jpql, Product.class)
    .setParameter("categoryCode", "DESK")
    .getResultList();

List<Product> second = entityManager
    .createQuery(jpql, Product.class)
    .setParameter("categoryCode", "DESK")
    .getResultList();
```

Without a **dedicated query-result cache enabled**, two JPQL calls generally execute **two SQL queries** to determine the matching rows. Returned entities that are already managed get reused from the identity map, yet **the result ID list and ordering are not remembered by L1 as a query cache**.

### 6.1. Operation comparison table

| Operation | How L1 helps | Guaranteed to skip SQL? |
| --- | --- | --- |
| `find(Product, "P42")` twice in same context | Returns same managed instance | Second call usually skips SELECT for same ID |
| `find` across two separate contexts | No shared managed instance | No; unless L2/another provider hits |
| Repeated JPQL `where p.name like ...` | Reuses entity objects during hydration | No; row-selection query still runs |
| `count(p)` / aggregate queries | No entity instances to reuse like `find` | No |
| DTO constructor projections | DTO results are not managed entities | No |
| Native SQL returning scalars | No corresponding managed entity state | No |
| `refresh(p)` | Reloads managed entity from origin | Actively queries/reloads per provider |
| Lazy association access | Reuses related entity if already managed | May still emit SQL to resolve/load association |

### 6.2. Why not serve JPQL results from L1?

Suppose the context holds `P42` and `P43`, and the query asks for:

```sql
SELECT *
FROM product
WHERE category_code = 'DESK'
ORDER BY price ASC
LIMIT 20
```

L1 **does not know** whether the DB just inserted `P44`, changed `P43`'s price, or holds 10,000 unloaded rows. It lacks a complete index over `category_code` and `price` ordering to reconstruct the result set. The ORM must query the DB, or use an explicitly configured and properly invalidated **query cache**.

### 6.3. Projections are not managed entities by default

```java
record ProductRow(String id, String name) {}

List<ProductRow> summaries = entityManager
    .createQuery(
        "select new pkg.ProductRow(p.id, p.name) from Product p",
        ProductRow.class)
    .getResultList();
```

`pkg.ProductRow` is an **illustrative** fully qualified class name; substitute your actual Java package. `ProductRow` instances from constructor projections have no managed identity map like `Product`; repeating the query must never be assumed to hit ORM L1.

## 7. What Does Spring `@Transactional` Govern?

A clear way to define scope is placing transactions on **service methods**:

```java
@Service
public class ProductReadService {
    private final EntityManager entityManager;

    public ProductReadService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional(readOnly = true)
    public ProductView get(String id) {
        Product p = entityManager.find(Product.class, id);
        if (p == null) {
            return null;
        }
        return new ProductView(p.getId(), p.getName());
    }
}
```

`Product` and `ProductView` are application classes. With a standard transaction-scoped persistence context, Spring/JPA binds one context to the active transaction while the method executes.

### 7.1. Two `find` calls in one invocation

```text
Controller → service.readTwice()
                 @Transactional begins
                 ├─ find P42 → managed instance #A
                 ├─ find P42 → same #A
                 └─ return DTO
                 transaction ends, context-scoped lifecycle ends
```

This is the easiest way to reproduce L1 behavior.

### 7.2. Two requests do not share L1 automatically

```text
Request A → @Transactional service.get(P42) → context A → entity #A
Request B → @Transactional service.get(P42) → context B → entity #B
```

Both Java objects may share a primary key yet **are distinct object references** and can observe different versions due to timing/isolation. L1 is not a distributed cache and does not skip request B's DB query automatically.

### 7.3. Calling through the Spring proxy activates transaction advice

In standard Spring proxy mode:

```java
@Service
class ExampleService {
    public ProductView outer(String id) {
        return inner(id); // self-invocation usually bypasses the proxy
    }

    @Transactional
    public ProductView inner(String id) {
        // Cannot assume a transaction was started when outer calls directly.
        return load(id);
    }
}
```

When `outer` calls `inner` within the same bean via `this`, `@Transactional` may **not apply** as expected, altering persistence context lifecycles. Extract transactional boundaries into a proxy-invoked bean or configure explicitly and verify with tests rather than guessing from annotations.

### 7.4. `readOnly = true` is not a write-prohibition lock

`@Transactional(readOnly=true)` is a **hint/optimization** for the transaction manager/provider; some Hibernate setups adjust flushing or dirty checking under read-only mode. It is **not an authorization mechanism** and does not guarantee the database rejects SQL writes.

When writes must be forbidden, enforce real DB permissions/transaction policies. Never mutate managed entities inside a read-only service while relying on unverified provider flush suppression.

## 8. Open Session in View: Scope Can Outlive a Single Transaction

**Open Session in View (OSIV)**—often called *Open EntityManager in View* in Spring/JPA—keeps an `EntityManager`/persistence context open across web request handling, extending beyond the service transaction method.

A typical trace looks like:

```text
HTTP request begins
  ├─ Open EntityManager in View binds context
  ├─ Controller → @Transactional service
  │    ├─ find Product P42 → managed in current context
  │    └─ transaction commits/ends
  ├─ JSON serialization / rendering
  │    └─ lazy category access may query DB outside service tx
  └─ HTTP request ends; context closes
```

**OSIV does not keep one database transaction open across the whole HTTP request.** It extends access to one persistence context across stages of the request, carrying consequences for lazy loading and consistency.

### 8.1. Spring Boot configuration

In Spring Boot web/JPA apps, **explicitly choose** whether to enable OSIV rather than relying on version-specific defaults:

```yaml
spring:
  jpa:
    open-in-view: false
```

Disabling OSIV clarifies persistence context boundaries in API apps; when controllers return DTOs materialized inside services, serializers cannot silently trigger lazy association queries.

However, **disabling OSIV does not fix all N+1 queries**: if a service touches lazy associations across 100 products inside its transaction, it still fires N+1 SQL. You still need proper fetch plans and projections.

### 8.2. With OSIV on, what can two service calls in one request share?

In typical configurations, OSIV keeps the `EntityManager` bound across request phases. Thus two consecutive service methods within one request **can observe the same managed entity**, even if each method has its own transaction boundary.

**Never conflate** "one HTTP request," "one DB transaction," and "one persistence context" as a single concept. Transaction propagation, transaction managers, OSIV, and persistence units govern actual lifecycles. Verify against integration tests matching your real configuration.

### 8.3. Why does OSIV complicate cache measurement?

An API might:

- Skip SQL on a second `findById` because the context already holds the entity;
- Emit SQL belatedly during JSON serialization when touching a lazy field;
- Return a managed entity whose state is stale relative to another request's DB commit;
- Retain many objects until request completion, increasing memory and connection pressure.

Counting SQL only inside service methods while ignoring serialization leads to misreporting the request's true query count.

### 8.4. OSIV and `LazyInitializationException`

When OSIV is off and the persistence context has closed:

```java
Product p = service.loadProduct(); // Entity is detached after tx exits
String name = p.getCategory().getName(); // May throw lazy init error
```

If `category` was uninitialized, accessing the lazy association on a detached entity throws `LazyInitializationException` (Hibernate). Do not "fix" this by flipping OSIV on globally without weighing trade-offs; better fixes are:

- Design DTOs containing all needed fields;
- Use `JOIN FETCH`/`@EntityGraph` deliberately;
- Map DTOs while the transaction is still open;
- Enforce N+1 and query-count assertions in tests.

## 9. Transaction Propagation and Extended Persistence Contexts

### 9.1. `REQUIRED` usually joins the existing context

When a `@Transactional(propagation=REQUIRED)` method is invoked **via proxy** from another method with an active transaction sharing the same transaction manager/persistence unit, it typically joins the same transaction and persistence context.

```text
serviceA.tx() @Transactional(REQUIRED)
  ├─ repository.find(P42) → #A
  └─ serviceB.tx() @Transactional(REQUIRED)
       └─ repository.find(P42) → may receive #A
```

This avoids duplicate queries when domain operations legitimately share one unit of work. Overly wide transactions, however, prolong locks and bloat heap.

### 9.2. `REQUIRES_NEW` does not share L1 with the outer transaction

In standard transaction-scoped JPA:

```text
Outer tx / context A → Product P42 object #A
  suspend outer tx
  Inner REQUIRES_NEW / context B → Product P42 object #B
  inner tx commits/ends
Outer resumes → still holds #A (potentially stale)
```

Do not expect `#A` to automatically update when transaction B commits to the DB. Depending on OSIV, extended contexts, or transaction settings, nuances exist; test the exact boundaries your app uses instead of guessing.

### 9.3. Extended persistence contexts

JPA supports **extended persistence contexts** spanning multiple transactions for stateful workflows. Because entity objects live longer, stale state, memory, and thread safety require strict management.

**Never accidentally build an "application-wide cache" out of a long-lived singleton `EntityManager`.** `EntityManager` is not safe to share arbitrarily across threads, and extended persistence contexts do not replace Redis or Caffeine.

## 10. Dirty Checking: L1 Is Also the Transaction's Working Memory

Example:

```java
@Transactional
public void rename(String id, String newName) {
    Product product = entityManager.find(Product.class, id);
    product.setName(newName);
    // No second entityManager.persist(product) call needed.
}
```

When `product` is managed, Hibernate detects changes (*dirty checking*) and generates `UPDATE` at flush/commit per mapping and flush policy.

```mermaid
sequenceDiagram
    participant S as Service
    participant PC as Persistence context
    participant DB as Database
    S->>PC: find P42 → managed v7
    S->>PC: setName("New Name")
    Note over PC: Object in context mutated
    S->>PC: flush / commit boundary
    PC->>DB: UPDATE product SET name=...
    DB-->>PC: SQL executed
    S->>DB: COMMIT
```

### 10.1. `flush` vs. `commit`

| Action | Effect |
| --- | --- |
| `product.setName(...)` | Mutates managed Java state immediately |
| `entityManager.flush()` | Synchronizes pending changes to SQL inside the transaction |
| Transaction `commit` | Finalizes DB transaction if successful |
| Transaction `rollback` | DB discards transaction writes per DB semantics |
| `entityManager.clear()` | Detaches all managed entities in the context |

**Flush can occur before commit**, for example prior to certain JPQL queries under `AUTO` flush mode when the ORM must sync state for consistent query results. Conversely, calling `flush` does not prove the DB has committed.

### 10.2. Queries can trigger pre-execution flushes

```java
@Transactional
public List<Product> changeThenQuery(String id) {
    Product p = entityManager.find(Product.class, id);
    p.setName("New Desk");

    return entityManager.createQuery(
        "select p from Product p where p.name = :name",
        Product.class)
        .setParameter("name", "New Desk")
        .getResultList();
}
```

Under `AUTO` flush mode, Hibernate/JPA can flush the `UPDATE` before running the query. SQL logs can show **UPDATE then SELECT** inside an uncommitted method. Never misinterpret an early `UPDATE` as "L1 cache is broken" or "the database already committed."

### 10.3. In-memory mutations do not always match DB queries

Inside a persistence context, `find(P42)` returns the mutated object. However, an aggregate/count JPQL or native query evaluates against database state according to isolation/flush mode rather than inspecting arbitrary dirty Java fields in memory.

Always verify ORM flush behavior before queries, mappings, and DB isolation—especially when a workflow both mutates and runs aggregate reads.

## 11. Bulk JPQL Updates/Deletes Can Leave L1 Stale

This is one of the easiest ways to introduce bugs.

```java
@Transactional
public void bulkChangePrice(String id, BigDecimal newPrice) {
    Product product = entityManager.find(Product.class, id); // v7

    entityManager.createQuery(
        "update Product p set p.price = :price where p.id = :id")
        .setParameter("price", newPrice)
        .setParameter("id", id)
        .executeUpdate();

    Product again = entityManager.find(Product.class, id);
    // again may still be the exact same product holding the old price.
}
```

JPQL bulk DML operates directly on DB rows and **does not synchronize managed objects already sitting in the persistence context**. Outcome:

```text
Database row P42:   price=250000
Managed Product #A: price=200000
find(Product, P42): returns #A with 200000
```

This is not a stale query-result cache; it is the **L1 identity map holding stale entity state after a bulk write**.

### 11.1. Why is this even riskier with `@Version`?

Standard JPA entity updates use `@Version` to detect lost updates. **Bulk JPQL updates**, however, do not automatically execute full entity lifecycle callbacks, optimistic locking, or version increments the way loading and mutating a managed entity does.

When bulk DML updates versioned entities, explicitly design **version increments/predicates**, or avoid bulk DML where entity-level optimistic locking is required. Never assume `@PreUpdate` hooks or invalidations run for bulk queries.

### 11.2. Mitigations

1. **Prefer managed entity updates** when record counts are small and unit-of-work/optimistic locking matters.
2. For intentional bulk DML, **flush pending changes first** if they must be kept, then **clear/refresh** to discard stale state.
3. Never keep using detached Java object references as though they refreshed automatically.
4. Handle L2, Spring Cache, Caffeine, Redis, and query-result caches outside L1.
5. Test conflicts between bulk writes and concurrent requests/transactions.

### 11.3. `@Modifying(clearAutomatically = true)`

In Spring Data JPA:

```java
public interface ProductRepository extends JpaRepository<Product, String> {
    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Query("""
        update Product p
           set p.price = :price
         where p.id = :id
        """)
    int updatePriceById(
        @Param("id") String id,
        @Param("price") BigDecimal newPrice
    );
}
```

This snippet requires standard Spring Data JPA imports (`JpaRepository`, `Modifying`, `Query`, `Param`, `BigDecimal`) and an enclosing write transaction.

- `flushAutomatically = true` flushes before running the modifying query.
- `clearAutomatically = true` clears the persistence context after the query.
- **Clearing detaches all managed entities**, not only P42.
- Existing Java references remain old objects; calling getters on them **does not** fetch fresh DB values.
- Bulk operations still require handling versioning, entity callbacks, and invalidation across other cache tiers.

Never blindly enable `clearAutomatically=true` in a transaction with other pending changes: clearing before flushing drops unsaved unit-of-work edits. `flushAutomatically` mitigates that risk without replacing transaction/business analysis.

## 12. `clear`, `detach`, `refresh`: Three Distinct Behaviors

| API | Scope | Purpose | Risk |
| --- | --- | --- | --- |
| `entityManager.clear()` | **All** managed entities in context | Free/reset state to reload cleanly | Unflushed pending changes may be lost |
| `entityManager.detach(entity)` | One specified entity (plus configured cascades) | Stop managing that entity | Old Java object still lingers/stale |
| `entityManager.refresh(entity)` | One specified managed entity | Reload state from origin per provider/isolation | Can overwrite unflushed changes; runs SQL |
| `entityManager.flush()` | Pending changes in context | Sync SQL prior to commit | Does not release managed references |

### 12.1. `clear` after querying

```java
Product first = entityManager.find(Product.class, "P42");
entityManager.clear();
Product second = entityManager.find(Product.class, "P42");

assert first != second;
```

This is expected when the second load instantiates a new entity after detaching the first. Never use reference equality `==` to test "same real-world product"; compare primary keys/versions as appropriate.

### 12.2. Using `refresh` properly

```java
Product p = entityManager.find(Product.class, "P42");
// Origin may have changed in another transaction.
entityManager.refresh(p);
```

`refresh` actively reloads a managed entity's state from the DB per provider semantics. Note:

- Incurs an origin read.
- Overwrites unflushed in-memory mutations on that object.
- DB transaction isolation/snapshots still govern what is visible.
- Lazy associations and cascade refreshes follow their own semantics.
- Does not refresh Caffeine/Redis entries.

If an app needs strict freshness, design isolation and read models rather than calling `refresh` on every request hoping to fix system-wide staleness.

### 12.3. `detach` does not delete from the database

`entityManager.detach(p)` merely removes `p` from the managed context. It **does not** run `DELETE FROM product`. To delete DB rows, use transactional entity removal or bulk delete.

### 12.4. `clear` does not roll back flushed SQL

A transaction may flush `UPDATE`s to the DB and then call `clear`. Executed SQL remains part of the transaction and will commit or roll back at the transaction boundary; `clear` never "undoes SQL."

## 13. L1 Has No Default TTL/LRU: Bound Capacity by Scope

With Caffeine, you can configure:

```java
Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(2));
```

With a persistence context, however, thousands of managed entities and snapshots live until the context closes, clears, or detaches. There is no built-in "auto-evict P42 from context after 2 minutes" equivalent to `expireAfterWrite`.

### 13.1. Large batch processing

Suppose a job iterates 200,000 entities to update them. Loading all into one `EntityManager` before committing causes L1 to retain huge object/snapshot graphs, creating memory and GC pressure.

Simple batch pattern:

```java
@Transactional
public void updateBatch(List<String> ids) {
    int count = 0;
    for (String id : ids) {
        Product p = entityManager.find(Product.class, id);
        p.setProcessed(true);
        count++;

        if (count % 500 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }
    entityManager.flush();
    entityManager.clear();
}
```

**This is a technical example of bounding managed-object footprint, not a recommendation to run 200,000 rows in one transaction.** Production jobs usually split chunks across separate transactions with checkpoints, idempotency, retries, and bounded lock durations.

### 13.2. Why `flush(); clear();` order matters

Calling `clear` before flushing pending changes drops unsaved mutations. Calling `flush` first emits SQL, and `clear` releases managed references so GC can reclaim them **assuming your code holds no other references to them**.

```text
RIGHT in update loop:
  mutate → flush → clear → next chunk

RISKY:
  mutate → clear → expect changes to persist anyway
```

### 13.3. Batch size vs. SQL batching are two separate things

`entityManager.clear()` every 500 rows bounds managed objects in the context. It **does not guarantee Hibernate JDBC batching**. SQL batching requires its own configuration and prerequisites (batch size, ID generation strategy, statement ordering, JDBC driver).

Measure separately:

- Managed entity count / heap usage.
- SQL statement count and JDBC batch count if enabled.
- Transaction duration and DB locks.
- Rows/s, errors/retries, and GC pauses.

### 13.4. Streaming queries require care too

A `Stream<Product>` or ORM cursor can still materialize and retain entities in the persistence context while iterating. Streaming alone does not guarantee O(1) memory. Manage cursor lifecycles, transaction scope, fetch size, and periodic `clear`/`detach`—or use projections.

## 14. `EntityManager` and Concurrency: Never Share Across Threads

An active `EntityManager` / persistence context is **not thread-safe** for arbitrary concurrent access. Sharing one context across threads causes:

- Identity map and dirty-checking state corruption.
- Unexpected lazy loads and flushes.
- Exceptions when sessions/transactions close mid-use.
- Stale entities or nondeterministic side effects.

### 14.1. `@Async` does not carry L1 to another thread

```text
HTTP thread:
  @Transactional → context A → Product #A

@Async worker:
  different service / different transaction → context B → Product #B
```

Never pass a managed entity tied to context A into a background worker expecting lazy fields to use context A. Pass **immutable DTOs, entity IDs, versions, and needed request context**, then open an appropriate transaction/context on the worker.

### 14.2. Spring-injected `@PersistenceContext EntityManager`

Spring typically injects a **shared `EntityManager` proxy** into singleton beans, routing calls to the thread/transaction-bound context. That **does not** mean every invocation shares one underlying native `EntityManager`.

That is why singleton services give Request A and Request B isolated persistence contexts. **Never store a native Hibernate `Session` in a static field** to "reuse L1."

## 15. Comparing L1, L2, Query Cache, and Spring Cache

| Property | ORM L1 / persistence context | Hibernate L2 | Hibernate query-result cache | Spring Cache with Caffeine/Redis |
| --- | --- | --- | --- | --- |
| Data unit | Entity identity and managed state | Mapped entity/collection entries | Query result IDs/scalars + metadata | App-defined key → value/DTO |
| Scope | Single persistence context | Shared across sessions via `SessionFactory` | Shared if configured with suitable regions | Local JVM (Caffeine); multi-JVM (Redis) |
| Built-in with Hibernate | **Yes** as part of persistence context | Needs config/provider/regions | Needs explicit enabling/config | Needs `@Cacheable`/adapter/config |
| Per-entry TTL/LRU | Not in the Caffeine/Redis sense | Provider/region-dependent | Provider/query-cache-policy dependent | Caffeine/Redis config-dependent |
| Remembers JPQL result sets | **Not by default** | Not its primary purpose | Yes, when query is cacheable & valid | Can cache method DTO/list results |
| Tracks dirty state | **Yes**, for managed entities | Not a unit-of-work identity map | No | No |
| Cuts SQL in a transaction | Multiple `find` calls for same ID | Cuts loads across sessions | Cuts repeated query executions | Can skip repository method completely |
| DB-write invalidation | Managed state/flush; bulk DML may bypass | Provider synchronization-dependent | Requires query-region invalidation | App actively invalidates/versions |
| Can go stale | **Yes** | Yes | Yes | Yes |
| Thread-safe context | **No** | Provider manages cache-level concurrency | Provider-managed | Provider-dependent |

### 15.1. Hibernate L2 does not replace L1

A request holding a managed entity in L1 reads that state first; L2 (if enabled) is not automatically consulted to "fix" stale managed entities.

Example:

```text
Context A: Product P42 v7 managed
Transaction B: DB commits P42 v8 and L2 updates/evicts
Context A: find P42 may still return managed v7
```

**Enabling L2 does not make every L1 `find` verify the latest database version.**

### 15.2. Query cache is not Spring `@Cacheable`

Hibernate's query-result cache is configured on `SessionFactory` and opted into per query with compatible providers/regions. Spring `@Cacheable` wraps **method calls**, caching DTO/list outputs without making Hibernate remember underlying SQL automatically.

Query-result caches need invalidation policies when underlying tables/entities mutate. A query cache returning IDs may still require loading entity states if missing from L1/L2.

### 15.3. They can coexist simultaneously

```mermaid
flowchart TD
    CALL[Spring service query] --> SC{Spring Cache hit?}
    SC -- Yes --> DTO[Return DTO/list from Caffeine or Redis]
    SC -- No --> JP[Repository/JPA operation]
    JP --> L1{Entity managed in L1?}
    L1 -- Find hit --> ENT[Return managed entity]
    L1 -- Miss / query needs DB --> L2[Hibernate L2/query cache if enabled]
    L2 --> DB[(Database if needed)]
    DB --> ENT
    ENT --> BUILD[Map result DTO]
    BUILD --> SC
```

The diagram shows **potential caching points**, not a rigid sequence for every JPQL query or an automatic two-tier Spring Cache-aside. For JPQL, Hibernate may check the query-result cache and hydrate entities; for `find` by ID, L1/L2 lookups follow another path. Avoid assuming every step executes on every request.

## 16. Spring Cache with Caffeine/Redis: Never Store Uncontrolled Managed Entities

Anti-pattern to avoid copying verbatim:

```java
@Cacheable(cacheNames = "products", key = "#id")
@Transactional(readOnly = true)
public Product find(String id) {
    return entityManager.find(Product.class, id);
}
```

This puts a **JPA entity** into an application cache outside any persistence context. Risks:

- Entity holds lazy proxies/collections tied to a closed `Session`.
- Caffeine holds a mutable Java object; other threads can mutate it outside transactions.
- Redis serializers struggle with proxies/cycles or serialize huge object graphs.
- Serves stale entities long after DB writes if invalidation is flawed.
- Two JVMs deserialize disparate copies lacking version/freshness contracts.
- Cache key `#id` omits tenant/locale/permissions if output depends on scope.

### 16.1. Cache scope-aware immutable DTOs instead

```java
record ProductView(String id, String name, BigDecimal price, long version) {}

@Cacheable(
    cacheNames = "productViews",
    key = "#p0.tenantId() + ':' + #p0.productId()"
)
@Transactional(readOnly = true)
public ProductView getProductView(ProductKey key) {
    Product entity = entityManager.find(Product.class, key.productId());
    if (entity == null) {
        return null;
    }
    // Must enforce tenant/authorization inside DB access.
    return new ProductView(
        entity.getId(), entity.getName(),
        entity.getPrice(), entity.getVersion());
}
```

This snippet illustrates **what data type to cache**, not a complete security implementation. `#p0` references the first parameter independent of compiled Java parameter names; key components still need canonicalization/escaping against delimiter collisions. If `productId` can overlap across tenants, `EntityManager.find(Product.class, id)` must hit proper tenant routing/composite keys; adding tenant to a Spring cache key **does not compensate for missing tenant filters/ACLs in JPA**.

### 16.2. A Spring Cache hit can skip the ORM completely

```text
Request → Spring @Cacheable hits Caffeine/Redis
  → method body does not run
  → no ORM find in this invocation
  → never assume the entity is managed in a persistence context
```

If you later need to mutate an entity after reading a cached DTO, open a transaction and load/merge under an explicit **version/origin contract**—never treat a cached DTO as a managed entity.

### 16.3. Invalidation must span multiple scopes

When the DB commits product P42 v8:

- Open persistence contexts may still hold P42 v7.
- Hibernate L2/query cache needs provider-level invalidation/sync.
- Spring Cache `productViews` may still hold DTO v7.
- Redis and per-JVM Caffeine L1 caches can hold unsynchronized entries.

An invalidation sent to Redis **does not clear open `EntityManager`s**, nor does it automatically purge local Caffeine in other JVMs.

## 17. Consistency: L1 Is a Per-Context Snapshot, Not "Globally Latest"

Suppose:

```text
t1  Transaction A: find P42 → v7 managed
t2  Transaction B: update P42 v8 → COMMIT
t3  Transaction A: find P42 again
```

At t3, context A can return **managed entity v7** without querying the DB. This keeps unit-of-work identity stable yet **cannot be used to claim global freshness**.

### 17.1. Isolation levels still matter

Even when calling `refresh`/`clear` to re-run SQL, visible data still depends on transaction isolation and DB snapshots. Under `REPEATABLE READ`/snapshot isolation, a transaction can continue seeing an older snapshot despite other commits.

Thus:

```text
clear L1 ≠ break DB snapshots
refresh entity ≠ guarantee globally latest
@Transactional ≠ force reading newest origin post-other-write
```

### 17.2. When to use optimistic locking

An entity with:

```java
@Version
private long version;
```

lets the provider detect concurrent updates at flush time and throw an optimistic locking exception on conflict. However, `@Version` **does not make L1 reads check the DB for newer versions**.

Never treat a version field as a cache TTL. It is part of concurrency control; if carrying `sourceVersion` in DTOs/Redis, explicitly define when to validate it against the origin.

### 17.3. Do not confuse read-your-writes with read-after-other-writes

Inside the same persistence context, calling `p.setName("v8")` then `find` returns v8: that is **read-your-own-managed-changes** even before DB commit. That differs from requiring:

> After another request commits v9, this request must always see v9 immediately.

The second requirement demands checking isolation, transaction boundaries, and cache consistency; L1 does not give it automatically.

## 18. Complete Java Example: Entity with Identity and Version

To observe ORM L1, create a Spring Boot project with:

- `spring-boot-starter-data-jpa`;
- a JDBC driver and test database (e.g., H2 in test scope);
- `spring-boot-starter-test` for JUnit 5 and Spring Test;
- Hibernate as the JPA provider (standard in Spring Boot).

Adjust imports/config for your Spring Boot, Java, and Hibernate versions. Examples use **`jakarta.persistence`** packages for Spring Boot 3+/Jakarta EE; on legacy `javax.persistence` stacks, never mix the two APIs.

### 18.1. JPA entity

```java
package example.caching;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "product")
public class Product {
    @Id
    @Column(length = 64)
    private String id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean processed;

    @Version
    private long version;

    protected Product() {
        // JPA requires a suitable no-arg constructor.
    }

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public long getVersion() { return version; }
    public boolean isProcessed() { return processed; }

    public void rename(String newName) { this.name = newName; }
    public void changePrice(BigDecimal newPrice) { this.price = newPrice; }
    public void setProcessed(boolean processed) {
        this.processed = processed;
    }
}
```

In this demo, IDs are caller-supplied strings for test readability. Production code must define ID generation, tenant scoping, unique constraints, and validation; do not treat this as a complete multi-tenant model.

### 18.2. Repository

```java
package example.caching;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, String> {
}
```

Spring Data JPA's `findById` delegates to JPA's `EntityManager` for primary-key retrieval, benefiting from L1's identity map within the same context. Measure in real environments with interceptors, L2, or event listeners active.

### 18.3. Illustrative service

```java
package example.caching;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ProductIdentityCheck(
    String id, String name, boolean sameJavaInstance) {}

@Service
public class ProductExperimentService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public ProductIdentityCheck lookupTwice(String id) {
        Product a = entityManager.find(Product.class, id);
        Product b = entityManager.find(Product.class, id);

        if (a == null) {
            return null;
        }
        return new ProductIdentityCheck(
            a.getId(), a.getName(), a == b);
    }

    @Transactional
    public void changePrice(String id, BigDecimal price) {
        Product p = entityManager.find(Product.class, id);
        if (p == null) {
            throw new IllegalArgumentException("Unknown product");
        }
        p.changePrice(price);
        // Hibernate dirty checking typically flushes at the right boundary.
    }
}
```

Run inside a Spring-managed bean—never instantiate manually with `new ProductExperimentService()` if you expect transaction advice. SQL counts depend on mappings, L2, and transaction boundaries; the demo sets up **what to measure**, not fixed query counts across all deployments.

### 18.4. Separate returned objects from entity caches

Above, `ProductIdentityCheck` is an **immutable DTO**, no longer JPA-managed across HTTP. That is safer than returning/caching entity objects with lazy associations. If the DTO itself is annotated with `@Cacheable` backed by Redis or Caffeine, that is a **separate cache layer** with its own key, TTL, and invalidation.

## 19. Integration Tests: Proving L1 with SQL Counts and Java Identity

Do not mock `ProductRepository` to test L1: mocks bypass Hibernate and the persistence context and hide real SQL. Use **`@DataJpaTest`**, a test database, and a real `EntityManager`.

### 19.1. Testing repeated `find` in the same context

```java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;

import jakarta.persistence.EntityManager;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest(properties = {
    "spring.jpa.open-in-view=false",
    "spring.jpa.properties.hibernate.generate_statistics=true"
})
class ProductPersistenceContextTest {
    @Autowired
    EntityManager entityManager;

    @Test
    void repeatedFindReusesSameManagedObject() {
        Product seed = new Product(
            "P42", "Study Desk", new BigDecimal("200000.00"));
        entityManager.persist(seed);
        entityManager.flush();
        entityManager.clear();

        Product first = entityManager.find(Product.class, "P42");
        Product second = entityManager.find(Product.class, "P42");

        assertNotNull(first);
        assertSame(first, second);

        entityManager.clear();
        Product afterClear = entityManager.find(Product.class, "P42");

        assertNotNull(afterClear);
        assertNotSame(first, afterClear);
        assertEquals(first.getId(), afterClear.getId());
    }
}
```

`@DataJpaTest` typically runs each test in a rolled-back transaction, creating a clean persistence context for this demonstration. Calling `flush(); clear();` right after seeding guarantees the first `find` does not simply return the object passed to `persist`.

**The main assertion is object identity**, not Caffeine/Redis hit rate—proving ORM L1 managed identity operates inside the context.

### 19.2. Measuring prepared SQL count with Hibernate Statistics

Hibernate exposes `SessionFactory` statistics when `hibernate.generate_statistics` is enabled. Extended test:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManager.getEntityManagerFactory()
        .unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();
stats.setStatisticsEnabled(true); // Demo/test only.

// Seed persisted + flushed + cleared prior to measuring.
stats.clear();

Product first = entityManager.find(Product.class, "P42");
long afterFirst = stats.getPrepareStatementCount();

Product second = entityManager.find(Product.class, "P42");
long afterSecond = stats.getPrepareStatementCount();

assertSame(first, second);
assertEquals(afterFirst, afterSecond);
```

The goal is verifying **the second `find` does not increment prepared SQL statements** in an isolated test. `Statistics` counters are `SessionFactory`-wide and can be skewed by parallel tests/threads, other DB activity, listeners, or provider settings. Never run this alongside load generators and draw conclusions from raw totals.

### 19.3. Testing repeated JPQL while entity identity holds

```java
String hql = "select p from Product p where p.id = :id";

List<Product> a = entityManager.createQuery(hql, Product.class)
    .setParameter("id", "P42")
    .getResultList();

List<Product> b = entityManager.createQuery(hql, Product.class)
    .setParameter("id", "P42")
    .getResultList();

assertEquals(1, a.size());
assertEquals(1, b.size());
assertSame(a.get(0), b.get(0));
```

**Matching entity identity does not prove a query cache hit.** Enable SQL logging/statistics to confirm both JPQL statements executed. Ensure the test turns off Hibernate query caching for this query and no provider optimization alters the SQL path.

### 19.4. Testing bulk DML leaving L1 stale

```java
// Seed P42 at price 200000 and flush/clear prior to this block.
Product managed = entityManager.find(Product.class, "P42");
assertEquals(0, managed.getPrice()
    .compareTo(new BigDecimal("200000.00")));

int updated = entityManager.createQuery(
    "update Product p set p.price = :price where p.id = :id")
    .setParameter("price", new BigDecimal("250000.00"))
    .setParameter("id", "P42")
    .executeUpdate();

assertEquals(1, updated);
assertSame(managed, entityManager.find(Product.class, "P42"));

// managed.price stays unchanged because bulk JPQL bypasses managed state.
assertEquals(0, managed.getPrice()
    .compareTo(new BigDecimal("200000.00")));

entityManager.refresh(managed);
assertEquals(0, managed.getPrice()
    .compareTo(new BigDecimal("250000.00")));
```

This **test body assumes seeded data in a test transaction**. Under standard DB isolation/mappings, it proves a managed entity goes stale after bulk DML in the same transaction and `refresh` reloads it. If the entity uses callbacks, formulas, generated columns, or L2 providers, verify exact runtime behavior.

### 19.5. Do not turn on query cache to "prove L1"

If you test repeated JPQL with Hibernate's query cache enabled and the query marked cacheable, the second call skips SQL due to **query caching**, not L1. To isolate mechanisms:

- Test `find` twice in the same context (identity).
- Test repeated JPQL with query cache off.
- Test again with query cache intentionally on to compare.
- Test across two separate contexts with L2 on/off.

Write tests to **isolate individual layers**, not merely to chase lower SQL counts.

## 20. SQL Logging and Statistics: Reading Numbers Correctly

A configuration *strictly for controlled testing/debugging*:

```yaml
spring:
  jpa:
    open-in-view: false
    show-sql: false
    properties:
      hibernate:
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    # Test-only if bind params are needed:
    # org.hibernate.orm.jdbc.bind: TRACE
```

**Never enable bind-parameter logging permanently in production**: it risks exposing PII, secrets, or business data and floods logs. Bind logger category names can vary across Hibernate major versions; check your provider version.

### 20.1. Metrics to inspect

| Layer | Metric | Meaning |
| --- | --- | --- |
| Hibernate `SessionFactory` | `prepareStatementCount`, entity load/fetch, flush | Measures ORM activity, not HTTP cache hit rate |
| Repository/DB | SQL queries/s, query latency, connection waits | Real load reaching the origin |
| Persistence context | Managed entity count/heap (if instrumented) | Risk of retaining too many objects |
| JVM | Live heap, allocation rate, GC pauses | Cost of L1/snapshots/lazy materialization |
| API | p50/p95/p99, error rate | User-facing impact |
| Spring Cache | Hits/misses per `cacheName`/provider | Method-level caching |
| Redis/Caffeine | Hits/misses/evictions/timeouts | Application caching, distinct from L1 |
| Consistency | Entity version mismatches, stale responses | Data correctness |

Hibernate statistics are `SessionFactory`-wide and not inherently scoped per HTTP request. Use per-transaction tracing/spans and SQL instrumentation for exact attribution.

### 20.2. "Fewer SQL queries" can have many causes

```text
SQL drops due to:
  - L1 entity identity reuse inside context?
  - L2 cache hit across sessions?
  - Query-result cache hit?
  - Spring @Cacheable skipping method?
  - JDBC batching / query rewrite?
  - Requests stopped before origin by HTTP cache/CDN?
```

Isolate the true cause before tweaking TTLs, enabling L2, or concluding ORM L1 isn't helping.

### 20.3. Do not judge by log totals when N+1 is present

An endpoint may `find(Product)` once yet load lazy categories for 100 entities, firing 100 extra SQL statements. An identity map hit on one product does not eliminate the **N+1 query problem**.

To diagnose, measure:

- SQL statements per endpoint, not just entity loads.
- Query breakdown: primary-key loads, lazy associations, searches, counts, batches.
- Fetch plans, pagination, and count of materialized entities.
- Timing of SQL: inside service transactions vs. during JSON serialization (OSIV).

## 21. Memory Pressure: ORM L1 Differs from Caffeine/Redis in Capacity

Suppose a job loads 100,000 managed entities, each object graph + snapshot + wrapper averaging 2 KiB (**hypothetical**, not measured):

```text
100,000 × 2 KiB ≈ 195.3 MiB
```

That estimates managed state alone, **excluding** JDBC result sets, temporary DTOs, query buffers, application objects, thread stacks, and GC headroom.

### 21.1. What bloats a persistence context?

- Long-lived transactions or OSIV retaining entity references.
- Fetching overly deep entity graphs or huge collections.
- Batch jobs loading all entities into one context before flushing.
- Loading entities instead of DTO/scalar projections when only a few fields are needed.
- Abusing an extended context as a "catch-all cache."
- Holding Java references in service collections so GC cannot reclaim them even after `clear`.

### 21.2. How to reduce footprint

1. **Keep transactions short and business-scoped**; never span multiple API requests in one `EntityManager`.
2. For read-only listings, prefer DTO/scalar projections when entities don't need mutation.
3. Use pagination, keyset pagination, or streaming with proper context cleanup.
4. For batch writes, flush/clear in chunks and split transactions appropriately.
5. Avoid fetching entire object graphs when an endpoint needs 3 fields.
6. Profile heap, Hibernate statistics, and SQL query counts before and after changes.

### 21.3. Never try to fix L1 memory with Redis TTL

`RedisCacheManager` can set a 30-second TTL on DTO caches, yet an `EntityManager` holding 100,000 objects inside a batch job retains them until detached/cleared/closed. Those mechanisms operate at **completely different scopes**.

## 22. True Query Caching: When to Consider It

Suppose an endpoint runs:

```sql
SELECT id, name
FROM product
WHERE category = ?
ORDER BY popularity DESC
LIMIT 20
```

When many requests repeat the same category, sort, filters, page, locale, and policy, consider:

- Hibernate query cache if providers/invalidations fit;
- Spring `@Cacheable` over DTO result lists;
- Redis caching for cross-JVM shared query results;
- HTTP/CDN caching for public resources with `ETag`/`Last-Modified` and proper `Vary`.

**Never rely on ORM L1 to cache query lists across requests.**

### 22.1. Cache keys must include every query variable

```text
productSearch:v3:
tenantA:
category=DESK:
sort=popularity_desc:
page=1:
size=20:
locale=vi
```

This is a logical description; production code needs canonicalization, escaping, length limits, and permission/currency/schema separation whenever outputs depend on them. Query caches easily suffer **high key cardinality** if every search query is unique.

### 22.2. Invalidating query caches is harder than L1 identity

Updating P42's name, price, or category can affect:

- Query `category=DESK`;
- Query `price <= 300000`;
- Query `sort=popularity`;
- Full-text searches matching P42;
- Counts and pagination across multiple pages.

Evicting `Product P42` in L1 or L2 **is not enough** to update every query-result cache containing P42 or shifted by P42's position.

Options: short TTLs, dependency tracking, versioned datasets, namespace generations, bounded coarse invalidation, or skipping caching for ultra-volatile queries.

### 22.3. Choosing not to cache is also valid

When queries have high cardinality, low hit rates, complex invalidation, or strict freshness needs, caching may hurt. Optimize DB indexes, query plans, pagination, precomputation, or read models before adding a cache tier.

## 23. Stale L1, Stale Redis, and Version Guards

An illustrative timeline:

```text
t1: Transaction A manages P42 v7 in L1
t2: Transaction B writes P42 v8 to DB → COMMIT
t3: Redis/Caffeine invalidation event fires
t4: Transaction A calls find(P42) → may still return v7
t5: Transaction A maps v7 to a DTO and writes it back to Redis
```

Stale data does not only live in Redis; loaders pulling from an **old persistence context** can also re-insert stale values.

### 23.1. Why one-shot invalidation is not enough

```mermaid
sequenceDiagram
    participant A as Long transaction A
    participant DB as Database
    participant C as Redis result cache
    participant B as Writer transaction B
    A->>DB: Load P42 v7 into L1
    B->>DB: Update P42 v8 and COMMIT
    B->>C: Evict P42
    A->>A: Reuse managed P42 v7
    A->>C: Cache put v7 after eviction
    Note over C: Stale value resurrected
```

A cache adapter can use a **monotonic `sourceVersion` guard**, generation token, or compare-and-set to reject v7 once minVersion v8 is known. However:

- If the cache has never seen v8 or minVersion, a guard tracking only "highest accepted value" may not block v7 arriving before v8.
- A Redis version guard does not refresh `EntityManager` A.
- Strong consistency may require reading the authoritative source / read-your-writes logic.

### 23.2. Why does L1 not emit cross-context invalidation events?

Two `EntityManager`s are two distinct unit-of-work contexts. Transaction B committing does not mutate managed Java objects inside Transaction A, even with DB notifications or Hibernate L2 invalidation. Attempting to "broadcast refresh to every open EM" violates JPA semantics and is operationally brittle.

A better solution is **keeping contexts short-lived**, using clean transaction boundaries, and never carrying stale snapshots into decisions needing fresh data.

### 23.3. Sensitive data needs explicit contracts

For permissions, checkout prices, quotas, and inventory, never rely on long-lived managed entities or unvalidated cached DTOs when current state is required. Verify at the authoritative origin/transaction or consistent policy version.

## 24. Test Matrix to Avoid Confusing Cache Mechanisms

| Experiment | How to run | Expected observation |
| --- | --- | --- |
| Basic L1 | `find(P42)` twice in same context | Same object; second usually skips extra SELECT |
| Fresh context | `clear` or another transaction/context | Different Java instance, may hit SQL/L2 |
| Repeated JPQL | Run identical JPQL twice, query cache off | May run two SQL queries; matching IDs share managed instances |
| DTO projection | Repeat `select new DTO(...)` | Not identity-mapped as managed entities |
| Lazy association | `getCategory().getName()` after `find` | May trigger extra SQL |
| Dirty checking | `find` then `setName` | L1 returns new state before flush/commit |
| Flush | `flush` prior to commit | SQL executes, though transaction isn't committed yet |
| Rollback | Flush then roll back transaction | DB must not retain committed state |
| JPQL bulk update | Load managed then `executeUpdate` | Managed object may stay stale |
| `clear` post-bulk | Clear then `find` again | Context loads fresh instance/state (per DB isolation) |
| `refresh` managed | `refresh(p)` after external edit | Reloads per origin/isolation; may overwrite local edits |
| Detach | `detach(p)` then mutate `p` | No longer dirty-checked by old context |
| OSIV off | Return entity then access lazy field outside tx | May throw `LazyInitializationException` |
| OSIV on | Serialize lazy field at end of request | May fire SQL outside service tx; do not treat as optimization |
| Self-invocation | Call `@Transactional` method in same bean | May bypass proxy, changing expected context |
| `REQUIRES_NEW` | Inner transaction updates same ID | Outer context may keep stale managed state |
| L2 off/on | Two contexts read P42 | Measure SQL difference per L2 config/provider |
| Spring Cache hit | `@Cacheable` on DTO service | Method/repository skipped on hit |
| Redis invalidation | Evict Redis while tx A keeps L1 | A's L1 can still return v7 |
| High-volume batch | Load 100,000 entities in one context | Heap/GC climbs; test chunked flush/clear |
| Async | Pass managed entity to another thread | Do not share context; pass DTO/ID |
| Multi-tenant | Two tenants with same business ID | Entity/cache routing and auth stay isolated |

**Tests should isolate each layer.** Never turn on Hibernate L2, query cache, Spring `@Cacheable`, and CDN at once, observe fewer SQL calls, and claim "L1 works."

### 24.1. Transaction conditions in tests

Every test must specify:

- Is the method called through a Spring proxy?
- Where does the persistence context open and who closes it?
- Is OSIV enabled or disabled?
- Does `@Transactional` on the test method create a wider scope than production?
- What are the flush mode, DB isolation, and provider version?
- Are Hibernate L2/query caches enabled?

`@DataJpaTest` wraps each test method in one transaction; if production lacks an outer transaction spanning two repository calls, the test **proves L1 inside the test scope** without proving production shares that context.

### 24.2. Comparing SQL before and after `clear`

Seed data, `flush`, `clear`, and measure:

```text
find(P42) #1 → typically runs SELECT
find(P42) #2 → typically avoids extra SELECT
clear()
find(P42) #3 → typically reloads (or hits L2 if enabled)
```

If call #3 shows no SQL, do not immediately assume `clear` failed; Hibernate L2 may have served it, or test measurement timing may be off. Check both Java references and L2 statistics.

## 25. Runbook: "Hibernate Still Runs SQL Even Though I Thought It Was Cached"

**Step 1 — Identify the read API.** Is it `entityManager.find`/`repository.findById`, or JPQL/Criteria/native SQL? Only identity `find` follows the simple L1 lookup path.

**Step 2 — Check context scope.** Do both operations share one `EntityManager`/persistence context? Inspect Spring transactions, propagation, and OSIV.

**Step 3 — Check lazy loads.** Did SQL come from the primary-key lookup or subsequent `getCategory()`/collections? N+1s often masquerade as `find` bypassing L1.

**Step 4 — Check clear/detach/refresh.** Did batch code, `@Modifying(clearAutomatically=true)`, or context closure discard managed entities?

**Step 5 — Check L2/query cache/Spring Cache.** Which layer eliminated SQL? Enable stats on the right component and test per provider.

**Step 6 — Check freshness/refresh.** If the Java object is stale while DB updated, did bulk DML or another transaction commit? Never "fix" by widening context lifetimes.

**Step 7 — Measure memory and transaction duration.** Saving a few queries in L1 while holding 50,000 managed entities worsens heap/GC and lock durations.

**Step 8 — Check business correctness.** Are entity versions, tenants, and permissions accurate? Fast stale responses are still bugs.

## 26. Runbook: "Cache Reports Hits Yet API Returns Stale Data"

Triage immediately:

| Question | If "yes" | Mitigation |
| --- | --- | --- |
| Entity already managed in L1? | Repeated `find` skips DB | Narrow scope, refresh deliberately, review isolation |
| Recent bulk JPQL DML? | Context may hold stale state | Flush/clear/refresh, handle versions |
| OSIV keeping `EntityManager` open until render? | Snapshot can linger to end of request | Map DTOs inside service, consider disabling OSIV |
| Hibernate L2 enabled? | Cross-session cache stale per provider | Review invalidation strategy and region stats |
| Spring Cache on Caffeine/Redis? | DTO cached, method skipped | Check keys, TTL, invalidation, `sourceVersion` |
| Slow loader finished after evict? | Can repopulate stale version | Version/generation guards, outbox, bounded loads |
| Inside DB snapshot transaction? | SQL itself sees older snapshot | Review transaction isolation / read-your-writes |
| Caller belongs to another tenant/role? | Wrong key/query scope | Enforce authorization and tenant-aware routing |

**Never treat `entityManager.clear()` as "invalidate the whole application."** It affects only the current context, leaving Redis, other JVMs' Caffeine caches, and open DB snapshots untouched.

## 27. Lab Exercise: Measuring L1 Separately from Query Caching

### 27.1. Scenario

A `GET /products/{id}` service has two capabilities:

1. Return a product by ID.
2. Return a paginated, sorted list of products by category.

The service uses Spring Data JPA/Hibernate, optionally adding `@Cacheable` on a DTO query service. Learners must verify which mechanism actually prevents SQL.

### 27.2. Steps

1. Use H2/test DB and a `Product` entity with `@Id` and `@Version`.
2. Set `spring.jpa.open-in-view=false` for clear scope observation.
3. Seed three products, `flush`, and `clear`.
4. Inside one `@Transactional`, call `find(P42)` twice; compare references and SQL count.
5. Run JPQL `where price > :min` twice; compare identities and SQL count.
6. Call `clear` then `find(P42)` again; explain why the reference changes.
7. In a new transaction, edit name via the managed object and inspect dirty checking/flush.
8. Load P42 then run bulk `update Product`; prove managed state remains stale.
9. `refresh` or `clear` and re-read; compare values/versions and discuss isolation.
10. Deliberately toggle Hibernate L2 in an isolated test; do not mix with L1 metrics.
11. Add Spring `@Cacheable` for immutable DTOs, testing Caffeine/Redis separately; observe whether the repository is skipped on method cache hits.
12. Simulate DB commit v8 plus invalidation while transaction A holds v7; explain stale protection when writing DTOs to Redis.
13. Run a 20,000-row batch with and without chunked flush/clear in tests; compare memory/GC and transaction durations.
14. Write a report separating *identity reuse*, *query-result reuse*, *application cache hits*, *SQL saved*, and *stale responses*.

### 27.3. Results table

| Scenario | SQL count / delta | Same reference? | Source version | Notes |
| --- | ---: | --- | --- | --- |
| First `find` P42 | Measure | N/A | v7 | Initially absent from L1 |
| Second `find` P42 | Measure | Yes | v7 | L1 identity reuse |
| Repeated JPQL | Measure | Entities may match | v7 | Query may still run SQL |
| After `clear` | Measure | No | Per isolation | L1 detached |
| Bulk DML before `refresh` | Measure | Yes | May be stale | L1 ignores bulk DML |
| After `refresh` | Measure | Yes | Per DB/isolation | Deliberate reload |
| Spring Cache DTO hit | Potentially zero repo calls | DTO != managed entity | Per cache policy | Application-tier cache |

Never fill in "SQL = 1" from memory; capture logs/statistics from actual test runs. Exclude setup SQL, tracing probes, and unrelated operations when measuring.

### 27.4. Acceptance criteria

- Explain which persistence context each snippet uses and who closes it.
- Correctly predict `same instance` before and after `clear`.
- Never call repeated JPQL a first-level query result cache.
- Recognize SQL can fire during lazy loading or flushing, not just `find`.
- Never leave L1 stale after bulk DML without proper refresh/clear.
- Never enable OSIV merely to mask DTO mapping mistakes.
- Control noise when measuring Hibernate statistics.
- Report heap/GC, SQL/load time, origin QPS, and consistency together.
- Never share `EntityManager` across threads or JVMs.
- When caching DTOs with Spring Cache, specify scoped keys, TTLs, and invalidation.

## 28. Common Mistakes

**Mistake 1: "L1 is a JVM-wide cache."** L1 belongs to a single persistence context, not shared across arbitrary transactions/requests.

**Mistake 2: "L1 remembers every JPQL query's result."** It manages entity identity; query-result caching is a separate mechanism.

**Mistake 3: "Two queries returning the same Java object mean the second ran no SQL."** Hibernate can execute SQL and hydrate from the identity map.

**Mistake 4: "`EntityManager.find` always runs a `SELECT`."** If the entity is already managed, lookup usually skips SQL; L2 and proxies also alter behavior.

**Mistake 5: "`@Transactional` always equals one HTTP request."** OSIV, propagation, and extended contexts can alter boundaries.

**Mistake 6: "`@Transactional(readOnly=true)` enforces write authorization."** It is a provider-dependent hint/transaction policy, not an ACL.

**Mistake 7: "OSIV keeps every entity fresh."** It merely extends context life; managed state can still go stale.

**Mistake 8: "Enabling OSIV fixes N+1."** It just postpones lazy queries until rendering rather than cutting SQL count.

**Mistake 9: "Self-invoked `@Transactional` methods always open a transaction."** Standard Spring proxy mode skips advice on internal calls.

**Mistake 10: "Mutating a managed entity means the DB committed."** Dirty state before flush/commit exists only in the unit of work.

**Mistake 11: "`flush` equals `commit`."** Flush emits SQL, yet the transaction can still roll back.

**Mistake 12: "Bulk JPQL updates automatically refresh managed Java entities."** Bulk DML bypasses L1 sync with existing managed objects.

**Mistake 13: "`clear` removes only Product P42."** `clear` detaches every managed entity in the context.

**Mistake 14: "`clear` deletes DB rows or undoes SQL."** It affects only the persistence context.

**Mistake 15: "`refresh` always sees the globally newest version."** DB isolation, snapshots, and origin semantics still apply.

**Mistake 16: "`detach` keeps Java objects synced with the DB."** Detached objects are no longer updated or dirty-checked by the ORM.

**Mistake 17: "Hibernate `@Version` validates versions on every L1 read."** Versioning detects write conflicts, not automatic TTL/GET validation.

**Mistake 18: "L1 has Caffeine-style `maximumSize`."** No built-in entry quota exists; manage scope and flush/clear manually.

**Mistake 19: "Streaming entity queries guarantee O(1) memory."** Persistence contexts can still accumulate managed entities.

**Mistake 20: "`EntityManager` is thread-safe across `@Async` tasks."** Native `EntityManager`/persistence contexts must not be shared concurrently.

**Mistake 21: "Redis invalidation evicts P42 managed inside Transaction A."** No; A's L1 lives independently.

**Mistake 22: "Enabling L2 fixes stale reads in L1."** An L1 hit does not check L2 for newer versions.

**Mistake 23: "Caching JPA entities directly in Redis is like caching DTOs."** Proxies, lazy state, serialization, mutability, and tenant/version/lifecycle mismatches cause bugs.

**Mistake 24: "Fewer SQL calls guarantees a fast, correct API."** Check latency, origin load, heap/GC, freshness, and access control too.

## 29. Self-Check Questions

**Q1.** How does a persistence context differ from a Spring Cache region?

*Hint:* A persistence context manages entity identity/unit of work; Spring regions cache app-defined key/value pairs in providers like Caffeine or Redis.

**Q2.** What behavior do two `entityManager.find(Product.class,"P42")` calls in one context typically exhibit?

*Hint:* Usually the exact same managed instance; the second skips an extra by-ID SELECT.

**Q3.** If two JPQL `where name=:name` queries return the same `P42` object, does that prove the query was cached?

*Hint:* No; SQL may execute twice while hydrating into the same managed instance.

**Q4.** Do DTO projections become managed entities in L1 like `Product`?

*Hint:* No; DTOs lack JPA entity identity management.

**Q5.** Why can `getCategory().getName()` emit SQL even after `find(Product)` hit L1?

*Hint:* The lazy association may still be uninitialized.

**Q6.** If `flush()` ran SQL, is the transaction definitely committed?

*Hint:* Not yet; flush and commit are distinct steps.

**Q7.** A managed entity has `setName("v8")` applied and `find` returns v8; does that prove the DB committed v8?

*Hint:* No; in-unit-of-work object state changed prior to DB commit.

**Q8.** Why can a JPQL bulk update leave managed entities stale?

*Hint:* Bulk DML goes straight to the DB without updating already-managed Java objects.

**Q9.** After a bulk update, how does `refresh(p)` differ from `clear()`?

*Hint:* `refresh` reloads one managed entity; `clear` detaches the entire context so later `find` calls create new instances.

**Q10.** Why must you `flush` before `clear` in a batch entity-update loop?

*Hint:* To avoid discarding pending changes not yet synchronized to SQL.

**Q11.** What is the effect of `spring.jpa.open-in-view=false`?

*Hint:* Stops holding the `EntityManager` open across web view rendering/request completion; forces DTO mapping/fetching before scope closes.

**Q12.** With OSIV enabled, do two service calls in one HTTP request necessarily share one DB transaction?

*Hint:* No; persistence context lifetime can span beyond individual transactions.

**Q13.** What happens when a `@Transactional` method is self-invoked via `this` on the same bean?

*Hint:* Proxy advice is bypassed, breaking expected transaction scoping.

**Q14.** Why should you never use a singleton native `EntityManager` as an application cache?

*Hint:* Not thread-safe, stale data, memory leaks, and broken lifecycle/transaction semantics.

**Q15.** How do Hibernate L2 and query-result caches differ in what they store?

*Hint:* L2 stores entity/collection entries; query cache stores result metadata/sets per query and parameters.

**Q16.** How does a Spring `@Cacheable` hit affect JPA loading?

*Hint:* The method body is skipped, so that request never enters ORM `find`/query execution.

**Q17.** Why is caching a managed `Product` directly in Redis dangerous?

*Hint:* Proxies/lazy state, serialization issues, mutable graphs, and stale/version/tenant scope bugs.

**Q18.** DB committed v8 and Redis was evicted, yet Transaction A still holds P42 v7. How can A repopulate Redis with stale data?

*Hint:* L1 reuses v7; Redis invalidation does not refresh context A.

**Q19.** Does `entityManager.clear()` force a `REPEATABLE READ` transaction to see another transaction's newly committed write?

*Hint:* No; DB snapshot isolation can continue restricting visibility.

**Q20.** A job loading 100,000 entities hits OOM; does raising Redis TTL solve ORM L1 bloat?

*Hint:* No; reduce persistence context scope/managed objects via chunked flush/clear or projections.

**Q21.** What should you measure to distinguish L1 hits from L2 hits?

*Hint:* Java object identity inside one context vs. SQL prepared counts and Hibernate L2 stats across two separate contexts.

**Q22.** What trace signature shows SQL firing at the serialization layer due to OSIV rather than `repository.find`?

*Hint:* Lazy queries firing during JSON rendering after the service transaction has already finished.

## Key Takeaways

**The ORM first-level cache is a persistence context / identity map bound to one `EntityManager` or Hibernate `Session`, not a shared query-result cache.** Within one context, `find` on the same entity type and primary key typically returns **the exact same managed object**, avoiding redundant by-ID loads. Yet **JPQL/Criteria/native SQL can still hit the DB**, lazy associations can still fire SQL, and DTO projections are not entity-managed.

**Scope governs both L1's usefulness and its hazards.** Spring `@Transactional`, OSIV, propagation, extended contexts, and proxy self-invocation dictate real lifetimes. Mutated managed entities expose dirty state **before commit**; `flush` is not `commit`; **bulk DML can make L1 stale**; and `clear`/`detach`/`refresh` behave differently. L1 **lacks Caffeine-style TTL/LRU** and cannot be shared safely across threads, requests, or JVMs. For large batches, bound contexts/snapshots and measure heap/GC.

In **DATA_CACHING**, never mistake ORM L1 for **Hibernate L2**, **query-result caching**, or **Spring Cache/Caffeine/Redis**. Each layer has its own keys, scopes, and invalidation rules; Redis eviction does not purge managed entities, and stale contexts can repopulate stale cache entries. Measure SQL counts, entity identity, transaction duration, origin QPS, p95/p99, memory, and **`sourceVersion`/freshness**; caching only wins when it cuts redundant work **while preserving accurate data**.
