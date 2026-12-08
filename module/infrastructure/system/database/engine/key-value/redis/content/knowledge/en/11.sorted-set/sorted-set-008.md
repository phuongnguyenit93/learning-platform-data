# ZPOPMIN, ZPOPMAX, and Blocking Variants in Redis Sorted Set

Redis **Sorted Set (ZSet)** holds **unique members**, each paired with a floating-point **score**. Redis automatically sorts members by score; when scores are equal, member order is determined by byte-level lexicographical order. Thus Sorted Set fits leaderboards, priority queues, task schedules, and ordered ID sets.

In the **Sorted Set** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`, this lesson focuses on **atomic fetch-and-remove** operations:

- **`ZPOPMIN`:** retrieves and removes the members with the lowest scores.
- **`ZPOPMAX`:** retrieves and removes the members with the highest scores.

When no elements are present and the application wants to **wait** for new work, Redis provides **`BZPOPMIN`/`BZPOPMAX`**. In supporting versions, **`ZMPOP`/`BZMPOP`** also allow choosing MIN/MAX across multiple keys and popping a batch with `COUNT`.

Understanding these commands helps implement Java consumers, design queues, and diagnose performance. However, **an atomic pop is not reliable job delivery with acknowledgment**: a task popped from a Sorted Set can be lost from the queue if the worker crashes before finishing work.

## 1. Reviewing Scores and Ordering in Sorted Set

Each member of a Sorted Set has only **one score at a time**. `ZADD` adds a member or updates an existing member's score:

```bash
redis-cli DEL lab:zpop:jobs
redis-cli ZADD lab:zpop:jobs 10 job:normal 1 job:urgent 30 job:batch 1 job:critical
redis-cli ZCARD lab:zpop:jobs
redis-cli ZRANGE lab:zpop:jobs 0 -1 WITHSCORES
```

The resulting data is in **ascending score** order, where members tied at score 1 follow lexicographical order:

| Ascending Position | Member | Score |
| --- | --- | ---: |
| 0 | `job:critical` | 1 |
| 1 | `job:urgent` | 1 |
| 2 | `job:normal` | 10 |
| 3 | `job:batch` | 30 |

This is a **meaningful ordering**, unlike a plain Redis Set which gives no ordering guarantees. In a Sorted Set:

- `ZCARD` returns the member count.
- `ZRANGE ... WITHSCORES` **reads** members and scores without deleting them.
- `ZPOPMIN`/`ZPOPMAX` both **read and remove** members.
- `ZREM` deletes a known member without relying on score position.

### 1.1. When Does a Small or Large Score Mean High Priority?

Redis does not intrinsically define "score 1 is more urgent than score 30". That is an **application convention**:

| Business Rule | Suitable Pop Command |
| --- | --- |
| Lower score means higher priority | `ZPOPMIN` |
| Higher score means higher priority | `ZPOPMAX` |
| Score is the earliest time to execute | Must check **due time** before popping; do not blindly use `ZPOPMIN` |
| Score is a ranking score, highest on top | `ZPOPMAX` |

If using millisecond Unix timestamps as scores for a schedule, remember scores are `double`s; integers within IEEE-754's exact integer range (up to around `2^53`) preserve exact millisecond precision. Do not pass numbers exceeding the exact range and assume no information is lost.

## 2. ZPOPMIN: Popping the Lowest-Scoring Members

Syntax:

```text
ZPOPMIN key [count]
```

`key` must be a Sorted Set or not exist. Without `count`, Redis pops **one** member; with `count`, Redis pops up to that many members in ascending score order.

Using `lab:zpop:jobs` created above:

```bash
redis-cli ZPOPMIN lab:zpop:jobs
redis-cli ZCARD lab:zpop:jobs
redis-cli ZRANGE lab:zpop:jobs 0 -1 WITHSCORES
```

Illustrative reply of `ZPOPMIN`:

```text
1) "job:critical"
2) "1"
```

Redis selects `job:critical` before `job:urgent` because both have score 1 and `job:critical` precedes `job:urgent` lexicographically. After the command, `ZCARD` drops from 4 to 3; `job:critical` is no longer in that key.

**Atomicity:** selecting the lowest-scoring member and removing it happens in **a single Redis command**. If multiple workers run `ZPOPMIN` concurrently on one primary, no two sequential pops receive the same member unless it was re-added in between.

### 2.1. Popping Multiple Members with COUNT

```bash
# Remaining: urgent(1), normal(10), batch(30).
redis-cli ZPOPMIN lab:zpop:jobs 2
redis-cli ZRANGE lab:zpop:jobs 0 -1 WITHSCORES
```

The pop returns two pairs in order:

```text
job:urgent, score=1
job:normal, score=10
```

The key now holds only `job:batch` with score 30. `COUNT` is the maximum number of members to pop, **not the number of bytes or reply array entries**. When `COUNT` exceeds the current member count, Redis returns only the available members.

### 2.2. How Does ZPOPMIN Differ from ZRANGE?

```text
ZRANGE k 0 0 WITHSCORES  -> reads lowest member, DOES NOT delete
ZPOPMIN k                -> reads AND DELETES lowest member
```

Do not build a consumer using two separate commands `ZRANGE` followed by `ZREM` assuming atomicity: between them, another worker can modify or delete the member. When you just want the front element, `ZPOPMIN` performs "read and delete" in a single command.

## 3. ZPOPMAX: Popping the Highest-Scoring Members

Syntax:

```text
ZPOPMAX key [count]
```

This is symmetric to `ZPOPMIN`, selecting from the **highest score** end.

```bash
redis-cli DEL lab:zpop:max-demo
redis-cli ZADD lab:zpop:max-demo 10 job:normal 1 job:urgent 30 job:batch 25 job:report
redis-cli ZPOPMAX lab:zpop:max-demo
redis-cli ZPOPMAX lab:zpop:max-demo 2
redis-cli ZRANGE lab:zpop:max-demo 0 -1 WITHSCORES
```

Expected results:

1. The first command pops `job:batch` with score 30.
2. The second pops `job:report` (25) then `job:normal` (10).
3. `job:urgent` with score 1 remains in the Sorted Set.

`ZPOPMAX` is especially useful for **leaderboards removing top scorers**, selecting the highest-scoring version, or dispatching work where "higher score = higher priority".

### 3.1. What Order Applies on Tied Scores?

Example:

```bash
redis-cli DEL lab:zpop:ties
redis-cli ZADD lab:zpop:ties 10 alice 10 bob 10 carol
redis-cli ZPOPMIN lab:zpop:ties
redis-cli ZPOPMAX lab:zpop:ties
```

First `ZPOPMIN` pops `alice` (smallest lexicographically), then `ZPOPMAX` pops `carol` (largest lexicographically among remaining equal-score members). This tie-breaking relies on **member value**, not `ZADD` insertion time.

If **FIFO by creation time** within the same priority level is required, encode explicit ordering into the score/member or metadata. Do not expect `ZPOPMIN` to preserve insertion order for tied scores automatically.

## 4. Reply Format and Edge Cases

`ZPOPMIN`/`ZPOPMAX` return **member, score** pairs for the popped elements. In RESP2 and `redis-cli`, pairs appear as an alternating flat list of members and scores; RESP3 may use a nested structure depending on command and client.

| State | ZPOPMIN / ZPOPMAX |
| --- | --- |
| Key is a Sorted Set with at least one member | Returns member and score, and removes that member |
| COUNT exceeds available members | Returns available members, up to COUNT |
| Key does not exist | Returns empty result, does not create key |
| Key exists as Hash/String/List/Set | `WRONGTYPE` error |
| Last element popped | Sorted Set key ceases to exist |

Verify:

```bash
redis-cli DEL lab:zpop:missing
redis-cli ZPOPMIN lab:zpop:missing
redis-cli ZPOPMAX lab:zpop:missing
redis-cli ZCARD lab:zpop:missing

