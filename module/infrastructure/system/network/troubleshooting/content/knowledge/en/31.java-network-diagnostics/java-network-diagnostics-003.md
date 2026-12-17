# Distinguishing ConnectException, SocketTimeoutException, and Connection Reset Errors

A Java service calls a payment API `https://payments.internal.example:8443/charge`. Application logs sometimes record `java.net.ConnectException: Connection refused`, and other times `java.net.SocketTimeoutException: Read timed out`; after operators increased timeouts, the error turned into `java.net.SocketException: Connection reset`. These three messages **do not share the same cause**, and "increasing timeout" will not fix an unlistening port or a TCP RST from a proxy. To isolate the issue, you must first know **which step of the request** Java reached: DNS resolution, IP/route selection, opening TCP, TLS handshake, sending HTTP, waiting for the first byte, or reusing an old connection.

This lesson belongs to the **Java Applications** chapter of module `NETWORK_TROUBLESHOOTING`. Its scope is diagnosis based on **stack traces, elapsed time, actual timeouts, socket states, packet captures, and server/proxy logs** to distinguish DNS/IP/routing/TCP/TLS/HTTP errors while avoiding guesswork configuration edits. Examples mainly use `java.net.Socket` and Java HTTP Client (JDK 11+); with Apache HttpClient, OkHttp, Netty, Reactor Netty, JDBC, or frameworks, **outer wrapper exceptions may differ**, so read the **root cause** and actual library version. Hostnames/IPs in this lesson are hypothetical; run tests only against authorized hosts/ports.

## 1. Learning Objectives

After this lesson, you can:

- Recognize when `ConnectException`, `SocketTimeoutException`, `SocketException: Connection reset`, `EOFException`, `UnknownHostException`, and `SSLHandshakeException` typically occur.
- Distinguish **connection refused**, **TCP connect timeout**, **read timeout**, **peer reset**, **normal FIN/EOF**, **TLS alert**, and **HTTP 4xx/5xx**.
- Explain why `ConnectException` **does not always mean "refused"**, and `SocketTimeoutException` **does not always mean "the server is slow"**.
- Read separate clocks for **DNS resolution, TCP connect, TLS handshake, pool lease, write, read/response, and full request**, including proxy/HTTP connection pooling.
- Safely reproduce errors with a Java socket mini-lab on loopback while recognizing OS/JVM non-determinism limits.
- Use `ss`, `ip route`, `getent`, `curl`, `tcpdump`/Wireshark, and client/server logs to verify step-by-step instead of guessing.
- Handle retries, pool reuse, idle timeouts, and timeout budgets without causing duplicate requests, thundering herds, or overly permissive firewalls.
- Write a diagnostic report stating **the first failing phase**, actual IP/port, exception chain, request ID, and control evidence.

## 2. Path of a Java Network Call

~~~mermaid
flowchart LR
  A["Java Application<br/>HTTP/JDBC/gRPC client"] --> B["DNS/hostname resolution<br/>A/AAAA, JVM/OS cache"]
  B --> C["Remote IP selection<br/>routing, proxy, family"]
  C --> D["TCP SYN → SYN/ACK → ACK<br/>connect()"]
  D --> E["TLS handshake / ALPN<br/>if HTTPS"]
  E --> F["Send request<br/>write()"]
  F --> G["Wait for response<br/>read() / response headers"]
  G --> H["HTTP status / business result"]
~~~

**Important:** This models a request **opening a new TCP connection**. In real applications, HTTP connection pools/HTTP/2 can **skip TCP connect and TLS handshake on subsequent calls** by reusing sockets; DNS/proxy/load balancers can also alter the path. HTTP/3 uses QUIC/UDP and **has no TCP SYN/RST under this model**. Therefore, confirm protocol and connection reuse before labeling something a `ConnectException`.

### 2.1. Distinguishing TCP Events from Java Exceptions

| Milestone | Observed network pattern | Possible Java error | Do not immediately assume |
| --- | --- | --- | --- |
| DNS | Query gets no IP or NXDOMAIN | `UnknownHostException`, library resolver error | Server port is closed |
| TCP connect refused | SYN → RST/ACK or equivalent rejection | `ConnectException: Connection refused` | Backend app itself definitely emitted RST |
| TCP connect incomplete | SYN retransmissions, no SYN/ACK | `SocketTimeoutException: connect timed out` or `ConnectException: Connection timed out` depending on API/OS | Increasing read timeout will help |
| TCP established, no data within read limit | ACK/traffic may look normal | `SocketTimeoutException: Read timed out` | Server is definitely hung with no proxy |
| TCP reset during write/read | TCP RST segment in one direction | `SocketException: Connection reset`, sometimes other write error | Host name on RST is definitely the target app |
| TCP closed gracefully | FIN/ACK, EOF | `InputStream.read() == -1`, possibly `EOFException` if protocol expects more bytes | That it is a "reset" |
| TLS verify/handshake failure | TLS alert/handshake failure | `SSLHandshakeException`, `SSLException` | DNS/TCP still broken |
| HTTP server returns error | HTTP response 401/403/429/503/504 | HTTP status in response, or HTTP client/framework throws its own error | TCP handshake failed |

**An exception class is an initial clue, not a root-cause verdict.** Client APIs, operating systems, JNI/native transports, timeout flags, and stack frame positions affect which exception you see.

## 3. Java Exception Taxonomy: Read Both Class and Message

### 3.1. `java.net.ConnectException`

`ConnectException` is a subclass of `SocketException` used when an error occurs while attempting **to establish a TCP connection**. Common message:

~~~text
java.net.ConnectException: Connection refused
    at java.base/sun.nio.ch.Net.connect0(Native Method)
    ...
~~~

**"Connection refused"** typically corresponds to **no listener** at IP:port, or a firewall/load balancer actively **rejecting with TCP RST**. It indicates the TCP connect attempt **did not complete**, unlike a request that was sent successfully and is awaiting a response.

However, on some OS/JDK/API combinations, a timed-out connection attempt can also surface as `ConnectException: Connection timed out: connect`. **Do not build diagnostic logic on the rule "ConnectException is always refused."** Inspect **message, stack trace, elapsed time, connect timeout config, and SYN/RST from captures**.

### 3.2. `java.net.SocketTimeoutException`

`SocketTimeoutException` (extending `java.io.InterruptedIOException`) indicates **a socket operation exceeded its deadline** per the API. Two very different contexts:

~~~text
java.net.SocketTimeoutException: Connect timed out
java.net.SocketTimeoutException: Read timed out
~~~

- **Connect timed out:** e.g., `Socket.connect(remote, timeoutMs)` did not finish connecting within the deadline. May be due to SYN not reaching the target, SYN/ACK not returning, route/firewall/VPN drop, backlog/health/network fabric, or wrong address.
- **Read timed out:** e.g., `Socket.setSoTimeout(timeoutMs)` caused a **blocking read** waiting for data to exceed the limit. TCP may **already be established**, TLS may have finished, and the server may already have received the request. Determine whether the server read, processed, or sent a response.

**Do not equate read timeout with total HTTP processing time.** An `SO_TIMEOUT` usually bounds **each blocking read** (the wait for data in that read call), not automatically the deadline of the entire request. With streaming responses, a client can receive a small amount of data periodically and stretch total duration without violating individual read timeouts. HTTP clients may implement **different request/response timeouts**.

### 3.3. `java.net.SocketException: Connection reset`

~~~text
java.net.SocketException: Connection reset
    at java.base/sun.nio.ch.NioSocketImpl.implRead(Native Method)
    ...
~~~

Typically, **an established TCP socket was reset/aborted**, and the application observes the error during `read()` or `write()`. A TCP RST can be sent by **the server process/kernel, reverse proxy, load balancer, firewall/NAT appliance**, or generated on an aborted network path. You lack grounds to say "the server closed the connection" until you identify **who sent the RST** and **when**.

When writing to a closed connection, Java can also report `java.net.SocketException: Broken pipe` or `Connection reset by peer` depending on OS/JDK, operation, and socket state. `Broken pipe` typically reflects writing to a pipe/socket whose peer is no longer reading; it is not standalone proof of a TCP RST.

### 3.4. Related Exceptions That Easily Mislead Diagnosis

| Exception / signal | Typical problem class | What to check |
| --- | --- | --- |
| `UnknownHostException` | Hostname unresolved; NXDOMAIN, resolver unavailable, bad name | DNS server, A/AAAA, JVM/OS cache, proxy DNS |
| `UnresolvedAddressException` | NIO given an unresolved address | Where `InetSocketAddress` was built, API logic |
| `NoRouteToHostException` | No route to host or unreachable/reject depending on OS | Route, ICMP errors, VPN, firewall |
| `BindException: Address already in use` | Local bind/listen port occupied | Local IP:port, TIME_WAIT/reuse, process |
| `BindException: Cannot assign requested address` | Local source address missing/cannot bind | Source IP, NIC, ephemeral ports, SNAT |
| `SocketException: Too many open files` | FD exhaustion | Process FD limit, leaks, socket count |
| `EOFException` | Stream/protocol needs more bytes but peer closed cleanly or data missing | FIN/ACK, protocol framing, TLS close_notify |
| `SSLHandshakeException` | TLS certificate/trust/SNI/protocol/hostname/handshake | TLS alert, SAN, CA, TLS version, clock |
| `SSLException: Connection reset` | TCP reset during TLS or TLS layer wrapping error | Root cause and packet timing |
| `HttpTimeoutException` / `HttpConnectTimeoutException` (JDK HTTP Client) | Timeout per HTTP client API | Connect vs request budget, pooling, cause |
| HTTP 403/503/504 response | Server/proxy already returned HTTP | HTTP headers, response origin, upstream status |

If a JDBC driver throws `SQLException`/`SQLTransientConnectionException`, or Reactor Netty/Apache HttpClient throws its own class, **read the entire exception chain** down to the lowest `cause` and I/O phase. A Java stack trace may contain multiple `Caused by` clauses: the topmost class is **not necessarily** the underlying network error.

## 4. Three Representative Failures on the Same Timeline

~~~mermaid
sequenceDiagram
  participant C as Java client
  participant N as Network/Proxy
  participant S as Service
  Note over C,S: A. Refused before established
  C->>N: TCP SYN
  N-->>C: TCP RST/ACK or reject
  Note right of C: ConnectException: Connection refused
  Note over C,S: B. Read timeout after connected
  C->>S: TCP handshake, TLS, HTTP request
  Note over S: Has not sent response bytes<br/>within read deadline
  Note right of C: SocketTimeoutException: Read timed out
  Note over C,S: C. Connection aborted/reset
  C->>S: TCP established, request
  S-->>C: TCP RST (or middlebox generated)
  Note right of C: SocketException: Connection reset
~~~

**A client timeout can leave work running on the server.** For instance, the client read-times out after 2 seconds, closes the socket, and retries `POST /charge`, while the server commits the payment at second 3. Retrying without an **idempotency key** can create duplicate transactions. Therefore, timeout diagnosis must always correlate **server request IDs and business impact**, not just TCP packets.

## 5. Connection Refused: Diagnose by Specific IP:Port

A refused TCP connect normally fails quickly because a peer or intermediate device replies with a reject/reset. Verify:

1. Which A/AAAA records did the **DNS name** used by the client return at the time of error? Are there multiple backend IPs where only one lacks a listener?
2. Is the **actual remote IP:port** behind the load balancer, service discovery, or proxy correct? Does Service port differ from targetPort?
3. Is the **listener process** bound to the right address—`127.0.0.1:8080` differs from `0.0.0.0:8080`; IPv4 and IPv6 binds can also differ.
4. Is the **target application** restarting/in readiness transition, not yet listening, out of file descriptors, or failing socket listen?
5. Is a **firewall set to REJECT** instead of DROP? A TCP reset REJECT produces the same symptom as a closed port.
6. Does a **load balancer/reverse proxy** have upstream health/routing policies, port mappings, or sidecar interception?

### 5.1. TCP Refused Is Not Firewall DROP

~~~text
Typical Refused:
  Client: SYN →
  Peer/network: ← RST, ACK
  Java connect: fails fast with "Connection refused".

Typical DROP/blackhole:
  Client: SYN → [no reply]
  Client: SYN retransmission →
  Java connect: waits until timeout, may throw Connect timed out.
~~~

**Not every RST comes from the server app:** host firewalls, L4 load balancers, or middleboxes can emit RSTs. A one-sided packet capture only shows the **RST source IP per tuple**, which is insufficient to prove which physical box generated it; NAT/proxies can mask the origin.

