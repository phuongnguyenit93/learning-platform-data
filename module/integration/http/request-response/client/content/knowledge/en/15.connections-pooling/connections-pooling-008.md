# DNS Caching, Service Address Changes, and Long-Lived Connections

An HTTP client calling `https://inventory.example` at 09:00 might resolve DNS to `192.0.2.10`. By 09:05, a new version rolls out and DNS now points to `192.0.2.20`. Yet a request at 09:10 can still travel over an **existing TCP/TLS connection retained in the pool to the old address**, even after the DNS record's TTL has expired. Conversely, even if the old connection closed, the client might still open new connections to the old IP due to **DNS caches in the JVM, resolver, or OS** not having refreshed yet.

These two phenomena are often lumped together as "DNS cache isn't working," leading to the wrong remedies: merely lowering DNS TTL, blindly raising `maxConnections`, or retrying endlessly. To handle this properly, distinguish **hostname resolution**, **address selection during connection creation**, **connection reuse**, and **old-address draining/cutover policies**.

This lesson belongs to the **Connections and Pooling** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, targeting reliable integration HTTP clients across URIs, headers, methods, responses, authentication, timeouts, retries, connection pooling, observability, and abnormal network testing. Examples cover JDK `HttpClient`, OkHttp, Apache HttpClient 5, and Reactor Netty/Spring `WebClient`; exact behavior may vary across HTTP/1.1, HTTP/2, proxies, and transports.

> **Core message:** **DNS TTL** governs reusing *name lookup results*. **Connection lifetime/idle timeout** governs reusing *established sockets or HTTP connections*. An expired DNS TTL **does not force** an alive connection to close and reconnect.

## 1. A hostname passes through multiple layers before becoming a socket

When a client calls `https://inventory.example/v1/stock/42`, it needs one or more network addresses to establish a new connection. That does not mean a fresh DNS query runs on **every request**.

```mermaid
flowchart TD
    A["Application: GET https://inventory.example/v1/stock/42"] --> B["HTTP client and connection pool"]
    B --> C{"Suitable reusable connection available?"}
    C -->|Yes| D["Reuse existing TCP/TLS connection"]
    C -->|No| E["Resolver: JVM / Netty / OS / DNS"]
    E --> F["A / AAAA / CNAME -> address list"]
    F --> G["Select IP, TCP connect, TLS handshake"]
    G --> H["Store connection in pool"]
    H --> I["Send HTTP request"]
    D --> I
    I --> J["Read response and return connection to pool if eligible"]
```

A hostname can be resolved across multiple layers:

| Layer | Data that may be cached | What to know |
| --- | --- | --- |
| **Authoritative DNS** | A/AAAA, CNAME records and published TTL | TTL is a cache hint for DNS data, not a socket-close command |
| **Recursive resolver** | Cached DNS answers, negative responses, remaining TTL | Can return cached answers; may enforce TTL bounds |
| **OS/local stub, container DNS** | Cached answers or forwarding to internal resolver | Depends on OS, DNS daemon, container/Kubernetes, and runtime config |
| **JVM `InetAddress`** | Positive and negative address lookup results | Enforces its own cache policy for JVM-based resolution |
| **HTTP transport resolver** | E.g., Reactor Netty's DNS resolver or OkHttp custom `Dns` | May not share the same cache mechanism as `InetAddress` |
| **Connection pool** | Established connections to a specific IP | Reuse can bypass DNS completely |
| **Proxy/service mesh** | TCP connection to proxy and target resolution on the other side | DNS may be performed by the proxy rather than the application |

No single variable named "application DNS TTL" controls this entire table. When diagnosing, verify **whether the request opened a new connection** and **which component performed address resolution**.

### Route, hostname, and IP are not the same unit

HTTP clients typically use **scheme + host + port**, along with proxy/route policy, to identify where connections can be reused. One route `https://inventory.example:443` can connect to multiple IP addresses over time. Conversely, `/v1/stock/42` and `/v1/stock/99` have different paths yet can reuse the same connection.

Once a socket is connected to an IP, bytes on that socket continue going to that endpoint until it closes or fails; DNS changes do not migrate an open socket to a new IP. With HTTP/2, one connection can serve multiple concurrent streams; some clients also support **connection coalescing** across eligible origins, further complicating the host ↔ connection mapping. Never assume "one HTTP request = one DNS lookup = one socket."

## 2. DNS TTL is not synonymous with connection TTL

Place the two clocks side-by-side:

- **DNS TTL:** how long a DNS result may be cached by a resolver at a given layer. Expiration normally affects only **subsequent lookups**.
- **Connection TTL / maximum lifetime:** age limit on a connection managed inside a pool, if supported by the client/transport.
- **Idle timeout:** inactivity period before an idle connection may be closed or evicted from the pool.
- **Keep-Alive:** ability to retain a connection after one request to serve another; not a promise the server will hold the socket forever.
- **Response/read timeout:** time limit on an active exchange; does not govern DNS cache age.
- **Max connection reuse/requests per connection:** another independent policy if supported by transport/server.

Example:

```text
DNS A record: inventory.example -> 192.0.2.10, TTL = 30 seconds

09:00:00 DNS lookup, open TCP/TLS to 192.0.2.10
09:00:10 Request #2 reuses the already-open connection
09:00:30 Initial DNS answer TTL expires
09:01:00 Authoritative DNS already points to 192.0.2.20
09:01:15 Request #3 still reuses old socket to 192.0.2.10
09:02:00 Old socket closes; new request needs a new connection
09:02:00 Resolver fetches/caches new answer per mechanism and effective TTL
```

A 30-second TTL **does not mean** the socket closes at 09:00:30, does not mean all clients switch IPs in lockstep, and does not guarantee **convergence within 30 seconds**. Multi-layer DNS caches, in-flight requests, and distinct connection pools can stretch an address cutover significantly longer.

### Why do requests still hit the old IP after DNS changed?

