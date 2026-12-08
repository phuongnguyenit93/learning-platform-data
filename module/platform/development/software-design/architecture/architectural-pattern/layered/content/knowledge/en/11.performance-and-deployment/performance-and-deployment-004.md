# Optimizing Queries and Read Models While Preserving Write-Path Rules

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module (Learning Software Organization with Layered Architecture), this lesson focuses on improving read performance when an application has many lookup screens, lists, and reports. We use an order management system to distinguish the write model from the read model, choose appropriate queries, and keep business rules in the right place.

An order list screen may need order ID, customer name, creation time, status, and total amount. To display that data, the application does not necessarily need to load the entire order object graph, reconstruct the aggregate, and then extract a few fields. Yet if a user requests order cancellation, the application also cannot simply update one row in a read model and bypass cancellation rules. Optimizing the read path and protecting the write path are two goals that must be designed together.

## 1. Why distinguish the read model from the write model?

**The write model** represents the data and behavior needed to perform business state changes. For orders, this model can be the `Order` aggregate with its order lines, status, and behaviors such as confirming payment, starting fulfillment, shipping, or canceling. It enforces invariants and state transition conditions.

**The read model** represents data in a form convenient for querying and display. A screen may need data combined from orders, customers, payments, and shipments. A read model can be a projection, DTO, SQL view, summary table, or structure updated from events.

| Aspect | Write model | Read model |
|---|---|---|
| Goal | Perform valid actions and enforce rules | Return data fast, tailored to query needs |
| Organization | Entities/aggregates and domain behavior | Projections, DTOs, views, or read tables |
| Data access | Usually loads enough data to validate and mutate | Fetches only fields and relationships needed for queries |
| Changes | Through use cases/commands and business rules | Built from queries or updated from events |
| Priority | Business correctness and consistency | Latency, throughput, and data presentation |

This does not mean every application must use two databases or implement full CQRS. In a small application, a single database and codebase can share tables while having two distinct access paths: command services handle mutations and query services optimize queries. Separating responsibilities already brings value even before splitting infrastructure.

## 2. Start optimizing by measuring

Do not guess which query is slow merely by counting tables or SQL length. Measure on data close to production scale and distribution.

Useful metrics:

- Median response time and high percentiles like p95/p99.
- Number of database queries issued per request.
- Execution time per query and connection wait time.
- Rows scanned by the database, rows returned, and bytes sent over the network.
- CPU, memory, I/O, and connection pool usage.
- Endpoint call frequency and contention when concurrent requests run together.

Enable SQL logging or use APM to identify actual queries. For notable queries, check the execution plan using the database's tool, such as `EXPLAIN` or `EXPLAIN ANALYZE` depending on the DBMS. `EXPLAIN ANALYZE` typically executes the query, so be cautious with write queries and production environments. Test in a test environment with representative data whenever possible.

A practical workflow:

1. Identify the slow endpoint or use case.
2. Record the queries and query count within one request.
3. Check whether queries read too many columns or rows.
4. Read execution plans to find full scans, expensive joins, sorts, or bad cardinality estimates.
5. Change one variable and re-measure with the same data and load.
6. Verify both performance and result correctness.

Do not optimize solely by reducing query count. One massive join query can cost more than several targeted smaller queries. The goal is to lower total cost and latency while still returning correct data.

## 3. Query only the needed data

A common mistake is loading full entities and then using only a few fields:

```java
var orders = orderRepository.findAllByCustomerId(customerId);

return orders.stream()
    .map(order -> new OrderSummary(
        order.getId(),
        order.getStatus(),
        order.getTotal()
    ))
    .toList();
```

If the entity has lazy relationships to customer, lines, products, and addresses, loading the list can build a large object graph or trigger additional queries when mappers invoke getters. A list page only needs a few fields and can use a projection.

### Projections in Spring Data JPA

```java
public interface OrderSummaryView {
    UUID getId();
    Instant getCreatedAt();
    OrderStatus getStatus();
    String getCustomerName();
    BigDecimal getTotal();
}
```

