# Separating Ownership Between Platform Admins and Application Teams

When a Kubernetes application needs external access from outside the cluster, two teams usually must coordinate. The **platform team** manages ingress infrastructure, network addresses, DNS, TLS, controllers, security policies, and operational availability. The **application team** manages Deployments, Services, app ports, HTTP paths, assigned hostnames, and routing requirements. If every route change requires manually editing a load balancer, the platform team becomes a bottleneck. Conversely, if every app team can freely open public listeners, mint certificates, or claim any hostname, security risks and configuration conflicts escalate.

In the **Ingress and Gateway** chapter, this lesson explains how to divide ownership, responsibilities, and technical boundaries using **traditional Ingress** and **Gateway API**. The material belongs to the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module: mastering Kubernetes orchestration from Pod, Deployment, and Service to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads per **desired state** and **safe operational** principles.

**Lesson objectives:**

- Distinguish Ingress objects, `IngressClass`, Ingress controllers, and load balancer infrastructure; know who should own each layer.
- Understand Gateway API objects: `GatewayClass`, `Gateway`, `HTTPRoute`, `Service`, and `ReferenceGrant`.
- Design boundaries where **platform owns gateways/listeners** and **app teams own routes/backends** under controlled route-attachment policies.
- Explain why `allowedRoutes`, hostname matching, RBAC, and admission must be designed **together** when sharing a gateway across teams.
- Choose clear ownership models for TLS, DNS, certificates, NetworkPolicy, authentication, rate limiting, observability, and on-call.
- Practice inspecting route status, authoring two-namespace manifests, and verifying an HTTP path on a cluster that **already has a Gateway API controller**.
- Build a troubleshooting matrix and safe deployment checklist to avoid overly broad permissions, duplicate routes, config drift, or broken rollbacks.

## 1. Organizational problem: who owns the path of an HTTP request?

Suppose a company has three app teams: `shop`, `billing`, and `inventory`. All three share a common HTTP(S) entry point operated by the platform team.

```mermaid
flowchart LR
    U["Client / public DNS"] --> L["External Load Balancer"]
    L --> G["Ingress/Gateway data plane"]
    G --> R1["shop route"]
    G --> R2["billing route"]
    G --> R3["inventory route"]
    R1 --> S1["shop Service"]
    R2 --> S2["billing Service"]
    R3 --> S3["inventory Service"]
    S1 --> P1["shop Pods"]
    S2 --> P2["billing Pods"]
    S3 --> P3["inventory Pods"]
```

A working access path requires at least these layers:

1. **Domain name** resolving to the appropriate frontend.
2. **External Load Balancer / Gateway data plane** accepting connections, ports, and protocols.
3. **Host/path/header routing** selecting backends per policy.
4. **Service/EndpointSlice** pointing to Ready Pods.
5. **CNI/NetworkPolicy**, application listening sockets, and security policies permitting connections.

A change at layer 2 can affect **every team**; a change at layer 4 usually affects only one application unless it breaches quotas or overloads shared systems. Ownership design must reflect that **blast radius**.

### 1.1. Three common ownership tiers

| Ownership tier | Typical resources/decisions | Purpose |
| --- | --- | --- |
| **Platform** | Cluster, CNI, LB, Ingress/Gateway controller, `IngressClass`/`GatewayClass`, public entry points, listeners, capacity, platform SLOs | Keep shared infrastructure stable and secure |
| **Application** | Deployment/StatefulSet, Service, readiness, app port, HTTP routes for assigned hostnames/paths | Ship features independently within permitted boundaries |
| **Security/DNS/shared ops** | DNS ownership, PKI/cert lifecycle, WAF/auth policies, logging/audit, hostname registry, TLS standards | Enforce trust boundaries and cross-team governance |

These roles represent a **recommended model**, not mandatory Kubernetes rules. A smaller organization may combine multiple roles in one team; what matters is explicitly documenting accountability and change rights.

### 1.2. Separating control plane and data plane

Here, the **control plane** comprises the Kubernetes API, controllers, and declarative route objects. The **data plane** is the component actually accepting and forwarding traffic (proxy, load balancer, Envoy, NGINX, HAProxy, eBPF, or another solution). Creating an `HTTPRoute` does not mean clients can reach it immediately: the controller must **accept it, program the data plane, and publish an address** first.

A successful `kubectl apply` confirms only that **the API stored a valid object**, not that the listener, DNS, TLS, or backend are healthy.

## 2. Responsibility split with traditional Ingress

Ingress is the Kubernetes resource for HTTP/HTTPS ingress routing. However, an `Ingress` **does not create a proxy or load balancer itself**; an installed Ingress controller and matching `IngressClass`/selection mechanism are required.

### 2.1. Core objects

| Component | Scope | Typical rightful owner | Role |
| --- | --- | --- | --- |
| Ingress controller | Deployment/DaemonSet or managed component | Platform | Watches Ingresses and configures proxy/LB |
| `IngressClass` | Cluster-scoped | Platform | Selects controller kind and optional class config |
| `Ingress` | Namespaced | App team, within guardrails | Host/path → backend Service |
| `Service`, `EndpointSlice`, Pod | Namespaced | App team (EndpointSlice usually controller-managed) | Provides actual backends |
| LoadBalancer/DNS/cert policies | Cluster/cloud/external | Platform + security | Public entry point, domains, TLS, policies |

An `Ingress` usually requires `spec.ingressClassName` pointing to a platform-approved class. If the class exists without a **running controller**, the Ingress is stored yet traffic never reaches the backend.

### 2.2. App-owned Ingress manifest

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-web
  namespace: shop
spec:
  ingressClassName: approved-public
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web
                port:
                  number: 8080
  tls:
    - hosts:
        - shop.example.com
      secretName: shop-web-tls
