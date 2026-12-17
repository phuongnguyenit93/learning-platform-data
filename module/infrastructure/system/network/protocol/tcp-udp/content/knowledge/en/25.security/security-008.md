# Slow Clients, Idle Connections, and Resource Exhaustion

A TCP server can suffer resource exhaustion even when data throughput and CPU usage are low. This happens when many clients open connections and send requests very slowly, read responses very slowly, or keep connections idle for long periods. Each connection can hold a socket, kernel TCP state, a file descriptor, buffers, and application state. If the server uses a thread-per-connection model, it also retains a thread and stack per client.

This class of scenarios is commonly called the **slow-client problem**. When exploited deliberately, a well-known variant is **Slowloris**: the client completes the TCP handshake and sends HTTP headers piecemeal at intervals short enough to evade idle timeouts, forcing the server to keep holding the connection while waiting for a complete request. Other variants send request bodies very slowly or read responses very slowly. Consequently, the server ties up substantial resources for connections performing negligible useful work.

Defense requires combining per-stage timeouts, overall deadlines, size and rate limits, concurrent connection caps, bounded queues, backpressure, and monitoring. Merely raising backlogs or timeouts will not fix the problem; overly long timeouts hold resources longer, while overly short timeouts can disconnect legitimate users on slow networks.

## 1. What Is a Slow Client?

A Slow Client is a client that sends or receives data so slowly that the server must hold connections and resources longer than expected. The cause can be accidental, such as poor mobile networks or sleeping devices, or intentional to exhaust resources.

Common patterns:

- **Slow headers:** Client opens a connection and drips request lines/headers bit by bit without finishing headers with the protocol delimiter.
- **Slow body:** Client declares a large body and transmits it very slowly in tiny chunks.
- **Slow reader:** Client reads responses very slowly or stops reading, tying up server send buffers and processing flows.
- **Idle keep-alive:** Client holds persistent HTTP connections open without sending new requests for extended periods.
- **Application-layer idle connections:** The TCP connection remains alive while the session or application protocol sees no useful activity.
- **Slow TLS handshake:** Client initiates a secure connection without completing the handshake in reasonable time, holding state and potentially consuming CPU.

Slow Clients do not mean every slow connection is an attack. Defensive policies must bound resources and time in ways that still support legitimate users facing high RTT or low bandwidth.

## 2. Why Does a Slow Connection Still Consume Resources?

An established TCP connection can hold multiple resources in both the kernel and the application:

| Resource | Why It Is Held |
|---|---|
| Socket and TCP state | Kernel maintains sequence numbers, ACK state, timers, congestion/flow state, and peer info |
| File descriptor/handle | Application holds a descriptor/handle for the connected socket |
| Receive buffer | Bytes sent by the client that the application has not yet read or processed |
| Send buffer | Generated responses not yet fully transmitted by the TCP stack or read by the peer |
| Thread/stack | Thread-per-connection may block waiting to read or write |
| Request parser state | Server retains partial headers, body progress, framing, and incomplete auth state |
| Application session | Sessions, contexts, locks, timers, and downstream resources may be tied to the connection |
| TLS state | Buffers, key state, and handshake or record-processing progress |

A thread blocked in `recv()` usually does not burn CPU continuously, yet it still holds a stack, descriptor, and state. Thus, low CPU does not prove the server has plenty of headroom. If thousands of connections hold threads and sockets, the server can run out of descriptors or memory long before CPU saturates.

With an event-loop model, one thread can manage many sockets, reducing thread-per-connection overhead. Even so, each socket still holds TCP state, buffers, and metadata; an event loop does not allow connections to scale infinitely.

## 3. Slowloris and Connection-Holding Patterns

### Slow Headers

HTTP servers normally must receive the full request line and headers before handing the request off to application logic. If a client sends one tiny header every few seconds and the server only enforces a long idle timeout, the server keeps holding the connection. Many such connections can exhaust connection or thread limits.

### Slow Body

A client can send valid headers with a large Content-Length, then transmit the body piecemeal. The server must decide whether to keep holding the connection and buffering. Without body size limits, read timeouts, and total deadlines, a single request can occupy resources indefinitely.

### Slow Reader

The server may generate a response quickly while the client fails to read it. TCP flow control gradually shrinks how much data can be sent when the client's receive window is small or closed. Server send queues fill up; if a handler uses blocking writes, the thread blocks once buffers run out of space.

