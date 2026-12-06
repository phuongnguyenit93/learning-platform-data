# Request Path from Domain Name to Application Version

When a user opens an address such as **shop.example.com**, the request must pass through multiple layers before reaching a specific application process. The domain name must be resolved to a network address; the connection must pass through protection and load balancing layers; a proxy or gateway must select the service; and the orchestration platform must pick a ready instance. If multiple versions of the application are running simultaneously during a rollout, a routing layer may also decide whether the request goes to the old version or the new version.

Understanding this path helps deployment teams know where a change takes effect, why users can still encounter errors even while Pods are Running, and which component to inspect when traffic is not yet reaching the right version. In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this content connects domain names, networking, load balancers, ingress/gateways, service discovery, and workload state with traffic orchestration during releases.

## 1. End-to-End View of a Request Path

A common flow for a web application running on a container platform can include:

1. The browser or client receives the URL and resolves the domain name via DNS.
2. The client establishes a connection to the returned IP address, typically over TCP or QUIC depending on the protocol.
3. TLS establishes an encrypted channel and verifies the server identity.
4. A CDN, WAF, or edge protection layer may inspect, cache, or reject the request.
5. A load balancer distributes connections or requests to the appropriate proxy/gateway.
6. An ingress controller, API gateway, or reverse proxy applies host, path, header, and policy rules.
7. Service discovery locates the service endpoints, typically including only instances eligible to receive traffic.
8. A Service or service mesh selects an endpoint, such as a Pod belonging to a specific application version.
9. The application processes the request, calls dependencies, and returns the response along the reverse path.

~~~mermaid
flowchart TD
    U["Browser / Client"] --> DNS["DNS resolver"]
    DNS --> IP["Edge / load balancer IP"]
    IP --> TLS["TLS termination or passthrough"]
    TLS --> EDGE["CDN / WAF"]
    EDGE --> LB["Load balancer"]
    LB --> GW["Ingress / API Gateway"]
    GW --> SD["Service discovery"]
    SD --> SVC["Service / routing policy"]
    SVC --> V1["Instance version v1"]
    SVC --> V2["Instance version v2"]
    V1 --> APP["Business processing and dependencies"]
    V2 --> APP
    APP --> RESP["Response along reverse path"]
~~~

Not every system includes all of these layers. A small application might use DNS pointing directly to a load balancer and then to a reverse proxy. A Kubernetes system might use a cloud load balancer, an ingress controller, a Service, and multiple Pods. A service mesh platform might add a proxy at each workload. You must read the actual architecture to determine where each function is performed.

## 2. First Step: Resolving the Domain Name with DNS

Users enter a domain name instead of an IP address. DNS (Domain Name System) translates the domain name into routing information, usually an IPv4 or IPv6 address.

### Resolvers and DNS Records

Clients typically send queries to a DNS resolver configured by the operating system, network, or browser. The resolver may return a cached result; if not present, it queries DNS servers down the hierarchy to find the authoritative answer.

Common record types:

- **A:** maps a domain name to an IPv4 address.
- **AAAA:** maps a domain name to an IPv6 address.
- **CNAME:** creates an alias pointing to another domain name.
- **ALIAS/ANAME:** a mechanism supported by some DNS providers to simulate aliasing at the apex domain.
- **TXT:** holds text-based information, commonly used for domain verification and certain email policies.
- **SRV:** publishes the host and port of a service in systems that use this record type.

For example, a domain name might point to a CDN or load balancer:

~~~text
shop.example.com.  300  IN  CNAME  storefront.edge.example.net.
storefront.edge.example.net.  60  IN  A  203.0.113.20
~~~

The IP address in the example belongs to a range reserved for documentation, not an actual endpoint. Once DNS returns an IP, the client knows where to initiate the network connection; standard DNS does not yet decide which Pod or application version will handle the request.

### TTL and DNS Caching

TTL (Time To Live) specifies how long a DNS answer may be cached. A short TTL can help record changes be observed sooner, but it does not guarantee that every client switches to the new address immediately. Resolvers, operating systems, browsers, and applications may each have their own caches or behaviors.

Therefore, changing DNS is not always the right mechanism for orchestrating individual application rollouts. DNS is usually suited to routing at the domain, region, or edge level. Distributing traffic between versions of the same service is typically handled at the load balancer, gateway, service mesh, or orchestration layer.

### DNS Does Not Check Application Health

DNS can provide multiple addresses or use routing policies by region, weight, or endpoint status if supported by the provider. However, the existence of a record does not prove that the backend application is healthy. A DNS provider's health check, if enabled, also has its own latency and scope. Even after DNS resolves successfully, subsequent layers still need to verify connectivity and health.

