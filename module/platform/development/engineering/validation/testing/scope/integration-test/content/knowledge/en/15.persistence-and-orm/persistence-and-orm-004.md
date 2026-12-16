# Query Methods, JPQL, Native Queries, and Query Parameters

## 1. Why Must Repository Tests Look Down to the Real Database?

In the **Persistence and ORM** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, we need to verify real interactions among APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help build a stable integration suite in CI. One of the most frequently misunderstood seams is **Spring Data JPA repository → JPA provider → SQL → database**.

Consider an ordering system returning orders by customer, status, and timestamp:

- Does Spring Data JPA parse `findByCustomerIdAndStatusOrderByCreatedAtDesc(...)` as intended?
- Does a `@Query` use **Java entity and property names**, or did SQL table/column names slip in accidentally?
- Does native SQL use the right schema, `UUID`, `timestamp with time zone`, and PostgreSQL parameters?
- With null parameters, empty lists, boundary timestamps, or tied sort keys, do results still honor the contract?
- After mutating entities via bulk updates, does the persistence context return stale values?
- Are tests green because the real repository ran against PostgreSQL, or because they only verified calls to a mock?

**Lesson goal:** read and choose effectively among the three common query mechanisms; bind parameters safely; verify behavior on **real PostgreSQL** with Spring TestContext and Testcontainers; and recognize pitfalls around pagination, transactions, performance, and portability before adding the suite to CI.

A repository test containing only `verify(repository).findBy...(...)` on a mock **does not prove generated SQL is right or that PostgreSQL returns the expected data**. You need representative fixtures, real repository beans, real schemas/migrations, and assertions on read-back data.

## 2. Three Paths from Repository to Database

```mermaid
flowchart TB
    A["Service / integration test"] --> R["Spring Data JPA repository"]
    R --> D["Derived query method"]
    R --> J["JPQL @Query"]
    R --> N["Native SQL @Query"]
    D --> Q["JPA query model / provider"]
    J --> Q
    N --> S["PostgreSQL SQL"]
    Q --> S
    S --> DB[("PostgreSQL with real schema")]
    DB --> M["Entity, DTO, Page/Slice, or scalar"]
    M --> A
```

| Mechanism | Where Written? | Target Language | Strengths | Limitations & Risks |
| --- | --- | --- | --- | --- |
| **Derived query method** | Method name in `JpaRepository` | Spring Data parses method name and entity properties | Concise, readable for simple filters; easier to refactor in some cases than hand-written SQL | Long names, hard for complex predicates; wrong property or semantics hard to spot without tests |
| **JPQL `@Query`** | Query string on method or named query | Entities, properties, JPA associations; provider translates to SQL | Explicit predicates, joins, projections; relatively dialect-independent | Does not use raw table/column names; constructor projections and fetch joins need care |
| **Native query `@Query(nativeQuery = true)`** | Direct SQL | DB tables, columns, functions, and syntax | Fits vendor-specific SQL, CTEs, window functions, specialized tuning | Coupled to dialect/schema; must test on target DB; mapping and count/pagination are trickier |

**No single mechanism is always best.** Use derived queries for short lookups, JPQL when conditions/mappings demand clarity, and native SQL when specific database capabilities are genuinely needed. The key criterion is that **the data contract stays clear and verified**.

## 3. Shared Data Model Used in This Lesson

So all examples share consistent semantics, we use a `PurchaseOrder` entity with:

- `id`: unique UUID.
- `customerId`: customer UUID, without loading a `Customer` entity for these examples.
- `status`: `NEW`, `PAID`, or `CANCELLED`.
- `totalCents`: integer minor units, avoiding floating-point rounding issues in examples.
- `createdAt`: `Instant` representing an absolute point in time.

### 3.1. PostgreSQL DDL

Illustrative migration:

```sql
CREATE TABLE purchase_orders (
    id          UUID         PRIMARY KEY,
    customer_id UUID         NOT NULL,
    status      VARCHAR(20)  NOT NULL,
    total_cents BIGINT       NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL,
    CONSTRAINT ck_purchase_order_total
        CHECK (total_cents >= 0),
    CONSTRAINT ck_purchase_order_status
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE INDEX idx_purchase_orders_customer_created
    ON purchase_orders (customer_id, created_at DESC, id DESC);

CREATE INDEX idx_purchase_orders_customer_status_created
    ON purchase_orders
    (customer_id, status, created_at DESC, id DESC);
```

This is a **lesson schema**, not an existing migration in a learner repository. In real applications, migration versions are managed via Flyway/Liquibase or a chosen tool. Never let Hibernate auto-generate schemas only for tests and then claim production migrations were verified.

Suggested indexes support the illustrative filters/sorts; whether to add indexes and their column order should be decided from real workloads and `EXPLAIN (ANALYZE, BUFFERS)` on representative data, rather than assuming every index improves performance.

### 3.2. JPA Entity: Property Names Differ from Column Names

Java example using Jakarta Persistence (matching modern Spring Boot/JPA):

```java
package com.example.orders.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.time.Instant;
import java.util.UUID;

enum OrderStatus {
    NEW, PAID, CANCELLED
}

@Entity(name = "PurchaseOrder")
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_cents", nullable = false)
    private long totalCents;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {
        // Constructor for JPA.
    }

    public PurchaseOrder(
            UUID id,
            UUID customerId,
            OrderStatus status,
            long totalCents,
            Instant createdAt) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.totalCents = totalCents;
        this.createdAt = createdAt;
    }

    public UUID getId() { return id; }
    public UUID getCustomerId() { return customerId; }
    public OrderStatus getStatus() { return status; }
    public long getTotalCents() { return totalCents; }
    public Instant getCreatedAt() { return createdAt; }
}
```

The entity intentionally sets `@Entity(name = "PurchaseOrder")` while the table name is `purchase_orders`. This highlights an important rule:

- JPQL uses `PurchaseOrder` and `o.customerId`, `o.createdAt`.
- Native SQL uses `purchase_orders` and `o.customer_id`, `o.created_at`.
- Derived queries use **Java property names** like `CustomerId` and `CreatedAt`, not column names like `customer_id`.

