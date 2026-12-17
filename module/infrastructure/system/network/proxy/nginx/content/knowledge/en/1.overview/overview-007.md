# Boundaries Between Nginx, API Gateway, Ingress Controller, and Service Mesh

In the **Overview** chapter of the `NETWORK_PROXY_NGINX` module, learners practice using Nginx as a web server and reverse proxy, configuring virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and proxy-to-backend troubleshooting. As systems grow, the concepts *API Gateway*, *Ingress Controller*, and *Service Mesh* often appear alongside Nginx. They may all process the same HTTP request, yet they describe **different aspects** of the architecture.

This lesson distinguishes the four concepts by responsibility, traffic scope, deployment model, and policy placement. The goal is to know **when a plain Nginx reverse proxy is enough, when API management or Kubernetes mechanisms are needed, and when service-to-service communication management is required**.

## 1. Distinguish by Nature Before Comparing Features

The four names do not sit on the same classification axis:

- **Nginx** is *software* that can act as a web server, reverse proxy, load balancer, TLS terminator, and HTTP cache. A running Nginx instance actually accepts connections, processes requests, and forwards data; it can run on VMs, bare metal, or in containers.
- **API Gateway** is an *architectural role or product* providing a managed entry point for APIs. It combines routing with policies such as authentication, authorization, quotas, per-user/API-key rate limiting, observability, and sometimes request/response transformation.
- **Ingress Controller** is a *control component in Kubernetes*. It watches resources such as `Ingress` and configures a proxy/load-balancer system to route traffic into cluster `Service`s. The `Ingress` resource only describes desired state; the controller actually implements the forwarding.
- **Service Mesh** is an *architecture for managing communication between workloads*, typically consisting of a **data plane** (proxies or traffic-forwarding components) and a **control plane** (distributing config, workload identity/policies, service discovery). A mesh is typically used for internal service-to-service traffic and can also be used at system ingress/egress boundaries.

A crucial distinction: **Nginx can be an execution engine**, whereas **API Gateway, Ingress Controller, and Service Mesh describe responsibilities or management models**. For example, an Ingress Controller can program Nginx proxies; an API Gateway can be built on Nginx; a Service Mesh can use Envoy proxies or a sidecar-less architecture. Therefore, the question "Nginx or API Gateway?" sometimes needs reframing as "plain Nginx proxy configuration, or an API management layer with specific policies?".

### Two Common Traffic Directions

- **North–south**: traffic crossing system boundaries, such as from browsers/mobile apps to services inside a data center or cluster.
- **East–west**: traffic between internal services/workloads, such as `order-service` calling `payment-service`.

These describe **traffic direction**, not hard boundaries: Nginx can proxy internal connections, an API Gateway can serve internal APIs, and a mesh can have ingress/egress gateways.

```mermaid
flowchart LR
    C["Browser / app / partner"] --> LB["Public load balancer"]
    LB --> E["Entry layer: Nginx or proxy managed by Ingress Controller"]
    E --> G["API Gateway (if API policies are needed)"]
    G --> O["order-service"]
    O <-->|"Service-to-service communication via mesh (if deployed)"| P["payment-service"]
    M["Mesh control plane"] -. "Distributes policies and configuration" .-> O
    M -. "Distributes policies and configuration" .-> P
```

*The diagram illustrates a possible layering, not a mandatory chain. The mesh data plane may be sidecars, shared proxies, or another mechanism; service boxes are simplified.*

## 2. Nginx: Where Connections Are Handled and Requests Forwarded

In the **reverse proxy** role, Nginx sits in front of backends. Clients send requests to Nginx; Nginx selects a backend, opens or reuses a connection, forwards the request, receives the response, and returns it to the client. Nginx can also serve static files itself, terminate TLS, adjust headers, cache responses, and emit logs.

Key configuration objects:

