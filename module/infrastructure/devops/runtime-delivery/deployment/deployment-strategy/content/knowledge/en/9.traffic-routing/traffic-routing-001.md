# Identifying Traffic Control Points at DNS, Load Balancer, Gateway, or Service Mesh

A request traveling from a user to an application can pass through multiple network and proxy layers: DNS resolves the domain name, a load balancer selects a server or backend, a gateway enforces HTTP/API policies, and a service mesh orchestrates service-to-service communication inside the system. Each layer has different visibility and control capabilities. Choosing the right control point gives Blue-Green or Canary deployments a clear scope while avoiding placing the same rule in multiple places, which causes unpredictable behavior.

The appropriate control point depends on the question you need to answer: do you want to shift users across regions, select a TCP connection, route an HTTP request by header, or orchestrate calls from one service to another? DNS fits domain-name and resolution-level decisions; load balancers handle connection/request distribution at the edge; gateways understand HTTP/API semantics; service meshes control service-to-service traffic. These layers can work together, but they do not completely replace one another.

## Learning Objectives

After this lesson, learners can:

1. Describe the roles and limitations of DNS, load balancers, gateways, and service meshes.
2. Distinguish traffic control at the DNS, L4, L7, and internal service-to-service communication layers.
3. Choose a routing point based on blast radius, rule granularity, identity source, and rollback requirements.
4. Trace a request's path in Kubernetes from DNS/Service to Ingress/Gateway and mesh proxies.
5. Verify actual traffic after changing a selector, weight, or route.
6. Detect common issues such as DNS caching, connection reuse, misconfigured health checks, spoofed headers, and conflicting routing layers.

## 1. Viewing a Request Layer by Layer

A request from a browser to an application may pass through the following chain:

```mermaid
flowchart TD
    C[Client / Browser] --> D[DNS resolver]
    D --> E[Public IP / Edge endpoint]
    E --> L[Load balancer]
    L --> G[Ingress / API Gateway]
    G --> S[Kubernetes Service]
    S --> P[Pod / Application]
    P --> M[Service mesh sidecar or node proxy]
    M --> N[Downstream Service]
```

The diagram is a generalized flow. In a specific system, several components may be combined: a cloud load balancer may terminate TLS and perform L7 routing; a Gateway may be installed alongside a service mesh; a Kubernetes Service may be implemented using kube-proxy, IPVS, or an eBPF dataplane. Not every request passes through every component.

Two traffic directions are commonly distinguished:

- **North-South traffic:** traffic entering the system from outside or leaving the system to the outside. DNS, edge load balancers, Ingress, and API gateways typically participate.
- **East-West traffic:** traffic between services or workloads inside the system. Kubernetes Services and service meshes typically participate.

The control point should be chosen where there is sufficient context to make the decision. If you want to select a region for global users, DNS or a global traffic manager may be appropriate. If you want to route by an HTTP header after authentication, an L7 gateway is a more natural point. If you want to orchestrate calls from `orders-api` to `pricing-service`, a service mesh may be suitable.

## 2. DNS: Control at the Domain Name and Endpoint Level

### 2.1. What Does DNS Do?

DNS resolves a name such as `api.example.com` into an IP address or another name. When a user accesses a hostname, the resolver queries DNS and receives an answer according to the configured records. A system can use DNS to:

- Point a hostname to a load balancer or edge endpoint.
- Distribute answers across multiple IPs or regions.
- Select an endpoint by geographic location, latency, or health checks if the DNS provider supports them.
- Perform endpoint-level failover when a region or load balancer becomes unhealthy.
- Separate hostnames for production, preview, or disaster recovery environments.

Architecture example:

```text
api.example.com
       |
       v
  DNS / Traffic Manager
       |
       +----> LB region-a (active)
       |
       +----> LB region-b (standby or active)
```

### 2.2. DNS Does Not Control Individual HTTP Requests

DNS is typically queried when a client needs to resolve a hostname or when its cache expires. After receiving an IP, the client may keep that result and open multiple connections to that endpoint. Therefore:

