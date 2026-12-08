# LPUSH, RPUSH, LPOP, and RPOP in Redis List

## 1. Lesson Objectives

A Redis **List** stores an ordered sequence of elements under a single key. Each element is a byte string (Redis string), so it can hold UTF-8 text, numbers represented as strings, serialized JSON, or binary data. Unlike a Redis Set, a List **allows duplicate elements** and preserves the order produced by insert and remove operations.

In the **List** chapter of the Redis module, the four most important commands for operating at both ends of a list are:

- `LPUSH`: insert one or more elements at the **left end**.
- `RPUSH`: insert one or more elements at the **right end**.
- `LPOP`: retrieve and simultaneously **remove** the element at the left end.
- `RPOP`: retrieve and simultaneously **remove** the element at the right end.

Understanding the exact left/right directions helps design FIFO queues, LIFO stacks, double-ended queues, and small buffers. Combining these commands with TTL, capacity control, and a Java client also helps prevent task loss when deploying real systems.

**Goals after this lesson:** be able to trace the List state after a sequence of commands, predict return values, understand handling when a key does not exist, distinguish single atomic operations from multi-step workflows, and choose the right structure when reliable task processing is required.

## 2. Mental Model: Left, Right, and Indices

Suppose a List stores elements from left to right:

```text
Key: demo:list:orders              TYPE = list

LEFT / HEAD                                     RIGHT / TAIL
    |                                               |
    v                                               v
  +---------+      +---------+      +---------+
  | order-A | ---> | order-B | ---> | order-C |
  +---------+      +---------+      +---------+
  index 0           index 1           index 2
  index -3          index -2          index -1

LPUSH  -> add on the left        RPUSH -> add on the right
LPOP   <- pop/remove from left   RPOP  <- pop/remove from right
```

"Left" and "right" are **logical positions in the List**, unrelated to network addresses, shard placement, or the left/right side of a user interface. Redis does not inherently define left-side elements as "older" or "newer": that depends on how the application inserts data.

Supporting inspection commands:

```redis
RPUSH demo:list:orders order-A order-B order-C
LRANGE demo:list:orders 0 -1
LLEN demo:list:orders
TYPE demo:list:orders
```

If the key does not exist initially, `RPUSH` returns `3`. `LRANGE ... 0 -1` displays `order-A`, `order-B`, `order-C` in left-to-right order; `LLEN` is `3` and `TYPE` is `list`.

**Important convention:** List indices start at 0 at the left end; `-1` is the last element at the right end. `LRANGE key 0 -1` is used to view the whole list in small examples. For long Lists in production, avoid continuously reading the entire list because the returned payload can be very large.

## 3. Quick Comparison of the Four Commands

| Command | Syntax | Direction | Return value | Complexity |
| --- | --- | --- | --- | --- |
| `LPUSH` | `LPUSH key element [element ...]` | Add to **left** | List length **after insertion** | O(N) for N elements added |
| `RPUSH` | `RPUSH key element [element ...]` | Add to **right** | List length **after insertion** | O(N) for N elements added |
| `LPOP` | `LPOP key [count]` | Pop and remove from **left** | Element or array of elements; nil if key missing | O(N) for N elements actually popped |
| `RPOP` | `RPOP key [count]` | Pop and remove from **right** | Element or array of elements; nil if key missing | O(N) for N elements actually popped |

When `LPOP`/`RPOP` are called without `count`, N = 1 so complexity is O(1). The optional `count` argument is available in Redis **6.2 and later**. When using older Redis versions, the pop commands in this lesson only accept `key`, so check server version and client APIs before applying the multi-element syntax.

Common point of confusion: `LPUSH`/`RPUSH` return the **length after insertion**, not the number of elements just added. Conversely, `LPOP`/`RPOP` return the **popped data**, not the remaining length.

## 4. LPUSH: Adding Elements to the Left End

### 4.1. Syntax

```redis
LPUSH key element [element ...]
```

Redis inserts each element at the **left end** of the List. If the key does not exist, Redis creates a new List. If the key already exists and has type `list`, Redis prepends to the existing List. If the key has another type such as `string` or `hash`, the command returns `WRONGTYPE`.

