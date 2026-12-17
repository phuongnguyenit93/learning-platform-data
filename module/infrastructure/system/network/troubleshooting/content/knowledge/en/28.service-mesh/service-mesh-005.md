# Checking Authorization Policies, Routing, and Endpoint Discovery

An application `checkout` in Kubernetes calls `http://payments.payments.svc.cluster.local:8080/charge`. DNS resolves to the right ClusterIP, `kubectl get pod` reports `Running`/`Ready`, and the application can open TCP connections to other services. Yet this request returns **HTTP 403** in one environment and **503 no healthy upstream** in another; sometimes calling the Pod IP directly succeeds. Broadening Kubernetes NetworkPolicies or restarting all proxies by guesswork may mask symptoms without fixing the cause: a **service mesh** also enforces workload-identity authorization policies, routes by hostname/header/subset, and relies on dynamic endpoint tables pushed by the control plane to the data plane.

This lesson belongs to the **Service mesh** chapter of module `NETWORK_TROUBLESHOOTING`. Its scope is **evidence-based diagnosis** spanning DNS, IP/Service, TCP, TLS/mTLS, L7 routing, and HTTP; never modify production configuration before isolating the fault point. Concrete examples primarily use **Istio and Envoy** because they expose clear observational commands; **Linkerd, Consul, and other meshes do not necessarily share the same resources, error codes, or inspection mechanisms**. Across Istio ambient, sidecar, and gateway deployments, policy enforcement points also differ—always record the **mesh mode, version, namespace, cluster, and actual proxy**.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish the **control plane** distributing config from the **data plane** processing packets/requests, stating exact differences among sidecars, gateways, and ambient mode.
- Classify three cause groups: **authorization** (AuthorizationPolicy/RBAC, JWT/mTLS identity), **routing** (VirtualService, Gateway/HTTPRoute, DestinationRule, subsets), and **endpoint discovery** (Kubernetes Service/EndpointSlice, EDS/xDS, ServiceEntry).
- Explain why **HTTP 403**, **404/no route**, **503/no healthy upstream**, **502/503 upstream connection failure**, **504 timeout**, **TLS handshake error**, and **TCP timeout** cannot be lumped together as "network broken".
- Read **effective policies**, source/destination workload labels, SPIFFE principals, route matches/weights, and clusters/endpoints on the **exact proxy**.
- Use read-only `kubectl`, `istioctl proxy-status`, `istioctl proxy-config`, `istioctl analyze`, and logs/metrics to distinguish **stored API objects** from **actual config received by the proxy**.
- Identify how **NetworkPolicy/Kubernetes DNS/Service/NAT**, mTLS, ingress/egress gateways, and external dependencies interact with the mesh without conflating them.
- Design tests with **identical source, URL, method, headers, authority/SNI, destination, and time**, including positive/negative tests and request-ID-backed evidence.
- Write a root-cause assessment and propose **least-privilege, narrowly scoped, approved, rollback-ready** fixes without disabling security to "test".

## 2. Which Layers Does a Request Traverse?

~~~mermaid
flowchart LR
  APP["Source app<br/>checkout"] --> OUT["Outbound proxy/mesh<br/>source workload"]
  OUT --> ROUTE["Route / cluster selection<br/>service or subset"]
  ROUTE --> EP["Backend endpoint discovery<br/>EDS, EndpointSlice"]
  EP --> IN["Inbound proxy/mesh<br/>destination workload"]
  IN --> PAY["Destination app<br/>payments"]
  CP["Control plane<br/>policy, xDS, identity"] -. "config distribution" .-> OUT
  CP -. "config distribution" .-> IN
  K8S["Kubernetes API<br/>Service/EndpointSlice/Pods"] -. "discovery data" .-> CP
~~~

The diagram above is a **logical model**. In a **sidecar mesh**, source and destination may each have their own Envoy in the Pod. In **Istio ambient**, Layer 4 traffic may pass through **ztunnel** and L7 processing only happens at a **waypoint proxy when the workload/traffic is configured to use one**; never look for `istio-proxy` sidecars in every Pod and conclude "mesh is not running". A request through an **ingress gateway** or **egress gateway** also traverses additional proxies with their own routes and policies.

### 2.1. Three Independent Questions to Check in Order

| Check group | Question | Typical observational data |
| --- | --- | --- |
| **Authorization / authentication** | Is the workload identity accepted? Are JWT/mTLS valid? | AuthorizationPolicy, PeerAuthentication, RequestAuthentication, proxy RBAC logs, SPIFFE principal |
| **Routing** | Which route matches Host/path/header/SNI, and which subset/cluster is chosen? | VirtualService/HTTPRoute, DestinationRule, proxy RDS/CDS, route name/cluster |
| **Endpoint discovery** | Does the target cluster have any healthy backend IP:port? | Service/EndpointSlice, proxy EDS, health/outlier stats, cluster membership |

All three groups can be **right or wrong independently**. A proxy with a matching route and no backends returns an upstream error; a healthy backend can still be denied by authz; a 403 can come from the **application** rather than the mesh.

## 3. Why Doesn't a Service Mesh Replace Kubernetes NetworkPolicy?

Standard Kubernetes NetworkPolicy typically enforces **network-layer allow rules** by Pod/namespace selectors, ingress/egress, and port/protocol, depending on the CNI. A mesh typically handles **workload identity, mTLS, L7 routing, retries, timeouts, authorization, and telemetry**. The same flow may have to pass through **both**.

| Layer | Example | Proper interpretation |
| --- | --- | --- |
| **DNS** | `payments.payments.svc.cluster.local` | Name resolves to VIP/endpoint; does not prove TCP works |
| **Kubernetes NetworkPolicy** | Checkout Egress + Payments Ingress | Packets may be dropped before/outside proxy; NP does not emit HTTP 403 |
| **Kubernetes Service / dataplane** | ClusterIP `10.96.20.40` → Pod IP `10.244.2.30` | Service translation/EndpointSlices can fail |
| **Mesh proxy / identity** | mTLS SPIFFE ID, JWT, RBAC | Proxy can return 403 or reject TLS |
| **Mesh route** | VirtualService routes to `subset: v2` | Host/header/weights may select another destination |
| **Mesh discovery** | EDS for cluster v2 is empty | Proxy can return 503 even while another Pod is Ready |
| **Application** | Payments returns 401/403/500 | HTTP status may not come from the proxy |

**Special pitfall:** A test Pod without an injected sidecar or outside the mesh/waypoint path can bypass L7 policies. If calling Pod IP directly succeeds, that **does not prove** policy/routing on the proxied flow is fine. Conversely, **intentionally bypassing the proxy** can break security controls; run isolated tests only in a lab or under approved policy.

## 4. Control Plane and Data Plane: API Object ≠ Proxy Config

In Istio, the Kubernetes API stores `VirtualService`, `DestinationRule`, `AuthorizationPolicy`, `ServiceEntry`, and `PeerAuthentication`, while proxies receive **configuration compiled and distributed via xDS**. A config can be:

- Accepted in the API yet **unapplied** because selectors, namespace, workload labels, `targetRefs`, or gateway/waypoint scope do not match.
- Subject to analysis errors or policy conflicts, preventing the proxy from receiving the expected route/cluster.
- **Out of sync** after a rollout or control-plane issue; proxy config differs from Git manifests.
- Compiled into multiple listeners/routes/clusters by protocol, authority, port, and namespace; reading the source object alone is insufficient to know which proxy handles the flow.
- Applied to **only specific proxies**, such as an ingress gateway or waypoint, rather than all meshed workloads.

### 4.1. Four xDS Groups Commonly Used When Debugging Envoy

| Name | Function | Symptom if misconfigured/missing |
| --- | --- | --- |
| **LDS — Listener Discovery Service** | Port/transport listeners and filter chains | No matching listener, protocol mismatch |
| **RDS — Route Discovery Service** | Routes based on host/path/headers and route actions | Route mismatch, wrong cluster selected |
| **CDS — Cluster Discovery Service** | Upstream cluster definitions, load balancing/TLS | Route to nonexistent cluster, wrong TLS policy/scope |
| **EDS — Endpoint Discovery Service** | Upstream endpoint sets and health status | Cluster lacks endpoints/healthy backends, 503 |

Envoy also has static/bootstrap config, SDS credentials/secrets, and mesh-specific mechanisms. **Do not treat "xDS SYNCED" as proof that requests are allowed or backends are healthy**: it only reflects sync status reported by the tool/version, not a substitute for testing a live flow.

### 4.2. Evidence Flow from Spec to Request

~~~mermaid
flowchart TB
  SPEC["Kubernetes API<br/>VirtualService / Policy / Service"] --> PILOT["Mesh control plane<br/>xDS compile/distribution"]
  PILOT --> DATA["Proxy receives LDS/RDS/CDS/EDS<br/>per workload"]
  DATA --> REQ["Live request<br/>identity, authority, path, endpoint"]
  REQ --> OBS["Access log/metrics/traces<br/>status, flags, request ID"]
  SPEC -. "does not guarantee immediate equivalence" .-> DATA
~~~

A trustworthy investigation links the **stored object**, **proxy effective config**, **actual response**, and if necessary **CNI/TCP captures**.

## 5. Deployment Modes to Identify First

| Mesh type | Where is traffic handled? | Priority observation tools |
| --- | --- | --- |
| **Istio sidecar** | Envoy `istio-proxy` alongside app in Pod, outbound/inbound interception per design | `kubectl get pod -o yaml`, `istioctl proxy-config` for Pod/proxy |
| **Istio ingress/egress gateway** | Envoy in gateway workload; routes/policies in gateway context | Exact gateway workload and proxy config, Gateway/VirtualService/HTTPRoute |
| **Istio ambient** | ztunnel for L4/mTLS, waypoint for L7 if configured/on path | Pod/namespace enrollment, ztunnel/waypoint scope, logs/telemetry for the exact hop |
| **Linkerd proxy sidecar** | Linkerd proxy beside app Pod, separate control plane/service discovery | Linkerd CLI/metrics/identity/routing; do not treat Istio CRDs as equivalents |
| **Not in mesh** | Normal app/kube network path or separate proxy | CNI/Service/IP routes/app logs; do not blame every fault on the mesh |