- Changing a DNS record does not immediately move every client to the new IP.
- TTL is a recommended cache duration, but resolvers, operating systems, browsers, and applications may cache differently.
- Some clients may continue using the old IP after the TTL expires or keep existing TCP/TLS connections open.
- Weighted DNS generally distributes DNS query responses, not exact HTTP request ratios.
- DNS health checks do not necessarily understand the business state of individual requests.

As a result, DNS is suitable for coarse-grained coordination across regions, endpoints, or redirects. It is not the optimal point to send exactly 5% of HTTP requests to Canary, select a tenant by JWT claim, or route a specific path.

### 2.3. When to Choose DNS?

Choose DNS or a global traffic manager when you need to:

- Shift users between regions or independent endpoint clusters.
- Select endpoints by geography, latency, or provider health checks.
- Use dedicated hostnames for Blue/Green or preview environments.
- Fail over between load balancers when a region experiences an outage.

Do not rely solely on DNS when the requirement is instant rollback or exact traffic percentages. Account for TTL, actual caching behavior, connection hold times, and the possibility that the old endpoint continues receiving requests. For a Blue-Green cutover, DNS can be used to switch a hostname between two edge endpoints, provided you keep the old environment running long enough and verify that actual traffic has left the old endpoint.

## 3. Load Balancer: Distributing Connections and Requests to Backends

### 3.1. L4 Load Balancer

A Layer 4 load balancer typically operates at the TCP/UDP level. It selects a backend based on IP address, port, protocol, load balancing algorithm, and health check status. L4 is suitable when:

- Distributing TCP/UDP connections across multiple instances.
- High throughput and non-HTTP protocol handling are required.
- You want to health-check backends and remove unhealthy endpoints.
- The application handles TLS or upper-layer protocols itself.

L4 generally does not understand HTTP paths, cookies, headers, or JWT claims. A TCP connection already bound to a backend does not automatically switch to another backend just because a request inside it carries a special header.

### 3.2. L7 Load Balancer

A Layer 7 load balancer understands application protocols such as HTTP/HTTPS. Depending on the product, it can:

- Route by hostname, path, method, or header.
- Terminate TLS and forward HTTP to backends.
- Select a target group based on rules.
- Apply weighted forwarding across multiple backends.
- Perform HTTP health checks and connection draining.
- Support cookie affinity, retries, or timeouts.

For example, `api.example.com/v1/orders/*` can go to the Stable backend, while a preview hostname or path is routed to the new backend. For Canary, an L7 load balancer can split weights 95/5 if that feature is supported.

### 3.3. Health Checks and Connection Draining

Health checks determine whether a backend can receive new connections or requests. Distinguish between:

- **Liveness/process health:** whether the process is still running.
- **Readiness/backend health:** whether the instance can accept requests.
- **Application health:** whether critical business flows actually work.

A health endpoint returning `200 OK` does not necessarily prove that payments, order creation, or database queries are working. Choose a health check suited to the load balancer's purpose and supplement it with application-level smoke tests and metrics.

When removing a backend from the pool, connection draining or deregistration delay allows in-flight requests to complete within a time limit. WebSocket connections, gRPC streams, and long-running requests require specific policies; closing them too early can cause client errors, while keeping them too long can extend cutover duration.

### 3.4. When to Choose a Load Balancer?

Choose an L4/L7 load balancer when you need to control traffic at the cluster edge or between backends/target groups. L4 suits connection- and protocol-level distribution; L7 suits HTTP routing, weights, health checks, or draining. If decisions must be based on identity or complex API policies, an API gateway may be a better fit.

## 4. Gateway and API Gateway: Control at the HTTP/API Layer

### 4.1. What Is a Gateway's Role?

A gateway is an entry point that can consolidate routing and access policies. An API gateway typically provides several capabilities:

- Routing by hostname, path, method, header, or query.
- Token authentication, claim inspection, and authorization policy enforcement.
- Rate limiting, quotas, and traffic control per client/tenant.
- TLS termination, WAF, or security policy integration.
- Request/response transformation and adding or removing headers.
- Logging, tracing, and metrics per route or consumer.
- Weighted routing, canary, or traffic mirroring if supported by the product.

Because a gateway has HTTP/API context, it can select a backend based on an authenticated request. For instance, tenants on a pilot list are routed to Canary, payment requests stay on Stable, or a specific client version is directed to a compatible API backend.