## 3. Connection Establishment and TLS

After obtaining an IP address, the client establishes a connection to the server. With traditional HTTPS, the flow typically uses TCP followed by a TLS handshake. HTTP/3 uses QUIC over UDP. Once the transport channel is established, the client sends the HTTP or corresponding application-protocol request.

TLS provides encryption, data integrity, and server authentication through certificates. During the handshake:

- The client sends the information needed to negotiate a TLS session.
- With HTTPS, SNI (Server Name Indication) can tell the server which domain name the client wants to access so it can select the appropriate certificate.
- The server sends its certificate chain; the client verifies the signature, validity period, domain name, and trust chain.
- Both sides establish session keys to protect the data.

TLS may terminate at the CDN, load balancer, ingress controller, or directly at the application. If TLS terminates at a proxy, the downstream connection leg may use internal HTTP or establish a new TLS/mTLS session. You must clearly determine how each leg is encrypted and where authentication is enforced.

**TLS termination** allows a proxy to read HTTP in order to route by host, path, or header. **TLS passthrough** preserves the encrypted connection all the way to the backend, but limits the intermediate layer's ability to route based on HTTP content if the proxy does not decrypt the request.

Do not disable certificate verification as a quick fix for HTTPS errors. Verify the hostname, SAN, certificate expiration, trust chain, SNI, and proxy configuration across hops.

## 4. CDN and WAF at the Edge Layer

A CDN (Content Delivery Network) distributes content across points of presence close to users. The CDN can cache images, CSS, JavaScript, and cacheable responses, reducing latency and load on the origin. For dynamic content, the CDN typically forwards requests to the origin or gateway layer.

A WAF (Web Application Firewall) inspects HTTP traffic against security rules—for example, detecting common attack patterns, rate-limiting requests, or blocking suspicious sources. Some platforms combine CDN, WAF, bot protection, and DDoS protection within the same edge layer.

Key considerations:

- A cache key may include host, path, query string, and certain headers. Misconfigured caching can cause a response intended for one user to be served to another.
- Do not cache responses containing personal data or authentication details unless governed by an explicit policy.
- When releasing a new frontend, handle cache invalidation or use content-hashed filenames to avoid clients loading new HTML alongside stale assets.
- A WAF can block legitimate requests if rules are overly broad or untested.
- When the edge forwards to the origin, sanitize or control client-supplied headers to prevent IP or host spoofing.

CDNs and WAFs do not replace backend health checks. A static page may remain cached and load successfully while the origin API is failing; edge and origin health must be observed separately.

## 5. Load Balancer: Distributing Connections and Requests

A load balancer distributes traffic across a pool of backends to improve capacity, availability, and scalability. There are two common operational layers.

### Layer 4: Connection-Level Load Balancing

An L4 load balancer operates at the transport layer, typically based on IP, port, and TCP/UDP protocol. It does not need to inspect HTTP content to choose a backend. L4 suits many protocol types and can preserve the connection stream to the backend.

### Layer 7: Application-Content Load Balancing

An L7 load balancer can inspect HTTP or application protocols to route by:

- Host or domain, such as `api.example.com` and `shop.example.com`.
- Path, such as `/api/orders` and `/api/catalog`.
- Headers, cookies, or HTTP method.
- Backend weights or version-based policies.
- User identity or tenant when an appropriate authentication mechanism is present.

An L7 proxy can often perform TLS termination, path rewrites, rate limiting, authentication, or request observability. Because it understands the application protocol, it must also be configured carefully to avoid corrupting headers, timeouts, or connection semantics.

### Distribution Algorithms

Common algorithms include:

- **Round robin:** selects backends sequentially in turn.
- **Weighted round robin:** distributes according to weights, suitable when backends have different capacities.
- **Least connections:** prefers the backend with fewer active connections.
- **Least requests:** prefers the backend currently processing fewer requests, if supported by the proxy.
- **Consistent hashing:** maps a key such as client ID to a relatively stable backend, useful for cases requiring affinity.

No single algorithm is always optimal. Round robin can become unbalanced if request processing times vary widely; least connections may not reflect the cost of individual requests; hashing can skew load if keys are unevenly distributed.

### Backend Health Checks

Load balancers typically probe backends to avoid sending new connections to unhealthy endpoints. Distinguish load balancer health checks from container startup, liveness, and readiness probes. They can check different layers and have different intervals, thresholds, and network origins.

If a load balancer cannot reach the health endpoint due to a firewall or wrong path configuration, a healthy backend can still be marked unhealthy. Conversely, a successful TCP health check does not prove the application can process business logic.