redis-cli SET lab:zpop:not-zset hello
redis-cli ZPOPMIN lab:zpop:not-zset
redis-cli ZPOPMAX lab:zpop:not-zset
```

`ZCARD` on a missing key returns 0, whereas pop commands return an empty reply; do **not** treat an empty reply as an error. Conversely, a wrong key type produces an error that requires fixing key naming or producer logic.

### 4.1. Why Not Parse Scores as Arbitrary Integers?

Redis stores ZSet scores as `double` values. In formatted replies, scores may be serialized as numeric strings such as `"1"` or `"12.5"`. In Java, parse scores into an appropriate floating-point type (`Double` in most clients) rather than assuming every score is an exact `long` or a specific time unit.

## 5. Why Blocking Pop?

When a queue is empty, calling `ZPOPMIN` in a tight loop is **polling**:

```text
while true:
    items = ZPOPMIN queue
    if items is empty:
        sleep(100 milliseconds)
```

This has two drawbacks:

1. The client sends many empty requests, wasting network RTTs and Redis CPU time.
2. You must tune the sleep interval: too short wastes resources, too long increases pickup latency.

A **blocking pop** lets Redis hold the connection waiting when no element is available, replying as soon as a suitable member arrives or the timeout expires.

```mermaid
sequenceDiagram
    participant W as Worker
    participant R as Redis
    participant P as Producer
    W->>R: BZPOPMIN queue 10
    Note over R: Queue empty, blocking on W's connection
    P->>R: ZADD queue 1 job:123
    R-->>P: Added member count
    R-->>W: queue, job:123, 1
    Note over R: job:123 has been removed from queue
    W->>W: Process job
