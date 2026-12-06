# Testing Caching, Filters, and Multi-Tenant Data Isolation

A SaaS application can store data for multiple organizations within a single system. Users belonging to organization A must see only A's orders, customers, and reports; users belonging to organization B must see only B's data. Hibernate queries may already include the right tenant predicate, yet a bug can still surface when **first-level cache, second-level cache, query cache, filters, or tenant-context switches between requests** are active.

For example, request A loads `Customer(id=42)` into cache. Later, request B looks up `Customer(id=42)`. If cache keys or filter application omit the right tenant context, the app can serve A's data to B. This is a severe data-isolation breach even though standard JPQL has `where tenant_id = :tenantId`.

This lesson focuses on **testing caching, filters, and tenant isolation across all ORM access paths**: list queries, load-by-ID, associations, collections, query cache, L2 cache, native SQL, transactions, pooled connections, and async execution.

~~~text
Request A                         Request B
   |                                  |
tenant=A                           tenant=B
   |                                  |
Session A                           Session B
   |                                  |
L1-A / L2 / Query cache           L1-B / L2 / Query cache
   |                                  |
   +------------ Hibernate -----------+
                    |
              JDBC / Connection
                    |
                 Database
       tenant_id / schema / database / RLS
~~~

**Core principle:** Tenant is part of the security context and transaction boundary. Every Session/EntityManager must operate under a single valid tenant; cache keys, query parameters, connection routing, and database constraints must preserve that same boundary. A test checking only tenant A's list query does not prove tenant B cannot read the same ID via `find()`, associations, or caches.

> **Scope:** Java 17+, Hibernate ORM 6.x, Jakarta Persistence, Spring/Spring Data JPA, JDBC, Micrometer, and PostgreSQL form the illustrative context. `@TenantId`, `@FilterDef`, cache providers, multi-tenant connection providers, and certain filter-loading options depend on the Hibernate version. Verify against your project's exact Hibernate minor version and DBMS; examples are not turnkey production security configurations.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish first-level cache, second-level cache, and query cache.
2. Understand how cache keys, Session identity, and tenant identifiers affect isolation.
3. Test Hibernate `@Filter` with tenant parameters, including load-by-ID and association paths.
4. Distinguish discriminator-based, schema-based, and database-based multi-tenancy.
5. Use `@TenantId` when supported by the Hibernate version and confirm the tenant identifier applies properly.
6. Detect risks when filter parameters are missing from cache keys or Sessions are reused wrongly.
7. Test cache hits/misses, eviction, and stale data after updates.
8. Test the query cache when the same HQL runs across multiple tenants.
9. Test native SQL, bulk DML, JDBC, and paths that can bypass ORM filters.
10. Control tenant contexts across thread pools, async tasks, and message consumers.
11. Design Testcontainers/integration tests verifying isolation with a production-like database.
12. Build negative tests proving one tenant cannot read, modify, or link another tenant's data.

## 2. Why Test Caches and Tenancy Together?

A simple test:

~~~java
List<Order> orders = entityManager.createQuery(
    "select o from Order o where o.tenantId = :tenantId",
    Order.class
)
.setParameter("tenantId", tenantId)
.getResultList();
~~~

can pass because the query filtered properly. Yet the application has other paths:

- `entityManager.find(Order.class, id)`.
- `getReference()` followed by proxy initialization.
- Loading `Customer.orders`.
- `Order.customer` via LAZY/EAGER.
- Cached queries.
- Entities already in the first-level cache.
- Custom native SQL in repositories.
- Bulk updates/deletes.
- Another request running on a pooled connection just used by another tenant.

Each access path has distinct semantics. **Tenant isolation must be verified across the entire data-access graph**, not only one repository method.

## 3. Three Cache Layers to Distinguish

| Layer | Scope | Usually holds | Risks to test |
|---|---|---|---|
| First-level cache (L1) | One Session/EntityManager | Managed entity instances and collections | Session used by wrong tenant or context retaining stale objects |
| Second-level cache (L2) | Across Sessions in `SessionFactory` | Entity/collection state by cache region | Cache keys, tenant keys, invalidation |
| Query cache | Across Sessions per config | Query results/identifiers and related metadata | Query parameters/filter/tenant dimension, stale results |

L1 cache is always tied to the persistence context; it is not an application-wide shared cache. L2/query caches are optional and require a suitable cache provider.

Never lump all three together as "Hibernate cache" and assume they share the same keys or lifecycles.

## 4. First-Level Cache and Identity Map

Within one Session, Hibernate keeps one managed instance per entity identity. Example:

~~~java
Order first = session.find(Order.class, 100L);
Order second = session.find(Order.class, 100L);

assertSame(first, second);
~~~

Normally the second call returns the managed object without issuing new SQL.

Benefits:

- Consistent identity within a unit of work.
- Dirty checking.
- Fewer duplicate SELECTs in the same context.
- Tracking associations and collections.

Tenant-isolation risks arise when the application **mutates tenant filters/context within the same Session**, or reuses a Session/EntityManager past the request/tenant boundary. One Session should never be reused across two tenants.

## 5. A Session Must Have a Stable Tenant Context

A Session/EntityManager represents one persistence context. With multi-tenancy, the tenant identifier is chosen when the Session opens or resolved by the corresponding integration.

Do not do this:

~~~java
Session session = sessionFactory.openSession();

session.enableFilter("tenantFilter")
    .setParameter("tenantId", "tenant-A");

// Load entity A.

session.disableFilter("tenantFilter");
session.enableFilter("tenantFilter")
    .setParameter("tenantId", "tenant-B");

// Keep using the same Session to load tenant B.
~~~

Even though the new query carries predicate B, the L1 cache and managed references from tenant A remain alive. Switching filter parameters does not transform old objects into tenant B objects.

**Create a dedicated Session/EntityManager per tenant unit of work**, close/clear per lifecycle, and never share managed entities across requests.

## 6. Testing That L1 Cache Does Not Mix Tenants

When using manual filters, create two separate Sessions:

~~~java
try (Session sessionA = sessionFactory.openSession()) {
    sessionA.enableFilter("tenantFilter")
        .setParameter("tenantId", "tenant-A");

    Order orderA = sessionA.find(Order.class, orderId);
    assertEquals("tenant-A", orderA.getTenantId());
}

try (Session sessionB = sessionFactory.openSession()) {
    sessionB.enableFilter("tenantFilter")
        .setParameter("tenantId", "tenant-B");

    Order orderB = sessionB.find(Order.class, orderId);
    // Confirm tenant-A's row is not returned.
}
~~~

This snippet illustrates lifecycle only. Filter behavior for load-by-key depends on mapping and Hibernate version; never assume `find()` applies filters automatically in all setups.

Good tests run both directions A→B and B→A, closing Sessions between runs, and checking query SQL/exceptions/results explicitly.