Notice `@Enumerated(EnumType.STRING)` stores enum names in the `status` column; native queries must bind values matching the stored representation, such as the string `"PAID"`. If using enum ordinals, custom converters, or PostgreSQL native enums, binding/mapping strategies change and require dedicated tests.

## 4. Derived Query Methods: Reading Method Names as Contracts

Spring Data JPA can derive queries from method names:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {

    List<PurchaseOrder>
    findByCustomerIdAndStatusOrderByCreatedAtDesc(
            UUID customerId,
            OrderStatus status);

    List<PurchaseOrder>
    findTop3ByCustomerIdOrderByCreatedAtDescIdDesc(
            UUID customerId);

    Optional<PurchaseOrder> findByIdAndCustomerId(
            UUID id,
            UUID customerId);

    long countByCustomerIdAndStatus(
            UUID customerId,
            OrderStatus status);

    boolean existsByCustomerIdAndStatus(
            UUID customerId,
            OrderStatus status);
}
```

These examples assume `JpaRepository`, `List`, `Optional`, and `UUID` are imported. Method names encode intent:

`findByCustomerIdAndStatusOrderByCreatedAtDesc`

- `findBy`: fetch multiple results.
- `CustomerIdAndStatus`: both predicates must hold.
- `OrderByCreatedAtDesc`: descending by creation time.

`findTop3ByCustomerIdOrderByCreatedAtDescIdDesc` adds a cap of three rows and a secondary sort by `id`. The tie-breaker guarantees deterministic ordering when multiple orders share the same `createdAt`. With the first query sorting only by `createdAt`, orders having identical timestamps **have no guaranteed relative order**.

### 4.1. Common Keywords

| Pattern | Approximate Meaning | What to Test |
| --- | --- | --- |
| `findByStatus` | Compare status against one parameter | Enum mapping, valid values, empty results |
| `findByTotalCentsGreaterThanEqual` | Value >= threshold | At threshold, below, and above threshold |
| `findByCreatedAtBetween` | Time range with BETWEEN semantics | Both boundaries and timezone; consider half-open intervals |
| `findByStatusIn` | Set of statuses | Multi-value list and empty list |
| `findByCustomerIdIsNull` | Null column/property | Does schema allow null? Do not use on `NOT NULL` |
| `findByCodeContainingIgnoreCase` | Case-insensitive substring match per provider | Collation, Unicode chars, wildcards, and indexes |
| `findTop3By...OrderBy...` | Limit and sort | Tie-breaker, behavior with fewer than three rows |
| `existsBy...` / `countBy...` | Check existence / count rows | Are filters right and fixtures clean? |

**Do not treat method names like an arbitrary SQL parser.** Query derivation obeys Spring Data syntax and precedence rules; long `And`/`Or` combinations can parse differently from business intent. When predicates get complex, use JPQL with explicit parentheses, Criteria/Specification, or another explicit query builder.

### 4.2. Extra Caution with `Or`, `And`, and `null`

Consider:

```java
List<PurchaseOrder> findByCustomerIdAndStatusOrStatus(
        UUID customerId,
        OrderStatus firstStatus,
        OrderStatus secondStatus);
```

Do not assume this is equivalent to:

```sql
WHERE customer_id = :customerId
  AND status IN (:firstStatus, :secondStatus)
```

Because an `Or` expression does not automatically scope both branches to `customerId`. If the contract is "customer A AND (NEW or PAID)", use `findByCustomerIdAndStatusIn(customerId, statuses)` or JPQL with explicit parentheses. **Tests must include customer B's data** to catch records leaking across the `OR` branch.

With null arguments, equality-based derived queries may be interpreted by Spring Data using `IS NULL` rules in supported forms; never turn that into an implicit "ignore filter when null" mechanism. A clearer API convention keeps fixed queries non-null and builds separate queries for optional filters.

### 4.3. Returning `Optional`, `List`, `Page`, or `Slice`?

- `Optional<PurchaseOrder>`: appropriate when business logic expects 0 or 1 result. If the query actually returns multiple rows for a single result, it errors rather than silently picking the first row.
- `List<PurchaseOrder>`: appropriate when results are small or bounded; empty matches normally return an empty list.
- `Page<PurchaseOrder>`: holds page content **and** total element/page metadata; may trigger an additional `COUNT` query.
- `Slice<PurchaseOrder>`: knows whether a next page exists without necessarily counting total rows; useful when `COUNT` is expensive.
- `Stream<PurchaseOrder>`: requires careful cursor/resource and transaction management; never return streams casually past the open lifecycle of the `EntityManager`.

Pick the return type matching what you need to assert—never default to `Page` everywhere just because it carries extra metadata.

## 5. JPQL: Querying with Java Entities and Properties

JPQL is not raw SQL you can copy-paste from `psql`. For example, fetching a customer's orders in a **half-open** time window `[fromInclusive, untilExclusive)`:

```java
@Query("""
       select o
       from PurchaseOrder o
       where o.customerId = :customerId
         and o.createdAt >= :fromInclusive
         and o.createdAt < :untilExclusive
       order by o.createdAt asc, o.id asc
       """)
List<PurchaseOrder> findWithinWindow(
        @Param("customerId") UUID customerId,
        @Param("fromInclusive") Instant fromInclusive,
        @Param("untilExclusive") Instant untilExclusive);
```

Here `PurchaseOrder` is the entity name, while `customerId`, `createdAt`, and `id` are property names. Do not write `purchase_orders` or `customer_id` in this JPQL.

**Why use half-open intervals?** Adjacent windows `[00:00, 01:00)` and `[01:00, 02:00)` do not double-count records falling right at `01:00`, while avoiding microsecond/nanosecond precision debates like `23:59:59.999...`. Tests should place records right at `fromInclusive`, just before `untilExclusive`, and **exactly at `untilExclusive`** to prove boundary behavior.

### 5.1. `@Param` with Named Parameters

`:customerId`, `:fromInclusive`, and `:untilExclusive` are JPQL named parameters. `@Param("customerId")` explicitly maps the Java argument to each parameter name.

```java
@Query("""
       select o
       from PurchaseOrder o
       where o.customerId = :customerId
         and o.status = :status
       """)
