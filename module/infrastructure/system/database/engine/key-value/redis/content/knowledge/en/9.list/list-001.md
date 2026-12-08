# Ordered List Model and Double-Ended Access

Redis **List** is a data type that stores an **ordered sequence of elements**, where elements are added, retrieved, or removed directly at the **left end** (*left/head*) and **right end** (*right/tail*). Elements are byte string values, can be duplicated, and the order depends on how the application inserts them into the list. Lists are particularly well suited for simple queues, stacks, recent activity history, and work buffers that require operations at both ends.

This is the introductory lesson of the **List** chapter in the Redis module covering String, Hash, Set, Sorted Set, and Streams data structures, TTL, connections, and application patterns. The focus is on mastering the **ordered list and double-ended access** model before applying List for message processing, caching, or Java implementation.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish a Redis List from an unordered collection, a unique set, and a Sorted Set.
- Clearly explain **left/right** and the difference between insertion order and retrieval order.
- Use `LPUSH`, `RPUSH`, `LPOP`, `RPOP`, `LRANGE`, `LLEN`, and `LINDEX` to manipulate lists.
- Model a **stack (LIFO)**, **queue (FIFO)**, and **deque (double-ended queue)** using List.
- Understand negative indices, access ranges, duplicate elements, and the effects of list-modifying commands.
- Choose how to handle empty lists, concurrent clients, and connection failures.
- Recognize performance, TTL, and processing guarantee limitations before using Redis List in production.

## 2. List as an Ordered Sequence of Elements

Imagine a List as a sequence with two ends:

```text
Redis key: app:recent:1001
Redis type: list

        LEFT / HEAD                         RIGHT / TAIL
             ↓                                  ↓
        ┌──────────┬──────────┬──────────┬──────────┐
        │  "D"     │  "C"     │  "B"     │  "A"     │
        └──────────┴──────────┴──────────┴──────────┘
Index:        0          1          2          3
Negative:    -4         -3         -2         -1
```

Basic characteristics:

1. **Ordered:** the element at position 0 is to the left of the element at position 1. This order is determined by the insert/delete commands, not automatically sorted by Redis alphabetically, numerically, or by timestamp.
2. **Allows duplicates:** the list `["A", "A", "B"]` is completely valid; Redis does not automatically deduplicate elements like a Set.
3. **One Redis key holds the entire List:** `app:recent:1001` is the key name, while `"D"` and `"C"` are elements, not separate Redis keys.
4. **Does not automatically provide a separate ID per position:** if you need a stable identifier for an event, you must store the ID in the element content or a related system.
5. **Accessible by position:** however, highest efficiency is at the two ends; deep access into the middle of a List is not its main strength.

A Redis List is not a table with columns and not an immutable array. After each push or pop, the indices of many elements may shift. Therefore, do not use a position in a List as a long-term business identifier.

### 2.1. How does Redis List differ from other structures?

| Data type | Model | Key strength | Suitable use cases |
| --- | --- | --- | --- |
| **List** | Ordered sequence, allows duplicates | Fast push/pop at both ends | Simple queue, stack, recent history |
| **Set** | Unique elements, no business order | Membership check, deduplication | Tags, member IDs, set-based permissions |
| **Sorted Set** | Unique members, attached score for ordering | Retrieval by score/rank | Leaderboards, time-based task schedules |
| **Stream** | Sequence of entries with IDs and read mechanisms | Consumer groups, pending/ack | Event processing and tracked messaging |
| **Hash** | Field–value pairs of a key | Read/write attributes by field name | Entity profiles, state, configuration |

A List storing `["A","B","A"]` still has three elements. Using a Set for the same data leaves only two unique members, `A` and `B`. Using a Sorted Set, sort position depends on the score and members are not duplicated under the same identifier.

## 3. Left and Right Ends Determine Order

Redis uses commands prefixed with **L** (*left*) and **R** (*right*) to operate at both ends. What matters is keeping a consistent convention from insertion to retrieval.

