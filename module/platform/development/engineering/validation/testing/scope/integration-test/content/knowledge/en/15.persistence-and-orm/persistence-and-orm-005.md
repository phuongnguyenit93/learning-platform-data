# Pagination, Sorting, and Deterministic Result Ordering

## 1. Why Can a List Returning the Expected Count Still Be Wrong?

Suppose `GET /orders?status=PAID&page=0&size=2` returns HTTP `200 OK` with exactly two records. A test asserting only `items.size()==2` passes even when items are out of order, an order appears on both pages, or another order is skipped as the client paginates.

In SQL, **without `ORDER BY`, row ordering is undefined**. Even `ORDER BY created_at DESC` does not establish a total order if multiple orders share the same `created_at`. PostgreSQL can pick different execution plans and emit tied rows in different orders across runs. A query might look accidentally stable on a laptop yet flake in CI or under larger datasets.

This lesson **"Pagination, Sorting, and Deterministic Result Ordering"** belongs to the **Persistence and ORM** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Within the module's focus on integration testing real interactions among APIs, services, databases, messaging, and external dependencies, we focus on Spring Data JPA, PostgreSQL Testcontainers, JUnit, fixtures, and transactions to protect pagination quality in CI.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish filtering, sorting, pagination, and snapshot consistency.
2. Design a **total ordering** by appending a unique tie-breaking key.
3. Compare offset pagination against keyset/cursor pagination when data changes.
4. Use `Pageable`, `PageRequest`, `Sort`, `Page`, and `Slice` appropriately.
5. Write JUnit + Spring TestContext + PostgreSQL Testcontainers tests verifying pagination with identical timestamps.
6. Recognize issues with paging over collection fetch joins, count queries, NULL sorting, and collations.
7. Define suitable HTTP contracts, cursors, access checks, indexing strategies, and isolation guarantees.

## 2. Concepts That Must Be Separated

| Concept | Question Answered | Example | Typical Mistake |
| --- | --- | --- | --- |
| **Filtering** | Which rows belong to the result set? | `WHERE status='PAID'` | Using different filters across pages |
| **Sorting** | Within that set, which row comes first? | `ORDER BY created_at DESC,id DESC` | Sorting only on a non-unique field |
| **Pagination** | Which window of the list is returned? | `LIMIT 20 OFFSET 40` | Skipping too many rows or wrong anchor |
| **Consistency** | At what point in time do pages observe data? | MVCC snapshot, watermark | Assuming `ORDER BY` freezes the entire dataset |

A proper paginated query must filter, sort, and window **inside the database**, in that logical order. Fetching 20 arbitrary rows with `LIMIT 20` and sorting afterward in Java yields only "20 arbitrarily chosen rows sorted"—**not the first 20 rows of the sorted dataset**.

### Determinism Within a Snapshot

Given identical data, collation, and null-handling policy, a query must produce a total order. When the primary sort key is not unique, append a unique tie-breaker like primary key `id`. For example:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

This makes the result deterministic **for the dataset currently observed**. It does not make data immutable across HTTP requests: inserts, deletes, or updates can still alter the set.

## 3. Why Sorting by a Single Field Is Insufficient

Suppose PostgreSQL holds this data:

| id | status | created_at | total_minor |
| ---: | --- | --- | ---: |
| 11 | PAID | 2026-06-01 10:05:00Z | 10000 |
| 12 | PAID | 2026-06-01 10:05:00Z | 12000 |
| 13 | PAID | 2026-06-01 10:05:00Z | 13000 |
| 14 | PAID | 2026-06-01 10:03:00Z | 14000 |
| 15 | PAID | 2026-06-01 10:01:00Z | 15000 |
| 16 | DRAFT | 2026-06-01 10:06:00Z | 999 |

The query below leaves the relative order among IDs 11, 12, and 13 **undefined**:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 2;
~~~

If the database returns `[11,12]` on page 0 and later orders the tied timestamp group as `[13,11,12]` while computing page 1, a row already seen on the previous page can reappear on the next page or a row can be skipped. No SQL rule forces rows sharing `created_at` to keep a fixed order.

Fix:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 2;
~~~

With the data above, the complete `PAID` order is `[13,12,11,14,15]`. With `size=2`, the expected pages are `[13,12]`, `[11,14]`, and `[15]`.

### The Tie-Breaker Does Not Have to Be a Sequence

`id` is a common choice because it is unique and stable, though any unique key works. What matters is that **the final sort key distinguishes every row**. Never rely on row position, physical storage order, INSERT order, or monotonically increasing sequences to deduce commit timing.

If a client selects `totalMinor ASC`, the server still needs to append `id` when multiple orders share the same amount. If an existing order's `totalMinor` can change during processing, it will move in the sort; a tie-breaker only makes ordering **within each snapshot** unambiguous, without preventing row movement from updates.

## 4. Offset Pagination: How It Works and Trade-Offs

Offset pagination uses two variables:

~~~sql
SELECT id, created_at, total_minor
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

With 0-based page indexing:

\[
\text{offset} = \text{page}\times\text{size}
\]

| Request | SQL Window | Result on Section 3 Data |
| --- | --- | --- |
| `page=0&size=2` | `LIMIT 2 OFFSET 0` | `[13,12]` |
| `page=1&size=2` | `LIMIT 2 OFFSET 2` | `[11,14]` |
| `page=2&size=2` | `LIMIT 2 OFFSET 4` | `[15]` |
| `page=3&size=2` | `LIMIT 2 OFFSET 6` | `[]` |