List<PurchaseOrder> findByCustomerAndState(
        @Param("customerId") UUID customerId,
        @Param("status") OrderStatus status);
```

In large codebases, named parameters are much easier to review than positional parameters. Explicit `@Param` also avoids depending on whether the build retains Java parameter names (`-parameters`).

### 5.2. Positional Parameters: Valid but Easy to Swap by Mistake

```java
@Query("""
       select o from PurchaseOrder o
       where o.customerId = ?1
         and o.status = ?2
       """)
List<PurchaseOrder> findByCustomerAndStatePositional(
        UUID customerId,
        OrderStatus status);
```

When reordering arguments or adding predicates, it is easy to forget updating `?1`/`?2`. In queries with multiple parameters of the same type (`UUID` or `String`), swapped bindings still compile and only surface when running against real data.

### 5.3. Projections: Fetch Only Needed Data

If a dashboard only needs total amounts by status, avoid loading full entities unconditionally:

```java
package com.example.orders.persistence;

public record OrderStatusSummary(
        OrderStatus status,
        Long orderCount,
        Long totalCents) {
}
```

JPQL constructor projection:

```java
@Query("""
       select new com.example.orders.persistence.OrderStatusSummary(
           o.status, count(o), sum(o.totalCents))
       from PurchaseOrder o
       where o.customerId = :customerId
       group by o.status
       """)
List<OrderStatusSummary> summarizeCustomer(
        @Param("customerId") UUID customerId);
```

The class path inside `select new ...` must be the DTO's actual fully qualified name, and constructor parameter types must match the provider's aggregate return types. Tests should seed at least two statuses and verify each group and total independently, not merely assert the returned row count.

When no rows match the filter, `GROUP BY` queries normally return **zero groups**, rather than defaulting to zero-sum records for every status. If the API requires zero-filled statuses, the service must backfill missing statuses and test that explicitly.

## 6. Native SQL: Power and Dependency on PostgreSQL

Native queries use real table and column names. Example fetching paid orders with pagination:

```java
@Query(
    value = """
            select p.*
            from purchase_orders p
            where p.customer_id = :customerId
              and p.status = :status
            order by p.created_at desc, p.id desc
            """,
    countQuery = """
            select count(*)
            from purchase_orders p
            where p.customer_id = :customerId
              and p.status = :status
            """,
    nativeQuery = true
)
Page<PurchaseOrder> pageNativeByCustomerAndStatus(
        @Param("customerId") UUID customerId,
        @Param("status") String status,
        Pageable pageable);
```

This pattern passes `OrderStatus.PAID.name()` to `status` because the illustrative schema stores string `"PAID"`. With `PageRequest.of(0, 10)`, Spring Data JPA/the JPA provider applies pagination per SQL dialect support; never concatenate user strings into `LIMIT`/`OFFSET` clauses.

`countQuery` is written explicitly so Spring Data does not have to guess a count query from complex native SQL. On incomplete pages or certain cases, the framework may optimize/skip executing the count query on a given call; what you should assert is that **`page.getTotalElements()` accurately reflects matching records**.

### 6.1. Why Not Use Native Queries for Everything?

Native SQL unlocks CTEs, window functions, JSONB operators, PostgreSQL-specific functions, or query hints that JPQL cannot easily express. In return:

- Renaming tables/columns in migrations breaks queries even when Java properties remain unchanged.
- `UUID`, arrays, `jsonb`, `TIMESTAMPTZ`, and native enums require proper PostgreSQL binding/mapping.
- Selecting an incomplete column subset into an entity can fail or produce partial data; select all required columns or use an explicit DTO/projection.
- Native pagination/sorting with complex queries has constraints depending on Spring Data version and dialect; tests must run with the project's actual library versions.
- A query passing on H2 is not guaranteed to run on PostgreSQL.

Native queries are worth using when they deliver specific technical value and **real PostgreSQL integration tests** guard syntax, type binding, mapping, counting, and edge-case behavior.

### 6.2. Entity Mapping and DTO Mapping Are Different

Native `select p.*` can map back to `PurchaseOrder` when column aliases align with entity mappings. However, an aggregate query like:

```sql
SELECT customer_id, COUNT(*) AS total
FROM purchase_orders
GROUP BY customer_id;
```

must not return `List<PurchaseOrder>`: columns like ID, status, and createdAt are missing to construct an entity. Use an interface projection, `@SqlResultSetMapping`/provider-appropriate DTO mapping, or JPQL constructor projection if native SQL is not required.

### 6.3. `Pageable` and Dynamic Sorting

`Pageable` passes page/size and may carry `Sort`. For native queries, appending dynamic sorts into SQL depends on query parsers and Spring Data/JPA versions. The native example above **hardcodes a fixed order**:

```sql
ORDER BY p.created_at DESC, p.id DESC
```

and tests call `PageRequest.of(0, 2)` **without passing dynamic sort**. When clients choose sort columns, define an **allowlist** of sortable columns, maintain controlled query variants, or use a safe builder; never concatenate client-supplied `sortBy` strings into SQL.

## 7. Safe Parameter Binding and Edge Cases

### 7.1. Parameters Protect Data, Not SQL Structure

Safe example:

```java
@Query("""
       select o from PurchaseOrder o
       where o.customerId = :customerId
       """)
List<PurchaseOrder> findCustomerOrders(
        @Param("customerId") UUID customerId);
```

`customerId` is bound by the provider as a parameterized query. Callers cannot turn it into arbitrary JPQL fragments via crafted input strings.

Unsafe example:

```java
// DO NOT USE: builds SQL structure from untrusted input.
String sql = "select * from purchase_orders where status = '"
        + request.getStatus() + "'";
```

Beyond SQL injection, string concatenation complicates enum/UUID/timezone typing and escaping. **Named parameters only substitute values**—never table names, column names, `ORDER BY` clauses, or structural SQL fragments; structural parts must come from allowlists or trusted configuration.

### 7.2. Collections with `IN` and Empty Lists

```java
@Query("""
       select o from PurchaseOrder o
       where o.customerId = :customerId
         and o.status in :statuses
       """)
