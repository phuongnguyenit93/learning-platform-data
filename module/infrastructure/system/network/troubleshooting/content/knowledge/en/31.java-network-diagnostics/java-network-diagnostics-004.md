# Separating Pool Acquisition Timeouts from Network Connect or Read Timeouts

## 1. Opening Scenario: Same Word "Timeout", Three Different Failure Points

A Java service `checkout-api` processes payment requests. Under higher traffic, three errors appear around the same time:

~~~text
11:42:01 HikariPool-1 - Connection is not available,
           request timed out after 30000ms
11:42:02 java.net.SocketTimeoutException: Connect timed out
11:42:03 java.net.SocketTimeoutException: Read timed out
~~~

One engineer assumes all three are caused by a "slow network" and proposes increasing every timeout from 30 to 120 seconds. Yet the three messages describe **three distinct boundaries**:

- **Pool acquisition timeout (acquisition/lease/pending acquire):** the caller **waited to be granted a connection from the pool**; no TCP SYN may have been sent for that call at all.
- **TCP connect timeout:** creating a **new physical TCP connection** did not finish within the connect budget; SYNs may have been sent without receiving SYN-ACK.
- **Socket/read/response timeout:** a connection was already established or reused and the program is **waiting for data/response**, with timeout scope determined by the client/driver. The target may be slow, packets may be lost, proxies may be queuing, or an idle connection may be stale.

They are also **causally linked**: slow DB queries keep JDBC connections checked out, causing new requests to time out **waiting on the pool**. Conversely, if the pool fails DNS/TCP/TLS while creating a new physical connection, the error surfaced to the caller may still appear as an acquisition failure. Blindly increasing pool size or timeouts can exhaust system resources even faster.

This lesson belongs to the **Java Applications** chapter of module **NETWORK_TROUBLESHOOTING**. The goal is symptom- and scope-driven diagnosis from DNS, IP/routing, TCP, and TLS up to HTTP and application state—combining logs, metrics, thread dumps, and packet captures to isolate the cause **rather than changing configurations by guesswork**.

### Learning Objectives

1. Draw the timeline **pool wait → DNS → TCP connect → TLS → request → response → release** and know where each timeout expires.
2. Distinguish **logical lease**, **physical socket**, JDBC `Connection`, HTTP/2 stream, and pool `active/idle/pending/max`.
3. Identify errors from HikariCP, Apache HttpClient, OkHttp, Reactor Netty, JDK HttpClient, and JDBC drivers without **hardcoding class names across all versions**.
4. Collect evidence via **pool metrics, request spans, Java thread dumps/JFR, OS socket states, packet captures, and DB/proxy logs**.
5. Estimate pool capacity and distinguish higher concurrency from connection leaks, slow backends, and new-connection failures.
6. Select a narrow remediation with approval, rollback, and before–after measurements under identical workload/source/destination/protocol.

> **Note:** class names, error messages, properties, and metrics vary by JDK/library/driver/version. Hosts `db.internal.example.test` and `payments.example.test` are illustrative only. Do not enable JVM-wide debug, disable TLS verification, print JDBC URLs with passwords, expand pools cluster-wide, or restart the DB before gathering evidence. `SPECIAL_NOTE` for this task is empty, with no additional constraints.

## 2. Call Timeline: Which Phase Is the Clock Measuring?

### 2.1. Distinct Milestones

~~~mermaid
flowchart LR
    A["T0: connection needed"] --> B["T1: pool lease / acquire"]
    B --> C["T2: DNS if opening new socket"]
    C --> D["T3: TCP connect if needed"]
    D --> E["T4: TLS handshake if needed"]
    E --> F["T5: request write"]
    F --> G["T6: response headers / body reads"]
    G --> H["T7: release / close"]
~~~

This diagram is a **logical timeline**; not every request traverses every step. With **connection reuse**, DNS/TCP/TLS already happened earlier. HTTP/2 multiplexes multiple streams over one socket; calling `Connection.close()` on a pooled JDBC handle normally **returns the handle to the pool** rather than closing the underlying TCP socket.

For reasoning:

\[
T_{\mathrm{total}}\approx T_{\mathrm{pool}}+T_{\mathrm{DNS}}+
T_{\mathrm{connect}}+T_{\mathrm{TLS}}+T_{\mathrm{write}}+
T_{\mathrm{server}}+T_{\mathrm{read}}
\]

This is a **conceptual decomposition**, not an arbitrary sum of every raw metric: library scopes/timestamps can overlap, TCP streaming overlaps write and read, and reuse skips establishment phases.

### 2.2. Pool Wait May Emit Zero SYNs

~~~text
Thread-101: requests pool lease
Pool state: max=10, active=10, idle=0, pending=26
Thread-101: waits 1,000 ms
Thread-101: acquisition timeout
~~~

When the pool is full, the caller may never open a socket; seeing **no SYN** from the caller in `tcpdump` is expected and does not prove a network outage. However, if the pool still has headroom and attempts to open a new physical connection, an acquisition timeout **may stem from DNS/TCP/TLS**; inspect creation errors and actual connection counts.

### 2.3. TCP Connect Timeout Occurs Before HTTP/SQL Data

~~~text
Pool allowed new physical connection
Resolver: db.internal.example.test -> 10.30.2.40
Socket: 10.10.1.21:52234 -> 10.30.2.40:5432
SYN sent and retransmitted; no SYN-ACK
Connect deadline reached
~~~

This failure normally differs from **Connection refused** (RST from peer/middlebox), `UnknownHostException` (unresolved IP), and TLS alerts after TCP is established.

### 2.4. Read Timeout on a Reused Connection

~~~text
Pool lease: 5 ms
Connection reused: no new DNS/TCP/TLS
Request written; response not read within configured inactivity window
SocketTimeoutException: Read timed out
~~~

A read timeout **does not prove network packets were lost**. The server may not have sent data due to DB locks, CPU/GC, proxy response buffering, backend queues, or HTTP/2 flow control. Correlate client socket reads, proxy response timelines, and server application logs.

### 2.5. Timeout Scope Table

| Timeout | Where it typically starts | Meaning when expired | Key pitfall |
| --- | --- | --- | --- |
| Pool acquisition/lease | When caller requests a connection | Lease not granted in time | May include creating/validating a physical connection |
| DNS resolution | When resolver looks up address | No usable address yet | Many clients have no dedicated DNS timer |
| TCP connect | Trying `connect()` on a new socket | TCP handshake incomplete | DNS may only sit under the overall deadline |
| TLS handshake | TLS negotiation after TCP | Handshake did not finish | May be wrapped as a read timeout |
| Response/TTFB | After request write or client-defined point | Response has not arrived per scope | Some libraries measure only to headers |
| Socket read/inactivity | Before read or between byte arrivals | Too long without incoming data | Does not necessarily cap total body download time |
| Overall/call deadline | Start of operation | Entire call exceeded budget | Can encompass acquisition + retries + network |
| JDBC statement timeout | SQL execution | Statement/query ran too long | Cancellation depends on driver/DB |
| Idle eviction/lifetime | Connection idle/lifecycle | Pool or peer closes idle connection | Not a live HTTP request timeout |

**Simply configuring "timeout=30000" is underspecified.** Document the exact API/property, unit, start trigger, library version, and where it expires.

## 3. Logical Leases, Physical Connections, and Pool Metrics

### 3.1. Pool Types Are Not Fully Equivalent

**HikariCP JDBC:** `DataSource.getConnection()` borrows a logical `java.sql.Connection`; the underlying DB physical socket is usually already open. Calling `close()` on the handle normally **returns it to the pool** without closing TCP.

**Apache HttpClient:** the manager tracks **pool leases** with both global and **per-route** limits. Waiting for a connection differs from TCP connect. One hot host can hit the per-route cap while total pool capacity still has room.

**OkHttp:** reuses HTTP connections and multiplexes HTTP/2 requests. It does not provide an Apache-style configurable `connectionRequestTimeout` by default; `callTimeout`, Dispatcher queues, and event timings are distinct concepts.

**Reactor Netty/Spring WebClient:** `ConnectionProvider` exposes pending acquire/active/idle connection metrics; Netty TCP connect and HTTP response timeout have distinct scopes. Do not confuse reactive subscription waits with TCP SYN timeouts.

**JDK HttpClient:** pools/reuses connections internally but **does not expose a general public pool-acquire timeout/metrics API like Hikari**; `HttpRequest.timeout` should not be called a "pool timeout" merely because a request expires before receiving a response.

### 3.2. Max Pool Size Does Not Mean All Sockets Are Open

| Metric | Definition | Do not jump to conclude |
| --- | --- | --- |
| `max` | Limit at pool/route/host scope | That `max` TCP sockets are currently open |
| `active` / `leased` | Connections currently held by callers | Whether server is processing data or hung |
| `idle` / `available` | Connections ready to be leased | That the socket is definitely healthy |
| `pending` / `waiters` | Callers waiting for a lease | That TCP connect definitely failed |
| `creation failures` | Opening/validating a new socket failed | Specific cause before reading nested causes |
| `timeouts` | Calls hitting configured deadlines | That all timeouts were socket reads |
| `maxLifetime`/idle eviction | Connection recycling policy | Per-request timeout |
| HTTP/2 concurrent streams | Parallel streams over one TCP socket | That stream count equals connection count |

`active=max, idle=0, pending>0` is a **symptom of slot starvation for callers**; by itself it does not distinguish leaks, slow SQL, overload, long transactions, blocked releases, or creation failures.

### 3.3. A Pool Can Be Exhausted by Requests Blocked at Another Layer

~~~mermaid
flowchart TD
    A["active=max, pending grows"] --> B{"Connections held for too long?"}
    B -->|Yes| C["SQL lock, slow query, HTTP body not closed, leak"]
    B -->|Unknown| D["Physical connection creation possible?"]
    D --> E{"Creation failed?"}
    E -->|Yes| F["DNS/TCP/TLS/DB connection cap"]
    E -->|No| G["Per-route cap, burst, scheduler starvation"]
    C --> H["Find holders, request IDs, duration"]
    F --> H
    G --> H
~~~

A server request can hold a JDBC lease while waiting on a downstream HTTP client pool; slowness in one service cascades into another pool. Seeing only a Hikari acquisition error at the surface means you must trace **the holders preventing slots from being returned**, not just raise JDBC max.

### 3.4. Connection Hold Time Must Be Measured

A small pool with fast queries can serve heavy traffic; a large pool with slow queries will still starve. Measure **acquisition wait latency, hold/usage duration, concurrent active, pending count, and success/error by stage**. A single snapshot can miss a few-hundred-millisecond burst, so preserve timestamps and metric resolution.

## 4. Why Do Pool Acquisition Timeouts Occur?

### 4.1. Causes Without a Broken Network

1. **Concurrency exceeds pool capacity:** concurrent callers exhaust all available slots.
2. **Slow queries/APIs:** holders retain connections longer, driving `pending` up.
3. **Connection leaks:** JDBC `Connection`/`ResultSet` or HTTP response bodies are never closed/released.
4. **Long transactions:** waiting on database locks, keeping transactions open across external service calls, or idle transactions holding slots.
5. **HTTP per-route quota:** total pool has headroom, yet one target host/route hits its cap.
6. **Unfinished response streaming:** pool leases return only after the body is properly consumed/closed per client semantics.
7. **Thread/scheduler starvation:** event loops blocked or release callbacks delayed.
8. **Retry storms and bursts:** extra calls contend for the pool before the backend recovers.

### 4.2. Causes Due to New Physical Connection Creation Failures

1. Pool tries to open a new connection, but **DNS** fails to resolve.
2. New socket `connect()` stalls due to **TCP SYN timeout**, ACLs, or backend caps.
3. **TLS handshake/DB authentication** fails, preventing the pool from maintaining healthy connections.
4. Firewall/NAT idle eviction drops sockets, forcing the pool to continuously validate, discard, and recreate.
5. Database hit `max_connections` or a proxy enforces a connection quota.
6. Node conntrack, local ephemeral source ports, or process FDs are exhausted.

**Key distinction:** acquisition timeout means **the caller was not granted a connection within budget**. Root cause can lie in holders or in physical connection creation. Never blindly declare acquisition errors "unrelated to the network," nor equate them with TCP connect timeouts.

### 4.3. A Hikari Message Requires Reading Both State and Cause

~~~text
HikariPool-1 - Connection is not available,
request timed out after 30000ms
(total=20, active=20, idle=0, waiting=38)

A different incident may contain a creation cause:
Caused by: java.net.ConnectException: Connection timed out
~~~

