# Connect Timeouts, Command Timeouts, and Request Cancellation in Redis

In systems using Redis as a cache, session store, counter, queue, or Streams processor, an application must know **how long connecting takes**, **how long it waits for a command result**, and **what happens when the application stops waiting**. These three questions are related, yet they do not share the same answer.

A mistake that easily causes data loss or double execution is interpreting a **command timeout** as "Redis cancelled the command." In reality, a timeout typically indicates that **the client did not receive a result within its deadline**. Redis may not have seen the command yet, may be executing it, or may have finished executing it while the reply has not reached the application. This lesson belongs to the **Protocols and Connections** chapter of the Redis module, moving from the RESP protocol and TCP connections to Java client timeout configuration, proper cancellation handling, and strategies for uncertain outcomes.

## 1. Lifecycle of a Redis request

Typically, a Redis client exchanges commands and replies over a TCP connection using the **RESP** (Redis Serialization Protocol) protocol. When TLS is enabled, RESP data travels inside the TLS channel. Applications can use a shared connection, a connection pool, or separate connections for different workload types.

~~~mermaid
sequenceDiagram
    participant App as Java Application
    participant Client as Redis client / pool
    participant Net as TCP / TLS / network
    participant Redis as Redis server
    App->>Client: Borrow connection or submit command
    opt No connection ready yet
        Client->>Net: DNS, TCP connect, TLS if enabled
        Net->>Redis: Establish TCP/TLS session
        Redis-->>Client: Session ready; AUTH/HELLO when needed
    end
    Client->>Net: Send RESP request
    Net->>Redis: Deliver command
    Redis->>Redis: Schedule, execute, build reply
    Redis-->>Net: RESP reply
    Net-->>Client: Bytes received
    Client-->>App: Result or error
~~~

During a typical request, the application may wait across several stages:

1. **Waiting to acquire a connection** from the pool when all connections are busy.
2. **Resolving the hostname and establishing TCP** if a new connection must be opened.
3. **TLS handshake, authentication, and session initialization** such as AUTH/HELLO, depending on configuration.
4. **Enqueuing the command on the client side**, writing bytes onto the socket, and waiting for Redis to process it.
5. **Reading the reply** from Redis and completing the application task.

Do not assume a single timeout parameter precisely controls all of these steps. The scope of each timeout parameter depends on the Java library, version, and connection configuration.

| Timeout type | Common units | Where configured | When it expires |
| --- | --- | --- | --- |
| **Pool acquisition timeout** | ms, s | Application-side pool | Failed to borrow a connection within the deadline; Redis command may not have been sent yet. |
| **Connect timeout** | ms, s | TCP socket / Redis client | TCP establishment attempt to the target address exceeded the deadline. |
| **TLS / handshake timeout** | ms, s | Client or TLS library | Session setup steps failed to complete in time. |
| **Command timeout** | ms, s | Redis client | Client did not receive a complete command result by the deadline; server-side execution status may be unknown. |
| **Read / socket timeout** | ms, s | Network library, if present | Failed to read data per socket policy; check how the library maps this to command errors. |
| **Redis server timeout** | s | Redis **timeout** parameter | Redis may close normal clients idle for too long; not a deadline for a single command. |
| **Blocking command wait duration** | ms or s depending on command | Parameter of the Redis command itself | Redis stops waiting for the condition and returns a blocking command timeout result. |

Distinguish the **deadline for the overall business operation** from individual technical timeouts. For example, an HTTP request might have an 800 ms deadline, while connect timeout is 2 seconds and command timeout is 3 seconds. Without coordinating budgets, a lower-layer request can keep running after the HTTP request has already timed out.

## 2. Connect timeout: bounding connection establishment

### 2.1. What counts as a successful connection?

To send commands, the client needs a usable communication channel. For Redis over TCP, this process can involve:

- Resolving DNS from hostname to IP address.
- Attempting a TCP connection to Redis or a proxy/load balancer address.
- Performing a TLS handshake if Redis requires TLS.
- Sending required initialization commands such as AUTH, HELLO, and SELECT; in Redis Cluster, the client may also need topology metadata.

