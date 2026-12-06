# Verifying Caching Through Results and Actual Query Counts in JPA

When an application uses **Jakarta Persistence (JPA)**, turning on caching or seeing a `@Cacheable` annotation is insufficient to claim the system reduced database queries. A sound verification test must answer **two questions simultaneously**:

1. **Are the results accurate?** Do returned entities, field values, and record counts reflect business contracts and committed changes?
2. **What queries actually ran?** How many SQL statements were truly sent to JDBC/the database, how many cache hits/misses occurred, which queries were avoided, and which still executed?

If you verify only response accuracy, caching may **not be doing anything at all**. If you verify only that SQL counts dropped, caching may be **serving stale data or crossing user scopes**. Thus, test both **correctness** and **observable cache behavior** in a repeatable environment.

This lesson belongs to the **Caching** chapter of the **Data Persistence Relational Access ORM JPA** topic, focusing on **verifying caching through results and actual query counts**. Examples use Java 17+, `jakarta.persistence`, JUnit 5, and Hibernate 6 where measurement tooling is needed, clearly noting what is standard JPA versus provider-dependent.

**Main takeaway:** *Caching is only verified when you establish clear fixtures and measurement boundaries, assert accurate returned data, and observe SQL counts and cache counters at the right scope.*

---

## 1. Three Mechanisms Often Lumped Together as "Cache"

In JPA, not every avoided SQL query comes from the same kind of cache.

~~~text
Application / service
         |
         v
   EntityManager
         |
         v
   Persistence context
   First-level cache (L1)
         |
         | if no matching managed entity exists yet
         v
   Shared second-level cache (L2)
         |
         | miss / bypass / invalidated
         v
       Database

A JPQL query may pass through a separate query cache
mechanism to reuse result lists or data
stored according to provider rules.
~~~

### 1.1. First-Level Cache (L1)

L1 is the **persistence context's identity map**. Once an entity is managed in the context, calling `em.find(Entity.class, id)` again typically returns **that exact managed Java instance** without an extra SELECT.

~~~java
InventoryItem first =
    em.find(InventoryItem.class, id);

InventoryItem second =
    em.find(InventoryItem.class, id);

assertSame(first, second);
~~~

What is proven here is **identity and context scope**. Never infer from this that L2 or the query cache is working.

### 1.2. Second-Level Cache (L2)

L2 is typically a **shared cache across persistence contexts** of the same provider/factory, if supported and configured. It can avoid database queries even when a fresh EntityManager does not yet manage that entity.

~~~text
EntityManager A                 EntityManager B
      |                               |
 L1 context A                    L1 context B
      |                               |
      +---------------+---------------+
                      |
                      v
                 L2 cache region
                      |
                      v
                   Database
~~~

Two EntityManagers **do not share the same managed instance** just because of an L2 hit. An L2 hit reconstructs/returns entity data for the new context per provider, while object identity stays managed separately within each L1.

### 1.3. Query Cache

Query caching stores or reuses **results of a query** by query/parameters and provider invalidation rules. In Hibernate, a JPQL query **is not automatically cached** merely because the underlying entity has L2 caching.

Hibernate-specific example:

~~~java
List<InventoryItem> items = em.createQuery(
    """
    SELECT i
    FROM InventoryItem i
    WHERE i.quantity >= :min
    ORDER BY i.id
    """,
    InventoryItem.class
)
.setParameter("min", 10)
.setHint("org.hibernate.cacheable", true)
.getResultList();
~~~

Query caching also needs **to be enabled and backed by a suitable cache backend**. A lone hint is not proof that query result caching is operating.

### 1.4. Comparison Table

| Mechanism | Scope | Auto-Caches All JPQL Queries? | Key Verification Method |
| --- | --- | --- | --- |
| L1 | One persistence context | No | `assertSame`, `em.contains`, SQL delta in same context |
| L2 | Shared across contexts per provider | No | Two fresh EMs, L2 hit/miss, entity-load SQL delta |
| Query cache | Per provider/query key | Only configured, eligible queries | Query miss/hit and SQL SELECT count |
| Application cache | Service tier outside JPA | Per custom design | Keys, TTL/invalidation, permissions, and source of truth |

**Never use one generic "cache hit" metric to conclude L1, L2, and query cache are all healthy.**

---

## 2. Verification Goals: Accurate Data and Avoided Queries

A meaningful test should contain **two assertion groups**.

**Group A — Results:**

- Exact entity ID, SKU, quantity, version.
- Same context returns the same managed instance.
- Two contexts return independent Java objects.
- After update/commit, a fresh context sees data matching transaction isolation and cache strategy.
- Never accidentally return another tenant/user's data.
- No missing rows or wrong sort order on filtered queries.

**Group B — Behavior:**

- How many SELECTs does the first load of an ID need on L1/L2 miss?
- Does a second load in the same context emit a new SELECT?
- Does the first load in a fresh EM with warm L2 avoid a SELECT?
- Does a JPQL query keep running SQL when query caching is off?
- With query caching on, does repeating the exact query produce a query cache hit?
- After updates, are cached results invalidated/refreshed properly?
- With LAZY collections, do SELECT counts scale with parent count (N+1)?

Hypothetical expectation table **assuming a simple entity, no eager associations, and an isolated test environment**:

| Trial | Required Result Accuracy | Observable Expectation |
| --- | --- | --- |
| First `find(id)`, cold cache | Exact row | DB SELECT runs without cache hit |
| Second `find(id)`, same EM | Same instance | No extra entity-by-ID SELECT |
| `find(id)` from another EM, L2 on/warm | Accurate data, different object | Potential L2 hit, no SELECT needed |
| `find(id)` from another EM, L2 off | Accurate data, different object | Usually emits SELECT |
| Filtered JPQL without query cache | Accurate result set | Query can run SQL each time |
| Filtered JPQL with warm query cache | Accurate result set | Query-cache hit; actual SELECTs depend on state/config |
| Update then check in fresh context | New value | No stale data from faulty cache |

Words like **"usually," "may," "expectation"** matter here: exact SQL counts depend on provider, cache backend, dialect, mappings, flush mode, and test fixtures. Never force one universal constant onto every JPA implementation.

## 3. Sample Entity and Test Data

Use a small entity with no EAGER associations to isolate cache behavior from N+1/lazy loading.

~~~java
package com.example.inventory.domain;

import jakarta.persistence.Cacheable;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_items")
@Cacheable
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 80)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Version
    @Column(nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public InventoryItem(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public Long getVersion() {
        return version;
    }

    public void changeQuantity(int newValue) {
        if (newValue < 0) {
            throw new IllegalArgumentException(
                "Quantity cannot be negative"
            );
        }
        this.quantity = newValue;
    }
}
~~~

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE inventory_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    quantity INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_inventory_nonnegative
        CHECK (quantity >= 0)
);
~~~

Points to understand:

- `@Cacheable` is JPA metadata for shared-cache eligibility; **it does not install a cache provider/backend by itself**.
- `@Version` checks optimistic concurrency; it does not auto-sync L1 contexts holding stale entities.
- Having no `@ManyToOne`/`@OneToMany` keeps entity-by-ID tests cleanly isolated.
- `GenerationType.IDENTITY` can force early INSERTs; **never include fixture SQL inside measurement SELECT counts**.

### 3.1. Fixtures Must Commit Before Measuring

~~~java
private static Long createFixture(
        EntityManagerFactory emf,
        int quantity) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        InventoryItem item = new InventoryItem(
            "SKU-" + java.util.UUID.randomUUID(),
            quantity
        );

        em.persist(item);
        em.flush();

        Long id = item.getId();

        em.getTransaction().commit();

        return id;
    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
~~~

This helper suits **application-managed RESOURCE_LOCAL EntityManagers**. With Spring/JTA, transactions are managed by the framework/container, so use a matching fixture helper.