### Idle Keep-Alive

HTTP keep-alive lets a TCP connection be reused across multiple requests. This avoids handshake overhead and can boost performance, yet every idle connection carries a cost. Keeping idle connections open too long with overly high caps reduces capacity available for new connections.

### Distinguishing from SYN Floods

Slowloris typically holds **already completed TCP handshake** connections in the established state while stalling application exchanges. SYN floods target the handshake process and the incomplete connection queue (SYN queue). The two attacks have different observation signals and mitigations:

| Characteristic | Slow Client / Slowloris | SYN Flood |
|---|---|---|
| Phase | Typically after TCP handshake completion | During TCP handshake |
| Held state | Established sockets and application state | Half-open/SYN state |
| Symptoms | Many long-lived connections, incomplete requests, or very low byte rates | Sharp SYN surge, low handshake completion ratio |
| Primary defenses | Header/body/read deadlines, idle timeouts, connection caps, proxy buffering | SYN protection/cookies, filtering, and SYN queue capacity |

Increasing the SYN backlog does not directly fix Slowloris because the targeted connections may already be established.

## 4. Idle Keep-Alive: Benefits and Costs

Keeping TCP connections open for reuse helps when clients send multiple requests to the same server:

- Avoids repeating TCP handshakes per request.
- Enables reusing TLS sessions/connections and cuts encryption setup overhead.
- Reduces packet counts and latency for subsequent requests.

However, the server must enforce limits:

- Idle connection retention duration.
- Maximum total connections server-wide.
- Maximum connections per client, tenant, or identity when appropriate.
- Maximum requests served per connection if protocol constraints require it.
- Maximum total lifetime of a single request.

Do not limit solely by IP without considering NAT and proxies. Many legitimate users can appear behind one public IP; overly low per-IP limits can inadvertently block entire offices, campuses, or mobile networks.

## 5. Per-Stage Timeouts and Absolute Deadlines

A single timeout is usually inadequate. Servers should govern stages individually:

| Stage | Limits to Consider | Goal |
|---|---|---|
| TCP handshake | SYN/connection timeout in kernel, load balancer, or firewall | Prevent handshake state from lingering too long |
| TLS handshake | Handshake deadline and concurrent handshake cap | Avoid holding TLS resources indefinitely |
| Request line/headers | Header read timeout and header size limit | Block trickled or oversized headers |
| Request body | Body read timeout, maximum body size, and minimum data rate if applicable | Prevent endlessly stretched bodies |
| Business processing | Application deadline and database/downstream timeouts | Cap how long a request holds a worker |
| Sending response | Write timeout and response size limit | Prevent slow readers from tying up handlers indefinitely |
| Keep-alive idle | Idle timeout and connection cap | Reclaim inactive connections |

### Inactivity Timeout vs. Total Deadline

An inactivity timeout caps the idle gap without new bytes between reads. It drops silent clients, yet a client can send a single byte right before the timeout expires and keep waiting. Thus, a request can still drag on indefinitely even though every pause stays shorter than the inactivity timeout.

An **absolute deadline** caps the total elapsed time from when a stage begins until completion. For instance, the server might grant request headers at most 10 seconds total, regardless of whether the client trickles bytes within that window. For large bodies, the deadline can scale with allowed size and a minimum required throughput.

Pseudocode:

```text
deadline = request_start + max_request_duration

while not request_complete:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        reject_and_close()
    read_timeout = min(idle_timeout, remaining)
    read_next_chunk(timeout=read_timeout)
```

Use a monotonic clock to measure elapsed time; system wall clocks can jump due to time synchronization. When requests traverse proxies and multiple services, deadlines should propagate or be recomputed so total timeouts do not multiply at every hop.

## 6. Size, Rate, and Concurrency Limits

Timeouts must pair with resource bounds. Common limits include:

- **Header size:** Cap total header bytes and number of header fields.
- **Body size:** Cap request body size; enforce on both Content-Length and streaming/chunked transfers.
- **Minimum receive rate:** For sufficiently large bodies, require a minimum average receive rate over a window, with tolerance for bursts and jitter.
- **Connection cap:** Cap concurrent connections server-wide.
- **Per-identity/per-tenant cap:** Cap by account, API key, or tenant post-authentication.
- **Request concurrency:** Cap in-flight requests per connection or identity.
- **Queue bound:** Cap queued request counts and total buffered memory bytes.
- **Response size/write deadline:** Cap data and time spent transmitting to slow clients.