**Do not infer "no sidecar = unaffected by mesh"** if the cluster uses ambient mode. Conversely, **do not infer "proxy container exists = every request traverses proxy"**: bypass/excluded ports, network mode, proxy env vars, localhost hops, hostNetwork, or unenrolled workloads can differ.

### 5.1. Read-Only Inventory on the Right Cluster

~~~bash
# Run on an authorized cluster; all commands are read-only.
kubectl config current-context
kubectl get namespaces --show-labels
kubectl get pods -n checkout -o wide --show-labels
kubectl get pods -n payments -o wide --show-labels

# Read containers, annotations, serviceAccount, and labels of specific Pods.
kubectl get pod checkout-api-123 -n checkout -o yaml
kubectl get pod payments-api-456 -n payments -o yaml

# Inspect mesh components only in the exact identified namespace.
kubectl get pods -n istio-system -o wide
~~~

Pod names are **illustrative** and must be replaced from `kubectl get pods`. `istio-system` is a common namespace yet **not mandatory**; ambient ztunnel/waypoints may also live elsewhere. Do not guess mesh mode from a single label like `istio-injection=enabled` without verifying how the live Pod is injected/enrolled.

## 6. Profiling the Flow Before Analyzing the Mesh

A request profile needs at minimum these attributes:

~~~text
Cluster/context: production-eu (example)
Time: 2026-12-08T10:00:00Z, known log source offset
Source: namespace=checkout, Pod=checkout-api-123, serviceAccount=checkout-sa
Destination: payments.payments.svc.cluster.local
Protocol: HTTP/1.1 over TCP, port 8080
HTTP: POST /charge, authority=payments.payments.svc.cluster.local:8080
Request ID: req-7b3c (illustrative)
Source Pod IP: 10.244.1.20
Destination Service VIP: 10.96.20.40
Candidate backend Pod IP: 10.244.2.30:8080
Mesh mode: Istio sidecar on both Pods (confirmed)
Source TLS policy/identity: mesh mTLS per current configuration
Expected: business HTTP 200/201, p95 latency within SLO
Observed: 403 or 503 by request and timestamp
~~~

Record **method, authority/Host, path, relevant headers, and SNI** because mesh routes/policies can depend on them. Avoid recording **Authorization bearer tokens, cookies, PII, mTLS private keys, or full request bodies** in public tickets. Use request IDs instead of personal data when correlating logs.

### 6.1. Distinguishing Test Paths

- `curl` from a **laptop** to a gateway does not share the `checkout` Pod's identity.
- `kubectl exec` into the **actual source Pod** may traverse its sidecar, yet proxy env vars, port exclusions, and user/process context must be checked.
- `curl` from inside the **sidecar container** differs from requests from the app container if bootstrap/localhost/destination/context differ.
- An HTTP call from the ingress gateway to payments is the **gateway → backend hop**, distinct from end-user → ingress gateway.
- A direct Pod IP request may not match HTTP authority routes or Service resolution like an FQDN request.

## 7. Checking Authorization Policies: Evaluation Order

With **Istio AuthorizationPolicy** (not Kubernetes NetworkPolicy), a workload may have policies scoped by namespace/workload/gateway/waypoint depending on mesh mode and version. Typical actions are **CUSTOM, DENY, ALLOW, AUDIT**. When multiple actions apply, Istio's standard evaluation order is:

1. **CUSTOM**: external authorization via an extension provider if configured; if denied here, the request stops.
2. **DENY**: if any DENY rule matches, the request is denied.
3. **ALLOW**: if **applicable ALLOW policies exist**, the request must match at least one allow rule; if no ALLOW policy applies, this step normally defaults to allow.
4. **AUDIT**: records/audits per configuration, without denying on its own.

**These semantics are Istio-specific; do not copy them as rules for Linkerd or Kubernetes NetworkPolicy.** Never infer order from YAML filenames or creation times. An ALLOW policy **cannot override a matching DENY**, unlike the additive allow semantics of standard Kubernetes NetworkPolicy.

### 7.1. Decision Model

~~~mermaid
flowchart TD
  REQ["Request reaches proxy/workload"] --> CUST{"CUSTOM policy applies<br/>and provider allows?"}
  CUST -->|"No / explicit deny"| BLOCK["Denied by mesh authz"]
  CUST -->|"Yes / not applicable"| DENY{"Any DENY rule matches?"}
  DENY -->|"Yes"| BLOCK
  DENY -->|"No"| ALLOW{"Applicable ALLOW policies exist?"}
  ALLOW -->|"No"| PASS["Passes AuthorizationPolicy layer"]
  ALLOW -->|"Yes"| MATCH{"At least one ALLOW rule matches?"}
  MATCH -->|"Yes"| PASS
  MATCH -->|"No"| BLOCK
  PASS --> AUDIT["AUDIT/log and continue to routing/upstream"]
~~~

This diagram omits details such as authorization providers, targetRefs, gateway route authorization, and out-of-mesh network policies; it simply clarifies why a seemingly valid ALLOW policy can still leave requests blocked.

## 8. Reading a Conditional Istio AuthorizationPolicy

~~~yaml
# Illustrates Istio API; do not deploy directly to production.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: payments-allow-checkout
  namespace: payments
spec:
  selector:
    matchLabels:
      app: payments
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/checkout/sa/checkout-sa
      to:
        - operation:
            methods: ["POST"]
            paths: ["/charge"]
            ports: ["8080"]
~~~

**Meaning in this hypothetical context:** selects `app=payments` workloads in namespace `payments` and allows `POST` to `/charge` on port `8080` from workloads with **mTLS principal** `cluster.local/ns/checkout/sa/checkout-sa`. The principal is only valid if **mesh mTLS identity** is passed/evaluated appropriately; the trust domain may **differ from `cluster.local`** in real clusters. A client with network reachability yet **without that exact principal** will not match this rule when ALLOW isolation is active.

**Do not over-interpret:**

- `methods` and `paths` are **HTTP attributes**; for raw TCP/TLS passthrough traffic where the proxy does not parse HTTP, they may not exist. A policy with only HTTP conditions may not behave as expected on a raw TCP port.
- `ports` uses the **destination port seen by the proxy**; in a service mesh, ports before/after Service translation or sidecar listeners can vary by dataplane.
- HTTP path matching behavior depends on version/normalization; test exact `/charge`, prefixes, slashes/case, and encoded paths.
- The policy selects backends with `app=payments`. If a rollout changes labels to `app.kubernetes.io/name=payments`, the policy may stop selecting new workloads.
- `source.principals` differs from `requestPrincipals`: one is mTLS workload identity, the other is typically identity from a verified JWT.

### 8.1. Read All Applicable Policies

~~~bash
# Resource names depend on CRD/version; read commands on an Istio cluster.
kubectl get authorizationpolicies.security.istio.io -A
kubectl get authorizationpolicy -n payments -o yaml
kubectl get authorizationpolicy -n istio-system -o yaml

# If RequestAuthentication/PeerAuthentication exist:
kubectl get requestauthentication -A
kubectl get peerauthentication -A
~~~

Having no resources in the application namespace **does not prove no policy applies**: root/global namespaces, targetRefs to Services/Gateways/waypoints, mesh extensions, or control-plane configs can all apply. In Istio ambient, whether authorization enforces at **ztunnel (L4)** or **waypoint (L7)** and how selectors/targetRefs work depend on version; **verify the enforcement point and effective policy**.

### 8.2. A Rule with Empty Conditions Can Be Extremely Broad

~~~yaml
# Dangerous example if used outside a lab:
spec:
  selector:
    matchLabels:
      app: payments
  action: ALLOW
  rules:
    - {}
~~~

In an ALLOW policy, an empty rule can allow **all requests matching the workload scope** per authorization semantics. Conversely:

~~~yaml
# Illustrative default-deny for workload scope; do not deploy automatically:
spec:
  selector:
    matchLabels:
      app: payments
  action: ALLOW
  rules: []
~~~

An ALLOW policy with **zero rules** can act as **deny-all for the selected workload** in the applied Istio scope, because an ALLOW policy exists yet no request matches an allow rule. However, version/mode/target selection can affect behavior, so inspect the effective policy and proxy verdict rather than trusting policy names like "allow-all"/"deny-all".

## 9. mTLS and JWT: Two Different Identity Sources

### 9.1. PeerAuthentication Controls TLS Connections Between Workloads

In Istio, `PeerAuthentication` defines **inbound mTLS** mode within its applied scope, such as `STRICT`, `PERMISSIVE`, and `DISABLE` depending on feature/version/mode. A policy like:

~~~yaml
# Istio sidecar mode example; check version/mesh mode before using.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: payments-strict
  namespace: payments
spec:
  selector:
    matchLabels:
      app: payments
  mtls:
    mode: STRICT
~~~

`STRICT` normally requires inbound connections to use compatible mTLS. If the source client **is not in the mesh or does not send mTLS**, the connection can fail right at the **TLS/transport handshake**, not necessarily returning HTTP 403. `PERMISSIVE` usually accepts both plaintext and mTLS in sidecar mode where supported; **do not downgrade to PERMISSIVE** just to test without verifying security posture.

With **ambient**, mTLS policies and PeerAuthentication configuration/limits differ; never copy a sidecar example assuming identical behavior across modes. Read the **security posture of your active mesh mode**.

### 9.2. DestinationRule and Client-Side TLS Mode

`DestinationRule` can specify `trafficPolicy.tls.mode` or subset/port policies, such as `ISTIO_MUTUAL` in a sidecar mesh. If the server requires mTLS while the client proxy sends plaintext or uses the wrong trust domain/SNI/certificate, requests can fail with **upstream TLS connection** errors. Conversely, if auto-mTLS already works, an arbitrary DestinationRule forcing an incompatible TLS mode can break connections.