## 6. Ingress, API Gateway, and Reverse Proxy

A reverse proxy receives requests from clients and forwards them to backends. Ingress controllers and API gateways are implementations of reverse proxy functionality with additional rules and management capabilities.

### Ingress Controller

In Kubernetes, an Ingress resource describes HTTP/HTTPS routing rules by host and path. An Ingress controller watches that resource and configures a proxy or load balancer to enforce the routing. Creating an Ingress object alone is not enough; the cluster must have the corresponding controller running.

Example rules:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storefront
spec:
  ingressClassName: nginx
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 8080
          - path: /
            pathType: Prefix
            backend:
              service:
                name: storefront-web
                port:
                  number: 80
~~~

This example illustrates two backends routed by path. TLS configuration, annotations, and exact behavior depend on the ingress controller in use. For advanced routing and governance needs, the Gateway API can provide a richer resource model than Ingress.

### API Gateway

An API gateway typically manages APIs as a centralized layer. Beyond routing, it can perform authentication, authorization, quotas, rate limiting, request transformation, API versioning, and usage metering. The gateway should not become the home for all business logic; its primary role is managing communication and policy at the API boundary.

### Forwarded Headers and Client Information

When a proxy forwards a request, it may add headers such as `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host` so the backend knows the original connection details. The application should only trust these headers when they arrive from a trusted proxy that strips or overwrites client-supplied values. If an application blindly trusts any `X-Forwarded-For` value, clients can spoof their source IP in logs or security logic.

## 7. Service Discovery and Kubernetes Services

Once the gateway selects a logical service, the platform must locate an instance able to receive the request. This is the role of service discovery.

### Service Names and Endpoints

In Kubernetes, a Service provides a stable logical address for a group of Pods. Clients can call the Service's internal DNS name instead of needing to know Pod IPs, which change whenever Pods are recreated.

A Service typically selects Pods using a label selector. EndpointSlices store the corresponding endpoint list and status conditions. Controllers update this list as Pods change or their readiness changes.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
  type: ClusterIP
~~~

This Service provides a stable internal address and selects Pods with the label `app=orders-api`. A Service does not build or run the application itself; it creates a logical access point to matching endpoints.

### How Readiness Affects Endpoints

Pods that are not ready are typically excluded from the Service's normal serving endpoints. When a readiness probe fails, a Pod may remain Running while being removed from new traffic. This directly links health probes to the request path.

When investigating, inspect all of the following:

- Is the Pod Running and Ready?
- Do the Pod labels match the Service selector?
- Does the EndpointSlice contain the Pod IP and appropriate status?
- Are the Service `port` and `targetPort` correct?
- Do network policies allow traffic from the gateway to the Pod?

### How Traffic Reaches a Pod

A ClusterIP Service is a virtual IP address. On many clusters, `kube-proxy` or an equivalent dataplane mechanism such as eBPF programs the rules that forward traffic to endpoints. The exact mechanism depends on cluster configuration; do not assume every cluster uses `iptables`.

The path may be gateway → Service ClusterIP → node dataplane → Pod IP. In some architectures, the gateway or service mesh resolves endpoints directly and sends traffic straight to the Pod.

## 8. From Service to the Right Application Version

During a rollout, old and new versions can coexist. Which version receives a request depends on where backend selection rules live.

Common approaches:

- **Rolling update:** the Service selects ready Pods belonging to both old and new versions during the transition. The actual split depends on ready Pod counts and connection distribution.
- **Blue-green:** the gateway or load balancer switches traffic from the blue backend group to green once the new group is verified.
- **Canary:** the gateway, service mesh, or load balancer routes a percentage of requests to the new version, gradually increasing it if metrics pass checks.
- **Header/cookie routing:** a subset of users or requests carrying a specific header or cookie is routed to a test version.
- **Tenant or region routing:** a subset of tenants, regions, or partitions is shifted to the new backend.

Do not assume DNS is the place to select application versions. DNS typically resolves a domain to the edge or load balancer. Choosing between `v1` and `v2` usually happens at a layer that understands backends or endpoints.

### Weighted Canary Example

Suppose the `orders` API service has 10 Pods of `v1` and 2 Pods of `v2`. If a Service simply distributes across all ready Pods using default mechanisms, traffic will not necessarily split exactly 90/10; endpoint counts, long-lived connections, and dataplane algorithms can cause the ratio to differ from expectations.

To control canary traffic by ratio, you can configure a gateway or service mesh with two separate backends:

~~~text
orders-v1: weight 90
orders-v2: weight 10
~~~

