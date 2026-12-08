# Forward Proxies, Reverse Proxies, Gateways, and Load Balancing

When an application sends a request over a network, the request does not necessarily travel directly from the client to the server hosting the service. An intermediary component may receive the request, inspect it, modify certain information, pick a destination, forward data, or reject the request. That component can be a proxy, gateway, or load balancer.

Three common roles:

- **Forward proxy:** acts on behalf of clients when accessing external services. The destination server typically sees the proxy as the directly connecting peer.
- **Reverse proxy:** sits in front of one or more backend servers, accepts requests on their behalf, and forwards requests to an appropriate backend.
- **Gateway:** an intermediary enforcing policies or translating between services, protocols, or trust domains. In web systems, an API gateway typically provides API routing, authentication, rate limiting, and request observability.

**Load balancing** distributes requests or connections across multiple backends to increase serving capacity, improve availability, or utilize resources efficiently. A load balancer is often implemented as a reverse proxy, yet load balancing describes the distribution function while reverse proxy describes the intermediary position and role along the request path.

This lesson moves from proxy models to gateways, distinguishes Layer 4 and Layer 7 load balancing, backend selection algorithms, health checks, TLS termination, session affinity, retries/timeouts, and protecting client identity. Learners will trace a request from the Internet to an internal service, read a basic reverse proxy configuration, and identify common operational pitfalls.

## 1. Intermediaries on the request path

Simple web communication may look like:

    Client / Browser
          |
          | HTTP request
          v
      Network
          |
          v
      Web Server
          |
          v
      Application

In real deployments, several layers may sit between the client and the application:

    Browser / Mobile App
          |
          v
    DNS / CDN / Edge
          |
          v
    WAF / Reverse Proxy / Load Balancer
          |
          v
       API Gateway
          |
          v
    Service / Backend Pool
          |
          v
       Database

Not every system includes all these layers. A single product may combine reverse proxy, WAF, and load balancer inside the same process or appliance. What matters is distinguishing the function being performed:

- Receiving requests on behalf of backends.
- Representing clients going out to the Internet.
- Selecting a backend from a pool.
- Enforcing API or security policies.
- Translating protocols or formats.

### 1.1. What is a proxy?

A proxy is an intermediary that receives requests from one side and performs or forwards them to the other side. Proxies can operate at various layers:

- TCP proxies forward connections or byte streams.
- HTTP proxies understand requests, methods, URLs, headers, and can inspect or transform content.
- SOCKS proxies forward connections more generally, without necessarily understanding HTTP.
- Application proxies can understand specific protocols such as HTTP, gRPC, or database protocols.

A proxy may terminate the connection from a client and establish a new connection to the server. Thus, the client and server may not share a direct TCP connection with one another.

### 1.2. What is a gateway?

A gateway is an intermediary connecting systems or network domains and applying forwarding rules. The term gateway has several meanings:

- **Default network gateway:** the router a host sends packets to when destinations lie outside the local subnet.
- **Application gateway:** an intermediary understanding application protocols and forwarding requests between services.
- **API gateway:** an entry point for APIs, typically handling host/path/method routing, authentication, rate limiting, logging, and request/response transformation.

In this lesson, gateway primarily refers to application gateways and API gateways. A default network gateway is an IP-layer routing concept, not synonymous with an API gateway.

## 2. Forward proxies

A forward proxy sits on the client side. Clients are configured to send requests to the proxy; the proxy connects to destination servers on the clients' behalf.

    Client A ----+
                |
    Client B ---+----> Forward Proxy ----> Internet / Origin Server
                |
    Client C ---+

The destination server normally sees the proxy's network-layer address. The proxy knows the original client if the client connects directly or provides metadata under a trusted protocol.

### 2.1. Common uses

- **Internet access control:** organizations may permit access only to specific domains or services.
- **Content and policy filtering:** blocking malware, malicious domains, or policy-violating content.
- **Activity logging:** recording connections, timestamps, users, or access groups per privacy policy.
- **Hiding client addresses from origins:** the origin sees connections coming from the proxy; this does not guarantee complete anonymity because requests may carry identifying metadata.
- **Content caching:** proxies can store cacheable responses to save network bandwidth or reduce origin load.
- **Bridging intermediate networks:** clients traverse the proxy to reach resources inside another network.

### 2.2. HTTP proxy and HTTPS CONNECT

With a plain HTTP proxy, the client sends requests to the proxy explicitly specifying the target per proxy rules.

For HTTPS, a common approach uses the `CONNECT` method to ask the proxy to establish a TCP tunnel to the target host and port. Once the tunnel is established, the TLS handshake between the client and origin runs inside the tunnel. The proxy forwards TLS bytes without decrypting the contents.

Model:

    Client -- CONNECT example.com:443 --> Proxy
    Client <-- 200 Connection Established -- Proxy
    Client ===== TLS tunnel through proxy ===== Origin

If the proxy performs TLS inspection, it terminates TLS from the client and opens another TLS session to the origin. This requires certificates trusted by the client, clear policies, and careful consideration of privacy and end-to-end security.

### 2.3. SOCKS proxy

A SOCKS proxy provides connection forwarding, typically without parsing HTTP payloads. The client asks the proxy to connect to a destination address and port; the proxy opens the connection and relays data bidirectionally.