Example starting with a new key:

```redis
DEL demo:list:lpush
LPUSH demo:list:lpush A
LPUSH demo:list:lpush B
LPUSH demo:list:lpush C
LRANGE demo:list:lpush 0 -1
LLEN demo:list:lpush
```

After three insertions, the List from left to right is:

```text
[C, B, A]
```

The `LPUSH` calls return lengths `1`, `2`, and `3` respectively; `LLEN` returns `3`.

### 4.2. LPUSH with multiple elements in one command

```redis
DEL demo:list:lpush-multi
LPUSH demo:list:lpush-multi A B C
LRANGE demo:list:lpush-multi 0 -1
```

Result:

```text
[C, B, A]
```

**Why is the order reversed?** Redis inserts `A` on the left, then inserts `B` to the left of `A`, and finally inserts `C` to the left of both. This is the intentional order of `LPUSH`, not a display bug in `LRANGE`.

If the List currently contains `[X, Y]`, the command:

```redis
LPUSH demo:list:existing A B
```

yields `[B, A, X, Y]`, **provided** `demo:list:existing` was previously initialized to `[X, Y]`. This command adds two elements so the length increases by two, but the return value is the **total** length of the List.

### 4.3. When should you use LPUSH?

`LPUSH` is suitable when you want newly added elements to appear on the left, for example:

- Recording an event sequence in **newest-first** order to read the leading elements with `LRANGE key 0 9`.
- Building a stack using the pair `LPUSH` and `LPOP`.
- Building a FIFO queue if the consumer uses `RPOP` at the opposite end.

If the application needs "add only when the List already exists", look at `LPUSHX`; regular `LPUSH` can **create a new key**. This matters when operating on keys that have been deleted or expired.

## 5. RPUSH: Adding Elements to the Right End

### 5.1. Syntax

```redis
RPUSH key element [element ...]
```

`RPUSH` appends elements sequentially to the **right end**. If the key does not exist, the command creates a new List; if the key is a List, it appends to the tail. Any other data type causes `WRONGTYPE`.

```redis
DEL demo:list:rpush
RPUSH demo:list:rpush A B C
LRANGE demo:list:rpush 0 -1
LLEN demo:list:rpush
```

Result from left to right:

```text
[A, B, C]
```

`RPUSH` returns `3` because the list now has three elements.

Continuing:

```redis
RPUSH demo:list:rpush D E
LRANGE demo:list:rpush 0 -1
```

The List becomes `[A, B, C, D, E]` and `RPUSH` returns `5`. Compared to `LPUSH`, the argument order is preserved when viewed from left to right for the newly appended portion.

### 5.2. Choosing LPUSH or RPUSH?

If a source batch is ordered `A, B, C` and the application needs to store the same order when reading `LRANGE 0 -1`, `RPUSH key A B C` is usually more intuitive. If you want the newest element to appear at the front of the list, `LPUSH` is more convenient.

These two commands differ only in **insertion position**. Both allow duplicate elements, do not block duplicate IDs, do not validate schemas, and do not automatically set a TTL on a new key.

## 6. LPOP: Retrieve and Remove from the Left End

### 6.1. Syntax and single-element example

```redis
LPOP key [count]
```

`LPOP` retrieves the leftmost element **and simultaneously removes it from the List** in a single Redis command.

```redis
DEL demo:list:lpop
RPUSH demo:list:lpop A B C
LPOP demo:list:lpop
LRANGE demo:list:lpop 0 -1
LLEN demo:list:lpop
```

`LPOP` returns `A`. The List remains `[B, C]` and `LLEN` is `2`.

If the application only wants to **peek** at the first element without removing it, use `LINDEX key 0` or `LRANGE key 0 0`. `LPOP` is a **destructive consumption** operation, so testing it in a real environment can remove elements from a live queue.

### 6.2. LPOP with count (Redis 6.2+)

```redis
DEL demo:list:lpop-batch
RPUSH demo:list:lpop-batch A B C D
LPOP demo:list:lpop-batch 2
LRANGE demo:list:lpop-batch 0 -1
```

