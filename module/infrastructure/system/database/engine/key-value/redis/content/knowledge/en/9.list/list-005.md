# BLPOP, BRPOP, and Dedicated Connections for Blocking Commands in Redis

A Redis List is an ordered data structure that supports adding and removing elements at the **left end** or **right end**. The two commands **BLPOP** and **BRPOP** allow a consumer to **wait** until an element arrives instead of repeatedly calling LPOP/RPOP. This forms the basis for simple work queues, producer–consumer systems, and background workers.

The challenge is not just how the command is written. A blocking command can hold **a Redis connection** waiting for a long time. If a Java application reuses that same connection for GET, SET, INCR, or job publishing, subsequent commands may be delayed. At the same time, popping an element **does not create a job-completion acknowledgement mechanism**: if a worker crashes after receiving an element, the data has already been removed from the source List.

This lesson belongs to the **List** chapter of the Redis module, focusing on BLPOP/BRPOP semantics, timeouts, multiple keys, dedicated connections, Java/Lettuce, and strategies for improving reliability when processing valuable work.

## 1. Lists and Insertion/Retrieval Directions

A List in Redis is an ordered sequence. Elements retain the order established by head or tail insertions:

| Command | Effect |
| --- | --- |
| **LPUSH key value [value ...]** | Add elements to the **left** side of the List. |
| **RPUSH key value [value ...]** | Add elements to the **right** side of the List. |
| **LPOP key [count]** | Retrieve and remove elements from the **left**; returns nil if empty. |
| **RPOP key [count]** | Retrieve and remove elements from the **right**; returns nil if empty. |
| **BLPOP key [key ...] timeout** | Wait until an element can be popped from the **left** of a List. |
| **BRPOP key [key ...] timeout** | Wait until an element can be popped from the **right** of a List. |
| **LLEN key** | Count elements currently in the List. |
| **LRANGE key start stop** | Read part or all of the List, **without** removing elements. |

Example creating a List:

~~~bash
redis-cli DEL lab:list:basic
redis-cli RPUSH lab:list:basic job-A job-B job-C
# (integer) 3

redis-cli LRANGE lab:list:basic 0 -1
# 1) "job-A"
# 2) "job-B"
# 3) "job-C"
~~~

The list in **left → right** order:

~~~text
Left end                                    Right end
   |                                            |
   v                                            v
[ job-A ]  <-->  [ job-B ]  <-->  [ job-C ]
   ^                                            ^
   |                                            |
 LPOP / BLPOP                               RPOP / BRPOP
~~~

If retrieved with **LPOP** or **BLPOP**, the first element is **job-A**. If retrieved with **RPOP** or **BRPOP**, the first element is **job-C**. This difference determines whether your queue is FIFO or LIFO.

### 1.1. Two ways to build FIFO

You can use either of these pairs:

~~~text
RPUSH to add on the right + BLPOP to pop from the left
LPUSH to add on the left + BRPOP to pop from the right
~~~

Both retrieve elements first in, first out (**FIFO**) when producers insert sequentially under normal operation.

Conversely, **LPUSH + BLPOP** or **RPUSH + BRPOP** pops from the exact same side where items were inserted and behaves as **LIFO** (a stack). Do not assume FIFO solely from the command name BLPOP or BRPOP; you must consider **the producer's push direction as well**.

## 2. BLPOP: Wait and Pop from the Left End

### 2.1. Syntax

~~~redis
BLPOP key [key ...] timeout
~~~

The command inspects the specified Lists:

- If an element is already available, Redis **retrieves and removes** one element from the left end of the selected List and returns immediately.
- If all Lists are empty or do not exist, Redis places the client in a **blocked** state, waiting until one of the Lists receives an element or the timeout expires.
- If the timeout expires without an element, it returns **nil/null** according to the protocol and client.
- If executed against a key holding a non-List data type, Redis returns a wrong-type error.

When successful, BLPOP returns **two pieces of information**: the name of the List that supplied the element and the element's value. This is not a single String.

### 2.2. Practice with two terminal windows

**Terminal A — consumer:**

~~~bash
redis-cli DEL lab:queue:jobs
redis-cli BLPOP lab:queue:jobs 10
~~~

The command in terminal A can wait up to **10 seconds**. During this window, in **terminal B — producer**:

~~~bash
redis-cli RPUSH lab:queue:jobs task-001
# (integer) 1
~~~

If the producer pushes before the 10 seconds expire, terminal A receives output similar to:

~~~text
1) "lab:queue:jobs"
2) "task-001"
~~~

Afterward:

~~~bash
redis-cli LLEN lab:queue:jobs
# (integer) 0
~~~

**BLPOP popped and removed the element from the List**. If no producer pushes data within the timeout, BLPOP returns nil; that is a **normal timeout result of a blocking command**, not necessarily a connection error.

### 2.3. Redis can block even when the List does not exist yet

Redis normally does not retain an empty List key: when the last element is popped, the List key disappears from the keyspace. This does not prevent BLPOP from working.

~~~bash
redis-cli DEL lab:queue:waiting
redis-cli BLPOP lab:queue:waiting 5
~~~

Even if the key does not exist yet, BLPOP can wait. When a producer executes **RPUSH** or **LPUSH** on that key, Redis wakes the waiting client. There is no need to pre-create an empty List before starting the consumer.

## 3. BRPOP: Wait and Pop from the Right End

### 3.1. Syntax

~~~redis
BRPOP key [key ...] timeout
~~~

**BRPOP** works like BLPOP in terms of blocking semantics, timeout, and return shape, except it pops the element from the **right tail** of the List.

Independent practice example:

**Terminal A:**

~~~bash
redis-cli DEL lab:queue:emails
redis-cli BRPOP lab:queue:emails 10
~~~

**Terminal B:**

~~~bash
redis-cli LPUSH lab:queue:emails email-001
# (integer) 1
~~~

If the producer runs while A is waiting, A receives:

~~~text
1) "lab:queue:emails"
2) "email-001"
~~~

On an existing List example:

~~~bash
redis-cli DEL lab:list:direction
redis-cli RPUSH lab:list:direction A B C
redis-cli RPOP lab:list:direction
# "C"
redis-cli LPOP lab:list:direction
# "A"
redis-cli LRANGE lab:list:direction 0 -1
# 1) "B"
~~~

**BLPOP** and **BRPOP** are both **blocking pop** commands, not a subscribe/broadcast mechanism. Each popped element is delivered to **one successful pop** in the current execution flow. A producer can add multiple elements and multiple workers can each pop one element; there is no automatic fan-out to every subscriber like Pub/Sub.

## 4. BLPOP/BRPOP Timeout vs. Other Timeouts

### 4.1. The last argument is timeout in seconds

~~~redis
BLPOP queue:jobs 5
BRPOP queue:jobs 0
~~~

- **5**: wait up to approximately 5 seconds for an element.
- **0**: wait **indefinitely** at the Redis command level until an element arrives or the connection/client state is interrupted.
- On supported Redis versions, the timeout can be a fractional number of seconds; check your Redis version and client API if sub-second bounds are needed.

The timeout **is only used when no element can be popped immediately**. If the List already contains an element, Redis returns immediately without waiting 5 seconds.

### 4.2. Redis command timeout differs from Java-side timeouts

Suppose:

~~~text
BLPOP queue:jobs 30           # Redis is allowed to wait up to 30 seconds
Java command timeout = 3 sec  # Java waits at most 3 seconds
~~~

After 3 seconds, the Java client may throw a timeout error while on Redis **the blocking command may still be waiting**. If an element arrives at second 4, depending on client and connection behavior, the element might be popped while the application is no longer handling that result.

Therefore, time budgets must be aligned:

| Layer | Example | Meaning |
| --- | --- | --- |
| **BLPOP/BRPOP timeout** | 10 seconds | Redis waits for an element before returning nil. |
| **Connect timeout** | 2 seconds | Time limit for client TCP connection establishment. |
| **Java command/read timeout** | 12–15 seconds | Time the client waits for a command reply; should exceed a finite block duration plus an appropriate margin. |
| **Pool wait timeout** | 1 second | Waiting to borrow a connection from a pool; can occur before sending BLPOP. |
| **Redis server timeout** | `timeout` setting in redis.conf | Policy for disconnecting ordinary idle clients; does not replace blocking command deadlines. |
| **TCP keepalive / proxy idle timeout** | OS or network device dependent | Liveness probing on TCP paths or intermediary network policies. |

The numbers above are **examples only**, not fixed recommendations. The goal is to avoid setting Java-side timeouts shorter than the intentional Redis blocking duration. With BLPOP timeout **0** (infinite wait), you must design an explicit worker shutdown mechanism and application-side wait limits; do not assume a finite command timeout will cleanly cancel work on the server.

### 4.3. Redis server timeout is not command timeout

