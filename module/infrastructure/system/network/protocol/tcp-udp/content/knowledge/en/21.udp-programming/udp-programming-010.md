# Designing Safe Responses and Rate Limiting

UDP does not establish a connection before sending datagrams. A server can receive packets from a previously unseen source address and reply immediately. While convenient for lightweight request-response services, this property introduces risks: attackers can spoof source addresses to make the server send replies to a victim, or send massive request volumes that exhaust bandwidth, CPU, memory, and socket queues.

A secure UDP service must control **who may receive responses**, **how large responses can be**, **how many requests are processed**, and **the egress transmission rate**. Controls must work together: source validation curbs spoofed replies; size and rate limits reduce amplification; congestion control protects the network; quotas and backpressure protect server resources.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, in the **UDP Programming** chapter. It focuses on safe response design, preventing UDP reflection/amplification, rate limiting, and diagnosing service behavior under overload.

## Objectives

After this lesson, you will be able to:

- Explain UDP reflection and amplification attacks.
- Distinguish source address spoofing, response amplification, and direct floods.
- Design source verification using cookies or challenge-response before sending large replies.
- Limit response sizes for unverified requests.
- Apply rate limiting per IP, prefix, session, account, and globally across the service.
- Understand token buckets, burst allowance, pacing, and backpressure.
- Distinguish anti-abuse rate limiting from congestion control.
- Design retry/backoff policies that avoid amplifying load when the network or server is failing.
- Monitor metrics and test limits in a controlled environment.

## 1. Why Must UDP Responses Be Controlled?

UDP has no transport handshake like TCP. The server receives a datagram along with a source IP address and port. The packet's source address is not cryptographic proof that the sender actually owns that address.

If a server replies immediately, several cases can occur:

- A legitimate client sends a request and receives a response.
- A client sends a request with a spoofed source address.
- An attacker sends requests spoofing a victim's source address; responses go to the victim.
- Many machines send requests concurrently, forcing the server to process and reply faster than its capacity.
- Small requests trigger large responses, making outbound reply traffic much larger than inbound request traffic.

A UDP server needs an explicit response policy. A safe default is to allocate minimal state and send minimal bytes before verifying the peer.

### The UDP Checksum Does Not Authenticate the Sender

The UDP checksum detects data corruption in transit according to IPv4/IPv6 rules. It does not prove a datagram came from a trusted user. A packet with a valid checksum can still carry a spoofed source IP address.

Likewise, source port and source IP are merely network-layer routing/endpoint identifiers. They do not replace application authentication, MACs, or cryptographic signatures.

## 2. Reflection and Amplification Attacks

A **reflection attack** occurs when an attacker sends requests to a UDP service with the source address spoofed as the victim's address. The server replies to the victim instead of the actual sender.

An **amplification attack** occurs when the response is larger than the request, causing a small volume of request traffic to generate a much larger volume of response traffic. Combined with reflection, many servers can be turned into traffic sources aimed at a victim.

~~~text
Attacker                 UDP service                  Victim
   |                          |                           |
   |-- small request -------->|                           |
   |   source = Victim        |                           |
   |                          |                           |
   |                          |-- large response -------->|
   |                          |                           |
   |                          |       Victim flooded      |
~~~

A request of just tens of bytes can trigger a response of hundreds or thousands of bytes if the service allows queries returning many records. The byte amplification factor then exceeds 1.

The amplification factor can be expressed simply as:

\[
A = \frac{\text{bytes response sent}}{\text{bytes request received}}
\]

In operational calculations, specify whether IP/UDP headers, Ethernet overhead, and retransmissions are included. An application-payload-only ratio can differ from the wire-bandwidth ratio.

Not every large response is an attack. Legitimate clients may need to download large payloads. Risk arises when a server sends large responses before verifying the source or without bounding replies per client.

## 3. Verifying the Source Before Sending Large Responses

The goal of source verification is to check whether the sender can actually receive packets sent to its claimed source address. A common approach with UDP is a challenge-response or stateless cookie.

### Simple Cookie Flow

1. Client sends a small `HELLO`.
2. Server generates a cookie from the source IP/port, a nonce, and a server secret.
3. Server returns a short cookie without allocating heavy state or sending large data.
4. Client echoes the cookie in its next request.
5. Server verifies the cookie; only then does it establish a session or send larger responses per policy.

