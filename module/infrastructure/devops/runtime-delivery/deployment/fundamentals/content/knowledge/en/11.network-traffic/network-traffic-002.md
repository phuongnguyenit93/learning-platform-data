# DNS, Load Balancers, Proxies, and Service Gateways

When deploying an application, simply starting new instances successfully is not enough for users to reach that version. Requests must also locate the right service address, traverse network layers, be routed to the appropriate backend, and reach only instances eligible to receive traffic. DNS, load balancers, proxies, and service gateways work together to perform this chain of tasks.

These components also determine how traffic is shifted during a release. A DNS change can take time to take effect for every client due to caching and open connections. A load balancer can shift a percentage of requests to a new version, while a reverse proxy or ingress gateway can route by hostname, path, header, or authentication policy. Understanding each layer's role helps you design rollouts, run post-release checks, and recover when errors occur.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson connects the request path with the deployment lifecycle: from domain names and endpoints, through the traffic ingestion layer, to services and running instances. The focus is on how DNS, load balancing, proxies, and ingress/gateways route traffic, check backend health, protect connections, and support safe version transitions.

## 1. The Path of a Request

A request from a browser or client typically passes through multiple layers. Depending on the architecture, some layers may be combined into a single service or omitted:

1. The client queries DNS to translate a hostname into an IP address or service information.
2. The client establishes a connection to the selected address, potentially through a CDN, firewall, or network edge.
3. A load balancer distributes the connection or request to a backend.
4. A reverse proxy or ingress gateway applies TLS, routing, authentication, and rate-limiting policies.
5. Service discovery or internal networking forwards the request to an eligible instance/Pod.
6. The application processes the request and calls required dependencies.
7. The response returns to the client through the intermediate layers.

~~~mermaid
flowchart LR
    C["Client"] --> DNS["DNS resolver"]
    DNS --> EDGE["Edge / load balancer address"]
    EDGE --> GW["Reverse proxy / ingress gateway"]
    GW --> SVC["Service discovery / service"]
    SVC --> APP1["Backend A"]
    SVC --> APP2["Backend B"]
    APP1 --> DEP["Database / dependency"]
    APP2 --> DEP
    APP1 --> GW
    APP2 --> GW
    GW --> C
~~~

This is a conceptual diagram. A cloud load balancer might simultaneously perform TLS termination and L7 routing; an ingress controller might configure the load balancer; a service mesh might add proxies per workload. Clarify responsibility boundaries in your actual architecture to avoid duplicate configurations or ambiguity over where policies are enforced.

## 2. DNS: Finding the Service Address

DNS (Domain Name System) maps a domain name or service name to the information needed for a client to connect. Users typically enter a hostname like **shop.example.com**, while DNS locates the corresponding IP address or alias.

### 2.1. Resolvers and Authoritative DNS

When a client needs to resolve a hostname, its network library or OS typically queries a recursive resolver. The resolver may serve the result from cache; if uncached, it queries DNS servers across the hierarchy to obtain an answer from the zone's authoritative name server.

Key roles:

- **Stub resolver:** component on the device or OS that sends queries to a recursive resolver.
- **Recursive resolver:** performs lookups on behalf of the client, caches results per TTL, and returns the answer.
- **Root server:** directs resolvers to servers managing the TLD.
- **TLD name server:** directs resolvers to the authoritative servers for a specific domain.
- **Authoritative name server:** provides authoritative records for the zone it manages.

A resolver may belong to an ISP, enterprise, public DNS provider, or internal DNS service. The actual resolution path can be shortened via caching.

### 2.2. Common DNS Record Types

| Record | Purpose | Usage example |
|---|---|---|
| A | Maps a hostname to IPv4 | `api.example.com` → `203.0.113.10` |
| AAAA | Maps a hostname to IPv6 | `api.example.com` → IPv6 address |
| CNAME | Creates an alias from one hostname to another | `www.example.com` → `edge.provider.net` |
| TXT | Stores structured text data | Domain verification, SPF, email policies |
| MX | Specifies mail exchanger | Routing email for a domain |
| NS | Specifies authoritative name servers for a zone | DNS delegation |
| SRV | Publishes service hostname, port, and priority/weight | Certain service discovery protocols |

