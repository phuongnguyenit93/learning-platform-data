# Impact of DNS and TLS Handshakes on Latency and Resources

In the **RUNTIME_RESOURCE_MANAGEMENT** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits across their lifecycle; and monitor JVM/container metrics to resolve bottlenecks or leaks. A network request typically passes through several phases before the application receives its first byte of data: domain name resolution, TCP setup, TLS negotiation, and only then application-protocol exchange.

Both DNS and TLS handshakes can increase latency, CPU, memory, and held resource counts. Slow DNS stalls threads while waiting for an address to connect to; TLS handshakes require round trips, cryptographic operations, and certificate verification; each new connection can allocate another socket, FD, ephemeral port, kernel buffer, and TLS state. Opening a new connection per request repeats these costs continuously. Connection pooling, DNS caching, session resumption, deadlines, and concurrency limits help control these costs, provided they are configured according to the semantics of the client, resolver, and JDK in use.

## 1. Phases Before Receiving Application Data

A new HTTPS request typically follows this sequence:

```text
Request
  |
  v
DNS resolution (hostname -> IP addresses)
  |
  v
TCP connect (SYN / SYN-ACK / ACK)
  |
  v
TLS handshake (ClientHello, certificate, key agreement, Finished)
  |
  v
Application protocol (e.g., HTTP request/response)
```

Not every request executes the entire chain. If a client reuses an open connection, DNS/TCP/TLS do not repeat for each request. If a resolver holds a cache hit, DNS lookup returns from cache. If a TLS session is resumed, the handshake can be shorter than a full handshake.

### Total Time Model

An approximate model for a new connection:

\[
T_{first\ response} \approx T_{DNS} + T_{TCP} + T_{TLS} + T_{application}
\]

If the request must wait on a connection pool:

\[
T_{request} \approx T_{pool\ wait} + T_{new\ connection\ (if\ needed)} + T_{application}
\]

This is a diagnostic decomposition model, not strictly linear additive intervals. Some clients perform lookup/connect in parallel with other work; DNS caches can make `T_DNS` tiny; proxies, service meshes, and load balancers can add their own phases.

## 2. What Does DNS Do?

DNS (Domain Name System) maps hostnames to address information and related records. For typical TCP clients, the application needs an IP address to connect to the endpoint.

Example:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

InetAddress[] addresses = InetAddress.getAllByName("api.example.com");
for (InetAddress address : addresses) {
    System.out.println(address.getHostAddress());
}
```

`getAllByName()` can return multiple IPv4/IPv6 addresses. The resolver may read from JVM cache, hosts file, OS resolver, local caching resolver, or upstream DNS servers depending on environment. One API call does not guarantee a DNS packet actually leaves over the network.

### DNS Is More Than a Simple Lookup

Latency can stem from:

- Cache misses in the JVM or OS.
- Slow or unresponsive local resolvers.
- Slow, timed-out, or retrying upstream DNS servers.
- Multiple A/AAAA records and address selection policies.
- Search domains, split-horizon DNS, or internal service discovery.
- Container/VPC networking or policies blocking UDP/TCP 53.
- Negative lookups caused by invalid hostnames or unpublished records.

A slow DNS lookup occupies a worker thread while waiting. If many concurrent requests need an uncached hostname at once, they can cause a lookup storm that exhausts workers or cascades latency.

## 3. Measuring DNS Resolution Time in Java

Elapsed time can be measured around the resolution API:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

long started = System.nanoTime();
try {
    InetAddress[] addresses = InetAddress.getAllByName("api.example.com");
    recordDnsLookup(System.nanoTime() - started, addresses.length, "success");
} catch (UnknownHostException error) {
    recordDnsLookup(System.nanoTime() - started, 0, "failure");
    throw error;
}
```

`System.nanoTime()` is suitable for measuring elapsed time. This metric captures total API call duration, including cache and resolver effects; it does not distinguish a JVM cache hit, an OS cache hit, or an actual network DNS query. Separating deeper sub-phases requires resolver instrumentation, a custom DNS client, or network telemetry.

### Avoid Unfiltered Logging of All Hostnames

Hostnames can embed tenant names or internal data. Metrics should use normalized destination classes/service names rather than unbounded high-cardinality labels like arbitrary request hostnames. Error logs should include enough diagnostic detail without exposing tokens, query parameters, or sensitive data.

