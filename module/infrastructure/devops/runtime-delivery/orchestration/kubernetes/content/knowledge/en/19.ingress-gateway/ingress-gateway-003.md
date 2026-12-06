# Ingress Routing by Hostname, Path, and Path-Matching Type

> **Chapter:** Ingress and Gateway  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Focus:** Routing HTTP(S) to Services by `Host`, URL path, and `pathType` in `networking.k8s.io/v1 Ingress`; verifying how Ingress controllers apply rules, DNS/TLS, and safe troubleshooting.

Kubernetes orchestrates Pods, Deployments, and Services according to **desired state**. However, a `ClusterIP` Service normally provides only a logical access address inside the cluster network. When multiple HTTP applications such as websites, APIs, and reporting portals need to share a single entry point, **Ingress** allows declaring rules like "requests for this domain and this path go to that Service."

Three questions determine where a request is routed:

1. **Which hostname?** For example `shop.example.test` or `reports.example.test` from HTTP `Host`/authority.
2. **Which path?** For example `/`, `/api`, `/api/orders`, `/healthz`.
3. **Which match type?** `Exact`, `Prefix`, or `ImplementationSpecific`.

A single request may match multiple paths. In the Ingress API, **the longer matching path takes precedence**, and when lengths are equal, **`Exact` takes precedence over `Prefix`**. Hostname rules, TLS, controller configuration, and additional policies still need separate consideration.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **Ingress resource**, **Ingress controller**, **IngressClass**, **Service**, and **backend Pod**, without thinking that applying Ingress YAML spawns a reverse proxy.
2. Write a `networking.k8s.io/v1 Ingress` with `rules[].host` and `rules[].http.paths[]` targeting backend Service names/ports.
3. Explain how exact hosts, omitted hosts, and single-label wildcards `*.example.test` match hostnames, along with wildcard limitations.
4. Distinguish `Exact`, `Prefix`, and `ImplementationSpecific` using concrete request paths, understanding that `Prefix` matches by **`/`-delimited path segments**, not arbitrary string prefixes.
5. Apply the **longest matching path** rule, then **Exact over Prefix on equal length**, for overlapping routes.
6. Understand the difference between **routing**, **rewrite/redirect**, TLS termination, and HTTPS hostname routing.
7. Inspect `IngressClass`, external DNS, TLS Secret, Service port, EndpointSlice, and readiness when requests return 404/502/503 or time out.
8. Perform a safe lab with multiple hostnames/paths on a single Ingress, using `curl -H 'Host: ...'` and `--resolve` without modifying real DNS.
9. Recognize behavioral differences across controllers, especially with `ImplementationSpecific`, annotations, regex, and overlapping Ingress rules.
10. Diagnose in order—DNS → listener/LB → TLS/Host → path → backend Service → Pod—avoiding fixing the wrong layer.

## 1. Ingress is the rule; the controller handles traffic

### 1.1. HTTP(S) path map

~~~mermaid
flowchart LR
    U["Browser / API client"] --> DNS["DNS: app.example.test"]
    DNS --> LB["Load balancer / IP / listener"]
    LB --> C["Ingress controller\nreverse proxy / dataplane"]
    IR["Ingress resource:\nhost + path + backend"] --> C
    C --> S["ClusterIP Service\nport → targetPort"]
    S --> EP["EndpointSlice\nReady Pod endpoints"]
    EP --> P["Pod/Container\nHTTP application"]
~~~

An **Ingress resource** is a `networking.k8s.io/v1` object describing how to receive HTTP(S) requests, select backend Services, TLS, and related rules. It **does not contain a proxy process itself**. A running controller inside/outside the cluster must watch the object and configure the dataplane to enforce it.

An **Ingress controller** may use NGINX, HAProxy, Envoy, a cloud load balancer, or another technology. How a controller implements listeners, SSL, rewrites, health checks, and annotations can differ, even though standard Ingress API fields share common semantics.

An **IngressClass** is a **cluster-scoped** object identifying the class/controller that will process the Ingress. An Ingress's `spec.ingressClassName` field typically references the name of an existing IngressClass.

### 1.2. Why might `kubectl apply -f ingress.yaml` not create an access path yet?

Scenario:

~~~text
Deployment app Ready           YES
Service app ClusterIP          YES
Ingress accepted by API        YES
Matching Ingress controller    NO
~~~

The Kubernetes API can store the rule, yet **there is no controller picking up and applying the rule to serve traffic**. DNS might also not point to the entry point, the load balancer may lack an allocated address, firewalls may block 80/443, or the TLS Secret may be invalid.

Before writing rules in a real cluster, verify:

~~~bash
kubectl config current-context
kubectl get ingressclasses
kubectl get ingresses -A
kubectl get services -A
~~~

These commands are read-only; output from `get services -A` can be long or contain internal metadata, so do not post raw output publicly.

### 1.3. Comparing related resources

| Component | Which question does it answer? | What does it not do by itself? |
| --- | --- | --- |
| **Pod** | Which process listens for HTTP on which port? | Does not have a stable IP across replacements |
| **Service `ClusterIP`** | Which backend Pods receive internal traffic? | Does not automatically provide a public domain |
| **Service `NodePort`** | Traffic arriving on a node port goes to which Service? | Does not select backends by hostname/path |
| **Service `LoadBalancer`** | Is there an L4 entry point provisioned by provider/controller? | Does not automatically provide multi-path HTTP routing |
| **Ingress** | Which HTTP(S) host/path goes to which Service? | Does not run a controller on its own |
| **IngressClass** | Which controller class owns this type of Ingress? | Not a proxy or backend Service |
| **Gateway API** | How are advanced listeners/Routes/cross-namespace bounds structured? | Also requires a compatible Gateway controller |

Ingress serves **HTTP and HTTPS** within the standard API scope; it is not a universal solution for arbitrary TCP/UDP protocols. Some controllers support custom TCP/UDP via configuration outside the Ingress API; that is not a standard property of `kind: Ingress`.

### 1.4. Basic Ingress structure

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storefront
  namespace: demo
spec:
  ingressClassName: demo-controller
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: storefront-svc
                port:
                  number: 80
~~~

This is an **illustrative snippet**, not an immediately usable lab file:

- `demo-controller` is only a dummy class name; replace it with an existing approved IngressClass.
- `shop.example.test` is a testing domain name and has no public DNS record.
- `storefront-svc` must exist in the **same namespace** as the Ingress and expose Service port `80`.
- Backend Pods must have an appropriate listener and readiness.
- The controller must be permitted to handle that Ingress, and the entry point must be reachable from the test source.

**Do not install a new controller or create a public load balancer on a shared cluster just to test examples.** The lab section later includes prerequisites and a read-only alternative.

## 2. Which fields of an HTTP request are used for routing?

Suppose a client sends:

~~~http
GET /api/orders/42?view=summary HTTP/1.1
Host: shop.example.test
Accept: application/json
~~~

At the Ingress routing level:

| Request component | Example | Role |
| --- | --- | --- |
| **Scheme** | `http` or `https` | Selects listener/protocol; TLS/redirect may apply |
| **Hostname** | `shop.example.test` | Matches `rules[].host` |
| **Path** | `/api/orders/42` | Matches `rules[].http.paths[].path` with `pathType` |
| **Query string** | `?view=summary` | **Not** part of standard path rules |
| **HTTP method** | `GET` | Standard Ingress API does not select Services based solely on method |
| **Other headers** | `Accept`, `Authorization` | Not part of standard host/path routing; extensions may inspect them |
| **Destination port** | 80/443 at entry point | Belongs to listener/controller config, not backend Service port |

With HTTP/2, equivalent target info may sit in pseudo-headers `:authority` and `:path`; HTTP controllers process request semantics accordingly. With HTTPS, the TLS handshake happens before reading the HTTP request, so **SNI/certificate selection** and **HTTP Host routing** are related but non-identical steps.

### 2.1. DNS only brings the client to the entry point, not the backend Service

Suppose:

~~~text
shop.example.test     ─┐
reports.example.test  ─┴→ ingress-lb.example.net / 203.0.113.10
~~~

Both names can point to the same load balancer/listener. The **Ingress controller** reads the request hostname/path to pick a Service.

Therefore:

- `nslookup shop.example.test` succeeding proves only that the resolver returns an address.
- If a request hits the IP **without setting the right Host**, the controller may use a default route or return 404.
- If DNS points to a different ingress controller, the right rule won't apply at that entry point.
- If the load balancer IP changes while DNS isn't updated yet, clients may connect to the wrong endpoint.

### 2.2. Host in HTTP and SNI in HTTPS

For an HTTPS request:

1. Client connects to the listener over the transport supported by client/controller.
2. TLS handshake uses SNI if sent by the client, helping the receiver choose the right certificate/config.
3. After TLS, the controller reads HTTP authority/Host and path to select the route.

Normally URL `https://shop.example.test/...` causes SNI and HTTP Host to match. **If you only pass `-H 'Host: shop.example.test'` when connecting to an HTTPS IP URL**, the client may send SNI as the **IP or omit SNI hostname**; certificate validation may fail even though HTTP Host is right. `curl --resolve` is usually the proper way to test HTTPS by hostname without editing DNS.

### 2.3. Do not confuse Ingress routing with application routing

Suppose Ingress sends all `/api` requests to Service `orders-api`. The backend application must still understand:

~~~text
GET /api
GET /api/orders
GET /api/orders/42
~~~

**Ingress does not automatically strip `/api` from the path when proxying to the backend.** If the app only understands `/orders`, you must design matching app routes or use intentional **rewrite** via controller mechanisms—do not treat `pathType: Prefix` as "strip prefix."

## 3. Hostname-based routing

### 3.1. Exact host

In:

~~~yaml
spec:
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-svc
                port:
                  number: 80
~~~

the rule targets requests whose hostname matches `shop.example.test` under HTTP/Ingress DNS host matching rules. Requests sending `Host: reports.example.test` **do not match** this host rule.

Host must not include `http://`, `https://`, a port, or a path:

~~~yaml
# Wrong semantics:
host: https://shop.example.test/api

# Right:
host: shop.example.test
~~~

Paths belong in `paths[].path`, never mixed into the hostname.

### 3.2. Multiple hosts sharing a single Ingress

~~~yaml
spec:
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-svc
                port:
                  number: 80
    - host: reports.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: reports-svc
                port:
                  number: 80
~~~