`total/active/idle/waiting` (depending on version/log config) helps confirm pool saturation. If `active=max` because SQL queries take 60 seconds, track down query/transaction holders. If `total<max` and creation fails, check network/DB/driver. **Never truncate `Caused by` and stack frames during incident collection.**

### 4.4. Misaligned Layered Deadlines Waste Resources

An HTTP client aborting after 2 seconds while the server handler keeps waiting 30 seconds on Hikari wastes threads/scheduler slots. Conversely, if pool wait is 5 ms while socket read stalls for 15 seconds, raising acquisition timeout will not affect the error. Timeout budgets must align with SLAs and cancellation/release semantics, not simply "give it more time."

## 5. DNS, TCP Connect, and TLS Handshake Happen Before HTTP/SQL Data

### 5.1. New TCP Sockets Follow Their Own Handshake Sequence

~~~text
Resolver -> selected A/AAAA -> connect()
SYN -> (retransmit?) -> SYN-ACK -> ACK
    |
    +-- TCP ESTABLISHED
           |
           +-- optional TLS ClientHello/ServerHello/certificate
                   |
                   +-- request SQL/HTTP write
~~~

**`UnknownHostException`** belongs to DNS; **`Connection refused`** typically aligns with RST/rejection; **`Connect timed out`** means TCP connect did not complete within budget; **`TLS handshake failed`** belongs to SSL/identity/protocol after TCP establishment. With multiple IPv4/IPv6 candidates or an HTTP proxy, the sequence grows more complex, requiring capture of the actual remote IP/socket.

### 5.2. Class/Message and Verification Table

| Error / observation | Suspect phase | Next evidence |
| --- | --- | --- |
| `java.net.UnknownHostException` | DNS lookup/host resolution | JVM resolver context, split DNS, actual hostname |
| `ConnectException: Connection refused` | TCP peer/host firewall returned refusal | RST direction, listener, route |
| `SocketTimeoutException: Connect timed out` | New TCP connect | SYN/SYN-ACK, firewall/NACL, source IP |
| JDK HTTP `HttpConnectTimeoutException` | Connect-related configured timeout | JDK request config, DNS/proxy, timing |
| `SSLHandshakeException` | TLS trust, SNI, ALPN, mTLS, or peer alert | Certificate chain, TLS messages, proxy logs |
| Handshake stall/timeouts | TLS negotiation over established socket | TCP ACK vs TLS flight, handshake timer |
| `SocketTimeoutException: Read timed out` | Wait for socket data | Server/proxy processing, TCP retransmissions |
| `Connection reset` | RST, idle stale, peer close | RST sender, pool reuse behavior |
| JDK `HttpTimeoutException` | Request-level deadline | `HttpRequest.timeout` and actual stage spans |

Wrappers such as `ResourceAccessException`, `WebClientRequestException`, `SQLTransientConnectionException`, or reactive `TimeoutException` can hide nested causes. **Error classes in app logs are just one piece of evidence**; inspect stack frames and event timings.

### 5.3. Network Checks on the Exact Java Host/Container

~~~bash
# Inside the network namespace where the Java process runs (if authorized)
getent ahosts db.internal.example.test
ip route get 10.30.2.40
ss -Htan state syn-sent
ss -Htan state established
ss -tni dst 10.30.2.40

# Compare actual destination against JVM DNS and proxy config, not just the shell
~~~

`ss` on a host outside the container/JVM may not see the failing socket. `getent` uses the OS resolver, whereas the JVM may use resolver cache/hosts/DoH/proxy or another DNS path; distinguish "what the shell can resolve now" from "what the JVM resolved during the failure." If TCP is intercepted by a proxy/service mesh, the peer/socket at one hop may be the sidecar rather than the origin server.

### 5.4. TLS Timeouts Can Be Wrapped as Socket Reads

TCP connect takes 40 ms, TLS ClientHello goes out, yet ServerHello never arrives or certificate validation stalls. Depending on the client, logs may report `Read timed out`, handshake timeout, or `SSLHandshakeException`. Do not call this a SYN timeout. Inspect **TLS alert/handshake events**, trust chains, SNI, ALPN, client certificates, and proxy mTLS. **Never use `curl -k`** or disable Java hostname verification as a "fix."

### 5.5. IPv4/IPv6 and Connection Reuse Mislead Conclusions

A service DNS record returns A and AAAA; JDK/HttpClient/OS may try addresses with different algorithms, and the connection pool may reuse a socket to an old IP. Shell `ping -4` passing does not prove IPv6 TCP works or that the pool recreated sockets. Record **request URI host, actual remote address, IP family, connection reused/new, and proxy**.

## 6. Read Timeout, Response Timeout, and Overall Deadline

### 6.1. Socket Read Timeout Usually Measures Silence Between Data

In Java socket-style APIs, `Socket.setSoTimeout(ms)` governs **blocking read** operations on the socket: when no data arrives for that duration, it typically throws `SocketTimeoutException`. It is **not** a cap on total download duration for a large body if bytes keep arriving before each read timeout.

~~~text
Read timeout = 2 s
Chunk 1 at t=0.5 s
Chunk 2 at t=2.0 s
Chunk 3 at t=3.5 s
Chunk 4 at t=5.0 s
Total body > 2 s but no 2-second read idle gap
~~~

However, timeout implementations in HTTP clients/reactive drivers may measure **waiting for response headers**, **inactivity between network reads**, or **operation deadlines** differently. Read the semantics of the exact API/version.

### 6.2. TTFB and Body Read Are Two Separate Phases

A server may delay producing response headers due to DB queries, or return headers and then stall while streaming the body. Distinguish:

- **Connect successful:** TCP completed (or socket reused).
- **TLS complete:** negotiated and verified.
- **Request write complete:** request bytes sent by client/proxy per semantics.
- **Response headers received:** HTTP status/headers reached client.
- **Body streaming:** chunks/buffers arrive incrementally; read stalls can occur after HTTP 200.
- **Connection released:** body fully consumed/closed, pool slot freed per library.

An HTTP `200` in proxy access logs can be emitted before a 100 MB body reaches the client. **Do not treat 200 as payload completion.**

### 6.3. Overall Deadlines Can Obscure Specific Stages

Suppose:

~~~text
Total call deadline: 5 s
Pool wait: 4.8 s
DNS/TCP connect: 0.1 s
TLS: 0.05 s
Request: 0.05 s
Response: not yet received
Result: overall timeout at 5 s
~~~

If logs only say "request timed out after 5000ms," it is easy to misblame slow backend reads. Measure **pool wait**. Conversely, a request might have zero pool wait and spend all 5 s in server processing. Some libraries have an **overall timeout encompassing retries**, while each retry uses its own connect/read timeout.

### 6.4. Stale Keep-Alive Is Not a Simple Read Timeout

A pool retains an idle socket while NAT/firewall/LB/server already cleaned up state. A caller borrows the socket, writes a request, and gets `Connection reset`, unexpected EOF, or read timeout; retrying on a new socket succeeds. Inspect **idle duration, maxLifetime/keepalive validation, RST source, and proxy/LB idle timers**. Do not inflate pool sizes or disable TLS over a stale socket issue.

### 6.5. HTTP/2 and gRPC Add Stream-Level Deadlines

Multiple concurrent streams share a single TCP connection. A stream timeout can stem from **gRPC deadline, per-stream flow control, server queues, or max concurrent streams**, with no new TCP connect and no HTTP/1 pool acquisition wait. An RPC returning `DEADLINE_EXCEEDED` does not prove TCP packet loss or SNAT port exhaustion. Inspect gRPC client/server spans, active streams, channel state, proxy timings, and TCP retransmissions.

### 6.6. Java Thread Interruption and Cancellation Must Be Tracked

A canceled future/reactive subscription may abort a request and release a pool slot, or it may not immediately interrupt blocking I/O depending on the library. If the caller times out while the server continues running the DB query, pool `active` can stay elevated. During remediation, verify **cancellation propagation, try-with-resources, body closing, and transaction scope**, not just the exception timestamp.

## 7. Java SE `HttpClient`: Separating Connect Timeout and Request Timeout

### 7.1. Two Typical Configurations in JDK 11+

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class Sample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://payments.example.test/health"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
        System.out.println(response.statusCode());
    }
}
~~~

`HttpClient.Builder.connectTimeout` bounds establishing a **new TCP connection** per the API. If the client reuses an already connected socket, connect timeout **does not trigger for that reused request**. `HttpRequest.Builder.timeout` is a **request-level deadline**, neither a Hikari-like "pool wait" nor a generic `Socket.setSoTimeout`. Response body streaming/handler completion and timeout scope can vary across JDK/client implementations; do not assert it is an idle-read timer.

### 7.2. Different Exceptions Still Require Checking Actual Phase

- `java.net.http.HttpConnectTimeoutException` (a subtype of `HttpTimeoutException`) points toward connect timeout.
- `java.net.http.HttpTimeoutException` typically reflects request timeout.
- `UnknownHostException`, TLS exceptions, and cancellation may be wrapped/propagated differently under `sendAsync`/`CompletableFuture`.
- `CompletionException` or `ExecutionException` are **future wrappers**; unwrap nested causes.

Two requests throwing the same `HttpTimeoutException` may fail for different reasons; **connection reuse** and queuing/body behavior cannot be distinguished from class name alone.

### 7.3. The JDK Client Exposes No Generic Public Pool Acquisition Metric

Do not invent imaginary properties like `jdk.httpclient.poolAcquireTimeout`. JDK `HttpClient` uses internal pooling, but its public API lacks a contract like Hikari's `getConnection` timeout or Apache's `ConnectionRequestTimeout`. To separate queuing from connect/read, rely on application spans, JFR/socket events, controlled timings, concurrency policies, and the actual HTTP client in use; if using another library, rely on its metrics.

### 7.4. Example of How Not to Fix Timeouts

If a 2 s connect timeout genuinely suffers SYN retransmissions to the backend, raising `HttpRequest.timeout` from 8 s to 60 s **will not fix** the separate 2 s connect timeout. If 8 s expires because server TTFB takes 12 s, raising `connectTimeout` from 2 s to 5 s is usually pointless. Fix the **right timer and underlying cause** after measuring each segment.

## 8. HikariCP: What Is the Timeout When Borrowing a JDBC Connection?

### 8.1. HikariCP `connectionTimeout`

**HikariCP `connectionTimeout`** specifies **how long a caller of `HikariDataSource.getConnection()` may wait to obtain a connection** from the pool, in **milliseconds**. It is neither PostgreSQL/MySQL `java.net.Socket.connect` timeout nor an SQL query timeout.

Java code example (requires HikariCP and corresponding JDBC driver in the app; URL/host are hypothetical):

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public class OrdersRead {
    public static void main(String[] args) throws Exception {
        HikariConfig cfg = new HikariConfig();
        cfg.setPoolName("orders-db");
        cfg.setJdbcUrl("jdbc:postgresql://db.internal.example.test:5432/orders");
        cfg.setUsername("app_user");
        // Supply credentials securely via application's secret provider.
        cfg.setMaximumPoolSize(12);
        cfg.setConnectionTimeout(1_500); // Hikari acquisition budget: ms
        cfg.setValidationTimeout(1_000); // connection validation budget: ms

        try (HikariDataSource ds = new HikariDataSource(cfg);
             Connection c = ds.getConnection();
             PreparedStatement st =
                 c.prepareStatement("SELECT id FROM orders WHERE id = ?")) {
            st.setLong(1, 42L);
            st.setQueryTimeout(5); // JDBC statement timeout: seconds
            try (ResultSet rs = st.executeQuery()) {
                while (rs.next()) {
                    System.out.println(rs.getLong(1));
                }
            }
        }
    }
}
~~~

This snippet **does not configure JDBC driver connect/read timeouts**; those belong to driver/URL/DataSource settings. `setConnectionTimeout(1_500)` does not cap `executeQuery()` at 1.5 s. `setQueryTimeout(5)` is a JDBC-level request to cancel the statement per driver/DB semantics, not guaranteed to stop at exactly 5 s. Closing resources via `try-with-resources` returns the connection to the pool.

### 8.2. When the Pool Is Full, What Should You Inspect?

~~~text
Hikari pool size max=12
active=12; idle=0; pending=40
Acquisition latency p99=1500ms
Acquisition timeouts=60/min
SQL query p95 increased from 30ms to 7s
DB CPU=90%, lock wait high
~~~