```

This is an **illustrative manifest**; do not apply unless `approved-public` and `shop-web` have been provisioned by platform/app teams. In standard Ingress, backend `service.name` must reside in the **same namespace** as the Ingress; `shop-web-tls` is the corresponding TLS Secret in the Ingress's namespace. Actual TLS termination depends on the deployed controller and infrastructure.

**Recommended boundary:** platform creates and operates classes/controllers; app teams update paths/backends under assigned hostnames; platform/security control who can claim hostnames, which ingress classes are permitted, and mandatory TLS policies.

### 2.3. Friction points of Ingress in multi-tenancy

With traditional Ingress, many extended settings live in **controller-specific annotations**. Rewrites, timeouts, auth, canaries, rate limits, and WAF have no uniform semantics across all controllers.

Consequences:

- Users struggle to tell which annotations are **platform rights** versus **app rights**.
- Dangerous proxy annotations can affect multiple routes if permitted by the controller.
- Hostnames/paths can be claimed twice by separate teams; the **Kubernetes API provides no controller-independent arbitration across overlapping Ingresses**.
- When swapping Ingress controllers, non-standard extensions often require redesign.

Gateway API was designed with distinct resources and clearer role boundaries to solve configuration delegation in shared clusters.

## 3. Gateway API: separating infrastructure from routing rules

Gateway API provides a richer resource model. For HTTP routing, the typical chain is:

```text
GatewayClass (cluster-scoped, platform)
      │
      ▼
Gateway (namespaced, platform)
      ├── HTTP/HTTPS listeners, hostnames, TLS, allowedRoutes
      │
      ▼
HTTPRoute (namespaced, application)
      ├── parentRefs → permitted Gateway/listener
      ├── hostnames, matches, filters, backendRefs
      │
      ▼
Service → EndpointSlice → Pod
```

### 3.1. `GatewayClass`: picking infrastructure type and controller

`GatewayClass` is a **cluster-scoped** resource managed by platform teams. Its `spec.controllerName` identifies which controller realizes Gateways of this class; some implementations also provide `parametersRef` for custom infra config.

```yaml
# Structural example; controller name is a placeholder only,
# DO NOT apply as a real GatewayClass.
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: approved-gateway
spec:
  controllerName: networking.example.com/gateway-controller
```

App teams **do not need to create a GatewayClass** to publish an HTTPRoute. GatewayClass depends on CRDs, a controller, and provider policies; merely saving class YAML does not install a data plane.

### 3.2. `Gateway`: platform-managed entry point and listeners

`Gateway` is a **namespaced** resource specifying `gatewayClassName` and listeners (port, protocol, hostname, TLS, rules on attachable Routes).

```yaml
# Illustrative example; requires approved GatewayClass/Secret.
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-edge
  namespace: edge-system
spec:
  gatewayClassName: approved-gateway
  listeners:
    - name: https
      port: 443
      protocol: HTTPS
      hostname: shop.example.com
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: shop-cert
      allowedRoutes:
        namespaces:
          from: Selector
          selector:
            matchLabels:
              networking.example.com/edge-access: "approved"
        kinds:
          - kind: HTTPRoute
```

**Platform owns** the HTTPS entry point, port 443, TLS Secret `shop-cert` in `edge-system` (unless proper cross-namespace reference authorization exists), which namespace selectors may attach, and controller operations. `hostname: shop.example.com` constrains which hostnames the listener accepts per Gateway API rules.

### 3.3. `HTTPRoute`: application-proposed routing rules

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shop-web
  namespace: shop
spec:
  parentRefs:
    - name: public-edge
      namespace: edge-system
      sectionName: https
  hostnames:
    - shop.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: shop-web
          port: 8080
```

The application owns **host/path/backends** within granted scope. The Route does not create listeners or TLS certificates. `parentRefs` declares which Gateway the HTTPRoute wants to attach to; the **Gateway decides whether to accept or reject** via listener `allowedRoutes` and matching conditions.

### 3.4. Two-way handshake is the core principle

- **From platform:** Gateway specifies which Route kinds/namespaces can attach via `allowedRoutes` and listener config.
- **From app:** HTTPRoute chooses its target Gateway and listener via `parentRefs`, then defines matches/filters/backends within permitted bounds.

This differs sharply from letting every team edit the same proxy config file. Still, **Gateway API does not replace RBAC, admission, or domain allocation workflows**. Those layers remain necessary on shared multi-tenant Gateways.

## 4. Detailed ownership matrix

A RACI-style model can serve as an operational contract. The table below notes the **primary owner/driver**; organizations can adjust assignments so long as they are documented explicitly.

| Area | Platform | Application | Security/DNS/SRE |
| --- | --- | --- | --- |
| Install/upgrade Ingress/Gateway controller | **Primary owner** | Notified of breaking changes | Coordinates testing/security |
| `IngressClass` or `GatewayClass` | **Owns** | Selects published class | Audits policy |
| Gateway listener, port, protocol, public/private entry point | **Owns** | Requests capabilities via process | Coordinates exposure review |
| App Ingress/HTTPRoute | Defines guardrails and assists | **Owns** route/backend definitions | Reviews hostname/auth/rate policies |
| Deployment, Service, port, readiness, endpoint health | Provides cluster/networking | **Owns** | SRE assists on cross-system incidents |
| Gateway TLS Secrets, certificate rotation | Executes and operates | Supplies domain or backend mTLS needs | **Defines** PKI, lifecycle, policies |
| Public DNS, domain/subdomain reservation | Integrates LB/Gateway address | Requests records/hostnames | **Owns** naming rights and DNS |
| WAF, TLS versions, global auth, global rate limits | Implements in platform tooling | Declares API requirements | **Defines policies**, reviews exceptions |
| App-level route timeouts/retries/header transforms | Defines capabilities and limits | Chooses within permitted policies | Watches side effects and security |
| NetworkPolicy and ingress/egress to backends | Base CNI/network policy | Specifies needed app flows | Sets baselines and audits |
| Monitoring data plane, LB, controller | **Owns** | Tracks app route error codes | Integrates alerts/SLOs |
| Monitoring app, errors, readiness, business latency | Supplies telemetry platform | **Owns** app dashboards/SLOs | SRE coordinates incidents |
| Incident between gateway and app | **Owns** if shared edge fails | **Owns** if backend fails | Coordinates if security/DNS involved |
| Route and certificate retention/cleanup | Audits owners and lifecycle | Deletes routes upon app retirement | Cleans stale DNS/certs |

### 4.1. Ownership boundary does not mean "platform does everything"

Platform teams should offer a **self-service contract** so app teams can swap backends, add approved paths, or shift traffic within controller capabilities without manual load balancer tickets every release.

Application teams remain accountable for:

- Configuring `Service` selectors/ports accurately with Ready EndpointSlices.
- Backward compatibility when switching routes across API versions.
- Resource requests/limits and autoscaling for new traffic.
- SLOs, tracing, idempotency, timeouts, and safe retry handling.
- Never pointing routes to sensitive Services outside app scope.

### 4.2. Who approves exceptions?

Changes such as **new public listeners, wildcard hostnames, cross-namespace backends, auth bypasses, rate-limit bypasses, client-IP trust, or cross-namespace TLS Secrets** carry large blast radii. They require platform/security review and audit rather than default allowance via broad annotations or patch permissions.

## 5. Platform contract published to application teams

To minimize friction, the platform team should publish an explicit contract:

| Contract element | Example | Meaning |
| --- | --- | --- |
| Gateway reference | `edge-system/public-edge` | Target parent apps are allowed to attach to |
| Assigned listener | `https` on port 443 | Apps do not open public ports themselves |
| Allowed hostnames | `shop.example.com` or assigned prefix | Prevents claiming another team's host |
| HTTPRoute API version | `gateway.networking.k8s.io/v1` if CRD supports | Prevents version/schema mismatches |
| Supported features | `PathPrefix`, `RequestHeaderModifier`, weighted `backendRefs` if supported | Prevents relying on unimplemented filters |
| Backend policy | Same-namespace Service on published port; cross-namespace needs approval | Prevents unauthorized traffic paths |
| TLS & certificates | TLS termination at Gateway, platform-managed certs | Prevents teams copying private keys |
| DNS & rollout | DNS managed by DNS team, propagation/TTL/runbooks | Separates API apply from live traffic |
| Security baseline | Authentication, WAF, rate limits, NetworkPolicy, audit | Mandatory controls that cannot be bypassed |
| SLOs & quotas | Connections/s, HTTP timeouts, route quotas, listener limits | Protects shared infrastructure |
| Incident support | Dashboards, log labels, escalation channel, RACI | Speeds up fault isolation |

**The contract must match real controller capabilities.** Not every Gateway API implementation supports every filter, policy extension, HTTP/2, gRPC, mTLS, or listener mode. Acceptance by CRD schema does not guarantee data-plane enforcement.

## 6. `allowedRoutes`: permission to attach a Route to a Gateway

A Gateway listener can accept Routes by namespace:

- `from: Same`: Routes in the same namespace as the Gateway.
- `from: All`: Routes from all namespaces, matching allowed Route kinds.
- `from: Selector`: only Routes in namespaces whose labels match the selector.

Shared gateway example:

```yaml
listeners:
  - name: https
    protocol: HTTPS
    port: 443
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            networking.example.com/edge-access: "approved"
      kinds:
        - kind: HTTPRoute
```

This is a **`Gateway.spec` fragment**, not a standalone manifest. When using `Selector`, explicitly define:

1. **Who can set/edit namespace labels?** A team permitted to add `edge-access=approved` to its own namespace could self-authorize attachment unless another policy blocks it.
2. Namespace labels must be applied via **platform-controlled** workflows or admission.
3. `allowedRoutes` restricts **which Route namespaces/kinds attach**, not every hostname or backend a Route declares.
4. After changing labels or policies, re-check `HTTPRoute.status.parents[]` and data-plane programming.

### 6.1. Hostnames cannot be claimed arbitrarily

A listener can specify `hostname: shop.example.com` or an appropriate wildcard. An HTTPRoute takes effect only when Route and listener hostnames intersect under Gateway API rules.

**Security note:** `allowedRoutes: from: All` combined with a broad wildcard listener lets many teams request the same host. You need a registry/validation policy to **protect hostname ownership** and resolve route conflicts. Precedence rules resolve overlapping matches per Gateway API and implementation, yet you must never rely on "whichever team applies first wins" as an authorization control.

### 6.2. Per-team listeners to shrink blast radius

One gateway can define separate listeners scoped by hostname/namespace:

```text
Gateway shared-edge
  listener shop-https:
    hostname shop.example.com
    allowedRoutes: namespace selector team=shop

  listener billing-https:
    hostname billing.example.com
    allowedRoutes: namespace selector team=billing
```

This is a conceptual model, not complete YAML. Deciding between per-team listeners and a shared wildcard listener involves trade-offs in scale, TLS certificates, host count, controller limits, and fault isolation.

## 7. `ReferenceGrant`: authorizing cross-namespace resource references

Two easily confused permissions:

1. **Route in namespace A wants to attach to Gateway in namespace B:** governed by **`parentRefs` + Gateway `allowedRoutes`**. Do not use `ReferenceGrant` in place of `allowedRoutes` here.
2. **HTTPRoute in namespace A wants `backendRefs` pointing to a Service in namespace B:** requires a **`ReferenceGrant` in namespace B** permitting that reference type (and controller support).

### 7.1. Example Route using a cross-namespace backend

Suppose `shop` wants to route traffic to `Service/catalog-api` in namespace `catalog`. On the HTTPRoute side:

```yaml
# HTTPRoute.spec.rules snippet, not a standalone manifest
rules:
  - matches:
      - path:
          type: PathPrefix
          value: /catalog
    backendRefs:
      - name: catalog-api
        namespace: catalog
        port: 8080
```

**An HTTPRoute in `shop` does not automatically gain rights to a Service in another namespace just by setting `backendRefs.namespace`.** The owner of `catalog` must grant permission.

### 7.2. ReferenceGrant issued by the backend owner

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-shop-to-catalog
  namespace: catalog
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: shop
  to:
    - group: ""
      kind: Service
      name: catalog-api
```

`ReferenceGrant` must live **in the namespace of the target resource** (`catalog`), never in the Route's namespace where an app could self-grant access. It embodies the rule: **the owner of the referenced resource controls cross-namespace access to it**.

Some Gateway API versions serve `ReferenceGrant` under `v1beta1`; check installed cluster CRDs before applying sample manifests. `ReferenceGrant` does not replace NetworkPolicy, app auth, or data permissions, nor guarantee every implementation supports every cross-namespace reference pattern.

### 7.3. Cross-namespace TLS Secrets

If a Gateway listener must reference a TLS `Secret` located **outside the Gateway's namespace**, it must obey ReferenceGrant/namespace rules and implementation support levels. A cleaner governance pattern in many organizations keeps **certificates and TLS Secrets inside the platform's Gateway namespace**, updated by a dedicated controller/cert manager.

Never copy TLS private keys across multiple namespaces merely to bypass reference boundaries; that multiplies credential storage locations and complicates revocation/rotation.

## 8. TLS, DNS, and certificates: shared touchpoints, clear accountability

The HTTPS path has multiple segments:

```text
Client
  ├── DNS A/AAAA: hostname → frontend address
  ├── TCP 443 / TLS SNI & certificate validation
  ↓
