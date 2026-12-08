# Batching Commands, Reply Ordering, and Atomicity Limits in Redis

A Java application often needs to read dozens of Redis keys to build a course page, update a group of counters after each request, or write multiple cache entries. If it sends **one command, waits for the reply, and only then sends the next command**, the application incurs repeated **round-trip time (RTT)** overhead even when Redis processes each command very fast. **Redis pipelining** allows the client to send multiple commands consecutively **without waiting for each individual reply**, and then receive and process the corresponding replies.

This can improve throughput and total processing time for a batch of work, but **a pipeline is not a transaction**: commands in a pipeline remain **individual Redis commands**, can be interleaved by commands from other clients, can return errors independently, and are not rolled back together.

This lesson belongs to the **Pipelining and Client-Side Caching** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The content progresses from RTT mechanics, command/reply ordering, and atomicity limits to batch sizing, memory, Java Jedis, Redis Cluster, and the relationship with client-side caching. Examples use lab keys prefixed with `lab:pipe:` and do not require production data.

**Lesson objectives:** know how to decide when to pipeline, map replies back to the right commands, distinguish pipelining from `MULTI/EXEC`, handle per-command errors and uncertain-outcome timeouts, and implement safely bounded batches with a Java client.

## 1. From Sequential Communication to Pipelining

### 1.1. Sequential Sending: Every Command Waits One Network Round Trip

Suppose the application wants to run three commands:

```redis
SET lab:pipe:views 0
INCR lab:pipe:views
GET lab:pipe:views
```

If the client calls each Redis method synchronously, execution can proceed like this:

```text
Java client                          Redis
    |---- SET key 0 ---------------->|
    |<--------------------------- OK-|
    |---- INCR key ----------------->|
    |<---------------------------- 1-|
    |---- GET key ------------------>|
    |<-------------------------- "1"-|

Three request -> response round trips, each paying RTT cost.
```

With a large number of commands, network waiting time can dominate compared to the time Redis spends processing commands.

### 1.2. Pipeline: Send First, Receive Later

With the same three commands, the client writes all three to the send stream **without waiting for replies between commands**:

```text
Java client                          Redis
    |---- SET key 0 ---------------->|
    |---- INCR key ----------------->|  Processes each command in received order
    |---- GET key ------------------>|
    |<--------------------------- OK-|
    |<---------------------------- 1-|
    |<-------------------------- "1"-|

A batch of requests is sent before waiting for the replies.
```

Redis still receives **three separate commands**; it does not merge three commands into one new command. Nor does Redis guarantee all requests fit into **one TCP packet**: TCP may split or coalesce data depending on size, buffers, and the OS. The term "pipeline" here describes **the client model of not waiting for each reply**, not network packet size.

### 1.3. Why Does Pipelining Reduce Total Latency?

With `N` small commands:

\[
T_{\text{sequential}} \approx N \times RTT + \sum T_{\text{command processing}}
\]

When grouping multiple commands into a batch:

\[
T_{\text{pipeline}} \approx \text{batch count} \times RTT + \sum T_{\text{command processing}} + T_{\text{data transfer}}
\]

Both expressions are **approximate models** for understanding network overhead. Actual performance also depends on server CPU, payload size, network latency and bandwidth, TLS, kernel, command types, data contention, and how the client library flushes/reads replies.

For example, 100 small commands with a 3 ms RTT incur sequential network wait overhead around **300 ms** if each command truly waits one round trip; grouping into a few batches can substantially reduce this wait. However, Redis still has to execute all 100 commands and return all replies.

## 2. When Does Pipelining Help and When Does It Not?

| Scenario | Is Pipelining Suitable? | Reason |
| --- | --- | --- |
| Reading 100 independent keys | **Yes**, if responses aren't too large | Reduces network round-trip waits |
| Updating multiple independent counters | **Yes**, if error/retry handling is defined | Each command can still succeed/fail independently |
| Writing hundreds of cache keys after building data | **Usually yes** | Batch writes reduce round trips |
| Sending a single `MGET` for multiple keys | May **not need** extra pipelining | `MGET` is already one command returning multiple values |
| Conditionally updating a counter based on a just-returned `GET` | **Cannot decide all commands upfront** without knowing the result | Use `WATCH`, Lua/Functions, or another design |
| Ensuring multiple changes "all succeed or roll back" | **No** | Pipelining has no transaction/rollback semantics |
| Calling an expensive command like `KEYS *` | Pipelining **does not make that command cheaper** | Redis still has to execute the costly command |
| Sending millions of commands without reading replies | **Unsafe** | Client/server buffers can grow very large |
| Worker needing to wait on `BLPOP` or `XREADGROUP BLOCK` | Should not be mixed arbitrarily into regular batches | Blocking commands can stall other commands on the same connection |