| Command | Action | Effect on List |
| --- | --- | --- |
| `LPUSH key value [value ...]` | Add one or more elements on the left | Each new value becomes the left head |
| `RPUSH key value [value ...]` | Add one or more elements on the right | Append values to the right tail |
| `LPOP key` | Retrieve **and remove** the leftmost element | Decreases List length |
| `RPOP key` | Retrieve **and remove** the rightmost element | Decreases List length |
| `LINDEX key index` | Read element at a position | Does not modify List |
| `LLEN key` | Get number of elements | Does not modify List |
| `LRANGE key start stop` | Read a slice in left-to-right order | Does not modify List |

### 3.1. LPUSH with multiple elements: easy to confuse the order

Suppose the key does not exist yet:

```redis
LPUSH demo:list:order A B C
LRANGE demo:list:order 0 -1
```

Result:

```text
1) "C"
2) "B"
3) "A"
```

Reason: Redis processes `A`, `B`, `C` sequentially; each element is placed at the **left head**, so the last element in the command becomes the leftmost element. We can visualize it as:

```text
Initially     []
LPUSH A       [A]
LPUSH B       [B, A]
LPUSH C       [C, B, A]
```

`LPUSH` returns the **new length of the List**. In the example above, when the list starts empty, the command returns the integer `3`.

### 3.2. RPUSH with multiple elements: preserves argument order

```redis
DEL demo:list:order
RPUSH demo:list:order A B C
LRANGE demo:list:order 0 -1
```

Result:

```text
1) "A"
2) "B"
3) "C"
```

At this point:

```text
Initially     []
RPUSH A       [A]
RPUSH B       [A, B]
RPUSH C       [A, B, C]
```

If you need to preserve the order of arguments when inserting multiple elements into the list from left to right, `RPUSH` is usually more intuitive.

### 3.3. Push/pop are data-mutating operations

Continuing from the List `[A, B, C]`:

```redis
LPOP demo:list:order
RPOP demo:list:order
LRANGE demo:list:order 0 -1
```

Progression:

```text
Before pop:       [A, B, C]
LPOP returns "A": [B, C]
RPOP returns "C": [B]
LRANGE 0 -1:      ["B"]
```

`LPOP` and `RPOP` do not merely "peek" at an element: they **remove the retrieved element** from the list. If you only want to inspect without removing, use `LINDEX` or `LRANGE`. When the List is empty or the key does not exist, `LPOP`/`RPOP` return nil instead of creating an element.

## 4. List Indices and Ranges

Redis Lists are indexed starting from **0** on the left. Negative indices can be used to count from the right:

```text
List:            ["red", "green", "blue", "yellow"]
Positive index:     0       1       2        3
Negative index:    -4      -3      -2       -1
```

### 4.1. LINDEX

```redis
RPUSH demo:list:colors red green blue yellow
LINDEX demo:list:colors 0
LINDEX demo:list:colors -1
LINDEX demo:list:colors 2
LINDEX demo:list:colors 99
```

If the key starts empty, the results in order are:

```text
"red"
"yellow"
"blue"
nil
```

`LINDEX key -1` is the rightmost element, and `LINDEX key 0` is the leftmost element. An out-of-range index returns nil. For very long Lists, finding an element in the middle can take time because Redis must traverse part of the list; **List is optimized for both ends, not continuous random access**.

### 4.2. LRANGE has an *inclusive* stop index

```redis
LRANGE demo:list:colors 0 1
LRANGE demo:list:colors 1 2
LRANGE demo:list:colors -2 -1
LRANGE demo:list:colors 0 -1
```

| Command | Elements returned |
| --- | --- |
| `LRANGE ... 0 1` | `red`, `green` |
| `LRANGE ... 1 2` | `green`, `blue` |
| `LRANGE ... -2 -1` | `blue`, `yellow` |
| `LRANGE ... 0 -1` | Entire list in left → right order |

