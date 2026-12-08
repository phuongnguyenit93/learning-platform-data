# LMOVE and BLMOVE for Moving Elements Between Redis Lists

> **Chapter:** List  
> **Scope:** Redis List, `LMOVE` and `BLMOVE` commands on Redis Open Source; list head/tail directions, atomic element transfer, blocking operations, processing queue pattern, Redis Cluster, and Java Jedis.

An application using Redis can push jobs into a List for workers to pull and process. If workers only use `LPOP` or `RPOP`, the popped element immediately disappears from the queue. A worker failure right afterward can leave the job nowhere to be found. Redis provides `LMOVE` and `BLMOVE` to **pop an element from the head/tail of a source List and push it to the head/tail of a destination List in a single command**. By designating the destination List as a processing list, the application can track jobs that were claimed but not yet acknowledged as complete.

Both commands share the same move logic; the key difference occurs when the source List is empty: `LMOVE` returns immediately, whereas `BLMOVE` can **wait** until an element arrives or the timeout expires. Understanding this helps design workers with minimal polling and reduces the risk of losing work between popping and recording it in a processing list.

This lesson focuses on **List mechanics and job lifecycle**, within the scope of learning Redis as a key-value system covering String, Hash, Set, Sorted Set, Streams, TTL, replication, clustering, and Java clients. Systems needing full message acknowledgements, retries, and consumer groups can consider Redis Streams after understanding the limits of the List pattern.

After this lesson, you will be able to:

- Read `LMOVE` and `BLMOVE` syntax accurately along with the four `LEFT`/`RIGHT` combinations.
- Predict element ordering in both the source List and the destination List.
- Explain conditions for returning an element, `nil`, timeouts, and blocking behavior.
- Distinguish the atomicity of a single move from guaranteeing successful job processing.
- Build the ready → processing → acknowledge pattern and outline stuck-job recovery.
- Choose dedicated connections for blocking commands, design for Redis Cluster, and monitor latency.
- Practice using `redis-cli` and integrate with Java Jedis.

## 1. Redis List and the Two Ends of a List

A Redis List is an **ordered** sequence of elements, where each element is a byte string. The two ends of the list are typically called:

- **LEFT / head:** the start of the list, near index `0` when using `LRANGE`.
- **RIGHT / tail:** the end of the list, near index `-1` when using `LRANGE`.

Example:

```redis
RPUSH lab:list:006:demo A B C
LRANGE lab:list:006:demo 0 -1
```

`LRANGE` output:

```text
[A, B, C]
 LEFT   RIGHT
```

Some key commands:

| Command | Effect | Example |
| --- | --- | --- |
| `LPUSH key value` | Push to head of List | `LPUSH list X` |
| `RPUSH key value` | Push to tail of List | `RPUSH list X` |
| `LPOP key` | Pop and remove one element from head | `LPOP list` |
| `RPOP key` | Pop and remove one element from tail | `RPOP list` |
| `LLEN key` | Get List length | `LLEN list` |
| `LRANGE key start stop` | Read a slice of elements | `LRANGE list 0 9` |
| `LMOVE src dst side side` | Move one element between Lists | `LMOVE src dst RIGHT LEFT` |
| `BLMOVE src dst side side timeout` | Move element, waiting if source empty | `BLMOVE src dst RIGHT LEFT 5` |

A Redis key has **only one data type at a time**. `LMOVE`/`BLMOVE` require any existing source and destination keys to be of type **List**; they cannot move members directly between Sets or Sorted Sets.

## 2. LMOVE: Syntax and Semantics

`LMOVE` was introduced in Redis 6.2.

```redis
LMOVE source destination LEFT|RIGHT LEFT|RIGHT
```

The command's four arguments are:

1. `source`: key name of the source List.
2. `destination`: key name of the destination List.
3. First `LEFT` or `RIGHT`: **end to pop from in source**.
4. Second `LEFT` or `RIGHT`: **end to push into in destination**.

The command **removes one element from source, inserts that same element into destination, and returns the moved element**. This is a single Redis operation. If source is empty or does not exist, `LMOVE` returns `nil` without moving anything.

### 2.1. Four direction combinations

Assume before each example, the two Lists are initialized independently:

```text
source:      [A, B, C]
destination: [X, Y]
              LEFT → RIGHT
```

| Command | Moved element | Source after | Destination after |
| --- | --- | --- | --- |
| `LMOVE source destination LEFT LEFT` | A | [B, C] | [A, X, Y] |
| `LMOVE source destination LEFT RIGHT` | A | [B, C] | [X, Y, A] |
| `LMOVE source destination RIGHT LEFT` | C | [A, B] | [C, X, Y] |
| `LMOVE source destination RIGHT RIGHT` | C | [A, B] | [X, Y, C] |