**Do not use "TLS handshake failed" to conclude AuthorizationPolicy DENY.** Distinguish **failing to establish a secure channel** from **entering the HTTP proxy and being denied by RBAC/authorization**.

### 9.3. RequestAuthentication/JWT and AuthorizationPolicy

`RequestAuthentication` configures JWT validation (issuer, JWKS, audiences depending on setup). **Having RequestAuthentication alone does not require every request to carry a JWT**: in common configs, it validates tokens when present; to **require** a JWT, you normally pair it with an AuthorizationPolicy matching `requestPrincipals` or specific claims.

| Identity | Source | Pitfall |
| --- | --- | --- |
| `source.principal` / `principals` | Workload principal from mTLS | Not an end-user username or email |
| `requestPrincipal` / `requestPrincipals` | Verified JWT issuer/subject | Missing JWT, wrong issuer/JWKS/clock, gateway handles token differently |
| `source.namespace` | Source workload namespace per mesh identity | May differ from the interactive user's context |
| `source.ip` / remote IP | Client address seen at the proxy | Can change via SNAT/ingress/egress gateway |
| `operation.host/path/method/port` | HTTP request metadata/L4 port | Not always present in TCP passthrough or rewritten HTTP routes |

A request coming through an ingress gateway may be seen by backend policy as the **gateway service account principal**, not the end user's principal; if the system relies on JWTs, check token propagation and trust boundaries rather than treating proxy headers as unforgeable identity sources.

## 10. HTTP Routing in Mesh: Hostname, Path, Headers, Subsets

A request that passes network reachability and authorization **can still be routed to the wrong place**. In Istio, `VirtualService` can match **hosts, gateways, URL URI/path, method, headers, query parameters, and scheme** per config, selecting destinations by weight/subset. `DestinationRule` typically defines **subsets** via workload labels plus traffic policies like TLS/load balancing/outlier detection.

~~~mermaid
flowchart LR
  HTTP["Request<br/>Host=payments.payments.svc.cluster.local<br/>path=/charge, header x-canary=true"] --> MATCH{"Route match?"}
  MATCH -->|"Canary rule"| V2["Cluster payments subset=v2"]
  MATCH -->|"Default rule"| V1["Cluster payments subset=v1"]
  MATCH -->|"No route"| NR["No route / error per proxy protocol"]
  V2 --> EP2["Endpoints Pod label version=v2"]
  V1 --> EP1["Endpoints Pod label version=v1"]
~~~

**Frequently missed cause:** A `match.headers` rule requires a specific header; `curl` without that header reaches v1, whereas the real app hits v2. If v2 has no healthy endpoints, only requests carrying the canary header see 503. Tests must preserve **Host/authority, method, URI, headers, SNI, and source identity**.

### 10.1. Conditional VirtualService Routing

~~~yaml
# Example Istio VirtualService, structural illustration only.
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: payments-routing
  namespace: payments
spec:
  hosts:
    - payments.payments.svc.cluster.local
  http:
    - match:
        - headers:
            x-canary:
              exact: "true"
      route:
        - destination:
            host: payments.payments.svc.cluster.local
            subset: v2
            port:
              number: 8080
    - route:
        - destination:
            host: payments.payments.svc.cluster.local
            subset: v1
            port:
              number: 8080
~~~

**Key reading points:**

- **Host** must match the request authority or effective host configuration in the proxy context; on an ingress gateway, `hosts` and `gateways`/listener bindings can differ from internal mesh routing.
- **Order** of HTTP route rules usually matters: the `x-canary=true` rule is evaluated before the unmatched default rule. Putting a catch-all before a conditional route prevents the conditional route from matching.
- `subset: v2` must be defined in a **DestinationRule for the exact host** and have Pods matching that subset's labels; a `subset` does not create Pods.
- Destination `port.number` is the service destination port per Istio config; verify it against Kubernetes Service `port`/`targetPort` and the actual proxy cluster rather than guessing from backend containerPort.
- Route actions can also include `retries`, `timeout`, `fault`, `mirror`, `rewrite`, `redirect`, and headers; these can add latency or return statuses different from a simple flow.

### 10.2. DestinationRule Defining Subsets

~~~yaml
# Example Istio DestinationRule; do not apply to production.
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: payments-destinations
  namespace: payments
spec:
  host: payments.payments.svc.cluster.local
  subsets:
    - name: v1
      labels:
        version: v1
    - name: v2
      labels:
        version: v2
~~~

If workload Pod labels are `app=payments, release=canary` instead of `version=v2`, subset v2 can have **zero endpoints** even when Service endpoints include many Ready Pods. In that case, **route matching succeeds** yet the **subset's upstream cluster is empty**. Check labels on the endpoint Pods themselves, not only Deployment selectors or replica counts.

### 10.3. Weighted Routing Requires Checking Live Traffic, Not One Request

A route rule `v1 weight=90`, `v2 weight=10` expresses **configured distribution**. Due to connection pooling, load balancing, sampling, retries, session affinity, endpoint counts, and sample size, **10 requests will not necessarily send exactly one to v2**. To confirm canary routing works, collect enough samples with request IDs, upstream clusters/endpoints, and an observation window; do not conclude weights are broken from one isolated 503.

## 11. Istio DestinationRule: Beyond Subsets, Upstream Connection Policy

`DestinationRule.spec.trafficPolicy` can define:

| Config group | Function | Symptom when misconfigured |
| --- | --- | --- |
| **loadBalancer** | Endpoint selection inside cluster | Skewed traffic, one bad endpoint hit repeatedly |
| **connectionPool** | TCP/HTTP connection/request limits | Pending/rejected/overflow or rising latency under load |
| **outlierDetection** | Eject endpoints on errors | Cluster has Ready Pods yet proxy treats endpoint as unhealthy/ejected |
| **tls** | TLS/mTLS from proxy to upstream | Handshake fails, cert/SNI mismatch, UF/503 |
| **portLevelSettings** | Different policy per destination port | One port works, another fails |
| **subsets** | Filter backend Pods by labels | Empty subset despite Service endpoints |

**Do not assume "cluster has endpoints yet Envoy reports no healthy upstream is a bug"**: endpoints may be outlier-ejected, have different health/priority states, hit circuit breakers, or await xDS sync. Inspect **actual endpoint health/cluster stats**.

### 11.1. Separating Three Frequently Confused Cases

~~~text
Case A:
  RDS selects no route for Host/path
  → No route / route mismatch (NR or status per context)

Case B:
  Route selects cluster payments|v2
  CDS has cluster, yet EDS has no endpoints / none healthy
  → No healthy upstream (usually 503/UH)

Case C:
  Route selects cluster, healthy endpoints exist, yet TCP/mTLS to endpoint fails
  → Upstream connect failure (usually 503/UF or matching details)
~~~

Response codes/flags are **common Envoy conventions** that depend on proxy version, protocol, error mapping config, gateway, and application; **always verify specific `response_code_details`, `response_flags`, and access logs**.

## 12. Gateway API, Ingress/Egress Gateways, and Route Scope

Many modern meshes use **Kubernetes Gateway API** alongside or instead of Istio VirtualService. For example:

- `Gateway` defines listeners/hostnames/ports and how connections are accepted.
- `HTTPRoute` attaches to a Gateway via `parentRefs`, matches hostname/path/headers, and selects `backendRefs`.
- `ReferenceGrant` may be required when a route references a backend in another namespace per Gateway API rules.
- **Status conditions** (such as `Accepted`, `ResolvedRefs`, `Programmed` on relevant resources) distinguish created manifests from routes accepted/programmed by the controller.

**Do not mix up meanings:** Istio `networking.istio.io/Gateway` and Kubernetes Gateway API `gateway.networking.k8s.io/Gateway` are **two different resource types**, despite both being named "Gateway". Check the exact `apiVersion/kind`.

### 12.1. Read-Only Commands for Gateway API

~~~bash
# Run only if the cluster has Gateway API CRDs installed and you have permission.
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl get gateways.gateway.networking.k8s.io -A
kubectl get httproutes.gateway.networking.k8s.io -A
kubectl get referencegrants.gateway.networking.k8s.io -A

# Inspect exact route and status, not just the AGE column of kubectl get.
kubectl get httproute payments -n payments -o yaml
~~~

If the API lacks these resources, **it does not mean Kubernetes networking is broken**; the cluster may use VirtualService, Ingress, or another controller. Check owners/observed controller configuration before blaming Gateway API.

### 12.2. Gateway Routes Differ from Internal Mesh Routes

An external client → ingress gateway leg may be authenticated at the gateway, after which gateway proxy → backend uses the **gateway workload identity**. Internal Pod checkout → payments can use a completely different proxy/route/policy path. If browsers calling a public hostname succeed while internal service FQDN fails, **separate the two flows** and compare gateway vs. sidecar routes rather than using external 200 to prove internal mesh works.

### 12.3. Egress Gateway and ServiceEntry

For outbound traffic from workloads to external APIs:

- The mesh may mandate routing through an **egress gateway**, or allow direct depending on config.
- `ServiceEntry` tells Istio about external services, hosts, ports, and resolution/endpoints as supported by the mesh.
- Failures can stem from **REGISTRY_ONLY/outbound traffic policy**, missing ServiceEntry/route, gateway DNS, external firewalls, egress TLS origination, or SNI mismatches.
- A successful TCP check from a node to a public IP **does not prove** outbound app requests traverse the mesh egress gateway and pass policy.

In many organizations, the egress gateway is a **security boundary**; do not test "bypassing the gateway" by letting a Pod reach the public Internet directly without authorization.

## 13. Service Discovery: From Kubernetes Service to Envoy EDS

Calling `payments.payments.svc.cluster.local` does not mean the proxy discovers Pods via DNS the same way an unmeshed app does. With Istio sidecars, the control plane reads **Services, Pods, and EndpointSlices** to build upstream clusters/endpoints pushed over xDS; the proxy connects to endpoints distributed according to config.

