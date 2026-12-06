# Separating Read Queries from State-Changing Operations When Appropriate

An order list screen needs to read a few fields quickly for display. Meanwhile, cancelling an order must verify authorization, current status, data version, and ensure all related changes commit together. Both needs access the database, yet they have **different goals, interfaces, and transaction boundaries**.

Separating **read queries** (*queries*) from **state-changing operations** (*commands*) makes intent clear in code: the read side returns data shaped for display; the write side enforces business invariants. This is a pragmatic application of *Command Query Separation* and can gradually evolve toward *CQRS* (*Command Query Responsibility Segregation*) if complexity grows.

In the **Application Boundaries** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, the goal is not adding architectural layers at any cost. Learners need to know **when separation helps**, how to organize Java/JDBC to keep transactions short and properly scoped, when reads and writes can share one database, and how to guarantee consistency while optimizing the read path.

## 1. How Do Reads and Writes Differ?

A **query** returns data and in principle **does not mutate business state**. A **command** expresses a request to change state, such as cancelling an order, reserving stock, or transferring funds. A command may return an identifier, success/failure status, or a new version; the core point is that the write side owns mutation rules instead of letting controllers stitch together sequences of updates.

| Aspect | Read Path (Query) | Write Path (Command) |
| --- | --- | --- |
| Purpose | Lookup, filtering, sorting, aggregation, display | Execute a valid business state change |
| Returned data | DTO, projection, list, report tailored to screen | Command outcome, ID, version, rejection reason |
| Core rules | Read permissions, data bounds, query optimization | Action authorization, invariants, concurrency control |
| Transaction | Short single read; snapshot if multiple statements needed | Transaction encompassing all changes that must commit together |
| Performance | Minimize returned fields, optimize indexes, paging, caching | Minimize lock hold time; execute conditional writes |
| On failure | Safe to re-read if consistency requirements permit | Must know whether transaction aborted, stays valid, or commit outcome is unknown |

For example, an API with two endpoints:

```text
GET  /orders                     -> List of OrderSummary
POST /orders/{orderId}/cancel    -> CancelOrder(command)
```

`GET` selects the right columns and ensures customers see only their own orders. `POST` verifies the order is in a cancellable status, prevents overwriting concurrent edits, and records an event if required. A generic `saveOrFindOrder(...)` method struggles to express both responsibilities cleanly.

Note: **different responsibilities do not require different databases or different tables**. Early on, both paths can share the same `DataSource`, same schema, and simple repositories. The first separation can simply be distinct method names, return types, and clear transaction boundaries.

## 2. When Should You Separate, and When Is It Unnecessary?

Read/write separation usually pays off when:

- **Reads need a different shape from the write model:** a list page needs order ID, status, amount, timestamp; writes need rules and intermediate states.
- **Performance needs diverge:** list queries need indexes, pagination, or caching; updates need locks, constraints, and short transactions.
- **Multiple entry points mutate the same object:** APIs, background jobs, and consumers must obey one rule set; centralizing rules in command services avoids divergent ad-hoc SQL.
- **Concurrent invariants exist:** concurrent cancel/confirm requests must verify status and version right inside the write statement rather than trusting an earlier read.
- **External integration is required:** post-write events or notifications fit naturally with transactional outbox at the command boundary.

Full-blown CQRS is unnecessary for simple CRUD. If a form only edits a display name, a single clean repository with a read method and an authorization-checked update method suffices. Splitting into two services, two schemas, two databases, a message broker, and async read-model synchronization prematurely multiplies states to manage and test complexity.

Evolution can follow stages:

1. **Single repository:** separate read and write method names; return DTOs instead of exposing full entities.
2. **Two clear application paths:** `OrderQueryService` and `OrderCommandService` sharing the primary database with separate transactions and permissions.
3. **Dedicated projections/read models:** aggregated queries, views, or projection tables in the same DB when read paths get complex.
4. **Asynchronous read models or replicas:** only when load/latency gains justify synchronization costs, lag monitoring, and staleness handling.

These stages are design options, not a mandatory ladder. An application can comfortably stay at stage 1 or 2 for years with clean boundaries and strong performance.

## 3. Running Example: Listing Orders and Cancelling an Order

Suppose a Java application manages orders in PostgreSQL. Orders have status `PENDING`, `CONFIRMED`, or `CANCELLED`. Illustrative rules: **only `PENDING` orders can be cancelled**, customers may cancel only their own orders, and cancelling must write an outbox record in the **same transaction** for a post-commit worker.