Never reuse the fixture's EntityManager to measure a cold-cache read, because the persistence context that created the fixture already holds a managed instance of that entity.

### 3.2. Expected Values Must Be Explicit

Suppose the fixture creates:

~~~text
id       = runtime-generated ID
sku      = unique SKU
quantity = 10
version  = provider-managed value
~~~

Tests should assert at least ID and quantity, plus SKU/version where appropriate. Do not assert merely `result != null`: a stale cache can still return a non-null object.

---

## 4. What Counts as an "Actual Query"?

Many counters exist, and they **do not measure the same unit**.

| Metric | What Does It Measure? | Definitely Database SELECT Count? |
| --- | --- | --- |
| Calls to `repository.findById` | Java method invocations | **No** |
| `EntityManager.find` count | API call count | **No** |
| Hibernate `getPrepareStatementCount()` | JDBC prepared statements prepared by Hibernate | **No**, includes DML and other commands |
| Hibernate entity load/fetch counts | Entity materialization/fetch events | **No** |
| L2 hit/miss/put | Shared cache interactions | **No** |
| Query-cache hit/miss/put | Query cache interactions | **No** |
| SQL logs | SQL emitted by ORM via logging | Closer, though prepared vs. executed must be checked |
| JDBC proxy/statement listener | SQL execute calls at the JDBC boundary | Can count accurately by type when configured properly |
| Database query statistics | Statements observed by the database | May mix external sources; requires isolation |
| Application timing | Use-case latency | Not SQL count |

If a test must prove **"the second call sent zero SELECTs to the database,"** use instrumentation close to the **JDBC execute boundary** or a verified SQL observer rather than counting repository invocations.

### 4.1. Hibernate Statistics Is Very Useful When Read Correctly

Hibernate exposes `org.hibernate.stat.Statistics` with counters:

~~~java
SessionFactory sf =
    emf.unwrap(org.hibernate.SessionFactory.class);

Statistics stats =
    sf.getStatistics();

stats.setStatisticsEnabled(true);
stats.clear();

long statements = stats.getPrepareStatementCount();
long l2Hits = stats.getSecondLevelCacheHitCount();
long l2Misses = stats.getSecondLevelCacheMissCount();
long l2Puts = stats.getSecondLevelCachePutCount();
long queryHits = stats.getQueryCacheHitCount();
long queryMisses = stats.getQueryCacheMissCount();
long queryPuts = stats.getQueryCachePutCount();
~~~

Required imports:

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
~~~

This is a **Hibernate-specific API**, not a mandatory part of Jakarta Persistence.

### 4.2. Prepared-Statement Count Is Not SELECT Count

If a test executes:

~~~java
em.persist(item);
em.flush();
em.find(InventoryItem.class, id);
~~~

the prepared-statement counter may include INSERT, SELECT, UPDATE, sequence commands, or other SQL.

For entity cache tests:

1. Create fixtures first.
2. Commit fixtures and close context.
3. Evict/warm caches per scenario.
4. Reset counters after setup.
5. Execute only the read operation under measurement.
6. Distinguish SELECT statements from total prepared statements.

In a **simple entity read scenario producing no DML**, the `getPrepareStatementCount()` delta is a useful proxy for JDBC commands, yet should not be called an "exact SELECT count" in all contexts.

### 4.3. Counters Are Scoped to SessionFactory

`Statistics` typically aggregates across an entire `SessionFactory`. If tests run concurrently or background jobs share the factory, counters get polluted.

Thus tests using `stats.clear()` and checking deltas must:

- Run isolated or use a dedicated factory per class/test.
- Avoid concurrent requests sharing the factory during the measurement window.
- Keep warm-up/migrations/fixtures outside the measured window.
- Read counters immediately after the verified action.
- Document Hibernate/provider versions and cache config.

Never call `stats.clear()` arbitrarily in production: it is deliberate instrumentation.

---

## 5. L1 Test: Second Call Inside the Same EntityManager

This is the foundational experiment and should run first because **it requires neither L2 nor query caching**.

~~~java
@Test
void samePersistenceContextReusesManagedInstance() {
    Long id = createFixture(emf, 10);

    EntityManager em = emf.createEntityManager();

    try {
        InventoryItem first =
            em.find(InventoryItem.class, id);

        InventoryItem second =
            em.find(InventoryItem.class, id);

        assertNotNull(first);
        assertSame(first, second);
        assertTrue(em.contains(first));

        assertEquals(10, first.getQuantity());
        assertEquals(id, second.getId());

    } finally {
        em.close();
    }
}
~~~

**Correctness proof:** two `find` calls for the same ID return objects with accurate values, and object identity is identical.

**Behavioral proof:** if a SQL observer wraps **the second `find`**, no new entity-by-ID SELECT should appear merely from that `find` call (assuming the entity is validly managed without flushes or secondary queries).

### 5.1. Do Not Confuse Same Java Reference with an L2 Hit

`assertSame(first, second)` verifies **L1** identity, not a shared-cache hit. Even with L2 completely off, this test still passes.

### 5.2. Place Measurements Accurately

~~~java
InventoryItem first = em.find(InventoryItem.class, id);

// Baseline starts after the initial load.
long before = stats.getPrepareStatementCount();

InventoryItem second = em.find(InventoryItem.class, id);

long delta =
    stats.getPrepareStatementCount() - before;

assertSame(first, second);
assertEquals(0L, delta);
~~~

Asserting delta 0 is valid when:

- Hibernate Statistics is enabled.
- The test is isolated.
- No other SQL side effects occur in the measurement window.
- The entity is already managed.
- The second `find` does not force extra work per spec or provider.

This tests behavior of a specific stack, not an absolute portable assertion across all JPA providers.

## 6. Testing clear(): L1 No Longer Retains the Entity

~~~java
@Test
void clearDetachesAndSubsequentFindReturnsAnotherInstance() {
    Long id = createFixture(emf, 10);

    EntityManager em = emf.createEntityManager();

    try {
        InventoryItem before =
            em.find(InventoryItem.class, id);

        assertTrue(em.contains(before));

        em.clear();

        assertFalse(em.contains(before));

        InventoryItem after =
            em.find(InventoryItem.class, id);

        assertNotSame(before, after);
        assertTrue(em.contains(after));
        assertEquals(10, after.getQuantity());

    } finally {
        em.close();
    }
}
~~~

Takeaways:

- `clear()` makes the context forget the old managed instance.
- The old object still exists in Java, now detached.
- `find()` after clear creates/obtains a new managed instance.
- **You cannot conclude a SQL SELECT will run solely from `clear`**, because L2 may be warm and serve data to the next `find`.

### 6.1. Why Is clear Not Enough to Create a "Cold Cache"?

L1 was cleared, yet L2 is not necessarily evicted.

~~~text
Before clear:
  L1 holds Item#101
  L2 may hold Item#101

After clear:
  L1 no longer holds Item#101
  L2 may STILL hold Item#101

Next find:
  L1 miss -> L2 hit -> no SELECT
~~~

To verify a DB SELECT after `clear`, **isolate or evict L2** in the test setup.

## 7. Testing Two EntityManagers: No Shared L1

~~~java
@Test
void twoEntityManagersHaveIndependentManagedInstances() {
    Long id = createFixture(emf, 10);

    EntityManager em1 = emf.createEntityManager();
    EntityManager em2 = emf.createEntityManager();

    try {
        InventoryItem first =
            em1.find(InventoryItem.class, id);

        InventoryItem second =
            em2.find(InventoryItem.class, id);

        assertNotSame(first, second);
        assertTrue(em1.contains(first));
        assertTrue(em2.contains(second));
        assertFalse(em1.contains(second));
        assertFalse(em2.contains(first));

        assertEquals(first.getId(), second.getId());
        assertEquals(first.getQuantity(), second.getQuantity());

    } finally {
        em2.close();
        em1.close();
    }
}
~~~

