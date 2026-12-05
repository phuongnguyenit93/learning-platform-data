# Coordinating via Atomic Operations or Storing State in the Appropriate System

Spring Session enables multiple instances to share session state, yet placing data in the session does not automatically make concurrent operations safe. A browser can fire parallel requests with the same cookie; a load balancer can route them to different nodes. If two requests read the same value, update it, and save it back, the later write can overwrite the earlier write's changes.

To keep data consistent, you must choose the right storage location and the right coordination mechanism. Sessions suit user identifiers, small UI state, or workflow references. Business data requiring accuracy—such as balances, inventory, usage counts, order statuses, or single-use entitlements—should be managed in a datastore offering atomic primitives, transactions, constraints, or appropriate versioning mechanisms.

This lesson focuses on identifying race conditions in Spring Session applications, using atomic operations in Redis/JDBC, designing idempotency, locks, and versioning, as well as testing when multiple requests or instances mutate state concurrently.

## 1. Why Is Sharing Sessions Not Enough to Guarantee Consistency?

Spring Session moves session data out of a single server's memory. As a result, Node A can write a session and Node B can read it. The shared store solves data accessibility across nodes; it does not decide how two competing writes must be merged.

Suppose the session holds the selected item quantity:

1. Request A reads `2` from the session.
2. Request B nearly simultaneously also reads `2`.
3. A increments to `3` and saves the session.
4. B increments to `3` from its stale copy and saves after A.
5. The final result is `3` instead of `4`.

This is a lost update. Both nodes read and wrote successfully, yet one update was lost.

~~~mermaid
sequenceDiagram
    participant A as Request A / Node A
    participant S as Shared session store
    participant B as Request B / Node B
    A->>S: Read quantity = 2
    B->>S: Read quantity = 2
    A->>A: Compute 2 + 1 = 3
    B->>B: Compute 2 + 1 = 3
    A->>S: Write quantity = 3
    B->>S: Write quantity = 3
    Note over S: Result is 3; one increment is lost
~~~

A session repository can support reading/writing sessions across multiple nodes, but you should not assume a read-modify-write sequence on a session object is an atomic transaction. Saving, flushing, attribute updates, and conflict behavior also depend on the repository and version. When two requests modify the same session, the application must design an appropriate consistency policy.

## 2. Classify Data Before Choosing a Coordination Mechanism

Not all data requires the same consistency level. Identify the authoritative data source and the consequences if an update is duplicated, lost, or arrives out of order.

| Data Type | Example | Appropriate Storage |
|---|---|---|
| Ephemeral UI state | Active tab, filters, locale | Session or client |
| Workflow references | `cartId`, `draftId`, `workflowId` | Session holds ID; primary state in business store |
| High-value business data | Balances, inventory, limits, orders | Business database with transactions/constraints |
| Simple counters or sets | Usage counts, set of processed IDs | Redis atomic operations or database |
| Deduplication guards | Idempotency key for payment requests | Database with unique constraint or atomic store |
| Authentication state | `SecurityContext`, principal | Spring Security/Spring Session per config |
| Immediately revocable permissions | Revoked sessions, account security versions | Store with consistent lookup and update |

A useful rule: sessions should hold small data needed for the next request's UX; authoritative business data belongs in a system designed to enforce business invariants.

For instance, instead of keeping the entire `Order` object in the session, store only `orderId`. When the user confirms, the service loads the `Order` from the database, checks its current status, and executes the state transition inside a transaction. This prevents two sessions or two nodes from working on stale copies of the same order.

## 3. Identify Invariants and the Atomicity Point

Before picking Redis, JDBC, or a distributed lock, write down the condition that must always remain true.

Examples:

- Inventory must never go negative.
- A payment voucher code may be applied only once.
- An order transitions from `PENDING` to `CONFIRMED` at most once.
- A promo code has a cap on total uses.
- A revoked session must never authorize protected actions.