External LB / Gateway listener
  ├── TLS termination or pass-through per design
  ├── route selection by hostname/path/header
  ↓
Backend Service → EndpointSlice → Pod
```

### 8.1. Who creates and rotates certificates?

Recommended split:

- **Platform/PKI:** issues wildcard/hostname certificates, secures TLS Secrets in the Gateway namespace, sets permitted TLS versions/ciphers, rotates certs, and alerts on expiry.
- **Application:** registers hostnames, tests redirects/URLs/cookies/CORS and compatibility when TLS terminates at the Gateway.
- **SRE/security:** audits DNS ownership, verifies certificates, and monitors TLS handshake failures, misissuance, and SNI mismatches.

`kubernetes.io/tls` Secrets hold `tls.crt` and `tls.key`. Granting broad read access to these Secrets to every developer just because they edit HTTPRoutes is **unjustified**.

### 8.2. Who manages DNS and Gateway addresses?

`Gateway.status.addresses` or controller/LB status can publish the address for DNS records. However:

- The Gateway object may not be programmed yet, or lack an external address.
- An address may be **private** inside a VPC rather than Internet-reachable.
- A/AAAA records, TTLs, and propagation windows must be managed by the DNS owners.
- ExternalDNS or similar automation **is not present by default**; if installed, its permissions and source of truth must be governed.
- Never publish AAAA records before frontend IPv6 listeners and capabilities are verified.

Applications can **request** hostnames, never arbitrarily overwrite another tenant's DNS.

### 8.3. TLS termination and backend TLS

Frontend TLS can terminate at the Gateway and connect to backends over HTTP or HTTPS depending on architecture. If end-to-end encryption, mTLS, or backend certificate verification is required, select a supporting policy/implementation and manage trust roots/identities properly.

**External HTTPS does not automatically guarantee Gateway-to-Pod traffic is encrypted.** Conversely, placing mTLS requirements into an unsupported annotation/extension may be silently ignored or rejected.

## 9. RBAC, namespaces, and admission: three distinct guardrails

### 9.1. RBAC restricts which resources can be modified

Baseline principle:

- App teams can `get/list/watch/patch/create` HTTPRoutes **in their own namespace** when needed by deployment workflows.
- Platform retains management of `GatewayClass`, `Gateway`, and listeners; never grant apps `patch gateways` in `edge-system`.
- Never grant apps write access to gateway TLS Secrets or to namespace labels used to authorize attachment.
- Grant `ReferenceGrant` permissions only to teams owning backend namespaces, never broadly across all teams.

Example Role for an **app pipeline** managing HTTPRoutes only, with zero Gateway rights:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: route-publisher
  namespace: shop
rules:
  - apiGroups: ["gateway.networking.k8s.io"]
    resources: ["httproutes"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
```

This Role is **only part of RBAC**; it needs a `RoleBinding` to the CI identity. Note that `create/update/patch HTTPRoute` allows changing hostnames/`parentRefs`/`backendRefs` inside the namespace; restricting **specific hostnames or fields** requires combining with admission policies or pipeline reviews.

### 9.2. Admission validates route contents

Standard RBAC cannot express "this principal may only create HTTPRoutes for `shop.example.com`" by inspecting deep fields. Options include:

- `ValidatingAdmissionPolicy` on supporting clusters/kinds, or admission webhooks.
- Policy engines deployed by the organization such as Kyverno or OPA Gatekeeper.
- GitOps/CI approvals, signed commits, and peer review before syncing.

Checks to enforce:

1. Which hostnames is this namespace/app allowed to claim?
2. Which Gateways/listeners may `parentRefs` target?
3. Do `backendRefs` point to permitted Services, allowed ports, and valid namespaces/ReferenceGrants?
4. Could filters/rewrites/headers cause open redirects, auth bypasses, or identity header spoofing?
5. Could the Route hijack wildcards/hosts owned by another team?
6. Could editing namespace labels bypass `allowedRoutes` policies?

### 9.3. NetworkPolicy and Pod Security do not replace Gateway policy

NetworkPolicy governs Pod-to-Pod network flows if enforced by CNI; Pod Security Admission constrains Pod runtime/host privileges. **Neither governs hostname claims, route paths, or Gateway attachment.**

Conversely, Gateway `allowedRoutes` does not replace NetworkPolicy: a Route can be accepted while the dataplane **cannot connect to the backend** due to a default-deny ingress policy.

### 9.4. Namespace separation is necessary yet insufficient

Example layout:

```text
edge-system       → Gateway, controller-related policy, TLS Secrets
shop              → Deployment, Service, HTTPRoute
billing           → Deployment, Service, HTTPRoute
inventory         → Deployment, Service, HTTPRoute
```

If users can edit namespace labels used by `allowedRoutes`, or every team can edit the Gateway, this namespace layout **does not form a real trust boundary**. Namespace isolation works only alongside proper RBAC, admission, ownership, and network policies.

## 10. GitOps/CI workflows: platform releases vs. application releases

A major benefit of splitting resources is that **both lifecycles proceed independently**.

### 10.1. Platform lifecycle

```text
Select controller/class/version
   ↓
Validate GatewayClass & data plane
   ↓
Create Gateway, listeners, TLS, allowedRoutes
   ↓
Verify Programmed/addresses/health/cert/DNS
   ↓
Open controlled attachment access
   ↓
Monitor SLOs, capacity, security, and controller upgrades
```

Controller/LB upgrades should have their own rollback plan. Never let app teams edit `GatewayClass` during app rollouts because changes impact all tenants.

### 10.2. Application lifecycle

```text
Build image, test Deployment/Service
   ↓
Review hostname/path/backend/HTTPRoute
   ↓
Apply Deployment/Service in app namespace
   ↓
Check Pod Ready, EndpointSlice, and Service port
   ↓
Apply HTTPRoute, wait for controller Accepted/ResolvedRefs
   ↓
Measure traffic, TLS, errors, latency, retries, tracing
   ↓
Promote / roll back route and app version
```