This proves **L1 scope** via object identity. If `em2` emits no SQL, that may be an **L2 hit**, not two contexts sharing one managed object.

### 7.1. Visual Distinction Table

| Observation | Likely Cause |
| --- | --- |
| `first == second` in one context | L1 identity map |
| `first != second` across two contexts | Two independent L1 contexts |
| Fresh context emits no SELECT | L2 hit or other cache/driver behavior |
| Query runs SQL yet returns already-managed object | Query execution and L1 identity coexisting |
| Second query run emits no SELECT | Query cache may be involved if configured |

---

## 8. Enabling and Verifying L2 in Hibernate

Jakarta Persistence `@Cacheable` declares the entity may use shared caching under shared-cache mode. Still, **Hibernate also needs a configured region factory/cache provider** for L2 to actually work.

JPA + Hibernate metadata example:

~~~java
@Entity
@Table(name = "inventory_items")
@Cacheable
@org.hibernate.annotations.Cache(
    usage = org.hibernate.annotations.CacheConcurrencyStrategy.READ_WRITE,
    region = "inventory-item-region"
)
public class InventoryItem {
    // Mapping as in the example entity.
}
~~~

The snippet above shows **how to modify/add annotations on the same entity**, not a second `InventoryItem` class to create in the project.

Illustrative Hibernate configuration:

~~~properties
hibernate.generate_statistics=true
hibernate.cache.use_second_level_cache=true
hibernate.cache.use_query_cache=false
hibernate.cache.region.factory_class=jcache
jakarta.persistence.sharedCache.mode=ENABLE_SELECTIVE
~~~

**Compatibility note:** region factory config names/aliases may vary by Hibernate 6.x version, the `hibernate-jcache` module, and provider. Install a cache backend alongside a JCache provider (e.g., a compatible Ehcache version) or an appropriate region factory. These properties merely describe configuration intent and **do not guarantee L2 operates in a project missing backend dependencies**.

### 8.1. What Does CacheConcurrencyStrategy Mean?

Common Hibernate strategies:

| Strategy | Typical Scenario | Warning |
| --- | --- | --- |
| `READ_ONLY` | Immutable data | Unsuitable for frequently updated entities |
| `READ_WRITE` | Updated entities needing appropriate cache synchronization | Has overhead/invalidation semantics |
| `NONSTRICT_READ_WRITE` | Permits looser consistency models | Unsuitable if strong consistency is required |
| `TRANSACTIONAL` | When backend/provider supports transactional caches | Heavily dependent on cache provider |

Pick strategies based on **data consistency**, not just hit rate.

Because `InventoryItem` mutates `quantity`, the example illustrates `READ_WRITE`. That is not a promise that all cache providers and transaction architectures guarantee identical consistency.

---

## 9. Measuring L2 Cold Miss and Warm Hit Across Two Contexts

A solid L2 test requires three phases:

1. **Cold:** fresh context, shared cache entry evicted before reading.
2. **Warm:** fresh context reads the entity to populate the cache.
3. **Hit:** another fresh context reads again; query observer sees entity-by-ID SELECT skipped; L2 hit counter increases.

Diagram:

~~~text
Setup fixture + commit
        |
        v
evict L2 entry Item#101
        |
        v
EM A find(id)
  L1 miss
  L2 miss
  DB SELECT
  L2 put / warm
        |
      close EM A
        |
        v
EM B find(id)
  L1 miss
  L2 hit
  DB SELECT may be avoided
        |
      close EM B
~~~

### 9.1. Evicting the Exact Entry

JPA shared cache API:

~~~java
emf.getCache().evict(
    InventoryItem.class,
    id
);
~~~

This command targets **L2/shared cache**, not clearing L1 in an open EntityManager.

To chill the entire shared cache:

~~~java
emf.getCache().evictAll();
~~~

Use `evictAll()` in isolated tests; never invoke it arbitrarily in production apps serving live traffic because it spikes system-wide database load.

### 9.2. Test Skeleton with Hibernate Statistics

~~~java
@Test
void warmedSecondLevelCacheServesAnotherContext() {
    Long id = createFixture(emf, 10);

    emf.getCache().evict(InventoryItem.class, id);

    SessionFactory sf =
        emf.unwrap(SessionFactory.class);

    Statistics stats = sf.getStatistics();
    stats.setStatisticsEnabled(true);
    stats.clear();

    EntityManager firstEm = emf.createEntityManager();
    InventoryItem first;

    try {
        first = firstEm.find(InventoryItem.class, id);
        assertEquals(10, first.getQuantity());
    } finally {
        firstEm.close();
    }

    long hitsBefore = stats.getSecondLevelCacheHitCount();
    long statementsBefore = stats.getPrepareStatementCount();

    EntityManager secondEm = emf.createEntityManager();

    try {
        InventoryItem second =
            secondEm.find(InventoryItem.class, id);

        assertNotSame(first, second);
        assertEquals(id, second.getId());
        assertEquals(10, second.getQuantity());
    } finally {
        secondEm.close();
    }

    long hitsDelta =
        stats.getSecondLevelCacheHitCount() - hitsBefore;

    long statementsDelta =
        stats.getPrepareStatementCount() - statementsBefore;

    assertTrue(
        hitsDelta >= 1L,
        "Expected an L2 hit with enabled and working region"
    );

    assertEquals(
        0L,
        statementsDelta,
        "This isolated by-ID read should avoid new JDBC statements"
    );
}
~~~

**Conditions for meaningful assertions:**

- L2 is genuinely configured, the entity is eligible, and the region works.
- No parallel tests run against the same SessionFactory.
- No EAGER associations or background SQL pollute counters.
- Cache entries did not expire or get invalidated between reads.
- Provider/strategy caches the entity right after the first read.
- Fixture committed, and L2 entry was evicted prior to warm-up.

If `hitsDelta == 0`, inspect **cache config and runtime behavior**; never weaken the test to "just check data correctness" and claim L2 works.

### 9.3. Put Count Is Not the Sole Criterion

An `L2 hit` on the second read is a stronger indicator of reuse. `put` counters can vary by warm-up, lifecycle, cache region, and provider implementation. Do not enforce an exact single put at one fixed moment unless your stack guarantees it.

### 9.4. Cache.contains Can Be Checked

~~~java
boolean present =
    emf.getCache().contains(
        InventoryItem.class,
        id
    );
~~~

It answers whether the **shared cache holds an entry for this entity** per the JPA API, yet does not prove JDBC SELECTs were avoided. Pair it with counters and SQL observers.

---

## 10. L1 Masking L2: The Classic Testing Mistake

A misaimed test:

~~~java
EntityManager em = emf.createEntityManager();

InventoryItem first =
    em.find(InventoryItem.class, id);

InventoryItem second =
    em.find(InventoryItem.class, id);
~~~

sees zero SQL on the second call and concludes **"L2 hit!"**

Reality: **L1 alone explains** that observation. To test L2, use **another EntityManager** after the first warms the shared cache.

### 10.1. Do Not Reset L2 with em.clear

~~~java
em.clear();
~~~

only makes the current context forget managed entities. L2 can still hold data. To test properly:

- Cold L1: open a fresh EM or clear.
- Cold L2: evict shared cache entries/regions via API or backend config.
- Cold query cache: use provider API/region invalidation.
- Cold database buffer cache: separate layer; **unnecessary** and generally **undesirable** to manipulate in JPA cache integration tests.

Never equate the database page cache with JPA L1/L2.

---

## 11. Verifying Whether a JPQL Query Still Executes SQL

Suppose L1 already holds an entity:

~~~java
InventoryItem item =
    em.find(InventoryItem.class, id);
~~~

Then invoke:

~~~java
List<InventoryItem> first = em.createQuery(
    """
    SELECT i
    FROM InventoryItem i
    WHERE i.quantity >= :min
    ORDER BY i.id
    """,
    InventoryItem.class
)
.setParameter("min", 10)
.getResultList();
~~~