**Connect timeout** normally bounds the **TCP connect** phase. Do not assume it acts as a combined time budget for DNS, TLS, authentication, cluster discovery, and the first command. Some clients have separate deadline policies for those steps.

Example:

- TCP connect is allowed to wait up to **2 seconds**.
- After TCP completes, the client still must perform the TLS handshake and authenticate.
- The first GET command is then subject to **command timeout**.

Therefore, a "2-second connect timeout" does not mean the entire path from creating a Redis client to receiving GET in the application is guaranteed to finish within 2 seconds.

### 2.2. Causes of connect timeouts

| Cause | Symptom | What to check |
| --- | --- | --- |
| Wrong host, port, or DNS | Cannot reach server; hostname resolution errors | Host/port, DNS records, service discovery configuration. |
| Unreachable network or blocked by firewall | TCP connect hangs until timeout, or connection refused | Network path, security groups, firewalls, routes, proxies. |
| Redis or proxy overloaded by concurrent connects | Spike in connection creation errors at peak load | Client count, **maxclients** limit, backlog, connection churn. |
| Service uses TLS but client is misconfigured | TCP may connect, then handshake fails | TLS endpoint, certificates, SNI, enabled protocol versions. |
| Redis Cluster topology change or failover | Connecting to old node fails; slow topology refresh | Cluster-aware client, seed nodes, and reconnect mechanism. |

With **connection refused**, the OS may error immediately rather than waiting out the full connect timeout; when TCP packets are silently dropped, connect timeout is likely the deciding limit. Errors like **NOAUTH** or **WRONGPASS** are authentication errors; increasing connect timeout will not solve them.

### 2.3. Design principles

Set a **finite** connect timeout tuned to the network latency between the application and Redis. For Redis in the same network region, a few seconds can be a starting point for testing, though no fixed number fits every system. Combine retries with a **max attempt cap**, **exponential backoff**, and **jitter** to prevent multiple replicas from causing a connection storm after an outage.

Do not create and close a new Redis client on every HTTP request. Most Java clients like Lettuce manage long-lived connections and auto-reconnect. Pool sizing, if pooling is used, must be balanced against pod count and Redis's actual connection limit.

## 3. Command timeout: how long the application waits for a command result

### 3.1. Timeout does not mean the command was rolled back

**Command timeout** is the deadline the client enforces while waiting for a result. During that window, several stages occur:

~~~mermaid
flowchart LR
    A["Application sends command"] --> B["Client queue"]
    B --> C["Send over TCP"]
    C --> D["Redis receives and executes"]
    D --> E["Send reply"]
    E --> F["Client receives result"]
    T["Command deadline expires"] -.-> B
    T -.-> C
    T -.-> D
    T -.-> E
~~~

Timeout measurement can include time spent waiting in the client queue, network transit time, and reply reception time. Exact details of when the timer starts and how timed-out commands are handled depend on the client. The Redis server generally does not know the application's deadline for regular commands.

Suppose an application sends:

~~~redis
INCR stats:page-views
~~~

After 3 seconds, the Java client throws a **TimeoutException**. There are at least three possibilities:

1. The command never reached Redis because it stayed queued on the client or the connection failed.
2. Redis received it and is processing it, or is waiting on a blocking command condition.
3. Redis incremented the counter successfully, yet the reply arrived late or was lost on the way back.

If you automatically resend **INCR** after a timeout when the first attempt actually succeeded, the counter may increment **twice**. Redis does not provide distributed transactions across application and network to restore an "assuredly unexecuted" state.

### 3.2. Deadline timeline example

| Timestamp | Event |
| --- | --- |
| 0 ms | Application sends **INCR orders:processed**. |
| 15 ms | Command reaches Redis and executes; counter increments by one. |
| 25 ms | Redis places the reply onto the TCP stream. |
| 3000 ms | Client still has not received a valid reply; the 3-second command timeout expires. |
| After 3000 ms | Application sees a timeout error even though the data mutation may have occurred. |

This is an illustrative scenario, not a claim that TCP drops replies in that exact manner. The goal is to emphasize that **lack of a reply does not prove lack of side effects**.

