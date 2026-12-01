# Fetch Join, Entity Graph, DTO Projection, and Overfetching Overhead

## Learning Objectives

After this lesson, you can:

- Explain how fetch strategies in JPA/Hibernate determine SQL query counts, rows transferred, and objects allocated in a Java application.
- Identify N+1 queries, underfetching, and overfetching across entity associations.
- Choose `JOIN FETCH`, `EntityGraph`, DTO projections, or batch fetching based on each use case's requirements.
- Avoid row multiplication, Cartesian multiplication, and collection pagination pitfalls.
- Measure query counts, rows returned, bytes transferred, JDBC timings, execution plans, heap allocation, and p95/p99.
- Design fetch plans that reduce round trips while preserving business semantics and memory bounds.

## 1. Why Do Fetch Strategies Affect Performance?

JPA/Hibernate lets Java applications work with entities and object graphs, yet every association access can trigger SQL. How data is fetched directly governs round-trip counts, rows returned by the database, network payload size, entity hydration count, and application memory consumption.

A short repository method can silently emit hundreds of SQL statements. Conversely, one giant JOIN can return thousands of duplicated rows and fetch dozens of columns when a screen only needs a few fields.

In the DATABASE_PERFORMANCE module, fetch strategy is part of the data access path between Java and the database. Both ends must be evaluated: execution plans and database reads, alongside round trips, object counts, allocations, and GC in the JVM.

Three questions to answer before choosing a loading strategy:

- Which attributes does the use case genuinely require?
- Which associations are needed, and how many rows from each association?
- Can the needed data be fetched in one query with reasonable cardinality, or should it use several batched queries?

## 2. Example Model and Two Categories of Cost

Suppose an e-commerce system has `Customer`, `Order`, and `OrderItem`:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    private String name;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<Order> orders = new ArrayList<>();
}

@Entity
public class Order {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderItem> items = new ArrayList<>();

    private Instant createdAt;
    private BigDecimal totalAmount;
}
```

This is a condensed example; real entities need constructors, getters, setters, or an appropriate access strategy.

Fetch strategies create two main cost categories:

1. **Query and transfer cost:** round trips, server execution time, rows read/returned, network bytes, and logical/physical reads.
2. **JVM-side cost:** entity/proxy/collection instantiation, dirty checking, persistence context tracking, mapping, allocations, garbage collection, and holding connections/transactions open.

Lowering query count does not guarantee lower total cost. A JOIN may eliminate 50 round trips yet multiply one customer into 200 rows across many orders and items; database, network, and JVM all pay to process the duplicated data.

## 3. Lazy and Eager Loading

JPA defines two basic fetch types:

- `FetchType.LAZY`: the association or attribute is loaded when accessed by the application, via a proxy, collection wrapper, or provider mechanism.
- `FetchType.EAGER`: the provider must supply the association data when the entity is loaded per mapping contract, though this does not mandate using a single SQL JOIN.

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
private List<Order> orders;
```

With `LAZY`, the application can load Customer alone first. When `customer.getOrders()` is called, Hibernate can emit an extra query. With `EAGER`, the provider guarantees the association is populated per the fetch contract, yet may use a JOIN or separate SELECTs depending on the query and provider.

### Why Be Cautious with EAGER?

A fetch type is a mapping default, not an optimal plan for every screen or API. An association marked EAGER gets loaded even in use cases needing only a few fields of the root entity. When multiple EAGER associations combine, data volume and query counts can grow unpredictably.

In many applications, marking associations LAZY and selecting explicit fetch plans at the query/repository per use case yields much better control. Still, LAZY requires proper transaction/session boundaries and explicit fetch plans before serialization or leaving the persistence context.

### Lazy Loading and Out-of-Transaction Errors

If the application accesses a LAZY association after the EntityManager/Session has closed, the provider may throw `LazyInitializationException` in Hibernate or an equivalent error. Enabling Open Session in View hides the exception yet pushes queries into the web/serialization layer where they are harder to spot.