Another identical JPQL call:

~~~java
List<InventoryItem> second = em.createQuery(
    """
    SELECT i
    FROM InventoryItem i
    WHERE i.quantity >= :min
    ORDER BY i.id
    """,
    InventoryItem.class
)
.setParameter("min", 10)
.getResultList();
~~~

**If query caching is off/unused**, the provider can still run SELECT to identify matching rows, even though entity objects afterward can reuse the L1 identity map.

### 11.1. Identical Results Do Not Prove Query Caching

~~~java
assertEquals(first.size(), second.size());
~~~

only verifies both lists have the same size. It does not tell whether the query executed once or twice.

To verify:

- Test query cache enabled vs. disabled as separate test configurations.
- Attach a SQL observer to query execution.
- Assert SELECT count or query-cache hit/miss delta.
- Verify full IDs/quantities of rows, not just list size.

### 11.2. Query Cache Differs from L2 Entity Cache

Hibernate's query cache may store **query result identity info** and still load entity state via L2 or DB as needed. A query-cache hit does not guarantee **zero SELECTs**.

Example:

~~~text
Query cache hit:
    IDs = [101, 102, 103]

L2 entity cache:
    101 hit
    102 miss -> DB SELECT
    103 hit
~~~

Therefore measure all of:

- Query-cache hits.
- L2 hits/misses.
- JDBC SELECTs.
- Returned results.

Never rely solely on a query-cache hit counter to conclude the whole request avoided DB queries.

## 12. Enabling Query Cache and Verifying Hits

Hibernate-specific configuration:

~~~properties
hibernate.cache.use_query_cache=true
hibernate.generate_statistics=true
~~~

Together with compatible L2/cache backend, a query can specify the hint:

~~~java
private List<InventoryItem> findAtLeast(
        EntityManager em,
        int minQuantity) {

    return em.createQuery(
        """
        SELECT i
        FROM InventoryItem i
        WHERE i.quantity >= :min
        ORDER BY i.id
        """,
        InventoryItem.class
    )
    .setParameter("min", minQuantity)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
}
~~~

Verification scenario:

~~~text
A. Cold query cache + cold/controlled L2.
B. EM1 runs query(min=10), assert IDs and quantities.
C. Close EM1.
D. EM2 re-runs identical query(min=10).
E. Assert results match contract.
F. Assert query cache hits increase.
G. Assert SQL matches config expectations.
~~~

### 12.1. Keep Query Keys Consistent

To compare initial vs. subsequent runs:

- Identical query text/semantics.
- Identical parameter values/types.
- Identical pagination, sorting, and relevant query hints.
- Identical tenant/authorization scope per contract.
- Identical target cache region.
- No intervening updates invalidating the query cache.

Changing `min=10` to `min=11` creates a **different query key**, not expected to hit.

### 12.2. A Test Skeleton

~~~java
@Test
void identicalCachedQueryCanHitOnSecondExecution() {
    Long id = createFixture(emf, 15);

    SessionFactory sf =
        emf.unwrap(SessionFactory.class);

    Statistics stats = sf.getStatistics();
    stats.setStatisticsEnabled(true);

    // Must chill query region via provider API
    // or use an isolated cache region/test factory.
    // Do not assume em.clear() clears the query cache.
    stats.clear();

    EntityManager em1 = emf.createEntityManager();

    try {
        List<InventoryItem> rows =
            findAtLeast(em1, 15);

        assertTrue(
            rows.stream().anyMatch(i -> i.getId().equals(id))
        );
    } finally {
        em1.close();
    }

    long hitsBefore = stats.getQueryCacheHitCount();

    EntityManager em2 = emf.createEntityManager();

    try {
        List<InventoryItem> rows =
            findAtLeast(em2, 15);

        assertTrue(
            rows.stream().anyMatch(i -> i.getId().equals(id))
        );
    } finally {
        em2.close();
    }

    long hitDelta =
        stats.getQueryCacheHitCount() - hitsBefore;

    assertTrue(hitDelta >= 1L);
}
~~~

This is a skeleton for **a Hibernate setup with query cache configured and query regions properly isolated/warmed**. "Cold query cache" setup must use the exact provider/cache backend API; `Statistics.clear()` **only resets counters, not cache entries**.

That is a very common testing error: resetting counters without resetting caches, making the first call hit an entry left over from an earlier test.

## 13. Measuring Actual SELECTs via a JDBC Proxy

If exact "SELECT count sent to the database" is required, wrap the `DataSource` in a **JDBC proxy/instrumentation layer** with an appropriate tool like datasource-proxy or P6Spy, or monitor at the database.

Concept:

~~~text
Service/repository
       |
       v
JPA provider
       |
       v
DataSource / JDBC proxy  <---- counts execute calls, SQL types
       |
       v
JDBC driver
       |
       v
Database
~~~

Measurements should distinguish:

- SELECT.
- INSERT/UPDATE/DELETE.
- Transaction control/DDL if recorded by the observer.
- Prepared/batched statements.
- Multiple result sets or procedures.
- Statements from other requests/tests.

### 13.1. Why SQL Logs Alone Are Not Always Enough

SQL loggers may log when statements are prepared, before JDBC execution. Some log configs hide JDBC batches or internal database SQL.

Therefore understand whether your observer counts:

- **SQL text generated by the provider**,
- **Prepared statements**,
- **JDBC execute calls**, or
- **Statements actually received by the database**.

Even a good tool must be configured/isolated properly. Never mix counts across requests in a test and call it "service A's SELECT count."

### 13.2. Hibernate's StatementInspector

Hibernate offers `StatementInspector` to observe SQL prepared by the provider:

~~~java
package com.example.inventory.test;

import org.hibernate.resource.jdbc.spi.StatementInspector;
import java.util.concurrent.atomic.AtomicInteger;

public final class SqlInspectionCounter
        implements StatementInspector {

    private final AtomicInteger inspectedSql =
        new AtomicInteger();

    @Override
    public String inspect(String sql) {
        inspectedSql.incrementAndGet();
        return sql;
    }

    public int count() {
        return inspectedSql.get();
    }

    public void reset() {
        inspectedSql.set(0);
    }
}
~~~

You can register the inspector via Hibernate config or programmatic bootstrap per provider/version.

**Crucial limitation:** `StatementInspector` observes SQL at preparation time, not strictly 1:1 with **JDBC execute calls**. It helps verify query shapes/counts in tests, yet when true execution count is the criterion, use a JDBC proxy or DB-side monitoring.

### 13.3. Global Counters on Inspectors Easily Pollute

If the same inspector serves multiple threads/tests:

~~~java
AtomicInteger count;
~~~

it can count SQL from other requests. Use session/test isolation, thread-specific contexts, or explicit measurement boundaries. Never attach a global counter to a production app asserting exact per-request counts without correlation.

---

## 14. How to Document Results of a Cache Experiment

A result table should always include **measurement conditions**, not just a single number:

| Field | Example |
| --- | --- |
| Scenario | `find Item#101`, fresh EM, warm L2 |
| JPA provider | Hibernate 6.x |
| Database | PostgreSQL (target version) |
| L1 status | Cold (fresh EntityManager) |
| L2 status | Warm from prior EM |
| Query cache | Disabled |
| Entity mapping | `@Cacheable` + `READ_WRITE` region |
| Fixture | id=101, quantity=10, version=V |
| Assertions | id/quantity/version accurate, distinct instance |
| L2 hit delta | 1 in isolated environment |
| JDBC SELECT delta | 0 in isolated environment |
| Conclusion | L2 served accurate entity state and avoided SELECT on warm read |

This is an **illustrative report template**, not actual measured numbers from this lesson. In real projects, substitute observed logs/counters.

### 14.1. Observing One Scenario Along Two Dimensions

If:

~~~text
result.quantity = 10
L2 hit delta = 1
SELECT delta = 0
~~~

in a clean/warm test, you have solid evidence L2 served the read.

