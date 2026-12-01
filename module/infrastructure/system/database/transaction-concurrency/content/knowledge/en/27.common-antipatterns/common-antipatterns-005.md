# Using In-Memory Application Locks to Protect Multiple Processes or Servers

## In-memory locks only coordinate threads within a single process

In Java, `synchronized`, `ReentrantLock`, `ReadWriteLock`, and primitives in `java.util.concurrent` help multiple threads coordinate access to shared data. They are very useful within a single JVM, but their protection scope is confined to the memory of the running process.

If an application is deployed across multiple JVMs, containers, or servers, each instance has its own heap and its own lock objects. Two instances can create two distinct locks even when using the same lock name. Therefore, an in-memory lock on instance A does not prevent instance B from running the same code.

This is a common design flaw when an application initially runs as a single instance and is later scaled horizontally. The code may work locally and pass single-JVM unit tests, yet lose mutual exclusion when multiple replicas exist.

**A lock only protects execution paths that reference the exact same synchronization mechanism.** For Java heap locks, that generally means threads within the same JVM sharing the same lock object.

## What scope do `synchronized` and `ReentrantLock` operate in?

Every Java object has its own monitor. When a thread enters a `synchronized` block on an object, other threads attempting to enter a block synchronized on that same object must wait for the monitor to be released.

```java
public class InventoryService {
    private final Object lock = new Object();
    private int quantity = 10;

    public boolean reserveOne() {
        synchronized (lock) {
            if (quantity <= 0) {
                return false;
            }

            quantity--;
            return true;
        }
    }
}
```

If all threads call the same `InventoryService` instance, the `lock` monitor protects reading and decrementing `quantity`. However, if two applications instantiate two `InventoryService` objects in two JVMs, they have two separate `lock` objects and two separate heaps.

`ReentrantLock` also has process-local scope:

```java
public class InventoryService {
    private final ReentrantLock lock = new ReentrantLock();
    private int quantity = 10;

    public boolean reserveOne() {
        lock.lock();
        try {
            if (quantity <= 0) {
                return false;
            }

            quantity--;
            return true;
        } finally {
            lock.unlock();
        }
    }
}
```

`ReentrantLock` offers features like `tryLock`, timeouts, interruptible acquisition, and configurable fairness. These features do not extend the lock's scope to another JVM. Two service instances still cannot see each other's locks.

### `static` does not turn a lock into a distributed lock

Another mistake is using `static` and thinking every instance shares the same lock:

```java
public class InventoryService {
    private static final Object LOCK = new Object();

    public void update() {
        synchronized (LOCK) {
            // Critical section.
        }
    }
}
```

`static` makes a field shared across objects of the same class within the same class loader/JVM. Each JVM still loads the class and keeps its own static field in its own memory. Two containers do not share a static object merely because they run the same artifact.

`static synchronized` likewise locks only the monitor of the `Class` object inside the current JVM. It does not create a cluster-wide lock.

## Race conditions when scaling from one instance to multiple instances

Suppose an application has an endpoint that issues promo codes. In a single instance, the code uses `synchronized` to check and increment a counter:

```java
public class CouponService {
    private final Object lock = new Object();
    private int issued = 0;
    private static final int LIMIT = 100;

    public boolean issueCoupon() {
        synchronized (lock) {
            if (issued >= LIMIT) {
                return false;
            }

            issued++;
            return true;
        }
    }
}
```

In a single JVM with one service instance, threads contend on the monitor so the counter stays within the limit. However, if a load balancer routes requests to two servers:

```text
             Load balancer
              /         \
             /           \
       Instance A      Instance B
       JVM A            JVM B
       issued = 99      issued = 99
       lock A           lock B
```

The two instances do not share `issued` or `lock`. Both A and B can read `99`, both issue a coupon, and both increment their local counter to `100`. The system has issued 101 coupons in total even though neither JVM individually exceeded `LIMIT`.