~~~text
Client                                UDP server
  |                                        |
  |---- HELLO ---------------------------->|
  |                                        |
  |<--- COOKIE / CHALLENGE ----------------|
  |                                        |
  |---- HELLO + COOKIE ------------------->|
  |                                        |
  |          Server validates cookie       |
  |                                        |
  |<--- Response after validation ---------|
~~~

If an attacker spoofs a victim's address, the cookie goes to the victim. The attacker cannot easily complete the next step without receiving that cookie. The challenge must be small and designed not to cause significant amplification itself.

### What Properties Should a Cookie Have?

A stateless cookie can be constructed using an HMAC over canonicalized fields:

\[
cookie = HMAC_K(IP \parallel port \parallel nonce \parallel time\_bucket \parallel context)
\]

Where:

- `K` is a secret known only to the server.
- `IP` and `port` bind the cookie to the endpoint.
- `nonce` is a random value from the client or challenge.
- `time_bucket` bounds the validity window.
- `context` binds the cookie to the service, version, or request type.

The server verifies the cookie by recomputing the HMAC and comparing in constant time. Secrets must be protected and rotated on schedule. Cookies should be short-lived, narrowly scoped, and contain no sensitive data.

Binding to IP/port makes cookies harder to replay from another endpoint, though it can be inconvenient during NAT rebinding or client network switches. If the service supports connection migration, validate the new endpoint separately; never automatically trust a new address simply because it presents an existing session ID.

### Challenge-Response Is Not Full Identity Authentication

A cookie proves the sender can receive packets at the claimed endpoint during the challenge window. It does not prove user identity or data access permissions.

Even after validating the return path, the server must verify account credentials, tokens, or session keys before returning private data or executing state-changing actions.

## 4. Bounding Responses Before and After Verification

A practical policy divides requests into trust tiers:

| Request state | Appropriate response |
|---|---|
| Unverified source | Silent drop or small, fixed, non-sensitive response |
| Proven ability to receive challenge | Larger responses allowed within quota |
| Application-authenticated | Operations permitted per account roles and quotas |
| Expired session or failed auth | Concise rejection without leaking data or internal state |

For unverified requests, keep responses small and avoid replying with far more bytes than received. A conservative rule caps response payload at or below the request payload, or sends only a short challenge. This is a useful design heuristic rather than a protocol constant applicable to every service.

Some standard protocols define explicit amplification budgets. For instance, QUIC limits how much data a server may send to an unverified address under protocol rules. If designing a custom UDP protocol, define the pre-verification budget, byte accounting, and when the budget expands.

### Do Not Return Verbose Errors to Unauthenticated Requests

A large or informative error response can also act as a reflector. Before source verification, avoid sending stack traces, resource listings, session details, detailed version strings, or data that aids scanning.

If a request is malformed, the server can ignore it or return a concise error per policy. Silence is often preferable when a reply would amplify traffic or when packets show signs of spoofing.

## 5. Rate Limiting: Bounding Requests and Responses

Rate limiting caps how much work or traffic an entity can generate within a time window. For UDP services, apply multiple layers rather than limiting solely by IP.

Limiting dimensions may include:

- Source IP or network prefix.
- Verified session ID.
- Authenticated account or API key.
- Operation type or endpoint.
- Destination address or expensive resource group.
- Total throughput of the process and entire server cluster.

### Why Not Rate-Limit by IP Alone?

Many legitimate users can sit behind the same NAT and share one public IP address. An overly strict per-IP limit can accidentally block an entire office, university, or mobile network.

Conversely, attackers can spread requests across many IPs. Therefore, IP limits should be combined with global quotas, per-account/session limits, per-operation limits, and network-layer protections.

Prefix limits can curb bypassing via adjacent addresses, yet require caution with mobile networks, CGNAT, and large networks where many legitimate users share a prefix.

## 6. Token Bucket

Token bucket is a widely used algorithm for limiting average rates while allowing short bursts.

A bucket has:

- **Capacity `B`:** maximum tokens that can accumulate.
- **Refill rate `r`:** tokens added per second.
- **Cost `c`:** tokens consumed by one request or response.