## 4. DNS Caching and TTL

DNS records carry a TTL at resolvers, yet the JVM can also cache resolution results. In Java, `InetAddress` applies positive and negative caches via security properties:

- `networkaddress.cache.ttl`: cache duration for successful resolutions.
- `networkaddress.cache.negative.ttl`: cache duration for failed resolutions.

Default values and enforcement depend on the JDK, security configuration, and runtime. These are Java security properties; do not assume they are standard `-D` system properties. Check the documentation of your specific JDK/vendor before changing them.

### Caching Too Long

Excessive positive caching can keep the JVM using stale addresses after DNS records change, such as during service failover or endpoint migration. New requests may attempt to connect to backends that are no longer serving.

### Caching Too Briefly

Overly short caches increase resolver lookups, creating DNS load and added latency. If many instances expire caches simultaneously, they can query the resolver in a synchronized burst.

### Negative Caching

Negative caching prevents hammering resolvers for nonexistent hostnames or failing lookups. However, if negative cache TTL is too long, newly created hostnames or recovered records can continue failing inside the JVM for the cache window. Balance resolver protection against recovery speed.

### DNS TTL and JVM Cache Do Not Necessarily Match

The JVM resolver cache can hold entries per its own security property while recursive resolvers cache by record TTL. A record's TTL expiring on the DNS server does not guarantee every JVM re-queries immediately. When operating service discovery, understand the entire cache chain: application/client, JVM, OS/local resolver, recursive resolver, and authoritative DNS.

## 5. DNS Changes Do Not Migrate Already-Open Connections

DNS lookups primarily affect selecting an address when opening a new connection. An already `ESTABLISHED` TCP connection stays bound to the old peer IP even after DNS records change.

This has two consequences:

- Pools holding connections too long can keep sending requests to old backends after DNS cutover.
- Lowering DNS TTL does not force open connections to close or reconnect.

To follow DNS backend updates, combine TTL/caching with connection maximum lifetime, idle eviction, health validation, and draining policies. Closing connections actively serving requests causes errors; pools should stop lending old connections to new requests and retire them after leases complete.

### DNS Round-Robin Does Not Guarantee Balanced Load

DNS can return multiple addresses, yet clients/resolvers may cache and sort results per their own policies. If every JVM caches the same ordering or pools connect only to the first address, traffic becomes skewed. Check how clients select addresses, handle retry/failover, and distribute endpoints across connection pools.

Never replace hostnames with IP literals merely to bypass DNS if the endpoint uses TLS. Hostnames are normally required for SNI and certificate name verification; IP literals are valid only when certificates and TLS config are explicitly issued for that IP.

## 6. DNS Timeouts and Standard API Limitations

`InetAddress.getByName()` and `getAllByName()` are synchronous APIs. Java SE does not provide a direct portable timeout parameter on these methods. `Socket.connect(endpoint, timeout)` bounds the socket connect phase, yet if the hostname resolves before connect runs, DNS duration falls outside the connect timeout.

Example:

```java
InetSocketAddress endpoint = new InetSocketAddress("api.example.com", 443);
socket.connect(endpoint, 3_000);
```

Constructing `InetSocketAddress` with a hostname may perform name resolution before `connect()` is invoked. Thus `3_000` must not be treated as an overall deadline covering DNS, TCP, and TLS.

### Controlling DNS Latency

- Use resolvers/clients with async APIs and explicit timeouts if the application needs dedicated DNS timeouts.
- Configure timeouts/retries in local resolvers or DNS infrastructure per operational policy.
- Use reasonable caching and avoid overly long positive/negative caches relative to failover needs.
- Never run blocking DNS lookups on event loops or latency-critical threads.
- Bound lookup concurrency and prevent retry storms.
- Enforce an overall deadline at the request layer and pass remaining budget to subsequent phases.

Do not wrap `InetAddress.getAllByName()` in a `Future`, time out the caller, and assume the lookup stopped. The thread performing the lookup can stay blocked inside the resolver; canceling the future does not guarantee aborting the native/system resolver call.

## 7. What Is a TLS Handshake?

The TLS handshake is the process where client and server negotiate security parameters before exchanging encrypted application data. Handshakes typically perform:

- Negotiating TLS version and cipher suite.
- Selecting the application protocol via ALPN, such as HTTP/2 or HTTP/1.1.
- Exchanging key material and deriving traffic keys.
- Server sending its certificate chain for client identity verification.
- Client verifying the chain, hostname, and trust policy.
- With mutual TLS (mTLS), server also requesting a client certificate and verifying the client.
- Both sides confirming handshake completion via Finished messages.

TLS does not replace TCP. With TCP + TLS, the TCP connection must be established first, and then the TLS handshake runs over that socket.

## 8. Handshake Steps and Round Trips

Conceptually, a TLS 1.3 full handshake typically proceeds as:

1. Client sends `ClientHello`, including supported versions, key share, SNI, and ALPN if present.
2. Server selects parameters and sends `ServerHello`.
3. Server sends encrypted handshake messages, including certificate and proof of private key possession where needed.
4. Client verifies the certificate, completes key agreement, and sends Finished.
5. Server verifies Finished; both sides can exchange application data.

A standard TLS 1.3 full handshake can complete in one network round trip after TCP connect. A TLS 1.2 full handshake typically requires more round trips (commonly two), depending on cipher suite and implementation. This is a general description; proxies, mTLS, certificate exchanges, packet loss, and network behavior can alter actual timings.

### How Does RTT Affect Latency?

If network RTT is 80 ms, a handshake needing one extra round trip adds roughly 80 ms of minimum network wait latency—before counting CPU, certificate verification, retransmissions, and scheduling. Across cross-region paths, RTT can dominate cryptographic computation cost.

Do not look solely at CPU when investigating TLS latency. Separate network wait time, certificate verification, key exchange, queueing, and handshake concurrency.

## 9. SNI, Hostname Verification, and Certificate Chains

**SNI (Server Name Indication)** tells the server which hostname the client intends to reach right inside ClientHello. One IP can host multiple domains/certificates; the server uses SNI to select the right virtual host.

**Hostname verification** checks that the hostname the application intends to connect to matches an identity in the certificate (SAN). **Certificate path validation** verifies the chain leads to a trust anchor and satisfies validity/policy constraints.

These three play distinct roles:

- DNS finds IP addresses for a hostname.
- SNI sends the intended hostname to the TLS server to select configuration.
- Hostname verification checks whether the certificate represents the hostname the client expects.

Never disable hostname verification or trust validation to bypass DNS/certificate errors. Never hard-code an IP and skip hostname checks when certificates are issued for DNS names. With raw `SSLSocket`, applications must configure the protocol's endpoint identification algorithm (e.g., HTTPS) if the API/client does not perform hostname verification automatically.

### Long Certificate Chains and Validation Cost

Chains with many certificates, large keys, or expensive algorithms increase bytes transferred, parse/verify CPU, and allocations. Certificate validation may check validity periods, key usage, signature chains, and policies. Revocation checks (OCSP/CRL) can add network dependencies depending on configuration/provider; not every client performs them identically.

## 10. ALPN and Application Protocol Selection

ALPN lets client and server negotiate the application protocol during the TLS handshake, such as HTTP/2 (`h2`) or HTTP/1.1 (`http/1.1`). The ALPN outcome affects connection reuse and concurrency:

- HTTP/1.1 typically has per-connection request concurrency limits/strategies depending on the client, often using multiple connections in a pool.
- HTTP/2 supports multiple concurrent streams over one connection, reducing the need for many TCP/TLS connections while requiring stream concurrency and flow-control management.
- If ALPN fails to negotiate the desired protocol, the client may fall back or fail per configuration.

Never assume using HTTPS yields identical connection counts across all requests. Monitor the negotiated protocol, connection pool behavior, and client stream limits.

## 11. CPU Cost of TLS Handshakes

A handshake can require:

- Key agreement such as ECDHE or version/cipher-appropriate mechanisms.
- Signature verification of the certificate chain.
- Hashing, MACs, and derivation of session/traffic keys.
- Processing certificates, extensions, and policies.
- For mTLS, additional client-side certificate/key operations.

These operations consume CPU and can allocate memory. Cost depends on CPU instruction support, algorithms, key sizes, providers, chain lengths, and session resumption. A server receiving many new connections at once can experience CPU spikes even when application request rates are moderate.

### Handshake Storms