**Priority:** Why are the 12 leases held for multiple seconds on average? Are there slow SQL queries, locks, long transactions, or callers forgetting to close? Measure **connection usage/hold time** and DB wait/query traces. Increasing `maximumPoolSize` can send even more competing queries to the DB, worsening CPU/locks.

### 8.3. When the Pool Is Not Full Yet Acquisition Still Expires

~~~text
max=12, total=3, active=3, idle=0
Physical connection creation failures:
  java.net.ConnectException: Connection timed out
DB listener: 5432 unreachable from one application node
~~~

The pool may attempt to grow from 3 to 12 but **fail to create physical connections**. Callers still see timeouts waiting for a slot. Use creation errors, SYN/routes, and DB admission checks to verify the underlying network; do not tweak `connectionTimeout` when TCP connect itself is broken.

### 8.4. Hikari JMX and Micrometer

Hikari exposes a pool MXBean, and many Spring/Micrometer apps publish metrics under namespaces such as `hikaricp.connections.*` or Prometheus-style `hikaricp_connections_*`. Typically inspect:

- Active connections, idle connections, total/max;
- Pending threads/waiters;
- Connection acquire duration and acquire timeout count;
- Connection usage/hold duration;
- Connection creation duration/errors;
- Pool name and instance/replica identity.

**Exact metric names and counters depend on version/metrics bridge/registry.** Never invent an imaginary `networkReadTimeout` field in Hikari metrics. Distinguish `hikaricp_connections_timeout_total` (if present in your registry) from **driver socket read timeouts**: the former measures **pool acquisition**, not network read errors.

Hikari's `HikariPoolMXBean` exposes `getActiveConnections()`, `getIdleConnections()`, `getTotalConnections()`, and `getThreadsAwaitingConnection()` when initialized and enabled. These values are snapshots; read them during the incident window rather than inferring from a sample after load subsides.

### 8.5. Hikari Leak Detection Is a Signal, Not Absolute Proof of a Leak

`leakDetectionThreshold` can log **a stack trace of where a connection was borrowed if not returned within the threshold**. A legitimate long-running transaction/query will also trigger the warning if it exceeds the threshold. Stack tracing/logging adds overhead and may expose query names/app context; enable only with sensible thresholds, approval, and bounded timeframes. **Do not treat every leak detection log as a "forgot to close" bug** before checking SQL activity/locks.

### 8.6. Database Max Connections and Total Fleet Pool Size

If 40 Pods each set `maximumPoolSize=20`, *potential* physical DB connections reach ~800 (plus maintenance/admin/other apps), even if the DB allows fewer. Scaling replicas multiplies pool totals. Before raising acquisition timeouts or pools, check:

\[
C_{\mathrm{DB,max,planned}}\approx N_{\mathrm{replicas}}\times
\mathrm{poolMaxPerReplica}+\mathrm{otherConnections}
\]

Do not treat this formula as advice to "bump DB `max_connections` to 800"; DB RAM/worker limits/connection proxies must also be factored in.

## 9. JDBC Driver Timeouts, SQL Query Timeouts, and Transaction Waits

### 9.1. Four Distinct JDBC Timers

| Timer | Start / target | Example | What it does NOT guarantee |
| --- | --- | --- | --- |
| Hikari `connectionTimeout` | Waiting to borrow logical connection | `getConnection()` timeout | Not JDBC socket connect |
| Driver `connectTimeout` | Creating physical TCP connection | PostgreSQL JDBC `connectTimeout` (seconds) | Does not measure borrow queue |
| Driver `socketTimeout`/read | Waiting for read on DB protocol socket | PostgreSQL JDBC `socketTimeout` (seconds) | Not an overall SQL transaction deadline |
| `Statement.setQueryTimeout(s)` | JDBC statement execution deadline | 5 s query timeout | Identical cancellation semantics across all DBs |

**Units matter:** for example, PostgreSQL JDBC parameters `connectTimeout` and `socketTimeout` take seconds per driver docs. MySQL Connector/J typically expects `connectTimeout`/`socketTimeout` in milliseconds; never copy `5` from PostgreSQL to MySQL assuming both mean 5 seconds. Verify exact driver versions and property names before deploying.

### 9.2. PostgreSQL JDBC Example Separating Acquisition and TCP/Read

~~~text
Hikari pool:
  maximumPoolSize = 12
  connectionTimeout = 1500      # milliseconds: lease wait

JDBC URL (PostgreSQL driver example):
  jdbc:postgresql://db.internal.example.test:5432/orders?connectTimeout=3&socketTimeout=10

SQL statement:
  setQueryTimeout(5)            # seconds: statement execution budget
~~~

- **1.5 seconds:** caller waits for pool to lease a JDBC connection.
- **3 seconds:** physical socket connect in the driver (within driver scope).
- **10 seconds:** socket-read inactivity behavior in the driver.
- **5 seconds:** requested statement execution timeout.

Do not assume every request can take **up to 1.5 + 3 + 10 + 5 = 19.5 seconds**: scopes overlap, and pooling, authentication, retries, and transaction/cancellation follow separate rules.

### 9.3. `Connection.setNetworkTimeout` Is Not Pool Wait

JDBC `Connection.setNetworkTimeout(Executor, milliseconds)` (where supported by the driver) instructs the driver to abort overdue network operations; doing so may mark the connection invalid or trigger rollbacks/side effects, and support varies by driver. It differs from `DataSource.getLoginTimeout`, Hikari `connectionTimeout`, and `Statement.setQueryTimeout`. Never apply it arbitrarily in production without driver compatibility testing.

### 9.4. Why Query Timeouts Still Cause Pool Starvation

A timed-out SQL statement gets canceled, yet the connection/transaction may still need cleanup; the transaction may enter a failed state, or the app may retry while holding the connection or omit release in `finally`. With JDBC, ensure:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement("SELECT ...")) {
    ps.setQueryTimeout(5);
    // bind parameters
    try (ResultSet rs = ps.executeQuery()) {
        // read result stream
    }
} // pool lease is returned even on exception
~~~

This is a **resource lifecycle pattern**, not literal SQL to execute. When callers use Spring `@Transactional`, the connection may be bound to the transaction context and **released only when the transaction ends**, not when the repository method returns. Check transaction boundaries, slow external I/O inside transactions, and context propagation in async/reactive code.

### 9.5. Slow DB Queries Often Surface as Socket Reads

A Java thread may sit inside a PostgreSQL driver socket read while the DB is **waiting on locks, disk I/O, or CPU**, having sent no result packets yet. The client sees `SocketTimeoutException: Read timed out` without packet loss. Compare:

- DB `pg_stat_activity`/driver-equivalent (read-only access), wait events, query duration;
- Backend PID/session mapping, app request ID, and SQL statement;
- TCP socket `ESTABLISHED` with low TCP retransmissions;
- Server logs confirming query arrival and active waiting.

A server-side lock can cause **read timeouts**, which then starve the pool as multiple requests stay checked out. **Do not modify firewalls before inspecting DB waits.**

## 10. Apache HttpClient: Lease Timeout, Connect Timeout, and Socket Timeout

### 10.1. Apache HttpClient 4.x Exposes Three Explicit Settings

For **Apache HttpClient 4.5.x**, sample API (library must actually be 4.x):

~~~java
import org.apache.http.client.config.RequestConfig;
import org.apache.http.impl.conn.PoolingHttpClientConnectionManager;
import org.apache.http.impl.client.CloseableHttpClient;
import org.apache.http.impl.client.HttpClients;

PoolingHttpClientConnectionManager manager =
    new PoolingHttpClientConnectionManager();
manager.setMaxTotal(100);
manager.setDefaultMaxPerRoute(20);

RequestConfig timeouts = RequestConfig.custom()
    .setConnectionRequestTimeout(1_000) // wait for pool lease, ms
    .setConnectTimeout(2_000)           // new TCP connection, ms
    .setSocketTimeout(5_000)            // socket read inactivity, ms
    .build();

CloseableHttpClient client = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(timeouts)
    .build();

// Execute a request, consume/close response and finally close the client
// during application shutdown; do not create a new client per request.
~~~

Meanings:

- `connectionRequestTimeout`: **waiting for a lease** from the connection manager.
- `connectTimeout`: TCP connect time when opening a new connection.
- `socketTimeout`: **`SO_TIMEOUT`/read** on blocking sockets per 4.x semantics.

These values are **milliseconds** in the 4.x API above. Do not copy this code verbatim into Apache HttpClient **5.x** because package namespaces, `Timeout`/`ConnectionConfig`, `SocketConfig`, and response-timeout APIs differ. In HC5, check `RequestConfig.connectionRequestTimeout`, `ConnectionConfig.connectTimeout`, `SocketConfig.soTimeout`, or response configuration for your **exact version**, without assuming `int` milliseconds.

### 10.2. Per-Route Pool Saturation Is a Common Trap

~~~text
Pool maxTotal=100
Route A maxPerRoute=20; leased=20, available=0, pending=30
Route B leased=3, available=10, pending=0
Total leased=23, available=10, max=100
Route A caller: pool lease timeout
~~~

The global pool has headroom, yet **route A** cannot grant more connections. `PoolingHttpClientConnectionManager.getStats(route)` and `getTotalStats()` (where supported) distinguish them. **Raising `maxTotal`** will not fix it if `defaultMaxPerRoute` stays at 20 or the route-specific cap is unchanged.

### 10.3. Failing to Close Responses Keeps Leases Held

~~~java
import org.apache.http.client.methods.CloseableHttpResponse;
import org.apache.http.client.methods.HttpGet;

// Apache HttpClient 4.x conceptual snippet; client/manager pre-created
HttpGet get = new HttpGet("https://payments.example.test/health");
try (CloseableHttpResponse response = client.execute(get)) {
    int status = response.getStatusLine().getStatusCode();
    // Consume the entity appropriately or close the response to release resources.
    System.out.println(status);
}
~~~

Closing the response guarantees cleanup even on exceptions; some versions/streaming patterns also require consuming the entity so the connection **can be reused**, not merely released. If a streamed body is not consumed and the response is not closed, the HTTP connection can stay `leased` indefinitely. Never create a new `CloseableHttpClient` per request: that defeats pooling and drives TCP/TLS churn.

### 10.4. Stack Traces and Acquisition Errors

Apache 4.x may throw `ConnectionPoolTimeoutException` or a timeout message waiting for a connection from the connection manager. Apache 5.x uses different classes/messages; **read package names and client versions** to confirm. Finding threads in `AbstractConnPool.getPoolEntryBlocking` (4.x) or the equivalent lease method is strong evidence of **pool wait**, rather than threads blocked in `SocketInputStream.socketRead`.

### 10.5. Apache HttpClient May Be Used Behind Spring `RestTemplate`

Which request factory Spring `RestTemplate` uses matters: `SimpleClientHttpRequestFactory` is not an Apache pooled manager, while `HttpComponentsClientHttpRequestFactory` can wrap Apache HttpClient 4.x or 5.x depending on Spring version. Never copy property values across Spring Boot 2/3 and HTTP Client 4/5 without checking runtime dependencies and effective beans. **Identify the actual underlying library** before interpreting timeouts.

## 11. OkHttp: Call Timeout Differs from Read Timeout; Dispatcher Queue Differs from Pool Lease

### 11.1. Configuring Explicit Timeout Stages

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

public class OutboundCall {
    private final OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS)
        .writeTimeout(5, TimeUnit.SECONDS)
        .callTimeout(9, TimeUnit.SECONDS)
        .build();

    public int callOnce() throws IOException {
        Request request = new Request.Builder()
            .url("https://payments.example.test/health")
            .get()
            .build();
        try (Response response = client.newCall(request).execute()) {
            return response.code();
        }
    }
}
~~~

`connectTimeout` applies to TCP connect; `readTimeout` governs read I/O per OkHttp semantics; `writeTimeout` applies to write I/O; `callTimeout` is the overall operation budget, which can cover DNS/connect/read/write/retries/redirects depending on implementation. **Do not call `callTimeout` a "pool acquisition timeout."**

### 11.2. `EventListener` Reveals the Timeline

OkHttp `EventListener` can capture events:

~~~text
callStart
dnsStart / dnsEnd                 (if lookup needed)
connectStart                     (new TCP)
secureConnectStart / secureConnectEnd (TLS new connection)
connectEnd / connectFailed
connectionAcquired               (socket obtained, new or reused)
requestHeadersStart / requestHeadersEnd
responseHeadersStart / responseHeadersEnd
responseBodyStart / responseBodyEnd
connectionReleased
callEnd / callFailed
~~~