Even if the counter is stored in a database, locking a local variable around `SELECT`/`UPDATE` still fails to protect two instances. Each instance has its own monitor, so both can read the same value and write concurrently.

### Simulating an execution schedule across two JVMs

| Step | Instance A | Instance B |
| --- | --- | --- |
| 1 | Acquire `lockA` | Acquire `lockB` |
| 2 | Read issued coupon count = 99 | Read issued coupon count = 99 |
| 3 | Check `99 < 100`, valid | Check `99 < 100`, valid |
| 4 | Issue coupon A | Issue coupon B |
| 5 | Persist coupon A | Persist coupon B |
| 6 | Release `lockA` | Release `lockB` |

No step forces A to wait for B. The two locks belong to two independent JVMs, so both critical sections execute concurrently.

## Why aren't sticky sessions a reliable locking solution?

Sticky sessions (session affinity) tell the load balancer to try routing requests from a given user to the same instance. This can reduce the chance of the same user's requests hitting multiple instances, but it does not create a distributed lock:

- Two different users can still modify the same resource concurrently.
- A background job or message consumer may run on another instance.
- Retries after failover can land on a different instance.
- Autoscaling, rolling deployments, and health checks can change routing.
- A single instance can process multiple concurrent requests for the same session.

Do not use sticky sessions to protect data invariants. If business logic requires that only one operation may modify a resource at a time, coordination must live somewhere observable by all instances—typically the database or a shared coordination service.

## In-memory locks still have valid use cases

A process-local lock is not an antipattern in itself. It is appropriate when the protected resource exists only inside one JVM, or when the goal is purely internal optimization rather than enforcing a system-wide invariant.

Valid use cases include:

- protecting a local cache not shared across instances;
- preventing two threads in the same JVM from initializing a singleton or local resource simultaneously;
- coordinating access to an in-heap data structure;
- bounding concurrent tasks within a single process using a `Semaphore`;
- reducing duplicate work within one instance as an optimization, while the database still enforces final constraints.

For example, a local cache can use `ConcurrentHashMap.computeIfAbsent` to prevent multiple threads from loading the same value within one JVM:

```java
private final ConcurrentHashMap<String, Product> cache =
        new ConcurrentHashMap<>();

public Product getProduct(String id) {
    return cache.computeIfAbsent(id, productRepository::loadById);
}
```

This reduces duplicate loads within the same instance. With 5 instances, each instance still has its own cache and may load the product once. If data must remain consistent across instances, add cache invalidation or an appropriate shared mechanism.

### Using striped locks to limit lock object count

If per-key locking is needed within a single JVM, use a fixed set of locks (striped locks) instead of allocating a lock object for every key:

```java
public final class StripedLock {
    private final ReentrantLock[] locks;

    public StripedLock(int stripes) {
        if (stripes <= 0) {
            throw new IllegalArgumentException("stripes must be positive");
        }

        this.locks = IntStream.range(0, stripes)
                .mapToObj(index -> new ReentrantLock())
                .toArray(ReentrantLock[]::new);
    }

    public ReentrantLock forKey(String key) {
        int index = Math.floorMod(key.hashCode(), locks.length);
        return locks[index];
    }
}
```

Different keys may map to the same stripe and wait on each other, but the number of lock objects is bounded. This is still a local lock within one JVM. It does not protect data when other instances exist.

### Be careful with per-key lock registries

A common pattern looks like:

```java
private final ConcurrentHashMap<String, ReentrantLock> locks =
        new ConcurrentHashMap<>();

public void process(String key) {
    ReentrantLock lock = locks.computeIfAbsent(key, ignored -> new ReentrantLock());
    lock.lock();
    try {
        doWork(key);
    } finally {
        lock.unlock();
    }
}
```

This avoids creating two locks for the same key inside one map, but the map can grow unbounded if the key space is large. Removing the lock immediately after `unlock()` can also introduce a race: another thread may have already obtained a reference to the old lock while a new thread creates a new lock after the map entry is removed; the two threads then lock different objects.

