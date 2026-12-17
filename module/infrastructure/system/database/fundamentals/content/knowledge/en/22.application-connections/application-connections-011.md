# Managing Transaction Boundaries and Avoiding Holding Connections During Long Operations

An ordering API needs to check inventory, create an order, call a payment gateway, and send a confirmation email. If the application opens a transaction right at the start and holds the connection throughout the payment gateway call, network waiting can stretch for seconds. Meanwhile, the connection remains tied up, the transaction stays open, and other transactions may block waiting on locks.

The problem lies in **transaction boundaries** and **connection lifecycles**. Though related, they are distinct: a connection is a communication channel to the DBMS; a transaction is an atomic unit of data changes to be committed or rolled back. Applications must acquire connections only when actually accessing the database, scope transactions to the work needing atomicity, finish transactions, and return connections to the pool as promptly as possible.

This lesson belongs to the **Application Connections** chapter of the **DATABASE_FUNDAMENTALS** module. It connects SQL, transactions, concurrency, locks, data integrity, and DBMS operations. After this lesson, learners will be able to:

1. Distinguish the lifecycles of connections, connection pools, and transactions.
2. Identify transaction boundaries suited to a business operation.
3. Recognize the harms of holding connections/transactions during network I/O, file processing, user waits, or long computations.
4. Design short, atomic processing flows with concurrency checks and error recovery.
5. Apply outbox, idempotency, or saga patterns when coordinating databases with external systems.
6. Monitor pools, transaction ages, lock waits, and signs of connection exhaustion.

SQL examples use PostgreSQL-style syntax and note differences between DBMSs. Java/JDBC examples illustrate connection management principles; exact framework APIs may differ.

## 1. Connections and Transactions Have Different Lifecycles

A **database connection** is the communication session between application and DBMS. Over a connection, the application sends SQL, receives results, and can hold session state such as the active transaction, session variables, session parameters, or prepared statements.

A **transaction** is a logical unit of work comprising one or more database operations. The application ends it with `COMMIT` to persist changes or `ROLLBACK` to discard uncommitted changes.

| Concept | Question answered | Typical lifecycle |
| --- | --- | --- |
| Connection | Which channel is the app using to talk to the DBMS? | Physically opened or borrowed from pool → run operations → closed/returned to pool. |
| Transaction | Which group of changes must succeed or fail together? | Begin → read/write → commit or roll back. |
| Connection pool | How do we reuse connections without creating physical sockets per query? | Initialize pool → borrow connection → use → return connection. |
| Statement / result set | Which SQL is executing and which results are being read? | Create → execute/read → close resources. |

One connection can serve many sequential transactions. Within a normal transaction, the application keeps the same connection throughout so all statements see consistent state and share the commit/rollback boundary. Never share one connection concurrently across independent execution threads.

### 1.1. One connection does not equal one transaction

When a pool grants a connection, it may not yet be inside an explicit transaction. Depending on the driver and autocommit mode, each statement may commit automatically or the application may start an explicit transaction.

PostgreSQL example:

```sql
-- Each standalone statement outside BEGIN normally runs in its own transaction.
SELECT current_date;

BEGIN;
UPDATE inventory
SET available = available - 1
WHERE product_id = 10;
COMMIT;
```

Here, the connection remains usable after `COMMIT`; the transaction ended while the connection stayed open. Calling `close()` on a pooled connection typically returns it to the pool rather than closing the underlying TCP socket immediately.

### 1.2. How do connection pools work?

A pool maintains pre-opened, pre-authenticated physical connections. When the application needs database access, it borrows a connection for a period called a **lease**. Once done, the application returns it to the pool.

```mermaid
sequenceDiagram
    participant A as Application
    participant P as Connection Pool
    participant D as DBMS
    A->>P: acquire connection
    P-->>A: leased connection
    A->>D: SQL / transaction
    D-->>A: result
    A->>P: release connection
    Note over P,D: Physical connection can be reused
```

Pools cut connection setup costs and cap concurrent sessions to the DBMS. However, pools do not make connections infinite. If every request holds connections too long, leased connections saturate and incoming requests wait.

### 1.3. Returning a connection is unsafe if a transaction remains open

Upon return, drivers/pools often attempt to restore settings such as autocommit, isolation level, or schema per configuration. Nevertheless, applications must finish transactions explicitly before returning connections rather than relying on the pool to clean up misuse.

Leaving a transaction open can return a connection in an invalid state, keep locks or old snapshots alive, or break the next borrower. Always commit/roll back and close statements/result sets before releasing.

## 2. Transaction Boundaries Should Wrap the Atomic Business Unit

A transaction should wrap **the database work that must succeed or fail together**. That scope usually maps to a focused business use case, such as:

- Decrementing inventory and creating order line items.
- Recording an internal payment ledger entry and updating balances.
- Transferring funds between two accounts.
- Inserting a parent record alongside mandatory child records.

A transaction does not need to wrap an entire HTTP request, an entire multi-service workflow, or user interaction time.

### 2.1. Money transfer example

When transferring 500,000 VND from account A to account B, both updates must be atomic:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A'
  AND balance >= 500000;

-- Application verifies updated row count.
-- If not exactly 1, ROLLBACK and report insufficient balance.

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'B';

INSERT INTO transfers (
    from_account, to_account, amount, created_at
)
VALUES ('A', 'B', 500000, CURRENT_TIMESTAMP);