Event ordering/presence varies by **caching, connection reuse, multiple routes, retries, redirects, and HTTP/2 streams**. Do not assume "no `connectStart` = pool acquisition timeout": it can simply be successful reuse. Measure **elapsed time between `callStart` and `connectionAcquired`**, while separating Dispatcher scheduling from network activity.

### 11.3. Dispatcher Queue Is Not Apache Pool Wait

OkHttp `Dispatcher` limits concurrent **asynchronous** calls (e.g., `maxRequests`, `maxRequestsPerHost`) and queues async calls; synchronous `execute()` is tracked differently and is not throttled by those async queue limits in the same way. An async request waiting in Dispatcher without a socket **is not a TCP connect timeout**, nor is it an Apache connection-manager lease timeout. Measure `queuedCallsCount()`/`runningCallsCount()`, app concurrency, and call deadlines.

### 11.4. Reuse and HTTP/2 Streams

One OkHttp HTTP/2 connection can carry many concurrent streams; outstanding call count does not equal TCP connection count, and a stream can be throttled by the server's `MAX_CONCURRENT_STREAMS`. This can cause queuing/buffering/overall call timeouts even when TCP connect/read are healthy. Record negotiated HTTP version, connection reuse, stream settings, and server/proxy logs.

### 11.5. Response Bodies Must Be Closed

`Response.close()` or `ResponseBody.close()` closes the response body and returns resources to the pool per semantics; forgetting to close causes resource leaks, lingering TCP sockets, and rising call concurrency. Always use `try-with-resources` or an equivalent framework lifecycle; simultaneously, do not treat every idle socket as a leak when the pool intentionally caches reusable connections.

## 12. Reactor Netty and Spring WebClient: Pending Acquire Is Not Response Timeout

### 12.1. Example Configuration With `ConnectionProvider`

For a Reactor Netty version supporting these APIs (requires matching application imports/dependencies):

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider = ConnectionProvider.builder("external-api")
    .maxConnections(100)
    .pendingAcquireMaxCount(200)
    .pendingAcquireTimeout(Duration.ofMillis(800))
    .metrics(true)
    .build();

HttpClient nettyClient = HttpClient.create(provider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
    .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(nettyClient))
    .build();
~~~

- `maxConnections(100)`: pool capacity managed by the provider.
- `pendingAcquireMaxCount(200)`: caps waiting requests in queue; exceeding it fails fast from queue saturation, **different from a timeout**.
- `pendingAcquireTimeout(800 ms)`: **waiting to acquire a connection** past the deadline fails acquisition.
- `CONNECT_TIMEOUT_MILLIS=2000`: TCP connect for a **new physical socket**.
- `responseTimeout(5 s)`: response timeout per Reactor Netty semantics, not an acquisition timer; in many versions it governs network-read wait during the response phase and **should not be mechanically treated as a total call cap**.
- `metrics(true)`: enables metrics if a registry/integration is configured; production cardinality must be controlled.

APIs/options vary by **Reactor Netty/Spring Framework version**. Always inspect the effective provider bean and `HttpClient` instance used by `WebClient`; if code builds a separate client, the sample config/metrics do not apply to the failing client.

### 12.2. Three Errors at Three Different Places

~~~text
A. Pool pending acquisition beyond 800 ms
   -> error about pending acquire timeout

B. Pool grants slot, new socket connect exceeds 2 seconds
   -> io.netty.channel.ConnectTimeoutException or wrapped connect failure

C. Existing connection writes request, response read stalls > 5 sec
   -> ReadTimeoutException / wrapped WebClient failure
~~~

Exception classes/messages vary by Netty/Reactor version and operator chains. A `WebClientRequestException` is only a wrapper—check the **root cause** and metrics. A `reactor.core.Exceptions$ReactiveException` can also wrap an actual connect or read failure.

### 12.3. Common Metrics

With Reactor Netty Micrometer integration, many versions emit metrics like `reactor.netty.connection.provider.active.connections`, `idle.connections`, `pending.connections`, `max.connections`, and pending wait duration. `total.connections` or error metrics may also exist depending on version. **Do not treat guessed metric names as an absolute contract**; inspect the live registry/runtime and verify safe tag cardinality: `name`, `id`, `remote.address`/pool key if present, URI/host.

**Pool signs:** active near max, idle 0, pending rising, `pendingAcquireTimeout`/errors rising. **TCP signs:** pending low while new connection connect errors/SYN retrans rise. **Response-read signs:** active connections exist and HTTP writes completed, while response timeouts/retrans or backend delays rise.

### 12.4. Blocking the Event Loop Mimics I/O Failures

In reactive Java, if an event-loop thread runs blocking JDBC, `Thread.sleep`, synchronous HTTP calls, or CPU-heavy serialization, callbacks and networking stall. Pool leases fail to release, pending queues swell, and timers fire—even while network sockets remain healthy. Inspect event-loop lag, blocked-thread detectors, JFR/stacks, and CPU rather than rushing to increase Netty's TCP connect timeout. Calling `.block()` inside an event-loop thread is typically an **anti-pattern**.

### 12.5. `Mono.timeout` Does Not Replace Network Stage Timers

~~~java
// Illustration: operator-level total/subscription timeout, not TCP connect.
Mono<String> operation = webClient.get()
    .uri("https://payments.example.test/health")
    .retrieve()
    .bodyToMono(String.class)
    .timeout(Duration.ofSeconds(3));
~~~

Reactor's `.timeout(Duration)` operator is a **reactive signal/operation deadline** and can cover pool waiting, connect, TLS, and response phases under that subscription; do not automatically attribute it to Netty `ReadTimeoutHandler` or TCP connect. Verify whether cancellation properly releases the request, body, and connection.

## 13. HTTP/2, gRPC Channels, and Connection Multiplexing

### 13.1. An HTTP/2 Stream Is Not a Socket

In HTTP/1.1, one connection typically handles requests sequentially (without pipelining by default) and returns to the pool per response lifecycle. In HTTP/2, **multiple streams share one TLS/TCP connection**, so:

- `activeRequests=500` does not mean `activeConnections=500`;
- Server `MAX_CONCURRENT_STREAMS` can limit concurrent streams per connection;
- Proxies/gRPC clients may queue streams or open additional connections/channels depending on implementation;
- One TCP congestion/flow-control stall affects multiple streams;
- HTTP/1.1 connection-manager pool acquisition metrics do not map 1:1 onto HTTP/2 clients.

### 13.2. gRPC Deadlines, Channel Connectivity, and Backpressure

A gRPC call returning `DEADLINE_EXCEEDED` can result from **waiting on LB/subchannel/transport**, server queuing, body streaming, application backend work, or socket loss; it does not necessarily involve a TCP connect timeout. Separate:

~~~text
RPC created
  -> resolver/LB/subchannel pick
  -> transport/channel ready or waiting
  -> HTTP/2 stream created, request headers/data sent
  -> response headers/data/trailers, grpc-status
  -> RPC finishes or deadline expires
~~~

Record **channel connectivity state**, target service/authority, resolver updates, retry/hedging policy, LB picks, active streams, and server-side traces. A long-lived reused gRPC channel does not emit a SYN per RPC, so missing SYNs do not indicate a pool outage.

### 13.3. gRPC Wait-for-Ready Differs from Waiting on a JDBC Pool

Some gRPC clients support **wait-for-ready**, queuing RPCs when the channel is not yet ready instead of failing fast. The deadline can still expire before the RPC **ever leaves for the server**, yet that is not a JDBC pool checkout timeout. Do not call it a generic "pool acquisition timeout" if you only see an RPC waiting on transport readiness.

### 13.4. HTTP/2 Flow Control and Response Bodies

If an HTTP/2 stream receives response headers but the body stalls because the client fails to consume, window sizes are small, a proxy buffers, or the server stops sending, total elapsed time rises. A socket can remain `ESTABLISHED` with low TCP retransmissions while the client still hits a **gRPC deadline/response timeout**. Compare per-stream metrics and server logs before blaming the network.

### 13.5. Proxies/Service Meshes Introduce Multiple Pools

A Java request traversing an Envoy sidecar/gateway can pass through:

~~~text
Java HTTP client connection/channel pool
   -> client-side proxy inbound/downstream socket
   -> Envoy upstream connection pool
   -> network / NAT / TLS
   -> server proxy inbound connection
   -> backend app thread/DB pool
~~~

Saturation in the **Envoy upstream** pool can trigger a Java read timeout without any client-side Java acquisition timeout. An immediate `503 no healthy upstream` is an HTTP-level response, not an application TCP connect timeout. Correlate request ID/trace spans with proxy upstream cluster/timings and Java client metrics.

## 14. Reading Exceptions and Stack Traces: Preserve the Cause Chain

### 14.1. Wrapper Layers Can Hide the Timeout Type

~~~text
Spring ResourceAccessException
  caused by Apache ConnectionPoolTimeoutException
      -> HTTP pool lease timeout

Spring WebClientRequestException
  caused by Netty ConnectTimeoutException
      -> TCP connect timeout

CompletionException
  caused by HttpTimeoutException
      -> JDK request deadline

SQLTransientConnectionException
  message: HikariPool - Connection is not available ...
      -> Hikari acquisition timeout
      -> underlying physical creation may have nested cause
~~~

These are **illustrative chain patterns**, not guaranteed class names for every version. Stack traces may be truncated by logging config; keeping only the top line `Request failed` destroys the diagnostic boundary.

### 14.2. Distinguish "Where Exception Was Raised" from "Root Cause"

| Stack frame or message location | Clue | What to avoid |
| --- | --- | --- |
| `HikariPool.getConnection` / `ConcurrentBag.borrow` | JDBC pool lease wait | Concluding DB socket connect failed without checking creation |
| `AbstractConnPool.getPoolEntryBlocking` (HC4) | HTTP lease from connection manager | Calling it `Read timed out` |
| Netty pending acquire timer | `ConnectionProvider` waiting queue | Immediately blaming TCP SYN |
| `Socket.connect` / NIO connect | New TCP connect | Equating with DNS timeout when IP is unknown |
| `SSLSocket.startHandshake` | TLS negotiation | Calling it HTTP body read |
| `SocketInputStream.socketRead` / driver protocol read | Waiting for bytes | Concluding packet loss instead of slow server |
| `CompletableFuture.get` | Caller waiting on future | Guessing which phase the future is running |
| `Thread.sleep` / lock wait / `LockSupport.park` | Scheduling/lock/condition wait | Guessing pool wait without owner/stack context |

A thread in `TIMED_WAITING (parking)` may be waiting on a pool, Future, scheduler, semaphore, or sleep; read **full stack frames and wait conditions**.

### 14.3. Connection Refused/Reset Differs from Timeout

- **Connection refused:** RST or immediate rejection; normally fails fast.
- **Connection reset:** peer/intermediary emitted TCP RST on an existing or establishing connection; could be a stale pooled socket.
- **Connect timed out:** establishment did not finish before the connect deadline.
- **Read timed out:** waiting for data exceeded read budget; TCP may already be established.
- **Pool timeout:** caller never received a logical lease; a socket attempt may not even have started.

A proxy can translate upstream errors into HTTP 502/503/504, so Java receives an **HTTP status** instead of a TCP exception; investigate down into proxy logs for the root cause.

### 14.4. An Exception Can Follow Multiple Retries

An HTTP client/retry library may try destination A then B, open sockets multiple times, and finally throw one exception from the last attempt. Reading only the final cause loses **attempt count, upstream route, connect/reuse events, and total elapsed time**. Record per-attempt timings and budgets, especially with HTTP redirects, multi-A/AAAA DNS, and service discovery.

## 15. Thread Dumps, JFR, and Proving Phases Inside the JVM

### 15.1. Taking Thread Dumps With Authorization and Exact PID

~~~bash
# Read-only thread dump to standard output; no file written by this command
jcmd <JAVA_PID> Thread.print -l

# Alternative JDK utility if available/authorized
jstack -l <JAVA_PID>
~~~

`<JAVA_PID>` is a placeholder; substitute the real PID, subject to OS/container permissions. Thread dumps reveal stack details and SQL/framework/class names and may expose application internals, so restrict sharing and retention. Take multiple snapshots **spaced appropriately** to distinguish persistent stalls from transient pauses.

### 15.2. Three Example Thread Dump Patterns

~~~text
"request-101" TIMED_WAITING
  at jdk.internal.misc.Unsafe.park(...)
  at java.util.concurrent.locks.LockSupport.parkNanos(...)
  at com.zaxxer.hikari.util.ConcurrentBag.borrow(...)
  at com.zaxxer.hikari.pool.HikariPool.getConnection(...)
  -> candidate JDBC pool acquisition wait

