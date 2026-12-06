# Overview of Weighted Traffic Distribution and Implementation-Dependent Policies

An API serving traffic through Kubernetes needs to roll out a new version without switching all users at once. The operations team wants to start with **90% of traffic going to the stable version** and **10% to the canary version**, monitor errors and latency, and gradually increase weight if the new version meets SLOs. Kubernetes provides **Deployments** to maintain Pods and **Services** to route to matching Pods, yet Deployment replica counts **do not govern the ratio of HTTP requests** sent to two versions.

At the HTTP/HTTPS access layer, **Gateway API** can express **weighted backend references** in **`HTTPRoute`**. By contrast, the **standard Ingress API has no universal field to declare two backends at 90/10 on the same path**; canary/weighting features are typically annotations or extension resources specific to an Ingress controller. Policies such as **retries, timeouts, session affinity, circuit breakers, failovers, health checks, TLS policies, or rate limiting** must also be verified against the **implementation details of the controller/dataplane**, never inferred from a manifest merely looking valid.

This lesson belongs to the **Ingress and Gateway** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pods, Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, and observability to deploy, update, monitor, and troubleshoot workloads per **desired state** and safe operational practices.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **Ingress**, **Gateway**, **GatewayClass**, **HTTPRoute**, **Service**, and **Deployment** along the HTTP request path.
- Understand **weighted traffic splitting** as a request/connection routing decision in the dataplane, **not dividing replicas** or creating extra Pods.
- Read and write **`HTTPRoute.rules[].backendRefs[].weight`** along with Service name, namespace, port, and reference conditions.
- Calculate exact proportions from **relative weights**; understand default values and the meaning of `weight=0` when supported by the controller per API.
- Understand why **90:10 is a distribution target over many requests**, not a promise that every 10 requests include exactly one canary hit.
- Distinguish **routing rules** (host, path, header, method) from **weighted backend selection** within a single rule.
- Explain the limitations of **standard Ingress** and how to inspect controller-specific canary configurations.
- Classify policies into **API-portable**, **version/feature-dependent**, **vendor-specific**, and **application/infrastructure-layer**.
- Inspect **GatewayClass/Gateway/HTTPRoute status**, **Accepted**, **ResolvedRefs**, **Programmed**, EndpointSlices, readiness, and Route attachment.
- Design a canary release with preflight checks, staged rollouts, observability, rollbacks, GitOps/RBAC governance, security, and capacity planning.
- Practice two stable/canary Deployments and Services with a weighted HTTPRoute on a cluster **that already has a Gateway API controller installed**; know how to report blockers instead of assuming Gateway API runs on every Kubernetes cluster.
- Diagnose cases where a manifest applies cleanly yet observed weights skew, canary receives 0 traffic, routes fail to attach, backends are unready, or policies have no effect.

## 2. Picture from client to Pod

A common deployment model:

~~~mermaid
flowchart LR
    C["HTTP client"] --> GW["Gateway listener / dataplane"]
    GW --> HR["HTTPRoute selects rule"]
    HR --> W{"Select backend by weight"}
    W -->|90| SS["Service stable"]
    W -->|10| CS["Service canary"]
    SS --> EPS["EndpointSlice stable"]
    CS --> EPC["EndpointSlice canary"]
    EPS --> PS["Stable Pod"]
    EPC --> PC["Canary Pod"]
~~~

Role of each component:

| Component | Role | What it does not guarantee by itself |
| --- | --- | --- |
| **GatewayClass** | Identifies Gateway type and managing controller | That every controller supports every HTTPRoute feature |
| **Gateway** | Declares listeners, addresses, and route attachment rules | Public IP if the environment lacks a controller/network |
| **HTTPRoute** | Matches host/path/criteria and directs to backends per rules | Exact ratio on every small batch of requests |
| **Stable/canary Services** | Logical backend sets via Pod selectors | Splitting 90:10 between two separate Services |
| **EndpointSlice** | Endpoints and readiness used by Services | Business HTTP health if readiness doesn't reflect it |
| **Deployment** | Maintains Pod counts and version rollouts | External HTTP weights |
| **Controller/dataplane** | Realizes Gateway/API behavior and supported policies | That all CRDs/policies from other vendors behave identically |

**Principle:** HTTPRoute chooses the **backend branch**, and the Service chooses **Pod endpoints** within that branch. The percentage sent to canary does not equal the percentage of canary Pods across the cluster.

### 2.1. Ingress API and Gateway API do not share a single schema

**Ingress (`networking.k8s.io/v1`)** is a widely used API for routing HTTP/HTTPS by hostname/path to Services. It requires an **Ingress controller** such as ingress-nginx, Traefik, HAProxy, or another controller. Standard Ingress manifests primarily describe host/path rules, `defaultBackend`, and TLS; **there is no universal multi-backend weight field on the same rule**.

**Gateway API (`gateway.networking.k8s.io/v1`)** separates infrastructure/app responsibilities across **GatewayClass**, **Gateway**, **HTTPRoute**, and other Route types. HTTPRoute defines **`backendRefs`** inside a rule with a standardized **`weight`**. Still, the cluster needs **CRDs and a supporting controller** to provision the dataplane.

### 2.2. The Kubernetes API server is not an HTTP proxy

**`kubectl apply` succeeding** proves only that the API server accepted the manifest against schema/admission. It **does not forward HTTP requests**, does not provision load balancers without a controller, and does not verify 90:10 runtime behavior.

To validate a release, verify simultaneously:

1. API objects are stored with the right desired state.
2. The controller **accepted/attached/programmed** the matching route.
3. Services have Ready endpoints.
4. Network paths and DNS to the Gateway are reachable.
5. Live traffic is observed and canary quality meets SLOs.

## 3. Weighted backend references in HTTPRoute

A basic rule (not a standalone manifest):

~~~yaml
rules:
  - matches:
      - path:
          type: PathPrefix
          value: /
    backendRefs:
      - name: checkout-stable
        port: 8080
        weight: 90
      - name: checkout-canary
        port: 8080
        weight: 10
~~~

Suppose both backends are **Services in the same namespace** as the HTTPRoute, both exposing Service port 8080.

- **checkout-stable** is assigned weight 90.
- **checkout-canary** is assigned weight 10.
- The sum is 100, targeting a **90%/10%** split in backend selection.
- When all backends are valid and the dataplane supports standard semantics, the observed split is expected to **converge near** 90:10 across enough independent selections—not precisely in every ten requests.
- Weights belong to **HTTPRoute rule `backendRefs`**, not Service selectors or Deployment replicas.

### 3.1. Weights are relative; summing to 100 is optional

Formula for backend $i$ when the sum of positive weights is $W$:

\[
P_i \approx \frac{w_i}{\sum_j w_j}
\]

Examples:

| Stable weight | Canary weight | Target stable share | Target canary share |
| ---: | ---: | ---: | ---: |
| 90 | 10 | 90% | 10% |
| 9 | 1 | 90% | 10% |
| 3 | 1 | 75% | 25% |
| 95 | 5 | 95% | 5% |
| 1 | 1 | 50% | 50% |
| 100 | 0 | 100% | 0% |
| 0 | 100 | 0% | 100% |

**9:1** and **90:10** express the exact same target split unless additional policies skew backend selection.

In Gateway API HTTPRoute, an **omitted weight defaults to 1** per schema. Therefore:

~~~yaml
backendRefs:
  - name: stable
    port: 8080
  - name: canary
    port: 8080
~~~

means roughly **1:1**, not "the first backend gets 100%." Never leave weights blank when you want a controlled canary strategy.

### 3.2. `weight=0` and the all-zero edge case

A backend with **weight: 0** normally receives no traffic in a weighted rule. A convenient rollout pattern keeps a canary `backendRef` at weight 0 initially, then increases it to 1, 5, 10, or approved steps once health is verified.

~~~yaml
backendRefs:
  - name: checkout-stable
    port: 8080
    weight: 100
  - name: checkout-canary
    port: 8080
    weight: 0
~~~

**Avoid setting all weights to 0.** When no backend has a positive weight to receive traffic, behavior depends on API semantics and controller/version; never assume from YAML alone that a route will "fall back to the first backend." In production, always keep at least one valid, ready `backendRef` with positive weight.

### 3.3. A target ratio is not a per-request guarantee

Over 100 independent requests with a 10% canary target, **there is no guarantee** that exactly 10 requests hit canary. Under ideal random selection, canary counts fluctuate around 10; larger samples generally converge closer to the target, though real measurements also depend on dataplane and client behavior.

A statistical approximation for $N$ independent requests with probability $p$ is:

\[
\operatorname{SE}(\hat p) \approx \sqrt{\frac{p(1-p)}{N}}
\]

With **p = 0.1**, **N = 100**, the standard error is roughly **3 percentage points**; with **N = 10,000**, roughly **0.3 percentage points**, under an ideal model. This helps reason about sampling variability—it is **not an SLA or algorithm guarantee for every Gateway controller**.