Not every limit should apply universally or share identical thresholds. For example, a valid file upload API needs a larger body and longer transfer window than a tiny JSON API. Tailor policies by endpoint, client type, and business needs.

## 7. Reverse Proxies and Load Balancers

Reverse proxies help shield application servers by:

- Accepting Internet connections at the edge and enforcing header/body/idle bounds.
- Buffering request bodies before forwarding, when workload and configuration permit.
- Pooling and capping connections to backends.
- Configuring separate timeouts for client-proxy and proxy-backend legs.
- Rate-limiting requests, concurrent requests, and payload sizes.
- Rejecting policy-violating clients early before tying up backend workers.

Proxies do not eliminate risk completely. Proxies also maintain sockets, buffers, and state; if proxy timeouts and connection limits are too permissive, the proxy itself can exhaust resources. Protect every hop, including edge load balancers, reverse proxies, application servers, and downstream services.

### Buffering and Streaming

Request buffering decouples client speed from backend speed: the proxy collects the body first before forwarding, sparing backends from holding workers while slow clients trickle bytes. However, buffering consumes RAM or disk and can add latency. For streaming media or chunked uploads requiring progressive handling, full buffering may be unsuitable.

Response buffering lets backends free workers promptly after generating responses, though the proxy still must manage slow-reading clients and cap buffer sizes. Choose buffering based on application semantics rather than enabling it blindly.

## 8. Example Nginx Limit Configuration

The following example illustrates common directives for an HTTP server. Values are merely starting points for test environments; tune according to request sizes, RTT, client speeds, and product requirements.

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;

    server {
        listen 443 ssl;

        client_header_timeout 10s;
        client_body_timeout   15s;
        send_timeout          15s;
        keepalive_timeout     15s;
        client_max_body_size  10m;

        limit_conn perip 20;
    }
}
```

Meaning:

- `client_header_timeout`: Limits time allowed to read request headers.
- `client_body_timeout`: Limits the interval between consecutive body reads; this is not a total deadline for the entire body.
- `send_timeout`: Limits the interval between consecutive response writes to the client; not total time to transmit the full response.
- `keepalive_timeout`: Limits how long an idle keep-alive connection stays open.
- `client_max_body_size`: Limits request body size.
- `limit_conn`: Caps connections per defined key; understand how your module counts requests/connections for the active version and protocol.

Nginx directives and semantics vary by version. Check documentation for your running version, test configurations with `nginx -t`, and watch logs before deployment. Limiting by `$binary_remote_addr` can group many users behind NAT into one key; account for trusted proxies and application-layer identities.

## 9. Example Timeouts in Application Code

Applications must distinguish a socket read timeout from a total request deadline. For instance, Python's `socket.settimeout(5)` bounds wait time for a single socket operation; if a client trickles partial data before each timeout, a read loop can run longer than 5 seconds overall.

Pseudocode handling framing with a deadline:

```python
import time

def read_request(sock, max_header_bytes, total_seconds):
    deadline = time.monotonic() + total_seconds
    header = bytearray()

    while b"\r\n\r\n" not in header:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("header deadline exceeded")

        sock.settimeout(min(2.0, remaining))
        chunk = sock.recv(1024)
        if not chunk:
            raise ConnectionError("peer closed before header completed")

        header.extend(chunk)
        if len(header) > max_header_bytes:
            raise ValueError("header too large")

    return bytes(header)