List<PurchaseOrder> findByStatuses(
        @Param("customerId") UUID customerId,
        @Param("statuses") Collection<OrderStatus> statuses);
```

This requires importing `Collection`. With a list containing `PAID` and `NEW`, the query returns matching statuses. For **empty lists**, do not assume every JPA provider/dialect and every JPQL/native SQL query behaves identically. SQL `IN ()` can be invalid in some dialects; Spring Data handles certain optimizations, yet you should not extrapolate that to every `@Query`.

A clear policy is validating at the service/adapter boundary:

```java
if (statuses.isEmpty()) {
    return List.of();
}
return repository.findByStatuses(customerId, statuses);
```

If an empty list means "skip filter", write a separate query branch and test that case explicitly rather than relying on undocumented provider internals.

### 7.3. Optional Filters and `null`

A common JPQL pattern:

```java
@Query("""
       select o from PurchaseOrder o
       where o.customerId = :customerId
         and (:status is null or o.status = :status)
       order by o.createdAt desc, o.id desc
       """)
List<PurchaseOrder> searchByOptionalStatus(
        @Param("customerId") UUID customerId,
        @Param("status") OrderStatus status);
```

This pattern uses `null` to mean **do not filter by status**, which differs from `o.status IS NULL`. It works for a couple of simple filters, though `OR` predicates can affect index usage; for many optional filters consider `Specification`/Criteria/QueryDSL or dedicated fixed queries.

**Never leave `null` ambiguous.** Test both when status is provided and when it is omitted, alongside another customer's data to catch dropped customer predicates.

### 7.4. `LIKE`, Wildcards, and Escaping

When queries use `LIKE` for string search, `%` and `_` inside input act as SQL pattern wildcards. Parameter binding protects against **SQL injection**, but it does not automatically treat wildcards as literal characters.

When the contract requires "matching the exact substring entered by the user", specify wildcard escaping and database/provider-compatible `ESCAPE` handling (or supported derived-query escaping) and test `%`, `_`, backslashes, and Unicode. For case-insensitive search, PostgreSQL collations and indexes also form part of real behavior to verify.

### 7.5. Time, Timezones, and Precision

In the ordering app, `createdAt` of type `Instant` is stored in PostgreSQL `TIMESTAMPTZ`. Keep in mind:

- `Instant` is an absolute moment in time and carries no user display timezone.
- `TIMESTAMPTZ` is normalized by PostgreSQL to an instant, while display depends on session timezone.
- Storage precision in PostgreSQL may differ from JVM `Instant` nanosecond precision.
- Never write `<= 23:59:59.999999999` for end-of-day filters; prefer half-open ranges.

When asserting timestamps, compare at the precision guaranteed by the contract and schema, without assuming the database preserves full Java nanosecond precision.

## 8. Pagination: Counts, Ordering, and Data Consistency

### 8.1. Why Are Tie-Breakers Necessary?

Suppose two orders share the exact same `createdAt`. With only:

```sql
ORDER BY created_at DESC
```

the database can return them in different orders across runs or after query plan changes. Under offset pagination, that can duplicate or skip rows between pages.

Explicit sorting:

```sql
ORDER BY created_at DESC, id DESC
```

establishes a deterministic total order since `id` is unique. Still, **offset pagination does not guarantee an immutable snapshot across requests** if concurrent inserts or deletes occur. If you need stable traversal over large feeds during continuous writes, consider keyset/seek pagination and appropriate snapshot/isolation designs.

### 8.2. Page and Slice

With `PageRequest.of(0, 2)`:

```java
Page<PurchaseOrder> page = repository
        .pageNativeByCustomerAndStatus(
                customerId,
                OrderStatus.PAID.name(),
                PageRequest.of(0, 2));

assertThat(page.getContent()).hasSizeLessThanOrEqualTo(2);
assertThat(page.getNumber()).isZero();
```

These two assertions **do not** prove the query is right: it might return the wrong customer's rows or wrong statuses. Assert exact IDs, order, `totalElements`, and subsequent pages across fixtures with enough distinct data.

`Page` can incur expensive `COUNT` queries on large tables. `Slice` fits UIs that only ask "is there a next page?" without needing a total count. Cap incoming page sizes to prevent a single request from loading millions of entities into memory.

### 8.3. JPQL `JOIN FETCH` and Collection Pagination

When an entity has a `@OneToMany` collection, a `JOIN FETCH` on the collection multiplies SQL rows. Combining it with `Pageable` risks incorrect/in-memory pagination or warnings depending on Hibernate/provider and settings.

For example, assuming a hypothetical `PurchaseOrder.lines` relationship:

```java
// BE CAREFUL paging a collection fetch:
@Query("""
       select o from PurchaseOrder o
       left join fetch o.lines
       where o.customerId = :customerId
       """)
Page<PurchaseOrder> pageWithLines(
        @Param("customerId") UUID customerId,
        Pageable pageable);
```

This is an **illustrative anti-pattern** (the simple entity in this lesson has no `lines` relationship). A more reliable approach: paginate IDs or root entities first with a stable order, then fetch associations for **that page's IDs** in a second query; or use purpose-built DTO projections. Test multiple orders with multiple lines each to catch duplicate rows or wrong page sizes.

## 9. Bulk Updates: Query Runs Right, Yet EntityManager Goes Stale

Spring Data JPA supports update/delete statements in `@Query` via `@Modifying`:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Transactional
@Query("""
       update PurchaseOrder o
       set o.status = :newStatus
       where o.customerId = :customerId
         and o.status = :oldStatus
       """)
int transitionStatus(
        @Param("customerId") UUID customerId,
        @Param("oldStatus") OrderStatus oldStatus,
        @Param("newStatus") OrderStatus newStatus);
```

This assumes `@Transactional` from Spring and `@Modifying`/`@Query` from Spring Data JPA, with matching imports. The returned integer represents rows affected by the bulk update.

**The trap:** JPQL bulk updates/deletes hit the database directly and usually **bypass entities already managed in the persistence context**. If an entity was loaded earlier, the Java object can still show `NEW` even after the DB row became `PAID`.