```

This shows a single wait and one producer. **Blocking pop creates no acknowledgment**: if the worker crashes after receiving the job, Redis does not re-insert the job into the Sorted Set.

## 6. BZPOPMIN and BZPOPMAX: Wait Then Pop One Element

Syntax:

```text
BZPOPMIN key [key ...] timeout
BZPOPMAX key [key ...] timeout
```

Blocking commands differ from `ZPOPMIN`/`ZPOPMAX` in three ways:

- Accept **multiple source keys**.
- Take a `timeout` parameter in **seconds**; `0` means wait without a Redis-side timeout.
- On success, return **the source key name**, member, and score; on timeout before data arrives, return a **Null Reply**.

`BZPOPMIN` selects from the lowest-score end; `BZPOPMAX` selects from the highest-score end. Unlike `ZPOPMIN key count`, `BZPOP*` **has no COUNT parameter**: each successful call pops **one member**. For blocking batch pops, see `BZMPOP` below.

### 6.1. Testing Timeout on an Empty Key

```bash
redis-cli DEL lab:zpop:wait
redis-cli BZPOPMIN lab:zpop:wait 2
```

If no client adds an element during the wait, the command finishes after roughly 2 seconds and returns null. Actual observed latency depends on the client, OS, and network. `timeout=2` is not a millisecond-exact timer.

### 6.2. Testing Producer–Consumer Across Two Terminals

**Terminal A (consumer):**

```bash
redis-cli BZPOPMIN lab:zpop:wait 15
```

**Terminal B (producer, sent before 15 seconds elapse):**

```bash
redis-cli ZADD lab:zpop:wait 5 job:email:42
```

Terminal A wakes up and receives a reply shaped like:

```text
1) "lab:zpop:wait"
2) "job:email:42"
3) "5"
```

Then inspect:

```bash
redis-cli ZCARD lab:zpop:wait
redis-cli EXISTS lab:zpop:wait
```

With no extra writes, `ZCARD` is 0 and `EXISTS` is 0: popping removed the last element and the Sorted Set key vanished.

### 6.3. BZPOPMAX

```bash
redis-cli DEL lab:zpop:highscore
redis-cli ZADD lab:zpop:highscore 5 job:low 99 job:high
redis-cli BZPOPMAX lab:zpop:highscore 2
```

Because the key already contains data, the command immediately returns `job:high`, score 99, and the key name without waiting 2 seconds. Calling again will pop `job:low`.

## 7. Multi-Key Blocking Pop: Key Order Dictates Priority

Here is a subtle detail: **when multiple keys are provided and more than one already has elements, Redis prioritizes keys in argument order**. It does **not** compare scores across all keys to pick a global minimum or maximum.

```bash
redis-cli DEL lab:zpop:queueA lab:zpop:queueB
redis-cli ZADD lab:zpop:queueA 100 job:from-A
redis-cli ZADD lab:zpop:queueB 1 job:from-B
redis-cli BZPOPMIN lab:zpop:queueA lab:zpop:queueB 2
```

Even though `job:from-B` has score **1**, Redis pops `job:from-A` with score **100** because `queueA` is listed **first** and already has data when the command executes.

Reversing key order under the same state changes the outcome:

```text
BZPOPMIN queueA queueB 2 -> prefers queueA when both have data
BZPOPMIN queueB queueA 2 -> prefers queueB when both have data
```

When all keys are empty and the command actually **blocks waiting**, Redis wakes the client according to key arrival order and internal scheduling rules; do not assume arrivals in a second key are globally score-compared across every key.

**Design implication:** if the requirement is "pop the lowest-scoring member across **all** queues", these multi-key commands **do not provide** that global selection. Use a single shared Sorted Set (with appropriate namespace/tenant tags) or build dedicated coordination.

## 8. ZMPOP and BZMPOP: Selecting MIN/MAX with Batch Support

Starting in **Redis 7.0**, Redis adds two more commands:

```text
ZMPOP numkeys key [key ...] MIN|MAX [COUNT count]
BZMPOP timeout numkeys key [key ...] MIN|MAX [COUNT count]
```

`numkeys` is the **count of source keys that follow**. `MIN` or `MAX` specifies which end of the Sorted Set to pop from. `COUNT` is the maximum number of members to pop from **the single chosen key**; default is 1.

### 8.1. Non-Blocking ZMPOP

```bash
redis-cli DEL lab:zpop:m1 lab:zpop:m2
redis-cli ZADD lab:zpop:m1 3 task:a 7 task:b
redis-cli ZADD lab:zpop:m2 1 task:c
redis-cli ZMPOP 2 lab:zpop:m1 lab:zpop:m2 MIN COUNT 2
```

Because `m1` comes first and is non-empty, Redis picks **m1** and pops up to two members `task:a` and `task:b`. It does **not** pick `task:c` from m2 despite its lower score.

The `ZMPOP` reply includes the chosen key name and a **list of member–score pairs**, typically nested in RESP2:

```text
1) "lab:zpop:m1"
2) 1) 1) "task:a"
      2) "3"
   2) 1) "task:b"
      2) "7"