Advantages: easy support for page numbers, "page 1 of 20", and computing `totalElements` for admin tables. Drawbacks:

- A large `OFFSET` typically forces the database to walk past many leading rows even when returning only `LIMIT 20`.
- With complex count queries, computing totals can be costly.
- When inserts or deletes happen between reads, row positions shift.
- Without a tie-breaker, pagination breaks **even when data never changes**.

APIs must bound `size`, `page`, and offset arithmetic to avoid integer overflows or huge queries. Never let clients send `size=10000000` just because `Pageable` accepts it.

## 5. Two Distinct Causes of Duplicate or Skipped Records

### 5.1. Static Dataset, Missing Deterministic Order

Three orders with the same timestamp straddle a page boundary. Because the database does not guarantee order among tied rows, it may return inconsistent windows across statements.

**Solution:** add a unique key to `ORDER BY` and build fixtures deliberately containing tied timestamps. Never try to fix this with `Thread.sleep` or higher isolation levels while leaving the query without a tie-breaker.

### 5.2. Data Shifting After the First Page Is Read

Even with total ordering, offsets shift under concurrent writes:

~~~text
Before reading page 0:
  [100, 90, 80, 70]
Page 0, size=2:
  [100, 90]

Another transaction inserts and commits record 110.
New list:
  [110, 100, 90, 80, 70]

Page 1, OFFSET 2 LIMIT 2:
  [90, 80]  <-- 90 already appeared on page 0
~~~

If a row before the offset is deleted, the next page can **skip** a row. This is a normal consequence of two `SELECT` statements at two different points in time; a tie-breaker only solves cause 5.1.

**Selection guide:**

- Low-churn admin tables: offset + total ordering is usually sufficient.
- Infinite scroll / newest-first feeds: keyset avoids shifts caused by new rows inserted at the top.
- Audit exports needing every row exactly once: must define a snapshot/checkpoint or fixed ID set; neither raw offset nor raw keyset suffices alone.

## 6. Keyset Pagination: Continuing After the Last Key

Keyset/cursor pagination does not ask "skip 40,000 rows", it asks "which rows come **after the last anchor** already returned?".

First page:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 2;
~~~

For example, the first page is `[13,12]`, both with `created_at=2026-06-01T10:05:00Z`. The cursor must encode **both that timestamp and ID 12**.

Next page in PostgreSQL, when both keys are `DESC` and `NOT NULL`:

~~~sql
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :size;
~~~

Expanded equivalent condition:

~~~sql
WHERE status = 'PAID'
  AND (
    created_at < :last_created_at
    OR (
      created_at = :last_created_at
      AND id < :last_id
    )
  )
~~~

If you keep only `last_created_at` and drop `last_id`, a cursor landing in the middle of three rows sharing the same timestamp skips the remaining unshown rows with that timestamp.

### Fetching `size + 1` to Detect a Next Page

~~~text
Client asks for size=2.
Query limits to 3 rows.
If 3 rows return: hasNext=true, return only the first 2 rows.
If 0..2 rows return: hasNext=false.
Build cursor from the LAST RETURNED row, not the third lookahead row.
~~~

This avoids a full `COUNT` when only `hasNext` is needed. If `totalElements` or jump-to-page is required, an additional policy/cost applies.

### When Is Keyset Better?

With a matching index supporting seek scans, keyset is generally far more efficient than deep offsets and is unaffected by new rows inserted **ahead of** the cursor. However, if an existing row changes its sort key or a new row is inserted **after** the cursor, results can still change. Keyset does not automatically imply a frozen snapshot.

## 7. Multi-Directional Sorting, NULLs, and Collations

Keyset predicates must match the **exact** sort direction of every key.

With `price ASC, id DESC`:

~~~sql
SELECT id, price
FROM products
WHERE category = :category
  AND (
    price > :last_price
    OR (price = :last_price AND id < :last_id)
  )
ORDER BY price ASC, id DESC
LIMIT :size;
~~~

You cannot blindly use `(price,id) > (:price,:id)` when the two columns have opposite directions. With `DESC,DESC`, Section 6 uses `<`; with `ASC,ASC`, `>` applies; mixed directions need explicit lexicographic predicates.

### NULLs Have Their Own Order

In PostgreSQL, sorting nullable columns follows `NULLS FIRST/LAST`; if the contract requires nulls last, state it explicitly:

~~~sql
ORDER BY shipped_at DESC NULLS LAST, id DESC;
~~~

Comparing `shipped_at < :cursor_time` does not include `NULL` as an ordinary value. Keyset pagination on nullable columns requires explicit branches for null placement or a verified normalized key. The primary example uses `created_at NOT NULL` to stay focused on seek logic.

### Collations and Time

- Text sorting depends on collation; identical Unicode strings can sort differently across environments or database versions.
- For multilingual data, choose collations and string normalization explicitly per product contract.
- Use `TIMESTAMPTZ` and Java `Instant` for absolute timestamps. Never use local-time strings as cursors.
- Java `Instant` supports nanoseconds while PostgreSQL timestamps have finite precision. Build cursors from timestamps **after persistence/read-back**, not pre-rounding values in memory.
- Never treat ID order as guaranteed proof of transaction commit order.

## 8. HTTP Contracts for Offset and Cursor Pagination

Illustrative offset API:

~~~http
GET /orders?status=PAID&page=0&size=2&sort=createdAt,desc HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "items": [
    {"id": 13, "createdAt": "2026-06-01T10:05:00Z"},
    {"id": 12, "createdAt": "2026-06-01T10:05:00Z"}
  ],
  "page": 0,
  "size": 2,
  "totalElements": 5,
  "hasNext": true,
  "effectiveSort": ["createdAt:desc", "id:desc"]
}
~~~

`effectiveSort` tells clients the server appended `id DESC` even when the request only asked for `createdAt DESC`. This is an **illustrative response contract**, not JSON that Spring Data automatically generates in every application.

Keyset API:

~~~http
GET /orders?status=PAID&size=2 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "items": [
    {"id": 13, "createdAt": "2026-06-01T10:05:00Z"},
    {"id": 12, "createdAt": "2026-06-01T10:05:00Z"}
  ],
  "hasNext": true,
  "nextCursor": "opaque-signed-token"
}
~~~

Logical structure inside the cursor:

~~~json
{
  "v": 1,
  "filter": {"status": "PAID"},
  "sort": "createdAt:desc,id:desc",
  "lastCreatedAt": "2026-06-01T10:05:00Z",
  "lastId": 12
}
~~~

Public tokens should be opaque and integrity-protected, e.g. via HMAC per system design. **Base64 only encodes—it does not prevent tampering.** The server must validate filter, sort, current tenant/permissions, expiration if any, and cursor data types. Never embed secrets/PII in URL tokens, as tokens appear in logs, browser histories, and telemetry.

If a `PAID` cursor is sent with a `DRAFT` filter, reject it or force a fresh listing; never silently apply an old anchor across a different filter set. A cursor never grants authorization to access an order.

## 9. Spring Data JPA: Page, Slice, and Sort

Spring Data models pagination requests with `Pageable`, typically built with `PageRequest`:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort stable = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

Pageable pageable = PageRequest.of(0, 20, stable);
Page<OrderEntity> page =
    repository.findByStatus("PAID", pageable);
~~~

| Return Type | Metadata | When to Use |
| --- | --- | --- |
| `List<T>` | Data only, no totals | Custom seek/window or bounded queries |
| `Slice<T>` | Data, page info, and `hasNext` | Scrolling without needing total counts |
| `Page<T>` | Data, `totalElements`/`totalPages` | UIs with jump-to-page or displaying totals |
| Custom cursor window | Data, `nextCursor`, `hasNext` | Seeking over stable sort keys |

**Changing `Page` to `Slice` does not automatically turn OFFSET into keyset.** If you still pass offset-based `PageRequest.of(n, size)`, the SQL query can still use `OFFSET`. Keyset requires an explicit seek predicate or verified keyset-scrolling API in your Spring Data version.

### Restricting User-Supplied Sort Fields

An endpoint allowing sorting by `createdAt`, `totalMinor`, or `reference` should check an allowlist and append the tie-breaker:

~~~java
static Sort stableSort(String field, String direction) {
    String property = switch (field) {
        case "createdAt" -> "createdAt";
        case "totalMinor" -> "totalMinor";
        case "reference" -> "reference";
        default -> throw new IllegalArgumentException(
            "Unsupported sort field"
        );
    };

    Sort.Direction dir = switch (direction.toLowerCase(
            java.util.Locale.ROOT)) {
        case "asc" -> Sort.Direction.ASC;
        case "desc" -> Sort.Direction.DESC;
        default -> throw new IllegalArgumentException(
            "Unsupported direction"
        );
    };

    return Sort.by(
        new Sort.Order(dir, property),
        Sort.Order.desc("id")
    );
}
~~~

This example handles **one** client-selected sort field. When supporting multiple sort fields, cap list length, reject duplicates, and define rules if the client already included `id`. Never pass untrusted column names directly into SQL, and do not permit sorting by internal fields or expensive joined associations without an explicit policy.

## 10. PostgreSQL Schema, Indexes, and Query Cost

Illustrative schema:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    reference VARCHAR(80) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0)
);
~~~

Suggested index for `WHERE status=? ORDER BY created_at DESC,id DESC`:

~~~sql
CREATE INDEX idx_orders_status_created_id
ON orders (status, created_at DESC, id DESC);
~~~

When filtering on `status` and sorting on the remaining two columns, this composite index helps PostgreSQL scan rows in matching order. However:

- There is no guarantee the planner always picks the index; on small tables, a sequential scan can be cheaper.
- Every new index consumes storage and adds write overhead on inserts/updates.
- With deep offsets, even with an index, the database still walks past many index entries.
- Keyset performs well when the seek predicate aligns with an index; verify with execution plans and realistic data.

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

`EXPLAIN ANALYZE` executes the query, so run it in an appropriate environment and workload. Compare deep offset vs. seek on the same large fixture; measure buffers, latency, and query plans rather than asserting "keyset is always faster" unconditionally.

**Note:** indexes, tie-breakers, and SQL in this section govern performance/ordering for **read APIs**. An outbox publisher polling `WHERE published=false` with offset faces a different risk: the filtered set shrinks after each batch, requiring claim/seek/lease and idempotency mechanisms instead.

## 11. Spring Data JPA Entity and Repository

The example aims to test queries against **real PostgreSQL** rather than mocked repositories. The declarations below belong in separate Java files in a Spring Data JPA application; adjust packages, imports, and migrations to match your project.