~~~mermaid
flowchart TB
  SVC["Kubernetes Service<br/>VIP, port, selector"] --> EPS["EndpointSlice controller<br/>Pod IPs/ports + conditions"]
  POD["Pods labels/Ready/node<br/>v1, v2"] --> EPS
  EPS --> CP["Mesh control plane<br/>service registry + xDS"]
  CP --> CDS["Proxy CDS<br/>cluster payments subset=v2"]
  CP --> EDS["Proxy EDS<br/>endpoints v2 healthy/unhealthy"]
  CDS --> MATCH["Proxy upstream lookup"]
  EDS --> MATCH
  MATCH --> DEST["Destination Pod"]
~~~

### 13.1. Three Layers to Compare Separately

| Layer | State to inspect | Why do they differ? |
| --- | --- | --- |
| **Kubernetes Service** | `spec.selector`, port/targetPort, IP families | Service may exist yet select no backends |
| **EndpointSlices** | Endpoint addresses, ports, ready/serving/terminating conditions | Controller-selected endpoints; rollouts/terminations cause churn |
| **Mesh proxy EDS** | Exact cluster, endpoints, locality/priority/health/ejection | Control plane filters by subset/visibility plus Envoy health; can differ from raw list |

**Pod Ready status does not guarantee an EDS subset has endpoints.** For example, 4 `app=payments` Pods are all Ready yet all carry `version=v1`; a route picking `subset=v2` can have an empty v2 EDS table.

### 13.2. Changes That Cause Endpoint Churn

- **Rolling updates:** old Pods terminating, new Pods not yet Ready, Service selectors or subset versions changing.
- **Readiness failures:** EndpointSlice has ready=false or removes the endpoint; node/CNI may still reach the Pod IP, yet proxies won't select it.
- **Workload label changes:** DestinationRule subsets no longer match new Pods.
- **Multicluster meshes:** endpoints come from another cluster and get filtered by network, locality, trust domain, or xDS sync.
- **Outlier detection:** Envoy temporarily ejects a failing backend even though Kubernetes still marks the Pod Ready.
- **Static ServiceEntry endpoints or DNS resolution:** endpoints may not originate from Kubernetes EndpointSlices.
- **Headless Services:** DNS/endpoint behavior differs from ClusterIP; app and proxy may discover endpoints differently.
- **Access restrictions/Sidecar resource scoping:** the proxy cannot see the desired service/cluster even though it exists in the API, depending on Istio config.

### 13.3. Missing Endpoints vs. Unhealthy Endpoints Differ

~~~text
Kubernetes endpoints exist:
  pay-v1 10.244.2.30:8080 Ready
  pay-v1 10.244.2.31:8080 Ready

Proxy route:
  payments subset=v2
DestinationRule:
  v2 => label version=v2

Envoy cluster:
  outbound|8080|v2|payments.payments.svc.cluster.local
EDS:
  (no endpoints for v2)

Result:
  Kubernetes backends exist, yet ZERO endpoints match route subset=v2.
~~~

Hypothesizing "kube-dns is broken" here targets the wrong layer if DNS resolved the Service and the proxy matched the route. Inspect **routes, DestinationRule subsets, and Pod labels/EDS**.

## 14. Reading Kubernetes Services, Pod Labels, and EndpointSlices

~~~bash
# Read-only commands; substitute actual incident namespace/service.
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o yaml
kubectl get pods -n payments --show-labels -o wide
kubectl get deploy -n payments -o wide

# Source namespace may have sidecars on a different version/config:
kubectl get pods -n checkout -o wide --show-labels
~~~

When reading, note:

1. How many Pods match `Service.spec.selector`, and what are their current Pod IPs?
2. Exact `spec.ports[].port` and `targetPort`? Are there port names like `http`/`grpc`/`tcp` affecting mesh protocol detection?
3. EndpointSlice `ports` and per-endpoint `conditions`?
4. Do endpoint Pods carry `version=v1/v2` labels matching DestinationRule?
5. Which nodes/zones/clusters host the endpoints? A node with CNI/tunnel loss can break a subset of requests.
6. Does the live proxy **hold endpoints with matching IP:port**, or did EDS filter/eject them?

**Using only legacy `kubectl get endpoints` is insufficient in every cluster**; EndpointSlice is the authoritative source to check in modern Kubernetes. A Service may also use different selectors or custom-managed endpoints; never assume all EndpointSlices are generated by a Pod selector.

## 15. Istio proxy-status and proxy-config: Inspecting the Live Dataplane

In **Istio sidecar/gateway** setups with a version-matched `istioctl`, common inspection commands are:

~~~bash
# xDS/connection status of proxies visible to the tool.
istioctl proxy-status

# Inspect listeners/routes/clusters/endpoints of the exact proxy instance.
# Example Pod checkout-api-123 in namespace checkout:
istioctl proxy-config listeners checkout-api-123.checkout
istioctl proxy-config routes checkout-api-123.checkout
istioctl proxy-config clusters checkout-api-123.checkout
istioctl proxy-config endpoints checkout-api-123.checkout
~~~

**Supported syntax and output formats vary by `istioctl` version and environment.** References like `pod.namespace` are Istio CLI examples; check `istioctl proxy-config --help` on your installed binary before adding flags/filters. `proxy-config` commands read proxy config via API/agent under current permissions; they can access sensitive admin/config data, so restrict output and RBAC.

### 15.1. Read per Request Rather Than Dumping Every Cluster

Workflow:

1. Identify the **exact proxy handling the request**: source sidecar, ingress/egress gateway, destination sidecar, or waypoint.
2. Identify the **listener port/protocol/authority** where the request enters.
3. Inspect the **route** matching `Host`, path, headers, method, and gateway context.
4. Record the **upstream cluster name** chosen by the route—including service host, port, and subset.
5. Check whether the **cluster** exists, plus its TLS/connection pool/outlier settings.
6. Inspect **endpoints** for that exact cluster (IP:port, health, locality, priority) and compare against Kubernetes EndpointSlice.
7. Cross-check **proxy-status/xDS sync** and rollout timing; request-ID/response-flag logs prove which cluster was actually picked.

### 15.2. Envoy Cluster Naming Is Not an Immutable API Contract

In many Istio sidecar versions, clusters are named like `outbound|8080|v2|payments.payments.svc.cluster.local`. **Do not hardcode** diagnostic parsers around this string format; Envoy/Istio versions, outbound protocols, gateways, ambient waypoints, and xDS models can change formats. What matters is **which cluster the route references and which endpoints that cluster contains**, not merely the string pattern.

### 15.3. `proxy-status` SYNCED Does Not Guarantee Requests Work

| Observation | Proper meaning | Cannot be inferred yet |
| --- | --- | --- |
| `proxy-status` reports SYNCED | Proxy is synced with the config known to the tool at read time | App is allowed by policy, route matches, backend is healthy |
| Proxy lacks expected RDS route | Possible route scope/host/gateway/xDS issue | Service DNS is broken |
| Route right, EDS empty | Suspect cluster/subset/discovery issue | All Pods in cluster are NotReady |
| EDS has Healthy endpoints | Proxy knows eligible backends | Backend app definitely handles HTTP |
| Proxy disconnected/stale | Check control-plane reachability and rollout/config | All current requests fail (old config may still work) |

### 15.4. istioctl analyze: Complementary Tool, Never Auto-Fix

~~~bash
# If version-matched istioctl and read permissions are available:
istioctl analyze -n payments

# Analyzer warnings must be corroborated against live traffic.
~~~

Analyzer messages can flag broken references, subsets, routing, or policies, yet **do not prove a specific request was dropped** without access-log/flow evidence. Never run `istioctl install`, `kubectl apply`, or auto-fix steps during diagnosis.

## 16. Next Steps When a Proxy Lacks the Expected Route or Endpoint

| Type of mismatch | Data to compare | Priority direction |
| --- | --- | --- |
| API VirtualService exists yet source proxy lacks route | `hosts`, `gateways`, namespace/visibility, Sidecar scope, xDS status | Route scoping/attachment/control plane |
| HTTPRoute `Accepted=False` | `parentRefs`, Gateway listener, hostname, ReferenceGrant | Gateway API validation/binding |
| Route matches yet picks empty subset `v2` | DestinationRule labels vs. Pod labels; proxy EDS | Subset label/rollout mismatch |
| EndpointSlice has healthy backends yet EDS lacks them | Proxy xDS/config state, subset, export visibility, locality, CNI | Discovery propagation/filtering |
| EDS has endpoints yet Envoy avoids them | Outlier ejection, health/priority, circuit breaker, locality/load balancer | Cluster health and traffic policy |
| Proxy connects to endpoint yet handshake fails | PeerAuthentication, DestinationRule TLS, cert/SNI/trust | mTLS/TLS mismatch |
| Routed to a different gateway | Gateway/HTTPRoute/VirtualService match, authority/SNI, redirect/rewrite | Routing config |
| Only one version/zone fails | Weighted route, endpoint/node/zone status, revision | Rollout/backend reachability |

**A matching route does not prove the request is authorized**, and **an authorization allow does not prove the route has endpoints**. With HTTP 503, know which proxy emitted 503 and which upstream cluster/endpoint, if any, was selected.

## 17. Error Codes, Envoy Flags, and Response Origins

An HTTP request can receive the exact same status code from a **source sidecar, destination sidecar, ingress gateway, egress gateway, waypoint, reverse proxy, or the application itself**. You cannot say "503 is caused by the mesh" from HTTP status alone.

### 17.1. Suggested Symptom Table

