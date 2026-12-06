# Testing the Real Access Path, Certificates, and Routing

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, a deployment is considered reachable only when users or dependent systems can traverse the entire access path to the right backend. A Pod may be Ready, a Service may exist, and an Ingress may be created, yet users will still encounter errors if DNS points to the wrong address, the certificate is invalid, the listener has not loaded the new certificate, routing picks the wrong backend, or the load balancer's health check does not accurately reflect application state.

Real access-path testing verifies that requests pass through the layers clients actually use: DNS resolver, CDN or WAF, load balancer, reverse proxy, ingress/gateway, service mesh, service, and dependencies. Each layer can alter the hostname, TLS session, headers, path, or target backend. Consequently, checking a single internal endpoint is not enough to conclude users can connect successfully.

This lesson covers checking DNS, TLS certificates, SNI, mTLS, host/path routing, health checks, IPv4/IPv6, internal and external networks, and hop-by-hop diagnostics. Learners will learn how to test from the right vantage points, verify certificates at every TLS termination point, and prove traffic reaches the right version during rollouts.

After this lesson, learners can:

- Describe the request path from client to backend and the points where TLS can terminate.
- Check DNS records, resolvers, TTLs, split-horizon setups, and IPv4/IPv6 results.
- Verify certificate chains, SANs, hostnames, SNI, validity periods, and mTLS configurations.
- Check listeners, host/path rules, rewrites, redirects, backend targets, and health checks.
- Build a test matrix from real networks and access locations.
- Verify traffic during rolling, canary, and blue-green rollouts.
- Diagnose errors layer by layer and store post-deployment evidence.

## 1. What Layers Make Up the Real Access Path?

An HTTPS request can pass through multiple layers before reaching the application. Actual architectures vary by platform, though a common path is:

~~~mermaid
flowchart LR
    A["Client / Browser / API caller"] --> B["DNS resolver"]
    B --> C["CDN / WAF"]
    C --> D["Load balancer"]
    D --> E["Ingress / API Gateway"]
    E --> F["Service mesh / proxy"]
    F --> G["Service / backend"]
    G --> H["Database / downstream API"]
~~~

Each layer handles specific responsibilities:

| Layer | Responsibility | Failure examples |
|---|---|---|
| Client | Sends requests with hostname, protocol, headers, and credentials | Uses stale hostname or trust store missing CA |
| DNS | Resolves names to addresses | Wrong record, stale cache, missing AAAA, or broken split-horizon |
| CDN/WAF | Edge TLS, caching, filtering, and forwarding | Rule blocks request or wrong origin |
| Load balancer | Listeners, TLS termination, health checks, and target selection | Stale certificate, unhealthy target |
| Ingress/Gateway | Routing by hostname, path, method, or header | Wrong rule precedence, wrong path rewrite |
| Service mesh | Proxy-to-proxy routing, mTLS, and traffic policies | Broken workload certificate or wrong subset route |
| Service | Executes business logic and returns response | App not ready or misconfigured |
| Dependency | Database, queue, or external API | Timeout, internal DNS, or credential failure |

A deployment might change only one layer, such as the application image, yet still impact the access path via readiness, ports, protocols, routing, or certificates. Testing must cover modified layers and their direct dependencies.

## 2. Testing from the Right Vantage Points

A vantage point is the network location and environment from which a check runs. Results from a machine inside the cluster can differ from an external user's browser because DNS resolvers, routes, firewalls, proxies, and trust stores differ.

Choose vantage points matching the target audience:

- External Internet without VPN.
- Corporate network or VPN.
- One or more regions with users.
- Internal network between services.
- Pods or nodes inside the cluster.
- Runners or synthetic probes simulating integration clients.

Do not test solely from a CI runner if the runner uses internal DNS or special network privileges. An endpoint might work from within the cluster yet remain unreachable from the Internet, or vice versa.

Build a matrix along the access paths:

| Test source | Hostname | Network path | Objective |
|---|---|---|---|
| Public synthetic probe | api.example.com | Internet → CDN → LB | Verify public path |
| Corporate client | api.example.com | VPN/proxy → edge | Verify corporate network policies |
| Internal service | checkout.internal | Cluster DNS → mesh → service | Verify service-to-service |
| IPv6 client | api.example.com | IPv6 → edge | Verify AAAA and IPv6 listener |
| Regional probe | api.example.com | Specific region → edge/origin | Catch regional failures |

Checks must use the exact hostname, protocol, port, client identity, and network path real users take. Testing directly by IP without the hostname can bypass DNS, SNI, and host-based routing.

## 3. Checking DNS and Name Resolution

DNS determines the address clients connect to. Common record types include:

- **A:** maps a hostname to IPv4.
- **AAAA:** maps a hostname to IPv6.
- **CNAME:** alias to another hostname.
- **TXT:** verification or policy metadata, such as ACME DNS challenges.
- **SRV:** endpoint and port info for certain protocols.
- **CAA:** restricts which CAs are permitted to issue certificates for a domain.

Illustrative inspection commands:

~~~bash
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME
dig api.example.com CAA
nslookup api.example.com
~~~

What to verify in the output:

- Does the record match the target environment and region?
- Are multiple addresses returned; are all of them valid?
- Does the CNAME chain terminate at the right destination?
- Does the TTL fit the traffic-shifting strategy?
- Is the resolver returning stale data or cached NXDOMAIN?
- Are public DNS and private DNS intentionally returning different answers?

DNS TTL does not guarantee every client switches to the new address immediately upon record change. Resolvers, operating systems, browsers, and applications can cache according to different rules. Some clients also keep open connections to the old address. When switching endpoints, account for TTLs, real caching behavior, and connection drain duration.

**Split-horizon DNS** allows the same hostname to return different addresses depending on the resolver or network. This is valid when designed explicitly, yet easily causes confusion when one test runs from a VPN and another runs from the Internet.

DNS only tells you which address to connect to. It does not prove firewalls permit traffic, listeners are open, or backends are healthy.

## 4. Verifying TLS Certificates

When a client connects over HTTPS, the server must present a certificate matching the hostname and a chain the client trusts. A certificate existing in a secret store does not prove the listener is serving that exact certificate.

Attributes to check:

| Attribute | What to verify |
|---|---|
| Subject Alternative Name (SAN) | Contains the hostname clients actually access |
| Issuer and chain | Leaf certificate chains up to a trusted CA |
| Validity | Current time lies between notBefore and notAfter |
| Extended Key Usage | Includes appropriate server authentication purpose |
| Key Usage | Matches certificate algorithm and role |
| Signature algorithm | Does not use an algorithm prohibited by policy |
| Public key | Key size and type satisfy policy |
| Revocation | Check OCSP/CRL if required by clients and policy |
| Certificate selection | Listener picks the right certificate for hostname/SNI |

Certificates must match the hostname in the SAN. Legacy Common Name fields should not be treated as a substitute for SAN in modern hostname checks. Wildcard certificates match strictly under TLS wildcard rules; for instance, **\*.example.com** does not cover **api.eu.example.com**.

Command to inspect a certificate:

~~~bash
openssl s_client -connect api.example.com:443 -servername api.example.com -showcerts -verify_return_error -verify_hostname api.example.com
~~~

If the leaf certificate is saved to a file:

~~~bash
openssl x509 -in leaf.pem -noout -subject -issuer -dates -ext subjectAltName
~~~

Inspect the server-sent chain, verification result, hostname, and validity dates. Different clients may have different trust stores or revocation policies; test from a representative client environment.

Never disable TLS verification just to turn a probe green. Flags that skip certificate checks merely mask failures and render the test unrepresentative of secure client behavior.

## 5. SNI, ALPN, and TLS Versions

**Server Name Indication (SNI)** lets the client send the hostname during the TLS handshake before the HTTP request is transmitted. Load balancers or gateways use SNI to select the right certificate when multiple domains share an IP and port.

If a test connects by IP without sending SNI, the server may return a default certificate rather than the one real users receive. Therefore, when testing with **openssl s_client**, pass the hostname via **-servername**.