Not every record is used to route web traffic. `A`/`AAAA` and `CNAME` are most directly involved in HTTP(S) hostname resolution. `CNAME` also has restrictions at the zone apex in many standard DNS systems; some providers offer proprietary alias/flattening mechanisms to handle root domains.

### 2.3. TTL and DNS Caching

TTL (Time To Live) defines how long a record may be cached according to DNS metadata. Lower TTLs help record updates get refreshed sooner by resolvers; higher TTLs reduce query volume and can improve cache efficiency.

TTL is not a guarantee that every client will switch to the new address in exactly that many seconds. Some resolvers or applications have custom caching behavior; clients may keep existing TCP/HTTP connections open; and connection pools may continue using the old backend even after DNS changes.

When preparing an endpoint migration:

- Check the current TTL before making changes.
- If lowering the TTL, do so early enough for records cached under the old TTL to expire under normal caching behavior.
- Verify the authoritative record and query results across multiple recursive resolvers.
- Keep the old backend running for an appropriate transition period.
- Monitor traffic to both old and new addresses.
- Decommission the old backend only after confirming traffic has shifted and old connections have finished.

### 2.4. DNS in Deployments and Recovery

DNS can assist in switching a service between two endpoints, such as moving a hostname from a blue load balancer to green. However, DNS is generally not suitable for precise per-request canary percentages because:

- Resolvers cache results according to TTL.
- Clients and libraries may cache longer than expected.
- Open connections do not automatically switch to the new record.
- Different resolvers may distribute or cache answers differently.
- DNS weighted routing generally distributes by query or provider mechanics, without guaranteeing actual request ratios.

Therefore, DNS fits relatively coarse endpoint transitions; load balancers, gateways, or service meshes are better suited for canaries based on requests, headers, cookies, or controlled traffic percentages.

## 3. Load Balancers

A load balancer accepts connections or requests from clients and distributes them across a pool of backends. The goal is efficient resource utilization, higher availability, and preventing a single instance from taking all the load.

### 3.1. Layer 4 and Layer 7

Load balancers commonly operate at Layer 4 or Layer 7 of the network model:

| Type | Information typically used | Example |
|---|---|---|
| L4 load balancer | IP, protocol, port, and connection state | TCP/UDP forwarding |
| L7 load balancer | HTTP method, host, path, headers, cookies, and application attributes | Routing `/api` to API backends, `/images` to static services |

L4 has minimal awareness of application content and works across diverse TCP/UDP protocols. L7 can apply HTTP-based routing and per-request policies, but must parse the application protocol and typically consumes more resources.

A single product may support both L4 and L7. Read the actual listener mode, protocol, and platform features rather than inferring behavior from the product name alone.

### 3.2. Common Distribution Algorithms

- **Round robin:** sends requests/connections to backends sequentially in turn.
- **Weighted round robin:** distributes according to configured weights; higher-weight backends receive a larger share.
- **Least connections:** prefers the backend with fewer active connections.
- **Least requests:** prefers the backend handling fewer requests, if supported.
- **Consistent hashing:** maps based on a key such as client ID to increase the likelihood that the same key hits the same backend.
- **Random or power of two choices:** selects a backend via controlled randomization.

No algorithm is optimal for every application. Round robin is simple but can become unbalanced when request durations vary widely. Least connections helps with long-lived connections, though connection count does not always reflect CPU or request weight. Consistent hashing improves locality but can create hotspots if keys are skewed.

### 3.3. Health Checks and Backend Eligibility

Load balancers typically check backends to decide whether to send them traffic. Health checks may include:

- TCP connect: verifies the port accepts connections.
- HTTP check: calls a configured path and inspects status code or response body.
- HTTPS check: probes an endpoint over TLS.
- Active check: the load balancer proactively sends periodic probes.
- Passive check: evaluates errors observed from live traffic.

A backend should receive traffic only when it meets readiness criteria. Health endpoints must accurately reflect serving capability. If an endpoint only confirms that the process is alive, it might report healthy even when the application cannot reach its database or process business logic.

Readiness and liveness have distinct goals. Readiness determines whether an instance is eligible for traffic; liveness detects whether a process needs to be restarted. Avoid tying liveness checks too deeply to unstable dependencies, or a dependency outage can cause all instances to restart continuously.