If traffic involves long-lived connections, HTTP/2 multiplexing, sticky sessions, retries, caching, or gateway sharding, selections may not be independent. Measure live requests at the right layer.

## 4. Weights do not equal Pod counts

Consider:

~~~text
Deployment stable: replicas = 9
Deployment canary: replicas = 1
HTTPRoute: stable 50, canary 50
~~~

This yields a **50%/50% traffic target**, not 90%/10% despite having 9 stable Pods and 1 canary Pod.

Conversely:

~~~text
Deployment stable: replicas = 4
Deployment canary: replicas = 4
HTTPRoute: stable 99, canary 1
~~~

The target is **99% stable, 1% canary**, regardless of equal Pod counts.

Because Service load balancing operates **inside each branch**, Pod count and capacity determine **per-Pod load**, not the split ratio between branches.

### 4.1. A simple capacity problem

Suppose **1,000 requests/s** enter the Gateway.

| Route | Weight | Target req/s | Replicas | Average req/s per Pod if balanced |
| --- | ---: | ---: | ---: | ---: |
| stable | 90 | 900 | 6 | 150 |
| canary | 10 | 100 | 1 | 100 |

If you raise canary from **10%** to **50%** without scaling canary:

~~~text
Canary now targets 500 req/s.
Canary still has 1 replica -> ~500 req/s/Pod, 5x prior load.
~~~

Therefore, increasing weights requires **checking CPU/memory requests/limits, HPA, Pod readiness, node allocatable capacity, connection pools, and backend dependencies**. If canary lacks capacity, raising weight causes latency spikes and errors even when the new code is sound.

### 4.2. Weighted routing does not replace health checks

Having **weight: 10** in an HTTPRoute does not mean that backend Service has Ready Pods. If the canary Service lacks Ready endpoints, the route or dataplane may return errors for that branch's traffic or act according to implementation rules; never assume every controller automatically shifts that 10% back to stable.

Before raising weight, verify:

~~~bash
kubectl -n production get deployments,services -o wide
kubectl -n production get pods -l 'app.kubernetes.io/name=checkout-canary' -o wide
kubectl -n production get endpointslices \
  -l 'kubernetes.io/service-name=checkout-canary' -o yaml
~~~

**A Service existing does not mean Ready backends exist.** An API-valid `backendRef` can still have zero serving endpoints.

## 5. Match rules run first; weighted backend selection runs second

Example HTTPRoute with hostname and path matching:

~~~yaml
spec:
  hostnames:
    - api.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /v2
      backendRefs:
        - name: api-stable
          port: 8080
          weight: 90
        - name: api-canary
          port: 8080
          weight: 10
~~~

Here the 90:10 split applies only to **traffic matching this rule**, not all traffic across all hostnames/paths on the Gateway.

For instance:

- Requests with **Host: api.example.test, Path: /v2/orders** match `PathPrefix /v2` (under API segment-prefix semantics).
- Requests to another hostname or non-matching path hit another route or return 404.
- If a higher-precedence rule matches by header/method/path, requests route through that rule instead of hitting these weights.

**Never create two independent HTTPRoutes with the same hostname/path expecting the controller to split 90:10 between the two Routes.** Weighted splitting must be expressed inside **`backendRefs` of the matched rule** or via an intentional vendor-specific policy. Overlapping routes follow Gateway API precedence rules, not cross-Route weight summing.

### 5.1. Header/cookie routing vs. random distribution

A canary strategy may target only a specific test group:

~~~yaml
matches:
  - headers:
      - name: X-Canary
        type: Exact
        value: enabled
backendRefs:
  - name: checkout-canary
    port: 8080
    weight: 1
~~~

This is **header-based matching** in HTTPRoute, not splitting 10% of all traffic. Requests carrying that header match this rule and go to canary via its `backendRefs`. Add a default rule for requests without the header so regular traffic keeps flowing.

**Never treat a client-supplied header as a trusted access control.** If canary exposes sensitive features or high-impact mutations, enforce identity-based authentication/authorization at the proper layer.

### 5.2. Route ordering and constraints matter

When multiple Routes attach to one listener, outcomes depend on:

- Listener **hostname**, **port**, protocol, `allowedRoutes`, and namespace policies.
- HTTPRoute **`parentRefs`**, `hostnames`, `matches`, and `rules`.
- Precedence rules when multiple matches/routes compete.
- Route **`Accepted/ResolvedRefs`** status and related conditions.
- Controller policy enforcement, including any custom extensions.

Thus someone inspecting an HTTPRoute with 90/10 weights might still observe zero traffic if the Gateway selects another higher-precedence HTTPRoute first.

## 6. Which parts are standard API, and which depend on implementation?

Within the Kubernetes ecosystem, separate the layers:

| Layer | Examples | Limitations |
| --- | --- | --- |
| Kubernetes Service/Deployment API | Replicas, Service selectors, ports | Does not standardize HTTP canary weights across two Services |
| **Gateway API HTTPRoute** | Host/path matches, weighted `backendRefs` | Requires matching CRD versions and supporting Gateway controller |
| **Ingress API** | Host/path to Service | Has no standard multi-backend weight field |
| Ingress controller annotations/CRDs | Canary weight, sticky cookies, rewrites, proxy timeouts | Names, values, scope, and behavior vary by controller |
| Gateway implementation policy CRDs | Auth, rate limit, retries, outlier detection, backend TLS policy per platform | Can be vendor-specific; check docs and conformance |
| Service mesh/proxy | Traffic splits, retries, TLS, resilience | Depends on mesh controller/dataplane and sidecars/ambient mode |
| Application/feature flags | Toggling features per user/cohort | Not automatically equivalent to HTTP routing to two versions |
| Edge LB/CDN/WAF | Global traffic steering, edge health, rate limits | May act before requests ever reach the Gateway |

**Weighted `backendRefs` in HTTPRoute belongs to Gateway API**, whereas **accompanying policies and exact request/backend selection algorithms** must be verified against your specific implementation.

### 6.1. Schema compatibility does not guarantee runtime functionality

A cluster may accept the **`HTTPRoute`** CRD while:

- No active **GatewayClass/controller** exists.
- The controller supports only a subset of API features.
- The Gateway listener is not **Programmed** or lacks a reachable address.
- HTTPRoute is not **Accepted** because `allowedRoutes` blocks attachment.
- **`ResolvedRefs=False`** due to missing Service/wrong port or missing ReferenceGrant.
- The dataplane enforces affinity/retry policies that alter traffic splits away from ideal ratios.

Testing solely with **`kubectl apply --dry-run=server`** does not replace checking live status and sending real requests.

## 7. Ingress canaries: controller-specific, not a universal API

A **standard Ingress** specifies a single backend Service per host/path:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api-ingress
  namespace: staging
spec:
  ingressClassName: example-controller
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-stable
                port:
                  number: 8080
~~~

This manifest **has no standard field** like `backends[0].weight` or `canaryPercent` in the Ingress API. Some controllers use annotations, custom configs, or custom resources to split traffic.

### 7.1. Controller-specific example: ingress-nginx canary

In **ingress-nginx** versions supporting canary annotations, the pattern uses a stable Ingress and a canary Ingress for the same host/path with canary annotations.

~~~yaml
# Example for ingress-nginx only; not portable across all Ingress controllers.
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api-canary-ingress
  namespace: staging
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "10"
spec:
  ingressClassName: nginx
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-canary
                port:
                  number: 8080
~~~

The snippet above **is not a complete standalone manifest for every cluster**: you need a matching stable Ingress, an ingress-nginx controller handling **IngressClass `nginx`**, domain/TLS/entry point, and compatible canary rules. Exact annotation names and precedence can shift across versions.

Some ingress-nginx versions support **header- or cookie-based** canary rules alongside weights. When multiple rules coexist, **never assume every request gets a flat 10% canary chance**. Header/cookie routing and sticky affinity can override or interact with weights.

### 7.2. Same Ingress syntax, different controller

Never apply ingress-nginx annotations when the cluster runs:

- Traefik with its own route or middleware objects.
- HAProxy Ingress with different annotations/configs.
- AWS Load Balancer Controller with AWS-specific annotations/actions.
- GCE/GKE, Azure Application Gateway, or another controller with its own contract.

**The IngressClass/Controller implementation is part of your configuration contract**, not just YAML field names. Before rolling out a canary, confirm controller version, CRDs, supported annotations, and route conflict handling.

### 7.3. When should you prefer HTTPRoute?

If the platform supports **Gateway API v1** with `HTTPRoute` and weighted `backendRefs`, an HTTPRoute manifest generally expresses weighted splits far more transparently and with fewer annotation hacks. Still, never switch from an Ingress controller to Gateway solely for cleaner YAML without evaluating **GatewayClass, TLS, DNS, LB, policy support, observability, RBAC, and migration**.