### 3.3. Why a GET command can still time out

GET normally has a very short execution time on Redis, yet can still take a long time from the application's perspective when:

- The application queues many commands behind a busy connection or a prior slow command.
- Reconnect storms, topology changes, or network latency spikes occur.
- Redis experiences heavy load, a slow command occupies the event loop, or the host lacks resources.
- TLS/proxy layers, the client event loop, or application threads stall.
- Pool saturation causes connection-wait time to eat the entire business budget.

**SLOWLOG** only records commands exceeding the server-side execution threshold and does not reflect total network transit or client-side queuing time. Not seeing a command in SLOWLOG is insufficient to conclude end-to-end Redis requests are fast.

### 3.4. How to choose a command timeout

Choose based on **measured latency**, business priority, and command type:

- Cache GET/SET calls generally have shorter deadlines than background jobs running blocking commands.
- Queries returning large payloads, large pipelines, or failover periods require tailored policies instead of copying a single value everywhere.
- Align application timeouts with the HTTP deadline, retry count, and total retry budget.
- Under rising load, measure median, p95/p99 latency, and timeout rates before raising limits; overly long timeouts leave requests hanging and tying up resources.

A large command timeout delays error detection, while an overly small timeout produces many ambiguous outcomes and redundant retries. **Never use increasing timeouts as a substitute for investigating the bottleneck.**

## 4. Request cancellation: at which layer and how far does it reach?

An application may actively stop waiting because a user closed a page, an HTTP request was cancelled, a Java Future was cancelled, or a deadline passed. However, **cancelling work on the application side** and **cancelling a command Redis already received** are two different things.

### 4.1. By execution stage

| Where is the command? | What the application can do | Guaranteed Redis hasn't run it? |
| --- | --- | --- |
| Not yet submitted to client or waiting to borrow a connection | Stop creating the task; cancel pool wait | Can know it wasn't sent if the app strictly controls this stage. |
| In client-side queue, not yet written to socket | Some libraries support removing commands from the queue or cancelling the Future | **Depends on library and timing**; race exists if the command was just dispatched. |
| Already written to socket | Cancel Future/callback; close connection if needed | **No**. Command may have reached Redis. |
| Redis is executing a normal command | No generic RESP "CANCEL request-id" command exists to undo arbitrary commands | **No**. |
| Redis executed and is sending the reply | Client can stop reading/displaying the result | **No**. Side effects already occurred. |

For regular Redis commands, there is no mechanism where "any command can be cancelled and rolled back simply by closing the socket." A write command that executed can remain in memory, AOF, or replicated state accordingly.

Additionally, many Redis clients allow **pipelining**: sending multiple commands back-to-back before reading replies. On a single TCP connection, replies follow the request order per the protocol. If one command times out while the connection remains reused, the library must preserve accurate request-to-reply matching. Therefore, **do not manually read/discard bytes off a RESP socket to "skip" a slow reply**; use the API provided by the client.

### 4.2. Java Futures and stopping waiting

The example below illustrates timed waiting with **Lettuce**:

~~~java
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class RedisTimeoutExample {
    public static long increment(
            StatefulRedisConnection<String, String> connection)
            throws InterruptedException, ExecutionException, TimeoutException {

        RedisFuture<Long> pending =
                connection.async().incr("counter:page-views");

        // Caller-side deadline: wait at most 3 seconds.
        // This does not prove Redis stopped executing after 3 seconds.
        return pending.get(3, TimeUnit.SECONDS);
    }
}
~~~

If **get(3, TimeUnit.SECONDS)** throws **TimeoutException**, the Java thread stops blocking on that call, yet the Future or request may still be in progress. **Calling Future.get with a timeout does not automatically cancel the Future**. Even if code calls **pending.cancel(...)**, you cannot assume the **INCR** command was retracted from Redis.

In real applications, manage client/connection lifecycles and define an explicit policy for uncertain outcomes. Do not fire another **INCR** merely because the prior call timed out.

### 4.3. Closing a connection is not a rollback

When an application closes a socket:

- Commands **that have not reached the server** may not execute.
- Commands **already executed by Redis** retain their effects.
- Some commands **blocked waiting for data** may be released by Redis once it detects the connection closed.
- A running script/function may not stop immediately just because the client closed its connection.

How quickly Redis detects a broken socket depends on TCP and intermediate networks. That is why you must separate **connection loss**, **command timeout**, **Future cancellation**, and **server-side task cancellation**.

## 5. Blocking commands and intentional unblocking mechanisms

Redis provides commands that wait for a condition instead of replying immediately, such as **BLPOP**, **BRPOP**, **BZPOPMIN**, **XREAD BLOCK**, and **XREADGROUP BLOCK**. The command's wait timeout is its own argument, distinct from the Java client's command timeout.

### 5.1. Choosing sensible timeout ordering

Suppose a worker waits for a List element for up to 5 seconds:

~~~redis
BLPOP queue:demo 5
~~~

If the Java client sets a **2-second** command timeout, the application can throw a timeout before **BLPOP** finishes waiting on Redis. While the client stops waiting, the connection/server may still hold the waiting state depending on library behavior and connection closure timing. With **BLPOP**, a popped element is removed from the List; blind retries can cause the application to lose track of popped items or grab a different item.

A helpful rule of thumb is: **a blocking call's command timeout should exceed the Redis BLOCK duration plus headroom for network and reply handling**, unless the application deliberately implements an independent cancellation mechanism. For commands with BLOCK set to 0 (wait indefinitely), design a dedicated strategy for worker shutdown, reconnection, and state recovery.

Example waiting on a Stream for up to 5,000 milliseconds:

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS events:orders $
~~~

The **BLOCK** parameter of XREAD is in **milliseconds**, whereas **BLPOP**'s timeout argument is in **seconds** (exact syntax also depends on Redis version). Do not confuse units across commands.

### 5.2. CLIENT UNBLOCK

Redis provides the administrative command **CLIENT UNBLOCK** for **a client currently blocked on a blocking command**. Illustrative workflow in a test environment:

Connection A:

~~~redis
CLIENT ID
~~~

Suppose the result is **123**. Next, on the same Connection A:

~~~redis
BLPOP queue:demo 0
~~~

From administrative Connection B, with sufficient ACL permissions:

~~~redis
CLIENT UNBLOCK 123 ERROR
~~~

Redis actively releases client 123's blocked state and returns an error per **ERROR** mode. You can use **TIMEOUT** to produce a reply equivalent to the blocking command timing out. The reply from **CLIENT UNBLOCK** indicates how many clients were unblocked, not a rollback status of any write command.

**CLIENT UNBLOCK only applies to blocked clients**, not as a general cancellation mechanism for GET, SET, INCR, Lua scripts, or arbitrary requests. Do not reuse a stale client ID without checking because the connection may have changed.

### 5.3. Other special mechanisms

- **CLIENT KILL** closes the specified client connection. It can free hung connections, yet **it does not undo executed commands**. It requires appropriate administrative privileges and care when picking client IDs.
- **SCRIPT KILL** can terminate a running Lua script **only when the script has not performed any writes**; once it has written, Redis refuses normal termination to preserve atomicity. Versions with Redis Functions also offer **FUNCTION KILL** under similar rules. These are emergency operational tools, not application transaction-abort APIs.
- **UNSUBSCRIBE** or **PUNSUBSCRIBE** stops Pub/Sub channel subscriptions; this manages subscriptions and does not retract already-sent messages.

For work queues requiring reliable recovery, **Redis Streams consumer groups** provide **XACK** and pending entries to track completion acknowledgments. This mechanism is generally far better suited than relying solely on **BLPOP** and assuming a timeout means work was never received.

## 6. Redis server timeouts vs. network-layer timeouts

Several parameters are easily misconfigured when designing deadlines:

~~~conf
# Redis server: 0 means normal idle clients are not automatically closed.
timeout 0

# TCP keepalive probes the connection path at the TCP layer.
tcp-keepalive 300

# Maximum concurrent client connections (example).
maxclients 10000
~~~

