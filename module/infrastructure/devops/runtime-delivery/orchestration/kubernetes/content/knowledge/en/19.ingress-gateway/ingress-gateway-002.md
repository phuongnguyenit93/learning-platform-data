# Ingress Resource, IngressClass, and the Requirement for an Ingress Controller

## 1. The problem: Ingress created successfully, yet the website remains unreachable

An application on Kubernetes has a healthy Deployment and `ClusterIP` Service. The development team wants external access via `https://shop.example.com`, so they add an `Ingress` object, see the `created` message, and assume the website has been published to the Internet. However, the browser still times out; `kubectl get ingress` shows no `ADDRESS`, or it returns an address but yields HTTP 404/503.

Why? **Ingress is a declaration of desired HTTP/HTTPS routes, not a running reverse proxy.** The Kubernetes API server stores the Ingress resource; a compatible **ingress controller** is required to watch and realize those routes on actual network infrastructure.

In the **Ingress and Gateway** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, this lesson connects Pods, Deployments, Services, DNS, TLS, networking, RBAC, and safe operations under the **desired state** principle.

After this lesson, you will be able to:

1. Describe the distinct roles of an **Ingress resource**, **IngressClass**, and **ingress controller**.
2. Read/write the `networking.k8s.io/v1` Ingress API with host, path, `pathType`, backend Service, default backend, and TLS.
3. Explain the meaning of `ingressClassName`, `IngressClass.spec.controller`, default class, and the legacy class annotation.
4. Identify the required components for an external client to reach a Pod: DNS → IP/load balancer → ingress controller → backend Service → Pod.
5. Distinguish standard Ingress behavior from **controller-dependent** annotations/features such as rewrites, authentication, redirects, and rate limiting.
6. Diagnose an Ingress accepted by the API that lacks a controller, has no published address, has a failing backend, or has misconfigured TLS.
7. Practice a lab with two hostnames and two separate backends, using only an **already existing ingress controller** on the lab cluster.
8. Evaluate when Ingress meets requirements and when to explore Gateway API instead of stuffing non-standard features into annotations.

> **Safety scope:** The `*.example` hostnames in this lesson are for learning only; there is no real public DNS/certificate. The lab does not install an ingress controller, create/edit cluster-wide IngressClasses, or alter firewalls, load balancers, nodes, or production DNS. When the cluster lacks a suitable controller, stop at reading and analyzing manifests.

## 2. Three easily confused components: Ingress, IngressClass, controller

### 2.1. Ingress resource: routing rules at the API level

`Ingress` is a **namespaced** Kubernetes resource, typically declaring:

- Which hostname does the client request?
- Which URL path routes to which Service?
- What are the backend Service name and port?
- Is there TLS termination and a corresponding certificate Secret?
- If no rule matches, is there a default backend?

An Ingress **does not by itself**:

- Run NGINX/Envoy/HAProxy or any other proxy.
- Create application Pods, open ports 80/443 on the Internet, or allocate a public IP.
- Create DNS records, certificates, TLS Secrets, or WAF policies.
- Change a backend Service from `ClusterIP` to `LoadBalancer`.
- Guarantee that any controller will pick up and process its rules.

### 2.2. IngressClass: identifying the controller class

`IngressClass` is a **cluster-scoped** resource. It indicates **which type of controller** is expected to handle Ingresses referencing that class, via `spec.controller` and optionally controller-dependent `spec.parameters`.

**Illustrative example, do not apply:**

```yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: public-web
spec:
  controller: example.com/ingress-controller
```

`example.com/ingress-controller` is merely a placeholder identifier. For Ingress to actually work, the cluster must have a controller configured to handle this class. **Creating an IngressClass does not install an ingress controller.**

### 2.3. Ingress controller: realizing desired state

An ingress controller is software or a cloud-integrated service that continuously watches the API and configures corresponding HTTP/HTTPS paths. Some implementations run inside the cluster via a Deployment/DaemonSet with a Service to receive traffic; others orchestrate provider-managed load balancers/proxies.

A controller can:

1. Watch the Ingresses it is configured to manage.
2. Read IngressClass, Service, EndpointSlice, TLS Secrets, and other required resources.
3. Build route configurations, virtual hosts, upstreams/backends, and certificates.
4. Reconfigure the reverse proxy or load balancer within its ownership scope.
5. Publish status/Events/metrics to report reconciliation results, depending on product capabilities.
6. Reconcile again when Ingress, Service, endpoints, or TLS Secrets change.

A controller may be running and still **not** handle an Ingress if `ingressClassName` does not match, namespaces are restricted, RBAC is missing, or rules are unsupported by the controller.

### 2.4. Summary table

| Component | Kubernetes scope | Role | Serves HTTP by itself? |
| --- | --- | --- | --- |
| `Ingress` | Namespace | Defines desired host/path/TLS/backend | **No** |
| `IngressClass` | Cluster | Declares class and identifies handling controller | **No** |
| **Ingress controller** | Operational component, usually in-cluster or cloud | Reconciles and provides ingress datapath/load balancer | **Yes, if deployed/configured properly** |
| Backend `Service` | Namespace | Stable name/port to locate Pod endpoints | Not an external HTTP gateway by itself |
| Backend `Deployment/Pod` | Namespace | Runs application handling requests | Yes, on app port if Ready |
| Public/private DNS | External or cluster-integrated | Points hostname to a reachable address | Does not process app requests |
| TLS Secret | Namespace | Holds cert/private key for termination when supported | Does not issue certificates itself |

**Key takeaway:** Ingress = *declaration*, IngressClass = *specifies handling class*, ingress controller = *enforcing component*.

## 3. Request path: client to backend

### 3.1. Typical architecture

```mermaid
flowchart LR
    B["Client: GET https://shop.example.com/"] --> DNS["DNS: shop.example.com -> ingress endpoint"]
    DNS --> LB["External LB / public IP / private VIP"]
    LB --> CTRL["Ingress controller / reverse proxy"]
    CTRL --> SVC["Service shop-web:80"]
    SVC --> ES["EndpointSlice: Ready Pods"]
    ES --> POD["Backend Pod:8080"]
    API["Ingress + IngressClass + TLS Secret"] -. "controller reconcile" .-> CTRL
```

Not every request actually **passes through an ingress controller Pod**: with some cloud controllers, an Ingress resource causes the provider to create/configure an LB directly, while the controller works primarily in the control plane. The diagram represents **one common logical path**, not a mandatory physical topology.

### 3.2. Control plane and data plane

- **Control plane:** Kubernetes API stores Ingress/Service/EndpointSlice/Secret; the ingress controller reconciles and updates configuration.
- **Data plane:** The client sends TCP/TLS/HTTP packets to the published ingress address; the reverse proxy/LB selects a backend and forwards the request.
- **Backend application:** Pods process HTTP; Pod readiness and reachability from the ingress datapath to Service/Pod determine the outcome.