A practical rule: if commands can be **determined upfront before receiving replies** and do not require a shared snapshot/transaction, pipelining is usually worth benchmarking.

## 3. Execution Order on a Single Connection

Redis processes commands arriving from **the same connection** in the order they were sent on that connection stream. If a client pipelines:

```redis
SET lab:pipe:order:counter 0
INCR lab:pipe:order:counter
GET lab:pipe:order:counter
INCRBY lab:pipe:order:counter 5
GET lab:pipe:order:counter
```

When no other client writes to the key concurrently, the reply list in order is:

| Index | Command | Expected Reply |
| ---: | --- | --- |
| 0 | `SET ... 0` | `OK` |
| 1 | `INCR ...` | `1` |
| 2 | `GET ...` | `"1"` |
| 3 | `INCRBY ... 5` | `6` |
| 4 | `GET ...` | `"6"` |

**Each command in the batch has a corresponding reply slot.** On a normal connection, Redis sends replies in the **order of commands** received from that connection, even when a command returns an error. The application does not need to guess which reply matches which command based on processing time.

### Another Connection Can Interleave Between Commands

Ordering *within the same connection* does not mean these five commands run as an **uninterrupted block**. If client B sends commands on a different connection, Redis may execute B's command between two commands in A's pipeline.

Example of **one possible execution schedule**:

```text
Connection A                         Redis                         Connection B
    SET seats 1 ------------------->|
                                      |<---------------------- INCR seats
    GET seats --------------------->|
    <----------------------------- "2"

Commands in A keep their order; B can interleave.
```

Interleaving is **non-deterministic**: it depends on command arrival timing and Redis's event loop. You cannot reliably reproduce it just by putting three commands in a short pipeline and assuming B is guaranteed to run in between. The accurate mental model is **pipelining provides no guarantee against interleaving**.

## 4. Reply Ordering: Preserving Type and Position, Even on Errors

The client should keep the result list in the order commands were issued:

```text
Commands: [SET, INCR, GET, LPUSH, GET]
Replies:  [OK,  1,    "1", ERROR,  "1"]
```

An error in one command does not make its reply "slot" disappear. On the wire, Redis returns an error reply in the exact position of the failing command; the client library may turn it into an error object, an exception deferred until reading the result, or an exception upon batch synchronization—exact behavior depends on the library/version.

### Example of a Wrong-Type Command Among Valid Commands

Suppose key `lab:pipe:order:example` initially does not exist:

```redis
SET lab:pipe:order:example "hello"
LPUSH lab:pipe:order:example "item"
GET lab:pipe:order:example
```

If these three commands are pipelined over **one connection**:

1. `SET` succeeds, reply `OK`.
2. `LPUSH` hits `WRONGTYPE` because the key is a String, reply is an **error**.
3. `GET` still executes, reply is `"hello"`.

**A pipeline does not abort the batch and does not roll back already-executed changes.** The server does not reject all three commands just because the second command has a runtime error.

### Distinguishing Returned Data from Command Metadata

In Java, `Response.get()` can return a value, but you should not assume `INCR` and `GET` share the same type: `INCR` returns an integer, `GET` returns a String or null. Beyond ordering, the client must preserve **result types** and map them back to the right business operations:

```text
Future<Response<Long>> for INCR
Future<Response<String>> for GET
Future<Response<Boolean/String>> for SET, depending on client API
```

Library calls may hide RESP details; what matters is handling **each reply** rather than treating the whole pipeline as a single operation returning one value.

## 5. Atomicity Limits: A Pipeline Is NOT a Transaction

**A single** Redis command like `INCR` is atomic at the command level. **A pipeline batch** with multiple commands does not automatically become an atomic unit. Redis can execute commands from other clients between A's commands, and a failing command does not revert commands before it.

```mermaid
sequenceDiagram
    participant A as Client A - Pipeline
    participant R as Redis
    participant B as Client B
    A->>R: GET lab:pipe:seats
    R-->>A: 1
    B->>R: DECR lab:pipe:seats
    R-->>B: 0
    A->>R: DECR lab:pipe:seats
    R-->>A: -1
    Note over A,R: No lock or condition check across commands
```

This example illustrates **a race between a read step and an update step**. Using a pipeline instead of two separate synchronous calls can change sending timing, but it **does not** add a server-side check like "only DECR if seats remain".

### Comparison of Properties