The goal is a **clear contract and verifiable operations**, not chasing API trends.

## 8. Policies commonly paired with weighted routing

In a canary release, weighted splitting answers only: **which backend receives a matching request?** It does not answer how errors are retried, what the timeout is, whether sessions stick to one version, or whether a client is allowed to call the API.

### 8.1. Timeouts

Suppose the stable app responds in 200 ms while canary occasionally takes 15 seconds. Shifting 10% to canary may trigger client timeouts depending on limits in:

- Client HTTP libraries and connection pools.
- Ingress/Gateway listener/dataplane.
- Upstream proxies or CDNs.
- Backend servers and downstream dependencies.

**There is no single standard Ingress field guaranteeing identical timeout behavior across controllers.** Gateway API defines timeout concepts at specific support levels, yet you must verify **API version, feature conformance, controller, and semantics** before relying on them.

When designing timeouts, align them cleanly:

~~~text
Client total request wait
  >= reasonable Gateway request timeout
  >= backend timeout + allowed retry budget
~~~

This is a **design relationship**, not a rigid mathematical formula for every scenario; the key is avoiding contradictory timeout chains, such as a Gateway retrying three times after the client already timed out on the first try.

### 8.2. Retries and observed ratios

Suppose the Gateway picks canary for 10% of **client requests**, yet every canary request errors out and the proxy retries on stable or the same backend. Then **backend attempts** and **client-visible responses** diverge from 90:10.

Example:

~~~text
100 client requests
  90 pick stable initially
  10 pick canary initially
   5 canary requests fail -> retried on stable

Initial selection count: stable 90, canary 10
Backend attempt count:   stable 95, canary 10
Final success responses: possibly stable 95, canary 5
~~~

These numbers illustrate a hypothetical retry policy, **not default HTTPRoute behavior**. A Gateway controller/proxy may or may not retry; if it does, failure conditions, upstream selection, and budgets depend on implementation config.

Especially with payments or data writes, **retries can trigger duplicate side effects**. Use idempotency keys, bounded retries, and verify whether upstream already processed the request; never enable global retries just to "boost success rate."

### 8.3. Session affinity and sticky cookies

A stateful application may pin clients to one backend via:

- Cookie-based affinity at Ingress/Gateway.
- Source-IP hashing at the proxy.
- Service `sessionAffinity: ClientIP`.
- Session routing managed by the app or service mesh.

These policies can skew observed per-version request counts **away from nominal weights**, especially when a few clients generate heavy traffic.

For example, if 10 clients send 1,000 requests each and sticky affinity pins one high-volume client to canary, the canary request share can far exceed 10% even with accurate route weights.

**Per-request traffic splitting differs from user/cohort splitting.** If the requirement is "10% of unique users" instead of "10% of HTTP requests," design identity-based cohort assignment and persistence appropriately.

### 8.4. Circuit breaking, outlier detection, and health

Some dataplanes offer:

- Limits on concurrent active connections/requests.
- Backend outlier detection.
- Temporary ejection of failing upstreams.
- Retries to healthy backends.
- Active health checks or readiness-based routing.

These protections **do not appear automatically just because `backendRefs` has weights**. Enforcement varies across Envoy Gateway, Istio, ingress-nginx, Traefik, and cloud LBs. A backend with weight 10 can still return errors if it lacks Ready endpoints and has no supported fallback policy.

During canaries, **fallback to stable** must also be measured carefully: fallback can hide canary failures from clients while skewing backend-attempt ratios away from route-selection ratios.

### 8.5. Rate limiting and authentication

Suppose stable handles high load well while canary crashes past 100 req/s. A 10% HTTPRoute can still send more than 100 req/s if total traffic spikes. **Weight is not a rate limit**, nor a quota.

Rate limiting can live at:

- CDN/WAF/LB.
- Gateway controller policy.
- Ingress annotations/CRDs.
- Service mesh.
- The application itself.

Similarly, **JWT authentication, OIDC, mTLS, API keys, and user/tenant authorization** belong at the appropriate security layer. Never treat HTTPRoute weights or Service selectors as authentication controls.

### 8.6. Backend TLS policy

TLS has two distinct segments:

~~~mermaid
flowchart LR
    C["HTTPS Client"] --> G["Gateway TLS listener"]
    G --> H["HTTPRoute selects backend"]
    H --> B["Backend Service / Pod"]
    B --> D["Downstream dependency TLS per app"]
~~~

- **Client → Gateway:** certificates/Secrets and listener TLS managed by Gateway/controller.
- **Gateway → Backend:** may be cleartext HTTP on the internal network, TLS, or mTLS depending on dataplane and backend policies.

Some Gateway API versions or implementations offer backend TLS policies such as **`BackendTLSPolicy`** where supported. **Never assume an HTTPS listener automatically encrypts Gateway → Pod.** Check upstream TLS config, hostname verification, CA trust, and backend certificates separately.

### 8.7. Request mirroring is not weighted serving

**Traffic mirroring** duplicates requests to an observation/comparison backend while the client receives responses solely from the primary branch. It **does not mean** canary is serving 10% of live responses.

If mirrored traffic triggers state mutations, the shadow app can cause dangerous side effects. Use read-only/shadow environments or disable writes per procedure; never mirror payment traffic without verifying idempotency and isolation.

### 8.8. Policy comparison table

| Policy | Primary effect | Inferred automatically from `weight`? |
| --- | --- | --- |
| Weighted `backendRefs` | Distributes backend branches | **Yes**, for rules with valid `backendRefs` |
| Header/path match | Selects requests entering a rule | No; must declare `matches` |
| Retry | Retries on errors per conditions | No |
| Timeout | Bounds request/connection duration | No |
| Sticky session | Pins consecutive requests to a backend | No |
| Circuit breaker | Bounds/ejects unhealthy backends per policy | No |
| TLS to backend | Encrypts/verifies Gateway → backend hop | No |
| Authentication/authorization | Verifies client/identity permissions | No |
| Rate limiting | Caps request rate by threshold | No |
| Traffic mirroring | Sends shadow traffic copies | No |
| Fault injection | Simulates errors for testing | No |
| Topology-aware routing | Prefers endpoints by zone/infrastructure | No |

**Architecture docs must explicitly record which policies are active, which controller/version enforces them, via which API/CRD, and how they were tested.**

## 9. GatewayClass, Gateway, HTTPRoute, and attachment rights

A weighted HTTPRoute takes effect only if it **attaches cleanly to the right Gateway listener**.

~~~mermaid
flowchart TD
    GC["Platform-provided GatewayClass"] --> GW["Gateway in namespace staging"]
    GW --> L["HTTP Listener :8080, hostname api.example.test"]
    R["HTTPRoute spec.parentRefs -> Gateway"] --> L
    R --> W["Rule: stable 90 / canary 10"]
    W --> S1["Service stable"]
    W --> S2["Service canary"]
~~~

### 9.1. GatewayClass is the implementation source

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: app-gateway
  namespace: staging
spec:
  gatewayClassName: your-gateway-class
  listeners:
    - name: http
      protocol: HTTP
      port: 8080
      hostname: api.example.test
      allowedRoutes:
        namespaces:
          from: Same
~~~

This sample has a **syntactically valid placeholder `gatewayClassName`**; replace it with an **actual existing `GatewayClass` managed by a controller**. Leaving `your-gateway-class` literally will not provision anything.

**GatewayClass is not a Docker image**; it specifies a class of Gateway handled by a specific controller. If the controller is down or no matching class exists, the Gateway may remain un-Programmed with no address accepting requests.

### 9.2. HTTPRoute must reference the Gateway

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api-route
  namespace: staging
spec:
  parentRefs:
    - name: app-gateway
      sectionName: http
  hostnames:
    - api.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: api-stable
          port: 8080
          weight: 90
        - name: api-canary
          port: 8080
          weight: 10
~~~

For the route to attach:

- **`parentRefs.name`** targets the right Gateway and namespace per rules.
- **`sectionName`** matches the listener name if specified.
- Listener **protocol/port/hostname** and Route **`hostnames`** are compatible.
- **`allowedRoutes`** allows HTTPRoutes from the Route's namespace.
- Route backends resolve by the controller to valid Services.
- Controller status reports the route **`Accepted`** and passes required conditions.

**A Gateway listener is not a backend Pod.** The Gateway receives traffic, HTTPRoute selects the branch, and Service/EndpointSlice provides backend Pods.

### 9.3. `allowedRoutes` governs who can attach

Suppose the platform team puts a Gateway in namespace **`gateway-system`** while the app lives in **`app-team`**. If the listener allows only:

~~~yaml
allowedRoutes:
  namespaces:
    from: Same
~~~

then HTTPRoutes in `app-team` **cannot attach** to the listener in `gateway-system`. Sharing a Gateway requires configuring `allowedRoutes` per policy—such as a namespace selector or `All`—alongside permissions and governance. This is a **security decision**, not merely "tweaking YAML until `Accepted=True`."