At least four mechanisms must not be conflated:

1. **Reuse:** the old socket remains open, so the client skips hostname resolution.
2. **Runtime DNS cache:** even when opening a new connection, the resolver still returns the old IP.
3. **Intermediate DNS cache:** recursive resolver, local stub, or service mesh has not refreshed its answer.
4. **Load balancer/proxy:** the client connects to a stable VIP/proxy while the backend pool behind it routes elsewhere; IP metrics may be measuring the wrong layer.

Therefore, seeing the new IP via `nslookup inventory.example` in a terminal is **insufficient** to conclude the Java client resolves from the same cache/resolver; `nslookup` and JVM/Netty can take completely different APIs and caches.

## 3. Rollout scenario: DNS changes IP while old connections still serve

Suppose a system migrates backends from cluster A to cluster B. DNS TTL is 60 seconds; the HTTP client enables pooling and server A permits keep-alive connections lasting several minutes.

```mermaid
sequenceDiagram
    participant App as HTTP client
    participant Pool as Connection pool
    participant DNS as DNS resolver
    participant Old as Backend A (old IP)
    participant New as Backend B (new IP)
    App->>DNS: resolve inventory.example
    DNS-->>App: IP A, TTL 60s
    App->>Old: Open connection and send GET
    Old-->>App: 200 OK, connection stays open
    App->>Pool: Return connection A to pool
    Note over DNS: DNS record updates to IP B
    App->>Pool: Request connection for same route
    Pool-->>App: Reuse connection A
    App->>Old: Next GET on socket A
    Old-->>App: 200 OK
    Note over App: No DNS lookup during this reuse
    Note over Old: After drain/connection close
    App->>Pool: No valid connection A left
    App->>DNS: Resolve hostname when creating new connection
    DNS-->>App: IP B (if cache updated)
    App->>New: Open connection and send request
```

If Backend A keeps serving during a **draining** phase, temporary reuse is acceptable. However, if A is abruptly pulled from the network, sockets can reset/break, in-flight requests can fail, and retries can pile extra load onto B.

A reliable address-cutover plan typically requires:

1. **Preparing the new backend:** health checks, TLS/SNI certificates, auth, capacity, and valid routing.
2. **Updating DNS records or service discovery.**
3. **Keeping the old backend serving long enough**, transitioning into draining (stopping new work while finishing active work).
4. **Managing connection lifecycles** across client, server, and proxy so old sockets close gracefully rather than snapping abruptly.
5. **Measuring real connections per endpoint**, not just DNS answers, before decommissioning old resources.
6. **Verifying retries/idempotency** for side-effecting requests in case of mid-flight disconnects.

This is a **DNS + pool + deploy/lifecycle** coordination problem that cannot be solved by a single TTL alone.

## 4. JVM DNS caching: `InetAddress` and security properties

For HTTP clients relying on Java hostname resolution, `InetAddress.getAllByName(hostname)` can return a list of IPv4/IPv6 addresses and consult the JDK's cache according to policy. Never assume the JVM performs a fresh DNS lookup on every call.

Security properties commonly documented in Java networking docs:

| Property | Role | Notes |
| --- | --- | --- |
| `networkaddress.cache.ttl` | Cache policy for **successful** hostname lookups | In seconds; effective value and default depend on JDK/security config |
| `networkaddress.cache.negative.ttl` | Cache policy for **failed** lookups | Can delay noticing that a DNS failure has resolved |
| `networkaddress.cache.stale.ttl` | Policy for using stale results where allowed on supporting JDKs | Check exact JDK version semantics; not a standard DNS TTL |
| `sun.net.inetaddr.ttl` | Internal/non-standard config seen on certain JDKs | Do not treat as a portable production configuration API |

For `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl`, common values are:

- `-1`: cache indefinitely per the corresponding policy.
- `0`: do not cache per the corresponding policy.
- Positive integer: seconds allowed to cache per the corresponding policy.

These describe behavior at the **JDK resolver** layer—not OS caches, recursive resolvers, or transports with their own DNS clients. Defaults **are not identical across all Java versions** and can be affected by security settings. Inspect your real environment rather than assuming a rule like "the JVM always caches for 30 seconds."

### Configuration in `java.security`

These properties are **Java security properties**, not something where passing `-Dnetworkaddress.cache.ttl=30` automatically works across all JDKs. Configure them in the runtime's security configuration (exact setup varies by JDK and packaging):

```properties
# Example policy - apply only after evaluating your environment.
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
```

If testing via Java APIs:

```java
import java.security.Security;
import java.net.InetAddress;

public final class DnsPolicyExperiment {
    public static void main(String[] args) throws Exception {
        // Use only in an isolated test process, before any DNS lookup.
        Security.setProperty("networkaddress.cache.ttl", "30");
        Security.setProperty("networkaddress.cache.negative.ttl", "5");

        InetAddress[] addresses =
                InetAddress.getAllByName("inventory.example");
        for (InetAddress address : addresses) {
            System.out.println(address.getHostAddress());
        }
    }
}
```

**Important warning:** changing a security property inside a process that has already performed DNS lookups **does not guarantee** clearing the old cache or immediate policy activation. Some properties are initialized/read early by the runtime; use a **fresh JVM test process** with properties set before any lookup. Never use this code as a "hot DNS cache flush" in production.

If the application uses Reactor Netty's native resolver, `InetAddress` TTL settings may **not control** that transport's DNS cache at all. Before adjusting properties, verify the actual resolver, HTTP connector type, proxies, and request path.

## 5. JDK `HttpClient`: creating a new request does not guarantee a fresh DNS lookup

JDK `java.net.http.HttpClient` manages connections internally and can reuse connections across requests to the same origin/route. When an eligible socket is alive and available, a second `client.send(...)` call **does not necessarily** trigger another DNS lookup.