```

This snippet illustrates an overall header deadline; real servers must also handle the body, leftover bytes past the delimiter, compliant HTTP parsing, TLS, cancellation, and cleanup. Avoid writing custom production HTTP parsers when vetted server libraries exist.

## 10. TCP Keepalive, HTTP Keep-Alive, and Application Timeouts

Three concepts that are easily confused:

| Mechanism | Layer | Purpose |
|---|---|---|
| TCP keepalive | TCP/kernel | Probes peers on long-idle connections to detect unresponsive peers; default timers can be very long |
| HTTP keep-alive | HTTP/application | Keeps TCP connections open for reuse across subsequent requests |
| Application idle/request timeout | Application or proxy | Reclaims inactive connections/requests or those running too long |

TCP keepalive does not replace HTTP keep-alive timeouts or request deadlines. A client can answer TCP keepalive probes while leaving an HTTP request unfinished. Conversely, an HTTP connection can be closed by idle policy even though the TCP peer remains alive.

## 11. HTTP/2 and HTTP/3: Stream and Connection Limits

HTTP/2 multiplexes multiple streams over one TCP connection. A client can open fewer TCP connections while launching many concurrent streams. Therefore, capping TCP connections alone may be insufficient; servers need to bound concurrent streams, in-flight requests, and total buffers per connection/stream.

HTTP/2 still runs over TCP, so packet loss can stall TCP delivery across the entire connection even though streams are independent at the HTTP layer. Servers must bound streams and request queues so one connection cannot monopolize resources.

HTTP/3 runs over QUIC/UDP. QUIC has its own stream flow control and congestion control, yet servers still must bound connections, streams, handshakes, buffers, and processing time. Using UDP does not make a server immune to slow clients or resource exhaustion.

## 12. TLS Handshakes and Pre-Authentication Resources

TLS connections can consume CPU and memory before the application authenticates user identity. Slow clients or incomplete handshakes can retain state and occupy slots. Mitigations:

- Set TLS handshake timeouts at load balancers/proxies/servers if supported by the platform.
- Limit concurrent handshakes and new connection rates.
- Use modern TLS configurations, disabling unneeded ciphers/protocols per policy.
- Avoid allocating large buffers before knowing valid request sizes.
- Monitor started, completed, and failed handshakes plus handshake durations.

Do not confuse TLS handshake timeouts with HTTP header timeouts: they govern separate stages.

## 13. Admission Control, Backpressure, and Queue Bounds

**Admission control** decides whether to accept additional connections or requests based on current capacity. **Backpressure** slows or pauses intake of additional data/work when downstreams fall behind.

Points that should be bounded:

| Component | Example Limit |
|---|---|
| Listener | Backlog and accept rate |
| Edge proxy | Total connections, connections per source/identity |
| HTTP parser | Header bytes, header count, body bytes |
| Request handler | Concurrent requests and absolute deadline |
| Worker pool | Worker count and bounded queue |
| Database/API client | Connection pool, request concurrency, timeout |
| Outbound response | Buffer bytes, write timeout, and slow-consumer policy |

Unbounded queues only postpone resource exhaustion. When full, systems should reject early with a suitable retryable response (if the request was already parsed), shed load, or close connections per policy. When clients retry, require `Retry-After`, exponential backoff, jitter, and idempotency for operations with side effects.

## 14. Limitations of Per-IP Rate Limiting

Limiting by IP address is easy to deploy at the edge but can cause false positives:

- Many users in offices or mobile networks share one public IP.
- Proxies/CDNs cause servers to see proxy IPs unless trusted forwarding is properly configured.
- IPv6 privacy addresses can rotate over time.
- Clients can open connections from multiple IPs; per-IP limits are not authentication.

When trustworthy identity exists, combine limits by user, API key, tenant, route, and IP. Before authentication, rely only on source info forwarded properly by trusted proxies; never trust arbitrary client-supplied `X-Forwarded-For` headers.

## 15. Diagnosing Slow Clients and Resource Exhaustion

When a server holds many connections yet completes few requests, gather metrics across layers:

| Metric | Signals to Look For |
|---|---|
| Connection count by state | Many long-lived ESTABLISHED connections, many idle connections |
| Connection age | Connections outliving policy thresholds |
| Header/body progress | Many incomplete requests or extremely low byte rates |
| Thread count | Thread-per-connection climbing alongside connection count |
| File descriptors/handles | Approaching process limits |
| Socket memory/queues | Growing receive/send queues, slow readers |
| Request queue | Deep queues or saturated worker pools |
| Timeout/reject counters | Rising header/body/read/write timeouts and admission rejections |
| TLS metrics | Pending or abnormally failing handshakes |
| Latency | p95/p99 climbing while useful throughput drops |

### Linux

Check connection states and ages:

```bash
ss -tan
ss -tan state established
ss -ltn
```

Inspect processes:

```bash
ps -o pid,nlwp,comm -p <PID>
ls /proc/<PID>/fd | wc -l
ulimit -n
```

`ss -tan` shows TCP states and per-socket queues; `Recv-Q`/`Send-Q` must be interpreted according to state and data direction. Many ESTABLISHED connections do not by themselves prove an attack; cross-check connection age, request progress, sources, and application logs.

### Windows

```powershell
Get-NetTCPConnection |
  Group-Object -Property State |
  Select-Object Name, Count

