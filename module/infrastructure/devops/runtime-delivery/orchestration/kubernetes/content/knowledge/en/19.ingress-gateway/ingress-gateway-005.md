# Ingress Specification Limits and Controller-Specific Extensions

## Lesson objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration from Pods, Deployments, and Services through networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads according to **desired state** and **safe operational** principles.

In the **Ingress and Gateway** chapter, we examine an important design boundary: **Ingress is a standard API object for describing a relatively small set of HTTP/HTTPS routing rules, not a full specification for every feature of a reverse proxy or API gateway**. Capabilities such as URL rewrites, regex matching, rate limiting, external authentication, weighted canary splitting, header manipulation, timeouts, or advanced TLS are typically added via **annotations or controller-specific CRDs/policies**.

After this lesson, you will be able to:

1. Distinguish **Ingress resource**, **Ingress controller**, **IngressClass**, **Service**, **EndpointSlice**, and load balancer infrastructure.
2. List the core capabilities of `networking.k8s.io/v1 Ingress`: host, path, `pathType`, backend Service, default backend, and TLS secret.
3. Identify what is **not guaranteed** by the Ingress spec and when custom extensions are required.
4. Understand trade-offs among annotations, controller-specific CRDs/policies, and Gateway API, especially regarding **portability** and security permissions.
5. Write a controller-neutral Ingress manifest for two backends, verify `IngressClass`, DNS/Host headers, and the request flow to Services.
6. Diagnose failures such as unreconciled Ingresses, 404/503, wrong paths, non-working rewrites, TLS hostname mismatches, and ignored annotation configs.
7. Design a review/migration process across controllers or to Gateway API without accidentally breaking production capabilities.

> **Scope:** The Ingress API provides HTTP/HTTPS rules. A cluster with only a Kubernetes API server is **not enough** for Ingress to accept traffic: a **running compatible Ingress controller** and a network path for clients to reach it are required. This lab does not install a controller or load balancer and does not modify production controllers. Any vendor-prefixed annotations shown are merely examples of **custom APIs**; their version/support must be verified before use.

## 1. Placing Ingress in the right spot along the request path

A client wishing to reach an application over HTTP/S from outside the cluster traverses multiple steps. Ingress describes **routing intent**; the controller translates that intent into concrete config for the proxy, gateway, or dataplane it manages.

```mermaid
flowchart LR
    C["Client\nHTTPS / HTTP"]
    DNS["External DNS\napp.example.test → reachable address"]
    LB["Load balancer / NodePort\nor other entry point"]
    IC["Ingress controller + proxy\nimplements real rules"]
    S["Service\nClusterIP:port"]
    ES["EndpointSlice\nready endpoints"]
    P1["Backend Pod A"]
    P2["Backend Pod B"]
    I["Ingress object\nhost/path/backend/tls"]
    Cl["IngressClass\nspecifies controller"]
    C --> DNS --> LB --> IC --> S --> ES
    ES --> P1
    ES --> P2
    I -. "read by controller" .-> IC
    Cl -. "binds handler class" .-> I
```

On some platforms, the controller also acts as the dataplane; on others, the controller configures a separate proxy or load balancer. Examples include NGINX, Envoy, HAProxy, Traefik, cloud load balancers, or custom solutions. **Do not assume every controller creates a single LoadBalancer-type Service.**

### 1.1. Objects with distinct roles

| Component | Responsibility | What it does not guarantee by itself |
| --- | --- | --- |
| **Ingress** | Host/path rules, backend Service, TLS, and class | Does not create listeners/proxies without a controller |
| **IngressClass** | Selects controller implementation via `spec.controller` | Does not install the controller software |
| **Ingress controller** | Watches resources and configures proxy/dataplane | Does not guarantee annotations from other controllers work |
| **Load balancer/entry point** | Delivers traffic to the controller | Does not automatically create public DNS records |
| **Service** | Naming/ports and backend selection via selector, EndpointSlice | Does not verify app HTTP logic |
| **EndpointSlice** | Publishes backend addresses, ports, readiness | Does not replace TLS, WAF, or routing policies |
| **External DNS** | Maps hostname to ingress address if configured | Not automatically created by Kubernetes from Ingress |

For example, an Ingress with an empty `status.loadBalancer.ingress`: the controller might not have processed it yet, might not populate status, infrastructure might not have assigned an IP/hostname, or permissions might be insufficient. **An empty status does not pinpoint a single cause.**

### 1.2. The Ingress API is not equivalent to an Ingress controller product

When operators say "Ingress supports rate limiting" or "Ingress can rewrite URLs," always ask:

- Is that capability in the **standard `Ingress` `spec`** or an annotation?
- Which controller implements it and which version?
- Are there extra CRDs or global configurations involved?
- Is the policy scoped to an Ingress, host, path, Service, namespace, or the entire proxy?
- If you swap controllers, will that config still mean anything?

This distinction determines portability, testability, and responsibility boundaries between application and platform teams.

## 2. What the `networking.k8s.io/v1` Ingress spec supports

Minimal example:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storefront
  namespace: web
spec:
  ingressClassName: example-controller
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /catalog
            pathType: Prefix
            backend:
              service:
                name: catalog-service
                port:
                  number: 8080
```

**This is a sample manifest; do not apply directly unless the cluster already has an `IngressClass` named `example-controller` and Service `catalog-service`.** `example.test` is an illustrative domain without public DNS for Internet clients.

Key fields:

- `apiVersion: networking.k8s.io/v1`: the stable Ingress API in modern Kubernetes releases.
- `metadata.namespace`: the Ingress's namespace, and also the namespace of referenced backend Services in standard `Ingress`.
- `spec.ingressClassName`: name of the IngressClass handled by the matching controller.
- `spec.rules[].host`: HTTP hostname requests must match if specified.
- `http.paths[].path` and `pathType`: HTTP path and matching semantics.
- `backend.service.name` and `backend.service.port.number/name`: backend Service/port.

There are no standard `spec` fields to universally declare policies like timeouts, rate limits, CORS, WAF, client mTLS, JWT auth, URL regex/rewrites, or weighted traffic splits.

### 2.1. Host rules

Example:

```yaml
rules:
  - host: api.example.test
    http:
      paths:
        - path: /
          pathType: Prefix
          backend:
            service:
              name: api-service
              port:
                number: 8080
```

The controller uses the HTTP **Host header** (and TLS/SNI info if applicable) when evaluating rules. A client calling by IP without setting the right Host may hit the controller's default/404 page even though the Ingress exists.

Important limits:

- `host` is a **DNS host**, not a full URL. Never put `https://`, port `:443`, or `/path` into this value.
- Wildcard hostnames are supported in a standard scope such as `*.example.test`, not arbitrary regex expressions.
- `*.example.test` matches one label like `shop.example.test`; it does not match multi-level names like `a.shop.example.test` under standard wildcard semantics.
- Omitting `host` creates a rule for matching traffic without restricting the host name; whether it is publicly reachable still depends on the controller/entry point.
- Duplicate hosts and overlapping paths across multiple Ingresses yield implementation-dependent merge, ordering, and conflict behavior. Do not treat apply order across separate Ingress objects as a universal routing standard.

### 2.2. Path types

Ingress v1 requires declaring `pathType` for every HTTP path:

| `pathType` | Standard meaning | Use cases |
| --- | --- | --- |
| `Exact` | Exact path match, case-sensitive | Fixed `/healthz`, `/login` |
| `Prefix` | Matches by **`/`-delimited path segments** | `/api`, `/shop`, and subpaths |
| `ImplementationSpecific` | Matching defined by **IngressClass/controller** | Use only when controller behavior is well understood |

`Prefix` is not an arbitrary "string startsWith." For example:

```text
Path: /api, pathType: Prefix

/api          → matches
/api/         → matches
/api/orders   → matches
/apiv2        → does not match
/apis         → does not match
```

When multiple rules match, the standard prioritizes the **longest matching path**; on equal length with one `Exact` and one `Prefix`, `Exact` wins. Custom regex/rewrite extensions can change concrete controller behavior, so never infer all routing behavior of an extended controller solely from standard rules.

### 2.3. `ImplementationSpecific` is an extension point, not portable regex

Example:

```yaml
http:
  paths:
    - path: /api/.*
      pathType: ImplementationSpecific
      backend:
        service:
          name: api-service
          port:
            number: 8080
```

With one controller, `/api/.*` might be treated as regex when a specific annotation/config is enabled. With another controller, it might be treated literally/as prefix or rejected. **Do not treat this manifest as standard Kubernetes regex.**

Whenever requirements can be expressed with `Exact` or `Prefix`, prefer standard types. Use implementation-specific matching only when necessary, pinning exact controller/version/behavior with tests.

### 2.4. Backend Service and namespace

A standard rule points to a Service via:

```yaml
backend:
  service:
    name: api-service
    port:
      name: http
```

or `port.number: 8080`. This is the **Service port**, not necessarily the port the container listens on; the Service maps `targetPort` to the backend.

**Standard Ingress backend Services are referenced in the Ingress's own namespace.** The Ingress API has no `backend.service.namespace` field to point arbitrarily into another namespace.

If Ingress `web/front-door` needs backend `payments/pay-service`, options must be designed carefully:

- Place the Ingress appropriately in the Service's namespace, per organizational permission and routing design.
- Use Gateway API with controlled cross-namespace reference permissions (`ReferenceGrant` for eligible cross-namespace backend references, plus Gateway attachment policies).
- Use another approved proxy/integration solution.

**Do not invent a `namespace` field under `backend.service`** expecting controllers to understand it; the standard Ingress schema provides no such option.

### 2.5. Default backend

An Ingress can declare `spec.defaultBackend`; additionally an HTTP rule can omit `host` to act as a catch-all under standard semantics.

Example:

```yaml
spec:
  defaultBackend:
    service:
      name: default-site
      port:
        number: 8080
```

This handles requests matching no other rules under Ingress semantics. Controllers may still define a **global default backend**/custom error page. If an Ingress omits default backend and a request matches no host/path, the default response code/page **depends on the controller** (typically 404), not a single response guaranteed uniformly across all controllers.

## 3. TLS in Ingress: what is standardized vs. what is not

The Ingress API has `spec.tls` to reference a certificate Secret:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: secure-shop
  namespace: web
spec:
  ingressClassName: example-controller
  tls:
    - hosts:
        - shop.example.test
      secretName: shop-tls
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop
                port:
                  number: 8080
```

Core points:

1. Secret `shop-tls` must be created/managed in the **same namespace as the Ingress** per standard Ingress reference rules.
2. Secrets of type `kubernetes.io/tls` normally contain `tls.crt` and `tls.key`.
3. The certificate must be valid for the hostname accessed by clients, with issuance/rotation lifecycle managed.
4. The controller must be configured to read TLS secrets, open listeners, and handle SNI/routing accordingly.
5. DNS/public load balancers do not appear automatically just from adding `spec.tls`.

### 3.1. TLS termination does not equal end-to-end encryption

In the common model:

```text
Client -- HTTPS/TLS --> Ingress proxy -- HTTP --> Service/Pod
```

TLS may **terminate at the controller/proxy**, with upstream traffic using HTTP. If encryption to the backend is required, you may need **HTTPS upstream**, service mesh mTLS, or a suitable controller-specific policy/config. The standard Ingress spec does not fully describe cipher suites, TLS versions, client authentication, upstream certificate verification, or TLS passthrough.

Never say "Ingress has TLS so traffic inside the cluster is definitely encrypted." Check actual dataplane config, Pod/backend protocols, and trust boundaries.

### 3.2. Is HTTPS redirect standard behavior?

Some controllers automatically redirect HTTP → HTTPS when an Ingress has `tls`; others require explicit annotations, configs, or policies. **Ingress `spec.tls` is not a standard `redirectToHTTPS=true` flag.**

Similarly, HSTS, cipher policies, OCSP, client certificate authentication, and edge certificate management are implementation capabilities or separate policies. Having Secret/TLS hosts in `spec` alone does not verify that all required hardening is enabled.

### 3.3. Never store TLS keys as plain text

TLS private keys inside Secrets still require protection:

- Base64 in `Secret.data` **is not encryption**.
- RBAC permissions for `get/list/watch secrets` allow reading key material.
- Docs, chat, and CI logs must never contain real private keys.
- Proper encryption at rest, key access control, backups, and rotation are required.
- Never mint fake certificates for public hostnames assuming clients will trust them.

## 4. IngressClass: selecting a controller, not installing one

IngressClass is a cluster-scoped resource; **read-only conceptual** example:

```yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: platform-public
spec:
  controller: ingress.example.com/public-controller
```

`spec.controller` is an implementation-defined identifier, **not an HTTP URL**, and has no single universal string across all vendors. `spec.parameters` (if used) has semantics determined by the controller and associated API.

In Ingress:

```yaml
spec:
  ingressClassName: platform-public
```

A matching Ingress controller normally reconciles only Ingresses assigned to a class it manages. With the wrong class or no running controller, the Ingress object can exist without **receiving actual route configuration**.

### 4.1. Never assume a default class

On some clusters, one IngressClass is marked default via a Kubernetes annotation. On others, **there is no default class**, or policy requires declaring `ingressClassName` explicitly.

Check:

```bash
kubectl get ingressclasses
kubectl describe ingressclass CLASS_NAME
kubectl get ingressclasses -o yaml
```

Avoid guessing names like `nginx`, `traefik`, or `alb` without inspecting actual cluster objects. **A plausible class name does not prove the controller is ready**; also check controller pods, services/listeners, and deployment conditions.

### 4.2. Legacy class annotation

Older manifests sometimes use:

```yaml
metadata:
  annotations:
    kubernetes.io/ingress.class: example-controller