COMMIT;
```

In real systems, also verify both accounts exist, check affected row counts at every step, handle A equals B, select proper isolation/locking, and ensure all error paths roll back. This example highlights transaction boundaries rather than a complete banking implementation.

If concurrent transfers run in opposite directions between accounts, lock both accounts in a consistent deterministic order to reduce deadlocks. PostgreSQL example inside the same transaction prior to updates:

```sql
SELECT account_id
FROM accounts
WHERE account_id IN ('A', 'B')
ORDER BY account_id
FOR UPDATE;
```

Consistent lock ordering reduces wait cycles, though it does not eliminate all deadlocks; applications still need deadlock retry policies.

If debiting A succeeds while crediting B fails, `ROLLBACK` undoes A's change and the transfer row together. That is why tightly coupled database changes belong inside the same transaction.

### 2.2. Do not open transactions too early

Suppose an endpoint executes:

1. Receive request.
2. Open connection and transaction.
3. Read products and stock.
4. Call a shipping service to compute fees.
5. Wait on a payment gateway response.
6. Send email.
7. Write order and commit.

If steps 4–6 stall or time out, the transaction and connection stay held. Locks linger, old snapshots stay pinned, and a pool slot stays blocked.

Run non-transactional work either before or after the transaction depending on consistency needs. Keep the transaction tightly around the atomic database reads and writes.

### 2.3. Do not arbitrarily split an atomic operation into multiple transactions

Conversely, committing halfway through operations that must succeed together leaves partial corrupted states:

- Order created without reserving inventory.
- Money debited without recording the ledger transaction.
- Parent row created without mandatory child rows.

Boundaries must stay short yet encompass all atomically coupled database mutations. For workflows spanning external systems, use patterns like outbox/saga instead of holding a single database transaction open end-to-end.

## 3. Why Is Holding Connections During Long Operations Harmful?

A connection held too long starves other requests of pool capacity. If a transaction also stays open, the impact worsens because locks, snapshots, and recovery resources remain tied up.

### 3.1. Pool starvation

Suppose a pool has 20 connections. If 20 requests borrow connections and wait 5 seconds on an external API, the 21st request cannot get a connection to run SQL even if the DBMS is completely idle.

```mermaid
flowchart TD
    A["Pool of 20 connections"] --> B["20 requests borrow connections"]
    B --> C["Each request waits on external API"]
    C --> D["No idle connections left"]
    D --> E["New requests queue for pool"]
    E --> F["Pool acquisition timeouts / latency spike"]
```

This is **pool starvation**. Enlarging the pool often just shifts pressure onto the DBMS—increasing concurrent sessions, memory consumption, contention, and bottlenecks elsewhere.

### 3.2. Lock contention and deadlocks

Long transactions hold row locks, page locks, or other locks longer than needed, blocking concurrent writers. When transactions acquire locks in differing orders, wait cycles form deadlocks.

Short transactions shrink lock hold windows and contention. Not every long transaction is wrong—certain maintenance or batch tasks take time—but they must be deliberately designed, partitioned, and scheduled.

### 3.3. Old snapshots and MVCC overhead

In MVCC engines, open transactions retain snapshots to read a consistent view of data. Prolonged or `idle in transaction` sessions block the DBMS from reclaiming obsolete row versions.

In PostgreSQL, `idle in transaction` sessions pin old snapshots, blocking vacuum from reclaiming dead tuples and causing table/index bloat if prolonged. In InnoDB, long read views hold undo history required for consistent reads. Mechanics differ per engine, yet the rule holds: long transactions increase version-retention overhead.

### 3.4. Timeouts, retries, and user experience

Long-held connections increase:

- Pool acquisition wait times.
- Timeout likelihood at pools, drivers, proxies, or the DBMS.
- Canceled requests leaving poorly cleaned-up transactions.
- Retry ambiguity over whether prior attempts committed.
- Total connections required to sustain the same throughput.

Never "fix" long transactions merely by raising timeouts. Find waits that do not belong inside the transaction and narrow the boundary.

## 4. Operations That Should Not Sit Inside Database Transactions

Generally, avoid holding open transactions during:

| Long operation | Why avoid inside a transaction | Better structure |
| --- | --- | --- |
| External HTTP/API calls | Network latency, timeouts, and retries are outside DB transaction control. | Call outside transaction; use outbox/saga if coordination is needed. |
| Sending email/SMS/push | Providers can stall or succeed despite client timeouts. | Write event/outbox inside transaction; dispatch via background worker. |
| User input / editing | Users can take minutes to respond. | Save drafts/snapshots; run a short transaction on confirmation. |
| File uploads / downloads | Bandwidth and file sizes vary wildly. | Upload directly to object storage; transaction records metadata afterward. |
| Image/video/PDF processing | Heavy CPU or file I/O. | Process outside transaction; save job/result state in a short transaction. |
| Heavy computation | Occupies connection without needing DB during compute. | Read needed inputs, release connection, compute, then write in a short transaction. |
| Waiting on queues or sleeping | Idle waiting adds zero DB value. | Release connection before waiting; workers process messages on arrival. |
| Streaming to slow clients | Connections/cursors stay pinned until the client finishes reading. | Paginate via batch/keyset and close resources between batches where possible. |

Exceptions exist when a consistent snapshot across an entire job is strictly required; even then, evaluate duration, isolation, locks, resources, and dedicated snapshot/export alternatives.

## 5. Design Pattern: Read Fast, Process Outside, Write Fast

A common three-phase pattern:

1. **Read phase:** borrow a connection, read required data and version/ETag/state, and return the connection.
2. **Work phase:** call APIs, process files, or compute without holding any DB transaction.
3. **Write phase:** borrow a fresh connection, open a short transaction, revalidate state, write updates, and commit.

```mermaid
flowchart TD
    A["Receive request"] --> B["Read: short connection/transaction"]
    B --> C["Release connection"]
    C --> D["Work: HTTP / file / CPU / user input"]
    D --> E["Acquire new connection"]
    E --> F["Write: short transaction + revalidate"]
    F --> G["COMMIT and release"]