A successful `kubectl apply` primarily confirms that **the API accepted the configuration**. It does not prove DNS is right, the proxy picked up the rule, network paths work, TLS is valid, or the backend returns HTTP 200.

### 3.3. Ingress controller Service vs. application Service

Two Services may appear together:

| Service | Purpose | Example |
| --- | --- | --- |
| **Controller entrypoint Service** | Brings external traffic to the proxy/controller if required by the deployment model | `LoadBalancer`, `NodePort`, or platform-specific config |
| **Application backend Service** | Targeted by Ingress routes to content-serving Pods | Usually `ClusterIP` |

You do not need to set every backend Service to `LoadBalancer` once a suitable controller serves as a shared entry point. This reduces the number of public endpoints and centralizes HTTP/TLS policies, though it also creates a critical component requiring HA, scaling, and security management.

### 3.4. Failures at each hop

- Wrong DNS → client cannot reach the ingress endpoint.
- Missing LB/entrypoint or blocked by firewall → timeout/connection refused.
- Controller not watching the class → Ingress is not programmed into routes.
- Host/path rule mismatch → usually returns default backend/404 per controller.
- Wrong backend Service name/port or no Ready endpoints → upstream error, commonly 502/503/504 depending on controller.
- NetworkPolicy/route blocks ingress-controller → backend → proxy timeout.
- Certificate mismatch with hostname or missing TLS Secret → browser reports TLS error, or controller serves default cert depending on config.

Do not treat a single HTTP status code as absolute proof: combine access/error logs, Ingress config, backend readiness, and Events.

## 4. Ingress API `networking.k8s.io/v1`

### 4.1. Minimal manifest with a single hostname

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-web
  namespace: shop
spec:
  ingressClassName: public-web
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-service
                port:
                  number: 80
```

This is a **conceptual manifest**; do not apply it before checking whether namespace `shop`, Service `shop-service`, and IngressClass `public-web` exist, which controller handles it, and which DNS/endpoint will be used.

Essential points to understand:

- `apiVersion: networking.k8s.io/v1`: the stable Ingress API currently in use.
- `metadata.namespace`: standard Ingress only references backend Services **within the same namespace**.
- `spec.ingressClassName`: name of an existing IngressClass, not a hostname or Service name.
- `rules[].host`: HTTP Host/SNI used for routing; does not create DNS records.
- `paths[].path`: URL path sent by the client.
- `pathType`: how the path is matched; must be declared explicitly in v1.
- `backend.service.name`: backend Service name.
- `backend.service.port.number` or `.name`: port declared on the **Service**, not an arbitrary container port number.

### 4.2. Hostname matching

An Ingress rule can specify a concrete host or omit the host. For example:

| `rules[].host` | General meaning |
| --- | --- |
| `shop.example.com` | Requests with the matching host |
| `*.example.com` | Wildcard for **one subdomain label** such as `shop.example.com`; does not match `api.shop.example.com` |
| No `host` specified | Rule may match HTTP traffic across hostnames reaching the ingress entrypoint, depending on rules/paths and controller |

Do not declare hostless rules on a shared ingress without careful thought: it may catch unintended traffic. **DNS must still point to the ingress address**, regardless of whether a host is declared on the object.

### 4.3. `pathType`: `Exact`, `Prefix`, `ImplementationSpecific`

| `pathType` | Example `path` | Matching requests | Notes |
| --- | --- | --- | --- |
| `Exact` | `/orders` | `/orders` | Exact match, case-sensitive per standard path matching |
| `Prefix` | `/orders` | `/orders`, `/orders/1` | Matches by **path elements**, does not match `/orders-old` |
| `ImplementationSpecific` | `/orders` | Depends on controller | May be interpreted as Exact/Prefix or another style |
| `Prefix` | `/` | Almost all paths starting with `/` | Can serve as the default path for a host |

**Crucial rule of Prefix:** `/foo/bar` matches `/foo/bar` and `/foo/bar/baz`, but does not match `/foo/barbaz`. The name `Prefix` does not mean raw byte-prefix comparison.

If multiple paths match, under standard Ingress semantics, **the longest matching path takes precedence; if lengths are equal, `Exact` takes precedence over `Prefix`**. Additional handling details may depend on the controller and configured annotations.

### 4.4. Path routing without automatic rewrite

```yaml
spec:
  ingressClassName: public-web
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: api-service
                port:
                  number: 8080
          - path: /
            pathType: Prefix
            backend:
              service:
                name: frontend-service
                port:
                  name: http
```

This is a **`spec` snippet**, not a complete YAML object. Normally, backend `api-service` still sees request paths like `/api/orders`, rather than having them rewritten to `/orders`. If the application only handles `/orders`, you must either:

1. Update the application to handle the `/api` prefix; **or**
2. Use a **specific** controller's rewrite feature after reading the exact version documentation and testing.

Do not paste rewrite annotations from one ingress controller into every manifest assuming they belong to the standard Kubernetes Ingress API.

### 4.5. Default backend

An Ingress can declare `spec.defaultBackend` to receive requests matching no rules, subject to controller behavior:

```yaml
spec:
  ingressClassName: public-web
  defaultBackend:
    service:
      name: fallback-web
      port:
        number: 80
```

If no default backend is declared, many controllers apply their own default behavior (for example returning 404). Do not assume it must return a specific page.

The default backend must also be a valid backend in the same namespace when using `service.name`. Do not use default backend as a way to bypass namespace constraints or accidentally expose an internal Service.

### 4.6. Resource-type backends

Alongside `backend.service`, the API also offers `backend.resource` to reference a resource in the same namespace by `apiGroup`/`kind`/`name`. Support for handling this backend type **depends on the ingress controller**.

In typical labs, use `backend.service` for a path verifiable via Service/EndpointSlice; do not treat resource backends as a universal way to point directly at a Deployment/Pod or another namespace.

## 5. IngressClass: coordinating multiple controllers and default selection

### 5.1. How Ingress links to a class

```mermaid
flowchart TB
    I1["Ingress A: ingressClassName = public-web"] --> CLASS1["IngressClass public-web"]
    CLASS1 --> CTRL1["Controller with matching identifier"]
    I2["Ingress B: ingressClassName = internal-web"] --> CLASS2["IngressClass internal-web"]
    CLASS2 --> CTRL2["Another controller or differently configured instance"]
    I3["Ingress C: no ingressClassName specified"] --> DEF{"Default IngressClass / controller behavior"}
```

Names `public-web` and `internal-web` are platform conventions. `IngressClass.spec.controller` must match the identifier that a controller is responsible for handling.

**Conceptual** example of two classes—do not create blindly in a shared cluster:

```yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: public-web
spec:
  controller: example.com/public-ingress
