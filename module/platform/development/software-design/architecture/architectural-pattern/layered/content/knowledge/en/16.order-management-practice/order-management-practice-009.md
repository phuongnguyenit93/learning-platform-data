# Swapping Storage Technology and Measuring Code Changes Along Contracts

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module (Learning to organize software using a layered architecture), this lesson uses an order management system to practice swapping storage technology without causing unnecessary changes to the remaining layers. The focus is on designing data access contracts tailored to use cases, implementing multiple storage adapters, and measuring how much code a technology change actually forces you to touch.

Suppose the application currently uses Spring Data JPA and a relational database. The team wants to move order persistence to JDBC to control SQL and reduce ORM overhead. A clean replacement must preserve the behavior that application and domain rely on: finding orders by ID, saving aggregates along with their lines, handling missing orders, and ensuring changes within a use case commit or roll back properly. The goal is not to force every difference between two technologies behind a generic interface; the goal is to define clearly what contract the application layer needs and measure what changes occur outside the storage boundary.

## 1. Swapping storage technology tests layer boundaries

A layered system can organize its data access flow as follows:

```mermaid
flowchart TD
    P["Presentation<br/>OrderController"] --> A["Application<br/>PlaceOrderUseCase"]
    A --> D["Domain<br/>Order aggregate"]
    A --> R["OrderRepository<br/>port / contract"]
    R -. "implemented by" .-> J["JPA adapter"]
    R -. "or" .-> S["JDBC adapter"]
    J --> DB[("Order database")]
    S --> DB
```

Application calls the `OrderRepository` contract. Either the JPA adapter or the JDBC adapter implements that contract using a concrete technology. Controllers do not need to know whether data is stored via ORM or hand-written SQL; domain also does not need to know Hibernate entities or `JdbcTemplate`.

When replacing JPA with JDBC, the parts that normally need to change are:

- Storage adapters: how domain objects map to data rows and back.
- Queries: JPQL, entity graphs, or Spring Data repositories are replaced by SQL and row mappers.
- Infrastructure configuration: DataSource, transaction manager, connection pool, drivers, and deployment config.
- Data or schema migrations if the target technology uses a different structure.
- Integration tests specific to the adapter and queries.

If controllers, domain, and use cases must be modified solely because JPA changed to JDBC, investigate whether storage details leaked across the contract. Even so, do not promise that a technology swap will always touch only a single package: if the new technology has different transaction semantics, data types, query capabilities, or consistency guarantees, some contracts may require deliberate adjustments.

## 2. A storage contract is more than method signatures

A Java interface describes only part of a contract. The real contract also includes the semantics callers have a right to expect.

For example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    Order save(Order order);
}
```

These signatures alone do not answer several questions:

- If no order exists, does `findById` return `Optional.empty()` or throw an exception?
- Does `save` insert or update? Does it preserve the ID?
- Are order lines and required aggregate details persisted together with the order?
- When saving fails mid-way, is partial data left behind?
- Do reads see data written earlier in the same transaction?
- If two concurrent requests edit the same order, how does the system detect conflicts?
- Are results deterministically ordered and paginated by the same rules?

These expectations must be specified in contract documentation and tests. Otherwise, two adapters may both compile while behaving differently.

### Contracts should express application needs

A good port typically sits on the application or domain side where storage capability is needed. Names and methods should reflect use cases or business needs rather than copying framework APIs.

For example, if a use case only needs to fetch an order and save the aggregate, the contract above may suffice. If a use case needs to query overdue pending-payment orders, consider a method with explicit semantics such as:

```java
List<OrderId> findPendingPaymentOrdersBefore(Instant deadline);
```

Instead of leaking `JpaSpecificationExecutor`, `EntityManager`, `Pageable`, or `CriteriaBuilder` outside the adapter, express the query conditions application actually needs. You can use a dedicated query port for read queries when the read model has different needs from the aggregate repository.

Do not create a generic CRUD interface with dozens of methods just so every adapter looks uniform. Small, clear, meaningful contracts make evaluating implementation swaps much easier.

## 3. Keep the domain model independent of ORM

Domain objects represent business concepts and rules. ORM entities represent how data is stored via JPA. A small project might use one class for both purposes, but when the goal is swapping storage technologies independently, separating them reduces coupling.

Example of a simple domain model:

```java
public record OrderId(UUID value) {}