Get-Process -Id <PID> |
  Select-Object Id, ProcessName, Threads, Handles, WorkingSet64
```

These commands report socket counts per state and process resources. To pinpoint which stage holds requests, add reverse proxy/application logs and trace by connection/request ID.

### Packet Captures

Wireshark/tcpdump can reveal:

- Whether the TCP handshake completed.
- Clients trickling headers/bodies in tiny bursts.
- Whether the server sends ACKs/window updates.
- The server sending responses while the client fails to ACK/read further.
- Whether connections close with FIN/RST or simply go silent.

Packet captures cannot independently tell whether the application parser considers a request complete. Pair captures with access logs, request durations, bytes received, bytes sent, and parser states.

## 16. Response Workflow When Suspecting Slow Clients

1. Identify the layer under load: edge proxy, application server, kernel sockets, TLS, or downstream.
2. Compare established connection counts against completed requests and connection age.
3. Locate incomplete request headers/bodies, low byte rates, and long-held sockets.
4. Check thread counts, FD/handles, memory, socket queues, and worker queues.
5. Enable or tune separate header/body/handshake/read/write timeouts and absolute deadlines.
6. Cap header/body sizes, active connections, concurrent requests, and queued bytes.
7. Set rate/concurrency limits by identity/tenant and IP with sensible allowances for NAT/proxies.
8. Use a reverse proxy to isolate backends, while monitoring and capping the proxy's own resources.
9. Reject or close policy-violating connections; avoid holding resources forever just because a client still trickles a few bytes.
10. Test against legitimate slow clients and trickling clients to confirm false positives stay acceptable.
11. Post-incident, review logs, timeouts, capacity, and retry policies; prevent retry storms from disconnected clients.

## 17. Misconceptions to Avoid

**"Low CPU means the server is not overloaded."** Incorrect. Servers can exhaust threads, descriptors, memory, or socket buffers while CPU remains low.

**"Increasing the backlog fixes Slowloris."** Incorrect. Backlogs mostly relate to connections awaiting accept; Slowloris typically holds established connections and application-layer resources.

**"A single inactivity timeout is enough."** Incorrect. Clients can trickle one byte before each timeout; absolute deadlines and/or minimum data rates are needed.

**"TCP keepalive automatically closes hung HTTP requests."** Incorrect. TCP keepalive probes peers at the TCP layer; applications need dedicated request/idle timeouts.

**"Per-IP limits are always fair."** Incorrect. Many legitimate users can share an IP behind NAT or proxies.

**"Event loops eliminate all connection limits."** Incorrect. Sockets, kernel state, buffers, streams, memory, and CPU remain bounded.

**"HTTP/2 or HTTP/3 is immune to slow-client attacks."** Incorrect. Multiplexing changes connection usage without eliminating resource exhaustion; cap streams, requests, buffers, and deadlines.

**"Every slow-sending client is an attacker."** Incorrect. Weak networks and mobile devices can legitimately send slowly; policies must balance protection and user experience.

## 18. Defense Checklist

Before deploying a TCP/HTTP service:

1. Configure separate header, body, TLS handshake, read, write, and idle timeouts.
2. Use absolute deadlines to prevent clients from stretching requests via trickling.
3. Cap header bytes, body bytes, concurrent streams/requests, and connection counts.
4. Enforce bounded queues and cap total buffered bytes.
5. Implement clear admission control, backpressure, and overload responses.
6. Curb slow readers with write timeouts, response caps, and slow-consumer policies.
7. Monitor connection age, request progress, threads/FDs, socket memory, and tail latency.
8. Consider reverse proxies/buffering to shield backends while protecting the proxy itself.
9. Review policies by tenant/identity; avoid IP rate limits harming users behind NAT.
10. Test slow headers, slow bodies, idle keep-alive, slow readers, and legitimate slow-network clients.

Slow Clients exhaust resources by stretching how long the server must hold connections and state for minimal useful work. Effective defense requires bounding time, size, rate, concurrency, and queues at every layer. Combining total deadlines with per-stage timeouts, admission control, backpressure, and connection-age observability preserves capacity for legitimate clients while mitigating deliberately prolonged connections.