### 5.2. IPv4/IPv6 Bind and Localhost

Suppose the server process listens only on `127.0.0.1:8080`:

~~~text
Server VM:
  ss -ltnp → 127.0.0.1:8080 LISTEN

Local loopback:
  TCP 127.0.0.1:8080 → PASS

Client from another VM:
  TCP 10.10.1.20:8080 → REFUSED or FAIL
~~~

Do not immediately modify SGs/NetworkPolicy if **the application itself only binds loopback**. If the server listens on `[::1]:8080`, client IPv4 and IPv6 behavior also depends on socket/OS settings; do not assume `localhost` resolves/picks the same family on every machine.

## 6. Connect Timeout: Incomplete SYN or API Deadline?

**Connect timeout** is a failure when TCP connect does not finish within the applied deadline. It differs from **read timeout** because **there is no connected socket waiting for payload yet**. However, the message/class varies:

| Client/API | Timeout point | Typical exception (not strictly guaranteed) |
| --- | --- | --- |
| `Socket.connect(InetSocketAddress, 1500)` | Waiting for TCP connection | `SocketTimeoutException: Connect timed out` |
| `new Socket(host, port)` without explicit connect timeout | OS TCP connect retries/timeouts | Can be `ConnectException: Connection timed out`, longer duration |
| JDK 11+ `HttpClient.Builder.connectTimeout` | New connect per HTTP client | `HttpConnectTimeoutException` (extends `HttpTimeoutException`) |
| Apache HttpClient 4/5 | Connect timeout per library/connection manager version | Library's `ConnectTimeoutException`, may wrap cause |
| Netty/Reactor Netty | Connection establishment timeout | `ConnectTimeoutException` or framework wrapper |
| Connection pool reused socket | No new TCP connect | Connect timeout may **not run**; failure can be at read/write/response |

**Note:** `new InetSocketAddress(host, port)` can **perform DNS resolution before `connect()` is called**; that DNS lookup duration is not necessarily bounded by the 1500 ms connect timeout. In HTTP libraries, DNS/pool lease/TLS times may count against other timeouts depending on implementation/version. Measure each stage clearly before claiming "connectTimeout=2s took 15s so it's a bug."

### 6.1. Real-World Causes to Categorize

- Firewall/SG/NACL/CNI drops TCP SYN or drops SYN/ACK on the return path.
- Missing route/blackhole, policy routing, or VPN tunnel unable to reach target IP.
- DNS returns an **unreachable address** among multiple A/AAAA records.
- Load balancer has no healthy upstream or routes to the wrong subnet; depending on LB, it may reject/reset/timeout.
- SYN backlog/SYN cookies/server saturation; outcome depends on OS/server config—**do not blame every connect timeout on overload**.
- Proxy connect timed out: **the IP Java connects to may be the proxy**, not the origin server.
- Cloud NAT/ephemeral port exhaustion, conntrack state, transient routing.

### 6.2. Measurements Must Share the JVM's Source

`curl` from a **laptop** reaching the hostname says nothing about the path from the **JVM Pod**. If the JVM runs in a container/VM, measure from the corresponding network namespace/host context as authorized; source IP may be SNATed. Correlate resolved addresses, routes/SG/firewalls, and packet captures **at the exact time** of the failing connection attempt.

## 7. Read Timeout: TCP Connected, Missing Bytes on Time

In blocking `java.net.Socket`, `setSoTimeout(ms)` sets the timeout for **reads** on the corresponding input stream. Example:

~~~java
Socket socket = new Socket();
socket.connect(new InetSocketAddress("10.10.1.20", 8080), 1500);
socket.setSoTimeout(3000);
int firstByte = socket.getInputStream().read(); // may wait up to ~3000 ms
~~~

If the peer sends no data within that window, `read()` may throw `SocketTimeoutException: Read timed out`. **The socket is not automatically closed** on a read timeout; client code/framework may choose to close, retry, or continue, though continuing arbitrarily with an unknown protocol state is unwise.

### 7.1. Read Timeout Does Not Guarantee the Server Received the Request

Even when TCP is connected:

- The request **was not flushed by the client** or is stalled in write/flow control.
- TLS handshake is incomplete, and the framework reports `Read timed out` during TLS.
- HTTP request went out but is queued at the load balancer, proxy, or server worker pool.
- Server is processing slowly due to DB, connection pool, GC/safepoint, thread starvation, or locks.
- Server sent the response, but packets were dropped on the return path, buffered at a proxy, or unread by the client.
- HTTP/2 stream-level flow control and response timeouts interpret timeouts differently than raw socket read timeouts.

Correlate **server accept/request logs**, connect/write/read timings, and request IDs. A `Read timed out` inside `SSLSocketInputRecord.read` may pertain to **TLS handshake/read**, not that the HTTP backend processed the request.

### 7.2. First Byte vs Inactivity vs Whole Request

Suppose read timeout is 2 seconds and the server streams 1 byte every 1.5 seconds for 60 seconds:

~~~text
Start 0.0s → byte1 1.5s → byte2 3.0s → ... → byte40 60.0s

Per-read SO_TIMEOUT = 2s:
  Reads may never time out because bytes arrive in <2s gaps.

Overall request deadline = 10s:
  Client at the HTTP framework level can cancel before the stream finishes.
~~~

Do not use a single "read timeout" parameter to prove an end-to-end latency budget is enforced. For application deadlines, configure an appropriate **absolute request timeout** or total budget and verify library semantics.

## 8. Connection Reset: TCP RST Differs from FIN and Timeout

### 8.1. Orderly Connection Close via FIN

~~~text
Client                       Server
  established TCP
  ---- HTTP request ---->
  <---- HTTP response ----
  <---- FIN (server normal close)
  ---- ACK ---->
  Java InputStream.read() can return -1 (EOF).
~~~

EOF means **stream bytes ended**, not necessarily an error. However, if the application expects 100 bytes for a frame and the peer sends 20 bytes followed by FIN, the codec may throw `EOFException` or report "premature EOF". Inspect protocol framing and whether **the server intentionally closed keep-alive**.

### 8.2. Aborted/Reset Connection via RST

~~~text
Client                       Server/proxy/middlebox
  established TCP
  ---- request ---->
  <---- RST (abort TCP state)
  Java read/write throws SocketException or wrapped error.
~~~

`Socket.setSoLinger(true, 0)` on one side is typically how an **abortive close** generates an RST in a lab, though segment timing and exceptions depend on OS, buffering, and races; never use it in production to reproduce issues.

### 8.3. Distinguish Reset on Read vs Write

| Timing | Symptom | Suspect causes |
| --- | --- | --- |
| **Read** right after HTTP request | `Connection reset` before response | Server/proxy abort, idle pool stale, TLS mismatch or reject |
| **Write** large/streamed request | `Broken pipe`/`Connection reset` | Peer already closed, upload timeout, proxy body limit, flow/network |
| **Read** after long idle | RST when reusing pooled socket | LB/firewall/NAT idle timeout, stale connection reuse |
| **TLS handshake** | `SSLException` or `SocketException: reset` | TLS policy, SNI/ALPN, proxy, transport reset |
| **Right after TCP SYN** | RST/ACK, connect refused | Not a "reset of an established HTTP response" |

### 8.4. Who Can Send an RST?

- Server kernel/process when the app aborts or closes a socket with unread data/linger=0.
- L4/L7 proxy/gateway/LB upon upstream health failure, connection limits, route/policy, or idle timeout.
- Stateful firewall/NAT when connection state expires and policy is reject/reset.
- Network appliance actively terminating connections due to inspection/security policy.
- Client JVM/kernel aborting after timeout/close; **an RST in a server-side capture** may come from the client, not the server.

Record **RST direction** (client→server or server→client), pre/post-NAT tuples, seq/ack when authorized, and **captures near both ends** if needed. A single `tcp.flags.reset == 1` is insufficient to conclude the backend application itself sent the RST.

## 9. How to Read Java Stack Traces Instead of Just the First Line

~~~text
com.example.PaymentGatewayException: upstream request failed
  at ...PaymentClient.charge(...)
Caused by: java.net.SocketException: Connection reset
  at ...NioSocketImpl.implRead(...)
  at ...SocketInputStream.read(...)
  at ...HttpClientConnection.readResponseHeader(...)
~~~

Read from the **deepest cause upward**, while identifying:

1. **Client library + version:** JDK `java.net.http.HttpClient`, `HttpURLConnection`, Apache 4/5, OkHttp, Netty/Reactor, gRPC, JDBC driver.
2. **Stack frame closest to socket:** `connect`/`finishConnect`, `read`, `write`, `SSLSocket`, `Pool`, `DnsResolver`.
3. **Message + timeout settings:** connect/read/response/request/pool-acquire timeouts, retries, and circuit breakers.
4. **Actual remote endpoint:** FQDN, A/AAAA at request time, chosen remote IP:port, proxy/gateway/Service IP vs backend.
5. **Time correlation:** UTC and monotonic elapsed time; matching request ID/trace ID across app/server/proxy.
6. **Attempt count:** one logical request can involve multiple TCP attempts due to retries, multi-IP fallback, or pool eviction.
7. **Did an HTTP response exist?** An HTTP 503 with body/headers is a **received response**, not a `ConnectException`.

### 9.1. Good vs Misleading Log Examples

~~~text
INSUFFICIENT:
2026-12-08T09:10:10Z ERROR request timeout to payments

USEFUL (redacted):
2026-12-08T09:10:10.122Z WARN
  operation=POST /charge
  request_id=req-7b3c; attempt=2/3
  target=payments.internal.example:8443
  chosen_ip=10.10.1.20; proxy=none
  connect_timeout_ms=1500; read_timeout_ms=3000
  elapsed_ms=3005; phase=read_response_headers
  exception=java.net.SocketTimeoutException
  message="Read timed out"
  trace_id=...; source_pod=checkout-api-1
~~~

Never log bearer tokens, Authorization/Cookie headers, payment data, connection strings, or private keys. Record `chosen_ip` only if the client actually provides/measures it; do not query DNS **after the incident** and claim that was the IP used during the failure.

## 10. Seven Timeout Types to Separate in a Java HTTP Call

| Clock | Approximate start/end | What expiration looks like | Usually **does NOT** cover |
| --- | --- | --- | --- |
| **DNS resolution** | Hostname → candidate IPs | `UnknownHostException`, resolver timeout, wrapper | Not every connect timeout bounds DNS |
| **Pool acquisition / lease** | Waiting for a usable socket from HTTP/JDBC pool | Pool timeout/`TimeoutException`/wrapper | May not have attempted TCP connect yet |
| **TCP connect** | SYN until socket established | `ConnectException` or connect-timeout exception | TLS, HTTP response, server processing |
| **TLS handshake** | ClientHello until authenticated channel | `SSLHandshakeException`, timeout/wrapper | HTTP application time |
| **Write timeout** | Pushing request bytes through socket/async pipeline | `SocketTimeoutException` or client-specific write error | Waiting for server reply after sending |
| **Read/response timeout** | Waiting for response bytes/headers or inactivity | `SocketTimeoutException: Read timed out`/HTTP-specific | Not always total request deadline |
| **Overall request deadline** | Request start until complete/cancel | `HttpTimeoutException`/`TimeoutException` depending on library | Not present or identical on all clients |

**Names and semantics vary by library/version**, especially with HTTP/2 stream multiplexing, proxy CONNECT, and connection pooling. For instance, when a client borrows an **old pooled socket**, the TCP connect phase does not run again. A read failure on a stale socket can be `Connection reset` or `EOFException` right after sending the request, even when `connectTimeout` is properly configured.

### 10.1. Calculating a Realistic Budget

Suppose the user-facing SLA is at most 4,000 ms for a request:

~~~text
DNS + pool lease:       0–300 ms (observed budget, not fixed guarantee)
TCP connect:           <= 700 ms
TLS handshake:         <= 700 ms (if new connection)
Write + server + read: <= 1800 ms
Guard/overhead:        ~500 ms
Overall:               4000 ms
~~~

This is an **example design budget**, not how Java automatically partitions time. If you set `connectTimeout=5s`, `readTimeout=30s`, and 3 retries inside a 4s SLA, total wall time can vastly exceed the SLA unless an **overall deadline** and **retry budget** exist. Conversely, a connect timeout below network RTT/TLS/jitter causes false positives. Baseline from real metrics rather than hard-copying values.

### 10.2. Deadlines and Retry Budgets

One logical request equals **1 call** but multiple attempts:

~~~text
Attempt 1: connect 900ms → timeout
Backoff 200ms
Attempt 2: connect 700ms → success; read 1800ms → timeout
Backoff 200ms
Attempt 3: TCP reuse? 50ms → HTTP 200

Total elapsed ≈ 900+200+700+1800+200+50 = 3850ms (+ overhead)
~~~

If logs state `readTimeout=2s`, 3850 ms is not contradictory: that is the **per-attempt deadline**, not the total logical request. Enforce request-level deadlines where SLA ownership lies and count attempts, rather than merely increasing read timeout.

## 11. Java `Socket`: Placing Connect Timeout and Read Timeout Correctly

The snippet below uses `java.net` blocking sockets and does **not** implement HTTP/TLS protocols. It is solely a **TCP** measurement to an authorized endpoint; connecting directly to TCP/443 does not verify TLS certificates or HTTP.

~~~java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.net.ConnectException;
import java.net.SocketException;
import java.util.concurrent.TimeUnit;

public final class TcpProbe {
    public static void main(String[] args) {
        if (args.length != 2) {
            System.err.println("Usage: java TcpProbe <approved-host> <port>");
            return;
        }
        String host = args[0];
        int port = Integer.parseInt(args[1]);

        // Note: InetSocketAddress(host, port) may perform a DNS lookup
        // BEFORE the connect timing measured below.
        InetSocketAddress target = new InetSocketAddress(host, port);
        if (target.isUnresolved()) {
            System.err.println("DNS unresolved: " + host);
            return;
        }

        long start = System.nanoTime();
        try (Socket socket = new Socket()) {
            socket.connect(target, 1500); // TCP connect deadline ~1.5 seconds.
            long connectMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - start);
            System.out.println("CONNECTED to " +
                    socket.getRemoteSocketAddress() + " in " +
                    connectMs + " ms");

            socket.setSoTimeout(3000);    // Bounds blocking read, does NOT
                                          // set a deadline for the whole request.
            // Do not read blindly from HTTP/TLS ports: this example stops at TCP.
        } catch (SocketTimeoutException e) {
            System.err.println("Connect/read TIMEOUT: " + e);
        } catch (ConnectException e) {
            System.err.println("TCP connect failed: " + e);
        } catch (SocketException e) {
            System.err.println("Socket failure: " + e);
        } catch (IOException e) {
            System.err.println("Other I/O failure: " + e);
        }
    }
}
~~~

Run on an authorized machine/lab with a JDK; compile with the active JDK, e.g., `javac TcpProbe.java` then `java TcpProbe 10.10.1.20 8443`. **Do not** probe unauthorized hosts/ports. To measure **DNS duration**, take a separate timestamp **before constructing `InetSocketAddress`**, or call `InetAddress.getAllByName(host)` with timing; identify cache hits/misses and returned A/AAAA records rather than lumping lookups into connect time.

### 11.1. Why Catch Order Matters

`ConnectException` is a subclass of `SocketException`. If code catches `SocketException` **before** `ConnectException` in the same `try`, the `ConnectException` catch branch becomes unreachable at compile time. `SocketTimeoutException` is another `IOException` branch; catch **specific** classes before `IOException`. Avoid collapsing all `IOException`s into a single "network timeout" log.

### 11.2. Rules for Reading Outcomes

~~~text
CONNECTED:
  TCP handshake completed to remote SocketAddress.
  No TLS, authentication, HTTP, or business transaction yet.

Connection refused:
  TCP connect rejected quickly; locate listener/RST source.

Connect timed out:
  TCP handshake did not finish within deadline.

Read timed out:
  Can only occur if code ACTUALLY PERFORMS a blocking read
  after socket.setSoTimeout(...). TcpProbe above does NOT call read().
~~~

## 12. JDK 11+ `java.net.http.HttpClient`: Exceptions and Timeouts

The JDK HTTP Client supports HTTP/1.1, HTTP/2, connection pooling, TLS, and async sending. Two key timeout APIs:

- `HttpClient.Builder.connectTimeout(Duration)`: timeout to establish a **new connection**; if the connection pool reuses a socket, it does not apply like a fresh connect.
- `HttpRequest.Builder.timeout(Duration)`: **request-level** timeout in Java HTTP Client (related to request execution duration); inspect specific behavior and stack traces when streaming/async; do not treat it as a clone of `SO_TIMEOUT`.

A connect timeout in this client typically throws **`java.net.http.HttpConnectTimeoutException`**, a subclass of `java.net.http.HttpTimeoutException`. A request timeout can throw `HttpTimeoutException`. This shows **class names differ from `SocketTimeoutException`** even when diagnosing the same network phase.

### 12.1. Java HTTP Client Example With Specific Exception Handling

~~~java
import java.io.IOException;
import java.net.ConnectException;
import java.net.SocketException;
import java.net.UnknownHostException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public class HttpDiagnostic {
    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: java HttpDiagnostic <approved-https-url>");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
        HttpRequest request = HttpRequest.newBuilder(URI.create(args[0]))
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();

        long start = System.nanoTime();
        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            long elapsedMs = Duration.ofNanos(
                    System.nanoTime() - start).toMillis();
            System.out.printf("HTTP status=%d elapsedMs=%d%n",
                    response.statusCode(), elapsedMs);
        } catch (HttpConnectTimeoutException e) {
            System.err.println("HTTP connect timeout: " + e);
        } catch (HttpTimeoutException e) {
            System.err.println("HTTP request timeout: " + e);
        } catch (UnknownHostException e) {
            System.err.println("DNS failed: " + e);
        } catch (SSLHandshakeException e) {
            System.err.println("TLS handshake failed: " + e);
        } catch (ConnectException e) {
            System.err.println("TCP connect failed: " + e);
        } catch (SocketException e) {
            System.err.println("Socket I/O failed: " + e);
        } catch (IOException e) {
            System.err.println("Other I/O: " + e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt(); // preserve thread interrupt flag
            System.err.println("HTTP operation interrupted");
        }
    }
}
~~~

The code uses **GET** to reduce impact, but **only** call a diagnostic endpoint authorized by the service owner. Never switch to `POST /charge` in production to test failures. `HttpResponse.statusCode()==503` is an **HTTP response** and **does not automatically throw** `ConnectException` or `SocketTimeoutException`; frameworks only convert HTTP 4xx/5xx into exceptions depending on configuration.

**Limitations:** JDK HTTP Client has proxy selectors/system properties, redirects, HTTP/2, retries under certain conditions, and version-dependent timeout behavior. The code illustrates basic APIs and **does not replace** access logs, `cause`, and actual remote tuples in real applications. With body streaming/subscribers, inspect the full request lifecycle too.

### 12.2. `HttpURLConnection` and `HttpsURLConnection`

~~~java
URL url = new URL("https://payments.internal.example:8443/health");
HttpURLConnection connection = (HttpURLConnection) url.openConnection();
connection.setConnectTimeout(2000);
connection.setReadTimeout(3000);
connection.setRequestMethod("GET");
try {
    int status = connection.getResponseCode();
    System.out.println("HTTP " + status);
    // 4xx/5xx may require reading getErrorStream() depending on circumstances.
} finally {
    connection.disconnect();
}
~~~

This snippet assumes `java.net.URL` and `java.net.HttpURLConnection` are imported, and requires proper exception handling/stream closing in real apps. `getResponseCode()` can trigger **DNS/connect/TLS/HTTP**; inspect its stack trace if it throws. `setReadTimeout` does not turn into an overall HTTP deadline; `getErrorStream()` may contain an error response body if the server already sent an HTTP response.

## 13. Apache HttpClient, OkHttp, Netty, and Reactor: Mapping by Meaning

**Do not copy timeout property names across client libraries.** The table below summarizes **common concepts**; always verify the configuration of the **running version** during execution.

| Client | Typical timeout stages | What to distinguish |
| --- | --- | --- |
| **Apache HttpClient 4.x** | Connection request/lease, connect, socket/read timeout | `connectionRequestTimeout` ≠ TCP `connectTimeout`; exception package `org.apache.http...` |
| **Apache HttpClient 5.x** | Pool lease, connection config connect/socket, request config response timeout | Property names/types differ from 4.x; `org.apache.hc...` |
| **OkHttp** | `connectTimeout`, `readTimeout`, `writeTimeout`, `callTimeout` | `callTimeout` approximates overall call budget; pool reuse skips new TCP connect |
| **Netty** | `CONNECT_TIMEOUT_MILLIS`, `ReadTimeoutHandler`, `WriteTimeoutHandler` | Asynchronous channels; handler timeouts have event-loop/inactivity semantics |
| **Reactor Netty** | Connect timeout, `responseTimeout`, pool acquisition timeout | `responseTimeout` does not inherently cover DNS, pool lease, and total request |
| **gRPC Java** | RPC deadline, keepalive, connect/backoff, `UNAVAILABLE`/`DEADLINE_EXCEEDED` | gRPC Status can wrap `ConnectException`/RST in its cause |
| **JDBC/HikariCP** | JDBC `connectTimeout`/`socketTimeout`, pool `connectionTimeout` | Hikari `connectionTimeout` is typically **waiting for a pooled DB connection**, not TCP connect |

### 13.1. HikariCP "Connection Timeout" Is Not Java TCP Connect Timeout

~~~text
com.zaxxer.hikari.pool.HikariPool:
  Connection is not available, request timed out after 30000ms.

Possible phase:
  Application waited 30 seconds for a connection from Hikari pool.

Not yet proved:
  New TCP SYN to database was sent.
  Database port refused connection.
  Database DNS was slow.
~~~

Causes can include connection leaks, small pool size, slow DB queries, transactions holding connections too long, or slow DB connectivity when the pool tries to create new connections. Gather `active/idle/pending/max` metrics, driver causes, and DB/network telemetry; never blindly raise TCP connect timeout to cure pool exhaustion.

### 13.2. Reactor/gRPC Wrappers Mask the Root Cause

~~~text
io.grpc.StatusRuntimeException: UNAVAILABLE: io exception
Caused by: io.netty.channel.AbstractChannel$AnnotatedConnectException:
  Connection refused: /10.10.1.20:8443

OR

reactor.core.Exceptions$ReactiveException: ...
Caused by: io.netty.channel.ConnectTimeoutException: connection timed out
~~~

Inspect **cause**, `remote Address`, source identity, retry count, and network events; do not attribute `UNAVAILABLE` to DNS or Java `SocketTimeoutException` without evidence. With reactive streams, subscriber cancellation/deadlines can close sockets and trigger resets at the peer.

## 14. DNS Inside the JVM and Its Relationship to `ConnectException`

Java can cache `InetAddress` results (A/AAAA and negative answers) according to **JVM/runtime security configuration** and the OS/network stack. Relevant security properties include `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl`; **defaults, overrides, and configuration paths vary by JDK/vendor/version**. Do not assume one universal TTL across all JVMs, and do not treat `-Dnetworkaddress.cache.ttl=0` as a "standard fix"—it is not a standard system property guaranteed to match the Java security property across JDKs.

### 14.1. Scenario: One Dead IP Among Multiple DNS Answers

~~~text
payments.internal.example:
  A 10.10.1.20 — healthy
  A 10.10.1.21 — no listener TCP/8443

Client A picks 10.10.1.20:
  TCP connect PASS → HTTP success

Client B picks/caches 10.10.1.21:
  TCP connect REFUSED → ConnectException

Operator runs nslookup 5 minutes later:
  only sees 10.10.1.20 due to DNS rollout/different TTL.
~~~

This could be a **DNS pool/backend mismatch**, but you need the **chosen IP at the time of exception** and DNS answers/caches from the exact JVM/Pod. Do not use a post-incident `nslookup` as proof that "the JVM also used that IP".

### 14.2. Inconsistent IPv4/IPv6 and Happy Eyeballs

- `InetAddress.getAllByName` can return A and AAAA ordered by OS/JVM preferences; the client library decides how to try each address.
- Some HTTP clients use fallback/happy-eyeballs strategies, whereas a single `Socket.connect` attempts **one endpoint address**; behavior differs by JDK/library.
- The outcome can be an IPv6 connect timeout followed by IPv4 success, inflating total elapsed time while HTTP still returns 200.
- When only the IPv6 route is broken, deleting AAAA records or disabling IPv6 in production is not a diagnostic procedure; check IPv6 routes, security groups, and address selection.

### 14.3. Distinguishing JVM DNS Cache from OS DNS

~~~bash
# Linux host/container with available tools:
cat /etc/resolv.conf
getent ahosts payments.internal.example
dig payments.internal.example A
dig payments.internal.example AAAA
~~~