Java 17+ example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkClientReuseExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://inventory.example/v1/health"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<Void> first =
                client.send(request, HttpResponse.BodyHandlers.discarding());
        HttpResponse<Void> second =
                client.send(request, HttpResponse.BodyHandlers.discarding());

        System.out.printf("Statuses: %d, %d%n",
                first.statusCode(), second.statusCode());
    }
}
```

Both requests use the same `HttpClient`; if server and connection policies allow, the second request can reuse the connection from the first. There is no guarantee the second **must** reuse a socket: the server may close keep-alive, time out, a proxy may drop the link, or the client may open another connection.

Key points for JDK `HttpClient`:

- The standard API provides no simple method to **flush every resolver's DNS cache** or "force the next request to re-resolve DNS."
- Do not call `InetAddress.getAllByName(...)` before each request thinking it forces the client onto a new IP: the HTTP client can reuse a socket without invoking any lookup.
- Creating a new `HttpClient` avoids **reusing the old instance's connection pool**, yet JVM/OS/resolver DNS caches can still return the old IP. How a client releases connections depends on the Java version; newer JDKs provide lifecycle APIs absent in JDK 17.
- Connect/request timeout options do not cap socket age or DNS answer age.
- Requests to the same hostname with different paths are not a default reason to discard a live connection.

If address cutover needs strict SLA bounds, consider **operational configuration at reverse proxies/load balancers**, adjusting connection lifetime organization, or choosing a transport with explicit DNS resolver/connection lifetime policies—rather than "manual resolution" alongside requests.

### Never replace an HTTPS hostname with an IP to force connection routing

This hotfix is dangerous:

```text
Old: https://inventory.example/v1/stock
New: https://192.0.2.20/v1/stock
```

It breaks **TLS hostname verification**, SNI, `Host`, load-balancer routing, and access controls. Manually setting `Host: inventory.example` does not restore all SNI and certificate-check semantics either. To shift destinations, update DNS/resolvers/routing at the right layer while keeping URI origins and certificate identities consistent. The IP above is an illustrative address from the RFC 5737 documentation range, not a real endpoint.

## 6. OkHttp: custom `Dns` and connection pooling are two independent mechanisms

OkHttp provides the `okhttp3.Dns` interface to supply `InetAddress` lists when the client needs to resolve a hostname to connect. However, **the fact that a custom `Dns` can return new addresses does not mean it gets called when the client reuses an old socket**.

Java example with OkHttp 4.x using a resolver that can refresh IP lists from discovery/configuration:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import okhttp3.ConnectionPool;
import okhttp3.Dns;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

public final class OkHttpDnsExample {
    static final class DynamicDns implements Dns {
        private final AtomicReference<List<InetAddress>> addresses;

        DynamicDns(List<InetAddress> initial) {
            addresses = new AtomicReference<>(List.copyOf(initial));
        }

        void replace(List<InetAddress> updated) {
            addresses.set(List.copyOf(updated));
        }

        @Override
        public List<InetAddress> lookup(String hostname)
                throws UnknownHostException {
            if ("inventory.example".equals(hostname)) {
                List<InetAddress> current = addresses.get();
                if (current.isEmpty()) {
                    throw new UnknownHostException(hostname);
                }
                return current;
            }
            return Dns.SYSTEM.lookup(hostname);
        }
    }

    static OkHttpClient makeClient(DynamicDns dns) {
        return new OkHttpClient.Builder()
                .dns(dns)
                .connectionPool(
                        new ConnectionPool(20, 2, TimeUnit.MINUTES))
                .connectTimeout(2, TimeUnit.SECONDS)
                .readTimeout(5, TimeUnit.SECONDS)
                .callTimeout(8, TimeUnit.SECONDS)
                .build();
    }
}
```

**This setup illustrates architecture** and cannot reach a real endpoint without initializing actual addresses/services. In production, a custom resolver must handle synchronized updates, TTL policies, A/AAAA records, DNS failures, security/allowlists, address ordering, and TLS/certificate validation. Never populate IP lists from untrusted sources as a bypass around network controls (SSRF/DNS rebinding).

How behavior unfolds:

1. When **no** eligible connection exists, OkHttp calls `dns.lookup("inventory.example")` to pick candidate addresses.
2. When an eligible keep-alive connection exists, OkHttp can reuse the **socket to the old IP** without calling `lookup`.
3. Calling `dynamicDns.replace(newAddresses)` affects only **future lookups**.
4. `client.connectionPool().evictAll()` evicts currently **idle** connections; do not treat it as an immediate kill switch for **active** connections or running HTTP/2 streams.
5. Once old idle connections are evicted and a new connection is needed, the resolver **gets the chance** to return new IPs; actual behavior still depends on HTTP client policies and proxies.
6. With `client.newBuilder()`, note that the builder copy **shares the connection pool/dispatcher** with the original client. To truly separate pools, configure a distinct pool and manage its lifecycle independently.

`ConnectionPool(20, 2, TimeUnit.MINUTES)` in OkHttp specifies at most **20 idle connections retained in the pool** with a 2-minute idle keep-alive—**not a hard cap of 20 active connections**. Use `Dispatcher`/concurrency controls to bound concurrent HTTP Calls, especially under heavy load.

### Fix DNS at the right layer, not by rewriting request URLs

`Request.url()` should still use the hostname `inventory.example` so HTTP `Host`/SNI/TLS validation work properly. Custom `Dns` maps the hostname to connection addresses; rewriting the URI to an IP changes the origin and breaks certificate/routing correctness. If an explicit HTTP proxy sits in front, origin DNS may be resolved by the proxy rather than your custom `Dns`; confirm the actual network path before concluding your application's DNS hook is broken.

## 7. Apache HttpClient 5: DNS resolver, routes, and connection age

In **Apache HttpClient 5 Classic**, `PoolingHttpClientConnectionManager` manages a connection pool per route, supporting total and per-route caps, TTL, and validation/idle cleanup. DNS lookups typically occur when the transport needs to **open a new connection**; sockets already granted to an eligible route can persist even after DNS records change.