Deployments, DNS failovers, pool evictions, or network flaps can cause many clients to open new connections simultaneously. Each new connection must perform TCP connect and usually a TLS handshake. Without bounded handshake concurrency, CPU, FDs, ephemeral ports, and memory can spike sharply.

Mitigations:

- Reuse connections via pools when appropriate.
- Bound concurrent new connections/handshakes.
- Use jitter on reconnects and retries.
- Avoid draining/closing the entire pool simultaneously on transient errors.
- Warm up at a controlled rate after deploys/failovers.
- Monitor handshake duration, failures, and CPU per destination.

## 12. Memory and Native Resource Cost of TLS

A TLS connection can retain:

- TCP socket and file descriptor.
- Kernel send/receive buffers.
- TLS session state and negotiated parameters.
- Certificate/session objects and cryptographic state.
- Record buffers in heap or direct/native memory depending on implementation.
- Application buffers and HTTP protocol state.
- Pool entries, timers, and references to the connection owner.

A pool with thousands of connections can hold substantial memory even when most connections are idle. Connection limits must therefore be sized from memory budgets, FD limits, and downstream capacity—not thread count alone.

### Estimating Connection Memory

\[
M_{network} \approx N_{connections} \times (M_{socket} + M_{TLS} + M_{application})
\]

This is an approximate sizing model. Kernel buffers may allocate dynamically/autotune and do not necessarily live in Java heap; TLS providers may use heap/direct/native allocations. Measure RSS, native memory, and retained heap under real workloads to calibrate.

## 13. Session Resumption Reduces Handshake Cost

TLS session resumption lets client/server reuse prior session info to reduce work on subsequent handshakes. Exact mechanisms differ between TLS 1.2 session IDs/tickets and TLS 1.3 PSK/session tickets.

Potential benefits:

- Fewer round trips on some resumed handshakes.
- Reduced or skipped parts of certificate/key-exchange work.
- Lower CPU and latency for new connections.

Session resumption does not eliminate TCP connect; DNS and TCP may still run when creating a new socket. Resumption also depends on session cache/ticket lifetimes, server cluster ticket sharing, client/provider behavior, and security policies.

### 0-RTT in TLS 1.3

TLS 1.3 can support early data (0-RTT) when resuming sessions. Early data carries replay risks because attackers can replay it in certain scenarios. Use it only for replay-safe operations or with proper anti-replay/idempotency protections; never send non-idempotent transactions/side effects just to shave off an RTT.

## 14. DNS, TCP, and TLS Must Be Measured Separately

Measuring total request latency hides which phase dominates time. Break down:

| Phase | Metric | Abnormal Sign |
|---|---|---|
| DNS | Resolution duration, failures, returned address count | Slow lookups, timeouts, NXDOMAIN, or stale addresses |
| Pool | Acquire wait, active/idle/pending | Pool exhaustion or low connection reuse |
| TCP connect | Connect duration/failures | SYN timeouts, refused, routing, or ephemeral port issues |
| TLS | Handshake duration, failures, protocol, resumed/full | Certificate/hostname errors, CPU spikes, or high RTT |
| Application | Time to first byte, response duration | Slow server, queueing, or dependency latency |
| Close/evict | Connection lifetime, close reason, stale count | High churn, leaks, or idle timeout mismatch |

Metrics should include percentiles (p50/p95/p99), error rates, and breakdowns by destination/protocol. Avoid unbounded hostname or certificate serial labels that inflate cardinality.

### JFR and TLS Diagnostics

JFR can provide socket/network and TLS-related events depending on JDK/provider/configuration. Event names and detail levels vary by version. When diagnosing JSSE, `-Djavax.net.debug=ssl,handshake` records handshake traces, but produces heavy log volume and can expose sensitive metadata/internal details. Enable only temporarily, narrowly scoped, and per operational policy.

## 15. Overall Deadline for DNS, Connect, and TLS

A request has a 2-second deadline. If DNS takes 700 ms, TCP connect takes 500 ms, and TLS handshake takes 600 ms, only ~200 ms remain for the application exchange. If each phase gets an independent 2-second timeout, total elapsed time can exceed the deadline several times over.