Simple schema:

```sql
CREATE TABLE customer_orders (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('PENDING', 'CONFIRMED', 'CANCELLED')),
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount >= 0),
    version      BIGINT NOT NULL DEFAULT 0,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id   UUID PRIMARY KEY,
    order_id   BIGINT NOT NULL REFERENCES customer_orders(order_id),
    event_type VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_customer_orders_recent
ON customer_orders (customer_id, updated_at DESC, order_id DESC)
INCLUDE (status, total_amount, version);
```

The final index supports reads by customer ordered by most recent update. `INCLUDE` is PostgreSQL syntax for covering extra columns; it incurs storage/write cost and **does not guarantee** the database chooses an `Index Only Scan`. Evaluate with `EXPLAIN (ANALYZE, BUFFERS)` on representative data before adding wide indexes in production.

### 3.1. Read Side: Returning DTOs Tailored to Need

The list API can query only the columns needed for display:

```sql
SELECT order_id, status, total_amount, updated_at, version
FROM customer_orders
WHERE customer_id = ?
ORDER BY updated_at DESC, order_id DESC
LIMIT ?;
```

The JDBC implementation below uses Java 17+ and the PostgreSQL JDBC driver supporting mapping `TIMESTAMPTZ` to `OffsetDateTime`:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;

public final class OrderQueryRepository {
    public record OrderSummary(
            long orderId, String status, BigDecimal totalAmount,
            OffsetDateTime updatedAt, long version) {}

    private final DataSource dataSource;

    public OrderQueryRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderSummary> listRecent(long customerId, int pageSize)
            throws SQLException {
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be in 1..100");
        }

        String sql = """
            SELECT order_id, status, total_amount, updated_at, version
            FROM customer_orders
            WHERE customer_id = ?
            ORDER BY updated_at DESC, order_id DESC
            LIMIT ?
            """;
        List<OrderSummary> result = new ArrayList<>();

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, customerId);
            ps.setInt(2, pageSize);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    result.add(new OrderSummary(
                            rs.getLong("order_id"),
                            rs.getString("status"),
                            rs.getBigDecimal("total_amount"),
                            rs.getObject("updated_at", OffsetDateTime.class),
                            rs.getLong("version")));
                }
            }
        } // Close ResultSet/statement and return connection before returning DTOs.

        return result;
    }
}
```

The read path returns `OrderSummary` independent of `Connection`/`ResultSet`. It avoids loading a full aggregate merely to render a list. `customerId` must originate from a trusted authentication/authorization context in the application layer, never trusting an arbitrary caller-supplied ID.

In this example, one `SELECT` can run in a short transaction under pool auto-commit. If a report needs **multiple SQL statements to observe the same snapshot**, open a read transaction with suitable isolation, still closing promptly; two separate auto-committed statements do not guarantee the same snapshot.

### 3.2. Write Side: Enforcing Conditions Inside the `UPDATE`

Conversely, cancellation executes a conditional update:

```sql
UPDATE customer_orders
SET status = 'CANCELLED',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = ?
  AND customer_id = ?
  AND status = 'PENDING'
  AND version = ?;