public record OrderLine(
    UUID productId,
    int quantity,
    BigDecimal unitPrice
) {
    public OrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    public BigDecimal subtotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}

public final class Order {
    private final OrderId id;
    private final UUID customerId;
    private final List<OrderLine> lines;
    private final OrderStatus status;

    public Order(
            OrderId id,
            UUID customerId,
            List<OrderLine> lines,
            OrderStatus status) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain lines");
        }
        this.lines = List.copyOf(lines);
        this.status = Objects.requireNonNull(status);
    }

    public OrderId id() { return id; }
    public UUID customerId() { return customerId; }
    public List<OrderLine> lines() { return lines; }
    public OrderStatus status() { return status; }
}
```

The example omits state transition methods to focus on mapping. In a real system, domain must enforce invariants and provide business behavior; adapters simply convert data. Domain should not contain `@Entity`, `@OneToMany`, `JpaRepository`, or `JdbcTemplate` when storage independence is a goal.

## 4. Place transactions at the use case boundary

Transactions usually belong at the application use case boundary, because the use case knows which data operations must succeed or fail together.

```java
@Service
@RequiredArgsConstructor
public class PlaceOrderService {
    private final OrderRepository orderRepository;

    @Transactional
    public OrderId handle(PlaceOrderCommand command) {
        var order = new Order(
            command.orderId(),
            command.customerId(),
            command.lines(),
            OrderStatus.PENDING_PAYMENT
        );

        orderRepository.save(order);
        return order.id();
    }
}
```

In this example, `PlaceOrderCommand` provides `OrderId`, `customerId`, and `List<OrderLine>`; constructing order lines from requests/catalog happens before calling this use case.

Here, the adapter does not open an independent transaction for each save call. It participates in the transaction opened by application. If saving the order header succeeds while saving an order line fails, the transaction must roll back all changes belonging to the same database resource.

This must be guaranteed by actual configuration:

- The JPA adapter uses the transaction manager matching its `EntityManager` and `DataSource`.
- The JDBC adapter uses the same `DataSource` and transaction manager managed by the use case.
- If a use case calls multiple adapters in the same transaction, those adapters must share the same transaction resource or have an explicitly designed coordination mechanism.
- Never arbitrarily add `REQUIRES_NEW` inside an adapter, because doing so can commit partial data even when the outer use case rolls back.

If switching from JPA to JDBC changes the transaction manager, verify rollback, isolation, timeouts, locking, and connection acquisition/release. Using the same database does not automatically prove all adapters participate in the same transaction. With Spring, `JdbcTemplate` must use the `DataSource` managed by the transaction manager; mixed JPA/JDBC configurations must be tested explicitly.

## 5. JPA adapter: one implementation of the contract

The JPA adapter converts between domain objects and Hibernate-managed entities:

```java
@Entity
@Table(name = "orders")
class OrderJpaEntity {
    @Id
    UUID id;

    UUID customerId;