Next, identify which operation must happen as an uninterruptible unit. That point is usually a conditional SQL statement, an atomic Redis command, a transaction, or a single API owning the state.

Never enforce invariants solely in Java code like this:

~~~java
if (inventory.getAvailable() > 0) {
    inventory.setAvailable(inventory.getAvailable() - 1);
    repository.save(inventory);
}
~~~

Two nodes can both read `available` as 1 and both pass the condition. Checking and updating must happen at the store via an atomic operation or a controlled locking/versioning mechanism.

## 4. Using Conditional SQL Statements for Atomic Updates

A simple way to deduct stock is putting the condition directly into the `UPDATE` statement:

~~~sql
UPDATE INVENTORY
SET AVAILABLE = AVAILABLE - 1,
    VERSION = VERSION + 1
WHERE PRODUCT_ID = ?
  AND AVAILABLE > 0;
~~~

The database evaluates the condition and updates within the same statement. Two requests competing for the last item cannot both deduct successfully if the database executes the statement consistently.

The application checks the affected row count:

- 1 row: reservation/stock deduction succeeded.
- 0 rows: product does not exist or insufficient stock; distinguish via query/logic if business rules need distinct messages.

Example with Spring JDBC:

~~~java
public boolean reserveOne(String productId) {
    int changed = jdbcTemplate.update("""
        UPDATE INVENTORY
        SET AVAILABLE = AVAILABLE - 1,
            VERSION = VERSION + 1
        WHERE PRODUCT_ID = ?
          AND AVAILABLE > 0
        """, productId);

    return changed == 1;
}
~~~

This snippet illustrates an atomic operation in the database. `PRODUCT_ID` needs a primary key or unique constraint so each product matches at most one row. If the operation must also create a reservation/order, place the related changes in the same JDBC transaction when they live in the same database.

### 4.1. Do Not Split Check and Update Across Two Steps

Unsafe pattern:

1. `SELECT AVAILABLE`.
2. Java checks `AVAILABLE` is greater than 0.
3. `UPDATE` decrements `AVAILABLE`.

Between step 1 and step 3, another request can modify the quantity. Using a conditional `UPDATE` collapses check and update into one statement. If multiple steps are required, use a transaction and appropriate locking/versioning.

## 5. Transactions and Row Locks in JDBC

When multiple tables must change together, a transaction commits or rolls back the group of operations within one database.

Example: deducting inventory and creating a reservation must succeed or fail together:

~~~java
@Service
public class ReservationService {

    private final JdbcTemplate jdbcTemplate;

    public ReservationService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional
    public void reserve(String productId, String reservationId) {
        int changed = jdbcTemplate.update("""
            UPDATE INVENTORY
            SET AVAILABLE = AVAILABLE - 1
            WHERE PRODUCT_ID = ?
              AND AVAILABLE > 0
            """, productId);

        if (changed != 1) {
            throw new IllegalStateException("Out of stock");
        }

        jdbcTemplate.update("""
            INSERT INTO RESERVATION (RESERVATION_ID, PRODUCT_ID, STATUS)
            VALUES (?, ?, 'PENDING')
            """, reservationId, productId);
    }
}
~~~

If the `INSERT` into `RESERVATION` fails, the transaction can roll back the inventory `UPDATE` as well. Let exceptions trigger Spring's rollback rules; catching and swallowing exceptions can commit partial updates. Check rollback rules when using checked exceptions or custom transaction managers.

Another option is reading the row with `SELECT ... FOR UPDATE` inside a transaction, then checking and updating. The database locks the selected row until the transaction ends. This helps when inspecting multiple fields before deciding, though holding locks long reduces throughput and risks deadlocks if transactions lock rows in different orders.

Only rely on a transaction manager for resources it actually manages. `@Transactional` with JDBC does not automatically fold a Redis operation into the same transaction. If one workflow writes to both JDBC and Redis, design cross-system consistency explicitly.

## 6. Optimistic Locking with Versioning