Java example using HttpClient 5.x:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

public final class ApachePoolingExample {
    static CloseableHttpClient newClient() {
        PoolingHttpClientConnectionManager manager =
                new PoolingHttpClientConnectionManager();

        manager.setMaxTotal(80);
        manager.setDefaultMaxPerRoute(20);

        manager.setDefaultConnectionConfig(ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .setTimeToLive(TimeValue.ofMinutes(3))
                .setValidateAfterInactivity(TimeValue.ofSeconds(5))
                .build());

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .build();
    }
}
```

This snippet sets a **connection TTL of roughly 3 minutes**, while cleaning up idle/expired connections per client mechanism; these are **illustrative** values, not default recommendations. Limiting TTL reduces the chance of holding old connections indefinitely, yet still **does not force** an actively leased/in-flight connection to abort the instant TTL expires. Avoid setting an aggressively tiny TTL, as it spikes TCP/TLS handshakes and stresses DNS/upstreams.

Each duration plays a distinct role:

| Setting | What does it bound? | What can it not do? |
| --- | --- | --- |
| `ConnectionConfig.setTimeToLive(...)` | Connection age per manager policy | Does not replace JVM/OS DNS caches |
| `setValidateAfterInactivity(...)` | Condition for validating idle connections before reuse | Does not guarantee the server won't close the socket right after |
| `evictIdleConnections(...)` | Discards connections idle past threshold | Does not safely abort active requests using connections |
| `setMaxTotal(...)` | Pool's total connection ceiling under strict policy | Does not control DNS TTL |
| `setDefaultMaxPerRoute(...)` | Connection ceiling per route | Does not ensure routes migrate to new IPs when DNS changes |
| `setConnectionRequestTimeout(...)` | Wait duration to lease a connection | Not DNS or connect timeout |
| `setConnectTimeout(...)` | New connection establishment step | Does not apply when reusing an already-open socket |

Apache HttpClient 5 also permits supplying a custom DNS resolver at the connection manager/transport layer per your exact version's API. Custom resolvers help when integrating service discovery, split-horizon DNS, or testing, provided security policies stay intact and HTTP origin/TLS identity remain unaltered. **Swapping `DnsResolver` alone without tuning connection lifetime will not clear existing sockets still connected to old IPs.**

In Spring `RestClient` or `RestTemplate` applications using `HttpComponentsClientHttpRequestFactory`, the underlying Apache manager governs pooling and connection TTL—not `RestClient`/`RestTemplate` itself. If the actual request factory uses JDK or another transport, Apache manager settings will have no effect.

### Watch out for proxies and routes differing from hostnames

`HttpRoute` in Apache can include proxies, tunnels, target hosts, and transport layering. A proxied route is not equivalent to a direct connection to the target's IP. The proxy may handle origin DNS lookups itself. When logs show sockets connected to a proxy IP, you cannot tell from that alone whether the origin has rotated yet.

## 8. Reactor Netty and Spring `WebClient`: resolvers can cache independently

A `WebClient` backed by Reactor Netty typically uses Netty's own DNS resolver, which can differ from the JVM's `InetAddress` policy. Reactor Netty exposes DNS cache TTL settings on the resolver when building `HttpClient` (exact API varies by version).

Illustrative example for Reactor Netty versions supporting `NameResolverSpec`:

```java
import java.time.Duration;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("inventory-http")
        .maxConnections(60)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .maxIdleTime(Duration.ofSeconds(30))
        .maxLifeTime(Duration.ofMinutes(3))
        .build();

HttpClient httpClient = HttpClient.create(provider)
        .resolver(spec -> spec
                .cacheMinTimeToLive(Duration.ofSeconds(1))
                .cacheMaxTimeToLive(Duration.ofSeconds(30))
                .cacheNegativeTimeToLive(Duration.ofSeconds(5)))
        .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .build();