```

If **no key contains any members**, `ZMPOP` returns a **Null Reply** without waiting. Note how this differs from `ZPOPMIN`/`ZPOPMAX` on an empty key, which normally return an empty array.

### 8.2. BZMPOP Can Wait and Pop Multiple Members

```bash
redis-cli DEL lab:zpop:batch
redis-cli BZMPOP 10 1 lab:zpop:batch MIN COUNT 3
```

This means: **wait up to 10 seconds**, across **1 key**, pop from the **MIN** end, up to **3 members**. In another terminal, add data:

```bash
redis-cli ZADD lab:zpop:batch 2 task:2 1 task:1 3 task:3
```

When Redis wakes the consumer, the result depends on **which members exist at the instant the command runs**. Never assume a producer sending three separate `ZADD` commands causes the consumer to receive all three in one batch: the consumer can wake as soon as the first member arrives.

**Semantic comparison:**

| Feature | `BZPOPMIN` / `BZPOPMAX` | `BZMPOP` |
| --- | --- | --- |
| Waits for data | Yes | Yes |
| Selects min/max end | Two distinct command names | `MIN`/`MAX` argument |
| Multiple input keys | Yes | Yes, via `numkeys` |
| Pops multiple members in one call | **No** | **Yes** via `COUNT` |
| Success reply format | key, member, score | key, list of (member, score) |
| Supported versions | Redis 5.0+ | Redis 7.0+ |

`BZMPOP` cannot "wait until COUNT members accumulate". It blocks until **at least one** member is available, then pops up to COUNT members present at that instant.

## 9. Command Selection Table by Scenario

| Requirement | Command to Consider | Reason |
| --- | --- | --- |
| Immediately take lowest-scoring member from one key | `ZPOPMIN k` | Atomic select + delete |
| Immediately take highest-scoring member from one key | `ZPOPMAX k` | Pops from MAX end |
| Immediately take up to 20 lowest members from one key | `ZPOPMIN k 20` | Non-blocking batch |
| Worker waits until one job arrives | `BZPOPMIN k timeout` | Avoids empty polling |
| Worker waits for highest-scoring job | `BZPOPMAX k timeout` | Blocking MAX |
| Multiple queues, pick first non-empty key and pop batch | `ZMPOP ... MIN COUNT n` | Non-blocking multi-key |
| Wait on queue and pop batch when ready | `BZMPOP ... MIN COUNT n` | Blocking + batch, Redis 7+ |
| Inspect top 1 **without deleting** | `ZRANGE`/`ZREVRANGE` per version | Non-destructive read |
| Just check queue size | `ZCARD k` | Does not fetch members |
| Pop **only when due** | Check deadline score and delete atomically with custom logic | `BZPOPMIN` has no due-time condition |

## 10. Atomic Pop Is Not a Queue with ACK

`ZPOPMIN`/`BZPOPMIN` prevent **two consumers from popping the same in-queue member** on a single primary. Yet they **delete the member before the worker finishes processing**. If the worker crashes after popping, Redis does not know whether the job succeeded or failed.

```mermaid
sequenceDiagram
    participant P as Producer
    participant R as Redis Sorted Set
    participant W as Worker
    P->>R: ZADD queue score job:42
    W->>R: BZPOPMIN queue 0
    R-->>W: queue, job:42, score
    Note over R: job:42 is no longer in queue
    W-xW: Crashes before updating business system
    Note over R: No automatic pending/ACK