When conflicts are infrequent, optimistic locking reduces lock hold times. Each record has a version column. On update, the application writes only if the version still matches the read value:

~~~sql
UPDATE ACCOUNT_STATE
SET STATUS = ?,
    VERSION = VERSION + 1
WHERE ACCOUNT_ID = ?
  AND VERSION = ?;
~~~

If zero rows are updated, another transaction modified the data or the record does not exist. The application must reload and decide whether to retry, return a conflict error, or ask the user to refresh.

With JPA, you can use `@Version`:

~~~java
@Entity
public class WorkflowState {

    @Id
    private String workflowId;

    @Version
    private long version;

    private String status;
}
~~~

When two transactions concurrently update an entity, the provider uses the version to detect competing writes and may throw `OptimisticLockException`. Handle this error at the service layer and never retry infinitely.

Optimistic locking protects records in the database; it does not automatically protect an object deserialized from `HttpSession`. If the session holds a stale `WorkflowState` copy, you must still load authoritative state from the database or verify the version before writing.

## 7. Using Redis Atomic Operations

Redis offers many atomic commands useful for counters, sets, and short-lived locks. Examples:

- `INCR`/`DECR`: increment or decrement an integer.
- `INCRBY`: increment by a delta.
- `HINCRBY`: increment a numeric field in a hash.
- `SADD`: add an element to a set; returns whether the element was new or already present.
- `SET key value NX PX ttl`: create a key only if absent and set an expiration.

If the operation is incrementing a counter, never read the value and write back a new one from Java. Use an atomic command:

~~~java
Mono<Long> increment = redisTemplate.opsForValue()
    .increment("rate:account:42");
~~~

With `ReactiveRedisTemplate`, the publisher must be composed and subscribed by the reactive runtime. With blocking `RedisTemplate`, invoke only on appropriate threads; never place blocking calls on the WebFlux event loop.

### 7.1. Limits of a Single Atomic Command

An atomic Redis command protects only the operation that command performs. It does not automatically make multiple separate commands or an entire workflow involving a database an atomic transaction.

Example:

1. `INCR` on Redis counter succeeds.
2. Writing the order to the database fails.
3. The counter incremented even though no order was created.

If two steps belong to one business invariant, define the authoritative datastore and design recovery, transaction/outbox patterns, or compensating workflows. Never assume JDBC transactions and Redis commands commit or roll back together automatically.

## 8. Lua Scripts for Multi-Step Redis Operations

When you need to check and update Redis keys as a single unit, a Lua script executes atomically on Redis for the duration of the script. Example capping a counter below a threshold:

~~~lua
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local limit = tonumber(ARGV[1])

if current >= limit then
    return 0
end

redis.call('INCR', KEYS[1])
return 1
~~~

The application passes the counter key in `KEYS[1]` and the threshold in `ARGV[1]`. Returning `1` means a slot was granted; `0` means the limit was reached. No other Redis command can interleave between the check and the increment inside the script.

The script above is a minimal example. Production needs TTLs, time-window resets, key namespaces, data types, script bounds, and rollback/compensation if a later business step fails. If the counter mirrors another authoritative datastore, a Redis script alone is not enough to protect the entire workflow.

Never write scripts reading/writing Spring Session's internal keys to bypass the repository. Use atomic primitives for dedicated business keys; let Spring Session manage its own session schema.

## 9. Idempotency to Guard Against Duplicate Requests

Atomic updates prevent some race conditions, yet clients or proxies can still resend the same request on timeouts. For instance, the server created an order, the response was lost, and a client retry could create a second order.

An idempotency key is a unique identifier issued by the client or server for a logical business operation. The server persists the processed outcome alongside the key and rejects or replays the prior outcome when seeing the key again.

A simple table:

~~~sql
CREATE TABLE IDEMPOTENCY_RECORD (
    IDEMPOTENCY_KEY VARCHAR(100) PRIMARY KEY,
    REQUEST_HASH VARCHAR(128) NOT NULL,
    RESULT_ID VARCHAR(100),
    STATUS VARCHAR(20) NOT NULL,
    CREATED_AT TIMESTAMP NOT NULL
);
~~~