Load all required data within the transaction/service boundary, then return completed DTOs. Do not let JSON serialization inadvertently fire bursts of queries.

## 4. N+1 Queries: Symptoms and Cost

N+1 happens when an application runs one query for N entities and then fires an additional query per entity to load a related association or attribute.

Example:

```java
List<Customer> customers = customerRepository.findAllActive();

for (Customer customer : customers) {
    System.out.println(customer.getOrders().size());
}
```

With 100 customers, the application can execute:

- 1 query fetching the customer list.
- 100 queries fetching each customer's orders.

Total queries: 101. If each supplemental query incurs 3 ms of round-trip overhead, repeated sequential calls alone add roughly 300 ms; actual duration also depends on caching, batching, networking, and server load.

N+1 can arise when:

- Iterating over a LAZY collection in a loop.
- Calling association getters inside a mapper or serializer.
- Calling `toString()`, `equals()`, or `hashCode()` that touches associations.
- Using object-mapping libraries that automatically traverse entity graphs into DTOs.
- Querying a list of entities and then calling a repository per key.

### How to Detect

- Record query counts per request or transaction.
- Watch for the same query fingerprint repeating with different parameter values.
- Count SQL statements per API call and rows returned per statement.
- Enable Hibernate statistics or datasource instrumentation in test environments.
- Write integration tests asserting that query counts do not grow linearly with entity count.

Not every repeated query is an N+1 defect. A workload may intentionally process in batches or key-by-key; compare call counts against dataset size and business goals.

## 5. JOIN FETCH: Loading Associations in the Same Query

JPQL `JOIN FETCH` instructs the provider to load the association alongside the root entity in that query. This is a common way to avoid N+1 when the association is needed immediately.

Example fetching orders together with customers:

```java
@Query("""
    select o
    from Order o
    join fetch o.customer
    where o.createdAt >= :from
    """)
List<Order> findRecentWithCustomer(@Param("from") Instant from);
```

Because `Order.customer` is a to-one association, the JOIN typically produces at most one combined row per order when foreign keys are unique. To retain orders without a customer (in a nullable model), use `left join fetch` to preserve left-side rows.

### Fetching Collections

Example fetching Customers together with their Orders:

```java
@Query("""
    select distinct c
    from Customer c
    left join fetch c.orders
    where c.id in :ids
    """)
List<Customer> findCustomersWithOrders(@Param("ids") Collection<Long> ids);
```

`LEFT JOIN FETCH` preserves customers without orders. `distinct` expresses the intent to receive each root entity once in the JPQL result; how providers deduplicate and emit SQL varies by version.

Crucial note: even if the Java list holds only one Customer per ID, the database can still return one row per customer/order pair. If a customer has 100 orders, customer columns repeat across 100 wire rows. SQL `DISTINCT` does not necessarily collapse those rows because the order columns differ.

### JOIN FETCH Is Not Always Better

JOIN FETCH can cause:

- Root row duplication when fetching collections.
- Increased bytes transferred due to repeated root entity columns.
- Higher memory consumption and entity hydration work.
- Cartesian multiplication when fetching multiple collections.
- Broken pagination or forced in-memory pagination depending on provider.

Use JOIN FETCH for needed associations with manageable cardinality. Do not cram every association into a single query merely to reduce query count.

## 6. To-One and To-Many Have Different Characteristics

Fetch-joining to-one associations like `ManyToOne` or `OneToOne` is usually straightforward because each root row maps to at most one related row when constraints hold.

Fetch-joining to-many associations like `OneToMany` or `ManyToMany` expands result rows by collection size. If a customer has 10 orders and each order has 5 items, fetch-joining both levels simultaneously can produce up to 50 rows for that single customer.

Example:

```jpql
select distinct c
from Customer c
left join fetch c.orders o
left join fetch o.items
where c.id = :id
```