| Nginx component | Responsibility |
| --- | --- |
| `server` / `server_name` | Selects virtual host by domain name and port. |
| `location` | Selects handling by URI, prefix, or matching expression. |
| `proxy_pass` | Forwards HTTP requests to a backend or upstream. |
| `upstream` | Groups backend servers and chooses the load-balancing strategy. |
| `ssl_certificate` / `ssl_certificate_key` | Declares certificate/key for TLS termination. |
| `limit_req_zone` / `limit_req` | Limits request rate by a chosen key, such as IP address. |
| `access_log` / `error_log` | Observes requests and errors during processing. |

Minimal example: a public Nginx instance routing `/api/` to two HTTP backends, rate-limiting requests by IP, and supporting WebSocket connections at `/ws/`.

```nginx
# The following blocks are placed in the http { ... } context.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream api_backends {
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
    keepalive 32;
}

limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;

    location /api/ {
        limit_req zone=per_ip burst=20 nodelay;

        proxy_pass http://api_backends;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }

    location /ws/ {
        proxy_pass http://api_backends;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 1h;
    }
}
```

Assumptions: backends actually listen on `10.0.0.11:8080` and `10.0.0.12:8080`, have matching routes, certificates are issued, and Nginx has read permission on the key. The example illustrates only the proxy layer; authentication/authorization policies, certificate operations, proper health checks, and network configuration must be added for real environments. Run `nginx -t` to validate syntax before applying.

**Note the trailing slash in `proxy_pass`:** inside `location /api/`, `proxy_pass http://api_backends;` preserves the URI, e.g., `/api/orders` reaches the backend as `/api/orders`. If `proxy_pass http://api_backends/;` is used, the `/api/` prefix is replaced with `/`, so the backend receives `/orders`. This difference often causes 404s when moving between a plain proxy and an Ingress/API Gateway.

**Limitations of the example:** `limit_req` keyed by `$binary_remote_addr` only constrains rate by observed IP; it does not create per-account, service-plan, API-key, or customer consumption quotas. When a load balancer sits in front, design a trusted proxy list and real-IP extraction properly; never blindly trust `X-Forwarded-For` values sent by clients.

For gRPC, Nginx can use `grpc_pass` with suitable HTTP/2/TLS configuration. For HTTP caching, `proxy_cache` directives add response handling at the proxy. These features show Nginx is more than a static file server, yet **having proxy capabilities** is not the same as having built a full **API management platform**.

## 3. API Gateway: Centralizing API Contracts and Policies

An API Gateway is typically a managed entry point for clients or partners. It answers the question: **"Who may call which API, under what limits and contract, and how do we operate those APIs?"**

Common responsibilities:

1. **API routing**: routes by host, path, method, version, or header; can aggregate multiple backends under one domain.
2. **Identity and access control**: validates API keys/JWTs or integrates with OIDC/OAuth2; enforces policies per client, route, or product. Validating tokens at the gateway does not replace per-object authorization checks inside the backend.
3. **Identity-based quotas and rate limiting**: e.g., each API key gets 1,000 requests/minute or a monthly cap; requires appropriate counting and state synchronization.
4. **API contract management**: versioning, path rewriting, OpenAPI definitions, CORS policies, and header/payload transformations when needed.
5. **Observability and operations**: request IDs, client attribution, per-route latency, error rates, and API usage analytics.

For example, a retail service has two consumer groups: internal browsers calling `/internal/orders` and external partners calling `/partner/v1/orders`. Both may go to the same backend, yet partners need API keys, quotas, per-organization metrics, and stable API versions. An API Gateway provides a consistent place to enforce those rules.

**An API Gateway can use Nginx as its data plane.** Nginx equipped with appropriate modules, external auth services, policy stores, and operational tooling can fulfill many gateway tasks. Conversely, API Gateway products can be built on other proxies. The term "API Gateway" describes the governance capabilities to achieve; a proxy's product name alone does not guarantee those capabilities are included.

Key distinctions:

- **Authentication**: who is the caller, and is the token valid?
- **Authorization**: is this identity permitted to access the specific resource/action?
- **Rate limiting**: how many requests are allowed within a time window?
- **Quota**: what is the total usage budget per customer/plan over a period?

