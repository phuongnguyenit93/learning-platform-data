# Locks Within a Single JVM Cannot Protect All Application Nodes

## Lesson Objectives

In a Spring application running on a single server, developers may use **synchronized**, **ReentrantLock**, or an in-memory lock object to prevent multiple threads from updating a resource concurrently. This approach only coordinates threads that see the same lock object inside the same JVM.

When a Spring Session application is deployed across multiple instances, each instance is a separate JVM process. Instance A and Instance B have independent heaps, monitors, threads, and lock objects. Even though both use Redis or JDBC to store sessions, a Java lock inside A cannot stop B from running the same business operation at the exact same moment.

This lesson explains the limits of local locks, distinguishes shared session storage from distributed business synchronization, and helps you choose suitable mechanisms such as atomic operations, optimistic locking, database row locks, or distributed locks.

After this lesson, you can:

- Explain why **synchronized** is scoped only to a single JVM.
- Recognize failures when multiple nodes concurrently update session or business data.
- Distinguish sticky sessions, shared session repositories, and distributed coordination.
- Choose atomic updates, optimistic locking, database locks, or distributed locks based on requirements.
- Design leases, ownership tokens, and fencing tokens to reduce expired-lock risks.
- Avoid overly broad locks, deadlocks, and holding locks during slow external calls.
- Test contention across two instances sharing Redis/JDBC.
- Determine which data belongs in the session and which requires dedicated consistency mechanisms.

## 1. What Does an In-JVM Lock Protect?

In Java, **synchronized** and lock classes such as **ReentrantLock** coordinate threads within the same process. They operate on lock objects residing in JVM memory.

Example singleton Spring service:

~~~java
@Service
public class LocalInventoryService {

    private int available = 10;

    public synchronized boolean reserveOne() {
        if (available <= 0) {
            return false;
        }

        available--;
        return true;
    }
}
~~~

Within one JVM, threads calling the same **LocalInventoryService** instance pass through **reserveOne()** one at a time. At any moment, only one thread holds that instance's monitor.

The protection scope covers:

- The same JVM process.
- The same monitor object or lock instance.
- Threads actually sharing that lock object.
- The duration for which the lock is held.

This lock is not automatically stored in Redis, sent over HTTP, or shared with another JVM.

### Two Instances Have Two Separate Locks

Suppose the same application runs two instances:

~~~text
                 Load balancer
                 /           \
                v             v
         Application A   Application B
             JVM A           JVM B
          Local lock A    Local lock B
                |             |
                +------v------+
                 Shared database
                 available = 1
~~~

A has service A's monitor. B has service B's monitor. Those two objects are distinct even though the Java class and code are identical.

If the first request reaches A and the second reaches B, both can enter the method marked **synchronized** simultaneously because each JVM holds its own monitor. If both read an available count of 1 and decrement it, the operation can be processed twice.

An accurate way to state this:

> synchronized protects threads inside the same JVM sharing a monitor; it does not create a shared lock across the entire application cluster.

This remains true whether two JVMs run on the same physical machine, two containers on the same host, or two pods on different Kubernetes nodes.

## 2. Why Doesn't a Shared Session Equal a Shared Lock?

Spring Session replaces **HttpSession** storage with a repository such as Redis or JDBC. As a result, a request landing on another instance can load the same session state.

Example:

1. The user logs in on A.
2. A saves the session and `SecurityContext` to Redis.
3. The next request lands on B.
4. B reads the session from Redis and restores authentication state.

This solves sharing session data. It does not mean Java operations executing on A and B share a mutual exclusion lock.

A Spring Session repository manages session lifecycle and storage. It does not automatically turn every Java read-modify-write sequence on session attributes into an atomic distributed transaction.

### Distinguishing Three Concepts

| Concept | Problem Solved | Does Not Solve |
|---|---|---|
| Shared session repository | Multiple instances read/write shared session state | Locking threads or merging all concurrent updates |
| Local JVM lock | Serializes threads inside one JVM | Coordinating other instances |
| Distributed coordination | Coordinates operations across processes/nodes within a defined scope | Automatically guaranteeing business correctness if code ignores the protocol |

Having the same session ID only helps instances locate the same session. It does not make two **HttpSession** objects in two requests the same Java object or share a monitor.

### Example Race on a Session Attribute

Initially the session has:

~~~text
cartCount = 1
~~~

Two requests both load the value 1:

- A reads 1, computes 2.
- B reads 1, computes 2.
- A saves 2.
- B saves 2.

The final result is 2 instead of 3. This is a lost update. Whether the repository uses Redis or JDBC, the read-modify-write sequence can still race.

Adding **synchronized** around the code in service A cannot lock the corresponding code running in B. You must place an atomic operation at the datastore or use an appropriate distributed coordination mechanism.

## 3. Sticky Sessions Do Not Replace Distributed Synchronization

Sticky sessions (session affinity) instruct the load balancer to prefer routing a client's requests to one instance. This reduces node switching, but it is not a locking mechanism.

Sticky sessions do not guarantee:

- A user sends only one request at a time.
- Two browser tabs do not fire parallel requests.
- A background request does not run concurrently with a user action.
- Client or gateway retries do not trigger duplicate operations.
- One instance does not handle multiple concurrent requests for the same session.
- Another instance does not access the same business resource for a different user.

Sticky sessions can also break when a node fails, deployments scale, load balancer settings change, or traffic arrives through a different path.

With Spring Session and a shared repository, applications can generally serve sessions from multiple nodes without relying on affinity. However, business data consistency still must be designed explicitly.

Never use sticky sessions to mask race conditions. Test with requests sent directly to two instances or alternated through a load balancer.

## 4. Distinguish Locking by Session from Locking by Business Resource

Not every operation requiring a lock should lock on the Session ID.

For example, two different users can attempt to buy the last item in stock at the same time. Locking by Session ID creates two separate locks, whereas the resource needing protection is the inventory record of the same product.

Conversely, one user may open multiple sessions across different devices. If a business rule only needs to prevent the same session from running an operation twice, keying by Session ID may make sense.

Choose the lock key according to the actual resource to protect:

| Business Case | Lock / Mechanism to Consider |
|---|---|
| Prevent one session from replaying the same action | Idempotency key scoped to the action or session |
| Deduct inventory for a product | Atomic update or row lock by product ID |
| Update a shared profile | Optimistic locking by record ID |
| Run a single task for an account | Lock by account ID if required by rules |
| Protect only one JVM's local cache | A local lock may suffice |
| Coordinate work across multiple workers | Distributed lock or partitioned queue / consumer ownership |

The Session ID can form part of an idempotency scope, but it should not be treated as the sole identifier for all business resources.

## 5. When Is a Local Lock Still Appropriate?

In-JVM locks remain useful when the resource genuinely exists within a single process:

- An unshared local cache.
- An in-heap data structure of one instance.
- A buffer or scheduler running only inside one JVM.
- Reducing thread contention on the same node.
- Guarding internal state of a singleton bean.

Example using **ConcurrentHashMap** and **ReentrantLock**:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.locks.ReentrantLock;

import org.springframework.stereotype.Component;

@Component
public class LocalKeyLockRegistry {

    private final ConcurrentHashMap<String, ReentrantLock> locks =
            new ConcurrentHashMap<>();

    public void runLocally(String key, Runnable action) {
        ReentrantLock lock =
                locks.computeIfAbsent(key, ignored -> new ReentrantLock());

        lock.lock();
        try {
            action.run();
        } finally {
            lock.unlock();
        }
    }
}
~~~

This code only serializes threads inside the instance holding **LocalKeyLockRegistry**. If there are three Spring instances, there will be three separate maps and three separate lock sets.

There is also an operational caveat: the map can grow unbounded if every new key creates a lock that is never evicted. Evicting locks from the map must also be designed carefully so two different lock instances are not created for the same key while another thread is waiting.

Use this style of registry only for local scopes with clear lifecycles. Never use it to guard inventory, balances, or shared data updated by multiple nodes.

## 6. Prefer Atomic Operations Whenever Possible

If a business rule can be expressed as a single atomic command at the datastore, building a distributed lock is usually unnecessary.

### Atomic Update in SQL

Example deducting inventory only while stock remains:

~~~sql
UPDATE inventory
SET available = available - 1
WHERE product_id = :productId
  AND available > 0;
~~~

After executing, inspect the updated row count:

- 1 row: reservation succeeded.
- 0 rows: insufficient stock or product does not exist.