The query can return one row per order/item combination. Customer and Order columns repeat across many rows. For large collections, network, sort/hash, and object hydration costs can outweigh the benefit of fewer round trips.

### Cartesian Multiplication

If a Customer has 8 orders and 6 independent addresses, fetch-joining both collections can produce 48 row combinations for that customer. As collections grow, intermediate rows grow by the product of their cardinalities.

In Hibernate, simultaneously fetching multiple bag collections can raise `MultipleBagFetchException`. That is Hibernate-specific behavior, not a general JPA term. Switching `List` to `Set` merely to dodge the exception does not eliminate Cartesian multiplication overhead.

A better strategy is usually fetch-joining one primary collection in the query while loading others via batch fetching or separate queries by ID set.

## 7. Pagination with Collection Fetch Joins

Paginating root entities with SQL `LIMIT/OFFSET` is tricky when joining a collection. One root entity spans multiple SQL rows, so SQL row limits can slice mid-collection and do not match the desired number of root entities.

For example, do not assume the following query paginates both accurately and efficiently:

```java
@Query("""
    select distinct c
    from Customer c
    left join fetch c.orders
    order by c.id
    """)
Page<Customer> findPageWithOrders(Pageable pageable);
```

Depending on provider and settings, Hibernate may log a warning, drop the SQL limit and paginate in memory, or behave differently across versions. That can pull the entire result set into memory before slicing the page, causing severe memory pressure and latency.

### Two-Step Pattern: Fetch IDs First, Then Data

Step 1: paginate root IDs with a lean query:

```java
@Query("""
    select c.id
    from Customer c
    where c.active = true
    order by c.id
    """)
Page<Long> findActiveCustomerIds(Pageable pageable);
```

Step 2: load customers for the page along with required associations:

```java
@Query("""
    select distinct c
    from Customer c
    left join fetch c.orders
    where c.id in :ids
    """)
List<Customer> findWithOrdersByIdIn(@Param("ids") Collection<Long> ids);
```

The application restores the ID order from Step 1 when assembling the final result, since `IN (:ids)` does not preserve input list order. If sorting by other fields is needed, re-sort by the page ID order or apply an ORDER BY in the second query.

For empty pages, skip Step 2 to avoid `IN ()`. Run both steps within appropriate transaction/read consistency if data can mutate between queries.

### Count Queries

Total root entity count queries must not accidentally fetch collections. Write a dedicated count query with matching predicates and no `JOIN FETCH`. In Spring Data, declare an explicit `countQuery` when queries get complex.

## 8. EntityGraph: Describing Fetch Plans per Use Case

JPA EntityGraph lets you declare which associations or attributes to fetch when executing a query without hardcoding `JOIN FETCH` inside JPQL.

Spring Data JPA example:

```java
public interface OrderRepository extends JpaRepository<Order, Long> {
    @EntityGraph(attributePaths = {"customer"})
    List<Order> findByStatus(OrderStatus status);
}
```

Here EntityGraph requests that the `customer` association be fetched for this use case. The provider chooses the physical execution strategy—either a JOIN or another approach. Inspect the generated SQL and execution plan.

### Named EntityGraph

```java
@Entity
@NamedEntityGraph(
    name = "Order.withCustomerAndItems",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode(value = "items", subgraph = "items.product")
    },
    subgraphs = {
        @NamedSubgraph(
            name = "items.product",
            attributeNodes = @NamedAttributeNode("product")
        )
    }
)
public class Order {
    // fields
}
```

Apply the graph via a repository or EntityManager:

```java
@EntityGraph(value = "Order.withCustomerAndItems")
Optional<Order> findWithDetailsById(Long id);
```

This example shows declaring a graph with a subgraph. Graph names, attribute paths, and syntax must match the actual entity mappings.

### fetchgraph and loadgraph

JPA defines two hint types:

- `jakarta.persistence.fetchgraph`: attributes listed in the graph are treated as EAGER for this fetch; attributes absent from the graph are treated as LAZY per graph semantics.
- `jakarta.persistence.loadgraph`: attributes listed in the graph are treated as EAGER; attributes absent from the graph retain their default mapping fetch behavior.

Providers may still fetch additional data within specification leeway or implementation limits; EntityGraph specifies fetch intent, not a guaranteed SQL shape or exact query count.

Example using EntityManager:

```java
EntityGraph<Order> graph = entityManager.createEntityGraph(Order.class);
graph.addAttributeNodes("customer", "items");

Order order = entityManager.find(
    Order.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

EntityGraph is useful when reusing a query predicate while varying which associations are loaded per use case. Still, graphs containing collections can inflate row counts or cause multiple queries; always measure actual SQL.

## 9. DTO Projection: Selecting Only Required Columns

DTO projections work well when an API or screen needs a fixed set of fields rather than full managed entities and associations.

Example:

```java
public record OrderSummary(
    Long orderId,
    String customerName,
    Instant createdAt,
    BigDecimal totalAmount
) {}
```

JPQL constructor projection:

```java
@Query("""
    select new com.example.api.OrderSummary(
        o.id,
        c.name,
        o.createdAt,
        o.totalAmount
    )
    from Order o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc
    """)