`flushAutomatically = true` flushes pending changes before the bulk query; `clearAutomatically = true` clears managed entities afterward. Yet `clear` detaches **every** entity in the context—not only updated orders—and can affect code still holding references. Choose flags per use case rather than adding them blindly to every query without understanding lifecycle impact.

### 9.1. Bulk Updates Differ from Calling Setters Per Entity

JPQL bulk updates can bypass entity callbacks, normal dirty checking, cascading, and optimistic locking/`@Version` checks performed on single-entity updates. If business rules require `@PreUpdate`, `@Version`, or per-entity domain events, pick an update mechanism that honors them and test it explicitly.

Never invoke bulk updates outside a transaction when the provider/driver requires one. In production, transactions belong at the service/use-case boundary rather than relying on test-managed transactions to mask missing application transactions.

### 9.2. Tests Need Intentional `flush` and `clear`

JPA maintains a first-level cache inside `EntityManager`. A test like:

```java
PurchaseOrder order = repository.save(new PurchaseOrder(...));
PurchaseOrder fetched = repository.findById(order.getId()).orElseThrow();
assertThat(fetched).isSameAs(order);
```

can pass **without issuing a SQL SELECT** because `EntityManager` hands back the already-managed entity. When verifying a real repository query, flush fixture data, clear the persistence context, and then **invoke the target query**:

```java
repository.save(entity);
repository.flush();
entityManager.clear();

List<PurchaseOrder> actual =
        repository.findByCustomerIdAndStatusOrderByCreatedAtDesc(
                customerId, OrderStatus.PAID);
```

The `flush + clear` technique reduces dependence on the first-level cache; it does **not** replace testing real commits. `flush` sends SQL within the current transaction, which can still roll back afterward.

## 10. Integration Test Suite with `@DataJpaTest` and PostgreSQL Testcontainers

This is the core of the lesson: verifying derived queries, JPQL, native SQL, and parameter binding **on the real PostgreSQL engine**. Assumed setup:

- Spring Boot/JPA/JUnit Jupiter, PostgreSQL JDBC driver, Testcontainers JUnit Jupiter + PostgreSQL.
- `PurchaseOrder` entity, `OrderStatus` enum, and repository bean with the methods above.
- Migration creating `purchase_orders` matching Section 3, executed in the test context via Flyway/Liquibase or the project's migration tool.
- Test database free of other tests' rows; each method generates fresh UUIDs.

### 10.1. Complete Repository for the Test Suite

```java
package com.example.orders.persistence;

import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {

    List<PurchaseOrder>
    findByCustomerIdAndStatusOrderByCreatedAtDesc(
            UUID customerId, OrderStatus status);

    List<PurchaseOrder>
    findTop3ByCustomerIdOrderByCreatedAtDescIdDesc(UUID customerId);

    Optional<PurchaseOrder> findByIdAndCustomerId(
            UUID id, UUID customerId);

    long countByCustomerIdAndStatus(UUID customerId, OrderStatus status);

    boolean existsByCustomerIdAndStatus(UUID customerId, OrderStatus status);

    @Query("""
           select o from PurchaseOrder o
           where o.customerId = :customerId
             and o.createdAt >= :fromInclusive
             and o.createdAt < :untilExclusive
           order by o.createdAt asc, o.id asc
           """)
    List<PurchaseOrder> findWithinWindow(
            @Param("customerId") UUID customerId,
            @Param("fromInclusive") Instant fromInclusive,
            @Param("untilExclusive") Instant untilExclusive);

    @Query(
        value = """
                select p.* from purchase_orders p
                where p.customer_id = :customerId
                  and p.status = :status
                order by p.created_at desc, p.id desc
                """,
        countQuery = """
                select count(*) from purchase_orders p
                where p.customer_id = :customerId
                  and p.status = :status
                """,
        nativeQuery = true
    )
    Page<PurchaseOrder> pageNativeByCustomerAndStatus(
            @Param("customerId") UUID customerId,
            @Param("status") String status,
            Pageable pageable);

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Transactional
    @Query("""
           update PurchaseOrder o
           set o.status = :newStatus
           where o.customerId = :customerId
             and o.status = :oldStatus
           """)
    int transitionStatus(
            @Param("customerId") UUID customerId,
            @Param("oldStatus") OrderStatus oldStatus,
            @Param("newStatus") OrderStatus newStatus);
}
```

The examples use `@Query` for JPQL and native SQL, while derived queries carry no annotation. Never write both a long derived method name and a different `@Query` thinking both predicates automatically combine: **when `@Query` is present, the declared query defines the method's behavior**.