Do not open **`from: All`** on a public Gateway just to test a canary when the organization lacks route ownership/hostname governance.

### 9.4. Cross-namespace `backendRefs` and ReferenceGrant

An HTTPRoute referencing a Service in the same namespace needs no ReferenceGrant:

~~~yaml
backendRefs:
  - name: api-stable
    port: 8080
~~~

If the Service resides in another namespace:

~~~yaml
backendRefs:
  - name: api-stable
    namespace: backend-team
    port: 8080
~~~

then under the Gateway API security model, cross-namespace Service references require a matching **`ReferenceGrant`** issued by namespace **`backend-team`**, absent explicit API exceptions not applicable here.

Minimal example inside the **backend's namespace**:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-route-from-staging
  namespace: backend-team
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: staging
  to:
    - group: ""
      kind: Service
      name: api-stable
~~~

**The `ReferenceGrant` API version must match installed CRDs.** It permits a specific reference type without creating network connectivity or overriding RBAC. Keep `to.name` and `from.namespace` narrow following least privilege.

Never confuse **`allowedRoutes`** (who can attach to a Gateway listener) with **`ReferenceGrant`** (who can reference a cross-namespace backend). These two permissions govern distinct boundaries.

## 10. Status and conformance must be verified

An HTTPRoute can exist in the API without receiving any traffic.

Inspection commands:

~~~bash
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl -n staging get gateways.gateway.networking.k8s.io
kubectl -n staging get httproutes.gateway.networking.k8s.io
kubectl -n staging get gateway app-gateway -o yaml
kubectl -n staging get httproute api-route -o yaml
kubectl -n staging describe httproute api-route
~~~

Key fields to inspect (when reported by the controller):

| Condition/field | Question |
| --- | --- |
| **GatewayClass status** | Did the controller accept the class? |
| **`Gateway.status.conditions[Accepted]`** | Was the Gateway configuration accepted by the controller? |
| **`Gateway.status.conditions[Programmed]`** | Was dataplane config programmed as intended? |
| **`Gateway.status.addresses`** | Is a Gateway address reported? On which network? |
| **Gateway listener status** | Was the listener accepted/programmed and does it show attached routes? |
| **`HTTPRoute.status.parents[]`** | Which Gateways/listeners is the Route bound to? |
| **HTTPRoute `Accepted`** | Was the rule/route accepted by the Gateway? |
| **HTTPRoute `ResolvedRefs`** | Are backend references and other refs valid? |
| **`observedGeneration`** | Has the controller processed the latest spec generation? |

**Healthy status does not replace a live client test request.** A controller can report Programmed while firewalls/routes block clients or Services lack Ready endpoints.

### 10.1. CRDs and controllers do not exist by default on every cluster

On a Kubernetes cluster with only **Services, standard Ingress CRDs, and kube-proxy**, Gateway API CRDs/controllers may **not be installed**. Never assume:

~~~bash
kubectl get gatewayclasses
~~~

will succeed everywhere. If the API server reports missing resource types, follow platform team processes to install Gateway API CRDs/controllers, or study the YAML analytically without applying to that cluster.

**Never install a Gateway controller on production just to finish a lab.** Installing a controller can provision LoadBalancers, allocate public IPs, modify networking, or collide with existing ingress layers.

### 10.2. Conformance and feature support

Gateway API defines support levels/features; each controller declares which features it implements. When needing:

- Weighted `backendRefs`.
- Advanced header/path matches.
- URL rewrites or request redirects.
- Retries/timeouts.
- Backend TLS.
- Traffic mirroring.
- Cross-namespace references.
- Policy attachment.

inspect the **implementation conformance report and version-specific docs**. Never copy an annotation/CRD from controller A expecting it to enable the same feature on controller B.

### 10.3. Invalid `backendRef`, missing endpoints, and fallback

Distinguish three states:

1. **Unresolved reference:** Service missing, wrong namespace/port, or missing ReferenceGrant. Route can report **`ResolvedRefs=False`**; HTTPRoute spec defines error-handling semantics for traffic hitting an invalid backend rather than blindly redistributing all weight.
2. **Service resolves yet lacks Ready endpoints:** `backendRef` is API-valid, yet dataplane lacks serving backends; may return 503 or error per implementation.
3. **Ready backend returns HTTP 500/high latency:** runtime/business error; Gateway does not automatically reduce its weight unless an external controller/policy updates weights.

Never assume all failures make the Gateway fall back from canary to stable. **Fallback, retry, and error responses** must be verified from the spec, conformance, and your controller's policies, then tested empirically.

With invalid `backendRefs`, Gateway API HTTPRoute defines error semantics for the slice directed to the invalid ref; check exact condition/status/error behavior on your controller/version. **Never use an invalid backend as a "weight 0" trick to disable canary.** Set `weight: 0` cleanly, keep valid references, or update desired state under control.

## 11. Measuring traffic distribution and canary quality

When testing weights, you need at least a clear way to tell whether a request hit **stable** or **canary**:

- Lab-only response header or body identifying version.
- Gateway metrics labeled by backend/service.
- Gateway and backend access logs with request/correlation IDs.
- Metrics from stable and canary Deployments.
- Error rate, latency, saturation, and business events.

### 11.1. Count the right denominator

To measure "10% of requests routed to canary":

\[
\hat{p}_{\text{canary}} = \frac{\text{requests routed by Gateway to canary branch}}{\text{total requests matching the measured rule}}
\]

Do not replace the denominator with:

- Total requests across **all hosts/paths** on the Gateway.
- Total stable + canary Pods.
- TCP connections to the Gateway when HTTP/2 multiplexes many requests.
- Total backend attempts after retries.
- Total HTTP 200 responses (dropping errors skews the measured ratio).

**Define metrics precisely**: route selections, upstream request attempts, responses returned to clients, unique users, or sessions—each answers a different question.

### 11.2. Small sample sizes mislead easily

With a 10% canary weight, running 10 requests and seeing 0 canary hits **does not prove routing is broken**. Under ideal independent selection, the probability of zero canary hits across 10 requests is:

\[
(1-0.1)^{10}\approx34.9\%
\]

This statistical check explains small-sample variance, not an algorithm guarantee for every proxy. If you send thousands of independent requests, inspect logs, and still see 0 canary hits, inspect Route `Accepted`, `backendRef`, affinity policies, and rule precedence.

### 11.3. HTTP/2, keep-alive, and caching

A Gateway may handle many HTTP requests over a single TCP connection. Some dataplanes pick a backend per request; certain configurations like sticky cookies or connection pinning can lock selections per connection/session.

To test accurately:

- Know whether the Gateway implementation splits at the **request, connection, or session** level under active policies.
- Use a client tool that sends many requests and records response identities/metrics.
- Avoid HTTP caches/CDNs serving cached responses without hitting the Gateway.
- Never evaluate distribution from a single keep-alive connection.
- Check for overlapping host/path routes or upstream ingress layers.

### 11.4. Measure at the right layer

In a multi-tier path:

~~~text
Client -> CDN -> Edge LB -> Gateway -> Service -> Pod
~~~

Counts in **CDN** logs can differ from **Gateway** logs due to caching and retries. Counts at **Pods** can differ due to gateway retries or Service load balancing. When canary errors occur, correlate trace/request IDs across tiers to verify which traffic actually hit the new version.

### 11.5. SLOs and decision gates

Do not ask only whether weights match; verify **whether canary is safe to expand**.

Common signal groups:

| Group | Question |
| --- | --- |
| HTTP error rate | Does canary raise 5xx/4xx abnormally compared to stable? |
| Latency | Does canary p95/p99 breach SLOs? |
| Capacity | Are CPU, memory, restarts, HPA, throttling, or OOMs spiking? |
| Dependencies | Are DB/cache/broker saturation, connection pools, or quotas rising? |
| Business | Business transaction success, checkout, order creation, idempotency |
| Availability | Ready endpoints, Gateway/Route status, DNS/LB reachability |
| Security | Auth failures, unexpected routes, TLS policy violations |
| Traffic volume | Is sample count large enough for statistical confidence? |

A canary receiving 1% traffic may have **too small a sample** to catch rare bugs. Size observation windows and thresholds to actual request volume rather than claiming "watching for one minute is enough" everywhere.

## 12. Lab: 90/10 traffic split via Gateway API HTTPRoute

The lab deploys two small HTTP apps, **stable** and **canary**, each with its own Deployment and ClusterIP Service. One HTTPRoute uses **`backendRefs` weight: 90/10** to split matching requests. Afterward, you can adjust canary percentage, measure from response identities, and roll back to stable.

**This lab has infrastructure prerequisites.** It does not install Gateway API CRDs/controllers, open public Internet access, or invent a cluster GatewayClass. If the cluster lacks a compatible controller, read the manifests to learn the semantics and report the missing prerequisite—**never install cluster-wide software** just to run the test.