Unlike many Java APIs that use a `[from, to)` interval, the `stop` parameter of Redis `LRANGE` **is included in the result**. Therefore `LRANGE key 0 9` can return up to 10 elements.

Out-of-bounds indices are generally handled by clamping to the readable range; an empty range returns an empty list. For large lists, avoid `LRANGE key 0 -1` on hot paths because it can transfer too much data.

### 4.3. LLEN and the difference between length and position

```redis
LLEN demo:list:colors
```

Returns `4` in the example above. `LLEN` is the actual number of elements currently present, not the last index; the last index is `3`. If the key does not exist, `LLEN` returns `0`. If the key exists but holds a different data type, the command returns a type error (`WRONGTYPE`).

**Do not call `LLEN` and assume the List will not change before the next operation.** Two clients may push/pop between the check command and the pop command. If you want to grab available work, use the appropriate pop command and handle nil; if you need to wait, use a blocking command.

## 5. Stack (LIFO): Last In, First Out

A stack is a **last in, first out** structure: the element inserted last is retrieved first. In Redis, you can choose the pair `LPUSH` + `LPOP` (or `RPUSH` + `RPOP`).

```mermaid
flowchart LR
    A["push: task-1"] --> B["push: task-2"]
    B --> C["push: task-3"]
    C --> D["List: task-3 | task-2 | task-1"]
    D --> E["LPOP → task-3 first"]
```

Example:

```redis
DEL demo:stack
LPUSH demo:stack task-1
LPUSH demo:stack task-2
LPUSH demo:stack task-3
LRANGE demo:stack 0 -1
LPOP demo:stack
LPOP demo:stack
```

After three `LPUSH` calls, the List in left-to-right order is `[task-3, task-2, task-1]`. The next two `LPOP` calls return `task-3` and then `task-2`.

A stack fits certain operation history models, "newest-first" prioritized work, or order-reversing buffers. However, it is not naturally suited for work queues that require processing in first-come order.

## 6. Queue (FIFO): First In, First Out

A queue is a **first in, first out** structure: the element inserted first is retrieved first. A simple convention:

- Producer adds work on the **right** using `RPUSH`.
- Consumer retrieves work from the **left** using `LPOP` or `BLPOP`.

```mermaid
flowchart LR
    P["Producer"] -->|"RPUSH task-1, task-2, task-3"| Q["List: task-1 | task-2 | task-3"]
    Q -->|"LPOP"| C["Consumer receives task-1"]
```

Example:

```redis
DEL demo:queue
RPUSH demo:queue task-1 task-2 task-3
LRANGE demo:queue 0 -1
LPOP demo:queue
LRANGE demo:queue 0 -1
```

The result of `LPOP` is `task-1`; the remaining List is `[task-2, task-3]`.

An equivalent convention is `LPUSH` on the left and `RPOP` on the right. The key is that **producer and consumer agree on the two ends**. If you use `RPUSH` and `RPOP` on the same side, the operation behaves as LIFO instead.

### 6.1. FIFO according to which order?

Redis processes commands received by the server in a deterministic order, but multiple concurrent producers may be interleaved according to network scheduling. FIFO here means **the order of elements currently in the List**, not a system guarantee of absolute order by when a user clicked a button on their device or when data was created across different machines.

If two consumers pull work concurrently, each `LPOP` is atomic and will not return **the exact same element at the same position** to two pop commands. However, **processing completion** times can invert: task-2 may finish before task-1 even though it was popped later. If business logic requires strict completion ordering, you must add coordination, a sequential consumer, or an appropriate processing design.

## 7. Deque: Operations at Both Ends

A **deque** (*double-ended queue*) is a list that allows adding and removing elements at both the left and right ends. Redis List provides direct double-ended operations:

```redis
DEL demo:deque
LPUSH demo:deque left-A
RPUSH demo:deque right-B
LPUSH demo:deque left-C
LRANGE demo:deque 0 -1
LPOP demo:deque
RPOP demo:deque
```

Progression:

```text
LPUSH left-A   -> [left-A]
RPUSH right-B  -> [left-A, right-B]
LPUSH left-C   -> [left-C, left-A, right-B]
LPOP           -> retrieves left-C
RPOP           -> retrieves right-B
Remaining      -> [left-A]
```

A deque is useful when multiple consumption modes are needed or when different meanings are attached to the two ends. However, having multiple components use different ends requires a clear convention; otherwise, ordering can become very unpredictable.

## 8. Empty Lists and Blocking Commands

`LPOP`/`RPOP` return nil when the list has no elements. A simple but inefficient way to wait for work is a loop calling `LPOP` repeatedly:

```text
while true:
    job = LPOP queue
    if job is nil:
        sleep(100 ms)
```

A polling loop generates extra requests and forces the application to choose a wait interval, easily causing latency or wasting resources. Redis provides **blocking pop** commands so clients can wait for an element to appear:

```redis
BLPOP demo:queue 5
BRPOP demo:queue 5
```

- `BLPOP` waits and pops the **left** element.
- `BRPOP` waits and pops the **right** element.
- The last argument is the timeout in seconds; `0` means **wait indefinitely** at the command level.
- When an element is available, the response contains the **key name** and the **popped value**.
- When the timeout expires without receiving an element, the result is nil.

Example run in **two separate redis-cli sessions**:

**Terminal 1 — consumer:**

```redis
BLPOP demo:queue 10
```

**Terminal 2 — producer (before the consumer times out):**

```redis
RPUSH demo:queue "job-202"
```

The consumer receives output similar to:

```text
1) "demo:queue"
2) "job-202"
```

If the producer sends too late, the consumer returns nil and can call `BLPOP` again. Because the waiting command occupies the connection while blocking, the application must manage pools and timeouts carefully; do not arbitrarily share a blocking connection for all other operations.

### 8.1. Blocking does not mean durable messaging

Once `BLPOP` returns an element, that element has already been **removed from the List**. If the consumer crashes after popping but before saving the processing result, the job can be lost from the queue. Reconnecting automatically does not put the element back. Therefore, `BLPOP` fits **simple queues** but does not inherently provide a processing *acknowledgment* mechanism.

For work that must not be lost, consider a List with a processing list and recovery mechanism, Redis Streams consumer groups, or a message broker designed for those requirements.

## 9. Keeping a List at a Bounded Size

Lists are convenient for recent action history or a list of the 100 latest events. Suppose we want to keep at most the **10 latest elements** and always insert on the left:

```redis
LPUSH recent:user:1001 "view:product:42"
LTRIM recent:user:1001 0 9
LRANGE recent:user:1001 0 -1
```

`LTRIM key start stop` keeps elements within the specified range and **deletes those outside it**. The command above keeps at most 10 elements at indices 0 through 9, corresponding to the 10 most recently added events when using `LPUSH`.

If the system always uses `RPUSH` on the right, you can use:

```redis
RPUSH recent:user:1001 "view:product:42"
LTRIM recent:user:1001 -10 -1
```

The goal here is to keep the **last 10 elements on the right**.

**Concurrency note:** sending `LPUSH` and `LTRIM` as two separate commands is not a complete atomic operation. Another client may insert data between the two commands, causing the trim result to differ from what was intended. If you need to enforce the limit strictly when multiple producers write concurrently, combine the pair of commands in a Lua script or appropriate transaction, and check results on network errors as well.

### 9.1. LTRIM and TTL

`LTRIM` modifies **the elements inside the List**, not the expiration of individual elements. Normal TTL is still set at the **Redis key level**:

```redis
LPUSH recent:user:1001 first
EXPIRE recent:user:1001 3600
LPUSH recent:user:1001 second
TTL recent:user:1001
```

`LPUSH` into an existing List normally **does not clear the existing TTL**. The entire list expires at once when the key reaches its expiry time, rather than each entry expiring 1 hour after it was added.

If `LTRIM` removes all elements, the List key can disappear. If you want each event to have its own expiration, you need another model or to attach timestamps and remove items according to business logic.