If per-key locking within one JVM is needed, use striped locks or a lock library with clear lifecycle management. Either way, do not mistake it for a distributed lock.

## Protecting invariants where data is stored

If the goal is preventing business data corruption when multiple processes write concurrently, the database is usually the right place to enforce invariants. Every instance writing to the same database can be coordinated via transactions, unique constraints, row locks, or optimistic locking.

The key point is that the mechanism must sit at the data-write boundary. A `synchronized` block around a service method fails to protect against:

- multiple application instances;
- batch jobs or workers writing directly;
- operational scripts or admins modifying data;
- another service sharing the same database;
- retries after an old instance crashes.

### Unique constraints for non-duplication rules

If business rules require each user to have at most one coupon per campaign, let the database enforce it:

```sql
CREATE TABLE issued_coupons (
    id           BIGINT PRIMARY KEY,
    campaign_id  BIGINT NOT NULL,
    user_id      BIGINT NOT NULL,
    issued_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_coupon_campaign_user
        UNIQUE (campaign_id, user_id)
);
```

Two instances can attempt `INSERT` at the same time, but the unique constraint permits only one row with the same `(campaign_id, user_id)`. The losing instance receives a duplicate-key/conflict error and handles it as the coupon having already been issued.

This is a strong choice whenever the rule can be expressed as uniqueness. You do not need a distributed lock to protect an invariant that a unique index can enforce directly.

### Atomic UPDATE with conditions

If the limit is the total number of coupons, a conditional update statement can be used:

```sql
UPDATE campaigns
SET issued_count = issued_count + 1
WHERE id = :campaign_id
  AND issued_count < coupon_limit;
```

Check the affected row count:

- `1`: a coupon slot was reserved.
- `0`: the campaign does not exist or has reached its limit; the application determines the appropriate branch.

Checking and incrementing the counter occur in the same database statement. Competing transactions are serialized by the database on the campaign row. If you subsequently need to insert the coupon row, create the coupon and increment the counter in the same transaction; if inserting the coupon fails, roll back the counter update as well.

### SELECT ... FOR UPDATE to serialize by row

If the business decision requires reading multiple columns before writing, lock the row inside a transaction:

```sql
START TRANSACTION;

SELECT issued_count, coupon_limit
FROM campaigns
WHERE id = :campaign_id
FOR UPDATE;

-- Application checks issued_count < coupon_limit.

UPDATE campaigns
SET issued_count = issued_count + 1
WHERE id = :campaign_id;

INSERT INTO issued_coupons(campaign_id, user_id)
VALUES (:campaign_id, :user_id);

COMMIT;
```

Other transactions trying to lock this campaign row must wait. All checks, counter increments, and coupon insertions must reside in the same transaction. In production, handle the out-of-quota and duplicate-user branches while keeping the transaction short.

### Optimistic locking via version

When contention is rare, a version column can be used:

```sql
UPDATE campaigns
SET issued_count = :new_count,
    version = version + 1
WHERE id = :campaign_id
  AND version = :version_read
  AND issued_count < coupon_limit;
```

If zero rows are updated, either the data changed or quota is exhausted. The application re-reads and decides whether to retry or return an out-of-quota result. Optimistic locking avoids holding a local lock across the entire operation; the database detects concurrent updates via the version column.

## When is a distributed lock needed?

Some tasks cannot be protected solely by a unique constraint or a simple update statement. Examples:

- only one worker may run a long aggregation task for a tenant at a time;
- only one instance may execute a leader task such as schedule coordination or partition assignment;
- a workflow requires exclusivity across multiple systems while processing;
- preventing two jobs from performing an operation that cannot be expressed as a short database transaction.

In those cases, distributed coordination or a distributed lock may be needed. A distributed lock shares lock state via a system accessible to all processes, such as a database, Redis, or a dedicated coordination service.