### 12.1. Prerequisites and safety scope

- Lab cluster or assigned lab namespace—**never production**, especially if the GatewayClass can provision external LoadBalancers.
- **Gateway API `v1`-compatible `HTTPRoute`/`Gateway` CRDs** and a Gateway controller supporting weighted HTTPRoute `backendRefs`.
- Platform team supplies a **real `GatewayClass`** usable with an HTTP listener in a private/lab environment, or an existing shared Gateway with matching `allowedRoutes` rights.
- Permissions to create Namespace (if needed), Deployments, Services, Gateway, HTTPRoute in **namespace `weight-lab`**, and read their statuses.
- Linux nodes able to pull **`python:3.12-alpine`**, with minimal spare CPU/memory quota in the namespace.
- A **valid network path to the Gateway listener** or access to Gateway metrics; never open security groups to the public Internet.
- No `NodePort` Services, `hostNetwork`, `hostPath`, or privileged containers needed.
- No controller-specific policies used in the basic lab so weighted splitting stays easy to observe.

Check cluster:

~~~bash
kubectl config current-context
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl get nodes -o wide
kubectl auth can-i create namespaces
~~~

If **`Gateway`**, **`HTTPRoute`**, or **`GatewayClass`** are missing, stop before applying Gateway API manifests; that is a missing platform prerequisite, not a route syntax error.

**Never guess a `GatewayClass` name arbitrarily.** A GatewayClass may provision a public LB incurring unexpected costs or exposure.

### 12.2. Step 1 — Create lab namespace

~~~bash
kubectl create namespace weight-lab
kubectl auth can-i create deployments -n weight-lab
kubectl auth can-i create services -n weight-lab
kubectl auth can-i create gateways.gateway.networking.k8s.io -n weight-lab
kubectl auth can-i create httproutes.gateway.networking.k8s.io -n weight-lab
~~~

If you cannot create namespaces, use an assigned test namespace and update **`metadata.namespace`** and all **`-n`** flags consistently. Never reuse a namespace hosting other apps' Gateways/HTTPRoutes unless authorized.

### 12.3. Step 2 — Save `backends.yaml`: stable Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: weight-stable
  namespace: weight-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: weight-demo
      track: stable
  template:
    metadata:
      labels:
        app.kubernetes.io/name: weight-demo
        track: stable
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: python:3.12-alpine
          command: ["python", "-u", "-c"]
          args:
            - |
              import json
              import os
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path in ("/readyz", "/livez"):
                          status, body = 200, b"ok\n"
                      elif self.path == "/":
                          status = 200
                          body = (json.dumps({
                              "track": os.getenv("TRACK"),
                              "pod": os.getenv("POD_NAME")
                          }) + "\n").encode()
                      else:
                          status, body = 404, b"not found\n"
                      self.send_response(status)
                      self.send_header("Content-Type", "application/json")
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
            - name: TRACK
              value: stable
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 40Mi
            limits:
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: weight-stable
  namespace: weight-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: weight-demo
    track: stable
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
~~~

**Lab structure:** Service **`weight-stable`** selects **only** Pods carrying `track=stable`. Service port is 8080; the container server also listens on 8080. Readiness/liveness are simple HTTP endpoints with zero external dependencies.

### 12.4. Step 3 — Append canary Deployment and Service to the same `backends.yaml`

Append after the previous content:

~~~yaml
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: weight-canary
  namespace: weight-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: weight-demo
      track: canary
  template:
    metadata:
      labels:
        app.kubernetes.io/name: weight-demo
        track: canary
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: python:3.12-alpine
          command: ["python", "-u", "-c"]
          args:
            - |
              import json
              import os
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path in ("/readyz", "/livez"):
                          status, body = 200, b"ok\n"
                      elif self.path == "/":
                          status = 200
                          body = (json.dumps({
                              "track": os.getenv("TRACK"),
                              "pod": os.getenv("POD_NAME")
                          }) + "\n").encode()
                      else:
                          status, body = 404, b"not found\n"
                      self.send_response(status)
                      self.send_header("Content-Type", "application/json")
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
            - name: TRACK
              value: canary
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 40Mi
            limits:
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: weight-canary
  namespace: weight-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: weight-demo
    track: canary
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
~~~

**Never share the same Service selector across stable and canary.** If both Services matched Pods of both tracks, HTTPRoute weighting between the two Services would become meaningless since each Service would hit both versions.

### 12.5. Step 4 — Verify Deployments and EndpointSlices

~~~bash
kubectl apply --dry-run=server -f backends.yaml
kubectl apply -f backends.yaml

kubectl -n weight-lab rollout status \
  deployment/weight-stable --timeout=180s
kubectl -n weight-lab rollout status \
  deployment/weight-canary --timeout=180s

kubectl -n weight-lab get deployments,pods,services -o wide
kubectl -n weight-lab get endpointslices \
  -l 'kubernetes.io/service-name=weight-stable'
kubectl -n weight-lab get endpointslices \
  -l 'kubernetes.io/service-name=weight-canary'
~~~

Both Services must show EndpointSlices listing **Ready** Pods of their respective versions. While backends are not Ready, **never increase canary weight to see what fails**; inspect Pod logs, readiness, resources, and Events.

### 12.6. Step 5 — Save `gateway-and-route.yaml`

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: weight-gateway
  namespace: weight-lab
spec:
  gatewayClassName: your-gateway-class
  listeners:
    - name: http
      protocol: HTTP
      port: 8080
      hostname: weight.example.test
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: weight-route
  namespace: weight-lab
spec:
  parentRefs:
    - name: weight-gateway
      sectionName: http
  hostnames:
    - weight.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: weight-stable
          port: 8080
          weight: 90
        - name: weight-canary
          port: 8080
          weight: 10
~~~

**Before applying, replace `gatewayClassName: your-gateway-class`** with a GatewayClass confirmed by the platform team for the lab. A dummy name may pass YAML syntax while the controller provisions no dataplane.

**`weight.example.test`** is a testing hostname, not public DNS created by Kubernetes. Send a matching **Host header** when testing and make sure requests actually hit the Gateway listener.

Listener **port 8080** is the logical port declared on the Gateway. Depending on LB/proxy implementation, the controller may expose a different external entry port; never assume the Internet can hit port 8080 solely from YAML.

### 12.7. Step 6 — Apply Gateway/HTTPRoute and inspect status

~~~bash
kubectl apply --dry-run=server -f gateway-and-route.yaml
kubectl apply -f gateway-and-route.yaml

kubectl -n weight-lab get gateways,httproutes
kubectl -n weight-lab get gateway weight-gateway -o yaml
kubectl -n weight-lab get httproute weight-route -o yaml
~~~

In status, check:

- Gateway **`Accepted=True`** and **`Programmed=True`** if reported by the controller.
- Listener **`http`** accepted/programmed and permitting HTTPRoute attachment.
- HTTPRoute **`status.parents[].conditions[Accepted]=True`** for this Gateway.
- HTTPRoute **`ResolvedRefs=True`**.
- **`observedGeneration`** matches the new generation after applying.
- **`Gateway.status.addresses`** if present, plus the actual controller-provided entry point.

**Never assume saving an HTTPRoute means the traffic split is live.** If status is missing or `False`, check Gateway controller Events/logs per permissions and platform docs; never swap GatewayClasses blindly without verification.

If the controller does not provision per-namespace Gateways or requires using a shared Gateway, adapt **`parentRefs`** and **`allowedRoutes`** per platform guidance. Never attach lab HTTPRoutes to a production Gateway.

## 13. Testing the 90/10 split with real requests

### 13.1. Identify the actual Gateway access path

Some controllers report IP/hostname in Gateway status:

~~~bash
kubectl -n weight-lab get gateway weight-gateway \
  -o jsonpath='{.status.addresses[*].value}{"\n"}'
~~~

However:

- The value may be a **private IP**, **hostname**, or empty.
- The entry port from the client network may be mapped differently from listener port 8080 depending on infrastructure.
- Firewalls/VPN/LB must allow clients to reach the endpoint.
- Missing status address **does not automatically prove** the HTTPRoute rule is wrong; provisioning may be pending or use a different entry point.
- **`kubectl port-forward`** to a controller-created Service can help debug if the platform specifies that Service, yet tests a different path than real access and is not portable Gateway API behavior.

On private clusters, use the **address and port provided by the platform team**. Never open public security groups just to run a lab.

### 13.2. Send a request with the matching hostname

Assuming the Gateway address is reachable and the entry port is **8080** on the lab network:

~~~bash
GATEWAY_URL="http://REACHABLE_GATEWAY_ADDRESS:8080/"

curl -v --connect-timeout 5 --max-time 10 \
  -H 'Host: weight.example.test' "$GATEWAY_URL"
~~~