---
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: internal-web
spec:
  controller: example.com/internal-ingress
```

Both identifiers are **fictitious**. Using two different names does not automatically give the two classes separate public/private networks. Controllers, listeners/LBs, networks, and access permissions must be configured accordingly.

### 5.2. Default IngressClass and admission

Kubernetes supports marking an IngressClass as default with an annotation:

```yaml
metadata:
  annotations:
    ingressclass.kubernetes.io/is-default-class: "true"
```

When a new Ingress does not specify `ingressClassName`, API admission may populate the default class according to cluster mechanisms. If **multiple IngressClasses are marked default**, creating an Ingress **without specifying a class** may be rejected because a unique default cannot be determined.

For multi-controller/public-private setups, it is best to **explicitly declare `spec.ingressClassName`**. This aids exposure-boundary reviews and prevents unwanted shifts if cluster defaults change.

Some controllers can handle **classless** Ingresses via flags/compatibility configs. Therefore, omitting `ingressClassName` does not let you definitively conclude it will be ignored or definitively processed. Both admission and controller operating modes must be verified.

### 5.3. Legacy class annotation vs. `ingressClassName`

Prior to Ingress v1, many systems used:

```yaml
metadata:
  annotations:
    kubernetes.io/ingress.class: some-controller
```

This is a **legacy** method; implementations may still support it for compatibility. Do not use both the legacy annotation and `spec.ingressClassName` with different values simultaneously: controllers may handle them differently or admission/policy may reject them. For new manifests, prefer the standard `spec.ingressClassName` field and check the controller's migration guide.

### 5.4. `spec.parameters` does not standardize all controller config

IngressClass can reference extra parameters via `spec.parameters` pointing to a controller-defined resource, which may be namespaced or cluster-scoped depending on the API. **Schema, permissions, and effects** belong to each controller.

For instance, a controller might support parameters for shared/dedicated ingress, but you should not guess fields or create dummy CRDs on a cluster. The specific controller's documentation and deployed version are the source of truth on whether `parameters` is used.

### 5.5. Class name is not proof that a controller is running

A cluster may have IngressClass `public-web`, yet:

- The controller is not installed or has been removed.
- The controller is crashing, lacks leader election, or lost permission to watch resources.
- The controller is running, but its identifier/class configuration does not match.
- The controller is namespace-restricted, ignoring the Ingress in question.
- LB/entrypoint configuration is missing even though the controller reconciled.

Hence `kubectl get ingressclass` is only a **configuration check**, not a successful HTTP traffic test.

## 6. Why is an ingress controller mandatory?

### 6.1. Saving an API object does not mean someone enforces it

```text
kubectl apply -f ingress.yaml
  -> API server validates schema and RBAC/admission
  -> Ingress object exists in etcd
  -> No matching controller:
       No proxy/LB is forced to pick up that rule
       Status ADDRESS may remain empty
       DNS/hostname is not auto-configured
       Clients have no real HTTP path
```

For instance, an Ingress referencing class `unused-web` with no watching controller can still be accepted by the API (unless cluster admission policy forbids it). This creates no routing.

Do not solve this by **changing `Service.type` to `NodePort` while still expecting host/path routing to appear**. NodePort opens a port to the Service; it does not understand `rules[].host` or `pathType` from Ingress.

### 6.2. Common controller architectures

| Deployment model | How traffic arrives | Operational considerations |
| --- | --- | --- |
| In-cluster reverse proxy/controller | `LoadBalancer` Service, `NodePort`, or other entry point leading to controller Pods | Availability, replicas, resource limits, LB integration, TLS, upgrades |
| Proxy running on nodes via DaemonSet/hostNetwork (controller-dependent) | Node network ports and traffic forwarding infra | Avoid port conflicts, node placement, firewalls, rollouts |
| Cloud load balancer controller | Controller reconciles Ingress into provider LB/listeners/rules | IAM, quotas, cost, subnets/security groups, health checks |
| Multiple public and internal controllers | Each class points to a separate datapath/endpoint when configured properly | Separation of permissions, classes, DNS, and certs; preventing accidental public exposure |

**Kubernetes does not ship a single mandatory "built-in Ingress controller" installed by default** on every cluster. Managed Kubernetes, distributions, and local tools may or may not preinstall a controller. Specific controller names/versions must be checked against the actual cluster.

### 6.3. Controllers need API access

Depending on the solution, a controller typically needs permissions to read/watch Ingress, IngressClass, Service, EndpointSlice, and TLS Secrets; it may also need to update Ingress status or manage cloud resources.

Insufficient RBAC can stop a controller from reconciling; overly broad RBAC increases the blast radius if the controller is compromised. Apply the ServiceAccount and least-privilege permissions per official controller docs; do not grant `cluster-admin` to fix a 404.

### 6.4. The controller must have a network path to the backend

Even after the controller picks up rules, the data plane must still reach backend Pods/Services:

- Service exists and target port is correct.
- EndpointSlice has **Ready** backends according to scheduling/readiness conditions.
- NetworkPolicy allows traffic from the ingress-controller namespace/Pods to the backend port if backends are isolated.
- CNI/Pod routing/Service datapath functions properly.
- The application listens on the actual address and port.

An ingress controller cannot rescue a backend that binds only to `127.0.0.1` inside a Pod when requests from the Pod network to the Pod IP cannot get in.

## 7. Host, path, TLS, and DNS: four related yet distinct concepts

### 7.1. Host in Ingress differs from a DNS record

The rule:

```yaml
rules:
  - host: shop.example.com
```

does not create external `A`/`AAAA`/`CNAME` DNS records. DNS creation may be handled by operators, DNS infrastructure, or a separate controller (if deployed by the organization). It is not a built-in feature of the Ingress resource.

**Correct sequence:** identify a reachable ingress entry point → configure DNS pointing to the appropriate endpoint → verify Host header/HTTP route → add TLS and a matching certificate.

### 7.2. TLS termination in Ingress

Configuration example on an Ingress in namespace `shop`:

```yaml
spec:
  ingressClassName: public-web
  tls:
    - hosts:
        - shop.example.com
      secretName: shop-tls
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-service
                port:
                  number: 80