Yet if the DB was updated to `quantity=20` and the cache returned `10`, verification **caught a correctness failure**, regardless of how great the hit rate looked.

---

## 15. Data Correctness Experiment After UPDATE

Suppose two transactions run:

~~~text
T1: update Item#101 quantity=10 -> 20, commit.
T2: read Item#101 after commit in a fresh EM.
~~~

Expected result: depending on transaction isolation and cache strategy, in a **fresh read transaction normally able to see the prior commit**, the system must return `quantity=20` per business consistency rules.

### 15.1. Test: Update Then Read from Fresh Context

~~~java
@Test
void committedUpdateIsVisibleToFreshContext() {
    Long id = createFixture(emf, 10);

    EntityManager writer = emf.createEntityManager();

    try {
        writer.getTransaction().begin();

        InventoryItem item =
            writer.find(InventoryItem.class, id);

        item.changeQuantity(20);

        writer.getTransaction().commit();

    } catch (RuntimeException ex) {
        if (writer.getTransaction().isActive()) {
            writer.getTransaction().rollback();
        }
        throw ex;
    } finally {
        writer.close();
    }

    EntityManager reader = emf.createEntityManager();

    try {
        InventoryItem result =
            reader.find(InventoryItem.class, id);

        assertNotNull(result);
        assertEquals(20, result.getQuantity());

    } finally {
        reader.close();
    }
}
~~~

This test verifies **caching does not corrupt results** under the fresh read transaction setup. If L2 is enabled, the provider must sync/invalidate shared cache per its concurrency strategy.

### 15.2. Never Assert Cache Hits Alone

A test writing only:

~~~java
assertTrue(
    stats.getSecondLevelCacheHitCount() > 0
);
~~~

without asserting quantity/version can overlook a cache staleness bug.

Correctness **always outranks** avoided queries.

### 15.3. Stale Read in an Already-Open EntityManager Is Different

If an EntityManager already managed `InventoryItem#101` at `quantity=10` **before** the writer committed, and then calls `find` again, it can still return 10 due to L1.

~~~java
InventoryItem before =
    oldEm.find(InventoryItem.class, id);

// writer commits quantity=20.

InventoryItem again =
    oldEm.find(InventoryItem.class, id);

assertSame(before, again);
~~~

Do not interpret this as faulty L2 invalidation; **the L1 context preserves identity and state per unit of work**. To test shared-cache correctness, use a **fresh EntityManager**, not a context already holding the old entity.

---

## 16. Eviction Experiment: Distinguishing L2 Eviction from L1 Retention

An important case:

~~~java
InventoryItem held =
    em.find(InventoryItem.class, id);

emf.getCache().evict(
    InventoryItem.class,
    id
);

InventoryItem again =
    em.find(InventoryItem.class, id);

assertSame(held, again);
~~~

Even though the L2 entry was evicted, `em` still manages `held`. Evicting L2 **does not detach L1**.

To check DB reads after eviction:

~~~java
EntityManager fresh = emf.createEntityManager();

try {
    InventoryItem loaded =
        fresh.find(InventoryItem.class, id);
} finally {
    fresh.close();
}
~~~

With the L2 entry genuinely evicted and no other caches interfering, observers typically see a SELECT fetching the row.

### 16.1. Counters After Eviction

Measure **after** eviction and from a fresh EM. Reusing the same EM lets L1 keep SELECTs at 0, leading to the wrong conclusion that L2 eviction failed.

### 16.2. Evict Region or evictAll

When testing broader ranges, JPA `Cache` supports `evict` and `evictAll` overloads. Use them only in tests owning cache state; never wipe system-wide production caches as a routine test step.

---

## 17. CacheRetrieveMode and CacheStoreMode

JPA offers hints to govern shared-cache interaction:

~~~java
InventoryItem item = em.find(
    InventoryItem.class,
    id,
    java.util.Map.of(
        "jakarta.persistence.cache.retrieveMode",
        jakarta.persistence.CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        jakarta.persistence.CacheStoreMode.BYPASS
    )
);
~~~

Remember:

- `CacheRetrieveMode.BYPASS` directs not reading data from shared L2.
- `CacheStoreMode.BYPASS` directs not putting state into shared L2.
- `CacheStoreMode.REFRESH` carries semantics to refresh/update the shared cache per JPA.
- These hints do not cause `EntityManager.find` to skip an **already-managed instance in L1**.

### 17.1. Testing BYPASS Must Use a Fresh Context

Wrong:

~~~java
InventoryItem first = em.find(InventoryItem.class, id);

InventoryItem second = em.find(
    InventoryItem.class,
    id,
    bypassProperties
);
~~~

then counting SQL and concluding shared cache was bypassed. Within the same context, `first` is already managed.

Right approach:

1. Build fixture and commit.
2. Warm L2 in EM A.
3. Close EM A.
4. Measure `find` with BYPASS in fresh EM B.
5. Compare against `find` without BYPASS in fresh EM C.
6. Assert data and SQL/L2 deltas accordingly.

Never assume providers report identical hit/miss counters under every hint combination.

---

## 18. Cache Staleness After Native SQL and Bulk Updates

A critical correctness case:

~~~java
InventoryItem item =
    em.find(InventoryItem.class, id);

int affected = em.createQuery(
    """
    UPDATE InventoryItem i
    SET i.quantity = :value
    WHERE i.id = :id
    """
)
.setParameter("value", 40)
.setParameter("id", id)
.executeUpdate();
~~~

Bulk JPQL/native DML does not work identically to mutating a managed entity with dirty checking. `item` in L1 can still hold `quantity=10`, even though the database executed the UPDATE.

### 18.1. Clean Query Count Yet Wrong Data