**Read left to right:** the first direction says where to pop from, and the second says where to insert. `LMOVE source destination RIGHT LEFT` is widely used in queue patterns: take the oldest job from the tail of the ready queue and push it to the head of the processing queue, provided producers add items with `LPUSH`.

Runnable example:

```redis
RPUSH lab:list:006:src A B C
RPUSH lab:list:006:dst X Y
LMOVE lab:list:006:src lab:list:006:dst RIGHT LEFT
LRANGE lab:list:006:src 0 -1
LRANGE lab:list:006:dst 0 -1
```

The moved result is `C`. Source becomes `[A, B]`, and destination becomes `[C, X, Y]`. Note that in this example the producer used `RPUSH` to populate sample data; which element is "oldest" depends on the producer's insertion direction, not the List's name.

### 2.2. Source and destination can be the same key

`LMOVE` allows `source` and `destination` to be the same key. The command then acts as a **list rotation**:

```redis
RPUSH lab:list:006:rotate A B C
LMOVE lab:list:006:rotate lab:list:006:rotate RIGHT LEFT
LRANGE lab:list:006:rotate 0 -1
```

Result:

```text
Returned value: C
List after: [C, A, B]
```

`RIGHT LEFT` rotates the last element to the front; `LEFT RIGHT` rotates the first element to the back. `LEFT LEFT` and `RIGHT RIGHT` effectively preserve the same element order while still touching the List. Rotation can serve round-robin algorithms, but for state-tracked work queues you must use **two distinct keys** to separate ready and processing.

### 2.3. Missing keys, wrong types, and empty Lists

| State before command | Expected result |
| --- | --- |
| Source key does not exist | `nil`; nothing moved |
| Source key exists but logically empty | `nil`; Redis normally deletes List keys when the last element is removed |
| Source has elements, destination missing | Creates destination List and inserts element |
| Source has elements, destination is a List | Inserts element at chosen end of destination |
| Source or destination exists and is not a List | `WRONGTYPE` error when command interacts with the mismatched type |

If the operation empties source, Redis does not keep an empty List as a normal existing key; the source key disappears. Seeing `EXISTS source = 0` afterward does not mean the worker deleted other business data.

## 3. Atomicity of LMOVE: What Is Guaranteed?

Compare two ways to move a job ID.

**Two-command approach:**

```text
RPOP ready                  -> job:101
LPUSH processing job:101    -> OK
```

If the worker is interrupted between the two commands, the element has left `ready` but has not appeared in `processing`. A recovery process inspecting only those two Lists cannot find that ID.

**Single-command approach:**

```redis
LMOVE ready processing RIGHT LEFT
```

Redis pops from source and inserts into destination in **one atomic command** on a single node. Other clients cannot observe an intermediate state of "popped from ready but not yet added to processing" from this command.

```mermaid
sequenceDiagram
    participant Worker as Worker
    participant Redis as Redis
    Worker->>Redis: LMOVE ready processing RIGHT LEFT
    Note over Redis: Pop from source and push to destination in one command
    Redis-->>Worker: job:101
    Worker->>Worker: Process job:101
```

Scope of guarantees:

- **Yes:** the move inside Redis is atomic; only one element is moved per successful call.
- **Not automatically provided:** Java job completion confirmation, transactions with PostgreSQL/HTTP/Kafka, exactly-once retries, or durable processing history across all failures.
- **Not automatically provided:** guarantees that data is durably synced to disk or replicas the moment the server replies; that depends on persistence/replication.

Thus `LMOVE` eliminates the **job-loss window between pop and push**, without turning itself into a full-featured queue system.

## 4. BLMOVE: Waiting When Source Has No Elements

`BLMOVE` is also available since Redis 6.2.

```redis
BLMOVE source destination LEFT|RIGHT LEFT|RIGHT timeout
```

Arguments match `LMOVE`, adding `timeout` at the end in **seconds**:

- Source has elements: immediately moves one element in the specified directions and returns it.
- Source is empty: Redis holds the request in a **blocking** state, waiting for a new element or timeout expiration.
- Timeout expires with no element to move: returns `nil`.
- `timeout = 0`: can wait **indefinitely** until data arrives or the connection drops.
- Modern Redis supports non-integer timeouts, e.g., `0.5` seconds; verify Redis/client versions before using.

Example waiting up to 5 seconds:

```redis
BLMOVE lab:list:006:ready lab:list:006:processing RIGHT LEFT 5
```

If ready is empty, the command waits. From another terminal, send:

```redis
LPUSH lab:list:006:ready job:101
```

When Redis processes the push, the waiting worker wakes up and receives `job:101`. The element is moved to processing within the same blocking command that just completed.

### 4.1. Blocking avoids continuous polling

Without `BLMOVE`, an application might loop:

```text
while running:
    id = LMOVE ready processing RIGHT LEFT
    if id == nil:
        sleep(100 ms)
```

This approach trades off job pickup latency against wasteful command calls. With `BLMOVE`:

```text
while running:
    id = BLMOVE ready processing RIGHT LEFT 5
    if id == nil:
        continue / check stop flag
    process(id)
```

Workers do not need to send dozens of commands per second just to check whether the List is still empty. When a job arrives, Redis responds promptly without waiting the full 5 seconds.

### 4.2. Do not confuse element wait timeout with connection timeout

A service has multiple timing layers:

| Timeout type | What does it control? |
| --- | --- |
| `BLMOVE ... 5` | Redis waits up to about 5 seconds for an element |
| Java connect timeout | Limit on TCP/TLS connection establishment |
| Java socket/command read timeout | Limit on how long Java waits for a reply |
| Job processing deadline | Limit on business processing time after claiming a job |
| Custom lease/visibility timeout | Limit on how long a job counts as in-flight before recovery evaluation |

**Client command timeout must be compatible with blocking timeout.** If Redis is allowed to wait 30 seconds while the Java library times out after 2 seconds, the client may report network/timeout errors even though the server is simply waiting legitimately for data. You can use a finite timeout like 5–10 seconds so workers periodically check a shutdown flag; actual values depend on the application.

`BLMOVE` inside a `MULTI`/`EXEC` transaction cannot suspend the transaction waiting for data like a normal call; when source has no elements, blocking operations inside transactions do not wait. Do not put `BLMOVE` inside a transaction expecting it to wait for a job.

### 4.3. Blocking ties up a connection

A waiting `BLMOVE` **occupies that connection's state**. Do not share a waiting connection with low-latency `GET`/`SET` APIs unless the driver explicitly guarantees proper coordination.

In Java applications, dedicate connections or a separate connection pool for blocking consumers. With synchronous Jedis, each worker can borrow a connection, call `BLMOVE` with a finite timeout, and return it; the pool must accommodate all concurrently waiting workers or separate consumer pools from HTTP pools. With async clients, consult driver documentation regarding blocking commands and connection management.

## 5. Comparing LMOVE, BLMOVE, and Legacy Commands

| Command | When source is empty | Pop/push end selection | Notes |
| --- | --- | --- | --- |
| `LPOP source` | Returns `nil` | Left end of one List only | Does not record into processing |
| `RPOP source` | Returns `nil` | Right end of one List only | Does not record into processing |
| `LMOVE source dest RIGHT LEFT` | Returns `nil` immediately | Specifies both ends | Atomic move |
| `BLMOVE source dest RIGHT LEFT 5` | Waits up to 5 seconds | Specifies both ends | Atomic move when data arrives |
| `RPOPLPUSH source dest` | Returns `nil` immediately | Fixed right → left | Legacy command; prefer `LMOVE RIGHT LEFT` since Redis 6.2 |
| `BRPOPLPUSH source dest 5` | Waits up to 5 seconds | Fixed right → left | Legacy command; prefer `BLMOVE RIGHT LEFT 5` since Redis 6.2 |

Common equivalents:

```redis
RPOPLPUSH source destination
LMOVE source destination RIGHT LEFT

BRPOPLPUSH source destination 5
BLMOVE source destination RIGHT LEFT 5
```

For applications running Redis older than 6.2, verify supported server commands. Do not switch syntax in production solely for a newer API if the current server/driver does not support it yet.

## 6. Processing Queue Pattern: ready → processing → ack

An ordering application needs to process queued jobs:

```text
Ready List:       [job:103, job:102, job:101]     (LEFT → RIGHT)
Processing List:  []
```

Producers use `LPUSH`: newer jobs land at the head, while the oldest job sits at the tail. Consumers use `BLMOVE ready processing RIGHT LEFT timeout` to pick up the **oldest job** and move it into processing.

```mermaid
flowchart LR
    P[Producer] -->|LPUSH job ID| R[(ready)]
    R -->|BLMOVE RIGHT LEFT| I[(processing)]
    I -->|Read ID and process| W[Worker]
    W -->|Success: LREM ID| A[Acknowledged]
    I -->|Expired: inspect and requeue| C[Recovery worker]
    C -->|Controlled requeue| R
```

Example on a test Redis instance:

```redis
LPUSH lab:list:006:ready job:101 job:102 job:103
LRANGE lab:list:006:ready 0 -1
BLMOVE lab:list:006:ready lab:list:006:processing RIGHT LEFT 5
LRANGE lab:list:006:ready 0 -1
LRANGE lab:list:006:processing 0 -1
```

Expected:

- Initial ready: `[job:103, job:102, job:101]`.
- `BLMOVE` takes `job:101` from the tail of source and prepends it to processing.
- Remaining ready: `[job:103, job:102]`.
- Processing contains: `[job:101]`.

After processing the job successfully, the worker acknowledges by deleting that ID from processing:

```redis
LREM lab:list:006:processing 1 job:101
```