SOCKS can serve many TCP applications and, depending on version/configuration, UDP. It does not inherently encrypt content; if data confidentiality is needed, applications still require TLS or their own encryption.

### 2.4. Risks of forward proxies

- Open proxies allow outsiders to abuse infrastructure to send spam or conceal traffic sources.
- Proxies can observe metadata and, if TLS inspection is enabled, decrypted content.
- Misconfigured filters can accidentally block legitimate services.
- A proxy can become a bottleneck or single point of failure.
- If proxy credentials leak, outsiders may consume resources or pivot into internal networks through the proxy.

Forward proxies require client authentication, destination restrictions, resource limits, log protection, and anomalous traffic monitoring.

## 3. Reverse proxies

A reverse proxy sits on the server side. Clients send requests to the reverse proxy as though it were the target website or API. The proxy selects a backend and forwards the request to it.

    Client 1 ----+
                |
    Client 2 ---+----> Reverse Proxy ----+----> Backend A
                |                        +----> Backend B
    Client 3 ---+                        +----> Backend C

Clients typically need to know only the public hostname of the reverse proxy. Backend addresses and internal topology can remain hidden on internal networks.

### 3.1. Why place a reverse proxy in front of backends?

- **Hiding backend topology:** clients do not need addresses of individual internal servers.
- **TLS termination:** handles TLS at a centralized point.
- **Routing:** selects backends based on hostname, path, headers, or request attributes.
- **Load balancing:** distributes connections or requests across multiple instances.
- **Caching:** stores eligible responses to reduce backend calls.
- **Compression:** compresses responses where appropriate.
- **Security boundary:** limits exposed backend ports, applies allowlists, WAF, or rate limiting.
- **Observability:** records access logs, latency, status codes, and trace context.

### 3.2. Reverse proxies can forward multiple protocols

A reverse proxy may handle:

- HTTP/1.1 and HTTP/2.
- HTTP/3 over QUIC/UDP if supported by the product.
- WebSockets via connection upgrade mechanisms.
- gRPC over HTTP/2.
- TCP or UDP proxying for non-HTTP services.

Specific capabilities depend on the product, version, and configuration. An HTTP-only reverse proxy cannot automatically proxy arbitrary TCP/UDP protocols.

### 3.3. Reverse proxies and backends

A reverse proxy typically creates a separate connection to the backend. Therefore:

- The client's TCP connection terminates at the proxy.
- The proxy opens a new upstream connection to the backend.
- The backend sees the proxy's IP as its TCP peer.
- The proxy may forward the original client IP via headers or a dedicated metadata protocol.
- Timeouts and keep-alive settings between client-proxy can differ from proxy-backend.

This matters when designing connection limits, logging, rate limiting, and client identity verification.

## 4. How do forward proxies and reverse proxies differ?

| Criterion | Forward proxy | Reverse proxy |
|---|---|---|
| Positioned on behalf of | Client | Server |
| Represents | One or more clients | One or more backends |
| What does the client know? | Usually knows and configures the proxy | Usually knows only the service hostname |
| Connection destination | External origins or permitted resources | Backend selected by the proxy |
| Common purposes | Outbound access control, filtering, caching | Inbound routing, TLS, protection, load distribution |
| Example | Enterprise Internet proxy | Proxy in front of web servers or APIs |

The name is determined by role along the request path, not solely by software. The same proxy software can be configured as either a forward proxy or a reverse proxy.

## 5. API gateways and application gateways

An API gateway is an application-layer gateway, typically serving as a unified entry point for multiple APIs or microservices. It can execute multiple functions before forwarding requests to target services.

    Mobile App / Browser / Partner
                 |
                 v
             API Gateway
           /      |       \
          v       v        v
       Users    Orders   Payments
       Service  Service  Service

### 5.1. Common functions

- **Request routing:** routing by host, path, HTTP method, header, or version.
- **Authentication:** verifying tokens, API keys, or credentials.
- **Authorization:** checking whether a client/user has permission to invoke an API.
- **Rate limiting:** capping requests by user, key, IP, or tenant.
- **Quotas:** capping total usage over a time window.
- **Request/response transformation:** rewriting headers, paths, payloads, or formats as needed.
- **Protocol translation:** converting between supported protocols.
- **Aggregation:** calling multiple backends and combining results for a single client request.
- **Observability:** emitting logs, metrics, and traces.
- **Version routing:** directing requests to the matching API or service version.

### 5.2. An API gateway does not replace backend authorization

A gateway can validate tokens and reject invalid requests at the edge. However, individual services must still enforce permissions on the resources they own. For instance, the gateway knows a user is logged in, while the orders service must verify whether that user is allowed to view a specific order.

Relying solely on the gateway means internal calls or service-to-service traffic could bypass policy. Authorization belongs at the data ownership boundary, while the gateway enforces shared edge controls.

### 5.3. Gateway aggregation

A mobile app endpoint might need profile details, recent orders, and payment status. The gateway can query multiple services and combine the responses.

Advantages:

- Fewer round trips for the client.
- Reduced orchestration complexity on the client.
- Gateway can tailor response shapes to specific client needs.

Costs:

- Gateway accumulates aggregation logic and dependencies on multiple backends.
- One slow backend can stretch overall request latency.
- Requires per-branch timeouts and partial failure policies.
- Excessive aggregation can turn the gateway into a new monolith.

### 5.4. Gateway vs. default network gateway