In Redis configuration:

~~~conf
# Close ordinary idle clients after 600 seconds.
timeout 600

# TCP keepalive configured at socket layer, in seconds.
tcp-keepalive 300
~~~

These are **connection** policies, not **BLPOP** timeouts. Redis handles clients blocked by blocking commands under its own rules; do not assume an ordinary client idle timeout will automatically cancel BLPOP. TCP keepalive also does not issue a new Redis command or return a reply to the worker.

## 5. Why Do Blocking Commands Need Dedicated Connections?

### 5.1. A Redis connection can be occupied by BLPOP

Normal RESP traffic runs over a TCP connection. When a client sends **BLPOP** and the server puts that connection into the blocked state, Redis **has not yet sent the BLPOP reply**. Subsequent commands sent over the same connection must wait until the blocked state resolves according to protocol and client rules.

~~~mermaid
sequenceDiagram
    participant App as Java application
    participant Conn as Redis connection A
    participant Redis as Redis
    App->>Conn: BLPOP jobs 0
    Conn->>Redis: BLPOP jobs 0
    Note over Conn,Redis: Waiting until an element arrives
    App->>Conn: GET cache:42
    Note over Conn: GET has no independent execution path
    Note over App: GET may stall, time out, or queue behind
    Note over Redis: Producer on connection B pushes item
    Redis-->>Conn: [jobs, item]
    Conn-->>App: BLPOP result
    Conn->>Redis: GET cache:42
    Redis-->>Conn: GET value
~~~

This is especially dangerous in applications using **Lettuce**, which allows sharing a single thread-safe connection across normal commands: thread-safe **does not** mean other commands are served independently while the connection is blocked.

**Key rule:** use **a dedicated connection for consumers running BLPOP/BRPOP**, or a pool/connection factory configured specifically for blocking tasks, and use separate connections for GET/SET/INCR, producers, and regular business operations.

### 5.2. A dedicated connection does not require a separate server

Architecture example:

~~~mermaid
flowchart LR
    P["HTTP handlers / cache reads"] --> C1["Normal Redis connection/pool"]
    W1["Worker 1"] --> B1["Blocking connection 1"]
    W2["Worker 2"] --> B2["Blocking connection 2"]
    PR["Producer"] --> C2["Producer connection"]
    C1 --> R["Redis node"]
    B1 --> R
    B2 --> R
    C2 --> R
~~~

All connections can point to **the same Redis node**. The distinction is **never reusing a socket waiting on BLPOP for latency-sensitive requests**.

If a worker has a thread calling infinite BLPOP, that thread can remain blocked waiting. With async APIs, a Java thread is not necessarily blocked like a sync call, yet **the underlying Redis connection is still blocked on the server**. Switching to async does not eliminate the need to separate connection paths.

### 5.3. Connection pools must be sized accurately

Suppose there are 30 pods, each running 8 blocking consumers against **the same Redis node**. Consumers alone can require **30 × 8 = 240 long-lived waiting connections**, plus connections for producers, caches, monitoring, admin tasks, and reconnects.

If a shared pool has **max-active = 8** and all 8 slots are held by BLPOP, ordinary commands trying to borrow a connection can hit **pool wait timeout** even though the Redis server has not reached **maxclients**.

You need to control:

1. The number of concurrently blocking workers per pod.
2. Dedicated pools or connections for blocking operations.
3. Total connections to **each Redis node** and the **maxclients** limit.
4. Reconnect, shutdown, and pool wait timeout settings.
5. Finite blocking durations if workers need clean stops or redeployments.

## 6. Waiting on Multiple Lists and Priority Order

A single BLPOP/BRPOP command can accept **multiple keys**:

~~~redis
BLPOP queue:urgent queue:normal 5
~~~

Redis checks keys in **the order listed in the command**. When multiple Lists already have elements at call time, the first listed List is chosen:

~~~bash
redis-cli DEL lab:queue:urgent lab:queue:normal
redis-cli RPUSH lab:queue:normal normal-001
redis-cli RPUSH lab:queue:urgent urgent-001

redis-cli BLPOP lab:queue:urgent lab:queue:normal 1
# 1) "lab:queue:urgent"
# 2) "urgent-001"
~~~

Once urgent has no elements left, the next call pops from normal:

~~~bash
redis-cli BLPOP lab:queue:urgent lab:queue:normal 1
# 1) "lab:queue:normal"
# 2) "normal-001"
~~~