DNS for both hosts can point to the same ingress endpoint while each host routes to a different Service. **Host-based routing is an HTTP capability**, not a `ClusterIP` Service inspecting hostnames.

### 3.3. Single-label wildcard host

Ingress can use a wildcard in the leftmost label:

~~~yaml
host: "*.team.example.test"
~~~

| HTTP hostname | Matches `*.team.example.test`? | Why? |
| --- | --- | --- |
| `alice.team.example.test` | **Yes** | Exactly one label to the left of `team.example.test` |
| `api.team.example.test` | **Yes** | One label replaces `*` |
| `team.example.test` | **No** | Missing the label represented by the wildcard |
| `a.b.team.example.test` | **No** | Has **two** extra labels on the left |
| `other.example.test` | **No** | Lacks suffix `team.example.test` |

**Do not place wildcards arbitrarily in the middle or end of a host**, such as `api.*.example.test`, expecting Kubernetes to interpret them as globs/regex. Ingress wildcard hosts have specific standard scope. Wildcard TLS certificates also have their own hostname rules; an Ingress host match does not prove the certificate covers that hostname.

### 3.4. Rule without a declared host

~~~yaml
rules:
  - http:
      paths:
        - path: /
          pathType: Prefix
          backend:
            service:
              name: fallback-site-svc
              port:
                number: 80
~~~

A rule omitting `host` is a **host-independent rule** in the Ingress API: it can match HTTP traffic regardless of hostname if path and other conditions match. It is handy for IPs/labs, but can **unintentionally broaden exposure** on a controller shared by many websites.

Do not confuse a hostless rule with `spec.defaultBackend`:

- A **hostless rule** still has `http.paths` and path conditions.
- **`defaultBackend`** is used when no rules match, depending on spec layout and controller.
- If no `defaultBackend` is declared, the controller may return a default response (commonly 404) or use its own fallback.

### 3.5. Avoid overlapping host/path declarations without coordination

In large organizations, multiple teams might create multiple Ingresses with the same host/path on the same controller. The Kubernetes API **does not provide a universal precedence order for every conflict across separate Ingress resources**.

Controllers may merge, reject, prioritize by policy, or emit different Events/logs. Therefore:

- Establish clear owners per host/domain and namespace.
- Avoid creating two independent Ingresses with the same `host=shop.example.test`, `path=/api` and relying on "whichever file is applied first."
- Use admission/policy and reviews to prevent conflicts.
- If multi-team host/route sharing is needed, examine Gateway API `HTTPRoute` with appropriate parent/reference policies.

## 4. Three path-matching types in Ingress v1

### 4.1. `Exact` — exact path match

~~~yaml
- path: /api
  pathType: Exact
  backend:
    service:
      name: api-exact-svc
      port:
        number: 80
~~~

`Exact` matches the URL path **identically** under Ingress path case-sensitive rules, excluding query strings.

| Request URL path | Matches `Exact /api`? | Explanation |
| --- | --- | --- |
| `/api` | **Yes** | Identical path |
| `/api?x=1` | **Yes** | Query string is not part of path match |
| `/api/` | No | Extra trailing `/` |
| `/api/orders` | No | Has additional segments |
| `/apix` | No | Different string |
| `/API` | No | Different case |

**When to use:** dedicated endpoints like `/healthz`, special `/api` endpoint, `/login` page, or routes that must stay separate from subtrees.

### 4.2. `Prefix` — match by path segments

~~~yaml
- path: /api
  pathType: Prefix
  backend:
    service:
      name: api-svc
      port:
        number: 80
~~~

`Prefix` **is not** "any string starting with `/api`" like a simple `startsWith`. Kubernetes defines prefix matching by URL path elements separated by `/`; an element matches only when the **entire segment** matches.

| Request path | Matches `Prefix /api`? | Why? |
| --- | --- | --- |
| `/api` | **Yes** | Path equals prefix |
| `/api/` | **Yes** | Begins `/api/` subtree |
| `/api/orders` | **Yes** | Segment `api` matches |
| `/api/orders/42` | **Yes** | Has additional sub-segments |
| `/apix` | No | `apix` differs from segment `api` |
| `/apiary` | No | `apiary` differs from `api` |
| `/API` | No | Case-sensitive |
| `/apis` | No | Does not match full segment |

**Important example:** `Prefix /foo/bar` matches `/foo/bar/baz`, **does not match** `/foo/barbaz`. This is the core distinction between `pathType: Prefix` and regex/character-prefix routing in some reverse proxies.

### 4.3. Prefix with or without trailing `/`

~~~yaml
- path: /api
  pathType: Prefix
  backend:
    service:
      name: api-svc
      port:
        number: 80
~~~

and:

~~~yaml
- path: /api/
  pathType: Prefix
  backend:
    service:
      name: api-svc
      port:
        number: 80
~~~

both relate to the `/api` branch; standard `Prefix` rules operate by path segments, and a trailing slash carries corresponding matching semantics. How a controller normalizes URLs can affect edge cases. **Do not rely on a trailing slash as the sole trick to protect a route.** If you must separate `/api` from `/api/...`, explicitly declaring `Exact /api` and `Prefix /api` with different backends is clearer.

### 4.4. `ImplementationSpecific` — delegating semantics to the controller

~~~yaml
- path: /api
  pathType: ImplementationSpecific
  backend:
    service:
      name: api-svc
      port:
        number: 80
~~~

Here, path interpretation is defined by the **IngressClass/controller**. The controller may treat it as `Prefix`, `Exact`, or apply custom rules.

There is **no portable guarantee** that `ImplementationSpecific /api`:

- Will or will not match `/apix`.
- Supports regex identically to another controller.
- Automatically strips `/api` from the path.
- Behaves identically across controller versions.

**Recommendation:** use `Exact` and `Prefix` whenever they meet your needs. Use `ImplementationSpecific` only when a feature confirmed by controller docs is required and tested against the exact version/IngressClass.

### 4.5. `path` must start with `/` for Exact/Prefix

~~~yaml
# Right:
path: /api
pathType: Prefix

# Wrong for Exact/Prefix:
path: api
pathType: Prefix
~~~

Paths **must not contain hostnames, query strings, or fragments**:

~~~yaml
# Not a standard Ingress path:
path: https://shop.example.test/api?x=1
~~~

If matching query params, methods, or headers is needed, standard Ingress API lacks full rules for them; consider Gateway API `HTTPRoute` or governed controller extensions.

### 4.6. URL encoding, `//`, and path normalization

For requests like `/api/%2Fadmin`, `/api//orders`, `/api/../admin`, or URL-encoded Unicode, clients, load balancers, proxies, and backends may **decode/normalize at different stages**.

**Do not use basic Exact/Prefix tables to claim every encoded path is blocked as intended for security.** For authorization-sensitive routes:

1. Test the exact controller's behavior, across both HTTP/1.1 and HTTP/2 if supported.
2. Ensure the application checks permissions after consistent canonicalization/normalization.
3. Never rely solely on Ingress paths in place of backend authorization.
4. Test trailing slashes, casing, encoded slashes, double slashes, and dot segments under approved test suites.

## 5. Route precedence: longest path first, Exact beats Prefix on tie

### 5.1. Overlapping declaration example

Suppose **within one Ingress resource and the same host** `shop.example.test` we have:

~~~yaml
paths:
  - path: /api/admin
    pathType: Exact
    backend:
      service:
        name: admin-svc
        port:
          number: 80
  - path: /api
    pathType: Exact
    backend:
      service:
        name: exact-svc
        port:
          number: 80
  - path: /api
    pathType: Prefix
    backend:
      service:
        name: api-svc
        port:
          number: 80
  - path: /
    pathType: Prefix
    backend:
      service:
        name: web-svc
        port:
          number: 80
~~~

Do not rely on **`paths[]` order in YAML** to conclude "first rule wins." The standard rule:

1. Identify all paths that **match** the request under the matching host.
2. Select the **longer path** when multiple match.
3. When two matching paths have the same length, **`Exact` takes precedence over `Prefix`**.

### 5.2. Decision matrix

| Host = `shop.example.test`, request path | Selected backend | Reason |
| --- | --- | --- |
| `/` | `web-svc` | Only `Prefix /` matches |
| `/about` | `web-svc` | Root Prefix matches |
| `/api` | **`exact-svc`** | `Exact /api` beats `Prefix /api` of same length |
| `/api/` | `api-svc` | `Exact /api` does not match `/api/` |
| `/api/orders` | `api-svc` | `Prefix /api` matches |
| `/api/admin` | **`admin-svc`** | Exact is longer than Prefix `/api` |
| `/api/admin/` | `api-svc` | Exact `/api/admin` does not match trailing slash |
| `/api/admin/users` | `api-svc` | Does not match Exact `/api/admin` |
| `/apix` | `web-svc` | `Prefix /api` does not match segment `apix` |
| `/API` | `web-svc` | Path is case-sensitive |

**Security note:** if `/api/admin` must protect all subpaths too, **`Exact /api/admin` alone is insufficient**. Add `Prefix /api/admin` appropriately and enforce authorization in the backend; otherwise, `/api/admin/users` can fall through to the general `/api` route.

### 5.3. More specific route for the admin subtree

~~~yaml
paths:
  - path: /api/admin
    pathType: Prefix
    backend:
      service:
        name: admin-svc
        port:
          number: 80
  - path: /api
    pathType: Prefix
    backend:
      service:
        name: api-svc
        port:
          number: 80
  - path: /
    pathType: Prefix
    backend:
      service:
        name: web-svc
        port:
          number: 80
~~~

`/api/admin` and `/api/admin/users` both match the longer prefix over `/api`; `/api/administrator` **does not match** prefix `/api/admin` by segment. Backend `admin-svc` **must still verify identity and permissions**.

### 5.4. Route conflicts across multiple resources

The longest-path / Exact-over-Prefix rule **must not be generalized** into a contract that "first-applied Ingress wins" when multiple Ingresses compete on the same host/path. Merging, conflict handling, and behavior depend on the controller.

In multi-team environments: enforce host owners, class/namespace conventions, admission/CI validation, and inspect controller Events/logs. Gateway API offers a clearer route-attachment and cross-namespace permission model for certain requirements.

## 6. Ingress backends point to a Service, not directly to an arbitrary Pod

### 6.1. Service backend by port number or name

~~~yaml
backend:
  service:
    name: orders-api-svc
    port:
      number: 80