An API gateway understands application requests such as HTTP methods, paths, or tokens. A default network gateway is an IP-layer next hop forwarding packets outside a subnet. A system can involve both:

    Application request
          |
          v
       API Gateway
          |
          v
    IP routing / default gateway
          |
          v
       Network

Never use these two terms interchangeably.

## 6. What is load balancing?

Load balancing distributes work across multiple backends or workers. In web systems, a load balancer receives connections or requests and selects a backend from a pool.

    Clients
       |
       v
    Load Balancer
       |
       +--------> Backend 1
       +--------> Backend 2
       +--------> Backend 3

Goals:

- Increase aggregate throughput by utilizing multiple instances.
- Prevent any single backend from receiving excessive requests.
- Maintain service availability when an instance fails or undergoes maintenance.
- Distribute requests according to differing backend capacities.
- Support horizontal scaling by adding or removing instances.

Load balancing does not automatically make an application scalable. If all backends still depend on a single database, central cache, or rate-limited external service, the bottleneck simply shifts elsewhere.

### 6.1. Backend pool

A backend pool is the set of destinations a load balancer can choose from. Each backend may be described by:

- IP address or hostname and port.
- Weight or capacity.
- Health status.
- Region or availability zone.
- Version label or service group.
- Connection limits and timeout policies.

Pools can be statically configured or dynamically updated via service discovery/orchestrators.

### 6.2. Active-active vs. active-passive

**Active-active:** multiple backends serve traffic concurrently under normal operation. If one backend fails, traffic shifts to the remaining backends.

**Active-passive:** a primary backend handles traffic while a standby backend waits to take over during failures or planned failover.

Active-active generally utilizes resources better but requires application data and state to be designed accordingly. Active-passive can be simpler in some systems, though standby capacity sits idle and failover still requires testing.

### 6.3. A load balancer is not always a reverse proxy

An L4 load balancer can distribute TCP/UDP flows without decrypting HTTP. It may use NAT, direct server return, or other network mechanisms. An L7 reverse proxy typically terminates the application protocol and opens a new upstream connection.

Both roles may coexist in one product, yet their handling of connections, TLS, headers, and requests differs.

## 7. Layer 4 vs. Layer 7 load balancing

**Layer 4 (L4)** operates on transport metadata such as IP addresses, ports, and TCP/UDP protocols. **Layer 7 (L7)** understands application protocols such as HTTP and can route by hostname, path, method, headers, or cookies.

| Criterion | L4 load balancing | L7 load balancing |
|---|---|---|
| Info used to pick target | IP, port, protocol, flow | Host, path, method, header, cookie, permitted application payload |
| Understands HTTP | Not required | Yes |
| URL-based routing | No | Yes |
| TLS | Can forward TLS or handle per supported mode | Can terminate TLS to inspect HTTP, or use passthrough per config |
| Processing cost | Typically lower | Typically higher due to protocol parsing |
| API policy enforcement | Limited | Richer |
| Example | Pick TCP server per flow | Route `/api/orders` to Orders service |

### 7.1. L4 load balancing

An L4 load balancer typically picks a backend when a flow or connection is established. It does not need to inspect HTTP request bodies or URLs. This suits:

- Non-HTTP TCP services.
- Connection-level database proxying.
- Certain gaming or streaming workloads.
- TLS passthrough distribution when decryption at the load balancer is unwanted.

Because L4 is generally unaware of individual requests inside an HTTP keep-alive connection, it cannot distribute separate HTTP requests independently if multiple requests share one TCP connection.

### 7.2. L7 load balancing

An L7 proxy can read HTTP requests after terminating TLS or over plaintext HTTP. It can select backends by:

- Hostname, e.g., `api.example.test`.
- Path, e.g., `/orders` or `/payments`.
- HTTP method.
- Headers or cookies.
- Query parameters where policy permits.
- API version or tenant metadata.

L7 routing is flexible but requires hardening parsers, normalizing URLs, and sanitizing untrusted headers. Decrypting TLS and parsing requests also consume CPU, memory, and can add latency.

### 7.3. TLS passthrough vs. TLS termination

With TLS passthrough, the load balancer forwards the TLS stream without decrypting contents. It may route using IP/port or handshake metadata such as SNI if supported, but cannot read HTTP paths inside TLS.

With TLS termination, the proxy terminates the client's TLS session, decrypts HTTP, and can pick backends from request contents. The proxy can open a new TLS connection to the backend to encrypt the internal hop.

Never assume internal networks are always trustworthy or need no TLS. The decision to encrypt upstream traffic depends on threat models, compliance requirements, and certificate management.

## 8. Backend selection algorithms

Load balancers offer multiple backend selection algorithms. No single algorithm is optimal for every workload.

### 8.1. Round robin

Round robin cycles sequentially through backends:

    Request 1 -> Backend A
    Request 2 -> Backend B
    Request 3 -> Backend C
    Request 4 -> Backend A

Advantages:

- Simple and predictable.
- Distributes request counts fairly evenly if requests have similar costs.
- Minimal dynamic load state needed.

Limitations:

- Ignores processing duration or in-flight request counts.
- Backends with unequal capacities may be unevenly utilized.
- Varying request durations can create imbalance despite equal request counts.

### 8.2. Weighted round robin

Weighted round robin assigns weights to backends. Higher-capacity backends receive more requests.