### 3.4. Connection Draining and Graceful Shutdown

When removing a backend from a pool, a load balancer can stop sending new connections while allowing active connections to finish within a configured window. This mechanism is commonly called connection draining or deregistration delay.

Applications must also handle stop signals gracefully:

1. Mark the instance as no longer accepting new requests.
2. Wait for the load balancer/service discovery to update endpoints.
3. Finish in-flight requests within a bounded timeout.
4. Close database connections, queue consumers, and resources.
5. Exit before the termination grace period expires.

If an instance terminates abruptly, in-flight requests may be reset or fail. If the drain window is too long, rollouts and scale-in operations slow down. Set timeouts according to request characteristics and coordinate across the load balancer, orchestrator, and application.

## 4. Proxies: Intermediaries Receiving and Forwarding Requests

A proxy is an intermediary positioned between client and server or between services. Two common patterns are forward proxies and reverse proxies.

### 4.1. Forward Proxy

A forward proxy acts on behalf of clients accessing external resources. It is commonly used to:

- Control outbound Internet access from corporate networks.
- Enforce URL or domain filtering policies.
- Log and inspect traffic according to policy.
- Cache eligible content.
- Hide internal client network addresses from destination servers in certain setups.

Clients are usually explicitly configured to send requests through a forward proxy or use OS/network proxy settings.

### 4.2. Reverse Proxy

A reverse proxy sits in front of one or more backends and represents the server to clients. Clients connect to the reverse proxy, which selects a backend and forwards the request.

Common functions:

- TLS termination or TLS passthrough.
- Routing by hostname, path, or headers.
- Load balancing across backends.
- Authentication and authorization at the edge layer.
- Rate limiting, request size limits, and timeouts.
- Response compression, caching, or header rewriting.
- Recording access logs and metrics.
- Hiding internal backend topology.

Systems such as NGINX, Envoy, HAProxy, and cloud application load balancers can act as reverse proxies with varying feature sets.

### 4.3. Proxies and Forwarded Headers

When a reverse proxy forwards a request to a backend, the peer address seen by the backend may be the proxy's address. To preserve origin metadata, proxies can attach headers such as:

- `Forwarded`
- `X-Forwarded-For`
- `X-Forwarded-Proto`
- `X-Forwarded-Host`

Backends should trust these headers only when the request comes from a trusted proxy that strips or normalizes client-supplied values. If an application trusts arbitrary `X-Forwarded-For` headers from the Internet, clients can spoof source IPs, affecting audits, rate limiting, or access policies.

Some systems use the PROXY protocol to pass connection info at the transport layer. Proxy and backend must be configured consistently; if one expects PROXY protocol while the other sends plain HTTP, connections will fail.

## 5. Ingress and Gateways: Service Entry Points

An ingress or gateway manages inbound paths from external networks or between network domains into internal services. It typically combines reverse proxying, routing, TLS, and access policies.

### 5.1. Ingress Controllers in Kubernetes

In Kubernetes, an Ingress object defines HTTP/HTTPS routing rules by host and path. An Ingress resource requires an Ingress controller to implement those rules. Creating an Ingress object without an active controller will not automatically route traffic.

An Ingress controller typically:

- Watches Ingress resources and related Services/Endpoints.
- Generates or updates proxy/load balancer configuration.
- Routes by hostname and path.
- Terminates TLS using configured certificates.
- Updates backends as Pod readiness changes.

The Ingress API remains supported in Kubernetes, though its model is relatively simple and less extensible. The Gateway API offers a richer model for multiple roles and route types; for new designs, evaluate the Gateway API and the support level of your chosen implementation.

### 5.2. Gateway API

The Gateway API separates responsibilities more cleanly across infrastructure providers, gateway operators, and route authors. Common resources:

- **GatewayClass:** specifies the type of gateway controller/implementation.
- **Gateway:** describes listeners, ports, protocols, hostnames, and TLS configuration.
- **HTTPRoute:** routes HTTP by host, path, headers, or query parameters depending on the implementation.
- **GRPCRoute/TLSRoute/TCPRoute:** supports other traffic types based on controller support.

This model supports namespace-scoped delegation and allows multiple teams to declare routes on a centrally managed gateway. Actual capabilities depend on the controller; verify weighted backends, header matching, retries, timeouts, and policy support before designing rollouts around them.