Distributed locks are more complex than `ReentrantLock` because networks can partition, nodes can crash, leases can expire, and clients may not know whether an acquire/release succeeded. They require clear protocols for ownership, expiration, renewal, and handling stale owners.

## Locks in the database

If business data already lives in the database, using the database itself as the coordinator is often the simplest option.

### A lock row per resource key

You can create a lock table:

```sql
CREATE TABLE resource_locks (
    resource_key VARCHAR(200) PRIMARY KEY,
    owner_id     VARCHAR(100) NOT NULL,
    acquired_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

The application attempts to insert a row for the resource. The primary key guarantees only one owner can create a row with the same `resource_key`:

```sql
INSERT INTO resource_locks(resource_key, owner_id)
VALUES (:resource_key, :owner_id);
```

If the insert succeeds, the transaction has acquired the lock by application convention. On duplicate key, the resource is currently held. When finished, the owner deletes only its own row:

```sql
DELETE FROM resource_locks
WHERE resource_key = :resource_key
  AND owner_id = :owner_id;
```

This pattern must handle owner crashes. If a process dies before deleting, the lock row can remain forever. You can add a lease/expiry, but then you must safely handle cases where the lease expires while the old owner is still running. Never run `DELETE WHERE resource_key = ?` without checking owner, because an old process could delete a lock acquired by a new process.

### Transaction row lock

Another approach is holding a row lock via a transaction:

```sql
BEGIN;

SELECT id
FROM scheduled_jobs
WHERE id = :job_id
FOR UPDATE;

-- Perform short updates in the database.
UPDATE scheduled_jobs
SET status = 'RUNNING'
WHERE id = :job_id;

COMMIT;
```

Other instances using the same database will contend on the same row lock. When the transaction commits or rolls back, the lock is released. This works well when the critical section consists primarily of short database operations.

Do not hold row locks while making HTTP calls or running long tasks. For long-running work, claim with a lease and durable state, process outside a short transaction, and update the result while checking ownership/version.

### Advisory locks

Some databases offer advisory locks, allowing applications to lock by a logical key instead of locking a specific business row. For example, PostgreSQL provides session- or transaction-scoped advisory locks:

```sql
-- Transaction-scoped advisory lock.
SELECT pg_advisory_xact_lock(42, 1001);

-- Perform the coordinated work.

COMMIT;
```

Transaction-scoped locks are released when the transaction ends. PostgreSQL also provides `pg_try_advisory_xact_lock` functions for non-blocking attempts. MySQL offers `GET_LOCK()`/`RELEASE_LOCK()` with session-level semantics. Advisory locks are engine-specific features; understand the session/transaction scope and lifecycle of each engine.

Advisory locks do not replace unique constraints or data validation. If a writer does not follow the advisory-lock convention, it can still modify the data. Use database constraints to protect critical data invariants.

## Distributed locks with Redis and leases

Redis is often used to provide shared locks across multiple instances. A basic acquire operation sets a key only if it does not exist and attaches an expiration:

```text
SET lock:campaign:42 <random-token> NX PX 10000
```

- `NX` sets the key only if it does not already exist.
- `PX 10000` sets a 10,000 ms TTL.
- `<random-token>` is a unique random token for this owner's acquisition.

If Redis confirms success, the client holds a lease for the TTL duration. If the key already exists, the client fails to acquire the lock and can wait, retry, or skip work per policy.

`SET NX PX` is a basic lease-acquisition pattern, not proof that every Redis replication/failover topology provides strictly linearizable locking. If a primary acknowledges writing the lock but that write has not replicated before the primary fails, a new primary may not see the key and may grant the lock to another client. For operations where errors carry serious consequences, define the coordinator's failure model and protect the target resource with fencing tokens or database constraints. Do not infer from a single `OK` response to `SET` that the entire system has only one owner under every failure mode.

### Why is a token needed on release?

Never release unconditionally with `DEL lock:key`. Suppose:

1. Client A acquires the lock with token A and begins processing.
2. A's lease expires due to slow processing or A pausing.
3. Client B acquires a new lock with token B.
4. A resumes and executes `DEL lock:key`.

If A deletes the key unconditionally, it deletes B's lock. Therefore, release must check whether the current token matches the owner's token before deleting, inside an atomic Redis operation:

```lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
else
    return 0