`LREM key 1 value` deletes **the first occurrence from the left** of the matching value. It returns `1` if one element was found and removed, `0` if not found. Generate **unique job IDs** to avoid confusing two separate jobs with identical strings. Job payloads can be stored in a Hash or another store while Lists hold only IDs, keeping moves small and inspection easy.

### 6.1. Why not remove from processing right upon claiming a job?

If a worker calls `LREM` before executing the business work and the process crashes, no record remains in either ready or processing to show the job did not finish. **Ack must occur after the business work reaches its defined success state**. For calls to services outside Redis, design idempotency so redelivering the same job does not apply side effects twice.

### 6.2. Failure scenarios that can still happen

| Failure timing | Possible leftover state | How to handle |
| --- | --- | --- |
| Worker fails before `BLMOVE` | Job stays in ready | Another consumer can claim it |
| Worker fails after `BLMOVE` succeeds, before processing | Job is in processing | Recovery scans/requeues after threshold |
| Business work succeeds, worker crashes before `LREM` | Job remains in processing | May be reprocessed; requires idempotency |
| Worker times out waiting for `BLMOVE` reply | Uncertain whether move occurred | Check state; do not blindly retry assuming same job |
| Recovery returns job to ready while old worker is still running | Two workers may process same ID | Needs lease, fencing token, or business dedup |
| Redis restarts/failovers before data is durable | Changes may be lost depending on persistence/replication | Configure RDB/AOF, backups, and durability needs |

**This List pattern aims for at-least-once when paired with proper recovery; it does not provide exactly-once.** When jobs perform non-repeatable side effects like payments, emails, or inventory deductions, use idempotency keys and durable business state.

## 7. Recovery: Detecting and Requeuing Stuck Jobs

`LMOVE`/`BLMOVE` only protect the **ready → processing** transition. They do not record when a job started processing and do not automatically reclaim jobs if a worker fails to ack.

A recovery mechanism typically requires:

1. **Unique identifiers:** job IDs are never reused while the system might still retry them.
2. **Metadata:** status, claim timestamp, worker ID, attempt count, stored in a Hash or Sorted Set.
3. **Lease or deadline:** after a defined duration, a job is flagged as suspected stuck.
4. **Worker liveness checks:** heartbeats or progress updates where appropriate, avoiding requeuing long-running healthy tasks.
5. **Controlled requeue:** remove from processing and push back to ready, ideally atomically via script/Function checking state.
6. **Retry limits and dead-letter:** do not loop permanently failing jobs forever; record reasons and allow investigation.

### 7.1. Why two separate requeue commands are also risky

Naive approach:

```redis
LREM processing 1 job:101
LPUSH ready job:101
```

If the recovery process crashes between the two commands, the job vanishes from both Lists. This is the exact gap `LMOVE` was meant to avoid.

If the job ID happens to sit at the head/tail of processing, `LMOVE processing ready ...` can move it atomically, **but `LMOVE` cannot pick an arbitrary job ID from the middle of a List**. To target a specific lease-expired job at an arbitrary position, use a Lua script/Function that checks metadata, runs `LREM` for the exact ID, and calls `LPUSH` in one server execution; the script must check how many elements were actually removed and verify lease state before adding back to ready. If the job is not in processing, **do not** push it back unconditionally.

Even atomic requeuing cannot stop an old worker from completing an external side effect after recovery declares it dead. That requires business-layer idempotency or fencing.

### 7.2. When should you switch to Redis Streams?

Redis Streams provides consumer groups and tools for managing in-flight messages such as `XREADGROUP`, `XACK`, `XPENDING`, and `XAUTOCLAIM`. If you need to manage multiple consumers, inspect pending work, recover from crashes, preserve event history, and measure lag, Streams may fit better than assembling List + Hash + Sorted Set + scripts yourself.

However, using Streams still **does not automatically provide exactly-once** to external systems outside Redis. Writing database results, retries, and idempotency remain application design responsibilities.

## 8. FIFO, LIFO Ordering, and Fairness

With Lists, job claim order depends on the **producer/consumer direction pair**:

| Producer | Consumer | Typical processing order |
| --- | --- | --- |
| `LPUSH ready id` | `LMOVE ready processing RIGHT LEFT` | FIFO: earlier pushed items sit at the tail and are claimed first |
| `RPUSH ready id` | `LMOVE ready processing LEFT RIGHT` | FIFO: earlier appended items sit at the head and are claimed first |
| `LPUSH ready id` | `LMOVE ready processing LEFT LEFT` | LIFO: newer items are usually claimed first |
| `RPUSH ready id` | `LMOVE ready processing RIGHT RIGHT` | LIFO: newer items are usually claimed first |

FIFO here refers to **claim** order on a single List. When multiple workers process concurrently, **job completion order may differ** from claim order: a simpler job started later can finish sooner. If business logic demands strict completion order, partition one worker per stream or add sequencing/coordination, trading off parallelism.