Use a monotonic deadline and compute remaining time before each phase:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class Deadline {
    private final long endNanos;

    Deadline(Duration budget) {
        this.endNanos = System.nanoTime() + budget.toNanos();
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    int remainingMillisCeiling() {
        long nanos = remainingNanos();
        if (nanos == 0) return 0;
        return (int) Math.min(Integer.MAX_VALUE,
            Math.max(1L, TimeUnit.NANOSECONDS.toMillis(nanos) + 1));
    }
}
```

This example illustrates deadlines using `System.nanoTime()`. Production code should validate positive budgets and upper bounds to prevent nanosecond addition overflow. `remainingMillisCeiling()` rounds up so a tiny remaining interval never becomes timeout `0` (which means infinite in some socket APIs); callers must still verify the deadline has not already expired before starting operations.

Pass remaining time to the resolver/client, `Socket.connect`, TLS read/handshake, and application calls as supported by APIs. If a synchronous DNS API lacks timeout support, passing milliseconds to `Socket.connect` alone cannot turn the overall deadline into a hard guarantee.

## 16. TLS Handshake with SSLSocket

The following example separates TCP connect timeout from TLS handshake and enables HTTPS hostname verification:

```java
import java.net.InetSocketAddress;
import java.net.Socket;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;

String host = "api.example.com";
int port = 443;

try (Socket tcp = new Socket()) {
    tcp.connect(new InetSocketAddress(host, port), 3_000);
    tcp.setSoTimeout(5_000);

    try (SSLSocket tls = (SSLSocket) SSLContext.getDefault()
            .getSocketFactory().createSocket(tcp, host, port, false)) {
        SSLParameters parameters = tls.getSSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");
        tls.setSSLParameters(parameters);
        tls.startHandshake();
        communicateSecurely(tls);
    }
}
```

The outer scope owns the TCP socket; the inner scope owns the TLS wrapper with `autoClose=false`, so it does not close TCP on behalf of the owner. When the inner scope exits, the outer scope closes the underlying socket. `SO_TIMEOUT` bounds each individual blocking read involved, including reads during the handshake; it is not a precise overall deadline for the entire handshake if multiple waits occur. In production clients, prefer HTTP/TLS APIs with explicit timeouts/deadlines and configured hostname verification.

### Never Disable Certificate Verification

If a handshake fails due to hostname mismatch, trust chain, expiry, or SNI, fix the DNS/certificate/trust configuration. Never disable endpoint identification or trust manager validation just to "get the connection working," as that removes server identity verification.

## 17. Connection Pooling Eliminates Repeated DNS and TLS

When a client maintains persistent connections, subsequent requests reuse open TCP/TLS sessions and skip fresh DNS/TCP/TLS handshakes per request. This is usually the most effective way to lower latency and CPU when the protocol supports reuse.

A pool must manage:

- Maximum total connections and per destination.
- Acquisition timeout and pending borrower limits.
- Idle timeout, maximum lifetime, and validation.
- Eviction when peers close, certificates/policies change, or DNS endpoints shift.
- HTTP/2 stream concurrency and flow control if using multiplexing.
- Shutdown/draining when the client/service stops.

### Undersized vs. Oversized Pools

- Undersized pool: requests wait for leases even while CPU and network still have spare capacity.
- Oversized pool: increases FDs, kernel buffers, TLS state, and concurrent downstream load; idle connections pin memory.
- Overly long pool lifetime: connections stick to old backends after DNS updates or server rotations.
- Overly short pool lifetime: causes connection churn, repeated DNS lookups, and repeated TLS handshakes.

Size pools using latency, concurrency, server limits, FD/memory budgets, and load tests.

## 18. DNS Failover and Connection Pool Draining

When DNS changes due to failover or rollout, existing connections do not automatically move to new IPs. A controlled draining strategy:

1. Resolver/client starts receiving new addresses once cache policy allows.
2. Pool stops opening new connections to the old endpoint once determined it is no longer selected.
3. Old connections are not handed to new requests once marked stale/draining.
4. Requests currently using old connections finish within deadlines or cancel per policy.
5. Once leases finish, the pool closes old sockets and frees FDs/TLS state.
6. New connections open to the new endpoint with rate limits/jitter to avoid a handshake storm.

Do not abruptly close all active connections simply because a DNS record changed; doing so fails in-flight requests and creates a reconnect spike. Health checks and server-side drain signals are usually more effective than relying solely on TTL.

## 19. Retrying DNS/Connect/TLS and Retry Storms

DNS failures, connect timeouts, and TLS handshake failures have different causes; retry policies must distinguish them.

- DNS `NXDOMAIN` should generally not be retried aggressively for the same invalid hostname; negative caching and backoff reduce resolver load.
- DNS `SERVFAIL` or timeouts may be transient; retry with backoff/jitter and total caps.
- Connect refused may indicate the server is not listening or the endpoint is wrong; rapid retries cannot fix misconfiguration.
- Connect timeout may stem from network drops or server overload; synchronized retries escalate SYN and connection pressure.
- TLS certificate/hostname failures usually indicate misconfiguration/identity issues; repeated retries do not fix them and can mask outages.
- TLS handshake timeouts may result from slow peers or networks; retries require deadlines and caps.

Never retry operations with side effects unless you know whether the server received/processed the request. Use idempotency keys or safe semantics. All retries must stay within the overall deadline and apply exponential backoff with jitter.

## 20. Limiting Concurrency for DNS Lookups and TLS Handshakes

A deployment or failover can cause many workers to resolve hostnames and open TLS connections simultaneously. Unbounded concurrency can trigger:

- DNS query bursts overloading resolvers.
- CPU spikes from certificate validation/key agreement.
- Rapid climbs in FDs and ephemeral ports.
- Kernel/TLS buffers consuming memory.
- Executor queue growth as threads wait on resolvers/connects/handshakes.
- Downstream request floods once connections finish opening.

Controls:

- Use bounded connection pools and pending acquire limits.
- Limit concurrent connection creation/handshakes via semaphores or client pools.
- Warm up in batches with jitter.
- Cache DNS per policy rather than issuing per-request lookups unnecessarily.
- Set per-destination rate limits and retry budgets.
- Apply request-layer admission control when pools/resolvers/dependencies overload.

Do not share one single network-wide semaphore when destinations have different capacities. Per-destination/service limits prevent one slow backend from starving capacity for healthy backends.

## 21. TLS Session Caches and Lifecycle

`SSLContext` holds TLS configuration and can manage session contexts/caches per provider. Reusing an appropriately scoped `SSLContext` across clients helps utilize session resumption better than recreating contexts per request.

`SSLSessionContext` provides APIs such as `setSessionCacheSize()` and `setSessionTimeout()` to tune caches per provider/JDK. Read the JSSE documentation for your target version; session tickets, cluster-wide cache sharing, and resumption capabilities depend on servers and providers.

Never log `SSLSession` internals or TLS secrets. Do not share an SSLContext across tenants with different trust/key policies if that blurs security boundaries. When certificates or trust policies change, plan context/pool rotation and lifecycle-based connection draining.

## 22. Observing DNS and TLS in Production

Collect:

| Metric | Interpretation |
|---|---|
| DNS resolution duration p50/p95/p99 | Separate slow lookups from TCP/TLS phases |
| DNS failure/negative results | Detect resolver/record/service discovery faults |
| Resolved address count/family | Inspect A/AAAA results and endpoint selection |
| Connect duration/failures | Measure TCP handshake and route/server availability |
| TLS handshake duration | Measure TLS negotiation and validation |
| TLS version/cipher/ALPN | Identify negotiated protocols |
| Full vs resumed handshakes | Measure session resumption effectiveness if exposed by client/provider |
| Certificate validation failures | Catch expiry, trust, or hostname mismatches |
| New connection rate | Detect connection churn/handshake storms |
| Pool acquire wait/idle/active | Catch pool exhaustion or poor reuse |
| CPU per connection/handshake | Detect crypto CPU saturation |
| Open FDs, RSS, direct/native memory | Track off-heap resources |
| Request time to first byte | Compare total time to first response |

Not all Java clients expose full DNS/TLS metrics out of the box. Wrappers, event listeners, JFR, client-specific instrumentation, or proxy/service mesh telemetry may be needed. Record JDK version, TLS provider, client library, and network path when comparing numbers.

### Selective JSSE Debugging

`-Djavax.net.debug=ssl,handshake` helps inspect handshake messages and negotiation failures in diagnostic environments. Never leave it enabled broadly or long-term in production without assessing log volume, performance impact, and sensitive content. Disable it once sufficient evidence is collected.

## 23. Workflow for Investigating Slow HTTPS Requests

1. **Measure total latency:** identify p50/p95/p99 and affected destinations.
2. **Isolate pool wait:** did requests wait for a connection lease or open a new connection?
3. **Measure DNS:** lookup API latency, resolver errors, cache policy, and returned addresses.
4. **Measure TCP connect:** timeouts/refused, routing, SYN retransmissions, ephemeral ports, and server accept capacity.
5. **Measure TLS:** handshake duration, version, cipher, ALPN, full/resumed, certificate chain, and hostname validation.
6. **Inspect CPU:** crypto CPU, GC, container throttling, and handshake concurrency.
7. **Inspect memory/FDs:** socket counts, pool sizes, kernel/native buffers, direct memory, and open FDs.
8. **Inspect reuse:** connection lifetime, idle timeouts, stale connections, and DNS rotation.
9. **Inspect retries:** retry counts, backoff, duplicate operations, and remaining deadlines.
10. **Load test:** warm/cold DNS caches, new/full TLS handshakes, resumed handshakes, connection reuse, and failover bursts.

Never conclude DNS is slow purely from `SocketTimeoutException`; the timeout could occur during TCP read/connect or TLS handshake. Log the exact phase and correlate by request/connection ID.

## 24. Integrated Example: High-Rate Client Calling an HTTPS Service

A service handles 2,000 requests/second to an internal API. Its initial design created a new `SSLSocket` per request. Every request had to resolve DNS, connect TCP, run a TLS handshake, verify certificates, and then send an HTTP-like payload. During deploys, all instances started together and opened new connections; CPU spiked, DNS resolvers got hit with bursts, and p99 latency surged.

Improved design:

1. Use an HTTP client supporting connection pooling and TLS session resumption.
2. Maintain an `SSLContext` with an appropriate lifecycle to leverage session caches.
3. Configure DNS caching matching failover requirements and the actual resolver chain.
4. Set connection maximum lifetime/idle timeouts to refresh endpoints after DNS changes.
5. Bound concurrent connection creation and warm up in batches with jitter.
6. Set connect timeouts, request deadlines, and dependency timeouts using remaining time budgets.
7. Monitor DNS/connect/TLS/pool wait separately rather than only total request duration.
8. Use idempotency/backoff for retries; never blindly retry certificate errors.
9. Size pool limits from FDs, memory, downstream capacity, and HTTP protocol.
10. During failovers, drain old connections controllably instead of closing all at once.

Load tests should cover cold starts, warm caches, full handshakes, resumed handshakes, connection reuse, DNS record rotation, and downstream failures. Measure throughput, p99, CPU, heap/RSS, FDs, handshake rate, and resolver query rate.

## 25. Key Takeaways

- DNS resolves hostnames to addresses; a resolver call may hit JVM/OS caches or query the network.
- `InetAddress.getAllByName()` is blocking and Java SE offers no direct portable timeout parameter on it.
- `Socket.connect(timeout)` must not be treated as an overall deadline including DNS if name resolution runs before connect.
- The JVM maintains its own DNS positive/negative caches; JVM TTLs and recursive resolver TTLs are separate layers.
- DNS updates affect new connections; already-open connections do not switch to new IPs automatically.
- TLS handshakes negotiate versions/ciphers/ALPN, verify certificates, and derive traffic keys; they add RTT, CPU, and memory costs.
- SNI lets servers select virtual hosts; hostname verification verifies certificates match hostnames; never disable validation to mask errors.
- TLS 1.3 full handshakes typically need fewer round trips than TLS 1.2 full handshakes; exact numbers depend on protocol, provider, and network.
- Session resumption reduces part of TLS cost without skipping TCP connect; 0-RTT carries replay risk.
- Connection pooling eliminates repeated DNS/connect/handshakes, yet requires lifetimes/eviction to handle DNS rotation and stale endpoints.
- Handshake storms can spike CPU, FDs, ephemeral ports, kernel/TLS buffers, and executor waits.
- Monitor DNS, pool waits, TCP connects, TLS handshakes, application latency, and resource counts separately; enforce overall deadlines, backoff, and concurrency limits.

DNS and TLS handshakes make up a major portion of connection establishment cost. By measuring each phase separately, configuring sensible caches and deadlines, reusing connections, leveraging session resumption, and bounding handshake concurrency, applications reduce latency and CPU/memory pressure while preserving TLS authentication and failover resilience.