| Observation | Prioritized hypothesis | Additional evidence needed |
| --- | --- | --- |
| **403** with proxy RBAC/authorization denied | AuthorizationPolicy CUSTOM/DENY/ALLOW mismatch | Proxy access logs, effective policies, source principal, method/path/port |
| **403** with app-specific JSON body | Application or API gateway authorization | App/gateway logs, request ID, `response_code_details` |
| **404** or **no route** from Envoy | Host/path/headers/gateway/route mismatch | Proxy RDS, authority/SNI, response flags/details |
| **503 no healthy upstream** | Empty EDS, unhealthy/ejected backend/subset | Selected cluster, endpoints, outlier stats, EndpointSlice |
| **503 upstream connect error** | TCP route/network or mTLS/TLS to backend | Upstream IP/port, connect failure details, handshake logs |
| **503 circuit breaker/overflow** | Connection pool/circuit breaker limit | `upstream_rq_pending_overflow`/cluster stats per proxy |
| **504 gateway timeout** | Upstream failed to respond in time or route timeout | Request duration, timeout policy, upstream latency, retries |
| **503/504 after multiple retries** | Retry policy masks/amplifies backend error, adding load | Attempt count, retry reason, per-try timeout, trace |
| **TCP timeout**, no HTTP status | Kubernetes NP/CNI/route/mesh interception/connect | Packet/flow verdict, endpoint IP, DNS/Service path |
| **TLS handshake failure** | PeerAuthentication, DestinationRule TLS, cert/SNI/trust | TLS errors and principal/certificate metadata |
| **HTTP 200 yet wrong backend** | Route rewrite/subset/weight/cache | Route cluster name, response upstream host, request ID |

### 17.2. Common Envoy Response Flags

| Typical flag | Common interpretation | Pitfall to avoid |
| --- | --- | --- |
| `NR` | No route configured/matched | Do not infer DNS failure from this alone |
| `UH` | No healthy upstream | Do not equate with all Kubernetes Pods being NotReady |
| `UF` | Upstream connection failure | Could be network, TLS, listener, reset; inspect details |
| `UT` | Upstream request timeout | Do not automatically assert route policy error |
| `UO` | Upstream overflow/circuit breaking | Inspect connection pool, traffic pressure, stats |
| `UC` | Upstream connection termination/reset | Inspect upstream app/proxy/network logs |

Flags and `response_code_details`/text vary by Envoy version and configuration and may not be enabled in default log formats. **One flag never replaces actual cluster/endpoint and request-level evidence.** For authorization, some proxy logs emit details like `rbac_access_denied_matched_policy[...]`—that is a **structural example**, not a guaranteed string across all versions.

### 17.3. Crucial Question: Where Was 403/503 Generated?

~~~text
User request → ingress gateway → frontend Pod → checkout source proxy
             → payments destination proxy → payments app

HTTP 403 may come from:
  A. Ingress gateway policy before reaching frontend
  B. Checkout proxy authorization or egress control
  C. Payments inbound proxy RBAC
  D. Payments application returning 403

HTTP 503 may come from:
  A. Ingress gateway has no healthy frontend
  B. Checkout outbound route subset for payments is empty
  C. Checkout proxy cannot TCP/mTLS connect to payments
  D. Payments inbound/app or gateway returns upstream 503
~~~

To pick the right layer, correlate **request ID/tracing span**, **proxy access log from the hop emitting the status**, **upstream cluster/host**, and app logs if needed. Proxies may add `x-envoy-upstream-service-time` or other headers, yet **never treat one header as conclusive proof of status origin**, since upstreams/gateways can forward or overwrite headers.

## 18. Collecting Proxy Access Logs and Metrics Without Disrupting Production

Depending on Istio/Envoy settings, access logs may be enabled, disabled, or shipped to a telemetry collector. **Do not assume debug logging must be turned on**; enabling verbose logs on high-load gateways increases CPU/I/O and risks exposing headers or private data.

### 18.1. Scoped Observational Commands

~~~bash
# If the Pod has an istio-proxy sidecar and log reading is permitted:
kubectl logs -n checkout checkout-api-123 -c istio-proxy \
  --since=10m --timestamps --tail=200

kubectl logs -n payments payments-api-456 -c istio-proxy \
  --since=10m --timestamps --tail=200

# If the error is at a gateway, identify the exact workload first;
# do not guess gateway Pod names.
kubectl get pods -n istio-system -o wide
~~~

If the mesh runs ambient mode, workload Pods may **lack an `istio-proxy` container**; use ztunnel/waypoint logs/metrics for the **exact node and scope** per procedure. For other service meshes, substitute their native tools.

### 18.2. Useful Fields in Access Logs/Traces

| Field | Why it matters |
| --- | --- |
| UTC timestamp + request ID | Correlates hops; avoids mixing up retries and different requests |
| Source workload/namespace/serviceAccount | Identifies the principal evaluated by policy |
| Downstream remote/local address | Shows direct peer and listener |
| Authority/Host/SNI, method, path, protocol | Identifies route/policy match inputs |
| Response code/flags/details | Distinguishes proxy RBAC, route miss, upstream failure |
| Route/cluster/upstream host | Shows actual destination after route/subset/LB |
| Duration/upstream service time/attempts | Isolates timeouts, retries, slow backends |
| mTLS principal/JWT request principal if logged safely | Verifies policy without printing raw tokens |
| Bytes in/out, TLS version if needed | Shows whether request arrived and TLS negotiated |

**Do not log bearer JWTs, mTLS keys, cookies, full Authorization headers, or PII bodies.** Observe verified roles/identities and hashed/correlation IDs where appropriate.

### 18.3. Metrics to Inspect as a Series

When the mesh exports telemetry such as request totals/durations, error rates, and TCP connection stats:

- Compute **403/503/504 rates** by source workload, destination service, response flags, and time.
- Compare **requests arriving at source proxy** against requests reaching destination proxy/app to localize where drops occur.
- Track **upstream cluster healthy endpoints** and outlier ejections when available.
- Inspect **TLS/mTLS errors**, authz deny counts, xDS reject/sync states, and workload lifecycle.
- Record the **denominator**: 20 errors / 50 requests = 40% request error rate, **not** 40% network packet drop.

Watch out for cardinality/label differences across telemetry configs; do not assume identical metric names across Istio versions.

## 19. Correlating DNS, TCP, TLS, and HTTP via Probes from the Exact Pod

To avoid confusing the mesh with other layers, test from the **actual application source** or an authorized test harness in the same identity/network context. Send minimal requests with short timeouts and no personal data.

### 19.1. Read-Only Config Checks and Controlled Network Probes

~~~bash
# Source Pod resolver; syntax depends on available shell/cat.
kubectl exec -n checkout checkout-api-123 -c app -- cat /etc/resolv.conf

# DNS lookup if image has getent:
kubectl exec -n checkout checkout-api-123 -c app -- \
  getent hosts payments.payments.svc.cluster.local

# TCP probe if image has nc; does not prove mTLS/HTTP.
kubectl exec -n checkout checkout-api-123 -c app -- \
  nc -vz -w 3 payments.payments.svc.cluster.local 8080

# HTTP probe only against an authorized endpoint.
# -H x-canary is illustrative: preserve exact headers of the failing flow.
kubectl exec -n checkout checkout-api-123 -c app -- \
  curl -sS -v --connect-timeout 3 --max-time 10 \
  -H 'x-canary: true' \
  -o /dev/null \
  -w 'remote=%{remote_ip} connect=%{time_connect}s total=%{time_total}s http=%{http_code}\n' \
  http://payments.payments.svc.cluster.local:8080/charge
~~~

**Container/Pod names are placeholders.** If the real endpoint only accepts POST, a GET `curl` may return 405 or match another route; to test business behavior, preserve **method/auth/content-type/body size** without exposing secrets. `curl -v` can print sensitive headers; redact logs in production. If distroless images lack `sh`/`curl`/`nc`, do not install tools or spin up privileged debug containers.

### 19.2. Why `nc` Differs from HTTP

`nc` opens a TCP connection from Pod to Service without sending the **HTTP Host/path/JWT/mTLS** of the application. An inbound proxy may complete the TCP connection and then deny HTTP via AuthorizationPolicy. Or plaintext TCP may be rejected by PeerAuthentication STRICT. Therefore:

- **DNS PASS** only confirms the resolver returned an IP in context.
- **TCP PASS** proves connectivity on one leg; does not verify mTLS workload identity.
- **TLS/mTLS PASS** verifies a secure channel in context yet does not guarantee HTTP routing/authorization.
- **HTTP PASS** verifies only one specific method/path/host/auth; does not guarantee all routes or endpoints.

### 19.3. HTTPS and SNI When Testing Pod IP

Testing a Pod IP directly can:

- Bypass Kubernetes Service/policy routing tied to the hostname.
- Change **Host/authority** or **TLS SNI**, causing VirtualService/Gateway API to pick a different route.
- Hit endpoints outside the TLS origination/gateway path used by live flows.
- Change source identity if run from a debug Pod/namespace.

If you must test an IP to isolate DNS, keep **URL hostname/SNI**, e.g. `curl --resolve name:443:IP https://name` inside an **authorized lab**; even then, app proxy/interception by destination IP/port may differ. Document every difference in the test.

## 20. A Test Matrix Spanning Policy, Routing, and Endpoints

Suppose:

~~~text
Source A: checkout/api, serviceAccount=checkout-sa, sidecar/mesh enrolled
Source B: reporting/job, serviceAccount=report-sa, meshed
Destination: payments/pay, serviceAccount=payments-sa
Route default: v1
Route x-canary=true: v2
AuthorizationPolicy: only checkout-sa allowed POST /charge
v1: 2 endpoints Ready; v2: 0 endpoints due to label mismatch
DNS: payments Service ClusterIP resolves properly
~~~

| Test | Source principal | Method/path/header | Expected route | Authz | Endpoint | Expected at mesh layer |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | checkout-sa | POST /charge, no canary | v1 | Allow | v1 healthy | Proxy forwards; app may return business status |
| T2 | checkout-sa | POST /charge, x-canary=true | v2 | Allow | v2 empty | Usually 503 no healthy upstream |
| T3 | report-sa | POST /charge | v1 | Deny if ALLOW policy covers full applied scope | Present | Usually 403 authz |
| T4 | checkout-sa | GET /charge | v1 | Method mismatch | Present | Usually 403 authz |
| T5 | checkout-sa | POST /charge, different Host | Unmatched/no route | Policy may match | Uncertain | Route mismatch or host error; check actual proxy |
| T6 | checkout-sa | POST /charge with wrong mTLS | Never reaches HTTP route | No valid identity | Present | TLS/transport failure may happen before HTTP |
| T7 | checkout-sa | POST /charge, v2 after proper rollout | v2 | Allow | Healthy v2 | Proxy forwards, verify app response |
| T8 | unmeshed debug Pod | POST /charge | May take another path | Cannot infer principal | Present | Do not use to draw conclusions about T1 |