### 4.2. Gateway API in Kubernetes

The Kubernetes Gateway API separates traffic-receiving infrastructure configuration from route configuration:

- `GatewayClass` represents the controller type implementing the Gateway.
- `Gateway` describes listeners, hostnames, ports, and TLS.
- `HTTPRoute` describes match rules and backends for HTTP.
- A controller realizes these resources using a specific proxy or load balancer.

Example of an HTTPRoute splitting traffic 90/10 between two Services:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-route
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - catalog.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: catalog-stable
          port: 80
          weight: 90
        - name: catalog-canary
          port: 80
          weight: 10
```

Weights represent relative proportions among backends. A Gateway API controller supporting the corresponding feature must be installed; simply applying an HTTPRoute does not mean traffic is automatically routed if `parentRefs`, listener, hostname, or controller setup is incorrect. Check the Accepted/ResolvedRefs status conditions and dataplane metrics.

### 4.3. Header-Based Routing Example

An HTTPRoute can also match a header and send a subset of requests to a separate backend, provided the controller supports the required features:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-preview
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - catalog.example.com
  rules:
    - matches:
        - headers:
            - name: x-release-cohort
              value: canary
      backendRefs:
        - name: catalog-canary
          port: 80
          weight: 100
    - backendRefs:
        - name: catalog-stable
          port: 80
          weight: 100
```

A header used for cohort routing must be generated by a trusted gateway after authenticating the user or tenant. The gateway should strip any header with the same name sent by an Internet client and then insert the internal value. Never use an arbitrary header as an authentication or authorization mechanism.

### 4.4. When to Choose a Gateway?

A gateway is suitable when you need:

- HTTP/API routing by path, host, method, header, or authenticated identity.
- Shared policies applied across multiple APIs and consumers.
- Canary splitting by tenant/user or by request group.
- Combining routing with rate limiting, authentication, quotas, and observability.

Avoid putting all business logic into a gateway. If a rule depends on transaction state or complex domain decisions, the application or a dedicated policy service is a more appropriate place. A gateway should enforce clear, verifiable policies with a safe fallback.

## 5. Service Mesh: Orchestrating Traffic Between Services

### 5.1. What Problems Does a Service Mesh Solve?

A service mesh manages service-to-service communication inside a system. Depending on the architecture, the dataplane may be a sidecar proxy next to each Pod, a node-level proxy, or another model. The control plane distributes configuration to the dataplane.

Common capabilities include:

- Routing between versions or subsets of a service.
- Weighted traffic splitting for internal Canary rollouts.
- mTLS and workload identity authentication.
- Retries, timeouts, circuit breaking, and outlier detection.
- Locality-aware routing and failover.
- Telemetry for inter-service requests.
- Traffic mirroring or fault injection when supported.

For example, `checkout-service` can send 95% of calls to Stable `pricing-service` and 5% to Canary. External clients still enter through the gateway; the service mesh controls the east-west segment inside the cluster.

### 5.2. Istio DestinationRule and VirtualService Example

Suppose the `pricing` Service selects Pods labeled `app: pricing`. A DestinationRule divides them into two subsets:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: pricing
  namespace: production
spec:
  host: pricing.production.svc.cluster.local
  subsets:
    - name: stable
      labels:
        version: stable
    - name: canary
      labels:
        version: canary
```

A VirtualService splits internal traffic:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: pricing
  namespace: production
spec:
  hosts:
    - pricing.production.svc.cluster.local
  http:
    - route:
        - destination:
            host: pricing.production.svc.cluster.local
            subset: stable
          weight: 95
        - destination:
            host: pricing.production.svc.cluster.local
            subset: canary
          weight: 5
```

This is an Istio example; verify the API version, namespace, labels, sidecar/ambient dataplane, and whether traffic actually traverses the mesh. If a workload bypasses the proxy or calls a Pod IP directly, mesh policies may not apply as expected.

### 5.3. A Mesh Does Not Replace an Edge Gateway

A service mesh focuses on traffic between workloads; it does not automatically replace public DNS, WAF, API authentication, or global load balancing. An external request may pass through DNS → load balancer → gateway before entering the mesh toward internal services.