## 7. Second-Level Cache Is a Cross-Session Cache

An entity can enable L2 caching:

~~~java
@Entity
@Table(name = "product")
@Cacheable
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.products"
)
public class Product {
    @Id
    private Long id;

    private String name;
}
~~~

Cache providers/regions must be configured separately. JPA `@Cacheable` and Hibernate `@Cache` do not supply a cache provider if the project has not configured one.

L2 cache can serve a fresh Session without issuing a database SELECT. This is where tenant identity in cache keys and filter/mapping application must be confirmed.

## 8. Query Cache Is Not a Copy of Entity Cache

Query cache activates when configured in Hibernate and queries are marked cacheable:

~~~java
List<Product> products = session.createSelectionQuery(
    "from Product p where p.category = :category",
    Product.class
)
.setParameter("category", category)
.setCacheable(true)
.getResultList();
~~~

Query cache typically stores query results (often identifiers for entity queries) alongside invalidation timestamps/query spaces. Entity state may be resolved from L2 cache or the database depending on configuration.

Points to test:

- Same query with tenant A and tenant B.
- Same parameters with different filter values.
- Query cache hit after the first run.
- Data updates invalidate query results properly.
- Cache regions do not store sensitive results unsafely.
- How query cache and L2 cache behave when both are enabled.

Do not assume query cache keys contain only HQL text. Hibernate may incorporate parameters, enabled filters, and tenant context depending on implementation/version; **verify with integration tests on your running version**.

## 9. Cache Keys and Tenant Identifiers

With true Hibernate multi-tenancy, the tenant identifier forms part of cache identity/keys within Hibernate's multi-tenant machinery. This prevents identical entity IDs across two tenants from colliding as one cache entry when tenant context is set properly.

However, do not extrapolate that guarantee to applications that merely have a `tenant_id` column and a custom `@Filter`.

Two distinct designs:

1. **Hibernate multi-tenancy:** Tenant identifier participates in Session/tenant-aware loading and cache keys.
2. **Manual filter:** Entities are filtered by filter parameter, yet entity cache keys may depend strictly on whatever entity identity/tenant setup the mapping provides.

With manual filters, ensure primary key/identity and cache strategy cannot interpret the same key differently under varying filter parameters. If unproven, disable L2 cache on tenant-scoped data or use tenant-aware multi-tenancy/key design.

## 10. Testing L2 Cache Hits/Misses Properly

To prove caching actually operates:

1. Enable L2 cache and a matching provider.
2. Enable Hibernate statistics in tests.
3. Commit entity fixtures.
4. Clear/close the initial Session.
5. Load the entity in a new Session to warm the cache.
6. Close the Session.
7. Load again in a second Session.
8. Inspect hit/miss counts and SQL logs.
9. Repeat with another tenant.

Statistics example:

~~~java
Statistics statistics =
    sessionFactory.getStatistics();

statistics.clear();

// First load.
loadInNewSession(id);

// Subsequent load.
loadInAnotherSession(id);

long hits = statistics.getSecondLevelCacheHitCount();
long misses = statistics.getSecondLevelCacheMissCount();
long puts = statistics.getSecondLevelCachePutCount();
~~~

Statistics are `SessionFactory`-scoped and parallel tests can pollute them. Use isolated fixtures/workloads; never clear global statistics during production requests.

## 11. Cache Tests Must Separate L1 from L2

If loading the same entity twice in one Session:

~~~java
session.find(Product.class, id);
session.find(Product.class, id);
~~~

the second call hits L1. This **does not prove L2 cache works**.

To test L2:

~~~text
Session 1: load Product -> close
Session 2: load Product -> inspect L2 hit
Session 3: load Product -> inspect L2 hit
~~~

Ensure the entity is not evicted between calls, the transaction committed, and the cache provider did not invalidate entries due to concurrency strategy/locking.

## 12. Testing Entity Caches with Filter Parameters

A manual filter:

~~~java
@FilterDef(
    name = "tenantFilter",
    parameters = @ParamDef(name = "tenantId", type = String.class)
)
@Filter(
    name = "tenantFilter",
    condition = "tenant_id = :tenantId"
)
@Entity
public class Customer {
    @Id
    private Long id;

    @Column(name = "tenant_id")
    private String tenantId;
}
~~~

filters queries by tenant. Yet if entity cache lookup by ID omits the filter parameter from cache keys, cached entities can create bypasses or visibility differing from SQL queries.

**Never enable L2 cache on manual-filter tenant entities just because list queries pass.** Test `find`, `getReference`, associations, and warming L2 as tenant A then loading as tenant B. Without clear version/provider guarantees, disable L2 cache for that entity or use Hibernate tenant-aware identity.

## 13. Filters on Load-by-Key and applyToLoadByKey

Some Hibernate versions support `applyToLoadByKey` on filter definitions to apply filters to identifier/to-one loads accordingly.

Example for versions supporting this API:

~~~java
@FilterDef(
    name = "tenantFilter",
    parameters = @ParamDef(name = "tenantId", type = String.class),
    applyToLoadByKey = true
)
~~~

Key points:

- Check Javadocs for your exact Hibernate minor version; do not copy attributes unsupported by your version.
- Test `find()`/`getReference()` and to-one association loading separately.
- L2 cache can alter loading paths; do not judge solely by SQL filter behavior.
- Filters do not replace authorization/database enforcement.
- Never change filter tenant parameters within a Session that already loaded objects.

For strong isolation, discriminator multi-tenancy/DB-level controls are usually clearer than manually enabling a filter in every repository.

## 14. @TenantId for Discriminator-Based Multi-Tenancy

Hibernate supports discriminator-style tenant mapping via `@TenantId` in compatible versions:

~~~java
@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @TenantId
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    private String name;
}
~~~

Hibernate obtains the tenant identifier from the Session/tenant resolver and applies it to corresponding ORM SQL. The tenant column is managed by Hibernate per mapping/version; API requests should not arbitrarily assign tenant IDs.

Verify:

- Tenant identifier resolves accurately for the Session.
- INSERT binds the current tenant.
- SELECT/UPDATE/DELETE include matching predicates.
- Cache keys separate tenants.
- Associations cannot reference the wrong tenant.
- Native SQL and bulk operations enforce dedicated policies.

`@TenantId` is Hibernate-specific, not a Jakarta Persistence annotation.

## 15. Tenant Resolvers in Spring Applications

With Hibernate multi-tenancy, `CurrentTenantIdentifierResolver` pulls the tenant identifier from application context:

~~~java
public class RequestTenantResolver
        implements CurrentTenantIdentifierResolver<String> {

    @Override
    public String resolveCurrentTenantIdentifier() {
        return TenantContext.requireTenantId();
    }

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }
}
~~~