## 10. Mid-List Operations and Performance Limits

Redis also has commands to access or modify by position or by value:

| Command | Meaning | Notes |
| --- | --- | --- |
| `LINDEX key index` | Read element at position | Reading far from the ends may require traversing many elements |
| `LSET key index value` | Replace value at position | Positions may shift between commands |
| `LINSERT key BEFORE/AFTER pivot value` | Insert before/after a pivot value | Finds pivot by value, not by unique ID |
| `LREM key count value` | Remove elements matching value | Count specifies quantity and scan direction |
| `LPOS key value` | Find element position by value | Can be expensive in long Lists |
| `LTRIM key start stop` | Keep a slice, discard the rest | Modifies List contents |
| `LRANGE key start stop` | Read a slice | Large slices produce large responses |
| `LLEN key` | Count elements | Typically fast, does not need to traverse the whole list to return length |

Redis optimizes operations at both ends of the list. Execution time of `LPUSH`, `RPUSH`, `LPOP`, and `RPOP` for a single element is typically around **O(1)**; operations at deep positions, value searches, or large range reads can scale with the List length or the number of returned elements. Therefore:

- If you frequently insert/delete in the middle or randomly access millions of positions, List may not be the optimal choice.
- If you only need the 20 most recent activities, do not read the entire long List with `LRANGE 0 -1`.
- If you need lookup by ID, use a Hash or separate key as a secondary index, with a clear consistency maintenance mechanism.
- If you need ordering by score/priority/event time, consider a Sorted Set; List itself does not sort by timestamp.

### 10.1. Duplicate elements complicate value-based commands

```redis
RPUSH demo:duplicates A B A C A
LREM demo:duplicates 1 A
LRANGE demo:duplicates 0 -1
```

`LREM ... 1 A` removes **the first element equal to A when scanning from left to right**; the remaining result is `[B, A, C, A]`. Using `LREM ... -1 A` scans from right to left and removes one matching element on the right. `count = 0` removes all matching elements.

This shows that if a List stores two distinct jobs with the same payload string, "acking a job by deleting an element with the same value" can accidentally delete **the wrong duplicate**. A reliable queue requires a unique job identifier or a separate processing design.

## 11. Atomic Operations and Connection Failures

Each `LPUSH`, `RPUSH`, `LPOP`, or `RPOP` command is executed by Redis as an atomic command operation. For example, two consumers sending `LPOP` nearly simultaneously will not both receive the exact **same element** from a position that was removed. However, a sequence of multiple commands is not atomic by default:

```text
Client A: LLEN queue -> 1
Client B: LPOP queue -> job-1
Client A: LPOP queue -> nil
```

`LLEN = 1` is only true at the moment Redis processes the measurement. You cannot conclude that a job will definitely be popped afterward.

When using a List as a queue, distinguish at least three scenarios:

1. **The command was never sent to Redis:** the application may resend if there is solid proof it was not sent.
2. **The command may have executed but the response was lost:** it is unknown whether `LPOP` already removed the element or `RPUSH` already added it.
3. **The command succeeded and the client received the response:** the application knows Redis processed the command on the responding server, though data survival after restart/failover still depends on persistence and replication.

If `RPUSH queue job-1` already added the element but the response was lost, retrying `RPUSH` can create **two copies** of `job-1`. If `LPOP` already removed the job but the response was lost, retrying `LPOP` may retrieve **the next job**, breaking the link between request and result.

**Do not apply unconditional retries to push/pop commands simply because the client timed out.** For data requiring accuracy, use job IDs, duplicate-processing prevention, business state, and recovery rules when an operation outcome is ambiguous.

## 12. From Simple Queues to Recoverable Processing

For queues that need to avoid losing jobs when a consumer crashes, Redis supports **atomically** moving elements **between two Lists** via `LMOVE`; the blocking variant is `BLMOVE` (supported in modern Redis versions, starting from Redis 6.2).