~~~

or:

~~~yaml
backend:
  service:
    name: orders-api-svc
    port:
      name: http
~~~

In both cases, Ingress `port` references **`Service.spec.ports[].port` or `Service.spec.ports[].name`**, **not directly the Pod's `containerPort`**.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-svc
  namespace: demo
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Path:

~~~text
Ingress backend service.port.number = 80
          ↓
Service orders-api-svc:80
          ↓
targetPort 8080 on Pod endpoint
          ↓
Application listens on TCP :8080
~~~

If Ingress backend specifies port `8080` while the Service declares only `port: 80`, the controller may report an invalid Service port, **even though the Pod is listening on 8080**.

### 6.2. Ingress and Service normally must share the same namespace

In standard Ingress API, `backend.service.name` references a **Service in the same namespace as the Ingress**. There is no arbitrary `backend.service.namespace` field to point into another namespace.

~~~text
Ingress namespace=frontend
backend service.name=orders-api-svc

→ Service must be in namespace frontend
  under standard Ingress API.
~~~

If permission-governed cross-namespace routing is needed, Gateway API with `HTTPRoute` and `ReferenceGrant` may fit when supported by the implementation. Do not invent fields inside the `IngressServiceBackend` schema.

### 6.3. Service selector, Pod readiness, and EndpointSlice

~~~mermaid
flowchart LR
    ING["Ingress host/path match"] --> SVC["Service name + port"]
    SVC --> E["EndpointSlice\naddresses / conditions"]
    E --> PA["Pod A Ready"]
    E --> PB["Pod B Ready"]
    E -. "NotReady Pod normally receives no traffic" .-> PC["Pod C NotReady"]
~~~

An Ingress rule can be right and requests still fail when:

- The Service does not exist or port does not match.
- The Service selector does not match backend Pod labels.
- Pods exist, but readiness probes are failing.
- EndpointSlice has no eligible backends.
- Backend listens on `127.0.0.1` instead of the Pod interface.
- NetworkPolicy blocks traffic from the controller to Pods/Services, or dataplane/CNI fails.
- The controller lacks permission/watch access to required resources.

**Ingress status showing an ADDRESS does not prove the Service has healthy backends.** Verify both the backend via API and real requests.

### 6.4. Default backend and when no route matches

An Ingress may declare:

~~~yaml
spec:
  defaultBackend:
    service:
      name: fallback-svc
      port:
        number: 80
~~~

`defaultBackend` is used when no rules match. If omitted, the controller usually provides a default response such as 404 or a controller-level default backend. **It does not mean every arbitrary request goes to `fallback-svc` before checking host/path.**

Some controllers have a **controller-wide** default backend separate from an individual Ingress's `spec.defaultBackend`. When seeing 404, distinguish **404 from the controller default** from **404 from the backend application**.

### 6.5. Service has EndpointSlice yet the app still returns 404

Suppose:

~~~text
Ingress: shop.example.test /api Prefix → api-svc:80
Service api-svc:80 → Pod :8080
App in Pod only defines GET /orders
Client sends GET /api/orders
~~~

Service/EndpointSlice can be completely healthy and TCP reachable, yet the app returns **404** because it lacks a `/api/orders` route. This is an **application URL** or rewrite-design issue, not a CNI failure.

Inspect application logs, response headers, and the request path the app actually receives. If deciding to add controller-specific rewrites, test alongside auth, cookies, redirects, and other paths.

## 7. Routing vs. rewrite and redirect

### 7.1. Ingress does not strip prefixes automatically

Suppose:

~~~yaml
- path: /api
  pathType: Prefix
  backend:
    service:
      name: orders-api-svc
      port:
        number: 80
~~~

Client calls:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.test
~~~

Routing to `orders-api-svc` **does not implicitly rewrite** the path to `/orders/42`. The app should handle `/api/orders/42`, or use an intentional rewrite.

### 7.2. Rewrites are controller-dependent

Some controllers support annotations for URL rewrites, regex captures, or redirects. **Annotation names, regex syntax, scope, and security risks are not part of a universal Ingress API contract.**

Illustrative intent, not a manifest:

~~~text
Request: /api/orders/42
Ingress matches Prefix /api
Optional controller-specific rewrite:
    /api/orders/42 → /orders/42
Backend sees: /orders/42
~~~

Common pitfalls:

- The controller ignores an annotation copied from another controller's tutorial.
- Regex is interpreted as a literal path or vice versa.
- Enabling regex/rewrite affects **other paths on the same host** in controller-specific ways.
- Backend returns redirect `Location: /login` and loses the `/api` prefix.
- Cookie `Path`, CORS, OAuth callbacks, CSRF tokens, or OpenAPI server URLs break.
- Different URL decoding/normalization between ingress and backend creates policy bypasses.

**Prefer designing apps to understand public URLs** whenever feasible. If rewrites are necessary, version them and integration-test against the actual controller/version.

### 7.3. HTTP → HTTPS redirect vs. reverse proxying

A 301/302/307/308 redirect returns a response telling **the client to open a new URL**. Reverse proxying to a backend forwards the request to a Service per route:

~~~text
HTTP client → Ingress → 301 Location: https://...
                  (client opens a new HTTPS connection)

HTTPS client → Ingress → backend Service → Pod
                  (controller proxies internally)
~~~

The Ingress API has `spec.tls`, yet **does not prescribe a uniform HTTP→HTTPS redirect across all controllers**. Behavior depends on controller defaults, annotations/flags, and policies.

### 7.4. Path matching is not authorization

If a URL `/admin` routes to `admin-svc`, do not assume outsiders cannot reach it because "it is just one path." The controller only selects a backend; **the backend must authenticate and authorize**. Variants like `/admin/`, `/admin/users`, encoded paths, or overlapping routes underscore the risk of using routing as the sole protective layer.

## 8. TLS, certificates, DNS, and IngressClass

### 8.1. Ingress TLS declares hostnames and Secret

~~~yaml
spec:
  ingressClassName: demo-controller
  tls:
    - hosts:
        - shop.example.test
      secretName: shop-ingress-tls
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-svc
                port:
                  number: 80
~~~

With TLS termination at Ingress:

1. Client opens HTTPS to the listener and sends matching SNI/hostname.
2. Controller selects the certificate/private key, typically from a `kubernetes.io/tls` Secret.
3. Controller decrypts HTTPS and routes HTTP to the Service.
4. The **controller → backend** connection may be **unencrypted** HTTP, unless upstream HTTPS/mTLS or another infrastructure solution is configured.

**Client → ingress TLS does not automatically protect the ingress → Pod hop.** For sensitive data, evaluate internal TLS/mTLS, NetworkPolicy, and compliance requirements.

### 8.2. TLS Secret must be in the right namespace

Secret `shop-ingress-tls` must normally be in the **Ingress's namespace**. Never commit private keys or paste `kubectl get secret -o yaml` output into tickets.

Inspect metadata without printing secret data:

~~~bash
kubectl -n demo get ingress storefront
kubectl -n demo get secret shop-ingress-tls \
  -o custom-columns=NAME:.metadata.name,TYPE:.type
~~~

Secret/hostname names can still reveal internal metadata. If a certificate mismatches the hostname or is expired, HTTPS can fail **before** HTTP path routing is evaluated.

### 8.3. IngressClass and actual controller

~~~bash
kubectl get ingressclasses
kubectl describe ingressclass CLASS_NAME
kubectl -n demo get ingress storefront -o yaml
kubectl -n demo describe ingress storefront
~~~

In manifest:

~~~yaml
spec:
  ingressClassName: approved-public-or-internal-class
~~~

`approved-public-or-internal-class` is a **placeholder**, not a standard class. Replace with the actual class approved by your organization. Classes may serve **public** or **internal** listeners; never use a public class for workloads permitted only internally.

If `ingressClassName` is omitted, behavior depends on **default IngressClass**, controller, and cluster setup. Some controllers watch classless resources while others do not. **Explicitly declaring the class** when multiple controllers exist aids auditing.

### 8.4. DNS and Ingress ADDRESS

~~~bash
kubectl -n demo get ingress storefront -o wide
kubectl -n demo describe ingress storefront
~~~

`ADDRESS` may hold an IP or hostname reported by the controller, or remain empty before convergence. **An empty ADDRESS does not always mean the controller ignored the rule**, and having an ADDRESS does not guarantee DNS points to it or firewalls allow the listener.

For production deployments:

- DNS A/AAAA/CNAME matches the endpoint provided by controller/LB.
- TLS certificate has SANs for served hosts.
- Firewall/Security Group permits proper sources/ports 80/443.
- With multiple controllers, DNS points to the **right class/entry point**.
- Distinguish public/private endpoints, allowed network zones, and strategy when LB IPs change.
- Never create public DNS records for lab hostnames just to test a rule.

### 8.5. SNI and Host may not match

In standard HTTPS:

~~~text
URL hostname = shop.example.test
TLS SNI      = shop.example.test
HTTP Host    = shop.example.test
~~~

If you test:

~~~bash
# Do not use as a standard certificate hostname check:
# curl -H 'Host: shop.example.test' https://203.0.113.10/api
~~~

setting HTTP Host **does not ensure** TLS SNI uses `shop.example.test`. When testing against an ingress IP while validating real certificate/hostname matching, use `curl --resolve` per Section 10.

### 8.6. Gateway API in the bigger picture

**Gateway API** uses resources such as `GatewayClass`, `Gateway`, and `HTTPRoute`, offering richer expression for listeners and routes. Example:

~~~text
GatewayClass → controller deploys dataplane
Gateway      → HTTP/HTTPS listener + hostname + policy
HTTPRoute    → hostname/path matches + filters + backendRefs
~~~

Gateway API has path types like Exact/PathPrefix with its own semantics, plus route attachment/`ReferenceGrant` for cross-namespace access. **Do not copy `Ingress.spec.rules` YAML directly into `HTTPRoute.spec.rules` expecting it to be valid.** This lesson focuses on **Ingress v1**; Gateway API is an option when permission-splitting/cross-namespace models or complex routing exceed Ingress.

## 9. Sample reference table for host, path, and controller

Suppose the controller handles a single Ingress with two hosts:

~~~text
Host: portal.ingress-lab.test
  Exact  /api     → web-svc
  Prefix /api     → api-svc
  Prefix /        → web-svc