A unique constraint on `IDEMPOTENCY_KEY` acts as the final guard when two requests arrive concurrently. Inside a transaction, the application attempts to insert the record; if the key already exists, it reads the prior status/result and checks whether the request hash matches.

Never store idempotency keys solely in `HttpSession`. Two requests can run on two nodes and both read a stale session. The key must be stored in a shared store with uniqueness/atomicity to deduplicate cluster-wide.

### 9.1. Distinguishing Retries from New Requests

An idempotency key must represent a single logical operation. If a user intentionally places a new order, use a new key. If a client retries because it did not receive the previous result, resend the same key.

Store the request hash to prevent reusing the same key with a different payload. Never return a prior request's outcome for a new payload simply because the key collided.

## 10. Distributed Locks: When Needed and What Precautions to Take

A distributed lock can serialize work per resource—for example, allowing only one worker to process a workflow ID at a time. However, locks are coordination mechanisms with leases and failure modes, not absolute guarantees.

With Redis, a basic pattern creates a lock key via:

~~~text
SET lock:workflow:W-100 token-unique NX PX 10000
~~~

- `NX` creates the key only if it does not exist.
- `PX 10000` sets a 10-second lease.
- `token-unique` is a unique random value identifying the lock holder.

Only the lock owner may release the lock. Never issue an unconditional `DEL` because an old lease may expire, a new worker acquires the lock, and then the old worker accidentally deletes the new worker's lock. Releasing must compare the token and delete in one atomic operation, typically via a Lua script.

Locks also suffer when a worker pauses longer than its lease. The lease expires, another worker acquires the lock and starts processing, and the old worker wakes up and keeps writing. To stop stale workers, the system needs monotonically increasing fencing tokens or versions checked at the target resource. The target resource rejects commands carrying an older fencing token.

Therefore:

- Size leases around expected processing durations and add safe renewal if needed.
- Use unique tokens so releases delete only the caller's lock.
- Configure bounded timeouts and retries.
- Enforce fencing/versioning at the target write store so old workers cannot overwrite newer ones.
- Never hold locks while waiting on users or making unbounded slow external calls.
- Never treat locks as substitutes for transactions, unique constraints, or database invariant checks.

If the database can enforce an invariant via a conditional `UPDATE` or row lock, that is usually a more direct and simpler protection point than a separate distributed lock.

## 11. Do Not Use the Session as a Distributed Lock

A session ID is not a lock token, and session attributes are not a synchronization mechanism. Two requests for the same session can run in parallel, even when sticky sessions route them to the same node.

Unsafe approaches:

- Reading a `busy` flag in the session and setting `busy=true` as two separate operations.
- Keeping a Java `static` variable to stop two nodes from processing concurrently.
- Relying on `synchronized` on a singleton bean to protect data shared across multiple instances.
- Holding a lock via a session attribute without TTLs, tokens, or recovery mechanisms.

These mechanisms are either JVM-local or non-atomic. When coordination is required, use a store/primitive with clear semantics and enforce conditions at the authoritative resource.

## 12. Place State in the Appropriate System

The session should not become a second business database. A typical layout:

~~~text
Browser
  |
  | Session ID cookie
  v
Spring Session
  |-- principal / SecurityContext
  |-- cartId / workflowId
  |-- locale / UI preferences
  |
  v
Application service
  |
  +--> Business database
  |      order, inventory, balance, version, idempotency
  |
  +--> Redis atomic data
         rate limit, counters, short-lived coordination
~~~

Examples:

- The session holds `cartId`; `CART` and `CART_ITEM` tables hold the authoritative cart.
- The session holds `workflowId`; `WORKFLOW_STATE` holds status and version.
- The session holds user identity; account tables hold lock/revocation status.
- Redis holds rate-limit counters; the business database still decides final transactions.