Do not treat a single List as sole proof of global ordering when producers talk to multiple Redis nodes or when retries/requeues occur; requeued jobs alter actual processing order.

## 9. Redis Cluster: Both Keys Must Share a Hash Slot

`LMOVE` and `BLMOVE` both touch **two Redis keys**: source and destination. In standard Redis Cluster, multi-key commands must operate on keys in the same **hash slot**. If source and destination map to different slots, you receive an error:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

Two keys sharing a prefix do not automatically share a slot:

```text
jobs:ready
jobs:processing
```

Use a hash tag per **single logical queue**:

```text
jobs:{email}:ready
jobs:{email}:processing

jobs:{invoice}:ready
jobs:{invoice}:processing
```

The two keys with `{email}` share a hash slot, enabling:

```redis
BLMOVE jobs:{email}:ready jobs:{email}:processing RIGHT LEFT 5
```

Meanwhile, `{invoice}` keys can reside in another slot to distribute load. Do not put every queue under a shared `{all}` tag if doing so creates a hot slot. With multiple tenants or queues, choose tags scoped to the business unit that needs atomic moves.

### 9.1. Cluster does not solve hot keys automatically

A high-traffic ready List still lives on **one Redis node** at a time, even in a cluster of dozens of nodes. Monitor commands/sec, CPU, memory, and latency on that node. When distribution is truly needed, create multiple queues by shard, tenant, or job group and route consumers accordingly. This affects global ordering and recovery logic, so measure and analyze before splitting.

During failover or resharding, clients may need to handle `MOVED`/`ASK`, reconnect, and deal with indeterminate `BLMOVE` results due to lost replies. Use a cluster-aware Redis client that supports blocking commands in your deployed version; do not assume every library restores blocked waits automatically.

## 10. TTL, List Size, and Data Lifecycle

Redis TTL applies to the **key holding the entire List**, not per element by default. Key points:

- `LPUSH`, `RPUSH`, `LPOP`, `RPOP`, `LMOVE`, `BLMOVE` modify elements inside a List; in-place updates normally **preserve the existing TTL** of an existing key.
- If the source List empties after a move, the source key can disappear. Creating it again later does not restore the old TTL.
- If the destination List does not exist yet, Redis creates it upon moving an element; **do not assume source's TTL is copied to destination**.
- When a List key expires, **all remaining elements** are deleted with the key. Setting a TTL on ready/processing queues can discard unprocessed jobs.
- Do not use `EXPIRE` on a queue just to limit item counts if the application must never drop jobs; design retention and backlog management explicitly.

### 10.1. Where should payloads and IDs live?

If each List element is a large JSON document, moving and storing them puts pressure on memory, response bandwidth, and decoding time. An alternative is:

```text
jobs:{email}:ready       -> List of IDs: job:101, job:102...
jobs:{email}:processing  -> List of claimed IDs
jobs:{email}:payload     -> Hash: job:101 → serialized payload
jobs:{email}:attempts    -> Hash: job:101 → "2"
```

In this model, manage payload lifecycle separately: only delete payloads once jobs are complete and retries are no longer needed. If a payload's TTL expires before the job is pulled from processing, recovery may find an ID with no work data. **No move operation automatically synchronizes TTL across related keys**; the application or script must design it explicitly.

## 11. Complexity and Performance Impact

Per Redis documentation, `LMOVE` and `BLMOVE` have **O(1) time complexity** for moving one element within the List structure. That is the command processing cost when an element is present, not a promise that every request completes in microseconds.

| Factor | Impact |
| --- | --- |
| Number of existing elements in source/destination | Head/tail pop and push do not scan the entire List |
| Empty source with `BLMOVE` | Can wait up to timeout; wall-clock time is no longer just algorithmic cost |
| Element size | Returned over the network; large payloads consume bandwidth and decoding time |
| Many concurrently blocking workers | Each worker needs a connection and server-side waiting state |
| Multiple Redis calls per job | Round-trips and connection pool contention can become bottlenecks |
| Many queues on one node | CPU, memory, eviction, persistence, and other commands affect p95/p99 |
| `LRANGE processing 0 -1` on a large List | Can return the whole backlog, scaling with element count |
| Recovery scanning an entire List | Resource intensive; large lists should be scanned/bounded appropriately |

A processing List with millions of jobs makes counting with `LLEN` cheap while listing all with `LRANGE ... 0 -1` is very expensive. Distinguish the O(1) cost of `LMOVE` from the O(N) cost of subsequent batch operations.

### 11.1. Do not scale worker count indefinitely

Each worker increases concurrency and can raise throughput, but also consumes connections, CPU, memory, and downstream resources like databases or HTTP APIs. If Redis or downstream services are already saturated, adding workers can increase retries and latency. Measure actual throughput, ready/processing depths, processing duration, and expired-job counts to choose the right concurrency level.

## 12. Java Jedis: Claiming a Job with BLMOVE and Acknowledging