List<OrderSummary> findSummaries(@Param("status") OrderStatus status);
```

JPQL constructor expressions require the fully qualified class name and a constructor matching expression types and order. Java records have a canonical constructor and can be used when the provider version supports constructor projections per spec.

DTO projections select only needed columns without hydrating an entire entity graph. This typically reduces bytes transferred, object allocations, dirty checking, and persistence context overhead.

### Interface Projections in Spring Data

```java
public interface OrderListRow {
    Long getId();
    Instant getCreatedAt();
    BigDecimal getTotalAmount();
    String getCustomerName();
}
```

Spring Data JPA can back projections from compatible queries, though the generated SQL depends on projection kind, query method, and provider. Inspect SQL to confirm only required columns are selected.

### DTO Projections Are Not Entities

DTOs are not managed in the persistence context. Mutating DTO fields does not trigger dirty checking or automatic database writes. When updates are required, issue an explicit update command or load the entity within a write transaction.

DTO projections are especially effective for:

- List and search screens.
- Summary reports.
- Read-only APIs.
- Dashboards.
- High-volume data exports.

## 10. Comparing JOIN FETCH, EntityGraph, and DTO Projections

| Loading Approach | Goal | Pros | Risks / Limitations |
| --- | --- | --- | --- |
| JOIN FETCH | Load entity and association in JPQL/HQL | Direct control over joins tailored to a use case | Row multiplication, Cartesian multiplication, collection pagination issues |
| EntityGraph | Declare fetch plan separate from query predicate | Reusable queries; graph configurable per repository method/use case | Provider chooses SQL; graph does not guarantee one JOIN or fewer rows |
| DTO projection | Fetch exact columns needed for output | Cuts entity hydration, dirty checking, bytes, and memory | No entity management; requires explicit mapping/constructors |
| Batch fetching | Load multiple associations per ID group | Avoids N+1 without joining every collection into one result set | Still runs multiple queries; batch size requires tuning |
| Separate queries by ID set | Split root data and collections into controlled queries | Avoids Cartesian multiplication and supports pagination | Requires result assembly and transaction/consistency management |

No single option wins for every use case. Choose based on cardinality, needed columns, collection sizes, entity update needs, and query style.

## 11. Batch Fetching and Subselect Fetching

When collections are needed yet JOINs produce too many rows, batch fetching offers a middle ground. Instead of one query per entity, the provider collects multiple IDs and loads associations in an `IN` query.

Hibernate configuration example:

```java
@BatchSize(size = 32)
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
private List<Order> orders = new ArrayList<>();
```

Or global default setting:

```properties
hibernate.default_batch_fetch_size=32
```

`@BatchSize` is a Hibernate-specific annotation, not part of standard JPA. When accessing a collection on loaded Customers, Hibernate loads collections for a batch of customers in one query rather than individually.

Batch size requires benchmarking. Too small still causes many round trips; too large generates long `IN` lists, huge results, and risks hitting parameter limits or causing memory spikes.

### Subselect Fetching

Hibernate supports subselect fetching for certain collection associations: when a collection is accessed, the provider loads collections for previously queried owners using a secondary query based on the original query. Mechanics and eligibility depend on Hibernate version and persistence session context.

Subselect fetching helps when an application loads root entities and needs the same collection across most of them. However, if the root query is expensive or returns a huge set, the subselect query can also be heavy. Inspect the generated SQL and row counts.

## 12. Overfetching Overhead

Overfetching means loading more data than the use case needs. It happens when:

- Using `SELECT entity` when only 3 columns are needed.
- Fetching a large collection for a screen showing only a count.
- Marking associations EAGER when used in only a few use cases.
- Joining multiple collections and duplicating root data.
- Selecting BLOBs, large JSON, or long text fields in list views.
- Fetching all results and filtering or paginating in Java.

Overfetching costs include:

1. **Database work:** reading extra pages, joining extra tables, sorting/hashing larger sets.
2. **Network:** transmitting extra rows and bytes, plus extra round trips if N+1 occurs.
3. **Driver:** buffering, decoding, and converting extra values.
4. **JVM:** instantiating entities/proxies/collections/DTOs, increasing heap allocations and GC.
5. **Persistence context:** holding managed entities, snapshots, and dirty-checking state.
6. **Connection/transaction:** holding connections and snapshots longer when streaming or iterating large sets.

For instance, an order list showing only order ID, date, and total yet fetching full `items`, `product`, `customer.address`, and product images. That screen may only need a four-field DTO; hydrating the full entity graph inflates payloads and objects without adding user value.

### Estimating Transferred Data

If 500 orders average 8 items each, a collection JOIN produces roughly 4,000 result rows. If each row repeats 300 bytes of order data plus 150 bytes of item data, logical payload is roughly 4,000 × 450 bytes = 1.8 MB before protocol overhead. These numbers are illustrative; actual size depends on column types, encoding, nulls, wire protocol, and compression.

A DTO selecting only order ID, date, total, and customer name returns 500 much narrower rows. Yet if the screen truly needs item details, a summary DTO omits required data—align the fetch plan with the use case.

## 13. Avoid Filtering Fetch-Joined Collections as If They Were Complete

When only a subset of an association is needed, be careful not to fetch a filtered slice and let the entity manager treat the collection as fully loaded.

For example, business logic wants customers' PAID orders. A JOIN query returning filtered customer/order pairs fits a DTO well:

```java
@Query("""
    select new com.example.api.CustomerPaidOrderRow(
        c.id, c.name, o.id, o.totalAmount
    )
    from Customer c
    join c.orders o
    where o.status = :status
    """)
List<CustomerPaidOrderRow> findPaidOrders(@Param("status") OrderStatus status);
```

Do not assign that subset to `customer.getOrders()` as if it were the complete association. A managed entity collection implies the full mapped association; partial initialization causes subtle bugs in application logic and updates.

If the complete collection is required, load it in full per the fetch plan. If only a filtered subset is needed for display, use a DTO projection or a dedicated query returning matching rows.

## 14. Indexes and Execution Plans Still Matter

Fetch joins and EntityGraphs decide which data is requested, not whether the query has a fast access path. The database still needs indexes for predicates and join keys.

Example query filtering orders by status and date while joining customer:

```sql
SELECT o.id, o.created_at, o.total_amount, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = ?
  AND o.created_at >= ?