Even if a user opens multiple tabs or devices, each request loads the latest state from the business service. This reduces reliance on stale snapshots sitting in the session.

## 13. Combining JDBC Transactions and Redis: Avoid Assuming Distributed Transactions

A `@Transactional` method that calls `RedisTemplate` does not automatically create an atomic transaction spanning JDBC and Redis. The JDBC transaction manager manages the database connection; the Redis connection is a separate resource.

Unsafe example:

1. Increment Redis counter.
2. Insert database record.
3. Database insert fails.
4. Redis counter remains incremented.

Design options:

- Make the database authoritative and update the counter inside the same transaction if it lives in the same database.
- Use a transactional outbox: write business state and an event inside the same database transaction; a worker publishes events to update Redis after commit.
- Use sagas/compensation when multi-system workflows require controlled rollback steps.
- Accept eventual consistency with reconciliation if business rules permit.

An outbox prevents losing events between database commits and message publishing, though consumers must still be idempotent because events can be delivered more than once. Never assume an outbox makes two stores update at the exact same instant.

## 14. Error Handling, Retries, and Operation Ordering

When an atomic operation or transaction fails, the application must distinguish:

- **Retryable conflict:** version mismatch; reload data and decide whether to retry.
- **Unmet business condition:** out of stock or over limit; do not retry infinitely.
- **Uncertain timeout outcome:** client does not know if the server committed; use an idempotency key to look up the result.
- **Temporary store unavailability:** apply bounded retries with backoff and circuit breakers where appropriate.
- **Serialization/session failure:** never degrade a session restoration failure into default grants or assumed business state.

Retries are safe only when the operation is idempotent or backed by deduplication. Never blindly retry a debit, order creation, or notification without an idempotency key.

When locking multiple resources, enforce a consistent lock acquisition order to reduce deadlocks. Keep transactions short; avoid slow network API calls while holding database row locks whenever work can be split into a workflow.

## 15. Concurrency Within the Same Session and Across Sessions

There are two kinds of contention to test:

1. **Same session:** two tabs or parallel requests send the same session ID cookie and modify either different attributes or the same attribute.
2. **Same principal, multiple sessions:** a user logs in across multiple browsers/devices; each session has its own snapshot while modifying the same business resource.

The second type cannot be solved by locking a session ID. Both sessions must pass through the same authoritative service/database and the same invariants.

For example, two sessions try to order the last unit of a product. The database must ensure only one reservation succeeds. Having separate session A and session B does not eliminate the need for atomic updates.

For non-critical session attributes, last-write-wins may be acceptable if business rules allow. For critical data, never rely on session write order to merge changes.

## 16. Protecting Authentication State and Permission Revocation

`SecurityContext` may be stored in the session, yet user permissions can change in the database after the session was created. If the application trusts the cached `Authentication` snapshot until session expiration, permission changes or account locks may not take effect promptly.

Depending on requirements, you can:

- Use shorter session expirations for sensitive areas.
- Check account status or security version against the authoritative store during critical operations.
- When revoking permissions, locate and invalidate the principal's sessions via supported repository/index APIs.
- Use events to notify nodes and related caches, while still checking the authoritative store when immediate enforcement is needed.

Never store a `revoked` flag in the session and expect all nodes to pick it up automatically. Another session or an earlier loaded copy may still hold the old value. Revocation must be designed across the shared store and authentication path.

## 17. Testing Atomicity and Consistency

Single-request unit tests do not uncover race conditions reliably. Create controlled contention using multiple threads, multiple requests, and multiple instances.