```

### 5.1. Why revalidate before writing?

While the application worked externally, concurrent requests may have mutated the underlying data. Values read in phase 1 are no longer guaranteed current.

For instance, the app read `available = 5`, called a shipping API, and meanwhile another request sold 4 units. When writing back, never assume inventory is still 5.

Mitigations:

- Conditional updates (`WHERE available >= quantity`).
- Optimistic concurrency with a `version` column.
- Row locks inside a short transaction when strictly required.
- `CHECK`, `UNIQUE`, and FK constraints so the DBMS enforces invariants.

### 5.2. Conditional updates

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
```

Check the affected row count:

- `1`: update succeeded; proceed with related writes in the same transaction.
- `0`: product missing or insufficient stock; roll back and return the appropriate business outcome.

Execute this in the same transaction as order creation when both must be atomic. Use driver bind parameters (`:quantity`, `:product_id`), never SQL string concatenation.

### 5.3. Optimistic concurrency with version numbers

When edits depend on a previously read state, include a version column:

```sql
UPDATE documents
SET body = :new_body,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE document_id = :document_id
  AND version = :expected_version;
```

If 0 rows update, another writer modified or deleted the record first. Prompt the user to reload, merge changes, or retry per business rules.

Optimistic concurrency avoids holding locks during multi-minute user edits. Never keep transactions open while users edit forms.

## 6. Safe Connection Management in Application Code

A practical rule: **borrow connections right before SQL is needed and return them immediately upon completion**. Every exit path—success, error, timeout, or cancellation—must close resources.

### 6.1. Java/JDBC example with try-with-resources

```java
public void reserveInventory(
        DataSource dataSource,
        long productId,
        int quantity
) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            int updated;
            try (PreparedStatement statement = connection.prepareStatement(
                    """
                    UPDATE inventory
                    SET available = available - ?
                    WHERE product_id = ?
                      AND available >= ?
                    """)) {
                statement.setInt(1, quantity);
                statement.setLong(2, productId);
                statement.setInt(3, quantity);
                updated = statement.executeUpdate();
            }

            if (updated != 1) {
                throw new IllegalStateException(
                        "Product missing or insufficient inventory");
            }

            try (PreparedStatement statement = connection.prepareStatement(
                    """
                    INSERT INTO inventory_reservations
                        (product_id, quantity, created_at)
                    VALUES (?, ?, CURRENT_TIMESTAMP)
                    """)) {
                statement.setLong(1, productId);
                statement.setInt(2, quantity);
                statement.executeUpdate();
            }

            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
                // In production, evict/invalidate this connection using
                // the pool-specific API so it cannot be reused.
            }
            throw failure;
        }
    }
}
```

This JDBC example uses Java 15+ text blocks; adapt exception handling and broken-connection eviction to your framework/pool. If rollback fails, evict the connection via the pool API so it is never reused. Key points:

- `try-with-resources` closes statements and connections even on exceptions.
- `PreparedStatement` binds parameters instead of concatenating SQL.
- `commit()` runs only after every required mutation succeeds.
- Errors inside the transaction trigger `rollback()`.
- `Connection.close()` on a pooled connection typically returns the lease to the pool.

In production, the pool resets connection state on return; for unpooled connections, `close()` closes the physical connection. Never store a connection in a shared service field across requests.

### 6.2. Never call external APIs inside a transaction block

Anti-pattern example:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    Order order = loadAndLockOrder(connection, orderId);

    // Anti-pattern: holding transaction and connection across network wait.
    PaymentResult result = paymentClient.charge(order);

    updateOrderStatus(connection, orderId, result.status());
    connection.commit();
}
```

This holds the connection for the entire payment gateway call. Slow APIs exhaust the pool, and timeouts leave payment outcomes ambiguous.

Instead, persist a pending state and outbox event in a short transaction, commit, and let a worker call the payment gateway outside the transaction. The next section covers the outbox pattern.

### 6.3. Use framework context managers or helpers

Libraries offer structured resource management:

- Java: `try-with-resources`, JDBC transaction managers, or `@Transactional`.
- Python: driver/pool context managers such as `with connection` and `with transaction` per library.
- .NET: `using`/`await using`, `DbTransaction`, or `TransactionScope` in appropriate scopes.
- Node.js: `try/finally` or driver/ORM transaction callbacks/APIs.

APIs differ, yet the contract stays constant: finish transactions, close statements/result sets, and return connections on every execution path.

### 6.4. Never pass connections across threads or async boundaries

Many frameworks bind transaction context to threads or async execution contexts. Switching to background tasks, callbacks, or worker threads breaks transaction assumptions.

- Never share a JDBC connection concurrently across threads.
- Never push a connection with an open transaction into a queue for another worker.
- Background workers must borrow their own connections, open their own transactions, and clean up independently.
- To pass work across contexts, pass IDs, versions, or commands—never connection objects.

## 7. Coordinating Databases with External APIs: Transactional Outbox

A database transaction guarantees atomicity only within participating databases/transaction managers. It cannot roll back a sent email, a processed payment gateway charge, or a message already delivered to an external system.

### 7.1. The dual-write problem

Suppose an app:

1. Inserts an order into the database.
2. Publishes a message to a message broker.

If the database commits but publishing fails, you have an order with no event. If publishing succeeds but the database rolls back, consumers receive an event for a non-existent order.

Calling the broker inside the DB transaction does not truly solve this because the database and broker rarely share one atomic transaction. Distributed transactions / 2PC fit select architectures but add complexity and lack universal support.

### 7.2. Writing the order and outbox event in one transaction

The **transactional outbox** pattern persists both the business change and the outbound event in the same database transaction:

```sql
BEGIN;