If both the gateway and the mesh apply retries, timeouts, or traffic splits, you must understand their order and total attempt count. Retries at multiple layers can multiply requests, trigger a retry storm, and overload dependencies. Define which layer owns retries, which layer simply forwards, and how telemetry distinguishes original requests from retries.

### 5.4. When to Choose a Service Mesh?

Choose a mesh when you need:

- Routing control between services inside a cluster or between workloads with mesh identities.
- Internal Canary by service/subset, not only external user traffic.
- Consistent east-west mTLS, telemetry, and policies.
- Per-service timeouts, retries, and circuit breaking with observability.

A mesh increases operational complexity, proxy resource usage, and configuration overhead. Do not deploy a mesh just to change a simple Kubernetes selector if the application does not need the other capabilities.

## 6. How Kubernetes Service, Ingress, and Gateway Differ

### 6.1. Service

A Kubernetes Service provides a stable endpoint for a group of Pods selected by a label selector. A `ClusterIP` Service is typically used for internal communication; `NodePort` and `LoadBalancer` can expose external access depending on cluster and provider configuration.

A standard Service does not understand HTTP headers or paths and does not provide 95/5 request-level Canary ratios. It selects matching endpoints, and the dataplane distributes connections/traffic according to its implementation mechanism. Changing a selector can switch a Service's entire backend from Blue to Green, but it cannot express complex per-user or per-tenant routing rules.

### 6.2. Ingress

Ingress is a Kubernetes API describing HTTP(S) routing rules from outside the cluster to Services. Ingress requires an Ingress controller to execute; an Ingress resource alone does not create a proxy. Different controllers have different annotations and capabilities; for instance, weighted routing, canary, header matching, or rewrites may be controller-specific features.

When choosing Ingress, verify the controller, annotations, version, config reload behavior, TLS, health checks, and behavior if the controller loses sync capability.

### 6.3. Gateway API

Gateway API provides a more extensible model with GatewayClass, Gateway, and various Route types. HTTPRoute supports matching and backend references through a standardized API, though specific features still depend on the controller's implementation and conformance level. Do not assume every Gateway controller supports every extension or policy.

### 6.4. Choosing Service, Ingress, or Gateway

| Component | Scope | Typical Routing | Key Considerations |
| --- | --- | --- | --- |
| Service | Endpoints for Pods | Label selector, port | No standard HTTP header/path weighting |
| Ingress | North-South HTTP(S) | Host/path, controller extensions | Annotations and features depend on the controller |
| Gateway API | North-South and extensible route types | HTTPRoute match, backendRefs, weight | Requires a Gateway controller and route status checks |
| Service mesh | East-West service-to-service | Service/subset, weight, policy | Requires a managed dataplane and mesh config observability |

## 7. Choosing the Right Control Point

### 7.1. Decision Matrix

| Requirement | Preferred Control Point | Why |
| --- | --- | --- |
| Shift users between regions or edge endpoints | DNS/global traffic manager | Can choose endpoints by geography, health, or latency |
| Distribute TCP/UDP connections to backends | L4 load balancer | Operates at transport layer without needing to understand HTTP |
| Split HTTP traffic between two target groups | L7 load balancer or gateway | Understands HTTP and can support weighted backends |
| Route by host/path/method/header | Gateway or L7 load balancer | Has request context to match rules |
| Route by authenticated user/tenant | API gateway or trusted policy layer | Can verify identity/claims and assign cohorts |
| Split traffic between two versions of an internal service | Service mesh | Controls east-west traffic per service/subset |
| Switch the entire backend of a Kubernetes Service | Kubernetes Service selector | Simple operation with a clear endpoint scope |

### 7.2. Choose the Nearest Layer with Enough Context

A practical principle is to place decisions at the layer closest to where sufficient data and responsibility exist:

- If you only need region selection, do not push that logic down into every service.
- If you need HTTP path/header matching, do not try to force it through DNS.
- If you need authenticated identity, do not trust client-supplied headers or rely solely on IP.
- If you need internal routing by service version, you do not necessarily need every rule at the edge gateway.
- If a policy must remain consistent across services, designate a single place to manage it and pass context explicitly.

### 7.3. Avoid Multiple Layers Making the Same Decision