Host: reports.ingress-lab.test
  Prefix /        → reports-svc
~~~

### 9.1. Expected matrix before creating the lab

| Host header | Request path | Expected Service | Explanation |
| --- | --- | --- | --- |
| `portal.ingress-lab.test` | `/` | `web-svc` | Root Prefix |
| `portal.ingress-lab.test` | `/about` | `web-svc` | Prefix `/` |
| `portal.ingress-lab.test` | `/api` | **`web-svc`** | Exact `/api` takes precedence |
| `portal.ingress-lab.test` | `/api/` | `api-svc` | Only Prefix `/api` matches |
| `portal.ingress-lab.test` | `/api/items/` | `api-svc` | Prefix `/api` |
| `portal.ingress-lab.test` | `/apiary` | `web-svc` | `/api` does not match full segment |
| `portal.ingress-lab.test` | `/API` | `web-svc` | Case-sensitive |
| `reports.ingress-lab.test` | `/` | `reports-svc` | Separate host |
| `reports.ingress-lab.test` | `/api` | `reports-svc` | Does not inherit portal host rules |
| `unknown.ingress-lab.test` | `/api` | No matching lab rule | May return 404/controller default; no fixed status assumed |

**Why does `Exact /api` return `web-svc` in the lab?** That is intentional for training so learners see two rules with the **same path** but different `pathType` select **different backends**. In real products you name routes/Services for business clarity, perhaps using a dedicated Service for the Exact endpoint.

### 9.2. Which routes belong to the app, and which to the controller?

Even when Ingress picks the right Service, the application must still respond to the received path. Thus the lab prepares:

- `web-svc` with `/index.html`, `/api`, `/apiary`, and `/API` to observe routing.
- `api-svc` with `/api/index.html` and `/api/items/index.html` to observe the Prefix branch.
- `reports-svc` with `/index.html` and `/api` to verify the second host.

Each backend uses a BusyBox HTTP static file server; **no rewrites are used**. Each response contains only synthetic **backend/pod names**, with no sensitive data.

## 10. Lab: two hostnames, Exact, and Prefix on one Ingress

### 10.1. Prerequisites and safety limits

The lab assumes you have:

- A **lab cluster** and dedicated namespace `ingress-routing-lab`—never a production/shared namespace.
- An **Ingress controller already installed and permitted for use**; this lesson **does not install** a controller.
- A **lab IngressClass or internal listener** approved by an administrator. With a public controller, creating an Ingress might expose it on the Internet and incur LB costs; **do not run** unless approved.
- Permissions to create Deployments, Services, Ingresses in the lab namespace and inspect IngressClass/Endpoints/Pod Events.
- Registry permitting `busybox:1.36`, and cluster permitting non-privileged Pods.
- No colliding resource names belonging to other groups; no production hosts.
- No TLS needed in the **initial HTTP lab**. HTTPS testing is optional and run only if valid certificates and Secrets have been provisioned per procedure.

**If the cluster lacks a suitable Ingress controller, or the IngressClass creates a public listener you are not allowed to use, stop before `kubectl apply`.** You can still work through the route-matching matrix, read manifests, and inspect existing Ingresses using the read-only commands in Section 11.

We use two hosts in the `.test` domain reserved for testing:

~~~text
portal.ingress-lab.test
reports.ingress-lab.test
~~~

They **have no public DNS**. The lab uses Host headers/`--resolve` when a reachable controller endpoint exists. **Do not edit real DNS records, edit system-wide `/etc/hosts`, or issue public certificates for these lab domains.**

### 10.2. Step 0 — Verify class, context, and namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get ingressclasses
kubectl get namespaces

# Inspect details of the class designated by the platform team:
kubectl describe ingressclass APPROVED_CLASS_NAME

# Test permissions in the lab namespace (if namespace already exists).
kubectl auth can-i create deployments -n ingress-routing-lab
kubectl auth can-i create services -n ingress-routing-lab
kubectl auth can-i create ingresses -n ingress-routing-lab
~~~

`APPROVED_CLASS_NAME` must be replaced from real output. In the manifests below, `ingressClassName: demo-controller` **is a syntactically valid example name not guaranteed to exist**; replace it with the **approved lab class** before applying.

If the namespace does not exist yet and you have permission to create it:

~~~bash
kubectl create namespace ingress-routing-lab
~~~

If the namespace already exists and does not belong to you, **do not delete or modify someone else's objects**. Request a dedicated namespace or use the read-only variant.

### 10.3. Web backend manifest

Save all resources from this section through Section 10.7 into **one multi-document YAML file**, such as `ingress-routing-lab.yaml`, separated by `---`. For readability in the text, they are shown by group; when assembling the file, ensure **exactly one document per resource** without duplicates.

First is Deployment `web`; it creates a few files identifying the backend and Pod:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: ingress-routing-lab
  labels:
    app: route-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: route-web
  template:
    metadata:
      labels:
        app: route-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'backend=web-root\npod=%s\n' "$POD_NAME" > /www/index.html
              printf 'backend=web-exact-api\npod=%s\n' "$POD_NAME" > /www/api
              printf 'backend=web-apiary\npod=%s\n' "$POD_NAME" > /www/apiary
              printf 'backend=web-uppercase\npod=%s\n' "$POD_NAME" > /www/API
              exec httpd -f -p 8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: webroot
              mountPath: /www
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: webroot
          emptyDir: {}
~~~

File `/www/api` simulates the **Exact /api** route. `/www/apiary` and `/www/API` help test **non-matching Prefix** by segment or casing.

### 10.4. API backend manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: ingress-routing-lab
  labels:
    app: route-api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: route-api
  template:
    metadata:
      labels:
        app: route-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www/api/items
              printf 'backend=api-prefix\npod=%s\n' "$POD_NAME" > /www/index.html
              printf 'backend=api-prefix\npod=%s\n' "$POD_NAME" > /www/api/index.html
              printf 'backend=api-items\npod=%s\n' "$POD_NAME" > /www/api/items/index.html
              exec httpd -f -p 8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: webroot
              mountPath: /www
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: webroot
          emptyDir: {}
~~~

**Why create directory `/www/api`?** Ingress simply forwards `/api/` or `/api/items/` requests to the Service; it does not strip prefixes automatically. The BusyBox backend must have files matching the **original path** to return distinct content. If only `/www/index.html` existed, a working ingress route would still return HTTP 404 from the server.

### 10.5. Reports backend manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: reports
  namespace: ingress-routing-lab
  labels:
    app: route-reports
spec:
  replicas: 1
  selector:
    matchLabels:
      app: route-reports
  template:
    metadata:
      labels:
        app: route-reports
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'backend=reports-root\npod=%s\n' "$POD_NAME" > /www/index.html
              printf 'backend=reports-api\npod=%s\n' "$POD_NAME" > /www/api
              exec httpd -f -p 8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: webroot
              mountPath: /www
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: webroot
          emptyDir: {}
~~~

### 10.6. Three ClusterIP Services

Each Deployment has its own Service so Ingress references **Service port 80**, while the containers actually listen on **8080**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-svc
  namespace: ingress-routing-lab
  labels:
    app: ingress-route-lab
spec:
  type: ClusterIP
  selector:
    app: route-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: api-svc
  namespace: ingress-routing-lab
  labels:
    app: ingress-route-lab
spec:
  type: ClusterIP
  selector:
    app: route-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: reports-svc
  namespace: ingress-routing-lab
  labels:
    app: ingress-route-lab
spec:
  type: ClusterIP
  selector:
    app: route-reports
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

**Note:** `targetPort: http` points to the `containerPort` named `http`. If you rename the port on the Pod without updating the Service, the backend may not resolve properly.

### 10.7. Ingress using two hostnames and two pathTypes

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: route-lab
  namespace: ingress-routing-lab
  labels:
    app: ingress-route-lab
spec:
  ingressClassName: demo-controller
  rules:
    - host: portal.ingress-lab.test
      http:
        paths:
          - path: /api
            pathType: Exact
            backend:
              service:
                name: web-svc
                port:
                  number: 80
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: api-svc
                port:
                  number: 80
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-svc
                port:
                  number: 80
    - host: reports.ingress-lab.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: reports-svc
                port:
                  number: 80
~~~

**Before applying:** replace `ingressClassName: demo-controller` with a **real, approved** IngressClass name. If no safe class exists, stop the lab; **do not delete `ingressClassName` to let a default public controller pick up the rule**.

This Ingress defines HTTP rules only, **with no TLS**. It should not be used for services carrying sensitive data or real authentication. `.test` hosts are not public hostnames; testing requires sending the **right Host header** to a permitted lab listener.

### 10.8. Apply and verify three status layers

After assembling the YAML file and verifying the right class:

~~~bash
kubectl config current-context
kubectl -n ingress-routing-lab get deployments,services,ingresses

# Only in the authorized lab namespace:
kubectl apply -f ingress-routing-lab.yaml

# Wait for all three backends before testing externally:
kubectl -n ingress-routing-lab rollout status deployment/web --timeout=180s
kubectl -n ingress-routing-lab rollout status deployment/api --timeout=180s
kubectl -n ingress-routing-lab rollout status deployment/reports --timeout=180s

# Inspect all three layers: workload, Service endpoint, Ingress/controller status.
kubectl -n ingress-routing-lab get pods -o wide
kubectl -n ingress-routing-lab get services -o wide
kubectl -n ingress-routing-lab get endpointslices
kubectl -n ingress-routing-lab get ingress route-lab -o wide
kubectl -n ingress-routing-lab describe ingress route-lab
~~~

**Internal expectation:** all three Deployments have Ready Pods, and each Service has matching endpoints. **Ingress ADDRESS does not have to appear immediately**; the controller may use another LoadBalancer or update status slowly. If no controller watches the class, the Ingress remains in the API without an HTTP path to test.

If namespace RBAC restricts viewing EndpointSlices, ask the owner to check; **do not grant yourself `cluster-admin`** just because one command returned Forbidden.

### 10.9. Test from a machine with access to the ingress listener

First, determine the ingress endpoint address given by an administrator: this may be a **private IP**, **lab public IP**, or **load balancer hostname**. Do not substitute `ClusterIP` of `web-svc` for the ingress controller endpoint, since ClusterIP tests only the backend Service rather than Ingress host/path routing.

If an **HTTP listener IP** exists and you have access:

~~~bash
# Use the REAL IP of the lab ingress listener, not the illustrative address.
INGRESS_IP="192.0.2.25"