INSERT INTO orders (
    order_id, customer_id, status, total_amount, created_at
)
VALUES (
    :order_id, :customer_id, 'PENDING_PAYMENT',
    :total_amount, CURRENT_TIMESTAMP
);

INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    event_type, payload, created_at, published_at
)
VALUES (
    :event_id, 'ORDER', :order_id,
    'OrderPaymentRequested', :payload,
    CURRENT_TIMESTAMP, NULL
);

COMMIT;
```

If the transaction rolls back, neither the order nor the outbox event exists. Once committed, a worker reads the outbox and dispatches the event later.

### 7.3. Workers process events outside transactions

A worker can:

1. Borrow a connection and run a short transaction to claim pending events.
2. Mark events as claimed with a lease/claim timeout and commit.
3. Return the connection.
4. Send the event or call the external API.
5. Borrow a fresh connection and run a short transaction to mark completion and update business status.

PostgreSQL claiming example:

```sql
BEGIN;

WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE published_at IS NULL
      AND (claimed_until IS NULL OR claimed_until < CURRENT_TIMESTAMP)
    ORDER BY created_at
    LIMIT 50
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events AS e
SET claimed_until = CURRENT_TIMESTAMP + INTERVAL '1 minute',
    claimed_by = :worker_id
FROM picked
WHERE e.event_id = picked.event_id
RETURNING e.event_id, e.event_type, e.payload;

COMMIT;
```

After committing, the worker uses the claimed rows to dispatch messages without holding any transaction or connection. These columns are illustrative; add retry counters, lease owners, last error info, queue indexes, and expired-lease recovery rules.

### 7.4. Sent successfully, but worker crashes before marking published

This is a critical failure mode: the external provider received the message, yet the worker crashed before updating `published_at`. When the lease expires, another worker may redeliver it. Thus outboxes normally guarantee **at-least-once delivery**, not automatic exactly-once delivery.

Consumers must be idempotent:

- Assign each event a unique ID.
- Record processed event IDs inside the same transaction as consumer state mutations.
- Safely detect and ignore duplicate deliveries.
- When calling external APIs supporting idempotency keys, reuse the exact same key across retries.

For payments, if a request times out and the gateway might have charged the card, never initiate a new charge with a fresh key. Query/retry with the same idempotency key or reconcile status with the provider.

### 7.5. Sagas for multi-step workflows

When a workflow spans multiple services with separate transactions, use a **saga**: a sequence of local transactions where each step commits independently; if a later step fails, earlier steps execute compensating actions per business rules.

Ordering example:

1. Create pending order.
2. Reserve inventory.
3. Charge payment.
4. Confirm order.

If payment fails after reserving stock, the saga runs a compensating action to release the inventory reservation and mark the order failed. Compensation is a new forward business action, not a time-travel rollback of committed transactions.

## 8. Batches, Imports, and Bulk Processing

Importing 2 million rows in a single giant transaction holds locks and connections for extended periods—increasing lock duration, transaction log growth, undo/version retention, rollback times, and pool starvation.

### 8.1. Controlled batch chunking

Example processing 1,000 records per chunk:

```sql
BEGIN;

INSERT INTO target_table (source_id, value)
SELECT source_id, value
FROM staging_table
WHERE source_id > :last_id
ORDER BY source_id
LIMIT 1000;

-- Persist checkpoint/job progress in the same transaction.
UPDATE import_jobs
SET last_processed_id = :new_last_id,
    updated_at = CURRENT_TIMESTAMP
WHERE job_id = :job_id;

COMMIT;
```

The application loops batch by batch, returning the connection after every commit. Ensure each batch is idempotent or guarded by unique keys so retries do not duplicate rows.

### 8.2. Batching changes all-or-nothing atomicity

If all 2 million rows must appear atomically or not at all, committing per batch sacrifices whole-job atomicity. Mitigations:

- Load batches into staging, validate, and publish via a status switch or partition swap.
- Tag rows with a `batch_id` and expose only completed batches to readers.
- Write into shadow/versioned tables and flip an active pointer in a short transaction.
- Design resume/cleanup workflows if a batch job halts midway.

Only chunk commits when business logic tolerates intermediate visibility or hides incomplete batches until publish.

### 8.3. Do not hold connections while waiting on file uploads

For CSV imports:

1. Upload the file to object storage or a dedicated staging area.
2. Validate file size, format, and checksum outside any DB transaction.
3. Create a job record in a short transaction.
4. Have a worker stream/batch the file, borrowing and committing connections per chunk.
5. Update job completion status and report results.

Never open a transaction and wait while a client uploads bytes over HTTP.

## 9. Long Queries, Cursors, and Result Streaming

A query returning millions of rows holds a connection until the application consumes the entire result set. Streaming straight to a slow client holds the connection far longer than the DBMS spent running the query.

### 9.1. Close result sets and statements

Always close resources after use. Open result sets can pin server cursors, buffers, transaction snapshots, or backend resources depending on the driver and DBMS.

In JDBC, wrap `PreparedStatement` and `ResultSet` in `try-with-resources`; avoid returning HTTP responses while leaving DB cursors open for slow client reads.

### 9.2. Keyset pagination

For deterministically ordered lists, keyset pagination reads chunk by chunk:

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE order_id > :last_order_id
ORDER BY order_id
LIMIT :page_size;
```