### 10.2. Configuring `@DataJpaTest` Without Swapping PostgreSQL for H2

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest(properties = {
        "spring.jpa.hibernate.ddl-auto=validate"
})
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class PurchaseOrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired PurchaseOrderRepository repository;
    @Autowired EntityManager entityManager;

    private PurchaseOrder order(
            UUID customerId,
            OrderStatus status,
            String timestamp) {
        return new PurchaseOrder(
                UUID.randomUUID(),
                customerId,
                status,
                1250L,
                Instant.parse(timestamp));
    }

    private void insertFixture(PurchaseOrder... orders) {
        repository.saveAll(List.of(orders));
        repository.flush();
        entityManager.clear();
    }

    @Test
    void derivedQueryFiltersBothCustomerAndStatus() {
        UUID target = UUID.randomUUID();
        UUID otherCustomer = UUID.randomUUID();

        PurchaseOrder earlier = order(
                target, OrderStatus.PAID,
                "2026-01-10T10:00:00Z");
        PurchaseOrder later = order(
                target, OrderStatus.PAID,
                "2026-01-11T10:00:00Z");
        PurchaseOrder wrongStatus = order(
                target, OrderStatus.NEW,
                "2026-01-12T10:00:00Z");
        PurchaseOrder wrongCustomer = order(
                otherCustomer, OrderStatus.PAID,
                "2026-01-13T10:00:00Z");

        insertFixture(
                earlier, later, wrongStatus, wrongCustomer
        );

        List<PurchaseOrder> actual = repository
                .findByCustomerIdAndStatusOrderByCreatedAtDesc(
                        target, OrderStatus.PAID);

        assertThat(actual)
                .extracting(PurchaseOrder::getId)
                .containsExactly(later.getId(), earlier.getId());
    }

    @Test
    void jpqlWindowIncludesStartAndExcludesEnd() {
        UUID customer = UUID.randomUUID();
        PurchaseOrder atStart = order(
                customer, OrderStatus.NEW,
                "2026-02-01T00:00:00Z");
        PurchaseOrder inside = order(
                customer, OrderStatus.PAID,
                "2026-02-01T12:00:00Z");
        PurchaseOrder atEnd = order(
                customer, OrderStatus.PAID,
                "2026-02-02T00:00:00Z");

        insertFixture(atStart, inside, atEnd);

        List<PurchaseOrder> actual = repository.findWithinWindow(
                customer,
                Instant.parse("2026-02-01T00:00:00Z"),
                Instant.parse("2026-02-02T00:00:00Z"));

        assertThat(actual)
                .extracting(PurchaseOrder::getId)
                .containsExactly(atStart.getId(), inside.getId());
    }

    @Test
    void nativeQueryUsesCorrectCountAndStableOrder() {
        UUID customer = UUID.randomUUID();
        PurchaseOrder first = order(
                customer, OrderStatus.PAID,
                "2026-03-01T10:00:00Z");
        PurchaseOrder second = order(
                customer, OrderStatus.PAID,
                "2026-03-02T10:00:00Z");
        PurchaseOrder third = order(
                customer, OrderStatus.PAID,
                "2026-03-03T10:00:00Z");
        PurchaseOrder ignored = order(
                customer, OrderStatus.CANCELLED,
                "2026-03-04T10:00:00Z");

        insertFixture(first, second, third, ignored);

        Page<PurchaseOrder> page0 = repository
                .pageNativeByCustomerAndStatus(
                        customer,
                        OrderStatus.PAID.name(),
                        PageRequest.of(0, 2));
        Page<PurchaseOrder> page1 = repository
                .pageNativeByCustomerAndStatus(
                        customer,
                        OrderStatus.PAID.name(),
                        PageRequest.of(1, 2));

        assertThat(page0.getTotalElements()).isEqualTo(3L);
        assertThat(page0.getContent())
                .extracting(PurchaseOrder::getId)
                .containsExactly(third.getId(), second.getId());
        assertThat(page1.getContent())
                .extracting(PurchaseOrder::getId)
                .containsExactly(first.getId());
    }

    @Test
    void bulkUpdateIsObservableAfterClearingContext() {
        UUID customer = UUID.randomUUID();
        PurchaseOrder order = order(
                customer, OrderStatus.NEW,
                "2026-04-01T10:00:00Z");
        insertFixture(order);

        int affected = repository.transitionStatus(
                customer, OrderStatus.NEW, OrderStatus.PAID);

        assertThat(affected).isEqualTo(1);
        PurchaseOrder reloaded = repository
                .findById(order.getId())
                .orElseThrow();
        assertThat(reloaded.getStatus())
                .isEqualTo(OrderStatus.PAID);
    }
}
```

**Readiness level of the example:** the test class above is a fairly complete JUnit/Spring Data JPA structure, yet it still requires a project declaring dependencies, package scanning, entity/repository, matching DDL migrations, and working Docker. `postgres:16-alpine` is an illustrative tag and should be pinned/managed per CI policy. Under `ddl-auto=validate`, Hibernate verifies mappings against the existing schema; if migrations did not run or the schema mismatches, tests must fail on setup rather than auto-creating tables to proceed.

### 10.3. What Did the Tests Verify?

| Test Method | Valuable Evidence | What Remains Unproven |
| --- | --- | --- |
| `derivedQueryFiltersBothCustomerAndStatus` | Derived query filters customer/status and sorts by timestamp in PostgreSQL | Does not prove HTTP API or customer authorization |
| `jpqlWindowIncludesStartAndExcludesEnd` | Bound `Instant` parameters, time boundaries, and JPQL mapping are right | Does not prove all HTTP input timezones parse cleanly |
| `nativeQueryUsesCorrectCountAndStableOrder` | Native SQL, status parameter, count, and page size on PostgreSQL across multi-row fixture | Does not prove performance or stability under concurrent writes between pages |
| `bulkUpdateIsObservableAfterClearingContext` | Bulk JPQL affects exactly one row and reloaded entity shows new status | Does not prove entity callbacks, versions, or external transaction commits |

### 10.4. A Critical Limitation of `@DataJpaTest`

Under standard Spring Boot test slice behavior, `@DataJpaTest` runs each test inside a **test-managed transaction** and rolls back afterward. That is great for fixture isolation; flushed inserts/SQL are genuinely processed by PostgreSQL inside the test transaction, yet **there is no durable business commit**.

When you need to prove:

- A `@Transactional` service genuinely commits after returning.
- Deferred constraints are verified at commit.
- Two independent transactions contend on locks or isolation levels.
- Outbox events are only processed after commit.

write an **integration test aligned with the transaction boundary** (such as `@SpringBootTest` invoking the service through a Spring proxy without `@Transactional` on the test), or deliberately manage ending the test transaction with `TestTransaction`. Never use `flush()` as proof of `commit()`.

## 11. Designing Strong Fixtures: Data Must Defend Against Broken Queries

A test that inserts only **one** `PAID` order for customer A and then queries for A's `PAID` orders is far too weak: even a query missing `customerId` or `status` returns that exact record.

Strong fixtures need **negative controls**:

| Condition Under Test | Extra Fixture Needed | Bug Caught |
| --- | --- | --- |
| Right customer | An order with the same status belonging to customer B | Query missing customer filter or broken `OR` |
| Right status | An order with another status belonging to customer A | Query missing status filter |
| Time ordering | At least two orders with distinct timestamps | Missing `ORDER BY` or reversed direction |
| Tie-breaker | Two orders with the **same** timestamp and distinct IDs | Nondeterministic ordering during pagination |
| Window `[from, until)` | Rows at start, inside, and exactly at end boundary | Confusing `<` with `<=` or wrong timezone |
| Pagination | At least 3 matching rows when page size is 2 | Wrong count, offset, order, or filter |
| Empty results | A customer with no orders | Properly returns empty list / `Optional.empty` instead of failing |
| Status list | Two valid statuses and one excluded status | Broken `IN` or empty-list handling |
| Bulk update | Two matching orders, one non-matching order | Over-broad update, wrong affected row count |
| Tenant/authorization scope | Same business attributes in another tenant | Query leaks data across tenants |

If the real app uses multi-tenancy, filtering only by `customerId` may **not suffice**. Repository queries must enforce the right `tenantId`/scope, and integration tests must intentionally seed customers/orders in another tenant. Evaluate access control at the API/service boundary and verify data isolation in the repository; never assume calling `findByCustomerId` automatically guarantees authorization.

### 11.1. Fixtures and Rollbacks Must Be Independent

Use fresh UUIDs per test to prevent row collisions across parallel classes. `@DataJpaTest` post-test rollback normally cleans up, yet rows written on another thread/transaction, by external services, or via `REQUIRES_NEW` listeners **will not roll back with the test**. For those integration tests, plan ID/namespace cleanup or isolated databases/schemas/containers.

Never rely on test execution order or leftover rows from earlier runs. Tests must pass standalone and across the full suite with identical results under equivalent environments.

## 12. Diagnosing Failures by Layer

| Symptom | Likely Cause to Inspect | Priority Evidence |
| --- | --- | --- |
| Spring context fails to create repository | Wrong property name in derived query, invalid JPQL, unscanned entity | Exception chain and failing method/query name |
| `QueryCreationException` | Spring Data cannot parse query/method or metadata mismatch | `Caused by`, property path, JPQL constructor/class name |
| `SQLGrammarException` or `BadSqlGrammarException` | Native SQL wrong table/column, dialect, syntax, or mapping | Rendered SQL, PostgreSQL error code, migration/schema |
| `InvalidDataAccessApiUsageException` | Incompatible parameter/return type/query, wrong update usage | Spring Data/JPA stack trace, `@Modifying`, query signature |
| Query unexpectedly returns empty list | Wrong enum/UUID/time binding, wrong filter, unflushed fixture | Fixture IDs, secret-redacted SQL/bind logs, real table rows |
| Query returns extra records | Missing tenant/customer/status filter, broken `OR` grouping | Negative control rows in fixture |
| Right IDs returned in shifting order | Missing tie-breaker, offset under concurrent inserts | SQL `ORDER BY`, IDs/timestamps, consecutive pages |
| Bulk update changes DB yet entity stays stale | Persistence context holds stale entity | Flush/clear, version/callback behavior |
| Fast on tiny fixtures, slow in production | Index/query plan or N+1, expensive count query | SQL count, `EXPLAIN ANALYZE` on representative data, metrics |
| Fails only in CI, passes locally/on H2 | PostgreSQL dialect, migration, timezone, extension differences | PostgreSQL image/version, driver, schema, CI logs |
| Assertion passes with zero SQL emitted | First-level cache or mocked repository | Hibernate SQL logs, `flush + clear`, context/bean type |

### 12.1. Deliberate SQL and Parameter-Bind Logging

During investigation, enable SQL logging and parameter-bind loggers **matching your Hibernate version** in tests. Illustrative Spring Boot config:

```properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
# Hibernate 6: consider parameter binding logger:
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Across other Hibernate versions, bind logger names may differ. **Never leave bind TRACE permanently enabled on CI using real data**, since bound parameters can contain PII, tokens, or sensitive business values. Enable only in controlled environments with synthetic data, redaction, and proper artifact retention.