**`REACHABLE_GATEWAY_ADDRESS`** is a placeholder to replace with the real IP/hostname. If the platform exposes the listener on a different port, update the URL to that entry port. Never use **`https://`** when the demo Gateway listener only declares HTTP.

If the Host header is wrong, requests miss the HTTPRoute and return 404. Do not conclude canary failed when requests never entered the rule.

### 13.3. Send many independent requests and count response identities

Once a single `curl` succeeds, run:

~~~bash
GATEWAY_URL="http://REACHABLE_GATEWAY_ADDRESS:8080/"

for i in $(seq 1 200); do
  curl -fsS --connect-timeout 5 --max-time 10 \
    -H 'Host: weight.example.test' "$GATEWAY_URL" \
    | grep -o '"track": "[^"]*"' || echo 'REQUEST_FAILED'
done | sort | uniq -c
~~~

Output **may** look like:

~~~text
180 "track": "stable"
 20 "track": "canary"
~~~

These numbers are **illustrative sample figures**, not guaranteed output. Running 200 requests can deviate from exact 90:10 due to sampling variance and implementation behavior. If `REQUEST_FAILED` appears, report the failure count clearly; **never filter out failed requests and claim the ratio is exact**.

For production measurements, rely on Gateway access logs/metrics with request IDs and backend labels rather than manual `curl` loops.

### 13.4. Interpreting results

| Observation | Likely meaning | Next action |
| --- | --- | --- |
| Roughly 90/10 across many requests | Rule/implementation likely working properly | Verify metrics/logs and SLOs |
| 0 canary after 10 requests | Sample too small; could still be random chance | Increase sample size; inspect route status |
| 0 canary after thousands of requests | Suspicious route/match/affinity/backend config | Inspect HTTPRoute status and Gateway logs |
| Canary gets most traffic | Wrong weights, overlapping routes, policy override | Inspect desired-state source and matches |
| Only 404s | Host/path listener mismatch or app returned 404 | Inspect route matches and response origin |
| Receiving 503 | Backend lacks endpoints, refs/policy error | Inspect EndpointSlice and dataplane |
| All requests time out | Gateway IP/port unreachable, LB/firewall | Fix entry point before touching weights |
| Stable healthy, canary 5xx | New version bug or dependency failure | Hold/disable canary; inspect logs/metrics |
| Split looks skewed under sticky sessions | Affinity/cookie/connection pinning | Measure independent requests vs. unique users |

**Note:** When reporting, keep metric names and track labels consistent so canary counts aren't misattributed. Never expose internal release details or sensitive data in production response bodies if against security policy.

## 14. Changing weights and safe rollback

### 14.1. Shift weights based on data

Illustrative progression:

~~~text
Stage 0: stable 100, canary   0
Stage 1: stable  99, canary   1
Stage 2: stable  95, canary   5
Stage 3: stable  90, canary  10
Stage 4: stable  75, canary  25
Stage 5: stable  50, canary  50
Stage 6: stable   0, canary 100
~~~

This is an **illustrative schedule**, not a mandatory sequence. Step sizes and soak times depend on traffic volume, error budgets, capacity, and business risk. For services with sensitive transactions, combine appropriate strategies, feature flags, or cohort gating instead of random HTTP request splitting alone.

Edit only **`weight`** in **`gateway-and-route.yaml`**, keeping `parentRefs`, hostnames, `backendRefs`, and Service ports intact:

~~~yaml
backendRefs:
  - name: weight-stable
    port: 8080
    weight: 95
  - name: weight-canary
    port: 8080
    weight: 5
~~~

After editing:

~~~bash
kubectl diff -f gateway-and-route.yaml
kubectl apply --dry-run=server -f gateway-and-route.yaml
kubectl apply -f gateway-and-route.yaml
kubectl -n weight-lab get httproute weight-route -o yaml
~~~

**`kubectl diff`** exits 1 when expected diffs exist. Check **`observedGeneration`** in status and response metrics after every edit; **apply succeeding** is only the first step.

### 14.2. Roll back traffic to stable

If canary error rate or latency breaches thresholds, a traffic rollback sets:

~~~yaml
backendRefs:
  - name: weight-stable
    port: 8080
    weight: 100
  - name: weight-canary
    port: 8080
    weight: 0
~~~

Apply via your desired-state workflow. Afterward:

1. Confirm the HTTPRoute was reconciled at the new generation.
2. Measure live **request selection**, not just YAML.
3. Check **open connections** and in-flight requests; changing weights does not guarantee severing existing connections immediately.
4. Keep the stable backend healthy and watch SLO recovery.
5. Check data migrations/feature flags because **traffic rollback does not undo data changes**.
6. Investigate root cause and decide whether to roll back image/config separately.

**Rolling back an HTTPRoute is not `kubectl rollout undo` on a Deployment.** The two tools mutate different desired-state objects. To roll back both image and traffic, coordinate both changes and verify compatibility.

### 14.3. Do not delete the canary Service too early

Some controllers require all `backendRefs` to resolve even when `weight=0` to treat the route as valid. Moreover, a rollback window may need canary pods/logs for forensics. **Do not delete the canary Service/Deployment immediately** upon setting `weight: 0` if config/lifecycle dependencies remain.

At the end of the lab you can delete resources **in clean order**; in production, follow cleanup policies, GitOps state, and retention windows.

### 14.4. Scoped lab cleanup

~~~bash
kubectl -n weight-lab delete httproute weight-route --ignore-not-found
kubectl -n weight-lab delete gateway weight-gateway --ignore-not-found
kubectl -n weight-lab delete service weight-stable weight-canary --ignore-not-found
kubectl -n weight-lab delete deployment weight-stable weight-canary --ignore-not-found
~~~

Delete **namespace `weight-lab`** only if you created it yourself and confirmed it holds no one else's resources. If the platform team provided a **shared Gateway**, **never delete that Gateway**. Delete only the lab HTTPRoute/Services/Deployments.

If the controller created auxiliary LoadBalancers/Services/addresses, confirm lifecycle/cleanup per platform docs; never assume deleting YAML instantly tears down every external cloud resource or firewall rule.

## 15. Policy conflicts and implementation scope

In real clusters, a single HTTP request may traverse an edge load balancer, Gateway listener, HTTPRoute, Service, sidecar/mesh, and finally the app. Multiple tiers can configure **timeouts, retries, TLS, affinity, or rate limits**.

### 15.1. No universal override order across all controllers

Suppose:

~~~text
Edge LB: timeout 30 seconds
Gateway policy: timeout 15 seconds
HTTPRoute policy: timeout 10 seconds
Backend app: timeout 20 seconds
Java client: timeout 5 seconds
~~~

Which layer cuts the connection first depends on the exact timeout type, enforcement point, and request state. **Idle timeout, connect timeout, per-request timeout, and retry timeout do not share the same semantics.**

When a controller supports attaching policies to Gateway, Route, Service, or Backend, verify:

- **Which object and namespace** is the policy attached to?
- How do two policies of the same kind resolve conflicts/precedence?
- Are there platform default policies absent from the app's HTTPRoute?
- Do policy status/conditions report Accepted/Programmed or another support state?
- On an invalid policy, does the controller ignore it, fail closed, or reject the route?
- Does ordering of filters, policies, and retries affect backend selection?

**Never assume a single universal precedence hierarchy across all Ingress/Gateway implementations.**

### 15.2. Ingress annotations are not portable

A canary annotation on an Ingress controller may interact with:

- Cookie/source-IP affinity.
- Path/host rewrites.
- Header-based canary rules.
- Rate limiting and auth middlewares.
- TLS redirects.
- Timeouts/retries.

When switching controllers, inventory every annotation, rewrite it using a policy/CRD supported by the new controller, and test behavior on real requests. **Identical feature names do not guarantee identical semantics.**

### 15.3. Hostname/Route ownership on shared Gateways

If multiple namespaces can attach HTTPRoutes to a public Gateway, one team might create a route competing with another team's **`api.example.com`**.

Protect via:

- Listener hostnames, tight **`allowedRoutes`**, and strict namespace policies.
- Role-scoped RBAC for creating/updating Gateways, HTTPRoutes, and policy CRDs.
- Admission/lint checks catching duplicate hostnames, wrong backend ports, and unauthorized cross-namespace references.
- Tightly scoped, audited **`ReferenceGrant`** from backend owners.
- GitOps reviews and approvals for large weight shifts or 100% cutovers.
- Monitoring route conflicts and Gateway listener status.

Permission to set `HTTPRoute` `weight=100` can shift **100% of a rule's traffic** without touching a Deployment image. Route ownership is therefore part of production change control.

## 16. GitOps, release orchestration, and rollbacks

A canary release spans at least two desired-state sets:

1. **Application:** image digest, Deployment, ConfigMap/Secret, Service, Pod readiness.
2. **Routing:** HTTPRoute `backendRefs` weights, matches, references, and related policies.

### 16.1. Progressive delivery workflow