**Application-Layer Protocol Negotiation (ALPN)** lets client and server negotiate the application protocol, typically HTTP/1.1 or HTTP/2. Misconfigured ALPN can let the TLS handshake succeed while requests fail or fall back unexpectedly.

Verify:

- Accepted TLS versions comply with policy.
- Cipher suites match supported clients.
- SNI selects the right certificate.
- ALPN negotiates the intended protocol.
- HTTP-to-HTTPS redirects work properly.
- No public endpoints remain serving weak certificates or deprecated protocols outside policy.

Inspect handshake details using **openssl s_client** or an organization-approved TLS inspection tool. Evaluate results against security policy, not just whether the handshake succeeds.

## 6. Testing mTLS and Client Certificates

Mutual TLS (mTLS) requires both server and client to prove identity via certificates. It is commonly used between services, proxies, service-mesh workloads, or partner APIs.

With mTLS, check both directions:

- Client verifies server certificate, hostname, and CA chain.
- Server verifies client certificate, issuer, validity, identity, and access policy.

Key questions to verify:

- Does the server require a client certificate on the right listener?
- Does the client certificate chain to a trusted CA?
- Does the identity in the SAN or subject map to the right service?
- Is the certificate unexpired and carrying the right EKU?
- Has the CA bundle been updated on both sides?
- Does certificate rotation have an overlap window to avoid disruption?
- Does policy admit authorized workloads and reject out-of-scope workloads?

Example checking a client certificate with OpenSSL:

~~~bash
openssl s_client -connect payments.internal:443 -servername payments.internal -cert client.pem -key client.key -CAfile server-ca.pem -verify_return_error
~~~

This is an illustrative command; exact CA, client certificate, and identity conventions depend on your organization's PKI. Private keys must come from a secret manager or secure mount—never commit them to repositories or write them to logs.

Successful mTLS only establishes transport-layer identity under trust policy. The application still needs authorization for specific actions and resources.

## 7. Checking TLS at Every Termination Point

In architectures with CDNs, load balancers, and ingresses, TLS can terminate at one or multiple points. There may be edge TLS termination followed by re-encryption to the origin, or TLS passthrough to the gateway.

For example:

| Hop | Connection type | Certificate to check |
|---|---|---|
| Client → CDN | HTTPS | Public certificate for the hostname |
| CDN → Load balancer | HTTPS or private link | Origin certificate and trust configuration |
| Load balancer → Ingress | TLS or internal HTTP per policy | Backend certificate if TLS |
| Ingress → Service mesh | mTLS or TLS | Workload certificate and CA |
| Service → Downstream API | TLS/mTLS | Downstream and client certificates |

If the client sees the right certificate yet the CDN cannot reach the origin, the fault lies at the next hop. If edge and origin use different CAs, the proxy's trust store must contain the right CA. Never assume the public certificate seen by clients is the same certificate used between internal proxies.

When investigating, identify exactly where TLS terminates, where it re-encrypts, where passthrough occurs, and which component handles certificate reloading.

## 8. Checking Listeners, Load Balancers, and Target Health

A load balancer can accept connections yet fail to forward requests to backends if listeners, target groups, or health checks are misconfigured.

Verify:

- Listeners open the right ports and protocols.
- Certificates attached to listeners match hostnames/SNI.
- Target groups use the right ports and protocols.
- Security groups/firewalls permit the right sources and destinations.
- Backend targets are registered and healthy.
- Health checks use the right path, method, port, and expected status.
- Timeouts, intervals, and unhealthy thresholds fit startup time.
- Connection draining and deregistration delays suffice for in-flight requests.
- Proxy protocol or forwarded headers are enabled properly if the backend requires them.

A target may be marked unhealthy because the health check hits **/** while the app serves **/health/ready**, or because the health check uses HTTP while the target expects HTTPS. Sometimes health checks pass on a separate port while real traffic uses another port blocked by a firewall.

Health checks should verify serving capability per their purpose. Readiness can check mandatory dependencies; liveness should generally check whether the process is making progress, avoiding constant restarts solely due to a transient external dependency outage.