| Parameter | What it controls | What it does not guarantee |
| --- | --- | --- |
| **timeout** in redis.conf | Policy for closing normal client connections idle beyond a set duration | Not a deadline for a running GET/SET/INCR; not Java's connect timeout. |
| **tcp-keepalive** | OS-implemented TCP probes; helps detect unresponsive peers | Does not guarantee a Redis command finishes in time; not a Redis-layer PING command. |
| **maxclients** | Maximum concurrent client connections Redis accepts, bounded by OS limits | Not a commands/second cap or wait limit when an application pool is full. |

With a connection pool, Redis may hold sockets idle for long periods. If server **timeout** is positive, Redis may close that connection before its next use. If a NAT, firewall, or load balancer enforces a shorter **idle timeout**, it can break the connection even when Redis has **timeout 0**.

TCP keepalive only helps manage network connection state; keepalive packets **are not equivalent to Redis commands and do not extend key TTLs**. Pool timeouts, keepalive, and Java reconnect behavior must be tuned to match your real network path.

## 7. Java configuration with Spring Boot and Lettuce

For applications using **Spring Boot 3.x**, **Spring Data Redis**, and the **Lettuce** client, refer to the following configuration:

~~~yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379

      # TCP establishment wait timeout within client-supported scope.
      connect-timeout: 2s

      # Application-side timeout waiting for Redis command execution/reply.
      timeout: 3s

      lettuce:
        pool:
          max-active: 12
          max-idle: 8
          min-idle: 0
          max-wait: 1s
~~~

This is an **application-side** example and does not replace Redis server configuration. Pool settings take effect when the project uses Lettuce pooling with the appropriate dependency, typically **commons-pool2**. Lettuce also supports safely sharing a single connection across many normal tasks; you do not necessarily need pooling unless warranted.

Quick reference table:

| Illustrative property | Meaning |
| --- | --- |
| **spring.data.redis.connect-timeout: 2s** | Client connection establishment time budget. |
| **spring.data.redis.timeout: 3s** | Timeout for Redis command operations per Spring Data/Lettuce configuration. |
| **spring.data.redis.lettuce.pool.max-wait: 1s** | Maximum wait time to borrow a connection when pooling is enabled and exhausted. |
| **spring.data.redis.lettuce.pool.max-active: 12** | Maximum active connections in the configured pool. |

The property names above correspond to Spring Boot 3.x; Spring Boot 2.x may use the **spring.redis** prefix. Verify your actual framework version's properties before copying.

### 7.1. Java timeout scenario

Suppose an HTTP API has a 1,500 ms deadline, yet the Redis command timeout is set to 3 seconds. The API can return 504 after 1,500 ms before the Redis client even reports a command timeout. That might be acceptable if background work is intentionally allowed to finish, yet it is very dangerous for writes if the HTTP layer retries automatically without a request identifier.

To eliminate ambiguity:

1. Define the **business request deadline** at the HTTP / worker layer.
2. Allocate budget across pool wait, connect, Redis command, and application processing.
3. Cap retries within the total deadline rather than letting every retry take a full command timeout.
4. For side-effecting writes, define an **unknown outcome** result on timeout along with reconciliation/deduplication logic.

### 7.2. Notes on async, reactive, and reconnect

When a Java client uses CompletableFuture, Reactor, or async APIs, cancelling a subscriber or cancelling a Future may only stop forwarding results to the application layer. Exact behavior for client queues, unsent commands, reconnecting sockets, and already-sent commands depends on library version.

If the client auto-reconnects and replays commands, check its **auto-replay** policy and cases where the library cannot tell whether the old command executed on Redis. Never treat automatic reconnect as a mechanism for exactly-once writes.

With **Redis Cluster**, a command may need to follow **MOVED** or **ASK** redirects, discover new nodes, and retry per client logic. Your overall deadline must budget for this traversal, especially during failovers or resharding.

## 8. Retrying after a timeout: classify by side effects

When encountering a **timeout**, classify the command before deciding to retry.