This is a skeleton; generic signatures and wiring must match your Hibernate version. `TenantContext` is an application-managed abstraction.

Resolvers do not authenticate users. Before setting tenant context, the application must authorize that the actor belongs to that tenant. Never trust a raw client-sent `X-Tenant-Id` header without authorization.

## 16. Opening Sessions with an Explicit Tenant Identifier

Hibernate's `SessionBuilder` accepts a tenant identifier:

~~~java
try (Session session = sessionFactory
        .withOptions()
        .tenantIdentifier("tenant-A")
        .openSession()) {
    // Handle only tenant-A unit of work.
}
~~~

This is handy in integration tests, background jobs, and tooling specifying tenants explicitly.

Never reuse a Session once a tenant is bound. Close the Session when the unit of work finishes; tenant identifiers cannot be safely toggled back and forth inside one persistence context.

## 17. Three Multi-Tenancy Strategies

| Strategy | Storage layout | Components to test |
|---|---|---|
| Database per tenant | Each tenant has its own database | Connection routing, credentials, pools, migrations |
| Schema per tenant | Each tenant has its own schema | Schema selection, connection/session reset, SQL qualification |
| Discriminator column | Shared tables with `tenant_id` | Tenant predicates, cache keys, composite constraints |

Database/schema separation creates stronger physical boundaries, yet faulty connection routing can still send requests to the wrong DB/schema. Discriminators share infrastructure more easily, yet every access path must apply tenant constraints properly.

## 18. Testing Discriminator Isolation

A fixture may have:

~~~sql
CREATE TABLE customer (
    id BIGINT NOT NULL,
    tenant_id VARCHAR(50) NOT NULL,
    name VARCHAR(200) NOT NULL,
    PRIMARY KEY (tenant_id, id)
);
~~~

Data:

~~~sql
INSERT INTO customer(tenant_id, id, name)
VALUES
    ('tenant-A', 1, 'Alice A'),
    ('tenant-B', 1, 'Bob B');
~~~

Two tenants share the same local ID yet hold distinct data. Tests open two Sessions with distinct tenant identifiers and load ID 1.

Expected outcomes:

- Tenant A sees Alice A.
- Tenant B sees Bob B.
- Neither Session receives the other tenant's object.
- L2 cache does not mix the two entries.
- Query cache does not return the other tenant's results.

Composite PK schemas illustrate a DB-level constraint; entity mappings/identifier strategies must match the project's Hibernate multi-tenancy setup. Do not copy this DDL if your project's entity `@Id`/tenant mapping lacks support for those semantics.

## 19. Testing Tenant ID Insertion

With `@TenantId`, verify inserts:

~~~java
try (Session session = openTenantSession("tenant-A")) {
    Transaction tx = session.beginTransaction();

    Customer customer = new Customer();
    customer.setName("Alice");

    session.persist(customer);
    tx.commit();
}
~~~

Then query the raw DB or use tenant A/B sessions to confirm `tenant_id` was written properly.

Never let clients submit arbitrary `tenantId` values bound directly onto entities. When Hibernate manages the tenant field, the application derives the tenant from the authenticated context and lets the ORM assign it per version contract.

## 20. Testing Updates/Deletes Do Not Cross Tenant Boundaries

A negative test must cover both reads and writes:

- Tenant A loads row A and updates it.
- Tenant B attempts to load the same local ID.
- Tenant B attempts to update/delete A's ID.
- Confirm DB row A is unchanged by B's request.
- Check affected row count and transaction outcome.
- Check whether bulk DML includes tenant predicates.

Do not only assert that queries return empty. An UPDATE path lacking a tenant predicate can corrupt data even when SELECTs filter properly.

With database discriminators, primary keys/unique constraints should include the tenant whenever IDs are only tenant-unique. Foreign keys must guarantee associations cannot point cross-tenant.

## 21. Composite Unique Constraints and Foreign Keys

If a business key is unique only within one organization:

~~~sql
CREATE UNIQUE INDEX uq_customer_tenant_email
ON customer(tenant_id, lower(email));
~~~

If Order references Customer in the same tenant, a DB design can use a composite FK:

~~~sql
ALTER TABLE customer
    ADD CONSTRAINT uq_customer_tenant_id
    UNIQUE (tenant_id, id);

ALTER TABLE orders
    ADD CONSTRAINT fk_order_customer_same_tenant
    FOREIGN KEY (tenant_id, customer_id)
    REFERENCES customer(tenant_id, id);
~~~

This lets the DB block a tenant A Order from referencing a tenant B Customer even if application mappings have a bug.

ORM association mappings for composite foreign keys must be modeled accurately; if mappings use only `customer_id`, DB composite constraints may require extra column mappings and migrations. This is a valuable defense-in-depth layer.

## 22. Testing Association and Collection Isolation

An entity may be properly filtered at the root query yet leak data via associations if FK/tenant mappings are wrong.

Test these paths:

~~~java
Order order = session.find(Order.class, orderId);
Customer customer = order.getCustomer();

List<OrderLine> lines = order.getLines();
~~~

For tenant A, confirm:

- Customer belongs to A.
- Lines belong to A.
- Child rows carry matching `tenant_id`.
- No foreign key points to tenant B.
- Lazy initialization still runs under the same tenant context.
- Fetch joins/entity graphs yield equivalent results.

Add tests for `ManyToMany`, join tables, and collection tables: tenant columns must be part of association keys/constraints if relationships are tenant-partitioned.

## 23. Query Cache Across Two Tenants

Choose a cacheable HQL query:

~~~java
List<Customer> findActiveCustomers(Session session) {
    return session.createSelectionQuery(
        "from Customer c where c.active = true order by c.id",
        Customer.class
    )
    .setCacheable(true)
    .getResultList();
}
~~~

Run:

1. Tenant A session calls the query initially.
2. Tenant B session calls the exact same query, HQL, and parameters.
3. Tenant A session calls it again.
4. Check results per tenant.
5. Check query-cache hits/misses.
6. Repeat after updating tenant A's data.

Hibernate has specific tenant-context and query/cache-key logic in multi-tenancy; still test against your exact version, cache provider, and query plan. Never guess from HQL text alone whether entries collide or separate cleanly in custom configurations.

## 24. Query Parameters and Enabled Filters in Cache

Queries can depend on:

- HQL/SQL string.
- Query parameters.
- Pagination/sort options.
- Enabled filter names and parameter values.
- Tenant identifier.
- Query spaces/data invalidation.
- Cache region/provider behavior.

With manual filters, prove differing tenant parameters never receive each other's cached results. Without verified behavior, do not cache tenant-scoped queries until a safe strategy is in place.

When testing, never reuse one Session that already warmed the query cache and L1 cache and conclude query cache keys work. Use a fresh Session each run while sharing the `SessionFactory`/cache provider.