"outbound-21" RUNNABLE
  at sun.nio.ch.Net.pollConnect(...)
  at sun.nio.ch.NioSocketImpl.timedFinishConnect(...)
  -> candidate TCP connect in progress

"db-worker-14" RUNNABLE
  at sun.nio.ch.NioSocketImpl.timedRead(...)
  at org.postgresql.core.PGStream.receiveChar(...)
  -> candidate DB protocol socket read
~~~

**Frame names vary by JDK/driver/version**, and a thread state of `RUNNABLE` during native socket I/O does not mean CPU is busy executing Java code. Combine conclusions with pool metrics, socket tuples, and server logs.

### 15.3. `jcmd` and JFR: Selective Socket Event Observation

JDK Flight Recorder (JFR) in supporting environments provides events such as **`jdk.SocketRead`, `jdk.SocketWrite`, and `jdk.ThreadPark`** alongside CPU/GC/lock data; exact availability/settings depend on JDK/version. Read-only check:

~~~bash
# Check running JFR recordings; view only, do not start a new one
jcmd <JAVA_PID> JFR.check
~~~

Starting a new recording requires approval and overhead/retention planning. Illustrative command that **creates a file and mutates JVM recording state**—never run unprompted in production:

~~~text
jcmd <JAVA_PID> JFR.start name=network_diag settings=profile duration=60s filename=/secure/path/network.jfr
~~~

JFR files can contain sensitive class/method/host/IP metadata. Never distribute or upload unredacted recordings. Socket-read events alone do not identify **pool lease waits**: pair them with pool metrics or stack scheduling events to separate them.

### 15.4. GC Pauses and Thread Starvation Can Expire All Three Deadlines

Stop-the-world GC, thread pool saturation, and CPU starvation can delay app timers or cause requests to pile up; pool releases stall and TCP/read callbacks fire late. Place **GC pause/JFR scheduler/thread-pool metrics** beside acquisition, connect, and response latencies. If all services spike together after a GC pause, do not blame the router before inspecting the host/JVM.

### 15.5. Do Not Take Unbounded Heap/Thread Dumps

Taking thread dumps too frequently during an incident adds load, log volume, and PII exposure. Heap dumps can contain secret tokens, SQL parameters, and customer data—**never the first diagnostic step** for connection timeouts. Prioritize metrics, targeted thread snapshots, short approved JFRs, and redacted request logs.

## 16. Building Dashboards to Classify Timeouts by Layer

### 16.1. Four Metric Groups to Align by Timestamp

~~~mermaid
flowchart LR
    A["Application<br/>request IDs & deadlines"] --> B["Client pool<br/>active, idle, pending, acquire duration"]
    B --> C["JVM/OS<br/>threads, GC, SYN/ESTABLISHED, retrans"]
    C --> D["Proxy/backend<br/>upstream time, DB queries, HTTP status"]
~~~

Dashboards should include **pool name/client bean**, workload instance/Pod UID, source node/zone, destination service/IP:port, HTTP route/DB cluster, library version, and time window. Never attach full URLs containing tokens or request IDs as high-cardinality metric labels.

### 16.2. Pool-Related Metrics

- Hikari active/idle/total/max/pending, acquisition duration histogram, timeout count, and usage/hold duration.
- Apache HttpClient total `leased/available/pending/max` and per-route stats.
- Reactor Netty active/idle/pending/max, pending acquire time/errors (if registry supports).
- OkHttp dispatcher queued/running calls, new vs reused connects, call duration; do not equate Dispatcher queue with Hikari-style pool borrowing.
- JDK HttpClient request/connect errors and app spans; public pool metrics are limited.

### 16.3. Network-Related Metrics

- TCP `SYN-SENT`, new connection attempts, retransmissions/RTO, resets, established sockets.
- DNS lookup errors/latencies, chosen IPv4/IPv6 endpoint.
- TLS handshake errors/latency, proxy certificates/SNI.
- Socket read wait, response headers elapsed, response body bytes/throughput.
- Node conntrack/ephemeral ports/FDs, NIC drops/CPU.
- Gateway/mesh upstream pending queues, 502/503/504, and server-side request timings.

### 16.4. Clear Elapsed Duration Definitions

| Span / timer | Start point | End point |
| --- | --- | --- |
| `pool.acquire` | Caller requests lease | Lease granted or acquisition error |
| `dns.resolve` | Resolver lookup begins | Address returned/error |
| `tcp.connect` | New socket connect attempt | Established/refused/timeout |
| `tls.handshake` | TLS setup begins | Handshake verified/error |
| `http.send` | Request writing begins | Relevant write completion |
| `http.wait_headers` | Request dispatched | First response headers |
| `http.read_body` | Response body read begins | Fully consumed/error |
| `pool.hold` | Lease granted | Lease returned/closed |
| `call.total` | Operation begins | Result/error/deadline |

This is a **proposed measurement schema**, not metrics emitted automatically by every library. If wrappers/deadlines overlap, do not sum duration counters blindly. Synchronize UTC/timezones, clock drift, and sampling when correlating logs/traces.

### 16.5. Do Not Confuse Missing Samples With Zero

A pool missing `pending` metrics because instrumentation is disabled is completely different from `pending=0` with active samples. Sampling/disabled proxy logs also do not prove traffic bypassed the proxy. Report `UNKNOWN/NOT_INSTRUMENTED` when data is missing; never infer root cause from telemetry gaps.

## 17. OS Sockets, Packet Captures, and Network Logs to Falsify Hypotheses

### 17.1. Check the Exact Network Namespace and 5-Tuple

In Kubernetes, `kubectl exec` into the **exact Pod/container** or an authorized debug container is essential. `ss` on the node may show sockets rewritten by NAT/proxies differently from the Pod; `ss` on a workstation does not represent services inside the cluster. Start from **source Pod/UID/node, destination FQDN/IP:port, transport, time, and request ID**.

~~~bash
# Linux read-only on the exact machine/netns, if ss and permissions are available
ss -s
ss -tani state syn-sent
ss -tani state established
ss -tni dst 10.30.2.40
ip route get 10.30.2.40

# Read-only OS DNS lookup; does not replace JVM resolver evidence
getent ahosts db.internal.example.test
~~~

**Interpretation:**

- Many `SYN-SENT` sockets for the same source/dest + TCP retransmissions: suspect network connectivity / new connect.
- Socket `ESTABLISHED` while Java thread sits in `socketRead`: TCP handshake completed; check server/proxy/DB.
- Few new sockets, high pool `pending`, and `active=max`: consistent with pool acquisition starvation.
- No sockets seen: could be no lease/no connect, client proxy, wrong JFR/capture point, or request already ended; **not standalone proof**.

### 17.2. Windows PowerShell for JVMs Running on Windows

~~~powershell
# Read-only; run on the exact Windows host running the JVM
Get-NetTCPConnection -State SynSent |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix, NextHop, InterfaceIndex, RouteMetric
Resolve-DnsName db.internal.example.test
Test-NetConnection db.internal.example.test -Port 5432 -InformationLevel Detailed
~~~

`Test-NetConnection` verifies TCP connectivity in the **context of the Windows host running the test**, not JDBC pool acquisition/reads. The live JVM may use a different proxy/JDBC driver, route, or credentials. `SynSent` is a point-in-time state requiring sampling across the incident window.

### 17.3. TCP Capture When Connect Timeout Is Suspected

~~~bash
# Only with owner/permission and exact interface, bounded duration/count/snaplen
sudo tcpdump -ni eth0 -tttt -s 128 -c 120 \
  'host 10.30.2.40 and tcp port 5432'

# When suspecting network ICMP errors / MTU
sudo tcpdump -ni eth0 -tttt -s 160 -c 100 \
  'icmp or icmp6'
~~~

Inspect TCP SYN, SYN-ACK, ACK, RST, retransmission timing, TCP window, and ICMP errors; verify clocks. `tcpdump` inside containers/VMs may show oversized TCP segments from GSO/TSO/GRO, and service-mesh proxies add an upstream 5-tuple. A **one-sided** packet capture is insufficient to locate drops; pair source/dest/gateway captures as authorized.

### 17.4. Correlating Captures With a Single Request

~~~text
Request ID req-418
Pool acquire: start 11:40:00.000, success 11:40:00.004
DNS: cached; no lookup in this request
TCP: reused; no SYN expected
Write: 11:40:00.007
Read: blocks until 11:40:05.007; read timeout
Backend: receives req-418 at 11:40:00.014, DB lock wait 6 s
TCP capture: established, no significant retransmission
~~~

From this evidence, **backend/DB lock wait** explains the read timeout better than packet loss. No SYN is **normal on reuse**. If the app/driver does not propagate request IDs to the DB, use connection/session ID, query hash, time window, and source tuple while explicitly noting confidence level.

### 17.5. A Request Can Traverse Multiple Proxies and NATs

~~~text
Java app request
  -> Java pool lease
  -> local sidecar proxy
  -> NAT gateway / load balancer
  -> destination proxy
  -> database or HTTP backend
~~~

A client `Read timed out` may be caused by an Envoy upstream timeout, slow server, TCP loss, or stale proxy connection. Correlate downstream/upstream proxy logs using `request ID`, source/target identity, TLS SNI/Host, retry attempt, backend Pod UID, and TCP tuples. Never match TCP sequence numbers across a **full TCP proxy** as if they were the same socket.

### 17.6. Capture Performance and Security

Never run production full-packet captures for minutes or hours without approval. Restrict BPF filters/snaplen/count; when TLS payloads are encrypted, rely on authorized application metadata/headers instead of exporting keys. Document capture drop counters, offloads, sampling, clock drift, and redacted fields. Socket/DB logs can contain credentials, SQL literals, tokens, and PII.

## 18. Correlating Logs and Tracing to Pinpoint Expiration Points

### 18.1. Logging Stages With Request ID

Practical logging/tracing schema:

~~~text
trace_id / request_id:
client library + JDK/driver version:
client bean/pool name and source Pod/host/zone:
destination URI host, actual IP:port and proxy context:
attempt index, HTTP protocol version, new/reused connection:
poolAcquireStart, poolAcquireDone or timeout:
dnsStart/dnsEnd if performed:
connectStart/connectEnd/error if new:
tlsStart/tlsEnd/error if new:
requestWriteEnd:
responseHeadersAt, responseBodyDone or read gap:
connectionReleased/closed and result:
root exception class, nested causes and exact config units:
~~~

Not every client offers callbacks for every event; mark fields **NOT_OBSERVED/REUSED/NOT_AVAILABLE** instead of logging a fake `0 ms`. For HTTP/2, record stream IDs where safe; never log raw headers/tokens.

### 18.2. Call Identity Differs from Physical Connection Identity

One TCP socket may be reused across thousands of HTTP requests. One request may retry across multiple sockets. Under HTTP/2, multiple request IDs share a single TCP 5-tuple. Use **request ID + connection ID + attempt index + timestamps** where available; do not assume one TCP SYN corresponds to one API request.

### 18.3. Example Time-Budget Breakdown

~~~text
Operation: POST /checkout, total SLA=2,000ms
pool.wait=1,200ms
dns=0ms (connection not created yet)
tcp.connect=20ms
tls=45ms
request.write=5ms
server/response.wait=900ms
Result: client deadline after 2,000ms
~~~

Values are illustrative; discrete phase sums can exceed the deadline due to measurement overlap, retries, and async spans. If `pool.wait` already consumed 1.2 out of 2 seconds, increasing socket read timeout is pointless. Address concurrency, pool holders, and deadline allocation.

### 18.4. Sampled Tracing Can Hide Failing Requests

With 1% trace sampling and a 0.5% error rate, failing traces may be missing in a one-minute window. **Absence of a trace** does not prove a request never reached the proxy/backend. During investigation, temporarily raise sampling **for a narrow route/instance/time window** with authorization, avoiding fleet-wide debug logs and PII leaks.

### 18.5. Health-Check Success Does Not Prove App Pool Capacity

A lightweight health endpoint may not borrow JDBC/HTTP connections, sees low traffic, and responds in 3 ms, whereas `/checkout` at 500 concurrent requests needs two pools. When testing, match the **request path/HTTP method, source identity, auth, response size, and pool bean**. Never use `curl /health` from a laptop to dismiss an acquisition timeout inside a Kubernetes Pod.

## 19. Decision Workflow: Acquisition, Connect, or Read?