| Property | Pipeline | `MULTI/EXEC` | Lua `EVAL`/`EVALSHA` |
| --- | --- | --- | --- |
| Reduces RTT when batching requests | **Yes** | Can batch `MULTI` + commands + `EXEC` | Usually requires one script call |
| Every command has a corresponding reply | **Yes** | Queued commands receive `QUEUED`, `EXEC` returns result array | Script decides its own reply |
| No interleaving by other clients across **all commands** | **No** | **Yes**, during the `EXEC` phase | **Yes**, while the script runs |
| Branching on a GET value within the same operation | Not built-in | Not on `QUEUED` values; requires `WATCH`/other logic | Can write conditionals in Lua |
| Auto-roll back changes on runtime error | **No** | **No** | **No** |
| Transactional guarantee with PostgreSQL | **No** | **No** | **No** |

**Note:** `MULTI/EXEC` is not a SQL transaction with rollback. If a command hits `WRONGTYPE` when `EXEC` runs, the other commands can still succeed. The difference between pipelining and Redis transactions lies in the **non-interleaving** guarantee, not a rollback mechanism.

## 6. Can Pipelining Be Combined with MULTI/EXEC?

**Yes.** A client can send `MULTI`, the commands in the transaction, and `EXEC` without waiting for each step's reply, thereby both reducing command-sending RTT and keeping transaction execution semantics:

```text
MULTI
SET lab:pipe:tx:a 10
INCR lab:pipe:tx:b
GET lab:pipe:tx:a
EXEC
```

Redis returns `OK` for `MULTI`, `QUEUED` for valid commands in the transaction, and then `EXEC` returns an array of results for the executed commands.

**What provides non-interleaving is `MULTI/EXEC`, not pipelining.** Pipelining simply allows sending the whole command sequence upfront to cut network round trips.

### When Should You Not Send Everything in One Go?

If an application uses `WATCH` for optimistic locking, it usually must:

1. `WATCH` keys.
2. Read values and **wait for the results**.
3. Decide which commands to run based on the read values.
4. `MULTI`, queue commands, and `EXEC`.
5. If `EXEC` returns nil due to conflict, re-read and retry with a bound.

You cannot send steps 1–4 as a **fixed** pipeline if step 3 depends on the result of step 2. If the logic can be moved into a single atomic Redis command or a short Lua/Function, that is an alternative approach.

### Batch Atomicity Does Not Come Automatically from MSET or MGET

`MGET` reads multiple keys in **one command**; `MSET` sets multiple key/value pairs in **one command** (on single-instance Redis, and subject to slot constraints in Cluster). They have **single-command** semantics, different from a pipeline of multiple `GET`/`SET` commands. Still, not every need can be replaced by `MGET`/`MSET`: `INCR`, `EXPIRE`, or reading across multiple data structures still need dedicated designs.

## 7. Ordering on a Connection: What Is Guaranteed and What Is Not

| Statement | True or False? | Explanation |
| --- | --- | --- |
| "Commands on the same Redis connection are processed in send order." | **True** | Redis reads the connection's command stream sequentially |
| "Responses on the same connection match command order." | **True** | Includes both success and error replies |
| "All commands in a pipeline are processed by the server as one command." | **False** | They remain separate commands |
| "No client can interleave commands into the middle of a pipeline." | **False** | Pipelining alone creates no transaction |
| "Command 3 does not run if command 2 errors." | **False** | A per-command error does not automatically stop subsequent commands |
| "Two pipelines on two connections have a global order." | **False** | No global ordering guarantee exists across connections |
| "A GET after a SET on the same connection sees the earlier SET, if no write interleaved." | **True** | Intra-connection order holds; another client could write in between |
| "Java can read responses before flushing/receiving all replies." | **Do not assume** | Depends on the client's sync/await mechanism |

In a multithreaded system, **do not let threads fire uncoordinated pipelines on the same connection** and assume every response belongs to the calling thread. Some clients have their own router/future mapping, but thread-safety rules depend on the library. With blocking Jedis, treat a pipeline as **exclusively using one connection** until the batch completes.

## 8. Batch Size: Balancing RTT, RAM, and Latency

Larger batches reduce network wait trips, but **an infinite batch is never fastest**. Redis must hold unread replies in server-side buffers; Java also needs to hold queues/futures or response lists.

```text
Small batch:      [cmd cmd] -> replies            More network round trips
Medium batch:     [cmd ... cmd] -> replies        Often the sweet spot
Very large batch: [millions of cmds ...]          Risk of RAM / output buffer / GC
```

Factors shaping batch size:

| Factor | Impact |
| --- | --- |
| High RTT | Pipelining gains usually increase with many small commands |
| Large payloads | Bandwidth and reply size start to dominate |
| CPU-heavy commands | Pipelining does not make an individual command lighter |
| Overly large batch | Server reply buffer and client heap grow, GC can degrade |
| Many concurrent pipelined connections | Total in-flight data grows quickly |
| Timeout limits | Excessively large batches may miss deadlines |
| Redis output buffer limit | Slow clients may be disconnected when configured thresholds are exceeded |
| API p99 requirements | Large batches can boost throughput while increasing per-request latency |

**A sensible starting point:** test batches of **a few dozen to a few hundred small commands**, measure in practice, and scale up or down toward your goals. Do not treat 100, 500, or 1,000 as universal optimal constants for every Redis, payload, and network.

### Bounded Batching and Backpressure

A Java producer can generate commands faster than Redis or the client can send/read replies. Design for:

1. Splitting input into **batches bounded by command count and estimated bytes**.
2. Sending one or a few in-flight batches according to measured concurrency.
3. Reading and processing each batch's replies before allowing load to grow unbounded.
4. Setting timeouts, internal queue bounds, and producer backpressure.
5. Closing or evicting from the pool any connection with protocol errors or disconnects leaving replies out of sync.

Command count does not tell the whole story of batch size: one 10 MiB `GET` creates a much larger response than thousands of `INCR`s.

## 9. Latency, Throughput, and Fairness

Pipelining usually increases **throughput** when a workload is RTT-bound, but it can hurt **tail latency** for other clients if batches are long or include expensive commands.

For example:

- 100 `INCR` commands on small keys usually process quickly and can save many RTTs.
- 100 `LRANGE key 0 -1` commands on large Lists can generate huge data volumes, overloading buffers and bandwidth.
- A batch containing `KEYS *` or a slow Lua script can still block the server; pipelining does not fix CPU issues.
- A client sending relentlessly without reading replies increases server-side memory pressure.

Redis does not necessarily wait to finish an **entire application-level batch** before serving another connection, yet reading a long sequence of commands and scheduler behavior can still affect fairness. Measure p95/p99 for **both Redis and the Java application**, not just total import duration.

### Do Not Confuse Throughput with Durable Commit Speed

Sending commands faster does not mean AOF has fsynced as required or replicas have received all data. Redis persistence/replication has its own configuration and semantics. If a workflow requires high durability, specify explicit waiting/reconciliation mechanisms; pipelining is not a durability guarantee.

## 10. A Failing Command in a Pipeline: Detecting and Continuing

Suppose Java pipelines:

```redis
SET lab:pipe:error:key hello
LPUSH lab:pipe:error:key item
GET lab:pipe:error:key
INCR lab:pipe:error:counter
```

On standalone Redis with clean lab data:

| Position | Reply | Data After Running |
| ---: | --- | --- |
| 0 | `OK` | `lab:pipe:error:key` is String `hello` |
| 1 | `WRONGTYPE` | `lab:pipe:error:key` remains String `hello` |
| 2 | `"hello"` | Normal GET command |
| 3 | `1` | Counter newly created with value 1 |

**There is no default "pipeline abort"** because the command at index 1 errored. A client library might throw an exception in `sync()` or when reading a `Response`; error exposure differs by SDK. Application design must:

- preserve the correlation **command index → business meaning → reply**;
- check both Redis-level errors and client response-decoding errors;
- not assume other commands were rolled back;
- decide whether to retry the failed command, compensate state, or reconcile;
- not log secret payloads when reporting per-command errors.

If a batch has 100 commands and command 37 fails, you cannot infer that the other 99 failed. **Resolving the outcome of each command** is the integration layer's responsibility.

## 11. Disconnecting While Sending or Receiving Replies

A harder infrastructure failure than `WRONGTYPE` is **disconnect or timeout** while a pipeline has many in-flight commands.

```text
Java                     TCP/Redis
  |-- SET k1 --------------> reached Redis?
  |-- INCR k2 -------------> reached Redis?
  |-- LPUSH k3 ------------> reached Redis?
  |<--- connection drops ---- incomplete replies

Java DOES NOT KNOW FOR SURE which commands ran from timeout alone.
```

Redis may have executed some or all commands before the client lost the replies. Or some bytes may never have reached the server. Because **a pipeline is not a transaction**, there is no "whole batch committed" marker from `sync()` alone.

### Which Commands Can Be Retried?