The following example uses synchronous Jedis, with `JedisPool` initialized at application startup. Methods and enums reflect Jedis versions supporting `BLMOVE`; verify API signatures against your project's version.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.args.ListDirection;

public final class QueueConsumer {
    private static final String READY = "jobs:{email}:ready";
    private static final String PROCESSING = "jobs:{email}:processing";

    private final JedisPool pool;

    public QueueConsumer(JedisPool pool) {
        this.pool = pool;
    }

    public boolean consumeOne() {
        String jobId;

        // This connection may remain blocked for up to 5 seconds.
        try (Jedis jedis = pool.getResource()) {
            jobId = jedis.blmove(
                READY,
                PROCESSING,
                ListDirection.RIGHT,
                ListDirection.LEFT,
                5.0
            );
        }

        if (jobId == null) {
            return false; // No element arrived before timeout.
        }

        // Business handler must handle duplicate execution of the same ID safely.
        processIdempotently(jobId);

        // ACK only after work has succeeded.
        try (Jedis jedis = pool.getResource()) {
            long removed = jedis.lrem(PROCESSING, 1L, jobId);
            if (removed != 1L) {
                // Recovery or another worker may have intervened;
                // investigate before treating as ACKed.
                throw new IllegalStateException("Job not found in processing");
            }
        }

        return true;
    }

    private void processIdempotently(String jobId) {
        // Illustrative: in production, call domain service with idempotency key = jobId.
        System.out.println("Process " + jobId);
    }
}
```

**Limitations of this example:** `processIdempotently` is only a placeholder for business logic; the code does not create lease metadata, run recovery, or guarantee exactly-once. If the worker crashes after `BLMOVE` but before `LREM`, the job stays in processing awaiting recovery. If failure occurs after business logic completes but before ack, another worker may reprocess the same ID.

### 12.1. Pools and timeouts

With many workers calling `BLMOVE` on a small pool, connections can all be tied up in blocking waits, stalling HTTP endpoints waiting to borrow connections. Separate worker pools or use dedicated managed connections when needed. Jedis read timeout must exceed the blocking wait interval plus a safety buffer; tune for your environment's network and failover characteristics.

Do not call `BLMOVE ... 0` assuming workers can shut down instantaneously. An infinite blocking call may require closing the connection or using a finite timeout to check stop signals.

### 12.2. Simple Java producer

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class QueueProducer {
    private final JedisPool pool;

    public QueueProducer(JedisPool pool) {
        this.pool = pool;
    }

    public void enqueue(String jobId) {
        if (jobId == null || jobId.isBlank()) {
            throw new IllegalArgumentException("jobId is required");
        }
        try (Jedis jedis = pool.getResource()) {
            jedis.lpush("jobs:{email}:ready", jobId);
        }
    }
}
```

The application must ensure `jobId` uniquely identifies a logical unit of work. In production Java, uniqueness/idempotency checks must be designed at job creation or in an authoritative transaction/data store; `LPUSH` itself gladly accepts the same string multiple times.

## 13. Observability and Troubleshooting

A queue can be completely healthy even while the processing List temporarily holds elements: those are jobs currently claimed. What matters is **how many jobs are stuck too long**, not raw counts alone.

| What to observe | Command / metric source | Meaning |
| --- | --- | --- |
| Ready jobs count | `LLEN ready` | Backlog awaiting claim |
| In-flight jobs count | `LLEN processing` | Interpret alongside job age; not every item is stuck |
| Sample first/last few positions | `LRANGE key 0 9` or `LRANGE key -10 -1` | Inspect samples without fetching whole List |
| Redis command execution time | `INFO commandstats`, `SLOWLOG GET 10` | Does not count blocking wait time as active CPU execution |
| Blocked client count | `INFO clients` → `blocked_clients` | Scales with blocking consumers; correlate with load |
| Sockets and command types | `CLIENT LIST` | Inspect clients, flags, and buffer metrics |
| List memory | `MEMORY USAGE key` | Includes overhead and sampling behavior |
| Application latency | Java p50/p95/p99, errors, retry counts | Separate wait-for-job from job-processing time |
| Recovery health | Metrics for lease-expired, requeued, attempts, dead-letter | Redis Lists do not provide these out of the box |

Sample queries on test Redis:

```redis
LLEN lab:list:006:ready
LLEN lab:list:006:processing
LRANGE lab:list:006:processing 0 9
INFO clients
INFO commandstats
SLOWLOG GET 10
```

`SLOWLOG` mainly records server-side command execution time, excluding network; for blocking commands, time spent waiting for data should not be mistaken for CPU busy spinning the whole time. When workers report "5-second BLMOVE is slow", distinguish **an empty queue timing out as designed** from **Redis processing slowly**.

### 13.1. Symptoms and analysis