The database performs both the check and update atomically in one statement under DBMS transaction semantics. Two competing requests cannot both succeed by reading a stale value and overwriting arbitrarily as plain Java code might.

### Atomic Counters in Redis

With Redis, **INCR** or **DECR** is atomic on a single key:

~~~java
Long current = stringRedisTemplate
        .opsForValue()
        .increment("counter:daily-logins");
~~~

The example above illustrates a dedicated business counter. Never run **INCR** directly against Spring Session's internal keys to mutate session attributes.

If you need a condition—such as decrementing inventory only while count exceeds 0—use a Lua script or an appropriate data structure/transaction to check and update within the same atomic operation. Do not split it into separate `GET` and `DECR` commands if another request can interleave between them.

### Why Are Atomic Operations Often Better Than Distributed Locks?

- The datastore is already the authority for the record.
- Checking and updating occur in the same operation.
- No need to manage leases, owner tokens, or lock releases.
- Fewer network round-trips.
- Easy to check success/failure outcomes.

However, an atomic operation only covers that single command's scope. If an operation must update multiple tables or call external systems, you need transactions, outbox patterns, sagas, or other coordination mechanisms.

## 7. Optimistic Locking for Updates to the Same Record

Optimistic locking fits when conflicts are relatively rare and the application can detect when a request attempts to write against a stale version of data.

A record with a version column:

~~~text
account_id | balance | version
-----------+---------+--------
A-101      | 1000    | 7
~~~

A request reads version 7. When writing, it requires the version to still equal 7:

~~~sql
UPDATE account
SET balance = :newBalance,
    version = version + 1
WHERE account_id = :accountId
  AND version = :expectedVersion;
~~~

If 1 row is updated, the request succeeded. If 0 rows are updated, another request changed the version earlier. The current request must reload the data and handle the conflict according to business rules.

### With JPA

You can use **@Version**:

~~~java
@Entity
public class Account {

    @Id
    private String id;

    private long balance;

    @Version
    private long version;
}
~~~

When two transactions concurrently update the entity, the JPA provider uses the version to detect conflicts and typically throws **OptimisticLockException** or a corresponding Spring-translated exception.

The application must decide whether to retry or return a conflict error. Never retry infinitely, as that can create a contention loop and amplify load.

### Sessions Are Not a Version Store

Do not simply put a version attribute in `HttpSession` and compare it in Java. Two requests can both read the stale version, both pass the comparison, and both write. The version check and update must occur within the same atomic statement or controlled transaction at the authoritative datastore.

## 8. Pessimistic Locking and Database Row Locks

If contention is frequent or business rules require serializing operations on a row, use a database row lock inside a transaction.

Example:

~~~sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = :productId
FOR UPDATE;

-- Check stock count and update within the same transaction.

UPDATE inventory
SET available = available - 1
WHERE product_id = :productId;

COMMIT;
~~~

**SELECT ... FOR UPDATE** instructs the database to lock matching rows for the duration of the transaction. Other transactions wanting to lock/update the same row must wait or handle timeouts/isolation rules per the DBMS.

Notes:

- Both read and write must happen inside the same transaction.
- Locks apply only within the transaction and row/table scope defined by the database.
- Long transactions hurt throughput and raise deadlock risk.
- Configure lock timeouts and handle excessive wait errors.
- Use proper indexes to avoid unintentionally locking wide ranges.
- Never hold row locks while calling external APIs or waiting on users.

In Spring, you can combine **@Transactional** with repository queries specifying an appropriate lock mode. Always inspect the actual generated SQL and production database behavior.

### When Are Database Locks Appropriate?

- Updating balances or inventory stored in that database.
- An operation must read the latest state and write within the same transaction.
- Transactions can be kept short.
- The database is the authoritative data source.

If a workflow spans multiple databases or external services, a row lock in one database cannot lock resources in another system.

## 9. Distributed Locks When Coordinating Across Multiple Nodes

A distributed lock is a protocol followed by multiple processes so only one process at a time executes a protected section of work.

A distributed lock typically requires:

- A stable lock resource name.
- An atomic acquire operation.
- A lease expiration so locks do not live forever.
- A unique owner identifier per acquisition.
- A release mechanism restricted to the current owner.
- A lock acquisition wait timeout.
- Handling for network failures and expired leases.
- Data protection if a stale worker keeps running after losing its lease.