`getent`/`dig` measure OS/libc/DNS behavior **when the command runs**; the JVM may have cached something else. To determine the client's actual IP, prioritize connection-establishment/client-transport logs (redacted) and packet flows. Do not restart production JVMs just to "clear cache" without change approval.

## 15. Proxy and Service Mesh: The IP the Client Connects To May Not Be the Origin

~~~mermaid
flowchart LR
  J["Java app"] --> P{"HTTP_PROXY / PAC / mesh?"}
  P -->|"Direct"| O["Origin server<br/>payments:8443"]
  P -->|"HTTP CONNECT"| Q["Forward proxy<br/>proxy.corp:3128"]
  Q --> O
  P -->|"Sidecar/mesh"| M["Local/mesh proxy<br/>Envoy"]
  M --> O
~~~

A `ConnectException: Connection refused` can occur when Java **connects to a proxy** (not the payments origin); the proxy can also return `HTTP 502/503/504` or reset the **client-facing socket** due to an upstream failure. With a service mesh, a sidecar may return `503 no healthy upstream` even when the Kubernetes Service has Ready endpoints if the proxy cluster/subset is empty; that is an HTTP response after the client connected to the proxy.

### 15.1. Reading Proxy Settings Safely

- JDK has `ProxySelector`, Java system properties like `https.proxyHost`/`https.proxyPort`, or app-specific proxy config; do not assume all libraries automatically read `HTTPS_PROXY` like `curl`.
- OkHttp/Apache/Netty/gRPC may have their own proxy configs or route managers.
- `NO_PROXY`/nonProxyHosts obey library-specific semantics, with no guarantee of identical wildcard/suffix matching.
- Service mesh outbound interception can change the actual TCP peer/route; a Pod may contain a sidecar container, waypoint, or egress gateway depending on mesh mode.

**Never paste full environment variables or `jcmd VM.system_properties` into shared tickets**: proxy URLs/Java properties can contain credentials, tokens, or sensitive service endpoints. Record **proxy enabled? host/port? bypass matched?** according to redaction policies.

### 15.2. Client-Side TCP Failure Does Not Identify the Failing Hop

| Hop | On failure | Evidence |
| --- | --- | --- |
| JVM → forward proxy | `ConnectException` or connect timeout | Socket peer IP is the proxy, proxy listener/security |
| Proxy → origin | Proxy HTTP 502/503/504 or client connection reset | Proxy upstream logs, origin TCP capture |
| JVM → sidecar outbound | Local TCP succeeds, upstream still fails | Sidecar/mesh route, cluster, policy verdict |
| Load balancer → backend | LB emits RST/503 when backend is stale/unhealthy | Target group health, LB logs, backend listener |

## 16. TLS: Handshake Failure, TLS Alert, and TCP RST Are Three Different Things

When the URL uses HTTPS:

~~~text
DNS → TCP connect → TLS ClientHello/ServerHello/certificate
    → TLS authentication/ALPN → HTTP request → HTTP response
~~~

- `SSLHandshakeException: PKIX path building failed`: certificate chain/trust validation, not TCP connect refused.
- `SSLHandshakeException: No subject alternative DNS name matching ...`: URL hostname/SNI/certificate identity mismatch.
- `SSLHandshakeException: Received fatal alert: handshake_failure`: check TLS version/cipher/SNI/client cert/server policy; the alert may be sent by the other side.
- `SSLException: Connection reset` **during TLS handshake**: transport was reset, possibly due to proxy policy, server abort, mTLS expectation, firewall, or route; need TLS/proxy logs and packet timing.
- A TLS alert **is not identical** to a TCP RST: an alert is a TLS-protocol message (encrypted in many TLS versions), whereas RST is a TCP transport flag.

### 16.1. Checking TLS from the Exact Source, Preserving SNI

~~~bash
# Run only against authorized HTTPS endpoints; do not print secrets.
openssl s_client \
  -connect payments.internal.example:8443 \
  -servername payments.internal.example \
  -verify_hostname payments.internal.example \
  -brief

# Bounded HTTP/TLS check; no -k/--insecure.
curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'remote=%{remote_ip} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s status=%{http_code}\n' \
  https://payments.internal.example:8443/health
~~~

`openssl s_client` flags vary by version, and `-verify_hostname` may be unsupported on very old builds; verify chain/certificate results against the trust store. `curl` may use proxy env/`NO_PROXY`, and `remote_ip` may be the **proxy IP**; document the actual route. An HTTP 401/403 from a protected health endpoint may prove the TLS/HTTP responder works, but **is not a health check pass**.

## 17. Connection Pooling, Idle Timeouts, and Stale Sockets

In production, most HTTP/JDBC traffic uses **connection pooling**. Timeouts across client, proxy, LB, firewall/NAT, and backend often differ:

~~~text
Java pool keeps HTTP/1.1 idle connection:      120 s
Load balancer idle timeout (example):           60 s
Firewall/NAT idle flow state (example):         75 s

T=0: request succeeds, socket goes idle in pool.
T=65s: LB closed or forgot connection state.
T=70s: Java pool reuses socket it believes is healthy.
       Read gets EOF/RST or write gets Broken pipe.
~~~

These numbers are **hypothetical**, not defaults for any product. A `SocketException: Connection reset` occurring **only on the first request after an idle period**, while retrying on a new TCP connection succeeds, suggests **keep-alive / idle timeout mismatch or pool validation**, though logs/captures are still needed to confirm rather than assuming root cause.

### 17.1. Realistic Hypotheses

- Backend/LB closed idle connection with FIN, client pool did not notice and reused it: can surface as EOF.
- LB/firewall reset idle connection with RST: client sees Connection reset.
- HTTP/2 proxy sent GOAWAY/stream reset: library may wrap as protocol exception, **not TCP RST**.
- JVM kept the socket while backend DNS changed: **pooled socket** keeps hitting old IP until closed.
- NAT mapping expired; subsequent traffic is dropped/reset by the device.
- Server rolling restart/termination failed to drain connections properly; in-flight/idle requests during rollout get reset.

### 17.2. Actions Once Cause Is Proven

1. Align **pool idle TTL/keepalive/max lifetime** with LB/NAT idle state by design; prefer client timeout shorter than the time proxy/LB proactively closes to avoid stale sockets.
2. Configure **connection validation/reuse strategies**, bounded retries with jitter, and verification metrics.
3. Enable **graceful drain/termination** for server and LB rollouts where appropriate.
4. For write operations like `POST /charge`, require **idempotency keys** and verify server state before retrying.
5. Monitor retry volume, p95/p99, duplicate business side effects, and error rate by idle duration; do not raise max connections indefinitely.

**Never "fix" by forcing `Connection: close` across all production traffic** without evaluating throughput, TLS CPU, socket `TIME_WAIT`, and backend load; doing so can turn sporadic errors into a capacity outage.

## 18. Distinguishing Server Timeout, Proxy Timeout, and JVM Timeout

~~~mermaid
flowchart LR
  C["Java client<br/>readTimeout=3s"] --> P["API gateway/proxy<br/>upstreamTimeout=2s"]
  P --> S["Backend service<br/>DB response=5s"]
  P -->|"May return HTTP 504 at 2s"| C
  C -. "If proxy sends nothing before 3s<br/>Java read timeout" .-> C
~~~

If the proxy returns HTTP 504 **before 3s**, the Java client **receives an HTTP response** (status 504); it does not necessarily throw `SocketTimeoutException`. If the proxy sends nothing within 3s, Java can **read time out**. If the proxy resets TCP, Java sees **Connection reset**. **The same slow upstream DB** can produce **three different symptoms** depending on timeout boundaries and proxy behavior.

### 18.1. Event Comparison Table

| Client sees | Provable phase | Server/proxy to correlate |
| --- | --- | --- |
| `SocketTimeoutException: Read timed out` | Expected bytes did not arrive on time | Did server receive request? Respond? Proxy buffering? |
| HTTP `504 Gateway Timeout` | HTTP response reached the client | Proxy timeout/retry, upstream latency |
| HTTP `503 Service Unavailable` | HTTP responder rejected/had no upstream | LB/mesh health, backend, rate limit/policy |
| `Connection reset` | Socket aborted at transport/IO | Who emitted RST? When? Idle vs active? |
| `SSLHandshakeException` | TLS negotiation/verification incomplete | SNI/cert/CA/mTLS/TLS alert |
| `ConnectException: refused` | TCP connect not established | Listener/port, firewall reject, LB target |

### 18.2. Do Not Tune Timeouts Until You Know Where the Deadline Lives

For example, increasing client `readTimeout` from 3 seconds to 30 seconds makes user requests hang longer without **fixing** a proxy with a 2-second upstream timeout or an unlistening server port. Timeout tuning is only appropriate after establishing **SLO, root cause, queue limits, retry budget, and resource impact**.

## 19. Java Mini-Lab: Reproducing Refused, Read Timeout, and Reset on Localhost

This lab runs **strictly on `127.0.0.1`**, requiring no Internet, Docker, admin privileges, or real backend. It illustrates **the phase where Java receives the exception**, without simulating TLS, HTTP, proxies, or cloud failures. Run via Java 11+ source-file mode or compile with `javac`.

### 19.1. Single File `SocketFailureLab.java`

~~~java
import java.io.IOException;
import java.net.ConnectException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketException;
import java.net.SocketTimeoutException;

public class SocketFailureLab {
    private static final String HOST = "127.0.0.1";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println(
                "Usage: java SocketFailureLab.java refused|read-timeout|reset");
            return;
        }
        switch (args[0]) {
            case "refused":      refused();     break;
            case "read-timeout": readTimeout(); break;
            case "reset":        reset();       break;
            default: System.err.println("Unknown mode: " + args[0]);
        }
    }

    private static InetAddress loopback() throws Exception {
        return InetAddress.getByName(HOST);
    }

    private static void refused() throws Exception {
        int port;
        // Bind dynamic port then close listener before attempting connect.
        try (ServerSocket temporary = new ServerSocket(0, 1, loopback())) {
            port = temporary.getLocalPort();
        }
        try (Socket client = new Socket()) {
            client.connect(new InetSocketAddress(loopback(), port), 400);
            System.out.println("Unexpected connection: another listener?");
        } catch (ConnectException e) {
            System.out.println("EXPECTED connect error: " + e);
        } catch (SocketTimeoutException e) {
            System.out.println("Connect timeout instead: " + e);
        }
    }

    private static void readTimeout() throws Exception {
        try (ServerSocket listener = new ServerSocket(0, 5, loopback())) {
            Thread server = new Thread(() -> {
                try (Socket accepted = listener.accept()) {
                    // TCP established, send no response bytes for 1200 ms.
                    Thread.sleep(1200);
                } catch (Exception e) {
                    System.err.println("Lab server: " + e);
                }
            }, "lab-read-timeout");
            server.start();

            try (Socket client = new Socket()) {
                client.connect(
                    new InetSocketAddress(loopback(), listener.getLocalPort()),
                    500);
                System.out.println("TCP CONNECTED");
                client.setSoTimeout(200);
                try {
                    int result = client.getInputStream().read();
                    System.out.println("read() returned: " + result);
                } catch (SocketTimeoutException e) {
                    System.out.println("EXPECTED read timeout: " + e);
                }
            }
            server.join();
        }
    }

    private static void reset() throws Exception {
        try (ServerSocket listener = new ServerSocket(0, 5, loopback())) {
            Thread server = new Thread(() -> {
                try (Socket accepted = listener.accept()) {
                    // Abortive close: typically emits TCP RST.
                    accepted.setSoLinger(true, 0);
                } catch (IOException e) {
                    System.err.println("Lab server: " + e);
                }
            }, "lab-reset");
            server.start();

            try (Socket client = new Socket()) {
                client.connect(
                    new InetSocketAddress(loopback(), listener.getLocalPort()),
                    500);
                client.setSoTimeout(700);
                try {
                    int result = client.getInputStream().read();
                    System.out.println("read() returned: " + result);
                } catch (SocketException e) {
                    System.out.println("Likely TCP reset: " + e);
                } catch (SocketTimeoutException e) {
                    System.out.println("Timing variation: " + e);
                }
            }
            server.join();
        }
    }
}
~~~

### 19.2. Running and Interpreting

~~~bash
# Java 11+ source-file mode:
java SocketFailureLab.java refused
java SocketFailureLab.java read-timeout
java SocketFailureLab.java reset

# Or compile and run:
javac SocketFailureLab.java
java SocketFailureLab read-timeout
~~~