Concept:

```mermaid
flowchart LR
    P["Producer"] -->|"RPUSH"| R["jobs:ready"]
    R -->|"LMOVE RIGHT LEFT"| W["jobs:processing"]
    W --> C["Consumer processes"]
    C -->|"complete: ack/remove"| X["Completed"]
    W -->|"recover expired job"| R
```

Illustrative workflow:

```redis
RPUSH jobs:ready "job-001" "job-002"
LMOVE jobs:ready jobs:processing LEFT RIGHT
LRANGE jobs:ready 0 -1
LRANGE jobs:processing 0 -1
```

If the producer uses `RPUSH` (oldest job on the left), `LMOVE ... LEFT RIGHT` takes the oldest job from the left head of the waiting queue and inserts it at the right tail of the processing list. Redis performs the pop and push to the other list in a single command, avoiding the gap that could lose an element between two separate pop and push commands.

When the consumer finishes business processing and has reliable proof, it can acknowledge by managing the processing list, such as `LREM jobs:processing 1 "job-001"` **if the job content is a unique identifier**, with concurrency rules and no indistinguishable duplicates. In real systems, recovery also needs lease/timeout timestamps, processing state, deduplication, and reconciliation mechanisms.

Notes:

- `LMOVE` protects the **two-List move** step; it does not turn all external work outside Redis into a single transaction.
- If a consumer completes the business side effect and crashes before acknowledging, the job may be processed again; idempotency is required.
- If a consumer hangs, the job remains in `jobs:processing`; a process is needed to inspect and return it to the queue in a controlled way.
- If a timeout occurs before the client receives the `LMOVE` result, the client must reconcile state; blind retry could move the next job.
- With Redis Cluster, both keys of `LMOVE` must reside in **the same hash slot**; you can use a key convention like `jobs:{tenant42}:ready` and `jobs:{tenant42}:processing`.

If you want to simultaneously **wait** for a job and move it, you can use:

```redis
BLMOVE jobs:{tenant42}:ready jobs:{tenant42}:processing LEFT RIGHT 5
```

The parameter `5` is the maximum wait time in seconds. For workflows requiring consumer groups, message IDs, pending tracking, and redelivery, **Redis Streams** generally provide a better-suited mechanism than building a reliable queue solely from Lists.

## 13. TTL, Memory, Redis Cluster, and Model Limitations

### 13.1. TTL applies to the **entire List**

```redis
RPUSH demo:temporary "a" "b"
EXPIRE demo:temporary 600
TTL demo:temporary
```

The expiration here belongs to the Redis key `demo:temporary`. When it expires, **the entire List** becomes invalid; Redis does not set separate 10-minute TTLs for `"a"` or `"b"`.

Adding or removing elements in an existing List normally **preserves** the key's TTL. When the last element is popped, the List becomes empty and the key is removed. If the program needs an individual lifecycle for each job or log entry, it must store a timestamp/expiry in the payload and handle it appropriately, or choose another data structure.

### 13.2. Redis Cluster distributes by key

An entire Redis List resides under **a single Redis key**, so the List belongs to one hash slot and is served by the node owning that slot. Redis Cluster does not automatically split the elements of a single List across multiple shards.

If a queue has very high traffic, a single key can become a hotspot. You may need to partition by tenant, work group, hash tag, or another queue design. Partitioning in turn means **global** FIFO order is no longer simple; each partition can maintain its own order.

### 13.3. Performance and element size

Redis uses an optimized internal organization for operations at both ends of a List; modern versions use structures such as quicklist with nodes holding packed data. These details can vary by version and configuration, so applications should rely on **command contracts and actual measurements**.

Some principles:

- Keep payloads moderate; very large elements increase network, memory, and serialization costs.
- Avoid reading an entire large queue with `LRANGE 0 -1` just to check for work; `LLEN` suffices for counting, and `LPOP`/`BLPOP` suffices for fetching work.
- When bounded history is needed, use `LTRIM` appropriately so memory does not grow unbounded.
- Set appropriate `maxmemory` and eviction policies. Redis may evict keys based on memory policy, so do not assume an in-Redis queue is an unconditionally durable source of truth.
- Evaluate replication/persistence, restarts, and failover if jobs must not be lost.