Example:

| Backend | Weight | Approximate target request share |
|---|---:|---:|
| A | 5 | 50% |
| B | 3 | 30% |
| C | 2 | 20% |

Weights can reflect CPU, RAM, machine specs, or measured capacity. If workloads shift or backends become bottlenecked on another resource, static weights may become inaccurate.

### 8.3. Least connections

Least connections picks the backend with the fewest active connections. This helps when connection lifetimes vary, such as WebSockets or long-running requests.

However, connection counts do not always reflect workload:

- An open connection might be completely idle.
- One connection might be executing a heavy query.
- Backends may differ in capacity.
- HTTP/2 multiplexes many requests over a single connection.

Thus, least connections is an approximate signal, not an exact measurement of CPU load or request cost.

### 8.4. Least response time

Least response time selects backends based on observed latency, optionally combined with active connections or weights. Measurements must be smoothed to avoid overreacting to isolated spikes.

If an algorithm aggressively shifts traffic onto whichever backend just responded fastest, it can induce feedback loops that overload that backend suddenly. Smoothing, caps, and health signals are needed.

### 8.5. Random and power of two choices

Random picks a backend at random. A variant called power of two choices samples two random backends and picks the one with lower load per a chosen metric. This achieves good distribution with lower state overhead than scanning the best backend across the entire pool.

### 8.6. IP hash and consistent hashing

IP hash uses the client address or another key to deterministically select a backend. Consistent hashing maps keys onto a hash ring to minimize how many keys move when the pool changes.

These approaches help preserve cache locality or per-user/key affinity. However:

- Clients behind NAT may share the same IP address.
- Client IP addresses may change.
- A hot key can overload a single backend.
- Adding/removing backends still remaps a fraction of keys.
- Consistent hashing does not guarantee backends stay healthy or evenly loaded.

## 9. Session affinity and application state

**Session affinity** (sticky sessions) attempts to route requests from the same client/session to the same backend for a duration. Implementations may use cookies, source IP hashing, or routing tokens.

Sticky sessions can be necessary if an application stores session state in local backend memory. However, they reduce flexibility:

- One backend can become overloaded while others sit idle.
- If a backend crashes, local session state may be lost.
- Clients switching networks or expiring cookies may jump to a different backend.
- Rolling updates and scale-in become harder to manage.

A more scalable design keeps the web tier stateless and stores sessions in a shared store or signed tokens. Even then, the shared session store becomes a dependency that must be scaled and secured.

### 9.1. Sticky sessions do not replace consistency

If a user's requests hit two different backends, business data still needs to live in a data system with clear consistency rules. Affinity only steers requests; it does not keep local data copies synchronized.

## 10. Health checks and removing backends from the pool

A load balancer needs to know which backends can serve requests. **Health checks** monitor backend status and update the pool.

### 10.1. Active health checks

The load balancer proactively sends periodic probes:

- TCP connect to verify the port accepts connections.
- HTTP GET to a health endpoint.
- Checking response status or body.
- Verifying a critical dependency if the endpoint is designed appropriately.

Health endpoints should reflect readiness according to their purpose. Checking every external dependency inside a single probe can cause a dependency hiccup to mark all instances unhealthy, triggering a cascading failure.

### 10.2. Passive health checks

Passive health checks infer health from live traffic:

- Rising error rates.
- Upstream connection resets.
- Repeated timeouts.
- Latency exceeding thresholds.

Passive checks reflect real traffic, though they detect failures after some clients have already been impacted. They are often paired with active checks.

### 10.3. Thresholds and recovery

A single failed probe should not immediately eject a backend. Load balancers typically configure:

- Consecutive failures before marking unhealthy.
- Consecutive successes before restoring a backend.
- Interval between probes.
- Probe timeout.
- Slow start when a backend recovers.

If thresholds are too sensitive, backends can flap in and out of the pool continuously. If too lenient, requests keep hitting failing backends.

### 10.4. Draining and graceful shutdown

During new deployments or scale-in, a backend should enter a draining state:

1. Stop accepting new connections or requests.
2. Allow in-flight requests to finish within a grace period.
3. Close remaining connections per policy.
4. Only then stop the process or container.

For WebSockets or long streaming requests, draining durations need dedicated planning. Terminating a backend abruptly drops client connections and forces reconnects.

## 11. TLS termination and protecting upstream connections

Reverse proxies commonly terminate TLS from clients. The proxy holds the certificate and private key for the public hostname, decrypts requests, and forwards them to backends.

### 11.1. TLS termination

    Client
      |
      | HTTPS / TLS session 1
      v
    Reverse Proxy
      |
      | HTTP or HTTPS / TLS session 2
      v
    Backend

Benefits:

- Centralized management of certificates and TLS configuration.
- Offloads TLS work from backends.
- Enables L7 routing, WAF, auth, or caching after decryption.
- Allows sharing one public hostname across multiple backends.

Risks:

- The proxy handles plaintext data.
- Centralized private keys must be strictly protected.
- If upstream uses unencrypted HTTP over untrusted networks, traffic can be sniffed or altered.
- Expired certificates or misconfigured ciphers can make the service unreachable.

### 11.2. Re-encryption

With re-encryption, the proxy terminates client TLS and opens a new TLS session to the backend. This protects data across both hops.