After monitoring error rates, p95/p99 latency, and business metrics, the deployment team can increase `v2`'s weight or halt the rollout. Account for keep-alive, HTTP/2 multiplexing, sticky sessions, and connection duration: connection-level weighting does not necessarily match per-request weighting.

### Version in Metadata

Applications should expose safe metadata to observe which version handled a request, such as a release ID or build ID. This can be recorded in logs or diagnostic response headers if security policy allows. Do not expose internal commit hashes, sensitive environment names, or unnecessary infrastructure details to public clients.

## 9. Service Mesh and Inter-Service Routing

A service mesh adds a control layer for service-to-service communication. It typically uses sidecar proxies or node-level proxies intercepting traffic into and out of workloads, along with a control plane distributing policies and configuration.

Common capabilities:

- Routing by service, version, header, or weight.
- mTLS between workloads to authenticate identities and encrypt traffic.
- Retries, timeouts, circuit breakers, and connection limits.
- Observability into requests, latency, errors, and service topology.
- Canary or traffic shifting without modifying application code for every change.

A service mesh does not eliminate the need to understand DNS, gateways, Services, and network policies. It adds another proxy and policy layer, so you must identify which proxy is handling a connection, where TLS terminates, which layer performs retries, and which metrics reflect the original request.

Retries across multiple layers can multiply dependency calls. For example, 3 client retries, 3 gateway retries, and 3 service mesh retries can generate far more attempts than intended. Set a unified retry budget and avoid retrying non-idempotent operations without safeguards.

## 10. Long-Lived Connections, Session Affinity, and WebSocket Traffic

Routing does not always re-evaluate the backend on every single request.

- HTTP keep-alive can hold a connection open for reuse across multiple requests.
- HTTP/2 can multiplex multiple streams over a single connection.
- WebSockets maintain a long-lived bidirectional connection after the handshake.
- gRPC streaming can keep streams open for extended periods.
- Sticky sessions can pin a client to a backend for a configured duration.

Consequently, changing canary weights or removing a backend from the endpoint list may not immediately shift existing connections. Rollouts need connection draining, reasonable timeouts, and time for the application to finish active connections before stopping instances.

For applications storing sessions in a single Pod's memory, rerouting can lose state or force users to log in again. Consider a shared session store, stateless tokens, or deliberate affinity mechanisms. Affinity only reduces the chance of changing backends; it does not replace durable state storage.

## 11. Security Along the Request Path

Every layer in the path can act as a security boundary:

- DNS requires change-permission governance and protection of registrar/DNS provider accounts.
- TLS certificates and private keys must be issued, stored, and rotated securely.
- CDNs/WAFs need tested rules and logs free of sensitive data.
- Load balancers and gateways must restrict admin ports, authenticate control-plane access, and govern configuration changes.
- Network policies must restrict flows between namespaces, workloads, and dependencies.
- Service accounts and workload identities need least-privilege permissions.
- Backends should not be exposed directly if they are only permitted to receive traffic through a gateway.

When TLS terminates at the edge, define how the edge-to-origin leg is protected. If internal HTTP is used, verify that the network and trust boundaries are appropriate. For sensitive systems, use TLS or mTLS between hops.

`Host` headers and forwarded headers must be normalized at a trusted proxy. If a backend accepts arbitrary host values, host-header injection, incorrect URL generation, or policy bypasses can occur. Restrict valid hosts and only trust headers from explicitly identified proxies.

## 12. Observing and Pinpointing Failures Along the Path

When users report inability to reach an application, inspect from the outside in and compare results at each layer.

| Layer | Potential symptoms | Suggested checks |
| --- | --- | --- |
| DNS | NXDOMAIN, wrong IP, inconsistent resolution | A/AAAA/CNAME records, TTL, resolver cache |
| Connection/TLS | Timeouts, connection refused, certificate errors | IP/port, firewall, SNI, SAN, certificate chain |
| CDN/WAF | 403, 429, stale cached content | WAF events, cache key, origin health, cache status |
| Load balancer | 502/503/504, unhealthy backends | Listener, target group, health check, timeout |
| Ingress/Gateway | 404, wrong route, upstream timeout | Host/path rules, ingress class, route config, upstream |
| Service discovery | No endpoints, internal DNS failures | Service selector, EndpointSlice, CoreDNS |
| Pod/Application | 5xx, restarts, high latency | Readiness/liveness, logs, resources, dependencies |
| Version | Subset of requests failing by release | Image digest, release ID, traffic weight, config revision |

Useful diagnostic commands:

~~~bash
dig shop.example.com
curl -v https://shop.example.com/health
kubectl get ingress,service,endpointslice
kubectl get pods -l app=orders-api -o wide
kubectl describe service orders-api
kubectl get endpointslice -l kubernetes.io/service-name=orders-api
~~~