## 25. Entity L2 Cache and Manual Filters

Suppose `Customer` has a global numeric ID and a manual filter `tenant_id=:tenantId`. If entity cache keys omit filter parameters, caching entities by ID may not reflect the filter's tenant scope.

Safe designs require one of:

- Using Hibernate multi-tenancy so tenant identifiers enter cache identity.
- Embedding the tenant discriminator in the entity identifier per mapping/DB identity.
- Disabling L2 cache on tenant-scoped entities until key isolation is proven.
- Partitioning cache regions/providers/keys per tenant when supported and tested by the architecture.

Never rely on a list-query test to conclude `find(Customer.class, id)` is safe with L2 cache enabled.

## 26. Caching Collection Associations

Hibernate can cache collection state separately when marked cacheable and supported by the provider.

~~~java
@OneToMany(mappedBy = "customer")
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "sales.customer-orders"
)
private Set<Order> orders;
~~~

If collections are tenant-partitioned, verify:

- Does owner entity identity include a tenant dimension?
- Does the collection cache key retain tenant identity?
- Do association rows include matching tenant columns/constraints?
- Does collection invalidation trigger when adding/removing children?
- Does native/bulk DML leave the collection cache stale?
- Can request B receive a collection warmed by A?

When uncertain, disable collection caching on tenant-sensitive associations until tests prove safety.

## 27. Evicting Cache at the Right Scope in Tests

Hibernate's Cache API can evict entity/collection/query regions at multiple granularities. Example:

~~~java
SessionFactory sessionFactory = ...;

sessionFactory.getCache()
    .evictEntityData(Customer.class);

sessionFactory.getCache()
    .evictCollectionData(Customer.class.getName() + ".orders");

sessionFactory.getCache()
    .evictQueryRegions();
~~~

Collection role names follow `entityName.collectionName` and must match actual mappings. Overloads by entity ID/region vary by version.

Use eviction to isolate tests or handle deliberate cache invalidation; **never call evict-all after every request** to dodge isolation bugs. Eviction can mask a cache-key bug rather than fixing its root cause.

## 28. Cache Invalidation After Updates

Test cycle:

1. Tenant A loads Customer into L2.
2. A new transaction updates Customer.
3. Commit.
4. A third Session reloads.
5. Verify the new value.
6. Tenant B loads the same key/local ID.
7. Confirm B never receives A's data.

Concurrency strategies govern consistency semantics:

- `READ_ONLY`: fits immutable/non-updated data.
- `READ_WRITE`: coordinates cache locking/soft locks per provider.
- `NONSTRICT_READ_WRITE`: permits a stale-data window.
- `TRANSACTIONAL`: depends on cache provider/transaction integration.

Select strategies based on consistency requirements and real providers. Never treat cache modes as authorization mechanisms.

## 29. Native SQL Can Bypass Filters/Tenant Restrictions

Example:

~~~java
entityManager.createNativeQuery(
    "select * from customer where id = :id"
)
.setParameter("id", id)
.getResultList();
~~~

Application-written native SQL must not be assumed to inherit entity-level `@Filter`s or discriminator predicates like Hibernate-generated HQL.

When using native SQL:

- Add explicit tenant predicates where required.
- Bind tenant IDs from trusted server-side authenticated context.
- Never accept tenant IDs from unverified client inputs.
- Check SQL views/RLS/database permissions.
- Test both reads and mutations.
- Inspect whether native queries affect entity/cache states.

A single native query missing `tenant_id` can leak data even when every JPQL repository is sound.

## 30. Bulk HQL/JPQL DML and Tenant Isolation

Bulk mutation:

~~~java
int changed = entityManager.createQuery(
    """
    update Customer c
    set c.active = false
    where c.lastSeenAt < :cutoff
    """
)
.setParameter("cutoff", cutoff)
.executeUpdate();
~~~

With discriminator multi-tenancy, Hibernate may inject tenant restrictions into certain ORM-generated mutation paths per mapping/version. Still, never assume every HQL/native/bulk query is guarded identically to entity dirty checking.

Check generated SQL and row counts. When a command must affect only the current tenant, verify predicates/tenant policies against the DB. Bulk DML also bypasses per-entity callbacks/dirty checking and can leave L1/L2/query caches stale.

## 31. Schema-Per-Tenant Isolation

With schema-per-tenant:

~~~text
tenant_A.customer
tenant_A.orders

tenant_B.customer
tenant_B.orders
~~~

Tenant routing may use `MultiTenantConnectionProvider` or matching integrations. When borrowing a connection from the pool, the system must select the exact schema.

Tests must verify:

- Session A obtains connection/schema A.
- Session B obtains connection/schema B.
- A connection returned to the pool and reused does not keep the previous schema.
- `search_path`/schema state resets on connection release.
- Transaction rollbacks do not leak session settings to the next borrower.
- Migrations run across all tenant schemas.
- Native SQL never hard-codes another schema.

Schema separation is unsafe if pooled connection session state leaks or routing resolvers return the wrong tenant.

## 32. Database-Per-Tenant Isolation

With database-per-tenant:

- Tenant resolver maps to database/connection provider.
- Credentials/connection pools may be separate or managed per strategy.
- Migrations must stay synchronized.
- Failover/rotation/connection limits must be managed.
- Background jobs must open Sessions with the right tenant identifier.

Test that one tenant cannot accidentally query another tenant's DB. Put distinct marker values in each database and assert actual connection metadata/schema/database identity where suitable.

Do not only test that the resolver returns the right tenant string; verify the **actual connection** points to the right database.

## 33. Pooled Connections and Session State Leakage

Database sessions can hold state such as:

- Current schema/`search_path`.
- Role.
- Session variables.
- Timezone.
- RLS context variables.
- Temporary tables.
- Isolation/session settings.

If a connection returns to the pool without resetting state, the next request can inherit tenant A's settings inside request B.

An integration test should:

1. Borrow a connection under tenant A.
2. Set schema/tenant session state the way the application does.
3. Return the connection.
4. Borrow a connection again (deliberately keep pool size small to encourage reuse).
5. Confirm tenant B gets clean state with zero remnants of A.
6. Repeat when exceptions/rollbacks occur.

Prefer transaction-local settings where supported by the DB and guarantee cleanup across all paths. Never use session-level `SET` without guaranteed resets.

## 34. Row-Level Security Is a Separate DB Layer

PostgreSQL Row-Level Security can enforce tenant predicates inside the database:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_orders_policy
ON orders
USING (tenant_id = current_setting('app.tenant_id')::text)
WITH CHECK (tenant_id = current_setting('app.tenant_id')::text);
~~~

This is an illustrative snippet; real setups must handle `missing_ok`, role bypass, connection/session variables, migration owner privileges, and transaction context.

Test:

- Does RLS actually apply to the application runtime role?
- Can tenant A SELECT/UPDATE/INSERT tenant B rows?
- Never use superuser/`BYPASSRLS` in application tests.
- Is tenant context set before queries and reset cleanly?
- Does the connection pool retain session variables from prior requests?
- Does native SQL also obey policies?
- Do error/rollback paths still execute cleanup?

RLS provides valuable defense-in-depth; Hibernate filters do not replace it.

## 35. Tenant Context and Thread-Local

Many apps use a context holder:

~~~java
public final class TenantContext {

    private static final ThreadLocal<String> CURRENT =
        new ThreadLocal<>();

    public static void set(String tenantId) {
        CURRENT.set(tenantId);
    }

    public static String requireTenantId() {
        String tenantId = CURRENT.get();
        if (tenantId == null) {
            throw new IllegalStateException("Tenant context missing");
        }
        return tenantId;
    }

    public static void clear() {
        CURRENT.remove();
    }
}
~~~

HTTP filters/interceptors can set context after authentication and clear it in `finally`:

~~~java
try {
    TenantContext.set(authenticatedTenantId);
    chain.doFilter(request, response);
} finally {
    TenantContext.clear();
}
~~~

Never populate tenant context from raw un-authorized headers. Use `remove()` so thread-pool reuse cannot leak tenant IDs to subsequent requests.

## 36. Async Executors Do Not Automatically Carry Tenant Context

~~~java
TenantContext.set("tenant-A");

executor.execute(() -> {
    // Do not assume TenantContext here is tenant-A.
});
~~~

Thread pools have independent threads and can retain stale context from previous tasks if cleanup fails.

Safe practices:

- Pass the authorized tenant ID explicitly into the command/task.
- Use a context propagation mechanism suited to Spring/Micrometer.
- Set context at task start and clear inside `finally`.
- Never pass an EntityManager/Session to another thread.
- Open a fresh transaction and Session inside the worker.
- Test exception/rejection/cancellation paths.

Trace context propagation and tenant context propagation are separate concerns; one working does not prove the other works.

## 37. Message Consumers and Scheduled Jobs

A message may carry a routing tenant identifier, yet the consumer must still verify its origin and message contract.

~~~java
public void handle(OrderEvent event) {
    String tenantId = tenantResolver.resolveAuthorizedTenant(event);

    try {
        TenantContext.set(tenantId);
        processInNewTransaction(event);
    } finally {
        TenantContext.clear();
    }
}
~~~

`resolveAuthorizedTenant` is application logic you must implement. Never trust payload `tenantId` if producers/transports are unauthenticated.

For scheduled jobs, iterate over tenants cleanly:

- Open a separate Session/transaction per tenant/chunk.
- Never reuse one Session across tenants.
- Record checkpoints with the tenant ID.
- Scope retries strictly to the corresponding tenant.
- Log/emit metrics with pseudonymous or low-cardinality tenant categories to avoid cardinality explosions.

## 38. Testing Tenant Isolation Across HTTP Boundaries

Integration tests should invoke APIs with each tenant's credentials/tokens, not only call repositories directly.

Example:

~~~text
GET /api/customers/1
Authorization: Bearer token-A
-> tenant A's customer

GET /api/customers/1
Authorization: Bearer token-B
-> tenant B's customer or 404/403 per API contract
~~~

Test scenarios:

- Tenant A reads resource A: succeeds.
- Tenant B reads resource A: denied/not found per policy.
- Tenant B modifies resource A: DB unchanged.
- Tenant A cannot link an association to resource B.
- Missing/invalid tenant context: fails closed.
- Failed requests still clear context before the next request.
- Cache warmed by A never exposes A's data to B.

Whether to return 404 or 403 is an API/security policy choice; what matters is zero data leakage and zero side effects.

## 39. Testing Query Cache with Two Tenants and Identical Parameters

Minimal scenario:

~~~java
@Test
void queryCacheDoesNotMixTenants() {
    List<Customer> a = runCachedQuery("tenant-A", "ACTIVE");
    List<Customer> b = runCachedQuery("tenant-B", "ACTIVE");

    assertThat(a).allMatch(c -> c.getTenantId().equals("tenant-A"));
    assertThat(b).allMatch(c -> c.getTenantId().equals("tenant-B"));
}
~~~

`runCachedQuery` must open a tenant-specific Session/EntityManager, run a cacheable query, and close the context each time.

To test more thoroughly:

1. Warm cache with A.
2. Run B for the first time.
3. Run A again.
4. Run B again.
5. Verify identifiers, names, and query-cache hit/miss counts.
6. Repeat with matching local IDs across both tenants.
7. Repeat after updates/eviction.

Do not only assert sizes; both tenants might return equal row counts while data is swapped.

## 40. Testing L2 Cache Across Tenant Switches

Scenario:

~~~text
1. Session tenant-A: load entity ID 1, warm L2.
2. Close Session A.
3. Session tenant-B: load entity ID 1.
4. Assert B receives B's row or not-found per schema.
5. Inspect L2 hits/misses and SQL logs.
6. Reverse order: warm B, then load A.
~~~

This test is critical if IDs are only tenant-unique or manual filters are used.

With Hibernate `@TenantId`/native multi-tenancy, confirm tenant identifiers actually enter cache identity. With custom filters, never assume L2 cache understands filter parameters; consider disabling L2 or designing tenant-aware keys/identifiers.

## 41. Testing L1 Cache and Filter Parameter Changes

With manual filters, write a negative test illustrating why you must never switch tenants inside the same Session:

~~~java
try (Session session = sessionFactory.openSession()) {
    session.enableFilter("tenantFilter")
        .setParameter("tenantId", "tenant-A");

    Customer a = loadCustomer(session, idA);

    // Do not switch to tenant-B and reuse this Session.
    // This misuse must be banned from production design.
}
~~~

Proper tests open a separate Session B. To test application guards, assert that tenant context cannot switch while a persistence context remains active.

Do not write tests expecting Hibernate to auto-detach or re-filter L1 objects when filter parameters change; that is not a safe contract.

## 42. Testing Filters on Associations and Load-by-Key

Build a graph:

~~~text
Tenant A Customer 1
    └── Order 10
          └── Lines ...

Tenant B Customer 1
    └── Order 10
          └── Lines ...
~~~

For each tenant Session, test:

- Root entity query.
- `find()` by ID.
- `getReference()` + initialization.
- Loading to-one Customer.
- Loading one-to-many Orders/Lines.
- Fetch joins.
- EntityGraphs.
- Collection caches if enabled.

Specifically with `@FilterDef(applyToLoadByKey=true)` if supported by your version, confirm the option takes effect on direct fetch paths. Tests must not inspect one association alone and assume the whole graph is safe.

## 43. Testing Native SQL and JDBC Bypasses

Write a negative/control test:

~~~java
List<?> unsafe = entityManager.createNativeQuery(
    "select id, tenant_id, name from customer"
).getResultList();
~~~

This SQL deliberately omits a tenant predicate. Unless DB RLS is active, it returns rows across multiple tenants. This proves ORM filters are not a DB security boundary.

Then test a query binding the predicate:

~~~java
List<?> safe = entityManager.createNativeQuery(
    """
    select id, tenant_id, name
    from customer
    where tenant_id = :tenantId
    """
)
.setParameter("tenantId", authenticatedTenantId)
.getResultList();
~~~

In production, prefer database RLS/permissions when every SQL path must be enforced. Never copy tenant IDs from request bodies; pull from trusted authenticated context.

## 44. Testing Bulk Mutations and Affected Row Counts

A bulk UPDATE lacking a tenant predicate can mutate multiple organizations:

~~~sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE created_at < :cutoff;
~~~

Tests must check:

- Tenant A updates only A.
- Tenant B remains untouched.
- Row count equals matching records for that tenant.
- Errors/rollbacks leave no partial unintended writes.
- L1/L2/query caches are cleared/evicted when bulk DML bypasses ORM state.
- Generated SQL contains tenant conditions per strategy/version.

For native DML, add explicit tenant predicates and DB policies. For ORM-generated HQL, inspect actual SQL generated by your Hibernate version.

## 45. Testing Cache Invalidation After Native/Bulk DML

Native SQL and bulk DML can bypass managed entity lifecycles. When caches are enabled:

1. Warm L2 entity cache.
2. Warm query cache.
3. Update row via native SQL or bulk HQL.
4. Open a fresh Session.
5. Check entity state.
6. Check query results.
7. Evict entity/collection/query regions per policy.
8. Repeat under the other tenant.

Do not use global eviction as a band-aid hiding invalidation bugs. Identify which cache regions are impacted and choose targeted invalidation. Hibernate may track HQL query spaces, yet does not automatically know about external SQL running over another connection.

## 46. Cache Invalidation and Transaction Commit

Do not treat cache updates/evictions as finalized before transaction commit. Cache concurrency strategies/providers have their own transaction coordination.

Test:

- Transaction A updates without committing.
- Transaction B reads.
- Transaction A commits/rolls back.
- Session C re-reads.
- Observe L2 state and DB state per isolation/cache strategy.

Expectations differ across `READ_WRITE`, `NONSTRICT_READ_WRITE`, and `TRANSACTIONAL`. Never write tests demanding linearizable reads from a strategy configured as eventual/non-strict.

## 47. Testing Schema-Per-Tenant Connection Routing

With schemas A/B, create identical table names holding distinct marker data:

~~~sql
CREATE SCHEMA tenant_a;
CREATE SCHEMA tenant_b;

CREATE TABLE tenant_a.marker (value VARCHAR(40));
CREATE TABLE tenant_b.marker (value VARCHAR(40));

INSERT INTO tenant_a.marker VALUES ('A');
INSERT INTO tenant_b.marker VALUES ('B');
~~~

Through the connection provider/Session for tenant A/B, query the marker and assert exact results.

Then test reusing the same pooled connection when possible:

- A queries.
- Release connection.
- B queries.
- A queries again.
- Force exceptions/rollbacks between runs.
- Inspect schema/session state after release.

Testing only the resolver string is insufficient; test real connections and real schemas.

## 48. Testing Database-Per-Tenant Routing

Use two DBs/containers or two databases inside one PostgreSQL container:

- Tenant A database holds marker `A`.
- Tenant B database holds marker `B`.
- Tenant resolver maps tenant → datasource/provider accurately.
- Open Sessions per tenant.
- Check connection metadata/markers.
- Test non-existent tenant: fails closed.
- Test provider failure: never silently falls back to a default tenant.

Do not configure an arbitrary default tenant in production; fallbacks can turn missing-context bugs into cross-organization breaches.

## 49. Testing Connection Pool State Reset

When using PostgreSQL `search_path` or RLS session variables:

- Determine whether state uses `SET`, `SET LOCAL`, or connection init SQL.
- Verify state resets when connections return to the pool.
- Test both exceptions and transaction rollbacks.
- Deliberately use a small pool to force connection reuse.
- Run two tenants concurrently and confirm zero cross-talk.
- Do not test only sequentially when production concurrency is a major factor.

A session-state leak may rarely show up in unit tests yet cause data leaks under real load.

## 50. Testing Concurrency Across Tenants

Use barriers/latches to interleave execution:

~~~text
Thread A: set tenant-A -> open Session A -> wait
Thread B: set tenant-B -> open Session B -> query
Thread A: resume -> query
Thread B: finish -> clear context
Thread A: finish -> clear context
~~~

Assertions:

- Each thread keeps its own tenant context.
- Sessions open under the exact intended tenant.
- No shared EntityManager/Session.
- No leaked ThreadLocal after task completion.
- Request B never reads A's marker.
- Exceptions/cancellations never skip cleanup.

Tests must control executors and cleanup; never use `Thread.sleep()` hoping to hit a race condition reliably.

## 51. Testing That Missing Tenant Context Fails Closed

If `TenantContext` lacks a tenant:

~~~java
assertThrows(
    IllegalStateException.class,
    () -> tenantResolver.resolveCurrentTenantIdentifier()
);
~~~

Never pick a default tenant automatically in sensitive multi-tenant apps unless it is an explicit system tenant governed by its own policy.

Test:

- Request without a tenant claim.
- Token lacking tenant permission.
- Non-existent tenant ID.
- Background task missing context.
- Consumer receiving an invalid event.
- Resolver throwing an exception.
- No connection/session routes to a default tenant unintentionally.

## 52. Testing That Tenant Context Does Not Leak After Exceptions

~~~java
try {
    TenantContext.set("tenant-A");
    service.process();
} finally {
    TenantContext.clear();
}
~~~

Write a test forcing `service.process()` to throw an exception, then reuse the same executor thread for task B and verify context B initializes cleanly without leftovers from A.

Use a single-threaded executor to force worker-thread reuse in tests. This detects ThreadLocal leaks far better than tests spawning a fresh thread each time.

## 53. Testing with Testcontainers and a Production-Like Database

H2 can cover basic JPA tests, yet inadequately represents multi-tenancy/cache semantics:

- Schema switching and `search_path`.
- RLS policies.
- Native SQL/dialects.
- Composite FKs/partial indexes.
- Session variables.
- Timestamp/locking behavior.
- JDBC connection pool state.
- Database-specific cache/query invalidation interactions.

Use Testcontainers with a DB engine/version matching production. If production uses PostgreSQL, test schemas, RLS, native SQL, and pools on PostgreSQL rather than H2 alone.

Cache providers should also match or closely mirror production; testing with simple in-memory providers does not prove clustered/distributed cache behavior.