**Do not execute T3/T4/T6 as "negative tests" outside authorized environments**, especially if they require forging tokens/mTLS or bypassing official paths. Use logs/recorded test cases from staging/labs instead. On app responses, separate **business HTTP 200/201** from proxy forwarding succeeding while the app returns 4xx/5xx.

### 20.1. Same Source and Same URL, One Header Changes the Route

Illustrative simulated output:

~~~text
Request 1:
  source=checkout-sa, POST /charge, Host=payments..., x-canary absent
  proxy route=default, cluster=payments|v1
  selected upstream=10.244.2.30:8080
  mesh authz=allow; HTTP 200

Request 2:
  source=checkout-sa, POST /charge, Host=payments..., x-canary=true
  proxy route=canary, cluster=payments|v2
  EDS v2 has 0 endpoints; HTTP 503 (no healthy upstream)

Request 3:
  source=report-sa, POST /charge, same Host, no canary
  inbound proxy authz deny; HTTP 403
~~~

These are **three distinct causes**; do not try to solve all three by "allowing TCP/8080 from all namespaces" or downgrading mTLS to plaintext.

## 21. Do Not Confuse NetworkPolicy, Mesh Policy, and Application Auth

| Symptom | Kubernetes NP | Mesh AuthorizationPolicy/mTLS | App/API layer |
| --- | --- | --- | --- |
| SYN timeout before reaching workload | Possible egress/ingress NP drop | Possible different interception/connect policy | Server may not be listening |
| Early TCP reset | CNI/node reject/network | TLS/proxy close/reset | Listener reset |
| TLS verify failure | Not directly | mTLS/sidecar/egress TLS policy | Server certificate/trust |
| Proxy RBAC access denied 403 | **Does not** generate HTTP 403 directly | Very likely | App could also return 403 |
| 401 with JSON error | Not directly | JWT policy/gateway possibly | Application authentication |
| 503 no healthy upstream | Not necessarily | Route/subset/EDS/outlier common | Reverse proxy/app can return 503 |
| 504 upstream timeout | Can block proxy connect | Proxy timeout/retry/route | Backend slow/unavailable |
| HTTP 200 yet wrong endpoint version | No | Route weights/headers/subset | Cache/app logic |

**Do not edit Kubernetes NetworkPolicy to fix an Authz denied error** when packets already reached the mesh and proxy logs specify the denied principal/rule. Conversely, **opening mesh ALLOW** will not fix packets dropped by CNI before the proxy.

## 22. Seven Evidence-Based Diagnostic Scenarios

### Scenario A — 403 Due to Ingress Gateway Workload Identity

**Symptom:** Users log in cleanly on the web frontend, yet `POST /charge` from frontend through the ingress controller/gateway to payments receives 403. Similar calls between internal checkout Pods succeed.

**Evidence:** Payments AuthorizationPolicy allows only `principals: cluster.local/ns/checkout/sa/checkout-sa`; the request traverses a gateway proxy holding mTLS principal `cluster.local/ns/ingress-system/sa/ingress-gw-sa`. Destination proxy logs `RBAC access denied` for the gateway principal and matching method/port.

**Provisional conclusion:** The authz policy does not account for the **source mesh identity of the gateway→backend leg**. The browser/end user is not directly the source Pod's principal. **Remediation direction:** verify topology, gateway identity, and trust boundary; if design intends gateway access, add an allow rule for the **specific gateway service account + method/path/port** after review. Do not set `principals: ["*"]` or disable AuthorizationPolicy globally.

### Scenario B — 503 When Canary Subset Has No Endpoints

**Symptom:** Requests without `x-canary` return 200; requests with `x-canary=true` return 503 after rollout.

**Evidence:** Proxy RDS matches the canary rule and picks `subset=v2`; DestinationRule `v2` matches `version=v2` while new Pods use `release=canary`. EndpointSlice still has Ready `version=v1` backends; EDS v2 is empty and Envoy returns 503/no healthy upstream.

**Conclusion:** **Route selected a subset with no endpoints**, not broken Service DNS or NetworkPolicy blocking TCP. **Remediation direction:** align labels/subsets/routes via approved GitOps; do not open all ingress or disable sidecars.

### Scenario C — 404/No Route Because Host/Path Misses Gateway Match

**Symptom:** Calling `https://pay.example.test/api/charge` via ingress gateway works; calling `https://pay.example.test/charge` gets 404. Another test curling the gateway IP without preserving Host also fails.

**Evidence:** HTTPRoute/VirtualService matches hostname `pay.example.test` and prefix `/api`, rewriting to `/charge`; outside that prefix no route matches. Proxy RDS/access logs record a route miss or default backend; status may be 404/503 depending on config.

**Conclusion:** **Route matching/hostname/path** issue, not unready upstream endpoints. **Remediation direction:** verify API contract and Gateway bindings, Host/authority/SNI, rewrites, and route order; if a new route is needed, add only the valid pattern. **Do not** change Service selectors to fix a 404 when no backend lookup occurred.

### Scenario D — PeerAuthentication STRICT and Client Lacks mTLS

**Symptom:** Meshed workloads call payments successfully; a newly added unmeshed Pod calling the same Pod/service hits connection resets/timeouts before any HTTP status.

**Evidence:** Destination sidecar/workload enforces STRICT mTLS; the new Pod is uninjected/unenrolled or its source proxy uses an incompatible TLS mode. TLS/proxy logs show handshake/protocol errors, with no inbound HTTP access log at payments for that request.

**Provisional conclusion:** **mTLS enrollment or TLS mode mismatch**, not an app HTTP 403. **Remediation direction:** check mesh onboarding policy, service account/trust domain, DestinationRule TLS/auto-mTLS, and CNI interception; do not relax STRICT to plaintext to "prove it".

### Scenario E — API Updated Endpoints, Proxy Still Holds Old Config

**Symptom:** K8s Service/EndpointSlice already points to new Pods, yet one node/zone still returns 503 while other nodes work.

**Evidence:** Source proxy on the failing node has old/empty EDS, `proxy-status` is not SYNCED, or control-plane logs show push/reject/disconnect errors; healthy-node proxies hold updated EDS. No errors on source principal policies.

**Provisional conclusion:** **xDS discovery propagation/config push** divergence across proxies. **Remediation direction:** inspect control-plane connectivity, revision/version, config rejections, overload, and rollouts. Do not mass-delete Pods before confirming scope, stale reason, and rollback plan.

### Scenario F — Mesh Egress to External API Missing ServiceEntry/Route

**Symptom:** Node can reach `https://api.partner.example` directly, yet meshed app Pods report 502/503 or route errors calling that external API.

**Evidence:** Mesh outbound mode/policy requires registry/egress gateway; source proxy lacks a matching cluster/route, or the egress gateway cannot resolve/establish TLS. Direct curl from the node **does not share mesh identity/egress routing**.

**Provisional conclusion:** **ServiceEntry, egress route, or upstream gateway** misconfiguration; cannot blame ISP/underlay yet. **Remediation direction:** check registered hosts/ports, traffic policies, egress gateway, DNS/SNI, and enterprise egress ACLs; do not open direct Internet egress from all Pods.

### Scenario G — HTTP 504 Because Timeouts and Retries Mask Slow Upstream

**Symptom:** Payments response p99 rises after rollout; `checkout` gets HTTP 504 even though TCP/mTLS are established. Proxy retries spike upstream attempts and backend CPU rises.

**Evidence:** Route timeout/per-try timeout and proxy access logs show retry attempts, selected upstream hosts, and durations; app/backend traces point to slow DB queries. EDS is healthy, AuthorizationPolicy allows, and DNS/routes are intact.

**Conclusion:** **Upstream latency/capacity or timeout/retry policy** is likely causal; not NetworkPolicy. **Remediation direction:** measure backend p95/p99, queue saturation, connection pools, retry budgets, and idempotency; avoid raising timeouts/retries indefinitely as that amplifies load.

## 23. Simulated Lab: Three Distinct Decision Layers

Lab based on **hypothetical configuration and log data**, requiring no live cluster or production edits. Assume Istio sidecar mode, no extra CNI/network blocks, trust domain `cluster.local`:

~~~text
Namespaces:
  checkout
  payments
  reporting

Source checkout Pod:
  labels app=checkout, version=v1
  serviceAccount checkout-sa
  mTLS principal cluster.local/ns/checkout/sa/checkout-sa
  host payments.payments.svc.cluster.local

Source reporting Pod:
  labels app=reporting
  serviceAccount report-sa
  mTLS principal cluster.local/ns/reporting/sa/report-sa

Destination payments Pods:
  pay-v1-a labels app=payments, version=v1, Ready, IP 10.244.2.30
  pay-v1-b labels app=payments, version=v1, Ready, IP 10.244.2.31
  pay-canary labels app=payments, release=canary, Ready, IP 10.244.2.32

Kubernetes Service payments:
  selector app=payments
  port 8080 → targetPort 8080
  EndpointSlice: 10.244.2.30, .31, .32 all ready

AuthorizationPolicy at payments:
  action ALLOW
  source principal checkout-sa only
  POST /charge, port 8080
  no other ALLOW policy, no DENY/CUSTOM

VirtualService:
  header x-canary=true → subset=v2
  default → subset=v1

DestinationRule:
  v1 labels version=v1
  v2 labels version=v2

Proxy EDS:
  v1: 10.244.2.30:8080 and 10.244.2.31:8080 healthy
  v2: empty (pay-canary uses label release=canary, not version=v2)
~~~

### 23.1. Exercises with Answers

**Question 1.** Why does the Service have 3 Ready endpoints while v2 EDS is empty?

*Answer:* DestinationRule subset v2 filters on **label `version=v2`**, and no endpoint Pod carries that label. Service selector `app=payments` is broader and includes the canary Pod.

**Question 2.** Does checkout `POST /charge` without canary pass the mesh layer?