A request may be subject to multiple rules: DNS picks region A, a load balancer picks a Gateway, the Gateway picks a cluster, and a mesh picks a subset. This makes sense when each layer has a distinct responsibility. Risk arises when the same Canary decision is configured at both the gateway and the mesh without defining precedence.

For example, if the Gateway sends 10% of requests to cluster B, and the mesh in cluster B sends 20% to Canary, the overall Canary share across all traffic is roughly 2%, not 10%. If the mesh also has an independent 10% rule, the global ratio can deviate from expectations. Diagram the full path and compute the composite ratio across every layer.

## 8. Verifying Actual Traffic After a Change

### 8.1. Check Every Hop

Do not check only whether the configuration was applied. Verify:

1. DNS returns the expected endpoint with the right TTL/records.
2. The load balancer has healthy targets in the right target group.
3. The Gateway route is accepted, and listener/hostname/TLS settings are correct.
4. The Kubernetes Service selects the right EndpointSlice.
5. Mesh proxies receive the route/subset config with no xDS/config sync errors.
6. Application logs/traces show requests reaching the intended version.

Reference commands in Kubernetes:

```bash
kubectl -n production get svc
kubectl -n production get endpointslice
kubectl -n production get gateway,httproute
kubectl -n production describe httproute catalog-route
kubectl -n production get pods -o wide
```

The `get gateway,httproute` commands only work when the corresponding Gateway API CRDs are installed. If the API resource does not exist, check the controller/CRDs before concluding that routing is broken.

Check DNS:

```bash
dig api.example.com
dig +trace api.example.com
```

Check HTTP responses and routing:

```bash
curl -sS -D - https://api.example.com/health
curl -sS -H 'x-release-cohort: canary' https://api.example.com/version
```

Using `curl` with a header is only for test environments where the gateway controls headers; never use it to prove client-supplied headers are trusted in production. The `/version` endpoint is an example that the application must provide.

### 8.2. Attach Version to Telemetry

Applications should emit version or build IDs in logs or traces so you know which backend handled a request. Metrics can be grouped by `service`, `version`, `region`, `route`, or `cohort`. Avoid putting user IDs, tokens, or sensitive data into metric labels.

When evaluating a Canary, compare Stable and Canary across the same request type, region, and time window. Looking only at aggregate error counts can allow small Canary errors to be masked by high Stable volume.

### 8.3. Check Existing Connections and Caches

DNS, load balancers, and proxies can hold different states:

- Resolvers cache DNS according to TTL or their own policies.
- Browsers and clients maintain connection pools and TLS sessions.
- Load balancers may have sticky sessions enabled.
- Gateways and meshes keep connections to backends and refresh configs periodically.
- WebSocket and gRPC streams persist across cutover points.

After changing routing, inspect both new requests and already-open connections. Have a drain timeout and client reconnect process; do not assume all traffic moves instantaneously just because control plane configuration changed.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using weighted DNS and expecting exact 5% HTTP requests | Skewed distribution from resolver caching and connection reuse | Use an L7 router when exact request ratios are needed |
| Using L4 to route by header | No HTTP context to match rules | Move the decision up to an L7 gateway or load balancer |
| Assuming Kubernetes Service splits 95/5 by itself | Service selectors only pick endpoints and do not provide standard weighted request routing | Use Gateway API, a supported Ingress controller, or a mesh |
| Applying HTTPRoute when the controller lacks the feature | Route is not enforced as intended | Check GatewayClass/controller, Accepted, and ResolvedRefs |
| Letting clients send the cohort header directly | Clients can self-opt into Canary or bypass holdback | Strip the header at the trust boundary and re-set it after auth |
| Gateway and mesh both retrying | Retry storm and downstream overload | Designate one responsible retry layer and set total budgets and timeouts |
| Multiple layers splitting traffic without composite math | Canary receives a different percentage than planned | Diagram the request path and compute weights across layers |
| Checking config only without checking live requests | Control plane may be out of sync or pointing to wrong endpoints | Verify every hop, versioned telemetry, and synthetic requests |

## 10. Runbook for Selecting and Changing a Routing Point