## 54. Example Spring Integration Test Structure

Tests can use `@SpringBootTest` or `@DataJpaTest` with Testcontainers:

~~~java
@Testcontainers
@SpringBootTest
class TenantIsolationIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Configure datasource/container and run real migrations.
    // Open tenant-specific sessions or request contexts.
}
~~~

Spring Boot/Testcontainers wiring can use `@DynamicPropertySource` or `@ServiceConnection` depending on version. Ensure tests execute real migrations and accurate Hibernate schema validation.

If test transactions auto-roll back at method end, commit/cache behavior can be masked. For L2/query cache tests, commit fixtures explicitly in a setup transaction, then open fresh Sessions for assertions.

## 55. Testing L2 Cache with Statistics

Hibernate Statistics helps observe cache behavior:

~~~java
Statistics stats = sessionFactory.getStatistics();
stats.clear();

loadInTenant("tenant-A", customerId);
loadInTenant("tenant-A", customerId);

long hits = stats.getSecondLevelCacheHitCount();
long misses = stats.getSecondLevelCacheMissCount();
long queryHits = stats.getQueryCacheHitCount();
long queryMisses = stats.getQueryCacheMissCount();
~~~

Exact methods/metrics and statistics APIs vary across Hibernate versions. Enable statistics in test profiles; they carry overhead and are `SessionFactory`-wide counters.

Combine statistics with SQL logs and result assertions. A cache hit does not prove the right tenant; always inspect returned payloads.

## 56. Testing Invalidation Per Cache Region

When updating Customer:

- Entity region `customers`.
- Collection region `customer-orders`.
- Query region `active-customers`.
- Natural ID cache if present.
- Other cache regions holding dependent data.

Test ORM updates and native SQL updates separately. Bulk/native paths may require explicit eviction; never assume Hibernate knows when external writers modified rows.

Avoid calling `evictAllRegions()` in every test setup when tests verify cache hits or invalidation. Evict specific regions intentionally only at fixture boundaries.

## 57. Natural ID Cache Also Needs Tenant-Aware Tests

If an entity uses `@NaturalId`:

~~~java
@NaturalId
@Column(name = "external_code")
private String externalCode;
~~~

and `external_code` is unique only per tenant, the schema constraint should be:

~~~sql
UNIQUE (tenant_id, external_code)
~~~

Test `byNaturalId()` under tenants A and B with the same external code, warming the natural-ID cache from A before loading B.

Do not declare a business key globally unique if the domain guarantees uniqueness only per tenant. Cache and natural-ID lookups must match the real identity model.

## 58. Cache Region Naming and Operational Isolation

Regions can be named explicitly:

~~~java
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "tenant-data.customers"
)
~~~

Region names alone do not isolate tenants. If all tenants share one region, cache keys/providers must include an appropriate tenant dimension.

If choosing separate regions per tenant, evaluate region counts, memory, eviction, cluster invalidation, and lifecycle when tenants are added/removed. Never create regions arbitrarily per request if the cache provider is not designed for that cardinality.

## 59. Negative Tests Are Crucial Evidence

Alongside happy paths, write tests attempting cross-tenant access:

| Operation | Tenant A | Tenant B attempting to access A |
|---|---|---|
| Query list | Sees only A | Does not see A |
| Find by ID | Loads A | Not found/denied per contract |
| To-one association | Target A | Cannot resolve target A |
| Collection | A's children | Does not see A's children |
| Query cache | A's results | Never receives A's results |
| L2 cache | Entity A | Never receives A's state |
| Native SQL | Has tenant predicate/RLS | Cannot bypass policy |
| Bulk update | Modifies only A | Does not modify A |
| Insert FK | Links A→A | Cannot link A→B |
| Async task | Context A | Does not leak context to B |

Do not assert only the exception. Inspect DB state afterward to prove failed operations caused zero side effects.

## 60. Measuring and Observing Cache/Filter Behavior

Useful signals:

- Hibernate L2 cache hits/misses/puts.
- Query cache hits/misses/puts.
- Entity/collection load counts.
- SQL query counts and durations.
- Connection pool active/pending/acquire metrics.
- Tenant routing/connection schema metadata.
- Filter enabled state at boundaries if instrumented.
- Error counts by low-cardinality tenant category.
- Cross-tenant authorization denials.

Never put unbounded tenant IDs into metric labels. Use structured logs/traces with access controls and pseudonymous tenant keys for investigation.

## 61. SQL Logging to Confirm Tenant Predicates

In tests:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Inspect:

- Does SELECT include the `tenant_id` predicate?
- Does INSERT write the right `tenant_id`?
- Do UPDATE/DELETE include tenant restrictions?
- Do lazy association loads include tenant conditions?
- Does schema/database routing point to the right target?
- Does native SQL omit tenant conditions?

Bind logs can expose sensitive data; use synthetic data or redaction in test/staging. SQL logs are not a security control and do not replace negative tests.

## 62. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only list queries | Misses find/associations/caches | Test all load paths |
| Switching tenant filters in one Session | L1 retains old objects | Dedicated Session per tenant |
| Assuming filter params always enter cache keys | Cross-scope cache hits possible | Tenant-aware identity or disable L2 |
| Warming cache for one tenant only | Misses A/B collisions | Test warm A then B and reverse |
| Using H2 for schema/RLS tests | Fails to reproduce DB semantics | Production-like DB Testcontainers |
| Native SQL omitting tenant predicate | Data leak | RLS/explicit trusted predicates |
| Bulk updates unscoped by tenant | Mutates multiple organizations | Test affected rows and DB policies |
| Uncleared ThreadLocal | Tenant context leak | `try`/`finally` + thread-reuse test |
| Async task using caller's Session | Session is not thread-safe | Fresh Session/transaction |
| Pooled connection keeping old `search_path` | Queries wrong tenant schema | Reset/transaction-local state |
| Global cache eviction hiding bugs | Masks invalidation flaws | Test exact region/key lifecycles |
| Asserting only result counts | Can return wrong tenant's rows of same count | Assert tenant markers/business values |
| Falling back to default tenant on missing context | Wrong-organization access | Fail closed |
| FK on `customer_id` alone | Cross-tenant associations | Composite FK `tenant_id` + `id` |
| Trusting client trace/tenant headers | Tenant spoofing | Resolve from authenticated principal |

## 63. Runbook for Investigating Suspected Cache Data Leaks

1. Record request, tenant context, resource ID, and timestamp.
2. Identify tenant from authenticated principal, not merely headers/logs.
3. Check which tenant opened the Session/EntityManager.
4. Determine whether the data came from L1, L2, query cache, or SQL.
5. Capture redacted SQL/bind values and inspect tenant predicates.
6. Temporarily evict the targeted cache region in a controlled environment to confirm cache involvement; never treat eviction as the permanent fix.
7. Replay A→B and B→A in fresh Sessions.
8. Inspect direct find, proxies, to-ones, collections, and native/bulk paths.
9. Inspect connection routing/schemas/session state.
10. Inspect DB constraints/RLS and raw rows.
11. Add a regression test reproducing the leaky path.
12. If real data exposure is possible, follow your organization's incident/security response process.