# Client connects by IP while setting the appropriate Host.
curl -i -H 'Host: portal.ingress-lab.test' "http://$INGRESS_IP/"
curl -i -H 'Host: portal.ingress-lab.test' "http://$INGRESS_IP/api"
curl -i -H 'Host: portal.ingress-lab.test' "http://$INGRESS_IP/api/"
curl -i -H 'Host: portal.ingress-lab.test' "http://$INGRESS_IP/api/items/"
curl -i -H 'Host: portal.ingress-lab.test' "http://$INGRESS_IP/apiary"
curl -i -H 'Host: reports.ingress-lab.test' "http://$INGRESS_IP/"
curl -i -H 'Host: reports.ingress-lab.test' "http://$INGRESS_IP/api"
~~~

`192.0.2.25` is a **documentation address**, **not a working lab IP**. Replace with your authorized real endpoint. On PowerShell, the above examples assume compatible shell variable syntax; if `curl` is an alias for another tool, invoke `curl.exe` or equivalent syntax to ensure headers are sent as intended.

Sample app output when the controller **does not auto-rewrite or redirect**:

~~~text
portal.ingress-lab.test /          → backend=web-root
portal.ingress-lab.test /api       → backend=web-exact-api
portal.ingress-lab.test /api/      → backend=api-prefix
portal.ingress-lab.test /api/items/→ backend=api-items
portal.ingress-lab.test /apiary    → backend=web-apiary
portal.ingress-lab.test /API       → backend=web-uppercase
reports.ingress-lab.test /        → backend=reports-root
reports.ingress-lab.test /api      → backend=reports-api
~~~

If `curl` returns HTTP 301/302 because the controller enforces a redirect policy, inspect `Location`, the listener, and TLS rules. **Do not blindly add `-L` while inspecting the exact response of a path**, as following redirects can change URL/Host and mask the step under investigation.

### 10.10. Using `--resolve` to avoid editing machine DNS

With a real ingress IP and HTTP:

~~~bash
# Use only an approved lab listener IP.
INGRESS_IP="192.0.2.25"
curl --resolve "portal.ingress-lab.test:80:$INGRESS_IP" \
  -i http://portal.ingress-lab.test/api

curl --resolve "reports.ingress-lab.test:80:$INGRESS_IP" \
  -i http://reports.ingress-lab.test/
~~~

`--resolve` forces `curl` to connect to the specified IP **for that hostname/port**, while the URL keeps the hostname so HTTP Host and, if using HTTPS, TLS SNI/hostname validation work properly. It is preferable to editing public DNS just for testing.

**Proxy warning:** if the client machine sets `HTTP_PROXY`/`HTTPS_PROXY`, requests may travel via the proxy instead of connecting directly as expected. Verify the network path, `NO_PROXY`, and organizational policy. Do not bypass mandatory proxies or punch holes in firewalls just to run a lab.

If the ingress endpoint is an **LB DNS hostname** rather than an IP, `curl --connect-to` can direct the connection point:

~~~bash
# Replace lb-lab.example.net with a real permitted listener hostname.
curl --connect-to portal.ingress-lab.test:80:lb-lab.example.net:80 \
  -i http://portal.ingress-lab.test/api
~~~

`--connect-to` changes where it connects, while the hostname in the URL remains `portal.ingress-lab.test`. Run only when the LB hostname is permitted from operations docs.

### 10.11. Testing a non-matching hostname

~~~bash
INGRESS_IP="192.0.2.25"
curl -i -H 'Host: unknown.ingress-lab.test' "http://$INGRESS_IP/api"
~~~

Because the lab defines no hostless rule or Ingress `defaultBackend`, this request **matches no lab rule**. The controller may return 404, serve its controller default backend, or serve another host on the same listener. Do not assert a fixed status code; what must be verified is that the request **is not misrouted to `api-svc` via the `portal.ingress-lab.test` rule**.

### 10.12. TLS test only when a valid certificate exists

If the platform team provides an **HTTPS listener** and a valid certificate for a permitted hostname, you can test:

~~~bash
# Use HTTPS with a hostname actually protected by the certificate.
# Replace HOST, IP, PATH according to your approved TLS lab environment.
curl --resolve "HOST:443:IP" -i "https://HOST/PATH"
~~~

This is **sample syntax**, not a command to run literally. Never use `-k`/`--insecure` as a default way to make a test pass. If the certificate does not cover `.test`, use an internal lab hostname issued a matching cert by the platform team, or **skip the HTTPS lab** and study the TLS model in Section 8 only.

### 10.13. How to study without Ingress creation permission?

**Read-only** variant:

~~~bash
kubectl config current-context
kubectl get ingressclasses
kubectl get ingress -A

# Pick only an Ingress you are permitted to view.
kubectl -n NAMESPACE get ingress INGRESS_NAME -o yaml
kubectl -n NAMESPACE describe ingress INGRESS_NAME
kubectl -n NAMESPACE get services
kubectl -n NAMESPACE get endpointslices
~~~

Record **host, path, pathType, Service port, class, status ADDRESS**. Compute the request matrix manually from the spec; do not send requests to internal/production endpoints unless permitted. **Reading Ingress YAML does not require reading TLS `Secret.data`.**

### 10.14. Scoped lab cleanup

~~~bash
kubectl config current-context
kubectl -n ingress-routing-lab get ingress,services,deployments

# Delete only the objects created in the lab file.
kubectl delete -f ingress-routing-lab.yaml

# Verify no lab resources remain.
kubectl -n ingress-routing-lab get ingress,services,deployments,pods
~~~

If the namespace belongs solely to you and you confirmed no other resources remain, you may consider deleting the namespace per runbook; **do not delete a shared namespace**. If the controller created a cloud load balancer for your Ingress/Service, confirm cloud resources are released per procedure to avoid lingering costs. Do not delete/restart shared controllers or IngressClasses to clean up a lab.

## 11. Layer-by-layer Ingress diagnostic runbook

When a client reports "Ingress isn't working," **do not immediately change `pathType`**. First determine whether the failure lies in DNS, listener, TLS, host/path match, Service endpoint, or application.

### 11.1. Decision tree

~~~mermaid
flowchart TD
    A["Client cannot access URL"] --> B{"Does DNS resolve hostname to right ingress endpoint?"}
    B -->|No| C["DNS, CNAME/A/AAAA, LB address, TTL"]
    B -->|Yes| D{"Is TCP/HTTPS listener reachable?"}
    D -->|No| E["LB health, firewall, SG, route, ingress controller"]
    D -->|Yes| F{"Are TLS handshake/certificate valid?"}
    F -->|No| G["SNI, SAN, TLS Secret, expiry, trust, clock"]
    F -->|Yes or HTTP| H{"Do Host and path match Ingress?"}
    H -->|No| I["Host header, wildcard, Exact/Prefix, class/default"]
    H -->|Yes| J{"Are Service name/port valid?"}
    J -->|No| K["Ingress backend service namespace/port"]
    J -->|Yes| L{"Does EndpointSlice have Ready backends?"}
    L -->|No| M["Service selector, Pod labels, readiness, targetPort"]
    L -->|Yes| N{"Does backend return expected status?"}
    N -->|No| O["App route, rewrite, policy, protocol, auth, logs"]
    N -->|Yes| P["Route works; monitor latency and SLO"]
~~~

### 11.2. Step 1 — Confirm context, namespace, class

~~~bash
kubectl config current-context
kubectl get ingressclasses
kubectl -n ingress-routing-lab get ingress route-lab -o wide
kubectl -n ingress-routing-lab describe ingress route-lab
~~~

Check:

- Does `spec.ingressClassName` point to a real IngressClass matching the approved **public/internal controller**?
- Is the controller allowed to watch this namespace?
- Does the Ingress show Events/conditions/error messages from the controller?
- Which address does `status.loadBalancer.ingress[]` report, and where does DNS currently point?
- Is the user testing the wrong cluster, environment, or host?

**`get ingress` succeeding does not prove the controller applied the rule.** If the class is unserved, resolve permissions/controller with the platform team; do not switch to a potentially public production class just to get access.

### 11.3. Step 2 — Inspect actual host/path rules

~~~bash
kubectl -n ingress-routing-lab get ingress route-lab -o yaml
kubectl -n ingress-routing-lab describe ingress route-lab
~~~

Verify accurately:

~~~text
spec.rules[].host
spec.rules[].http.paths[].path
spec.rules[].http.paths[].pathType
spec.rules[].http.paths[].backend.service.name
spec.rules[].http.paths[].backend.service.port.number/name
spec.defaultBackend
spec.tls[].hosts
spec.tls[].secretName
~~~

Capture the actual **Host header** and **path sent by the client**, not just the URL logged by a frontend. A reverse proxy in front of Ingress may rewrite Host or prefixes; some HTTP clients follow redirects so the final path differs from the initial path.

### 11.4. Step 3 — Inspect Service and EndpointSlice

~~~bash
kubectl -n ingress-routing-lab get services -o wide
kubectl -n ingress-routing-lab describe service api-svc
kubectl -n ingress-routing-lab get pods -l app=route-api -o wide
kubectl -n ingress-routing-lab get endpointslices \
  -l kubernetes.io/service-name=api-svc
~~~

If Ingress backend uses `service.port.number: 80`:

- Service must declare `port: 80`.
- `targetPort` must point to the application port, such as `8080` or port name `http`.
- Pod labels must match `Service.spec.selector`.
- Pods must be Ready under policy/EndpointSlice semantics to receive normal traffic.
- NetworkPolicy, CNI, and controller upstream connections must also allow traffic.

### 11.5. Step 4 — Prove whether the backend can serve on its own

A safe check in a lab cluster is **port-forwarding the Service**, because it does not depend on Ingress host/path:

~~~bash
# Run in a separate terminal, in the lab namespace, only for your Service.
kubectl -n ingress-routing-lab port-forward service/api-svc 18080:80
~~~

From a second terminal:

~~~bash
curl -i http://127.0.0.1:18080/api/
curl -i http://127.0.0.1:18080/api/items/
~~~

If port-forward works while Ingress fails, the backend/Service **likely works along the port-forward path**, so focus on Ingress listener, route, controller/NetworkPolicy. **Port-forward does not prove controller → backend networking over the real dataplane** because the tunnel takes a different path; this is purely a hypothesis-narrowing step.