A distributed lock is an agreement among instances. Every worker must follow the same protocol and use the same lock service. If one instance bypasses the lock, the lock cannot stop it from writing data.

### Redis Lock with SET NX PX

A basic pattern in Redis:

~~~text
SET lock:inventory:SKU-01 <owner-token> NX PX 10000
~~~

Meaning:

- **NX**: only create the key if it does not already exist.
- **PX 10000**: lease lasts at most 10,000 milliseconds.
- **owner-token**: unique random value for this acquisition.

If the command succeeds, the client acquired the lock. If the key already exists, the client does not hold the lock and can wait/retry per policy.

Never use a fixed owner value like `worker-1` across acquisitions. The token must distinguish individual lock holdings so releasing does not accidentally delete a lock from another acquisition.

### Release Must Verify Ownership

Do not execute:

~~~text
DEL lock:inventory:SKU-01
~~~

One worker's lease could expire, another worker acquires a new lock, and then the old worker reaches the `DEL` command. Unconditionally deleting the key lets the old worker delete the new worker's lock.

Use an atomic compare-and-delete operation, typically via a Lua script:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

The script deletes the lock only if the token in Redis still matches the caller's owner token.

This example prevents releasing someone else's lock. It does not completely solve the problem of a stale worker continuing to write data after its lease expires.

## 10. Lease Expiration and Fencing Tokens

A bounded lease lets the system automatically free a lock if a worker dies or loses connectivity. However, leases also introduce a dangerous scenario:

1. Worker A acquires a lock with a 10-second lease.
2. A pauses for longer than 10 seconds, e.g., due to a GC pause or network stall.
3. The lease expires.
4. Worker B acquires a new lock.
5. A resumes and still believes it owns the lock.
6. Both A and B write data.

An owner token prevents A from deleting B's lock, but it does not stop A from sending a stale write command to the database.

### Fencing Token

A fencing token is a monotonically increasing number issued on each successful lock acquisition. Example:

- A receives token 41.
- A's lease expires.
- B receives token 42.
- The datastore only accepts tokens newer than the highest token already processed.

If A returns with token 41 after B has written with token 42, the datastore rejects the stale operation.

For fencing tokens to work, the data-writing component must validate the token. Simply generating an increasing number in Redis without database validation does not protect the resource.

A system can store **last_fencing_token** alongside the business record and update conditionally:

~~~sql
UPDATE protected_resource
SET value = :newValue,
    last_fencing_token = :token
WHERE resource_id = :resourceId
  AND last_fencing_token < :token;
~~~

If 0 rows are updated, the token is stale or the resource is no longer valid.

Fencing token generation must be monotonically increasing and tied directly to each successful acquisition. You can use an atomic counter or a dedicated lock service. Test lease expiration, worker pauses, and stale workers resuming.

## 11. Using Distributed Lock Libraries Like Redisson

Libraries such as Redisson provide an **RLock** abstraction for coordinating Redis locks across multiple JVMs. Example:

~~~java
RLock lock = redissonClient.getLock("inventory:SKU-01");

boolean acquired = lock.tryLock(
        2,
        10,
        TimeUnit.SECONDS
);

if (!acquired) {
    throw new IllegalStateException("Resource is busy");
}

try {
    inventoryService.reserve("SKU-01");
} finally {
    if (lock.isHeldByCurrentThread()) {
        lock.unlock();
    }
}
~~~

This snippet illustrates waiting up to 2 seconds and requesting a 10-second lease. Choose durations based on actual task runtimes and your library version's semantics.

Some Redisson configurations support a watchdog that renews the lease while the client stays alive and holds the lock. If you specify an explicit lease time, understand its expiration behavior accurately. Never assume watchdogs, leases, and fencing tokens automatically solve every kind of stale-worker failure.

When using a library:

- All instances must use the same lock service and exact same lock names.
- Never call **unlock()** from a thread that does not own the lock.
- Always release in **finally**.
- Set wait timeouts and bound retries.
- Monitor lock hold times and contention counts.
- Define what happens during Redis failover or client disconnects.
- Guard writes with versions/fencing tokens for high-value data.

Distributed locks do not replace transactions. If the work is simply updating one database row, a database row lock or optimistic locking is usually more direct.

## 12. Deadlocks, Starvation, and Overly Broad Locks

Distributed locks can cause deadlocks if workers acquire multiple locks in different orders.