```

This is the **legacy** class-selection method; for `networking.k8s.io/v1` Ingress, use `spec.ingressClassName` when supported by the controller. Never set both the legacy annotation and the new field to **two different values** expecting consistent resolution.

Legacy controllers/specific versions may retain annotation mechanisms; read the exact controller contract before migrating.

### 4.3. Multiple controllers in the same cluster

A cluster may run separate public and private controllers:

```text
IngressClass public-web  -> Internet-facing controller
IngressClass private-web -> Internal-network controller
```

If you deploy a private Ingress yet pick the public class, the consequence is worse than a 404: **you can accidentally expose a sensitive app**. Class is part of the exposure boundary; enforce RBAC/admission and check external addresses rather than relying on names alone.

## 5. Ingress spec limitations by functional area

The Ingress API was designed for common HTTP routing cases, not to describe every layer-7 policy.

| Feature group | What standard Ingress expresses | What usually requires extensions/other tools |
| --- | --- | --- |
| Host matching | Exact/wildcard hosts per rules | Regex hostnames, multi-field conditional routing |
| Path matching | `Exact`, `Prefix`, `ImplementationSpecific` | Portable regex, URL rewrite, strip path |
| Backends | Same-namespace Service and port; one backend per path | Weighted backends, fallback, cross-namespace backends |
| HTTP headers | Matching primarily by host/path | Header/query/method matching, request/response header mutation |
| TLS | TLS host and Secret | Deep TLS policy, ciphers, client mTLS, upstream TLS, passthrough |
| Authentication | No complete standard app auth policy | OIDC, JWT, external auth, basic auth |
| Rate limiting | No standard fields | Per-IP/user/token, burst/quota, distributed counters |
| Resilience | No universal timeout/retry/circuit-breaker fields | Backend timeouts, retry policies, advanced health checks |
| Traffic management | Routing to a backend Service | Canary, weights, traffic mirroring, A/B testing |
| Edge security | No universal WAF policy | WAF, bot control, request body limits, CORS policies |
| L4 protocols | Focused on HTTP/HTTPS | Generic TCP/UDP routing, rich gRPC policies |
| Multi-tenancy | Namespace + IngressClass objects | Delegation, attachment policies, controller isolation |

**Absence from `Ingress.spec` does not mean the platform cannot perform the feature.** It means implementing it typically requires **another API, annotations, CRDs, controller configuration, or specialized products**.

### 5.1. Ingress is not a generic TCP/UDP mechanism

Ingress describes HTTP/HTTPS rules. If you need to expose a TCP database or UDP protocol, do not try to create an HTTP path expecting it to "tunnel" arbitrary protocols.

Depending on requirements, consider `Service.type=LoadBalancer`, controller-specific TCP/UDP mechanisms, Gateway API with a supported Route kind, or L4 infrastructure solutions. **Gateway API has multiple route types, yet support and API maturity for each kind must be verified per version/controller.**

### 5.2. Ingress does not standardize weighted canaries

In standard `Ingress`:

```yaml
http:
  paths:
    - path: /
      pathType: Prefix
      backend:
        service:
          name: app-v1
          port:
            number: 8080
```

Each `path` has **one backend**. There is no standard field like:

```yaml
# NOT valid networking.k8s.io/v1 Ingress syntax.
backendRefs:
  - name: app-v1
    weight: 90
  - name: app-v2
    weight: 10
```

This `backendRefs` snippet reflects a different Route model like Gateway API and **must not be placed verbatim inside Ingress**. Controllers offering canary support for Ingress typically use custom annotations or CRDs, requiring testing of weight calculation, session affinity, cookies, and fallback.

### 5.3. No universal Ingress contract for method/header/query matching

Suppose you want:

```text
If header X-Experiment: true -> app-canary
If query ?region=us          -> app-us
If method POST               -> app-writer
```

The Ingress host/path API does not standardize these expressions. One controller may support them via annotations or plugins; another may configure them completely differently. Gateway API `HTTPRoute` supports richer match/filter types, yet **specific implementation support must still be checked**.

### 5.4. No universal timeout, retry, or max-body-size

Requirements like "120-second proxy read timeout" or "10 MiB max request body" look simple but belong to proxy runtime policies:

- Which timeout: connect, read, send, idle, upstream, or downstream?
- Scope: host/path/Service/global controller?
- If the backend already sent part of a response, can it still retry?
- Is retrying safe for non-idempotent POST requests?
- Do streaming, WebSocket, and gRPC have different semantics from short HTTP requests?

Writing "Ingress timeout = 120s" in docs without stating the controller and exact timeout type makes behavior hard to reproduce.

## 6. Annotations are extensions, not portable APIs

Kubernetes lets you attach any valid key/value to `metadata.annotations`. An Ingress controller can read keys it recognizes and translate them into proxy configuration. However, **the API server itself does not understand the business semantics of arbitrary annotations**.

Illustrative snippet showing controller-specific annotation syntax:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: sample-with-controller-options
  namespace: web
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
    nginx.ingress.kubernetes.io/proxy-read-timeout: "60"
spec:
  ingressClassName: YOUR_VERIFIED_CLASS
  rules:
    - host: sample.example.test
      http:
        paths:
          - path: /app
            pathType: Prefix
            backend:
              service:
                name: app
                port:
                  number: 8080
```

**Do not apply this manifest in a lab unless the platform runs the exact controller supporting those exact annotations.** The `nginx.ingress.kubernetes.io/*` prefix is tied to a specific Ingress-NGINX lineage, **does not** represent every NGINX-based controller, and exact names/values/semantics must be checked against the **exact product and version docs**. In particular, a rewrite annotation changes the path received by the application; the example above **is not** guaranteed to rewrite subpaths cleanly.

### 6.1. What happens when switching controllers

Suppose a file contains:

```yaml
metadata:
  annotations:
    controller-a.example.org/timeout: "30s"
```

This key is a **fictitious example**, not a real annotation to apply. When migrating to Controller B:

1. The API server still stores the annotation in metadata **without throwing an error**.
2. Controller B **silently ignores** the unrecognized annotation.
3. Controller B may use a different field/config with different valid value formats.
4. Standard host/path routing continues working, creating a false impression that migration succeeded.
5. Old timeout/auth/rate-limit policies are **no longer enforced** without operators noticing.

This is a dangerous **silent semantic regression**: the manifest "applies cleanly," yet runtime behavior changes.

### 6.2. Do not copy annotations across products just because names look similar

Saying "NGINX Ingress" can refer to distinct projects/vendors with different prefixes, CRDs, semantics, and maintenance lifecycles. Controllers like Traefik, HAProxy, Kong, and cloud load balancers also have their own extensions.

To review an annotation:

- Identify the **exact controller name, vendor/distribution, image version, and IngressClass**.
- Check the **official schema/guide** for that exact running version.
- Verify whether the extension is enabled in admission/controller flags.
- Determine what the annotation affects: one Ingress, backend Service, all rules on a host, or the entire proxy.
- Test actual HTTP/TLS results rather than stopping at `kubectl apply`.
- Document the fallback default if the annotation is **absent** or ignored.

### 6.3. Annotations are not a place for secrets

Metadata annotations can be read by users, monitoring tools, and controllers with metadata permissions. **Never put real passwords, API tokens, private keys, or Authorization header values in annotations** to "simplify config." When a controller needs credentials, use approved Secret/RBAC/secret-manager integrations per product docs.

### 6.4. Snippets and arbitrary proxy config pose special risks

Some controllers support injecting raw proxy configuration snippets via annotations or CRDs. This can allow an Ingress author to alter routing, security headers, read variables/configs, expose sensitive behaviors, or break proxy config reloads.

Therefore:

- Avoid enabling arbitrary snippets for untrusted namespaces/teams.
- Separate **proxy platform maintainers** from **app routing rule authors**.
- Use admission policies, annotation allowlists, RBAC/namespace isolation, and pre-rollout config checks.
- Never use raw snippets as a "universal workaround" when a feature lacks a standard schema.
- If a product disables snippets for security, **do not re-enable them** just to make an Internet tutorial work.

Seeing an annotation in `kubectl get ingress` **does not prove the proxy enforces it safely**.

## 7. How CRD extensions differ from annotations