    @Enumerated(EnumType.STRING)
    OrderStatus status;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL,
               orphanRemoval = true)
    List<OrderLineJpaEntity> lines = new ArrayList<>();
}
```

The adapter implements the port:

```java
@Repository
@RequiredArgsConstructor
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository jpaRepository;

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpaRepository.findById(id.value())
            .map(OrderJpaMapper::toDomain);
    }

    @Override
    public Order save(Order order) {
        var entity = OrderJpaMapper.toEntity(order);
        var saved = jpaRepository.save(entity);
        return OrderJpaMapper.toDomain(saved);
    }
}
```

The mapper handles conversion between the two models. JPA entities may require constructors, field access, relationships, and persistence annotations. Those details stay inside the adapter.

For aggregates with multiple order lines, the adapter must ensure saving headers and lines matches the aggregate lifecycle. `cascade`, `orphanRemoval`, managed/detached entity state, and flush behavior all affect outcomes. The `save` contract must be tested to confirm data can be read back completely after transaction commit.

## 6. JDBC adapter: swap implementation while keeping the contract

The JDBC adapter uses explicit SQL and maps `ResultSet` rows to domain objects. With application-generated UUIDs, both JPA and JDBC can persist the same IDs without relying on database sequence mechanisms.

Condensed example:

```java
@Repository
@RequiredArgsConstructor
class JdbcOrderRepositoryAdapter implements OrderRepository {
    private final JdbcTemplate jdbc;

    @Override
    public Optional<Order> findById(OrderId id) {
        var headers = jdbc.query(
            """
            select id, customer_id, status
            from orders
            where id = ?
            """,
            (rs, rowNum) -> new OrderHeader(
                rs.getObject("id", UUID.class),
                rs.getObject("customer_id", UUID.class),
                OrderStatus.valueOf(rs.getString("status"))
            ),
            id.value()
        );

        if (headers.isEmpty()) {
            return Optional.empty();
        }

        var header = headers.get(0);
        var lines = jdbc.query(
            """
            select product_id, quantity, unit_price
            from order_lines
            where order_id = ?
            order by line_number
            """,
            (rs, rowNum) -> new OrderLine(
                rs.getObject("product_id", UUID.class),
                rs.getInt("quantity"),
                rs.getBigDecimal("unit_price")
            ),
            id.value()
        );

        return Optional.of(new Order(
            new OrderId(header.id()),
            header.customerId(),
            lines,
            header.status()
        ));
    }

    @Override
    public Order save(Order order) {
        jdbc.update(
            """
            insert into orders(id, customer_id, status)
            values (?, ?, ?)
            on conflict (id) do update
                set customer_id = excluded.customer_id,
                    status = excluded.status
            """,
            order.id().value(),
            order.customerId(),
            order.status().name()
        );

        jdbc.update("delete from order_lines where order_id = ?",
            order.id().value());

        for (int index = 0; index < order.lines().size(); index++) {
            var line = order.lines().get(index);
            jdbc.update(
                """
                insert into order_lines(
                    order_id, line_number, product_id, quantity, unit_price
                ) values (?, ?, ?, ?, ?)
                """,
                order.id().value(),
                index + 1,
                line.productId(),
                line.quantity(),
                line.unitPrice()
            );
        }

        return order;
    }