| Symptom | Possible cause | Check / remediation |
| --- | --- | --- |
| `LMOVE` returns `nil` | Source empty or missing | `LLEN`, producer, key name, and insertion direction |
| `BLMOVE` returns `nil` after 5s | No element arrived in wait window | Check producer rate and shutdown loop |
| `WRONGTYPE` | A key holds String/Hash instead of List | `TYPE source` / `TYPE destination`, namespace conventions |
| `CROSSSLOT` | Two keys in different Redis Cluster slots | Hash tag per queue unit |
| Java times out before `BLMOVE` timeout | Driver/socket timeout configured too short | Align timeouts across layers |
| Ready drops, processing grows unbounded | Workers claim without ACKing, or downstream errors | Leases, job ages, processing errors, and recovery |
| Same job processed twice | Retries or requeue while old worker still running | Idempotency/fencing/dedup |
| Queue keeps jobs yet state is still lost | Persistence/replication inadequate | Review AOF/RDB, failover, and backups |
| Million-item List slows monitoring endpoint | Using `LRANGE 0 -1` instead of `LLEN`/sampling | Bound read range |

## 14. Hands-On Lab on an Isolated Redis Instance

Run on a test Redis 6.2+ instance, deleting nothing outside the `lab:list:006:` prefix. Each section states clear expectations to verify against.

### 14.1. Observing the four LMOVE directions

Initialize Lists:

```redis
RPUSH lab:list:006:from A B C
RPUSH lab:list:006:to X Y
LMOVE lab:list:006:from lab:list:006:to RIGHT LEFT
LRANGE lab:list:006:from 0 -1
LRANGE lab:list:006:to 0 -1
```

Expect `C`, source `[A, B]`, destination `[C, X, Y]`.

To try another combination, **delete just the two test keys and recreate the same data**:

```redis
UNLINK lab:list:006:from lab:list:006:to
RPUSH lab:list:006:from A B C
RPUSH lab:list:006:to X Y
LMOVE lab:list:006:from lab:list:006:to LEFT RIGHT
LRANGE lab:list:006:from 0 -1
LRANGE lab:list:006:to 0 -1
```

Expect `A`, source `[B, C]`, destination `[X, Y, A]`.

### 14.2. Testing BLMOVE with a missing source

On test Redis, use a non-existent key:

```redis
BLMOVE lab:list:006:empty lab:list:006:processing RIGHT LEFT 3
```

The command waits around 3 seconds and returns `nil`. Do not run `KEYS *` to confirm; use `EXISTS` or `LLEN` on the exact key.

### 14.3. Testing wakeup when a producer writes data

Open two terminals connected to test Redis.

**Terminal A:**

```redis
BLMOVE lab:list:006:wakeup lab:list:006:processing RIGHT LEFT 10
```

**Terminal B** (send while terminal A is still waiting):

```redis
LPUSH lab:list:006:wakeup job:201
```

Terminal A normally returns `job:201` immediately once data arrives, without waiting the full 10 seconds. Verify:

```redis
LLEN lab:list:006:wakeup
LRANGE lab:list:006:processing 0 -1
LREM lab:list:006:processing 1 job:201
```

If terminal B sends too late, terminal A has already timed out; rerun within the wait window to observe blocking wakeup.

### 14.4. Claim and ACK pattern

```redis
LPUSH lab:list:006:ready job:301 job:302 job:303
BLMOVE lab:list:006:ready lab:list:006:processing RIGHT LEFT 5
LRANGE lab:list:006:ready 0 -1
LRANGE lab:list:006:processing 0 -1
LREM lab:list:006:processing 1 job:301
```

Expect `job:301` to be popped first because the producer used `LPUSH` and the consumer pops from `RIGHT`. `LREM` represents **ACK after successful processing**; never run it before the actual business step.

### 14.5. Cleaning up the lab

```redis
UNLINK lab:list:006:demo lab:list:006:src lab:list:006:dst
UNLINK lab:list:006:rotate lab:list:006:from lab:list:006:to
UNLINK lab:list:006:empty lab:list:006:processing lab:list:006:wakeup
UNLINK lab:list:006:ready
```

Delete only the keys you created and own on the test instance. Never run `FLUSHDB`, `FLUSHALL`, or delete other namespaces.