### 5.3. Ingress/Gateway vs. Service

A Kubernetes Service provides a stable access point for a set of Pods inside the cluster. An Ingress or Gateway typically handles inbound HTTP(S) traffic from outside and routes it to Services. They operate at different layers:

| Component | Scope | Role |
|---|---|---|
| Pod | Workload instance | Runs application containers |
| Service | Internal cluster connectivity | Provides a stable address and endpoint set |
| Ingress/Gateway | L7 or multi-protocol entry point | Routes from clients/external networks to services |
| External load balancer | Edge or network boundary | Delivers traffic from external networks to gateway/backends |

A platform may pair an external load balancer with an ingress controller. Clarify which layer owns the public IP, TLS certificates, health checks, and routing rules.

## 6. TLS Termination and Connection Protection

TLS protects confidentiality and data integrity in transit while authenticating servers via certificates. With a reverse proxy or gateway, several models exist:

- **TLS termination at the edge:** the client establishes TLS to the gateway; the gateway decrypts and forwards the request to the backend over an internal connection.
- **TLS re-encryption:** the gateway terminates client TLS and establishes a new TLS connection to the backend.
- **TLS passthrough:** the gateway forwards the TLS stream to the backend without decrypting application payloads, often relying on SNI if supported.

TLS termination simplifies certificate management at the edge, but requires protecting the path from gateway to backend. If data is sensitive or security policies mandate end-to-end encryption, use TLS re-encryption or another compliant model.

### 6.1. Certificates and SNI

Server Name Indication (SNI) allows a client to send the target hostname during the TLS handshake so the server can select the matching certificate when multiple domains share an IP/listener. Gateways need unexpired certificates with matching hostnames and trusted chains.

Before deploying, verify:

- Does the certificate have the right SAN/hostname?
- Is the chain complete and trusted by clients?
- Is the certificate valid and covered by a renewal plan?
- Are private keys stored and accessed securely?
- Does the gateway serve the right certificate per SNI?
- Does backend TLS verify the server certificate?

### 6.2. TLS and Rollouts

Changing certificates, cipher policies, or TLS versions can affect older clients and backends. Test handshakes from representative client groups, verify the certificate chain, and monitor TLS errors after deployment. If the gateway and backend use two separate TLS legs, check both legs.

## 7. Routing, Traffic Policies, and Version Distribution

Gateways and load balancers can route traffic based on several attributes:

- Hostname: `api.example.com` or `admin.example.com`.
- Path: `/v1`, `/v2`, `/checkout`.
- HTTP method or headers.
- Cookies or session keys.
- Source network or authenticated identity.
- Backend weights or locality policies.

### 7.1. Weighted Routing

Weighted routing distributes traffic across backends according to configured weights—for example, 90% to the old version and 10% to the new version. This works well for canaries when the gateway enforces weights per request.

Actual ratios can diverge over short windows due to:

- Low traffic volume or uneven request distribution.
- Session affinity keeping clients on one backend.
- Retried requests or requests excluded from measurements.
- Connection-level rather than per-request routing.
- Caching or client connection reuse.

Measure actual request ratios by version label or deployment metadata rather than relying solely on configured weights.

### 7.2. Session Affinity and Sticky Sessions

Sticky sessions keep a client or session bound to one backend for a period of time. This helps applications storing sessions in instance memory, but complicates rollouts:

- Some clients may stick to the old version longer.
- Old backends become harder to drain completely.
- Scaling replicas up or down can drop sessions.
- Load can become unevenly distributed.

Whenever possible, store sessions externally in shared storage or use stateless tokens to reduce dependence on a single instance. When affinity is required, define session lifetimes, version migration behavior, and handling when a backend leaves the pool.

### 7.3. Retries, Timeouts, and Circuit Breakers

Proxies/gateways can support retries, timeouts, and circuit breakers. These features mitigate transient failures, but can amplify load if misconfigured.

- Timeouts should be shorter than the overall request deadline while giving legitimate flows enough time.
- Retries should be capped, use backoff, and apply only to retryable errors.
- Do not retry non-idempotent writes without an idempotency key or duplicate-prevention mechanism.
- Circuit breakers can temporarily halt requests to failing backends.
- Monitor retry rates, timeout rates, and open-circuit counts.