```

`status = 'PENDING'` prevents cancelling confirmed orders; `version = ?` detects requests acting on stale state. Checking and updating in the **same SQL statement** is safer than having the controller read status beforehand. Under concurrent commands, the database resolves write contention via locking/isolation and only the command satisfying predicates at execution succeeds.

If affected rows equal `0`, the order may not exist, belong to another customer, have a disallowed status, or have changed version. The API layer must classify when needed without leaking whether another customer's order exists. Re-reading to determine the error response must also respect access control.

To commit status update and event write together, place both in one transaction. Java/JDBC example:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

public final class OrderCommandService {
    private final DataSource dataSource;

    public OrderCommandService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // eventId is assigned stably per request at the caller layer.
    public boolean cancel(long customerId, long orderId,
                          long expectedVersion, UUID eventId)
            throws SQLException {
        if (eventId == null) {
            throw new IllegalArgumentException("eventId must not be null");
        }

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                String update = """
                    UPDATE customer_orders
                    SET status = 'CANCELLED',
                        version = version + 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE order_id = ? AND customer_id = ?
                      AND status = 'PENDING' AND version = ?
                    """;
                try (PreparedStatement ps = c.prepareStatement(update)) {
                    ps.setLong(1, orderId);
                    ps.setLong(2, customerId);
                    ps.setLong(3, expectedVersion);
                    if (ps.executeUpdate() != 1) {
                        c.rollback();
                        return false;
                    }
                }

                String outbox = """
                    INSERT INTO outbox_events (event_id, order_id, event_type)
                    VALUES (?, ?, 'ORDER_CANCELLED')
                    """;
                try (PreparedStatement ps = c.prepareStatement(outbox)) {
                    ps.setObject(1, eventId);
                    ps.setLong(2, orderId);
                    ps.executeUpdate();
                }

                c.commit();
                return true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

In this example, the service owns the transaction so it calls `commit`/`rollback`. The JDBC pool must restore `autoCommit` when the connection returns. If using Spring/JPA or an outer transaction owner, repositories must **join the active transaction** rather than opening/committing their own transaction using this pattern.

Writing the outbox in the same transaction guarantees: if `INSERT outbox_events` fails, the `CANCELLED` update also rolls back. Another worker can read the outbox **after commit** and send the message without holding cancellation locks. Delivery can repeat if the worker crashes after broker acknowledgment; consumers must process idempotently by `event_id`.

This snippet focuses on read/write boundaries and **is not yet a complete idempotent API**. If `COMMIT` fails due to lost connectivity, the outcome may be unknown. A retry carrying the same `eventId` must look up, reconcile the outcome, and verify parameters before deciding whether to rerun; returning `false` merely because version changed fails to distinguish "already cancelled on the prior attempt" from "modified by someone else." Also never blindly retry every `SQLException`.

## 4. Layering by Intent, Not by Table Count

A clean application layout:

```text
HTTP / gRPC / Job / Consumer
           |
        Application
       /           \
  QueryService   CommandService
       |              |
  QueryRepository  CommandRepository / Unit of Work
       |              |
       +------ Primary Database ------+
                          |
                    Outbox dispatcher
                          |
                        Broker
```

| Component | Responsibility |
| --- | --- |
| Controller / transport | Authentication, input mapping, use-case selection, HTTP/gRPC response mapping |
| Query service / repository | Enforce read authorization, select display fields, handle pagination and queries |
| Command service | Verify write permissions, business conditions, coordinate transactions and update outcomes |
| Domain policy | Invariant rules such as "CONFIRMED orders cannot be cancelled" or "balance non-negative" |
| Persistence adapter | SQL, type mapping, locks, isolation, DB errors, resource management |
| Outbox dispatcher | Post-commit message delivery, retries/leases, handling at-least-once delivery |

In small systems, `QueryService` can fold into `QueryRepository`; `CommandService` can use JDBC directly as shown. The key point is that **reads do not accidentally mutate state** and **writes do not base update decisions on unprotected earlier reads**.

Do not let controllers call `repository.findOrder()`, check a condition in memory, and call `repository.save()` without a transaction boundary or concurrency condition; between the two calls, another actor could mutate the order. A command should encapsulate **the entire decision and mutation it owns**.

## 5. Reads Should Not Cause Business Side Effects

Read paths should be cache-friendly, safe to repeat, and free of business state changes. An anti-pattern to avoid:

```java
// Pattern to avoid:
public OrderDetail getOrder(long id) {
    Order order = repository.findById(id);
    order.setStatus("VIEWED");     // Mutating business state during a read
    repository.save(order);
    return mapToDetail(order);
}
```

If marking an item as viewed is a real business requirement, model it as an **explicit command** or a separate event with its own boundary. Never use HTTP `GET` for consequential state transitions: browsers, crawlers, proxies, prefetches, caches, or clients can resend `GET` without user intent.

Operational **access logging or metrics** on read paths do not count as business-state commands. Still, a `SELECT` is not automatically side-effect-free: it can invoke functions with side effects, acquire `FOR UPDATE` locks, or cause an ORM to auto-flush pending session changes. In Spring, `@Transactional(readOnly = true)` is an optimization/mode hint handled by framework and driver per configuration—**not an authorization boundary or an absolute guarantee that writes are impossible**.

Query boundaries must address both **security and performance**: retrieve only data the caller is permitted to view, avoid `SELECT *`, prevent N+1 on lazy associations, and return materialized DTOs before closing connections/sessions.

## 6. Read Paths Optimize Differently from Write Paths

A list view rarely needs the entire object graph and update-oriented fields. In our order example, the query already uses `ORDER BY updated_at DESC, order_id DESC` to keep ordering deterministic when timestamps tie.

Common optimizations:

- **Projections:** select exact columns needed for lists; for dashboards use `GROUP BY` aggregations, views, or dedicated read tables.
- **Pagination:** `LIMIT/OFFSET` is simple, though deep pages are expensive; keyset pagination on `(updated_at, order_id)` works better for large lists with stable sorting.
- **Indexes:** match `WHERE` and `ORDER BY` based on actual query plans; avoid proliferating nearly identical indexes if write overhead grows costly.
- **Caching:** define TTL, keys, tenant scoping, invalidation/refresh, and staleness tolerance. Never use caches as the authoritative source for write invariants.
- **Read snapshots:** when a report requires consistency across multiple SQL queries, determine the isolation level and read-transaction lifetime. `READ COMMITTED` in many DBs does not guarantee two statements see the same snapshot.

Example keyset pagination in PostgreSQL, using the cursor from the previous page's last row:

```sql
SELECT order_id, status, total_amount, updated_at, version
FROM customer_orders
WHERE customer_id = ?
  AND (updated_at, order_id) < (?, ?)