On each request, the server checks the bucket. If enough tokens exist, it deducts them and processes the request. Otherwise, the server rejects, delays, or degrades the response per policy.

Available tokens at the current time can be modeled as:

\[
tokens = \min(B,\ tokens_{old} + r \times \Delta t)
\]

If a request costs one token, bucket capacity is 20, and refill rate is 5 tokens/second, a client can send a burst of up to 20 requests when the bucket is full; afterward, the sustained average rate stays around 5 requests/second.

### Token Bucket Pseudocode

~~~text
allow_request(key, now):
    bucket = buckets[key]
    elapsed = max(0, now - bucket.last_update)

    bucket.tokens = min(
        CAPACITY,
        bucket.tokens + elapsed * REFILL_RATE
    )
    bucket.last_update = now

    if bucket.tokens < REQUEST_COST:
        return false

    bucket.tokens -= REQUEST_COST
    return true
~~~

This is pseudocode. A real implementation must handle concurrency safely when multiple workers update the same bucket, use a monotonic clock, bound the number of tracked buckets, and evict inactive buckets.

### Cost by Request Type

Not all requests consume equal resources. A cache lookup can be cheap, whereas a compute-heavy query or database read can be expensive. Assign different costs by request type or expected response size.

| Request | Illustrative cost |
|---|---:|
| Public health check, small response | 1 token |
| Cached info lookup | 1 token |
| Complex query | 5 tokens |
| Large report generation | 10 tokens |

Costs must be tuned via benchmarks and server capacity measurements. Avoid a single uniform cost when requests vary widely in CPU, I/O, and bandwidth usage.

## 7. Multi-Tier Limits and Global Quotas

Per-client rate limits do not protect a server if millions of clients each send at low rates whose aggregate load overwhelms capacity. Apply limits at multiple tiers:

1. **Per-source:** limits per IP or prefix to dampen single-source floods.
2. **Per-session:** limits behavior of an authenticated session.
3. **Per-account/API key:** enforces usage-tier quotas.
4. **Per-operation:** protects CPU-heavy, database-heavy, or high-response operations.
5. **Global process:** caps total requests/responses within one process.
6. **Cluster/service:** caps total load across instances.
7. **Network edge:** firewalls, load balancers, or DDoS protection filtering traffic before it reaches the app.

When running multiple server instances, in-memory per-process buckets enforce independent limits per instance, multiplying total quota by instance count. If a cluster-wide quota is required, use distributed counters, gateways, or per-instance quota allocations. Distributed counters must trade off consistency, latency, and behavior when the quota store experiences failures.

### Concurrency and Queue Limits

Rate limits control arrival rate; concurrency limits control how many tasks execute simultaneously. Queue limits control how many requests wait in line.

A service might enforce:

- At most 100 concurrent executions for an operation type.
- A queue capped at 500 requests.
- Early rejection when the queue is full instead of buffering datagrams in memory.
- Per-request deadlines so expired work is dropped.
- Backpressure between the socket receiver and worker pool.

These numbers are illustrative only. Determine actual limits via load testing and real resource budgets.

## 8. Byte-Based Response Caps and Amplification Budgets

Limiting requests per second is insufficient if a single request can produce a massive response. The server must bound both request counts and outbound bytes.

Measures:

- Set per-request-type response caps.
- For unverified requests, send only small challenges.
- Track total response bytes per IP, session, account, and globally.
- Cap returned records; support pagination or cursors.
- Require clients to send follow-up requests for subsequent pages.
- Enable compression only after authentication and cap decompressed sizes.
- Never generate vastly larger responses solely from a small client-supplied parameter.

### Amplification Budget

The server can track:

\[
budget_{out} \leq \alpha \times bytes_{in}
\]

Where $\alpha$ is a factor chosen per protocol and verification state. For unverified requests, pick $\alpha$ near 1 or lower, or allow only small fixed-size challenges. Once the source is verified, the budget can expand per quotas and permissions.

Budgets must count actual bytes transmitted, including multi-datagram responses. Checking only individual packets allows a client to issue many small requests to exceed the overall budget.

## 9. Congestion Control and Pacing for UDP

Anti-abuse rate limiting and congestion control solve different problems.