```

In this configuration:

- `cacheMinTimeToLive` and `cacheMaxTimeToLive` **clamp the resolver's cache TTL** per Netty semantics; they do not alter authoritative DNS record TTLs.
- `cacheNegativeTimeToLive` controls caching of failed lookups; setting it too high can prolong `UnknownHostException` errors even after the record is fixed.
- `maxIdleTime` and `maxLifeTime` are **connection pool policies**, not DNS TTLs.
- `responseTimeout` governs one transport-level aspect of waiting for a response, not the overall deadline across a multi-retry logical operation.
- When the pool holds an eligible connection, requests can reuse the old socket and **never query the resolver**.

Depending on your environment, you can select a different DNS client/connector or custom resolver. Never assume `networkaddress.cache.ttl` in `java.security` controls Reactor Netty's native resolver. Inspect the exact `ClientHttpConnector` used by `WebClient`: Reactor Netty, Jetty, and other transports behave differently.

**Special HTTP/2 note:** one connection can carry many streams. Updating DNS or raising connection ceilings does not automatically migrate in-flight streams to a new IP. Closing a connection carrying live requests can fail many streams at once; use controlled draining and test cancellation/retry behavior carefully.

## 9. When DNS does not choose the true destination: load balancers, Kubernetes, and service meshes

Not every system uses DNS to rotate directly across backend IPs. If an application calls a load balancer's **virtual IP (VIP)**, DNS may always return one stable address while actual backends behind it shift invisibly to the HTTP client. In Kubernetes, the distinction between a `ClusterIP` Service and a headless Service also matters:

| Architecture | What does DNS normally return? | What chooses the actual backend? |
| --- | --- | --- |
| Service behind a reverse proxy/LB | Proxy/LB address | LB selects and manages backends |
| Kubernetes `ClusterIP` Service | Typically the Service's virtual IP | `kube-proxy`/eBPF/dataplane routes endpoints |
| Kubernetes headless Service | Pod/endpoint IP addresses via DNS | Client resolver and connection selection participate directly |
| Client-side service discovery | Instance list from registry | Discovery + load balancing performed at client/service layer |
| HTTP proxy / service mesh sidecar | Client may see only socket to proxy | Proxy resolves origin and manages backend connections |
| External DNS / IP failover | One or more public/private IPs | Resolver/connection pool plus network routing |

These rows describe common patterns, with exceptions depending on CNI, proxy mode, service mesh, and DNS config. **Never run an `nslookup` script and conclude requests actually hit the right pod**: for `ClusterIP`, DNS does not represent backend pods directly; for proxies, the peer IP seen by the client is just the proxy.

### Characteristics of long-lived connections during rollouts

- **L4 connection stickiness:** a TCP connection to a VIP may remain pinned to one backend until the socket closes. Updating endpoint lists does not automatically migrate that connection.
- **HTTP/1.1 keep-alive:** sequential requests on the same connection can keep landing on the old backend.
- **HTTP/2 multiplexing:** many concurrent requests can share an already-chosen connection even after new backends are ready.
- **Draining:** old proxies/backends should stop accepting new connections or emit appropriate close signals while finishing in-flight requests within budget.
- **Graceful termination:** readiness probes, `preStop` hooks, termination grace periods, and LB drain delays must work together; removing a pod from an endpoint list does not safely tear down every socket by itself.

Consequently, in Kubernetes setups using a stable **ClusterIP**, adjusting Java DNS TTL may **fail to solve** stickiness to old backends. Examine L4/L7 connection routing and drain behavior instead.

### Do not use DNS as a substitute for health checking

DNS can return multiple A/AAAA records. Not every resolver or client knows which IPs are healthy; address ordering can affect target selection, retries, and IPv4/IPv6 fallback. When fast failover is required, rely on load balancers with health checks or status-updating service discovery rather than hoping very short DNS TTLs suffice.

## 10. Diagnosing "DNS changed yet the client still hits the old IP"

Do not flush DNS caches or restart the app before verifying whether requests are **reusing old sockets** or **opening new sockets to the old IP**. Those two causes demand completely different fixes.

```mermaid
flowchart TD
    A["Observe traffic still hitting old target"] --> B{"Opening new TCP connections?"}
    B -->|No| C["Check pool, idle, socket age, HTTP/2, draining"]
    B -->|Yes| D["Identify client's actual resolver"]
    D --> E{"Resolver returning old address?"}
    E -->|Yes| F["Check JVM/Netty/OS/recursive DNS caches and TTL"]
    E -->|No| G["Check proxy, LB, selected IP, and routing"]
    C --> H["Adjust connection lifetime and drain policy"]
    F --> I["Adjust TTL/cache policy at the right layer"]
    G --> J["Fix corresponding route/proxy/LB"]
    H --> K["Fault test and verify final endpoint"]
    I --> K
    J --> K
```

| Question | Useful observable data | Avoid jumping to conclusions |
| --- | --- | --- |
| Which hostname is the request targeting? | Scheme, host, port, URI template | Never log query tokens or PII |
| When did authoritative DNS change? | A/AAAA, CNAME, TTL, update timestamp | Do not assume all caches expire simultaneously |
| What did the app's resolver return? | IP list, lookup timestamps, `NXDOMAIN` errors | `nslookup` differs from JVM/Netty caches |
| Were new connections created? | Connect events, socket age, active/idle pool, peer IP | Do not equate HTTP Call count with socket count |
| Is a proxy/service mesh involved? | Socket peer, SNI, Host, proxy/LB routing | Peer IP may just be the proxy/VIP |
| Are HTTP/2 streams or in-flight requests active? | Active streams, unclosed bodies, drain state | Never kill sockets actively processing writes |
| Is the old backend healthy? | Health, access logs, active requests, disconnect reasons | One timeout does not prove stale DNS |
| Which stage failed? | DNS, connect, TLS, write, wait response, body read | Do not lump all failures under "DNS error" |

OkHttp `EventListener` exposes DNS/connect/connection-acquisition events; Apache HttpClient 5 provides pool stats and transport-layer instrumentation hooks; Reactor Netty exposes corresponding metrics and wire logging. Combine HTTP client telemetry with **proxy and backend** logs whenever VIPs must be distinguished from real endpoints. Never log raw request URLs containing tokens or use operation IDs as high-cardinality metric labels.

### Three distinct cases

- **New DNS, old socket:** the resolver already returns IP B, yet requests keep hitting A over keep-alive connections. Inspect connection lifetime, draining, and HTTP/2.
- **New socket, old DNS:** the client opens new connections to A because JVM, Netty, OS, or recursive resolver caches still return A. Locate and tune the exact cache layer.
- **Socket to unchanged VIP:** DNS and peer IP never changed, while backends behind the LB rotated. Diagnose L4/L7 connection stickiness instead of tweaking JVM DNS TTL.

## 11. Safe rollouts and draining during address changes

DNS updates only steer where **some new connections** go; they do not migrate active transactions. A safe IP migration plan accounts for caches, long-lived connections, and keeping the old backend alive long enough to finish active requests.

1. **Measure pre-rollout baseline:** effective DNS TTL, connection lifetimes, idle timeouts, p99 request durations, HTTP/2 usage, active streams, and proxy/LB drain duration.
2. **Lower DNS TTL early if needed:** do this far enough in advance so resolvers holding the old TTL have time to refresh. Lowering TTL **at the exact moment** of IP swap does not force old cached answers to expire early.
3. **Prepare the new destination:** capacity, health/readiness, TLS certificates, SNI, auth, network policies, and protocol compatibility.
4. **Update DNS, registry, or LB:** shift new traffic per plan without immediately killing the old backend.
5. **Drain the old backend:** stop accepting new work where possible, complete in-flight requests, and close keep-alive/HTTP/2 connections cleanly.
6. **Monitor convergence:** track rate of new connections to the new backend, remaining active requests on the old backend, and error/connect-reset rates.
7. **Decommission old backend when safe:** decide from metrics and operational drain timers rather than a single TTL.
8. **Verify post-rollout:** latency, retry amplification, socket churn, business outcomes, and rollback readiness.

### Why waiting only for DNS TTL is insufficient

Suppose authoritative DNS TTL is 30 seconds, yet a connection can live 5 minutes and an active request runs for 45 seconds. When DNS TTL expires, old connections **can still** be reused. If the old backend terminates right at 30 seconds, those requests fail. Conversely, forcing connection TTL down to 5 seconds spikes TCP/TLS handshakes and DNS queries.

There is no safe universal formula like `drain_time = DNS_TTL`. Drain duration must reflect **actual connection lifetimes, in-flight requests, proxy/LB policies, and backend signals**. Applications with very long-lived connections need both server-side graceful close and sensible client-side connection lifecycles.

### Long-lived connections are not inherently a bug

Pooling saves handshakes, CPU, latency, and connection churn. The goal is holding connections long enough to reap benefits without letting them persist uncontrollably across endpoint cutovers. Services requiring rapid cutovers may need lower max lifetimes and stricter draining than services with static endpoints; measure the trade-off.

## 12. IP changes, connection resets, and safe retries

When an old backend shuts down, clients may see EOF, connection reset, TLS handshake failures, connect timeouts, or HTTP 503. Never lump all of these into "DNS error" and auto-retry every request. In particular, an **already-sent request** may have executed on the old backend before the client lost the response.

| Observation | What can be inferred? | Reference policy |
| --- | --- | --- |
| DNS lookup fails before first attempt | That attempt never identified a target | Retry per deadline and DNS recovery policy |
| TCP connect refused before sending request | New attempt sent zero bytes to target server | May try another address where appropriate |
| Reused old socket resets while writing body | Server may have received partial or full body | Never blindly resend non-idempotent POSTs |
| Read timeout after POST | **Business outcome may be UNKNOWN** | Idempotency key, operation ID, and status lookup |
| HTTP 503 from old backend | HTTP error response exists, yet side effects still depend on contract | Check `Retry-After`, budget, and method |
| HTTP 200 headers then truncated body | HTTP response has status, incomplete body | Never report decode/business success |

When retrying, distinguish a **logical operation** from each HTTP attempt. One logical operation might have had an earlier attempt succeed on backend A while the final attempt failed on backend B. Failure of the last attempt cannot erase a potential success from an earlier attempt.

Example:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as Draining Backend A
    participant DB as Shared database
    participant B as Backend B
    C->>A: POST /charges with Idempotency-Key op-42
    A->>DB: Commit charge
    DB-->>A: Committed
    A--xC: Response lost on disconnect
    Note over C: UNKNOWN, preserve original operation ID
    C->>B: GET /operations/op-42
    B-->>C: SUCCEEDED + chargeId
    Note over C: Confirmed success, no duplicate charge created
```