## 64. Checklist Before Enabling Caching in a Multi-Tenant System

**Tenant context**

- [ ] Is tenant authenticated from identity/authorization context?
- [ ] Does each Session hold one immutable tenant?
- [ ] Does missing tenant fail closed?
- [ ] Is `ThreadLocal` cleared in `finally`?
- [ ] Do async/consumer/scheduled jobs open dedicated Sessions?
- [ ] Is connection/schema state reset?

**ORM filters and multi-tenancy**

- [ ] Was `@TenantId`, filter, or schema/database strategy explicitly chosen?
- [ ] Is load-by-ID/to-one behavior tested?
- [ ] Is `applyToLoadByKey` verified against the exact Hibernate version if used?
- [ ] Do native SQL and bulk DML enforce tenant policies?
- [ ] Do associations/collections/join tables maintain tenant integrity?
- [ ] Are composite unique/FK constraints in place?

**Cache**

- [ ] Is L1 never shared across tenants?
- [ ] Do L2 entity keys include a tenant dimension if needed?
- [ ] Is manual filter + L2 cache proven safe or is cache disabled?
- [ ] Does query cache separate tenant/filter parameters?
- [ ] Are collection/natural-ID caches tested?
- [ ] Is update/native DML invalidation explicit?
- [ ] Does the test cache provider/config match production closely enough?

**Testing**

- [ ] Are A→B and B→A warm-cache tests present?
- [ ] Same local ID across two tenants?
- [ ] List queries, find, proxies, associations, and collections?
- [ ] Native SQL and bulk updates/deletes?
- [ ] Concurrent requests/pooled connection reuse?
- [ ] RLS/connection routing on a real DB if used?
- [ ] DB state assertions after unauthorized writes?

## 65. Hands-On Exercises

1. Create two tenants sharing the same local customer ID with different names; test queries and `find` in separate Sessions.
2. Enable L2 cache on Customer; warm tenant A then load tenant B, inspecting cache hits/misses and returned data.
3. Build a manual `@Filter` on `tenantId`; test load-by-ID with `applyToLoadByKey` if supported by your version.
4. Enable query cache for the same HQL, run A/B/A/B sequentially with identical parameters, and assert exact tenant values.
5. Cache a `Customer.orders` collection; attempt loading the other tenant's collection.
6. Write native SQL omitting the tenant predicate and prove ORM filters do not automatically rewrite native query text.
7. Write a bulk update and verify row counts/DB state across both tenants.
8. Create a composite FK `tenant_id`/`customer_id` and attempt inserting a cross-tenant association.
9. Configure schema-per-tenant; test pooled connection reuse and `search_path` resets.
10. Use PostgreSQL Testcontainers to test RLS under a non-superuser application role.
11. Use a single-threaded executor, force an exception in tenant A's task, then run tenant B's task to detect `ThreadLocal` leaks.
12. Run two tenants concurrently with latches; confirm zero Session/tenant context sharing.
13. Test cache invalidation after ORM updates and native SQL updates.
14. Add a negative API test: token B reading/modifying A's resource must fail with zero DB changes.
15. Prototype separate cache regions per tenant and evaluate memory/cardinality trade-offs.

## 66. Decision Flow Diagram

~~~mermaid
flowchart TD
    A["Multi-tenant app needs caching enabled"] --> B{"Where is tenant isolation enforced?"}
    B -- "Hibernate discriminator" --> C["@TenantId / tenant-aware Session"]
    B -- "Manual tenant filter" --> D["@Filter + trusted tenant parameter"]
    B -- "Schema/database" --> E["Connection routing + state reset"]
    C --> F{"L2/query cache enabled?"}
    D --> F
    E --> F
    F -- "No" --> G["Test L1, SQL, tenant boundaries"]
    F -- "Yes" --> H["Test tenant-aware cache keys"]
    H --> I["Warm A -> load B -> warm B -> load A"]
    G --> J["Test find, associations, native, bulk"]
    I --> J
    J --> K["Test concurrency, pool reuse, RLS/constraints"]
    K --> L["Enable in production only when negative tests pass"]
~~~

## 67. Official References

- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html) — second-level cache, query cache, filters, multi-tenancy, and tenant identifiers.
- [Hibernate ORM Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/) — `@TenantId`, `@FilterDef`, `@Filter`, cache annotations, and `SessionBuilder` APIs per version.
- [Hibernate ORM Introduction](https://docs.hibernate.org/orm/current/introduction/html_single/) — persistence context, Session lifecycle, and multi-tenancy concepts.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — `EntityManager`, persistence context, caching hints, and mapping contracts.
- [Testcontainers Documentation](https://java.testcontainers.org/) — database containers for integration testing.
- [PostgreSQL Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) — RLS policies, `USING`/`WITH CHECK`, and role behavior.
- [PostgreSQL Connection Settings](https://www.postgresql.org/docs/current/runtime-config-client.html) — session settings/timezones and connection behavior.

Pages labeled `current` may describe newer Hibernate releases than your application. Check the Javadocs for your exact minor version, especially for `@TenantId`, `applyToLoadByKey`, cache providers, and tenant connection APIs.

## 68. Summary

**Testing caching, filters, and tenant isolation must prove data cannot cross organization boundaries along any access path.**

- **L1 cache** is tied to one Session; never change tenant context or share Sessions across tenants.
- **L2 cache** spans Sessions; enable for tenant data only when cache identities/keys carry a tenant dimension or a proven safe strategy exists.
- **Query cache** must be tested with identical queries/parameters across distinct tenants and filter values.
- **Manual `@Filter`** filters ORM queries, yet load-by-ID, associations, and caches require separate tests; never use filters as a security boundary.
- **`@TenantId` and Hibernate multi-tenancy** integrate tenant identifiers into ORM identity/loading/cache semantics per version; still control native SQL and connection routing.
- **Schema/database-per-tenant** must test pooled connection reuse, schema resets, and real routing.
- **Database constraints/RLS** provide protection beyond the ORM; test under the real application role.
- **Async/message jobs** need deliberate tenant context propagation and fresh Sessions/transactions.
- **Negative tests**—A→B, B→A, identical IDs, warm caches, native/bulk writes, and concurrency—provide the strongest evidence.

Verify in order: **tenant authentication → Session boundary → SQL/filters → cache keys/hits → association/native paths → database constraints → pooled connection/async contexts**. One list query returning the right rows never proves the entire application is safely isolated.