`LPOP ... 2` returns elements in the order popped from the left: `[A, B]`; the List retains `[C, D]`. If `count` exceeds the number of available elements, Redis returns at most the elements that actually exist.

**Different response shapes:** when calling `LPOP key`, Redis returns **a bulk string** (or nil). When calling `LPOP key count`, Redis returns **an array** of elements (or nil if the key does not exist). Therefore, Java/client APIs must handle the exact return type for each variant.

### 6.3. Empty List or non-existent key

```redis
DEL demo:list:missing
LPOP demo:list:missing
LLEN demo:list:missing
EXISTS demo:list:missing
```

For a non-existent key, `LPOP` returns nil, `LLEN` returns `0`, and `EXISTS` returns `0`. Redis does not keep an empty List: when the last element is popped, **the List key is deleted**.

Example:

```redis
RPUSH demo:list:last-item ONLY
LPOP demo:list:last-item
TYPE demo:list:last-item
```

After `LPOP`, `TYPE` returns `none`. If a client inserts new items later, `LPUSH` or `RPUSH` creates a fresh List.

## 7. RPOP: Retrieve and Remove from the Right End

### 7.1. Syntax and example

```redis
RPOP key [count]
```

`RPOP` retrieves and removes the **rightmost** element. Rules for missing keys, `WRONGTYPE`, deleting the key when the last element is popped, and the `count` argument mirror `LPOP`.

```redis
DEL demo:list:rpop
RPUSH demo:list:rpop A B C
RPOP demo:list:rpop
LRANGE demo:list:rpop 0 -1
```

`RPOP` returns `C`; the List retains `[A, B]`.

### 7.2. RPOP with count (Redis 6.2+)

```redis
DEL demo:list:rpop-batch
RPUSH demo:list:rpop-batch A B C D
RPOP demo:list:rpop-batch 2
LRANGE demo:list:rpop-batch 0 -1
```

`RPOP ... 2` returns elements in the order popped from **right to left**: `[D, C]`; the List retains `[A, B]`.

Comparison starting from initial List `[A, B, C, D]`:

| Command | Elements received | Remaining List |
| --- | --- | --- |
| `LPOP key` | `A` | `[B, C, D]` |
| `RPOP key` | `D` | `[A, B, C]` |
| `LPOP key 2` | `[A, B]` | `[C, D]` |
| `RPOP key 2` | `[D, C]` | `[A, B]` |

Each row in the table is an **independent case**, all starting from `[A, B, C, D]`. Do not execute all four commands sequentially on the same key and expect the table's outputs.

## 8. Combining Commands for FIFO, LIFO, and Double-Ended Queues

### 8.1. FIFO: First In, First Out

**FIFO** (*First In, First Out*) fits cases where tasks should be processed in the order they were added. Either pair of opposite-end operations creates FIFO:

| Producer inserts at | Consumer pops from | Consumption order |
| --- | --- | --- |
| `RPUSH` (right) | `LPOP` (left) | Elements added earlier are popped earlier |
| `LPUSH` (left) | `RPOP` (right) | Elements added earlier are popped earlier |

Queue example using `RPUSH` and `LPOP`:

```redis
DEL demo:list:queue
RPUSH demo:list:queue job-101
RPUSH demo:list:queue job-102
RPUSH demo:list:queue job-103
LRANGE demo:list:queue 0 -1
LPOP demo:list:queue
LPOP demo:list:queue
LRANGE demo:list:queue 0 -1
```

Initially `LRANGE` is `[job-101, job-102, job-103]`; two `LPOP` calls return `job-101` and `job-102` respectively; the List retains `[job-103]`.

With multiple producers, Redis executes each push command atomically, but **the order across producers** depends on when commands are actually processed by Redis, not necessarily when events occurred on each client machine. If global business ordering is required, you must define explicit ordering criteria and enforcement mechanisms.

### 8.2. LIFO: Last In, First Out

**LIFO** (*Last In, First Out*) is the stack model. You can insert and pop at **the same end**:

| Insert | Pop | Example |
| --- | --- | --- |
| `LPUSH` | `LPOP` | Stack using the left end |
| `RPUSH` | `RPOP` | Stack using the right end |