Specific commands and resources depend on the environment. For DNS, compare results across different resolvers; for TLS, inspect certificates and SNI; for Kubernetes, cross-check selectors, endpoints, and Pod status. Do not rely solely on a single successful `curl` from an admin workstation, as its network path may differ from users' paths.

### Correlation IDs and Distributed Tracing

A request can traverse multiple proxies and services. A correlation ID or trace ID links logs and spans across layers. The gateway should generate or validate IDs according to policy; do not blindly trust client-supplied values if they could cause collisions or spoofing.

Traces can reveal time spent at the edge, gateway, service, and dependencies. Combining traces with release IDs, artifact digests, and deployment configs helps pinpoint whether errors occur only on a specific version or endpoint group.

## 13. Example: Request from Domain to Canary Version

A user visits `shop.example.com` and calls the order creation API:

1. The DNS resolver returns the website's edge IP address.
2. The browser establishes HTTPS; the TLS certificate is verified for `shop.example.com`.
3. The CDN serves static assets; API requests are forwarded to the origin.
4. The WAF inspects the request and allows it to proceed.
5. The load balancer forwards the connection to the ingress controller.
6. Ingress routes the `/api/orders` path to the logical service `orders-api`.
7. The gateway or service mesh applies the canary policy: most requests go to the `v1` backend, and a small portion goes to `v2`.
8. Each backend contains only ready Pods. Service discovery supplies the corresponding endpoints.
9. The selected Pod handles the request, logs it with trace ID and release ID, then calls the database and queue.
10. The response travels back through the proxies and edge to the client.

If `v2` exceeds error rate or latency thresholds, the deployment team can set `v2`'s weight to 0, halt the rollout, and investigate. This shifts only new requests; long-lived connections pinned to `v2` must be drained or terminated according to policy. If the error originates in DNS or the WAF, changing backend weights will not fix the root cause.

## 14. Common Misconceptions

**DNS selects the Pod or application version:** DNS typically only directs the client to the edge or a network address. Version selection usually happens at the gateway, load balancer, service mesh, or service endpoints.

**A Running Pod means it receives traffic:** A Pod can be Running but not Ready, or fail to match the Service selector.

**A Kubernetes Service is a separate proxy process:** A Service is an API abstraction; the cluster dataplane handles forwarding via its configured implementation such as `kube-proxy` or eBPF.

**Load balancers only distribute evenly:** algorithms, weights, health checks, long-lived connections, and session affinity all affect actual distribution.

**Readiness probes check the entire service from the user's perspective:** probes usually check only the instance from inside the cluster. External synthetic checks and SLI/SLO monitoring are still needed.

**Changing DNS shifts traffic immediately:** TTLs and multi-layer caching cause changes to propagate unevenly and with delay.

**Terminating TLS at the edge means the entire path is secured:** edge-to-origin and proxy-to-workload legs must each be verified independently.

**Increasing canary weight equals increasing the exact request ratio:** keep-alive connections, HTTP/2, WebSockets, sticky sessions, and request durations can cause observed ratios to diverge from configured weights.

## 15. Request Path Verification Checklist

- [ ] DNS returns the right records and addresses for the domain, region, and environment.
- [ ] TTL, CNAMEs, and caching behavior are accounted for when changing routing.
- [ ] TLS certificate matches the hostname, is unexpired, and has a valid trust chain.
- [ ] CDN/WAF forwards requests to the right origin and does not mistakenly cache dynamic data.
- [ ] Load balancer listeners, targets, and health checks are properly configured.
- [ ] Ingress/API gateway host, path, header, and timeout rules are accurate.
- [ ] Forwarded headers are trusted only from verified proxies.
- [ ] Service selector matches Pods and EndpointSlices contain ready endpoints.
- [ ] Network policies and firewalls permit all required flows.
- [ ] Traffic policies select the intended version and define rollout stop thresholds.
- [ ] Long-lived connections, session affinity, and graceful draining are accounted for.
- [ ] Logs, metrics, and traces correlate requests with a release ID or version.
- [ ] External client-perspective checks are performed after deployment.

## Conclusion

A request from a domain name to an application version traverses multiple layers: DNS, connection and TLS, edge/CDN/WAF, load balancer, ingress or gateway, service discovery, and workload endpoints. Each layer solves a distinct problem and has its own health signals, configuration, and observability methods. Knowing clearly which point resolves names, which routes services, and which selects versions helps deployment teams control rollouts, isolate incidents, and verify that traffic genuinely reaches approved instances.