```java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderEntity, UUID> {

    @Query("""
        select o.id as id,
               o.createdAt as createdAt,
               o.status as status,
               c.displayName as customerName,
               o.total as total
        from OrderEntity o
        join o.customer c
        where c.id = :customerId
        order by o.createdAt desc, o.id desc
        """)
    Page<OrderSummaryView> findOrderSummaries(
        @Param("customerId") UUID customerId,
        Pageable pageable
    );
}
```

The application query service maps the projection to a public DTO:

```java
public record OrderSummaryResponse(
    UUID id,
    Instant createdAt,
    String status,
    String customerName,
    BigDecimal total
) {}
```

```java
@Service
@RequiredArgsConstructor
public class ListCustomerOrdersQuery {
    private final SpringDataOrderRepository repository;

    @Transactional(readOnly = true)
    public Page<OrderSummaryResponse> handle(
            UUID customerId, Pageable pageable) {
        return repository.findOrderSummaries(customerId, pageable)
            .map(row -> new OrderSummaryResponse(
                row.getId(),
                row.getCreatedAt(),
                row.getStatus().name(),
                row.getCustomerName(),
                row.getTotal()
            ));
    }
}
```

Projections make the database return only the selected columns. DTOs establish a stable API boundary so clients do not depend on projection interfaces or ORM entities. For complex read queries, you can use JPQL constructor projections, native SQL, or an appropriate query builder.

Projections do not automatically make every query fast. Check generated SQL, joins, filter predicates, indexes, and execution plans. If a projection invokes getters on lazy associations after the query finishes, it can still emit extra queries; interface projections must be designed around the columns actually selected.

## 4. Avoid N+1 and load relationships intentionally

N+1 happens when an application loads a list with one query and then runs an extra query per element to fetch related data. For example, loading 100 orders and accessing each order's customer name can produce one list query plus 100 customer queries.

Several solutions apply depending on the goal:

- Use projections with joins to fetch only the fields needed for display.
- Use `@EntityGraph` or fetch joins when an object graph is genuinely needed for a specific use case.
- Use batch fetching when accessing multiple lazy associations and the provider supports batch configuration.
- Split the query into two steps: fetch a page of IDs first, then load the required data for that set of IDs.

Example using an entity graph for a detail screen:

```java
@EntityGraph(attributePaths = {"customer", "lines", "lines.product"})
Optional<OrderEntity> findDetailById(UUID id);
```

This fits when the use case truly requires those associations to map the response or execute business logic. For list screens, projections are usually lighter.

Be cautious when combining collection fetch joins with pagination. An order with multiple lines produces multiple SQL result rows for the same order, multiplying row count. The ORM may have to deduplicate or paginate in memory depending on the query and version. Inspect actual SQL; do not default to fetch-joining every collection as an optimization.

## 5. Design pagination and stable sorting

Do not return all orders of a customer just because data is small today. Pagination bounds the rows read and transmitted over the network.

### Offset pagination

Spring Data's `Pageable` typically uses offset and limit:

```java
Page<OrderSummaryView> findOrderSummaries(
    UUID customerId,
    Pageable pageable
);
```

For example, querying page 4 with 20 items usually translates to `LIMIT 20 OFFSET 60` depending on the database. This approach is easy to understand, supports jumping to specific pages, and suits many admin screens.

Its downside is that large offsets can be costly because the database must skip many rows. When data changes between page requests, users may also see duplicate or skipped rows.

### Keyset/seek pagination

For large lists sorted by descending time, you can use the keys of the last item from the previous page as a cursor:

```sql
SELECT id, created_at, status, total
FROM orders
WHERE customer_id = :customer_id
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
```

Tuple comparison syntax like this is supported by many databases, though not all; an equivalent condition can be written as `created_at < :lastCreatedAt OR (created_at = :lastCreatedAt AND id < :lastId)`.