Example:

- Worker A holds lock X and waits for lock Y.
- Worker B holds lock Y and waits for lock X.

Neither can make progress until leases expire or timeouts trigger.

Reduce risk by:

- Acquiring multiple locks in a consistent global order.
- Keeping critical sections short.
- Avoiding external service calls while holding a lock.
- Setting wait timeouts.
- Never retrying infinitely.
- Locking at the smallest practical resource granularity.
- Recording metrics and logs with correlation IDs without logging tokens or secrets.

Starvation happens when one worker repeatedly fails to acquire a lock because others grab it first. Fair queues or different work-distribution mechanisms may be needed if fairness is required.

Overly broad locks hurt concurrency. For example, locking the entire user service just to update one cart forces unrelated resources to wait on each other. Locking by **cartId** or **productId** is usually more appropriate when that is the consistency boundary.

## 13. Never Hold Distributed Locks Across Slow Network Calls

Holding a lock while calling a payment provider, sending emails, or waiting on HTTP services can cause the lease to expire or tie up resources for too long.

Risky flow example:

1. Acquire lock.
2. Update local data.
3. Call an external API that takes 30 seconds.
4. 10-second lease expires.
5. Another worker acquires the lock.
6. The old worker still receives the response and continues updating.

Better design:

- Keep critical sections short.
- Persist business intent and status inside a transaction.
- Use an outbox to publish events after commit.
- Call external services with idempotency keys.
- Handle callbacks/retries with a state machine.
- Use fencing/versioning at the target store if stale operations must be rejected.

A distributed lock only guards the work that all participants honor while the lock remains valid. It does not create an atomic transaction spanning Redis, the database, and HTTP services.

## 14. Idempotency Is Often More Essential Than Locking

Many duplicate requests stem from double-clicks, client retries, gateway retries, or message redeliveries. Locking is not always the right tool for them. Idempotency lets the same operation be submitted multiple times while producing only one business effect.

For example, a client sends an **Idempotency-Key** when creating an order. The server stores the key and outcome in the database with a unique constraint:

~~~sql
CREATE TABLE idempotency_record (
    idempotency_key VARCHAR(100) PRIMARY KEY,
    request_hash VARCHAR(128) NOT NULL,
    response_body TEXT,
    status VARCHAR(30) NOT NULL
);
~~~

When a request arrives:

1. Check the idempotency key.
2. If already completed and the request hash matches, return the prior result.
3. If the key is currently in progress, return an in-progress status or wait per policy.
4. If the key is new, record it and execute the business logic inside a proper transaction.
5. Persist the result so retried requests receive the same response.

A unique constraint and transaction are needed so two concurrent requests do not both insert a new idempotency record. Never rely solely on an in-JVM map because other instances cannot see it.

Idempotency keys do not replace authorization. One user must never be allowed to supply another user's key to read results they are not authorized to access.

## 15. Spring Session and Business Locks: Boundary of Responsibility

Spring Session manages session identifiers, attributes, timeouts, storage, and session lifecycle. It is not a general-purpose locking system for arbitrary business operations.

Do not:

- Synchronize with **synchronized(session)** and assume the whole cluster is locked.
- Use Spring Session's internal Redis keys as lock keys.
- Manually alter Spring Session keys or tables to build locks.
- Store a **ReentrantLock** object inside the session.
- Treat a session attribute as the sole source of truth for inventory or balances.
- Use the Session ID as a lock for resources shared across users when the real lock scope is product/account/order.

Do:

- Use Spring Session to maintain authentication state and small UI state.
- Place critical business state in a database or datastore with atomic update primitives.
- Use record-level optimistic/pessimistic locking when data lives in a database.
- Use Redis atomic operations for suitable Redis calculations.
- Use distributed locks only when operations cannot be expressed simply via atomic operations or transactions.
- Attach idempotency keys to retryable commands.

### Example Data Placement

| Data | Suitable Storage / Mechanism |
|---|---|
| Locale, theme, active tab | Session |
| Cart ID | Session can hold the reference |
| Cart details requiring consistency | Business database |
| Inventory quantity | Database atomic update / row lock |
| Login state | Spring Security `SecurityContext` in session per config |
| Prevent duplicate command processing | Shared idempotency record |
| Worker coordination lock | Distributed lock service or queue |