When connecting upstream with TLS, the proxy should verify the backend certificate and hostname/SAN per configuration. Enabling TLS without certificate verification encrypts the wire without authenticating server identity.

### 11.3. Mutual TLS

Mutual TLS (mTLS) requires both client and server to authenticate certificates. In proxy architectures:

- Clients can authenticate the proxy using the server certificate.
- Proxies can authenticate backends using backend certificates.
- Backends can authenticate the proxy using a client certificate.
- Proxies can authenticate original clients if end-to-end TLS or dedicated identity mechanisms are designed appropriately.

When a proxy terminates client TLS, backends usually do not verify the original client's certificate directly. The proxy must pass verified identity over a trusted channel, and backends must trust identity headers only from authenticated proxies.

## 12. Forwarding the original client address

When a reverse proxy opens a new connection to a backend, the TCP peer address is the proxy's address. If the application needs the original client IP for logging, rate limiting, or policy checks, the proxy must forward it via a trusted mechanism.

### 12.1. X-Forwarded-For

The `X-Forwarded-For` header typically carries a list of IP addresses through proxies:

    X-Forwarded-For: 198.51.100.24, 203.0.113.10

The first address may represent the original client; subsequent addresses are appended by successive proxies. Exact interpretation depends on topology and trust rules.

### 12.2. Forwarded

The `Forwarded` header is standardized in HTTP and can carry parameters such as `for`, `by`, `host`, and `proto`. Illustrative example:

~~~http
Forwarded: for=198.51.100.24;proto=https;host=app.example.test
~~~

These headers are request-borne data. A client can forge them unless edge proxies strip or overwrite untrusted headers.

### 12.3. Trusted proxy rules

Backends must not blindly trust `X-Forwarded-For` or `Forwarded` values from arbitrary peers.

A safe workflow:

1. Allow backends to accept connections only from controlled reverse proxies or proxy networks.
2. Edge proxies strip client-supplied forwarding headers and record the actual client address they observe.
3. Each trusted proxy appends metadata under a consistent convention.
4. Backends parse chains only across configured trusted hop counts or proxy CIDRs.
5. Never rely on an arbitrary header as the sole basis for critical security decisions.

If an application trusts spoofed IPs, attackers can evade IP rate limits, falsify audit logs, or bypass allowlists.

### 12.4. PROXY protocol

Some load balancers use the PROXY protocol to transmit original connection metadata at the start of a stream prior to application data. Backends must be explicitly configured to parse it; if a backend does not support it while receiving a PROXY header, it will misparse initial bytes as application data.

PROXY protocol is not an HTTP header and does not self-authenticate its sender. Enable it only on protected listeners so clients cannot spoof metadata.

## 13. Timeouts, retries, and connection pooling

Proxies and gateways introduce an extra hop, requiring timeouts at each stage:

- DNS resolution.
- TCP connect to backend.
- TLS handshake.
- Waiting for first response byte.
- Response read duration.
- Request write or upload duration.
- Overall request deadline.

### 13.1. Why are timeouts needed?

If a backend hangs without proxy timeouts, connections tie up sockets, memory buffers, and workers for long periods. Enough stalled requests can exhaust resources even when backends produce no output.

Timeouts must fit the request type. A quick lookup API might have a few-second deadline; large uploads or streams need different policies. Never apply a single uniform timeout to every endpoint.

### 13.2. Retries

A proxy may try another backend on connection failures or transient errors. Yet retries can worsen outages:

- The backend already processed the request and the response got lost; retrying can duplicate actions.
- Multi-layer retries multiply calls hitting backends.
- Under backend overload, retries amplify traffic and prolong incidents.
- Retrying non-idempotent requests can duplicate orders or payments.

Retry only explicitly retryable errors, cap attempt counts and total duration, apply backoff with jitter where appropriate, and favor idempotent requests or idempotency keys.

### 13.3. End-to-end timeouts and deadlines

Suppose a client allows 3 seconds total. If a gateway waits 3 seconds on one backend and then another 3 seconds on a second service, total latency exceeds the client's deadline.

Deadlines should be propagated or managed consistently across services. Each layer should reserve budget for processing and returning responses, avoiding wasted work after the client has timed out.

### 13.4. Connection pooling and keep-alive

Proxies can keep upstream connections pooled for reuse, cutting TCP and TLS handshake overhead. Pools need limits:

- Maximum connections per backend.
- Concurrent requests per connection per protocol.
- Idle timeout before closing.
- Policies when backend addresses or certificates rotate.

HTTP/2 can multiplex multiple streams over one TCP connection. That cuts connection counts, though TCP-level issues or connection congestion can affect all shared streams at once.

## 14. Circuit breakers and outlier detection

A **circuit breaker** prevents the system from repeatedly calling a failing dependency for a period of time. A common model has three states:

- Closed: requests flow through; error counters are tracked.
- Open: requests are rejected immediately (fail fast) to protect the system.
- Half-open: a limited number of probe requests are allowed through to check if the backend has recovered.

Circuit breakers typically live in client libraries, service meshes, or gateways depending on architecture. They differ from health checks:

- Health checks verify whether a backend responds to probes.
- Circuit breakers act on live dependency call outcomes to control further traffic.

**Outlier detection** temporarily ejects backends exhibiting anomalous error rates or latencies compared to peers. Thresholds and ejection durations must be tuned carefully; overly aggressive settings cause continuous flapping and concentrate load onto remaining backends.