| Command | Effect of Retry | Recommendation |
| --- | --- | --- |
| `SET key value` same value | Usually value-idempotent, though it can overwrite newer updates | Consider version/TTL and other writers |
| `SADD key member` | Does not create duplicate elements in Set | Fairly safe if no other side effects exist |
| `HSET key field value` same value | Usually resets the same field identically | Check concurrent updates and event timestamps |
| `INCR key` | Can increment twice | **Do not retry blindly** |
| `LPUSH key item` | Can add a duplicate item | Needs ID/dedup |
| `XADD stream * ...` | Can generate a second new entry | Needs event ID/idempotency |
| `EXPIRE key 60` | Can extend TTL again | Decide whether TTL policy is deadline-based or relative to call time |

**Anti-pattern:** a Java client calls `pipeline.sync()`, times out, and immediately resends **the entire batch** containing `INCR`. If Redis processed the first batch, the counter increments twice. Proper handling requires **idempotency**, business-state verification, or request identifiers; do not automatically treat every connection error as "not executed".

For systems writing many cache keys, you can rebuild from the authoritative source instead of retrying cumulative updates. For business data, consider transactions/specialized commands or an outbox mechanism.

## 12. Java Jedis Example: Batching and Reading in Order

Jedis provides a pipeline API to queue multiple commands on **one connection**. Example against standalone Redis at `127.0.0.1:6379` with a Jedis dependency providing `Pipeline`/`Response`:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