### 11.1. Entity with Immutable Sort Key

~~~java
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 80)
    private String reference;

    @Column(nullable = false, length = 20)
    private String status;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Column(name = "total_minor", nullable = false)
    private long totalMinor;

    protected OrderEntity() {}

    public OrderEntity(
            String reference, String status,
            Instant createdAt, long totalMinor) {
        this.reference = reference;
        this.status = status;
        this.createdAt = createdAt;
        this.totalMinor = totalMinor;
    }

    public Long getId() { return id; }
    public String getReference() { return reference; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public long getTotalMinor() { return totalMinor; }
}
~~~

`createdAt` is assigned by the business/fixture and does not have to equal the transaction commit timestamp. `updatable=false` keeps Hibernate from writing updates to this property in regular updates, though it does not stop external SQL statements from modifying it. When a sort key must remain strictly immutable, enforce the invariant in services, schemas, and operational procedures.

### 11.2. Repository for Offset and Keyset

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends JpaRepository<OrderEntity, Long> {

    Page<OrderEntity> findByStatus(
        String status,
        Pageable pageable
    );

    @Query("""
        SELECT o FROM OrderEntity o
        WHERE o.status = :status
        ORDER BY o.createdAt DESC, o.id DESC
        """)
    List<OrderEntity> firstWindow(
        @Param("status") String status,
        Pageable limit
    );

    @Query("""
        SELECT o FROM OrderEntity o
        WHERE o.status = :status
          AND (
              o.createdAt < :createdAt
              OR (
                  o.createdAt = :createdAt
                  AND o.id < :id
              )
          )
        ORDER BY o.createdAt DESC, o.id DESC
        """)
    List<OrderEntity> afterCursor(
        @Param("status") String status,
        @Param("createdAt") Instant createdAt,
        @Param("id") Long id,
        Pageable limit
    );
}
~~~

Both keyset methods hardcode `ORDER BY`; `Pageable` is passed with `PageRequest.of(0, size+1)` solely to cap row count. **Never** pass `PageRequest.of(5, size+1)` to a keyset query: that adds an offset and corrupts cursor semantics.

In this example, both sort keys are descending and non-null. If an API lets clients switch to `totalMinor ASC, id DESC`, you need a matching seek query. Never reuse `createdAt < cursorCreatedAt` for a different sort order.

## 12. JUnit + PostgreSQL Testcontainers: Verifying Ordering Across Ties

This test uses JUnit Jupiter, Spring Data JPA, AssertJ, the PostgreSQL driver, and Testcontainers. It requires an active Docker runtime.

In this standalone example, Hibernate builds the test schema via `ddl-auto=create-drop`. In a production project, run real Flyway/Liquibase migrations when proving deployment schema compatibility. `@DataJpaTest` normally wraps each method in a transaction and rolls back afterward, fitting repository verification.

### 12.1. Complete Repository-Level Test Code

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@DataJpaTest(properties = "spring.jpa.hibernate.ddl-auto=create-drop")
class OrderPaginationRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository orders;

    private static final Instant LATEST =
        Instant.parse("2026-06-01T10:05:00Z");
    private static final Instant MIDDLE =
        Instant.parse("2026-06-01T10:03:00Z");
    private static final Instant EARLIEST =
        Instant.parse("2026-06-01T10:01:00Z");

    @BeforeEach
    void seed() {
        orders.saveAll(List.of(
            new OrderEntity("paid-a", "PAID", LATEST, 10000),
            new OrderEntity("paid-b", "PAID", LATEST, 12000),
            new OrderEntity("paid-c", "PAID", LATEST, 13000),
            new OrderEntity("paid-d", "PAID", MIDDLE, 14000),
            new OrderEntity("paid-e", "PAID", EARLIEST, 15000),
            new OrderEntity("draft-a", "DRAFT", LATEST, 999)
        ));
        orders.flush();
    }

    private static Sort stableSort() {
        return Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("id")
        );
    }

    @Test
    void offsetPagesRespectTotalOrderAcrossEqualTimestamps() {
        Page<OrderEntity> page0 = orders.findByStatus(
            "PAID", PageRequest.of(0, 2, stableSort())
        );
        Page<OrderEntity> page1 = orders.findByStatus(
            "PAID", PageRequest.of(1, 2, stableSort())
        );
        Page<OrderEntity> page2 = orders.findByStatus(
            "PAID", PageRequest.of(2, 2, stableSort())
        );

        List<Long> actualIds = Stream.of(page0, page1, page2)
            .flatMap(page -> page.getContent().stream())
            .map(OrderEntity::getId)
            .toList();

        List<Long> expectedIds = orders.findAll().stream()
            .filter(o -> o.getStatus().equals("PAID"))
            .sorted(
                Comparator.<OrderEntity, Instant>comparing(
                    OrderEntity::getCreatedAt
                )
                .reversed()
                .thenComparing(
                    OrderEntity::getId,
                    Comparator.reverseOrder()
                )
            )
            .map(OrderEntity::getId)
            .toList();

        assertThat(page0.getNumberOfElements()).isEqualTo(2);
        assertThat(page1.getNumberOfElements()).isEqualTo(2);
        assertThat(page2.getNumberOfElements()).isEqualTo(1);
        assertThat(page0.getTotalElements()).isEqualTo(5L);
        assertThat(actualIds).containsExactlyElementsOf(expectedIds);
        assertThat(actualIds).doesNotHaveDuplicates();
    }

    @Test
    void keysetContinuesAfterLastReturnedRow() {
        int size = 2;

        List<OrderEntity> firstFetched = orders.firstWindow(
            "PAID", PageRequest.of(0, size + 1)
        );
        assertThat(firstFetched).hasSize(3);

        List<OrderEntity> firstPage = firstFetched.subList(0, size);
        OrderEntity lastReturned = firstPage.get(size - 1);

        List<OrderEntity> secondFetched = orders.afterCursor(
            "PAID",
            lastReturned.getCreatedAt(),
            lastReturned.getId(),
            PageRequest.of(0, size + 1)
        );

        List<OrderEntity> secondPage = secondFetched.subList(
            0, Math.min(size, secondFetched.size())
        );

        List<Long> firstFour = Stream.concat(
            firstPage.stream(),
            secondPage.stream()
        )
        .map(OrderEntity::getId)
        .toList();

        List<Long> expectedFour = orders.findByStatus(
            "PAID",
            PageRequest.of(0, 4, stableSort())
        ).getContent().stream()
        .map(OrderEntity::getId)
        .toList();

        assertThat(firstFour)
            .containsExactlyElementsOf(expectedFour)
            .doesNotHaveDuplicates();
        assertThat(secondFetched.size() > size).isTrue();
    }

    @Test
    void filterMustApplyBeforeSortingAndPaging() {
        Page<OrderEntity> page = orders.findByStatus(
            "DRAFT",
            PageRequest.of(0, 2, stableSort())
        );

        assertThat(page.getTotalElements()).isEqualTo(1L);
        assertThat(page.getContent())
            .extracting(OrderEntity::getReference)
            .containsExactly("draft-a");
    }

    @Test
    void pageAfterLastOneIsEmpty() {
        var page = orders.findByStatus(
            "PAID",
            PageRequest.of(3, 2, stableSort())
        );

        assertThat(page.getContent()).isEmpty();
        assertThat(page.hasNext()).isFalse();
    }
}
~~~