*Answer:* Under these assumptions, yes: principal and method/path/port match ALLOW, default route picks v1, and v1 has healthy endpoints. Whether the HTTP app returns 200 still depends on the app.

**Question 3.** What is checkout `POST /charge` with `x-canary=true` expected to receive?

*Answer:* Policy allows it, yet the route picks v2 which has no endpoints. Envoy typically returns **503 no healthy upstream**; verify the actual selected cluster and flags.

**Question 4.** What is reporting `POST /charge` without canary expected to hit?

*Answer:* Reporting's principal does not match destination ALLOW, so it hits **authorization deny** (usually 403). Having a healthy v1 route does not bypass policy.

**Question 5.** What is checkout `GET /charge` without canary expected to hit?

*Answer:* Does not match `methods: ["POST"]` in the policy, so it is denied unless another allow applies.

**Question 6.** Should we set `source.principals: ["*"]` to fix reporting's 403?

*Answer:* No. That grants overly broad access. If reporting has a valid business need, create a specific policy by identity/method/path with security review and negative tests.

**Question 7.** If we edit `VirtualService` to send all traffic to v1, does that fix reporting's 403?

*Answer:* No. Changing routes avoids the empty v2 endpoint pool, yet the policy still does not allow report-sa.

**Question 8.** If we add `version=v2` to the canary Pod template and roll out, is canary guaranteed HTTP 200?

*Answer:* Not guaranteed. It enables subset matching, yet Ready/EDS sync, TCP/mTLS, app responses, and endpoint health are still needed; editing templates requires change control/rollout.

**Question 9.** `kubectl get endpointslices` shows canary Ready—can we conclude v2 is healthy?

*Answer:* Not yet. Check EDS for **proxy cluster v2**, outlier/health states, DestinationRule selectors, and route context.

**Question 10.** If the client lacks a sidecar while the destination enforces STRICT mTLS, is the symptom definitely HTTP 403?

*Answer:* No. It may be a **pre-HTTP TLS handshake/transport failure** because the client does not send mesh mTLS.

**Question 11.** RequestAuthentication verifies JWTs, yet a request lacks a token—is it always rejected?

*Answer:* Not by default. Many setups verify tokens only when present; an AuthorizationPolicy or equivalent mechanism is needed to **require** a request principal/JWT.

**Question 12.** If `proxy-status` reports SYNCED, can all mesh errors be ruled out?

*Answer:* No. The proxy can be synced with a **misconfigured** state (empty v2 subset/policy deny); verify routes/EDS/identity and live requests.

**Question 13.** If an HTTP 403 response has an application JSON body, can we immediately call it mesh RBAC denied?

*Answer:* No. Determine status origin via app/proxy logs, `response_code_details`, and request IDs.

**Question 14.** If a request comes through an ingress gateway, which principal may payments' proxy see?

*Answer:* The **gateway workload** principal for the gateway→payments hop, not necessarily the end user or checkout-sa; verify topology/mTLS identity.

**Question 15.** Does a Kubernetes Pod being Ready mean Envoy considers the endpoint healthy?

*Answer:* No. Outlier detection/health/ejection, subset filtering, and EDS sync can prevent Envoy from selecting that endpoint.

**Question 16.** Why can testing with a different Host or curling direct Pod IP behave differently from Service requests?

*Answer:* Mesh routes match **authority/Host, path, and SNI**, and Service/sidecar paths differ from direct Pod IPs; keep request context intact or document test limits.

**Question 17.** If requests get HTTP 504 while AuthorizationPolicy and EDS are both right, where to investigate?

*Answer:* Route timeouts, per-try timeouts, retry budgets, upstream latency, transient TCP/TLS resets, connection pools, and app traces.

**Question 18.** Should we switch `PeerAuthentication STRICT` to `PERMISSIVE` to test production?

*Answer:* No. That alters security posture; prefer logs/TLS evidence and approved lab tests, then fix enrollment/TLS settings properly.

**Question 19.** An ingress gateway reports 503 no healthy upstream for `frontend`—can we conclude the payments backend is broken?

*Answer:* No. Distinguish gateway→frontend from frontend→payments; the request may never have reached the checkout/payments flow.

**Question 20.** Why must negative tests follow policy fixes?

*Answer:* An overly broad ALLOW/route can make legitimate requests pass while unintentionally granting access to unauthorized service accounts, methods, paths, or external destinations.

## 24. Field Decision Flowchart

~~~mermaid
flowchart TD
  A["App fails calling service across mesh"] --> B["Pin down cluster/mode, source identity, URL, UTC, request ID"]
  B --> C["DNS/Service/EndpointSlice and TCP connectivity"]
  C --> D{"HTTP response from proxy/app?"}
  D -->|"No"| E["CNI/NetworkPolicy, route, mesh interception, TLS mTLS"]
  D -->|"Yes"| F{"Primary error?"}
  F -->|"403"| G["Identify status origin: proxy RBAC or app"]
  F -->|"404/no route"| H["Proxy listener/Host/SNI/path/gateway RDS"]
  F -->|"503 no healthy"| I["Selected cluster, subset labels, EDS, outlier"]
  F -->|"503 connect/TLS"| J["Upstream IP:port, PeerAuth/DestinationRule, TCP"]
  F -->|"504 timeout"| K["Route timeout/retries, upstream latency"]
  F -->|"HTTP 200 wrong version"| L["Headers, route match, weights, cache"]
  G --> M["Correlate effective xDS config + logs of exact proxy"]
  H --> M
  I --> M
  J --> M
  K --> M
  L --> M
  E --> M
  M --> N["Propose narrow change with security review and rollback"]
  N --> O["Validate exact request + negative tests + monitoring"]
~~~

**Do not skip "exact proxy":** gateways, outbound sidecars, inbound sidecars, waypoints, and ztunnels can observe different requests and hops. Reading a proxy Pod outside the actual flow can yield valid outputs that lead to the wrong conclusion.

## 25. 14-Step Diagnostic Procedure

1. **Record symptoms**: HTTP 403/404/503/504, TCP resets/timeouts, TLS verification errors, gRPC status, retry rates; UTC window, affected Pods/versions/regions.
2. **Pin down flow and identity**: namespace, Pod, node, service account, workload principal, destination FQDN/authority, source → destination IP:port, protocol/method/path/headers/SNI.
3. **Verify mesh mode**: sidecar, ambient ztunnel/waypoint, gateway, or out-of-mesh workload; whether CNI intercepts/redirects; select the proxy on the exact hop.
4. **Inspect Kubernetes path**: DNS A/AAAA, Service ClusterIP, `port/targetPort`, EndpointSlice readiness, Pod labels, node/zone; rule out Services with zero endpoints.
5. **Inspect NetworkPolicy/CNI**: source egress and destination ingress, host/cloud firewalls, routes, NAT/conntrack; do not assume the mesh owns every TCP timeout.
6. **Gather mesh policy objects**: AuthorizationPolicy, PeerAuthentication, RequestAuthentication, mesh root/global policies, and targetRefs per mode/version; do not inspect only one suspiciously named policy.
7. **Evaluate effective policy**: source mTLS principal, JWT/request principal, method/path/host/port; trace CUSTOM/DENY/ALLOW/AUDIT per Istio; confirm which policies apply to the proxy/workload.
8. **Inspect routes**: VirtualService/Gateway/HTTPRoute, hosts/gateways/parentRefs, match conditions, order, rewrite/redirect, destination/subset/weight, retry/timeout.
9. **Inspect DestinationRule and discovery**: Pod-label subsets, TLS/outlier/connectionPool trafficPolicy, ServiceEntry external hosts, proxy clusters/endpoints.
10. **Inspect live dataplane**: `istioctl proxy-status`, `proxy-config listeners/routes/clusters/endpoints` on the **exact proxy**; compare xDS against API objects and rollout times.
11. **Correlate request logs/traces**: request ID, identity, upstream cluster/host, response flags/details, retry counts, timestamps, access logs across source/destination/gateway/waypoint.
12. **Run a small controlled probe**: exact source identity, Host/SNI/method/path/headers; separate DNS, TCP, TLS/mTLS, and HTTP; do not substitute `ping` or a Pod IP curl for a real flow.
13. **Conclude with confidence level**: specify "first denied at proxy X" or "cluster Y has 0 healthy endpoints", while noting uneliminated hypotheses.
14. **Apply only approved changes**: fix policy/route/subset/discovery or backend at the right layer; snapshot/GitOps version, rollback, positive/negative tests, and regression monitoring.

### 25.1. Three Pitfalls When Executing the Runbook

- **Looking only at config source:** `kubectl get virtualservice` shows the right rule, yet proxies on another revision/namespace never receive it. Inspect proxy RDS/CDS/EDS.
- **Looking only at data plane:** Envoy 503 shows an empty cluster without explaining **why**—could be wrong DestinationRule subset labels, EndpointSlice readiness, Sidecar scoping, or stale control plane.
- **Looking only at application:** HTTP 403 or 504 does not prove where the status originated; follow request IDs across proxy/app hops along with response flags/details.

## 26. Positive and Negative Post-Change Testing

| Test type | Expectation | Evidence |
| --- | --- | --- |
| **Positive authz** | Checkout service account allowed `POST /charge` | Right workload identity, proxy allow, upstream request, app success |
| **Negative authz** | Unauthorized reporting service account remains blocked from POST | Proxy denies at the right policy, no wildcard principals |
| **Negative method/path** | `GET /charge` or out-of-scope POST paths remain denied | Method/path logs and final status |
| **Positive default route** | No canary header → healthy v1 | RDS route, selected cluster v1, upstream endpoint |
| **Positive canary** | Canary header present → healthy v2 per design | RDS, v2 EDS, business outcome |
| **Negative route** | Unpublished hosts/paths do not accidentally route to backend | Gateway/route rejects per policy |
| **mTLS posture** | Valid mesh identity gets TLS; out-of-scope clients cannot bypass | PeerAuth config, TLS/mTLS logs, STRICT intact |
| **Endpoint failover** | When one backend fails, proxy handles per LB/outlier settings | Route/cluster metrics, app error rate, no blind 0-downtime claim |
| **DNS/NetworkPolicy** | Service resolution and L4 paths follow policy | DNS, endpoints, CNI flow verdicts, TLS/HTTP |
| **Security regression** | Internet egress only via approved gateway; no policy bypass | Egress gateway logs, allow/deny policy validation |