~~~mermaid
flowchart TD
    A["Prepare image/config"] --> B["Deploy canary + Service"]
    B --> C["Readiness, smoke tests, compatibility"]
    C --> D{"Preflight passes?"}
    D -->|No| X["Do not shift traffic"]
    D -->|Yes| E["HTTPRoute 99 stable / 1 canary"]
    E --> F["Measure route selections, backend, and SLOs"]
    F --> G{"Errors, latency, capacity pass?"}
    G -->|No| R["Roll back weight to stable"]
    G -->|Yes| H["Step up 5 / 10 / 25 / 50 incrementally"]
    H --> I["Observe enough samples each step"]
    I --> J{"Still passing?"}
    J -->|No| R
    J -->|Yes| K["Promote 100% upon approval"]
    K --> L["Keep rollback window, then clean up"]
~~~

**The new backend must be ready before receiving traffic.** If a route updates before canary has Ready endpoints, traffic routed to canary can fail.

### 16.2. Tying together image, config, and route revision

~~~text
Git commit / release ID
  -> Stable image digest
  -> Canary image digest
  -> ConfigMap/Secret version
  -> Deployment revision
  -> Services + EndpointSlices
  -> HTTPRoute backendRefs weights
  -> Gateway/policy revision
  -> Test results and metrics
~~~

When rolling back an image, verify database migrations and current configs remain compatible with the old image. **Rolling back traffic alone does not undo DB migrations, side effects, or Secret rotations.**

### 16.3. GitOps drift during manual patches

During an incident, an on-call engineer may patch HTTPRoute back to `stable=100`. If GitOps continuously reconciles `50/50` from Git, the reconciler can revert the emergency rollback seconds later.

Your process needs:

- Updating Git/Helm/Kustomize or the rollout controller as the **single source of truth**.
- An organization-approved emergency pause mechanism for reconciliation, if truly needed.
- Change auditing and post-reconcile status verification.
- Field ownership coordination / Server-Side Apply when multiple controllers touch a route.

**Never let two controllers mutate the same `HTTPRoute.backendRefs` weights without explicit field ownership.**

### 16.4. Should you automate it?

Progressive-delivery tooling can step weights based on metrics, yet integrations across Gateway API, Ingress, Service mesh, and CRD support vary by tool and version.

An automated rollout controller needs:

- Accurate metrics providers and sufficient sample sizes.
- Clear SLO/abort thresholds and observation windows.
- Automatic pause/rollback when metrics go missing.
- Capacity/readiness preflight checks.
- Narrow route permissions and auditing.
- Conflict prevention with GitOps.
- A fallback runbook if the rollout controller itself fails.

Automatically raising weights using unreliable metrics can amplify outages faster than supervised steps.

## 17. Scenario: split ratio is accurate yet canary still fails

Suppose Gateway metrics report:

~~~text
Route selection: stable 90.2%, canary 9.8%
Canary error rate: 15%
Stable error rate: 0.2%
~~~

A split near 90/10 **does not prove the canary succeeded**. Isolate:

- **Buggy new image:** HTTP 5xx, exceptions, runtime incompatibility.
- **Bad config:** missing Secret/ConfigMap, wrong dependency URL.
- **Insufficient capacity:** canary has only one Pod, CPU throttling, or OOM.
- **Dependency failures:** DB/cache/broker latency and quotas.
- **Routing errors:** Service selector, `backendRef` port, route match.
- **Different policies:** timeouts, retries, sticky affinity, source IP.
- **Business retries:** duplicate transactions lacking idempotency keys.

Upon breaching abort thresholds, roll back weight cleanly, confirm metrics recover, then investigate—**never increase canary weight to gather more data while error rates threaten SLOs**.

## 18. Common failure troubleshooting table

| Symptom | Potential cause | How to inspect |
| --- | --- | --- |
| HTTPRoute applies cleanly yet zero traffic flows | Controller/Gateway not Programmed or route not Accepted | GatewayClass, Gateway/HTTPRoute status |
| Missing Gateway address | LB/controller unprovisioned, private policy | Gateway status and platform docs |
| `Accepted=False` | Listener `allowedRoutes`/hostname/`parentRef` mismatch | `parentRefs`, `sectionName`, `allowedRoutes` |
| `ResolvedRefs=False` | Wrong Service/port, missing ReferenceGrant | `backendRefs`, namespaces, Service ports |
| Stable gets 100%, canary 0% | Weight 0, another rule matched first, canary unmatched | HTTPRoute, host/path, logs |
| Canary gets more than its weight | Small sample, sticky sessions, retries, upstream proxy | Request IDs, Gateway-layer metrics |
| HTTP 404 from Gateway | Host/path mismatch or unattached listener | Host header, Gateway listener, route rules |
| HTTP 503 on canary branch | No Ready endpoints or backend unavailable | EndpointSlice, Pod readiness, Gateway logs |
| Canary Pod overloaded | Weight raised without scaling replicas/capacity | HPA, CPU/memory, requests |
| Backend requests don't match 90/10 | Retries/affinity/connection reuse or wrong denominator | Route decisions vs. attempts/responses |
| Ingress canary annotation has no effect | Wrong IngressClass/controller/version | Controller logs and docs |
| Cross-namespace backend fails to route | Missing ReferenceGrant | ReferenceGrant in backend's namespace |
| Client HTTPS works yet backend lacks TLS | TLS terminates only at Gateway | Upstream/backend TLS policy |
| Rollout stuck scaling canary | Node resource requests, affinity/taints/quotas | Pod Events, Node Allocatable |
| Manual rollback patch gets reverted | GitOps/controller reconciles old spec | Git revision and reconcile status |
| Old connections still hit canary after rollback | Keep-alive/HTTP2, in-flight requests | Proxy connection lifecycle |
| Two HTTPRoutes share same host/path | Rule conflict/precedence, not splitting | Routes on the same listener |
| Controller swapped, policies changed | Non-portable extensions | Version, conformance, migration tests |
| Requests succeed yet wrong user cohort | Weighted requests differ from unique users | Sticky policies, identity/feature flags |
| Server dry-run succeeds yet route doesn't serve | Dry-run does not provision dataplane | `Programmed`/`Accepted`, live requests |

### 18.1. Quick inspection commands

~~~bash
kubectl config current-context
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl -n production get gateways,httproutes
kubectl -n production get gateway checkout-gateway -o yaml
kubectl -n production get httproute checkout-route -o yaml

kubectl -n production get deployments,services -o wide
kubectl -n production get endpointslices \
  -l 'kubernetes.io/service-name=checkout-canary' -o yaml

kubectl -n production get pods \
  -l 'app.kubernetes.io/name=checkout-canary' -o wide
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Replace object names and namespaces with real values. If the cluster supports only the Ingress API, Gateway API commands won't work until authorized CRDs/controllers are installed.

### 18.2. Layered diagnosis

~~~mermaid
flowchart TD
    A["Are Gateway API CRDs/controller present?"] --> B{"Is Gateway Programmed?"}
    B -->|No| X["Controller, listener, LB"]
    B -->|Yes| C{"HTTPRoute Accepted + ResolvedRefs?"}
    C -->|No| Y["parentRefs, hostname, backendRef, ReferenceGrant"]
    C -->|Yes| D{"Do stable/canary Services have Ready endpoints?"}
    D -->|No| Z["Labels, Pod readiness, EndpointSlice"]
    D -->|Yes| E{"Do requests reach Gateway with right Host/path?"}
    E -->|No| F["DNS, entry point, firewall, LB"]
    E -->|Yes| G{"Is measured split reasonable?"}
    G -->|No| H["Weights, precedence, affinity, retries, small sample"]
    G -->|Yes| I["SLOs, capacity, business outcomes"]
~~~

**Never alter weights to cover up TLS, DNS, NodePort, Pod readiness, or Gateway controller failures.**

## 19. Limitations of request-based distribution

### 19.1. Percent of requests differs from percent of users

A single user can generate hundreds of requests. If non-sticky request splitting switches backends between calls, that user bounces back and forth between stable and canary. Differences in cookies/sessions, response formats, or DB schemas can break their experience.

To **cohort unique users**, use identity-based assignment, consistent hashing/cookies, or feature flags with proper privacy validation. A 10% request weight **does not automatically select 10% of users**.

### 19.2. Percent of requests differs from percent of work

One checkout request may burn 500ms of CPU while `/healthz` takes 1ms. Two versions receiving 50% of requests each do not automatically split CPU, database connections, or cost evenly. Classify API operations, payload sizes, concurrency, and cache hit rates.

### 19.3. Static weights do not react to failures automatically

If canary OOMs continuously, the Service may drop to zero Ready endpoints while the HTTPRoute keeps **`weight: 10`**. **Static weights are not automatic circuit breakers.** Automatically reducing weight on SLO breaches requires a controller/policy supporting metrics, rollbacks, and verified scope.

## 20. Weighted traffic release checklist