- **Rate limiting** enforces policy quotas for clients, accounts, operations, or the service.
- **Congestion control** adapts sending rate to network conditions to prevent overload and share bandwidth fairly.
- **Pacing** spreads packets over time instead of emitting large bursts.

A UDP application sending unicast over the Internet must react to congestion. When loss or RTT rises, the sender may need to lower its rate, bitrate, or packets in flight. Do not blast at a fixed high rate relying solely on local socket send success.

Media applications can adapt bitrate and frame rate from feedback. Reliable data transfer over UDP requires well-designed congestion control and loss recovery. If you do not want to implement transport mechanics yourself, consider QUIC or another standard protocol.

### Pacing

Suppose a server is permitted to send 100 datagrams in one second. Sending all 100 datagrams at once creates a burst that can fill NIC or router queues. Pacing spreads them over time—roughly one datagram every 10 ms in an ideal example.

Pacing does not increase quota or alter total allowed bytes; it smooths traffic burstiness. Timers, OS schedulers, and packet sizes affect actual spacing.

### Retries Must Use Backoff

When a client receives no reply, retrying immediately in a tight loop can trigger a retry storm. When a server is already overloaded, retries add load and delay recovery.

A retry policy should include:

- Timeouts grounded in RTT or service characteristics.
- Exponential or progressive backoff.
- Random jitter so clients do not synchronize retries.
- A maximum retry count.
- An overall request deadline.
- An idempotency key or request ID to prevent duplicate execution.
- A cap on total concurrent requests awaiting ACKs.

Do not retry every datagram. Expired data, older telemetry superseded by fresh samples, or real-time media packets can be dropped rather than retransmitted.

## 10. Datagram Size and Resource Cost

Oversized datagrams can undergo IP fragmentation. Losing a single fragment prevents the entire datagram from being delivered after reassembly. Fragments can also be handled inconsistently by firewalls/NATs and consume reassembly memory.

Sizing payloads to PMTU and avoiding fragmentation are part of safe design. With a 1500-byte PMTU and base headers:

- IPv4: typical maximum UDP payload is 1472 bytes (1500 - 20 - 8).
- IPv6: typical maximum UDP payload is 1452 bytes (1500 - 40 - 8).

Tunnels, IPv4 options, or IPv6 extension headers reduce maximum payload further. Do not hard-code one size across all paths if your application traverses VPNs, cellular networks, or overlays.

Beyond bandwidth, every datagram consumes:

- CPU to parse headers and authenticate.
- Socket receive queue memory.
- Entries in session tables or duplicate caches.
- Worker slots and queue items.
- Database or cache I/O.
- Reassembly memory if the application chunks messages itself.

Limiting bytes alone is insufficient if a tiny request triggers an expensive computation. You also need cost-based quotas and concurrency limits.

## 11. Designing a Secure UDP Server Pipeline

A processing pipeline can be ordered to reject cheap bad requests before doing expensive work:

~~~text
UDP socket receive
       |
       v
Check datagram size and minimal header
       |
       v
Preliminary rate limit by source / prefix
       |
       v
Parse structure, version, length, and flags
       |
       v
Cookie / verify ability to receive replies
       |
       v
Authenticate session / MAC / permissions
       |
       v
Quotas by session, account, and operation
       |
       v
Concurrency limit + bounded queue
       |
       v
Process request
       |
       v
Response cap + amplification budget
       |
       v
Pacing / egress rate limit
       |
       v
Send response
~~~

Exact step ordering may vary by protocol, but the principle is to avoid heavy resource allocation before validating input and verifying the source. Cheap checks like datagram length and version belong before authentication; never deep-parse or allocate large buffers from an unvalidated length field.

### Do Not Hold State for Every Unverified Source

If every `HELLO` creates a session entry, an attacker can send millions of `HELLO` packets with spoofed addresses to exhaust memory. Stateless cookies let the server verify reply reachability without storing per-request state upfront.

Even after a client proves it can receive the challenge, the server must still enforce session creation quotas and timeouts. Source verification does not mean infinite trust.

## 12. Python Token Bucket Example

The following example illustrates a bucket keyed by client key. In a real service, combine per-source buckets with account, operation, and global quotas. The code focuses on the algorithm; it does not yet include thread-safety or distributed storage.