## 15. Caching at reverse proxies and gateways

Reverse proxies can cache responses to cut backend load and latency. Caching fits reusable content with clear freshness rules.

### 15.1. Cache keys

Cache keys are typically built from the URL and optionally host, method, or selected request headers. If responses vary by language, encoding, or other headers, caches must account for those variants.

HTTP uses the `Vary` header to declare which request headers affect representations. Caches ignoring `Vary` can serve wrong content to clients.

### 15.2. Private content

Never casually cache responses containing personal data or user-scoped permissions. Caches must respect `Cache-Control`, `Authorization`, `Cookie`, and application policies.

A dangerous mistake is building cache keys without user/tenant isolation when responses depend on identity. One user's data could then be served to another user.

### 15.3. Cache invalidation

When backend data changes, caches may hold stale entries until TTL expires or invalidation occurs. Design should clarify:

- Per-data-type TTLs.
- Purge or refresh mechanisms.
- Whether stale responses are acceptable.
- Cache stampede mitigation when many requests miss simultaneously.
- Distinguishing cache hits, misses, and bypasses.

Caching boosts performance while introducing another data copy with its own lifecycle; understand its consistency and access implications.

## 16. Security at proxies and gateways

Proxies form a critical security boundary because they receive external client input and forward it into backends. Key risks to address:

### 16.1. Open proxies and access control

Forward proxies must not allow open Internet access to arbitrary users. Reverse proxies must not leave admin backends or internal ports directly reachable from the Internet if architecture dictates proxy-only access.

Use firewalls/security groups, authentication, allowlists, network policies, and resource limits to control access paths.

### 16.2. Host header injection

HTTP `Host` or `:authority` can influence routing, generated absolute URLs, and password reset links. If applications trust arbitrary host headers, attackers can forge malicious links or route to unintended virtual hosts.

Proxies and backends should validate allowed hostnames, configure explicit canonical hosts, and avoid building security-sensitive URLs from untrusted headers.

### 16.3. Request smuggling

Request smuggling can arise when proxies and backends disagree on request boundaries—such as conflicting `Content-Length` and `Transfer-Encoding` or inconsistent header handling.

Risk mitigations:

- Run updated proxy/backend versions.
- Normalize or reject requests with ambiguous framing.
- Avoid improperly forwarding hop-by-hop headers.
- Align parser configuration and protocol versions.
- Test traffic across the full proxy chain, not backends in isolation.

### 16.4. SSRF through gateways

If a gateway accepts target URLs from clients and fetches them directly, it can become an SSRF (Server-Side Request Forgery) vector. Attackers may coerce the gateway into accessing metadata endpoints, localhost, or internal services.

Restrict schemes, hostnames, IP ranges, and redirects; re-verify resolved IPs after DNS lookup; block private/link-local ranges when disallowed; and enforce network-level egress controls.

### 16.5. Rate limiting and resource limits

Rate limits can key off IP, user, API key, tenant, or route. Relying on client IPs from forwarding headers without validating trust chains lets attackers spoof IPs to bypass limits.

Beyond request rates, limit:

- Concurrent connections.
- Request body size.
- Header size.
- Upload duration.
- Response buffering.
- Queued requests awaiting backends.
- Timeouts and total processing time.

Rate limiting does not replace authentication and authorization. An authenticated user can still issue unauthorized requests or exceed quotas.

## 17. Observability for proxies, gateways, and load balancers

Proxies sit directly on the request path, requiring visibility into timings and outcomes on both sides.

### 17.1. Access logs

A useful access log captures:

- Timestamp and request ID.
- Verified client IP and direct peer address.
- Normalized host, method, and path.
- Status code returned to the client.
- Selected upstream/backend.
- Upstream status code.
- Request duration and upstream response time.
- Bytes sent/received.
- Cache status if applicable.
- TLS version or connection metadata, without logging secrets.

Never log full `Authorization` headers, cookies, tokens, or sensitive payloads. Logs need proper retention, access controls, and deletion policies.

### 17.2. Metrics

Essential metrics include:

- Request rate by route/status.
- Proxy and upstream error rates.
- p50/p95/p99 latency.
- Active/idle connection counts.
- Queue depth and pending requests.
- Healthy/unhealthy backend counts.
- Retry counts, timeout counts, and circuit breaker states.
- Cache hit/miss ratios.
- TLS handshake failures.
- Proxy CPU, memory, and file descriptors.

Looking solely at proxy CPU can miss slow backends or growing queues. Monitor both proxies and backends.

### 17.3. Distributed tracing

Trace context tracks a request across gateways and multiple services. Gateways should propagate or initiate trace context per active standards, while never trusting arbitrary trace headers for security decisions.

A trace might reveal:

    Client -> Edge Proxy -> API Gateway
                         |-> User Service
                         |-> Order Service
                         |-> Payment Service

If the gateway takes 800 ms while services take 50 ms, the remainder may lie in queuing, connection pools, DNS, TLS, or aggregation. Traces isolate these intervals.

## 18. Example reverse proxy configuration with Nginx

The example below illustrates a simple HTTP reverse proxy with two backends. This is an educational configuration; real deployments require tuning TLS, headers, timeouts, logging, health checks, and security for the environment.