### 12.2. Why Must Fixtures Intentionally Include Ties?

- There are **three** `PAID` rows sharing the latest timestamp—more than `size=2`—so the tied group crosses a page boundary.
- Two older timestamps distinguish primary timestamp ordering from the secondary ID sort.
- A `DRAFT` row shares the same latest timestamp, verifying filtering happens before paging.
- IDs are assigned automatically by the database; the test does not assume IDs start at 1 or roll back sequences.
- Expected IDs are built from persisted records and an explicit Java comparator, not from the paged output under assertion.
- The test shows ordering by `createdAt DESC, id DESC` is stable within an unchanged transaction/dataset.

In production tests you can make the oracle even more independent by tagging fixtures with references and comparing exact reference order after IDs are assigned. Never build `expected` by sorting **the returned list itself** and asserting against the unsorted output—that creates a circular assertion.

### 12.3. Limitations of This Code Snippet

The JUnit sample verifies **repository queries on real PostgreSQL**; it does not pass through an HTTP server, commit transactions between two requests, or execute concurrent insert/delete races. It does not test Kafka, HTTP adapters, or cursor token integrity. Those targets require tests at their proper boundaries.

Even though `@DirtiesContext(AFTER_CLASS)` prevents reusing a Spring context pointing at a stopped class-scoped container, this lifecycle choice carries startup cost. With a JVM-wide shared container, configuration differs. Testcontainers provides dynamic endpoints; never hardcode `localhost:5432`.

## 13. Do Not Write Tests That Rely on Database Randomness

A broken way to test:

~~~java
List<Long> first = queryWithoutOrderBy();
List<Long> second = queryWithoutOrderBy();

assertThat(first).isNotEqualTo(second); // Unfounded.
~~~

The database is **allowed** to return the exact same arbitrary order repeatedly. Such a test fails or passes by luck and protects nothing reliably.

Better testing practices:

1. Design repositories to enforce stable sorting and/or declare `ORDER BY` in queries.
2. Seed multiple rows sharing the same primary sort key.
3. Assert exact ordered IDs across **multiple pages**, not just `size`.
4. Inspect generated queries/SQL when confirming the tie-breaker reaches PostgreSQL.
5. Test invalid sort/size inputs at the API boundary.
6. For keyset APIs, test a cursor anchored **in the middle of a tied timestamp group**.

Also never write tests comparing ID order to source-code fixture insertion order hoping Hibernate flushes and ID sequences follow the same order. Read IDs after persistence and rely on actual sort keys.

### Boundary Case Table

| Scenario | Fixture / Input | What to Assert |
| --- | --- | --- |
| No matching rows | `status='CANCELLED'` | Empty items, `hasNext` false |
| Fewer than size | One row, size 20 | One row, no next |
| Exact size | Two rows, size 2 | Check `hasNext` based on absence of a third row |
| Size + 1 | Three rows, size 2 | `hasNext` true, cursor points to second row |
| Multiple ties | Three rows with identical timestamp | Distinguished by ID across pages |
| Nullable sort | Some rows with `shipped_at=NULL` | Explicit null placement, seek predicate misses none |
| Query filter | `PAID` and `DRAFT` with identical timestamp | No row with wrong status |
| Invalid sort | `sort=internalField` | HTTP 400, no arbitrary querying |
| Invalid page/size | `page=-1`, `size=1000000` | HTTP 400 or documented capping policy |
| Tampered cursor | Tampered/expired token | HTTP 400, no leaked stack trace |
| Mismatched cursor filter | `PAID` cursor sent with `DRAFT` | Reject or require restarting |
| Cursor at last row | No rows after anchor | `hasNext` false and `nextCursor` null |