end
```

The script checks and deletes in one atomic operation. The token prevents an old owner from deleting a new lease.

### Lease expiration does not stop the old owner

TTL prevents a lock from existing forever when a process crashes, but it creates an important scenario: the lease can expire while the old client is still doing work.

```text
Time       -------------------------------------------->

Client A:  acquire A ======== pause / slow work ======= write data
Redis:     owner A --------- TTL expires ----- owner B --------
Client B:                         acquire B ===== work =====
```

After B acquires the lease, A can wake up and continue. Redis transferred ownership, but it cannot stop A's code or recall an SQL statement A is about to send to the database. If both A and B write data, a bare distributed lock can still allow stale operations to land late.

Thus, a lease-based distributed lock alone does not guarantee safety for every protected resource. The target resource needs a way to reject stale owners or stale operations.

## Fencing tokens: preventing an old owner from writing after a new owner

A fencing token is a monotonically increasing sequence number issued each time ownership is acquired. The protected resource records the latest accepted token and rejects operations carrying an older token. Rules for multiple operations under the same token must be defined by protocol; fencing tokens prevent an old owner from writing after a new owner, while idempotency/versioning handles replaying the same operation.

Example:

```text
Client A acquires lease, fencing token = 41
Client A pauses and lease expires
Client B acquires lease, fencing token = 42
Client B writes data with token 42 -> accepted
Client A wakes up, writes data with token 41 -> rejected
```

The target resource must validate the token, for example:

```sql
UPDATE protected_resource
SET payload = :payload,
    last_fencing_token = :token
WHERE id = :resource_id
  AND last_fencing_token <= :token;