| Step | Action | Required Evidence |
| --- | --- | --- |
| 1. Define scope | Region, connection, HTTP request, or service-to-service | Request path diagram and blast radius |
| 2. Choose control point | DNS, L4/L7 LB, Gateway, Service, or mesh | Rationale and component limitations |
| 3. Design policy | Weight, match, identity, fallback, timeout, and health check | Reviewed route/config |
| 4. Test in staging | Simulate route, failing backend, cache, and connection draining | Test results and metrics |
| 5. Approve | Tie change to artifact, environment, scope, and schedule | Change ID and approval |
| 6. Execute | Apply config or update selector/record | Audit log, timestamp, and operator |
| 7. Verify | Check every hop and traffic by version | Endpoints, route status, logs, traces, metrics |
| 8. Roll back if needed | Return route to a safe backend and verify data | Recovery results and incident/change record |

Before making changes, clearly define who owns changes at each layer. For example, the network team manages DNS and load balancers; the platform team manages the Gateway/mesh; application teams own readiness and version telemetry. Change permissions must be separated so two teams do not overwrite each other's configuration.

## 11. Practice Exercises

### Exercise 1 — Choose a Layer for Each Requirement

Identify the most appropriate control point:

1. Direct Asian users to the Singapore region and European users to the Frankfurt region.
2. Route 10% of `/catalog/*` HTTP requests to the new version.
3. Select TCP backends for a non-HTTP service.
4. Send only authenticated pilot tenants to Canary.
5. Split traffic from `checkout-service` to Stable/Canary `pricing-service`.

**Suggested answers:** 1–DNS/global traffic manager; 2–L7 load balancer or Gateway; 3–L4 load balancer; 4–API gateway/trusted policy layer; 5–service mesh or equivalent internal routing.

### Exercise 2 — Calculate Multi-Layer Ratios

DNS sends 50% of traffic to region A. The Gateway in region A sends 10% of requests to the Canary cluster. If that ratio applies to all traffic in region A, what percentage of overall traffic reaches Canary?

**Hint:** 50% × 10% = 5% of total traffic. This is why composite weights across layers must be calculated.

### Exercise 3 — Diagnose a DNS Cache Issue

A DNS record changed from the old load balancer to the new one with a 60-second TTL, yet after 5 minutes some clients still send requests to the old endpoint. List the causes and how to check them.

**Hint:** resolvers or clients caching past TTL, connection pools holding open connections, application-level DNS caching, CNAME chains with different TTLs, or clients using static IPs. Inspect resolvers, network traces, open connections, and logs on both load balancers.

### Exercise 4 — Secure Header-Based Routing

A Gateway routes `x-cohort: canary` to the new version. Clients can send this header themselves. Design a fix so only pilot users enter Canary.

**Hint:** the gateway strips inbound headers, authenticates the token/session, reads verified identity/claims, checks an allowlist or cohort mapping, and inserts a new internal header. Backends only trust requests from an authenticated proxy.

### Exercise 5 — Diagnose an Inactive Route

An HTTPRoute was applied successfully, but requests still hit Stable. Outline the inspection steps in order.

**Hint:** check `parentRefs`, Gateway listeners/hostnames, Accepted/ResolvedRefs conditions, backend Service/port/EndpointSlice, controller feature support, and dataplane logs. Then send a matching request and inspect the version in traces/logs.

## Key Takeaways

- DNS controls hostname resolution and suits region/endpoint routing; caching and TTL mean transitions are not instantaneous per request.
- L4 load balancers distribute TCP/UDP connections; L7 understands HTTP and can route by host/path/header/weight.
- Gateways and API gateways enforce HTTP/API routing and policies, typically alongside identity, auth, rate limiting, and observability.
- Service meshes focus on east-west traffic between workloads, routing by service/subset while providing mTLS, retries, timeouts, and telemetry.
- Kubernetes Service selectors choose endpoints; weighted HTTP routing or request-attribute matching requires a suitable controller, gateway, or mesh.
- Pick the nearest layer with enough context, separate ownership, and avoid making the same decision across multiple layers without computing composite ratios.
- After a cutover, verify DNS, backends, routes, EndpointSlices, mesh, and telemetry; an applied configuration alone does not prove actual traffic has shifted.