## 9. Checking Host, Path, Method, and Rewrite Rules

Layer 7 gateways can route based on hostname, path, HTTP method, headers, or queries. An out-of-order rule can send requests to the wrong backend even when DNS and TLS are valid.

Cases to check:

- Exact hostnames and aliases.
- Path prefixes and exact path matches.
- Precedence between specific and general rules.
- Rewrites or prefix stripping.
- Allowed HTTP methods.
- Headers added, stripped, or forwarded.
- HTTP → HTTPS redirects and canonical hostnames.
- Query strings preserved or transformed properly.
- Correct semantics for 404, 405, 301, 302, 307, and 308 status codes.

For example, route **/api/orders** might get captured by **/api/** and sent to a general API backend before the specific rule is evaluated. Or the gateway strips **/api** while the application still expects that prefix, resulting in backend 404s.

Test both valid paths and paths that must be rejected. For example, an invalid hostname must never fall back into a default backend holding sensitive data.

## 10. Checking Service Discovery and Routing in Kubernetes

In Kubernetes, verify the path from Ingress/Gateway down to Services and EndpointSlices.

Components commonly checked:

- Ingress or Gateway listeners, hostnames, and routes.
- Whether Service selectors match Pod labels.
- Service `port` and `targetPort` match container protocols/ports.
- EndpointSlices contain Ready endpoints.
- NetworkPolicies allow traffic from required sources.
- Internal service DNS resolves accurately.
- Pod readiness and container ports align.
- Gateway controllers have reconciled the new configuration.

Illustrative inspection commands:

~~~bash
kubectl get ingress,gateway,httproute -n checkout
kubectl get svc,endpointslice -n checkout
kubectl get pods -n checkout -o wide
kubectl describe svc checkout-api -n checkout
kubectl describe httproute checkout-api -n checkout
~~~

Resource names and APIs may vary by controller. Not every cluster installs Gateway API; if using Ingress, focus on Ingress and its controller.

If a Service has no endpoints, inspect selectors, readiness, and Pod labels. If endpoints exist yet requests time out, inspect NetworkPolicies, ports, protocols, mesh policies, and backend listeners. If internal access works while public access fails, inspect public DNS, CDN, load balancers, and edge firewalls next.

## 11. Checking Service Mesh and Traffic Policies

A service mesh can insert sidecar proxies or node-level proxies into the request path. Proxies handle mTLS, service discovery, retries, timeouts, circuit breaking, and subset/version routing.

Items to verify:

- Workload certificates are issued and unexpired.
- Trust bundles across namespaces or clusters are compatible.
- Destination/service entries point to the right host and port.
- VirtualService/HTTPRoute or route policies select the right subset.
- DestinationRule or traffic policies use the right TLS mode.
- AuthorizationPolicy permits the right service identities.
- Retries/timeouts do not amplify load when backends fail.
- Sidecar or ambient proxies have received the updated configuration.
- Telemetry captures source/destination workloads and response codes.

An mTLS connection can succeed while routing still picks the wrong subset or a policy denies the request. Therefore, distinguish TLS handshake errors, mesh authorization errors, and routing errors.

In canaries, routes may split traffic by weight between two subsets. Tests must verify actual traffic ratios and which version handles requests, not merely that manifests declare the right weights.

## 12. Testing IPv4, IPv6, and Different Network Paths

A hostname can return both A and AAAA records. Clients may prefer IPv6, use Happy Eyeballs, or fall back to IPv4 depending on the stack. If IPv6 listeners or firewalls are not ready, a subset of users will fail even while IPv4 works.

Check commands:

~~~bash
curl -4 -v --connect-timeout 5 https://api.example.com/health/ready
curl -6 -v --connect-timeout 5 https://api.example.com/health/ready
~~~

Verify:

- A and AAAA records point to the right endpoints.
- Load balancers expose listeners for both protocol families if both are published.
- Firewalls and route tables allow corresponding IPv6 traffic.
- CDN/origins support the right families.
- Certificate hostnames are valid over both paths.
- Backends and observability distinguish errors by address family.