Avoid configuring retries independently across multiple layers without calculating total attempts. If client, gateway, and service each retry three times, one original request can generate far more backend calls than intended.

## 8. Coordinating DNS, Load Balancers, and Gateways in Rollouts

Each layer offers a different granularity of traffic control:

| Layer | How changes are made | Control granularity | Key considerations |
|---|---|---|---|
| DNS | Change A/AAAA/CNAME or weighted records | Per resolver/client lookup | Caching, TTL, and existing connections |
| L4 load balancer | Change backend pool or connection weights | Per connection | Long-lived connections and protocols |
| L7 load balancer/proxy | Route by request, host, path, header, cookie, or weight | Per request or session depending on config | Retries, affinity, and per-backend metrics |
| Ingress/Gateway | Update routes, listeners, policies, and backends | By rules and implementation features | Rule precedence, propagation, and controller status |
| Service mesh | Internal routes, subsets, weights, and inter-service policies | Per request/connection depending on proxy | Sidecar/ambient config propagation and telemetry |

A rollout strategy can combine multiple layers. For example, DNS directs the hostname to the edge load balancer; the gateway routes 5% of requests to a canary service; service discovery selects ready Pods. When ramping traffic, you only adjust weights at the gateway if supported, leaving DNS unchanged.

### 8.1. Blue-Green via Gateway

In blue-green deployments, two backend groups are prepared side by side:

- Blue: the currently serving version.
- Green: the new version deployed and verified.

The gateway initially routes all traffic to blue. Once green passes health checks and smoke tests, traffic can be switched to green. If errors appear and data remains compatible, the gateway can switch traffic back to blue.

Fast traffic switching does not mean all in-flight requests switch instantly. Connection draining, session strategy, and verification of writes during the cutover window are still required.

### 8.2. Canary via Gateway

Canaries can route a portion of requests to the new backend:

~~~yaml
# Pseudocode illustrating weighted backend routing
route:
  host: api.example.com
  path_prefix: /v1
  backends:
    - service: api-stable
      weight: 95
    - service: api-canary
      weight: 5
~~~

This is an illustrative structure, not a universal schema for Ingress, Gateway API, or any specific proxy. Use the exact API of your deployed implementation and verify that the controller has applied the configuration.

Once a canary starts, monitor error rates, latency, business success, dependency load, and actual traffic ratios reaching each backend. If gates pass, increment weights step by step. If metrics breach thresholds, hold weights or revert to stable and record the decision event.

### 8.3. DNS Cutover and Transition Windows

When migrating a domain from an old load balancer to a new one:

1. Prepare the new endpoint and verify health.
2. Check certificates, listeners, firewalls, and routes.
3. Lower the TTL prior to cutover if DNS policies allow.
4. Update records per the change plan.
5. Monitor DNS queries and traffic arriving at both old and new endpoints.
6. Keep the old endpoint running during the defined transition window.
7. Confirm clients no longer rely on the old endpoint before decommissioning.

If a DNS rollback is needed, account for caches and active connections as well. Reverting a record to the old IP does not move every client back immediately.

## 9. Observing and Troubleshooting the Traffic Layer

When requests fail, determine whether the error occurs at DNS, network connection, load balancer, gateway, or backend.

### 9.1. Signals to Collect

- DNS query results, response codes, latency, and resolvers used.
- TLS handshake errors, certificate expiry, and SNI mismatches.
- Load balancer target health, connection counts, and resets.
- Gateway route matches, upstream status, timeouts, and retries.
- Backend selection, request counts, and latency by version.
- HTTP status codes, error rates, and response sizes.
- Network errors, connection refused, packet loss, and DNS failures.
- Correlation IDs or trace IDs across layers.

Logs should include hostname, route, backend identity, release/version label, status, duration, and request/trace ID where appropriate. Do not log tokens, sensitive cookies, authorization headers, or unnecessary personal data.

### 9.2. Isolating Errors by Layer