**Applications can roll back an HTTPRoute without rolling back the Gateway** while shared infrastructure remains healthy. However, if the backend altered database schemas/data, routing rollback does not restore the database; coordinate releases and roll-forwards carefully.

### 10.3. Rules to prevent configuration drift

- Platform owns repositories for GatewayClass, Gateway, policies, and DNS/cert automation.
- App teams own repositories for Deployment, Service, and approved HTTPRoutes or Ingresses.
- GitOps controllers hold permissions scoped by **namespace and resource**; avoid granting `cluster-admin` to every pipeline by default.
- Manual `kubectl edit` changes in production get **reverted by GitOps reconciliation**; edit the source of truth instead.
- Track release IDs, image digests, route generations, and GatewayClass/controller versions in deployment events and dashboards.

### 10.4. Contract for breaking changes

Before the platform team changes listeners/hostnames, cert policies, or data-plane versions:

1. Inventory Routes attached to the listener and features in active use.
2. Notify app teams of deprecations, maintenance windows, and behavior changes.
3. Stand up a canary Gateway/Ingress class or test pool if supported.
4. Measure errors by host/path, protocol (HTTP/2, gRPC), TLS, and backend.
5. Maintain a rollback path to the supported controller/config.

**Never delete a shared Gateway to "refresh routes"** without understanding the multi-tenant outage impact.

## 11. Two-role hands-on practice: Gateway and HTTPRoute in two namespaces

Lab goals:

1. **Platform** owns Namespace labels permitting attachment, Gateway, and listener.
2. **Application** owns Deployment, Service, and HTTPRoute.
3. Inspect `Gateway.status`, `HTTPRoute.status.parents`, EndpointSlice, Pod readiness, and test HTTP with Host headers.
4. Analyze why a route can be rejected without modifying the application or granting unlimited platform rights.

**Mandatory prerequisites:** a **test** cluster with Gateway API CRDs installed and an approved live Gateway controller + `GatewayClass`; operator rights to create Gateways, app rights to create Deployments/Services/HTTPRoutes. Do not install CRDs, swap controllers, edit DNS, or open public LBs just to run this exercise. **Creating a Gateway can trigger a cloud controller to provision a LoadBalancer and incur costs/public IPs**: apply the platform section only in an approved sandbox; otherwise study the manifests and run read-only commands on existing resources.

### 11.1. Check capabilities first

```bash
kubectl config current-context
kubectl cluster-info
kubectl api-resources | grep -E 'gatewayclasses|gateways|httproutes'
kubectl get gatewayclasses

# Read-only if permitted; never assume Gateway API is preinstalled
kubectl get gateways -A
kubectl get httproutes -A
```

In PowerShell, use `Select-String` instead of `grep`. If no `GatewayClass` exists, skip the apply steps; read the model or run the Ingress lab on an existing controller instead. **CRDs existing in the API do not prove a Gateway controller is running**; inspect class conditions and real deployment docs.

### 11.2. Platform part: namespace label and Gateway

Once permissions and an **existing GatewayClass** are confirmed, save `platform-edge-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: edge-platform-lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: edge-app-lab
  labels:
    networking.example.com/gateway-access: "shared-demo"
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: shared-demo
  namespace: edge-platform-lab
spec:
  gatewayClassName: REPLACE_WITH_APPROVED_GATEWAYCLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: demo.example.test
      allowedRoutes:
        namespaces:
          from: Selector
          selector:
            matchLabels:
              networking.example.com/gateway-access: "shared-demo"
        kinds:
          - kind: HTTPRoute
```

**Before using**, replace `REPLACE_WITH_APPROVED_GATEWAYCLASS` with a **real** class name from the sandbox. `demo.example.test` is a documentation/test hostname, **not a real public DNS domain**. HTTP listener port 80 is for verifying routing in an isolated lab; production requires HTTPS/TLS and external exposure policies.

Delegation logic:

- Only platform creates/edits the `Gateway` and label `networking.example.com/gateway-access` on the app namespace.
- App team cannot edit namespace labels to bypass `allowedRoutes`.
- HTTPRoute in `edge-app-lab` can request attachment to `shared-demo/http` if controller and other checks pass.
- Gateway sets specific hostname `demo.example.test`, avoiding uncontrolled wildcard listeners in the lab.

**Only an authorized platform operator runs this write step**:

```bash
# After substituting the real GatewayClass, validate admission/schema
kubectl apply --dry-run=server -f platform-edge-lab.yaml

# Run only in an approved sandbox; may create an LB/incur cost
kubectl apply -f platform-edge-lab.yaml

kubectl -n edge-platform-lab get gateway shared-demo -o yaml
kubectl get namespace edge-app-lab --show-labels
```

If `dry-run` reports an invalid class or missing CRD/schema, do not alter production clusters to force it. If namespaces with those names already exist, **do not apply manifests that could overwrite labels** on someone else's namespace; rename the lab namespaces and update references consistently.

### 11.3. Application part: Deployment, Service, and HTTPRoute

Save `app-route-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-app
  namespace: edge-app-lab
  labels:
    app: demo-app
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-app
  template:
    metadata:
      labels:
        app: demo-app
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: demo-app
  namespace: edge-app-lab
spec:
  type: ClusterIP
  selector:
    app: demo-app
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-route
  namespace: edge-app-lab
spec:
  parentRefs:
    - name: shared-demo
      namespace: edge-platform-lab
      sectionName: http
  hostnames:
    - demo.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: demo-app
          port: 80
```

Service and Route are in the **same namespace**, so this example **needs no ReferenceGrant for the backend**. The Route attaches across namespaces to the Gateway via the Gateway's `allowedRoutes`, not because the Service is `ClusterIP`.

Apply using an authorized app identity:

```bash
kubectl -n edge-app-lab apply --dry-run=server -f app-route-lab.yaml
kubectl -n edge-app-lab apply -f app-route-lab.yaml

kubectl -n edge-app-lab rollout status deployment/demo-app --timeout=180s
kubectl -n edge-app-lab get deployments,services,pods,httproutes
kubectl -n edge-app-lab get endpointslices \
  -l kubernetes.io/service-name=demo-app
```