Key ordering enables **simple priority**, though its consequence must be recognized: if the high-priority queue stays full, the low-priority queue can starve for a long time while workers keep selecting the higher-priority key.

When a client is blocked on multiple empty keys, Redis wakes it when an eligible element arrives; the order of pushes across keys and how Redis processes changes inside transactions can influence which key is popped. Do not rely on multi-key BLPOP as a strictly fair priority scheduler.

### 6.1. Multiple consumers waiting on the same List

~~~text
Consumer A: BLPOP queue:work 0  (blocked first)
Consumer B: BLPOP queue:work 0  (blocked second)
Producer:   RPUSH queue:work job-1
~~~

When the List is empty and multiple clients wait on the same key, Redis generally serves blocked clients **in the order they entered the wait queue** for that key. If a producer pushes multiple elements, consumers can be served sequentially.

Do not interpret this as a system-wide fair load-distribution guarantee. Once a consumer receives an element, its processing speed and when it returns to BLPOP determine subsequent deliveries. Fast workers can consume far more jobs than slow workers.

When using multiple Redis Cluster nodes, each List is routed by hash slot and waiting state lives on the node managing that key.

## 7. Pop Atomicity vs. Job Delivery Guarantees

**BLPOP and BRPOP pop an element from a List atomically** on the Redis server: two workers will not both pop the same element from a List via two independent successful commands as long as the keyspace is not restored or rewritten outside this model.

However, "an element is popped once" **is not equivalent to** "a job is processed successfully once".

~~~mermaid
sequenceDiagram
    participant Producer as Producer
    participant Redis as Redis List
    participant Worker as Worker A
    Producer->>Redis: RPUSH jobs job-17
    Redis-->>Producer: OK / list length
    Worker->>Redis: BLPOP jobs 0
    Redis-->>Worker: [jobs, job-17]
    Note over Redis: job-17 is no longer in jobs
    Note over Worker: Worker crashes before saving result
    Note over Redis,Worker: No ACK or auto-redelivery from BLPOP
~~~

**Business data-loss point:** if the worker dies **after Redis has popped the item but before the job finishes**, Redis does not automatically put the element back into the List. Client command timeouts can also leave an uncertain outcome: Redis may have popped the element while the application never received it to process.

Therefore, BLPOP/BRPOP are best suited for tasks that:

- Can tolerate losing some elements, or have another source of truth to regenerate them.
- Run as simple background work without requiring per-item acks, retries, or auditing.
- Already have business-level recovery mechanisms and accept the risk of a worker crashing right after pop.

For orders, payments, critical emails, or mandatory events, add an acknowledgement/recovery pattern or choose a more suitable queueing mechanism.

## 8. Improving Reliability with the BLMOVE Queue Pattern

### 8.1. Atomic move from pending to processing

Redis 6.2 added **BLMOVE**, which can wait for an element and then **move** it from a source List to a destination List in the same operation:

~~~redis
BLMOVE source destination LEFT|RIGHT LEFT|RIGHT timeout
~~~

Example using pending populated via **LPUSH** and popped from the right (**FIFO**):

~~~text
Producer: LPUSH jobs:{email}:pending job-001
Consumer: BLMOVE jobs:{email}:pending jobs:{email}:processing RIGHT LEFT 10
~~~

BLMOVE takes the element from the right end of **pending**, simultaneously inserts it at the left end of **processing**, and **returns the element's value**. Moving between the two Lists is atomic within the Redis node.

~~~mermaid
flowchart LR
    P["Producer LPUSH"] --> A["jobs:{email}:pending"]
    A -->|"BLMOVE RIGHT LEFT"| B["jobs:{email}:processing"]
    B --> C["Worker processes"]
    C -->|"LREM on success"| D["Acknowledged"]
    B -->|"Worker crashes"| R["Requires scan and requeue mechanism"]
    R --> A
~~~

With this pattern, if the worker crashes right after BLMOVE returns, the element **does not vanish from all Lists**: it remains in processing so a recovery process can re-examine it.

### 8.2. Acknowledging completion with LREM

Once the task completes:

~~~redis
LREM jobs:{email}:processing 1 job-001
~~~

**LREM key 1 value** removes one matching element starting from the left end of the List and returns the count removed. However:

- If multiple jobs share the same payload string, **LREM can delete the wrong entry**. Assign **unique job IDs** and represent data unambiguously.
- You must track **processing timestamps**, worker ownership, and lease durations to know which jobs are genuinely overdue.
- If a worker dies, Redis **does not automatically move elements back from processing to pending**. You need a reaper/recovery worker, or a built-in queue management mechanism.
- If a worker finishes business processing and crashes before LREM, the job may be redelivered and **processed twice**. Idempotency is required during processing.

### 8.3. BRPOPLPUSH and replacing it with BLMOVE

In Redis prior to 6.2, a common pattern was:

~~~redis
BRPOPLPUSH source destination timeout
~~~

This command popped from the right of source and pushed to the left of destination. Starting in Redis 6.2, **BLMOVE source destination RIGHT LEFT timeout** expresses the same transfer direction and is preferred for new code. **BRPOPLPUSH** is marked deprecated in modern Redis versions.

With Redis Cluster, **source and destination must share the same hash slot**. Hash tags such as **jobs:{email}:pending** and **jobs:{email}:processing** satisfy this constraint.

BLMOVE is only one component of an **at-least-once workflow if the system actively requeues and retries**; it does not provide exactly-once delivery or built-in acks, and still depends on Redis persistence/replication.

## 9. When Should You Use Redis Streams?

**Redis Streams** provide useful primitives for work queues that need state tracking:

- **XADD** appends an entry with an ID to the Stream.
- **XREADGROUP** lets consumer groups read entries under their respective delivery policies.
- **Pending Entries List (PEL)** lets the group track entries delivered but not yet acknowledged.
- **XACK** acknowledges processing completion.
- **XAUTOCLAIM** or other claim commands help reclaim entries pending too long.

The Streams model is more convenient than List + BLMOVE if the system needs auditing, consumer groups, retries, and multi-worker recovery. Even so, Streams **do not guarantee end-to-end exactly-once** via XACK alone; consumers still need idempotency, error handling, and persistence/replication policies. Trimming, deleting, or evicting a Stream can still lose data regardless of PEL.

| Requirement | List + BLPOP/BRPOP | List + BLMOVE | Streams + consumer group |
| --- | --- | --- | --- |
| Worker waits for data | Yes | Yes | Yes (XREADGROUP BLOCK) |
| Simple, minimal state | Very suitable | Moderate | More complex |
| Pops out of pending | Yes | Yes, while moving to processing | Entry remains in Stream per retention policy |
| Built-in ACK | No | No; custom LREM and metadata | Has XACK and PEL |
| Auto-retry jobs on worker crash | No | No; requires reaper | Requires claim/retry config and logic |
| Easy per-consumer pending inspection | No | Must build manually | Built-in structures |
| Guarantees exactly-once processing | No | No | Not automatically |

The choice depends on business reliability, operational capacity, and data retention needs. You do not need Streams for a tiny test queue, nor should you use bare BLPOP as a transaction-guaranteed system without a recovery plan.

## 10. Redis Cluster and Multi-Key Blocking

With Redis Cluster, every key belongs to a **hash slot**. When calling BLPOP or BRPOP with multiple Lists in one command, the keys must satisfy multi-key routing requirements.

An example that can hit **CROSSSLOT**:

~~~redis
BLPOP queue:urgent queue:normal 5
~~~

These two names are not guaranteed to land in the same hash slot. Design keys with a shared hash tag if they must be checked in the same command:

~~~redis
BLPOP queue:{tenant42}:urgent queue:{tenant42}:normal 5
~~~

Both use **{tenant42}**, placing them in the same slot.

A single List like **queue:{tenant42}:jobs** works within one slot without needing multiple keys in the same slot. However, all producers and consumers for that List hit the primary managing that slot; if the queue is huge, it can become a load hotspot.

Things to keep in mind:

1. The client must **be Redis Cluster-aware** and route to the primary owning the slot.
2. During failover, slot migration, or disconnect, a waiting BLPOP command may be interrupted and require reconnecting.
3. **Do not treat pops acknowledged on an old primary as unconditionally durable** under asynchronous replication and failover.
4. To distribute load, use multiple Lists by tenant/shard or switch to a queue structure with appropriate partitioning rules.
5. Do not put a single **{global}** hash tag on all tenants just to avoid CROSSSLOT, as that concentrates all traffic into one slot.

## 11. Java with Lettuce: Dedicating Connections for BLPOP

Lettuce is a widely used Redis client in Java and Spring Data Redis. For blocking commands, **create a dedicated connection for workers** and use separate connections for producers, caches, and CRUD operations.

### 11.1. Blocking consumer using a dedicated connection