```

The application checks that exactly one row was updated. If the token is older than the accepted token, the statement affects zero rows. Using `<=` allows the current owner to reuse the same token across multiple consecutive writes, while smaller tokens are rejected. If each token is permitted only a single write, add an operation identifier or suitable version condition to prevent duplicates.

Tokens must be issued monotonically by a reliable coordinator. A random token only identifies the owner; it cannot replace a fencing token because it encodes no older/newer ordering.

If the target system is a third-party API that does not support fencing or idempotency, the application cannot force the provider to reject an old owner's request. In that case, rely on the provider's idempotency/reference mechanism, status queries, or reconciliation workflows.

## Distinguishing locks, leases, idempotency, and uniqueness

These mechanisms solve different questions:

| Mechanism | Question solved | Example |
| --- | --- | --- |
| In-memory lock | May threads in the same JVM enter a critical section simultaneously? | `synchronized`, `ReentrantLock`. |
| Distributed lock | Which instance currently holds processing rights for a resource according to a shared coordinator? | Redis lease, database advisory lock. |
| Lease | Until when is ownership valid? | Redis key with TTL, database `locked_until`. |
| Fencing token | How do we reject operations from a stale owner? | Monotonic sequence checked at the target resource. |
| Idempotency key | Will retrying the same intent produce duplicate effects? | Payment API receiving the same key and replaying the result. |
| Unique constraint | Do two records violate a uniqueness rule? | `UNIQUE (campaign_id, user_id)`. |

A system may need multiple layers. For example, a Redis lease reduces the likelihood of two workers processing the same job; a fencing token stops a stale worker from writing results after lease expiry; a unique constraint prevents duplicate data; an idempotency key protects provider calls during retries.

Do not use a distributed lock to replace a simple constraint. If you just need "one coupon per user," a unique constraint is usually more direct and reliable. If you need only one worker running a long task, a lease can help, provided ownership and recovery are clearly defined.

## Common mistakes when implementing distributed locks

| Practice | Risk | Remedy |
| --- | --- | --- |
| Using `synchronized` thinking it locks all replicas | Each JVM has its own monitor. | Use a database/shared coordinator or enforce invariants with constraints. |
| Using `static` to make a lock global | Static fields are shared only within the corresponding JVM/class loader. | Place coordination in a shared system. |
| Relying on sticky sessions | Different requests, workers, or failovers can still run in parallel. | Design locks where all writers observe them. |
| Redis `SET NX` without TTL | Process crashes can leave locks held indefinitely. | Use leases with TTL and renewal/recovery processes. |
| Releasing with `DEL` without checking owner | An old owner can delete a new owner's lock. | Use tokens and an atomic compare-and-delete script. |
| TTL too short | Lease expires while the owner is still working. | Measure processing time, renew under control, and use fencing tokens. |
| TTL too long | Slow crash recovery and prolonged work blocking. | Choose lease duration per SLA and takeover mechanism. |
| Thinking lease expiry stops the old process | The old owner can still run and send write commands. | Protect target resources with fencing tokens/versions. |
| Holding a distributed lock across multi-service calls without recovery | Network failures leave unclear results; leases can expire mid-workflow. | Use durable workflows, idempotency, and reconciliation. |
| Locking a resource with an unnormalized key name | Two instances can generate different keys for the same logical resource. | Normalize namespace, tenant, and resource ID. |
| Using a lock as the sole layer protecting data | Writers that skip locking can still violate invariants. | Keep unique constraints, transactions, or version checks in the database. |

## Careful key and ownership design

A distributed lock is only useful if every client builds the exact same key for the same resource. Keys should include namespace and business scope:

```text
lock:<environment>:<tenant-id>:<resource-type>:<resource-id>
```

Example:

```text
lock:prod:tenant-17:campaign:42
```

Avoid building keys from display names or mutable strings. Standardize casing, whitespace, encoding, and tenant scope. If two instances derive different keys for the same resource, they will not contend on the same lock.

Owner tokens should be random enough not to collide across acquisitions. Do not use hostnames or pod names as unique tokens because pods can restart and names can be reused. A token only identifies a specific acquisition; it does not by itself protect target resources from stale writes.

## Processing long jobs with leases

For long-running work, a common pattern is storing leases in the database:

```sql
CREATE TABLE jobs (
    id                 BIGINT PRIMARY KEY,
    status             VARCHAR(20) NOT NULL,
    owner_id           VARCHAR(100),
    locked_until       TIMESTAMP,
    fencing_token      BIGINT NOT NULL DEFAULT 0,
    attempt_count      INTEGER NOT NULL DEFAULT 0
);
```

A worker claims a job using a conditional update. Exact syntax depends on the database; the idea is that only the first worker updates a job that is `READY` or whose lease has expired:

```sql
UPDATE jobs
SET status = 'RUNNING',
    owner_id = :owner_id,
    locked_until = :lease_until,
    fencing_token = fencing_token + 1,
    attempt_count = attempt_count + 1
WHERE id = :job_id
  AND (
      status = 'READY'
      OR (status = 'RUNNING' AND locked_until < CURRENT_TIMESTAMP)
  );
```

The worker checks the affected row count. If `1`, it reads the new `fencing_token` and starts processing. If `0`, another worker owns the job or the job is already complete.

Upon completion, the worker updates the result conditioned on owner and token still matching:

```sql
UPDATE jobs
SET status = 'COMPLETED',
    locked_until = NULL
WHERE id = :job_id
  AND owner_id = :owner_id
  AND fencing_token = :fencing_token;