Some platforms avoid cramming every policy into annotations by providing dedicated **CustomResourceDefinitions (CRDs)**: routes, middlewares, policies, plugins, backend configs, or certificate policies.

| Criterion | Ingress annotations | Controller-specific CRDs/policies |
| --- | --- | --- |
| Form | Metadata string key/value pairs | API objects with structured schemas/fields |
| API validation | Many keys checked only by controller/custom admission | Can offer schema validation and richer status |
| Expressing complex structures | Quickly becomes long, hard to read, string-encoded | Usually clearer for nested fields/conditions |
| Scope | Tied to the Ingress; effect depends on implementation | Can decouple routes, policies, and middlewares with clear scope |
| Portability | Low if vendor-specific keys | Also low if vendor-specific CRDs |
| RBAC | Permission to edit Ingress allows editing its annotations | Policy resources can have separate RBAC if designed well |
| Migration | Must map annotations to new implementation | Must map CRDs/policies and semantics to new controller |

Having a CRD schema does not make it a **shared Kubernetes standard**. A CRD like `VendorRoute`, `Middleware`, or `IngressPolicy` can be very useful on the current platform yet **will not run on clusters lacking that CRD/controller**.

### 7.1. Combining Ingress + CRD: cleaner, yet still coupled

Pattern:

```text
Standard Ingress: host/path -> Service
        |
        +-- annotation referencing a policy/CRD
                                  |
                                  +-- timeout, auth, rate limit, headers
```

This separates configuration, promotes reuse, and enables policy RBAC. Yet when upgrading the controller, you must still verify **CRD versions, compatibility, webhooks/admission, upgrade order, rollback path, and runtime behavior**.

### 7.2. Never push vendor-specific CRDs into unchecked pipelines

Before applying:

```bash
kubectl api-resources
kubectl get ingressclasses
```

To inspect a specific CRD, confirm it belongs to your running platform and that you have proper permissions. Never install a CRD just because an online example uses a "middleware" or "plugin": a new CRD can introduce controllers, webhooks, RBAC, and security impact.

## 8. Which gaps does Gateway API address?

Kubernetes **Ingress API is feature-frozen**: new capabilities are primarily developed in **Gateway API**, rather than continually expanding `Ingress.spec`. This **does not mean existing Ingresses immediately stop working** or every organization must migrate right away.

Gateway API separates **infrastructure entry points**, **route declarations**, and **attachment/authorization policies** into clearer role-based objects. Common resources:

- **GatewayClass:** gateway implementation class, conceptually similar to controller selection, tailored for Gateway API.
- **Gateway:** platform-managed listeners/addresses/protocols and entry points.
- **HTTPRoute:** HTTP routes with hostnames, matches, `backendRefs`, and filters per supported capability.
- **ReferenceGrant:** controls certain **cross-namespace** references, especially cross-namespace `backendRef` targets.
- **Policies/extensions:** depend on the spec, conformance profile, and controller.

```mermaid
flowchart TB
    GC["GatewayClass\nimplementation"]
    GW["Gateway\nlisteners, hostnames,\nallowedRoutes"]
    R1["team-a HTTPRoute\nmatches, filters, backendRefs"]
    R2["team-b HTTPRoute\nmatches, filters, backendRefs"]
    B1["Backend Service A"]
    B2["Backend Service B"]
    GR["ReferenceGrant\nwhen cross-namespace backend needed"]
    GC --> GW
    GW --> R1
    GW --> R2
    R1 --> B1
    R2 --> GR --> B2
```

This diagram illustrates the principle; Gateway API enforces explicit rules for `parentRefs`, `allowedRoutes`, listener hostnames/namespaces, and reference permissions. **Creating an HTTPRoute in another namespace does not automatically attach it or let it call cross-namespace backends.**

### 8.1. Some capabilities are expressed more cleanly

Compared to a simple host/path Ingress, Gateway API `HTTPRoute` expresses structured match/filter types and can support **weighted `backendRefs`**. Conceptual example:

```yaml
# ILLUSTRATIVE: HTTPRoute spec snippet, not a standalone runnable manifest.
spec:
  parentRefs:
    - name: public-gateway
      namespace: gateway-system
  hostnames:
    - api.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api
      backendRefs:
        - name: api-stable
          port: 8080
          weight: 90
        - name: api-canary
          port: 8080
          weight: 10
```

Unlike Ingress, `HTTPRoute` natively models **multiple backends with weights** where supported. However, that **does not** mean every gateway controller supports every filter, route type, and policy across every version.

### 8.2. Gateway API also requires CRDs/controllers

Never assume a cluster has `GatewayClass`, `Gateway`, or `HTTPRoute` just because it has Ingress. Before designing:

```bash
kubectl api-resources
kubectl get gatewayclasses
```

These commands report missing resource types if Gateway API CRDs are not installed. That is **not an error with your existing Ingress**, but an environment prerequisite to resolve with the platform team.

### 8.3. Conformance and policies

Gateway API distinguishes core supported capabilities from extended or implementation-specific ones. Therefore, even when two vendors both implement `HTTPRoute`:

- Verify **Gateway API version and conformance/supported features**.
- Test regex, rewrites, header filters, timeouts, retries, or route kinds when real requirements depend on them.
- Verify TLS listener config, `allowedRoutes`, reference permissions, and cross-namespace policies.
- Never assume "Gateway API = 100% portable" for every advanced feature.

### 8.4. When to keep Ingress vs. consider Gateway API?

| Scenario | Guidance |
| --- | --- |
| Simple HTTP/HTTPS, host/path/TLS, stable controller | **Standard Ingress** remains suitable if supported by platform |
| Many annotations, rarely changed, thoroughly tested | Can keep for now, while documenting coupling and upgrade plan |
| Multiple teams sharing an entry point needing listener/route delegation | Consider **Gateway API** if supported by controllers |
| Need weighted backends/advanced matches/governed cross-namespace access | Gateway API is usually worth evaluating before adding more annotations |
| Need L4 protocols or specialized policies | Check specific Route kind and conformance, or use another L4 solution |
| Cluster lacks Gateway API controller/CRDs | **Do not self-migrate**; requires platform plan, migration, and rollback |

In practice, **Ingress and Gateway API can run side by side** in phases. The decision depends on app lifecycle, controller support, security, ownership, and migration cost.

## 9. Lab: a standard Ingress routing two backends by Prefix

The goal is creating **two independent HTTP backends** and one Ingress with two `pathType: Prefix` rules, then testing with Host headers **without relying on any vendor-specific annotations**.

### 9.1. Prerequisites before starting

The lab assumes:

- Access to a lab Kubernetes cluster and permissions to create namespaces, Deployments, Services, and Ingresses.
- A **running Ingress controller** with an IngressClass permitted for the lab team.
- A **permitted access path** to the controller: LB address, published private endpoint, or a controller Service allowed for port-forwarding per procedure.
- At least one Linux node with enough capacity for two BusyBox Pods; ability to pull approved images.
- No public DNS, real certificates, privileged Pods, hostPath, or `cluster-admin` needed for the app.