| Symptom | First layer to inspect | Investigation direction |
|---|---|---|
| Hostname fails to resolve | DNS | Records, delegation, resolver cache, NXDOMAIN/SERVFAIL |
| Resolves correctly but fails to connect | Network/LB | Routes, firewall, listener, port, target health |
| TLS handshake fails | TLS/gateway | Certificate, SNI, chain, protocol, and clock |
| Returns 404 or unmatched route | Proxy/Ingress/Gateway | Host/path rules, precedence, controller status |
| Returns 502/503/504 | Gateway/LB/backend | Upstream health, connections, timeouts, capacity |
| Only a subset of users fails | Routing/session/DNS | Sticky sessions, resolvers, regions, cookie/header rules |
| Error rate rises as canary increases | Gateway/backend | Actual weights, per-version metrics, and dependencies |

HTTP 502 typically indicates the gateway/proxy received an invalid response from upstream; 503 indicates the service is temporarily unavailable; 504 typically relates to timeouts waiting on upstream. These are directional clues, not absolute root-cause conclusions.

### 9.3. Troubleshooting Workflow

1. Identify the hostname, client/region, route, and start time.
2. Check DNS resolution and the IP clients are actually connecting to.
3. Inspect listeners, certificates, load balancer target health, and gateway routes.
4. Trace a request/trace ID down to the backend.
5. Compare errors across backend versions and traffic shares.
6. If tied to a rollout, pause traffic increases and apply mitigation.
7. Choose route/weight rollback or roll-forward depending on compatibility and data state.
8. Verify traffic, health, and business functionality after the action.
9. Record the event, before/after configuration, and investigation outcome.

## 10. Security at the DNS, Load Balancer, and Gateway Layers

Traffic components sit at the boundary between clients and applications, making them critical targets for security controls.

### 10.1. DNS Security

- Restrict zone modification permissions and enable audit logging for record changes.
- Protect registrar and DNS provider accounts with MFA, least privilege, and dedicated credentials.
- Use DNSSEC where appropriate to help authenticate DNS data integrity along the resolution path.
- Configure CAA records if your organization restricts which CAs may issue certificates for a domain.
- Monitor for unexpected changes to `A`/`AAAA`/`CNAME`, `NS`, and `MX` records.
- Maintain zone recovery plans and review access permissions.

DNSSEC does not encrypt DNS queries and does not replace TLS. It enables resolvers to verify DNS signatures along a chain of trust when properly deployed and validated.

### 10.2. Load Balancer and Gateway Security

- Open only necessary listeners and ports.
- Enforce appropriate TLS policies and certificate lifecycle management.
- Use a WAF or request filtering when system requirements dictate.
- Limit request size, rate, and connections according to backend capacity.
- Protect management/admin endpoints from public access.
- Validate the origin of forwarding headers and trust only designated proxies.
- Use workload identity, mTLS, or service-to-service authentication where appropriate.
- Keep proxies/controllers updated and audit security configurations.

### 10.3. Restricting Route Modification Permissions

A route change can direct traffic to unintended backends or bypass security controls. Govern permissions to create or modify listeners, gateways, routes, certificates, and backend pools. In Kubernetes, RBAC and admission policies can restrict who can create routes targeting which services; organizations can also separate Gateway administration from HTTPRoute authoring.

## 11. Deployment Example: Introducing a New Version Behind a Gateway

Suppose **orders.example.com** points to a public load balancer. The load balancer forwards HTTPS to an ingress gateway. The gateway routes `/api/orders` to the Kubernetes Service **orders-api**, which selects Pods passing readiness checks.

Currently, **orders-api:4.1.0** receives 100% of traffic. The pipeline deploys **4.2.0** as a separate Pod group and verifies readiness and smoke tests. Next:

1. The gateway is configured to route 95% to stable and 5% to canary.
2. Per-version metrics show canary error rates and latency within thresholds.
3. After a sufficient observation window, weights increase to 20%, then 50%.
4. At 50%, database connections and error rates spike abnormally.
5. The release controller pauses the rollout, holds weights at the current level, and inspects backend metrics.
6. Confirming the issue stems from the new version and that stable remains schema-compatible, the gateway shifts weight back to stable.
7. The team confirms new requests hit stable, drains canary connections, and reconciles write operations.
8. A fix is released under a new digest and re-tested via canary after passing tests.

DNS did not need to change in this example because the hostname continued pointing to the same load balancer. The gateway controlled traffic at the request level, allowing faster reaction and finer granularity for canary releases.