An API Gateway may handle part or all of these tasks depending on product and configuration. The backend must still protect sensitive data, validate the context passed to it, and enforce business authorization.

## 4. Ingress Controller: Turning Kubernetes Declarations into Traffic Routes

In Kubernetes, **`Ingress` is an API resource**, whereas an **Ingress Controller is the program that watches cluster state and materializes that resource**. They are not the same thing:

- Deployers declare `host`, `path`, target `Service`, and TLS inside an `Ingress` resource.
- The Ingress Controller watches resources matching its `IngressClass`, tracks related changes, and configures the corresponding proxy/load balancer.
- The data plane (which may be Nginx) handles real requests. Without a matching controller running, creating an `Ingress` manifest in a cluster does not establish external access.

Example Kubernetes resource:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: public-api
  namespace: app
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - api.example.test
      secretName: api-tls
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: api-svc
                port:
                  number: 8080
```

For this config to take effect, the cluster needs an Ingress Controller handling class `nginx`, `Service` `app/api-svc` on port `8080`, healthy endpoints, a TLS `Secret` in the same namespace, and DNS/LB pointing to the ingress address. Issuing/renewing certificates typically requires a separate component or workflow; an Ingress Controller does not automatically issue public certificates.

What differs from manual Nginx configuration is the **operational model**. Outside Kubernetes, administrators may edit `nginx.conf` and reload. Inside Kubernetes, operators usually update manifests; the controller reconciles desired state and updates the data plane. Annotations, custom resources, and extensions depend on the controller implementation: do not assume every Ingress Controller interprets them identically.

**`Ingress` is not `API Gateway`.** The standard Ingress resource primarily describes HTTP/HTTPS routing. A controller may add auth, rate limiting, canary, WebSocket, or gRPC via its own mechanisms, yet those capabilities belong to the **implementation**. Conversely, an API Gateway can be deployed inside or outside Kubernetes and serve clients unrelated to Kubernetes.

### What About Kubernetes Gateway API?

The easiest name to confuse is **Gateway API**:

- **Gateway API** is a family of Kubernetes resources such as `GatewayClass`, `Gateway`, `HTTPRoute`, and other route types; it defines how to declare listeners, routing, and permissions binding routes to gateways.
- **API Gateway** is the API governance role for clients: tokens, quotas, contracts, analytics, and related policies.

A Gateway API implementation can use Nginx, Envoy, or other proxies; it may also offer API Gateway features depending on the implementation. **The word "Gateway" in a Kubernetes resource does not automatically imply quotas, a developer portal, or API authentication.** Also distinguish Gateway API from the `Ingress` resource: they are different declarative models, not two names for the same object.

## 5. Service Mesh: Managing Transport Between Workloads

When a system has many microservices, each service often needs to call others. If each team implements connection authentication, retries, timeouts, circuit breaking, and telemetry differently, network behavior becomes inconsistent. A Service Mesh provides an infrastructure layer to enforce policies over that communication.

Typical components:

- **Data plane**: sidecar proxies, node-level proxies, or another forwarding mechanism placed in the connection path. It handles routing, connection control, and telemetry collection per deployment capabilities.
- **Control plane**: distributes service discovery info, workload certificates/identities, security policies, and routing rules to the data plane.
- **Service-to-service policies**: may include mTLS, controlling which service may call which, timeouts, retries, traffic splitting, and per-service latency/error observability.

For instance, `checkout-service` calls `payment-service`. A mesh can protect the connection with **mTLS between workloads**, enforce a policy allowing only authorized workloads to call `payment-service`, and collect telemetry without rewriting every application's HTTP library. Specific features and coverage depend on mesh technology, version, and enabled policies.

Distinguishing security layers:

| Question | Layer typically responsible |
| --- | --- |
| HTTPS certificate of `api.example.test` presented to the browser? | Edge TLS: Nginx, Ingress data plane, or API Gateway. |
| Does the user token have permission to pay for this order? | API Gateway may validate the token; backend decides data/business permissions. |
| May `checkout-service` open a connection to `payment-service`? | Workload policies in the mesh/network policy and service configuration. |
| Is the connection between two workloads authenticated and encrypted? | Mesh mTLS when enabled and properly applied; verify actual enforcement scope. |

**Internal mTLS does not authenticate end users.** Workload identity and user identity are two different things. Similarly, HTTPS from client to Nginx does not ensure Nginx-to-backend connections are encrypted; every communication hop must be configured explicitly.

A mesh does not solve database schemas, record-level permissions, transaction logic, or public API contracts. It also adds operational overhead: control plane, certificates, proxy resources, debugging complexity, and the risk of misconfigured policies breaking communication.

## 6. Responsibility and Usage Scope Comparison Table

| Criterion | Nginx (reverse proxy) | API Gateway | Ingress Controller | Service Mesh |
| --- | --- | --- | --- | --- |
| Nature | Data-plane software | API governance role/product | Declarative controller in Kubernetes | Data plane + control plane architecture |
| Primary target | HTTP/TCP/UDP requests, sites/backends per config | Clients and API contracts | Ingress, Service, and route resources in cluster | Connections between workloads/services |
| Typical traffic direction | North–south; also used east–west | Typically at API entry; can be internal | North–south into Kubernetes | Primarily east–west; can include ingress/egress |
| Routing | `server`, `location`, `upstream` | Host/path/method/version, per-API policies | Declares routes then configures data plane | By service, workload, route, and policy |
| TLS | Terminates or passes through TLS per config | TLS at gateway, product-dependent | TLS at proxy/LB managed by controller | Typically mTLS between workloads when configured |
| AuthN/AuthZ | Can integrate built-in/external mechanisms | Centralizes client/API policies | Depends on controller and extensions | Workload identity/authz; supports additional policies |
| Rate limit / quota | `limit_req`, `limit_conn`, and extensions | Can support per API key, consumer, product | Controller-dependent | May have service-to-service policies, implementation-dependent |
| Config source | Files/config API/automation | Portal, API, declarative config, or dedicated control plane | Kubernetes API and controller | Mesh control plane/workload policies |
| Watchouts | Self-managed config, certs, sync, and rollouts | Policy, identity, and operational overhead | Depends on controller, Service, DNS, LB | Complexity, added latency, mTLS, and debugging |

The table describes **typical roles**, not absolute functional boundaries. For example, Nginx managed by an Ingress Controller is still Nginx; an API Gateway can perform Ingress functions; a mesh can deploy an ingress gateway at the edge.

## 7. Layering So Responsibilities Stay Clear

### Case A: One Website and Two Backends on VMs

Diagram:

```text
Client --HTTPS--> Nginx --HTTP(S)--> web-backend
                        \--HTTP(S)--> api-backend
