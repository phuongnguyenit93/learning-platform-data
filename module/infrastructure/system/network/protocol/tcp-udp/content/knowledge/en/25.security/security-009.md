# Rate, Size, and Session Limits by Source

## Lesson Objectives

After this lesson, you can:

- Explain why a server must limit request rates, byte rates, message sizes, and concurrent sessions.
- Design quotas by source address, subnet, account, tenant, and operation type.
- Choose token bucket, sliding window, or semaphore for each limit type.
- Distinguish limits on TCP connections, application sessions, and UDP flows.
- Properly handle risks of source IP spoofing, shared NAT, and IPv6 privacy addresses.
- Set TCP/UDP payload limits to prevent memory exhaustion, IP fragmentation, and parser abuse.
- Combine rate limits with timeouts, backpressure, authentication, and global system limits.
- Monitor, test, and tune policies without inadvertently blocking legitimate users.

## 1. Why Limit Resources by Source?

A TCP/UDP server typically serves many clients simultaneously. Each request, datagram, or session can consume CPU, memory, sockets, file descriptors, bandwidth, and queue capacity. If one source sends too fast, sends oversized payloads, or opens too many sessions, it can monopolize resources, slowing down other clients or preventing them from connecting.

Per-source limits help allocate resources fairly and curb any single client's disproportionate impact. They also reduce the blast radius of client bugs, accidental retry loops, leaked credentials, bots, or certain denial-of-service attacks.

Treat these as multiple distinct layers of limits:

- **Request/packet rate:** Number of requests or datagrams per unit of time.
- **Byte rate:** Volume of inbound/outbound data per unit of time.
- **Message size:** Maximum bytes of a single request, frame, or datagram.
- **Concurrent sessions:** Number of active TCP connections, UDP peers/sessions, or business sessions.
- **Global system resources:** Total connections, total queues, workers, memory, and bandwidth of the server.

No single limit replaces the others. For instance, a limit of 10 requests/second does not stop a single request carrying a multi-gigabyte payload if size is unbounded; a 64 KB payload limit does not stop a client from sending millions of tiny requests.

~~~mermaid
flowchart TD
    A[Packet / request from source] --> B[Validate size and format]
    B --> C[Rate limit by source and identity]
    C --> D[Check byte and session quotas]
    D --> E[Global system limits]
    E --> F[Enqueue in bounded queue]
    F --> G[Application processing]
    B -->|Invalid or oversized| X[Reject / drop]
    C -->|Rate exceeded| X
    D -->|Quota exceeded| X
    E -->|Resources exhausted| X
~~~

## 2. Identify the "Source" Before Applying Quotas

"By source" does not necessarily mean solely by source IP. A service can use multiple limit keys depending on the processing stage:

| Limit Key | When Useful | Limitations |
|---|---|---|
| Source IP | Protecting endpoints pre-authentication; easy to enforce at the edge | Multiple users may share NAT; addresses can change or be spoofed with UDP. |
| Prefix/subnet | Limiting a source block or mitigating rapid IP rotation | Can affect many legitimate customers in the same network. |
| Account/API key | Quotas per authenticated customer | Does not protect pre-authentication stages; shared or leaked keys can be abused. |
| Tenant/project | Allocating resources per organizational customer | Requires trustworthy tenant identification post-authentication. |
| Session/connection ID | Limiting operations within one session | Does not prevent creating vast numbers of new sessions. |
| Endpoint/operation | Capping CPU-intensive or varying-cost operations | Requires measuring cost and avoiding excessive bucket proliferation. |

In practice, multiple keys are combined: IP to shed load pre-authentication, account or tenant for business quotas, and global quotas to protect the server when aggregate load spikes.

### Notes on IP Addresses

- Many devices behind a NAT can share one public source IP. Overly low per-IP quotas can mistakenly block an entire office, campus, or mobile network.
- IPv6 clients may use privacy addresses and rotate addresses over time. Limiting by a single address can be bypassed by rotating addresses; subnet limits such as `/64` can help yet may also group multiple legitimate users.
- UDP source IPs can be spoofed if an attacker has a path to emit packets with forged source addresses. Never treat a source IP as an authenticated identity.
- Source ports are usually ephemeral ports chosen by the OS; never use source port as a stable user identifier.
- If the server sits behind a reverse proxy, trust `X-Forwarded-For` or similar headers only when requests arrive from a trusted proxy that strips/overwrites client-supplied headers. Otherwise, clients can declare arbitrary IPs to evade quotas.