### API, status, and entry point

- [ ] Compatible Gateway API CRDs/versions and controller installed?
- [ ] GatewayClass confirmed by platform team, not guessed?
- [ ] Gateway Accepted/Programmed, listener has right hostname/protocol/port?
- [ ] HTTPRoute Accepted/ResolvedRefs at latest `observedGeneration`?
- [ ] `parentRefs`, `sectionName`, `allowedRoutes`, hostnames/path matches accurate?
- [ ] No competing HTTPRoutes/Ingresses claiming the same host/path unintentionally?
- [ ] `BackendRef` Service name/namespace/port valid, with ReferenceGrant if cross-namespace?
- [ ] Gateway address reachable from permitted clients; DNS/Host/firewalls right?
- [ ] Features/policies verified against current controller conformance?

### Backend readiness, capacity, and compatibility

- [ ] Stable and canary Services have isolated selectors and Ready EndpointSlices?
- [ ] Canary Deployment has adequate replicas, requests/limits, and readiness probes?
- [ ] HPA/node autoscaler has headroom for the **next weight step**, not just the current one?
- [ ] Image digests, ConfigMaps/Secrets, and schemas compatible while old and new coexist?
- [ ] API contracts, database migrations, and retry idempotency verified?
- [ ] TLS, auth, mTLS, NetworkPolicy/CNI, egress policies, and backend identities verified?
- [ ] Rollback path ready if a new canary dependency breaks compatibility?

### Weights, observability, and policies

- [ ] Weights reflect right relative proportions, with at least one valid backend carrying positive weight?
- [ ] Distinguished splitting HTTP requests from Pods, TCP connections, and unique users?
- [ ] Metric denominator counts only **requests matching the observed rule**?
- [ ] Request IDs/headers/metrics separate stable and canary without leaking secrets?
- [ ] Checked whether retries, timeouts, sticky sessions, caching, or mirroring skew ratios?
- [ ] Controller-dependent policies verified by version and conflict resolution?
- [ ] SLOs/error budgets, abort thresholds, and large-enough observation windows defined?
- [ ] Canary metrics cover p95/p99 latency, error rate, saturation, and business success?

### Release and rollback

- [ ] New backend deployed and ready before shifting traffic to it?
- [ ] Staged canary steps (1%/5%/10%) sized to risk?
- [ ] Approvals required before large weight jumps or 100% cutover?
- [ ] Procedure ready to roll back HTTPRoute weights to stable and verify controller reconciliation?
- [ ] Separate plan ready to roll back images/configs/data when needed?
- [ ] GitOps/rollout controller shares one clear desired-state source without overwriting emergency patches?
- [ ] Long-lived connections, in-flight requests, and graceful drain evaluated?
- [ ] Write permissions for HTTPRoute, Gateway, ReferenceGrant, and policy CRDs restricted?
- [ ] Runbook ready if the Gateway controller/LB loses ability to update routes?
- [ ] Cleanup plan for canary resources and post-success rollback window defined?

## 21. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Deployment with 9 stable Pods and 1 canary Pod = 90/10 traffic" | Replica ratio does not control HTTPRoute weighting |
| "Weights must always sum to 100" | Weights are relative ratios; 9:1 equals 90:10 |
| "Omitting weight gives 100 to the first backend" | Omitted HTTPRoute weight normally defaults to 1 |
| "Running 10 requests always hits canary once" | Sampling variance and implementation algorithms make no such guarantee |
| "10% traffic means 10% of users" | Weighted requests differ from identity cohorts |
| "Two HTTPRoutes on the same hostname/path split 90/10 automatically" | That causes route conflict/precedence, not weighted `backendRefs` |
| "Standard Ingress supports a portable `canary-weight` field" | Ingress weighting is typically controller-specific |
| "Nginx canary annotations work on Traefik/HAProxy" | Requires exact controller config and version support |
| "Applying HTTPRoute cleanly means it is serving" | Needs Gateway/Route status, ready endpoints, and live requests |
| "Gateway API is preinstalled on every cluster" | Requires CRDs and an active Gateway controller |
| "Canary Service existing means Pods are Ready" | Must verify Pod readiness and EndpointSlices |
| "Client → Gateway HTTPS means end-to-end TLS" | Gateway → backend TLS needs separate policy/upstream config |
| "Weight drops automatically when canary errors" | Requires a supporting health/outlier/rollback controller |
| "Retries never skew observed ratios" | Backend attempts and route decisions can diverge |
| "Sticky sessions guarantee 90/10 unique users" | Depends on hashing/cookies and per-session volume |
| "Weight=10 caps rate at 10 req/s" | Weight is a split ratio, not a rate limit |
| "Request mirroring lets 10% of users use canary live" | Mirroring copies traffic without serving canary responses |
| "`AllowedRoutes` and `ReferenceGrant` are identical" | One restricts Route attachment; the other authorizes cross-ns refs |
| "Canary gets 0 hits, so raise weight to 100 to test" | Check Host/path, `Accepted`, `ResolvedRefs`, and endpoints first |
| "Rolling back the route reverts DB migrations" | Route, image, config, and data change independently |
| "A manual emergency rollback patch is enough with GitOps running" | Reconciler may revert the patch immediately |
| "Every controller implements retry/TLS/affinity policies identically" | Check conformance, CRDs, and implementation docs |
| "HTTPRoute backends point directly to Deployments" | HTTPRoute `backendRefs` normally target Services by port |
| "Weighted routing balances Pods evenly across both Services" | Each Service balances its own backend branch endpoints |
| "Every request with the right Host header hits this route" | Listener, `parentRefs`, and precedence across other routes still apply |
| "Gateway Programmed guarantees public Internet access" | Routing, LB, firewalls, DNS, and network policies must still allow it |

## 22. Self-check questions

1. Why aren't **Deployment replica counts** enough to govern HTTP traffic proportions?
2. Describe the roles across **GatewayClass → Gateway → HTTPRoute → Service → Pod**.
3. With `backendRefs` weights **9** and **1**, what is the target canary share?
4. With weights **3** and **1**, what are the stable/canary shares?
5. Why don't weights have to sum to 100?
6. If two `backendRefs` omit `weight`, what default value applies?
7. What does weight `0` mean? Why shouldn't all weights be set to `0`?
8. Why can't you demand exactly 1 canary hit in every 10 requests?
9. How do 9 stable Pods and 1 canary Pod under a 50/50 route affect load on the canary Pod?
10. Why does weighted backend selection apply only to requests **matching the rule**?
11. Do two HTTPRoutes sharing a hostname/path automatically split traffic?
12. How do standard Ingress API and Gateway API HTTPRoute differ regarding weight fields?
13. Why is **`nginx.ingress.kubernetes.io/canary-weight`** not portable?
14. Which conditions on Gateway/HTTPRoute confirm attachment and reference resolution?
15. How do **`allowedRoutes`** and **`ReferenceGrant`** govern two distinct permission boundaries?
16. When a canary Service has a valid `backendRef` yet **0 Ready endpoints**, what should you investigate?
17. Why can retries make backend attempt ratios differ from 90/10 route selections?
18. How do sticky cookies and HTTP/2 connection reuse affect ratio measurements?
19. If you want 10% of **users** on the new version, why is `weight=10` insufficient?
20. Does a TLS listener on a Gateway automatically encrypt Gateway → backend?
21. When canary error rates climb, what must be verified during a weight rollback beyond YAML?
22. Why doesn't lowering canary weight revert ConfigMap or DB migration changes?
23. When GitOps manages an HTTPRoute, what risk comes from patching manually?
24. In the lab, why must two Services select **`track: stable`** and **`track: canary`** separately?
25. Why must you send **`Host: weight.example.test`** when probing the Gateway listener?
26. If no GatewayClass exists, what must happen before applying a Gateway?
27. HTTPRoute is `Accepted=True`, yet clients fail to reach the Gateway—which layers must be inspected?
28. Why might 10% Gateway route selections yield only 5% final canary responses?
29. When raising weight from 10 to 50 with a single canary Pod, which capacity metrics must be checked?
30. Why does traffic mirroring not mean canary serves live responses?
31. When switching controllers, which policies must be re-tested instead of merely copying YAML?
32. What versions/configs/metrics should a complete canary system record for reliable rollbacks?

**Key takeaway:** **Weighted traffic splitting is a routing decision in the HTTP dataplane, not Pod replica ratios.** Gateway API **`HTTPRoute.backendRefs[].weight`** expresses relative weights across backend Services within a **matched rule**. **Standard Ingress lacks a portable multi-backend weight field**; canary features and policies like retries, timeouts, affinity, rate limits, health checks, and backend TLS depend on **controller/implementation and version**. Safe releases require **verifying Gateway/Route status, EndpointSlice readiness, defining the exact metric denominator, tracking SLOs/capacity, and maintaining desired-state rollbacks across routes, images, configs, and data**.