~~~text
Managed Item#101 quantity=10
Bulk UPDATE DB quantity=40
em.find(Item#101) -> same managed object quantity=10
New SELECT count -> 0
~~~

0 SELECTs is not proof caching is "correct"; it can be **stale managed state**.

### 18.2. Fixes Must Follow Boundaries

If pending managed edits exist, consider `em.flush()` before bulk DML, then `em.clear()` or `em.refresh(item)` when fresh state is needed. Never call clear blindly if other entities hold edits worth keeping.

For L2, cache invalidation after bulk/native operations depends on provider, write path, and config. When SQL updates the DB **outside JPA** (another job, triggers, ETL, direct JDBC), the app needs proper TTL/eviction/refresh policies—never assume JPA sees every change.

### 18.3. A Concrete Test for External Changes

Scenario:

1. Warm L2 with `quantity=10`.
2. Use **another JDBC connection/unit of work** to UPDATE the database to 40 and commit.
3. From a fresh EM, call `find(id)`.
4. Observe whether 10 returns due to stale cache.
5. Evict L2 or use BYPASS per contract.
6. Re-read, assert `quantity=40` and SQL behavior.
7. Design production invalidation policies from this result.

**This is an invalidation-policy test**, not proof that L2 is always safe by default against out-of-band modifications.

---

## 19. Transaction Isolation Can Skew Stale-Data Measurements

Suppose T1 reads `quantity=10` under snapshot-holding isolation, T2 commits `quantity=40`, and T1 keeps SELECTing.

Even when L1/L2 are bypassed, the database can still return the old snapshot per isolation.

Thus stale reads have at least three sources:

- L1 still holding a managed instance.
- L2/query cache holding stale entries.
- Database isolation/snapshot not yet exposing the new commit to the transaction.

Tests should:

- Set clear transaction boundaries.
- Compare inside a **fresh transaction** when checking latest committed state.
- Know the database's isolation level.
- Avoid blaming caches when repeatable-read snapshots explain the output.
- Avoid using one long transaction to measure multiple sequential updates without managing snapshots.

### 19.1. @Version Does Not Auto-Refresh

Entity version fields detect stale updates rather than pushing new values into all persistence contexts when another transaction commits.

When asserting freshness, use the **right context/transaction** and proper cache invalidation—never rely solely on `@Version`.

## 20. Testing Caching in Multi-User/Multi-Tenant Environments

A cache cutting query counts yet **returning another tenant's results** is a critical failure.

Example query:

~~~jpql
SELECT i
FROM InventoryItem i
WHERE i.quantity >= :min
~~~

in a multi-tenant app, if data isn't properly partitioned/filtered, responses can mix tenants.

In query cache tests, verify:

- Cache keys and query semantics respect tenant scope.
- Tenant discriminators or database schemas are applied properly.
- Access permissions are checked before returning data.
- Identical query text across two tenants never cross-serves results.
- L2 entity regions are configured for tenancy per provider/model.

Never assume a shared cache backend automatically stops cross-tenant leaks.

### 20.1. Test Security and Performance Together

A solid test asserts:

~~~text
Tenant A sees A's IDs, never B's IDs.
Tenant B sees B's IDs, never A's IDs.
Cache hits may occur, but data separation must remain correct.
~~~

Only then inspect SQL counts per tenant and warm-cache cases.

---

## 21. N+1: Caching Can Hide Symptoms Without Fixing Fetch Plans

Suppose 100 orders point to customers, and a mapper runs:

~~~java
orders.stream()
    .map(o -> o.getCustomer().getEmail())
    .toList();
~~~

If `customer` is LAZY:

- When L2 is cold, many SELECTs can fire.
- When L2 is warm, SELECT counts drop.
- If multiple orders share customers, L1 reuses instances.
- Testing only with a warm cache can hide N+1 in the fetch plan.

**An endpoint must not perform well only when the cache is warm.** When caches are cold/restarted or datasets introduce fresh keys, a query storm can hit.

### 21.1. Test at Different Cache Temperatures

| Test | State | Question |
| --- | --- | --- |
| Cold | Fresh L1, cold L2/query cache | Does the fetch plan cause N+1? |
| Warm | Cache pre-populated | How much SQL does caching eliminate? |
| Mixed | Some keys hit, others miss | Is there a query storm under low hit rates? |
| After update | Cache invalidated/updated | Does correctness still hold? |

If cold state shows N+1, apply `JOIN FETCH`, `EntityGraph`, DTO projection, or batch fetching rather than just enlarging caches.

### 21.2. Do Not Count Only SELECTs—Measure Rows and Time

A query joining multiple collections can be **a single SELECT** yet return tens of thousands of SQL rows due to row multiplication.

Measure:

- Statements.
- Rows returned/processed.
- Bytes transferred.
- Cache-hit ratio.
- Database execution time.
- Application latency and memory.
- Actual response payload size.

0 or 1 SELECT does not guarantee the fastest use case.

---

## 22. Experiment: Separating Warm-Up from Real Measurements

A common error: using the very first run as a baseline, then concluding the second run is faster purely because of caching.

The first run may include:

- JPA/metadata initialization.
- Hibernate query-plan compilation.
- JDBC connection pool startup.
- Database buffer cache warmup.
- JIT compilation.
- Cache provider startup.
- Prepared statement caches.

Those effects are **distinct from L2/query caching**.

### 22.1. Separate Cold-Cache Correctness Tests from Timing Benchmarks

For **behavioral correctness**:

- Evict exact cache regions.
- Reset observation counters.
- Observe SQL/hits/misses.
- Assert returned data.

For **performance benchmarks**:

- Warm up the runtime sufficiently.
- Run many statistically meaningful iterations.
- Use representative datasets/queries.
- Measure p50/p95/p99 where appropriate.
- Isolate against noisy neighbor tests.
- Never claim a 33% cache speedup from a single 2 ms vs. 3 ms run.

### 22.2. Higher Cache-Hit Ratio Is Not Always Better

If an L2 region is small yet data mutates constantly, invalidation, serialization, and synchronization costs can exceed SELECT savings.

Tests should compare **end-to-end latency**, throughput, memory, and contention—never optimize blindly for maximum hit ratio.

## 23. Fixtures and Counters Must Be Isolated

A repeatable procedure:

~~~text
1. Create fixture in its own transaction.
2. Commit and close fixture EntityManager.
3. Evict/warm exact L1/L2/query regions per scenario.
4. Reset observer counters (do not confuse with evicting caches).
5. Open a fresh EntityManager.
6. Execute only the operation under measurement.
7. Assert complete data accuracy.
8. Read counters/SQL within the same measurement boundary.
9. Close EntityManager / roll back if needed.
10. Record DB/provider/cache configuration conditions.
~~~

If `stats.clear()` resets counters while the query cache stays warm from a previous test, a "cold query test" can hit cache on step 1.

If only `em.clear()` runs while L2 stays warm, a "first DB read" might emit no SELECT. Therefore **state setup and instrumentation reset are two separate steps**.

### 23.1. Parallel Tests

Hibernate `Statistics` is usually factory-scoped. Two concurrent tests increment the same counters.

Solutions:

- Run SQL-measuring suites sequentially.
- Use an isolated factory/database/schema per test class if needed.
- Use per-request/per-test JDBC observers with correlation.
- Minimize background tasks during measurement windows.
- Avoid asserting exact absolute statement counts when isolation isn't possible.

### 23.2. Do Not Treat `@Transactional` Tests as Infinite Contexts

A Spring test annotated `@Transactional` at the test method level can place fixtures and `find` calls in the same persistence context, easily causing **false-green** L2 tests.

When two contexts are required:

- Separate fixture/setup transactions.
- Invoke service methods across real transaction boundaries.
- Use `TransactionTemplate` or separate EntityManagers properly.
- Never rely on two repository calls inside the same transaction.

---

## 24. L1 Test with Hibernate Statistics: Focused Example

Here is an example of a measurement targeting **specific behavioral verification**.

~~~java
@Test
void secondFindInSameContextDoesNotPrepareAnotherStatement() {
    Long id = createFixture(emf, 10);

    // If L2 is on, it can stay on because this measurement
    // only observes the second find once L1 already holds the entity.
    SessionFactory sf =
        emf.unwrap(SessionFactory.class);

    Statistics stats = sf.getStatistics();
    stats.setStatisticsEnabled(true);

    EntityManager em = emf.createEntityManager();

    try {
        InventoryItem first =
            em.find(InventoryItem.class, id);

        assertEquals(10, first.getQuantity());

        // Reset counters only after L1 is warmed.
        stats.clear();

        InventoryItem second =
            em.find(InventoryItem.class, id);

        assertSame(first, second);

        assertEquals(
            0L,
            stats.getPrepareStatementCount()
        );

    } finally {
        em.close();
    }
}
~~~

**What this test does not prove:** it does not prove an L2 hit, does not prove JPQL queries are cached, and does not prove production performance.

If running on a factory shared with other tests, `stats.clear()` affects counters across the entire factory and breaks measurement isolation; isolation is required.

## 25. Query-Cache Tests Must Verify Post-Update Invalidation

Checking "the query ran twice and the second hit" is not enough. Add this scenario:

~~~text
Initial dataset:
  A quantity=15
  B quantity=5

Cached query: quantity >= 10
Expected: [A]

Transaction updates B quantity=20, commits

Repeat cached query in fresh transaction/context
Expected: [A, B]
~~~

If the cache returns `[A]` after the update when fresh data is contracted, there is a consistency/invalidation bug.

### 25.1. Verify the ID Set, Not Just Size

Wrong:

~~~java
assertEquals(2, result.size());
~~~

Could return two wrong records.

Better:

~~~java
Set<Long> ids = result.stream()
    .map(InventoryItem::getId)
    .collect(java.util.stream.Collectors.toSet());

assertEquals(Set.of(idA, idB), ids);
~~~

When order matters:

~~~java
assertEquals(
    List.of(idA, idB),
    result.stream()
        .map(InventoryItem::getId)
        .toList()
);
~~~

Match your assertion to the actual `ORDER BY` in JPQL.

### 25.2. Query Caches Can Invalidate Across Multi-Table Updates

A provider may manage timestamps/region invalidation linked to modified query spaces (tables). Exact behavior depends on Hibernate version/config. Tests should not hardcode "the third query must miss cache exactly once" unless backend/region behavior is explicitly specified; what is mandatory is **accurate data** and observing real behavior.

---

## 26. Handling Unexpected Query Counts

A verification check requires systematic investigation—never immediately loosen timeouts or relax assertions.

| Observation | Possible Cause | Check |
| --- | --- | --- |
| Second L1 `find` still SELECTs | Different query/extra flush, contexts not identical | EM scope, SQL observer |
| L2 test does not hit | Backend off, entity not cacheable, entry evicted | Hibernate config, region stats |
| L2 test hits yet SQL still runs | EAGER association/secondary query, flush, observer counting another type | SQL text, mappings |
| Query-cache hit = 0 | Query not marked cacheable, different key, cache off | Hint/config/parameters |
| Query cache hits yet SELECT > 0 | Entity data L2 miss, secondary loads | L2 misses and SQL shape |
| Cold test has 0 SELECTs | L2 still warm, test reused EM, JDBC observer misattached | Cache eviction, fresh EM, instrumentation |
| Warm test has 1 SELECT | Entry expired/evicted, provider strategy, different query | Region state, logs |
| Cache returns stale quantity | Stale L1, L2 invalidation, external SQL, isolation | Fresh context, transactions, evict/refresh |
| Count scales with N | N+1 association | Fetch plan, SQL statements by type |
| Count grows with no requests | Background task/other test sharing factory | Isolate statistics and pool |
| High cache hits yet high latency | Serialization/invalidation contention, wide rows | Timing/CPU/network |
| Counts match yet API data is wrong | Cache key/tenant/filter bug | Business/result assertions |

### 26.1. Do Not Fix Tests by Accepting Any Count

When expectations mismatch, establish first:

- Is the test proving a **portable requirement** or **Hibernate 6 behavior under specific configuration**?
- Does the SQL observer count prepared statements or JDBC executions?
- Are L1/L2/query caches cold or warm?
- Did another transaction modify data?
- Are eager/lazy associations emitting auxiliary SQL?
- Is background activity hitting the measured region?

Only after pinpointing the cause should test cases or expectations be adjusted.

---

## 27. Reporting: Verification Matrix Sufficient for Code Review

A solid report can present:

| Scenario | Correctness Assertion | L1 | L2 | Query Cache | SQL Expectation |
| --- | --- | --- | --- | --- | --- |
| Same EM `find` twice | Same reference, expected values | Warm | Any | N/A | Second call: no entity SELECT |
| Fresh EM, L2 evicted | Different reference, expected values | Cold | Cold | N/A | DB SELECT expected |
| Fresh EM, L2 warm | Different reference, expected values | Cold | Warm | N/A | Entity SELECT avoided in isolated setup |
| JPQL without query cache | IDs/filter/order accurate | Any | Any | Off | Query SQL may run each time |
| Cached JPQL, same key | IDs/filter/order accurate | Fresh EM | Controlled | Warm | Query-cache hit; entity selects depend on L2 |
| After entity update | New quantity/version | Fresh EM | Updated/invalidated | Controlled | Accurate data, no stale response |
| After external SQL | Expected data per invalidation policy | Fresh EM | May be stale | Controlled | Explicit eviction/bypass test |
| Cold list with lazy children | Complete DTO; no missing data | Cold | Cold | Off | Detect N+1 by growth vs. N |

Never hand a reviewer just a screenshot of `SecondLevelCacheHitCount = 12` missing fixtures, configuration, and returned data.

---

## 28. Spring Data JPA: Verifying at the Service Layer

A repository:

~~~java
public interface InventoryRepository
        extends JpaRepository<InventoryItem, Long> {

    List<InventoryItem> findByQuantityGreaterThanEqual(
        int quantity
    );
}
~~~

When a service invokes:

~~~java
@Transactional(readOnly = true)
public InventoryDto find(Long id) {
    InventoryItem item =
        repository.findById(id).orElseThrow();

    return new InventoryDto(
        item.getId(),
        item.getSku(),
        item.getQuantity(),
        item.getVersion()
    );
}
~~~

Two service calls may run in **two different transactions/contexts**, even though the repository method is identical. Thus:

- L1 hits across two calls cannot be assumed.
- If the second call avoids SQL, L2 may be responsible.
- If both calls sit inside an outer transaction, L1 can explain it.
- Spring OSIV can keep the EntityManager alive past the service transaction within a single request.

### 28.1. Test `@Transactional` Annotations Can Mask L2

A test:

~~~java
@Transactional
@Test
void testCaching() {
    service.find(id);
    service.find(id);
}
~~~

may share a single outer transaction. This test does not inherently prove L2 caching across transactions.

To test **cross-context L2**:

1. Create fixtures and commit.
2. Do not wrap the whole test in an outer transaction.
3. Warm from transaction/context A.
4. Read from transaction/context B.
5. Observe L2 hits and JDBC SQL.
6. Assert DTO values.

Use Spring `TransactionTemplate` or proper transaction propagation; never call a private `REQUIRES_NEW` method internally expecting proxy advice to run.

---

## 29. Cache Hit Ratios and Production Latency

Once integration tests verify correctness, production systems can monitor:

- L2 hit/miss rate per region.
- Query-cache hit/miss rate if used.
- JDBC SELECT counts and durations.
- Database CPU/read IOPS.
- Entity load/fetch counts.
- Cache evictions and memory usage.
- p95/p99 latency per endpoint.
- Error rates, stale-read incidents, optimistic conflicts.

### 29.1. Hit Rate Is Computed Within a Defined Scope

One formula:

\[
\mathrm{hitRate} =
\frac{\mathrm{hits}}
{\mathrm{hits}+\mathrm{misses}}
\times 100\%
\]

If 900 hits and 100 misses occur in the same observation window, the hit rate is 90%.

However:

- High hit rate does not guarantee accurate data.
- The ratio is meaningful only when specifying L2 vs. query cache, region, and time window.
- Misses over a vast set of rarely accessed keys can be normal.
- Cache effectiveness also depends on the cost of handling a miss.

### 29.2. A Cache Hit Can Save Little or a Lot

Skipping a fast `SELECT id WHERE pk=?` may yield less value than skipping an expensive aggregate query. Yet query caches carry high invalidation overhead when data updates continuously.

Evaluate **net benefit** on real workloads, not raw hit counts alone.

---

## 30. Testing Under Load and Cold Starts

A single integration test does not capture full behavior across multiple instances and threads.

Additional checks:

- Cold start: all cache regions start empty.
- Warm traffic: popular key sets sit in cache.
- Cache churn: many unique keys, low hit ratio.
- Single-key read bursts: prevent cache stampedes if required by architecture.
- Frequent writes: invalidation and read-after-write.
- Cache provider restart: correctness when caches are empty.
- Multiple app nodes: cross-instance consistency policy.
- Rolling deploys: version/schema changes and cache entry compatibility.

**Never run unplanned heavy load tests on production.** Use environments with representative datasets, controlled traffic, and matching metrics.

### 30.1. Risks of Distributed Caches

When shared caches live outside the JVM, additional factors appear:

- Network latency.
- Serialization formats and class/schema versions.
- Cross-node invalidation.
- TTLs.
- Cache provider availability.
- Clock/expiration semantics.
- Failure modes when cache nodes disconnect.

These risks do not surface fully in simple L1 tests.

---

## 31. Security of Instrumentation and Caches

SQL binding/logging can expose personal data and business details.

Hibernate 6 example:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Only enable TRACE in controlled dev/test environments. For production observability:

- Never log raw passwords/tokens/payment details.
- Redact parameters and tenant identifiers where needed.
- Restrict retention and access permissions.
- Separate aggregate metrics from raw SQL logs.
- Never expose cache-eviction endpoints to the Internet.
- Never let `evictAll` tests run against a shared production cache.
- Never cache sensitive data outside permitted security boundaries.

A fast caching system that leaks data across tenants/users fails correctness and security requirements.

---

## 32. Practice Exercises with Solutions

### Exercise 1. Two `find` Calls in the Same EM

~~~java
InventoryItem a = em.find(InventoryItem.class, id);
InventoryItem b = em.find(InventoryItem.class, id);
~~~

**Answer:** `a == b` per the context's L1 identity map. Seeing no second SELECT does not prove L2 hit.

### Exercise 2. Two EMs, Same ID

**Answer:** Two independent managed Java instances. If the second EM skips SELECT, shared L2 may explain it—verify configs, counters, and SQL.

### Exercise 3. Calling `em.clear` Then `em.find`

**Answer:** L1 was cleared, yet L2 may still be warm. Not guaranteed the fresh `find` runs a database SELECT.

### Exercise 4. Calling `emf.getCache().evict`

**Answer:** Evicts L2; does not detach managed entities held in an open EM.

### Exercise 5. `Statistics.clear`

**Answer:** Resets Hibernate counters; **does not delete cache entries**. Never treat this as cold-cache setup.

### Exercise 6. `PreparedStatementCount = 3`

**Answer:** Not necessarily 3 SELECTs. May include INSERT/UPDATE and other JDBC statements. Classify SQL by type.

### Exercise 7. Query-Cache Hit Increments by 1 Yet SELECT Still Runs

**Answer:** Entity state may be missing from L2 or secondary queries fired. Inspect L2 misses and SQL text; never equate query cache hits with zero SQL.

### Exercise 8. JPQL Query Run Twice Returns Identical Lists

**Answer:** Identical results do not prove caching. Check query-cache hits/misses, SQL executions, and query keys.

### Exercise 9. Changing Parameter `min`

**Answer:** `min=10` and `min=11` normally form two distinct cache keys. Do not expect hits across differing query keys.

### Exercise 10. `@Cacheable` Without a Provider

**Answer:** Annotations do not install an L2 backend. Shared cache configuration, region factory, and dependencies are needed.

### Exercise 11. L2 Hits Increase Yet `quantity` Is Wrong

**Answer:** Test failed correctness. High cache hits never excuse stale/incorrect data.

### Exercise 12. Context A Keeps Old `quantity` After B Commits

**Answer:** A's L1 may retain old managed state; do not conclude L2 invalidation failed. Verify with a fresh context or refresh per contract.

### Exercise 13. Bulk UPDATE Then `find` in the Same EM

**Answer:** The managed instance can stay stale. Apply refresh/clear and versioning/invalidation strategies.

### Exercise 14. Counting Statements While Fixtures Remain in Window

**Answer:** INSERT/flush pollutes counts. Commit/close fixtures first and reset observers after setup.

### Exercise 15. Query Cache Test Wrapped in Method `@Transactional`

**Answer:** May only exercise L1 in one transaction. For cross-context caching, create separate transactions/contexts per call.

### Exercise 16. Cold Cache Test Shows Zero SELECTs

**Answer:** L2/query cache might not actually be cold, EM was reused, observer scoped wrongly, or DB queries bypassed instrumentation. Isolate each layer.

### Exercise 17. Scaling Orders from 10 to 100 Spikes SELECTs

**Answer:** Likely N+1 lazy loading. Warm caches can hide it; test cold and fix the fetch plan as needed.

### Exercise 18. One SELECT Yet 100,000 Rows

**Answer:** Low SQL count does not guarantee speed; measure rows, network, memory, and latency.

### Exercise 19. Tenant A Sees Tenant B's Entity After Cache Hit

**Answer:** Severe correctness/security bug. Audit tenant scoping in query/cache keys and authorization rather than chasing hit rates.

### Exercise 20. Measuring Hibernate Statistics in Parallel Tests

**Answer:** SessionFactory-scoped counters get polluted. Isolate factories/tests or use per-request JDBC instrumentation.

### Exercise 21. `CacheRetrieveMode.BYPASS` in an EM Already Managing the Entity

**Answer:** Invalid measurement to prove L2 bypass, because L1 can serve the entity.

### Exercise 22. External JDBC Update After L2 Is Warmed

**Answer:** The provider may not detect it to invalidate caches; design TTL/evict/refresh and test read-after-write appropriately.

### Exercise 23. Second Run Faster Than First Run

**Answer:** Can come from JIT, connection pooling, DB buffer caches, query plans, or L2. Count SQL/cache metrics and benchmark with warm-up.

### Exercise 24. Testing Query Cache Update Invalidation

**Answer:** Warm query `quantity>=10`, commit an update bringing a new row into the result set, re-run the query, and assert exact IDs. If data is stale, invalidation failed the contract.

---

## 33. Checklist Before Concluding Caching Works

1. Have you identified whether you are testing L1, L2, or query cache?
2. Are the cache provider/region backend genuinely enabled?
3. Is the entity or query eligible/cacheable?
4. Did fixtures commit before measurements started?
5. Does the test use fresh EntityManagers at the right points?
6. Are L1/L2/query-cache states explicitly set up as cold or warm?
7. Was `Statistics.clear()` mistakenly assumed to evict caches?
8. Does the SQL observer count prepared statements or JDBC executions?
9. Are SELECTs distinguished from INSERT/UPDATE/DELETE?
10. Are background requests/tests polluting counters?
11. Are entity ID, quantity, and version asserted?
12. Are full ID sets and ordering asserted if required by the query?
13. Do two contexts return distinct managed instances?
14. Are L2 hit/miss/put counters observed alongside SQL?
15. Are query cache hits verified with identical query keys?
16. Was entity loading tested when query cache hits yet L2 misses?
17. Was stale data checked after commits?
18. Were bulk/native/external updates tested?
19. Are database isolation and transaction boundaries defined?
20. Were cold and warm fetch plans compared to catch N+1?
21. Are row counts, latency, and memory measured if performance matters?
22. Are cache keys/tenant authorization verified?
23. Do logs/bind parameters protect sensitive data?
24. Do tests run against the target database/provider?
25. Do conclusions explicitly state configs, fixtures, counters, and limitations?

---

## 34. Conclusion

**Verifying caching through results and actual query counts** is a controlled measurement problem, not "enable an annotation and the app looks faster."

~~~text
       Committed test fixture
                |
                v
       Establish cache state
       cold / warm / evicted
                |
                v
      Open right context scope
                |
                v
        Run real use case
                |
                +--------------------+
                |                    |
                v                    v
      Assert accurate data     Observe SQL/JDBC
      ID, state, version       SELECT, DML, rows
      tenant, query set        L2 hit/miss, query hit
                |                    |
                +---------+----------+
                          |
                          v
              Conclude whether cache
              is accurate & beneficial
~~~

Core points:

- **L1** is proven via entity identity within **one persistence context**; it is not L2.
- **L2** must be tested across **two independent contexts**, L2 hits/misses, and actual SQL after isolating cache regions.
- **Query cache** differs from L2 entity cache; a query-cache hit does not guarantee zero SQL when entity states are absent.
- **Accurate results are always mandatory**, especially after updates, external SQL, and in multi-tenant systems.
- **Java call counts, prepared-statement counts, and JDBC SELECT counts are not identical**; use tools matching what you intend to prove.
- **Fixtures, cache state, statistics, and transaction boundaries must be isolated**, otherwise measurements yield false greens.
- **Warm caches can mask N+1 and query-plan flaws**; check cold/warm alongside row counts and latency.
- **Never treat cache metrics as sole proof** without verifying returned data and SQL.

**A well-verified cache is one that returns accurate data per consistency and access-control contracts, backed by measurable evidence that it actually eliminates unnecessary database work on the target workload.**