## 15. Common Pitfalls and How to Avoid Them

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Mixing up `RIGHT LEFT` and `LEFT RIGHT` | Claim order and processing placement differ from expected | Sketch the List left→right and test each direction |
| Using separate `RPOP` then `LPUSH` | Job can be lost from both Lists on crash | Use a single `LMOVE` / `BLMOVE` |
| Assuming moving to processing means completion | Missing ACK/recovery | Run `LREM` only after successful processing |
| Reusing the same value across multiple jobs | `LREM 1` may ack the wrong job | Unique job IDs, separate payloads |
| Calling `BLMOVE` on a tiny HTTP pool | Connections tied up waiting; other requests wait on pool | Dedicated consumer pool/connections |
| Client read timeout shorter than `BLMOVE timeout` | Spurious timeouts from misconfiguration | Align timeouts across layers |
| Requeuing via separate `LREM` then `LPUSH` | Job-loss gap if recovery crashes | Atomic conditional script/Function |
| Not guarding against stale workers continuing | Duplicate execution after requeue | Leases + idempotency/fencing |
| Storing huge payloads directly in Lists | High memory usage and large replies | Store IDs, keep payloads elsewhere with proper lifecycle |
| Letting ready/processing expire via unchecked TTL | Unprocessed work lost | Separate TTL/retention management |
| Using two keys in different Cluster slots | `CROSSSLOT` | Hash tag per queue |
| Calling `LRANGE processing 0 -1` repeatedly | Scans every job, wastes time and bandwidth | `LLEN`, bounded sampling, lease metadata |
| Mistaking blocking timeouts for high Redis CPU | Misdiagnosis | Measure job wait time separately from processing time |

## 16. Self-Check Questions

**Question 1.** Source List `[A, B, C]` and destination `[X, Y]`. After `LMOVE source destination RIGHT LEFT`, what are the two lists and the reply?

**Question 2.** When source is empty, how does `LMOVE` differ from `BLMOVE ... 5`? What does `BLMOVE ... 0` mean?

**Question 3.** With a producer using `LPUSH`, which directions should `BLMOVE` use so workers claim jobs in FIFO order?

**Question 4.** Why can separate `RPOP ready` and `LPUSH processing` lose a job on worker crash? What part does `LMOVE` solve?

**Question 5.** A worker claims `job:101` via `BLMOVE` and completes the business work, but crashes before `LREM processing 1 job:101`. What happens if recovery requeues that job?

**Question 6.** Can `BLMOVE` automatically detect overdue processing jobs and return them to ready? What additional components are needed?

**Question 7.** If `jobs:ready` and `jobs:processing` land on two different Redis Cluster slots, what happens? Give an appropriate key renaming fix.

**Question 8.** Source List has 30 seconds of TTL left and destination does not exist yet. After moving one element, can you assume destination automatically inherits the 30-second TTL?

**Question 9.** Why can using a 10-second `BLMOVE` timeout while setting Java command read timeout to 1 second cause workers to fail repeatedly?

**Question 10.** When are Redis Streams a better fit than List + `BLMOVE`, and does using Streams automatically guarantee exactly-once with an external database outside Redis?

**Answer hints:** (1) Returns `C`; source `[A, B]` and destination `[C, X, Y]`. (2) `LMOVE` returns `nil` immediately; `BLMOVE` waits up to 5 seconds; timeout 0 can wait indefinitely. (3) `RIGHT LEFT` to pop the oldest element from the tail. (4) A crash between the two commands drops the job; `LMOVE` moves atomically. (5) The job may be processed again; idempotency is required. (6) No; requires metadata, leases, watchdog/reaper, and conditional requeue. (7) `CROSSSLOT`; use `jobs:{email}:ready` and `jobs:{email}:processing`. (8) No, TTL does not copy between keys automatically. (9) Java times out before Redis finishes a legitimate wait window. (10) Streams have consumer groups, pending/ack/claim, though external systems outside Redis still require idempotency.

## References

- [Redis LMOVE — syntax, four directions, and complexity](https://redis.io/docs/latest/commands/lmove/)
- [Redis BLMOVE — blocking, timeout, and replies](https://redis.io/docs/latest/commands/blmove/)
- [Redis RPOPLPUSH — legacy command and replacement with LMOVE](https://redis.io/docs/latest/commands/rpoplpush/)
- [Redis BRPOPLPUSH — legacy command and replacement with BLMOVE](https://redis.io/docs/latest/commands/brpoplpush/)
- [Redis Lists — data structure and queue patterns](https://redis.io/docs/latest/develop/data-types/lists/)
- [Redis reliable queue pattern — processing and recovery](https://redis.io/docs/latest/commands/rpoplpush/)
- [Redis LREM — acknowledging by removing job from processing](https://redis.io/docs/latest/commands/lrem/)
- [Redis EXPIRE — key TTL](https://redis.io/docs/latest/commands/expire/)
- [Redis Streams and consumer groups](https://redis.io/docs/latest/develop/data-types/streams/)
- [Redis XAUTOCLAIM — reclaiming pending messages in Streams](https://redis.io/docs/latest/commands/xautoclaim/)
- [Redis Cluster specification — hash slots and multi-key commands](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis — Java client](https://redis.io/docs/latest/develop/clients/jedis/)

**Key takeaway:** `LMOVE`/`BLMOVE` **atomically move a single element between two Lists**. `BLMOVE`'s advantage is waiting for data instead of polling. To build a reliable business queue, you still need ACKs, stuck-job recovery, retry limits, idempotency, and appropriate persistence policies; choose Lists only when those responsibilities are explicitly designed.