~~~nginx
upstream app_backend {
    least_conn;
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 2s;
        proxy_send_timeout 10s;
        proxy_read_timeout 10s;
    }
}
~~~

### 18.1. Reading the configuration

- `upstream` defines the backend pool eligible to receive requests.
- `least_conn` selects the backend with fewer active connections per Nginx's algorithm.
- `proxy_pass` forwards requests to the upstream group.
- `proxy_set_header` sets metadata so backends know the original host, client IP, and scheme per configuration.
- Timeout directives bound durations for the corresponding upstream stages.

In this configuration, the listener uses HTTP to keep focus on routing. Never use plaintext HTTP publicly for sensitive data. For HTTPS, configure certificates, secure TLS protocols/ciphers, and encrypt upstream connections with HTTPS if backend networks require encryption.

### 18.2. Caution with X-Forwarded-For

`$proxy_add_x_forwarded_for` appends the current peer address to any existing `X-Forwarded-For` header. If Nginx is the edge proxy directly receiving Internet connections, configure how forged client headers are stripped or use real-IP directives trusting only known upstream proxies.

If Nginx sits behind a CDN or another load balancer, list only that layer's address ranges as trusted proxies. Never trust forwarding headers from arbitrary sources.

### 18.3. WebSockets

WebSockets start with an HTTP Upgrade in HTTP/1.1. Proxies must properly forward `Upgrade`/`Connection` headers and keep connections open long enough for WebSocket sessions. Idle timeouts, heartbeats, and draining must match long-lived connections.

### 18.4. Health checks

Active health check support depends on the Nginx version and modules used. Certain active health check features belong to Nginx Plus or third-party modules; do not assume every Nginx OSS build shares identical capabilities. Orchestrators, service discovery, or external monitors can be paired to remove unhealthy backends.

## 19. Example API gateway routing by path

Suppose one public hostname serves three APIs:

| Path | Backend | Policy |
|---|---|---|
| `/users/` | User Service | Token authentication, per-user rate limit |
| `/orders/` | Order Service | Authentication and order ownership check |
| `/payments/` | Payment Service | Strong authentication, idempotency keys, and audit |

The gateway can route by path, yet each service remains responsible for checking permissions on its own data.

A request:

    POST /orders/123/cancel
          |
          v
    API Gateway
      - verify token
      - enforce rate limit
      - attach request ID
          |
          v
    Order Service
      - verify ownership of order 123
      - verify order status
      - execute business logic
          |
          v
    Response

If the gateway verifies only the token without Order Service checking resource ownership, users might alter IDs to access someone else's orders. That is an object-level authorization flaw.

## 20. Failure handling and failure scenarios

### 20.1. A backend fails

1. Health checks or passive signals detect the failure.
2. The load balancer marks the backend unhealthy.
3. New requests route to remaining healthy backends.
4. Alerts fire if remaining capacity is insufficient.
5. Once the backend recovers, slow start or thresholds prevent slamming it with full traffic immediately.

If only one healthy backend remains, surging load can overload it too. Failover does not replace capacity planning.

### 20.2. A proxy fails

If a proxy is the sole entry point, it becomes a single point of failure. Mitigations:

- Run multiple proxy instances across distinct failure domains.
- Use suitable load balancers or DNS/anycast to steer clients to healthy instances.
- Keep configurations and certificates synchronized.
- Test failover and rollout procedures.
- Monitor capacity when an instance drops.

Multiple proxy instances sharing one broken control plane, zone, or certificate store still share a single failure domain.

### 20.3. A backend is slow but not failing

The backend still returns responses, yet latency climbs. If a load balancer checks only TCP connect, it keeps sending requests to the slow backend.

Combine latency metrics, passive health, outlier detection, concurrency limits, and circuit breakers. Avoid ejecting backends over brief transient spikes.

### 20.4. Retry storms

When one backend fails, many proxies or clients retry concurrently, piling extra requests onto remaining backends. Higher load slows remaining backends, triggering further retries and risking cascading failure.

Mitigate via:

- Retry limits and overall deadlines.
- Exponential backoff with jitter.
- Traffic-proportional retry budgets.
- Circuit breakers and load shedding.
- Never retrying unsafe requests without idempotency.

### 20.5. Gateway becomes a bottleneck

Because the gateway handles every request, it can bottleneck on TLS CPU, parsing, synchronous logging, policy engines, or aggregation.

Measure each stage, scale gateways to capacity, offload synchronous work off the request path, and avoid embedding heavy business logic inside gateways.

## 21. Common deployment patterns

### 21.1. Edge reverse proxy

A tier of reverse proxies receives all Internet traffic, terminates TLS, enforces WAF/rate limits, and forwards requests into the service network.

Suitable when a centralized inbound control point is needed. Protect proxies from overload and prevent backends from bypassing policy via direct access.

### 21.2. API gateway in front of microservices

An API gateway receives requests from web/mobile/partners and routes to multiple microservices. It can provide unified auth, quotas, and version routing.

Suitable when multiple APIs require consistent access policies. Keep the gateway thin to avoid turning it into a repository for business logic.

### 21.3. Internal load balancing

Service A calls Service B via an internal load balancer or service discovery. Traffic does not need to traverse the public edge proxy.

This supports internal load distribution and service-to-service communication. Maintain identity, authorization, and observability for internal traffic too.

### 21.4. Service mesh