| Operation | If resent after timeout | Handling guidance |
| --- | --- | --- |
| **GET**, **EXISTS** | Usually causes no write side effects; subsequent result may differ if data changed | Bounded retries are generally acceptable, subject to deadline and consistency needs. |
| **SET key value** with the same value | Final value may match; yet TTL, update ordering, or NX/XX conditions can alter semantics | Treat retry as safe only when business semantics are genuinely idempotent. |
| **INCR**, **DECR**, **LPUSH**, **XADD** | Risks double incrementing, extra list items, or duplicate stream events | Avoid blind retries; attach a request ID and use deduplication logic when needed. |
| **LPOP**, **BLPOP** | May have consumed an element on the first attempt even though the client missed the reply | Consider ack/recovery models like Streams consumer groups. |
| **MULTI/EXEC**, Lua script, Redis Function | If already executed, resending can repeat the entire group's side effects | Design request IDs, atomicity, and outcome inspection mechanisms. |

### 8.1. Example: designing a retryable write operation

Suppose a use case needs to increment a counter **once per request ID**. You can track processed markers alongside results using an atomic Redis script:

~~~lua
-- KEYS[1]: request dedup marker
-- KEYS[2]: counter
-- ARGV[1]: marker TTL in seconds, e.g., 86400

local previous = redis.call('GET', KEYS[1])
if previous then
    return tonumber(previous)
end

local updated = redis.call('INCR', KEYS[2])
redis.call('SET', KEYS[1], updated, 'EX', tonumber(ARGV[1]))
return updated
~~~

Call the script with two keys, for example:

- **dedup:{orders}:req-abc123**
- **counter:{orders}**

Both keys share the **{orders}** hash tag so they satisfy the same-slot requirement when running scripts on Redis Cluster. If the first call's reply is lost, a retry **with the same request ID** while the marker still exists returns the previously recorded result instead of incrementing again.

**Limitations of this example:** the marker has a TTL so it only protects within that time window; it can be evicted if memory policy permits; failover and persistence settings also affect durability guarantees. The script does not replace durable transactional storage when strong business guarantees are required. Test script execution behavior on your target Redis version and choose marker retention based on business requirements.

### 8.2. How should retries be controlled?

- Enforce a **maximum attempt count** and **total deadline**.
- Use backoff with jitter when multiple instances recover simultaneously.
- Distinguish retryable errors (transient network drops, brief failovers) from non-retryable errors (wrong password, syntax error, ACL denial).
- Use idempotency keys or business-state checks when commands have side effects.
- Log the request ID, affected key, and outcome category **success / failed / unknown**, avoiding logging sensitive values.

## 9. Monitoring and incident analysis

The following commands can be used in environments permitting inspection:

~~~bash
# Connect, authenticate, and send PING via redis-cli.
redis-cli -h 127.0.0.1 -p 6379 PING

# Inspect server settings affecting connection lifecycles.
redis-cli CONFIG GET timeout
redis-cli CONFIG GET tcp-keepalive
redis-cli CONFIG GET maxclients

# Observe clients and connection statistics.
redis-cli INFO clients
redis-cli INFO stats
redis-cli CLIENT LIST

# Analyze Redis-side latency.
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli INFO commandstats
~~~

Commands like **CONFIG GET** or **CLIENT LIST** may require appropriate ACL permissions; managed Redis services may restrict administrative commands. If using TLS or authentication, configure `redis-cli` accordingly and avoid exposing passwords directly in shell history.

| Symptom | Possibilities to check | Next steps |
| --- | --- | --- |
| Connect timeout on startup | DNS, TCP route, firewall, proxy, Redis not accepting connections | Test reachability at exact host and port, and check rejected connection counts. |
| Cannot open connections when scaling pods | Pool opening too many connections, **maxclients**, file descriptors, or backlog | Check **connected_clients**, **rejected_connections**, and total pool capacity per node. |
| Command timeout only under rising load | Client queue, event loop, network, slow server commands, oversized pipelines | Measure end-to-end p95/p99, SLOWLOG, host resources, and client queues. |
| Request times out yet **INCR** still advances counter | Client deadline expired after command reached Redis | Treat outcome as **unknown**; design request IDs and reconciliation. |
| Blocking command times out on client before Redis BLOCK expires | Command timeout set shorter than server BLOCK duration | Adjust timeout budgets or adopt an intentional unblocking strategy. |
| Errors appear only after idle periods | Redis idle timeout, NAT/proxy idle timeout, stale pool sockets | Check **timeout**, TCP keepalive, pool validation, and reconnect behavior. |
| Latency spikes during Redis Cluster failover | Redirects, node loss, topology refresh, and reconnect | Monitor topology, retry counts, total deadlines, and ambiguous write outcomes. |