If port-forward also fails, inspect Pod logs/Events, listener, Service selectors, port mappings, and the application.

**Never use port-forward as a long-term production access endpoint.** It is a privileged diagnostic tool tied to a user session.

### 11.6. Step 5 — Distinguish controller 404 from backend 404

HTTP 404 has at least two major causes:

1. **The controller found no matching host/path route** and returned fallback/default 404.
2. **The controller routed to the backend**, yet the application lacks that URL and returned 404.

How to distinguish:

- Send requests with a valid Host and an invalid Host; check whether status/headers/body differ.
- Check ingress controller logs/metrics if permitted: upstream Service/endpoint, route name, status, request ID.
- Check backend Pod logs: did the request arrive and what path did the app receive?
- Test the Service directly via `port-forward` with the same path and compare.
- Inspect rewrite/redirect annotations and controller version.

**Simply switching `Prefix` to `ImplementationSpecific` upon seeing 404 is wrong methodology**: the root cause may be an app route or class/hostname mismatch.

### 11.7. Step 6 — Distinguish 502, 503, and 504 errors

There is no single fixed status mapping across all controllers, though common patterns include:

| Status | Common possibilities | What must be proven |
| --- | --- | --- |
| **502 Bad Gateway** | Controller could not proxy a valid upstream response; connect error/reset/protocol | Backend listener, `targetPort`, HTTP/HTTPS upstream, NetworkPolicy, logs |
| **503 Service Unavailable** | No healthy endpoints, backend unavailable, or controller has not configured a valid route | Service selector, EndpointSlice, readiness, controller errors |
| **504 Gateway Timeout** | Slow upstream or proxy timeout per policy | Request duration, backend load, packet loss, app timeouts |
| **404 Not Found** | Unmatched route or nonexistent app route | Host/path match, default backend vs. app logs |
| **301/302/307/308** | Controller or app redirect | `Location`, redirect chain, HTTP→HTTPS, slash policy |
| **401/403** | Authn/authz from app, WAF, or ingress auth plugin | Access policy, identity, redacted logs, request ID |
| **429** | Rate limiting/quota from controller or app | Rate rule, request pattern, backend quota |

**Do not draw conclusions from HTTP codes alone**; determine **which component generated the response** via access logs, correlation IDs, and non-sensitive headers.

### 11.8. Step 7 — Diagnose wildcards, TLS, and HTTP Host

With a wildcard hostname:

~~~yaml
host: "*.team.example.test"
~~~

avoid confusing:

- `a.team.example.test` can match.
- `team.example.test` does not match.
- `a.b.team.example.test` does not match.
- Wildcard DNS records and wildcard TLS certificates are **separate configurations** from an Ingress wildcard rule.

If HTTP works while HTTPS fails, inspect SNI/SAN/certificate before touching `pathType`. If `curl -H Host https://IP/...` fails certificate checks, retry with the real hostname via `--resolve` when a valid certificate exists.

### 11.9. Step 8 — Diagnose path normalization and rewrites

An app fails only on certain paths:

~~~text
/api        → 200
/api/       → 404
/api/orders → 200
/API        → 404
~~~

Classify:

- `Exact /api` does not match `/api/`.
- `Prefix /api` may route to a different backend than Exact `/api`.
- `/API` differs from `/api` under standard rules.
- After routing, the backend may still return 404 for unsupported paths.
- Controller rewrites/redirects or URL normalization can alter results.

Record the host/path/status/body/backend matrix rather than capturing a single request and generalizing to all paths.

### 11.10. Step 9 — NetworkPolicy and blocked internal traffic

The ingress controller may run in a separate namespace from backend Pods. If the backend namespace enforces **NetworkPolicy ingress isolation**, a policy allowing traffic only from the same namespace can **block controller → backend connections**.

Evaluate:

- Pod selector/namespace selector of the NetworkPolicy.
- Ingress policy on backend Pods, egress policy on the controller if applied.
- Whether the CNI supports enforcement.
- Whether traffic flows via Pod IP or Service VIP, and NAT/enforcement ordering per CNI.
- Global/CNI-specific policies, service mesh/WAF if present.

Never remove all NetworkPolicies just to "fix 502." Craft minimal rules matching the actual identity/namespace/port once backed by evidence and approved.

## 12. Very common configuration mistakes

| Symptom | Likely mistake | Evidence to inspect |
| --- | --- | --- |
| Ingress YAML exists, receives no requests | Missing controller/unwatched class | `kubectl get ingressclasses`, describe Ingress, controller status |
| Empty `ADDRESS` | LB unprovisioned, controller does not update status | Events, controller, cloud LB status; do not judge from ADDRESS alone |
| DNS right, TCP times out | LB/listener/firewall/route | DNS A/CNAME, IP, SG/NACL, listener health |
| HTTP IP Host differs from rule Host | Missing `Host` header or wrong DNS | `curl -H 'Host: ...'`, request logs |
| HTTPS hostname fails | SNI/SAN/TLS Secret/expired cert | Certificate chain, host, secret metadata |
| `/api` hits different backend than `/api/` | `Exact /api` beats `Prefix /api` | Ingress `pathType` and precedence |
| `/apix` skips Prefix `/api` | Prefix matches by segment, not `startsWith` | Path-matching matrix |
| `/api/orders` reaches backend, returns 404 | App does not understand original path; needs explicit rewrite | Backend routes/logs, controller config |
| `ImplementationSpecific` differs between dev/prod | Two different controllers/versions | IngressClass and implementation docs |
| Ingress backend port 8080 while Service port 80 | Confusing Service port with containerPort | Service `spec.ports`, Ingress backend port |
| Wrong Service selector | No backend EndpointSlice | Pod labels, Service selector, EndpointSlice |
| Pod Running, endpoint not Ready | Readiness probe failing | Pod conditions, logs/Events |
| One controller returns 503, another 404 | Different dataplane/default backend/health state | Controller logs, health checks, route config |
| Two Ingresses duplicate host/path | Implementation-specific conflict/merge | Events/controller logs, ownership policy |
| Wildcard host misses apex | `*.team` does not match `team` | Host matrix, separate DNS/TLS |
| Encoded/double-slash URL behaves differently | Different decoding/normalization/rewrites | Integration/security tests on real controller |
| Redirects to HTTP or wrong Host | Proxy headers/`X-Forwarded-*`, app base URL | Redirect `Location`, TLS termination, trusted proxy config |
| Client receives 403 from WAF/auth | Security rule or app auth | Redacted logs, request ID, policy |
| Controller cannot reach backend | NetworkPolicy/CNI, upstream protocol, port | Controller-to-Pod flow, EndpointSlice, upstream logs |
| Ingress deleted yet cloud endpoint persists | Controller/cloud cleanup incomplete | LB inventory, resource owner, cloud billing |

### 12.1. Do not hardcode overly broad catch-all rules

~~~yaml
- path: /
  pathType: Prefix
~~~

is a catch-all within the matched host. If an app has multiple Services, this route is typically the final fallback under matching rules—not where every request is meant to go. **A `/` rule can accidentally expose new paths** of a backend if that backend lacks auth controls.

### 12.2. Do not write regex under `Prefix` out of NGINX habit

~~~yaml
# Do not assume this string is a regex in standard Ingress Prefix:
- path: /api/(.*)
  pathType: Prefix
~~~

With Ingress API `Prefix`, `(.*)` does not act as a portable regex wildcard. If a controller supports regex via `ImplementationSpecific`/annotations, consult exact controller docs, run security reviews, and add test cases.

### 12.3. Do not confuse trailing `/` with rewrite

`/api` and `/api/` are **distinct request paths** in Exact matching. A server may redirect directory `/api` to `/api/`, yet that redirect comes from **backend/controller behavior**, not a universal `pathType` rule. When testing, inspect `Location` instead of auto-following redirects.

### 12.4. Do not assume a wildcard Host certificate grants access

A wildcard TLS certificate proves only that the server holds a key/cert matching the hostname for TLS. It **does not authorize callers** and does not stop connected clients from reaching routes via valid hostnames. For sensitive admin/APIs, enforce authentication/authorization, NetworkPolicy/WAF, and dedicated identity controls.

## 13. Production design: hostnames, route ownership, TLS, and GitOps

### 13.1. Establish a domain-naming and ownership plan

Suppose an organization defines:

~~~text
www.example.com           → web-svc
api.example.com           → api-svc
admin.internal.example    → admin-svc (internal ingress only)
~~~

and adds paths under the same host:

~~~text
www.example.com/          → web-svc
www.example.com/api       → api-svc
www.example.com/healthz   → health-svc (Exact)
~~~

Clarify:

- Who is permitted to declare/change this host?
- Is the host public, private, or internal-only?
- Which controller/IngressClass should be used?
- Who owns the TLS certificate and DNS?
- Which backend namespaces are valid? Is cross-namespace Gateway API needed?
- Who checks for route conflicts and authorization changes when swapping Services?

**Ingress is part of the public attack surface** if its listener is public. A misconfigured route can expose an internal-only API even when the backend Service remains ClusterIP.

### 13.2. Specify `pathType` explicitly

In `networking.k8s.io/v1`, `pathType` is a critical field to define explicitly. Do not rely on chart/controller defaults or legacy schemas.

Recommendations:

| Requirement | Declaration | Why |
| --- | --- | --- |
| Only exact `/healthz` | `Exact /healthz` | Prevents unintended subpaths |
| Everything under `/api/...` | `Prefix /api` | Matches by segment, avoids `/apix` |
| Website root plus other paths | `Prefix /` | Catch-all fallback per host |
| Controller-specific regex only | `ImplementationSpecific` + tested config | Requires portability waiver and tests |
| Entire admin subtree | `Prefix /admin` + backend auth | Avoids leaving `/admin/users` uncovered |

Do not switch everything to `ImplementationSpecific` to "work around" differences without understanding them.

### 13.3. Controlled rollout workflow

1. Review host/path/service changes, especially paths transitioning from internal to public.
2. Validate Ingress schema, IngressClass existence, Service port/namespace, and backend readiness.
3. Check for route conflicts against other Ingresses on the same controller.
4. Verify DNS/TLS certificates and listeners before shifting traffic.
5. Use an approved environment/canary to test the host/path matrix.
6. Deploy via Helm/Kustomize/GitOps **from the source of truth** with peer review.
7. Monitor controller config sync, 404/5xx by host/path, TLS handshakes, and upstream health.
8. Prepare rollbacks for routes, DNS, and certificates if updated together.