```redis
DEL demo:list:stack
LPUSH demo:list:stack step-1
LPUSH demo:list:stack step-2
LPUSH demo:list:stack step-3
LPOP demo:list:stack
LPOP demo:list:stack
```

Two `LPOP` calls return `step-3` then `step-2`, strictly last in, first out.

### 8.3. Deque: operating at both ends

List is suitable for **deque** (*double-ended queue*) problems when an application needs to insert and pop at both ends:

```redis
DEL demo:list:deque
RPUSH demo:list:deque middle
LPUSH demo:list:deque urgent
RPUSH demo:list:deque regular
LRANGE demo:list:deque 0 -1
LPOP demo:list:deque
RPOP demo:list:deque
```

Before popping: `[urgent, middle, regular]`. `LPOP` retrieves `urgent`, `RPOP` retrieves `regular`, leaving `[middle]`.

Do not use List as a **general-purpose priority queue** if you need to select the highest-priority element by numeric score among thousands of items. Redis **Sorted Set** or a dedicated priority queue mechanism may be better suited.

## 9. Edge Cases and Return Values

Push and pop operations produce different results when a key does not exist or has the wrong type:

| Scenario | `LPUSH` / `RPUSH` | `LPOP` / `RPOP` |
| --- | --- | --- |
| Key does not exist | Creates List, adds elements; returns new length | Nil, does not create key |
| Key is a List with elements | Adds at respective end; returns new length | Returns popped element and removes it |
| Only one element remains | After push, List still exists | Pops last element and deletes List key |
| Existing key is String/Hash/Set | `WRONGTYPE` | `WRONGTYPE` |
| List contains two identical values | Still allows adding duplicates | Each pop consumes only the element at the respective end |

Duplicate elements example:

```redis
DEL demo:list:duplicates
RPUSH demo:list:duplicates A A B
LLEN demo:list:duplicates
LPOP demo:list:duplicates
LRANGE demo:list:duplicates 0 -1
```

Initial `LLEN` is `3`; `LPOP` retrieves only **one** `A`; the List retains `[A, B]`. Redis Lists do not automatically deduplicate like Sets.

Wrong type example:

```redis
SET demo:list:wrongtype "text-value"
LPUSH demo:list:wrongtype A
```

`LPUSH` returns `WRONGTYPE`. If this is a shared key in production, review naming conventions and writer code rather than automatically deleting the key to "fix" the type error without identifying ownership.

## 10. Atomicity, Concurrency, and Processing Guarantee Limits

### 10.1. Each List command is atomic

A single `RPUSH key A B C` is **one command**: the elements are inserted according to the described behavior without another Redis command interleaving inside it. Likewise, each `LPOP` or `RPOP` atomically retrieves and removes an element, so two consumers executing two successful pop commands on the same key **will not both receive the same single List element**.

However, this does not guarantee that work outside Redis completes successfully:

```text
Producer: RPUSH queue job-101
Consumer: LPOP queue -> job-101
Consumer: processing job-101 ...
Consumer: process terminated before recording completion
```

After `LPOP`, `job-101` has already left the queue. If the consumer dies before finishing, a plain Redis List **does not put the job back automatically**. Therefore, the `RPUSH`/`LPOP` pair fits simple queues that tolerate this behavior; it **does not inherently provide acknowledgement, retries, or at-least-once processing**.

### 10.2. When is a more reliable queue needed?

If you must avoid losing jobs when a consumer crashes, one option is to **atomically** move elements from a pending queue to a processing List using `LMOVE` (Redis 6.2+):

```redis
LMOVE demo:list:pending demo:list:processing LEFT RIGHT
```

With a producer using `RPUSH pending ...`, `LMOVE ... LEFT RIGHT` takes the oldest job from the left and moves it to the right of the processing List in **one command**. After successful processing, the application needs a step to acknowledge/remove the job from processing and a mechanism to detect/retry stuck jobs. Removing by payload using `LREM` can be ambiguous if payloads repeat; design **unique job IDs**, retry policies, and idempotency.