If the sandbox enforces Pod Security Restricted, `nginx:stable-alpine` may try running as root to bind port 80; swap in a policy-approved unprivileged image/port instead of disabling admission. Never apply manifests in production namespaces.

### 11.4. Verify acceptance and route programming status

```bash
kubectl -n edge-platform-lab get gateway shared-demo -o yaml
kubectl -n edge-app-lab get httproute demo-route -o yaml
kubectl -n edge-app-lab describe httproute demo-route
kubectl -n edge-app-lab get pods -l app=demo-app -o wide
kubectl -n edge-app-lab get endpointslices \
  -l kubernetes.io/service-name=demo-app -o yaml
```

Check:

| Object | Status to inspect | Interpretation |
| --- | --- | --- |
| GatewayClass | `status.conditions`, especially `Accepted` if present | Did the controller accept the class? |
| Gateway | `status.conditions` / `status.listeners[]` / `status.addresses` | Is the listener programmed, and is an address published? |
| HTTPRoute | `status.parents[].conditions` | Does the Route have `Accepted=True` and `ResolvedRefs=True` for the right parent? |
| Service | `spec.ports`, `spec.selector` | Are backend name, port, and labels right? |
| EndpointSlice | `endpoints[].conditions.ready` and addresses | Are there Ready Pod endpoints for the backend? |
| Pod | Ready, Events, container logs | Is the app running and listening on that port? |

**`Accepted=True` does not guarantee end-to-end HTTP succeeds.** You must still check the data-plane address, DNS/Host, TLS, network policies, and application. Exact condition types, reason names, or detail depend on version/controller; avoid judging from a single `status` field.

### 11.5. Send an HTTP request with Host header in the sandbox

Once the Gateway has a **reachable address from your test vantage point** (per `status.addresses`/cloud LB), test:

```bash
# Replace GATEWAY_ADDRESS with a real reachable IPv4 or DNS address.
# Never run against the public Internet unless the sandbox is approved.
curl -i -H 'Host: demo.example.test' http://GATEWAY_ADDRESS/
```

`Host` must match the listener and HTTPRoute hostname. If the Gateway address is an IPv6 literal, wrap the IPv6 address in `[ ]` in the URL. If the Gateway has no address yet, is not Programmed, or the LB isn't provisioned, **never guess an IP**.

An HTTP 200 from NGINX proves requests reached a backend under test conditions; **it does not prove TLS, public DNS, WAF, or IPv6** since the lab uses HTTP and Host headers only to verify routing logic.

### 11.6. Analyze a rejected route

Do not attempt to hijack another team's hostname. **Reason through scenarios** instead:

| Hypothetical change | Expected outcome | Who handles it? |
| --- | --- | --- |
| Remove approval label from app namespace | Route fails to attach due to `allowedRoutes` | Platform checks namespace authorization |
| Wrong `parentRefs.sectionName` | Route fails to match intended listener | App fixes route or asks platform |
| `hostnames` mismatches listener | Route has no valid match on that listener | App picks assigned hostname; platform checks listener |
| Wrong `backendRefs.name` | Reference fails to resolve; backend gets no traffic | App fixes Service name/port |
| Backend Service has empty EndpointSlice | Route may stay Accepted yet requests lack healthy backends | App checks selector/readiness |
| No Gateway controller running | CRDs store resources yet data plane ignores them | Platform installs/operates controller |

Avoid making disruptive changes on a shared Gateway solely to observe error statuses. Use dedicated test clusters or CI policy checks.

### 11.7. Clean up respecting ownership

**Application team** deletes only its own resources:

```bash
kubectl -n edge-app-lab delete -f app-route-lab.yaml
```

**Platform team**, after confirming the Gateway/namespace serve only the lab and hold no other users' resources, considers:

```bash
kubectl delete -f platform-edge-lab.yaml
```

Deleting a Gateway can release LBs/addresses and affect costs/traffic paths. If practicing against an existing platform-owned resource, **do not delete that Gateway/namespace**; clean up only the app resources you created and own.

## 12. When only an Ingress controller exists: equivalent permission contract

Not every cluster runs Gateway API. When only Ingress is available, clean role separation is still achievable:

- Platform owns `IngressClass`, Ingress controller, LBs, public DNS, and TLS baselines.
- Apps create `Ingress` in their own namespaces referencing an approved class.
- Admission/GitOps validates `spec.rules[].host`, `spec.tls[].hosts`, `spec.ingressClassName`, and sensitive annotations.
- DNS/cert management is coordinated between platform/security and apps.
- Backend Services and Pod readiness remain app responsibilities.

### 12.1. App-layer-only Ingress sample

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-ingress
  namespace: edge-app-lab
spec:
  ingressClassName: APPROVED_INGRESS_CLASS
  rules:
    - host: demo.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-app
                port:
                  number: 80
```

Replace `APPROVED_INGRESS_CLASS` with a real class and ensure Service `demo-app` exists; **never apply both Ingress and HTTPRoute for the same public entry point without designing routing precedence**, avoiding two controllers unintentionally publishing the same hostname.

### 12.2. Why annotations require strict scrutiny

Some controllers support rewrites, auth, upstream TLS, rate limits, or custom snippets via annotations. Letting apps edit `metadata.annotations` does not constrain extension contents. Platform teams should:

1. Publish an allowlist of supported annotations.
2. Block dangerous custom configs/snippets as supported by the product.
3. Test annotation behavior in CI/admission.
4. Maintain upgrade checks when controller upgrades change annotation meanings.

**Ingress is a stable API yet lacks Gateway API's full multi-role semantics.** Avoid delegating critical security controls to unvalidated annotations.

## 13. Observability, SLOs, and cross-team troubleshooting

A failing request can originate at multiple layers. Separate **where the failure is observed** from **who holds permission to fix it**.

### 13.1. Common failure categories

| Symptom | Where to isolate first | Primary owner |
| --- | --- | --- |
| HTTPRoute lacks `Accepted=True` | `ParentRef`, `allowedRoutes`, listener hostname, policy | App + platform depending on source config |
| `ResolvedRefs=False` | `BackendRefs`, Service namespace/name/port, ReferenceGrant | App or backend owner |
| Gateway `Programmed=False` or no address | Controller, class, listener, LB/cloud quota | Platform |
| DNS does not point to Gateway | DNS zone/ExternalDNS, TTL, Gateway address | DNS/platform |
| TLS handshake/expired certificate | SNI, TLS Secret, PKI, cert controller | Platform/security |
| HTTP 404 from entry point | Host/path mismatch, route conflict, backend 404 | App and platform separate 404 origin |
| HTTP 503/502 from proxy | Empty backend endpoints, Service port, app crash, or network policy | App; platform if data plane fails |
| HTTP 504 or timeout | Gateway timeout, app latency, network, downstream dependency | Both teams investigate together |
| Route Accepted yet requests miss Pod | Data plane, LB, CNI/NetworkPolicy, or wrong backend | Platform + app |
| New app triggers heavy 429s | Rate policy, app concurrency, quota, or retry storm | App within platform guardrails |
| Every hostname fails simultaneously | Shared LB, Gateway controller, DNS, wildcard certificate | Shared Platform/SRE incident |

**HTTP status alone never identifies the root cause.** A 404 can come from an unmatched Gateway route or an app 404. Use request IDs/tracing, proxy access logs, and app logs to see how far the request traveled.

### 13.2. Read-only command set

```bash
# Gateway API if cluster has CRDs/permissions
kubectl get gatewayclasses
kubectl -n edge-platform-lab get gateway shared-demo -o yaml
kubectl -n edge-app-lab get httproute demo-route -o yaml
kubectl -n edge-app-lab describe httproute demo-route