```

Distinguish accordingly:

| Guarantee | Sorted Set Pop |
| --- | --- |
| Read one member and delete it in one command on primary | Yes |
| Two concurrent pops returning the same member without re-add | No, within single-primary execution order |
| Worker completes processing after receiving | **Not guaranteed** |
| Job automatically returns to queue on worker crash | **No** |
| Built-in pending list, ack, and idle retry | **No**, requires extra mechanism |
| Zero write loss across all failover/persistence failures | **Not guaranteed by pop alone** |

### 10.1. What to Design When Retries Are Needed?

- **Redis Streams** provide consumer groups, pending entries, and ack/claim commands to build retryable pipelines. Business-level idempotency is still required.
- With Sorted Set, you can build a **processing set** or pending structure with lease deadlines, updating state atomically with Lua/Functions. A watchdog worker then detects expired leases, requeues tasks, and handles duplicates.
- For critical transactions such as payments or orders, rely on a durable source of truth (DB/outbox or a dedicated message broker) rather than trusting bare Redis pops for exactly-once delivery.

Never use `ZPOPMIN` directly for irreproducible jobs without a recovery plan for Redis or client crashes.

## 11. Sorted Set for Due Tasks: A Crucial Limitation

A common pattern uses scores as **scheduled execution times**, e.g.:

```bash
# Illustrative future timestamp (ms)
redis-cli ZADD lab:zpop:scheduled 1893456000000 email:42
```

However, **`BZPOPMIN` does not wait until the timestamp in the score**. If the queue already holds `email:42` (even if its deadline is years away), `BZPOPMIN lab:zpop:scheduled 10` pops it **immediately** because the Sorted Set is **not empty**.

In other words:

- `BZPOPMIN`'s `timeout` = how long to **wait for an element to appear**.
- Member `score` = an **application-defined** sort value.
- Redis does not treat scores as wall-clock deadlines and does not delay popping until score ≤ current time.

### 11.1. Pattern for Claiming Due Jobs

A worker can inspect the lowest-scoring member and delete it only if its score is due. **Two separate `ZRANGE` and `ZREM` commands have a race condition**, so when atomicity is required, use a Lua script/Redis Function to check and remove in one execution.

Illustrative Lua script using an application-supplied millisecond timestamp:

```lua
-- KEYS[1] = scheduled tasks sorted set
-- ARGV[1] = nowEpochMillis supplied by client
local due = redis.call(
    'ZRANGEBYSCORE', KEYS[1], '-inf', ARGV[1], 'LIMIT', 0, 1
)

if #due == 0 then
    return nil
end