No single source key fits every service. Identify trust boundaries, NAT, proxies, IPv6, and account models before choosing quotas.

## 3. Rate Limits: Request Rate, Packet Rate, and Byte Rate

Three rates are typically measured separately:

- **Request rate:** Number of valid requests or operations per second/minute.
- **Packet rate:** Number of packets/datagrams processed per second; useful for controlling packet-processing cost.
- **Byte rate:** Number of bytes received or sent per second; useful for controlling bandwidth and memory copies.

Two clients both sending 100 requests/second can consume vastly different resources. A cache-lookup request may be cheap, while a report-generation or large database query request consumes far more CPU and I/O. Therefore, quotas can be weighted by endpoint or operation type.

Illustrative policy example:

| Limit | Key | Example Test Value |
|---|---|---:|
| Request rate | Account | 60 requests/minute |
| Request burst | Account | Up to 10 immediate requests |
| Byte ingress | Source IP | 2 MiB/second |
| Request size | Endpoint | 256 KiB |
| Concurrent TCP connections | Source IP | 20 connections |
| Concurrent app sessions | Tenant | 100 sessions |
| Total active workers | Server-wide | Based on machine capacity and benchmarks |

These numbers only illustrate how policies are expressed, not recommended production values. Measure workloads, legitimate user counts, NAT concentration, and infrastructure limits before setting thresholds.

## 4. Token Bucket and Rate-Limiting Algorithms

### Token Bucket

A token bucket lets a source transmit at a defined average rate while allowing bounded bursts. The bucket holds tokens; tokens refill over time at a refill rate without exceeding capacity. Each request consumes tokens corresponding to its cost.

- **Refill rate:** Quota recovery speed, e.g., 5 tokens/second.
- **Capacity:** Maximum tokens, e.g., 20 tokens.
- **Cost:** Tokens required per request; CPU-heavy requests may carry a higher cost.

With a refill of 5 tokens/second and capacity of 20, an idle client can spend up to 20 tokens immediately, then sustain an average of roughly 5 tokens/second. Token buckets fit well when controlling both long-term rate and bursts.

~~~mermaid
flowchart LR
    A[Clock] -->|Refill rate| B[(Token bucket)]
    B --> C{Enough tokens for request?}
    C -->|Yes| D[Deduct tokens and allow]
    C -->|No| E[Reject / delay]
    D --> F[Application processes]
~~~

### Comparing Limiting Approaches

| Algorithm | Advantages | Limitations |
|---|---|---|
| Fixed window | Easy to implement and explain | Can allow bursts at the boundary between two consecutive windows. |
| Sliding log | Counts requests accurately over the time window | Stores many timestamps; memory-heavy with many sources. |
| Sliding window counter | Approximates sliding window with lower memory | Result is an estimate, depending on interpolation. |
| Token bucket | Controls both average rate and bursts | Requires monotonic clocks and thread-safe bucket updates across workers. |
| Leaky bucket | Smooths output rate, dampens bursts | Can add latency or require queues; queues must be bounded. |

Do not use `sleep()` inside request handlers as a general rate-limiting mechanism. That holds workers/sockets while waiting and can exhaust thread pools. Usually it is better to reject early, enqueue in a bounded queue, or throttle in a dedicated layer.

### Token Bucket Pseudocode

~~~text
allow(key, cost, now):
    bucket = state_for(key)
    elapsed = max(0, now - bucket.last_update)
    bucket.tokens = min(capacity, bucket.tokens + elapsed * refill_rate)
    bucket.last_update = now

    if bucket.tokens < cost:
        return DENY

    bucket.tokens -= cost
    return ALLOW
~~~

This pseudocode omits synchronization, distributed storage, and cleanup. In multi-threaded servers, reading/updating buckets must be atomic or protected by suitable synchronization. Across multiple instances, cluster-wide quotas need shared state or per-instance quota allocation; if every instance runs an independent bucket, total allowed rate can multiply by the instance count.

When a rate limiter relies on a central data store, that store can also become a bottleneck. Designs must balance accuracy, latency, availability, and behavior when the rate-limit service temporarily fails. Deciding fail-open vs. fail-closed depends on risk: payment or auth endpoints may need stricter policy than public read endpoints.

## 5. Limiting TCP Message Size