Preflight:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get ingressclasses -o wide
kubectl auth can-i create ingress.networking.k8s.io -n default
```

If `kubectl get ingressclasses` lists no suitable class or the controller isn't ready, **do not force-apply manifests and conclude Ingress is broken**. Read and study the YAML, keeping in mind live HTTP tests require a ready environment.

**Never install a controller on production.** Installing a controller can provision LoadBalancers, open public ports, and install cluster-wide RBAC, webhooks, and privileged components.

### 9.2. Prepare the namespace

Check to avoid colliding with another group's namespace:

```bash
kubectl get namespace ingress-lab
```

Only if absent and permitted:

```bash
kubectl create namespace ingress-lab
```

If the namespace already exists on a shared cluster, choose a separate lab name and **update it consistently** across all manifests/commands. Never use production namespaces or delete someone else's namespace.

### 9.3. Backend A and B Deployments and Services

Create `ingress-backends.yaml` with four objects:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend-a
  namespace: ingress-lab
  labels:
    app: backend-a
spec:
  replicas: 1
  selector:
    matchLabels:
      app: backend-a
  template:
    metadata:
      labels:
        app: backend-a
    spec:
      automountServiceAccountToken: false
      containers:
        - name: httpd
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www/team-a
              printf 'response=backend-a\n' > /www/team-a/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /team-a/index.html
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "24Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: backend-a
  namespace: ingress-lab
spec:
  selector:
    app: backend-a
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
  type: ClusterIP
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend-b
  namespace: ingress-lab
  labels:
    app: backend-b
spec:
  replicas: 1
  selector:
    matchLabels:
      app: backend-b
  template:
    metadata:
      labels:
        app: backend-b
    spec:
      automountServiceAccountToken: false
      containers:
        - name: httpd
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www/team-b
              printf 'response=backend-b\n' > /www/team-b/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /team-b/index.html
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "24Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: backend-b
  namespace: ingress-lab
spec:
  selector:
    app: backend-b
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
  type: ClusterIP
```

Both BusyBox backends create `/team-a/index.html` and `/team-b/index.html` respectively. They return distinct responses without needing rewrites: the path requested by clients exists **verbatim as forwarded to the backend**.

Image/version choices are illustrative; in a real lab use images approved for your node architecture and pullable from your registry. Never assume doc tags represent production security recommendations.

### 9.4. Create a pure standard Ingress

Create `ingress-routes.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: lab-routes
  namespace: ingress-lab
  labels:
    lesson: ingress-portability
spec:
  ingressClassName: YOUR_VERIFIED_INGRESS_CLASS
  rules:
    - host: ingress-demo.example.test
      http:
        paths:
          - path: /team-a
            pathType: Prefix
            backend:
              service:
                name: backend-a
                port:
                  number: 8080
          - path: /team-b
            pathType: Prefix
            backend:
              service:
                name: backend-b
                port:
                  number: 8080
```

**Mandatory: replace `YOUR_VERIFIED_INGRESS_CLASS`** with a valid class confirmed by `kubectl get ingressclasses` that you are authorized to use. Do not create a new IngressClass in the lab. If the class name does not exist, the Ingress can be stored in the API without any controller reconciling it.

Host `ingress-demo.example.test` is for learning. It needs no public DNS resolution when testing via `Host` headers against the controller endpoint.

### 9.5. Apply manifests and inspect backend conditions

```bash
kubectl apply --dry-run=server -f ingress-backends.yaml
kubectl apply --dry-run=server -f ingress-routes.yaml

kubectl apply -f ingress-backends.yaml
kubectl rollout status deployment/backend-a \
  -n ingress-lab --timeout=180s
kubectl rollout status deployment/backend-b \
  -n ingress-lab --timeout=180s

kubectl apply -f ingress-routes.yaml
kubectl get deployments,pods,services,ingresses \
  -n ingress-lab -o wide
```

If a Deployment is not Ready, **stop testing Ingress** and check scheduler/image/CNI/resources/readiness first. Ingress does not fix broken Pods.

Inspect EndpointSlices:

```bash
kubectl get endpointslices -n ingress-lab \
  -l kubernetes.io/service-name=backend-a -o yaml
kubectl get endpointslices -n ingress-lab \
  -l kubernetes.io/service-name=backend-b -o yaml
```

Each Service should show an active backend when its Pod is Ready. If endpoints are empty, check Pod selectors before investigating the controller.

### 9.6. Verify the Ingress was picked up by the controller

```bash
kubectl describe ingress lab-routes -n ingress-lab
kubectl get ingress lab-routes -n ingress-lab -o yaml
kubectl get ingressclasses
```

Check:

- Does `spec.ingressClassName` match a real class?
- Are host/path/backend Service/port rules accurate?
- Are there warning Events from the controller about missing backends or rejected configs?
- Is `status.loadBalancer.ingress` populated with an IP/hostname? If not, check controller behavior and platform-provided entry points.

**Ingress resource existence does not prove a network route is live.** Lack of an address in status does not always mean the controller is down; some private/NodePort/port-forward setups do not populate LoadBalancer status.

### 9.7. Test Host headers via the provided entry point

When the platform provides a reachable HTTP Ingress endpoint:

```bash
# Replace INGRESS_ADDRESS with the real IP or hostname of the lab entry point.
curl -i -H 'Host: ingress-demo.example.test' \
  http://INGRESS_ADDRESS/team-a/index.html

curl -i -H 'Host: ingress-demo.example.test' \
  http://INGRESS_ADDRESS/team-b/index.html
```

Expected (when the controller handles Ingress properly with no extra interfering policies):

```text
/team-a/index.html  -> response=backend-a
/team-b/index.html  -> response=backend-b
```

`INGRESS_ADDRESS` is a **placeholder**, not DNS auto-created by Ingress. If the LB exposes HTTPS only or uses a different port, use the address/protocol published by the platform; never assume port 80 is always open.

### 9.8. Test via port-forward if permitted by the platform

On a lab cluster, if the ingress controller exposes a Service permitting port-forward and you have rights, you can forward the **controller's HTTP listener**:

```bash
# Run only after confirming the real controller namespace/service and permissions.
# Replace CONTROLLER_NAMESPACE and CONTROLLER_SERVICE with actual values.
kubectl -n CONTROLLER_NAMESPACE port-forward \
  service/CONTROLLER_SERVICE 18080:80
```

Keep that terminal open; in a second terminal:

```bash
curl -i -H 'Host: ingress-demo.example.test' \
  http://127.0.0.1:18080/team-a/index.html

curl -i -H 'Host: ingress-demo.example.test' \
  http://127.0.0.1:18080/team-b/index.html
```

This test **does not verify public DNS/LB or real Internet network paths**. It only verifies routing through the port-forwarded controller Service; if the controller lacks a Service/port 80 like this, do not guess randomly.

### 9.9. Test non-matching paths and hosts

```bash
# Should return 404/default backend if no rule covers this path.
curl -i -H 'Host: ingress-demo.example.test' \
  http://INGRESS_ADDRESS/unknown/path

# Should return 404/default backend when host does not match.
curl -i -H 'Host: another.example.test' \
  http://INGRESS_ADDRESS/team-a/index.html
```

Actual status code and body depend on the controller/default backend. Never assume every controller returns **the exact same 404 body**.

Test further:

```text
/team-a/index.html   → must match Prefix /team-a
/team-a/extra        → routes to backend-a; app may return 404 because file is absent
/team-abc            → DOES NOT match Prefix /team-a by segment
```

Distinguish **Ingress route matched** from **backend returned 200**. When `/team-a/extra` reaches `backend-a` and BusyBox lacks the file, 404 from the backend is still expected—not evidence that Prefix routing failed.

### 9.10. Do not turn on rewrites to "fix" missing files