The following example uses the Lettuce sync API:

~~~java
import io.lettuce.core.KeyValue;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class BlockingListWorker {

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try {
            // This connection is dedicated exclusively to the consumer loop.
            try (StatefulRedisConnection<String, String> blockingConnection =
                    client.connect()) {

                RedisCommands<String, String> commands =
                    blockingConnection.sync();

                boolean running = true;

                while (running && !Thread.currentThread().isInterrupted()) {
                    // Wait finitely so we have a chance to check stop state.
                    KeyValue<String, String> popped =
                        commands.blpop(5, "lab:queue:jobs");

                    if (popped == null) {
                        continue; // 5 seconds elapsed with no job.
                    }

                    String key = popped.getKey();
                    String job = popped.getValue();

                    System.out.printf("Received from %s: %s%n", key, job);

                    // Process the actual job here.
                    // With BLPOP, the job has already been removed from the source List.
                }
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

To test, open another terminal:

~~~bash
redis-cli RPUSH lab:queue:jobs job-1
redis-cli RPUSH lab:queue:jobs job-2
~~~

The worker retrieves jobs in FIFO order because the producer uses **RPUSH** and the consumer uses **BLPOP**.

**Implementation notes:**

- The example assumes local Redis without authentication/TLS; client configuration must match the real environment.
- Depending on the Lettuce version, command timeouts may need to be configured so **command timeout exceeds the 5-second block duration**, plus margin. Verify actual client configuration before running.
- Some APIs represent timeouts as **null**; when using other libraries or versions, check the return type and handle it properly.
- Setting the **running** flag to false from another thread does not immediately terminate an infinite BLPOP call. Choose a finite block duration or a controlled connection-close mechanism.
- This lesson uses the **sync API** for readability. With async/reactive APIs, the connection still must not be shared with unrelated commands while blocked on the server.

### 11.2. Producer using a separate connection

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class ListProducer {

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try {
            try (StatefulRedisConnection<String, String> producerConnection =
                    client.connect()) {

                long length = producerConnection.sync().rpush(
                    "lab:queue:jobs",
                    "job-3",
                    "job-4"
                );

                System.out.println("Queue length after push: " + length);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

This uses two processes for easy observation. In a real application, manage a shared RedisClient across the service lifecycle rather than **creating a new RedisClient per request**. Consumers use dedicated connections; producers use separately managed normal connections.

### 11.3. Configuring appropriate Lettuce timeouts

An illustrative configuration for allowing a 5-second wait on Redis:

~~~yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      connect-timeout: 2s
      timeout: 8s
~~~

The configuration above is for **Spring Boot 3.x**, specifying the application-side command timeout. It **does not create a dedicated connection** for consumers via YAML alone. Separating connections must be done in application structure (for example, a separate RedisConnectionFactory, dedicated pool config, or managed connection) depending on your Spring Data Redis/Lettuce version.

When calling BLPOP via Spring Data Redis, you can use **ListOperations.leftPop(key, Duration.ofSeconds(5))** if supported by your version; also verify actual connection behavior, as Spring Data Redis connection management can differ from direct Lettuce code.

### 11.4. Canceling workers and shutdown

A sound worker shutdown sequence:

1. **Stop accepting new work** according to application lifecycle state.
2. Use a **finite timeout** (e.g., 5 seconds) so BLPOP periodically returns and the loop checks the shutdown flag.
3. Allow already-claimed jobs to finish or be handled under recovery rules.
4. Close the **blocking connection**, then close RedisClient/pools when no longer needed.
5. Log the stop reason and in-flight job count without logging sensitive payloads.

If forced to use timeout 0, closing the connection or unblocking may be options to release the worker. However, closing a connection or canceling a Future **does not guarantee** Redis did not already pop an element; be prepared for ambiguous outcomes.

## 12. CLIENT LIST, CLIENT UNBLOCK, and Diagnosing Blocked Clients

### 12.1. Inspecting blocked clients

From a **separate admin connection** with appropriate permissions:

~~~bash
redis-cli INFO clients
redis-cli CLIENT LIST
~~~

**INFO clients** includes metrics such as **blocked_clients**, reporting the number of clients currently waiting in blocking operations at query time. **CLIENT LIST** lists details for each connection, including ID, flags, address, connection age, idle time, and recent command.

In some versions, **flags** shows **b** for a blocked client. Do not rely exclusively on a single flag character if your Redis version or metric format changes; cross-check the current commands and documentation for your version.

Example:

~~~bash
redis-cli INFO clients
# ... blocked_clients:3 ...

redis-cli CLIENT LIST
# ... id=123 ... flags=b ... cmd=blpop ...
~~~

This is **illustrative output**, not a fixed result.

### 12.2. Unblocking via CLIENT UNBLOCK

In terminal A:

~~~bash
redis-cli CLIENT ID
# Example returns 123
redis-cli BLPOP lab:queue:empty 0
~~~

In terminal B:

~~~bash
redis-cli CLIENT UNBLOCK 123 ERROR
# (integer) 1 if a blocked client was unblocked
~~~

Redis returns an error to terminal A due to **ERROR** mode. You can also use:

~~~redis
CLIENT UNBLOCK 123 TIMEOUT
~~~

to produce a reply equivalent to when a blocking command times out.

**CLIENT UNBLOCK** only applies to clients blocked in a Redis-supported blocking state; it is not a general cancel command for GET/SET/INCR or a rollback for completed operations. Administrative actions require appropriate ACL permissions and verifying the **exact connection ID** beforehand.

### 12.3. CLIENT KILL can close a connection

If you need to terminate a connection completely, Redis also provides **CLIENT KILL ID <id>**. This closes the connection; it does not undo popped jobs or executed writes. Use it under controlled incident response procedures to avoid closing another application's connection by mistake.

### 12.4. Common symptoms

| Symptom | Cause to check | Remediation |
| --- | --- | --- |
| GET/SET times out while consumer runs BLPOP 0 | Sharing socket with blocking command | Give the consumer a dedicated connection. |
| Pool exhausted even though Redis has room | Pool slots all held by blocking workers | Dedicated pool, size pool appropriately. |
| Worker times out every 5s, receives no jobs | No producer, wrong key/DB, jobs not enqueued | Check key, connection, RPUSH/LPUSH, and producer logs. |
| Jobs exist in List but worker does not pick up | Worker listening on wrong key, wrong Redis node, connection error, or wrong TYPE | Check LLEN, TYPE, CLIENT LIST, key name, and routing. |
| Worker receives job then crashes, job vanishes | BLPOP deleted the element, no ACK | Consider BLMOVE/Streams with recovery and idempotency. |
| Long backlog despite many workers | Slow workers, too few consumers, hot slot, or downstream bottleneck | Monitor LLEN, enqueue/dequeue rates, CPU, and worker count. |
| App reports command timeout before BLPOP expires | Client command timeout shorter than blocking timeout | Align timeout budgets and cancellation handling. |
| Workers lose connection after failover | Stale connection to node no longer serving slot | Reconnect with cluster-aware client, handle ambiguous outcomes. |
| Cannot BLPOP multiple Lists on Cluster | Keys belong to different hash slots | Use a common hash tag for related keys. |

### 12.5. Metrics to monitor

On **Redis**: blocked clients count, connected clients, rejected connections, LLEN of critical queues, INFO stats, INFO memory, latency, and replication status.

In the **Java application**: waiting worker count, jobs enqueued/dequeued per second, time from enqueue to claim, processing time, command timeout/reconnect errors, requeue count, and overdue pending jobs (if using BLMOVE).

**LLEN only measures elements currently remaining in the List**. With BLPOP, in-flight jobs have already left the List; LLEN = 0 does not prove no work is still in progress.

## 13. Common Misunderstandings

### 13.1. BLPOP inside MULTI/EXEC

Blocking commands invoked inside a **MULTI/EXEC** transaction do not behave like standalone BLPOP calls that wait indefinitely. When the List has no elements, a blocking command in a transaction context returns nil rather than blocking EXEC to wait for data.

Do not use **MULTI/EXEC + BLPOP** to build a "wait until a job exists and then run the transaction" flow. If you need to wait and transition state atomically, use BLMOVE for an appropriate List model or another queueing tool.

### 13.2. Command timeout does not prove nothing was popped

~~~text
t=0s: Java sends BLPOP queue 10
t=2s: Producer pushes job
t=3s: Java client times out due to stall/network issue
~~~

Redis **may have already popped the job at t=2s** while the client failed to receive a valid reply before its deadline. Immediately retrying can pick up another job, while the earlier job must be reconciled by business logic.

### 13.3. A consumer is not a subscription

BLPOP does not broadcast a copy of the same element to every worker. If multiple systems must receive the same event, design fan-out: multiple queues, Pub/Sub, or Streams with separate consumer groups depending on durability requirements.

### 13.4. Blocking commands do not guarantee persistence

When RPUSH returns success, data may not yet be durably fsynced or fully replicated. When a worker claims a job, the pop is also a data mutation. If a primary fails and failover occurs before updates are propagated/persisted according to configuration, post-recovery List state may differ from what the client observed.

Critical transactional workloads must evaluate RDB/AOF, replication, retry/idempotency, and external sources of truth rather than treating BLPOP as an absolute durability guarantee.

## 14. Practice on Local or Staging Redis

Run only in an isolated learning environment using the **lab:** prefix.

### Exercise 1 — Test FIFO in both directions

Run:

~~~bash
redis-cli DEL lab:list:fifo1 lab:list:fifo2

redis-cli RPUSH lab:list:fifo1 A B C
redis-cli BLPOP lab:list:fifo1 1

redis-cli LPUSH lab:list:fifo2 A B C
redis-cli BRPOP lab:list:fifo2 1
~~~

Both blocking pops return **A** if no other process modified the Lists. Explain how element ordering is formed in both approaches.

### Exercise 2 — Observe blocking when the List does not exist yet

In terminal A:

~~~bash
redis-cli DEL lab:list:wait
redis-cli BLPOP lab:list:wait 10
~~~

In terminal B, within 10 seconds:

~~~bash
redis-cli RPUSH lab:list:wait first-job
~~~

Observe terminal A returning the key name and value. Repeat without pushing an element to observe the nil timeout result.

### Exercise 3 — Test multi-key priority ordering

~~~bash
redis-cli DEL lab:list:high lab:list:low
redis-cli RPUSH lab:list:low low-001
redis-cli RPUSH lab:list:high high-001

redis-cli BLPOP lab:list:high lab:list:low 1
redis-cli BLPOP lab:list:high lab:list:low 1
~~~

Predict receiving high first and low second. Analyze what happens when high always has a backlog and low waits indefinitely.

### Exercise 4 — Observe blocked_clients

In terminal A run:

~~~bash
redis-cli BLPOP lab:list:never 0
~~~

In terminal B:

~~~bash
redis-cli INFO clients
redis-cli CLIENT LIST
~~~

Locate `blocked_clients` and details of the waiting client. If you want to unblock via admin command, verify the actual client ID before calling **CLIENT UNBLOCK <id> ERROR**; in the real CLI replace `<id>` with the number, without angle brackets.

### Exercise 5 — Simulate worker failure after BLPOP

1. Producer pushes `job-1` into a List.
2. Worker uses BLPOP to pop `job-1`.
3. Simulate the worker crashing immediately after receiving without saving results.
4. Check LLEN: is `job-1` still in the List?
5. Propose a BLMOVE or Streams design so another worker can reclaim the job.

### Exercise 6 — Sizing 20 Java pods

Suppose each pod has 4 blocking consumers and a separate cache pool. Calculate the minimum number of blocking connections to a single Redis node (**20 × 4 = 80**), then list other connection sources to account for. Describe worker shutdown, command timeouts, backlog monitoring, and failover handling.

### Self-Assessment Questions

1. Which push/pop direction pairs produce FIFO when using BLPOP or BRPOP?
2. Why can BLPOP block when the List key does not exist yet?
3. What does BLPOP return on timeout, and does that mean the Redis connection failed?
4. Why should a thread-safe Lettuce connection still not be shared between BLPOP and GET?
5. With three Lists in BLPOP, which List does Redis choose if all three have elements?
6. Why can a job returned by BLPOP be lost if the worker crashes before finishing?
7. What does BLMOVE improve over BLPOP, and what still has to be built manually?
8. Why is CLIENT UNBLOCK not a rollback mechanism?
9. When should Streams consumer groups be preferred over blocking Lists?
10. In Redis Cluster, what rule must keys in a multi-List BLPOP satisfy?
11. Why must Java command timeout be evaluated alongside the Redis blocking timeout?
12. Does LLEN = 0 prove there is no work still being processed?

**Key takeaway:** **BLPOP** waits and pops from the left end; **BRPOP** waits and pops from the right end. Use consistent push/pop pairs to preserve queue ordering. Each blocking consumer should have a **dedicated Redis connection or dedicated pool**, along with appropriate timeouts and shutdown handling. For critical jobs, add **acknowledgements, recovery, and idempotency**, or use Redis Streams rather than assuming BLPOP guarantees successful completion.