## 14. Testing from HTTP Down to Database: How Does It Differ from `@DataJpaTest`?

In repository tests, Spring TestContext can run all statements inside the JUnit method transaction and roll back automatically. With `@SpringBootTest(webEnvironment=RANDOM_PORT)`, HTTP calls run on a server thread in a **separate** transaction; JUnit method rollback does not clean up writes committed by the server.

Therefore, HTTP tests need to:

1. Seed committed fixtures with unique request keys/references.
2. Send GET page 0 and page 1 via `TestRestTemplate` or `WebTestClient` as appropriate.
3. Assert status and JSON body containing the **exact order of IDs/references**.
4. If GET has intentional side effects (e.g. auditing), assert within the intended scope; standard list reads should not publish domain events.
5. Clean up fixtures by owner or use a fresh database/schema.
6. Ensure Spring context caching and PostgreSQL container lifecycles align.

Illustrative skeleton:

~~~java
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderPaginationApiIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void returnsPaidOrdersInDeterministicOrder() {
        // Arrange: insert 5 PAID orders with equal timestamps
        // and one DRAFT row; fixture is committed.
        //
        // Act:
        // GET /orders?status=PAID&page=0&size=2
        // GET /orders?status=PAID&page=1&size=2
        //
        // Assert: HTTP 200; exact ID order, no duplicate,
        // DRAFT omitted, response sort reflects id tiebreaker.
        //
        // Cleanup: remove by ownership ID or drop isolated DB.
    }
}
~~~

This is a **skeleton**, not a standalone runnable test: it requires imports, API controller, DTOs, migrations, SQL fixtures, and real assertions. In WebFlux projects, choose compatible clients and reactive/R2DBC models rather than putting blocking JPA onto a WebFlux event loop merely because the module uses JPA examples.

For real HTTP APIs, tests should never assert only `size=2`; assert exact order of references/IDs across pages, invalid input errors, and `hasNext` metadata per contract.

## 15. Count Queries, `Page`, and `totalElements` Consistency

`Page<T>` may require a secondary count query to compute `totalElements`/`totalPages`. For simple queries:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE status = 'PAID';
~~~

Situations where counts become expensive or inaccurate:

- Joining child tables: an order with three items creates three SQL rows, causing `COUNT(*)` over the join to count it three times.
- Complex filters or huge data volumes: counts can be costly.
- Spring Data/JPA may optimize out certain counts depending on page data; never assume **exactly one** SQL count always executes.
- Under PostgreSQL `READ COMMITTED` isolation, the page content query and count query are separate statements; another transaction can modify rows between them, so metadata reflects only an approximate point in time.

### When to Choose `Page` vs. `Slice`?

| Goal | Preference | Trade-off |
| --- | --- | --- |
| UI needs "Page 1 of 120" | `Page` with accurate count | Count cost and totals may shift |
| Infinite scroll only needs "Load more" | `Slice` or keyset window | Total count unknown |
| Small admin table, simple filter | Offset `Page` | Shifts if data changes concurrently |
| Exporting millions of rows | Keyset + snapshot/checkpoint | No simple jump-to-page |
| Outbox background polling | Claim/lease, keyset, or work-queue pattern | Never use offset `Page` over shifting state as a job cursor |

**`@Transactional(readOnly=true)` does not freeze a snapshot across multiple HTTP requests.** Depending on database isolation, snapshots can even differ between statements inside the same transaction. If consistent reporting is required, design snapshot transactions or materializations suited to the SLA.

## 16. ORM Collection Fetch Joins: A Special Trap

Suppose `OrderEntity` has a list of `OrderItemEntity`. A test author wants to avoid N+1 and writes:

~~~java
@Query("""
    SELECT o FROM OrderEntity o
    LEFT JOIN FETCH o.items
    WHERE o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """)
Page<OrderEntity> findWithItems(
    @Param("status") String status,
    Pageable pageable
);
~~~

Because `items` is a collection, the SQL join multiplies one order into multiple rows; JPA/Hibernate may paginate in memory, log warnings, or suffer severe performance degradation. Using `Page` on a collection fetch join **does not automatically** yield 20 distinct orders in one clean query.

### Practical Solution: Paginate Parent IDs First

~~~sql
-- Step 1: select the exact 20 order IDs.
SELECT id
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Step 2: fetch children for those exact IDs.
SELECT o.id, o.created_at, i.id AS item_id, i.sku
FROM orders o
LEFT JOIN order_items i ON i.order_id = o.id
WHERE o.id IN (:selected_ids);
~~~

`:selected_ids` represents collection parameter binding, never concatenating untrusted input strings into SQL. Step 2's query does not automatically preserve **step 1's parent order**, because `IN (...)` does not mandate output order. Reorder results to match the selected ID list before mapping DTOs.

JUnit tests should verify:

- The page returns the exact number of **distinct parent orders**.
- Each parent holds its exact items without row-multiplication duplicates in JSON.
- Parent order still matches `createdAt DESC,id DESC`.
- No runaway N+1 occurs: observe SQL statements or performance when efficiency is a goal.
- When two queries see two different snapshots, understand concurrent update effects if consistency matters.

## 17. Concurrent Writes and Snapshot Needs