| Mode | Typical outcome | Accurate conclusion |
| --- | --- | --- |
| `refused` | `ConnectException: Connection refused` | TCP connect to port with no listener, **not connected** |
| `read-timeout` | `TCP CONNECTED` then `SocketTimeoutException: Read timed out` | Connection established; client waited >200 ms for bytes |
| `reset` | `SocketException: Connection reset` | Server side aborted TCP; error surfaced on read, OS-dependent |

**Limitations:** `refused` mode has a tiny race if another process binds the ephemeral port. `reset` mode may surface different EOF/timeout/`SocketException` behaviors due to scheduling, buffering, and OS TCP implementations; **no absolute guarantee of exact error string**. `read-timeout` mode holds the server idle for 1200 ms before closing while the client sets `SO_TIMEOUT` to 200 ms; this is a **read timeout**, not a connect timeout. Never use `setSoLinger(true, 0)` to force RSTs in production.

### 19.3. Observing Loopback If Authorized

~~~bash
# Linux lab: limit snaplen and packet count.
sudo tcpdump -i lo -nn -tttt -s 96 -c 80 \
  'host 127.0.0.1 and tcp'
~~~

`refused` normally shows SYN → RST/ACK; `read-timeout` shows SYN/SYN-ACK/ACK and silence (no payload), then FIN on close; `reset` usually shows RST from the listener side. **No need to capture TLS/HTTP payloads** for this lab's goal.

## 20. Linux: DNS, Routes, Listeners, and Socket State

### 20.1. From the Client JVM Side

~~~bash
# On the exact source host/container, read-only, if tools exist.
getent ahosts payments.internal.example
dig payments.internal.example A
dig payments.internal.example AAAA
ip -br address
ip -4 route get 10.10.1.20
ip -6 route

# Bounded TCP probe when authorized: does not check TLS/HTTP.
nc -vz -w 3 10.10.1.20 8443

# Socket states/metrics at measurement time:
ss -tanp
ss -tin
~~~

`getent` and `dig` can return **new IPs at command time** while the JVM still caches an old IP. Do not use post-incident query results as proof Java connected to that IP. `nc`/`dig` are absent from many distroless images; do not install packages into production containers or launch privileged debug Pods without authorization.

### 20.2. Checking Listeners on the Server

~~~bash
# On backend server with read permissions:
ss -ltnp

# Binding cases:
# 127.0.0.1:8443  IPv4 loopback only
# 0.0.0.0:8443    IPv4 wildcard
# [::1]:8443      IPv6 loopback only
# [::]:8443       IPv6 wildcard; dual-stack depends on OS/socket config
~~~

If the process binds only `127.0.0.1:8443`, clients on other machines calling `10.10.1.20:8443` will receive `Connection refused`. This is a **bind/listener error**, not necessarily a cloud firewall. `ss -ltnp` reflects state **at measurement time** and does not prove the listener existed at the failing second earlier; inspect server startup/restart/health logs.

### 20.3. TCP States and Kernel Metrics

~~~bash
ss -tan
ss -ti
ip -s link
~~~

| State / field | May suggest | Cannot conclude yet |
| --- | --- | --- |
| Prolonged `SYN-SENT` | TCP connect incomplete, packet/return path | Backend app stopped without a capture |
| `ESTAB` | TCP established | TLS/HTTP/app succeeded |
| Many `CLOSE-WAIT` | Peer sent FIN, local app has not closed | Peer emitted TCP RST |
| Many `TIME-WAIT` | High active-close/short-lived TCP rate | Automatically a leak or SYN flood |
| Rising `retrans`/`rto` | Congestion/loss/route/PMTU possible | Exact hop at fault |
| High `Send-Q/Recv-Q` | Backpressure or slow app read/write | DB is the primary cause |

Do not tune production sysctl retries, socket buffers, or conntrack merely because `ss` shows retransmissions.

## 21. Windows: Inspecting DNS and TCP from the Exact JVM Host

~~~powershell
# Read-only on the authorized source Windows host:
Resolve-DnsName -Name payments.internal.example -Type A
Resolve-DnsName -Name payments.internal.example -Type AAAA
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4

# TCP test for hostname and IP; does not test TLS/HTTP:
Test-NetConnection -ComputerName payments.internal.example -Port 8443 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.10.1.20 -Port 8443 -InformationLevel Detailed

# Inspect sockets and process IDs:
Get-NetTCPConnection |
  Where-Object { $_.RemotePort -eq 8443 } |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess
~~~

`Test-NetConnection` opens **its own** test connection and does not use JVM DNS cache/Java proxy/SSL truststore/HTTP pool; it is simply one TCP data point from the same host. Windows packet capture via `pktmon`/`netsh trace` requires a session, permissions, and creates an ETL file—**it is not a zero-impact read step**. If capture is not approved, rely on existing flow/server logs.

## 22. Kubernetes: Do Not Substitute Node Tests for Pod JVMs

A Java process inside a Pod can simultaneously traverse Kubernetes Service translation, CNI/NetworkPolicy, service mesh, and backend app:

~~~mermaid
flowchart LR
  JVM["JVM in source Pod"] --> NET["Pod netns / veth"]
  NET --> POL["CNI egress + NetworkPolicy"]
  POL --> SVC["Service VIP / EndpointSlice"]
  SVC --> MESH["Proxy/mesh if present"]
  MESH --> DEST["Backend Pod listener"]
~~~

This diagram is **logical** and does not depict an immutable order of netfilter/eBPF, Service DNAT, or sidecar interception. When capturing packets, know where CNI enforces policy and whether NAT occurs **before/after the capture point**.

### 22.1. Collecting Read-Only Metadata

~~~bash
kubectl config current-context

# Source/destination Pods, IPs, nodes, labels:
kubectl get pods -n checkout -o wide --show-labels
kubectl get pods -n payments -o wide --show-labels

# Service port/targetPort and backend endpoints:
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o yaml

# All Kubernetes NetworkPolicies at both ends:
kubectl get networkpolicy -n checkout -o yaml
kubectl get networkpolicy -n payments -o yaml
~~~

Inspect both **source egress** and **destination ingress** by Pod/namespace selectors, TCP/backend targetPort, and CNI policy support. Standard Kubernetes NetworkPolicy typically **drops packets**, rather than generating HTTP 403 directly; a mesh/proxy may return 503 when an upstream cluster has no backends. A Service with no endpoints can surface as reset/timeout/reject depending on implementation; do not assume a fixed exception class.

### 22.2. Testing the Exact Failing Pod When Authorized

~~~bash
# Replace Pod and container with verified values.
kubectl exec -n checkout pod/checkout-api-1 -c app -- \
  getent ahosts payments.payments.svc.cluster.local

kubectl exec -n checkout pod/checkout-api-1 -c app -- \
  nc -vz -w 3 payments.payments.svc.cluster.local 8443
~~~

`kubectl exec` is valid only when the image **already includes the tools** and the operator has authorization. Never launch privileged debug containers in production. When diagnosing a specific Pod/node, pick the **exact source Pod** logged in the exception, not an arbitrary deployment replica.

### 22.3. Service VIP and Pod IP Are Not the Same Test

| Test | Result | What to check |
| --- | --- | --- |
| TCP to backend Pod IP:8443 PASS | Direct listener reachable | Does not prove Service translation/mesh route |
| TCP to Service VIP:443 FAIL | Service port/path segment differs | `port` vs `targetPort`, EndpointSlice, NAT/CNI/policy |
| DNS Service name returns ClusterIP | Service name resolves | Does not prove backend Ready |
| HTTP Service returns 503 | An HTTP responder is failing | Gateway/mesh health, backend/proxy |
| Only one source Pod fails | Possible source policy/node/sidecar/pool issue | Compare Pod identity, node, chosen IP, logs |

To compare HTTPS directly to a backend against the Service, preserve the **correct Host/SNI** and pick the real backend targetPort; otherwise, a TLS certificate failure could be mistaken for a network outage.

## 23. Packet Capture: Turning Exceptions into TCP Evidence

### 23.1. Bounded Capture at Authorized Interfaces/Hops

~~~bash
# Linux illustration; replace interface, remote IP, and actual port.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 150 \
  'host 10.10.1.20 and tcp port 8443'

# Only when comparing DNS and TCP:
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 100 \
  '(tcp port 8443 or udp port 53 or tcp port 53)'
~~~

On Kubernetes overlays, capturing on the node's physical `eth0` may show **outer VXLAN/Geneve** rather than inner Pod IPs. `-i any` can duplicate packets; eBPF drops before the capture hook can hide packets. TSO/GSO/GRO offloads can alter packet sizes/checksums compared to the wire. **Never disable production offloads** merely to tidy Wireshark output.

### 23.2. Three Sample Traces

~~~text
CASE A — REFUSED:
10:00:00.001  10.10.2.30:52340 → 10.10.1.20:8443  SYN
10:00:00.002  10.10.1.20:8443 → 10.10.2.30:52340  RST,ACK
Java: ConnectException: Connection refused.

CASE B — TCP CONNECT TIMEOUT:
10:01:00.001  10.10.2.30:52341 → 10.10.1.20:8443  SYN
10:01:01.001  10.10.2.30:52341 → 10.10.1.20:8443  SYN retrans
10:01:03.001  10.10.2.30:52341 → 10.10.1.20:8443  SYN retrans
Java: connect timed out (class varies by API/OS).

CASE C — ESTABLISHED THEN RESET:
10:02:00.001  10.10.2.30:52342 → 10.10.1.20:8443  SYN
10:02:00.003  10.10.1.20:8443 → 10.10.2.30:52342  SYN,ACK
10:02:00.004  10.10.2.30:52342 → 10.10.1.20:8443  ACK
10:02:00.010  10.10.2.30:52342 → 10.10.1.20:8443  request bytes
10:02:00.020  10.10.1.20:8443 → 10.10.2.30:52342  RST
Java: SocketException: Connection reset.
~~~

These are **illustrative traces**, not actual measurements. An RST packet observed on the client side **does not prove the backend app emitted the RST**; NAT, proxies, LBs, or firewalls can send it. Record RST direction, **pre/post-NAT** tuples, seq/ack if authorized, timestamps, and capture points. If the client **read-timed out first** and then closed/aborted the socket, a **client→server** RST can be a **consequence of the timeout**, not its cause.

### 23.3. Wireshark Display Filters

~~~text
# TCP SYN opening connection:
tcp.flags.syn == 1 && tcp.flags.ack == 0

# TCP RST:
tcp.flags.reset == 1

# RST on TCP port 8443:
tcp.port == 8443 && tcp.flags.reset == 1

# Wireshark retransmission heuristic:
tcp.analysis.retransmission

# DNS:
dns
~~~

Follow by `tcp.stream` and TCP 5-tuple. Wireshark may flag retransmissions due to missing capture packets or reordering; **do not rely on a single heuristic label as proof of network packet loss**.

### 23.4. Comparing Both Ends When Possible

| Client capture | Server/proxy evidence | Priority hypothesis |
| --- | --- | --- |
| SYN retrans, no SYN/ACK | Server sees no SYN | Route/SG/CNI/VPN/drop before destination |
| SYN retrans, no SYN/ACK | Server receives SYN and sends SYN/ACK | Return path/NAT/ACL or capture point |
| SYN → RST/ACK | No listener | Closed port/firewall reject |
| Established → RST | Server app logs abort/rollout | Server termination/close semantics |
| Established → RST | Proxy logs idle timeout/upstream failure | LB/proxy/pool reuse |
| Established, read timeout | Server processes request slowly | Server queue/DB/GC/lock, response deadline |
| Established, read timeout | Server already sent response | Return path or proxy buffering, check capture |

Correlate **request ID**, retry attempt, TCP tuple, NAT mapping, UTC time, and exact gateway/proxy/backend logs. Packet captures alone cannot verify TLS certificates, HTTP authorization, or DB latency.

## 24. Observing the JVM: Threads, Pools, GC, and Application Timing

When Java gets a read timeout, "network error" is only **one hypothesis**. The server may be queuing requests due to a full thread pool, DB pool waits, GC pauses, lock contention, or slow downstreams; the client may also lack threads to read the response. Combine **application metrics and JVM telemetry** with TCP timing.

### 24.1. Key Metrics to Collect