```

If requirements are mainly virtual hosts, `/` and `/api/` routing, TLS, static caching, WebSocket, logging, and load balancing, **Nginx is enough to start**. Use `upstream`, `location`, upstream logs, backend protection, and a certificate-issuance workflow. There is no architectural reason requiring a Kubernetes Ingress Controller or Service Mesh.

### Case B: Many Applications Running in Kubernetes

```text
Internet → External LB → Nginx data plane ← Ingress Controller ← Ingress manifests
                               ↓
                       Kubernetes Service → Pods
```

The main challenge is **synchronizing routes with deployment lifecycles**. A controller automatically updates config as Kubernetes resources change. Nginx can remain the execution proxy underneath; application teams do not manually edit `nginx.conf` for every route change. When complex routing models and shared gateway permissions are needed, consider Gateway API based on the chosen controller's capabilities.

### Case C: Public API for Multiple Partners

```text
Partner clients → API Gateway → order-api / billing-api
                       │
                 API key / JWT
                 quota / analytics
                 versioning
```

The central problem is **managing callers and API contracts**, rather than merely finding a healthy backend. A gateway can sit in front of Kubernetes services, behind an edge LB, or combine with a reverse proxy in one component. If an Ingress already exists, decide where tokens, rate limits, and logs are enforced to avoid duplicate checks.

### Case D: Dozens of Microservices Calling One Another

```text
Client → Edge / API Gateway → service A
                                  │
                           mTLS + policy (mesh)
                                  │
                              service B → service C