# App-managed backends
kubectl -n edge-app-lab get deployments,services,pods -o wide
kubectl -n edge-app-lab get endpointslices \
  -l kubernetes.io/service-name=demo-app -o yaml
kubectl -n edge-app-lab get events \
  --sort-by=.metadata.creationTimestamp

# Check permissions for current identity
kubectl auth can-i get httproutes.gateway.networking.k8s.io -n edge-app-lab
kubectl auth can-i patch gateways.gateway.networking.k8s.io -n edge-platform-lab
```

`kubectl auth can-i` shows API permissions only; **it does not prove a specific Route is accepted by a Gateway listener**. Getting `no` for app permissions to patch a Gateway is normally an intended guardrail, not a bug.

### 13.3. Layered SLOs and dashboards

**Platform** monitors data-plane health, TLS failures, certificate expiry, Gateway/Ingress controller reconcile errors, LB health, entry-point latency, saturation, and failing route counts.

**Applications** monitor p95/p99 latency, error rates by host/path, readiness, app-side timeouts, queue depth, rate-limit hits, request volume, and downstream dependencies. **SRE/security** needs a shared dashboard to separate shared-gateway outages from single-backend regressions.

Include **hostname, route ID, namespace, backend Service, and request ID** in logs/traces appropriately. Avoid logging bearer tokens, sensitive cookies, or private keys during TLS debugging.

## 14. Joint incident runbook: never fix the wrong layer

An effective response sequence:

1. **Determine blast radius:** one host/path or all hosts on the Gateway? IPv6 only or IPv4 too? Only the new app version or all tenants?
2. **Verify frontend:** DNS, LB address, TLS/SNI, HTTP listener working?
3. **Inspect declarative status:** have GatewayClass/Gateway/HTTPRoute or Ingress/IngressClass been accepted by the controller?
4. **Inspect backend:** Service selector, Ready EndpointSlice, Ready Pods, port, NetworkPolicy, logs.
5. **Correlate recent changes:** app release, route edit, namespace labels, cert rotation, controller upgrade, CNI/LB change.
6. **Mitigate impact:** roll back Route or app for single-tenant faults; platform rolls back controller/config per runbook for shared outages.
7. **Preserve evidence:** status conditions, `generation`/`observedGeneration`, logs, metrics, GitOps events, cloud LB state.
8. **Recover and verify:** test host/path, both HTTP status and business data, latency, TLS, auth, rate policies; verify 5xx clears.

### 14.1. Two concrete scenarios

**Scenario A — After an app edits HTTPRoute, only `shop.example.com` returns 404.** App checks host/path/match, `Accepted`/`ResolvedRefs` status, and backend Service. Platform confirms listener `shop.example.com` remains active without route conflicts. While the shared controller is healthy, prioritize rolling back the team's Route/app—**never restart the entire Gateway controller**.

**Scenario B — Every HTTPS host fails certificate checks simultaneously.** Suspect the **shared TLS/cert pipeline**; platform/security check Certificate, Secret, SNI, ingress data plane, and expiry. Having each app team mint ad-hoc certificates and edit individual Routes makes recovery harder to control.

### 14.2. Clear escalation contract

A ticket should include: namespace, resource name/kind, hostname, path, Gateway/Ingress class, UTC failure timestamp, request ID, route conditions, Pod/Service/EndpointSlice summary, internal/external test results, and recent changes. Never paste raw TLS Secrets or full Pod environments.

## 15. Migrating from Ingress to Gateway API without losing ownership boundaries

Migration aims at **more than translating Ingress YAML into HTTPRoute**. User contracts and SLOs must stay intact.

### 15.1. Pre-migration inventory

- Which IngressClass serves which hosts?
- Which annotations drive rewrites, timeouts, auth, canaries, rate limits, headers, and WAF?
- Where do TLS termination and Secrets currently live? Are wildcard/renewal pipelines active?
- Which LB does DNS point to, with what IPv4/IPv6 and TTLs?
- Which namespaces/teams can create or edit Ingresses? Are there existing host conflicts?
- What are the backend Services, `pathType` semantics, regexes, gRPC, WebSocket, and streaming needs?

Never assume every Ingress annotation translates 1:1 to a standard Gateway API filter. Some capabilities require controller policy extensions, different route kinds, or proxy redesign.

### 15.2. Migration workflow

```text
Inventory Ingresses, annotations, DNS, certs & routes
         ↓
Platform stands up pilot GatewayClass/Gateway
         ↓
Define contract: listeners, hostnames, allowedRoutes, TLS
         ↓
App creates HTTPRoutes targeting existing backend Services
         ↓
Verify Accepted/ResolvedRefs + HTTP/TLS/auth/policies
         ↓
Canary traffic / DNS cutover per approved runbook
         ↓
Monitor error budget; roll back if gates fail
         ↓