Beyond IPv4/IPv6, test distinct network paths such as VPNs, private endpoints, peering, NAT gateways, corporate proxies, and service-to-service links. A route working from the same subnet does not prove clients in other regions or networks can connect.

## 13. Testing Traffic During Rollouts and Route Transitions

During rolling, canary, or blue-green rollouts, the access path shifts over time. DNS, load balancers, gateways, or service meshes may split traffic across versions.

Verify:

- Which version the backend actually serving requests belongs to.
- Whether canary weights or ratios match configuration.
- Whether sticky sessions pin users to old backends unexpectedly.
- Whether long-lived connections keep hitting old backends after route changes.
- Whether new backend readiness passes before increasing traffic.
- Whether connection draining lasts long enough before removing old backends.
- Whether DNS TTLs and caches keep clients on old endpoints too long.
- Whether route rollbacks restore traffic to the stable backend.

Include the release ID or version in a safe response header in test environments, or use server-side telemetry to identify which backend served each request. Avoid leaking sensitive internal details via public headers.

With canaries, firing repeated requests from a single client may keep landing on the same backend due to sticky sessions. Generate multiple sessions or check server-side metrics to verify traffic distribution.

## 14. Synthetic Tests and Real Request Checks

Synthetic tests issue periodic requests from one or more locations to check client-observable behavior. A good synthetic transaction traverses real hostnames, TLS, routes, and backends along the intended access path.

Example HTTPS check:

~~~bash
curl -v --connect-timeout 5 --max-time 15 https://api.example.com/health/ready
~~~

Testing a specific load balancer IP while keeping hostname and SNI:

~~~bash
curl -v --resolve api.example.com:443:198.51.100.10 https://api.example.com/health/ready
~~~

Address **198.51.100.10** comes from the TEST-NET range as an example; substitute the endpoint's real IP when running checks. The **--resolve** flag isolates a target address while keeping the hostname URL to verify certificates and host-based routing.

Checks can cover both protocol families, redirects, response headers, and bodies. However, simple health endpoints do not replace business tests. For critical APIs, run synthetic transactions with test accounts and safe data—such as logging in with a test identity, reading a test resource, or creating a simulated transaction in a controlled environment.

Synthetic tests need:

- Bounded timeouts and retries.
- No unintended real side effects.
- Test credentials managed as secrets.
- Probe traffic separated from business metrics where appropriate.
- Alerting based on multiple failures or multiple vantage points.
- Recording DNS, connect, TLS, TTFB, and total durations.

## 15. Testing Certificate Issuance and Renewal

Certificates have a lifecycle: request, issue, distribute, attach, reload, renew, and revoke. A certificate renewed in a secret manager while the listener has not reloaded can leave listeners serving the old certificate.

Verify:

1. Certificates are issued for the right SANs and environment.
2. Full chains include required intermediates.
3. Secrets or certificate objects are distributed to the right listeners.
4. Load balancers, ingresses, or proxies have loaded the new version.
5. Client handshakes show the new serial/fingerprint and expiry.
6. Old certificates are not deleted until all listeners finish switching.
7. Renewal failures trigger alerts before certificates expire.
8. Revocation procedures exist if private keys are compromised.

Use an overlap window when rotating certificates: issue the new certificate, distribute, reload, and verify across every endpoint before removing the old one. Across multiple edge locations or regions, verify the entire footprint rather than a single endpoint.

Base alerts on expiration dates and renewal status, while tracking ACME challenge failures, DNS validation errors, certificate issuance quotas, and reload failures. Do not wait until clients report expired certificates to act.

## 16. Layer-by-Layer Diagnostic Workflow

When users report an unreachable endpoint, step from the outer layers inward and record evidence at each hop.