On Redis Cluster, `LMOVE` touches **two keys** and therefore must satisfy the same-hash-slot requirement. If you need built-in consumer groups, acknowledgements, event history, and replayability, consider **Redis Streams** instead of trying to build a full message broker out of Lists.

### 10.3. Pop is non-blocking

`LPOP` and `RPOP` return nil immediately when the key does not exist, **without waiting for a producer**. If consumers need to wait for new elements, Redis provides blocking commands such as `BLPOP` or `BRPOP`. They have their own timeout semantics and operational considerations; avoid calling `LPOP` in a tight loop with no sleep, as it creates unnecessary network requests and Redis load.

### 10.4. Checking then popping are two separate steps

Example:

```text
Client A: LLEN queue -> 1
Client B: LPOP queue -> job-1
Client A: LPOP queue -> nil
```

`LLEN` is a point-in-time observation; it does not "reserve" an element for a subsequent pop. If you just want to grab a job if available, call `LPOP` directly and handle a nil result; do not rely on `LLEN > 0` as a guarantee of receiving a job.

## 11. TTL and List Lifecycle

A List is a **Redis key**, so its expiration is normally configured at the **key level**. `LPUSH`, `RPUSH`, `LPOP`, and `RPOP` do not automatically assign separate TTLs per element.

```redis
DEL demo:list:ttl
RPUSH demo:list:ttl A B C
EXPIRE demo:list:ttl 300
TTL demo:list:ttl
LPUSH demo:list:ttl NEW
TTL demo:list:ttl
RPOP demo:list:ttl
TTL demo:list:ttl
```

While the List still has elements, normal push/pop commands **preserve the key's expiration timestamp**; `TTL` counts down over time rather than resetting to 300 seconds on every push.

If popping **empties** the List, Redis deletes the key:

```redis
DEL demo:list:ttl-last
RPUSH demo:list:ttl-last ONLY
EXPIRE demo:list:ttl-last 300
LPOP demo:list:ttl-last
EXISTS demo:list:ttl-last
TTL demo:list:ttl-last
RPUSH demo:list:ttl-last NEXT
TTL demo:list:ttl-last
```

`EXISTS` after the pop returns `0`; `TTL` when the key is gone returns `-2`; after `RPUSH` creates a new List without calling `EXPIRE`, `TTL` returns `-1` (the key exists but has no expiration).

This easily causes bugs in temporary buffers/lists: initial pushes may attach a TTL to the key, but once the List empties and is recreated, **the old TTL is gone**. If a List must only live within a time window, design a workflow that attaches TTL on creation or stores deadlines using another appropriate mechanism. Two separate requests `RPUSH` then `EXPIRE` also risk client failure in between; use a transaction/script if business logic requires atomicity for both operations.

**Do not confuse expiration with eviction:** keys can also be removed from memory according to `maxmemory` configuration and eviction policy. Redis Lists do not automatically guarantee task durability across Redis restarts or failovers; review RDB/AOF settings, replication, and system recovery requirements.

## 12. Java with Jedis: Calling LPUSH, RPUSH, LPOP, and RPOP

Java applications can access Lists via **Jedis**. The example below uses Redis at `localhost:6379` in a lab environment and assumes the project has the appropriate Jedis dependency. Real connections require authentication, TLS, pooling, and error handling configured for the environment.

```java
import java.util.List;
import redis.clients.jedis.Jedis;

public class RedisListEndsExample {
    public static void main(String[] args) {
        String queue = "demo:list:java:queue";
        String stack = "demo:list:java:stack";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Clean up demo keys so the example can be re-run
            jedis.del(queue, stack);

            // 1. FIFO: insert on the right, pop from the left
            long size = jedis.rpush(queue, "job-101", "job-102", "job-103");
            System.out.println("Queue size = " + size); // 3
            List<String> queueSnapshot = jedis.lrange(queue, 0, -1);
            System.out.println(queueSnapshot); // [job-101, job-102, job-103]

            String first = jedis.lpop(queue);
            String second = jedis.lpop(queue);
            System.out.println(first);  // job-101
            System.out.println(second); // job-102
            System.out.println(jedis.llen(queue)); // 1

            // 2. LIFO: insert and pop on the left
            jedis.lpush(stack, "step-1");
            jedis.lpush(stack, "step-2");
            jedis.lpush(stack, "step-3");
            System.out.println(jedis.lpop(stack)); // step-3
            System.out.println(jedis.lpop(stack)); // step-2

            // 3. Empty key: lpop/rpop can return null
            String absent = jedis.rpop("demo:list:java:not-existing");
            if (absent == null) {
                System.out.println("No item available");
            }
        }
    }
}
```