~~~mermaid
flowchart TD
    A["Java timeout from service call"] --> B["Identify library, root cause, request ID, configured budgets"]
    B --> C{"Waiting for connection lease?"}
    C -->|Yes| D["Pool active/idle/pending, per-route quota, holder age"]
    D --> E{"Physical connection creation errors?"}
    E -->|Yes| F["DNS/TCP/TLS/DB admission and network path"]
    E -->|No| G["Slow holders, leak, transaction scope, burst"]
    C -->|No| H{"New TCP socket connect attempted?"}
    H -->|Yes and times out| I["DNS result, SYN/SYN-ACK, routing/policy"]
    H -->|No or connect succeeded| J{"Request sent, response bytes pending?"}
    J -->|Yes| K["Server processing, TLS/read, packet loss, proxy queue"]
    J -->|No| L["Overall deadline, dispatcher/event-loop, cancellation"]
    F --> M["H1/H2 tests, approve narrow fix, retest"]
    G --> M
    I --> M
    K --> M
    L --> M
~~~

**Crucial point:** a Hikari caller reporting an acquisition timeout while the pool **is trying to create a physical connection** does not force choosing "only pool" or "only network." Report the **immediate failure stage** and the **underlying causal stage** separately.

### 19.1. Confirming Acquisition Within the First 60 Seconds

1. Collect the exact exception + nested causes, library version, and config.
2. Collect snapshots and time series of `active/idle/pending/max` for the exact pool name.
3. Look for thread stacks in `ConcurrentBag.borrow` or connection-manager `lease`.
4. Check connection usage/hold durations and long SQL/HTTP streams.
5. Check physical connection creation errors; if present, pivot to DNS/TCP/TLS.
6. Do not restart the service to "free the pool" before preserving evidence, unless an emergency recovery is approved by the owner.

### 19.2. Confirming Connect

1. Is there an actual remote IP:port after DNS?
2. Was a new TCP connection attempt initiated at that exact time?
3. Are TCP `SYN-SENT` and SYN retransmissions observed?
4. RST/refused or timeout/no SYN-ACK?
5. Did routes/cloud NACL/SG/firewall/proxy listeners or server TCP backlogs change?
6. If TCP established, do not call subsequent failures a connect timeout merely because the request failed.

### 19.3. Confirming Read/Response

1. Connection reused or new? Did request write finish?
2. Did response headers arrive, or is body streaming?
3. Do threads/JFR show socket read wait, TCP retransmissions, or zero-window?
4. Did the server/backend receive the request and wait on locks/DB/APIs?
5. Does the proxy show upstream timeouts/retries/queues, client cancellation, or stale pooled sockets?
6. Is read timeout **inactivity**, **response**, or **overall deadline** per that exact library?

## 20. Symptom → Conditional Conclusion Matrix

| Symptom or data | Priority check | Discriminating test | Cannot conclude yet |
| --- | --- | --- | --- |
| Hikari `active=max, idle=0, pending↑` | JDBC holders/pool exhaustion | Query/transaction hold time, creation logs | That network is always slow |
| Hikari `total<max` + connect errors | Physical DB creation failure | Driver connect timeout, SYN, DB listener | Just increase pool size |
| Hikari pending↑, DB lock wait↑ | SQL waits holding leases | DB sessions, transaction owner | That JDBC driver is buggy |
| Apache total available yet route A pending↑ | Per-route cap | `getStats(route)` vs total | That `maxTotal` is too small |
| HTTP response body unclosed | Leased connection leak | Holder stacks, close lifecycle | That NAT ports are full |
| Reactor Netty pending acquire errors | `ConnectionProvider` queue | `active/idle/pending`, connection create errors | That it is a read timeout |
| Netty `ConnectTimeoutException` + SYN retries | TCP connect/path | Route/firewall/SYN-ACK, selected IP | That it is pool wait |
| `ReadTimeoutException` + backend DB lock | Server processing | Request ID, server waits, TCP retrans | That packets are lost |
| Read timeout + retrans spikes | Network/return path | Two-sided capture, TCP window/RTO | That backend is healthy |
| Overall `HttpTimeoutException` + 90% time in pool wait | Budget consumed early | Stage spans, pool metrics | That TCP connect is slow |
| JDK `HttpConnectTimeoutException` | New connect failure | Connection reuse/new, DNS/IP, SYN | That JDK has a pool lease timeout |
| OkHttp async `queuedCalls↑` | Dispatcher queue | running/queued, `EventListener` `callStart`/`connectionAcquired` | Apache pool exhaustion |
| HTTP/2 many streams on one socket | Multiplexing/flow control | server max streams, stream queue, per-RPC deadlines | That TCP ports are scarce |
| One JVM has `EADDRNOTAVAIL` | Local socket source port exhaustion | Ephemeral range, syscalls, no SYN | That Hikari pool is full |
| `SSLHandshakeException` explicit cert mismatch | TLS trust/identity | SNI/CA/cert chain, TLS alert | That TCP SYN failed |
| TCP RST on reused idle socket | Stale pool/peer idle timeout | Idle duration, RST source, fresh connection | That DNS failed |
| HTTP 503 from Envoy proxy | Proxy/backend/route | Upstream flags, endpoint health, request ID | Client acquisition timeout |
| All timeouts spike with GC pause | JVM scheduler/GC | JFR/GC pauses, thread pool lag | Network outage |
| Only after autoscale replicas grow | Fleet total connections/pool sizing | replicas × pool max, DB cap, pending | That larger pools always help |
| Error text "timed out" only | Insufficient evidence | Full root cause/stack + stage metrics | Any specific layer |

This matrix is a **set of questions**, not a substitute for evidence. Especially when a wrapper logs `TimeoutException`, identify **who started the timer** and **which phase it began in**.

## 21. Ten Java Incident Cases: The Root Cause Is Not Always the Reported Timeout

### Case A — Hikari Pool Timeout Because SQL Locks Held Every Connection

**Symptom:** After a new deploy, 20% of `GET /orders` return HTTP 503 with `HikariPool-1 - Connection is not available, request timed out after 30000ms`. The app team thinks the DB server is unreachable.

**Evidence:** Hikari `max=20, active=20, idle=0, pending=80`. Pool creation errors are 0; DB TCP sockets are all `ESTABLISHED`. PostgreSQL sessions are waiting on locks held by a 90 s transaction; Hikari usage duration jumped from 50 ms to 60–90 s. Waiting client threads sit in `ConcurrentBag.borrow`, while holders sit in driver `PGStream.receiveChar`. DB shows query lock waits; TCP retransmissions are low.

**Inference:** The caller error is a **JDBC acquisition timeout**, while the root cause is a **long transaction/DB lock**, not TCP connect. Inspect transaction owners, query plans/locks, and business semantics; fix the transaction/query/lock via the owner, add bounded cancellation/timeouts, and ensure connections close. Increasing the pool would just pile 80 more queries onto the lock. **Falsification:** if the DB showed no waits and Hikari creation failures rose due to network errors, switch hypotheses.

### Case B — Hikari Pool Exhaustion Because Physical DB TCP Connections Cannot Be Created

**Symptom:** After DB failover, the app starts with only 2 old connections and Hikari callers exhaust acquisition budget; an operator proposes setting `maxPool` to 100.

**Evidence:** Hikari `max=20, total=2, idle=0`; physical creation failure logs contain `java.net.ConnectException: Connection timed out` to the new DB IP; the source host sends SYNs to `10.30.2.41:5432` with no SYN-ACK. The new DB sits in a subnet with different ACLs; pool creation retries fail to raise `total`.

**Inference:** **Callers stop at pool acquisition**, while the root cause is likely **TCP connectivity to the physical DB endpoint**. Confirm actual DNS A/AAAA, new IP, routes, security controls, and DB listener. Fix the network/DB path with approval; raising `maxPool` will not make SYN-ACK come back. **Falsification:** if the source emitted no SYNs due to local ephemeral port/FD exhaustion, shift focus to local host resources.

### Case C — Apache HTTP Per-Route Cap Reached While Total Has Headroom

**Symptom:** Outbound REST calls to `payments` intermittently throw `ConnectionPoolTimeoutException`, while other APIs behave normally.

**Evidence:** Apache HttpClient 4.x `maxTotal=100`, `defaultMaxPerRoute=10`. Route `payments` shows `leased=10, available=0, pending=35`; total shows `leased=16, max=100`. TCP connect succeeds reliably, and backend p95 is 900 ms so the 10 leases stay busy.

**Inference:** **Per-route pool acquisition** is the boundary, not network connect. Verify body closing, request duration/concurrency, and route-specific stats; tune per-route pool/concurrency or backend latency with capacity approval rather than just bumping `maxTotal`. **Falsification:** if the route had no pending queue while SYN errors climbed, inspect networking.

### Case D — Unclosed HTTP Response Bodies Keep Connections Permanently Leased

**Symptom:** After deploying a client library refactor, the app calls APIs fine for several minutes before all new calls time out waiting on the pool.

**Evidence:** Thread dumps show callers retaining `CloseableHttpResponse` or OkHttp `ResponseBody` without closing on exception/streaming branches. Apache route `leased=max`, pending climbs, yet server access logs still show HTTP 200. Only part of the body was read; sockets are never reused and pool slots stay locked.

**Inference:** **Resource lifecycle leak**, not DNS or NAT. Fix with `try-with-resources`, ensure responses are consumed/closed on every code path, and add bounded body and usage-duration monitoring. **Falsification:** if all responses are properly closed yet reads stall at the server, investigate backend/proxy.

### Case E — Reactor Netty Pending Acquire Timeout Under Load Spike

**Symptom:** Spring WebClient sends hundreds of requests/s; `Pool#acquire` pending timeouts appear after HPA scales, Netty `CONNECT_TIMEOUT_MILLIS` is 2 s, yet every failure occurs around 800 ms.

**Evidence:** `ConnectionProvider` shows `maxConnections=50, active=50, idle=0, pending=200`; `pendingAcquireTimeout=800ms`. Very few new TCP connection attempts occur because the pool is full. WebClient response times rose because a downstream API slowed; app CPU is not saturated.

**Inference:** **800 ms pending pool acquisition** (or queue saturation), not Netty's 2 s TCP connect timeout. Inspect downstream latency, in-flight budgets, backpressure, per-host routing, and connection release. Reduce fan-out/tune timeout budgets and canary capacity rather than raising socket connect timeouts. **Falsification:** if pending is low while `ConnectTimeoutException` rises, pivot to networking.

### Case F — OkHttp Async Dispatcher Queue Causes Overall Call Timeout

**Symptom:** `OkHttpClient.callTimeout=3s`, `connectTimeout=2s`; requests fail before a socket is created; an engineer mislabels it "pool exhausted."

**Evidence:** Async Dispatcher shows `queuedCallsCount=450` and `runningCallsCount` at cap; `EventListener` records `callStart` without `connectionAcquired` or `connectStart` on failing calls. `callTimeout` can expire while awaiting scheduling; active TCP connections show no retransmission spikes.

**Inference:** **Dispatcher scheduling/concurrency and overall deadline**, not an Apache-style pool lease timeout and with no evidence of TCP connect failure. Inspect request rate, async `maxRequests`/`maxRequestsPerHost`, server latency, and callback execution. Synchronous `execute()` semantics differ; do not apply the exact same queue reasoning blindly. **Falsification:** if calls start connecting and show SYN retransmissions before expiration, inspect networking too.

### Case G — Real TCP SYN Timeout Due to New Route/ACL

**Symptom:** A Java client making initial HTTPS calls to a new private API IP returns `Connect timed out`; retries fail while Hikari/HTTP pool pending stays low.

**Evidence:** DNS accurately resolves `10.30.2.40`, source `ss` shows `SYN-SENT`, and `tcpdump` captures three SYNs with no SYN-ACK. Remote subnet firewall/NACL flow logs show denies for the source Pod/node IP. No HTTP request ID exists in server access logs because the request never went out.

**Inference:** **TCP establishment path** is blocked; raising `readTimeout`, Hikari `connectionTimeout`, or HTTP pool max is useless. Inspect routing, source SNAT, effective SGs/NACLs/CNI/firewalls, and server listening, then narrow the policy change via the owner. **Falsification:** if SYN-ACK reaches the source and handshake finishes, inspect TLS/HTTP post-connect.

### Case H — Java Read Timeout From Slow DB Query, No Packet Loss

**Symptom:** `SocketTimeoutException: Read timed out` from PostgreSQL JDBC during `executeQuery`; the API concurrently sees Hikari acquisition pending climb.