```

This is a **spec snippet**, not a full manifest. `shop-tls` is typically a `kubernetes.io/tls` Secret with matching `tls.crt` and `tls.key`, located in the **same namespace as the Ingress**. The certificate must be valid, unexpired, and have a SAN matching the hostname.

Ingress API describes client-to-ingress TLS termination; in standard setups, TLS terminates at the ingress controller/LB, and the proxy then forwards HTTP to the backend as shown above. **Proxy-to-backend TLS, mutual TLS, TLS passthrough, and redirect policies** depend on controller capabilities/configs or different architectures.

Do not confuse declaring `tls.secretName` with **automatic certificate issuance**. If cert-manager or a certificate controller is installed, that is a separate component with its own configuration and policies.

### 7.3. SNI, Host header, and hostname matching conditions

- When clients connect over HTTPS, **SNI** helps the endpoint select the right certificate/virtual host.
- The HTTP `Host` header (HTTP/2 uses authority) drives HTTP routing.
- The TLS certificate must be valid for the **hostname used by the client**, not just the LB IP.
- Testing HTTP with `curl -H 'Host: ...'` can verify Host-header routing without public DNS.
- Standard HTTPS testing requires a real name with a valid cert; `curl --resolve host:443:IP https://host/` directs the connection while preserving SNI and certificate verification for that host.

**Avoid using `curl -k` as a production "fix."** It skips certificate verification, easily masking CA/SAN/expiry misconfigurations or spoofing. It should only appear in approved diagnostic scenarios, not as a default lab step.

### 7.4. HTTPS redirect is not uniform across all controllers

Ingress `tls:` does not guarantee every controller automatically redirects HTTP port 80 to HTTPS port 443 in the same way. Some controllers enable it by default or support annotations/policies; others require separate listener/redirect configuration.

For production apps, check simultaneously:

1. Certificate and SNI.
2. Port 443/TLS listener actually exposed.
3. HTTP → HTTPS redirect behavior, status code, and interaction with any front-end LB.
4. `X-Forwarded-Proto`, `Forwarded` headers, and trust boundaries.
5. Redirect loops caused by both the app and proxy forcing HTTPS without agreeing on how to detect the original protocol.

## 8. Backend Service, EndpointSlice, and readiness

### 8.1. Ingress backend references the Service port

Suppose the Service is:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: shop-service
  namespace: shop
spec:
  selector:
    app: shop
  ports:
    - name: web
      port: 80
      targetPort: 8080
```

Ingress can use:

```yaml
backend:
  service:
    name: shop-service
    port:
      name: web
```

The controller relies on the Service and endpoints to reach real Pods. `port.name: web` must match the **Service port name**, which need not match the container port name; if `port.number: 80` is used, that is the **Service port**, whereas `targetPort: 8080` points to the application port.

### 8.2. A Service can exist without ready backends

```mermaid
flowchart LR
    I["Ingress route"] --> S["Service shop-service:80"]
    S --> E{"Does EndpointSlice have Ready endpoints?"}
    E -->|Yes| P["Application Pod:8080"]
    E -->|No| F["No eligible upstream / error per controller"]
```

Possible causes:

- Service selector does not match `Pod.metadata.labels`.
- Deployment has no Ready replicas due to image pull, crash, or failing startup/readiness probes.
- Wrong Service `targetPort` or missing named port declaration.
- NetworkPolicy blocks the controller from reaching endpoints.
- Pods are terminating and endpoints are marked not ready.
- Controller has not synced EndpointSlice changes or lacks read permissions.

To diagnose, check **Service, EndpointSlice, Pod readiness, and controller logs** in order; do not just tweak Ingress host/path.

### 8.3. NetworkPolicy: route is right, yet traffic is still blocked

The application namespace and ingress-controller namespace may have separate policies. If the backend has ingress isolation, a policy is needed permitting connections from the controller Pod/namespace identity to the target port.

Exact rules depend on the CNI and active selectors. **Do not open inbound traffic to an entire namespace just because Ingress returns 504**; inspect flow/policy logs, confirm where the controller actually runs, and permit only the needed source/port.

### 8.4. Pods and Service in the Ingress's namespace need not match the controller's namespace

Ingress `shop/shop-web` and Service `shop/shop-service` live in the **same namespace `shop`**. The ingress controller can run in a separate namespace like `ingress-system` depending on the distribution. This is valid: the controller watches resources and sends traffic to backends over the cluster network per permissions/policies.

Do not misinterpret this as requiring "putting the ingress controller into the application namespace" or "referencing a Service from another namespace via prefix." With standard Ingress backend Services, the namespace is inferred from the **Ingress namespace**.

## 9. Multiple ingress controllers: public, internal, and conflict risks

### 9.1. When are multiple tiers needed?

An organization may run:

- `public-web` receiving Internet traffic from an external LB.
- `internal-web` receiving traffic only through a private LB/VPC.
- Dedicated controllers for specific workloads or compliance zones.

True isolation requires **separate controller/entrypoint configurations**, network policies/ACLs, hostnames, DNS, RBAC, and appropriate Ingress creation permissions. Merely renaming an `IngressClass` does not create isolation.

### 9.2. Avoid two controllers fighting over one Ingress

Some controllers have modes that accept classless Ingresses or legacy annotations. If both pick up the same resource:

- Two controllers may create duplicate configs/LBs.
- The `status.loadBalancer` field may be overwritten in contention.
- Traffic enters the wrong public/private datapath.
- Debugging becomes harder because access logs diverge.

When running multi-controller setups, use explicit classes, clear watch/class filters, namespace restrictions where supported, and verify that each Ingress is managed only by the **intended controller**.

### 9.3. Default class and Ingress creation permissions

In multi-tenant environments, anyone authorized to create public Ingresses could potentially expose an internal Service to the Internet. Therefore:

- Control `create/update/patch ingress` permissions by namespace/team.
- Manage cluster-scoped IngressClasses via the platform team.
- Enforce which namespaces may use public/internal classes via admission policy if required by the organization.
- Restrict dangerous controller annotations, such as features allowing raw proxy configuration injection.
- Monitor route/TLS ownership and detect duplicate hostnames per policy.
- Separate credentials/certificates and prevent app teams from reading another tenant's Secrets.

Kubernetes RBAC **does not natively enforce a policy like "namespace A may only use IngressClass X."** Restricting by class/hostname typically requires admission/policy engines or dedicated controller mechanisms.

## 10. Ingress vs. LoadBalancer Service and Gateway API

### 10.1. When is Ingress suitable?

The Ingress API suits **HTTP/HTTPS** routing based on host/path where an existing ingress controller fulfills system needs:

- Multiple hosts/paths sharing one HTTP/TLS entry point.
- TLS termination at the gateway/reverse proxy.
- Routing to multiple backend Services.
- Observing HTTP metrics/logs and upstream health via the controller.

If you only need to expose a TCP/UDP Service by port, `Service.type: LoadBalancer` or a suitable L4/network solution may be simpler; **standard Ingress API does not define arbitrary TCP/UDP routing**.

### 10.2. Scope and limitations of the Ingress API

Ingress is a stable API in Kubernetes, but **the Ingress API feature set is frozen**; modern routing capabilities are directed toward newer APIs like **Gateway API**. This **does not mean** Ingress has been removed or is unusable.

Features not comprehensively standardized in core Ingress:

- Complex header-based matching/weighted traffic splitting.
- Advanced redirects/rewrites.
- Cross-namespace delegation and multi-team route authorization.
- TCP/UDP routing.
- Complex TLS policies, authentication, rate limiting, WAF.
- Advanced traffic policies and gateway/route ownership separation.

Many controllers provide custom annotations or CRDs to fill these gaps; the trade-off is **reduced portability** and vendor/version-dependent behavior.

### 10.3. How does Gateway API differ conceptually?

Gateway API separates roles/layers into `GatewayClass`, `Gateway`, and `HTTPRoute`:

| Ingress | Gateway API (conceptual) |
| --- | --- |
| `IngressClass` | `GatewayClass` identifies implementation class |
| `Ingress` holds host/path rules and TLS in one object | `Gateway` describes listeners/entry point; `HTTPRoute` describes routes attached to listeners |
| Cross-namespace backends and delegation are limited in standard Ingress | Controlled delegation/reference mechanisms exist in Gateway API when supported by implementation |
| Advanced features mostly via annotations/CRDs | Clearer extension model for HTTP routing features in the appropriate API |
| Needs an ingress controller | Needs a compatible Gateway API controller; **does not work on its own** if only CRDs/routes are created |

Do not convert every Ingress to Gateway API immediately just because it is newer. Check controller support, feature availability, API version status, SLOs, migration path, and organizational permissions.

## 11. Lab A: identify existing IngressClass and ingress controller (read-only)

This lab **does not assume the cluster has a controller**. Its goal is to decide whether the routing lab can proceed before creating routes.

### 11.1. Prerequisites

- `kubectl` and an **authorized dev/lab cluster**, not production.
- Permission to read IngressClass; reading controller/`kube-system` namespaces depends on RBAC.
- Examples use context `kind-lab-k8s`: **replace with your actual lab cluster context** if different.
- Do not install an ingress controller, edit IngressClass, or grant `cluster-admin` in this lesson.

Check context and connectivity:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s auth can-i list ingressclasses
```