Common methods:

| Redis command | Illustrative Jedis method | Typical return type |
| --- | --- | --- |
| `LPUSH key a b` | `jedis.lpush(key, "a", "b")` | `long` new length |
| `RPUSH key a b` | `jedis.rpush(key, "a", "b")` | `long` new length |
| `LPOP key` | `jedis.lpop(key)` | `String` or `null` |
| `RPOP key` | `jedis.rpop(key)` | `String` or `null` |
| `LRANGE key 0 -1` | `jedis.lrange(key, 0, -1)` | `List<String>` |
| `LLEN key` | `jedis.llen(key)` | `long` |

Overloads handling **`count`** for `LPOP`/`RPOP` and their return types vary by Jedis version; check the documentation of the library version in use. If values are binary data, use `byte[]`/codec APIs appropriately, because arbitrary conversion via Java `String` can corrupt raw bytes. If values are JSON, Redis does not deserialize them into Java objects automatically; the application must use an agreed serializer/deserializer.

### 12.1. Naming keys by function

In multi-service systems, use key names with clear ownership:

```text
prod:shop:checkout:pending-jobs
prod:shop:catalog:recent-product-views
prod:payment:reconciliation:pending-batches
```

Do not treat prefixes as an automatic authorization mechanism: client access control, tenant isolation, and sensitive data checks must still be enforced at the appropriate layer. If jobs carry sensitive payloads, design appropriate TTL, access control, persistence, and logging policies.

## 13. Performance, Memory, and Operations

### 13.1. Per-command cost

Pushing or popping a single element at a List end is typically O(1), whereas passing multiple elements in one command costs O(N) for N elements added or popped. Commands like `LRANGE key 0 -1` cost according to the size of the returned slice; avoid fetching an entire long List just to inspect a queue.

Many small elements also consume memory for data and metadata. Redis optimizes List representation internally, but applications should rely on command behavior and measure actual usage rather than assuming a fixed internal encoding.

### 13.2. Do not let a List grow unbounded

`RPUSH` and `LPUSH` do not cap length automatically. If producers generate items faster than consumers process them, a queue can grow continuously, putting pressure on memory, replication, and latency.

For a List used as recent history, you can retain a fixed number of newest elements with `LTRIM`:

```redis
LPUSH demo:list:recent-events event-103 event-102 event-101
LTRIM demo:list:recent-events 0 99
LLEN demo:list:recent-events
```

`LTRIM key 0 99` keeps at most 100 elements on the **left** of the current List. Note that multi-element `LPUSH` reverses argument order as described; if the application needs to preserve chronological appearance order, be consistent in how batches are sent. Sending `LPUSH` and `LTRIM` as two separate commands is not a transaction; when atomic size enforcement is required, use a transaction or script.

For **work queues**, blindly running `LTRIM` to drop old elements can delete unprocessed jobs; instead of trimming blindly, choose appropriate backpressure, retry policies, threshold alerts, and load limits.

### 13.3. Inspecting a List

```redis
TYPE demo:list:queue
LLEN demo:list:queue
LRANGE demo:list:queue 0 9
TTL demo:list:queue
MEMORY USAGE demo:list:queue
```

`TYPE` confirms the type; `LLEN` gives the element count; `LRANGE ... 0 9` views up to 10 leftmost elements; `TTL` shows remaining time if the key has an expiration; `MEMORY USAGE` estimates memory usage for the key if supported by the server/ACL. When multiple consumers run concurrently, observed numbers are only accurate at the instant each command executes.

### 13.4. Redis Cluster and hot keys