ORDER BY o.created_at DESC;
```

Things to check:

- Is `orders.customer_id` indexed or backed by an appropriate key?
- Can `status` and `created_at` leverage a composite index?
- Are join cardinality estimates reasonable?
- Is there a large sort due to ORDER BY?
- Does the query scan many rows before filtering them out?
- Do actual rows match estimated rows?
- Does the projection pull unnecessarily wide columns?

Indexes speed up filters and joins but add write overhead. Design for the overall read/write workload rather than blindly indexing every association.

## 15. Measuring Actual SQL from Hibernate/JPA

To verify fetch plans, inspect emitted SQL rather than just reading annotations.

Metrics to collect:

- SQL statements per request or transaction.
- Query fingerprints and repetition counts.
- Execute-call duration and total result consumption time.
- Rows returned, rows examined, and bytes transferred if available.
- Entities/collections hydrated.
- Persistence context size or managed entity count.
- Heap allocations, GC pauses, and peak heap.
- Connection acquisition time, transaction duration, and lock waits.

### Hibernate Statistics

Statistics can be enabled in test environments or during investigation:

```properties
hibernate.generate_statistics=true
```

Example reading stats via SessionFactory:

```java
Statistics statistics = sessionFactory.getStatistics();

long queryCount = statistics.getQueryExecutionCount();
long entityFetches = statistics.getEntityFetchCount();
long collectionFetches = statistics.getCollectionFetchCount();
long preparedStatements = statistics.getPrepareStatementCount();
```

Statistics APIs and metric names vary across Hibernate versions. Counters normally accumulate at SessionFactory scope; capture before/after snapshots or use proper telemetry when concurrent requests run.

Statistics add overhead and do not automatically map queries to requests. Combine a datasource proxy, JDBC instrumentation, or distributed tracing for per-request correlation.

### SQL Logging

Enable SQL logging in development to inspect statements, but avoid logging full SQL and sensitive bind values in production without strict controls. Excessive logging also adds I/O overhead and hurts latency.

Prefer query fingerprints, sampling, and statement statistics tools. When inspecting bind parameters, use synthetic test data or mask sensitive values.

## 16. Measuring Execution Plans and Row Counts in the Database

JDBC metrics show client-side timing. Cross-check with server-side plans to verify whether the database is reading too many rows or building huge intermediate results.

### PostgreSQL

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, o.created_at, o.total_amount, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'PAID'
  AND o.created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
ORDER BY o.created_at DESC;
```

Inspect actual rows, loops, buffers, sorts, join algorithms, and estimated-vs-actual row discrepancies. `EXPLAIN ANALYZE` executes the query, so choose an appropriate environment and dataset.

### MySQL

`EXPLAIN ANALYZE` in supported versions shows actual rows, loops, and iterator timings. Pair with Performance Schema statement digests to see call counts, rows examined, rows sent, and cumulative latency.

### SQL Server

Actual execution plans, `SET STATISTICS IO, TIME ON`, and Query Store reveal operators, logical reads, CPU, elapsed time, and plan regressions.

Do not look only at total duration. A query taking 15 ms on the server yet returning 50,000 rows can spend far more time in network, driver, and mapping. Conversely, a query returning 10 rows while scanning millions on the server needs index/predicate tuning.

## 17. Designing Fetch Plans per Use Case

Do not force a single fetch plan across every screen. Classify use cases:

| Use Case | Data Needed | Typical Strategy to Consider |
| --- | --- | --- |
| Order list screen | ID, date, status, total, customer name | DTO projection; to-one JOIN |
| Order detail screen | Order, customer, item list, and product | JOIN FETCH or EntityGraph for to-one and small collections; batching for large collections |
| Customer list with order counts | ID, name, count | DTO projection with GROUP BY / aggregate |
| API returning many customers and orders | Root page plus bounded collections | Paginate IDs first, then batch-fetch or query separately |
| Million-row export | Fixed column set, streaming processing | DTO/scalar projection, driver fetch size/cursor, key-range chunking |
| Entity update | Entity and fields to mutate | Load minimal entity inside transaction, avoid unrelated fetch graphs |