1. **Confirm scope:** one user, one region, one network, or system-wide?
2. **DNS:** what address does the hostname resolve to from the client's resolver?
3. **TCP:** do connections to the IP and port succeed?
4. **TLS:** does the handshake succeed, does SNI select the right certificate, and is the chain valid?
5. **Edge:** do CDN/WAF/LB receive and forward the request?
6. **Routing:** do host/path/method rules match properly?
7. **Backend:** are targets healthy, endpoints Ready, and ports/protocols right?
8. **Mesh:** do mTLS, authorization, and subset routing succeed?
9. **Application:** are response codes, latency, and business flows right?
10. **Dependency:** are databases, queues, or downstream APIs causing failures?

| Symptom | First layer to check | Suggested evidence |
|---|---|---|
| NXDOMAIN | DNS | Resolver responses, records, and zones |
| Connection timeout | Network/TCP/LB | Routes, firewalls, listeners, targets |
| Certificate name mismatch | TLS/SNI | SANs, hostname, SNI, and listener bindings |
| Certificate expired | PKI/edge | NotAfter, renewal events, loaded certificate |
| 404 | Gateway/application | Host/path rules, rewrites, and backend |
| 502/503 | Proxy/LB/backend | Target health, endpoints, upstream connections |
| 504 | Proxy/backend/dependency | Upstream timeouts, latency, and dependencies |
| Only IPv6 fails | DNS/network/edge | AAAA, IPv6 listeners, and routes |
| Only one region fails | Regional edge/origin | DNS answers, edge config, origin health |
| mTLS handshake failure | PKI/mesh | Trust bundles, client identity, expiry, and TLS mode |

Do not conclude from a status code alone. For example, 503 might come from a gateway with no healthy targets, or from the application intentionally returning 503 when a dependency is unavailable. Use correlation IDs and hop logs to pinpoint the response source.

## 17. Observability and Post-Deployment Evidence

Access-path testing should produce evidence bindable to releases. A useful report records:

- Release ID, commit, artifact digest, and config revision.
- Hostname, port, protocol, and vantage point.
- DNS resolver, record types, answers, and TTLs.
- Destination IP and network family.
- TLS version, ALPN, certificate subject/SAN, issuer, serial, and expiry.
- Chain/hostname verification outcomes.
- Selected route or backend/version if observable.
- HTTP status, response time, request ID, and business outcome.
- Test timestamp and iteration count.
- Pass/fail verdict along with limits or exceptions.

Signals to observe:

| Signal | Objective |
|---|---|
| DNS resolution latency/failures | Catch resolver and record failures |
| TCP connect time | Catch slow networks or listeners |
| TLS handshake failures | Catch certificate, SNI, or protocol errors |
| Certificate expiry horizon | Catch impending expiration |
| LB target health | Know whether backends receive traffic |
| Route distribution | Verify canary/blue-green weights |
| HTTP error rate per hop/version | Isolate backend vs. gateway errors |
| Synthetic success per vantage point | Reflect client-side access paths |
| p95/p99 end-to-end latency | Catch end-to-end degradation |

Never include private keys, tokens, cookies, or personal data in reports. Certificate fingerprints and serials are usually helpful for identifying which certificate is served without storing sensitive private key material.

## 18. Example: Some Clients Receive the Wrong Certificate After Rollout

A release updates an ingress and swaps the certificate for **api.example.com**. Application Pods are Ready and GitOps reports the configuration is synced, yet some clients report hostname errors or an old certificate.

**Step 1 — Scope the issue:** failures occur only in one region and with certain resolvers. Other clients work fine.

**Step 2 — Check DNS:** resolvers in the failing region return an old load balancer address due to cached records whose TTL has not expired. The new address is already updated in authoritative DNS.

**Step 3 — Check TLS:** connecting to the old IP with SNI **api.example.com** shows the old certificate still bound to the old listener. Updating the ingress manifest certificate did not affect that listener because TLS terminates at the load balancer.

**Step 4 — Identify owners:** the platform team owns listeners and DNS; the application team only owns ingress routes. Updating the ingress manifest does not update edge load balancer certificates.

**Step 5 — Remediate:** update the certificate on the right listener, verify chains/SANs from vantage points, and re-check DNS once caches refresh. Keep the old endpoint active during the transition window if architecture permits.