When a query reports an SQL syntax error, distinguish:

1. **Query failed to parse:** likely JPQL syntax/metadata error during repository bean creation.
2. **Translated to SQL yet rejected by DB:** inspect the PostgreSQL error and actual SQL statement.
3. **SQL ran yet mapping/return type failed:** inspect entity fields, enums, projection/DTO constructors, and aliases.
4. **Wrong logical output:** inspect fixtures, filters, sort order, time boundaries, and negative controls.

Increasing Testcontainers timeouts will never fix JPQL referencing a column name or native SQL targeting a missing table.

## 13. Separate Performance and Correctness Questions

An integration test with 10 rows can catch a broken filter predicate yet miss a query that degrades on a million rows. Conversely, `EXPLAIN` reveals the query plan under measured conditions without proving business filtering is accurate.

### 13.1. N+1 Queries

With lazy associations on an entity, a loop:

```java
for (PurchaseOrder order : orders) {
    // Hypothetical example assuming an order.lines association:
    // order.getLines().size();
}
```

can emit extra queries per order when touching the association. The current lesson uses an entity without associations, so this represents a **risk when expanding mappings**, rather than code runnable directly against Section 3's model.

Control it with projections, targeted `@EntityGraph`/fetch joins, batch fetching, or batched ID queries depending on the case. Measure SQL counts on fixtures with many orders and multiple lines per order; running a single order will not clearly expose N+1.

### 13.2. Performance Tests Need Their Own Budget

When SLAs enforce latency budgets on queries:

- Separate small correctness tests from benchmarks/load tests running at representative scale.
- Observe SQL, query plans, indexes, caches, network, and DB statistics.
- Never enforce tight millisecond thresholds on shared CPU/I/O CI runners; that creates false flakiness.
- For pagination, measure the `COUNT` query, filters, and sort too—not merely content fetch latency.

Never optimize by dropping `tenantId` or `status` predicates or skipping authorization checks. Speed does not compensate for wrong data.

## 14. Case-Study Exercises

### Case A — Confusing JPQL with SQL Syntax

```java
@Query("select * from purchase_orders where customer_id = :id")
List<PurchaseOrder> findOrders(@Param("id") UUID id);
```

**Question:** Why does Spring fail during query creation?

**Hint:** This is SQL, whereas `@Query` defaults to JPQL. Either write JPQL against the entity:

```java
@Query("""
       select o from PurchaseOrder o
       where o.customerId = :id
       """)
List<PurchaseOrder> findOrders(@Param("id") UUID id);
```

or explicitly declare `nativeQuery = true` and test on real PostgreSQL.

### Case B — Query Leaks Another Customer's Data

```java
List<PurchaseOrder> findByCustomerIdAndStatusOrStatus(
        UUID customerId, OrderStatus first, OrderStatus second);
```

Current tests only have orders for customer A, so they pass. Once customer B has a `PAID` order, the query unexpectedly returns B's order.

**Hint:** `OR` does not group as `customerId AND (status1 OR status2)` as intended. Use `StatusIn` or JPQL with explicit parentheses, and add a customer B fixture for regression protection. In multi-tenant systems, this is also a high-priority data-isolation defect.

### Case C — Date Range Includes the First Record of the Next Day

```java
where o.createdAt between :fromTime and :untilTime
```

The test intends to filter February 1 with `untilTime` set to `2026-02-02T00:00:00Z`, yet a record at that exact instant is still returned.

**Hint:** `BETWEEN` is normally inclusive on both ends. For `[startOfDay, nextStartOfDay)`, use `>= :fromTime and < :untilTime`. Verify start/end boundaries with exact boundary fixtures and explicit timezones.

### Case D — Native Pagination Reports Wrong `totalElements`

A native query filters `status = 'PAID'`, yet its `countQuery` only filters `customer_id`. The page content holds two PAID rows while `page.getTotalElements()` counts NEW and CANCELLED orders too.

**Hint:** The count predicates must match **the exact same logical dataset** as the content query (avoiding multiplied counts from child joins by counting distinct parents when needed). Test across multiple statuses and assert `totalElements` and page counts.

### Case E — Bulk Update Leaves In-Memory Object `NEW`

The repository runs `update PurchaseOrder o set o.status = PAID ...`, and the test checks the previously loaded object and still sees `NEW`.

**Hint:** Bulk JPQL bypasses managed entity state. Verify flush/clear behavior and reload from DB; consider `@Version`, callbacks, and transaction semantics. Do not assume the DB update failed merely because the stale Java object still holds the old value.

### Case F — Green on H2, Red on PostgreSQL

Native SQL uses vendor syntax, UUID casts, or JSONB operators not handled identically by H2. Local runs use an embedded database while CI production-like tests use PostgreSQL.

**Hint:** If PostgreSQL compatibility is the goal, run PostgreSQL Testcontainers in repository integration tests with real migrations, schemas, and drivers. Do not twist production SQL solely to appease H2 when core features depend on PostgreSQL.

### Comprehensive Practice Exercise

Design additional tests using the lesson's schema:

1. **Derived query:** verify `findTop3ByCustomerIdOrderByCreatedAtDescIdDesc` across five orders where two share `createdAt`; assert the exact three IDs per tie-breaker.
2. **JPQL:** seed two statuses and two customers; call `summarizeCustomer`, verifying counts and `totalCents` sums per status without mixing customers.
3. **Native SQL:** test `pageNativeByCustomerAndStatus` with page size 2, pages 0/1, and a status with zero matches; assert `totalElements` and deterministic order.
4. **Empty parameter:** decide the policy for `statuses = []` (return empty list or skip filter); implement a service guard and test both branches if business requires them.
5. **Bulk update:** transition `NEW → PAID` for customer A, verify customer B's `NEW` orders stay untouched; flush/clear, re-query, and assert affected row count.
6. **Failure at commit:** assume a unique/deferrable constraint requirement, design a dedicated test proving failure at flush or commit per constraint mode; explain why default `@DataJpaTest` rollback may not suffice.

For each test, document **Given – When – Then**, transaction scope, negative control data, query type executed, and what remains unproven. Never use `assertThat(result).isNotEmpty()` as the sole assertion for a multi-predicate query.

## 15. Pre-CI Checklist for Repository Integration Tests

- [ ] Identified each query as derived, JPQL, or native; used exact property names or table/column names.
- [ ] Real schema migrations and PostgreSQL Testcontainers configured without silently falling back to an embedded DB.
- [ ] Tested binding of `UUID`, enums, `Instant`, and DTO projections of the right types.
- [ ] Fixtures include other customers/statuses to catch missing predicates or broken `OR` grouping.
- [ ] For time windows, tested start boundary, interior, and exact exclusive end boundary.
- [ ] For pagination, tested content, deterministic order with tie-breaker, counts, and next pages.
- [ ] Explicit policies defined for null arguments, empty lists, `LIKE` wildcards, and dynamic sorting.
- [ ] Never concatenates user input into SQL structure; values are parameter-bound.
- [ ] Tested bulk updates/deletes, persistence context impact, entity callbacks, and versions where relevant.
- [ ] Used `flush + clear` when verifying real SQL rather than first-level cache hits.
- [ ] Does not confuse `flush` with `commit`; separate transaction tests exist when commit or concurrency is needed.
- [ ] Suite uses unique fixture IDs, proper rollback/cleanup, and zero dependence on test order.
- [ ] When N+1 or slow queries are suspected, performance checks and query plans are evaluated separately.
- [ ] CI archives JUnit reports, PostgreSQL/Testcontainers logs, and version metadata without leaking secrets into artifacts.
- [ ] Test assertions verify **concrete data behavior**, not merely that mock methods were invoked.

## Conclusion

Derived query methods, JPQL, and native SQL are three ways of expressing queries across the same **Spring Data JPA → database** boundary, each carrying distinct syntax, capabilities, and risks. Derived methods suit concise lookups; JPQL uses entities/properties for clear conditions and projections; native SQL unlocks PostgreSQL capabilities yet demands guarding mappings, parameter binding, and counts/pagination with tests on the real engine. A trustworthy repository integration test pairs negative-control fixtures, safe parameter binding, deterministic boundaries and sort order, clear distinction among flush/clear/commit, and execution on PostgreSQL via Testcontainers. By separating **which query ran**, **what the DB returned**, and **whether the transaction committed**, we establish a solid persistence foundation for API, service, and messaging tests in CI.