redis.call('ZREM', KEYS[1], due[1])
return due[1]
```

The script fetches a member **only if score ≤ now**, if one exists. Pair it with a polling interval, backoff, and a recovery mechanism for jobs popped but not yet finished. In production designs, consistent time sources and retry/idempotency contracts matter more than the pop script alone.

Redis 6.2+ also offers `ZRANGE ... BYSCORE` for score queries; the example uses familiar `ZRANGEBYSCORE` for illustration. Both are **read-only** and do not delete members themselves.

## 12. TTL, Empty Sorted Sets, and Persistence

Redis TTL attaches to the **entire Sorted Set key**, not individual members. `ZPOPMIN`/`ZPOPMAX` delete members without creating or refreshing TTL on remaining data.

```bash
redis-cli DEL lab:zpop:ttl
redis-cli ZADD lab:zpop:ttl 1 a 2 b
redis-cli EXPIRE lab:zpop:ttl 60
redis-cli TTL lab:zpop:ttl
redis-cli ZPOPMIN lab:zpop:ttl
redis-cli TTL lab:zpop:ttl
redis-cli ZPOPMIN lab:zpop:ttl
redis-cli TTL lab:zpop:ttl
```

After the first pop, the key still holds `b` and **the TTL keeps counting down**. After the second pop, the key becomes empty and disappears, so `TTL` returns `-2`.

### 12.1. Impact of RDB/AOF and Replication

A pop command is a write operation mutating the keyspace:

- With RDB/AOF enabled, recovery depends on snapshots, AOF fsync policy, and state at crash time.
- With replicas, pop mutations must replicate asynchronously; replication does not automatically provide zero-loss synchronous commits.
- If a worker performs an external side effect after popping and Redis fails over or recovers from an older snapshot, the job reappearing can cause **duplicate execution**.

Therefore, address both risk directions: **lost jobs** (popped before completion) and **duplicate processing** (retries/failover/recovery). Make business effects idempotent and track job status by job ID.

## 13. Performance, COUNT, and Backpressure Strategies

Pop commands operate on the Sorted Set structure; cost is typically expressed in member count N and popped count M:

| Command | General Cost | Implication |
| --- | --- | --- |
| `ZPOPMIN / ZPOPMAX key` | Roughly O(log N) for one element | Good for popping single items from either end |
| `ZPOPMIN / ZPOPMAX key count` | Roughly O(M log N) | Large batches raise CPU and payload size |
| `BZPOPMIN / BZPOPMAX` | Pops one element once ready; waits if empty | Waiting does not burn CPU continuously |
| `ZMPOP / BZMPOP` | Checks keys in order, then pops up to M members | Many keys and large COUNT add overhead |

These models compare scaling behavior, not guaranteed latencies. Real Redis execution time also depends on member sizes, CPU/RAM, network, event loop, and active load.

### 13.1. COUNT Does Not "Wait for a Full Batch"

`ZPOPMIN k 100` pops **at most** 100 **currently present** members—only 3 if only 3 exist at call time. `BZMPOP ... COUNT 100` waits until at least one member exists, **not until 100 arrive**. Actual batch sizes vary with producer timing.

If a worker processes at most 20 jobs concurrently, bound pop batch sizes accordingly rather than pulling millions of pending jobs into JVM memory unthrottled.

### 13.2. Does Blocking Consume Connections?

Blocking pops hold **one waiting client connection** on Redis. In Java, if each worker holds a connection from a pool blocking indefinitely, connection usage scales with workers. You should:

- Dedicate connections appropriately for blocking operations so they do not exhaust pools for normal requests.
- Align command timeout, socket/read timeout, and shutdown/reconnect timing.
- Handle timeout replies (null) as **no job available**, not a data error.
- Design clean reconnect loops and graceful shutdown, avoiding busy loops when Redis disconnects.

`timeout=0` means wait indefinitely **from Redis's perspective**, not that clients, libraries, or OS sockets cannot close the connection. For graceful application shutdown, finite timeouts allow consumer loops to check stop signals periodically.

## 14. Redis Cluster: Hash Slot Rules for Multiple Keys

`ZPOPMIN`/`ZPOPMAX` operate on **one key**. `BZPOPMIN`/`BZPOPMAX` and `ZMPOP`/`BZMPOP` can take **multiple keys**, which in Redis Cluster must belong to the **same hash slot** per Cluster rules.

Example using hash tags:

```text
queue:{tenant42}:urgent
queue:{tenant42}:normal
queue:{tenant42}:background
```

Keys sharing the brace-enclosed tag `{tenant42}` map to the same hash slot:

```bash
redis-cli ZADD 'queue:{tenant42}:urgent' 1 job:1
redis-cli ZADD 'queue:{tenant42}:normal' 5 job:2
redis-cli BZPOPMIN 'queue:{tenant42}:urgent' 'queue:{tenant42}:normal' 2
```

Conversely, passing keys from different hash slots in one multi-key command triggers a `CROSSSLOT` error. Java Redis Cluster clients cannot magically make cross-slot multi-key operations valid.

**Trade-off:** forcing too many queues into one hash tag concentrates load on a single primary (hot slot). Scope hash tags to tenants/groups that actually share multi-key operations and benchmark before production rollout.

### 14.1. Deployment Questions to Answer

1. Which primary is the worker connected to, and does the client handle redirects/reconnects on failover?
2. Are all keys in any `BZPOP*` or `BZMPOP` command mapped to the same hash slot?
3. Can long-blocked consumers starve connection pools needed by other operations?
4. How do topology changes, replica lag, or persistence affect jobs already popped but not yet ACKed by business logic?

## 15. Java/Spring Data Redis: Popping, Blocking, and Handling Results

Lettuce, Jedis, and Spring Data Redis provide Sorted Set APIs. With `StringRedisTemplate`, applications use `ZSetOperations` without parsing raw RESP.

Example targeting Spring Data Redis versions offering pop and blocking-pop overloads:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ZSetOperations;

public final class PriorityJobConsumer {
    private final StringRedisTemplate redis;

    public PriorityJobConsumer(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public ZSetOperations.TypedTuple<String> takeNow(String key) {
        // ZPOPMIN key, returns null if Sorted Set has no elements.
        return redis.opsForZSet().popMin(key);
    }

    public ZSetOperations.TypedTuple<String> takeHighest(String key) {
        // ZPOPMAX key
        return redis.opsForZSet().popMax(key);
    }

    public void workOnce(String key) {
        // BZPOPMIN: wait up to 5 seconds on an appropriate connection.
        ZSetOperations.TypedTuple<String> job =
            redis.opsForZSet().popMin(key, Duration.ofSeconds(5));

        if (job == null) {
            // Timed out or no data per API semantics.
            return;
        }

        String member = job.getValue();
        Double score = job.getScore();

        // TODO: execute job idempotently and persist state
        //       appropriately; pop has no automatic ACK.
        System.out.printf("Popped member=%s, score=%s%n", member, score);
    }
}
```