Each List is **one key** residing in one hash slot in Redis Cluster. Many producers and consumers operating on a single List key can create a **hot key** on one shard; Redis does not automatically distribute elements of the same List across multiple shards. Under heavy load, you can split queues by domain, tenant, or partition, though splitting across multiple keys requires redefining ordering policies and consumer coordination.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `LPUSH key A B C` produces `[A, B, C]` | Queue/stack read in wrong order | Remember each LPUSH value goes to the left; result is `[C, B, A]` |
| Reading `RPUSH` as "pop from right" | Confuses push and pop | `PUSH` inserts, `POP` retrieves/removes |
| Using `RPUSH` and `RPOP` and calling it FIFO | Actually LIFO | Push at one end, pop from the opposite end for FIFO |
| Treating `LPUSH` return value as number of newly added items | Wrong because it returns total length **after** insertion | Compare with `LLEN` if verification is needed |
| Calling `LPOP` to inspect the first element | Data is removed from the List | Use `LINDEX 0` or `LRANGE 0 0` to inspect |
| Not handling nil when the queue is empty | Application crashes or decodes incorrectly | Handle the empty branch; consider blocking pop |
| Calling `LLEN` then `LPOP` assuming a job is guaranteed | Another consumer may pop first | Call `LPOP` directly and handle the result |
| Assuming `LPOP key 2` returns a single string | Returns a collection/array of elements | Handle according to Redis/client version and API |
| Assuming an empty List remains as an existing key | Redis deletes the key when the last element is popped | Check `EXISTS`/`TTL` and handle key recreation |
| Treating job enqueue + pop as guaranteed completion | Consumer may crash after pop, losing the job | Use processing/ack/retry pattern or Redis Streams |
| Unbounded queue capacity | Memory can grow until the system comes under pressure | Monitor `LLEN`, design backpressure and load limits |
| Overusing `LRANGE 0 -1` on large Lists | Large responses increase bandwidth/latency | Fetch only a small window for inspection |
| Naming keys without namespaces | Easy data-type collisions across services | Prefix by environment, service, and purpose |

## 15. Hands-On Lab with Expected Results

Run on a learning Redis instance. All examples use the `demo:list:lab:` namespace and delete test keys beforehand for reproducible results.

### Exercise 1: Comparing LPUSH and RPUSH

```redis
DEL demo:list:lab:left demo:list:lab:right
LPUSH demo:list:lab:left A B C
RPUSH demo:list:lab:right A B C
LRANGE demo:list:lab:left 0 -1
LRANGE demo:list:lab:right 0 -1
```

**Expected:** `left = [C, B, A]`; `right = [A, B, C]`. Both push commands return `3`.

### Exercise 2: Popping from both ends

```redis
DEL demo:list:lab:both
RPUSH demo:list:lab:both A B C D
LPOP demo:list:lab:both
RPOP demo:list:lab:both
LRANGE demo:list:lab:both 0 -1
LLEN demo:list:lab:both
```

**Expected:** `LPOP` pops `A`; `RPOP` pops `D`; remaining `[B, C]`; `LLEN = 2`.

### Exercise 3: Popping multiple elements (Redis 6.2+)

```redis
DEL demo:list:lab:batch-left demo:list:lab:batch-right
RPUSH demo:list:lab:batch-left A B C D
RPUSH demo:list:lab:batch-right A B C D
LPOP demo:list:lab:batch-left 2
RPOP demo:list:lab:batch-right 2
LRANGE demo:list:lab:batch-left 0 -1
LRANGE demo:list:lab:batch-right 0 -1
```

**Expected:** `LPOP ... 2` returns `[A, B]`; `RPOP ... 2` returns `[D, C]`. The two remaining Lists are `[C, D]` and `[A, B]` respectively.

### Exercise 4: FIFO and LIFO

```redis
DEL demo:list:lab:fifo demo:list:lab:lifo
RPUSH demo:list:lab:fifo job-1 job-2 job-3
LPUSH demo:list:lab:lifo job-1 job-2 job-3
LPOP demo:list:lab:fifo
LPOP demo:list:lab:lifo
```