The cursor must contain enough sort fields to keep ordering deterministic. If sorting by timestamp where ties are possible, add a unique key such as `id` as a tie-breaker. Encode cursors safely and bind them to the active filters to avoid misusing them across different queries.

Keyset pagination performs well on large lists and "load more" flows, though it is inconvenient for jumping to arbitrary page numbers. The choice depends on UX and actual query patterns.

### Count queries can be expensive

`Page<T>` usually needs the total element count to compute total pages, so it may run an extra count query. If the UI only needs to know whether a next page exists, `Slice<T>` or cursor-based queries can avoid counting the full table. Do not require an exact count if the product does not use it.

## 6. Design indexes based on actual queries

Indexes help the database locate rows faster when filter conditions and sort order match the index structure. Yet indexes also consume storage and add write overhead to inserts, updates, and deletes.

Suppose a query frequently filters by customer and sorts by newest orders:

```sql
SELECT id, created_at, status, total
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

A composite index can help:

```sql
CREATE INDEX idx_orders_customer_created_id
ON orders (customer_id, created_at DESC, id DESC);
```

Specific indexes must be verified against the database engine and data distribution. Points to consider when designing indexes:

- Place selective filter columns appropriately at the leading edge of the index; column order affects index usability.
- Include sort columns and tie-breakers if queries require deterministic ordering.
- Do not add indexes to every column mechanically.
- Check filter selectivity; an index helps little if the query returns most of the table.
- Consider covering indexes or included columns if the database supports them and execution plans show benefits.
- Monitor write overhead, index size, and maintenance time.

You cannot conclude an index is good from column names alone. Check the execution plan, estimated versus actual rows, and test on representative data. After adding an index, measure both read queries and write-path impact.

## 7. When is a dedicated read model needed?

Some screens need data assembled from multiple parts of the system. For example, an order overview page might show:

- Order ID, customer name, and creation date.
- Payment status.
- Latest shipment status.
- Total item count.
- Captured amount and refunded amount.
- Priority tags or classification metadata for filtering.

If every request has to join several large tables and compute aggregates, queries can become expensive. In that case, you can build a dedicated read model, such as an `order_summary` table:

| Field | Example data source |
|---|---|
| `order_id` | Order |
| `customer_name` | Customer info captured at an appropriate point |
| `order_status` | Order status |
| `payment_status` | Payment status |
| `shipment_status` | Shipment status |
| `item_count` | Aggregation of order lines |
| `total_amount` | Total amount per business policy |

The read table can be updated synchronously inside the same transaction if all data resides in the same database and the cost is acceptable. Alternatively, a consumer can update the read model from domain events or an outbox after the write path commits.

A read model does not have to be a complete mirror of the database. It is a structure serving a specific group of queries. You can have multiple read models for different screens, though each added structure introduces costs for updating, testing, monitoring, and rebuilding data.

### CQRS is an option, not a requirement

CQRS (Command Query Responsibility Segregation) separates the command-handling model from the query-handling model. Separation can be purely at the code and repository level within one application, or at the infrastructure level with a separate read database.

Consider it when:

- Query patterns differ substantially from the structure optimized for updates.
- Many screens need dedicated projections or precomputed summaries.
- Read traffic is much higher than write traffic and needs independent scaling.
- Synchronization lag of the read model is acceptable.
- The team can operate consumers, retries, replays, and synchronization monitoring.

For small CRUD applications, one repository and a few projections are usually sufficient. CQRS does not make a system faster by itself; it adds models and synchronization mechanisms that must be managed.

## 8. Keep business rules on the write path

Optimizing read queries does not permit bypassing rules when changing data. For example, a read model may store order status for display, yet you should not issue a direct SQL update from the UI to change status:

```java
@Modifying
@Query("""
    update OrderEntity o
       set o.status = :newStatus
     where o.id = :id
""")
int updateStatus(UUID id, OrderStatus newStatus);
```

The statement above only changes the status column. It does not check whether the order is in a state allowing transition, whether payment occurred, whether a shipment exists, whether the caller has permission, or what events must be emitted. JPA bulk updates can also bypass lifecycle callbacks and dirty checking of managed entities; the persistence context may go out of sync with the database.

Business changes should go through a command/use case:

```java
@Service
@RequiredArgsConstructor
public class CancelOrderService {
    private final OrderRepository orderRepository;
    private final OrderEventRepository eventRepository;