TCP is a byte stream with no message boundaries. If an application protocol uses length-prefixing, the server must validate the length before allocating memory or waiting for the payload.

Example 4-byte header holding payload length:

~~~text
+----------------------+--------------------------+
| Length (4 bytes)     | Payload (Length bytes)   |
+----------------------+--------------------------+
~~~

Safe handling rules:

1. Read the full header per the defined framing.
2. Verify length is non-negative and does not exceed `MAX_MESSAGE_SIZE`.
3. Ensure computing `header + payload` does not overflow the numeric type used.
4. Allocate buffers strictly within allowed bounds.
5. Enforce read deadlines or minimum rates so clients cannot send a header and leave the server waiting forever for the payload.
6. If a frame is malformed or exceeds limits, close the connection or return a protocol error; do not attempt to parse subsequent bytes as a fresh frame.

Java example:

~~~java
static final int MAX_MESSAGE_SIZE = 256 * 1024;

int length = input.readInt();
if (length < 0 || length > MAX_MESSAGE_SIZE) {
    throw new IOException("Message length outside allowed range");
}

byte[] payload = new byte[length];
input.readFully(payload);
~~~

`readInt()`/`readFully()` can block; sockets require read timeouts or application-layer deadlines. In NIO, parsers must handle partial headers and partial payloads across multiple reads without allocating past limits. Size limits do not replace timeouts: a client can still transmit a valid-sized frame very slowly to hold connections and buffers.

### Per-Endpoint Limits

Not all requests need the same size limit. For instance, a login endpoint may allow only a few KiB, an upload endpoint may permit larger files under a dedicated quota, and a telemetry endpoint may accept only small messages. Set limits by content type and tenant permissions, paired with overall per-account or daily upload quotas.

## 6. Limiting UDP Datagram Size

UDP preserves datagram boundaries. One receive call yields at most one datagram; if the receive buffer is smaller than the datagram, excess data may be truncated and cannot be read in a subsequent `recvfrom()` call.

Do not use UDP's theoretical maximum size as a default. Large datagrams risk IP fragmentation; if one fragment is lost, the entire datagram cannot be reassembled. Across Internet paths, MTU and tunnel overhead vary; applications should typically keep datagrams small or use proper path MTU mechanisms.

Principles:

- Set `MAX_DATAGRAM_SIZE` based on the protocol and expected MTU.
- Check length at the application layer upon receipt; never trust sender-declared length fields.
- Allocate receive buffers large enough for the defined datagram cap, without allocating huge buffers across massive numbers of sockets unnecessarily.
- If a datagram exceeds the limit, drop or return a protocol error; never assume the remainder will arrive in the next datagram.
- If large transfers are needed, split into application messages with sequence numbers, bounded reassembly buffers, and timeouts; consider TCP/QUIC if better suited.

Python example receiving UDP with a bounded buffer:

~~~python
import socket

MAX_DATAGRAM_SIZE = 1200
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))

while True:
    payload, peer = sock.recvfrom(MAX_DATAGRAM_SIZE)
    if len(payload) > MAX_DATAGRAM_SIZE:
        # With a fixed-size recvfrom buffer, larger datagrams may be truncated;
        # specific APIs may require recvmsg() to check the MSG_TRUNC flag.
        continue
    process_datagram(peer, payload)
~~~

The example illustrates a bounded buffer, though `len(payload)` alone is not a portable way to detect truncated datagrams. On Unix-like systems, `recvmsg()` can expose the `MSG_TRUNC` flag; on other platforms, check equivalent APIs. Ideally, the protocol defines a datagram cap at or below the receive buffer size with truncation detection/avoidance.

## 7. Limiting TCP Connections and Application Sessions

TCP connections and application sessions are two distinct resources:

- **TCP connection:** Transport state identified by two endpoints and protocol.
- **Application session:** Login, subscription, transaction, or business session state; can exist over one connection or span multiple connections.

One client can open many TCP connections from the same IP. One TCP connection can also carry many requests or multiple application sessions depending on the protocol. Therefore, limit separately:

1. Connections in handshake or awaiting accept.
2. Established TCP connections per source IP/subnet or tenant.
3. Authenticated sessions per user/tenant.
4. Concurrent in-flight requests.
5. Streams/subscriptions or long-lived tasks per session.

Limiting only connection counts allows a client to issue many concurrent requests over one multiplexed connection. Limiting only application sessions allows attackers to exhaust resources via many unauthenticated connections. Control both stages.