| Area | Metrics / observations | Why it matters |
| --- | --- | --- |
| Java client HTTP pool | active/idle/pending, max connections, keepalive age | Pending leases and stale sockets can mask connect/read causes |
| Java server thread pool | active threads, queue length, rejected tasks | TCP may be established while HTTP sits unprocessed |
| Netty/Reactor event loop | Event-loop delay, blocking calls, pending tasks | I/O events stall despite packets arriving on network |
| JVM GC/CPU | GC pauses, CPU throttling, safepoint time | Delayed response/read callbacks, app stalls |
| DB pool | Active/idle/wait time, leaked connections | Server latency from DB acquisition, not DNS/TCP |
| Proxy/LB | upstream connection errors, idle closes, 502/503/504 | Separates proxy resets/timeouts from backend |
| Kubernetes | restarts, readiness, endpoint changes, rollout | Backend temporarily loses listener/route |
| TCP | SYN retrans, RTT/RTO, RST/FIN direction | Distinguishes transport faults from application behavior |

### 24.2. Java Thread Dumps — Controlled Inspection

~~~bash
# Only with the exact JVM PID, admin privileges, and available JDK tools.
# Thread dumps can contain thread names, stack frames, and sensitive data.
jcmd <JVM_PID> Thread.print
~~~

**Do not run literally with `<JVM_PID>`**; substitute the actual PID. Thread dumps/attach can cause temporary overhead and must follow production diagnostics policy; stack-reading commands **are not guaranteed zero-impact**. When permissions are lacking or the JDK disallows attach, rely on existing metrics/APM.

Look for:

- Client threads waiting on pool acquisition rather than network connect.
- Many threads in `SocketInputStream.read`/`SSLSocketInputRecord.read` (still distinguish TLS vs HTTP).
- Server request threads blocked in DB drivers, locks, or downstream I/O.
- Netty event loops blocked by synchronous code, saturated queues.
- A thread dump captures **one instant** and does not prove state throughout the entire timeout; take multiple safe samples/APM traces when authorized.

### 24.3. Caution With Debug Logs and Flight Recorder

The JDK provides `javax.net.debug` for TLS and Java Flight Recorder (JFR) for runtime events; while useful, **enabling debug logging/JFR recordings alters live observability behavior**, adding overhead and potentially printing certificate details, hostnames, or headers. Never unilaterally enable `-Djavax.net.debug=all` or `jcmd JFR.start` in production; collect only after approval with bounded scope, duration, retention, and redaction.

**Specifically avoid** broadly sharing `jcmd VM.system_properties` or environment dumps, as they can contain passwords/connection strings, tokens, and internal URLs. Collect predefined metrics and redact.

### 24.4. Ephemeral Port Exhaustion and File Descriptor Leaks

Large volumes of short-lived TCP connects can create abundant `TIME-WAIT` sockets, exhausting ephemeral ports, FDs, or NAT state. This can cause `BindException: Cannot assign requested address`, `SocketException: Too many open files`, connection delays, or source-specific failures—**not necessarily `ConnectException` refused from the backend**. Check client socket counts, connection pool stats, OS limits, and NAT/conntrack telemetry. **Do not blindly widen ephemeral port ranges/sysctls** before checking for connection leaks or pooling design issues.

## 25. Ten Diagnostic Scenarios from Java Errors

### Scenario A — `ConnectException: Connection refused` After Rollout

**Symptom:** After a deploy, every request from checkout to the new payments Pod fails fast with `Connection refused`; the old Pod works.

**Evidence:** DNS/Service resolve accurately, EndpointSlice lists the new Pod on port 8443; `ss -ltnp` inside the new Pod listens only on `127.0.0.1:8443`, not bound to Pod IP. Client capture shows SYN → RST/ACK; Java stack is at `connect0`.

**Conclusion:** **Misconfigured backend listener bind** is the fitting cause, not read timeout. Propose adjusting the bind address per approved deployment policy, verifying HTTPS and readiness on the Pod IP—do not open subnet-wide firewalls.

### Scenario B — `Connect timed out` Only Over VPN/Hybrid Route

**Symptom:** Java `Socket.connect(timeout=2000)` to `10.80.12.45:443` takes ~2 seconds and throws `SocketTimeoutException: Connect timed out`; private DNS A record is accurate.

**Evidence:** Route lookup for the remote IP picks local Wi-Fi/lacks tunnel prefix `10.80.0.0/16`; client capture shows SYN retrans without SYN/ACK; server in DC sees no SYN.

**Conclusion:** **Missing route/tunnel policy** or source-path ACL, not slow HTTP server processing. Bring the proper prefix/route into change review with the network team; do not increase read timeout.

### Scenario C — `Read timed out` Due to Backend Waiting on DB

**Symptom:** TCP/TLS succeeds; Java HTTP client hits a 3-second read timeout calling `GET /orders`. Matching request ID exists at the backend.

**Evidence:** Server access log receives the request at 10:00:00.100, DB pool wait takes 2.5s and query 2.0s, server begins sending HTTP 200 at 10:00:04.600. Client times out at 10:00:03.100; packet capture shows TCP established with no response payload before the deadline.

**Conclusion:** **Backend latency/DB pool contention** exceeded client read budget; there is no evidence of DNS or TCP connect failure. Address capacity/queue/DB queries and align deadline with SLO where appropriate, instead of just increasing timeouts.

### Scenario D — Reset on First Request After 60 Seconds Idle

**Symptom:** First request after one minute idle reports `SocketException: Connection reset`; immediate retry on a fresh socket succeeds.

**Evidence:** Java pool holds idle sockets for 120s; LB idle-closes at ~60s by policy; trace shows client reusing an old TCP tuple and receiving RST, matching LB close reason logs. Active traffic on fresh sockets has no errors.

**Conclusion:** **Stale connection reuse/idle timeout mismatch** fits strongly. After approval, align pool max idle lifetime/validation with the LB, verify post-idle requests and retry budgets; do not disable pooling system-wide.

### Scenario E — TLS Error Because Client Did Not Send mTLS

**Symptom:** TCP probe `nc` to 8443 passes, yet Java HTTPS throws `SSLHandshakeException` or `SSLException: Connection reset` during TLS handshake.

**Evidence:** Server/proxy requires mutual TLS client certificate; Java client lacks keystore/certificate or sends wrong SNI. Proxy TLS log records handshake rejection; capture shows TCP established followed by TLS alert or RST.

**Conclusion:** **TLS identity/handshake mismatch**, not `ConnectException` or broken IP routing. Verify truststore, client cert, hostname/SNI, and policy; do not disable hostname verification or downgrade mTLS to plaintext.

### Scenario F — One A/AAAA Target Fails While Some Clients Succeed

**Symptom:** 30% of Java connects are refused or time out, while the rest succeed. `payments.internal.example` returns multiple IPs amid a DNS rollout.

**Evidence:** Client logs/connection metrics show failures when selecting `10.10.1.21` and healthy calls when selecting `10.10.1.20`; JVM DNS caches and resolver answers vary by timestamp; Pod/backend `.21` lacks a listener or has unreachable IPv6.

**Conclusion:** **DNS pool/backend health mismatch or IP-family routing**; compare Pod/EndpointSlice/DNS records and actual chosen IP rather than blaming all clients' timeout settings.

### Scenario G — `HttpConnectTimeoutException` vs `HttpTimeoutException`

**Symptom:** JDK `HttpClient` logs `HttpConnectTimeoutException` when connecting to a degraded AZ; another request using a pooled connection logs `HttpTimeoutException` when the response is slow.

**Evidence:** New connection attempt SYNs receive no SYN/ACK within connect budget; in the other flow, the reused connection is already TCP-established and server processing exceeds the overall request timeout.

**Conclusion:** Same Java library, **two distinct failing phases**: fresh connect vs request/response deadline. Instrument connection reused/new and actual remote IP; do not tune a single timeout parameter to address both.

### Scenario H — HikariPool Connection Wait Expiration

**Symptom:** `SQLTransientConnectionException: HikariPool - Connection is not available, request timed out after 30000ms`.

**Evidence:** Pool max=20, active=20, pending climbing; DB driver initiated no new TCP connects during the window; server thread dumps show transactions holding connections long.

**Conclusion:** **Pool acquisition timeout** likely from app/DB capacity or connection leaks; does not prove `java.net.ConnectException`. Optimize ownership/transaction duration and inspect metrics before raising max pool.

### Scenario I — HTTP 504 from Gateway Logged as "Socket Timeout"

**Symptom:** Application logs `Payment upstream timeout`, yet root trace shows Java received `HttpResponse.statusCode() == 504` with no `SocketTimeoutException`.

**Evidence:** Gateway access log records upstream timeout at 2s and returns HTTP 504; client receives headers at 2.1s, well before Java's 5s read deadline. Backend also exhibits slow DB queries.

**Conclusion:** **Gateway timeout/HTTP response**, not TCP client connect/read timeout. Investigate gateway upstream deadline and backend latency; do not alter client `connectTimeout`.

### Scenario J — Server Sees RST Because Client Aborted After Timeout

**Symptom:** Server logs report "Connection reset by peer"; the backend team suspects the network blocked traffic and emitted RST.

**Evidence:** Client JVM read-timed out after 3s and closed the socket; server capture shows **RST from client IP** right after the timeout mark while the server was preparing the response at 5s. Client logs record `SocketTimeoutException` **before** the server error.

**Conclusion:** The reset at the server is a **consequence of client cancellation**, while the primary anomaly is client/app latency vs deadline. Correlate clocks and request IDs before blaming the network for RSTs.

### 25.1. Summary Table of Causes and Actions

| Case | Java/HTTP symptom | Discriminating evidence | Layer to address |
| --- | --- | --- | --- |
| A | ConnectException refused | SYN→RST, listener bound to loopback | Backend listener |
| B | Connect timeout | SYN retrans, route skips VPN | IP route/ACL |
| C | Read timeout | TCP/TLS OK, slow DB pool | Backend/DB latency |
| D | Connection reset after idle | Reused stale socket, LB idle close | Pool/LB config |
| E | SSLHandshakeException/reset | TLS cert/mTLS/SNI reject | TLS policy |
| F | Intermittent refused/timeout | Different chosen IPs, one dead endpoint | DNS/endpoint health |
| G | HttpConnectTimeout vs HttpTimeout | New vs pooled connection | HTTP client timeout semantics |
| H | Hikari acquisition timeout | Pending pool, no new TCP attempts | DB connection pool |
| I | HTTP 504 | Gateway sent HTTP response | Gateway/upstream |
| J | Server sees reset | Client read timeout then abort | Client deadline/backend latency |

## 26. Decision Tree: From Java Exception to First Failing Boundary

~~~mermaid
flowchart TD
  A["Java request fails"] --> B["Record request ID, UTC, target actual IP:port, proxy, retries"]
  B --> C{"DNS resolved?"}
  C -->|"UnknownHost/Unresolved"| D["DNS/JVM cache/A-AAAA/resolver/search/proxy"]
  C -->|"Yes"| E{"TCP established?"}
  E -->|"No"| F{"SYN→RST or SYN retrans?"}
  F -->|"SYN→RST"| G["Connect refused: listener, port, firewall REJECT, LB"]
  F -->|"SYN retrans"| H["Connect timeout: route, SG/NACL/CNI/VPN, return path"]
  E -->|"Yes"| I{"TLS handshake completed?"}
  I -->|"No"| J["TLS cert/SNI/CA/mTLS/alert or TCP reset"]
  I -->|"Yes / no TLS"| K{"HTTP response received?"}
  K -->|"Yes 4xx/5xx"| L["Application/proxy/gateway HTTP status and request ID"]
  K -->|"No"| M{"Read timeout, RST, FIN/EOF?"}
  M -->|"Read timeout"| N["Client deadline, server queue/DB, packet return path"]
  M -->|"RST"| O["RST sender, connection pooling, LB idle, abort"]
  M -->|"FIN/EOF"| P["Normal close vs premature protocol EOF"]
  D --> Q["Correlate client/server/proxy metrics and capture"]
  G --> Q
  H --> Q
  J --> Q
  L --> Q
  N --> Q
  O --> Q
  P --> Q
  Q --> R["Fix narrow cause, approval/rollback, positive + negative tests"]
~~~

**Do not start solely from a single exception class.** In many apps, `PaymentRequestException`/`CompletionException`/`ExecutionException` are wrappers, and clients may retry; trace from **root cause, phase, remote tuple, and attempt**. If an HTTP 504 response arrived, the client's network layer may have completed HTTP transport even though the business request failed.

### 26.1. A "Read Log, Ask the Right Question" Table