**Evidence:** Connection leased in 1 ms, TCP established, query received by DB; DB `pg_stat_activity` shows waiting on lock/I/O for 20 s. Client `socketTimeout` is 10 s, `tcpdump` shows virtually no retransmissions; DB has not emitted result bytes. Timeouts fail transactions and prolong pool occupancy.

**Inference:** **DB response/read wait** from backend processing causing downstream pool occupancy, not DNS/routing. Analyze queries/indexes/locks/I/O/transactions and cleanup; raising `socketTimeout` only hides slow queries. **Falsification:** if the backend sent the response on time yet the client saw no TCP data alongside rising retransmissions, investigate the network path.

### Case I — Idle Pooled Connection Stale After Firewall/NAT Timeout

**Symptom:** The first request after 15 minutes idle occasionally fails with `Connection reset` or read timeout; retrying on a fresh socket returns 200.

**Evidence:** The pool holds HTTP/1.1 keep-alive longer than a middlebox idle timeout; client socket shows `ESTABLISHED` prior to reuse while the remote proxy/firewall expired state. Captures show an RST or dropped first packet; a fresh TCP handshake succeeds with normal server latency.

**Inference:** **Stale connection lifecycle**, not HTTP pool exhaustion or connect timeout on the reused request. Compare timeouts across client pool, NAT/LB/proxy/server, validation/retry/idempotency, and connection max idle. Avoid overly aggressive keepalive heartbeats keeping connections open forever. **Falsification:** if errors occur even on fresh connections with SYN retransmissions, pivot to TCP path.

### Case J — Total Deadline After GC Pause; TLS/HTTP2 Network Healthy

**Symptom:** JDK `HttpClient` reports `HttpTimeoutException` and gRPC reports `DEADLINE_EXCEEDED` simultaneously on one Java Pod; an operator suspects flaky downstream networking.

**Evidence:** JVM GC stop-the-world pause lasted 1.5 s inside a 2 s call deadline, backing up thread pool queues; JFR socket read/write shows no abnormal I/O durations, TCP retransmissions are low, and the backend processed fast. Request-level deadlines and callback scheduling exhausted the budget; several operations reused HTTP/2 sockets with no new TCP SYN.

**Inference:** **JVM pause/scheduler + total budget**; cannot be labeled a TCP connect/read outage solely from the exception. Plan GC/memory/allocation/thread-concurrency tuning and re-measure JFR/latency/client stage spans. Inspect TLS handshake/cert paths separately if `SSLHandshakeException` occurs—do not conflate error types.

### 21.1. Chaining Cases Instead of Patching the Last Error Message

Case H can trigger Case A: slow DB reads keep Hikari leases checked out, causing other callers to pool-time out. Case F can accompany Case E during retry storms. An incident report must identify **the stage where the caller expired**, **what held or blocked connection creation**, and **evidence refuting competing hypotheses**. When logs/metrics are absent, write `UNKNOWN` instead of inventing a root cause.

## 22. Ten Practice Exercises With Solutions

### Exercise 1 — Classify Three Messages

~~~text
A: HikariPool - Connection is not available, request timed out after 1500ms
B: java.net.SocketTimeoutException: Connect timed out
C: java.net.SocketTimeoutException: Read timed out
~~~

**Question:** What can you immediately conclude for each line? What data is required to confirm the cause?

**Answer:** A is a **pool acquisition deadline** at the caller, requiring `active/idle/pending`, holders, and nested physical connection creation errors. B is a **TCP connect-stage deadline**, requiring DNS actual IP, SYN/SYN-ACK, and route/ACL checks. C is **socket read inactivity**, requiring request-sent/response-phase verification, server queries/logs, and TCP retrans/window checks. None of the three automatically proves the same network outage.

### Exercise 2 — Estimating Concurrency via Little's Law

An application handles an average of **120 operations/s**; each operation holds a JDBC lease for an average of **200 ms**. Assuming steady state with no fan-out or retries, estimate fleet-wide active leases.

**Solution:**

\[
L \approx \lambda W = 120\times0.2=24
\]

Roughly **24 active JDBC leases on average across the fleet**. Across 3 evenly balanced Pods, that is ~8 active/Pod. This is **not a recommendation to set `poolMax=8`**: p95/p99 hold times, bursts/HPA skew, lock waits, other transactions, and DB connection caps require headroom. If at the same 120 ops/s the hold time rises to 2 seconds, modeled active demand becomes **240**; fixing SQL latency/hold time can be far more effective than simply enlarging the pool.

### Exercise 3 — Hikari Timeout With `total` Smaller Than `max`

~~~text
Hikari max=20, total=3, active=3, idle=0, pending=16
Physical connection creation:
  java.net.ConnectException: Connection timed out
Target 10.30.2.40:5432, SYN retries, no SYN-ACK
~~~

**Answer:** The immediate failure is an acquisition timeout, but **pool failure to open physical DB connections due to TCP connect timeout** is the strong hypothesis. Inspect routing, NACL/SG/firewalls, DB listener, source address, and DB failover. Raising `maximumPoolSize` will not help while SYN-ACK never returns.

### Exercise 4 — Apache Per-Route Cap

~~~text
Apache HttpClient 4.x maxTotal=80
defaultMaxPerRoute=10
Route /payments: leased=10, pending=25
Total: leased=15, available=8, max=80
~~~

**Answer:** `/payments` hit its **per-route acquisition limit** despite global pool capacity. Inspect `getStats(route)` and per-route config, connection hold durations, response closing, and downstream latency. Do not conclude you just need to raise `maxTotal` to 200. Monitor retry attempts and concurrency.

### Exercise 5 — Read Timeout vs Total Body Duration

Read inactivity timeout is **2 seconds**. The server sends one chunk every **1.5 seconds**, for 20 chunks total. Question: will it definitely time out 2 seconds into the request?

**Answer:** **No**, if the API is strictly a **per-blocking-read/inactivity** timeout and data keeps arriving under 2 seconds apart, the body transfer can last over 30 seconds without hitting read timeout. If an **overall call deadline of 10 seconds** exists, the call will still expire at 10 seconds. Verify the exact semantics of `Socket.setSoTimeout`/client implementation; do not confuse read gaps with total response duration.

### Exercise 6 — Deadline Allocation and Misleading Scope Addition

~~~text
Overall SLA: 2.0 seconds
Pool wait: 1.40 seconds
New TCP connect: 0.15 seconds
TLS: 0.10 seconds
Server response wait: 0.60 seconds
~~~

**Question:** Why did the call hit its overall deadline when none of the sub-timeouts were reached?

**Solution:** Total logical elapsed time is roughly \(1.40+0.15+0.10+0.60=2.25\) s, exceeding 2.0 s (assuming sequential stages in the model). The overall timer fires before the response completes even though no individual stage breached its own timeout. Investigate **pool wait of 1.40 s consuming 70% of the SLA**, rather than raising TCP connect timeout. Check actual overlaps/SDK behavior before citing this sum in an RCA.

### Exercise 7 — OkHttp With No `connectStart` Yet HTTP 200

~~~text
OkHttp EventListener:
callStart
connectionAcquired
requestHeadersStart
responseHeadersEnd
responseBodyEnd
connectionReleased
callEnd
(no dnsStart, no connectStart, no secureConnectStart)
~~~

**Answer:** Consistent with **connection reuse**, not a DNS/TCP connect skipped due to error. Because the request completed, there is no evidence of acquisition failure. Measure `connectionAcquired` latency and Dispatcher queue if another request times out; never infer "no SYN" is a network bug.

### Exercise 8 — Reactor Netty Pending Acquire vs Response

~~~text
ConnectionProvider max=50, active=50, idle=0, pending=150
pendingAcquireTimeout=800ms
CONNECT_TIMEOUT_MILLIS=2000ms
responseTimeout=5s
Exception: pending acquire timed out at 0.8s
~~~

**Answer:** Caller failed **waiting on the pool for 800 ms**; this does not prove TCP connect failure or a 5 s read timeout. Check active hold duration, response body completion, request rate/bursts, per-host scope, and connection creation errors. Do not edit `responseTimeout` to fix pending acquire without evidence.

### Exercise 9 — Thread Dump: Where Is It Waiting?

~~~text
Thread A: com.zaxxer.hikari.util.ConcurrentBag.borrow
Thread B: sun.nio.ch.NioSocketImpl.timedFinishConnect
Thread C: org.postgresql.core.PGStream.receiveChar
Thread D: java.util.concurrent.CompletableFuture.get
~~~

**Answer:** A suggests **JDBC pool lease wait**; B suggests **TCP socket connect**; C suggests **DB protocol read** (DB may not have sent data due to a slow query); D **is insufficient to tell what the future is doing**. Inspect full stacks/context, pool metrics, actual sockets, DB waits, and future stage traces. `RUNNABLE` in native I/O does not mean Java code is burning CPU.

### Exercise 10 — Build a Playbook for an Incident With Three Timeout Types

Ticket: "After a rollout and traffic surge, 15% of `/checkout` requests time out. The JVM uses HikariCP, Reactor Netty WebClient, and an HTTP/2 gateway. There is a sidecar proxy and PostgreSQL; timeouts happen on 3/12 Pods. Production config edits are forbidden before RCA."

**Solution guide with at least 14 steps:**

1. Record request IDs, UTC times, source Pod UID/node/version, and verbatim errors/nested causes.
2. Identify **library/driver versions** and effective timeout configs (units, scopes).
3. Map the request timeline: Hikari acquire, SQL, WebClient pending acquire, TCP connect, TLS, response.
4. Collect Hikari `active/idle/pending/max` and acquire duration/errors across **the 3 failing Pods and 9 healthy Pods**.
5. Collect SQL query/transaction hold durations, DB sessions/wait events, and cleanup/cancellation behavior.
6. Collect Reactor `ConnectionProvider` `active/idle/pending/max`, pending acquire errors, and request attempt rates.
7. Collect WebClient `responseTimeout`, Netty connect timeout, and Reactor operator/overall deadlines.
8. Inspect JFR/GC pauses, thread pools/event-loop lag, and a few well-scoped thread dumps.
9. Verify source resolver/selected A/AAAA, proxy peer, and destination IP/port.
10. Inspect `ss` `SYN-SENT`/`ESTABLISHED` in the exact Pod/network namespace, plus TCP retransmissions if needed.
11. If connect is suspected, take bounded source/target packet captures and check routes/firewalls/NAT/mesh.
12. If read is suspected, correlate gateway upstream spans with backend/DB logs, HTTP/2 stream timings, and connection reuse.
13. Classify each failure as A: pool lease, B: TCP connect, or C: read/overall; locate **the first layer** slowing downstream layers.
14. Formulate H1/H2 with falsification criteria, noting data gaps and missing permissions.
15. Pick one remediation with owner/approval, canary on 1–2 Pods, and a rollback plan.
16. Post-verify on the same request path, load, Pod versions, 5xx, acquisition latency, TCP success, backend latency, and resource pressure.

**Fail** if the conclusion is "increase all timeouts, raise pools, restart DB" merely because logs share the word timeout.

### 22.1. Self-Evaluating Practice Solutions

A strong answer specifies **stage, timer owner, source/target, and evidence**. Distinguish immediate symptoms from root causes, note bounded negative evidence, and never equate missing logs with zero. A pool snapshot showing `pending=0` post-incident does not disprove a peak of 500 waiters earlier; inspect time series at failure time.

## 23. Remediation: Change Timers/Pools Only Once You Know the Bottleneck

### 23.1. Action Table Once Evidence Is Verified

| Verified failing boundary | Remediation direction to consider | What NOT to do |
| --- | --- | --- |
| JDBC acquisition from connection leak | `try-with-resources`, transaction cleanup, code review | Merely raising Hikari `maximumPoolSize` |
| JDBC acquisition from slow SQL/locks | Query/index/lock plan, transaction scope, bounded cancellation | Merely raising Hikari `connectionTimeout` |
| Pool fails creating physical DB connections | DNS/route/SG/DB listener/auth/cert, driver connect settings | Merely adding pool slots |
| Apache HTTP per-route cap | Tune per-route concurrency/limits + response cleanup | Merely raising `maxTotal` |
| Reactor Netty pending acquire queue | Backpressure, concurrency cap, caller/response lifecycle, targeted pool sizing | Raising `responseTimeout` |
| OkHttp Dispatcher async queue | Bounded async concurrency, slow server/callback investigation | Mislabeling it "TCP pool timeout" |
| TCP connect timeout with SYN retries | Route/ACL/firewall, proxy/backend listener/backlog, IP family | Raising socket read timeout |
| TLS cert/SNI/mTLS failure | Certificate chain/SNI/trust/identity, clock and proxy config | Disabling hostname verification |
| Established socket read timeout from slow backend | Backend DB/lock/CPU, proxy queue, I/O | Merely opening firewall or raising connect |
| Read timeout from packet loss/zero window | Two-sided capture, network QoS/MTU/NAT, server TCP window | Raising pool max to mask packet loss |
| Stale pooled socket/idle timeout | Pool max idle/validation, managed reconnect, retry policy | Unbounded heartbeat traffic |
| HTTP/2 stream deadlines/flow control | Stream concurrency/window, app backpressure, gRPC deadline | Unconditionally increasing TCP connections |
| JVM GC/event-loop starvation | Memory/GC, blocking call isolation, scheduler/pool sizing | Repeatedly restarting JVMs without evidence |
| Overall deadline shorter than required budget | SLA-aligned deadline allocation and queue budgets | Raising every sub-timeout past the SLA |