## 16. Testing That Local Locks Fail Across Two Instances

A worthwhile test should demonstrate that two independent JVMs can enter locally **synchronized** code simultaneously.

### Test Design

1. Start two instances A and B.
2. Each instance runs the same service code using **synchronized**.
3. Both connect to the same database or Redis.
4. Initialize a resource with quantity 1.
5. Send two nearly simultaneous requests, one to A and one to B.
6. Use a test barrier so both requests read before writing.
7. Observe whether both pass the local lock check and both execute the business operation.
8. Replace the local lock with an atomic update or distributed coordination.
9. Re-run the test and verify only one request succeeds per the invariant.

Do not rely on fixed sleeps to assume two requests overlapped. Use latches, barriers, or test hooks at read and write points to control interleaving.

### Testing a Local Lock Within One JVM

A test with two threads in the same application context proves **synchronized** serializes those two threads. It does not prove the lock spans multiple JVMs.

Distinguish between:

- Unit test: verifies local locking inside one process.
- Integration test: verifies Redis/DB atomic operations or lock services.
- Multi-instance test: verifies requests across two JVMs honor the shared protocol.

### Testing Lease Expiration

If using distributed locks:

1. A acquires a lock with a short lease.
2. Pause A longer than the lease duration.
3. B acquires the lock after the lease expires.
4. Resume A.
5. Verify fencing/versioning at the datastore rejects A's stale write.
6. Verify A cannot release the lock owned by B.

This test catches bugs that ordinary acquire/release tests never expose.

## 17. Observing and Operating Distributed Locks

In production, monitor both lock health and business impact.

Useful metrics:

- Successful vs. failed lock acquisitions.
- Lock wait duration.
- Lock hold duration.
- Lease expiration count.
- Release owner-mismatch count.
- Optimistic locking conflict count.
- Conditional atomic updates matching zero rows.
- Retried or conflict-rejected request counts.
- Redelivered idempotent command counts.
- Redis/database latency and connection errors.

Logs should include:

- Masked or encoded resource key identifier.
- Request/command correlation ID.
- Node ID.
- Acquire/release result.
- Lock hold duration.
- Error category.

Never log Session IDs, access tokens, owner tokens, or credentials. If you need to correlate logs by session, use a protected internal reference or a hash governed by clear policy.

Alerts should focus on anomalies: locks held past thresholds, frequent lease expirations, sudden contention spikes, rising conflict rates, or elevated request retries.

## 18. Choosing a Mechanism by Problem

| Need | Usually Suitable Choice | Why |
|---|---|---|
| Protect a variable in a single JVM | **synchronized** or **ReentrantLock** | No cross-process coordination needed |
| Increment a counter in Redis | **INCR** or Lua script | Atomic operation in Redis |
| Deduct inventory in SQL | Conditional **UPDATE** or row lock | Database checks and updates in the same transaction |
| Edit low-contention records | Optimistic locking | Detects updates against stale versions |
| Edit high-contention records | Pessimistic row lock | Serializes operations inside a transaction |
| Single active task across workers | Distributed lock or queue ownership | Coordinates multiple processes |
| Prevent duplicate command processing | Idempotency key with unique constraint | Retries do not repeat side effects |
| Multi-step flow across systems | Saga/outbox and idempotent consumers | Cannot use a single JVM lock or single DB transaction |

No single locking mechanism fits every situation. Start from the business invariant: what must never happen? Then place atomicity or coordination where that invariant can actually be enforced.

## 19. Common Mistakes

**Using synchronized in a singleton service and assuming the whole cluster is locked.**  
A singleton is only singleton per application context/JVM. Each instance has its own bean and monitor.

**Using synchronized(session).**  
Requests may have different session wrappers or objects. Even with the same session ID, Java objects are not shared monitors across requests or JVMs.

**Enabling sticky sessions to fix a race condition.**  
Sticky sessions do not stop parallel requests on the same node and can fail over to another node.

**Assuming Redis/JDBC repositories automatically merge sessions.**  
Repositories share state but do not automatically fix lost updates or non-atomic business operations.

**Acquiring a lock with SET NX and releasing unconditionally with DEL.**  
A stale worker can delete a new worker's lock after lease expiration. Releases must verify the owner token.

**Using infinitely long leases.**  
A crashed worker could hold the lock forever. Use leases, timeouts, and recovery mechanisms.