**Expected:** FIFO returns `job-1`, LIFO returns `job-3`. Explain why even though both consumers use `LPOP`, the results differ due to insertion direction.

### Exercise 5: Key deleted when emptied

```redis
DEL demo:list:lab:last
RPUSH demo:list:lab:last ONLY
EXPIRE demo:list:lab:last 60
LPOP demo:list:lab:last
EXISTS demo:list:lab:last
TTL demo:list:lab:last
RPUSH demo:list:lab:last NEW
TTL demo:list:lab:last
```

**Expected:** `LPOP` pops `ONLY`; `EXISTS = 0`; `TTL = -2` when key is deleted; after pushing to create a new key without setting TTL, `TTL = -1`.

### Exercise 6: Duplicate values and wrong type

```redis
DEL demo:list:lab:dup demo:list:lab:wrong
RPUSH demo:list:lab:dup A A B
LPOP demo:list:lab:dup
LRANGE demo:list:lab:dup 0 -1
SET demo:list:lab:wrong "plain-text"
RPOP demo:list:lab:wrong
```

**Expected:** List `dup` retains `[A, B]` after one pop; `RPOP` on the String key returns `WRONGTYPE`. Distinguish a nil result from a missing List from a wrong-type error.

## 16. Design Exercise: Order Processing Queue

**Scenario:** Service `shop` receives three orders `o101`, `o102`, `o103` in that exact sequence. The system wants a consumer to process **the oldest order first**, while accounting for the possibility that the consumer stops midway.

### Simple solution when consumer failure task loss is acceptable

```redis
RPUSH prod:shop:orders:pending o101 o102 o103
LPOP prod:shop:orders:pending
LPOP prod:shop:orders:pending
```

Two pops receive `o101` then `o102`. If the consumer crashes after the first pop but before processing `o101`, that element has already left the List. Thus this approach only works when the workflow can tolerate and compensate for that scenario.

### Solution with a processing area

When using Redis 6.2+ and moving a job to a processing area in a single command:

```redis
LMOVE prod:shop:orders:{orders}:pending prod:shop:orders:{orders}:processing LEFT RIGHT
```

Here both keys share the `{orders}` hash tag, satisfying the same-slot requirement on Redis Cluster. The command moves the oldest element from the pending queue to the processing queue. The application still must implement **completion acknowledgement, processing cleanup, stuck-job recovery, retries, and duplicate-processing prevention**. Grouping many jobs into one slot via hash tags can create a hot key under high load; consider partitioning during design.

Redis Streams with consumer groups is another option when the problem requires managed ack/retry and message history tracking. Choosing between List and Stream should be based on the reliability, ordering, throughput, operational model, and recovery capabilities the application needs.

## 17. Knowledge Self-Check

1. If you run `LPUSH key A B C` on a non-existent key, what is the left-to-right order of the List? What does the command return?
2. If a List starts as `[A, B, C, D]`, what order does `RPOP key 2` return and which elements remain?
3. Why does `RPUSH` + `LPOP` produce FIFO while `LPUSH` + `LPOP` produces LIFO?
4. When does `LPOP` return nil? How does that differ from a `WRONGTYPE` error?
5. If `LPOP` pops the last element of a List that has a TTL, what happens to the key and TTL? Does a subsequent `RPUSH` restore the old TTL?
6. Why does calling `LLEN` before `LPOP` not guarantee that a consumer will get an element?
7. Why is using `LPOP` as a work queue insufficient to guarantee successful job processing?
8. If a List has millions of elements, why should you avoid `LRANGE key 0 -1` on every request?
9. On Redis Cluster, does a List key automatically split its elements across multiple slots?
10. In Java, how should you handle the result of `jedis.lpop(key)` when the queue may be empty?

**Key takeaway:** `LPUSH` and `RPUSH` **insert** at both ends; `LPOP` and `RPOP` **retrieve and simultaneously remove** from both ends. **Opposite-end** pairs create FIFO, while **same-end** pairs create LIFO. When integrating into a Java system, clearly design ordering, empty-List handling, TTL, memory load, consumer contention, and task recovery so Redis List behaves according to business requirements.