### 9.1. Metrics to put on dashboards

On the **application**: connect timeouts, command timeouts, pool wait timeouts, end-to-end command duration, retry/reconnect rates, queue depth (if exposed by the library), pending commands, and circuit breaker state if used.

On **Redis**: **connected_clients** from INFO clients, **rejected_connections** from INFO stats, incoming connections, command execution times from SLOWLOG, latency info from LATENCY, and host load.

Measure **rates of increase** on cumulative counters over time windows, not just absolute totals. Correlating metrics with deploys, auto-scaling, routing changes, and failovers makes root-cause identification far clearer.

### 9.2. Logging for investigation without leaking data

Log the **operation**, **request ID/correlation ID**, target node, start timestamp, remaining deadline, elapsed wait time, outcome (success/error/unknown), and retry count. Avoid logging Redis passwords, session tokens, keys containing sensitive identifiers, or full user payloads.

## 10. Hands-on lab on local or staging Redis

Run this lab on a dedicated development Redis so it does not affect other work.

**Step 1 — Separate timeouts.** Create a Java app or Spring Boot configuration with **connect-timeout: 2s** and **timeout: 3s**. Run PING/GET under normal network conditions. Test pointing to an unused port where nothing listens to observe connection errors; do not assume every wrong-port failure waits the full 2 seconds.

**Step 2 — Observe blocking commands.** Open a connection running **BLPOP queue:demo 5**. If the client configures a 2-second command timeout, inspect the difference between the client-side deadline and Redis's 5-second wait. Use a dedicated practice key so you do not consume data from other apps.

**Step 3 — Try CLIENT UNBLOCK.** On Connection A call **CLIENT ID**, then run **BLPOP queue:demo 0**. From Connection B send **CLIENT UNBLOCK <id> ERROR** (replacing **<id>** with the actual ID). Inspect the returned output on both connections. In the live test, enter the numeric ID without angle brackets.

**Step 4 — Observe Redis idle timeout.** Run **CONFIG GET timeout**; if permitted, adjust it in a private test environment and leave a normal client idle. Distinguish Redis closing the connection from a Java command timeout. Restore the original configuration value afterward.

**Step 5 — Analyze an ambiguous outcome.** Suppose **INCR counter:demo** was sent and the client hit command timeout. Write down two scenarios—"did not run" and "ran yet reply was lost"—and design a request ID flow to reduce double-increment risk. You do not need to inject real network faults to understand this ambiguity.

### Self-assessment questions

1. A Redis client has a **2-second connect timeout** and **3-second command timeout**. Why can total time from client initialization to completing GET exceed 5 seconds?
2. Distinguish **Future.cancel**, **CLIENT UNBLOCK**, and **CLIENT KILL**. Which one can roll back an already-executed INCR?
3. Why is **BLPOP queue 10** generally incompatible with a 2-second command timeout unless a dedicated cancellation policy exists?
4. When **SLOWLOG** shows no slow commands yet the application reports command timeouts, which other layers must be checked?
5. Why is retrying GET relatively safe, whereas retrying INCR requires a request ID and deduplication logic?
6. If an HTTP request already returned an error due to its deadline, what can happen to Redis commands still queued or already sent over TCP?
7. Why cannot **timeout 0** in redis.conf guarantee every Redis command runs unboundedly without timing out in Java?

When designing timeouts for Redis, explicitly define the **application wait budget**, **the point at which a command is sent**, and **the policy for uncertain outcomes**. Making these distinctions enables building stable caches, counters, queues, transactions, and Streams consumers during flaky networks, reconnects, scaling, and failovers.