### Pre-Authentication vs. Post-Authentication Limits

- **Pre-authentication:** Enforce limits on new connections, handshakes, header sizes, initial request rates, and login completion time.
- **Post-authentication:** Enforce quotas per account/tenant, session counts, concurrent requests, subscriptions, uploads, and operation costs.
- **Global system:** Set hard caps on file descriptors, workers, memory, queues, and total sessions so the server remains recoverable.

Avoid creating heavy application state before validating necessary requests. With UDP, avoid allocating long-lived sessions from a single unauthenticated datagram; use stateless cookies/tokens or authenticate before committing significant resources when protocol design permits.

## 8. Limiting UDP Sessions

UDP has no connection handshake. If an application needs a session concept, it must define session IDs, lifetimes, authentication, and state cleanup itself.

A secure UDP design should:

- Limit sessions per source IP and per authenticated identity when available.
- Enforce session idle timeouts and cap total sessions.
- Limit bytes and datagrams allowed before authentication.
- Avoid allocating large buffers or running CPU-expensive work merely upon receiving a packet.
- Verify tokens/cookies before creating long-lived state.
- Handle sequence numbers, replay, and duplicate datagrams per application requirements.
- Bound the session table size and new session creation rate.

UDP source IPs can be spoofed. If a server sends large responses to unverified source addresses, attackers can abuse the server to amplify traffic toward a victim. UDP protocols can use small cookie challenges, endpoint-bound tokens, or authentication to verify reachability before sending large responses. Never return responses significantly larger than unauthenticated requests.

## 9. TCP SYN Floods and New Connection Limits

The TCP handshake creates a phase prior to full connection establishment. Attackers can send large SYN floods to increase state allocated for incomplete connections or fill backlogs.

Defense layers can include:

- Rate-limiting new connections per source and globally.
- Sizing backlogs appropriately and monitoring pending connections.
- SYN cookies or OS/appliance SYN protections where suitable.
- Firewalls, load balancers, or DDoS protection at the network edge.
- Limiting accepted connections and post-handshake application sessions.
- Reasonable timeouts for handshakes and authentication.

SYN cookies reduce state stored for some incomplete connections; they do not replace rate limiting, capacity planning, or upstream DDoS protection. A distributed attack from many IPs can evade per-IP quotas, requiring global caps and edge protection.

## 10. Combining Per-Source and Global Limits

Per-source rate limits stop one source from monopolizing resources, but are insufficient against many coordinated sources. Servers need at least two layers:

- **Per-source/per-identity limits:** Govern behavior of a single client, subnet, user, or tenant.
- **Global limits:** Protect aggregate server capacity, such as total in-flight requests, total queued bytes, total connections, and bandwidth.

~~~mermaid
flowchart TD
    A[Incoming request] --> B[Per-IP / subnet limit]
    B --> C[Per-account / tenant quota]
    C --> D[Per-operation cost limit]
    D --> E[Global concurrency / memory / bandwidth cap]
    E --> F[Accept for processing]
    B -->|Exceeded| X[Reject]
    C -->|Exceeded| X
    D -->|Exceeded| X
    E -->|Exceeded| X
~~~

When multiple server instances serve one tenant, quotas must be distributed consistently. Use a centralized rate limiter, per-instance quota leases, or split the aggregate budget into smaller per-instance slices. If each instance grants the full quota independently, effective aggregate rate scales with instance count.

When a rate limiter depends on a centralized data store, that store can become a bottleneck. Designs must balance accuracy, latency, availability, and behavior if the rate-limit service fails temporarily. Deciding fail-open vs. fail-closed depends on risk: payment or authentication endpoints may require stricter policy than public read endpoints.

## 11. Reject, Drop, or Delay?

How to respond upon exceeding quota depends on the protocol:

| Protocol/Context | Typical Behavior | Notes |
|---|---|---|
| HTTP over TCP | Return `429 Too Many Requests`, optionally with `Retry-After` | Do not send responses if the request was not safely parsed; cap response bodies. |
| Custom TCP protocol | Return small error code, close session, or apply backpressure | Both sides must agree on framing and retry semantics. |
| UDP request/response | Drop or return a small error datagram | Avoid large responses to unverified sources to prevent traffic amplification. |
| Internal queue | Reject enqueue or delay in a bounded queue | Unbounded queues merely shift the problem into memory exhaustion. |