Running `kubectl edit ingress` directly on a GitOps-managed resource may get reverted during reconciliation. Avoid repeated manual edits when automation owns the fields.

### 13.4. Safely removing a route

Deleting a path from an Ingress can:

- Cause requests to fall through to `Prefix /` on the host and hit a **different backend**.
- Cause requests to hit the controller's default backend.
- Break an OAuth/payment callback still relying on the old URL.
- Leave the backend Service, Deployment, and data intact.
- Experience controller sync delays or DNS TTL propagation lag during transitions.

Before removing a route, verify the current **fallback route**, active traffic metrics for that URL, API consumers, and deprecation notices.

### 13.5. Observability at every hop

| Layer | Recommended telemetry | Value |
| --- | --- | --- |
| DNS | Responses/TTL/lookup errors | Does hostname resolve to the right LB? |
| Listener/LB | TCP accepts, TLS errors, health | Are clients reaching the controller? |
| Controller | Matched host/path, route ID, status, upstream | Which rule is actually executing? |
| Service | EndpointSlice/backend readiness | Are serving endpoints present? |
| App Pod | Request ID, route, latency, error codes | Does the app handle the path properly? |
| Security | WAF/auth rejections, policy/ratelimit | Are there unauthorized hits or false blocks? |

Never log full `Authorization` headers, cookies, token query parameters, or sensitive request bodies. With HTTPS, TLS private keys must remain inside Secrets/secret managers, never exported in support bundles.

### 13.6. Availability and scale

The ingress controller/gateway can become a bottleneck if:

- Traffic grows via HPA while controller replicas/CPU/connection capacity stay flat.
- A LoadBalancer listener/zone fails.
- Backend readiness fluctuates after a RollingUpdate, causing endpoint churn.
- Certificate renewal fails or DNS points to an old LB.
- Misconfigured rate limiting/WAF triggers 429/403 across multiple hosts.

Thus backend Deployment autoscaling **does not automatically mean** ingress capacity scales too. Monitor controller, LB, Service, and application as distinct layers.

## 14. Case study: `/api` works, yet `/api/orders` hits the wrong backend

### 14.1. Situation

A team operates host `shop.example.com`:

~~~text
/                  → web-svc
/api               → api-svc
/api/admin         → admin-svc
~~~

An engineer sets both `/api` and `/api/admin` to `pathType: Exact`, thinking "Exact is more precise and safer."

Symptoms:

~~~text
GET /api             → 200 from api-svc
GET /api/orders      → 200 or 404 from web-svc (due to / fallback)
GET /api/admin       → from admin-svc
GET /api/admin/users → from web-svc or wrong API
~~~

### 14.2. Root cause

`Exact /api` **does not match** `/api/orders`. `Exact /api/admin` **does not match** `/api/admin/users`. Because the Ingress also defines `Prefix /`, all remaining paths fall through to `web-svc`. Here the issue is not the scheduler or Pod IPs; it is path-matching semantics.

### 14.3. Controlled fix

If the intent is for **all paths under API** to go to `api-svc` and the admin subtree to `admin-svc`:

~~~yaml
rules:
  - host: shop.example.com
    http:
      paths:
        - path: /api/admin
          pathType: Prefix
          backend:
            service:
              name: admin-svc
              port:
                number: 80
        - path: /api
          pathType: Prefix
          backend:
            service:
              name: api-svc
              port:
                number: 80
        - path: /
          pathType: Prefix
          backend:
            service:
              name: web-svc
              port:
                number: 80
~~~

**Expected:**

- `/api/orders` → `api-svc`.
- `/api/admin/users` → `admin-svc` due to the longer prefix.
- `/apiary` → `web-svc`, not mistakenly caught by `/api`.
- `/api/administrator` → `api-svc`, because `administrator` is not segment `admin`.

**Admin permissions must still be enforced in the backend.** Even when routing isolates the admin subtree to a separate Service, clients can craft unexpected URLs; never use routing as authentication.

### 14.4. Do not overlook rewrites and app routes

After fixing the Ingress, if `api-svc` only understands `/orders` instead of `/api/orders`, the backend will still return 404. Investigation has two independent layers:

1. **Did Ingress select the right Service?** Use access logs and the host/path matrix.
2. **Does the backend understand the forwarded path?** Use app logs and direct Service tests.

If rewriting is needed, use a supported controller feature, test URL encoding/redirects/cookies/OAuth, and consider updating app routes for consistency.

### 14.5. Definition of done

A safe route change does not stop at `kubectl apply` succeeding:

- IngressClass/controller picked up the config.
- DNS/TLS are valid for the hostname.
- The path matrix hits expected backends, covering slashes/case/subtrees.
- Services have Ready endpoints and app routes return right responses.
- Auth/WAF/NetworkPolicies remain intact.
- 4xx/5xx rates, latency, and request volume show no abnormal spikes after rollout.

## 15. Misconceptions to correct

**"Ingress YAML automatically makes a website public."** False. You need a controller, LB/DNS listener, route, and specific permissions/policies.

**"Kubernetes includes a default Ingress controller on every cluster."** False. There is no guarantee a controller is installed.

**"`IngressClass` is like a namespace."** False. IngressClass is cluster-scoped; Ingress is namespaced.

**"Ingress backend port is the Pod containerPort."** False. It references the Service port name/number.

**"Host accepts `https://` or `/api`."** False. Host represents a DNS name only; path goes in a separate field.

**"`Prefix /api` matches `/apiary`."** False under standard Ingress Prefix: segments do not match.

**"`Exact /api` also matches `/api/`."** False. The trailing slash makes it a different path.

**"`ImplementationSpecific` always supports regex."** False. It depends on the controller.

**"The first rule in YAML always wins over later rules."** False. Standard precedence favors the longest matching path, then Exact over Prefix on ties.

**"Wildcard `*.example.com` also matches `example.com`."** False. The wildcard represents one label on the left.

**"Having a DNS record means Ingress works."** False. Listener/TLS/Host/path/backend can still fail.

**"You need a LoadBalancer Service for every Ingress path."** False. A single Ingress controller can fan out to many ClusterIP Services by host/path.

**"Adding `tls` makes every controller redirect HTTP to HTTPS."** False. Redirects depend on implementation/config.

**"Client HTTPS means the controller→Pod hop automatically uses TLS."** False. Upstream TLS requires separate configuration for end-to-end encryption.

**"Ingress `/api` automatically rewrites to `/`."** False. Routing does not rewrite URLs by default.

**"Ingress routing to a Ready backend means business logic is healthy."** False. The app can still return 401/404/500 or lack that route.

**"Path routing alone protects admin APIs."** False. You must enforce authentication, authorization, and test path normalization.

**"Just switch from Exact to ImplementationSpecific if you get 404."** False. The issue could be DNS, controller, Service, or app routes.

## 16. Self-check exercises and answer hints

### Exercise 1 — Identify the Ingress layer

You create `kind: Ingress` successfully, but the cluster has no Ingress controller. Can you say the website is exposed?

**Answer hint:** No. The API stores the object, yet you still need a controller/IngressClass, valid listener/LB, DNS, and firewall to accept requests. Before editing paths, check `kubectl get ingressclasses` and controller status.

### Exercise 2 — Host vs. path

Client sends:

~~~http
GET /api/orders?limit=5 HTTP/1.1
Host: shop.example.test
~~~

In Ingress, what should `host` be set to and what should `path` contain?

**Answer hint:** `host` is `shop.example.test`; `path` is `/api` or `/api/orders` depending on routing intent. Do not put `?limit=5` into path matching; query strings are outside standard rules.

### Exercise 3 — Exact and trailing slash

Rule `Exact /api`. Do `/api/` and `/api?x=1` match?

**Answer hint:** `/api/` **does not** match, whereas `/api?x=1` **does** match because the path is still `/api`.

### Exercise 4 — Segment-based Prefix

Rule `Prefix /api`. Out of `/api`, `/api/`, `/api/items`, `/apiary`, `/apis`, and `/API`, which paths match?

**Answer hint:** `/api`, `/api/`, `/api/items` match; `/apiary`, `/apis`, and `/API` do not match.

### Exercise 5 — Longest path

Ingress under one host:

~~~yaml
paths:
  - path: /
    pathType: Prefix
    backend:
      service: {name: web-svc, port: {number: 80}}
  - path: /api
    pathType: Prefix
    backend:
      service: {name: api-svc, port: {number: 80}}
  - path: /api/admin
    pathType: Prefix
    backend:
      service: {name: admin-svc, port: {number: 80}}
~~~

Which Service does `/api/admin/users` select?

**Answer hint:** `admin-svc`, because `Prefix /api/admin` is the longest matching path. `/api/administrator` does not follow prefix `/api/admin` due to segment mismatch, so it goes to `api-svc`.

### Exercise 6 — Exact beats Prefix on equal length

The same host has `Exact /api` → `exact-svc` and `Prefix /api` → `api-svc`. Which Services do `/api` and `/api/orders` select?

**Answer hint:** `/api` → `exact-svc`; `/api/orders` → `api-svc`.

### Exercise 7 — YAML order

An engineer moves `Prefix /` to the top of `paths[]` and assumes all requests go to web because "first match wins." Is that right?

**Answer hint:** No. Ingress API prioritizes the longest matching path, then Exact before Prefix on equal length; do not treat YAML order as a universal precedence rule.

### Exercise 8 — Wildcard hostname

With `host: "*.team.example.test"`, how do `a.team.example.test`, `team.example.test`, and `a.b.team.example.test` match?

**Answer hint:** Only `a.team.example.test` matches. The wildcard represents one label on the left, not the apex or two label levels.

### Exercise 9 — Hostless rule

An Ingress has HTTP rule `Prefix /` with no `host`. Should it be used in a shared cluster to "route only my app"?

**Answer hint:** Be careful: a hostless rule does not restrict by Host. It can match requests for multiple names/addresses depending on controller and rules on the same listener. Use explicit hostnames and clear ownership when isolating websites.

### Exercise 10 — Container port vs. Service port

Pod listens on `8080`; Service defines `port: 80, targetPort: 8080`. Should the Ingress backend specify `number: 80` or `8080`?

**Answer hint:** `number: 80`, because the Ingress backend references the Service port; the Service then forwards to `targetPort` 8080.