| Scenario | How to Test | Expected Outcome |
|---|---|---|
| Two requests deduct last stock item | Send in parallel to service/database | Only one request succeeds |
| Two updates on the same version | Both read version then write | One succeeds; the other receives a conflict |
| Retry with same idempotency key | Resend request multiple times | Only one business operation is recorded |
| Same key, different payload | Reuse key with different request hash | Rejected; never returns wrong result |
| Two nodes operate on Redis | Invoke atomic primitive from two instances | Result satisfies invariant |
| Lock lease expires | Pause worker longer than lease | Fencing/version blocks old worker from overwriting |
| JDBC commits, Redis fails | Simulate failure after commit | Outbox/reconciliation converges system to expected state |
| Same session, two tabs | Two requests update attributes in parallel | Behavior matches chosen policy |
| Two sessions, same principal | Two clients update resource concurrently | Business invariant remains intact |
| Node restarts mid-processing | Stop node after one step | Retries do not duplicate side effects |

### 17.1. Testing Against Real Stores

For Redis, use a real Redis instance/container to test command semantics, Lua scripts, TTLs, failover, and serialization. For JDBC, use the same database engine as production to verify isolation levels, row locks, unique constraints, and deadlock behavior.

Mock repositories are useful for unit tests, but they do not prove Redis or database atomicity. Concurrency tests need barriers/latches so requests start together, and must assert final datastore invariants rather than HTTP status codes alone.

## 18. Monitoring Conflicts and Coordination Operations

Useful operational metrics:

- Optimistic-lock conflicts and retries.
- Unique constraint rejections for duplicates.
- Idempotency replay rate.
- Row lock hold durations and deadlock counts.
- Lock acquisition failures, lock timeouts, and lease renewal failures.
- Redis script/command errors and latencies.
- Requests with uncertain outcomes due to timeouts.
- Pending outbox events and age of oldest pending event.

Never use session IDs or sensitive principals as metric labels. Use operation names, store types, error classes, and application versions; link traces via sanitized correlation IDs.

When conflicts spike suddenly, check whether a hot resource is seeing heavy contention, transactions are running too long, a retry storm is occurring, or a node paused. Adding unbounded retries typically worsens overload.

## 19. Common Pitfalls

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Session counter loses updates | Competing read-modify-write | Use atomic operations or store counters in a dedicated store |
| Negative stock or overselling | Check and update separated | Conditional `UPDATE`, constraints, and transactions |
| Two orders created on client retry | Missing idempotency key/unique constraint | Deduplicate in shared store |
| Node A and B show different state | Relying on session snapshots or local memory | Load authoritative state from shared store |
| Lock expired yet old worker still writes | Missing fencing token/version | Validate fencing/version at target resource |
| Redis and JDBC state diverge | Assuming `@Transactional` manages both resources | Outbox, saga, or reconciliation |
| Retries produce repeated side effects | Non-idempotent operation | Design deduplication keys and return prior results |
| Logout fails to revoke access on another node | Cleared only local state or other sessions remain | Invalidate via shared repository and verify authoritative permissions |
| Single-node tests pass but production fails | Parallel requests and multiple nodes untested | Concurrency integration tests against real stores |

## 20. Process for Choosing a Coordination Mechanism

When designing a feature with shared state:

1. Write down the business invariant and the impact of lost updates or duplicate processing.
2. Pick the authoritative datastore; keep only small IDs/references in the session.
3. If one statement suffices, use atomic SQL or a Redis command.
4. If multiple tables must change in one database, use transactions and appropriate constraints/row locks.
5. If conflicts are rare, consider optimistic locking via version columns.
6. If requests must be deduplicated, use idempotency keys protected by unique constraints or atomic operations.
7. Use distributed locks only when target-resource primitives do not suffice; include leases, tokens, and fencing.
8. If multiple stores participate, design outbox, saga, or eventual consistency with reconciliation.
9. Test concurrent requests, multiple nodes, retries, and node failures.
10. Monitor conflicts, retries, locks, and latency to tune the design.

Spring Session is a shared session management layer, not a transaction mechanism for arbitrary data an application puts in the session. When business state lives in an appropriate database or Redis store and updates via atomic operations, constraints, versions, or idempotency, multiple requests and instances can coordinate without losing updates or duplicating side effects. Choosing the right authority and enforcing invariants inside that store itself is the foundation of consistency.