~~~python
import time

class TokenBucket:
    def __init__(self, capacity: float, refill_per_second: float):
        self.capacity = capacity
        self.refill_rate = refill_per_second
        self.tokens = capacity
        self.updated_at = time.monotonic()

    def allow(self, cost: float = 1.0) -> bool:
        now = time.monotonic()
        elapsed = max(0.0, now - self.updated_at)

        self.tokens = min(
            self.capacity,
            self.tokens + elapsed * self.refill_rate
        )
        self.updated_at = now

        if cost > self.tokens:
            return False

        self.tokens -= cost
        return True

bucket = TokenBucket(capacity=20, refill_per_second=5)

if bucket.allow():
    handle_request()
else:
    drop_or_reply_with_small_busy_signal()
~~~

Production considerations:

- Use a monotonic clock rather than wall-clock time to compute elapsed intervals.
- Protect bucket updates when shared across multiple threads or workers.
- Bound the number of keys in the bucket map and evict expired keys.
- Never allocate unbounded buckets keyed by random source ports.
- Do not send large error responses for rate-limited requests.
- Use a global limiter to protect the server when many sources send concurrently.

## 13. How to Respond When Rate-Limited

A server has several options when a request exceeds limits:

- **Silent drop:** send no response; suited when the source is unverified or a reply could be reflected.
- **Small busy/retry-after:** send a short notice to a verified peer including a wait duration.
- **Bounded queue:** use only when requests have remaining deadline and the queue has capacity.
- **Graceful degradation:** return less data, lower bitrate, or skip non-essential fields.
- **Quota rejection:** return a concise application error code to an authenticated account/session.

Do not let every dropped packet generate a large reply. If a client receives a busy signal, it must honor `retry-after` with jitter; otherwise, busy replies can trigger a fresh retry storm.

### Avoiding Response Loops

If two UDP services both reply to every unexpected packet, they can bounce traffic back and forth indefinitely. Response rules must restrict which packet types warrant replies. Never return errors for response packets, invalid control flags, or packets that are not valid protocol requests.

## 14. Monitoring and Alerting

Rate limiting is only effective when observable. Dropping packets without metrics makes it hard to distinguish attacks, buggy clients, and overly tight quotas.

Metrics to track:

| Metric | Meaning |
|---|---|
| UDP datagrams received/s | Inbound rate |
| Requests accepted/rejected | Processed request ratio |
| Responses sent/s and bytes/s | Egress load and amplification |
| Amplification ratio | Response-to-request byte ratio |
| Cookie challenges issued/validated | Effectiveness of source verification |
| Rate-limit drops by tier | Identifies which limit is firing |
| Queue depth and queue drops | Detects worker overload |
| CPU time by operation | Identifies expensive requests |
| Socket receive drops | Detects kernel/socket falling behind |
| Retry and timeout rates | Spots retry storms or path faults |
| Session creation/expiry | Detects abnormal session churn |
| Response p95/p99 | Tracks processing latency |

Metrics labeled by source IP can cause extreme cardinality. Do not put arbitrary IPs into unbounded metric labels. Use histograms, top-N tracking, sampling, or controlled logs, and protect identifying data per privacy policy.

### Distinguishing Network Floods from Application Overload

- If the NIC receives many packets yet the app falls behind, check NIC drops, kernel counters, and socket receive queues.
- If packet inflow is steady yet CPU spikes on one operation, inspect parsing, authentication, or query cost.
- If outbound bytes jump relative to inbound bytes, inspect amplification and response policies.
- If queues grow and p99 latency climbs, reduce concurrency or apply load shedding.
- If retries spike alongside timeouts, check client backoff and feedback handling.

## 15. Testing Limits in a Safe Environment

Testing should exercise both normal and failure behaviors without impacting shared networks.

Scenarios:

1. Legitimate client sends requests within quota and receives replies.
2. Unverified request receives only a small challenge.
3. Valid cookie is echoed back and the server grants access per policy.
4. Expired cookie or wrong endpoint is rejected.
5. One source exceeds its rate limit without exhausting queues.
6. Multiple concurrent sources trigger the global limiter.
7. Expensive requests hit concurrency bounds.
8. Full queue triggers controlled load shedding.
9. Client retries with backoff without creating synchronized bursts.
10. Large responses are bounded by the amplification budget.
11. Malformed datagrams or invalid lengths are rejected before large allocations.
12. Server restarts or key rotations do not allow stale cookies/sessions past expiration.

Use lab traffic generators, packet captures, and OS counters. Keep test rates low, test only on authorized hosts/networks, and watch for impact on other services.

### Inspecting with `tcpdump` and Wireshark

Capture UDP traffic:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w udp-service.pcap 'udp'
~~~

Useful display filters:

- `udp` — all UDP.
- `udp.port == 9000` — example service port.
- `udp.length > 1200` — datagrams with UDP length greater than 1200 bytes.
- `ip.src == 192.0.2.10` — example source in documentation range.
- `icmp` or `icmpv6` — inspect related network error messages.

In captures, compare request and response sizes, rates, destination addresses, challenge/response timing, and egress bursts. Packet captures cannot decode custom protocol sessions or cookies without a dissector.

## 16. Common Misconceptions

- **“The UDP checksum verifies the source address.”** False. Checksums detect data corruption per protocol rules and do not authenticate sender identity.
- **“IP-based rate limiting alone is enough.”** False. NAT groups many users behind one IP and attackers can distribute sources; multi-tier quotas are needed.
- **“A cookie proves the user is logged in.”** False. A cookie challenge only proves packet reachability at the bound endpoint; application authentication is still required.
- **“A small request with a large response is always safe.”** False. Large responses before source verification enable amplification.
- **“Rate limiting replaces congestion control.”** False. Rate limiting enforces quota policy; congestion control adapts to network state.
- **“Increasing queue size helps the server survive any burst.”** False. Unbounded queues increase memory usage and latency; queues must be bounded with load shedding.
- **“Dropping packets is enough to prevent overload.”** False. If deep parsing, allocation, or queries happen before dropping, resources are already spent.
- **“Immediate retries make requests succeed faster.”** False. Synchronized retries can create storms and slow down service recovery.
- **“Pacing limits total requests.”** False. Pacing spreads transmission times; quotas/rate limiters cap total rate or work volume.
- **“Source verification means unlimited responses are safe.”** False. Quotas, response caps, authentication, and congestion control are still required.

## 17. Self-Check

**Question 1:** How does a UDP reflection attack work?

**Answer:** An attacker sends requests to a UDP server with a spoofed source address belonging to the victim. The server sends replies to the victim, turning the server into a reflector.

**Question 2:** Why are small requests triggering large responses risky?

**Answer:** It creates amplification: an attacker sends few bytes while causing the server to emit many bytes to the victim. Multiple reflectors can aggregate into a large flood.

**Question 3:** What does a cookie challenge verify?

**Answer:** It tests whether the client can receive packets at its claimed address/port. It does not authenticate user identity or data permissions on its own.

**Question 4:** Why should limits be applied across multiple tiers instead of IP alone?

**Answer:** One IP can represent many users behind NAT, while an attacker can spread across many IPs. Session/account/operation and global quotas protect distinct layers of the service.

**Question 5:** What does a token bucket allow that a fixed-interval limit expresses less cleanly?

**Answer:** It permits short bursts up to bucket capacity when tokens are available, while keeping the long-term average rate capped at the refill rate.

**Question 6:** How do rate limiting and congestion control differ?

**Answer:** Rate limiting enforces usage quotas or policy; congestion control adapts sending rate to network conditions to avoid overload and share bandwidth.

## Takeaways

A UDP server can reply to a datagram with no transport handshake, so it must guard against source spoofing, reflection, and amplification. Use small cookies/challenges to verify reply reachability before sending large payloads; bound responses by byte count and quota; apply rate limits per source, session, account, operation, and globally. Token buckets control bursts and average rates, while concurrency and queue limits protect CPU and memory. Rate limiting does not replace congestion control: UDP unicast over the Internet still requires pacing and congestion responsiveness. Retries must use backoff, jitter, deadlines, and retry caps. Monitor requests, responses, outbound bytes, amplification ratios, queue drops, and latency to tune policies with real measurements.