### 17.1. Deterministically Testing Offset Drift

Rather than relying on random races, orchestrate the scenario explicitly:

1. Seed and commit four rows with sort keys `[100,90,80,70]`.
2. HTTP client fetches page 0 offset `0`, receiving `[100,90]`.
3. Another transaction inserts and commits `110`.
4. HTTP client fetches page 1 offset `2`, receiving `[90,80]`.
5. Record this as expected offset behavior under concurrent writes rather than a database defect.

### 17.2. Testing Keyset After a Head Insert

1. Same initial set, fetch `[100,90]`.
2. Cursor carries last key `90`.
3. Commit `110` ahead of it.
4. Query next with keyset predicate `sortKey < 90`.
5. Expect `[80,70]`, without repeating `90`.

This is keyset's concrete benefit. Still, if `80` is updated to `120`, it can be skipped on subsequent reads because it jumped ahead of the cursor. Inserts with sort keys **behind** the cursor can still appear. Therefore, never call keyset an "exact snapshot" without an explicit set-freezing mechanism.

### 17.3. How to Preserve a Snapshot?

| Need | Design Approach |
| --- | --- |
| Live UI list tolerating updates | Total ordering + offset/keyset |
| Scroll resilient to new head inserts | Keyset on mostly immutable keys |
| Export guaranteeing point-in-time set | Materialized ID set, snapshot/export job, reliable watermark/version |
| PostgreSQL transaction reading multiple queries in one brief session | Appropriate isolation (e.g. `REPEATABLE READ` when needed) |
| Scanning events with business-level once-only processing | Checkpoints, claims, idempotency—not cursors alone |
| Paging across many minutes of UI interaction | Never keep DB transactions open long; use snapshot tokens/jobs |

A naive `createdAt <= t0` watermark fails if the system allows **backdated inserts** prior to `t0` or updates to older rows. Strict snapshots demand truly stable membership criteria. Keeping a PostgreSQL transaction open across minutes of HTTP requests holds MVCC snapshots open, hurting resources and database maintenance; consider materialization or export jobs.

## 18. Cursors Must Enforce Authorization and Integrity

A keyset token might encode:

~~~json
{
  "v": 1,
  "status": "PAID",
  "sort": "createdAt:desc,id:desc",
  "lastCreatedAt": "2026-06-01T10:05:00Z",
  "lastId": 12,
  "issuedAt": "2026-06-01T10:07:00Z"
}
~~~

In real environments, decide on signing/MAC, TTL limits, tenant, sort, and filters. Base64 provides no integrity. If a client alters `status` or `lastId` and presents a tampered token, the server must reject it per policy and still verify authorization on every request.

Never put access tokens, database passwords, PII, or entire rows inside cursors. URL queries are routinely logged by reverse proxies and browsers. When sorting by `reference` or sensitive fields, evaluate information-disclosure risks.

If an API supports multiple sort orders, tokens must bind to the original sort and decode in matching lexicographic direction. **Never** apply a `createdAt DESC,id DESC` cursor to a `totalMinor ASC,id DESC` query.

## 19. From Pagination to Outbox and Kafka: Boundaries to Remember

A background publisher backed by a PostgreSQL outbox typically scans pending rows `published=false`. The pattern below breaks easily:

~~~sql
SELECT *
FROM outbox_events
WHERE published = false
ORDER BY created_at DESC
LIMIT 100 OFFSET 100;
~~~

Once the first batch is marked `published=true`, the `WHERE published=false` set shrinks. Advancing the offset skips rows. **Adding `id` to `ORDER BY` does not solve this** because filter membership mutates while consumers work.

Better designs use:

- Claiming/leasing a work batch in a transaction, optionally using `FOR UPDATE SKIP LOCKED` for multiple workers.
- Seeking by a stable key when appropriate for event lifecycles.
- Outbox event ID + consumer idempotency, retries, and error handling.
- Never equating database pagination with proof of exactly-once message delivery.

`SKIP LOCKED` lets workers skip rows locked by other workers without guaranteeing strict FIFO order; test actual job semantics. When tests must verify producer/outbox/Kafka, run PostgreSQL and Kafka Testcontainers for that scope; order listing pagination tests do not prove brokers received events.

## 20. Common Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| `LIMIT/OFFSET` without `ORDER BY` | Nondeterministic order | Sort directly in SQL |
| `ORDER BY created_at` with many ties | Duplicate/skipped rows across boundaries | Unique tie-breaker `id` |
| Sorting Java collection after SQL `LIMIT` | Wrong page window | Sort in SQL before paginating |
| Asserting only page count | Misses inverted order/duplicates | Assert exact ordered IDs across multiple pages |
| Relying on insertion order in tests | False green | Seed fixtures with deliberate ties |
| Assuming `@Transactional` fixes missing sort | Does not alter ordering semantics | Add unique `ORDER BY` |
| Switching `Page` to `Slice` and calling it cursor | Still uses offset | Write a real seek query |
| Cursor contains only timestamp | Skips tied rows | Store all sort keys |
| Using the `size+1` row for cursor | Skips an unreturned item | Build cursor from last returned item |
| Mixed-direction sort with blind tuple `<` | Broken seek | Direction-matched predicate |
| Nullable sort ignoring nulls | Missing rows | Explicit NULL order and query branches |
| Accepting arbitrary sort properties | Slow queries / exposed internals | Allowlist and validate |
| Collection fetch join + `Page` | Multiplied parents / in-memory paging | Page IDs first, then fetch |
| `COUNT` over multi-child join | Inflated totals | Count distinct parents or separate query |
| Deep offsets in infinite scroll | Degraded performance | Keyset + index |
| Keyset on mutable `updated_at` | Duplicates/skips after updates | Immutable key or snapshot |
| Spring test silently uses H2 instead of PostgreSQL | Different dialect/null/collation | Testcontainers and `replace = NONE` |
| JUnit method rollback when HTTP server committed | Leftover rows | Owner-based cleanup or isolated DB |
| Truncating whole tables in parallel tests | Wipes another test's fixtures | Per-test keys or resource isolation |
| Offset on shrinking outbox filter | Skipped events | Claim/lease/seek/idempotency |