ORDER BY updated_at DESC, order_id DESC
LIMIT ?;
```

The tuple predicate assumes both columns are descending; do not swap column order or comparison signs when changing sort direction. Tie cursors to filters, sort order, and the authorized user; if rows update `updated_at` between page fetches, pagination can still observe shifts since it does not hold a snapshot across HTTP requests.

Write paths prioritize **correctness, invariants, and recoverability**. Never remove `version` checks from a command merely because a UI caches stale lists; instead, when an update is rejected, let the UI reload and present the conflict cleanly.

## 7. When Splitting Into a Dedicated Read Model: What Consistency Is Acceptable?

Reads and writes can share one DB. Under heavy read loads, another option is serving queries from a **read replica** or **projection** updated asynchronously after write transactions. Then read data can lag behind writes.

```text
Command ── UPDATE primary DB ── COMMIT ───> success response
                    |
                    +── change/outbox event
                                |
                                v
                       Projection consumer
                                |
                                v
                        Read model / replica
                                |
                                v
                           Query API
```

**Example:** a user cancels an order successfully, yet reloading the list from a replica still displays `PENDING` briefly. This is *read-after-write consistency*. If the UI must see the written status immediately, you can:

1. Return the new status/version from the command and update the UI immediately, while distinguishing it from freshly queried data.
2. Route reads to the primary database during the window requiring **read-your-writes**.
3. Use a version/offset/LSN or watermark mechanism, serving queries once the read model catches up to the commit point.

Each option has trade-offs. Returning new state from the command gives snappy UI feedback, yet complex summary reports may still need to wait for projection catch-up or show a syncing indicator.

When consumers update projections, ensure:

- **Idempotency:** events may be redelivered; deduplicate by `event_id` or event version.
- **Ordering:** events for the same order can arrive out of order; apply only newer versions when projection rules require.
- **Recovery:** define how projections rebuild from the source of truth, checkpoint offsets, and handle poison events.
- **Observability:** measure lag between DB commit and read-model update; alert when staleness exceeds bounds.
- **Authorization:** read models may contain aggregated/denormalized data; never let read optimizations leak data across customers or tenants.

**CQRS is not synonymous with event sourcing.** You can separate queries and commands on a standard relational database without storing all changes as events. Event sourcing is a distinct storage model choice with extra requirements around replay, event schemas, and data evolution.

## 8. Transactions, Authorization, and Errors Must Live on the Command Side

The read path may show a "Cancel Order" button because current status is `PENDING`, yet that is merely a **UX aid**, not a final business decision. Between page load and button click, a background job or another request could have confirmed the order.

The command side must re-verify critical preconditions **within an appropriate transaction boundary**:

| Risk | Mitigation |
| --- | --- |
| User modifies another customer's order | Enforce trusted `customer_id` in queries and commands; check permissions at application boundary |
| Two users edit the same order concurrently | Version or status predicates inside `UPDATE`; check affected row count and return conflict |
| Multi-table write fails midway | Single transaction covering all mandatory changes; roll back on any failure |
| Transaction hits deadlock/serialization failure | Classify per DB, retry **entire transaction** when safe with bounds and safe side effects |
| Connection lost at commit | Commit outcome may be unknown; reconcile via request key/idempotency before re-applying |
| Emitting events to broker | Transactional outbox; worker sends outside business transaction, consumer deduplicates |
| Replica query returns stale data | Apply read-your-writes or accept eventual consistency per use case |

The SQL examples use PostgreSQL. MySQL/InnoDB, SQL Server, Oracle, and SQLite differ in data types, SQL syntax, transaction behavior, isolation, and index-only/covering capabilities; never copy verbatim across DBs without adaptation. Even with an ORM, always inspect **how many SQL statements** code emits, where transactions begin/end, and whether hidden flushes or locks occur.

## 9. Measuring the Impact of Read/Write Separation

Architectural changes should solve observable problems. Useful metrics:

| Metric | What It Reveals |
| --- | --- |
| List API p95/p99 | Whether the read path became faster and more predictable |
| Rows scanned, SQL duration, buffer/I/O | Whether projections/indexes help queries or just bloat write overhead |
| Write transaction duration, lock waits/deadlocks | Whether command boundaries keep transactions short and low-contention |
| Optimistic conflict rate | Whether users or jobs frequently encounter stale reads before writes |
| Replica/projection lag | How far behind the read model trails, and whether freshness SLAs break |
| Outbox lag, duplicate event rate, consumer errors | Whether post-command integration handles retries and delays properly |
| Bypassing write paths | Whether any writer mutates state outside the agreed command boundary |

If the original goal was simply eliminating `SELECT *` and N+1 queries, splitting DTOs/queries may suffice. If deadlocks are the bottleneck, fixes belong in command-side locking and transactions. Invest in dedicated projections, replicas, or brokers only when measurements and consistency needs justify the added complexity.

## 10. Practice Exercises

### Exercise 1: Classify Reads and Writes

Classify these operations: (a) viewing the 20 most recent orders, (b) confirming a payment, (c) computing monthly total revenue, (d) marking a message as read, (e) cancelling an order.

**Suggested answer:** (a) and (c) are queries; (b), (d), and (e) are commands if they mutate business state. Case (d) needs clarification: if it only records operational telemetry, that is separate telemetry logging; if it flips a user-visible "read" state, model it as an explicit command.

### Exercise 2: Spot the Race Condition

```java
Order order = orderRepository.find(orderId);
if (order.status().equals("PENDING")) {
    orderRepository.updateStatus(orderId, "CANCELLED");
}
```

**Question:** What can happen if a confirm-order request runs between the two calls? **Fix:** put `status = 'PENDING'` and expected version (if any) directly in the `UPDATE` predicate; inspect updated row count. A transaction may also be needed for companion writes like outbox events.

### Exercise 3: Reading Immediately After Writing

After a cancel command commits, the UI reloads the list from a replica and still sees `PENDING`. Did the command fail? **Answer:** Not necessarily; the replica/projection may be lagging. Check freshness requirements, verify primary DB state, and choose either read-your-writes routing or showing a syncing indicator.

### Exercise 4: Choosing the Architecture

An app has one customer table, two read APIs, and one rename API. It receives low daily traffic with no performance issues or complex invariants. Does it need two databases, a message bus, and projections? **Answer:** No reason yet. Start with clear read/write methods, output DTOs, and conditional updates if concurrency risks exist; add complexity only when measurable needs arise.

### Application Boundary Design Checklist

- Are operations clearly classified into **read-only**, **state-changing**, and which command owns each business invariant?
- Do queries return right-sized DTOs/projections, filter by authorization, paginate, and close DB resources early?
- Do commands check permissions, status, and versions **at the write point**, sharing one transaction for mandatory changes?
- Do any write paths bypass command services and break version increments or event emissions?
- Do read paths need immediate post-commit visibility, or is bounded staleness acceptable?
- If using replicas/outbox/projections, are lag, duplicate events, out-of-order events, retries, and recovery handled?
- Were query plans, latencies, lock waits, and sync costs measured before scaling out the architecture?

**Conclusion:** Separating read queries from state-changing operations clarifies **intent, responsibility, and transaction boundaries**. You can begin simply with distinct APIs and repositories over the same database; the read side focuses on returning tailored data, while the write side protects invariants and concurrency. Adopt dedicated read models or full CQRS only when warranted and with an explicit plan for consistency.