**Step 6 — Verify:** run synthetic checks from the Internet and affected regions, inspect served certificate serials/expiry, HTTP routes, and backend versions. Record results under the release ID.

This scenario shows that readiness and GitOps sync do not prove the entire public access path is right. Always check the actual TLS termination point and the components owning DNS and listeners.

## 19. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Only curling endpoints from inside the cluster | Skips public DNS, CDN, LB, and client trust stores | Test from user-like vantage points |
| Connecting by IP without sending SNI | Gets default certificate or wrong route | Use real hostname and proper SNI |
| Skipping TLS verification to make probes pass | Masks certificate errors and opens MITM risk | Keep hostname and chain verification enabled |
| Checking only expiration dates | Certificate may have wrong SANs or missing chains | Check full chain, SANs, EKU, and listeners |
| Updating secrets without checking listener reload | Edge continues serving old certificate | Check real handshakes after rotation |
| Checking only A records | IPv6 clients can still fail | Check both A and AAAA |
| Assuming DNS updates take effect instantly | Some clients keep using old IPs | Account for TTLs, caches, and connection lifetimes |
| Health checks unlike real traffic | Targets healthy while real requests fail | Use matching paths/protocols/hosts and synthetic flows |
| Not checking rewrites and rule priority | Requests hit wrong backend or 404 | Test explicit host/path/method cases |
| Checking only edge TLS | Misses re-encryption or mTLS errors at later hops | Check every TLS termination point |
| Treating GitOps Synced as release success | Routing, certificates, or business logic may fail | Combine sync, health, and real-path verification |
| Not recording vantage points and release IDs | Hard to reproduce and compare before/after | Bind evidence to environment and release |

## 20. Access-Path, Certificate, and Routing Testing Checklist

### DNS and networking

- [ ] Hostname matches target environment and users.
- [ ] A, AAAA, CNAME, and CAA records checked where applicable.
- [ ] Resolvers, TTLs, caching, and split-horizon verified.
- [ ] TCP listeners, firewalls, routes, and ports work from real vantage points.
- [ ] IPv4, IPv6, VPN, and public/private paths checked per scope.

### TLS and certificates

- [ ] SANs match hostname and SNI selects the right certificate.
- [ ] Chains include required intermediates and pass trust stores.
- [ ] Validity, EKU, key usage, and algorithm policies pass.
- [ ] TLS versions and ALPN fit clients.
- [ ] mTLS verifies both server and client identities where applicable.
- [ ] New certificates are loaded across all required listeners/edges.
- [ ] Renewal, expiry alerts, and revocation procedures are tested.

### Routing and backends

- [ ] Listeners, target groups, ports, and protocols are accurate.
- [ ] Host/path/method/rewrite/redirect rules work properly.
- [ ] Kubernetes Service selectors and EndpointSlices have Ready endpoints.
- [ ] NetworkPolicies and service mesh policies permit required flows.
- [ ] Canary/blue-green weights, sticky sessions, and connection draining are verified.
- [ ] Health checks accurately reflect backend serving capability.

### Verification and evidence

- [ ] Synthetic tests run from representative vantage points.
- [ ] Requests traverse real hostnames and access paths.
- [ ] HTTP responses and business flows meet requirements.
- [ ] DNS, connect, TLS, route, backend version, and latency are recorded.
- [ ] Results bind to release ID, artifact digest, and config revision.
- [ ] Secrets, private keys, tokens, and personal data never appear in reports.

## 21. Conclusion

Real access-path testing must verify the entire chain from client to backend. DNS must return the right destination; networks and listeners must allow connections; TLS must select the right certificate and validate chains; routing must select the right host, path, and backend; health checks and applications must demonstrate serving capability.

Certificates can update in secret stores without reloading on load balancers; GitOps can report Synced while public routes point to old endpoints; Pods can be Ready while IPv6 or VPN clients fail. Therefore, test from the right vantage points, hop by hop, and bind evidence to releases. When DNS, TLS, routing, and synthetic verification run together, teams can confirm deployment changes genuinely reach users along the intended path.