## 12. Common Configuration Pitfalls

| Pitfall | Consequence | Improvement |
|---|---|---|
| Changing DNS and immediately shutting down old endpoint | Cached clients or open connections fail | Keep a transition window and monitor traffic |
| Using DNS weighted records for exact canaries | Request split skews due to caching and resolvers | Use L7 routing or a service mesh for per-request ratios |
| Health check only verifies port | Backends receive traffic before app can serve | Use readiness checks aligned with request capability |
| No connection draining configured | In-flight requests reset during rollout | Coordinate deregistration delay and graceful shutdown |
| Trusting every `X-Forwarded-For` | Source IP spoofing possible | Trust headers only from verified proxies and normalize them |
| Wrong host/path rules | Requests hit wrong service or return 404 | Check rule precedence and test routes pre-release |
| Expired certificate or wrong SNI | Clients fail to establish TLS | Track expiry, SANs, chains, and test handshakes |
| Unbounded retries | Amplifies load on struggling backends | Cap retries, use backoff, and retry only safe operations |
| Overlooking sticky sessions | Groups of clients remain pinned to old backends | Manage sessions, affinity, and drain windows |
| Not observing traffic per version | Unknown how many requests canary actually receives | Attach version/release labels to metrics and logs |

## 13. Pre-Change Traffic Path Checklist

### DNS and Endpoints

- [ ] Hostname, zone, record type, and target are verified.
- [ ] Current TTL and caching behavior are accounted for.
- [ ] Resolvers and authoritative records are checked.
- [ ] Old endpoints remain live for an appropriate transition period.
- [ ] DNS cutover and recovery plans exist.

### Load Balancers and Backends

- [ ] Listeners, protocols, ports, and target groups are correct.
- [ ] Health checks accurately reflect serving capability.
- [ ] Backends have sufficient capacity for expected traffic.
- [ ] Connection draining and graceful shutdown are coordinated.
- [ ] Algorithms, weights, and session affinity are appropriate.

### Proxies, Ingress, and Gateways

- [ ] Host/path/header rules are tested and conflict-free.
- [ ] Controllers have accepted configuration and route statuses are healthy.
- [ ] TLS certificates, SNI, chains, and expiration dates are valid.
- [ ] Forwarding headers are trusted only from designated proxies.
- [ ] Rate limits, timeouts, retries, and request size limits are properly set.
- [ ] Permissions to modify routes and listeners are controlled.

### Rollout and Verification

- [ ] Artifact digests and backend versions are recorded.
- [ ] Actual traffic per backend/version is measurable.
- [ ] Canary/blue-green rollouts have metric gates and pause conditions.
- [ ] A plan exists to shift traffic back to a stable backend.
- [ ] Post-change checks verify DNS, TLS, routes, health, and business flows.
- [ ] Logs, metrics, traces, and decision events are traceable.

## 14. Measuring Traffic Layer Quality

Key metrics to evaluate DNS, load balancer, and gateway effectiveness:

- DNS resolution success rate, NXDOMAIN/SERVFAIL rates, and lookup latency.
- TLS handshake success rate and certificate expiry horizon.
- Load balancer healthy target count, connection count, and reset rate.
- Gateway request rate, route distribution, and upstream error rate.
- Latency per hop and per backend.
- Retries, timeouts, open circuit breakers, and rate-limit rejections.
- Actual traffic ratio reaching each version during rollout.
- Backend drain duration and number of requests interrupted during version swaps.

Metrics should be tagged with service, environment, region, route, and release ID. Do not rely solely on aggregate gateway metrics when evaluating a canary or specific business endpoint.

## 15. Conclusion

DNS helps clients locate endpoints; load balancers distribute connections or requests; proxies act as intermediaries to enforce routing and policies; and ingress/gateways provide managed entry points to services. These layers may be deployed separately or combined, so clearly define who owns DNS, TLS, health checks, routing, and traffic policies.

In deployments, DNS fits broader endpoint migrations subject to caching; load balancers and gateways are better suited when fine-grained per-backend or per-request traffic control is needed. Combining health checks, connection draining, per-version metrics, route auditing, and recovery plans enables teams to shift traffic safely, pinpoint failures at the right layer, and minimize user disruption.