## 21. Design Exercise: Paginating Payment Data

A system defines this table:

~~~sql
CREATE TABLE payments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    payment_key VARCHAR(100) NOT NULL UNIQUE,
    customer_id VARCHAR(64) NOT NULL,
    state VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    amount_minor BIGINT NOT NULL
);
~~~

Current API:

~~~text
GET /payments?customerId=C-1&state=CAPTURED&page=0&size=20
ORDER BY created_at DESC
~~~

Every minute a background job transitions rows from `PENDING` to `CAPTURED`, and many payments share identical creation timestamps. Product wants to add infinite scroll and report exports.

**Requirements:**

1. Why is the current sort nondeterministic and capable of producing broken pages?
2. Add a tie-breaker and page/size bounds for the offset API.
3. Write a keyset query `created_at DESC,id DESC` with customer/state filters.
4. Design a cursor bound to filter, tenant, and sort; protect the token from tampering.
5. Analyze how the background job changing `state` alters `CAPTURED` membership.
6. Pick `Page`, `Slice`, or keyset for admin tables, infinite scroll, and exports.
7. Propose PostgreSQL indexes and explain how to measure their effectiveness.
8. Design fixtures/tests for ties, last page, empty results, and head inserts.
9. Choose HTTP status/error responses for oversized `size`, negative `page`, and expired cursors.
10. Propose a snapshot/ID set mechanism when exports must neither duplicate nor omit payments.

### Solution Hints

| Part | Approach |
| --- | --- |
| Sort | `ORDER BY created_at DESC,id DESC` |
| Offset | `page>=0`, `size` within documented cap |
| Keyset | `(created_at,id)<(:lastCreatedAt,:lastId)` with non-null keys |
| Cursor | Last keys, filter/sort, tenant scope, version, integrity check |
| State change | Alters membership so items can appear/disappear between pages |
| UI | Admin: `Page` if total needed; scroll: keyset; export: snapshot job |
| Index | `(customer_id,state,created_at DESC,id DESC)` tailored to workload |
| Tests | PostgreSQL Testcontainers with ties + commits between requests |
| Errors | 400 for invalid input, no leaked parser/database internals |
| Export | Fixed membership or verified snapshot/version |

**Self-assessment question:** Is a JUnit test that passes because it returned all 20 payments enough to verify pagination? **No.** It fails to guard ordering, ties, page boundaries, filters, or concurrent data mutations between requests.

## 22. Pre-CI Review Checklist

- [ ] Filtering, ordering, and pagination happen inside the database query.
- [ ] Every paginated query specifies an explicit `ORDER BY`.
- [ ] Sorts append a unique key whenever the primary sort key can tie.
- [ ] ASC/DESC directions, NULL placement, and collations are defined where relevant.
- [ ] Fixtures include multiple tied rows straddling page boundaries.
- [ ] Tests assert exact ID/reference order across multiple pages, not just list length.
- [ ] Tests cover first page, middle page, last page, empty set, page size, and filters.
- [ ] On an unchanging dataset, no row is duplicated or omitted.
- [ ] Page, size, and sort inputs are validated and capped at the HTTP boundary.
- [ ] Keyset cursors carry all sort keys and use direction-matched seek predicates.
- [ ] Cursors are built from the last **returned** row, never the lookahead row.
- [ ] Cursor tokens are integrity-protected and never substitute for authorization.
- [ ] Behavior under concurrent writes has documented semantics.
- [ ] If snapshots are required, real membership/checkpoint mechanisms exist beyond naive watermarks.
- [ ] Count queries accurately count parent rows when joins are present.
- [ ] ORM collection fetches do not trigger in-memory pagination or uncontrolled N+1 queries.
- [ ] Indexes are evaluated via execution plans on representative PostgreSQL data.
- [ ] JUnit repository tests target the real dialect when dialect parity is the goal.
- [ ] HTTP tests use committed fixtures and owner-scoped cleanup.
- [ ] Spring TestContext cache and container lifecycles stay aligned.
- [ ] Parallel suites never share table-wide deletes or resets of shared resources.
- [ ] Background outbox/Kafka workers do not use offset pagination over shrinking filters as a work queue.

**Conclusion:** Reliable pagination begins with **deterministic ordering in SQL**, using a unique key to break every tie. `Pageable`/`Page` help express windows, yet they do not fix unordered queries or shifting datasets. Keyset pagination reduces drift and scales well for deep traversal, though it does not inherently guarantee snapshots or exactly-once processing. Verify those boundaries using JUnit, PostgreSQL Testcontainers, tie-rich fixtures, and controlled concurrency scenarios so your integration suite remains solid in CI.