Notes:

- `TypedTuple` holds **member** and **score**. Score is typically `Double`, not the job ID.
- Blocking APIs normally return null on timeout. Network/ACL/WRONGTYPE failures should raise exceptions rather than being swallowed as "empty queue".
- Overloads and pipeline/transaction behavior can vary across Spring Data Redis versions. Verify against your project's version before production use.
- For multiple keys, use a client API directly supporting `BZPOP*`/`BZMPOP`, or invoke the command via a supporting Redis connection; never try to simulate "pick min across two keys" using two separate pops expecting global atomicity.

### 15.1. Worker Loops Need Backpressure and Graceful Shutdown

```java
// Pseudocode for worker lifecycle (not a complete application):
while (running) {
    try {
        Job job = popWithFiniteTimeout();
        if (job == null) {
            continue; // timeout, re-check running on next iteration
        }
        handleIdempotently(job);
        recordOutcome(job);
    } catch (TransientRedisException ex) {
        reconnectWithBackoff();
    }
}
```

`TransientRedisException` and `Job` here are **illustrative types**; substitute your project's real classes and exception handling. For jobs that must not be lost, `handleIdempotently()` alone is insufficient: use pending/lease/retry tracking or an acknowledgment-capable queue.

## 16. End-to-End Verification Lab

Practice on a **dedicated test Redis**, never against production data. Illustrative `DEL` commands only reset lab keys to a predictable state.

### Exercise A — Create a ZSet and Pop Both Ends

```bash
redis-cli DEL lab:zpop:a
redis-cli ZADD lab:zpop:a 5 job:a 1 job:b 7 job:c 2 job:d
redis-cli ZRANGE lab:zpop:a 0 -1 WITHSCORES
redis-cli ZPOPMIN lab:zpop:a
redis-cli ZPOPMAX lab:zpop:a
redis-cli ZCARD lab:zpop:a
redis-cli ZRANGE lab:zpop:a 0 -1 WITHSCORES
```

Prediction: `ZPOPMIN` pops `job:b` (1); `ZPOPMAX` pops `job:c` (7); `job:d` (2) and `job:a` (5) remain.

### Exercise B — COUNT and Non-Existent Sorted Set

```bash
redis-cli ZPOPMIN lab:zpop:a 10
redis-cli ZCARD lab:zpop:a
redis-cli EXISTS lab:zpop:a
redis-cli ZPOPMIN lab:zpop:a
```

Prediction: popping with COUNT 10 takes only the 2 remaining members; the key vanishes when empty; the next `ZPOPMIN` returns an empty array.

### Exercise C — Blocking, Timeout, and Producer

**Terminal A:**

```bash
redis-cli DEL lab:zpop:labwait
redis-cli BZPOPMAX lab:zpop:labwait 10
```

**Terminal B:**

```bash
redis-cli ZADD lab:zpop:labwait 12 task:priority
```

If Terminal B runs in time, Terminal A receives key, member, and score. After 10 seconds without input, Terminal A returns null and must issue the command again to wait further.

### Exercise D — Multiple Keys, Not Global Min

```bash
redis-cli DEL lab:zpop:first lab:zpop:second
redis-cli ZADD lab:zpop:first 999 task:high-number
redis-cli ZADD lab:zpop:second 1 task:low-number
redis-cli BZPOPMIN lab:zpop:first lab:zpop:second 1
```

Explain why the command returns `task:high-number` (999) despite `task:low-number` (1) existing.

### Exercise E — ZMPOP and BZMPOP (Redis 7.0+)

```bash
redis-cli DEL lab:zpop:multi
redis-cli ZADD lab:zpop:multi 9 a 2 b 5 c
redis-cli ZMPOP 1 lab:zpop:multi MIN COUNT 2
redis-cli ZCARD lab:zpop:multi
redis-cli BZMPOP 2 1 lab:zpop:multi MAX COUNT 4
```

`ZMPOP` pops `b` (2) and `c` (5), leaving `a` (9); `BZMPOP` then immediately returns `a`. `COUNT 4` does not make the consumer wait for three additional members.