Example list page needing only total orders per customer:

```java
public record CustomerOrderCount(Long customerId, String name, Long orderCount) {}

@Query("""
    select new com.example.api.CustomerOrderCount(
        c.id, c.name, count(o)
    )
    from Customer c
    left join c.orders o
    where c.active = true
    group by c.id, c.name
    """)
List<CustomerOrderCount> findCustomerOrderCounts();
```

An aggregate projection avoids hydrating all `Order` entities just to count them. Check foreign-key indexes and the aggregation plan.

## 18. Combining EntityGraph and DTO Projections Where Each Fits

EntityGraph fits when you need managed entities with specific associations loaded. DTO projection fits when you only need read-only data and want tight control over output columns.

Examples:

- An order-editing flow needs the `Order` entity plus `Customer` to enforce domain rules: EntityGraph fits well.
- A list API for 50 orders showing only code, date, and customer name: DTO projection usually fits better.
- An order detail page with 5 items: fetch join or EntityGraph may suffice.
- A report spanning millions of items: streaming projection or batched queries usually beat hydrating an entity graph.

Do not force DTO projections to replace entities everywhere if domain behavior, cascades, or dirty checking are needed. Conversely, do not hydrate full entities just to render a report table.

## 19. Caching Is Not a Fix for Fetch Plans

The persistence context's first-level cache avoids reloading the same entity within a Session, yet does not stop N+1 across distinct associations. Second-level caches or query caches can cut database hits in some workloads, but still incur lookup, invalidation, and synchronization costs.

Caching can make an N+1 benchmark look fast when data is warm, yet a cold cache or diverse keys will still issue storms of queries. Measure both cache hits/misses and query counts; do not use caching to paper over a fetch plan that generates excessive round trips.

Caching also does not eliminate overfetching if the application still hydrates thousands of entities and holds them in the persistence context. Select the right data at query time.

## 20. Benchmarking Fetch Strategies Side by Side

To compare JOIN FETCH, EntityGraph, DTOs, and batch fetching, use identical data and the same use case.

Preparation:

- Same root entity count and association cardinality distribution.
- Include empty, small, medium, and very large collections.
- Identical filters, sort order, and page limits.
- Same database, indexes, driver, pool, and network.
- Separate warm-up, cold-cache, and warm-cache runs if both matter.
- Identical concurrency and request counts.

Measure:

- Query counts and round trips.
- Rows returned, rows examined, and bytes transferred.
- Execute-call, result-consume, and total request latency.
- Database CPU, logical/physical reads, and temp spills.
- Heap allocations, GC pauses, and managed entity counts.
- Connection acquisition and transaction durations.
- p50/p95/p99, throughput, and error rate.

Illustrative comparison results:

| Fetch Plan | SQL/Query Count | Rows Returned | p95 Request | Heap Allocation/Request |
| --- | ---: | ---: | ---: | ---: |
| Lazy N+1 for 50 customers | 51 | 50 customer + collection queries | 420 ms | 8 MB |
| JOIN FETCH one collection | 1 | 600 joined rows | 180 ms | 5 MB |
| DTO summary projection | 1 | 50 narrow rows | 55 ms | 0.8 MB |
| Batch fetching size 25 | 3 | 50 roots and batched collections | 130 ms | 3 MB |

Numbers are illustrative only. DTO projection is faster in this example because the use case only needs summary data; it does not return equivalent data to queries loading full collections. Fair comparisons must ensure options return the same business output.

## 21. Fetch Strategy Optimization Workflow