    @Transactional
    public void handle(CancelOrderCommand command) {
        var order = orderRepository.getById(command.orderId());

        order.requestCancellation(command.actorId());

        orderRepository.save(order);
        eventRepository.appendAll(order.pullDomainEvents());
    }
}
```

In this example, `Order.requestCancellation()` checks status, permissions, or relevant policies before mutating the model. The application service loads the aggregate, invokes behavior, persists changes, and records events within a transaction. Authorization details may live in the use case or domain policy depending on context; the core point is that write commands must enforce all rules.

There are cases requiring direct atomic SQL updates to avoid contention, such as conditionally decrementing a counter. In such cases, the business condition must be expressed explicitly in the SQL statement, affected row count verified, and versioning/events handled properly. This is an intentional optimization for a well-defined rule, not an excuse for write operations to bypass the domain model.

## 9. Synchronizing read models and consistency

When a read model is updated from events, read data can lag behind the write model. For example, an order is marked `SHIPPED` in the primary database, while the summary table has not yet processed the `OrderShipped` event. Briefly, the overview screen still shows `PROCESSING`.

This is **eventual consistency**: assuming no prolonged sync failure, the read model will converge toward data reflecting committed changes.

A typical update flow:

```mermaid
flowchart TD
    C["Command / Use case"] --> A["Aggregate checks rules"]
    A --> T["Database transaction"]
    T --> W["Write business data"]
    T --> O["Write Outbox event"]
    O --> P["Outbox publisher"]
    P --> E["Event consumer"]
    E --> R["Update read model"]
    R --> Q["Query API / screen"]