```

When the primary need is workload identity, internal mTLS, traffic policies, and service-to-service telemetry, a **Service Mesh may fit**. Introduce it only after clearly identifying problems that current application libraries, base networking, and observability tools do not address.

### Do You Need All Four?

**No.** A complete architecture might need only Nginx; or Ingress Controller + proxy; or API Gateway + Service Mesh. In large systems, layers may coexist:

```text
Client
  ↓ Public TLS
Load balancer
  ↓
Ingress data plane / reverse proxy     (handles host, path, TLS)
  ↓
API Gateway                            (tokens, quotas, API contracts)
  ↓
Workload A ─── mesh traffic ─── Workload B   (mTLS, policy, telemetry)
```

Each layer adds hops, timeouts, cost, and failure points. Edge and API Gateway functions can be consolidated into one capable product. If separated, define **one primary owner per policy** so everyone knows who implements, monitors, and troubleshoots it.

## 8. Clarifying Operational Ownership

Before deployment, build a "policy → enforcement point → owner" matrix like this:

| Policy/concern | Initial suggested location | What to check |
| --- | --- | --- |
| DNS, public IP, client-facing TLS | External LB or edge proxy | Actual path, SNI, certificates, where TLS terminates |
| Host/path routing into Kubernetes | Ingress Controller and data plane | `IngressClass`, `Service`, endpoints, `pathType` |
| API key/JWT and partner quotas | API Gateway | How trusted identity is extracted, shared quota state |
| Order ownership authorization | Business backend | Per-object and per-resource permissions |
| mTLS between microservices | Service Mesh or equivalent operational mechanism | Workload identity, policy scope, failure mode |
| Timeouts/retries/circuit breaking | Coordinated design across each hop | Time budget, idempotency, cumulative retry counts |
| HTTP response caching | Nginx or gateway with cache policy | Cache key, `Cache-Control`, auth, personal data |
| Logs/traces/request IDs | End-to-end, each layer enriching context | Do not log tokens/secrets; unify correlation IDs |
| CORS | Selected API/browser-facing layer | CORS is not API access control |

**Policy conflict example (retries):** Nginx retrying twice, API Gateway retrying twice, and the mesh retrying twice can turn one failing request into many attempts hitting the backend. Retrying non-idempotent operations can even duplicate actions. Define an end-to-end retry/timeout budget from client to backend, avoiding automatic retries at every hop.

**Routing conflict example:** Ingress keeps `/api/`, yet the API Gateway strips the prefix, causing the backend to see a different URI than expected. Inspect host, path, and rewrites at each hop before changing backend code.

**Identity conflict example:** the edge proxy accepts `X-Forwarded-For` from untrusted clients; the API Gateway uses that header to compute quotas. Callers can spoof multiple IPs unless trusted proxies are explicitly configured and quota keys are based on authenticated identity.

## 9. Diagnosing Along a Request's Path

When a client reports an error, determine **which layer produced the response** and **whether the request reached the backend**. HTTP status alone does not prove error location: multiple tiers can return the same code.

| Symptom | Where to check |
| --- | --- |
| 404 through proxy, 200 directly at backend | Host/path, route order, `proxy_pass` and rewrites, Ingress `pathType`, Gateway-attached routes. |
| 502 Bad Gateway | Proxy cannot connect to upstream, backend closed connection, wrong protocol/port, or upstream TLS error. |
| 503 Service Unavailable | No available backend/endpoint, overload, gateway/proxy policy; inspect logs of the component generating the response. |
| 504 Gateway Timeout | Upstream connect/read timeout, slow backend, misaligned timeout chain. |
| 401 or 403 | Token/identity, gateway/mesh/backend policy; identify which component decided to deny. |
| 429 Too Many Requests | Limits by IP, API key, client, or mesh; check limit key, window, and which tier emitted 429. |
| WebSocket fails to upgrade | `Upgrade`/`Connection` headers, HTTP version, routes, and idle timeouts across proxies. |
| gRPC fails while plain HTTP works | HTTP/2, TLS/ALPN, `grpc_pass`, or protocol support and timeouts at each hop. |
| TLS handshake or mTLS failure | Certificates, trust chain, SNI, workload identity, TLS mode on each hop. |

A practical verification sequence:

1. **Client → edge:** run `curl -i https://api.example.test/api/health`; check DNS, certificate, host, and status code. When analyzing TLS, inspect handshake output; avoid skipping certificate verification as a long-term workaround.
2. **Nginx:** run `nginx -t`, check access/error logs, processing times, and upstream address; compare `$request_uri` with the URI the backend received. With multiple instances, inspect the exact instance that handled the request.
3. **Kubernetes:** run `kubectl -n app describe ingress public-api`, `kubectl -n app get service api-svc`, and `kubectl -n app get endpointslice -l kubernetes.io/service-name=api-svc`. Verify the controller accepted the resource and the backend has ready endpoints.
4. **API Gateway:** compare routes, tokens/API keys, policy outcomes, quotas, and logs by client/request ID; confirm the gateway actually sent the request upstream.
5. **Service Mesh:** check sidecar or data-plane config, mTLS, workload identity, access policies, retry counts, and telemetry. Exact commands depend on the mesh.
6. **Backend:** look up logs/traces with the same correlation ID, verify actual timing and return code, and check business authorization and dependency health.