If you lack `list ingressclasses` permission, ask the platform team which class and ingress controller are approved; do not escalate privileges just for the lab.

### 11.2. Find existing classes

```bash
kubectl --context=kind-lab-k8s get ingressclasses -o wide
kubectl --context=kind-lab-k8s get ingressclasses -o yaml
```

Inspect:

- `metadata.name`: value expected in `ingressClassName`.
- `spec.controller`: controller identifier.
- `metadata.annotations["ingressclass.kubernetes.io/is-default-class"]`: default class if set.
- `spec.parameters`: parameter resource if the class is configured with one.

**Do not conclude the controller is healthy simply because the class exists.** Obtain documentation/observations from the platform team regarding the controller, datapath, and endpoint.

### 11.3. Inspect the controller per available permissions

If RBAC allows reading system namespaces:

```bash
kubectl --context=kind-lab-k8s -n kube-system get deployments,daemonsets,pods
kubectl --context=kind-lab-k8s -n kube-system get services
```

**This is only one reference point.** The controller may reside in another namespace (or outside the cluster if cloud-managed); not seeing it in `kube-system` does not prove it does not exist.

Record the **verified** facts:

```text
LAB_CONTEXT       = confirmed dev/lab context
INGRESS_CLASS     = real approved IngressClass name
CLASS_CONTROLLER  = spec.controller of the class
CONTROLLER_STATUS = whether the corresponding controller is running/reconciling
ENTRYPOINT        = controller IP/DNS or Service permitted for use
BACKEND_ACCESS    = whether the controller can reach Services/Pods in the lab namespace
```

If a suitable class or controller is missing, **stop the live lab** here; you may read the manifests in later sections, but do not create IngressClasses/privileged controllers or modify production LBs.

## 12. Lab B: two backends and one Ingress routing by hostname

This lab is **executed only** when Lab A confirms a working ingress controller and an authorized IngressClass. Use two nginx Deployments returning distinct HTML content for easy testing, backed by two `ClusterIP` Services. Neither certificates nor public DNS are needed since HTTP is tested via `Host` headers against the test entry point.

### 12.1. Prepare the namespace

You need permissions to create Namespaces, ConfigMaps, Deployments, Services, and Ingresses in the lab cluster, plus ability to pull `nginx:stable-alpine`.

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s create namespace ingress-demo
kubectl --context=kind-lab-k8s -n ingress-demo auth can-i create deployments
kubectl --context=kind-lab-k8s -n ingress-demo auth can-i create services
kubectl --context=kind-lab-k8s -n ingress-demo auth can-i create ingresses
```

If `ingress-demo` already exists, stop and check its owner/resources; do not overwrite a shared namespace.

### 12.2. Create two separate backends

Save `ingress-backends.yaml` with **six objects**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: blue-html
  namespace: ingress-demo
data:
  index.html: |
    <html><body>BLUE BACKEND</body></html>
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: green-html
  namespace: ingress-demo
data:
  index.html: |
    <html><body>GREEN BACKEND</body></html>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-blue
  namespace: ingress-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-blue
  template:
    metadata:
      labels:
        app: web-blue
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
          volumeMounts:
            - name: html
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: html
          configMap:
            name: blue-html
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-green
  namespace: ingress-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-green
  template:
    metadata:
      labels:
        app: web-green
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
          volumeMounts:
            - name: html
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: html
          configMap:
            name: green-html
---
apiVersion: v1
kind: Service
metadata:
  name: web-blue
  namespace: ingress-demo
spec:
  type: ClusterIP
  selector:
    app: web-blue
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: web-green
  namespace: ingress-demo
spec:
  type: ClusterIP
  selector:
    app: web-green
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Why is this example testable?**

- Each Deployment has a distinct selector and one nginx Pod serving distinct content.
- Each ConfigMap provides an `index.html` file; mounted at nginx's document root, the returned body is clearly distinguishable.
- Both Services are `ClusterIP`, not self-exposed to the Internet.
- Ingress will use **Service port 80**, which forwards to the named container port `http`.
- Readiness checks `GET /` from kubelet, ensuring the Service selects only ready backend Pods per Kubernetes rules.

Apply the manifest before creating the Ingress:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f ingress-backends.yaml
kubectl --context=kind-lab-k8s apply -f ingress-backends.yaml
kubectl --context=kind-lab-k8s -n ingress-demo \
  rollout status deployment/web-blue --timeout=180s
kubectl --context=kind-lab-k8s -n ingress-demo \
  rollout status deployment/web-green --timeout=180s
kubectl --context=kind-lab-k8s -n ingress-demo \
  get deployments,pods,services -o wide
kubectl --context=kind-lab-k8s -n ingress-demo \
  get endpointslices -l kubernetes.io/service-name=web-blue
kubectl --context=kind-lab-k8s -n ingress-demo \
  get endpointslices -l kubernetes.io/service-name=web-green
```