Avoid sending ICMP errors or large responses for every rate-limited packet. That creates extra load or enables reflection/amplification. With connectionless UDP, silent drops are sometimes appropriate; clients need timeouts/backoff and must not retransmit infinitely.

With TCP, closing connections upon policy violations frees resources rapidly, yet servers should avoid generating heavy responses for throttled clients. With HTTP, a `429` response is helpful once the request has been parsed and the client/quota identified.

## 12. Example Policy Design

Consider a service accepting TCP requests and UDP telemetry:

| Layer | TCP API | UDP Telemetry |
|---|---|---|
| Edge | Cap SYN/new connection rate and total connections | Cap packet rate, byte rate, and datagram size |
| Pre-authentication | Cap login attempts, header size, and request duration | Cap unauthenticated datagrams; cookie challenge if creating sessions |
| Post-authentication | Request/user quota, concurrent requests, and sessions | Datagram/tenant quota, session count, and byte rate |
| Parser | Cap frame length, pending frames, and read deadline | Cap payload, format, and reassembly state |
| Server | Worker pool, queued bytes, and global concurrency | Receive queue, processing queue, and total bandwidth |
| Recovery | Backoff/reconnect; retry only when safe | Sequence numbers, drop policy, feedback, and backoff |

Policies must be tested against normal clients, slow clients, bursty clients, shared NAT sources, and distributed traffic from many addresses.

## 13. Monitoring and Tuning Quotas

Rate limits are only useful if their effects are observable. Monitor at minimum:

- Request/packet/byte rates per endpoint and quota key.
- Throttled counts, drop counts, and rejection reasons.
- New TCP connections, open connections, and application sessions.
- Payload/frame size percentiles and oversized rejections.
- Queue depth, queued bytes, worker saturation, and file descriptor usage.
- Error rates, p50/p95/p99 latency, and retry rates.
- Quota hit distribution across IPs, subnets, tenants, and accounts to detect NAT grouping or false positives.

Do not log every packet or full payload when rate-limited; that adds load, stores sensitive data, and turns logging into a DoS target. Use counters, histograms, sampling, and rate-limited event logs.

When adjusting quotas:

1. Measure the baseline of legitimate traffic.
2. Establish budgets for CPU, memory, network, and workers.
3. Set alert thresholds below hard limits.
4. Roll out in shadow/observe mode or to a small cohort if supported.
5. Watch false positives, latency, and rejection rates.
6. Tune per tenant/endpoint when evidence shows distinct workloads.
7. Retain global caps to protect the system even when per-source keys rotate or distribute.

## 14. Common Misconceptions

- **"Limiting by IP is enough."** NAT, IPv6 privacy addresses, and distributed sources mean per-IP limits can both falsely block users and be bypassed.
- **"UDP source IP is always trustworthy."** UDP source IPs can be spoofed; never use them as authenticated identity.
- **"Limiting requests/second stops large payloads."** Separate request size and byte rate limits are required.
- **"Limiting message size stops Slowloris."** Clients can still drip valid-sized frames slowly; read deadlines, minimum data rates, or proper timeouts are required.
- **"Limiting connections also limits concurrent requests."** One connection can multiplex many requests/streams; application-layer concurrency quotas are required.
- **"Token buckets automatically protect the whole cluster."** Local per-instance buckets can multiply quotas by instance count; shared state or distributed budgeting is required.
- **"Huge queues prevent dropped requests."** Unbounded queues exhaust memory and inflate latency; hard limits and backpressure are required.
- **"Returning UDP errors for every dropped packet is good."** Responses can be spoofed or amplified; dropping can be safer against unverified sources.
- **"SYN cookies solve all forms of DDoS."** They mitigate certain SYN flood cases, not global limits or upstream protection.

## Takeaways

Limit request rate, packet rate, byte rate, message size, connection counts, and application session counts independently. Pick appropriate quota keys: IP/subnet protects pre-authentication, while account/tenant suits post-authentication business quotas; watch out for shared NAT, IPv6 privacy addresses, and spoofable UDP source IPs. Use token buckets to control average rates and bursts, validate TCP frame bounds before allocating, keep UDP datagrams small to avoid fragmentation. Govern both unauthenticated connections and authenticated sessions, while enforcing global caps and bounded queues. When quotas are exceeded, pick reject, drop, or backpressure according to protocol; avoid amplifying responses. Monitor quota hits, latency, queues, memory, and false positives to refine policies.