Retire old Ingress/LB/certs after rollback window
```

**Never let two controllers compete over the same hostname** assuming deterministic ordering. Use staging environments, test hosts, explicit traffic cutover strategies, or approved DNS plans.

### 15.3. Rollback covers both infrastructure and applications

An app team can revert its old Route, yet if DNS moved to the new Gateway or old TLS Secrets/Ingress controllers were deleted, rolling back HTTPRoute alone is insufficient. The runbook must specify **who restores DNS/LB/listeners** and **who validates backends**; avoid deleting old controllers/Ingresses until the rollback window closes.

## 16. Ownership design checklist and self-check questions

### 16.1. Checklist before granting teams self-service routes

1. **Separate resource rights:** platform manages GatewayClass/Gateway/IngressClass/controller; apps manage Routes/Ingresses/Services in their namespaces.
2. **Publish endpoint contract:** gateway/listener/class, assigned hostnames, backend Service ports, TLS/DNS/route features.
3. **Govern `allowedRoutes`:** only approved namespaces attach; namespace label edits controlled by platform/admission.
4. **Constrain hostnames:** never rely on `allowedRoutes` alone to prevent host hijacking or route conflicts.
5. **Explicit `ReferenceGrant`:** cross-namespace backends authorized by the backend owner; cross-namespace Gateway attach uses `allowedRoutes`.
6. **Split TLS and Secrets:** PKI/cert rotation/ACLs belong to platform or security; never grant apps read rights to shared private keys.
7. **Test routing security:** verify auth/WAF/rate/rewrite/header policies per implementation, blocking bypasses and cross-tenant leaks.
8. **Verify backends:** Service selectors, Ready EndpointSlices, CNI/NetworkPolicy, and apps listening on exact ports.
9. **Dual-layer monitoring:** `Accepted`/`ResolvedRefs`/`Programmed`, LB/DNS/TLS, plus app latency/errors.
10. **Audit and GitOps:** resource owners, approvals, release IDs, immutable image digests, drift detection, and rollbacks.
11. **End-to-end testing:** Host/SNI, TLS, HTTP status, body, auth, latency, IPv4/IPv6 where needed.
12. **Define scaling limits:** gateway capacity, route quotas, backend autoscaling, and noisy-neighbor isolation.
13. **Maintain incident RACI:** who fixes Gateway, who fixes HTTPRoute, who owns DNS/certs, and who coordinates shared outages.
14. **Keep test environments isolated:** never alter public Gateways or delete others' namespaces for practice.
15. **Review controller/CRD changes:** feature support, release notes, conditions, and compatibility with existing routes.

### 16.2. Self-check questions

1. How do `IngressClass` and `Ingress` differ in scope and responsibility? Why doesn't creating an Ingress guarantee a live public URL?
2. In Gateway API, which teams typically own `GatewayClass`, `Gateway`, and `HTTPRoute`?
3. Why should an app team be allowed to edit `HTTPRoute` yet blocked from editing `Gateway` listeners?
4. Which two sides of Route attachment do `parentRefs` and `allowedRoutes` control?
5. A Gateway sets `from: All`. Does this automatically ensure each team uses only its own hostnames?
6. Why must namespace labels used in `allowedRoutes.from: Selector` be governed as sensitive privileges?
7. Does an HTTPRoute in `shop` pointing to a Service in the same namespace need a ReferenceGrant? What about pointing to a Service in `catalog`?
8. In which namespace must a ReferenceGrant for a cross-namespace backend Service be created?
9. Do `Accepted=True` and `ResolvedRefs=True` guarantee HTTP 200 from the Internet? What else must be checked?
10. Who should manage the public Gateway's TLS Secret, and why shouldn't every developer have read access to it?
11. An HTTPRoute was created yet `Gateway.status.addresses` is empty; who should investigate first?
12. When a Gateway Route is Accepted yet the Service EndpointSlice has zero Ready endpoints, which team usually owns the fix?
13. Why can a default-deny NetworkPolicy cause a valid route to return 503/timeout?
14. Are Ingress annotations portable across all controllers? What must be inventoried before migrating to Gateway API?
15. When a single hostname starts returning 404 after a route update, why shouldn't you immediately restart the entire Gateway controller?
16. When all hosts fail HTTPS simultaneously, who leads triage first and what data must be gathered?
17. Why does changing DNS or deleting old Ingresses too early make migration rollback difficult?
18. Can standard RBAC directly restrict `HTTPRoute.spec.hostnames` per hostname value? Which control layer is needed?

**Answer hints:** (1) Class selects controller at cluster scope, Ingress declares namespaced routing rules; still requires controller/LB/DNS/TLS/backends. (2) GatewayClass/Gateway belong to platform; HTTPRoute belongs to app per contract. (3) Listeners carry multi-tenant blast radius. (4) Route proposes parent; Gateway governs permitted route kinds/namespaces attaching. (5) No; requires hostname policies/ownership. (6) Teams could self-grant attachment by editing labels. (7) Same namespace: no; cross-namespace: needs grant on backend side. (8) In namespace `catalog`. (9) No; needs Gateway Programmed/address, DNS, TLS, dataplane, policies, backend readiness. (10) Platform/PKI; protects private keys. (11) Platform/controller/LB. (12) App/Service/Pod, possibly coordinating with CNI. (13) Traffic from gateway Pods to backend Pods may be blocked. (14) No; inventory extensions and map to supported filters/policies. (15) Isolate the specific host/path/Route first to avoid disrupting all tenants. (16) Platform/security, gathering cert expiry/SNI/Gateway/controller/logs. (17) Rolling back Route does not restore DNS/LB/certs. (18) Standard RBAC cannot enforce deep field constraints; use validating admission/GitOps reviews.

**Key takeaway:** **Separating responsibilities is not simply splitting resources across namespaces; it is a verifiable delegation contract.** With Ingress, platform owns class/controller/LB and apps own Ingress within guardrails. With Gateway API, platform manages **GatewayClass/Gateway/listeners/TLS**, apps manage **HTTPRoute/Service/Pods**, while `allowedRoutes`, hostname policies, `ReferenceGrant`, RBAC, admission, and GitOps enforce the boundaries between them. During incidents, trace **DNS/TLS → Gateway/Ingress listener and Route status → Service/EndpointSlice → Pod/NetworkPolicy → application**, then route fixes to the right owner at the right layer.