The lab intentionally makes the apps serve `/team-a/index.html` and `/team-b/index.html` directly, needing no rewrite. If a real app only serves `/index.html`, you have two choices:

1. Design the app/backend reverse proxy to understand its prefix (base path) and serve content cleanly.
2. Use a **verified controller's** rewrite feature with dedicated regex/path-capture/redirect tests.

**Never assume `Ingress.path=/team-a` automatically strips `/team-a` from the URI before hitting the backend.** Prefix routing and URL rewriting are two separate operations.

### 9.11. Safe lab cleanup

```bash
kubectl delete -f ingress-routes.yaml
kubectl delete -f ingress-backends.yaml

# Delete namespace only if you created it yourself and it holds no other data.
kubectl delete namespace ingress-lab
```

These commands **do not** delete cluster-wide Ingress controllers/IngressClasses. Never delete shared namespaces. If the platform provisioned a billable external LB for your lab, confirm lab-specific cloud resources are freed per infra policy without deleting other apps' LBs.

## 10. Reasoning exercise: what happens to custom annotations when switching controllers?

This is a **manifest analysis** exercise; do not create or install extra controllers.

### 10.1. Two configurations sharing identical standard rules

Version A:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api-entry
  namespace: web
  annotations:
    controller-a.example.org/read-timeout: "120"
    controller-a.example.org/rewrite-path: "/"
spec:
  ingressClassName: controller-a
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /v1
            pathType: Prefix
            backend:
              service:
                name: api
                port:
                  number: 8080