After each batch, record `last_order_id`, close the result set/statement, and return the connection. The next chunk borrows a fresh connection.

Keyset pagination needs a stable, unique sort key (or composite total-order key) and avoids large `OFFSET` traversal penalties in many workloads.

### 9.3. Pagination may not provide one unified snapshot

Between batches, rows can be inserted, updated, or deleted. If a report requires a strict point-in-time snapshot, evaluate dedicated snapshot/export workflows, read replicas/reporting DBs, materialized results, or carefully bounded long snapshot transactions.

Never hold transactions open for many minutes merely to freeze paginated reads without evaluating impact. Pick explicit semantics: latest state per page, start-time snapshot, or eventual consistency.

### 9.4. OFFSET pagination

```sql
SELECT order_id, ordered_at
FROM orders
ORDER BY order_id
LIMIT 100 OFFSET 500000;
```

At high offsets, the DBMS walks past huge row counts only to discard them, driving up cost. `OFFSET` is also prone to duplicates or skipped rows under concurrent writes without snapshots and deterministic ordering.

## 10. Transactions in Frameworks and ORMs

Frameworks manage transactions for you, yet they cannot pick the right business boundaries automatically. Putting `@Transactional` around a method that calls external APIs, processes files, and waits on users still holds connections open far too long.

### 10.1. Scope transactions at the service / use-case boundary

A manageable layering approach:

- Controller/API layer validates requests and orchestrates flow.
- Service/use-case layer defines atomic business units.
- Repository/DAO executes SQL on the connection/transaction managed by the unit of work.
- External clients run outside transactions.

Do not let every repository method open independent commits when multiple mutations belong together, and do not wrap entire multi-step external workflows in one giant transaction.

### 10.2. Spring example

```java
@Service
public class OrderWriter {
    @Transactional
    public void createPendingOrder(CreateOrderCommand command) {
        // Short database-only work:
        // insert order + insert outbox event.
    }
}

@Service
public class PaymentWorker {
    public void process(PaymentCommand command) {
        // Do not open a transaction while calling the payment API.
        PaymentResult result = paymentClient.charge(
            command.amount(),
            command.idempotencyKey()
        );

        // Call another short-transaction service method
        // to update status and persist the outcome.
        orderWriterResult.recordPaymentResult(command, result);
    }
}
```

This is an architectural sketch, not full production Spring code. In Spring, `@Transactional` relies on proxies; self-invocation, propagation modes, checked-exception rollback rules, and async methods can alter behavior. Always verify transaction manager settings and rollback rules for your version.

### 10.3. Lazy loading and N+1 queries

ORMs can trigger extra queries when accessing lazy properties. If that happens during response rendering or external calls, sessions/connections stay pinned longer and issue storms of tiny queries.

Mitigations:

- Fetch required associations upfront or via DTO projections.
- Map data to DTOs and close the transaction before rendering.
- Avoid traversing lazy relations outside active transactions.
- Use targeted batch/join fetching and measure query counts.

Never hold transactions open simply so an ORM can lazy-load anytime.

## 11. Retries, Idempotency, and Ambiguous Commit Outcomes

When the DBMS aborts a transaction due to a deadlock or serialization failure, retrying may be appropriate. However, retries must cover the **entire transaction unit**, never just one arbitrary SQL statement.

### 11.1. Retry the whole transaction after recoverable errors

A transaction aborted by deadlock or serialization failure normally requires rolling back and restarting from scratch:

1. Identify transient concurrency error via DBMS error code/SQLSTATE.
2. Roll back and restore the connection cleanly.
3. Wait briefly with jitter to avoid synchronized retry collisions.
4. Open a new transaction and rerun the entire database logic.
5. Cap retry attempts; fail gracefully or enqueue if exhausted.

In PostgreSQL, serialization failures typically carry SQLSTATE `40001` and deadlocks carry `40P01`. Other DBMSs use their own codes. Never retry permanent SQL errors such as syntax, permissions, invalid inputs, or business invariant failures.

### 11.2. Never blindly retry external side effects

If a payment call times out, you cannot tell whether the provider charged the user. Retrying with a new request risks double charging.

Use:

- Stable idempotency keys per business intent.
- Unique business IDs or unique constraints preventing duplicate writes.
- Processing status tables and outboxes for tracking.
- Status-query / reconciliation APIs when outcomes are ambiguous.

Idempotency does not mean network messages execute literally once—messages or requests may arrive multiple times, yet the system guarantees repeated deliveries produce the same business outcome.

### 11.3. Disconnecting right after COMMIT

A tricky edge case: the application sends `COMMIT`, the DBMS commits, and the acknowledgment drops on the network. The client sees a socket error without knowing whether commit succeeded.

Never treat a client-side error on commit as proof of rollback. Pair commands with an idempotency key or business key and look up existing state before deciding to re-execute.

Order creation example with a unique key:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key UUID NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

If a client resends the same `request_key`, the app finds the existing order and returns its result instead of creating a duplicate. Handle unique conflict resolution per DBMS semantics and business rules.

## 12. Layered Timeouts and Time Limits

No single clock controls an entire request. Applications manage multiple independent timers:

| Timeout | What does it limit? | What happens on expiration |
| --- | --- | --- |
| Pool acquisition timeout | Waiting to borrow a connection. | Request fails to obtain a pooled connection. |
| Connection / login timeout | Establishing a physical connection. | Cannot establish DBMS session in time. |
| Query / statement timeout | SQL execution in driver or DBMS. | Statement canceled or client stops waiting per mechanism. |
| Lock wait timeout | Waiting on locks. | Lock request fails; transaction state depends on DBMS. |
| Transaction / idle timeout | Total transaction age or idle-in-transaction time if supported. | DBMS terminates transaction/session. |
| HTTP / API timeout | Waiting on external services. | Client receives no response in time; remote state may be ambiguous. |
| Overall request deadline | End-to-end request budget. | App cancels remaining work and cleans up resources. |