**Negative tests intentionally trigger denied requests**, so run them only in labs or authorized areas; never send spoofed traffic, test invalid secrets/tokens, or bypass proxies in production against policy.

### 26.1. Before Changing Route Weights or Retries

- Collect baseline request rates, status codes, p95/p99, endpoint health, and CPU/memory for **source, proxy, and destination**.
- Check **operation idempotency**. Retrying a payment POST without an idempotency key can cause duplicate side effects.
- Review connection pool/circuit breaker/timeout limits; raising retries can overload backends.
- Stage canary traffic shifts under approval with quick rollback if errors rise; never shift 100% to v2 while v2 EDS is empty.
- Validate via **request IDs** and statistically sufficient metric samples, not a single HTTP 200.

### 26.2. Before Changing AuthorizationPolicy

- Specify exact **sources** via `serviceAccount/principal`, **destinations** via workload/target scope, and **operations** via method/path/port.
- Determine if live traffic crosses a gateway so the **proxy-visible principal** is the gateway rather than checkout.
- Check whether other DENY/CUSTOM policies apply; adding ALLOW does not override DENY.
- Verify JWT issuer/audience and `requestPrincipal` for JWT-based policies; never trust unauthenticated headers.
- Never add `rules: - {}` or out-of-scope wildcard principals/ports.
- Record policy owner, GitOps commit, security review audit, rollback plan, and negative tests.

## 27. Differences When Not Using Istio/Envoy

This lesson uses Istio for illustration, yet the **policy → route → endpoint → proxy verdict** reasoning adapts to other meshes. Never "translate" Istio resources to another mesh's names without verifying the exact product/version:

| Aspect | Istio/Envoy (common) | Other meshes such as Linkerd / specific ambient |
| --- | --- | --- |
| L7 policy | AuthorizationPolicy/RequestAuthentication, gateway/waypoint | ServerAuthorization/AuthorizationPolicy/mesh policy per version (names/semantics differ) |
| Routing | VirtualService/DestinationRule/Gateway API | Routing policies, ServiceProfiles, Gateway API, proxy-specific route models |
| Identity | SPIFFE-derived workload principal/mTLS, JWT | Service account identity/mTLS with different trust mechanisms |
| Endpoint discovery | Kubernetes registry → Envoy xDS/EDS | Corresponding control-plane destination service/proxy discovery |
| Data plane | Envoy sidecar/gateway, ambient ztunnel/waypoint | Linkerd proxy or alternative dataplane |
| Diagnostics | `istioctl proxy-status/proxy-config` | Native mesh CLI/metrics/logs; do not run Istio commands where CRDs/proxies do not exist |

**Core principle holds:** API objects on the control plane do not prove the proxy applied them; compare **effective proxy config/endpoints** and live flows. `istioctl` commands are not universal tools across all service meshes.

### 27.1. When the Mesh Runs Ambient Mode

In Istio ambient, there is no default Envoy sidecar per app Pod. **ztunnel** handles Layer 4/mTLS, and **waypoint Envoy** handles L7 when service traffic/scope is configured to traverse a waypoint. Therefore:

1. Confirm Pod/namespace **ambient enrollment**, Pod node, and exact ztunnel.
2. Determine whether traffic **uses a waypoint**, and which waypoint is bound to the Service/namespace/workload per your installation.
3. Determine whether AuthorizationPolicy enforces at **ztunnel/L4** or **waypoint/L7**; method/path rules will not apply if requests bypass the L7 enforcement point.
4. Read logs/configs/metrics at the right hop (ztunnel or waypoint) instead of looking for an `istio-proxy` sidecar in Pods that do not have one.
5. If `selector` or `targetRefs` policy behavior differs by version/revision, check documentation for your **actual Istio build** and resource status rather than assuming YAML is active.

Changing waypoint enrollment or namespace labels can alter both routing paths and L7 authorization scope; this is a **system change** and should not be run purely to test without change review.

## 28. Service Mesh Investigation Report Template

~~~text
Incident ID, owner, UTC window, clock offset, request/trace IDs:
Cluster context, Kubernetes version, mesh product/version/revision:
Mesh mode: sidecar / ambient ztunnel-waypoint / ingress / egress / other:
Source namespace, Pod, node, labels, serviceAccount, mTLS principal:
Destination namespace, Pod/Service FQDN, VIP, service port/targetPort:
HTTP method/path, Host/authority, headers used for routing (redacted), SNI:
DNS A/AAAA and actual remote/upstream IP:port, source proxy peer:
Kubernetes EndpointSlice IP/port/Ready, Pod version labels:
CNI NetworkPolicy ingress/egress, firewall/VPN/proxy path:
Applicable AuthorizationPolicy (CUSTOM, DENY, ALLOW, AUDIT):
PeerAuthentication/RequestAuthentication/DestinationRule TLS mode:
JWT request principal/issuer validation result (do not record raw token):
Ingress/egress gateway/HTTPRoute/VirtualService resource scope/status:
Route match order, destination host/subset/weight, rewrite/timeout/retry:
DestinationRule subset labels, connectionPool, outlierDetection:
Proxy listener/route/cluster selected, xDS sync/revision:
Proxy EDS endpoints/health/priority/ejection status:
Access log response code, flags, details, request ID, upstream host:
Actual TCP/TLS/HTTP or gRPC result, retries and duration:
Endpoint/capture/flow verdict boundary, CNI/node route if applicable:
Supported hypotheses and refuting evidence, remaining limitations:
Proposed minimal policy/route/subset/endpoint/identity edit:
Approval, blast radius, security impact, GitOps commit, rollback:
Positive/negative tests, latency/error rate, follow-up monitoring:
Conclusion with confidence level and responsible team:
~~~

### 28.1. Example of a Concise, Well-Evidenced Conclusion

> **Symptom:** After canary rollout, only `POST /charge` requests from `checkout` carrying `x-canary=true` receive HTTP 503; requests without the header still return HTTP 200. DNS for `payments.payments.svc.cluster.local` works and Kubernetes Service has three Ready endpoints.
>
> **Evidence:** AuthorizationPolicy allows source principal `checkout-sa` for POST `/charge` with no matching DENY. Proxy RDS selects payments cluster `subset=v2` for the canary header; DestinationRule requires label `version=v2`, while the canary Pod has `release=canary`. Proxy EDS for v2 has zero endpoints; access logs show selected cluster v2, status 503, and no healthy upstream. Non-canary requests select v1 and have healthy endpoints.
>
> **Conclusion:** **Mismatch between DestinationRule subset labels and rollout Pod labels leaving EDS v2 empty** is the strongly supported cause. There is no evidence requiring changes to Kubernetes NetworkPolicy or relaxing mTLS/AuthorizationPolicy.
>
> **Proposed remediation:** Align labels on the canary Pod template and DestinationRule subset via GitOps/change approval, verify rollout/Ready/EDS sync, then retest canary POST with exact Host/headers and request ID; confirm negative authorization remains enforced, v1 traffic stays healthy, and monitor 503/latency post-change.

## 29. Final Checklist: Never Conclude from a Single Layer

| Check question | Evidence/notes |
| --- | --- |
| Confirmed exact cluster, namespace, Pod, revision, and mesh mode? | |
| Identified exact proxy/ztunnel/waypoint path and source identity for workload? | |
| DNS and Kubernetes Service/EndpointSlice have accurate endpoints/ports? | |
| Did CNI/Kubernetes NetworkPolicy + host/cloud firewalls block before the mesh? | |
| Checked all AuthorizationPolicies in applied scopes, including CUSTOM/DENY/ALLOW? | |
| Do source principal/JWT identity/operation method/path/port actually match? | |
| Are PeerAuthentication and upstream TLS modes compatible with valid trust/SNI? | |
| Which route and gateway match the request's Host/authority/path/headers? | |
| Does the route select the expected destination host/subset/weight? | |
| Do DestinationRule subset selectors match Pod labels? | |
| Are proxy RDS/CDS/EDS on the **exact proxy** synced with healthy endpoints? | |
| Are outlier ejection, circuit breakers, or retry/timeout policies active? | |
| Which proxy emitted the status, response flags/details, and cluster/upstream host? | |
| Separated DNS/TCP/mTLS/HTTP and application layers using request IDs? | |
| Accounted for traffic-path differences between Pod IP vs. Service VIP, gateway vs. internal? | |
| Did tests preserve method/Host/SNI/headers and source serviceAccount? | |
| Ensured secrets are not logged/leaked and only authorized data is read? | |
| Change scope, approval, rollback, and positive/negative security tests complete? | |

## 30. Key Takeaways

**A request through a service mesh succeeds only when multiple independent conditions align at once**: DNS/IP/Service/CNI paths must reach proxies and backends; mTLS/JWT/workload identities must align; **authorization policies** must allow source and operation; **routes** must match Host/path/headers to pick the intended cluster/subset; the **selected cluster** must contain healthy endpoints; and TCP/TLS plus the destination app must function. **A valid ALLOW policy does not mean the route matches; a matching route does not mean EDS has backends; a Ready backend does not mean the proxy considers it healthy.**

Quick mental sequence: **pin down request ID, source principal, and exact proxy → verify DNS/Service/EndpointSlice/CNI → read effective CUSTOM/DENY/ALLOW, mTLS/JWT policies → compare HTTP Host/method/path/headers against routes → inspect DestinationRule, selected cluster, and EDS health → verify access-log response flags and upstream connect/TLS → separate app vs. proxy faults → propose only narrowly scoped approved changes with rollback → validate both permitted and denied traffic**. Proper diagnosis locates the **first boundary where the request diverges from its expected path**, not letting every request through by disabling policies, routes, or mTLS.