If retrying onto B, **A and B must share/access common idempotency state**—never store keys solely in one instance's RAM. Simply attaching an `Idempotency-Key` header from the client provides zero deduplication unless the server enforces consistent semantics.

### Guarding against retry storms

When many clients lose old sockets simultaneously, retry attempts can hammer DNS resolvers, proxies, and the new backend. Enforce retry budgets, exponential backoff + jitter, concurrency/queue bounds, health-aware routing, and monitor **HTTP attempts per logical operation**. For side-effecting POST/PATCH calls, reconciliation and idempotency matter far more than cranking up retry counts.

## 13. Negative DNS caching, A/AAAA, and security during IP changes

### Negative caching keeps recovered services unreachable

A new domain name might return `NXDOMAIN` at the start of a rollout. Seconds later the record is added, yet resolvers may keep serving the **negative answer** until the negative TTL policy expires.

```text
10:00:00 service.example lacks matching record
10:00:01 Lookup -> NXDOMAIN, failure may be cached
10:00:10 DNS fixed, A record published
10:00:11 Client may still receive cached negative answer
10:00:20 Corresponding cache expires -> next lookup sees new IP
```

These timestamps are illustrative, **not fixed TTLs** in the JVM or Netty. `networkaddress.cache.negative.ttl` affects `InetAddress` failure caching, whereas Reactor Netty's resolver uses its own `cacheNegativeTimeToLive`. Not all DNS errors are alike: `NXDOMAIN`, `SERVFAIL`, and timeouts have different causes and caching rules; classify actual outcomes accurately.

Setting negative TTL too long delays recovery once a service comes up. Setting all caches to 0 floods DNS with queries, especially when thousands of instances retry simultaneously. Size based on load, discovery SLAs, DNS capacity, and client count.

### A hostname can have both IPv4 and IPv6

```text
inventory.example. A     192.0.2.20
inventory.example. AAAA  2001:db8::20
```

A successful DNS response does not guarantee both addresses are reachable. HTTP clients may try them sequentially or use version-specific connection/fallback algorithms. If IPv6 is blocked while an `AAAA` record exists, some connections can stall or time out even though the `A` record is healthy. Check **both A and AAAA**, address order, connect latency, and actual destinations rather than stopping at a single `nslookup`.

### DNS rebinding and HTTPS identity

If a hostname or base URL originates from users or tenants, DNS can flip from a public IP to loopback, private ranges, or metadata services between lookups. To defend against **SSRF/DNS rebinding**, validate the resolved destination IP against policy right at the connection-address layer and enforce egress firewall/network policies; allowlisting hostnames at input time alone is **insufficient** in many architectures.

Never disable `TLS hostname verification`, override `Host` arbitrarily, or embed raw IPs in HTTPS URLs just to steer traffic quickly to a new backend. TLS SNI, certificate validation, and virtual-host routing depend on hostname identity and must never be bypassed.