Namespace names, deployments, `IngressClass`, and exact inspection commands must be adjusted per cluster. For logs containing user data, scrub tokens, cookies, and sensitive information before sharing.

## 10. Architecture Selection Exercises

Try solving the three scenarios below and compare with the hints.

**Scenario 1.** A team operates a static site and one API across two VMs. Requirements are public TLS, `/api/` forwarding, API load balancing, and access logging. No Kubernetes yet, and no per-customer API policies.

**Hint:** use an Nginx reverse proxy with virtual hosts, `location`, `upstream`, TLS, and logging. Add an API Gateway only when clear consumer/quota/versioning governance needs arise.

**Scenario 2.** Dozens of apps run in Kubernetes; each team frequently adds paths and changes Services, and manual proxy edits cause outages.

**Hint:** pick an Ingress Controller compatible with your deployment, or a controller supporting Gateway API if a better declarative model is needed. Clearly assign who owns routes, TLS secrets, and the controller. The data plane can still be Nginx.

**Scenario 3.** An application exposes a partner API requiring per-partner quotas. Simultaneously, internal services need mTLS and policies blocking unauthorized connections.

**Hint:** enforce consumer/quota governance at the API Gateway; enforce workload identity, mTLS, and service-to-service policies with a Service Mesh or equivalent mechanism. Per-order authorization remains enforced by the backend. Do not assume either layer automatically replaces the other.

## 11. Self-Check

1. Why might a valid `Ingress` resource still fail to receive external requests?
2. What are two differences between "Nginx using IP-based `limit_req`" and "API Gateway enforcing quotas by API key"?
3. If a client connects to Nginx over HTTPS, can you conclude all connections to backends use TLS? Why?
4. When the edge proxy returns 404 while direct backend calls return 200, where should host, path, and rewrites be checked?
5. Does a Service Mesh automatically decide which orders an end user can view? Why?
6. When both the API Gateway and mesh enable retries, what must be coordinated to avoid multiplying requests to the backend?

**Suggested answers:** (1) missing or wrong controller, ingress class, LB/DNS, Service, or endpoints; (2) IP key vs. consumer identity, and rate vs. quota budget; (3) no, TLS is per hop; (4) edge config, Ingress/Gateway, and application; (5) no, the backend must decide business permissions per user; (6) retry budget, timeouts, and idempotency.

---

### Key Takeaways

Nginx executes web server and proxy functions; an API Gateway governs how clients consume APIs; an Ingress Controller materializes Kubernetes access declarations; a Service Mesh governs transport and policies between workloads. Capabilities can overlap and run on shared technology. Choose components based on **concrete operational problems**, define clearly where each policy is enforced, and trace requests across every hop.