### Exercise F — TTL on a Queue

```bash
redis-cli DEL lab:zpop:ttlcheck
redis-cli ZADD lab:zpop:ttlcheck 1 a 2 b
redis-cli EXPIRE lab:zpop:ttlcheck 90
redis-cli ZPOPMIN lab:zpop:ttlcheck
redis-cli TTL lab:zpop:ttlcheck
redis-cli ZPOPMIN lab:zpop:ttlcheck
redis-cli TTL lab:zpop:ttlcheck
```

Explain why the first `TTL` stays positive (before 90 seconds elapse), whereas the second returns `-2` once the key disappears.

## 17. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| "ZPOPMIN only reads the first element." | It **reads and deletes** the selected member |
| "ZPOPMAX always fits high-priority queues." | Depends on score convention: MAX means higher score = higher priority |
| "Two tied members pop in FIFO order." | Redis uses lexicographical order of member bytes to break ties |
| "BZPOPMIN waits until the score reaches a deadline." | It waits only for **a member to exist**, never comparing score to wall clock |
| "BZPOPMIN accepts a COUNT parameter." | No; use `BZMPOP ... COUNT` on Redis 7+ for batches |
| "BZPOPMIN A B picks the lowest score in A ∪ B." | Redis picks the **first non-empty source key** in argument order, then pops from it |
| "timeout 0 means do not wait." | In blocking commands, `0` means wait with no Redis-side timeout |
| "BZMPOP COUNT 100 waits until 100 members exist." | No, it waits for data then pops **up to** 100 |
| "When empty, ZPOPMIN and ZMPOP return identical replies." | ZPOPMIN returns an empty set/array; ZMPOP returns Null |
| "Pop succeeding means the worker ACKed the job." | Pop deletes **before processing**, with no ACK |
| "Pop guarantees zero job loss on failover." | Must consider persistence/replication, leases, retries, and idempotency |
| "Each key in BZPOPMIN can reside in a different slot." | Redis Cluster requires keys in one multi-key command to share a slot |
| "ZPOPMIN refreshes the queue's TTL." | It only deletes members without extending TTL |
| "Blocking grants unlimited throughput." | Must control worker counts, connections, batch sizes, and Redis load |

## 18. Self-Check Questions and Design Scenarios

1. Given Sorted Set `{a:1, b:1, c:5, d:9}`, which members do consecutive `ZPOPMIN` and `ZPOPMAX` calls return?
2. Why are separate `ZRANGE key 0 0` and `ZREM` calls across two workers not equivalent to one `ZPOPMIN`?
3. When `ZPOPMIN key 10` is called on a key with only three members, how many does it return? Does the key still exist?
4. What does `BZPOPMIN queue 3` return if the queue remains empty for three seconds? What if a producer adds a job while waiting?
5. In `BZPOPMIN A B 2` where A holds score 100 and B holds score 1, which key is chosen when both have data?
6. What is the difference between `BZPOPMAX` and `BZMPOP timeout 1 key MAX COUNT 5`?
7. If `BZMPOP` has `COUNT 20` and a producer adds just one member, must the consumer wait until 20 arrive?
8. Scores are Unix timestamps for next week. Why can `BZPOPMIN` still execute a job today? How do you design "pop only when due"?
9. A worker pops a task and crashes before writing to the DB. Why can the task be lost? Propose retry and idempotency mechanisms.
10. Under Redis Cluster, how should you name two queues so a single `BZPOPMIN` across both avoids `CROSSSLOT`?
11. Why can a worker holding a connection in `BZPOPMIN 0` starve a Java connection pool? How do you shut down workers gracefully?
12. If a Sorted Set has a 60-second TTL, after `ZPOPMIN` removes one of two members, is the TTL deleted? What happens after popping the last member?
13. When scores tie, why must you consider member lexicographical order if FIFO is desired?
14. Describe how to measure pop latency and detect backlogs using `ZCARD`, `INFO`, `SLOWLOG`, and client metrics.

**Key takeaway:** `ZPOPMIN`/`ZPOPMAX` **fetch and delete** lowest/highest-scoring members in one atomic command. `BZPOPMIN`/`BZPOPMAX` block on empty queues and pop **one member**, while `ZMPOP`/`BZMPOP` allow choosing `MIN`/`MAX` and batching with `COUNT` on Redis 7+. With multiple keys, argument order determines key priority—**not** a global min/max across queues. Blocking does not wait for score deadlines and pop provides no ACK, so reliable job systems still need retries, idempotency, pending states, or Redis Streams/dedicated queues.