### Exercise 11 — Cross-namespace

An Ingress in `namespace=frontend` wants to use Service `orders-api` in `namespace=backend`. Can you set `backend.service.namespace: backend` in Ingress v1?

**Answer hint:** Not under standard Ingress API. Backend Services normally must be in the same namespace as the Ingress. Evaluate Gateway API with `HTTPRoute`/`ReferenceGrant` and allowance policies, or redesign scope.

### Exercise 12 — Rewrite

Ingress `Prefix /api` forwards to `api-svc`. The app only handles `GET /orders`, while clients call `GET /api/orders` and receive HTTP 404. Is this definitely a Service selector bug?

**Answer hint:** No. Ingress does not strip `/api` automatically; requests may reach the right backend while the app lacks a `/api/orders` route. Update app routes or configure a controller-supported rewrite rather than guessing with `pathType`.

### Exercise 13 — Diagnosing 404

You receive 404 from `https://shop.example.test/api/orders`. What are the two possible sources of 404 and how do you tell them apart?

**Answer hint:** Controller default 404 from host/path mismatch, or backend app returning 404. Check controller upstream/access logs, app logs, direct Service test, non-sensitive headers/body, and the host/path matrix.

### Exercise 14 — TLS SNI

`curl -H 'Host: shop.example.test' https://IP/api` reports certificate hostname mismatch. Can you conclude the Ingress path is wrong?

**Answer hint:** No. Because the URL hostname is an IP, SNI/certificate selection/verification may not match the Host header. Use `--resolve shop.example.test:443:IP` with a valid cert rather than disabling TLS validation by default.

### Exercise 15 — DNS and controller

DNS points to the IP of **Ingress controller A**, yet the Ingress specifies the `ingressClassName` of **controller B**. Why does routing fail even though `kubectl apply` succeeded?

**Answer hint:** Clients hit controller A's entry point while the rule belongs to B. Check class, listener, ADDRESS, DNS, and cloud LB; fix the authoritative DNS/class owner via the change process.

### Exercise 16 — ImplementationSpecific

Staging uses controller X and production uses controller Y. Rule `ImplementationSpecific /api/(.*)` behaves differently. How should this be handled?

**Answer hint:** This is controller-specific semantics. If sufficient, switch to portable `Exact`/`Prefix`; if regex/rewrite is needed, use documented controller features, pin versions, and maintain dedicated integration tests.

### Exercise 17 — No endpoints

Ingress and Service have the right name/port, yet `EndpointSlice` is empty. What do you inspect first?

**Answer hint:** Service selector, Pod labels, Pod readiness/conditions, port mapping, and controller endpoint sync. Do not start by changing DNS if requests already reach the controller.

### Exercise 18 — Unprotected admin route

A team defines only `Exact /admin` → `admin-svc`, with `Prefix /` → `web-svc`. Where does `/admin/users` go and is it safe?

**Answer hint:** `/admin/users` does not match Exact `/admin` and can route to `web-svc` via root Prefix. To send the whole admin subtree to the admin backend, use `Prefix /admin`; always enforce authorization in the backend.

### Exercise 19 — Two Ingresses with identical host/path

Two namespaces create two Ingresses with the same `host=shop.example.test`, `path=/api` on the same controller. Can you assume whichever Ingress was created first wins?

**Answer hint:** No. Cross-resource conflict/merging follows controller policy, with no portable "first applied" rule. Establish host owners, admission validation, and inspect controller Events/logs.

### Exercise 20 — HTTP→HTTPS redirect

An Ingress manifest includes `spec.tls`. Can you be sure calling HTTP on port 80 will always return 301 to HTTPS?

**Answer hint:** No. Redirects are not uniformly mandated across all controllers by the Ingress API. Check controller configuration/annotations/policies and actual responses.

### Exercise 21 — Rate limiting

Ingress returns HTTP 429 after deployment while the backend Service remains Ready. What should you verify?

**Answer hint:** Whether 429 comes from controller/WAF/rate limiter or the application, thresholds by host/path/IP, recent changes, and request volume. Do not assume the Service is broken just because the code is not 2xx.

### Exercise 22 — Testing HTTP without public DNS

You have an approved ingress listener IP, but `portal.ingress-lab.test` has no DNS. Do you need to create a public DNS record just for the lab?

**Answer hint:** No. You can use `curl -H 'Host: portal.ingress-lab.test' http://IP/api` or `curl --resolve portal.ingress-lab.test:80:IP http://portal.ingress-lab.test/api` if the IP/listener is permitted. For HTTPS, prefer `--resolve` and a valid certificate.

### Exercise 23 — Why Service 200 but Ingress 503?

`port-forward service/api-svc` returns 200, yet calling the ingress returns 503. Can you conclude Pod-to-Pod networking is definitely healthy?

**Answer hint:** No. Port-forward takes a different path from controller→backend traffic. Inspect controller upstream endpoints, Service health, policy/CNI, upstream route/TLS, controller logs, and listener.

### Exercise 24 — Gateway API alternative

A platform team wants one team managing Gateway listeners and other teams managing HTTP routes in separate namespaces with cross-namespace constraints. Is Ingress v1 always the clearest model?

**Answer hint:** Not necessarily. Gateway API with `Gateway`, `HTTPRoute`, `AllowedRoutes`/`ReferenceGrant` when supported by the controller can model authorization/attachment better. However, schemas and precedence differ and require dedicated learning and testing.

## 17. Ingress operations checklist and summary

### 17.1. Pre-route checklist

- [ ] Verified cluster/context and namespace containing Ingress, Service, Deployment.
- [ ] Identified which controller and real `IngressClass` will receive the route, public or internal.
- [ ] Obtained hostname approval and ownership; no overlapping host/path with other teams.
- [ ] Host is DNS-only; path starts with `/`; query/method are not confused with path.
- [ ] Chose `pathType: Exact` or `Prefix` per actual semantics, not assuming regex.
- [ ] Built request path test table including `/api`, `/api/`, `/api/x`, `/apix`, `/API`, and fallback route.
- [ ] Sensitive subtrees have backend authentication/authorization and encoded-path testing.
- [ ] Backend Service is in the same namespace and uses the right `Service.spec.ports`.
- [ ] Service selector/EndpointSlice/Pod readiness verified before exposing.
- [ ] Not using a public class for workloads allowed only on private networks.

### 17.2. DNS and TLS checklist

- [ ] DNS points to the designated endpoint/Ingress controller class.
- [ ] Listener/LB, firewall/SG, and routes permit proper sources and ports 80/443.
- [ ] Valid certificate for hostname and Secret in right namespace, with renewal workflow.
- [ ] Distinguished SNI from HTTP Host; HTTPS tested with proper hostname.
- [ ] Checked whether controller redirects HTTP→HTTPS and where the redirect chain leads.
- [ ] Evaluated whether controller→Pod needs internal TLS/mTLS.
- [ ] No TLS private keys/`Secret.data` placed in Git, logs, or support bundles.

### 17.3. Failure investigation checklist

- [ ] Start with exact URL, HTTP method, Host header, path, timestamp, request ID.
- [ ] Separate DNS, listener, TLS, Host/path, Service endpoint, and application response.
- [ ] Inspect IngressClass/Ingress describe/Events before modifying paths.
- [ ] Distinguish controller default 404 from backend application 404.
- [ ] Distinguish 502/503/504 from 401/403/429 by response origin.
- [ ] Compare Ingress `port` against Service `port`, then Service `targetPort` and Pod listener.
- [ ] Inspect EndpointSlice and Pod readiness, not merely Service ClusterIP existence.
- [ ] Compare direct Service tests with Ingress, knowing the limits of `port-forward`.
- [ ] If paths involve rewrites/redirects, inspect controller extensions and app base path.
- [ ] Never disable TLS validation, drop NetworkPolicies, or restart production controllers casually.

### 17.4. Post-rollout checklist

- [ ] Route synced by controller with listener on the right public/private network.
- [ ] Hostname + Exact/Prefix + trailing slash + casing matrix passed.
- [ ] No route conflicts across separate Ingresses.
- [ ] 4xx/5xx, p95/p99, redirect rate, and TLS errors within thresholds.
- [ ] Backend Deployment/Service Ready/Available and resilient to autoscaling/rollouts.
- [ ] DNS, LB, certificates, and Ingress resources all have owners/rollbacks.
- [ ] Lab cleaned up by exact resource names; verified no unwanted cloud LBs remain.

### 17.5. Final quick-reference table

| Concept | Key takeaway |
| --- | --- |
| **Ingress resource** | Declares HTTP(S) routes; does not run a proxy itself |
| **Ingress controller** | Enforces rules on listener/dataplane; behavior varies by implementation |
| **IngressClass** | Selects controller class; never mix public/internal |
| **Host** | Distinguish exact hostname, single-label wildcard, hostless rule |
| **`Exact`** | Exact path match; `/api` differs from `/api/` |
| **`Prefix`** | Matches by `/` segment; does not match `/apiary` |
| **`ImplementationSpecific`** | Controller-dependent; no portability guarantee |
| **Route precedence** | Longer path wins; on equal length, Exact beats Prefix |
| **Service backend port** | Service `port/name`, not containerPort |
| **TLS** | SNI/cert happens before HTTP routing; downstream/upstream TLS configured separately |
| **Rewrite** | Does not happen automatically with Prefix; controller-dependent |
| **Troubleshooting** | DNS → LB/listener → TLS → Host/path → Service/EndpointSlice → Pod/app |

**Conclusion:** Ingress routing by hostname and path lets multiple HTTP(S) services share one entry point without hardcoding Pod IPs. The core rule is understanding that **`Exact` matches only the exact path**, **`Prefix` matches by path segments**, and **`ImplementationSpecific` cannot be guessed without knowing the controller**. When multiple paths match, the **longest path** wins, followed by **Exact over Prefix** on ties. Routing **does not automatically rewrite URLs**, TLS termination **does not automatically encrypt upstream hops**, and an Ingress YAML **does not create a controller or DNS**.

When operating Kubernetes by desired state, verify the entire chain **DNS/hostname → ingress listener/controller → TLS/Host/path → Service/EndpointSlice → Pod/application**, together with scheduling, networking, RBAC, Secrets, readiness, autoscaling, and safe rollout workflows. That way, any configuration can be explained, tested, observed, and troubleshot based on evidence rather than guessing route edits.