```

To make this flow reliable, handle:

- **Idempotency:** a consumer may receive the same event multiple times without double-counting totals or creating duplicate rows.
- **Ordering:** events for the same order must be applied in proper order; aggregate versions or sequence numbers can be used.
- **Retries and poison messages:** transient errors need retries; persistently failing events must go to a dead-letter/quarantine queue with an operational handling procedure.
- **Rebuilding:** capability to rebuild the read model from the event source or authoritative data when a projection drifts.
- **Lag monitoring:** measure the time from event commit until the read model is updated.

If the read model sits in the same database and updates inside the same transaction, consistency is stronger, though the write transaction does extra work. If databases are separated or consumers are asynchronous, lag must be accepted and managed.

### Read-your-writes

Right after a user creates an order, they usually expect to see the new order immediately. If a query reads from a read replica or an asynchronous read model, the result may not appear yet.

Several ways to handle this:

- Return the newly created data in the command response so the client does not have to re-query immediately.
- After a write, read from the primary database for a brief window or until the read model reaches the required version.
- Return the change ID/version and let the client show a pending update state if the product accepts it.
- Use synchronous projection updates when immediate read-after-write is required and cost is acceptable.

Do not promise strong read-after-write if the system reads from a replica with replication lag or an asynchronous projection.

## 10. Caching and read data

Caching can reduce database load for frequently read data, though it introduces another copy of data to keep synchronized.

Common options:

- Cache by ID for infrequently changing details.
- Cache by query key for commonly used lists or filters.
- Local in-process cache for small reference data.
- Distributed cache when multiple instances need shared data.

Design cache keys to include all parameters affecting the result, such as tenant, user, filters, sorting, and version. Omitting tenant or access scope from a cache key can leak one user's data to another.

When data changes, you can evict cache keys, update cached values, or use short TTLs. TTL limits how long data can stay stale, though it does not guarantee immediate freshness. Accurate invalidation gets harder when caching many query variants; consider whether caching is truly needed after optimizing SQL and indexes.

Do not cache authorization decisions or latency-sensitive state without defining a stale-data policy. For critical write operations, the use case must still check authoritative source data and current rules.

## 11. Reading from replicas and scaling with load

Read replicas can increase query capacity when the primary database bears heavy read load. However, replication is usually asynchronous: a change just committed on the primary may not yet appear on a replica.

If an endpoint reads from a replica immediately after a write command, users can see stale data. Determine which endpoints tolerate eventual consistency, which must read from the primary, and whether a read-your-writes mechanism is needed.

Replicas also do not replace query optimization. A full-table-scan SQL query still consumes resources on a replica and can affect other queries. Monitor replication lag, read load, connection count, and resilience when a replica slows down or disconnects.

Splitting a read database, sharding, or maintaining multiple read models are deployment decisions carrying operational costs. Scale out only when metrics show the need and the team can maintain synchronization, backups, migrations, monitoring, and recovery procedures.

## 12. Testing performance and correctness

An optimization is only valuable when queries are faster while still returning correct data and not letting the write path bypass rules.

| Test category | What to verify |
|---|---|
| Query integration tests | Filters, joins, sorting, projections, and pagination return accurate results |
| Domain/application tests | Commands still check all invariants and state transition conditions |
| Persistence tests | Indexes, mappings, bulk operations, and transactions behave as expected |
| Read model tests | Duplicate, out-of-order, or retried events do not corrupt projections |
| Consistency tests | Read model/replica lag and read-your-writes behavior match contracts |
| Performance tests | Latency, query count, rows scanned, and resource usage at representative scale |

For query performance, use data with a distribution close to production. A dataset of a few dozen rows rarely exposes N+1, large sorts, or deep offsets. Track p95/p99 and query counts rather than measuring once on a personal machine.

For asynchronous read models, test consumers handling the same event twice, out-of-order events, and mid-processing crashes. For the write path, test that invalid state transitions remain rejected even when a read model or fast read endpoint exists.

## 13. Common design mistakes

**Loading full entities for every screen.** This can drag in unnecessary associations and N+1 queries. Choose projections or fetch plans per use case.

**Building a read model without a clear source of truth.** When summary tables and business tables diverge, you must know which data is authoritative and how to rebuild projections.

**Using a read model to make write decisions.** Read models can be stale. State-affecting decisions must be re-validated inside commands/use cases against appropriate source data.

**Updating status via bulk SQL for speed while skipping rules.** The query is fast yet can bypass invariants, versions, events, and auditing. Use direct atomic updates only when rules are fully expressed and tested.

**Adding indexes without measuring.** Indexes carry write and storage costs. Base them on real queries and execution plans.

**Paginating without deterministic ordering.** Rows sharing the same creation timestamp can swap positions across pages. Add a unique key as a tie-breaker.

**Adopting CQRS or splitting databases prematurely.** Multiple models and sync pipelines raise complexity. Start with query services and projections inside the same application, then split only when metrics and operational needs prove the benefit.

**Omitting access checks in read queries.** Queries must enforce tenant/owner filters and data scope at the proper source; never load all rows and filter in memory.

## 14. Reviewing a query and its related write flow

When optimizing a screen or endpoint, ask yourself:

1. Which fields does the request actually need, and can a projection replace loading entities?
2. Are there N+1 queries, overly wide joins, or expensive sorts or count queries?
3. What does the execution plan show for rows scanned and indexes used?
4. Do filters and sort order align with indexes?
5. Does pagination use stable ordering suitable for the data scale?
6. From what source is the read model built, and what maximum lag is acceptable?
7. If the user just wrote data, does the endpoint need read-your-writes?
8. Can caches or replicas return stale data or leak across user scopes?
9. Do state-changing commands still pass through use cases/domain to enforce rules?
10. Are query performance, projection correctness, and write-path invariants all tested?

A sound design lets each screen read data in the shape and performance it needs, while every business mutation continues to pass through the layer protecting rules. When measurements, projections, indexes, read models, and synchronization mechanisms are chosen for real needs, the application can handle higher read traffic while keeping the write path correct.