### 12.1. Align timeouts with execution order

A request with a 3-second deadline should not wait 10 seconds on a pool before starting SQL. Size pool acquisition, query, and external API timeouts so their expected combined budget fits inside the overall deadline, leaving room for rollback/cleanup and responses.

Too-short timeouts abort valid work; too-long timeouts pin requests and connections. Choose based on SLAs, latency percentiles, query types, and recovery needs.

### 12.2. DBMS-specific configuration examples

PostgreSQL supports limits such as:

```sql
-- Session-level example; values are illustrative only.
SET lock_timeout = '2s';
SET statement_timeout = '10s';
SET idle_in_transaction_session_timeout = '30s';
```

These numbers are not universal defaults. `statement_timeout` bounds single statements, `lock_timeout` bounds lock waits, and `idle_in_transaction_session_timeout` terminates sessions sitting idle with open transactions. Setting them at session/pool level requires resetting state properly on return.

In other DBMSs:

- MySQL/InnoDB provides `innodb_lock_wait_timeout` for lock waits; `wait_timeout` mostly closes idle connections and does not replace transaction timeouts.
- SQL Server provides `SET LOCK_TIMEOUT` for lock waits and client/driver command timeouts—two distinct mechanisms.
- SQLite provides `busy_timeout` to wait on database locks within bounds; it does not limit total duration of all operations.

Never assume one DBMS parameter's semantics carry over identically to another DBMS.

### 12.3. Request cancellation must trigger resource cleanup

When a client closes an HTTP connection or hits a deadline:

- Abort unnecessary remaining work if possible.
- Cancel running queries via driver/framework APIs.
- Roll back open transactions.
- Close result sets/statements.
- Return healthy connections to the pool or evict unsafe ones.
- Log the request ID and cleanup outcome without sensitive payloads.

Canceling an HTTP request does not automatically halt a running DBMS query. Verify driver cancellation support and monitor active queries on the database.

## 13. Pool Sizing and Monitoring Connection Hold Times

Pools should absorb real concurrency without exceeding DBMS processing capacity. Enlarging pool sizes is not the default cure for pool exhaustion.

### 13.1. Connection hold time drives required concurrency

By Little's Law, in steady state:

\[
\text{Average requests holding connections}
\approx
\text{Throughput} \times \text{Average connection hold time}
\]

Example: an application runs 100 DB operations per second:

| Average connection hold time | Approximate average held connections |
| ---: | ---: |
| 0.1 s | 10 |
| 0.5 s | 50 |
| 2 s | 200 |

This steady-state average shows hold-time leverage, not a final pool size formula. Peak load, latency variance, bursts, worker counts, and DBMS concurrency capacity still govern sizing.

Cutting hold time from 2 seconds down to 0.1 seconds slashes concurrent connection demand dramatically without enlarging the pool.

### 13.2. Never sum oversized pools blindly across instances

Running 8 app instances with max pool 30 each opens up to 240 connections, excluding workers, jobs, and admin tools. Total max connections across all clients against DBMS limits and resources.

Oversized pools increase:

- Per-session/backend memory usage.
- Scheduling and context-switching overhead.
- CPU, buffer, lock, and I/O contention.
- Concurrent transactions colliding on hot rows.

A smaller pool paired with queuing/backpressure and short transactions is often far more stable than a massive unconstrained pool.

### 13.3. Metrics to track

Pool layer:

- Total, active, idle, and max connections.
- Requests waiting for connections.
- Acquisition latency and acquisition timeouts.
- Connection usage / lease duration.
- Connections evicted due to errors or failed resets.
- Leak detection triggers and threshold alerts.

DBMS layer:

- Sessions `active` / `idle` / `idle in transaction`.
- Transaction duration and query duration.
- Lock waits, deadlocks, and serialization failures.
- Long-running queries, open cursors, and transaction ages.
- CPU, memory, I/O latency, buffer/cache pressure, and log/undo growth.

Application layer:

- Request latency p50/p95/p99.
- Throughput, error rates, and retry counts.
- External API latencies and timeouts.
- Queue depth and age of pending jobs/outbox events.
- Elapsed time from connection acquire to release.

### 13.4. Detecting connection leaks and abandoned transactions

Common symptoms:

- Active connections climb steadily without dropping when traffic subsides.
- Pool timeouts occur while the DBMS looks idle.
- Requests hold connections far longer than SQL execution durations.
- PostgreSQL shows growing `idle in transaction` sessions.
- Lock waits spike and vacuum/undo cleanup stalls.

Compare **connection lease duration** against **SQL execution time**. If SQL took 20 ms while the connection stayed leased for 5 seconds, those extra seconds sit in app code, external calls, slow result consumption, or waiting tasks.

## 14. Differences Across DBMSs and Connection Poolers

Transaction-boundary principles apply universally, though connection/session handling, locking, and timeouts vary across engines.

| DBMS | Key characteristics | Impact of prolonged transactions |
| --- | --- | --- |
| PostgreSQL | Transactions bind to sessions/connections; MVCC and vacuum manage row versions. | `idle in transaction` pins snapshots, blocks vacuum, and holds locks. |
| MySQL / InnoDB | Transactions run on connections; autocommit is usually on by default; InnoDB uses row locks and undo/redo logs. | Long transactions hold locks and grow retained undo history. |
| SQL Server | Sessions/transactions manage locks and versions based on isolation and settings. | Long transactions hold locks, increase blocking, or bloat the version store under row versioning. |
| SQLite | Usually file-based; multiple readers allowed, only one writer at a time depending on locking/journal mode. | Long write transactions block other writers; file/connection locks need careful handling. |