**Using only owner tokens without accounting for stale workers.**  
Owner tokens protect releases; fencing tokens or version checks are what let the datastore reject stale writes.

**Holding a distributed lock while calling external APIs.**  
The lease can expire mid-wait, letting two workers proceed simultaneously. Keep critical sections short and use idempotency/outbox.

**Using a distributed lock for a simple SQL update.**  
A conditional update or row lock is often more direct and has fewer failure points.

**Failing to test across two JVMs.**  
A unit test with two threads in one process only proves local synchronization.

## 20. Design Checklist

Before implementing a synchronization mechanism, determine:

- How many instances and workers access the resource concurrently?
- Is the protected resource a session, account, cart, product, or command?
- Which business invariants must always hold?
- Can it be expressed as a single atomic update?
- Does the data live inside a single database transaction?
- Is optimistic locking enough when conflicts are rare?
- Are row locks needed when contention is high?
- Is a distributed lock truly necessary?
- How are leases, owner tokens, and fencing tokens managed?
- Can a stale worker still write after losing the lock?
- Is idempotency implemented for retries and message redeliveries?
- Could locks deadlock or cause starvation?
- Are timeouts, metrics, alerts, and two-instance tests in place?
- Do all nodes share the same lock protocol and repository configuration?

A sound design locks only the minimal resource that truly requires serialization and keeps locked sections as brief as possible.

## 21. Self-Check

1. Why does **synchronized** only protect threads within a single JVM?
2. Do two Spring instances running the same service class share a monitor?
3. What does Spring Session Redis/JDBC share, and what does it not share?
4. Why do sticky sessions not solve concurrent requests?
5. When is a local **ReentrantLock** still a valid choice?
6. Why is a conditional SQL update usually better than a distributed lock for inventory?
7. How does optimistic locking detect lost updates?
8. What scope must **SELECT ... FOR UPDATE** remain within?
9. Which properties does Redis **SET NX PX** provide for a leased lock?
10. Why can't a lock be released unconditionally with **DEL**?
11. How does an owner token differ from a fencing token?
12. Why might a stale worker keep writing after its lease expires?
13. When should you use an idempotency key instead of a lock?
14. How can a test prove local locks fail across two nodes?
15. Which metrics should be monitored in production?

### Suggested Answers

1. The monitor lives in a single JVM's memory and only coordinates threads referencing that monitor.
2. No. Each application context/JVM has its own bean instance and monitor.
3. It shares session data in the repository; it does not share heaps, Java objects, threads, or monitors.
4. Because the same node can still serve concurrent requests and affinity is not a locking protocol.
5. When the resource exists solely within a single JVM, such as a local cache or local data structure.
6. Because the database executes the condition check and update atomically directly on the authoritative record.
7. Updates succeed only if the version still matches the read version; otherwise the request detects a conflict.
8. Within the same transaction holding the row lock from read through update and commit/rollback.
9. Acquires only if the key does not exist and expires automatically after the lease; the owner token identifies the lock holding.
10. Because an old owner could delete the new owner's key after the lease was reissued.
11. An owner token identifies who currently holds the lock; a fencing token increments monotonically so the datastore can reject stale operations.
12. A JVM may pause, lose network connectivity, or exceed the lease; once resumed, its code still continues executing.
13. When the same command may be re-sent due to retries yet should produce only a single business effect.
14. Run two JVMs, send concurrent requests targeting the same resource to both nodes, control interleaving, and compare against atomic/distributed coordination.
15. Acquire success/failure counts, wait/hold durations, lease expirations, release mismatches, optimistic conflicts, retry rates, and backend latencies.

## Conclusion

Java locks like **synchronized** and **ReentrantLock** only coordinate threads within the same JVM. When Spring Session runs across multiple instances, each node has its own heap and lock objects. Redis/JDBC enables sharing session data, but it does not make read-modify-write sequences atomic or create a shared monitor.

Place synchronization at the authoritative data layer: use atomic operations or transactions where possible, optimistic/pessimistic locking for database records, and distributed locks only when multiple processes genuinely need coordination. With distributed locks, include leases, owner tokens, verified releases, fencing/versioning against stale workers, and idempotency for retries. Test across at least two JVMs sharing the same repository to prove business invariants hold regardless of which node receives requests.