If nginx is not Ready or EndpointSlice has no eligible backends, fix the Pod/Service first; do not rush to create Ingress and blame the controller.

### 12.3. Create an Ingress with two hostnames

Save `ingress-hosts.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: host-routing-demo
  namespace: ingress-demo
spec:
  ingressClassName: REPLACE_WITH_APPROVED_CLASS
  rules:
    - host: blue.apps.example
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-blue
                port:
                  number: 80
    - host: green.apps.example
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-green
                port:
                  number: 80
```

**Before applying**, replace `REPLACE_WITH_APPROVED_CLASS` with the **`IngressClass.metadata.name` verified in Lab A**. Do not use `spec.controller` as the value for `ingressClassName`; they are two different fields.

Hostnames `blue.apps.example` and `green.apps.example` are only for Host-header testing; no public DNS or TLS Secret is needed for this HTTP lab. Do not use production hostnames unless authorized.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f ingress-hosts.yaml
kubectl --context=kind-lab-k8s apply -f ingress-hosts.yaml
kubectl --context=kind-lab-k8s -n ingress-demo \
  get ingress host-routing-demo -o yaml
kubectl --context=kind-lab-k8s -n ingress-demo \
  describe ingress host-routing-demo
```

`--dry-run=server` checks API/admission only; it **does not prove** the IngressClass has a healthy controller or working HTTP path. Inspect Events/status and controller observations per your permissions.

### 12.4. Test the ingress path with Host headers

Only after confirming **the ingress entry point is actually reachable from the test environment**, use the address provided by the platform team or `status.loadBalancer.ingress` if published by the controller.

For example, if you have a **reachable IP**, replace `INGRESS_IP` with the verified real address:

```bash
curl --connect-timeout 5 -m 15 \
  -H 'Host: blue.apps.example' http://INGRESS_IP/
curl --connect-timeout 5 -m 15 \
  -H 'Host: green.apps.example' http://INGRESS_IP/
```

Expect responses containing `BLUE BACKEND` and `GREEN BACKEND`, respectively. Testing over HTTP works only for a **lab** entry point permitting HTTP port 80; if the controller accepts HTTPS only, use a real hostname/certificate or test method per platform TLS policy.

If the ingress entry point is an LB **DNS hostname**, replace `INGRESS_IP` with the permitted DNS endpoint; the Host header still selects the HTTP rule. If the controller does not publish an ADDRESS or no reachable endpoint exists, **do not allocate a public IP yourself** or edit the controller Service just to force the lab to run.

On clusters with internal-only endpoints, alternatives include testing from a client already on the private network or using port-forward to a **verified controller entrypoint Service**, if RBAC and controller architecture allow. Do not guess controller Service/namespace names.

### 12.5. Distinguish backend errors from ingress errors

If `curl` does not return the expected page:

1. Check `kubectl get ingress` and `describe ingress` to verify class, host, and path.
2. Confirm the controller is actually watching the class and has an HTTP-serving endpoint.
3. Check `kubectl get svc` and EndpointSlices for both backends.
4. Check backend Pod `Ready` status and nginx logs.
5. Test the Service from an in-cluster client Pod **if permitted** to separate backend errors from ingress.
6. Check NetworkPolicy between the controller and namespace `ingress-demo`.
7. Inspect controller access/error logs through the platform team **without** escalating permissions arbitrarily.

Receiving HTTP 404 when the Host header is `wrong.apps.example` may be expected unmatched-rule behavior. If the Host header is right yet you still get 404, check controller/class, route config, and paths; do not assume everything is fine just because Status `ADDRESS` is populated.

## 13. Lab C (optional): TLS and proper hostname verification

Do not use fake TLS Secrets to declare a TLS setup working. Perform this section only when you have a **real lab hostname**, suitable DNS/endpoint, and a certificate issued via a safe process.

### 13.1. TLS Secret requirements

Create/sync a `kubernetes.io/tls` Secret in **namespace `ingress-demo`**, performed by a certificate management tool or authorized operator. The Secret must contain:

- `tls.crt`: certificate chain matching the hostname, unexpired.
- `tls.key`: matching private key, **never put into Git, chat, or logs**.
- Secret read permissions restricted to necessary users and controllers.

You do not need to export `Secret.data` or paste private keys into the terminal to inspect them. If cert-manager is installed, use the organization's certificate issuance resources and workflow; **the Ingress API does not issue certs itself**.

### 13.2. Add a TLS block to Ingress

Example using an **owned hostname with a valid issued cert** `blue.lab.example.org`; this is only a placeholder—replace with an authorized real name:

```yaml
spec:
  ingressClassName: REPLACE_WITH_APPROVED_CLASS
  tls:
    - hosts:
        - blue.lab.example.org
      secretName: blue-lab-tls
  rules:
    - host: blue.lab.example.org
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-blue
                port:
                  number: 80
```

This is a snippet for configuring **one host**, not a complete Ingress; when deploying, ensure the host in `tls.hosts` matches the route and certificate SAN.

### 13.3. Verify HTTPS without skipping certificate validation

With a real ingress IP and a hostname with a valid cert:

```bash
curl -v --connect-timeout 5 \
  --resolve blue.lab.example.org:443:INGRESS_IP \
  https://blue.lab.example.org/
```

Replace all placeholders. `--resolve` forces connection to the lab IP while **preserving the hostname in the URL and TLS SNI**, allowing chain/certificate validation for the hostname. **Do not use `-k` to hide errors.**

Things to verify: certificate matches hostname and validity window, HTTP response from backend, `X-Forwarded-Proto`/redirect if applicable, controller access logs, and SLO targets.

## 14. Troubleshooting: Ingress has no address or returns HTTP errors

### 14.1. Eight-step runbook

1. **Context/namespace:** Are you inspecting the right cluster and the namespace containing the Ingress?
2. **Ingress object:** Are host/path rules, backend Service port, `ingressClassName`, and TLS Secret name correct?
3. **IngressClass:** Does the object exist, does `spec.controller` match a deployed controller, and is there default-class contention?
4. **Controller:** Is the controller running/authorized to watch Ingress/Service/EndpointSlice/Secret, and is it picking up this resource?
5. **Entrypoint:** Is there an actual LB/NodePort/private endpoint, port 80/443 listener, and network path from client to it?
6. **Backend:** Are Service selector, Ready EndpointSlice, `targetPort`, app health, and network policy from controller to Pod valid?
7. **DNS/TLS:** Do DNS target, HTTP Host header/SNI, certificate chain/SAN/expiry, and HTTPS redirect match?
8. **Post-fix:** Fix the authoritative manifest/controller policy source, verify rollout, status, logs, response codes, and document root cause.

### 14.2. Read-only inspection commands without viewing secret data

Adjust context, namespace/app names to match your permitted environment:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get ingressclasses -o wide
kubectl --context=kind-lab-k8s -n ingress-demo \
  get ingress host-routing-demo -o wide
kubectl --context=kind-lab-k8s -n ingress-demo \
  describe ingress host-routing-demo
kubectl --context=kind-lab-k8s -n ingress-demo \
  get service web-blue web-green
kubectl --context=kind-lab-k8s -n ingress-demo \
  get endpointslices -l kubernetes.io/service-name=web-blue
kubectl --context=kind-lab-k8s -n ingress-demo \
  get endpointslices -l kubernetes.io/service-name=web-green
kubectl --context=kind-lab-k8s -n ingress-demo \
  get pods -o wide
kubectl --context=kind-lab-k8s -n ingress-demo \
  get events --sort-by=.metadata.creationTimestamp
```