### 14.1. PostgreSQL and idle in transaction

PostgreSQL exposes session state via `pg_stat_activity`. An `idle in transaction` session opened a transaction and is currently executing nothing, potentially pinning snapshots/locks from earlier statements.

Diagnostic query:

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE state = 'idle in transaction'
ORDER BY xact_start;
```

Viewing session details may require specific privileges. Identify the owning service/request before terminating sessions; never auto-kill sessions blindly just for showing this state.

### 14.2. MySQL / InnoDB

InnoDB supports transactions and MVCC consistent reads. Explicitly commit or roll back; default autocommit does not make multi-statement workflows atomic. Use `START TRANSACTION`, `COMMIT`, and `ROLLBACK` around business units.

Use Performance Schema and `SHOW ENGINE INNODB STATUS` to inspect transactions, lock waits, and deadlocks per version/configuration. `wait_timeout` is not a substitute for properly ending transactions.

### 14.3. SQL Server

SQL Server offers client-provider pooling and diverse isolation levels. Long transactions hold locks or grow the version store when row versioning is active. Monitor sessions/requests/transactions via DMVs, tracking blocking chains and transaction ages.

Never assume client `Close()` closes the physical socket; ADO.NET pooling usually returns connections on `Dispose()`/`Close()` for reuse.

### 14.4. SQLite

SQLite is typically embedded in the application process without server-side pools like PostgreSQL, yet apps still manage connection handles and transactions. Long write transactions block other writers or trigger `SQLITE_BUSY`.

Keep transactions short, batch reads/writes, and close statements to minimize file-lock duration. `busy_timeout` only controls lock wait patience—it does not replace short transaction design.

### 14.5. PgBouncer and transaction pooling

Some PostgreSQL stacks deploy PgBouncer to pool server connections. Under **transaction pooling**, a client gets a server connection only during a transaction; after commit/rollback, that server connection can serve another client.

Therefore, do not rely on session state persisting between transactions, such as:

- Session-level `SET` commands that may not persist or reset as expected.
- Cross-transaction temporary tables.
- Session-level advisory locks.
- Prepared statements or session features dependent on pooler version and config.

Prefer transaction-local state like `SET LOCAL` in PostgreSQL, or configure pooler support properly. Check documentation for your exact PgBouncer and driver versions.

## 15. Patterns and Anti-Patterns to Recognize

| Scenario | Anti-pattern | Design pattern |
| --- | --- | --- |
| Order creation and payment | Open transaction, call payment API, wait, then commit. | Create pending order + outbox in transaction; worker charges payment outside transaction; record result in short transaction. |
| User editing profile | Open transaction when loading form and hold until user clicks save. | Read and release; on save, use version/optimistic concurrency in a short transaction. |
| Large file import | Hold one connection/transaction through full upload and parsing. | Upload first, create job, process batches with checkpoints and short transactions. |
| Large report export | Open cursor and stream slowly straight to browser. | Export asynchronously to object storage or read in keyset batches. |
| Sending email after order | Commit order then send email inline; process crash drops email. | Write outbox in same transaction; worker sends with idempotent retries. |
| Deadlock retry | Rerun only the last `UPDATE` inside the failed transaction. | Roll back and retry the full transaction if classified as transient. |
| Pool timeouts | Keep raising pool size without checking hold time. | Measure acquisition/lease duration, remove external waits from leases, apply backpressure, size to DB capacity. |
| ORM lazy loading | Keep transaction open so relations can lazy-load during rendering. | Eager-fetch or project DTOs intentionally, then close transaction. |
| All-or-nothing batch | Commit chunks with no publish state. | Load staging, validate, then atomically publish via pointer or partition swap. |
| Concurrent workers | Multiple workers select the same pending events. | Claim via lock/lease or `SKIP LOCKED`, commit claim, then process outside transaction. |

### 15.1. An operable ordering workflow sequence

A clean workflow breaks down into:

1. Validate input and generate a request key.
2. Short transaction: check/reserve stock, insert `PENDING_PAYMENT` order, insert outbox event.
3. Commit and return connection.
4. Worker claims event, commits claim, returns connection.
5. Worker calls payment gateway with idempotency key.
6. Short transaction: save payment outcome, update order, write next event.
7. Separate worker sends email/notification outside transaction.
8. Every stage supports retries, lease expiration, idempotency, and reconciliation.

This design does not attempt one distributed ACID transaction across payment gateways, email providers, and databases. Instead, every local database mutation runs in its own short transaction while states and events coordinate the workflow.

## 16. Applied Exercises with Solutions

### Exercise 1 — Distinguishing connections and transactions

An application calls `COMMIT` and keeps using the same connection to run another query. Is this valid?

**Answer:** Yes. `COMMIT` ends the current transaction; the connection stays open and can run subsequent statements/transactions until returned to the pool.

### Exercise 2 — Pool starvation

A pool has 15 connections. 15 requests borrow connections and wait 4 seconds on a shipping service. A 16th request needs a quick `SELECT` and stalls. Why?

**Answer:** All connections are leased while waiting on the network. This is pool starvation; the DBMS might be idle, yet the app has zero free pool connections.

### Exercise 3 — Transaction boundaries

A transfer debits a source account and credits a target account. Should you commit between the two updates?

**Answer:** No, if both must succeed or fail together. Keep them inside one transaction, check affected row counts, and roll back if either required step fails.

### Exercise 4 — API calls inside transactions

Why avoid calling a payment API while a transaction holds inventory locks?

**Answer:** Network latency and timeouts are unpredictable; connections and locks stay held, causing blocking and pool exhaustion. Persist pending state/outbox, call the API outside the transaction, and update the outcome in a short transaction.

### Exercise 5 — Data changing during external work

An app reads `available = 5`, calls a shipping API for 2 seconds, and then subtracts 5. Meanwhile, another request sold 4 units. What must happen?

**Answer:** Never trust stale reads. Use conditional `UPDATE ... WHERE available >= quantity`, version checks, or short-transaction locks, and check updated row counts.

### Exercise 6 — Optimistic concurrency

A document has `version = 8`. Users A and B both read version 8. A saves successfully, bumping version to 9. B submits an update with `expected_version = 8`. What happens?

**Answer:** B's version-conditioned `UPDATE` affects 0 rows. The app detects the conflict and prompts B to reload or merge changes.

### Exercise 7 — Closing pooled connections

When calling `close()` on a pooled connection, does the underlying physical socket always close?

**Answer:** No. Normally the connection returns to the pool for reuse; the pool may reset state or evict it if unhealthy.

### Exercise 8 — Outbox

Why must inserting the order and inserting the outbox event happen in the same transaction?

**Answer:** To prevent committing an order without an event or emitting an event for a rolled-back order. Both succeed or fail atomically in the database.

### Exercise 9 — At-least-once delivery

A worker sends a message successfully but crashes before marking the outbox event published. Can another worker resend it? What must the consumer do?

**Answer:** Yes, once the claim lease expires. The consumer must be idempotent—persisting processed event IDs inside the same transaction as its business update and safely ignoring duplicates.

### Exercise 10 — Deadlock retries

A transaction becomes a deadlock victim. Should the app rerun only the final SQL statement on the old transaction?

**Answer:** No. The transaction is normally aborted/rolled back by the DBMS. Roll back/discard failed state and retry the entire transaction on a clean connection/transaction.

### Exercise 11 — Lost commit response

An app sends `COMMIT` and loses connectivity before receiving a response. Can it assume the data rolled back?

**Answer:** No. The DBMS may have committed. Use the request/idempotency key or business key to query status before retrying.

### Exercise 12 — Batch chunking

A 1-million-row import is split into 100 transactions. If batch 70 fails, do the previous 69 batches roll back automatically?

**Answer:** No. Each batch committed independently. Use checkpoints/resume/idempotency or staging + atomic publish if all-or-nothing visibility is required.

### Exercise 13 — Streaming

An API streams 500,000 rows to a browser over a slow link. Why can the connection stay occupied long?

**Answer:** Result sets/cursors and connections stay open until streaming completes. Export asynchronously or read in keyset batches, closing resources between batches if snapshot rules allow.

### Exercise 14 — Timeouts

Is MySQL's `wait_timeout` the same as `innodb_lock_wait_timeout`?

**Answer:** No. `wait_timeout` governs idle connections; `innodb_lock_wait_timeout` limits InnoDB lock wait duration.

### Exercise 15 — Estimating held connections

A service averages 80 DB operations/second with an average connection hold time of 0.25 seconds. Estimate the average held connections using Little's Law.

**Answer:**

\[
80 \times 0.25 = 20
\]

Roughly 20 connections are held on average in steady state. This is not the final pool size; also factor in peak bursts, latency percentiles, instances, workers, and DBMS limits.

## 17. Design and Operations Checklist

When designing or troubleshooting application connections:

1. **Define atomic units:** which DB mutations must commit or roll back together?
2. **Acquire just in time:** do not borrow connections before SQL is needed.
3. **Keep transactions short:** never wait on HTTP, emails, files, queues, users, or heavy CPU inside transactions.
4. **Terminate explicitly:** commit every success path; roll back every failure path; close statements/result sets.
5. **Return connections:** use `try/finally`, `try-with-resources`, or context managers; evict un-resettable connections.
6. **Guard concurrency:** use conditional updates, versions, constraints, or brief locks to uphold invariants.
7. **Decouple side effects:** use outbox/saga/idempotency for multi-system workflows.
8. **Design retries:** classify transient errors, retry full transactions, add backoff, and cap attempts.
9. **Layer timeouts:** pool, connect, query, lock, external API, and request deadlines.
10. **Budget total pools:** sum across all app instances, workers, and tools against DBMS capacity.
11. **Track durations:** acquisition latency, lease duration, transaction age, lock waits, and `idle in transaction`.
12. **Verify DBMS/pooler behavior:** autocommit, isolation, session state, transaction pooling, and cancellation.

## Key Takeaways

**Connections and transactions have separate lifecycles.** A connection is a reusable DBMS channel managed via pools; a transaction is an atomic unit of work that must end with commit or rollback. A single transaction normally runs on one connection, yet a connection should never stay pinned across an entire multi-step business workflow.

Wrap transactions tightly around **database operations needing atomicity**, keep them short, and return connections immediately afterward. Run API calls, emails, user input, file uploads, heavy computation, and slow client streaming outside transactions. Upon returning to the database, revalidate versions or current state before writing rather than trusting stale reads.

For cross-system workflows, rely on outboxes, idempotency, or sagas; for bulk batches and large reports, use staging, checkpoints, keyset pagination, and asynchronous processing. Monitor pool acquisition, connection lease duration, transaction age, lock waits, and timeouts to catch leaks and bottlenecks early. **Short transactions, clear boundaries, and thorough cleanup preserve data integrity without exhausting connection pools.**