    private record OrderHeader(
        UUID id, UUID customerId, OrderStatus status
    ) {}
}
```

The `ON CONFLICT` clause in the example uses PostgreSQL syntax, not standard SQL across all databases. On MySQL, SQL Server, or Oracle, the upsert statement requires a different syntax. That is precisely an adapter detail: changing databases may require updating SQL without forcing application to change.

The example also deletes and reinserts order lines for illustration. In a real system, consider foreign keys, auditing, per-line IDs, line ordering, optimistic locking, triggers, and write cost. Do not use this approach if it destroys history or causes unwanted side effects.

## 7. Contracts must preserve semantics, not just method names

Two adapters having `findById` and `save` are not automatically equivalent. Clarify the following semantics:

| Aspect | What the contract must clarify |
|---|---|
| Not found | Return empty or throw an error? |
| Create/update | Where is the ID generated? Does update overwrite fields? |
| Aggregate | Are header and order lines saved as a single unit? |
| Ordering | Do order lines or list results have deterministic ordering? |
| Concurrency | Are update conflicts detected via version, locks, or SQL conditions? |
| Transactions | Do operations join the use case transaction? |
| Precision | Are decimal precision, scale, rounding, and timezones preserved accurately? |
| Uniqueness | Are unique constraints and duplicate handling equivalent? |
| Deletion | Do soft delete, hard delete, and cascades mean the same thing? |
| Errors | How are constraint errors, timeouts, and connection drops translated into application errors? |

For instance, JPA can use `@Version` for optimistic locking. A JDBC adapter preserving the same behavior must include version in its update statement:

```sql
UPDATE orders
SET status = ?, version = version + 1
WHERE id = ? AND version = ?;
```

If affected rows equal 0, the adapter must signal a conflict for application to handle. If the JDBC adapter ignores version, it can overwrite concurrent changes while the JPA adapter catches them. The two implementations then fail to honor the same contract despite identical method signatures.

Likewise, different databases vary in collation, string comparison, timestamp precision, isolation levels, and locking behavior. Contracts should document what is a business requirement versus an accepted technical limitation.

## 8. Contract tests for every adapter

An effective way to ensure swapping implementations does not alter behavior is sharing a single contract test suite. The suite runs against each adapter and its corresponding database.

Example test structure:

```java
abstract class OrderRepositoryContractTest {
    protected abstract OrderRepository repository();

    @Test
    void returnsEmptyWhenOrderDoesNotExist() {
        assertThat(repository().findById(
            new OrderId(UUID.randomUUID())
        )).isEmpty();
    }