public class RedisPipelineDemo {
    public static void main(String[] args) {
        String key = "lab:pipe:java:counter";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.del(key); // only delete the dedicated lab key

            Pipeline pipeline = jedis.pipelined();

            Response<String> setReply = pipeline.set(key, "0");
            Response<Long> firstIncrement = pipeline.incr(key);
            Response<String> afterFirst = pipeline.get(key);
            Response<Long> secondIncrement = pipeline.incrBy(key, 5);
            Response<String> afterSecond = pipeline.get(key);

            // Send and read all pending commands and replies.
            pipeline.sync();

            // Only read Response after sync completes successfully.
            System.out.println(setReply.get());        // OK
            System.out.println(firstIncrement.get());  // 1
            System.out.println(afterFirst.get());      // 1
            System.out.println(secondIncrement.get()); // 6
            System.out.println(afterSecond.get());     // 6

            jedis.del(key);
        }
    }
}
```

**Note:** how `Pipeline` is opened/closed, `Response` types, and exceptions in `sync()/get()` can vary across Jedis versions. Use the API matching your project dependency, add `try/finally` to clean up connections, and handle errors. This snippet illustrates a simple environment and is **not** a full production template with auth/TLS, timeouts, pooling, concurrency, metrics, and failover.

A common pitfall: `pipeline.set()`/`pipeline.incr()` return **incomplete response handles**, not business results already committed at the moment the method is called. Never call `get()` on a response before the client has synced/awaited per the API contract.

### Results Can Change If Another Writer Touches the Same Key

The example uses a dedicated key and assumes no other writers. Under concurrent writes, mid-batch `GET` replies still align with their **command positions**, but **GET values may differ** due to interleaved commands from other connections.

If business logic requires conditional updates and checking all steps as a unit, replace a plain pipeline with a mechanism offering the right semantics: a single atomic command, `MULTI/EXEC`, or Lua/Functions; pipelining cannot supply that guarantee itself.

## 13. Redis Cluster: Multiple Slots and Reply Order

Redis Cluster distributes keys by **hash slot** across multiple nodes. This changes how pipelining works:

- A **connection to a single node** still preserves command/reply ordering on that connection.
- A pipeline accessing **multiple slots** may require a cluster-aware client to split commands by node, send separate batches, and reassemble results into call order at the API layer.
- **There is no global execution order** across nodes/connections just because Java called the methods sequentially.
- `MOVED`/`ASK` redirects, rebalancing, or failover can cause a pipeline to fail or require retries; semantics and auto-handling depend on client version.
- A **multi-key** command like `MSET` or a Lua script has a **same hash slot** constraint in Cluster. Do not assume a pipeline of separate **single-key** commands across different slots faces the exact same constraint; clients can support slot-based routing.

Example:

```text
edu:v1:tenant:acme:course:{42}:views
edu:v1:tenant:acme:course:{42}:students
edu:v1:tenant:acme:course:{43}:views
```

The two `{42}` keys share a slot; `{43}` may reside in a different slot. If you call `INCR` on 42 and 43 via a cluster pipeline, **do not treat the two operations as a transaction**. When design requires multi-key transactions, hash tags are useful; however, do not cram all tenants into a single hot slot just for batching convenience.

### Set Clear Requirements for the Client

When choosing Jedis Cluster, Lettuce, or a Redis wrapper:

1. Does the client support pipelining with **Cluster** or only single-node?
2. How does the client map results back to caller order when splitting across nodes?
3. How is a group of redirected/timed-out commands retried?
4. When one shard fails while another succeeds, how does the API return partial results?
5. Are there per-node command limits, in-flight batch limits, timeouts, and cleanup?

Do not copy single-node `Jedis` code and assume it works identically for `JedisCluster`.

## 14. Pipelining Differs from Client-Side Caching

The chapter covers two closely related topics that are **not synonymous**:

| Aspect | Redis Pipelining | Redis Client-Side Caching |
| --- | --- | --- |
| Goal | Reduce network waits when sending **many commands** | Reduce how often data must be **re-read from Redis** |
| Where is the data? | Temporary in-flight commands/replies | Copy of data in client memory |
| Automatically caches `GET` values? | **No** | Yes, if configured by app/client |
| Automatically invalidates data? | **No** | Needs tracking/invalidation/TTL and reconnect handling |
| Atomicity across multiple commands | **No** | **No** |
| Primary risks | Large buffers, per-command errors, uncertain-outcome timeouts | Stale data, missed invalidations, client memory |

Redis offers **server-assisted client-side caching** via `CLIENT TRACKING` (depending on version, Redis 6+), where the server can send **invalidation** notifications for tracked keys when data changes. However, receiving and processing these notifications requires a client with appropriate protocol/connection support; **enabling pipelining does not automatically yield a consistent cache**.

### Example Scenario Using Both

An API returns info for 50 courses:

1. Java checks the local cache; 30 courses already have sufficiently fresh entries.
2. Java sends a **pipelined GET for the remaining 20 keys**.
3. Java reads all 20 replies, parses DTOs, and updates the local cache.
4. When Redis emits an invalidation/tracking notification or local TTL expires, Java marks the copy invalid.

Pipelining in step 2 **reduces RTT**, while client caching in steps 1/4 **reduces GET count**. The two techniques complement each other, yet still require a data-freshness policy. If a connection drops and invalidations are missed, the local cache must be marked untrusted/rebuilt per the client's contract; never keep assuming it is always accurate.

**Security:** only cache data scoped appropriately per tenant/user; do not use a local cache key missing tenant scope and accidentally serve one customer's data to another. Never use invalidation messages as an authorization mechanism.

## 15. Benchmarking Pipelines Properly

To evaluate whether a pipeline truly helps a Java system, measure on an **environment with production-like load and configuration**:

| Item | Keep Constant When Comparing |
| --- | --- |
| Key set and payloads | Same sizes, same data distribution |
| Command count | Same total commands per run |
| RTT and network | Same host/region, TLS, pool, and topology |
| Command mix | Reads/writes, String/Hash/Set, large/small replies |
| Client concurrency | Worker count, connection count, and batch size |
| Warm-up | JIT, TCP/TLS connections, and caches warmed up |
| Metrics | Throughput, p50/p95/p99, CPU, Redis memory, GC, timeouts |

Four suggested scenarios:

1. **Sequential sync:** `N` commands, waiting for each reply.
2. **Small-batch pipeline:** same `N` commands, e.g., batch 20.
3. **Medium-batch pipeline:** e.g., batch 100.
4. **Larger-batch pipeline:** e.g., batch 500, if memory and timeouts allow.

Do not assume batch 500 beats batch 100: it may achieve higher throughput yet worse p99 or higher Java GC. Run multiple rounds and monitor pending unread replies.

### Reading Measurement Tools Correctly

`redis-benchmark -P <pipeline-depth>` can test pipeline depth in a simple benchmark, though measured values depend on commands, environment, connection count, and tool flags:

```bash
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 10000 -c 20 -P 1
redis-benchmark -h 127.0.0.1 -p 6379 -t get,set -n 10000 -c 20 -P 20
```

These commands are instructions for running against a **private Redis lab publishing ports to localhost**, and are not mandatory to run in this lesson. For the sample container below that **does not publish ports to the host**, use `docker exec redis-pipeline-lab redis-benchmark ...` or an appropriate Redis environment; **there is no need to expose Redis to the Internet** for benchmarking.

Benchmark numbers are indicators for picking initial batch sizes and settings, not a replacement for measuring actual API `Jedis Pipeline` behavior.

## 16. Lab: Sending a Real RESP Batch and Observing Results

The commands in earlier sections can be run sequentially in interactive `redis-cli` to inspect data; however, **pasting multiple lines into redis-cli does not prove the client pipelined them**. To practice sending a real batch, use `redis-cli --pipe`, which accepts payloads formatted in the RESP protocol.

### 16.1. Prepare a Dedicated Lab Redis

Docker example:

```bash
docker pull redis:7.4
docker run --name redis-pipeline-lab --rm -d redis:7.4
docker exec redis-pipeline-lab redis-cli PING
```

The container does not publish ports to the host. Only run the delete/write commands below against the lab container **you created yourself**. If a container with the same name already exists, verify it is indeed your lab before operating on it.

### 16.2. Reset Data Before Pipelining

```bash
docker exec redis-pipeline-lab redis-cli DEL lab:pipe:batch:key
```

This step returns the key to a non-existent state so results are predictable.

### 16.3. Send Three Commands as RESP

In **Bash or a POSIX shell** on a machine with Docker, run:

```bash
printf '*3\r\n$3\r\nSET\r\n$18\r\nlab:pipe:batch:key\r\n$1\r\n0\r\n*2\r\n$4\r\nINCR\r\n$18\r\nlab:pipe:batch:key\r\n*2\r\n$3\r\nGET\r\n$18\r\nlab:pipe:batch:key\r\n' | docker exec -i redis-pipeline-lab redis-cli --pipe
```

Payload explanation:

```text
*3  -> command 1 has 3 elements: SET, key, "0"
*2  -> command 2 has 2 elements: INCR, key
*2  -> command 3 has 2 elements: GET, key
$18 -> key string "lab:pipe:batch:key" is 18 ASCII bytes long
\r\n -> RESP element delimiter
```

`redis-cli --pipe` uses the RESP protocol to send multiple commands and **counts error replies**; it does not print each reply value like interactive `redis-cli`. Inspect the tool's summary report, especially the error count. If no other client writes to the key, you can verify with:

```bash
docker exec redis-pipeline-lab redis-cli GET lab:pipe:batch:key
```

The result is **"1"** because `SET 0` then `INCR` increments to 1, and `GET` does not modify data. The fact that the three commands executed in order **does not prove they ran without interleaving from other clients**.

**Environment note:** the `printf` example uses POSIX shell syntax; PowerShell escapes and writes bytes differently, so do not paste it verbatim into PowerShell expecting the same binary payload. You can use the Java program in section 12 if running on Windows.

### 16.4. Reproducing an Individual Command Error

Send three RESP-encoded commands to prove one failing command does not stop subsequent commands. In **Bash**:

```bash
docker exec redis-pipeline-lab redis-cli DEL lab:pipe:batch:error
printf '*3\r\n$3\r\nSET\r\n$20\r\nlab:pipe:batch:error\r\n$5\r\nhello\r\n*3\r\n$5\r\nLPUSH\r\n$20\r\nlab:pipe:batch:error\r\n$4\r\nitem\r\n*2\r\n$3\r\nGET\r\n$20\r\nlab:pipe:batch:error\r\n' | docker exec -i redis-pipeline-lab redis-cli --pipe
docker exec redis-pipeline-lab redis-cli GET lab:pipe:batch:error
```

`lab:pipe:batch:error` is **20 ASCII bytes** long. `redis-cli --pipe` will report **at least one error** due to `LPUSH` on a String and return an exit status depending on version/invocation; the final check still returns `"hello"`. **Never infer that the whole batch rolled back** just because an error occurred.

### 16.5. Testing Multiple Clients and Cleaning Up

Open two terminals, use two separate connections, and try sending interleaved updates to the same key. Results depend on scheduling, so there is **no guarantee** of a repeatable order across every run. To prove the need for atomicity, write a multi-worker test with a barrier and error counter, comparing results against a single `INCR` or an appropriate Lua script instead of eyeballing a single run.

Clean up only the lab keys created:

```bash
docker exec redis-pipeline-lab redis-cli UNLINK lab:pipe:batch:key lab:pipe:batch:error lab:pipe:java:counter lab:pipe:views lab:pipe:order:counter lab:pipe:order:example lab:pipe:error:key lab:pipe:error:counter lab:pipe:tx:a lab:pipe:tx:b lab:pipe:seats
docker stop redis-pipeline-lab
```

`UNLINK` removes the specified keys and may return a count smaller than the number of names if you haven't run every example. Never use `FLUSHDB`/`FLUSHALL` on a shared Redis, and do not stop a container if it is not your lab.

## 17. Troubleshooting Pipelining Issues

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Batch still slow despite fewer round trips | CPU-heavy commands, large payloads, overloaded server | Measure RTT, CPU, bandwidth, and individual commands |
| `Response.get()` has no result yet | Forgot to call `sync()` or appropriate await | Complete flush/receive before reading |
| Some replies return `WRONGTYPE` | Wrong key type; pipelines do not roll back | Check each reply and schema |
| Java reports success even though some commands failed | Only checking batch-level exceptions, ignoring per-command errors | Map each command → reply and handle results |
| Counter increments twice after retry | Timeout when the first batch may have already executed | Idempotency, do not blindly retry `INCR` |
| Server/client RAM grows | Oversized batches, unread replies, too many in-flight commands | Chunk into smaller batches and add backpressure |
| P99 rises when pipelining is enabled | Large batches/CPU, connection contention, or GC | Reduce batch size and measure latency |
| Replies match wrong requests | Uncoordinated shared connection, faulty queue mapping | Each pipeline manages its own replies and connection |
| Cluster has redirect errors or missing replies | Client does not properly support multi-node pipelining | Use a cluster-aware client and handle per-shard errors |
| GET in pipeline sees data from another client | No atomicity across commands | Transactions, Lua, or a different model |
| `redis-cli --pipe` reports command errors | Malformed RESP payload or genuine Redis command error | Verify framing byte lengths and key/TYPE |
| Client cache stale despite pipelining | Pipelining does not perform invalidation | Independent CLIENT TRACKING/client cache policy |

### Pre-Production Checklist

- Determine **whether commands depend on an earlier command's result**; if so, a single-pass pipeline may not fit.
- Use **a connection** with clear lifecycle management; follow Jedis/Lettuce thread-safety rules.
- Set explicit **batch size, in-flight limit, timeout, and backpressure**.
- Handle **all replies**, including error replies and nil values.
- Prepare for **unknown outcomes** on network drops; do not retry every command.
- Audit the **idempotency** of each command in the workflow.
- When an uninterrupted block is required, use **MULTI/EXEC or Lua**, not pipelining.
- Test against the real Redis **Cluster/topology**, monitoring redirects, failovers, and key slots.
- Measure throughput **and** p95/p99, memory, pending replies, and application latency.
- If also using client-side caching, test **tracking/invalidation/TTL** independently.

## 18. Self-Check Questions and Exercises

1. Why can pipelining reduce RTT without reducing the number of Redis commands that must be processed?
2. If Java pipelines `SET k 0`, `INCR k`, `GET k` on one connection, in what order do replies arrive when there are no other writers?
3. Why can a command from client B still interleave between two pipelined commands from A?
4. Does a pipeline roll back if the second command returns `WRONGTYPE`? Is the third command's reply skipped?
5. How does `MGET key1 key2` differ from two pipelined `GET` commands in command semantics and replies?
6. Can `MULTI` and `EXEC` be sent in a pipeline? If so, what provides the non-interleaving guarantee?
7. Why does `WATCH` usually need to wait for `GET` before preparing the update transaction?
8. If a pipeline has 10,000 `GET` commands each returning 100 KiB, what memory risks arise?
9. When Java times out mid-pipeline containing `INCR`, why can't you immediately retry the whole batch?
10. Why does reply ordering on one connection not establish a **global** order across multiple Redis Cluster shards?
11. How does `redis-cli --pipe` differ from typing multiple commands sequentially in interactive CLI?
12. How do client-side caching and pipelining address two different costs? Does `CLIENT TRACKING` automatically make a pipeline atomic?
13. If throughput increases while API p99 worsens when scaling batch size from 100 to 1,000, what should you adjust?
14. In a course booking flow "decrement seats only if seats > 0", why is pipelining `GET` then `DECR` insufficient?
15. If a batch of 100 commands has 2 failing commands, what metadata do you need to store to accurately reconcile changes?

**Key Takeaway:** **Pipelining** is a technique where the client sends **multiple commands before waiting for each individual reply**, reducing round trips and boosting throughput when network-bound. **Commands and replies preserve order on the same connection**, yet pipelined commands remain **individual**: other clients' commands can interleave, one command error does not roll back the batch, and timeouts can leave execution outcomes unknown. Correlate each response to its command properly, keep batches moderately sized, apply backpressure and idempotency. When business logic requires **no interleaving**, choose atomic commands, `MULTI/EXEC`, or Lua/Functions. **Client-side caching** is a separate technique aimed at reducing Redis reads and comes with its own invalidation challenges.

### References

- [Redis pipelining — mechanics and performance](https://redis.io/docs/latest/develop/using-commands/pipelining/).
- [Redis transactions — MULTI/EXEC and WATCH](https://redis.io/docs/latest/develop/using-commands/transactions/).
- [Redis client-side caching — tracking mechanism](https://redis.io/docs/latest/develop/using-commands/client-side-caching/).
- [Redis Cluster specification — hash slots and routing](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
- [redis-cli — interactive tool and pipe mode](https://redis.io/docs/latest/develop/tools/cli/).