| First log/exception seen | Priority question | Strong evidence |
| --- | --- | --- |
| `UnknownHostException` | Actual hostname, which DNS view/JVM cache? | DNS query/RCODE, actual name/IPs |
| `ConnectException: refused` | Which endpoint sent RST/is not listening? | SYN→RST, listener/server rollout |
| `SocketTimeoutException: Connect timed out` | Where did SYN/SYN-ACK go? | SYN retrans + route/firewall counters |
| `ConnectException: Connection timed out` | OS/API timeout during TCP connect? | Connect stack frame, SYN retrans, elapsed |
| `SocketTimeoutException: Read timed out` | Was the request sent and received by server? | TCP/TLS established, app/proxy logs |
| `SocketException: Connection reset` | When and in which direction was RST sent? | Two-sided capture + idle/pool/abort logs |
| `EOFException` | Normal FIN close or incomplete response? | FIN vs RST, bytes/frame length |
| `SSLHandshakeException` | SNI/certificate/CA/mTLS/TLS mode? | TLS alerts, proxy/server SSL logs |
| `HttpConnectTimeoutException` | Actual new TCP attempt or proxy connect? | JDK client phase, selected IP, SYNs |
| `HttpTimeoutException` | Which request deadline expired? | Overall request time, pool/retry timing |
| HTTP 504 from proxy | Did proxy send a response or did Java time out? | Response code + gateway upstream timeout log |
| Hikari pool timeout | Pending pool/active connections, any new SYN? | Pool metrics/DB queries, thread dump |

## 27. Exercises in Reading Logs and Packet Traces (28 Questions With Answers)

The scenarios below are **simulated**. Each asks you to classify the **failing phase**, identify the next evidence needed, and pick a safe action—never open firewalls or reset services arbitrarily.

### 27.1. Distinguishing Exception Classes

**Q1.** `ConnectException: Connection refused` appears after 8 ms; client TCP SYN to `10.10.1.20:8443` receives RST/ACK immediately. Can you infer the server processed HTTP?

*Answer:* No. TCP connect **never established**; no valid HTTP request occurred on this connection. Inspect listener/port/bind, host firewall REJECT, LB/mesh gateway RST, and actual reset source.

**Q2.** `SocketTimeoutException: Connect timed out` occurs at `Socket.connect(remote, 2000)` and SYN retransmissions are observed. Should you raise `setSoTimeout`?

*Answer:* No. `setSoTimeout` limits **blocking reads**, whereas the failure is in **TCP connect**. Check routing, return path, SG/NACL/CNI/VPN, and chosen IP.

**Q3.** Can `ConnectException: Connection timed out: connect` occur, or must all connect timeouts be `SocketTimeoutException`?

*Answer:* It can occur depending on OS/JDK/Java API, especially connects without an explicit timeout. Rely on **message/phase/elapsed/SYN** rather than a single class name.

**Q4.** Java socket `connect()` succeeds; `read()` throws `SocketTimeoutException: Read timed out` after 3s. Is it certain the server has not received the request?

*Answer:* Not certain. The request could be queued/processing, waiting in TLS handshake, response packets dropped, or proxy buffering. Check client write/flush and server request ID.

**Q5.** Is `SocketException: Connection reset` a TCP FIN or RST packet?

*Answer:* Usually **TCP RST/abort** on an established socket, though wrappers/OS behavior vary. Orderly FIN close usually produces EOF (`read()==-1`), which can become `EOFException` if framing expects more data.

**Q6.** Java `InputStream.read()` returns `-1` after the server sends FIN. Should you log it as "Connection reset by peer"?

*Answer:* No. `-1` is EOF; check whether the protocol/app expected more bytes. FIN differs from RST.

**Q7.** `SocketException: Broken pipe` appears during a large upload. Is the backend not listening?

*Answer:* No. It typically means **writing to a closed/broken connection**; inspect peer/proxy close, request size, idle timeout, client write behavior, and TCP capture rather than blaming bind/listeners.

**Q8.** Are `UnknownHostException` and `ConnectException` on two different requests in the same phase?

*Answer:* No. `UnknownHostException` relates to **DNS resolution**, while `ConnectException` relates to **TCP connect**. If the client uses remote proxy DNS, determine which side resolves.

**Q9.** `SSLHandshakeException: PKIX path building failed` occurs after SYN/SYN-ACK/ACK. Should you first open TCP/443 further?

*Answer:* No. TCP is already established; inspect certificate trust chain, SNI, URL hostname, truststore, clock, and TLS inspection.

**Q10.** Is JDK 11+ `HttpConnectTimeoutException` a `SocketTimeoutException`?

*Answer:* Not directly the same class; `HttpConnectTimeoutException` is a **subclass of `HttpTimeoutException`** used by the JDK HTTP Client. Both can reflect the same TCP connect timeout phase depending on API.

### 27.2. Timeouts, Pools, and Retries

**Q11.** Does `Socket.setSoTimeout(2000)` cap total HTTP streaming duration at 2s?

*Answer:* Not by default. For blocking sockets, it is normally **per-read wait**; a stream receiving bytes steadily can exceed 2s total. Use an overall deadline in the client/framework.

**Q12.** JDK `HttpClient.Builder.connectTimeout=2s`, yet a request reusing an HTTP/2 connection waits 6s and fails. Is the JDK ignoring configuration?

*Answer:* Not necessarily. A reused connection **needs no new TCP connect**, so connect timeout does not apply like a fresh connect; check request-level timeout, stream state, and proxy/backend.

**Q13.** HikariPool reports "Connection is not available, request timed out after 30000ms". Is that a 30s SYN timeout?

*Answer:* Groundless. Usually it is a **pool lease/acquisition timeout**. Check active/idle/pending metrics, connection leaks, DB query latency, and driver cause.

**Q14.** Client times out after 2s; server finishes `POST /charge` at 3s. Can you safely retry the POST immediately?

*Answer:* Never retry blindly. The server may have **committed** the transaction. Require an idempotency key, check API semantics, and inspect operation/request ID state.

**Q15.** Java pool idle timeout is 120s, LB idle timeout is 60s, and resets happen only on requests after 70s idle. Hypothesis?

*Answer:* **Stale pooled socket/idle mismatch** fits closely; check LB logs, TCP tuple/RST direction, and reuse events. Align keepalive/lifetime/validation via change review.

**Q16.** `connectTimeout=1500ms` yet total elapsed time is 8s with no retries. Why?

*Answer:* DNS resolution can occur **before `Socket.connect`**; pool lease, TLS, write/read, and framework overhead may sit outside the connect budget. Record per-phase timings and library behavior.

**Q17.** Client receives HTTP 504 at 2.1s with `readTimeout=5s`. Did `SocketTimeoutException` occur?

*Answer:* No. HTTP 504 is a **gateway/proxy response** that reached the client; investigate gateway upstream timeout/DB latency—do not conflate status 504 with a Java socket exception.

**Q18.** Retry attempt #1 connect timeout, #2 read timeout, #3 HTTP 200. Can this be counted simply as one "HTTP 200 success"?

*Answer:* The final business request may have succeeded, but you must track **three attempts**, time/error budgets, backend side effects, and retry amplification. For mutating requests, an earlier attempt may already have executed business logic.

### 27.3. Packet Captures, Kubernetes, and Real Causes

**Q19.** Client capture shows SYN retrans; server capture sees no SYN. Can you say for sure the server is overloaded?

*Answer:* No. Prioritize route/SG/CNI/VPN/firewall before the server, exact capture point/filter, and NAT mapping. Server overload is an unproven hypothesis.

**Q20.** Client sees SYN retrans; server receives SYN and sends SYN/ACK. What possibilities need checking?

*Answer:* **Return path**, firewall/NACL, NAT, asymmetric routing, or capture gaps; do not look only at the source→destination route.

**Q21.** Server capture sees RST from the client IP **after** the client threw `Read timed out` at 3s. Is the server the culprit behind the RST?

*Answer:* No. The client likely closed/aborted the socket after timing out. Compare UTC timestamps, TCP tuples, and request lifecycle; an RST seen at the server can be the effect of client cancellation.

**Q22.** A TCP probe from a Kubernetes node passes, yet the Pod JVM gets `ConnectException`. Where should you investigate?

*Answer:* **Pod network namespace, egress NetworkPolicy, Service targetPort/EndpointSlice, CNI, sidecar/mesh, and chosen IP**. A node probe does not represent the Pod.

**Q23.** A JVM calls an FQDN with two A records; one IP is not listening. Post-incident `nslookup` returns only the healthy IP. Can you conclude both were healthy earlier?

*Answer:* No. JVM/OS DNS caches and DNS rollouts differ over time. You need the **chosen IP at failure time** and timestamped DNS answers.

**Q24.** TCP `nc` to HTTPS port 8443 passes, yet Java reports a TLS handshake error. Should you modify NetworkPolicy?

*Answer:* No evidence for it. TCP reachability exists; inspect SNI, SAN, CA, mTLS, TLS versions, and proxy termination.

**Q25.** A Java app hits `Connection reset` 2 MB into an upload; gateway logs report a request body limit. What layer is the cause?

*Answer:* Gateway/application policy or proxy body handling, not TCP connect. Check HTTP `413 Payload Too Large` or proxy reset behavior, limits, and request path.

**Q26.** `ss -ltnp` shows a listener right now; does that prove it was listening 10 minutes ago when `Connection refused` occurred?

*Answer:* No. You need startup/restart/health logs, deployment timeline, and packet captures from the failure window.

**Q27.** HTTP/2 has stream reset frames; do they always produce `tcp.flags.reset=1`?

*Answer:* No. HTTP/2 `RST_STREAM` is an **L7 frame** on a TCP connection that may remain open, distinct from the TCP RST flag. Inspect HTTP/2/proxy logs and exception wrappers.

**Q28.** When is it appropriate to modify production read timeouts, connection pools, or firewalls?

*Answer:* Only after pinpointing the failing phase/endpoint/reset direction, gathering correlated metrics/captures/logs, assessing SLOs, retry/idempotency, owner, change approval, rollback, and positive/negative security tests.

## 28. Sixteen-Step Field Runbook from Exception to Root Cause

1. **Pin down the request:** operation type (GET/POST/JDBC/gRPC), request/trace ID, UTC timestamp, client thread, service URL, protocol (TCP/TLS/HTTP/2), source workload/Pod/node.
2. **Collect full exception chain:** class, message, all `Caused by` clauses, stack frames near `connect/read/write/TLS/pool`, elapsed time, and retry attempt. Never log secrets.
3. **Identify library and API version:** `Socket`, JDK `HttpClient`, Apache 4/5, OkHttp, Netty/Reactor, gRPC, JDBC. Map connect/read/response/pool/request timeouts according to **that version's semantics**, not generic config names.
4. **Determine DNS and actual addresses:** FQDN, A/AAAA/JVM cache, chosen remote IP:port, HTTP proxy/mesh, address family, and DNS resolution timing.
5. **Confirm TCP connect status:** SYN/SYN-ACK/ACK, SYN→RST/ACK, SYN retrans, listener/backend readiness, and source/destination routes; never confuse `connectTimeout` with `readTimeout`.
6. **Inspect network path:** DNS IP route, remote IP route, SG/NACL/firewall/VPN, Kubernetes CNI egress+ingress, Service/EndpointSlice, NAT/return path.
7. **If TCP never established:** correlate `ConnectException refused` with RST/listener or `Connect timed out` with missing SYN/ACK; do not use HTTP app latency to explain a pre-connection failure.
8. **If TCP established:** inspect TLS handshake/ALPN/SNI/certificate, proxy CONNECT, upstream mTLS; TLS alerts differ from TCP resets.
9. **If TLS finished or plaintext:** inspect client write/flush, server accept/request ID, HTTP response status; if HTTP 503/504 arrived, an HTTP responder answered.
10. **If read timeout:** correlate backend queue/DB/GC/thread pool, proxy timeout/buffering, return path, and connection timeout budget.
11. **If reset:** identify TCP RST direction/timestamp/issuing hop, stale pool/idle, server restart/abort, LB/firewall policy, and client cancellation.
12. **If FIN/EOF:** distinguish expected close vs premature protocol framing; separate HTTP/2 stream resets from TCP RST.
13. **Verify JVM resources:** HTTP/JDBC pool active/idle/pending, GC/CPU, thread pool/event loop, ephemeral ports, FDs, and retries—do not restart the process prematurely.
14. **Eliminate competing hypotheses:** use a healthy control endpoint with the same source + protocol + timestamp to compare another backend/IP without scanning out of scope.
15. **Propose minimal change:** listener/bind, route/ACL, TLS trust/SNI, backend capacity, pool lifetime, timeout budget, or retry idempotency; with owner, approval, and rollback.
16. **Verify by phase:** DNS→TCP→TLS→HTTP and business outcome across multiple sources/addresses if needed; check error rates, response latency, connection pooling, and negative security tests.