A service mesh typically uses sidecar proxies or an ambient data plane to handle service-to-service traffic, mTLS, telemetry, and policy. A control plane distributes configuration and identity.

Service meshes often run proxies like Envoy in the data plane, though not every API gateway is a service mesh. Gateways typically manage north-south traffic or API entry points; meshes focus on east-west service communication, even though deployment boundaries can overlap.

## 22. Choosing the right component

| Need | Component typically considered |
|---|---|
| Control client Internet access | Forward proxy |
| Hide backends and terminate inbound TLS | Reverse proxy |
| Distribute HTTP requests across backends | L7 load balancer / reverse proxy |
| Distribute TCP/UDP flows without parsing HTTP | L4 load balancer |
| API auth, quotas, versioning, and routing | API gateway |
| Internal communication with mTLS and uniform telemetry | Service mesh or internal proxy |
| Cache public content | CDN or reverse proxy cache |

When choosing, weigh protocol count, request inspection needs, latency budget, security requirements, operability, health discovery, scalability, and cost.

## 23. Practice: designing a request path

Design a web service with a public hostname, two backend instances, and an internal API.

### Part A — Draw the architecture

1. Draw clients, DNS, reverse proxy/load balancer, and two backends.
2. Add an API gateway if multiple API groups exist.
3. Mark where TLS terminates and where upstream TLS starts.
4. Mark the boundary between public and internal networks.
5. Indicate health check paths and metrics/logging pipelines.

### Part B — Select algorithms

1. Use round robin when backends have similar capacities and uniform request costs.
2. Try weighted round robin if one backend has greater capacity.
3. Try least connections if workloads hold long-lived connections.
4. Try consistent hashing if affinity or cache locality is required.
5. Document trade-offs and scenarios where the chosen algorithm fits poorly.

### Part C — Design failure handling

1. Set active health checks and thresholds.
2. Define connect, response, and overall deadline timeouts.
3. Retry only safe/eligible errors with attempt limits and backoff.
4. Define draining during rollouts.
5. Define behavior when all backends are unhealthy.

### Part D — Security and identity

1. Allow backends to accept traffic only from permitted proxies.
2. Strip/rewrite forwarding headers at edge proxies.
3. Configure trusted proxy chains.
4. Verify upstream certificates when using TLS.
5. Enforce authentication and authorization at gateways and services by responsibility.
6. Bound request body, header, connection, and rate limits.

### Part E — Testing

- Send normal requests and confirm backend selection.
- Stop one backend and observe health status and traffic shifting.
- Inject backend latency to observe timeouts/outliers.
- Send spoofed `X-Forwarded-For` headers and verify the proxy overwrites them properly.
- Test retryable requests without causing duplicate operations.
- Follow access logs, metrics, and traces across hops.

## 24. Common misconceptions

- **Forward proxies and reverse proxies are not distinguished by software.** Roles depend on whether the proxy represents clients or backends.
- **An API gateway is not a default network gateway.** One understands application protocols, while the other forwards IP packets.
- **A load balancer is not necessarily an L7 reverse proxy.** L4 can distribute TCP/UDP flows without decrypting HTTP.
- **L4 cannot route by HTTP path without decrypting content.** It normally selects backends per flow/connection.
- **Round robin does not balance processing time.** It only alternates backend selection.
- **Least connections does not accurately measure CPU.** A connection can be idle or extremely heavy.
- **Passing health checks does not prove every API works.** Probes should match intended readiness without triggering dependency cascades.
- **TLS termination is not end-to-end TLS.** Re-encryption or mTLS may be needed on upstream hops.
- **X-Forwarded-For is not inherently trustworthy.** Backends should trust metadata only from verified proxy chains.
- **Sticky sessions do not replace shared state storage.** Failing backends can wipe local sessions.
- **Retries are not always safe.** Already-processed requests can execute twice.
- **Caches can leak data if cache keys ignore identity.** Private responses require explicit policies.
- **Adding a gateway does not automatically raise availability.** Gateways can become bottlenecks or single points of failure.
- **Proxies do not replace service-level authorization.** Services must verify permissions on resources they own.

## 25. Self-check

1. Who does a forward proxy represent and who does a reverse proxy represent?
2. Why do clients typically not need backend addresses when using a reverse proxy?
3. How does an API gateway differ from a default network gateway?
4. How does load balancing differ functionally from a reverse proxy?
5. How do L4 and L7 load balancing differ in routing information?
6. What types of backends suit round robin vs. weighted round robin?
7. Why is least connections not a perfect metric for backend load?
8. How does consistent hashing support cache locality and affinity?
9. How do active and passive health checks differ?
10. How does draining enable safer backend deployments?
11. How does TLS termination differ from re-encryption and TLS passthrough?
12. Why should backends not trust arbitrary `X-Forwarded-For` values?
13. How can retries cause duplicate operations and retry storms?
14. How does a circuit breaker differ from a health check?
15. How do cache keys and `Vary` affect response privacy?
16. How can request smuggling and SSRF arise at proxies/gateways?
17. Which metrics distinguish whether the proxy or backend is the bottleneck?
18. When should you choose an API gateway, internal load balancer, or service mesh?

Being able to answer these questions allows learners to trace request paths through proxies and gateways, pick load-balancing strategies suited to workloads, explain health checks/TLS/trusted proxies, and design appropriate timeouts, retries, caching, and security policies for service architectures.
