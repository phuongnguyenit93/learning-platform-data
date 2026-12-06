# Choosing Maintained Controllers and Planning Compatibility-Driven Migrations

## Learning objectives

Kubernetes provides the **Ingress** resource and the **Gateway API** ecosystem to describe how HTTP/HTTPS traffic (and select additional protocols when using Gateway API) reaches Services. Yet API resources are only **desired state**: an **actual controller and dataplane** must interpret them, assign addresses, configure proxies/load balancers, report status, and process live traffic. When a controller is no longer maintained, carries unpatched vulnerabilities, or drops support for current Kubernetes releases, having the API server accept a manifest **is not enough to prove the system runs safely**.

This lesson belongs to the **Ingress and Gateway** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. It ties together Pods, Deployments, Services, networking, scheduling, RBAC, autoscaling, TLS, and deployment/update/monitoring/troubleshooting workflows under **desired state and safe operations**.

After this lesson, you will be able to:

1. Distinguish **Ingress API**, **Ingress controller**, **Gateway API**, **Gateway controller**, and proxy/dataplane.
2. Evaluate a controller by **maintenance lifecycle, security patches, Kubernetes compatibility, Gateway API conformance, ecosystem integration, and operational readiness**, not just popularity.
3. Recognize the end-of-maintenance status of the **community Ingress NGINX project** and avoid conflating it with other NGINX products that have distinct owners/release cycles.
4. Inventory Ingresses, classes, controller flags, annotations, custom CRDs, TLS, DNS, authentication, rate limiting, redirects/rewrites, gRPC, and traffic policies before migrating.
5. Build a **per-feature compatibility matrix**, explicitly marking exact matches, behavioral differences, required extensions, or unsupported gaps.
6. Design **parallel controller runs**, test on isolated endpoints, shift traffic by service cohort, monitor SLOs, and execute controlled rollbacks.
7. Read `GatewayClass`, `Gateway`, `HTTPRoute`, `IngressClass`, status conditions/Events, and diagnose 404, 503, TLS errors, DNS issues, and ignored configs.
8. Practice migrating a basic route from Ingress to Gateway API **inside a lab namespace**, without touching production ingresses/DNS/controllers.

## 1. Distinguishing API, controller, and dataplane

### 1.1. Built-in Ingress does not mean an Ingress controller exists

A standard Ingress resource declares:

- Hostname clients request.
- HTTP path conditions, e.g., `/api`.
- Backend Service and Service port.
- TLS Secret/hostname and basic HTTP behavior.

**`networking.k8s.io/v1` Ingress API is stable**, yet Kubernetes does not run a live reverse proxy automatically just because you created an Ingress. A compatible Ingress controller is needed to watch the resource and configure the dataplane.

~~~mermaid
flowchart LR
    U["Client outside cluster"]
    DNS["DNS / External LB"]
    P["Controller-managed dataplane<br/>Envoy / NGINX / HAProxy / cloud LB..."]
    S["Kubernetes Service"]
    A["Pod A"]
    B["Pod B"]
    I["Ingress object<br/>desired routing + TLS"]
    C["Ingress controller<br/>reconciles"]
    U --> DNS --> P --> S
    S --> A
    S --> B
    I -.-> C
    C -.->|"configures"| P
~~~

Ingress is an **API contract**; the controller governs implementation details such as TLS termination, health checks, upstream connections, client source IP handling, load balancer provisioning, metrics, and responses when no backend exists.

### 1.2. Gateway API separates responsibilities across multiple resources

Gateway API is a role-oriented model:

| Resource | Scope | Typical owner | Meaning |
|---|---|---|---|
| `GatewayClass` | Cluster | Platform/cluster admin | Selects implementation via `spec.controllerName` and matching policy parameters. |
| `Gateway` | Namespace | Platform/network operator or delegated team | Requests listeners, protocols, ports, hostnames, TLS, and addresses/load balancers. |
| `HTTPRoute` | Namespace | Application team | Host/path/header rules, backend Services, filters, and attachment targets. |
| `ReferenceGrant` | **Target** namespace | Target resource owner | Permits certain **cross-namespace** references such as HTTPRoute to target Service/Secret per permission model. |

~~~mermaid
flowchart TD
    GC["GatewayClass<br/>controllerName"]
    Ctrl["Gateway controller"]
    GW["Gateway<br/>HTTP/HTTPS listeners"]
    R1["App A HTTPRoute"]
    R2["App B HTTPRoute"]
    Proxy["Dataplane / Load Balancer"]
    SA["Service A"]
    SB["Service B"]
    GC --> Ctrl
    GC --> GW
    Ctrl -.->|"reconciles"| GW
    GW --> R1
    GW --> R2
    Ctrl -.->|"programs"| Proxy
    R1 -.-> SA
    R2 -.-> SB
    Proxy --> SA
    Proxy --> SB
~~~

This diagram shows **conceptual configuration and path relationships**, not Kubernetes invoking HTTPRoute automatically. The actual dataplane depends on the implementation; some controllers manage in-cluster proxies while others program cloud/external load balancers.

### 1.3. Names like "Ingress," "NGINX," and "Gateway" do not identify the exact product

| Term | What it actually is | Inventory action |
|---|---|---|
| **Ingress API** | Standard resource `networking.k8s.io/v1, kind: Ingress` | Inspect `IngressClass`, annotations, rules, TLS, and handling controller. |
| **Ingress NGINX** (`kubernetes/ingress-nginx`) | **Community** controller project using NGINX, now retired | Confirm Pods/images/Helm charts/IngressClasses belong to this project; plan migration away. |
| **NGINX Ingress Controller** (`nginx/kubernetes-ingress`) | A **different** implementation developed by F5/NGINX | Evaluate version, licensing, roadmap, and annotation/CRD support separately. |
| **NGINX Gateway Fabric** | Separate Gateway API implementation | Evaluate support by Gateway API version/features and deployment requirements separately. |
| **Gateway API** | Standard API/CRD suite, not a dataplane | Must install CRDs and select a Gateway controller. |
| **Envoy Gateway, Traefik, Cilium, Kong, Istio, cloud controllers...** | Distinct implementations | Check each product, version, conformance, and deployment model; never assume equivalence. |

**Lifecycle status as of 29/11/2026:** per Kubernetes SIG Network and the Security Response Committee, the community **Ingress NGINX project reached end-of-maintenance on 24/03/2026**. Existing deployments **do not stop running automatically**, and old images/charts may remain downloadable, yet **no further updates or security patches** are released by that project. This **does not** mean the Ingress API is removed from Kubernetes or that all NGINX-based controllers stopped development.

Primary sources to verify status:

- [Kubernetes: Ingress NGINX retirement](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/).
- [Kubernetes: confirming the 24/03/2026 retirement date](https://kubernetes.io/blog/2026/03/30/kubernetes-v1-36-sneak-peek/).
- [Kubernetes: Ingress API and list of ingress controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/).
- [Gateway API: guide for migrating from Ingress](https://gateway-api.sigs.k8s.io/guides/getting-started/migrating-from-ingress/).

**Critical rule:** exact image, repository, Helm chart, class name, and controller flags are required to identify an implementation. Never pick "another NGINX" just because the `nginx` substring looks familiar.

### 1.4. The Ingress API remains available, yet receives no new features

Kubernetes considers the Ingress API **stable but feature-frozen**, recommending Gateway API for new requirements. "Frozen" **does not mean** all Ingresses are about to be deleted or that Ingress controllers are broken; rather, advanced features rely on implementation-specific annotations/CRDs.

When switching controllers:

- Standard fields `host`, `path`, `backend.service`, and `tls` usually translate more easily.
- Rewrites, canaries, authentication, custom headers, timeouts, WAF, gRPC tuning, upstream TLS, and snippets can **differ completely between controllers**.
- Moving from Ingress API to Gateway API **changes the resource model**; moving from one Ingress controller to another may keep the Ingress object while **breaking annotation semantics**.

There is no "100% drop-in replacement" without verifying your workloads' actual features and security policies.

## 2. Selecting a maintained controller: criteria and evidence

### 2.1. "Running" is not the same as "maintained"

A proxy can keep serving requests for years after a project is archived. That is unacceptable for production: new CVEs, new Kubernetes APIs, aging TLS libraries, unpatched base images, and untested Helm/CRD upgrades accumulate risk.

Distinguish **three states**:

1. **Running:** controller Pods/Deployments are Running; proxies have listeners and endpoints.
2. **Supported:** vendor/community publishes compatible releases and maintains a bug/patch channel for **that specific version**.
3. **Long-term fit:** security response, roadmap, API conformance, Kubernetes CI coverage, HA/upgrades, observability, and operational skill match organizational SLOs.

### 2.2. Technical evaluation rubric

| Criterion group | Evidence to collect | Decision question |
|---|---|---|
| **Lifecycle** | Release notes, release cadence, EOL/deprecation, repo active vs. archived | Will the target version still receive patches across our expected operating window? |
| **Security** | Security advisories, CVE handling, patch SLAs, SBOM/image signing, provenance | Is someone accountable for patching and publishing CVE guidance? |
| **Kubernetes support** | Version compatibility matrix, CRD/webhook/cert requirements | Does the controller support current K8s and the next 1–2 planned upgrades? |
| **Gateway API** | Bundle/CRD version, Standard/Experimental channel, conformance report for exact version/profile | Are our required features **actually** supported by the implementation? |
| **Ingress compatibility** | Ingress API, IngressClass, annotations, CRDs, ConfigMap flags | Can existing route behaviors be preserved? How much must be rewritten? |
| **Network dataplane** | L4/L7 protocols, TLS termination/passthrough, source IP, topology, IPv6, HTTP/2/gRPC/WebSocket | Does the network contract with clients/backends stay intact? |
| **Policy & tenancy** | RBAC, `allowedRoutes`, `ReferenceGrant`, namespace isolation, WAF/auth integrations | Can app teams edit routes without crossing security boundaries? |
| **HA, scale & upgrade** | Replica strategy, leader election, drain, graceful reload, LB health, autoscaling | Do rollouts/upgrades introduce downtime or race conditions? |
| **Observability** | Metrics, request logs, traces, status conditions/Events, audits | Is telemetry sufficient to isolate DNS/TLS/route/backend faults and track SLOs? |
| **Ecosystem & operations** | cert-manager, ExternalDNS, GitOps/Helm, service mesh, vendor support, docs/runbooks | Can ops support 24/7 incidents with existing team skills? |
| **Cost & lock-in** | Licensing, cloud LBs, CPU/memory, commercial tiers, proprietary CRDs/extensions | Do essential features require paid tiers or deep vendor lock-in? |

**Every evaluation must be version-pinned:** "Controller X supports Gateway API" is too vague. Record **controller version + Gateway API bundle/channel + Kubernetes version + supported features + installation method**. A feature may exist only in a newer release, a specific profile, or behind a feature flag.

### 2.3. Gateway API conformance does not mean all features are identical

Gateway API defines **conformance profiles** and **Core/Extended** feature sets. Conformance reports and docs distinguish:

- Standardized behaviors tested for high portability.
- Extended features the implementation **claims to support and tests**.
- Features not yet standardized or supported only via **custom extensions/CRDs**.
- Experimental channel capabilities that may break compatibility; use Standard channel by default for stability.

Evaluation commands:

~~~bash
# Read-only; requires cluster with Gateway API CRDs and matching RBAC
kubectl get gatewayclasses.gateway.networking.k8s.io

# Some controllers publish supported features inside GatewayClass status
kubectl get gatewayclass CLASS_NAME -o yaml
~~~

Inspect `status.conditions` and `status.supportedFeatures` if populated by the implementation. **An Accepted GatewayClass does not prove a specific HTTPRoute/Filter will work properly**; pair conformance reports with live testing.

References:

- [Gateway API: implementations list](https://gateway-api.sigs.k8s.io/docs/implementations/list/).
- [Gateway API: conformance & support levels](https://gateway-api.sigs.k8s.io/docs/conformance/).
- [Gateway API: release channels and versioning](https://gateway-api.sigs.k8s.io/docs/concepts/versioning/).

### 2.4. Candidate categories for evaluation rather than declaring a "best controller"

Options to include in an **evaluation shortlist**, not universal prescriptions for every cluster:

| Candidate group | When worth evaluating? | What to verify specifically |
|---|---|---|
| Cloud / managed Kubernetes integrated controllers | Want to leverage provider LB, IAM, certs, telemetry, and support | API scope, cloud quotas, pricing, source IP, health checks, multi-cluster, portability. |
| Proxy-based Gateway controllers (Envoy Gateway, NGINX Gateway Fabric, Traefik...) | Want Gateway API model and flexible L7 capabilities | Exact version conformance, CRD/policy extensions, TLS, resource footprint, annotation migration. |
| CNI-integrated controllers (e.g., Cilium Gateway support) | Already operating that CNI and wanting unified dataplane/observability | CNI/BPF prerequisites, LB exposure, node networking, Gateway API bundle, feature gaps. |
| Actively maintained Ingress controllers | Want to minimize API churn and keep Ingress objects during transition | Annotation compatibility, support lifecycle, security, future path to Gateway API. |
| Service mesh / API gateway controllers | Need complex mTLS, auth, traffic policies, or cross-service governance | Ingress-vs-mesh boundaries, proprietary features, complexity, operational overhead. |

Never choose solely based on "uses the same NGINX/Envoy engine" because **config translation, release trains, and features** can differ completely. Platform teams must verify maintenance status at decision time.

## 3. Inventorying migration scope before picking a path

### 3.1. Inventory infrastructure, API resources, and live traffic

Do not just count Ingress objects. Inventory **everything handling live traffic**:

| Category | Data required | Why it matters? |
|---|---|---|
| Cluster/namespaces | K8s version, CNI, nodes/zones, service exposure, tenancy | Dictates controller compatibility and LB exposure model. |
| Controller instances | Namespace, Deployment/DaemonSet, image digest/version, Helm release/chart, flags, RBAC, webhooks | Identifies the **real** controller, watch scope, and config change risks. |
| Classes | `IngressClass`, legacy annotations, default class, `GatewayClass` | Prevents two controllers grabbing the same object or dropping routes. |
| Ingresses/routes | Host, path, `pathType`, backend, port, TLS, rewrite, canary, timeouts, auth | Determines 1:1 mapping vs. redesign. |
| CRDs/vendor extensions | `VirtualServer`, `Middleware`, `KongPlugin`, filters, snippets, policy objects | May need manual mapping or behavior changes. |
| Network & DNS | External IP/LB, public/private DNS, TTL, CDN/WAF, source IP, NAT, allowlists | Shifts traffic to the right address without breaking IP allowlists. |
| PKI & security | Cert issuers, secrets, TLS policies, ciphers/HTTP versions, mTLS, WAF, identity | Prevents broken cert renewals, security downgrades, or wrong SNI. |
| Observability | Request rate, latency, 4xx/5xx, access logs, traces, health metrics | Establishes baselines and canary/rollback gates. |
| SLAs/owners | App owners, SLOs, peak traffic, RTO/RPO, rollback owners | Drives migration order and accountability. |

**An Ingress resource without `ingressClassName`** may be handled by a default class or watched by a legacy controller via flags. Some controllers still honor the **legacy annotation `kubernetes.io/ingress.class`**. Inspect each controller's real config instead of assuming from YAML who serves the route.

### 3.2. Read-only inventory commands

~~~bash
kubectl config current-context
kubectl version

# List Ingresses, IngressClasses, and Gateway API resources if installed
kubectl get ingress -A
kubectl get ingressclass
kubectl get gatewayclass
kubectl get gateways.gateway.networking.k8s.io -A
kubectl get httproutes.gateway.networking.k8s.io -A

# EndpointSlices and Services in an authorized app namespace
kubectl -n NAMESPACE get services,endpointslices
kubectl -n NAMESPACE describe ingress INGRESS_NAME
kubectl -n NAMESPACE get ingress INGRESS_NAME -o yaml
~~~

Gateway API commands report "the server doesn't have a resource type" when CRDs **are not installed**: record that as an inventory finding, **not** a cluster failure. Cluster-wide `-A` listings or reading controller configs may require broader permissions; if `Forbidden`, request the inventory from platform admins instead of elevating privileges.

To **specifically detect the community Ingress NGINX project**, you can check:

~~~bash
# Suggested Kubernetes selector; not guaranteed to catch custom-labeled installs
kubectl get pods -A -l app.kubernetes.io/name=ingress-nginx
~~~

If no Pods match, **you cannot yet prove Ingress NGINX isn't running**: labels, namespaces, and deployment methods may be customized. Verify manifests, Helm releases, image repositories, and controller owners per permissions. Never use this check to delete controllers blindly.

### 3.3. Mapping a route's full behavior, not just host/path

Suppose an existing Ingress contains:

~~~yaml
metadata:
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /$2
    nginx.ingress.kubernetes.io/proxy-body-size: "20m"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "120"
~~~

This is an **identifying snippet** for community Ingress NGINX, **not a complete manifest to apply**. A new controller might:

- Offer standard `HTTPRoute` filter equivalents for **certain** rewrite patterns.
- Require custom policy CRDs or global ConfigMaps for body size/timeouts.
- Lack equivalent regex capture-group rewrite semantics.
- Silently ignore old controller annotations **without raising an Ingress YAML error**.

Therefore, changing `ingressClassName` on an Ingress to a new class and seeing `kubectl apply success` **does not prove the route preserved its behavior**.

## 4. Building a feature compatibility matrix — a non-negotiable step

### 4.1. Classifying mapping results

Assign **one** of four statuses to every current route/feature:

| Status | Meaning | Acceptance criterion |
|---|---|---|
| **Equivalent** | Standard field or target feature delivers matching behavior | Live tests prove identical request → expected response/policy. |
| **Nearly equivalent** | Feature exists yet defaults, precedence, status codes, or edge cases differ | App owner signs off on deltas in writing; regression tests added. |
| **Requires extension** | Needs vendor-specific CRD, policy, or plugin | Has clear owner, pinned version, upgrade tests, and lock-in exit plan. |
| **Unsupported** | No satisfactory equivalent exists or controller lacks support | **Blocks migration** for that route until redesigned first. |

Add columns for **priority (P0/P1/P2)**, **doc source**, **target manifest**, **test cases**, **approver**, and **staging verification status**. Never mark "equivalent" simply because two products use the same feature name.

### 4.2. Reference feature matrix

| Existing feature | Ingress/legacy expression | Gateway API or replacement direction | What to test |
|---|---|---|---|
| Host-based routing | `spec.rules[].host` | `Gateway.listeners[].hostname`, `HTTPRoute.hostnames` | Host match, wildcards, listener intersection, default route. |
| Prefix/exact paths | `pathType: Prefix/Exact` | `HTTPRoute.matches.path.type` and `value` | Path segments, slashes/trailing slashes, casing, escaped chars. |
| Header/query matches | Custom annotation/CRD | `HTTPRoute` matches with headers/queries if supported | Rule precedence, URL encoding, duplicate headers/params. |
| HTTP→HTTPS redirect | Ingress annotation/global setting | `HTTPRoute RequestRedirect` or listener/controller redirect | 301/302/307/308, preserving method/body/query. |
| URL rewrite | `rewrite-target`, regex, snippets | `HTTPRoute URLRewrite` within standard scope; regex may be absent | Prefix capture, regex, slashes, escaping, upstream path. |
| Custom request/response headers | Annotations/snippets | `HTTPRoute` header modifier filters if supported | Append/set/remove headers, duplicates, security headers. |
| Weighted canary/split | Canary annotations | `HTTPRoute.backendRefs[].weight` or controller mechanism | Sticky sessions, traffic distribution, zero weight, cookie routing. |
| TLS termination | `spec.tls.secretName` | `Gateway.listeners[].tls.certificateRefs` | SNI, SAN, chain, auto-renewal, min TLS version/ciphers. |
| TLS passthrough | Controller flag/annotation | Gateway listener/`TLSRoute` if supported by implementation | SNI routing, backend certs, TCP routing, client IP. |
| gRPC / HTTP/2 | Annotations, protocol flags | `HTTPRoute`/`GRPCRoute` per implementation and conformance | End-to-end HTTP/2, streaming, status/trailers, timeouts. |
| WebSocket/SSE | Proxy defaults/annotations | Gateway/dataplane HTTP behavior | Upgrade headers, idle/read timeouts, long-lived connections. |
| Request body limit | ConfigMap/annotation | Controller-specific policy or documented feature | 413 response, streaming uploads, changed default limit. |
| Rate limiting | Annotation/module/plugin | Implementation policy, Gateway extension, external rate limiter | Bursts, key identity, multi-replica consistency, 429s. |
| Basic/OIDC/external auth | Annotations/snippets/custom CRD | Policy plugin/service integration, extension; not core fields | 401/403, redirects, headers, token propagation, fail-open/closed. |
| WAF, bot protection | Separate product/plugin | Vendor integration/edge WAF or API gateway | Block/detect modes, false positives, audits, licensing. |
| IP allowlist | Source ranges/annotations | Gateway policy/edge firewall/ACL | `X-Forwarded-For`, proxy hops, IPv6, real client IP. |
| Backend mTLS/TLS verification | Custom config | Backend TLS policy/extension when supported | CA, hostname, client certificates, rotation, upstream trust. |
| Session affinity | Cookie/consistent hash settings | Product implementation policy/extension | 5xx when pods churn, cookie semantics, distribution. |
| Retries / timeouts | Per-route annotations & controller defaults | `HTTPRoute` policies/filters/extensions per version | Timeout budgets, idempotency, retries after partial responses. |
| Custom error pages/default backend | Global controller config | Catch-all Gateway listener/route or product policy | 404/503 behavior, host mismatches, route conflicts. |
| TCP/UDP and raw TLS | Controller CRDs/ConfigMap | `TCPRoute`/`UDPRoute`/`TLSRoute` per Gateway API version, channel, support | Route API version, LB exposure, protocol support, SNI. |
| PROXY protocol, source IP | LB/controller flags | LB/proxy-specific settings | Client IP, XFF, trusted proxies, anti-spoofing. |
| Certificate automation | cert-manager annotations/Ingress-shim | cert-manager Gateway integration or dedicated pipeline when supported | Issuer, Secret owner, renewal, HTTP-01/DNS-01 challenges. |

**Version warning:** Gateway API evolves across release channels. Always verify which resources/fields belong to **Standard** vs. **Experimental** and whether your controller implements them at the exact CRD/controller version. Never infer from "Gateway API has feature X" that every GatewayClass in your cluster supports X.

### 4.3. Match precedence can shift

Example routes:

~~~text
Host: shop.example.test
PathPrefix: /api
Exact: /api/health
Fallback: /
~~~

Test specifically:

- `/api`, `/api/`, `/api/v1`, `/apix`.
- Trailing slashes, URL-encoded slashes, query strings.
- Overlapping hosts/paths across multiple routes attached to one Gateway.
- Differences between Ingress `ImplementationSpecific` and standard `HTTPRoute` matching.
- Root prefix rewrites; whether redirects drop queries or alter HTTP methods.

Many migration bugs come from **edge-case behavior differences** rather than rejected resources. If the legacy system relied on regex or custom annotations, switching to standard `PathPrefix` can change which route matches.

### 4.4. Raw NGINX snippets need special handling

Annotations such as `nginx.ingress.kubernetes.io/configuration-snippet`, `server-snippet`, or equivalents may hide:

- Inserting/stripping request headers.
- Custom rewrites, auth, or redirects.
- Proxy timeout/buffer tuning.
- TLS/cipher overrides.
- Lua/NGINX logic with no direct Gateway API field equivalent.

These are **high-risk items**: they can introduce multi-tenant vulnerabilities, rely on NGINX execution order, or embed security logic hard to port. Never copy snippet strings blindly into a same-named annotation on a new controller. Replace with standard fields or schema-validated policies wherever possible; otherwise isolate as explicit extensions with security testing.

### 4.5. Default differences can cause failures even with matching manifests

Examples when swapping controllers:

| Potential default difference | Easily missed impact |
|---|---|
| HTTP→HTTPS redirect 301 vs. 308 | Clients may switch POST methods or redirect differently than expected. |
| Upstream keepalive and idle timeouts | WebSocket/SSE/gRPC streams drop or latency climbs. |
| Lower max body size | File uploads fail with 413 even though the route is Ready. |
| Different `X-Forwarded` header trust | Client IP, auth/audit, or rate limiting breaks. |
| Different default TLS ciphers/protocols | Legacy clients fail TLS handshakes, or security baseline shifts. |
| Different regex matching | URLs hit the wrong backend or return 404. |
| Different retry-on-5xx/timeout defaults | Non-idempotent requests repeat and duplicate side effects. |
| Different health checks/upstream readiness | Unready endpoints get traffic or failovers slow down. |

Capture these differences in **contract tests**, never just YAML diffs.

## 5. Strategic choice: keep Ingress API or move to Gateway API?

### 5.1. Two valid paths with different trade-offs

| Path | When to consider? | Required work |
|---|---|---|
| **A. Keep Ingress API, switch to a maintained controller** | Prioritize minimal API churn; many existing charts/apps emit Ingress; routes are straightforward | Run new controller under a separate IngressClass, map all annotations/flags/CRDs, verify behavior and lifecycle. |
| **B. Migrate to Gateway API + Gateway controller** | Want richer standard expressiveness, platform/app permission split, modern long-term architecture | Install compatible Standard CRDs, pick GatewayClass/controller, convert Ingress→Gateway/HTTPRoute/policies, test feature conformance. |

No rule **forces** every organization to convert all Ingress resources to Gateway API overnight. However, an **unmaintained** controller demands an immediate risk-mitigation plan via whichever path can be operated safely. Meanwhile, Gateway API should be seriously evaluated for new systems.

### 5.2. What a decision record should capture

A minimal **Architecture Decision Record (ADR)**:

~~~text
DECISION ID: EDGE-CTRL-2026-01
Cluster / Kubernetes version: <fill per environment>
Current controller + image/chart versions: <verified>
Reason for change: security EOL / K8s upgrade / feature need
Candidate A: maintained Ingress controller version ...
Candidate B: Gateway controller version ...
Gateway API CRD bundle/channel: ...
Required features: host/path/TLS/redirect/auth/...
Gap matrix: 4 fully mapped, 2 changed, 1 extension, 1 blocked
Pilot apps: low-risk routes with active owners
SLO/error budget and rollback: <fill actual thresholds>
Sign-off: platform, security, app owner
Review date: <specific date>
~~~

Numbers above illustrate **format only**, not a real controller evaluation. Update the decision whenever controller, Kubernetes, or Gateway API versions change.

### 5.3. Stop-gates before migrating

Halt migration for a route if any of the following hold:

- **No owner** confirmed critical route behavior.
- Current auth/WAF/mTLS lacks a **tested equivalent**.
- Unclear how TLS/SNI, client IP, and allowlists will be preserved.
- Target controller lacks a clear security patch/upgrade path.
- No tested way to **roll back** from the new DNS/LB/route to the old one within an acceptable window.
- Missing baseline 4xx/5xx/latency metrics or inability to tell which dataplane served a request after switching.
- Two controllers watching the same resource/entrypoint without clean isolation, risking race conditions.

Choosing a controller is an **infrastructure and security decision**, not swapping an image tag in Helm values.

## 6. Running controllers side by side for zero-disruption migration

### 6.1. Clear ownership separation

A cautious dual-run architecture:

~~~mermaid
flowchart LR
    Client["Client"]
    DNS["DNS / LB cutover<br/>intentional switch"]
    Old["Old controller & dataplane<br/>IngressClass=legacy"]
    New["New controller & dataplane<br/>GatewayClass=target"]
    S["Shared backend Service"]
    P["Application Pods"]
    Client --> DNS
    DNS -->|"current traffic"| Old --> S
    DNS -.->|"canary traffic after acceptance"| New --> S
    S --> P
~~~

During **dual-run**, the new controller runs with an **independent address/endpoint**, never claiming production DNS, LBs, ports, or the default IngressClass. Test Host headers/SNI directly against the new endpoint before touching DNS.

Items to isolate:

1. Separate **IngressClass/GatewayClass** with `spec.controller`/`controllerName` matching the exact controller.
2. Watch namespace selectors, controller flags, Service/LoadBalancer IPs, node ports, and listeners designed to avoid collisions.
3. Prevent two controllers from **reconciling the same Ingress simultaneously** (especially classless/default Ingresses or legacy annotations).
4. Prevent the new controller from **updating public DNS** via ExternalDNS or altering cloud LBs before cutover.
5. Keep webhooks/CRDs/RBAC for both controllers cleanly scoped, owned, and versioned.
6. Point target routes to the **same backend Services** where appropriate; for stateful backends, ensure tests do not generate duplicate writes.

### 6.2. Caution with default IngressClass

`IngressClass` is a **cluster-scoped** resource. Class names identify the handling controller. A cluster should have **at most one default IngressClass** per policy; multiple defaults can cause classless new Ingresses to be rejected at admission. Never flip `ingressclass.kubernetes.io/is-default-class` just to "try the new controller."

**Illustrative** example—does not create a controller:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: target-example
spec:
  controller: example.com/maintained-ingress-controller
~~~

**`example.com/maintained-ingress-controller` has no real controller behind it** unless a specific implementation uses that exact identifier. In labs, obtain `spec.controller` from your installed controller's docs; never create a dummy IngressClass and conclude routing is broken.

### 6.3. GatewayClass is also cluster-scoped

Gateway controllers may pre-create one or more `GatewayClass` objects or require admins to create them per vendor docs. Never assume merely having the `GatewayClass` CRD means a controller exists.

~~~bash
kubectl get gatewayclass
kubectl get gatewayclass GATEWAY_CLASS_NAME -o yaml
kubectl get ingressclass
kubectl get ingressclass INGRESS_CLASS_NAME -o yaml
~~~

In `GatewayClass` status, check `Accepted`, `observedGeneration`, and `supportedFeatures` if published. Never edit `status` manually or create a second GatewayClass with the same `controllerName` on a shared cluster without review.

### 6.4. Four cutover techniques and control scopes

| Technique | Benefits | Risks / checks needed |
|---|---|---|
| **DNS switch** to new LB | Clean endpoint isolation, reversible at DNS if supported | TTL/caching, long-lived connections, CDN/secondary DNS, TLS, IP allowlists. |
| **LB/edge weighted split** in front of both dataplanes | Controlled canary ratios if LB supports it | Sticky sessions, client IP, health checks, SNI, actual weight algorithm. |
| **Switch `IngressClass` per route** | Handy when two Ingress controllers share the same API | Annotations aren't preserved; two controllers may fight over status/LB unless classes are cleanly isolated. |
| **Replace Ingress with Gateway-attached `HTTPRoute`** | Isolates target routes cleanly in Gateway API | Gateway/listeners must be Ready; matching/filters may differ; DNS must point to the new endpoint. |

When cutting over via DNS, **never assume a 30-second TTL moves all clients in 30 seconds**: intermediate resolvers and connection pools can keep using the old address much longer.

### 6.5. Avoiding "double exposure" during dual-run

When two dataplanes expose the same app simultaneously, risks include:

- Incomplete certs or WAF/auth policies on the new endpoint creating an unintended **bypass path**.
- Public health checks exposing unprotected admin endpoints.
- Old and new CDN/LBs differing on `X-Forwarded-For`/PROXY protocol, corrupting client IPs.
- Test clients sending side-effecting requests to both endpoints and duplicating data.
- Both endpoints resolving for the same host/path without telemetry separating which served which traffic.

Canary endpoints need production-grade TLS/auth/firewalls or strict IP/identity restrictions; never treat "it's just for testing" as a reason to drop security.

## 7. Phased migration plan with verification gates

### 7.1. Six-stage model

~~~mermaid
flowchart LR
    A["0. Inventory & risk assessment"]
    B["1. Select target & compatibility matrix"]
    C["2. Staging / contract tests"]
    D["3. Dual-run / shadow validation"]
    E["4. Observed canary / cutover"]
    F["5. Stabilize & decommission"]
    R["Gate-triggered rollback"]
    A --> B --> C --> D --> E --> F
    C -.->|"Fail"| B
    D -.->|"Fail"| B
    E -.->|"Error budget breached"| R
    R --> D
~~~

| Stage | Key activities | Gate to advance |
|---|---|---|
| **0. Risk & inventory** | List controllers, routes, TLS, annotations, owners, SLOs, EOL/CVEs | Zero unowned routes or unclear serving paths. |
| **1. Candidate & mapping** | Pick target with active lifecycle, conformance reports, feature matrix | Zero P0 features marked "Unsupported." |
| **2. Staging** | Deploy test controller, pinned CRDs, test routes/Secrets; contract tests | DNS/TLS/HTTP/security/observability pass with synthetic data. |
| **3. Dual-run** | Old and new controllers on separate classes/LBs; live tests to new address | Target Ready, zero route conflicts, certs/health/logs verified. |
| **4. Cutover** | Shift small route cohorts via DNS/edge split/class per design | SLO/error budgets stay within gates; rollback remains viable. |
| **5. Stabilize & retire** | Soak across DNS TTLs and traffic cycles; decommission old controller after verification | Confirmed zero remaining traffic, resources, or dependencies; backups and sign-off complete. |

Every gate needs an accountable owner. **Never start by deleting the old controller** or flipping every `Ingress.spec.ingressClassName` at once.

### 7.2. Ordering routes by risk

A sensible rollout sequence:

1. **Simple:** host + path prefix + backend Service, standard TLS, no custom auth/WAF; ideal pilot candidates.
2. **Standard TLS:** HTTPS, redirects, cert-manager, multiple hosts/wildcards; verify SNI, chains, and renewals.
3. **Advanced L7 behavior:** rewrites/regex, custom headers, body limits, gRPC, WebSockets, SSE, caching.
4. **Security-critical:** external auth, OIDC, mTLS, WAF, allowlists, audit headers, rate limits.
5. **Stateful/long-lived clients:** long-running streams, large uploads, session affinity, strict API backward compatibility.

Do not rank purely by YAML complexity. A simple YAML route handling high-SLO payment traffic still needs tighter migration windows and canary gates than a heavily annotated low-traffic route.

### 7.3. Contract tests across every layer

| Layer | Evidence required | Test sample |
|---|---|---|
| API/admission | Manifest accepted, right GatewayClass/controller | `kubectl apply --dry-run=server`, `Accepted`/`ResolvedRefs` conditions |
| Route matching | Host/path/header/query accurate | Requests to every route and default 404; test trailing slashes. |
| Dataplane | Gateway has address and is programmed | `Programmed`, LB health, requests to test endpoint. |
| Backend | Ready Service/EndpointSlice/Pods | Verify ports, targets, app responses, circuit paths. |
| TLS | SAN/SNI/CA/min TLS version, cert rotation | HTTPS with real hostname, never `--insecure`. |
| Security | Auth/WAF/rate limits/IP allowlists/mTLS | Test allowed/blocked, invalid tokens, throttled bursts. |
| Performance | RPS, p95/p99 latency, 5xx, retries, CPU/memory | Load/stress **in staging** within approved budgets. |
| Resilience | Controller Pod restart, proxy rollout, node drain | Simulate in test cluster; measure connection resets and recovery. |
| Operations | Logs, metrics, dashboards, alerts, rollback | On-call locates exact controller and backend Pod in seconds. |

**Do not test HTTP 200 alone.** Also verify expected 301/302/307/308 redirects, 401/403 denials, 404/413/429 responses, and upstream failure behavior per app contract.

### 7.4. When to use automated conversion tools?

Projects like [`ingress2gateway`](https://github.com/kubernetes-sigs/ingress2gateway) can help translate parts of Ingresses/annotations/CRDs into Gateway API resources per implemented providers. Treat it as a **draft/suggestion generator**, not an equivalence compiler:

- Verify the **exact release** and CLI flags via `--help` for your version; provider names and flags may change.
- Audit **unsupported** annotations and CRDs; never let security policies vanish silently.
- Compare every generated `HTTPRoute`/`Gateway` against your feature matrix; review with engineers who know the app.
- Run contract tests in a lab covering hosts, paths, timeouts, and certs.
- Never let a tool **write straight to production** solely because the generated YAML is valid.

Official Gateway API docs cover both manual and automated migration while noting tools **do not solve live cutovers** or all implementation-specific differences: [Migrating from Ingress](https://gateway-api.sigs.k8s.io/guides/getting-started/migrating-from-ingress/), [Ingress-NGINX migration guide](https://gateway-api.sigs.k8s.io/guides/getting-started/migrating-from-ingress-nginx/).

### 7.5. DNS cutovers must account for caching

Suppose `api.example.test` has an A record pointing to the old LB. Even when lowering TTL before cutover, remember:

- TTL is a **DNS cache hint**, not a deadline forcing all active traffic to switch.
- Intermediate resolvers, HTTP keep-alive, gRPC streams, CDNs, and app DNS caches hold old paths longer.
- During transition, traffic hits **both old and new LBs**; observability must distinguish them.
- If backends hold session/local state, clients switching proxies may lose affinity or hit different topologies.
- DNS rollback faces the exact same cache lag; keep the old controller alive long enough with a recovery runbook.

Never drop TTL minutes before cutover expecting every resolver to refresh immediately. Plan TTL reductions well ahead, verify against permitted resolvers, and account for edge proxies/CDNs.

### 7.6. SLO gates, canaries, and rollbacks backed by data, not gut feel

Capture a **baseline** on the old route before canarying:

- RPS and success rate per host/path/method.
- HTTP 4xx/5xx broken down by failing tier (edge/proxy/backend).
- p50, p95, p99 latency; TCP/TLS handshake failures.
- Retry counts, upstream connection errors, open connections, active streams.
- Cert renewal rates, auth failures, rate-limit triggers, WAF blocks.
- Resource usage, readiness, proxy restarts, LB health.

**Illustrative** gate template—replace with real SLOs/error budgets:

~~~text
Pilot: single route handling non-sensitive data
Traffic split: 1% -> 5% -> 25% -> 100% across observation windows
Every step: app owner + platform + security review dashboards together
Roll back when:
  - 5xx/timeouts exceed organization-defined thresholds
  - p99 latency breaches SLO limit
  - TLS/Host/auth/WAF regression occurs
  - data/audits break or trace correlation is lost
  - old rollback endpoint health degrades
~~~

These percentages **are not Kubernetes mandates**. If your environment lacks weighted splitting, never invent fragile DNS tricks to achieve 1%; use dedicated canary groups, header-based testing, or per-app route switching.

## 8. Example: migrating a basic Ingress to Gateway API

### 8.1. Shared backend: Deployment and Service

In namespace `ingress-gateway-lab`, a Deployment serves HTTP via Service `demo-web:80`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: ingress-gateway-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: ingress-gateway-lab
spec:
  type: ClusterIP
  selector:
    app: demo-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

This is a lab workload, **not automatically exposed externally**. The Service selector matches Pods by label, and Kubernetes manages EndpointSlices as backends pass readiness.

### 8.2. Ingress API version

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-web-old
  namespace: ingress-gateway-lab
spec:
  ingressClassName: example-ingress-class
  rules:
    - host: app.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-web
                port:
                  number: 80
~~~

`example-ingress-class` is a **syntactically valid placeholder**, **not** a guarantee such an IngressClass/controller exists. Before deploying, substitute a class **verified on your lab controller**. If the cluster lacks an Ingress controller, creating this object may succeed yet produce **no dataplane serving requests**.

`app.example.test` is a sample domain requiring no real DNS changes. TLS is omitted in this introductory route because the first goal is verifying `host` + `path` + Service backend matching.

### 8.3. Gateway + HTTPRoute version

Here, platform provides an **existing GatewayClass** and the application team creates Gateway/HTTPRoute inside the lab namespace:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
  namespace: ingress-gateway-lab
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: http
      hostname: app.example.test
      protocol: HTTP
      port: 80
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-web-new
  namespace: ingress-gateway-lab
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: http
  hostnames:
    - app.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: demo-web
          port: 80
~~~

**`example-gateway-class` is also only a placeholder**: replace it with the real `GatewayClass.metadata.name` of your target controller. Gateway API CRDs and controller must already be installed per platform procedures; creating schema-valid Gateway/HTTPRoute **does not** guarantee the Gateway receives an address or gets programmed.

In this sample:

- `Gateway.gatewayClassName` selects the Gateway controller implementation.
- `listener` serves HTTP port 80 for hostname `app.example.test`.
- `allowedRoutes.namespaces.from: Same` allows only routes in the **same namespace as the Gateway** to attach, reducing the risk of untrusted namespaces claiming the hostname.
- `HTTPRoute.parentRefs` binds to the right Gateway/listener `http`.
- `HTTPRoute.hostnames` and `matches.path` express route matching.
- `backendRefs.name` and `port` reference **Service `demo-web` in the same namespace**; the app won't be selected by Pod labels alone if the Service is misconfigured.

### 8.4. TLS differences

Ingress configures TLS inside `Ingress.spec.tls[]`, whereas Gateway API normally places TLS termination on the **Gateway listener**:

~~~yaml
# Illustrative HTTPS Gateway listener snippet, not a complete manifest.
listeners:
  - name: https
    hostname: app.example.test
    port: 443
    protocol: HTTPS
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: demo-web-tls
    allowedRoutes:
      namespaces:
        from: Same
~~~

Secret `demo-web-tls` must hold a valid certificate for `app.example.test` in the namespace permitted by Gateway reference rules and controller rights. Never embed real private keys in lab text. **Never assume** a migration tool copies Secrets, creates cert-manager issuers, or preserves HTTP-01/DNS-01 renewal flows. Cross-namespace Secret refs, if used, must satisfy Gateway API/controller rules, potentially needing a `ReferenceGrant` in the target namespace.

### 8.5. Controlled cross-namespace references

Gateway API separates platform and app teams, requiring clarity on two independent rules:

1. **Route in namespace B attaches to Gateway in namespace A:** the Gateway listener's `allowedRoutes` must permit that route kind/namespace.
2. **Route in namespace B references Service in namespace C:** namespace C's owner normally must issue a `ReferenceGrant` consenting to the reference.

**Analysis-only** example:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-team-b-to-backend
  namespace: backend-team
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: team-b
  to:
    - group: ""
      kind: Service
      name: shared-api
~~~

Before applying, check which **`ReferenceGrant` API version** your cluster CRDs serve (e.g., `v1beta1` in current bundles) and never apply without approval from the `backend-team` namespace owner. `ReferenceGrant` belongs in the **target resource's namespace**, not as a self-granted permission from the caller's namespace. Never create a wide grant covering all Services when only one backend is needed.

Source: [Gateway API security model](https://gateway-api.sigs.k8s.io/docs/concepts/security/).

## 9. Safe lab: evaluating controllers and testing parallel routes

### 9.1. Scope and prerequisites

The lab uses namespace `ingress-gateway-lab` in two tiers:

- **Tier A — read-only and internal app:** identify existing controllers/classes, deploy a Deployment + ClusterIP Service if permitted; test backend via `kubectl port-forward`.
- **Tier B — test Ingress/Gateway in lab:** only when an **active lab controller**, compatible Gateway API CRDs, and clear permissions exist; replace class placeholders with real values before applying.

**Never** install cluster-scoped controllers/CRDs, change the default IngressClass, edit public DNS, create public LBs, touch production Ingresses, or escalate privileges just to finish the lab. If no controller exists in the environment, still study the manifests and run read-only/dry-run checks.

### Step 1 — Confirm cluster and capabilities

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

# If permitted to read cluster-scoped resources
kubectl get ingressclasses
kubectl get gatewayclasses

# May report missing resource types if Gateway API CRDs are absent
kubectl api-resources --api-group=gateway.networking.k8s.io
~~~

Record:

~~~text
Cluster context: ...
Kubernetes version: ...
Permitted IngressClass: ...
Permitted GatewayClass: ...
Gateway API resources / versions: ...
Controller owner/supported version: ...
Lab traffic exposure: internal-only / approved lab LB
~~~

Never assume `GatewayClass.status.Accepted=True` is enough: confirm controller deployment/Service address existence and safe traffic-isolation rights.

### Step 2 — Create a dedicated namespace when permitted

~~~bash
kubectl create namespace ingress-gateway-lab
kubectl auth can-i create deployments.apps -n ingress-gateway-lab
kubectl auth can-i create services -n ingress-gateway-lab
kubectl auth can-i create ingresses.networking.k8s.io -n ingress-gateway-lab
~~~

If namespace creation is forbidden, use an assigned lab namespace and update **all manifests/commands**. Never test external routes in namespaces holding shared/production workloads.

### Step 3 — Deploy internal backend

Save the manifests from **Section 8.1** to `backend.yaml`:

~~~bash
kubectl apply --dry-run=server -f backend.yaml
kubectl apply -f backend.yaml
kubectl -n ingress-gateway-lab rollout status deployment/demo-web --timeout=180s
kubectl -n ingress-gateway-lab get pods,services -o wide
kubectl -n ingress-gateway-lab get endpointslices \
  -l kubernetes.io/service-name=demo-web
~~~

If Deployment fails to become Ready, inspect Pod Events, image pulls, resources, and readiness probes. **Never debug Ingress/Gateway while the backend Service is broken.**

### Step 4 — Test backend without external controllers

~~~bash
kubectl -n ingress-gateway-lab port-forward service/demo-web \
  18080:80 --address 127.0.0.1
~~~

From the machine running `kubectl`, in another terminal:

~~~bash
curl -fsS http://127.0.0.1:18080/
~~~

Receiving the default Nginx page verifies the port-forward → backend Pod path—**it does not verify Ingress/Gateway routing**. Stop port-forward with Ctrl+C once done. Never change `--address` to `0.0.0.0` without clear need and permission, as that can expose a debug port.

### Step 5 — Server-validate Ingress and HTTPRoute manifests

Save `Ingress` from Section 8.2 as `ingress-preview.yaml` and `Gateway + HTTPRoute` from Section 8.3 as `gateway-preview.yaml`. Replace class placeholders with **real platform-approved class names** before creating any resources.

~~~bash
kubectl apply --dry-run=server -f ingress-preview.yaml

# Run only if matching Gateway API CRDs exist
kubectl apply --dry-run=server -f gateway-preview.yaml
~~~

Server dry-run validates **schema/admission** yet **does not spin up proxy listeners, verify a controller backs the GatewayClass, assign LB addresses, or test routing**. If the API returns "no matches for kind Gateway/HTTPRoute," stop and note **missing Gateway API CRDs** rather than installing them on a shared cluster.

### Step 6 — Create live routes only when provided a lab endpoint

If the platform provides a test controller with an isolated IngressClass or GatewayClass and creating routes **will not spawn an unplanned public LB**, you can run:

~~~bash
# Apply only objects matching an actually approved lab controller.
kubectl apply -f ingress-preview.yaml

# Only when Gateway API CRDs + lab controller + exposure policy are confirmed.
kubectl apply -f gateway-preview.yaml
~~~

**You do not have to apply both** on one cluster; do so only when scope is safe and real classes exist. In environments without a lab controller, stop after dry-run and study the YAML mappings.

Inspect:

~~~bash
kubectl -n ingress-gateway-lab get ingresses
kubectl -n ingress-gateway-lab describe ingress demo-web-old

kubectl -n ingress-gateway-lab get gateways,httproutes
kubectl -n ingress-gateway-lab describe gateway demo-gateway
kubectl -n ingress-gateway-lab describe httproute demo-web-new
~~~

Gateway commands will fail if CRDs aren't installed or controller isn't allowed; do not blame the backend because a Gateway command failed.

### Step 7 — Test routes with Host headers without editing public DNS

If the lab controller exposes a **reachable address** and an HTTP port 80 listener:

~~~bash
# Replace LAB_LB_ADDRESS with the real IP of the approved test endpoint.
# For HTTP, --resolve overrides client DNS while keeping Host from the URL.
curl --resolve app.example.test:80:LAB_LB_ADDRESS \
  http://app.example.test/
~~~

Do not run the literal placeholder `LAB_LB_ADDRESS`. If the address is a hostname instead of an IP, use `--connect-to` with matching syntax after checking LB routing and client TLS policies.

When testing real HTTPS, the URL hostname must match a valid certificate:

~~~bash
# Use only against an HTTPS Gateway configured with a valid CA-trusted cert.
curl --resolve app.example.test:443:LAB_LB_ADDRESS \
  https://app.example.test/
~~~

**Never use `curl -k` or `--insecure` to pass certificate checks.** If the lab has only an HTTP listener, do not test HTTPS. Note that `app.example.test` is a documentation hostname: real HTTPS testing requires test PKI/infrastructure issuing a client-trusted cert for a permitted hostname.

### Step 8 — Read conditions and verify outcomes

~~~bash
kubectl -n ingress-gateway-lab get gateway demo-gateway -o yaml
kubectl -n ingress-gateway-lab get httproute demo-web-new -o yaml
kubectl -n ingress-gateway-lab get events --sort-by=.lastTimestamp
~~~

Before declaring the route ready, inspect `Gateway.status.conditions`, listener statuses, `HTTPRoute.status.parents[]`, `Accepted`, `ResolvedRefs`, `Programmed` per controller semantics, and `observedGeneration` matching the latest edit.

A Gateway with `Accepted=True` does not mean HTTPRoute was accepted; an HTTPRoute with `Accepted=True` yet `ResolvedRefs=False` still has broken backend refs. Even when all conditions look green, **send real traffic** to the test endpoint and verify HTTP/TLS outcomes.

### Step 9 — Clean up only lab-owned resources

~~~bash
kubectl config current-context
kubectl -n ingress-gateway-lab get deployments,services,ingresses

# Run Gateway API command only if CRDs exist
kubectl -n ingress-gateway-lab get gateways,httproutes
~~~

Only if `ingress-gateway-lab` was created solely by you, **holds no other team's workloads/data**, and has zero production dependencies:

~~~bash
kubectl delete namespace ingress-gateway-lab
~~~

Never delete **shared IngressClasses, GatewayClasses, Gateway API CRDs, Helm releases/controllers, or shared LBs**, since they are cluster-scoped or serve other namespaces. If using a shared namespace provided by platform, delete only the exact objects you created after verifying ownership.

## 10. Troubleshooting runbook during controller migration

### 10.1. Outside-in diagnosis

~~~mermaid
flowchart TD
    A["Client reports failure"]
    B{"Does DNS point to new endpoint?"}
    C["Check DNS/LB/TTL/cache"]
    D{"Do TCP/TLS handshakes succeed?"}
    E["Check listener, firewall,<br/>SNI/cert/CA"]
    F{"Are Gateway/HTTPRoute<br/>accepted by controller?"}
    G["Inspect status conditions,<br/>Events, controller logs"]
    H{"Does Service have Ready endpoints?"}
    I["Check selector,<br/>EndpointSlice, Pods"]
    J{"Is HTTP behavior right?"}
    K["Check matches/filters,<br/>auth/WAF/rewrites"]
    L["Monitor SLOs and continue canary"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"No"| G
    F -->|"Yes"| H
    H -->|"No"| I
    H -->|"Yes"| J
    J -->|"No"| K
    J -->|"Yes"| L
~~~

This is a logical flow; occasionally failures hit multiple layers simultaneously. An HTTP 404 can stem from **no proxy route match**, **backend returning 404**, or a **wrong `URLRewrite`**. Correlate request IDs/logs at the exact dataplane to separate them.

### 10.2. Gateway API conditions to read

| Object/field | Interpretation | Pitfall |
|---|---|---|
| `GatewayClass.status.conditions[Accepted]` | Did the controller accept the class? | Class existing does not mean the controller is healthy. |
| `Gateway.status.conditions[Accepted]` | Was the Gateway spec logically accepted? | Still requires `Programmed` and ready listeners per implementation. |
| `Gateway.status.conditions[Programmed]` | Was dataplane programmed per reported status? | Does not replace synthetic request/health tests. |
| `Gateway.status.listeners[]` | Listener address, `attachedRoutes`, conditions, per-listener status | Route pointing to wrong `sectionName` gets no traffic. |
| `HTTPRoute.status.parents[].conditions[Accepted]` | Did parent/controller accept the Route? | `ParentRef` pointing to wrong namespace/Gateway/listener gets rejected. |
| `HTTPRoute.status.parents[].conditions[ResolvedRefs]` | Are backends/filters/refs valid? | Wrong Service name, wrong port, missing cross-namespace grant. |
| `observedGeneration` | Has controller processed latest generation? | `True` from an older generation does not verify your latest change. |
| `HTTPRoute.status.parents[].controllerName` | Actual controller writing status for the route | Crucial for identifying who owns it when multiple controllers run. |

Check exact condition names and behaviors against your **Gateway API/controller version**. Many statuses update **asynchronously**: immediately after `apply`, updates may not appear yet. Never patch `status` manually to "force Ready."

### 10.3. Safe inspection commands

~~~bash
# Read status; requires matching RBAC permissions
kubectl get ingressclass
kubectl get gatewayclass
kubectl -n NAMESPACE get ingress -o wide
kubectl -n NAMESPACE get gateway,httproute -o wide

kubectl -n NAMESPACE describe ingress INGRESS_NAME
kubectl -n NAMESPACE describe gateway GATEWAY_NAME
kubectl -n NAMESPACE describe httproute HTTPROUTE_NAME

kubectl -n NAMESPACE get gateway GATEWAY_NAME -o yaml
kubectl -n NAMESPACE get httproute HTTPROUTE_NAME -o yaml
kubectl -n NAMESPACE get service,endpointslices
kubectl -n NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

On clusters without Gateway API CRDs, `get gateway/httproute` fails; treat that as an inventory finding, not why a backend Service lost endpoints.

Inspect controller logs from the **actual confirmed controller namespace/deployment**, for example:

~~~bash
# Substitute exact namespace, deployment, and container name if needed
kubectl -n CONTROLLER_NAMESPACE logs \
  deployment/CONTROLLER_DEPLOYMENT --tail=100
~~~

Never guess `ingress-nginx-controller` across every platform; cloud controllers may not even run as an in-cluster Deployment.

### 10.4. Post-migration failure matrix

| Symptom | Hypotheses to check | Appropriate action |
|---|---|---|
| `no matches for kind "Gateway"` | Gateway API CRDs uninstalled or wrong `apiVersion` | Check CRD/version inventory; ask platform to manage CRD lifecycle. |
| GatewayClass not `Accepted` | `ControllerName` mismatch, missing controller, bad config | Check class/status/controller logs and exact version docs. |
| Gateway `Accepted` yet not `Programmed` | LB/proxy/listener unready, cloud/IAM rights, quota | Inspect listener/address/Event status and provider logs. |
| HTTPRoute `Accepted=False` | `parentRefs` or `allowedRoutes` blocks attach, incompatible hostname/listener | Check Gateway namespace, listeners, route kind, conditions. |
| HTTPRoute `ResolvedRefs=False` | Wrong backend name/port, ungranted cross-ns ref, bad filter | Check Service/ReferenceGrant/filter and status reason. |
| Client receives 404 from new proxy | Host/path mismatch, different rewrite, different default route | Test Host header + path edge cases and check access logs. |
| Client receives 503 | No Ready upstream, wrong Service port, unprogrammed proxy, network policy | Check EndpointSlice, Ready Pods, route/backend refs, dataplane logs. |
| TLS certificate mismatch | Wrong SNI/hostname/cert Secret | Check SAN, chain, listener `certificateRefs`, renewal, secret scope. |
| HTTP→HTTPS redirect loop | LB and controller disagree on TLS termination/scheme/XFF | Inspect trusted proxy hops, forwarded headers, redirect policies. |
| 413 on uploads | New proxy has lower default max body size | Compare limits, upload contract, and supported extensions/policies. |
| Flaky gRPC/WebSockets | HTTP/2/upgrade/idle timeouts, LB dropping connections | Test streaming/keepalive/timeouts, health, long-lived connections. |
| 401/403 behavior changed | Auth/WAF/rate-limit policy unmigrated or ordered differently | Compare policies, headers, token scopes, WAF logs; roll back on security drop. |
| Wrong client IP | Different `X-Forwarded-For`/PROXY protocol/SNAT/trusted hops | Inspect edge chain, LB settings, anti-spoofing policies. |
| Route valid yet unreachable from Internet | DNS unswitched, private LB, firewall/NAT, cloud health checks | Inspect DNS/LB endpoints/source ranges instead of blaming backend first. |
| Only one client cohort fails post-cutover | DNS caching, IPv6, SNI/ciphers, connection pooling | Compare resolver/client versions and traffic by target IP. |
| Duplicate writes/side effects during canary | Dual traffic paths or new retry policies repeating requests | Check idempotency, rollout strategy, mirroring; halt if mutating data. |

### 10.5. Separating controller errors from backend errors

Use at least three test checkpoints when isolating issues:

1. **Direct backend via ClusterIP/port-forward in lab:** verify the app serves without ingress.
2. **New proxy/LB via test endpoint with right Host/SNI:** verify routing, TLS, and filters.
3. **Real client path via DNS/CDN:** verify the full edge chain, routing, and security.

If (1) passes while (2) fails, focus on the Gateway/Ingress controller, LB, TLS, ports, and routes. If (2) passes while (3) fails, focus on DNS/CDN/firewalls/client issues. If (1) fails, fix the backend first.

## 11. Designing rollback before switching production

### 11.1. Rollback must be tested ahead of time

A viable rollback plan must define:

- **Who decides to roll back?** On-call/incident commander, app owner, security.
- **Which triggers fire rollback?** TLS failures, auth bypasses, data corruption, 5xx spikes, p99 latency, connection errors, blind telemetry.
- **Exact procedure?** Which LB/DNS/routing layer flips traffic, and to which saved config revision.
- **How long until clients return to the old path?** DNS caching, TTLs, active connections, and pools.
- **Is the old controller still healthy?** Load balancer, certs/Secrets, backends, quotas, and network rules.
- **What else rolls back besides the route?** WAF/auth/headers/CDN, cert-manager, ExternalDNS, IP allowlists.
- **When to clean up the target?** Only after verifying zero active old connections/traffic, never mid-incident before stabilizing.

Often the cleanest rollback simply shifts the **entry path** from the new LB back to the old LB, **without** deleting new routes/Ingresses/CRDs in the middle of an active incident.

### 11.2. Risks of rolling back to an EOL controller

If the old controller is the **unmaintained Ingress NGINX**, reverting to it must be treated solely as a **controlled emergency stopgap** after risk review—never a long-term plan. Security exposure does not vanish when reverting to the legacy traffic path.

Interim mitigations during transition:

- Narrow public exposure and sensitive endpoints.
- Increase anomaly detection and alerts for CVE/attack patterns.
- Minimize how long the legacy controller remains active after verifying the target.
- Prepare an alternate fallback if security policy forbids rolling back to an EOL controller.

Never treat the fact that an old image/chart still pulls as proof it receives security patches.

### 11.3. Sample runbook

~~~text
BEFORE CUTOVER
  [ ] Baseline SLOs and alerts active
  [ ] Target Gateway/Ingress endpoint passed security + contract tests
  [ ] Old controller healthy with spare capacity
  [ ] Recorded old DNS/LB configs, manifests, and revisions
  [ ] Defined thresholds, decision-makers, and soak windows

CANARY
  [ ] Enable pilot traffic to target (using appropriate edge tooling)
  [ ] Compare status codes, latency, certs, auth, logs, traces
  [ ] Monitor traffic across both old and new dataplanes

TRIGGER ROLLBACK IF GATES FAIL
  [ ] Halt canary traffic ramp-up
  [ ] Revert routing/LB/DNS to saved legacy configuration
  [ ] Keep both controllers alive through TTL/cache windows
  [ ] Audit business transactions, auth, and security logs
  [ ] Document incident summary + root cause + missing tests

AFTER STABILIZING
  [ ] Zero requests hitting rolled-back target
  [ ] Implement fix and add matching regression tests
  [ ] Re-deploy only after security/owner sign-off
~~~

This is a **template runbook**, not an automated script. Actual rollback commands depend on DNS provider, LoadBalancer, CDN, Gateway implementation, and GitOps workflow; there is no single universal `kubectl rollback` command across all architectures.

## 12. Security and permission boundaries in the new system

### 12.1. Separating platform and application permissions

A common split:

| Team | Managed resources | Controls |
|---|---|---|
| Platform admin | Gateway API CRDs, controller images/Helm, GatewayClass, LB/edge | K8s/CRD compatibility, patching, RBAC, TLS baselines, capacity, vendor support. |
| Network/security | Gateway listeners, `allowedRoutes`, auth/WAF, external exposure, cert issuance | Domain ownership, cross-namespace rules, source IPs, security guardrails. |
| Application team | HTTPRoutes in assigned namespaces, Services/app backends | Hosts/paths/weights within permitted bounds, ownership, contract tests. |
| SRE/on-call | Dashboards, alerts, runbooks, route rollbacks | Audited traffic shifts, incident response, metric health. |

Never let every namespace attach HTTPRoutes to a public Gateway merely because the CRD permits it. `allowedRoutes` must follow **namespace ownership**, and cross-namespace refs require proper two-way consent.

### 12.2. `allowedRoutes` policy and hostnames

In Section 8's example, `allowedRoutes.namespaces.from: Same` keeps the lab namespace self-contained. On shared Gateways, platform teams can permit selected namespaces via tightly governed namespace selectors.

**Warning:** if users can freely edit labels on their namespaces, they can add themselves to an allowed selector. Prefer platform-managed labels (such as Kubernetes-enforced namespace names) and admission policies locking down namespace label edits.

Host ownership is equally vital: never let two teams declare overlapping critical hostnames/paths without conflict-resolution policies and reviews.

### 12.3. `ReferenceGrant` is not blanket access to every Secret

Cross-namespace references can leak data or grant unintended access if scoped broadly. Grant only:

- Exact permitted source namespace/kind in `from`.
- Exact target kind/name in `to` whenever possible.
- Explicit lifetime/owner and business justification.
- Audits whenever app teams request cross-namespace Secrets/backends.

Gateway API standardizes certain cross-namespace references, yet controllers/vendors may enforce additional authorization models. Never open broad grants just to silence `ResolvedRefs=False`.

### 12.4. Controller version and CRD migration are infrastructure changes

Never casually overwrite older Gateway API CRD manifests with newer ones:

- Check current CRD bundle, `Standard`/`Experimental` channel, stored versions, and upgrade notes.
- Verify target controller supports that CRD version; Standard channel promises compatibility, yet not every feature is implemented everywhere.
- Check conversion webhooks, validating admission, controller CRDs, and `GatewayClass` status.
- Maintain manifest backups and CRD upgrade/rollback plans; consult vendor runbooks for breaking changes.
- Designate one platform team to manage shared CRD lifecycles rather than having multiple Helm charts overwrite CRDs competitively.

These are **cluster-wide** changes; never let individual app teams install CRDs in production.

### 12.5. NetworkPolicy does not replace ingress auth

NetworkPolicy restricts certain Pod/namespace/IP/port flows when enforced by CNI, yet never provides:

- TLS server identity or mTLS client verification.
- JWT/OIDC verification or HTTP authorization.
- Host/path routing, rate limiting, or WAF.
- Distinguishing malicious requests arriving from an allowed IP.

Conversely, Gateway HTTP filters do not replace node/CNI/egress policies. Combine network, TLS, HTTP security, and RBAC/admission layers according to your threat model.

### 12.6. Secrets and certificate lifecycle

When switching controllers, verify:

- TLS Secrets live in the right namespace/owner and reference path.
- Private keys never appear in logs, Git, tickets, or command outputs.
- Issuer/cert-manager/Gateway integrations support the new controller and renewal flows.
- DNS-01/HTTP-01 challenges route through the right endpoint while both controllers run side by side.
- TLS versions/ciphers/HSTS/default redirects do not silently downgrade.
- CA trust and upstream TLS/mTLS if the new controller initiates TLS to backend Services.

Especially with **HTTP-01 certificate challenges**, if DNS/cert-manager still points to the old controller while testing new routes, renewals may fail or behave inconsistently. Never delete old resources/controllers until full issuance and renewal cycles are verified.

## 13. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Ingress API was removed so we must delete every Ingress today." | Ingress API is stable and feature-frozen; specific controllers may be EOL and require verification. |
| "Ingress NGINX being EOL means all NGINX controllers are EOL." | Community `kubernetes/ingress-nginx` differs from other NGINX products/controllers. |
| "A Running controller is still maintained." | Healthy runtime does not prove active security patches or release support. |
| "Gateway API includes a built-in proxy like Kubernetes ClusterIP Services." | Gateway API defines resources; an active controller/dataplane must realize them. |
| "A controller supporting Gateway API supports every field/filter." | Must verify version/profile, `supportedFeatures`, conformance, and target testing. |
| "Changing IngressClass preserves all annotation semantics." | Annotations are usually implementation-specific and silently ignored by others. |
| "Ingress and HTTPRoute path matching always behave identically." | Test `pathType`, prefix/regex, slashes, precedence, and filter behavior. |
| "Gateway `Accepted=True` means all HTTPRoutes are serving." | Check `Programmed`, listener status, `HTTPRoute.status.parents[]`, and live traffic. |
| "`kubectl apply --dry-run=server` proves DNS/LB/TLS work." | It checks validation/admission only; dataplanes must be tested separately. |
| "Having two controllers watch one Ingress is harmless." | Causes config/status contention and unpredictable behavior; isolate classes/watch scopes. |
| "Switching DNS cuts traffic over instantaneously." | TTLs/caches/long-lived connections keep both paths active concurrently. |
| "Migrating the TLS Secret guarantees cert renewal works." | Issuer/challenge/controller integration and routing still need testing. |
| "Proxy/app PDBs guarantee zero downtime during rollouts." | PDBs protect only voluntary evictions; LBs, controllers, node failures, and readiness still matter. |
| "Rolling back just means deleting the new Gateway." | Clients may still hit the new LB; revert entry paths and drain caches cleanly. |
| "Core conformance makes vendor extensions portable." | Only tested standard behavior is portable; extensions require separate evaluation. |
| "Broad ReferenceGrants fix every route error safely." | Opens cross-namespace security holes; scope grants tightly to exact targets. |
| "A new Ingress with valid host/path must have a controller handling it." | Still needs the right class, healthy controller, LB address, and traffic tests. |
| "The new proxy uses the same engine, so client IP/ciphers/timeouts stay identical." | Defaults, translation, and dataplanes can differ; measure and verify. |
| "If 5xx stays low, the security migration succeeded." | Auth, WAF, rate limits, TLS, and access logs must be tested independently. |

## 14. Checklist for safe controller selection and migration

- [ ] Know the **exact running controller**: repo/image/chart, version, EOL status, owner, and watch scope.
- [ ] Identified any deployments using the retired community Ingress NGINX project (if applicable).
- [ ] Maintain a matrix mapping **Kubernetes version ↔ controller version ↔ CRD/API version ↔ support lifecycle**.
- [ ] Verified Gateway API conformance profiles and `supportedFeatures` for the **exact candidate version**.
- [ ] Never assume ExternalName, Ingress, Gateway, GatewayClass, or Service objects spawn dataplanes on their own.
- [ ] Inventoried IngressClasses/defaults/legacy annotations, hosts/paths/TLS, and custom policies/CRDs.
- [ ] Every critical annotation/snippet has a mapping, test case, owner, and compatibility status.
- [ ] WAF/OIDC/mTLS/auth/allowlist/rate-limit rules remain intact across the controller swap.
- [ ] Redirect status codes, URL rewrites, Host/SNI, client IP, body size limits, gRPC/WebSocket/SSE, and timeouts tested.
- [ ] Gateway API CRDs managed via compatible Standard channel with an explicit version upgrade plan.
- [ ] New class/controller has an isolated LB/endpoint without altering default classes or public DNS prematurely.
- [ ] Gateway `allowedRoutes`, cross-namespace `ReferenceGrant`, and RBAC/admission enforce least privilege.
- [ ] Backend Services/EndpointSlices/Pod readiness healthy before testing ingress.
- [ ] Tested against new endpoints **without `--insecure`**, isolating DNS/TCP/TLS/HTTP/backend layers.
- [ ] Baseline dashboards covering request rates, latency, 4xx/5xx, auth failures, TLS errors, and proxy resources.
- [ ] Clear canary/traffic shift and rollback gates defined—never declaring success right after applying API objects.
- [ ] Accounted for DNS TTLs, connection pools, long-lived streams, source IPs, and allowlists across both paths.
- [ ] cert-manager/ExternalDNS/CDN/WAF and certificate renewals verified during dual-run.
- [ ] Old controller retired only after proving zero remaining routes, traffic, cert flows, or dependencies.
- [ ] On-call staff assigned for the migration window with per-component incident runbooks.

## 15. Self-check questions

1. How does a stable Ingress API differ from a maintained Ingress controller?
2. Why does the retirement of community Ingress NGINX **not mean** every NGINX ingress controller is EOL?
3. How do `IngressClass.spec.controller` and `GatewayClass.spec.controllerName` select implementations?
4. Is `GatewayClass` reporting `Accepted=True` enough to know a specific HTTPRoute is serving real traffic?
5. What are Gateway API Core/Extended conformance profiles, and why read the report for the **exact version**?
6. Why don't rewrite/timeout/auth annotations carry over automatically when changing `ingressClassName`?
7. How should a compatibility matrix distinguish "equivalent," "nearly equivalent," "requires extension," and "unsupported"?
8. What failure can an `ImplementationSpecific` Ingress path cause when converted to HTTPRoute `PathPrefix`?
9. When switching HTTP→HTTPS redirects from 308 to 301, why test POST/PUT clients?
10. How do `Gateway.listeners[].allowedRoutes` and `ReferenceGrant` differ in cross-namespace permission control?
11. Why can two controllers reconciling the same Ingress or fighting over DNS/LB cause outages?
12. What does `kubectl apply --dry-run=server` verify—and **not** verify—about Gateway routing?
13. If `HTTPRoute.status.parents[].ResolvedRefs=False`, which resources must be checked?
14. Why test with Host/SNI aimed at a canary endpoint before changing production DNS?
15. Migration passes with HTTP 200 yet large uploads fail with 413: what kind of difference likely caused this?
16. When clients get TLS certificate mismatches after cutover, in what order do you inspect SNI, Secrets, and DNS?
17. Why doesn't a low DNS TTL guarantee all clients switch to the new endpoint simultaneously?
18. When might keeping the Ingress API on a maintained controller be more practical than migrating immediately to Gateway API?
19. Why should `ingress2gateway` be treated strictly as a drafting/mapping helper rather than proof of full compatibility?
20. A new controller handles hosts/paths well yet lacks a required external auth feature. Should that route cut over?
21. Which signals should trigger rollback before raising canary traffic further?
22. Why is rolling back to an EOL controller a security risk even if the old setup used to run stably?
23. After migrating routes, why hold off deleting the old controller until checking cert renewals, ExternalDNS, TTL/caches, and active streams?

## 16. Reference sources and version verification principles

Official/project-published documentation to verify facts discussed in this lesson:

1. [Kubernetes — Ingress API and feature-frozen status](https://kubernetes.io/docs/concepts/services-networking/ingress/).
2. [Kubernetes — Ingress Controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/).
3. [Kubernetes — Ingress NGINX retirement announcement (11/11/2025)](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/).
4. [Kubernetes — Confirming Ingress NGINX retired on 24/03/2026](https://kubernetes.io/blog/2026/03/30/kubernetes-v1-36-sneak-peek/).
5. [Gateway API — API Overview](https://gateway-api.sigs.k8s.io/docs/concepts/api-overview/).
6. [Gateway API — Versioning and release channels](https://gateway-api.sigs.k8s.io/docs/concepts/versioning/).
7. [Gateway API — Conformance and implementations list](https://gateway-api.sigs.k8s.io/docs/conformance/).
8. [Gateway API — Migration from Ingress](https://gateway-api.sigs.k8s.io/guides/getting-started/migrating-from-ingress/).
9. [Gateway API — Specific guide for Ingress-NGINX users](https://gateway-api.sigs.k8s.io/guides/getting-started/migrating-from-ingress-nginx/).
10. [Gateway API — Security, allowedRoutes, and ReferenceGrant](https://gateway-api.sigs.k8s.io/docs/concepts/security/).
11. [Ingress2gateway — tool scope and limitations](https://github.com/kubernetes-sigs/ingress2gateway).

**At the time of writing (29/11/2026)**, the maintenance status noted above for the community Ingress NGINX project is confirmed per Kubernetes announcements; any claims regarding **other** controllers must be re-verified against release notes, security advisories, support matrices, and conformance reports for your exact version. Class/controller examples in this lesson are syntactically valid placeholders, **not** recommendations to install a specific implementation or run migration commands straight against production.

**Key takeaway:** A migration decision never starts with "swap IngressClass or install Gateway API"; it starts with **identifying a maintained controller, inventorying current behavior, and proving compatibility**. Use a feature matrix, version-exact conformance, parallel classes/LBs, Host/TLS/auth/backend testing, SLO-gated canaries, and rehearsed rollbacks. Decommission the legacy controller only after auditing all remaining traffic, certificate renewals, security controls, and dependencies.