```

Keys `controller-a.example.org/*` are **fictitious** to illustrate coupling, not real configs. Suppose Controller A understands them while Controller B does not.

If you change only:

```yaml
spec:
  ingressClassName: controller-b
```

possible outcomes include:

- Host `api.example.test` and path `/v1` are still reconciled by Controller B per Ingress spec.
- `read-timeout` from A is no longer enforced; timeout falls back to B's default.
- `rewrite-path` from A is ignored; the app receives raw `/v1/...` instead of the rewritten path.
- Simple health checks `GET /health` still succeed while `POST /v1/jobs` exceeds the new timeout.
- Error codes/redirects/response headers change, causing intermittent failures missed during `kubectl apply`.

### 10.2. Designing tests to catch regressions

| Behavior | Required test |
| --- | --- |
| Standard host/path | Call with exact Host and subpaths; inspect what backend receives |
| Rewrite | Log raw paths received by backend; test trailing slashes and query strings |
| Timeout | Send controlled slow requests through proxy; verify status code and cutoff |
| Authentication | Send missing/invalid/valid tokens; ensure no bypass |
| Rate limiting | Load test in sandbox; observe thresholds and response codes |
| TLS | SNI/hostname/certificate chain, HTTPS redirect, protocol versions |
| WebSocket/gRPC | Test actual handshake and streaming rather than short GETs |
| Canary/weight | Send enough requests and analyze counts statistically per key |
| Header trust | Verify `X-Forwarded-*`, client IP, and proxy hops |
| Rollback | Revert to old controller without deleting Secrets/routes/workload data |

In production, changes affecting authentication or header trust must pass security review; never "turn off auth to make testing easier" and forget to re-enable it.

## 11. Troubleshooting: API valid yet route does not work

### 11.1. Decision tree

```mermaid
flowchart TD
    A["Client cannot access app via Ingress"]
    B{"Ingress object\nand class right?"}
    C["Check API,\nIngressClass/controller"]
    D{"Controller has entry point\nand client reaches it?"}
    E["Check LB, DNS,\nfirewall, NodePort, TLS"]
    F{"Does Host/path rule\nmatch?"}
    G["Check Host/SNI,\npathType, rule conflicts"]
    H{"Does Service/backend\nhave Ready endpoints?"}
    I["Check Service port,\nselector, EndpointSlice, Pod"]
    J["Check annotations/CRDs,\ncontroller logs, upstream\napp and policy"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"No"| G
    F -->|"Yes"| H
    H -->|"No"| I
    H -->|"Yes"| J
```

### 11.2. Failure categories and how to read them

| Symptom | Likely causes | First check |
| --- | --- | --- |
| Ingress exists with no address | Wrong class, missing controller, unpublished status, or unprovisioned LB | `get ingressclasses`, describe Ingress, controller health per permissions |
| Client cannot resolve hostname | Public/private DNS unconfigured, wrong name/zone | `nslookup/dig` from client network; Ingress does not create DNS |
| Right Host yet controller returns 404 | Host/path mismatch, default backend, rule collision | `Ingress.rules`, `pathType`, Host header, controller logs |
| `/api` works, `/api2` also unexpectedly matches | Using implementation-specific/regex matching or rewrite config | Switch to standard `Prefix` where appropriate; test path boundaries |
| Ingress returns 503/502 | Service lacks endpoints, app not listening, wrong port, backend protocol mismatch | Service, EndpointSlice, Pod Ready, backend port |
| HTTP works, HTTPS cert errors | Missing/wrong-namespace TLS Secret, cert mismatch, wrong SNI | `spec.tls`, Secret metadata (never print key), TLS handshake |
| Edge TLS OK, upstream unencrypted | TLS terminates at controller | Check backend protocol and security policies |
| No HTTP-to-HTTPS redirect | Controller redirect not configured | Check version-specific extension/policy; never assume from `spec.tls` |
| Rewrite annotation in YAML has no effect | Wrong controller prefix, feature disabled, or different behavior | IngressClass, controller/version, docs, config status |
| Regex route behaves unexpectedly | `ImplementationSpecific` not portable, different flags | PathType, rule annotations, test matrix |
| Long requests time out unexpectedly | Controller/backend/LB timeouts differ | Measure per hop; check real config, upstream logs |
| Auth/rate limit vanished after migration | Vendor-specific annotations/CRDs ignored | Inventory extensions and run behavior tests |
| Cross-namespace backend not found | Standard Ingress Service backend must match namespace | Redesign route/Service or authorized Gateway API |
| Only some nodes/zones fail | LB health, CNI, topology, local traffic policy, proxy health | EndpointSlice, controller pods, node/zone, network path |
| `kubectl apply` succeeds yet requests fail | API validates object structure only, not runtime | Send real HTTP/TLS traffic; check controller logs/events |

### 11.3. Diagnostic command sequence

```bash
# 1. Right context and objects
kubectl config current-context
kubectl get ingress -n NAMESPACE -o wide
kubectl describe ingress INGRESS_NAME -n NAMESPACE
kubectl get ingressclasses -o wide

# 2. Backend Service
kubectl get svc -n NAMESPACE
kubectl describe service BACKEND_SERVICE -n NAMESPACE
kubectl get endpointslices -n NAMESPACE \
  -l kubernetes.io/service-name=BACKEND_SERVICE -o yaml

# 3. Pods and readiness
kubectl get pods -n NAMESPACE -o wide --show-labels
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

When inspecting controller logs, use the **actual namespace/Deployment/Pod name** managed by the platform and authorized for your role. Never guess `ingress-nginx-controller` or `kube-system` across all clusters; controllers may live in dedicated namespaces or be cloud-managed without the controller Pod you expect.

### 11.4. Controller 404 vs. application 404

An `HTTP 404` response may come from:

1. **Controller/default backend:** Host/path matched no rule.
2. **Backend application:** Ingress matched and forwarded the request, yet the app has no matching route/file.

To tell them apart, inspect access logs/headers per observability access, test calling the Service directly from an internal Pod, read application logs, and inspect the exact URL received upstream. Do not edit Ingress selectors if the backend returned 404 due to a missing file.

### 11.5. 503 does not automatically mean scaling replicas

If `kubectl get pods` shows multiple Pods yet the Service selector is wrong or readiness is false, the controller still has zero usable endpoints. Scaling replicas via HPA will not fix a label mismatch, wrong `targetPort`, or backend TLS protocol error.

Follow the order **Ingress rule → Service port → EndpointSlice → Pod readiness → application logs**, and only then evaluate capacity.

## 12. Security boundaries of Ingress and extensions

### 12.1. Permission to edit Ingress can be permission to open traffic paths

Ingress configures the **application entry point**, often exposed to the Internet or sensitive networks. A user allowed to edit Ingresses can:

- Change hosts/paths, diverting traffic to another backend.
- Pick a public IngressClass instead of private if admission allows it.
- Attach annotations affecting redirects, auth, or proxy behavior per controller capabilities.
- Impact shared hostnames when the controller merges multiple Ingresses.

RBAC restricts API verbs only; add **admission policies**, namespace/class ownership controls, hostname standards, and peer reviews to prevent leaks or route hijacking.

### 12.2. Cross-namespace safety does not come automatically from Ingress

Standard Ingress disallows pointing to Services in other namespaces, providing a baseline scope boundary that **does not** replace application authorization. An attacker able to create Pods/Services in the same namespace could still affect backends if selectors are overly broad and admission is weak.

With Gateway API, cross-namespace route/backend references must be intentionally designed via **`allowedRoutes`/`ReferenceGrant`**, never treated as open across all namespaces by default.

### 12.3. Proxy headers and client IPs

As requests traverse LBs, controllers, and service proxies, the source IP seen by the app changes. Headers like `X-Forwarded-For`, `X-Forwarded-Proto`, and `Forwarded` require an explicit **trust chain**:

- Trust only headers added/normalized by proxies inside the trusted perimeter.
- Never trust client-supplied `X-Forwarded-For` strings for auth or rate limiting unless the controller strips/sanitizes them properly.
- Ensure the app sees `https` when TLS terminates at the edge, avoiding redirect loops or insecure HTTP links.
- IP-based rate limiting can misfire when multiple clients share a NAT/proxy.

These settings rarely live in standard `Ingress.spec`, so check controller policies and runtime behavior directly.

### 12.4. Edge TLS does not replace Application Authorization

TLS protects the transport connection over its segment. Applications still need user authentication, authorization, replay protection, and input validation. A basic-auth or OIDC annotation at the controller helps protect the edge, yet should not be the sole defense for sensitive actions if architecture demands backend authorization.

Never place credentials in annotations, URL queries, or test logs. Certificates/private keys must be issued and rotated by proper secret management.

### 12.5. Multi-tenant and shared controllers

A shared controller serving multiple namespaces is a **critical infrastructure boundary**:

- Multiple Ingresses can affect the same listener/hostname.
- Proxy-wide extensions or snippets expand the blast radius.
- One tenant sending huge request bodies, exhausting connections, or running expensive regexes can impact others depending on isolation.
- Certain annotations/settings are disabled by default under security policies.

When strong isolation is needed, consider separating controllers/IngressClasses/node pools or Gateway/listener ownership based on your threat model—not merely creating more namespaces.

## 13. Reviewing configurations for portability

Before approving an Ingress in code review, build a table:

| Component | Standardized? | How to verify |
| --- | --- | --- |
| `rules.host` | Yes | Host and wildcard matching |
| `rules.http.paths[].pathType: Prefix` | Yes | Test segment boundaries |
| `backend.service.name/port` | Yes | Same-namespace Service exists, right port |
| `spec.tls.secretName` | Yes | Valid Secret, right hostname/SNI |
| `spec.ingressClassName` | Yes | Valid IngressClass and controller |
| Path rewrite | Usually **no** | Controller-specific annotation/CRD, test paths |
| Regex path | Not portable | `ImplementationSpecific` + controller support |
| Rate limit / WAF | No common field | Policy/annotation/CRD, measure empirically |
| External authentication | No common field | Controller + auth service, security tests |
| Canary weight | No common Ingress field | Extension or `HTTPRoute` if supported |
| Header manipulation | Usually unstandardized in Ingress | Check controller/Gateway filters |
| Upstream TLS/mTLS | Not fully described | Test certs, trust chain, controller config |

### 13.1. Recommended migration steps

1. **Inventory existing Ingresses and extensions:** hosts, classes, Service backends, TLS secrets, annotations, CRDs, default backends, DNS/LBs.
2. **Define desired behavior:** use HTTP tests, TLS scans, security requirements, metrics, and request traces rather than keeping YAML alone.
3. **Map features:** which standard Ingress parts stay as-is; which annotations need new configs; which requirements move to Gateway API.
4. **Verify the new controller:** path semantics, timeouts, auth, traffic splits, TLS, snippet/CRD policies, and conflict handling.
5. **Test in lab/staging:** same hosts/paths (or test hosts), checking URLs, headers, bodies, WebSockets/gRPC if used.
6. **Run in parallel under control:** prepare DNS/LB, certificates, and rollback; avoid two controllers contending over ownership of the same IngressClass or hostname unexpectedly.
7. **Shift traffic per plan:** watch error rates, latency, logs, readiness, and security controls.
8. **Sync desired state:** GitOps/Helm/Operators must reflect the new config; remove legacy annotations/CRDs after confirming no references remain.

Never "upgrade" by flipping `spec.ingressClassName` across all production Ingresses at once without a rollback path, especially when annotations govern authentication or TLS.

### 13.2. Routing contract test suite

Basic suite for an `api` Service:

```text
Right host, path /api             -> API backend
Right host, path /api/orders      -> API backend
Right host, path /apiv2           -> does not match Prefix /api
Wrong host, path /api             -> default/no match
Right host, path /API             -> verify case sensitivity
HTTPS right SNI/cert              -> valid handshake
HTTPS wrong hostname              -> expected certificate error
Backend not Ready                 -> controller error matches runbook
Long/large/streaming requests     -> timeout/body policy behaves as required
```

Re-run this suite after every controller version upgrade, IngressClass change, annotation edit, or Gateway policy update. **Never treat `kubectl apply --dry-run=server` as proof in place of dataplane tests.**

## 14. Misconceptions to avoid

| Misconception | Reality |
| --- | --- |
| "Creating Ingress makes Kubernetes open a public IP." | Requires a controller and platform-provided LB/NodePort/network entry point. |
| "All controllers understand the same annotations." | Annotation extensions depend on controller, product, version, and flags. |
| "Standard Ingress includes regex and URL rewrites." | `ImplementationSpecific` is non-portable; rewrites are normally extensions. |
| "`Prefix /api` also matches `/apiv2`." | Standard Prefix distinguishes **path segments**. |
| "`spec.tls` always redirects all HTTP to HTTPS." | Redirects depend on controller/policy. |
| "HTTPS on Ingress means Pod traffic is HTTPS too." | TLS usually terminates at the edge; upstream may be HTTP. |
| "Ingress port is the containerPort." | Ingress backends specify **Service port**, then Service `targetPort` hits the container. |
| "Ingress backend can take any arbitrary `namespace`." | Standard Ingress backend Services share the Ingress's namespace; cross-namespace requires another design/API. |
| "Ingress includes automatic DNS." | Public/private DNS records must be configured separately, e.g., via ExternalDNS if present. |
| "Ingress accepted by API means proxy is routing properly." | Controller may ignore annotations, not reconcile the class, or hit backend errors. |
| "Adding replicas fixes every 503." | Selectors, EndpointSlices, ports, readiness, and network policies could be broken. |
| "Same `ingressClassName` guarantees identical controller behavior." | Class selects an implementation; exact behavior still needs verification. |
| "Gateway API runs on any cluster that has Ingress." | Requires supporting CRDs/controller and compatible conformance. |
| "CRDs are universal standards because they have schemas." | Vendor-specific CRDs still couple to that controller. |
| "Letting users edit Ingress has no security impact." | Can alter routing, public/private class, auth/TLS policies, and snippets. |

## 15. Safe operations checklist

- [ ] Verified kubeconfig context, namespace, and owners of Ingresses and backend Services.
- [ ] Identified **which controller and version** actually handles the IngressClass.
- [ ] IngressClass matches the intended public/private path and has a ready controller.
- [ ] Understand standard fields: `host`, `path`, `pathType`, `backend.service`, `defaultBackend`, `tls`.
- [ ] Do not treat `ImplementationSpecific` as portable regex.
- [ ] Distinguish path matching from URL rewriting and test actual backend-received paths.
- [ ] Backend Services reside in the **same namespace**, right ports, EndpointSlices have Ready endpoints.
- [ ] Checked DNS/public endpoints separately; never assumed Ingress auto-provisions DNS.
- [ ] TLS Secrets protected, certificates match host/SNI, rotation lifecycle and HTTPS redirects verified.
- [ ] Know whether proxy → backend is encrypted; applications still enforce authentication/authorization.
- [ ] All annotations/CRDs inventoried, documented for exact controller/version, and behavior-tested.
- [ ] No passwords/tokens/private keys in annotations or CI logs.
- [ ] Sensitive extensions like snippets, external auth, header trust/rate limits passed security review.
- [ ] Avoid granting app users permissions to edit entire controllers/IngressClasses unnecessarily.
- [ ] Checked for host/path conflicts when multiple teams share a controller and hostnames.
- [ ] For multi-tenancy, defined admission/RBAC boundaries, controller isolation, and blast radius.
- [ ] Automated HTTP/TLS regression tests for 200/404/503, headers/queries, timeouts, redirects, and rollouts.
- [ ] Monitor controller health, error rates, latency, TLS expiration, backend readiness, and DNS/LB.
- [ ] If migrating to Gateway API, verified CRDs/controller, `allowedRoutes`, permissions, and support profiles.
- [ ] Hotfixes synced back to GitOps/Helm/Operators; rollback plan ready.

## 16. Self-check questions

1. Why does `kubectl apply -f ingress.yaml` succeeding not prove the app is reachable from the Internet?
2. How do Ingress resource, IngressClass, and Ingress controller differ in role?
3. What are the three `pathType` values in `networking.k8s.io/v1 Ingress`?
4. Does `Prefix /api` match `/apiv2`? Explain using path segments.
5. Does `ImplementationSpecific` guarantee identical regex behavior across every controller?
6. When multiple paths match, how does the standard prioritize path length and Exact vs. Prefix?
7. Does an Ingress backend specify the Service port or the containerPort?
8. Can an Ingress in namespace `web` directly reference a Service in namespace `billing` via a standard `service.namespace` field?
9. To what extent does `spec.tls` guarantee certificates or HTTPS redirects? Does it encrypt the proxy-to-Pod hop?
10. Why can controller-specific annotations be accepted by the API server yet produce zero effect?
11. How does a rewrite annotation differ from `pathType: Prefix`?
12. Why must real tokens never be placed in `metadata.annotations`?
13. How do annotation extensions and custom CRDs differ in schema, RBAC, and portability?
14. Why might a Service have Ready Pods yet Ingress still returns 404?
15. Why can't the standard Ingress API express a 90/10 weighted canary?
16. Which objects in Gateway API separate gateway infrastructure from HTTP routes?
17. If an HTTPRoute needs a cross-namespace backend, what permissions and policies must be evaluated?
18. Why does "Ingress feature-frozen" not mean deleting all running Ingresses immediately?
19. When migrating from Controller A to Controller B, which tests detect lost auth or timeout policies?
20. Why can changing IngressClass from private to public be a critical security change?
21. When testing Ingress by IP, why should you send the right Host header?
22. `/team-a/extra` is routed by Ingress to `backend-a` yet the backend returns 404; is Ingress definitely broken?
23. DNS returns the right Ingress address yet HTTPS fails with cert mismatch; what should you inspect?
24. Why shouldn't a user permitted to edit Ingress annotations automatically be allowed to inject raw proxy snippets?
25. What must be verified before declaring "fully migrated to Gateway API without losing features"?

**Answer hints:** (1) needs controller, network entry point, and backend; (2) routing config, implementation class selector, enforcing software; (3) `Exact`, `Prefix`, `ImplementationSpecific`; (4) no, segment mismatch; (5) no; (6) longest match wins, ties favor Exact over Prefix; (7) Service port; (8) no; (9) host/Secret are standard, redirect/upstream TLS depend on controller/policy; (10) API server ignores annotation semantics, controller may ignore unknown keys; (11) rewrite alters the URI seen by backend while Prefix only picks the rule; (12) easily exposed via metadata/logs/RBAC; (13) CRDs have dedicated schema/RBAC yet remain vendor-specific; (14) host/path/class mismatch or controller hasn't reconciled; (15) standard `Ingress` allows one backend per path; (16) GatewayClass, Gateway, HTTPRoute; (17) `allowedRoutes`, `ReferenceGrant`, and controller permissions per ref type; (18) Ingress API remains usable on supporting platforms; (19) HTTP behavior, token, timeout, TLS, and controller config tests; (20) changes exposure perimeter; (21) controller routes by host; (22) no, backend may lack the file/route; (23) SNI/cert SAN/TLS Secret/controller listener; (24) snippets can alter entire proxy/security behavior; (25) extension inventory, conformance, policies, regression tests, rollback.

## Summary

**`networking.k8s.io/v1` Ingress standardizes a useful yet intentionally bounded HTTP/HTTPS feature set:** host, path with `Exact`/`Prefix`/`ImplementationSpecific`, same-namespace backend Service, default backend, TLS Secret, and IngressClass selection. An **Ingress controller** is required to enforce that configuration on a proxy/dataplane; the Kubernetes API server does not ensure the controller processed the route or opened a public endpoint.

Needs such as **rewrites, regex, timeouts, rate limiting, external authentication, weighted canaries, WAF, upstream mTLS, and header policies** typically rely on annotations, CRDs, or custom configs. These introduce product/version coupling that can cause silent behavioral regressions during migration. **Gateway API** provides a richer model for routes and delegation where supported by the platform, though it likewise requires controllers/CRDs, reference permissions, and empirical conformance testing.

Safe operations demand end-to-end verification along **IngressClass/controller → host/path/TLS rules → Service port → EndpointSlice/Pod Ready → HTTP/TLS behavior**, while treating annotations/CRDs as **platform-dependent, security-sensitive interfaces**. Only with consistent testing and a single source of truth should you swap controllers, add extensions, or migrate to Gateway API in production.