### 28.1. Selecting the Highest-Value "Next Step" by Symptom

| Current symptom | Highest-value discriminating priority step |
| --- | --- |
| Refused from a single IP | Inspect listener/bind on exact backend and SYN→RST source |
| Connect timeout in one subnet | Inspect route/firewall/drop + two-sided capture |
| Read timeout after release | Correlate server request IDs/queue/DB latency and response write |
| Reset after fixed idle interval | Compare client pool TTL with LB/NAT idle logs |
| TLS handshake error | SNI/certificate/CA/mTLS/ALPN, server TLS alerts |
| Hikari connection timeout | Pool metrics/connection leaks/slow transactions |
| Browser/curl succeeds, Java fails | Differing Java proxy/JVM DNS/truststore/library/reuse |
| Only gRPC fails | gRPC status/deadline, HTTP/2 streams, and proxy behavior |

### 28.2. Tests to Avoid Without Authorization

- Setting `Socket.setSoTimeout(0)` (infinite) or bumping every timeout to minutes just to "see what the server does."
- Disabling hostname verification/certificate chain validation to test TLS.
- Disabling connection pooling cluster-wide, altering kernel sysctls, flushing conntrack, or opening firewalls to `0.0.0.0/0`.
- Restarting all servers/Pods before capturing listener state, DNS cache, pool stats, and timelines.
- Running node-wide packet captures including TLS/app secrets or launching unauthorized privileged debug containers.
- Retrying mutating operations without idempotency keys, causing duplicate payments/orders.

## 29. Controlled Remediation: Grouping Measures by Evidence

| Evidenced cause | Approved remediation | Verification and risks |
| --- | --- | --- |
| Backend not listening on Pod IP:port | Fix bind/config/listener/startup readiness | TCP connect PASS on right IP; do not open unauthorized listeners |
| Service targetPort/EndpointSlice mismatch | Fix Service selector/port or Pod readiness | Service VIP→backend routes properly; do not expose wrong workload |
| Firewall/route DROP SYN/SYN-ACK | Fix prefix/rule for exact source/destination/protocol/port | New TCP handshake PASS; negative network access still denied |
| DNS/JVM cache points to old backend | Fix discovery/source of truth and cache lifecycle | Actual chosen IP right without causing DNS load/loops |
| TLS CA/SNI/mTLS mismatch | Fix trust/config/identity per policy | TLS verify PASS; plaintext/unauthorized clients still fail |
| Backend DB pool/queue latency | Optimize capacity/queries/worker concurrency | Server p95/p99 drops without bloating queues |
| LB idle timeout < client pool lifetime | Align client idle TTL/validation/drain | Fresh-after-idle requests PASS without connection storms |
| HTTP framework timeout misaligned with SLO | Tune explicit connect/request/read budgets | Total deadline, retries, and latency SLO align |
| HikariCP pool starvation | Fix connection leaks/transaction lifetime/pool sizing | Active/pending drop within DB capacity |
| Retries causing duplicate side effects | Idempotency keys/operation status/retry policy | No double-charges; bounded retries with jitter |

### 29.1. Post-Change Positive Tests

- For authorized backends, both valid DNS A/AAAA and **chosen IP:port** appear accurately in connection logs.
- Fresh **TCP connects** succeed without RST/refused or prolonged SYN retransmissions from target sources/zones.
- **TLS** hostname/SNI/certificate chain verified without `--insecure`.
- HTTP/JDBC/gRPC request performs the **exact operation**, returning expected status and valid content/side effects.
- Read/response/overall deadlines meet SLO; retries are bounded without duplicate mutations.
- Pooled connections remain stable after idle periods without periodic RST spikes; connection count/CPU do not spike unchecked.
- Both affected and unaffected nodes/Pods/backends are covered in the verification matrix; never treat a single 200 as "done".

### 29.2. Post-Change Negative Tests

- Unauthorized sources/namespaces/service accounts **remain blocked** per policy, with no allow-all SG/NetworkPolicy.
- TLS validation/mTLS policies **still reject** invalid certificates or identities (in lab or via existing deny logs).
- HTTP authz still rejects unauthorized operations; HTTP 401/403 are classified properly, not as network outages.
- Retry policy does not retry payment POSTs with side effects without idempotency protection.
- Timeouts/circuit breakers still cut off overdue requests without unbounded hangs or resource exhaustion.

### 29.3. Rollback and Monitoring

1. Record the source of truth for every change: JVM flags, client library config, Deployment, LB route/timeouts, SG, Service, backend.
2. Capture baseline error rates by **exception class + phase + remote endpoint + attempt**, p95/p99, pool pending/active, and proxy HTTP 5xx.
3. Choose a cohort/canary and monitoring window to limit blast radius; roll back if connect resets/timeouts rise or security regresses.
4. Track request volume **after retries**, duplicate transaction safeguards, queue lengths, and CPU/TLS handshakes—not just success rate.
5. Document the conclusion with **confidence level** and unverified areas, especially if two-sided packet captures/flow logs were unavailable.

## 30. Java Application Network Failure Investigation Report Template

~~~text
Incident ID, owner, UTC window, timezone/clock offset:
Environment, cluster/host/node/Pod, JVM vendor/version:
Client library/framework/version (JDK HTTP, Apache, OkHttp, Netty...):
Logical request ID/trace ID, method/action, path, and protocol:
Source identity/IP/port, proxy/service mesh/VPN context:
Target URL/FQDN/port, A/AAAA answers at request time:
Actual chosen remote IP:port, IPv4/IPv6, Service VIP vs Pod IP:
Java exception class/message, complete Caused by chain:
Stack frame phase: DNS / pool lease / connect / TLS / write / read:
Timeout config: DNS/pool/connect/TLS/write/read/response/overall:
Measured elapsedMs per phase, overall elapsed, retries/attempts:
HTTP status/headers/request ID if server returned a response:
TCP connect: SYN, SYN/ACK, RST/ACK, retransmission, FIN/EOF:
RST direction, packet capture point, NAT/proxy mapping:
Route source→remote, firewall/CNI SG/NACL/NetworkPolicy:
Kubernetes Service/EndpointSlice, backend listener/bind/Ready:
Proxy/LB upstream cluster, idle timeout, pool connection age:
TLS SNI/ALPN, certificate SAN/trust, mTLS/client identity:
Server accept/request log timestamp, processing/DB/queue time:
HTTP/JDBC pool active/idle/pending, JVM GC/CPU/event-loop:
Capture filter/snaplen/packet drops, clocks synchronized:
Hypotheses supported/refuted and missing evidence:
First failure boundary and contributing causes/confidence:
Suggested change minimal scope, security/idempotency impact:
Owner, approval, baseline, rollout cohort, rollback:
Positive tests DNS→TCP→TLS→HTTP/business result:
Negative tests authorization/TLS/retry/timeout preserved:
Monitoring error rate by class/phase/IP/attempt and p95/p99:
~~~

### 30.1. Example Conclusion for Read Timeout Without Blaming DNS

> **Symptom:** Java `checkout-api` calling `GET /orders` on `payments.internal.example:8443` intermittently throws `java.net.SocketTimeoutException: Read timed out` after ~3,000 ms. No `ConnectException` appears on failing attempts.
>
> **Network evidence:** For the same request ID, TCP connect completed to `10.10.1.20:8443`, TLS verification succeeded, and the application sent GET. Client capture receives no HTTP response bytes within 3 seconds; proxy logs show the request reached the backend with no RST before timeout. Calls from other Pods using the same hostname can still succeed.
>
> **Application evidence:** The backend accepted the request immediately, but Hikari pool pending climbed and a slow DB query delayed the first response byte until 4.5 seconds. The client read budget is 3 seconds and closed the connection. The server may log "broken pipe" when trying to write the response after the client aborted.
>
> **Conclusion:** **Backend latency from DB pool/slow queries exceeding read timeout** is strongly supported by the evidence. DNS and TCP establishment succeeded; server-side broken pipe is a **consequence** of client cancellation, not grounds to claim the server was "reset by the network."
>
> **Remediation:** Optimize the query and pool/queue via the owner, review SLA/timeout budgets, preserve safe retries/idempotency, and monitor p95/p99 and errors split by `phase=read_response` post-change. Do not increase DNS TTL or open firewalls.

### 30.2. Example Conclusion for TCP Refused Without Blaming TLS

> **Symptom:** Only newly rolled-out Pod `payments-v2` produces `ConnectException: Connection refused` in checkout; v1 works. Failures are fast, before TLS ClientHello.
>
> **Evidence:** EndpointSlice listed the new Pod `10.10.1.21:8443` at failure time, yet server `ss -ltnp`/startup logs show the new listener bound only `127.0.0.1:8443`. Client capture recorded SYN→RST/ACK to `10.10.1.21:8443`; root cause is `java.net.ConnectException` in `connect`. No `SSLHandshakeException` or HTTP response occurred.
>
> **Conclusion:** **Incorrect listener bind IP in release v2** caused TCP connects to be refused; changing truststores/mTLS or raising read timeouts targets the wrong layer. Fix bind/health/readiness checks with approval, verifying TCP/TLS/HTTP from an actual Pod before resuming rollout.

## 31. Pre-Conclusion Review Checklist

| Question | Evidence / notes |
| --- | --- |
| Do you know the exact Java client/driver/framework and version? | |
| Did you read every `Caused by` and stack frames at `connect/read/write/TLS`? | |
| Is the exception message refused, connect timed out, read timed out, or reset? | |
| Have you verified actual chosen IP:port, DNS A/AAAA, and JVM cache? | |
| Do proxies, service meshes, LBs, or NAT alter the remote tuple? | |
| Did the request reuse a pooled connection instead of opening a new connect? | |
| Are connect timeout, read timeout, request deadline, and pool lease separated? | |
| How many attempts/retries occurred, and what was the elapsed time per attempt? | |
| Were TCP SYN→SYN/ACK vs SYN→RST or SYN retransmissions checked? | |
| If RST, were **reset direction and capture point** established? | |
| Were FIN/EOF, TLS alerts, or HTTP/2 stream resets distinguished from TCP RST? | |
| If read timeout, did the server receive the request and send a response? | |
| Were HTTP 4xx/5xx responses separated from Java socket exceptions? | |
| Do Kubernetes Pod/netns/NetworkPolicy/Service/EndpointSlice match the source? | |
| Are server bind/readiness/rolling updates or LB idle policies involved? | |
| Are Hikari/HTTP connection pool pending/idle and JVM GC/threads/event loop normal? | |
| Are UTC client/server/proxy request IDs and packet timestamps synchronized? | |
| Were TLS SNI/SAN/CA/mTLS inspected without disabling verification? | |
| Do mutating retries use idempotency keys and prevent double commits? | |
| Does the proposed change have least privilege, owner, approval, and rollback? | |
| Are positive/negative tests and SLO monitoring defined? | |

## 32. Key Takeaways

**`ConnectException`, `SocketTimeoutException`, and `Connection reset` are only windows into part of a network call.** In simple Java TCP operations, **`Connection refused`** typically appears when **TCP connect is rejected before establishment**; **`Connect timed out`** when **TCP handshake fails to complete on time**; **`Read timed out`** when **a read operation receives no data by the deadline**; and **`Connection reset`** when **a socket is aborted/RST** during I/O. **FIN/EOF, TLS alerts, HTTP/2 `RST_STREAM`, and HTTP 503/504 are distinct events** and must never be lumped into one error.

**Never infer an exception class as the final cause.** `ConnectException` can carry timeout messages depending on API/OS; HTTP clients have `HttpConnectTimeoutException`/`HttpTimeoutException` and separate pool lease timeouts. **Read timeout does not prove the server never processed the request**, and a reset observed on the server may result from the client closing the socket after its deadline. Especially for payment/order operations, **retries must be paired with idempotency**.

A reliable sequence is: **read the full stack trace + root cause → lock down DNS/JVM cache/chosen IP, proxy, and timeout semantics → verify TCP handshake/RST/FIN at the right source/hop → check TLS, HTTP response, and application timing → correlate pools, server/proxy/LB/Kubernetes metrics, request IDs, and packet captures → isolate the first boundary deviating from expectation → apply only approved layer-specific changes with rollback and negative tests**. This shortens time to root cause while avoiding the anti-pattern of "increase all timeouts, open all ports, and retry" without knowing why the Java call failed.