```

If the old worker lost its lease and a new worker claimed the job, the token has incremented. The old worker's update no longer matches and cannot overwrite the new worker's state.

This example illustrates a durable database lease. You must add transactions, indexes for claim conditions, clock handling based on database time, and heartbeat/renewal rules. Do not rely on each JVM's local clock to compare leases if machines can suffer clock skew; use the coordinator/database clock whenever possible.

## Choosing a mechanism by problem

| Problem | Commonly suitable mechanism | Reason |
| --- | --- | --- |
| Protecting a `HashMap` inside one JVM | `synchronized`, `ReentrantLock`, concurrent collections | Data lives in a single process's heap. |
| Preventing two requests from creating the same business record | Unique constraint | The database stores the data and can directly enforce uniqueness. |
| Conditionally deducting inventory or incrementing a counter | Atomic `UPDATE` or row lock | Checks and writes are coordinated by the database. |
| Multiple workers claiming short jobs | `SELECT ... FOR UPDATE SKIP LOCKED` or atomic claim | The database selects a worker and records state inside a transaction. |
| Only one worker running a long task per resource | Lease + owner token + fencing/version | Allows crash takeover and blocks stale owners from writing. |
| Leader election or cluster-wide coordination | Distributed coordination service or advisory lock | Requires a shared coordinator and failover rules. |
| Retrying payment/email/API calls | Idempotency key and result persistence | Locks do not solve timeouts after a provider has already processed a request. |

Before adding a distributed lock, ask whether the operation can be expressed as a database transaction, unique constraint, or atomic update. Those mechanisms have fewer moving parts and protect data right where it lives.

## Testing to catch mis-scoped local locks

A unit test running multiple threads on the same object only proves a lock works inside one JVM. It does not prove the lock coordinates multiple instances.

To reproduce a scale-out bug:

1. Launch two independent application contexts or two separate JVMs.
2. Send concurrent requests to both instances for the same resource ID.
3. Synchronize the requests at a deterministic point using test hooks/barriers or a controlled load generator.
4. Check invariants in the database after both requests complete.
5. Repeat with instance restarts or failovers if the design involves leases/owners.

For example, if a service uses `synchronized` to guard a coupon limit, the test should verify total coupons in the database do not exceed quota when two instances issue concurrently. A single-JVM test cannot catch this bug because both requests in that test share the same monitor.

When testing Redis leases, simulate owner A pausing longer than TTL, owner B acquiring a new lease, and A resuming. Verify the target resource rejects A's operation via its fencing token. Merely checking that Redis holds one key at a time is insufficient to prove business data is protected.

## Practice exercise

A Java service issues voucher codes with a limit of 500 vouchers per campaign. Initially the service ran as a single instance and used `synchronized` around reading the counter and creating the voucher. After deploying to Kubernetes, the system runs 6 pods and occasionally issues beyond the limit.

Analyze:

1. Why do `synchronized` and `static synchronized` fail to stop six pods from issuing simultaneously?
2. Why don't sticky sessions protect the campaign limit?
3. If each user should receive at most one voucher per campaign, what constraint should be added?
4. If the total number of vouchers must not exceed 500, write a conditional `UPDATE` and explain how to check the affected row count.
5. When is `SELECT ... FOR UPDATE` more suitable than an atomic update?
6. If voucher issuance is long-running and requires a single worker per campaign, how do leases and fencing tokens help?
7. Why does a Redis lock still require idempotency or a unique constraint where vouchers are stored?

A sound design can use `UNIQUE (campaign_id, user_id)` to prevent duplicate issuance to the same user, combined with an atomic `UPDATE campaigns SET issued_count = issued_count + 1 WHERE id = ? AND issued_count < coupon_limit` inside the voucher-creation transaction. If two instances attempt concurrently, the database permits updates only while quota remains. A distributed lock is needed only if a long-running workflow must be coordinated by one worker; in that case, leases, ownership tokens, fencing/versioning, and recovery mechanisms are required. Database constraints remain the final layer of protection for voucher data.