1. **Define the use case.** Specify exact fields and associations needed in the response.
2. **Measure current baseline.** Collect query counts, fingerprints, acquisition, execute, result consume, rows, and latency.
3. **Spot N+1 / overfetching.** Look for repeated queries, unused loaded collections, wide payloads, and abnormal entity counts.
4. **Pick loading strategy.** JOIN FETCH for needed low-cardinality joins; EntityGraph for entity fetch plans; DTOs for read models; batching for large collections or many roots.
5. **Check pagination.** Never combine collection fetch joins with root paging without verifying generated SQL and provider behavior.
6. **Inspect real SQL.** Check statement counts, select lists, joins, row counts, indexes, and execution plans.
7. **Measure both sides.** Database reads/CPU/network and JVM allocations/GC/persistence context.
8. **Verify correctness.** Cover roots without associations, empty collections, high cardinality, concurrent mutations, and page ordering.
9. **Re-benchmark.** Run identical data and concurrency; compare p95/p99, throughput, and bytes.
10. **Monitor post-deploy.** Watch query counts, pool metrics, GC, and plan regressions over time.

## 22. Common Mistakes

- **Changing every association to EAGER.** Can over-fetch data and emit unpredictable SQL.
- **Using JOIN FETCH on every collection.** Multiplies rows, triggers Cartesian multiplication, and inflates memory.
- **Assuming EntityGraph always emits a single JOIN.** The provider decides execution; inspect actual SQL.
- **Using collection fetch joins with pagination unchecked.** Can paginate wrongly at SQL level or load everything and slice in memory.
- **Thinking `DISTINCT` always reduces bytes transferred.** Entities may be deduplicated in the ORM while full SQL rows still travel over the wire.
- **Fetching two bag collections together in Hibernate.** Can throw `MultipleBagFetchException` and/or cause Cartesian multiplication.
- **Using DTO projections while expecting dirty checking.** DTOs are not managed entities.
- **Letting serializers access LAZY associations.** Triggers queries outside service transactions or lazy initialization errors.
- **Measuring only query count.** A single JOIN has fewer queries yet can return massive rows and bytes.
- **Relying on caching to hide N+1.** Cold caches or distinct keys still cause many round trips.
- **Not asserting query counts in tests.** Mapping or mapper changes can reintroduce N+1 silently.
- **Fetching data and filtering in Java.** Push filters, projections, and limits down to the database to cut data transfer.

## 23. Pre-Deployment Checklist

- [ ] Identified exact fields and associations required by the use case.
- [ ] LAZY/EAGER mappings are appropriate without relying on EAGER as a universal fetch plan.
- [ ] Eliminated unintended N+1 queries on primary requests.
- [ ] Applied JOIN FETCH only to associations with suitable cardinality.
- [ ] Evaluated row duplication and wire bytes for collection fetch joins.
- [ ] Avoided fetching multiple collections causing Cartesian multiplication.
- [ ] Implemented root pagination safely, such as paging IDs first then batch-fetching.
- [ ] Ensured count queries omit unnecessary fetch joins.
- [ ] Verified actual SQL for EntityGraphs without assuming a single JOIN guarantee.
- [ ] Confirmed DTO projections select only needed columns without relying on dirty checking.
- [ ] Tuned batch size and fetch size via measurement against cardinality and network latency.
- [ ] Prevented accidental lazy loading inside serializers outside transactions.
- [ ] Measured query counts, rows, bytes, p50/p95/p99, and throughput.
- [ ] Measured heap allocation, GC, persistence context, and database execution plans.
- [ ] Added integration tests verifying query counts and business output on edge cases.

## Conclusion

Fetch joins, EntityGraphs, DTO projections, and batch fetching are tools for crafting per-use-case fetch plans in Java. JOIN FETCH and EntityGraph eliminate N+1 when associations are truly needed and cardinality is reasonable, though collection fetch joins can multiply rows, inflate wire bytes, and complicate pagination. DTO projections fetch only required read-model columns, cutting entity hydration and JVM overhead; batch fetching provides a middle ground for large collections. Choose strategies based on actual data needs, inspect generated SQL and execution plans, and measure query counts, rows, bytes, JDBC stage timings, heap/GC, and p95/p99—aiming to cut round trips and waste while preserving exact business results.