## 14. Example with Java and Lettuce

This example uses Lettuce and a test Redis running at `localhost:6379`. Library and connection management must be configured appropriately in a real project.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

public final class RedisListDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "demo:java:list";

            redis.del(key); // Only for demo key in test environment

            Long length = redis.rpush(key, "task-1", "task-2", "task-3");
            List<String> snapshot = redis.lrange(key, 0, -1);
            String first = redis.lpop(key);
            Long remaining = redis.llen(key);

            System.out.println("Length after push: " + length); // 3
            System.out.println("Before pop: " + snapshot);      // [task-1, task-2, task-3]
            System.out.println("Popped: " + first);            // task-1
            System.out.println("Remaining: " + remaining);     // 2
        } finally {
            client.shutdown();
        }
    }
}
```

Here:

1. `rpush` adds elements in input order on the right, suitable for FIFO when the consumer uses `lpop`.
2. `lrange(key, 0, -1)` reads the entire List, suitable only for small examples; in practice you must bound the range.
3. `lpop` deletes the retrieved element, so the earlier `lrange` result is only a **snapshot at read time**.
4. `llen` returns the element count at the time Redis processes the command, without locking the list to reserve work for another thread.
5. Real application configuration must handle timeouts, reconnects, authentication, and TLS; do not create a new RedisClient per job.

### 14.1. What should you watch out for when writing a consumer?

If using `BLPOP` in Java, the program typically must manage a dedicated waiting connection, an appropriate timeout, and a clean worker shutdown lifecycle. Do not continuously call blocking operations on a shared connection serving latency-sensitive requests. If Redis stops responding or the connection drops, handle the exception **without concluding that the pop command definitely did not run**.

When jobs have business value, keep stable job IDs, persist reconcilable processing state, and only mark "processing complete" once the actual side effect is confirmed. This is more important than choosing a convenient List API.

## 15. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Using `LPUSH A B C` and expecting `[A,B,C]` | Order is reversed | Remember each value goes to the left head; use `RPUSH` to preserve input order |
| Using `RPUSH` and `RPOP` for FIFO | Retrieves newest element first | Use opposite ends: `RPUSH` + `LPOP` |
| Calling `LPOP` just to "peek" | Element is removed | Use `LINDEX` or `LRANGE` |
| Treating `LLEN > 0` as a guarantee a pop will succeed | Race condition with other consumers | Pop and handle nil; use blocking when waiting is needed |
| Assuming List automatically deduplicates | Two jobs with identical payload are still added twice | Assign request/job IDs and deduplicate at the business layer |
| Calling `LRANGE 0 -1` on a huge List | Wastes network, CPU, memory, and latency | Read only the needed slice, or paginate/redesign |
| Setting TTL on the entire List while thinking each element expires individually | New jobs also disappear when key expires | Design per-element expiry in the business layer or suitable structure |
| Retrying `RPUSH` or `LPOP` after an ambiguous timeout | Duplicate job or accidentally popping the next job | Handle ambiguous states explicitly, apply idempotency/reconciliation |
| Using `BLPOP` as an ack system | Consumer crash loses the job from the queue | Use a processing list with recovery or Streams |
| Using a single List for very high load on Cluster | One key creates a hotspot | Partition or choose a suitable queueing solution |

## 16. Practice Exercises

### Exercise 1 — Predict push order

Given a list that initially does not exist:

```redis
LPUSH x A B
RPUSH x C D
LPUSH x E
LRANGE x 0 -1
```

**Answer:** `[E, B, A, C, D]`.

Explanation: `LPUSH x A B` produces `[B, A]`; `RPUSH x C D` produces `[B, A, C, D]`; `LPUSH x E` puts `E` at the left head.

### Exercise 2 — Identify FIFO or LIFO

A service calls `LPUSH jobs j1` then `LPUSH jobs j2`, and the consumer calls `LPOP jobs`. Which job does the consumer receive first?

**Answer:** `j2`. This is LIFO because both insertion and retrieval happen at the same end. To get `j1` first, either change the consumer to `RPOP` or the producer to `RPUSH`.

### Exercise 3 — Negative indices and inclusive range

Suppose `LRANGE k 0 -1` returns `[a, b, c, d, e]`. Determine:

- `LINDEX k -1`.
- `LRANGE k 1 3`.
- `LRANGE k -3 -1`.
- `LLEN k`.

**Answer:** `e`; `[b,c,d]`; `[c,d,e]`; `5`.

### Exercise 4 — Keep the 3 most recent items

An application adds events `m1`, `m2`, `m3`, `m4` over time. Write commands to keep at most the three newest events using `LPUSH`.

**Reference answer:**

```redis
LPUSH recent m1
LTRIM recent 0 2
LPUSH recent m2
LTRIM recent 0 2
LPUSH recent m3
LTRIM recent 0 2
LPUSH recent m4
LTRIM recent 0 2
LRANGE recent 0 -1
```

The result is `[m4,m3,m2]`. In a multi-producer system, bundle `LPUSH` and `LTRIM` using an appropriate atomic mechanism.

### Exercise 5 — Job loss after pop

A consumer receives `job-1` via `BLPOP`, then the process crashes before saving the result to the database. Does Redis still keep `job-1` in the waiting List?

**Answer:** No. `BLPOP` retrieves and removes the element. To recover, you need a processing/ack pattern, or consider Redis Streams and consumer groups.

### Exercise 6 — Do multiple consumers guarantee FIFO completion?

Consumer A pops `job-1`, consumer B pops `job-2`, and B finishes processing before A. Does this violate Redis's pop order?

**Answer:** No. Redis maintains the order of **popping from the List**; business completion time happens outside the pop operation and can differ. Ordering completion requires another coordination mechanism.

### Exercise 7 — TTL of a List

After `RPUSH q A` and `EXPIRE q 60`, the application runs `RPUSH q B` at second 30. Does element B get its own extra 60 seconds of TTL?

**Answer:** No. TTL belongs to key `q`, not to elements. Normally `RPUSH` does not extend TTL, so the entire List expires at the originally set time unless another command modifies the expiration.

## 17. Checklist Before Using Redis List

- [ ] Clearly defined left and right ends, producer/consumer convention, FIFO vs. LIFO.
- [ ] Do not confuse `LPUSH` with multiple values with `RPUSH` insertion order.
- [ ] Distinguished read operations (`LINDEX`, `LRANGE`, `LLEN`) from pop-and-remove operations (`LPOP`, `RPOP`).
- [ ] Understood negative indices and that `stop` in `LRANGE` is **inclusive**.
- [ ] Recognized that List allows duplicate elements; use job IDs when identifying work items.
- [ ] Bounded List size or established an appropriate cleanup policy.
- [ ] Avoided checking `LLEN` and assuming elements will still be there for subsequent commands.
- [ ] For queues, evaluated differences between polling, blocking, and acknowledged processing guarantees.
- [ ] Accounted for impacts of timeouts, retries, restarts, and failover on push/pop commands.
- [ ] Understood **whole-List** TTL, single-key/slot constraint in Redis Cluster, and hotspot risks.
- [ ] If consumer groups or pending message tracking are needed, evaluated Redis Streams before building custom logic.

**Key takeaway:** A Redis List is **an ordered sequence that allows duplicates and supports fast operations at both ends**. `LPUSH`/`RPUSH` determine which end elements are added to; `LPOP`/`RPOP` determine which end they are popped from. From these four commands you can build simple stacks, queues, and deques. When scaling to a real job processing system, you must explicitly design durability, deduplication, failure recovery, and multi-consumer coordination.