### 23.2. Pool Sizing Cannot Be Decoupled from Backend Capacity

An initial estimate can use **Little's law**:

\[
L \approx \lambda\,W
\]

Where \(\lambda\) is connection-using operations per second, \(W\) is average connection hold time (seconds), and \(L\) is average concurrent leases. This is an **average**, not a peak guarantee. Account for **bursts, retry amplification, p95/p99 hold times, fleet replicas, DB `max_connections`, locks/CPU, and proxy routing**.

For example, 5 Java Pods each with `maximumPoolSize=20` can open up to **100 connections** at full pool utilization (before other apps). A DB able to handle ~50 concurrent queries well may suffer **severe queue contention** if 100 concurrent queries hit it. Prioritize understanding why hold times rose or connections failed to return promptly.

### 23.3. Timeout Budgets Must Match the End-to-End SLA

A user request with a 3-second deadline might need:

~~~text
Overall user response budget: 3000 ms

Illustrative sub-budgets:
  queue / pool acquisition <= 300 ms
  DNS + TCP connect <= 400 ms for a new socket
  TLS <= 300 ms for a new handshake
  backend response first byte <= 1200 ms
  body/serialization/return <= 600 ms
  reserved slack for retries, scheduling and overhead
~~~

These figures are **illustrative only**, not universal recommendations. Timers do not always add directly due to connection reuse, overlap, call-level cancellation, and retries. Decide **priority, fallback, idempotency, overall deadline + per-stage limits**, and resource release behavior when a call expires.

### 23.4. Cancellation and Closing Must Live on the Error Path

Specifically with JDBC, always close `Connection`/`Statement`/`ResultSet` via `try-with-resources` or framework transaction scope; with Apache/OkHttp, close/consume response bodies; with Reactor Netty, verify cancellation/response consumption per reactive lifecycle. When a client times out, the server task or DB query may still run; verify interruption, statement cancellation, transaction rollback, and connection release.

Never use `System.gc()` as a way to "reclaim leaked connections": resources must be closed deterministically, and GC does not guarantee timely socket closure.

### 23.5. Retry Budgets and Backpressure

Timeouts often trigger retries; without jitter/backoff and concurrency caps, extra attempts **hold pool slots, open TCP sockets, and amplify backend load**. Restrict retries to **safe/idempotent operations** or those with idempotency keys/contracts—never blindly retry payment POSTs. Track **attempts per user request** and load amplification before/after.

### 23.6. Safe, Authorized Load Testing With Matching Source Identity

Never load-test production DBs/SaaS without approval. Using authorized test endpoints and quotas, verify:
- Pool acquisition latency and timeout ratio by concurrency;
- Active/idle/pending and usage duration by pool/route;
- New TCP connection success, selected A/AAAA, proxy path;
- Backend DB queries/locks/CPU, HTTP p95/p99;
- GC pauses/event-loop lag and FD/conntrack;
- Recovery behavior when load drops and idle sockets recycle;
- Replica/zone skew during autoscaling.

Set stop conditions for 5xx, DB health, CPU/IO, pending queues, and business impact; preserve log/metric time windows.

### 23.7. Actions Never to Use as First Diagnostic Steps

~~~text
Do not do without diagnosis and approved change plan:
- Increase Hikari max pool on every replica to an arbitrary number
- Increase acquisition, connect and read timeout to 120 seconds globally
- Restart all Java Pods or database to clear symptoms
- Kill database sessions without identifying transaction owner
- Disable TLS or hostname verification to bypass handshake failures
- Flush conntrack/NAT states, disable firewall/NetworkPolicy
- Enable full-wire payload capture or verbose DB/HTTP logging fleet-wide
- Retry all non-idempotent payment requests without safeguards
- Turn off JFR/GC controls or force full heap dump without security approval
~~~

Restarts can make symptoms vanish temporarily by simultaneously **resetting pools, resetting DNS caches, cleaning idle connections, triggering DB failover, or changing routes**. If emergency recovery requires a restart, capture **before and after evidence**, affected variables, and how much of the root cause remains unverified.

### 23.8. Canaries and Rollback

A proper remediation alters **one controlled variable group** on a single instance/pod or route: e.g., fixing `try-with-resources` in one client, or tuning `maxPerRoute` with an explicit concurrency target. Measure pool pending, acquire p95, network read/connect timeouts, HTTP status, server DB load, and p99 latency under **identical load**. If errors reproduce intermittently, gather sufficient samples rather than trusting a single successful request.

## 24. Java Connection Timeout Incident/RCA Report Template

### 24.1. Structured Collection Sheet

~~~text
Incident ID / severity / owner / UTC time window:
User-visible symptom, request path/method, response/error:
Service, release version, source Pod/VM UID/node/zone:
JDK version, Java client/JDBC driver/framework versions:
Library and effective timeout settings with units:
  pool acquisition / pendingAcquireTimeout:
  new TCP connect:
  TLS handshake:
  socket read / response timeout:
  total call deadline / gRPC deadline:
  DB statement / network timeout:
Pool name/client bean and target route/host:
Connection reuse yes/no/unknown, HTTP1/HTTP2/gRPC/JDBC:
Request ID, trace ID, attempt index, source/dest identity:
DNS hostname, actual A/AAAA/remote IP:port, proxy path:
Timeline:
  request start, pool request, acquisition done/error:
  DNS start/end or cached:
  TCP connect start/end/err or reused:
  TLS start/end/error or reused:
  request write completion:
  response headers/body timing and release:
Exact exception and complete nested Caused by chain:
Stack frames showing pool wait/connect/read/lock:
Pool max/total/active/idle/pending at error time:
Pool acquisition/usage/creation latency and timeout count:
Per-route leased/available/pending for HTTP pool if applicable:
JVM thread pool/event-loop/GC pauses/JFR socket events:
Linux/Windows socket states, ephemeral/FD/conntrack:
TCP SYN/SYN-ACK/RST/retrans/zero-window observations:
Client/proxy/backend request IDs and upstream timings:
DB query/transaction/wait events, max_connections:
Kubernetes/VM routes, firewall/mesh/NAT if involved:
Capture points, timestamps, filters, drops and sampling:
Most recent successful stage and first confirmed failed stage:
Immediate timeout stage versus likely underlying root cause:
Hypothesis H1, supporting and falsifying evidence:
Hypothesis H2, supporting and falsifying evidence:
Confidence VERIFIED/LIKELY/UNKNOWN, remaining gaps:
Proposed change, approval, canary, fallback and rollback:
Before/after same path/load metrics and sample counts:
Evidence security/redaction/retention and follow-up owner:
~~~

### 24.2. Example RCA: Pool Timeout Due to Slow Queries

> "11:42–11:48 UTC, `checkout-api` across three Pods logged `HikariPool - Connection is not available, request timed out after 1500 ms`. Pool `max=20, active=20, idle=0, pending` reached 60; connection usage duration p95 climbed to 9 seconds. Thread dumps of callers sit in `ConcurrentBag.borrow`. JDBC holders are waiting on PostgreSQL locks, and DB logs record long transactions; sockets are `ESTABLISHED` with no matching TCP connect errors. Immediate failure is **JDBC acquisition timeout**; evidence supports **query/transaction locks holding leases** as root cause. Following a canary fixing transaction scope, pending dropped and acquisition timeouts returned to 0 in an equivalent comparison window. Hikari pool size was not increased."

A strong report identifies **both layers**: where the timeout was detected and why resources were not returned. Never write "DB network broken" without packet/connect evidence.

### 24.3. Example RCA: Pool Timeout Due to Physical TCP Creation Failure

> "`orders-db` Hikari allows max 20 connections yet only 2 physical connections exist; new connection creation logs show `Connect timed out` to the DB IP post-failover. Source capture confirms SYN retransmissions with no SYN-ACK; cloud firewall rules do not cover the new DB subnet. Therefore, the immediate timeout occurs at Hikari acquisition, while the underlying cause is **failed TCP connect during physical connection creation**. Applying a narrow policy rule for the DB endpoint with approval led to improved new-connection success and falling pending acquisition before/after."

Do not attribute every acquisition timeout to the network: only this case had creation errors and SYN evidence.

### 24.4. Example RCA: Read Timeout Due to Slow Backend

> "HTTP client acquired a lease in 2 ms and reused an ESTABLISHED TCP connection; request ID `req-42` reached the proxy and backend on time with low TCP retransmissions. The backend waited 7 seconds on a DB lock while the client read/response budget was 5 seconds. Client threw `Read timed out`. Immediate failure is **response/read timeout**, and evidenced cause is **backend processing delay**; raising pool max or network connect timeout would not solve it."

### 24.5. Example When Evidence Is Insufficient

> "Logs contain only `TimeoutException` from a Spring wrapper with no nested cause, trace sampling is 1%, Hikari/Netty pool metrics were disabled, and thread dumps were collected after load subsided. We cannot yet conclude whether the fault lies in pool wait, TCP connect, or read. Next step: enable bounded stage-level metrics/correlation and capture root causes and pending counts in a safe reproduction window; do not increase all timeouts before measuring."

An **UNKNOWN report with a concrete next test** is far better than a conclusion unsupported by data.

## 25. Summary: Waiting for a Connection Differs from Waiting to Connect or Read Bytes

- **Pool acquisition timeout** happens when a caller is not granted a lease within budget. It can result from pool saturation, long holders, leaks, per-route caps, queues, or physical connection creation failures; the caller may not emit any SYN.
- **TCP connect timeout** is a failure establishing a **new physical socket**, requiring DNS actual IP, SYN/SYN-ACK, and routing/firewall/listener evidence. `Connection refused`/RST and DNS resolution errors are separate branches.
- **Read/response timeout** happens after a socket is established/reused and waiting for data; backend SQL locks/CPU, proxy queues, TLS, window/packet loss, or stale sockets can all cause it.
- **Overall deadlines** such as OkHttp `callTimeout`, JDK `HttpRequest.timeout`, or gRPC deadlines **are not equivalent** to per-stage acquisition/connect/read timeouts. They can expire in queues/GC/schedulers before network I/O begins.
- **Read the exact client/framework/version:** Hikari `connectionTimeout`, Apache `connectionRequestTimeout`, Reactor Netty `pendingAcquireTimeout`, OkHttp Dispatcher/`EventListener`, JDK `HttpClient`, and JDBC driver timers cannot swap names or units.
- **Pool metrics must pair with holder times and route scope:** `active=max, pending↑` is only a symptom; inspect SQL/API latency, transaction/release handling, physical connection creation errors, and fleet-wide DB connection totals.
- **HTTP/2/gRPC multiplex streams** over sockets, decoupling request counts from connection counts; stream deadlines/flow control do not always trigger new TCP connects.
- **Java thread dumps/JFR and network captures complement each other:** pool wait stacks, socket connect/read stacks, TCP states/retransmissions, proxy/backend request IDs, and GC pauses pinpoint the first failing layer.
- **Never treat `Read timed out` as proof of packet loss** when the server has sent no bytes, and never treat `HikariPool timed out` as proof of route/DB unreachability when active queries are holding connections.
- **Never simultaneously raise max pools, connect/read/overall timeouts, restart DBs, or disable security to test.** Choose one evidenced remediation with owner, approval, canary, rollback, and before–after metrics under the same load/source/destination.

**Final principle:** Before asking "Java has a network timeout, which timeout should we increase?", ask **"Did the caller get a lease, is it opening a new socket, did TCP/TLS finish, was the request sent and received by the backend, did response bytes start arriving, and which metric/stack/packet proves the first boundary that stopped progressing?"**. Only once you know the exact failing stage and what holds the resource can you choose a safe, verifiable change.