    @Test
    void savesAndLoadsWholeOrder() {
        var order = anOrderWithTwoLines();
        repository().save(order);

        var loaded = repository().findById(order.id()).orElseThrow();

        assertThat(loaded.id()).isEqualTo(order.id());
        assertThat(loaded.customerId()).isEqualTo(order.customerId());
        assertThat(loaded.lines()).hasSize(2);
        assertThat(loaded.status()).isEqualTo(order.status());
    }
}
```

Each adapter provides fixtures and its repository implementation:

```java
class JpaOrderRepositoryContractTest
        extends OrderRepositoryContractTest {
    @Autowired OrderRepository repository;

    @Override
    protected OrderRepository repository() {
        return repository;
    }
}
```

A similar test class is configured for the JDBC adapter. Testcontainers can run the same database type as deployment. Contract tests should cover:

- Lookups when data exists and does not exist.
- Inserts and updates.
- Saving multi-line aggregates and loading them back completely.
- Preserving order when ordering is part of the contract.
- Unique constraints and invalid data.
- Rollback when part of a save operation fails.
- Concurrent update conflicts if the contract requires optimistic locking.
- Precision, timezones, and enum mapping.

Contract tests verify observable behavior of the adapter. Adapters can still have dedicated tests for SQL specifics, batch updates, or query plans. Avoid asserting exact SQL strings inside contract tests, because SQL is an implementation detail.

## 9. Measure code changes along the contract

The task requires not only swapping storage technology, but also measuring the code that had to change. Establish scope upfront for a fair baseline.

A straightforward approach classifies changes by layer:

| Code area | Change when moving from JPA to JDBC | Expectation |
|---|---|---|
| JPA entities and mappers | Can be removed or kept if another adapter still uses them | Typically changes |
| JPA repository implementation | Replaced by JDBC implementation | Changes |
| SQL, row mappers, queries | Written for target database/driver | Changes |
| DataSource/transaction configuration | Configuration may change | Environment-dependent |
| Application use cases | Unchanged if contract and semantics are preserved | Should stay stable |
| Domain model | Unchanged if ORM-independent and business rules unchanged | Should stay stable |
| Controllers/API DTOs | Unchanged if API contract is unchanged | Should stay stable |
| Contract tests | Re-run on new adapter; changed only if business contract changes | Mostly preserved |
| Migrations/operations | May change | Evaluate separately |

### Metrics you can collect

**1. Source files changed outside storage adapters**

Count files in application, domain, and presentation modified solely to support the technology swap. If many files outside adapters require edits, document why: leaked JPA types, framework-coupled query APIs, transaction differences, or genuine business requirement changes.

**2. Storage technology references leaking across boundaries**

Search for imports or types such as `EntityManager`, `JpaRepository`, `@Entity`, `Pageable`, or `JdbcTemplate` inside application/domain/presentation. In port-based architectures, these types should appear only in adapters and infrastructure config. Code search or dependency analysis can measure before/after counts.

**3. Contract changes**

Record whether ports had to add or change methods. If a contract expanded because a use case genuinely needed a new capability, that can be justified. If `Specification`, `EntityManager`, or `ResultSet` had to be added to an interface to make the new adapter work, the contract is being pulled by technology.

**4. Percentage of contract tests preserved**

Record how many contract tests pass unchanged on the new adapter versus how many had to change due to actual semantic differences. If most tests need rewriting because adapters behave differently, the contract was underspecified or the new implementation is not equivalent.

**5. Impacted dependency scope**

Compare the dependency graph before and after. An ideal storage swap does not make controllers or domain start depending on the JDBC driver. If adding a new database dependency forces multiple modules to declare the driver or import infrastructure classes, boundaries are not holding.

You can record a baseline table:

| Metric | Before change | After change |
|---|---:|---:|
| Files changed inside adapters | Record actual count | Record actual count |
| Files changed outside adapters solely for storage | Record actual count | Record actual count |
| JPA/JDBC imports outside infrastructure | Record actual count | Record actual count |
| Port methods modified | Record actual count | Record actual count |
| Contract tests edited due to semantic differences | Record actual count | Record actual count |
| Use cases needing edits | Record actual count | Record actual count |

Do not set a rigid target of "outside adapters must always equal 0." If you discover an old contract lacked a capability the use case genuinely needs, updating the port can be the right change. What matters is that every change outside adapters is explained by business needs or semantic limits, not because application knows how JPA or JDBC works internally.

### Interpreting the results

If only adapters, configuration, and migrations changed while domain, use cases, and API stayed untouched, the storage boundary is protecting the rest of the system effectively.

If application changed to remove `Pageable` or `JpaSpecificationExecutor`, the query contract was leaking the framework. If domain changed because entities required JPA constructors or annotations, the domain was being driven by the ORM. If controllers changed because responses returned entities directly, the API contract was coupled to persistence.

If a use case had to change because the JDBC adapter no longer provides semantics the application relied on, determine whether that is a genuine business difference or an implementation gap. For instance, if the system previously relied on optimistic locking and the new adapter omits version checks, fix the adapter to restore the contract rather than dropping the check to minimize changed files.

## 10. Step-by-step adapter swap process

A controlled process:

1. **Capture baseline:** record files and modules depending on the current technology; identify key behaviors, queries, transactions, and data constraints.
2. **Review existing contract:** determine which data operations use cases actually need, including not-found behavior, concurrent updates, and rollbacks.
3. **Add contract tests:** if the contract lacks tests, write tests against the existing adapter to lock down required behavior.
4. **Build the new adapter:** implement the port in the target technology while keeping domain and application independent.
5. **Run contract tests on the new adapter:** run against the target database or compatible environment; resolve differences inside the adapter where possible.
6. **Verify transactions and consistency:** verify transaction manager, isolation, locking, precision, unique constraints, and rollbacks.
7. **Switch configuration:** select the adapter via Spring config/profiles or explicit wiring. Ensure only one active implementation exists for the same port unless intentional routing is designed.
8. **Data migration and cutover:** plan snapshots, deltas, row-count reconciliation, and checksums; define when the primary write source flips.
9. **Post-switch observability:** monitor errors, latency, query counts, pool usage, and data drift; maintain a conditional rollback plan.
10. **Re-measure change scope:** compare against baseline, document reasons for any changes outside adapters, and update contract docs if semantics actually changed.

Never switch production solely because the application starts up cleanly. Verify data reads/writes, transactions, critical queries, backup/restore, and operational readiness of the new technology.

## 11. Be careful with dual writes, shadow reads, and data migration

When swapping databases or adapters, teams may want to write concurrently to both old and new targets. Naive dual writes are risky: writing to the old database can succeed while the new database fails, or vice versa. Two databases do not automatically share an ACID transaction just because both are called inside one Java method.

If a gradual migration is required, establish a single primary write source and a synchronization mechanism with retries, reconciliation, and deduplication. Outbox/CDC can stream changes to the target system; consumers must be idempotent and lag must be monitored. When cutting over write authority, establish a pause/delta-sync procedure so no updates are lost.

Shadow reads can send the same query to the new adapter to compare results while returning only the primary source's result to clients. This detects discrepancies without double-write side effects. However, bound load, avoid over-executing sensitive queries, and normalize irrelevant differences like default ordering or timestamp formatting before comparing.

Data migration must verify:

- Record counts and foreign key relationships.
- Null values, defaults, and enums.
- Decimal scale, rounding, and timezones.
- Duplicates, unique keys, and collation.
- Order line sequencing or sortable data.
- Sequences/identities or ID generation schemes.
- History, audit trails, and soft-deleted data.

## 12. Common mistakes

**Contracts copying JPA APIs.** Exposing `JpaRepository`, `Specification`, `Pageable`, or entities into the application layer makes JDBC adapters hard to swap in. Express query needs using application types and semantics.

**Using a generic CRUD repository for every use case.** An overly broad interface creates unnecessary methods and pulls abstractions toward storage mechanics. Provide only operations use cases genuinely need.

**Checking only that code compiles.** Two adapters can compile yet differ on rollbacks, optimistic locking, ordering, or not-found handling. Run contract tests and integration tests against real databases.

**Opening separate transactions inside adapters.** `REQUIRES_NEW` or self-managed adapter transactions can break use case atomicity. Transactions should be decided at the application boundary unless a clear business reason demands otherwise.

**Assuming same database means same transaction.** JPA and JDBC coordinate only when sharing compatible `DataSource` and transaction manager configurations. Two independent databases or transaction managers do not automatically form one transaction.

**Migrating data via dual writes without recovery.** One side can succeed while the other fails. Establish a source of truth, outbox/CDC, idempotency, and reconciliation.

**Forcing contracts to hide real business differences.** If the new technology lacks support for an important semantic, do not silently drop it. Evaluate compensating in the adapter, intentionally updating the contract, or choosing another technology.

**Measuring success by changed file count alone.** Fewer files does not prove low coupling; an interface might still embed framework details. Evaluate by reasons for change, dependencies, and preserved behavior.

## 13. Checklist for evaluating a storage technology swap

Before finalizing an adapter swap, ask:

1. Do contracts express use case needs rather than JPA/JDBC APIs?
2. Do domain and application remain free of storage technology imports or annotations?
3. Do both adapters behave identically for found/not-found, create, update, and aggregate persistence?
4. Are invariants, unique constraints, and optimistic locking preserved?
5. Do use case transactions wrap all operations needing atomicity?
6. Are isolation, rollback, precision, timezone, and data ordering equivalent?
7. Can contract tests run against each adapter without editing unrelated test logic?
8. Are there integration tests for queries, transactions, and migrations on the target database?
9. Are primary write source, cutover, reconciliation, and rollback plans clear?
10. How many files outside adapters had to change, and does each change have a concrete reason?
11. Did any new dependencies leak to controllers or domain?
12. Were post-swap performance and operability measured under representative load?

A sound storage boundary turns replacing JPA with JDBC—or moving to another technology—into a change concentrated primarily in adapters and configuration. A contract is not a promise that all technologies behave identically; it is a clear specification of behaviors the application requires. When teams test contracts across implementations and transparently measure the code affected, they know how well the architecture isolates technology and where boundaries still need improvement.