## 14. Testing DNS caching and connection reuse with a local server

A good test should **separate three hypotheses**:

1. While an eligible connection remains alive, does the next request skip calling the resolver?
2. After evicting idle connections, does opening a new socket invoke the resolver?
3. When the resolver returns a new IP, does traffic actually shift to the new backend?

The first two can be tested with a single localhost server and a fake `Dns`. The third requires an environment with **two distinct IP/endpoints under the same hostname/port** or a controllable proxy/router, since changing IPs must change the actual network destination.

### JUnit + MockWebServer + custom OkHttp Dns

Java example using JUnit Jupiter, OkHttp 4.12.x, and MockWebServer 4.12.x:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.net.InetAddress;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.ConnectionPool;
import okhttp3.Dns;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class DnsAndPoolReuseTest {

    @Test
    void idleSocketReuseCanSkipDnsLookup() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse().setBody("one"));
            server.enqueue(new MockResponse().setBody("two"));
            server.enqueue(new MockResponse().setBody("three"));
            server.start();

            AtomicInteger lookupCount = new AtomicInteger();

            Dns fakeDns = hostname -> {
                if ("inventory.test".equals(hostname)) {
                    lookupCount.incrementAndGet();
                    return List.of(InetAddress.getByAddress(
                            new byte[] {127, 0, 0, 1}));
                }
                return Dns.SYSTEM.lookup(hostname);
            };

            OkHttpClient client = new OkHttpClient.Builder()
                    .dns(fakeDns)
                    .connectionPool(
                            new ConnectionPool(5, 1, TimeUnit.MINUTES))
                    .retryOnConnectionFailure(false)
                    .build();

            String origin = "http://inventory.test:"
                    + server.getPort();
            for (int i = 0; i < 2; i++) {
                Request request = new Request.Builder()
                        .url(origin + "/stock")
                        .get()
                        .build();

                try (Response response =
                        client.newCall(request).execute()) {
                    assertEquals(200, response.code());
                    assertNotNull(response.body());
                    response.body().string(); // Consume body and close.
                }
            }

            // In a stable keep-alive test environment,
            // the second request reuses the socket without a second DNS call.
            assertEquals(1, lookupCount.get());

            // evictAll() removes IDLE connections, not active calls.
            client.connectionPool().evictAll();

            Request third = new Request.Builder()
                    .url(origin + "/stock")
                    .get()
                    .build();
            try (Response response = client.newCall(third).execute()) {
                assertEquals(200, response.code());
                assertNotNull(response.body());
                response.body().string();
            }

            assertEquals(2, lookupCount.get());
            assertEquals(3, server.getRequestCount());
        }
    }
}
```

The test targets **one** localhost address yet uses the hostname `inventory.test` to prove `lookup` is invoked when establishing a connection. After the first two requests consume/close their response bodies, the connection can return to the pool; in this controlled test, the second request reuses the socket so `lookupCount` stays at 1. `evictAll()` clears the idle socket, forcing the third request to open a new socket and increment `lookupCount` to 2.

Reuse behavior depends on server keep-alive and client version; if tests flake, inspect protocol/connection events to verify the socket stayed open and returned to the pool before asserting. Never apply a rule like "every 2 requests always equals 1 DNS lookup" to production traffic.

### Testing actual IP cutover

Another end-to-end test requires two endpoints A and B reachable under the **same hostname and port** via simulated DNS, appropriate IP aliases, or a controllable router/proxy:

1. Fake resolver initially returns IP A; send request and verify Backend A logs it.
2. Switch resolver to return IP B while **keeping the socket to A** alive; the next request may still hit A due to pool reuse.
3. Close/evict the route's **idle** connections when no requests are in-flight.
4. Send a new request; confirm the resolver returns B and the request lands on Backend B.
5. Also simulate Backend A disconnecting mid-response; verify errors are classified and incomplete bodies never report success.
6. If testing HTTPS, keep hostname/certificate/SNI valid; never disable TLS verification to force a green test.

Do not assume `127.0.0.2` exists and works identically on every OS. Use container networks or controlled test proxies to avoid OS-dependent tests.

### Testing JVM negative caching requires a separate process

To test `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl`, launch an **isolated JVM process**, set the security properties **before the first lookup**, and use a controllable test DNS server transitioning from `NXDOMAIN` to a valid record. Never mutate properties inside the same JVM after the cache has initialized and draw conclusions from it.

### Fault-injection matrix

| Test | What to verify |
| --- | --- |
| DNS TTL expires while connection stays active | Requests can continue over existing connection; lookup not forced |
| Idle connection evicted | Next socket creation invokes resolver per policy |
| DNS answer changes IP | New connections converge to new IP; old connections follow drain |
| `NXDOMAIN` followed by valid record | Negative cache expires as expected |
| Resolver returns A/AAAA, one network fails | Fallback and connect timeouts remain bounded |
| Old server closes idle socket | Client detects and recovers cleanly without hanging indefinitely |
| HTTP/2 with multiple streams | Draining does not abruptly drop unhandled streams |
| Proxy/LB rotates target behind unchanged VIP | Observe real backends rather than blaming DNS |
| Server commits POST then drops response | Operation marked `UNKNOWN` and reconciled by ID |
| Many clients reconnect simultaneously | No retry storm, DNS overload, or connection exhaustion |
| Proxy/TLS certificate rotates | SNI and hostname verification remain enforced |
| Unclosed response body | No leaked connections during endpoint cutover |

## 15. Case study: migrating Inventory to a new cluster

Suppose a system handles 800 requests/second to `inventory.example`. Currently:

- DNS returns IP A with a `30-second` TTL.
- The HTTP client uses keep-alive with a `10-minute` max connection lifetime or no explicit age cap.
- Requests average 50 ms, though some take 8–15 seconds.
- Backend A must be replaced by Backend B, and all client instances cannot restart simultaneously.
- The application also sends side-effecting POSTs confirming inventory dispatch.

### Why lowering TTL to 5 seconds is not enough

Because once clients open sockets to A, requests can reuse them without re-resolving DNS. A 5-second TTL only governs future lookups, while recursive resolvers, JVM, and Netty caches may still retain old answers per their own policies. And if B sits behind the same VIP, DNS TTL is not even the primary backend-switching mechanism.

### Practical plan

1. Identify actual clients/transports/resolvers and topology: direct DNS, proxy, VIP, or Kubernetes Service.
2. Measure DNS lookup events, connection reuse, socket age, in-flight requests, and HTTP/2 streams.
3. Configure resolver cache TTLs to match convergence goals while avoiding needless zero-TTL configs.
4. Configure max connection lifetime and idle cleanup aligned with cutover targets, testing handshake overhead.
5. Deploy B with full health, TLS, and auth before updating DNS/discovery/LB.
6. Drain A long enough to cover running requests and actual socket lifetimes, not merely DNS TTL.
7. For inventory GETs, bounded retries with backoff/jitter can fit; for dispatch POSTs, enforce idempotency keys and status lookups.
8. Monitor new connection ratio to B, remaining requests on A, connect/reset errors, retry attempts, and p99 latency.
9. Remove A only after verifying traffic convergence and ensuring in-progress work is handled safely.

### Self-check questions

1. Does a 30-second DNS TTL force an active HTTP/2 socket to close after 30 seconds?
2. Why might `nslookup` return the new IP while the Java client still calls the old IP?
3. Does changing `networkaddress.cache.ttl` always affect Reactor Netty's native resolver?
4. In OkHttp, does `connectionPool().evictAll()` guarantee all active Calls switch to the new IP immediately?
5. In Apache HttpClient 5, how do connection TTL and connection-request timeout differ?
6. In a Kubernetes `ClusterIP` Service, does the DNS record necessarily list pod IPs?
7. Is a read timeout after a dispatch confirmation POST sufficient grounds to retry with a new idempotency key?
8. Why can negative DNS caching cause an application to keep throwing `UnknownHostException` after a record is created?
9. Why test both A and AAAA during failover?
10. What is the safe condition for removing Backend A after rollout?

**Suggested answers:** (1) No. (2) Old sockets or caching at another layer. (3) No. (4) No, it only evicts idle connections. (5) Socket age differs from how long a request waits for a connection lease. (6) Usually no; `ClusterIP` is a VIP. (7) No; outcome may be `UNKNOWN`. (8) Resolvers retain negative answers per TTL. (9) IPv4 and IPv6 have separate network paths and fallbacks. (10) Traffic convergence verified with no remaining requests needing completion on A, or a safe drain/rollback plan in place.

## 16. Deployment checklist and references

- [ ] Understand the difference between **DNS cache**, **connection pool**, **route**, **idle timeout**, **connection TTL**, and **response timeout**.
- [ ] Identify the actual resolver: JVM `InetAddress`, Reactor Netty, custom OkHttp `Dns`, proxy, or service mesh.
- [ ] Do not assume the `networkaddress.cache.ttl` security property governs every HTTP client.
- [ ] Do not treat `nslookup` or authoritative DNS answers as proof the application switched connections.
- [ ] Configure appropriate positive/negative DNS TTLs, accounting for intermediate resolver caches.
- [ ] Configure connection lifecycles and graceful draining, not merely shorter DNS TTLs.
- [ ] Account for HTTP/1.1 keep-alive, HTTP/2 multiplexing, and per-route connection pooling.
- [ ] Before cutover, prepare the new backend, TLS/SNI, authentication, and health checks.
- [ ] During rollout, monitor new connections and remaining requests on the old backend.
- [ ] With LBs/Kubernetes `ClusterIP`, inspect routing and connection stickiness beneath the VIP.
- [ ] Never replace HTTPS hostnames with IPs or disable hostname verification.
- [ ] Defend against SSRF/DNS rebinding if hostnames or IPs come from untrusted origins.
- [ ] Enforce timeouts, bounded retries, backoff/jitter, and concurrency limits for reconnect surges.
- [ ] For side-effecting POST/PATCH calls, retain operation IDs/idempotency keys and reconcile `UNKNOWN` outcomes.
- [ ] Test DNS changes, idle eviction, negative caching, proxies, IPv4/IPv6, connection resets, and in-flight requests.
- [ ] Emit metrics for lookups, connects, connection age/active/idle, latency, retries, and errors without logging tokens or PII.
- [ ] Manage shutdown lifecycles of HTTP clients, connection managers, and resources at application shutdown.

### References

- [Oracle JDK — Networking Properties](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/doc-files/net-properties.html) — address caching policies, positive/negative TTL, and JDK networking properties.
- [Java SE — InetAddress](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/InetAddress.html) — hostname lookup and caching.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP client, connection management, and JDK lifecycle.
- [OkHttp — Connections](https://square.github.io/okhttp/features/connections/) — connection reuse, routes, and recovery.
- [OkHttp — Events](https://square.github.io/okhttp/features/events/) — `EventListener` observing DNS, connect, and connections.
- [OkHttp — Configuration](https://square.github.io/okhttp/features/configuration/) — `Dns`, `ConnectionPool`, and timeouts.
- [Apache HttpClient 5 — Connection Management](https://hc.apache.org/httpcomponents-client-5.5.x/current/tutorial/html/connmgmt.html) — routes, connection managers, and pooling.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html) — pool limits, TTL, and stats.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — resolver, connection provider, and timeouts.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/) — `ClusterIP`, headless Services, and service endpoints.
- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034) — DNS namespace and caching.
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035) — DNS resource records and TTL.
- [RFC 2308 — Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308) — negative DNS responses and caching.
- [RFC 5737 — IPv4 Address Blocks Reserved for Documentation](https://www.rfc-editor.org/rfc/rfc5737) — documentation IP addresses used in examples.