If you lack permission to read IngressClass or controller namespaces, coordinate with the platform team to obtain verified status/class details. Do not request `cluster-admin` if minimal read permissions suffice.

### 14.3. Symptom and hypothesis table

| Symptom | Causes worth checking | Evidence |
| --- | --- | --- |
| `kubectl apply` succeeds, Ingress has no ADDRESS | Missing controller, class mismatch, not yet reconciled, controller doesn't write status, LB unprovisioned | `get ingressclass`, controller status/events, LB resources |
| `IngressClass` exists but route does not work | Class does not deploy a controller; controller crashing or misconfigured | Controller health/config and RBAC permissions |
| DNS returns NXDOMAIN | Missing DNS record or wrong zone | DNS query, domain owner |
| DNS points right, TCP times out | LB/port/firewall/route or listener unready | Network path client → ingress entry point |
| HTTP 404 | Host/path mismatch, default backend, controller ignores route, or app returns 404 | Host header, route config, access logs |
| HTTP 502 | Upstream failed to respond properly / gateway error per implementation | Controller error logs, backend health, protocol mismatch |
| HTTP 503 | No healthy upstream/Service endpoints or controller unavailable per implementation | EndpointSlice, readiness, controller status |
| HTTP 504 | Timeout to upstream or request took too long per implementation | Request timing, network policy, app logs |
| Rule `/api` returns 404 at backend | App does not handle prefix; Ingress does not auto-rewrite | App routes and controller rewrite config |
| `ClusterIP` Service works from Pod, ingress fails | Entry point/controller/class/network policy to backend | Controller route, Pod source, ingress metrics |
| HTTPS certificate mismatch | Wrong TLS Secret or SAN/hostname/SNI | Certificate chain verified by client, TLS config |
| HTTPS redirect loop | LB/proxy/app disagree on HTTP/HTTPS, header forwarding | `Location` chain, trusted proxy config |
| Tenant unexpectedly exposed publicly | Wrong class/default class or policy failing to limit exposure | Ingress spec, LB endpoint, admission policy |
| Ingress overwritten by controller | Multiple controllers watching class/classless or GitOps reverting | Controller flags, logs, field ownership, reconcilers |
| Pod Ready yet proxy times out | NetworkPolicy, CNI routing, `targetPort`, or different upstream TLS | Controller-to-Pod connectivity, Service/EndpointSlice |

**Do not map 502/503/504 to one absolute cause**: each reverse proxy/LB has distinct behavior and error pages. Check controller type, version, config, and logs.

### 14.4. Statuses to interpret accurately

- `kubectl get ingress` shows `ADDRESS`: address published in `status.loadBalancer` if written by controller; **does not prove** reachability from all networks.
- Empty `Ingress ADDRESS`: controller may not have written status yet or system uses a different endpoint; **does not automatically prove** the controller is absent.
- Empty `Service.status.loadBalancer.ingress`: if Service is `LoadBalancer` and cloud is provisioning an IP, it may be pending; for `ClusterIP`, do not expect this field.
- Backend Pod `Ready=True`: proves probe readiness, **not** that the ingress controller can reach the backend.
- TLS Secret exists: does not prove the certificate has matching SAN, is unexpired, or is currently loaded by the controller.

## 15. Security and safe operations

### 15.1. Public/private boundaries

An Ingress class can create a public endpoint depending on controller/LB configuration, resulting in broader exposure than a `ClusterIP` Service. Before opening a host/path, ask:

1. Are hostname/domain usage and ownership approved?
2. Does the app truly need Internet access, or only private VPC access?
3. Who issues/rotates TLS certificates, and who can read the Secret?
4. Are app authentication/authorization and appropriate rate limiting/WAF in place?
5. Is the backend protected by NetworkPolicy and ingress/egress rules?
6. Could access logs leak tokens/query strings, cookies, or personal data?
7. Does the controller restrict malicious annotations/snippets and config injection?
8. Is there a mechanism to detect duplicate hostnames/route hijacking across tenants?

TLS termination protects the path from client to ingress endpoint; it does not replace **authentication, authorization, or encryption on other hops**.

### 15.2. Source of truth and GitOps

Keep Ingress, Service, Deployment, TLS references, and related policies in the organization's approved source of truth. When modifying:

- Review changes to hostname, path, class, public/private exposure, and backend port.
- Use dry-run/admission in valid environments; avoid creating resources just to see errors.
- Confirm the active IngressClass and controller before rollout.
- Watch backend readiness before shifting traffic.
- Monitor access/error logs, request latency, and HTTP 4xx/5xx after applying.
- Have a rollback plan for both routes and certificates if changes are incompatible.
- Do not change a production ingress's class directly without considering differences across datapaths.

### 15.3. Role-separated permissions

| Role | Typically needed permissions | Permissions that should not be granted by default |
| --- | --- | --- |
| Application developer | View Ingress/Service/Pod in namespace; modify routes via approved pipeline | Create IngressClass/`cluster-admin` |
| Platform/ingress operator | Manage controllers, classes, LBs, and DNS integration per policy | Reading unnecessary tenant business data/secrets |
| Security/DNS/cert owner | Manage domains, certificate lifecycle, and admission/rules | Arbitrarily editing all app Deployments |
| Incident responder | Read Events, status, necessary logs/metrics | Exporting private keys or disabling TLS verification |

When a controller needs to read TLS Secrets, grant permissions scoped as needed and audit them. Never embed private keys in public repo manifests or paste `kubectl get secret -o yaml` into tickets.

### 15.4. High availability of the ingress controller

Ingress is a shared entry point, so if the datapath/entrypoint goes down, many apps can be affected. Depending on the model:

- Controller Pods/reverse proxies have multiple replicas spread across failure domains per SLO.
- Entry LBs have health checks and sufficient capacity.
- Route config reconciliation is validated and has rollback capability.
- Metrics: error rate, requests/sec, p95/p99 latency, active connections, upstream errors, TLS handshake failures.
- Access logs have proper retention, privacy masking, and sampling.
- Upgrade controllers per version compatibility and watch for deprecated config/annotations.

**Do not look solely at Ready controller Pods** to conclude the full client → ingress → backend path is healthy. Use real synthetic HTTP(S) checks from user access locations.

## 16. Controlled lab cleanup

Clean up only after verifying `ingress-demo` was created solely for this lesson and holds no other workloads/data:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n ingress-demo \
  get ingresses,deployments,services,configmaps,pods
kubectl --context=kind-lab-k8s get namespace ingress-demo
```

If the namespace belongs entirely to the lab and deletion is authorized:

```bash
kubectl --context=kind-lab-k8s delete namespace ingress-demo
```

**Warning:** Deleting a namespace deletes all namespaced resources inside it, **not just** the two Deployments/Services and Ingress from this lesson. If using a shared namespace, delete only the specific lab resources after verifying ownership. Do not delete the ingress controller, IngressClass, controller LoadBalancer Service, or TLS Secrets of other workloads.

If you created DNS/certificates **separately via an external workflow** for the optional TLS lab, clean them up under that system's permissions/policies; deleting a Kubernetes Ingress does not automatically remove all external DNS records or certificates outside the cluster.

## 17. Exercises and operational scenarios

### Exercise 1 — Ingress object exists without a controller

You run `kubectl apply -f ingress.yaml` successfully, and an IngressClass exists, yet no compatible controller is running. Predict the state of HTTP routing, `ADDRESS`, and commands/sources to check. Why must `apply configured` not be treated as a successful deployment?

### Exercise 2 — Choosing the right IngressClass

A cluster has `public-web` and `internal-web`, yet an Ingress omits `ingressClassName`. One class is marked default. What is the risk if an internal app intended for a private endpoint omits the class? Write the review/admission rules needed and explain why a default class does not isolate networks automatically.

### Exercise 3 — Prefix path is not byte-prefix

With `path: /api`, `pathType: Prefix`, determine which requests match: `/api`, `/api/orders`, `/api-old`, `/API`. If `path: /api`, `pathType: Exact` also exists, which rule takes precedence for `/api`?

### Exercise 4 — Backend Service port

Service `orders` declares `port: 80` and `targetPort: 8080`. Should Ingress specify port 80 or 8080 in `backend.service.port`? If the app binds only `localhost:8080` inside the Pod, why can the route still fail?

### Exercise 5 — Two controllers handling one Ingress

Both a public controller and a private controller are configured to watch classless Ingresses. Both write `status.loadBalancer` and route the same hostname on different endpoints. Propose how to separate IngressClasses, permissions, default behavior, and checks to prevent contention.

### Exercise 6 — Host header vs. DNS

You haven't created a DNS record for `blue.apps.example` yet, but you have the lab ingress IP. How do you test HTTP host routing using `curl -H 'Host: ...'`? What does this result prove, and what does it fail to prove about public DNS and TLS certificates?

### Exercise 7 — TLS Secret and SNI

An Ingress has `tls.hosts: [shop.example.com]`, yet the certificate is valid only for `api.example.com`. What error might the browser show? Explain the roles of SAN, SNI, Secret namespace, and why `curl -k` must not be used as a "fix."

### Exercise 8 — 503 when Deployment still has replicas

Ingress returns 503 while the Deployment reports `replicas: 3`. In what order would you inspect `readyReplicas`, Service selector, EndpointSlice, `targetPort`, NetworkPolicy, and controller error logs? Why are desired replicas insufficient?

### Exercise 9 — Default backend and hostless rule

Compare an Ingress with a hostless rule `path: /` against an Ingress with a dedicated `spec.defaultBackend`. What risks arise when an internal app uses a shared public ingress with a catch-all hostless rule?

### Exercise 10 — When to move to Gateway API?

An organization needs separation where the platform team owns listeners, app teams own routes, HTTP header matching is required, and some cross-namespace backends must follow strict rules. Why is Gateway API worth evaluating? What controller implementation, GatewayClass, HTTPRoute, reference policy, and migration behaviors must be verified before switching?

### Exercise 11 — ADR for selecting an ingress datapath

Draft a short Architecture Decision Record:

```text
Context: public/private requirements, HTTPS, hostnames, number of apps
Options: existing Ingress / another Ingress controller / Gateway API
Decision: chosen approach and rationale
Dependencies: controller, class, LB, DNS, TLS, CNI, NetworkPolicy
Security: ownership, RBAC, admission, certificates, rate limit
Validation: end-to-end HTTP/HTTPS, 4xx/5xx, load test, failover
Operations: owner, observability, upgrade, rollback, and cost
```

Do not treat the IngressClass name or Ingress resource existence as sole proof of availability.

## 18. Key takeaways

- **Ingress is a declarative HTTP/HTTPS routing API**, not a self-running proxy or load balancer created automatically by core Kubernetes.
- **IngressClass is cluster-scoped**; `Ingress.spec.ingressClassName` references the IngressClass name, while `IngressClass.spec.controller` identifies the implementation/controller.
- **A compatible ingress controller is mandatory**—running and watching the class—for rules to have a chance of taking effect. Some cloud controllers realize rules directly on an LB instead of a proxy Pod.
- **DNS, TLS Secret, entry point, Service, and EndpointSlice are separate dependencies.** Successful `kubectl apply` or a populated `ADDRESS` does not prove an end-to-end HTTP path works.
- **`pathType: Exact`/`Prefix` have standard semantics**; rewrites, redirects, auth, rate limits, and many other features depend on the controller/annotations.
- **Standard backend Services must be in the same namespace as the Ingress**; the controller can run in another namespace and requires corresponding network paths/RBAC.
- **Default class and classless Ingresses cause confusion with multiple controllers.** Prefer explicit classes, with public/private boundaries enforced by real policies.
- **The Ingress API is feature-frozen**, yet still usable. Gateway API is the direction to evaluate for complex routing/authorization needs, and does not work without a controller either.
- **Safe operations:** verify context, controller, class, DNS, TLS, endpoints, policies, and logs; do not install controllers or alter cluster-wide resources in basic labs.

### References

- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [Kubernetes — Ingress Controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/)
- [Kubernetes — Ingress API reference](https://kubernetes.io/docs/reference/kubernetes-api/service-resources/ingress-v1/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — Gateway API](https://kubernetes.io/docs/concepts/services-networking/gateway/)
- [Gateway API — Concepts](https://gateway-api.sigs.k8s.io/concepts/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
