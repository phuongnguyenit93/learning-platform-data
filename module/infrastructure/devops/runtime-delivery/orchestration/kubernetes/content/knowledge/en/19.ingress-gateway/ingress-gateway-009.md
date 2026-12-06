# Linking Routes, Listeners, Backends, and Cross-Namespace Reference Permissions

In a multi-product Kubernetes cluster, the infrastructure team typically owns public IP addresses, load balancers, TLS certificates, and edge access policies. Application teams own Deployments, Services, and their product's HTTP paths. If every team edited a single shared Ingress or Gateway, changing one hostname could accidentally hijack another team's traffic. And if every team could freely reference Services or Secrets in any namespace, permission boundaries would become meaningless.

**Gateway API** addresses this by separating roles: **GatewayClass** selects the implementation, **Gateway** describes the entry point and **listeners**, **HTTPRoute** defines request-matching rules and **backendRefs**, while **cross-namespace** linking permissions must be granted intentionally. The easiest mistake to make is confusing two mechanisms:

- **`Gateway.spec.listeners[].allowedRoutes`:** Gateway/listener permits **which namespaces may attach Routes to the listener**.
- **`ReferenceGrant`:** the **target** namespace permits a resource in another namespace to **reference a resource inside the target namespace** (for instance, an HTTPRoute referencing a backend Service, or a Gateway referencing a TLS Secret).

Allowing a Route to attach to a Gateway **does not automatically allow** that Route to reference a Service in a third namespace. Conversely, having a ReferenceGrant for a Service **does not allow** an HTTPRoute to attach to arbitrary listeners.

This lesson belongs to the **Ingress and Gateway** chapter in the Kubernetes module covering Pod, Deployment, Service, networking, storage, scheduling, RBAC, and autoscaling orchestration. The focus is deploying, updating, monitoring, and troubleshooting workloads under the **desired state** principle, with clear permission boundaries between platform and application teams.

**Learning objectives:**

- Distinguish GatewayClass, Gateway, listener, HTTPRoute, `parentRefs`, rules, `backendRefs`, and ReferenceGrant.
- Trace the flow **client → listener → HTTPRoute match/filter → backend Service → EndpointSlice → Pod**.
- Predict when an HTTPRoute is permitted to attach to a Gateway, including when Gateway and Route live in **two different namespaces**.
- Configure `allowedRoutes.namespaces.from: Same/All/Selector`, `allowedRoutes.kinds`, `parentRefs.namespace`, and `sectionName`.
- Understand `HTTPRoute.hostnames`, listener hostname, path/method/header matches, backend ports, and route status.
- Grant cross-namespace backend permissions using `ReferenceGrant` in the right namespace; understand its limits, ownership, and the risks of overly broad grants.
- Distinguish cross-namespace HTTPRoute→Gateway, HTTPRoute→Service, and Gateway→TLS Secret references.
- Practice across three independent namespaces, verifying permitted attachment, rejected then granted backend references, and a route in an unauthorized namespace.
- Diagnose `Accepted=False`, `ResolvedRefs=False`, `Programmed=False`, `NoMatchingListenerHostname`, `RefNotPermitted`, and 404/500/503 errors per implementation.

> **Prerequisite:** Gateway API **does not spin up a dataplane merely because YAML is valid**. The cluster must have matching Gateway API CRDs installed and a Gateway controller supporting the GatewayClass/Route kinds/filters you use. An API resource existing without an active controller produces no listener or live data plane to handle traffic.

## 1. Resource model: from GatewayClass to backend Pods

~~~mermaid
flowchart TD
    GC["GatewayClass: selects controller implementation"] --> GW["Gateway: edge entry point"]
    GW --> L["Listener: HTTP :8080, hostname, allowedRoutes"]
    L --> HR["HTTPRoute: parentRefs, host/path matches, filters"]
    HR --> BR["backendRefs: Service + Service port"]
    BR --> SVC["Backend Service"]
    SVC --> EPS["EndpointSlice: Ready Pod IP + targetPort"]
    EPS --> P1["Pod A"]
    EPS --> P2["Pod B"]
    AR["allowedRoutes on listener"] -.->|"Permits/denies Route attachment"| HR
    GR["ReferenceGrant in backend namespace"] -.->|"Permits cross-namespace backendRef"| BR
~~~

| Resource | Typical owner | Function | Namespaced? |
| --- | --- | --- | --- |
| **GatewayClass** | Platform/cluster admin | Binds to a specific controller via `spec.controllerName` | Cluster-scoped |
| **Gateway** | Platform/network team | Requests listener infrastructure, addresses, TLS, route attachment policies | Namespaced |
| **Listener** | Defined inside `Gateway.spec.listeners[]` | Port, protocol, hostname, TLS, scope of accepted Routes | Not a separate object |
| **HTTPRoute** | Application team | Host/path/header/method matches, filters, `backendRefs` | Namespaced |
| **Service** | Application/data team | Logical port and backend selection to Pods | Namespaced |
| **EndpointSlice** | Controller or endpoint management system | Endpoint addresses, ports, and readiness | Namespaced |
| **ReferenceGrant** | **Target** namespace owner | Permits cross-namespace object references by source kind/namespace and target | Namespaced |

### 1.1. GatewayClass is not a Gateway

`GatewayClass.spec.controllerName` identifies the implementation responsible for Gateways of that class. For example, a class may be managed by a cloud load balancer controller, an Envoy-based Gateway, an Istio Gateway controller, or another implementation. The `controllerName` value depends on the **installed product**; never invent a `controllerName` expecting the cluster to provision it.

`Gateway` requires at least one listener. The controller creates or configures an actual dataplane depending on `GatewayClass`, namespace policies, network addresses, and infrastructure resources. `Gateway.status.addresses` may be empty while provisioning, show a private address, external IP, or hostname depending on the deployment mode.

### 1.2. HTTPRoute expresses application intent

An HTTPRoute typically contains:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-route
spec:
  parentRefs:
    - name: edge
      namespace: infrastructure
      sectionName: web-http
  hostnames:
    - web.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 8080
~~~

This is a structural example, not a lab to apply verbatim since the Gateway/Service and real namespaces do not exist yet. Meaning:

- `parentRefs` requests attaching the route to Gateway `infrastructure/edge`, listener named `web-http`.
- `hostnames` constrains HTTP Host/authority so the route matches the listener.
- `rules.matches.path` matches the desired URL path.
- `backendRefs.name: web` **omits namespace**, so by default it references Service `web` in the **same namespace as the HTTPRoute**.
- `backendRefs.port: 8080` is **`Service.spec.ports[].port`**, not Pod `containerPort` or `Service.targetPort`.

### 1.3. ReferenceGrant does not forward packets

ReferenceGrant is a **control-plane authorization object for cross-namespace references** in Gateway API. It does not proxy traffic, open networks/firewalls, grant RBAC `get secret`, make Pods Ready, or fix Service selectors. The data plane still requires working Service/EndpointSlice/CNI/DNS, network policies, and healthy applications.

## 2. Request flow and two permission boundaries

Picture three namespaces:

~~~text
Namespace gw-edge-lab        (platform)
  Gateway edge
    Listener http-app :8080, hostname *.example.test
    allowedRoutes: namespaces with label gateway-access=approved
         |
         | (1) Route ATTACHMENT permitted by listener
         v
Namespace gw-app-lab         (application)
  HTTPRoute web-route
    parentRef gw-edge-lab/edge sectionName=http-app
    host web.example.test / path /
    backendRef Service web:8080 (same namespace)
         |
         v
  Service web:8080 -> PodIP:80

Namespace gw-data-lab        (service owner)
  Service data-svc:8080
  ReferenceGrant:
    from HTTPRoute in gw-app-lab
    to exact Service data-svc in gw-data-lab
         ^
         | (2) Backend REFERENCE permitted by target namespace
         |
  HTTPRoute data-route in gw-app-lab
    backendRef gw-data-lab/data-svc:8080
~~~

Two independent boundaries:

**Boundary 1 — Which Gateway can a Route attach to?**  
The Gateway/listener owns `allowedRoutes`. If the app namespace is not accepted by the listener, the HTTPRoute is not bound to that listener even if `parentRef` names it accurately and the Route exists in the API.

**Boundary 2 — Can a Route direct traffic to a backend in another namespace?**  
The backend namespace owner must create a `ReferenceGrant` for references from that specific source kind/namespace. Without a grant, the controller must treat that cross-namespace reference as invalid per Gateway API, even when the backend Service exists and Pods are Ready.

Before declaring a route working, verify **permissions**, **hostname/match**, **backend resolution**, **dataplane programmed**, and **network reachability**.

## 3. Gateway listeners: port, protocol, hostname, and allowedRoutes

A Gateway can declare multiple listeners, each with a unique name and constraints.

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge
  namespace: gw-edge-lab
spec:
  gatewayClassName: REPLACE_WITH_INSTALLED_GATEWAYCLASS
  listeners:
    - name: http-app
      protocol: HTTP
      port: 8080
      hostname: "*.example.test"
      allowedRoutes:
        kinds:
          - kind: HTTPRoute
        namespaces:
          from: Selector
          selector:
            matchLabels:
              gateway-access: approved
~~~

**Note:** `REPLACE_WITH_INSTALLED_GATEWAYCLASS` is a mandatory placeholder to swap for a GatewayClass **supported by an active controller**; never apply literally to an unverified cluster. Listener port 8080 is chosen so the lab easily distinguishes it from backend ports; implementations may provision separate Services/LBs or enforce their own port constraints.

### 3.1. Listener name and `sectionName`

`listeners[].name: http-app` serves as the target of `HTTPRoute.spec.parentRefs[].sectionName`. Setting `sectionName: http-app` in `parentRef` requests attachment only to that named listener instead of accidentally binding to all compatible listeners on the Gateway.

If a Gateway defines listeners `web-http`, `web-https`, and `internal-only`, a Route omitting `sectionName` could be evaluated against multiple listeners depending on protocol, hostname, and `allowedRoutes`. **Good ownership practice:** app Routes should specify `sectionName` whenever platforms split listeners by environment/team/policy.

`ParentRef` also supports specifying `port` per API; here we use `sectionName` because it cleanly identifies a stable listener. Renaming a listener on a Gateway without updating dependent Routes can break attachment.

### 3.2. Listener `hostname` vs. HTTPRoute `hostnames`

Listener:

~~~yaml
hostname: "*.example.test"
~~~

HTTPRoute:

~~~yaml
hostnames:
  - web.example.test
~~~

Both sides must have a **valid hostname intersection**. A Route matching `web.example.test` intersects listener `*.example.test`; a Route for `web.other.test` does not match that listener even if the namespace is allowed. Wildcards and hostname matching follow explicit Gateway API semantics; never assume `*.example.test` also matches apex `example.test` or multiple subdomain levels outside standard rules.

If a Route omits `hostnames`, it can match within the listener's hostname scope. That **does not** let it bypass listener hostnames or Gateway ownership policies.

### 3.3. HTTP vs. HTTPS vs. TLS passthrough listeners

| Listener | Characteristics | Typical matching Route |
| --- | --- | --- |
| `protocol: HTTP` | Cleartext HTTP; matches Host/path/method/headers at L7 | `HTTPRoute` |
| `protocol: HTTPS`, TLS terminate | Gateway terminates TLS, reads HTTP, selects route; needs matching cert | `HTTPRoute` via HTTPS listener |
| `protocol: TLS`, passthrough | Gateway handles TLS by SNI/connection without decrypting HTTP payload | `TLSRoute` if supported by implementation |
| `protocol: TCP` or `UDP` | L4 routing, no HTTP path matching | `TCPRoute`/`UDPRoute` per support |

Never cite `HTTPRoute` path rules as enforcing HTTP controls inside **TLS passthrough**. When the gateway does not decrypt HTTPS, it cannot read URL paths or headers to act like an HTTP reverse proxy.

### 3.4. `allowedRoutes.kinds` restricts Route kinds

A listener can restrict permitted kinds:

~~~yaml
allowedRoutes:
  kinds:
    - kind: HTTPRoute
~~~

This does not mean every implementation supports every kind. The controller must support the kind matching the protocol/listener. `Gateway.status.listeners[].supportedKinds` and route conditions confirm actual support.

## 4. allowedRoutes: Same, All, Selector, and who grants permission

Key field for multi-tenancy:

~~~yaml
listeners:
  - name: http-app
    protocol: HTTP
    port: 8080
    allowedRoutes:
      namespaces:
        from: Same
~~~

| `allowedRoutes.namespaces.from` | Where Routes can attach from | Scenario | Risk |
| --- | --- | --- | --- |
| **Same** | Only Routes in the same namespace as the Gateway | Dedicated per-app Gateway | Unsuitable for a centralized Gateway with Routes in other namespaces |
| **All** | Routes from every namespace if other checks pass | Small/centrally governed clusters | Broadens hostname/path claiming surface, prone to conflicts |
| **Selector** | Routes from namespaces whose labels match selector | Platform provides shared Gateway to approved namespaces | Must protect who can add/edit namespace labels |

If `namespaces` policy is omitted, the normal Gateway API default for listeners is **Same**. Thus an HTTPRoute in an app namespace pointing to an infra-namespace Gateway **is not accepted automatically**, even when the Gateway/`parentRef` names match.

### 4.1. Selector matches labels on the **Namespace**, not on the Route

Example:

~~~yaml
allowedRoutes:
  namespaces:
    from: Selector
    selector:
      matchLabels:
        gateway-access: approved
~~~

For Routes in namespace `gw-app-lab` to be considered, the **Namespace object** itself must carry the label:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gw-app-lab
  labels:
    gateway-access: approved
~~~

Adding that label to `HTTPRoute.metadata.labels` **is not equivalent**. Users authorized to create Routes in a namespace do not necessarily have permission to label the Namespace; permission to edit namespace labels must be locked down via platform RBAC/admission because labels can unlock shared Gateway access.

### 4.2. The Gateway owner permits the Route, not vice versa

An HTTPRoute can write a `parentRef` to `gw-edge-lab/edge`, yet the listener accepts the Route only when:

1. `ParentRef` matches the right Gateway, namespace, and listener `sectionName` or matching constraints.
2. `allowedRoutes.namespaces` permits the Route's namespace.
3. `allowedRoutes.kinds` permits `HTTPRoute`.
4. Protocol/listener and Route `hostnames` are compatible.
5. The controller reconciled it and the listener can program traffic.

None of these requires a `ReferenceGrant` solely for a cross-namespace HTTPRoute to attach to a Gateway: **Gateway API designed `allowedRoutes` as the dedicated control for Route→Gateway attachment**.

### 4.3. `All` does not grant Routes blanket rights to read Services/Secrets

If a listener opens `allowedRoutes.namespaces.from: All`, an HTTPRoute from any namespace can attempt attachment, yet:

- It must still match listener hostname/protocol/kind.
- Cross-namespace backend references still require a `ReferenceGrant` in the backend namespace.
- Users still need RBAC to create/edit HTTPRoutes and Services in their own namespace.
- Hostname/path conflicts are resolved via precedence/conditions; **never treat `All` as safe by default for multi-tenant ingress**.

## 5. parentRefs: attaching a Route to the right Gateway and listener

`parentRefs` belongs on the Route, listing one or more parents it seeks to attach to. Example:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web
  namespace: gw-app-lab
spec:
  parentRefs:
    - group: gateway.networking.k8s.io
      kind: Gateway
      name: edge
      namespace: gw-edge-lab
      sectionName: http-app
  hostnames:
    - web.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 8080
~~~

### 5.1. Omitting `namespace` in parentRef

If `parentRefs[].namespace` is omitted, the reference defaults to a parent in the **same namespace as the HTTPRoute**. In the example above, the Gateway lives in `gw-edge-lab`, so `namespace` must be specified. If forgotten, the controller reports the parent missing in `gw-app-lab` or fails to attach the route.

### 5.2. Omitting `sectionName`

The Route may be evaluated for attachment across all compatible listeners on the Gateway per `allowedRoutes`/hostname/protocol. On a shared Gateway with multiple listeners, this can cause unintended exposure or confusing status. For clear policy boundaries, specify the listener name whenever the platform separates listeners.

### 5.3. Routes with multiple parentRefs

An HTTPRoute can request attachment to multiple Gateways/listeners (where supported by controller and API). **Status is reported per parent/controller**, so one parent can report `Accepted=True` while another reports `Accepted=False`. Never inspect only the first condition entry and assume the entire Route works on every entry point.

### 5.4. Cross-namespace parentRef does not use ReferenceGrant

Restating a frequently confused rule:

~~~text
HTTPRoute gw-app-lab/web
  parentRef → Gateway gw-edge-lab/edge

Who approves?
  Gateway listener gw-edge-lab/edge: allowedRoutes

Is ReferenceGrant required for the Gateway parentRef?
  No. Use allowedRoutes.
~~~

Only when a Route references a **backend or other target object in another namespace** under cross-namespace reference rules is a `ReferenceGrant` evaluated.

## 6. Listener hostname, Route matches, and rule selection order

After attachment, the controller determines whether a Route matches incoming requests. For HTTP:

1. Request hits the right **listener port/protocol**.
2. Host/authority/SNI (when terminating TLS) matches listener and HTTPRoute `hostnames`.
3. Route rule `matches` evaluate path, headers, query params, or method if used.
4. `filters` can rewrite/redirect/modify headers per support.
5. `backendRefs` are chosen by rule/weight and valid-reference rules.

Example HTTPRoute with multiple matches:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shop
  namespace: gw-app-lab
spec:
  parentRefs:
    - name: edge
      namespace: gw-edge-lab
      sectionName: http-app
  hostnames:
    - shop.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api
          method: GET
      backendRefs:
        - name: api-read
          port: 8080
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: frontend
          port: 80
~~~

This manifest is a **structural illustration**, not a runnable lab because Services `api-read`/`frontend` have not been created. Never use incomplete routes to assume requests reach real backends.

Gateway API defines precedence rules when multiple Routes/rules match: specificity of hostname/path/matches and tie-break criteria are standardized per version. **Never design multi-tenancy by letting two teams claim the same hostname and hoping the controller "picks the right team."** Platforms should allocate explicit hostnames/tenant namespaces, enforce admission policies, and review route conflicts.

### 6.1. Backend weight

~~~yaml
backendRefs:
  - name: stable
    port: 8080
    weight: 90
  - name: canary
    port: 8080
    weight: 10
~~~

Weights are interpreted **relatively**; 90:10 expresses an intent of roughly 90%/10% traffic across `backendRefs` under normal conditions. Actual measured ratios across **requests/connections** depend on implementation, HTTP/2 keep-alive, retries, backend readiness, sampling, and other factors. **Never use weights as an authorization boundary**, since both backends remain valid routing targets if permitted.

### 6.2. Filters do not override reference permissions

`RequestRedirect`, `URLRewrite`, or `RequestHeaderModifier` handle L7 HTTP transforms per implementation support. They cannot validate a cross-namespace `backendRef` failing with `RefNotPermitted`, grant read rights to a TLS Secret, or ensure Kubernetes NetworkPolicy permits packet delivery to the backend.

## 7. backendRefs: target is the Service port, not the Pod port

Example Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: gw-app-lab
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 8080
      targetPort: 80
~~~

Same-namespace HTTPRoute:

~~~yaml
rules:
  - backendRefs:
      - name: web
        port: 8080
~~~

Path:

~~~text
Client → Gateway Listener :8080
  → HTTPRoute host/path
  → backendRef Service gw-app-lab/web, Service port 8080
  → Service web EndpointSlice: endpoint PodIP:80
  → app listening on 80 inside Pod
~~~

**Do not put `backendRefs.port: 80` if the Service exposes only `port: 8080`**, even though the container listens on 80. HTTPRoute `backendRefs` port specifies the **Service port**. This mistake commonly puts the Route into `ResolvedRefs=False` with a reason such as `BackendNotFound`/`InvalidKind` or resolution error depending on controller/status.

### 7.1. Same-namespace BackendRef

When `backendRef` omits `namespace`:

~~~yaml
backendRefs:
  - kind: Service
    name: web
    port: 8080
~~~

the reference targets Service `web` in the **same namespace as the HTTPRoute**, not the Gateway's namespace. If the Route is in `gw-app-lab` and the Gateway is in `gw-edge-lab`, it **does not** look for Service `web` inside the Gateway's namespace.

### 7.2. Cross-namespace BackendRef

~~~yaml
backendRefs:
  - group: ""
    kind: Service
    name: data-svc
    namespace: gw-data-lab
    port: 8080
~~~

This references a Service in `gw-data-lab` from an HTTPRoute in `gw-app-lab`. It requires a **ReferenceGrant in `gw-data-lab`**, unless source and target actually share a namespace. The fact that a Pod can call `data-svc.gw-data-lab.svc` via cluster DNS **does not mean an HTTPRoute is permitted to use a cross-namespace `backendRef`**.

### 7.3. Blocking references is a control-plane policy

When a `backendRef` is denied, the Gateway controller must treat that backend as invalid. Status may show `ResolvedRefs=False` with reason `RefNotPermitted`; traffic matching the rule may fail or return an HTTP status code depending on error type and implementation. **Never rely solely on HTTP codes**; read Route status/conditions and controller events.

Once a grant is created, the reference is allowed at the Gateway API layer, yet you must still verify:

- The Service exists and exposes the exact Service port.
- EndpointSlice has Ready backends.
- The Gateway dataplane has a network path to the endpoints.
- NetworkPolicy/mesh/mTLS/firewalls permit traffic through.
- The application returns valid responses.

## 8. ReferenceGrant: who grants permission to whom?

ReferenceGrant must be created in the **namespace containing the target resource**. For instance, `gw-data-lab` owns Service `data-svc` and decides whether HTTPRoutes in `gw-app-lab` may reference it:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-app-route-to-data
  namespace: gw-data-lab
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: gw-app-lab
  to:
    - group: ""
      kind: Service
      name: data-svc
~~~

**API version note:** many Gateway API installations serve `ReferenceGrant` under `gateway.networking.k8s.io/v1beta1`; check `kubectl api-resources`/CRD served versions in your installed Gateway API bundle before applying. Never assume every older cluster or experimental CRD offers a compatible ReferenceGrant.

### 8.1. Meaning of `from`

~~~yaml
from:
  - group: gateway.networking.k8s.io
    kind: HTTPRoute
    namespace: gw-app-lab
~~~

This allows **HTTPRoute resources in namespace `gw-app-lab`** to make the reference described in `to`. `from` specifies group/kind/namespace, **not a single Route's name**. If narrower per-Route control is needed, combine namespace/ownership design, RBAC, or admission policies.

### 8.2. Meaning of `to`

~~~yaml
to:
  - group: ""
    kind: Service
    name: data-svc
~~~

`group: ""` is the core API group for Services. Adding `name: data-svc` narrows permission to that **specific Service**. Omitting `name` when allowed by the schema opens the grant to **all Services of that kind in the target namespace**, which is far broader.

**Principle of least privilege:** a grant should allow only the exact source namespace/kind needed and the exact target name. The target namespace owner must own/review the grant; never let an app in the source namespace place ReferenceGrants in target namespaces without explicit delegated authority.

### 8.3. ReferenceGrant does not directly grant RBAC

ReferenceGrant does not give users/ServiceAccounts RBAC verbs like `get/list/watch services` or `get secrets`. The Gateway controller still needs API permissions per its installation to reconcile objects. HTTPRoute authors still need RBAC to create Routes in the source namespace; ReferenceGrant authors need RBAC in the target namespace.

If organizational security boundaries block the platform controller from reading certain Secrets/Services, adding ReferenceGrant will not bypass Kubernetes RBAC or admission denials. That separates "API-level reference permission" from "runtime resource access."

### 8.4. Impact of deleting a grant

Deleting a ReferenceGrant revokes cross-namespace permission in Gateway API. The controller must reconcile and mark the backend reference invalid; dataplane propagation **can take time**. Long-lived connections may persist depending on dataplane and application. Never treat deleting a grant as an instant connection-kill switch, nor use it instead of credential revocation/firewall rules during a security incident.

## 9. Comparing three cross-namespace reference patterns

| Reference path | Source object | Target object | Who authorizes? | ReferenceGrant needed? |
| --- | --- | --- | --- | --- |
| Route attaches to Gateway in another namespace | HTTPRoute `gw-app-lab/web` | Gateway `gw-edge-lab/edge` listener | **`Gateway.listener.allowedRoutes`** | **No** for attachment itself |
| Route forwards to Service in another namespace | HTTPRoute `gw-app-lab/data-route` | Service `gw-data-lab/data-svc` | **ReferenceGrant in `gw-data-lab`** | **Yes** |
| HTTPS Gateway references TLS Secret in another namespace | Gateway `gw-edge-lab/edge` | TLS Secret `gw-data-lab/edge-tls` | **ReferenceGrant in `gw-data-lab`** per implementation support | **Yes** if cross-namespace ref is supported |
| Route forwards to same-namespace Service | HTTPRoute `gw-app-lab/web` | Service `gw-app-lab/web` | Same namespace, normal RBAC/admission | **No** |
| App Pod calls cross-namespace Service via DNS | Pod `gw-app-lab/client` | `data-svc.gw-data-lab.svc` | CNI/NetworkPolicy/app auth and Kubernetes networking | **Unrelated to ReferenceGrant** |

### 9.1. Gateway and cross-namespace TLS Secret

For a TLS-terminating HTTPS listener, Gateway uses `tls.certificateRefs` pointing to a Secret. If the Secret lives in the Gateway's namespace, no ReferenceGrant is typically needed:

~~~yaml
listeners:
  - name: web-https
    hostname: web.example.test
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: web-tls
~~~

If the Secret lives in **another namespace**, `namespace` can be specified in `certificateRef` when supported by Gateway API/controller:

~~~yaml
tls:
  mode: Terminate
  certificateRefs:
    - group: ""
      kind: Secret
      name: web-tls
      namespace: gw-data-lab
~~~

Namespace `gw-data-lab` must allow **Gateway in `gw-edge-lab`** to reference the Secret:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-edge-gateway-to-tls-secret
  namespace: gw-data-lab
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: Gateway
      namespace: gw-edge-lab
  to:
    - group: ""
      kind: Secret
      name: web-tls
~~~

**This example illustrates the security model only, not a lab for creating real TLS secrets.** Never put production private keys/certificates into plaintext Git or command history. Controllers may limit cross-namespace Secret ref support; verify `ResolvedRefs`/listener conditions, supported features, platform policies, and certificate management workflows.

### 9.2. Why does this differ from traditional Ingress?

A standard `Ingress` resource declares HTTP rules/backends/TLS within one namespace, and referenced backend Services/TLS Secrets belong to the Ingress's namespace as namespaced resources. Enabling multiple teams to share a centralized entry point with clear permission boundaries historically required conventions, controller annotations, templating, or custom platform tooling.

Gateway API separates **platform-managed Gateways** from **app-managed Routes**, providing `allowedRoutes` and `ReferenceGrant` to express cross-namespace intent. However, **Gateway API does not automatically replace RBAC, certificate issuance, NetworkPolicy, WAF, or tenant governance**.

## 10. Organizational permissions and multi-tenant security boundaries

| Actor | Typically recommended rights | Should not have by default |
| --- | --- | --- |
| Platform/network team | Manage GatewayClass, Gateways/listeners, approved namespace labels, controller lifecycle | Editing unnecessary app credentials |
| App team | Manage HTTPRoutes, Deployments, Services in their own app namespace | Editing shared Gateways, labeling arbitrary Namespaces, creating ReferenceGrants in other teams' namespaces |
| Backend/data team | Manage Services/data workloads and ReferenceGrants permitting specific client namespaces | Exposing all Services to all namespaces without approval |
| Certificate/security team | Manage TLS Secrets/secret managers and cross-namespace cert-ref policies | Putting private keys into uncontrolled pipelines/logs |
| Gateway controller | Necessary RBAC/API access, rights to program dataplane per implementation | `cluster-admin` when narrower rights suffice |

### 10.1. Namespace labels are security assets

If listener `allowedRoutes` uses:

~~~yaml
selector:
  matchLabels:
    gateway-access: approved
~~~

anyone permitted to edit Namespace `metadata.labels` can alter which namespaces may attach. Protect namespace labels via platform RBAC/admission/change management. Never stake an entire trust boundary on a label any tenant can edit freely.

### 10.2. Hostname ownership and route conflicts

Suppose two app teams both satisfy `allowedRoutes` and both declare `hostnames: ["billing.example.test"]` and `path: /`. Gateway API defines precedence rules to resolve overlapping Route matches; controllers set conditions or apply tie-breakers per spec. Yet **security policy must never rely on which team created a Route first or which route happens to win**.

Establish:

1. Hostname/subdomain allocation processes by owner.
2. Validation/admission for critical hostnames and path prefixes.
3. Separate listeners per environment/tenant where needed.
4. Reviews of grants and namespace labels.
5. Monitoring of conditions, audits of Route changes, and actual traffic destinations.

### 10.3. ReferenceGrant does not replace network segmentation

An HTTPRoute granted a `backendRef` does not guarantee Gateway Pods/sidecars can reach the backend Service past NetworkPolicies. Conversely, another Pod inside the cluster might reach the backend via DNS if the network permits it, even without a ReferenceGrant. The mechanisms govern **distinct permission layers**:

- Gateway API **reference authorization** for routing config.
- Kubernetes RBAC/admission for API object mutations.
- NetworkPolicy/cloud firewalls/mesh authorization for packet and application traffic.
- Application auth for real end users/tenants.

## 11. Status/conditions: what is accepted vs. what is actually deployed?

Gateway API objects represent desired state. Controllers report observed state via `status`:

| Object | Useful status | Interpretation |
| --- | --- | --- |
| GatewayClass | `Accepted`, `controllerName` | Whether the class is accepted by the implementation |
| Gateway | `Accepted`, `Programmed`, `addresses`, `listenerStatuses` | Whether the Gateway is valid and dataplane is programmed |
| Gateway listener | Conditions like `Accepted`, `ResolvedRefs`, `Programmed`, `Conflicted` per implementation/version; `attachedRoutes` | Listener conflict status, valid TLS refs, attached route count |
| HTTPRoute | `status.parents[]` with `controllerName` and `Accepted`/`ResolvedRefs` conditions | Which parentRef was accepted, whether backend/cross-ns refs are valid |
| ReferenceGrant | Typically has no health/controller status like Routes | Grant object exists with right `from/to`; controller re-reconciles Routes |
| Service/EndpointSlice | Ports, Ready Pod endpoints | Whether real backends have ports and addresses ready for traffic |

### 11.1. Accepted is not Programmed

`Accepted=True` means a controller/parent found the resource syntactically and policy-wise valid enough to accept, yet **does not mean the listener is serving traffic**. The Gateway might still lack an LB address, be provisioning, or not have finished programming the dataplane. Check `Programmed` and other conditions where present, then test connectivity.

`ResolvedRefs=True` means referenced objects were resolved/permitted per controller, yet **does not guarantee backend Pods are Ready** or the app returns HTTP 200.

### 11.2. `observedGeneration` prevents reading stale status

Kubernetes controllers reconcile asynchronously. Immediately after modifying `parentRefs`/`allowedRoutes`/`ReferenceGrant`, conditions may still reflect an earlier generation of the object. Compare:

~~~text
metadata.generation
status.conditions[].observedGeneration
status.parents[].conditions[].observedGeneration
~~~

If `observedGeneration` lags behind current `generation`, status **may be stale**. Do not trigger an immediate rollback based on status before the controller has time to reconcile. Use bounded timeouts when waiting and monitor events/controller health.

### 11.3. Common reason strings

| Common reason/condition | Likely area | Where to investigate |
| --- | --- | --- |
| `Accepted=False` | Failed to attach to parent/listener, policy, hostname/kind | `parentRefs`, `sectionName`, `allowedRoutes`, listener hostname |
| `NotAllowedByListeners` | Listener rejects Routes from this namespace/kind | Namespace labels, `allowedRoutes.kinds/from` |
| `NoMatchingListenerHostname` | Route hostname does not intersect listener | Wildcard/exact hostnames, HTTP Host |
| `ResolvedRefs=False` | Backend/Secret refs invalid or unpermitted | Resource existence/port, namespace, ReferenceGrant |
| `RefNotPermitted` | Cross-ns reference lacks grant | ReferenceGrant in target namespace |
| `BackendNotFound` | Backend Service missing or wrong Service port | Service name, namespace, `spec.ports[].port` |
| `Programmed=False` | Gateway/controller dataplane not ready | Controller health, LB provisioning, addresses, listeners |
| `Conflicted=True` | Listener or route hostname/port conflict per spec/controller | Gateway listener status, hostnames/port/protocol |

Exact reason strings and placement vary across versions/controllers; this table is a **diagnostic guide, not a guarantee every controller emits identical strings**.

## 12. Lab: route in app namespace attaches to Gateway in edge namespace

The lab creates three isolated namespaces:

- `gw-edge-lab`: Platform Gateway and listener.
- `gw-app-lab`: HTTPRoutes, web Deployment/Service, and client Pod.
- `gw-data-lab`: Cross-namespace backend Service and ReferenceGrant.

Uses common Nginx/BusyBox images with demo-only content, creates no TLS credentials, and requires no `privileged` containers. **However, a GatewayClass may provision a public/billable LoadBalancer.** Execute only on a lab cluster where you know the GatewayClass operates in private/internal mode or network exposure is constrained. Never apply Gateway manifests to shared/production clusters without platform owner approval.

### 12.1. API and GatewayClass preflight

~~~bash
kubectl config current-context
kubectl get nodes -o wide

# Are Gateway API CRDs/route kinds installed?
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get gatewayclasses.gateway.networking.k8s.io
~~~

If `kubectl get gatewayclasses` reports resource not found, the cluster lacks required Gateway API CRDs; if CRDs exist yet **no GatewayClass is accepted by a controller**, stop the lab or use a prepped cluster. Never install operators/CRDs on a shared cluster just for a lesson.

Select a managed GatewayClass permitted for lab use. Inspect:

~~~bash
kubectl get gatewayclass <INSTALLED_CLASS_NAME> -o yaml
~~~

Inspect `spec.controllerName`, conditions, and provider docs; controllers may constrain listener ports, Route kinds, IP availability, or TLS/cross-namespace refs. **Record the real class name and substitute it into the Gateway manifest placeholder in the next step.**

### 12.2. Create namespaces and controlled attachment label

~~~bash
kubectl create namespace gw-edge-lab
kubectl create namespace gw-app-lab
kubectl create namespace gw-data-lab

kubectl label namespace gw-app-lab gateway-access=approved

kubectl get namespaces gw-edge-lab gw-app-lab gw-data-lab --show-labels
~~~

Only `gw-app-lab` gets `gateway-access=approved`. `gw-data-lab` does not receive this label: it will own a **backend**, while Routes inside `gw-data-lab` itself **are not permitted by the listener to attach**.

If these namespaces already exist, do not delete or overwrite them blindly. Ensure you own the lab environment without colliding with real workloads; pick distinct lab names per organizational process if needed.

### 12.3. Create Gateway with allowedRoutes Selector

Save `edge-gateway.yaml`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge
  namespace: gw-edge-lab
spec:
  # REPLACE with the GatewayClass verified in step 12.1.
  gatewayClassName: REPLACE_WITH_INSTALLED_GATEWAYCLASS
  listeners:
    - name: http-app
      port: 8080
      protocol: HTTP
      hostname: "*.example.test"
      allowedRoutes:
        kinds:
          - kind: HTTPRoute
        namespaces:
          from: Selector
          selector:
            matchLabels:
              gateway-access: approved
~~~

After **replacing the placeholder and verifying network exposure**, create:

~~~bash
kubectl apply -f edge-gateway.yaml
kubectl -n gw-edge-lab get gateway edge -o yaml
kubectl -n gw-edge-lab describe gateway edge
~~~

Wait for controller reconciliation and inspect `status.conditions`, `status.listeners`, and `status.addresses`. If `Programmed=False` or no address appears, check class/controller and infra logs. Never edit CNI, cloud firewalls, or provision ad-hoc public LBs just to force the lab to pass.

### 12.4. Create web app and Service in gw-app-lab

Save `app-backend.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: gw-app-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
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
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: gw-app-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: request-client
  namespace: gw-app-lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

~~~bash
kubectl apply -f app-backend.yaml
kubectl -n gw-app-lab rollout status deployment/web --timeout=180s
kubectl -n gw-app-lab wait --for=condition=Ready pod/request-client --timeout=180s
kubectl -n gw-app-lab get deploy,svc,pods -o wide
kubectl -n gw-app-lab get endpointslices \
  -l kubernetes.io/service-name=web -o wide
~~~

Before debugging Gateway, verify the internal backend:

~~~bash
kubectl -n gw-app-lab exec request-client -- \
  wget -T 5 -qO- http://web:8080/
~~~

Expect default Nginx HTML. If the internal Service fails, investigate Pod Ready/EndpointSlice/`targetPort` instead of immediately blaming Gateway `parentRefs`.

### 12.5. Create HTTPRoute in the app namespace

Save `web-route.yaml`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web
  namespace: gw-app-lab
spec:
  parentRefs:
    - name: edge
      namespace: gw-edge-lab
      sectionName: http-app
  hostnames:
    - web.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 8080
~~~

~~~bash
kubectl apply -f web-route.yaml
kubectl -n gw-app-lab get httproute web -o yaml
kubectl -n gw-edge-lab get gateway edge -o yaml
~~~

Expect Route `gw-app-lab/web` to be accepted by the controller on parent `gw-edge-lab/edge` and listener `http-app`, because the app namespace carries `gateway-access=approved`, kind `HTTPRoute` is allowed, and `web.example.test` matches `*.example.test`.

**No ReferenceGrant in this step:** cross-namespace Route→Gateway attachment is governed by `allowedRoutes`; backend Service `web` is in the same namespace as the HTTPRoute.

### 12.6. Test HTTP Gateway with Host header

Gateway API **does not auto-create DNS records** for `web.example.test` in your DNS system. To test a synthetic hostname in the lab, call the Gateway address **assigned by the controller and routable from the test client** with the matching Host header.

~~~bash
# Bash/Unix; may be empty if Gateway hasn't provisioned an address.
GW_ADDRESS=$(kubectl -n gw-edge-lab get gateway edge \
  -o jsonpath='{.status.addresses[0].value}')

echo "Gateway address reported by controller: $GW_ADDRESS"
~~~

**Only when `GW_ADDRESS` is non-empty, reachable from the client Pod, and listener port 8080 is supported**, test:

~~~bash
kubectl -n gw-app-lab exec request-client -- \
  wget -T 5 -qO- --header='Host: web.example.test' \
  "http://$GW_ADDRESS:8080/"
~~~

Expect Nginx HTML. If status reports a hostname instead of an IP, that hostname must resolve from the test client. If the GatewayClass uses an internal LB or the controller does not publish an address, follow the **controller's test connection guide** or test through the platform-approved entry point; never guess a fixed URL or open ad-hoc NodePorts/public firewalls. For TLS/HTTPS Gateway listeners, SNI and certificates must also be verified—Host header alone does not substitute for SNI.

Compare with a non-matching Host:

~~~bash
# Run only once GW_ADDRESS is confirmed reachable as above.
kubectl -n gw-app-lab exec request-client -- \
  wget -T 5 -qO- --header='Host: unknown.example.test' \
  "http://$GW_ADDRESS:8080/"
~~~

With no route matching this Host, expect a 404/no-route response per implementation. Exact HTTP code and body may differ; inspect controller status/access logs to confirm.

## 13. Lab: cross-namespace backendRef blocked until ReferenceGrant is added

This section reuses the Gateway in `gw-edge-lab` and the attachment-approved app namespace. We create a **backend Service in `gw-data-lab`**, then point a Route in `gw-app-lab` to it.

### 13.1. Create backend in the third namespace

Save `data-backend.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: data-app
  namespace: gw-data-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: data-app
  template:
    metadata:
      labels:
        app: data-app
    spec:
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: data-svc
  namespace: gw-data-lab
spec:
  type: ClusterIP
  selector:
    app: data-app
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

~~~bash
kubectl apply -f data-backend.yaml
kubectl -n gw-data-lab rollout status deployment/data-app --timeout=180s
kubectl -n gw-data-lab get svc data-svc -o yaml
kubectl -n gw-data-lab get endpointslices \
  -l kubernetes.io/service-name=data-svc -o wide
~~~

### 13.2. Create cross-namespace Route **without a grant**

Save `data-route.yaml`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: data
  namespace: gw-app-lab
spec:
  parentRefs:
    - name: edge
      namespace: gw-edge-lab
      sectionName: http-app
  hostnames:
    - data.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - group: ""
          kind: Service
          name: data-svc
          namespace: gw-data-lab
          port: 8080
~~~

~~~bash
kubectl apply -f data-route.yaml
kubectl -n gw-app-lab get httproute data -o yaml
~~~

**Expectation before grant:** attachment can succeed because `gw-app-lab` is allowed by listener `allowedRoutes` and `data.example.test` matches. Yet the reference to `gw-data-lab/data-svc` has not been allowed by the data namespace owner, so `ResolvedRefs=False` typically appears with a reason like `RefNotPermitted`. The controller may return HTTP 500, 503, or another response for requests matching a route whose only backend is invalid; **never rely on HTTP status codes as sole proof**.

Key takeaway: **`allowedRoutes` succeeded yet cross-namespace `backendRef` still failed.**

### 13.3. Backend namespace owner creates ReferenceGrant

Save `allow-backend-reference.yaml`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-app-route-to-data
  namespace: gw-data-lab
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: gw-app-lab
  to:
    - group: ""
      kind: Service
      name: data-svc
~~~

~~~bash
# Run only when ReferenceGrant v1beta1 CRD is installed/served.
kubectl apply -f allow-backend-reference.yaml
kubectl -n gw-data-lab get referencegrants
kubectl -n gw-app-lab get httproute data -o yaml
~~~

Wait for controller reconciliation so `ResolvedRefs` flips to `True` and the Gateway dataplane adopts the valid backend. **Never patch Service selectors or route `parentRef`** to "fix" an error caused purely by a missing grant.

Once Gateway address and reachable listener are confirmed:

~~~bash
kubectl -n gw-app-lab exec request-client -- \
  wget -T 5 -qO- --header='Host: data.example.test' \
  "http://$GW_ADDRESS:8080/"
~~~

Expect Nginx HTML from `data-app`. If permissions are right yet HTTP still fails, check Ready EndpointSlice, Service port, controller/data plane, network policies, and connectivity between Gateway proxy and data Pods.

### 13.4. Revoke permission and observe

In the lab cluster, delete just the ReferenceGrant:

~~~bash
kubectl -n gw-data-lab delete referencegrant allow-app-route-to-data
kubectl -n gw-app-lab get httproute data -o yaml
~~~

After reconciliation, the cross-namespace `backendRef` should flip back to invalid. Do not predict an exact instant when every dataplane drops the backend; watch/controller propagation has latency and existing connections may persist.

To continue other steps or retry, re-apply `allow-backend-reference.yaml` in the lab namespace, then clean up at the end.

## 14. Lab: a namespace disallowed by allowedRoutes cannot attach

In the lab, `gw-data-lab` intentionally **lacks** label `gateway-access=approved`. Create a Route in that namespace targeting a local Service (no cross-ns backend, so no ReferenceGrant needed):

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: denied-route
  namespace: gw-data-lab
spec:
  parentRefs:
    - name: edge
      namespace: gw-edge-lab
      sectionName: http-app
  hostnames:
    - denied.example.test
  rules:
    - backendRefs:
        - name: data-svc
          port: 8080
~~~

Save as `denied-route.yaml`, then:

~~~bash
kubectl apply -f denied-route.yaml
kubectl -n gw-data-lab get httproute denied-route -o yaml
kubectl get namespace gw-data-lab --show-labels
kubectl -n gw-edge-lab get gateway edge -o yaml
~~~

**Expected:** Route `gw-data-lab/denied-route` is rejected by the listener because the namespace does not match `allowedRoutes.namespaces.selector`; `Accepted=False` may accompany a reason such as `NotAllowedByListeners`. Having local Service `data-svc` present cannot fix an **attachment** denial.

Compare the three cases:

| Case | Route namespace permitted by allowedRoutes? | Cross-ns backend needs grant? | Theoretical outcome |
| --- | --- | --- | --- |
| `gw-app-lab/web` → same-namespace Service | **Yes** | No | Attachment and refs valid if other resources are right |
| `gw-app-lab/data` → `gw-data-lab` Service before ReferenceGrant | **Yes** | Yes, yet missing | Parent may be Accepted; `backendRef` not permitted |
| `gw-data-lab/denied-route` → same-namespace Service | **No** | No | Route rejected by listener |

**Never add `gateway-access=approved` to `gw-data-lab` just to bypass the block** when validating trust boundaries. In production, permitting a namespace to use a Gateway is a platform authorization change requiring review per organizational policy.

### 14.1. Clean up lab

Only when certain **all three namespaces were created exclusively for this exercise**, holding no data to keep or other teams' workloads:

~~~bash
kubectl delete namespace gw-app-lab
kubectl delete namespace gw-data-lab
kubectl delete namespace gw-edge-lab
~~~

Deleting `gw-edge-lab` may trigger tearing down the Gateway dataplane/LB and cloud resources owned by the controller. Check provider console/billing per runbook since some external resources might linger. **Never delete any shared namespace or production Gateway.**

## 15. Troubleshooting: Route exists yet receives no traffic

### 15.1. Outside-in verification workflow

~~~text
1. Gateway API CRDs / GatewayClass supported by controller?
  ↓
2. Gateway listener Accepted/Programmed? address + port reachable?
  ↓
3. HTTPRoute parentRef targets right Gateway/sectionName?
  ↓
4. Listener allowedRoutes permits namespace + Route kind?
  ↓
5. Listener hostname intersects Route hostnames? request Host/SNI right?
  ↓
6. HTTPRoute Accepted/ResolvedRefs per parent controller?
  ↓
7. BackendRefs match exact Service namespace/name/Service port?
  ↓
8. ReferenceGrant present in target namespace if cross-ns?
  ↓
9. Service/EndpointSlice have Ready Pods, right targetPort?
  ↓
10. NetworkPolicy/CNI/TLS/app auth and real logs?
~~~

Safe read-only commands:

~~~bash
kubectl get gatewayclasses
kubectl -n <GATEWAY_NS> get gateway <GATEWAY_NAME> -o yaml
kubectl -n <ROUTE_NS> get httproute <ROUTE_NAME> -o yaml
kubectl -n <BACKEND_NS> get referencegrants
kubectl -n <BACKEND_NS> get services
kubectl -n <BACKEND_NS> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o yaml
kubectl -n <ROUTE_NS> get events --sort-by=.lastTimestamp
~~~

Depending on RBAC, some commands may be denied; use official observability channels and never elevate yourself to `cluster-admin`.

### 15.2. Symptom matrix

| Symptom | Potential root cause | Quick check |
| --- | --- | --- |
| `kubectl get gatewayclass` reports resource missing | Gateway API CRDs not installed | `kubectl api-resources --api-group=...`, platform docs |
| GatewayClass exists yet `Accepted=False` | Controller unsupported/wrong class | `spec.controllerName`, GatewayClass status, controller deployment |
| Gateway has no address, `Programmed=False` | LB/dataplane provisioning failure, quota, policy | Gateway conditions, provider events/logs |
| HTTPRoute `Accepted=False, NotAllowedByListeners` | Namespace/kind blocked by `allowedRoutes` | Namespace labels, listener `allowedRoutes` |
| HTTPRoute `Accepted=False, NoMatchingListenerHostname` | Hostname does not intersect listener | Listener hostname, Route hostnames, client Host/SNI |
| Route attached to wrong listener | Omitted/wrong `sectionName` | `ParentRefs` and listener names |
| Route has `parentRef` to cross-ns Gateway yet fails to attach | Forgot `parentRefs.namespace` or `allowedRoutes` mismatch | Route vs. Gateway namespace; Route status |
| `ResolvedRefs=False, RefNotPermitted` | Missing ReferenceGrant in **target** namespace | Check `from`, `to`, Service namespace/name |
| `ResolvedRefs=False, BackendNotFound` | Service missing, wrong Service port, or wrong namespace | `get svc -o yaml`, `backendRefs.port` |
| Route Accepted/ResolvedRefs=True yet HTTP 503 | No Ready endpoints, app/proxy error, dataplane unprogrammed | EndpointSlice, direct Service, Gateway access logs |
| Internal Service works yet Gateway HTTP 404 | Host/path mismatch, attachment not actually active | Request Host, listener hostname, route matches |
| HTTPS handshake fails | TLS Secret/cert/SNI, listener refs, policy | Gateway listener TLS conditions, cert expiry/hostname |
| Gateway cross-namespace Secret reference fails | Missing TLS ReferenceGrant or unsupported by controller | Secret namespace, `Gateway→Secret` grant, supported features |
| New Route does not take effect immediately | Reconciliation/`observedGeneration` hasn't converged | `metadata.generation` vs. `conditions.observedGeneration` |
| Two routes compete on same hostname/path | Multi-tenant hostname ownership/precedence | Hostname inventory, route conditions, admission policy |
| Grant added yet still cannot reach data Service | Pod NotReady, network policy, wrong port, or controller state | Service port, EndpointSlice, CNI/NetworkPolicy, data plane |
| Public DNS fails to resolve hostname | Gateway does not auto-register external DNS | DNS records, ExternalDNS if present, LB address |

### 15.3. Distinguishing four common error classes

**Class A — Attachment:** HTTPRoute is rejected by the listener. Fix `parentRefs`, `sectionName`, `allowedRoutes`, or hostname/kind. **Adding a backend ReferenceGrant will not fix this.**

**Class B — Reference authorization:** Parent accepted yet cross-ns backend reports `RefNotPermitted`. Target namespace owner must issue the right ReferenceGrant. **Editing namespace labels for `allowedRoutes` will not fix this.**

**Class C — Backend/service:** Permissions are fine yet Service port/EndpointSlice/Pod Ready is broken. Inspect `backendRef` **Service port**, Service selector, `targetPort`, and readiness.

**Class D — Runtime/edge:** Gateway is Programmed yet requests fail to arrive or fail TLS, LB/firewall/DNS/CNI, or client sends wrong Host/SNI. Inspect implementation dataplane and packet path rather than blaming API YAML alone.

## 16. HTTPS listeners, TLS certificateRefs, and Secret reference risks

A TLS-terminating HTTPS listener can reference a Secret in the **Gateway's namespace**:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge
  namespace: infrastructure
spec:
  gatewayClassName: REPLACE_WITH_INSTALLED_GATEWAYCLASS
  listeners:
    - name: https-web
      hostname: web.example.test
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - group: ""
            kind: Secret
            name: web-tls
      allowedRoutes:
        namespaces:
          from: Selector
          selector:
            matchLabels:
              gateway-access: approved
~~~

**Do not use this illustrative manifest directly:** choose a real class, create/sync a valid TLS Secret, and confirm exposure/network security. HTTPS routes still need an HTTPRoute targeting listener `https-web`; `certificateRefs` does not auto-create an HTTPRoute, and having a valid cert does not register DNS.

### 16.1. Cross-namespace Secret requires Secret owner's permission

If platform keeps TLS Secrets in namespace `certs` while Gateway lives in `infrastructure`, cross-ns references must be permitted by the Secret owner via a matching ReferenceGrant and supported by the controller. Some platform security policies mandate keeping Secrets in the Gateway namespace to shrink access scope.

`ReferenceGrant` **does not encrypt Secrets**, replace a Secret manager, prevent cert expiry, or mint matching TLS SANs. TLS must be managed across issuance, rotation, key protection, audits, and outage policies.

### 16.2. SNI, Host, and backend TLS

- **TLS SNI:** client sends the hostname during handshake so the listener selects the right certificate; changing the HTTP `Host` header does not alter SNI.
- **HTTP Host/authority:** after TLS termination, HTTPRoute matches by host/path/header/method.
- **Backend connection:** gateway-to-Service may be cleartext HTTP or HTTPS/mTLS per Gateway API implementation/backend TLS policy; **client-side HTTPS does not guarantee backend TLS**.

Never claim end-to-end encryption merely because a listener specifies `protocol: HTTPS`. Verify the Gateway-dataplane-to-Pod segment, network policies, certificate trust, and backend security.

## 17. Change management: preventing one Route from breaking a shared Gateway

A shared Gateway serving many applications requires review controls:

### 17.1. Before merging a Route

1. **Owner:** Is the Route namespace permitted by listener `allowedRoutes`?
2. **Hostname:** Is the domain/subdomain owned by an approved tenant?
3. **Listener:** Do `parentRefs.namespace/name/sectionName` target the right environment and protocol?
4. **Backend:** Do `backendRefs.namespace/name/port` point to an actual Service with ready endpoints?
5. **Grants:** If cross-ns, has the backend owner reviewed a tightly scoped `ReferenceGrant` targeting the specific name?
6. **TLS:** Do cert/SNI/Host align; zero plaintext private keys in Git?
7. **Traffic policy:** Do redirects/rewrites/timeouts/retries/weights fit SLOs and idempotency?
8. **Rollback:** Can Route/Grant/Listener be reverted cleanly via GitOps with status monitoring?

### 17.2. When changing a Gateway listener

Changing `listener.name`, `hostname`, `allowedRoutes`, or `port` can impact **multiple HTTPRoutes across different namespaces**. Platform owners should:

- Inventory Route attachments via status/listener `attachedRoutes`.
- Check hostname overlaps and certificates.
- Test on a staging/canary listener if supported by the controller.
- Roll out systematically while watching Gateway/Route conditions alongside 4xx/5xx rates.
- Never delete a shared GatewayClass/controller or active listener just to "reset routes."

### 17.3. When revoking cross-namespace permissions

Backend owners can delete a ReferenceGrant to block new references/reconciliations. However, if a client/Route must immediately lose data-plane access to a data Service, you may also need to update app authorization, NetworkPolicies, or rotate credentials. **Revoking a grant does not replace data-plane security incident response.**

### 17.4. When upgrading the gateway controller or CRDs

Gateway API has **Standard/Experimental channels** and varying feature gates/versions; not every controller supports every Route kind, filter, topology feature, TLS mode, or cross-ns reference. Before upgrading:

- Check version compatibility across Kubernetes, Gateway API CRDs, controller, CNI/Service dataplane, and cert-manager.
- Check `GatewayClass.status.supportedFeatures` or controller docs where available.
- Verify how the controller handles unknown fields and `observedGeneration`.
- Avoid upgrading CRDs and controller simultaneously in production without a tested rollback path.
- Back up configs/ownership state and plan changes affecting `backendRefs`/grants.

## 18. Case study: route error blamed on backend that is actually cross-namespace permissions

**Context:** the platform team operates Gateway `platform/edge` with listener `https-app` for any Namespace labeled `gateway-access=approved`. The payments team owns HTTPRoute `payments/checkout`, aiming to route `checkout.example.com` to Service `risk-engine/risk-api:8080`.

Evidence:

~~~text
Gateway platform/edge: Programmed=True
Listener https-app: hostname *.example.com
Namespace payments: gateway-access=approved
HTTPRoute payments/checkout:
  parentRef platform/edge sectionName=https-app
  hostnames checkout.example.com
  backendRef risk-engine/risk-api port=8080
Route status for platform/edge:
  Accepted=True
  ResolvedRefs=False
  reason=RefNotPermitted (controller example)
Service risk-engine/risk-api:
  Exists=True, EndpointSlice has Ready endpoints
~~~

### Analysis

1. Gateway and listener are active; hostname/route parent are accepted: **attachment is fine**.
2. Service and Ready endpoints exist: **backend is not missing**.
3. `ResolvedRefs=False, RefNotPermitted` points to **cross-namespace authorization**.
4. A ReferenceGrant must be created in namespace `risk-engine`, allowing source `HTTPRoute` in `payments` to target exact Service `risk-api`.
5. Do not change `allowedRoutes` to `All`, since `payments` is already permitted to attach and `All` only widens risk.
6. After adding the grant, wait for controller reconciliation, confirm `ResolvedRefs=True`, test HTTPS with proper SNI/Host, and verify app auth and flow logs.

Example grant:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: payments-to-risk-api
  namespace: risk-engine
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: payments
  to:
    - group: ""
      kind: Service
      name: risk-api
~~~

**Case takeaway:** Safe shared-Gateway configuration requires **two-way consent**: the platform permits the Route to attach via `allowedRoutes`, and the backend owner permits cross-namespace `backendRef` via `ReferenceGrant`. Controller/runtime/network must still function for traffic to succeed.

## 19. Self-check questions

**1. Must Gateway and HTTPRoute always be in the same namespace?**  
No. An HTTPRoute can attach to a Gateway in another namespace via `parentRefs.namespace`, if the listener allows it via `allowedRoutes`.

**2. An HTTPRoute in an app namespace was accepted by `allowedRoutes`; can it reference any Service in another namespace?**  
No. Cross-namespace `backendRef` requires a ReferenceGrant in the **target Service's namespace**.

**3. Does creating a ReferenceGrant in the HTTPRoute's namespace unlock a Service in another namespace?**  
No. ReferenceGrant must live in the **target resource's** namespace, not the source namespace.

**4. Does `allowedRoutes.namespaces.from: Selector` match labels on the HTTPRoute or the Namespace?**  
It matches labels on the **Namespace object** containing the HTTPRoute.

**5. If a listener omits `allowedRoutes.namespaces`, can a Route from another namespace attach by default?**  
No, under Gateway API's standard `Same` default.

**6. An HTTPRoute sets `parentRefs.name=edge` yet omits `namespace`, while the Gateway lives in another namespace. What happens?**  
`ParentRef` defaults to the **HTTPRoute's own namespace** and fails to find the right Gateway; specify `namespace`.

**7. Where does HTTPRoute `backendRefs.name=web` without a namespace look for the Service?**  
In the **HTTPRoute's** namespace, not the Gateway's namespace.

**8. Is HTTPRoute `backendRefs.port` the Service port or containerPort?**  
It is the **Service port**, e.g. `Service.spec.ports[].port: 8080`, not `targetPort` 80.

**9. Does `ResolvedRefs=True` guarantee Pods return HTTP 200?**  
No. It only says references were resolved by the controller; Pods may be NotReady, blocked by network policy, or erroring internally.

**10. Does Route `Accepted=True` guarantee the Gateway already has an external IP?**  
No. Inspect Gateway `Programmed`, `status.addresses`, listener conditions, and connectivity.

**11. How do `RefNotPermitted` and `NotAllowedByListeners` differ?**  
`RefNotPermitted` usually indicates an **ungranted backend/Secret reference**; `NotAllowedByListeners` usually indicates the **Route is not allowed to attach to the listener**.

**12. Why shouldn't `allowedRoutes.namespaces.from: All` be used as a multi-tenant default?**  
It opens broad attachment access, increasing hostname/path conflicts and unintended Gateway sharing risks.

**13. Can ReferenceGrant restrict access to a single exact Service name?**  
Yes, using `to[].name`. `from` restricts group/kind/namespace, not a specific HTTPRoute name.

**14. Does cross-namespace Gateway `certificateRefs` → Secret involve ReferenceGrant?**  
Yes in cross-namespace reference models when supported by implementation. The grant lives in the Secret's namespace, with source kind `Gateway` in the Gateway's namespace.

**15. Once a ReferenceGrant exists, does NetworkPolicy automatically allow the Gateway dataplane to reach backend Pods?**  
No. ReferenceGrant does not alter network policies, routing, or app auth.

**16. Does Route hostname `web.other.test` match listener `*.example.test`?**  
No, even if `allowedRoutes` selector permits the namespace.

**17. Does Gateway API automatically create DNS records for `web.example.test`?**  
No. External DNS requires separate controllers/providers/config; in labs you can test using Host headers against the real Gateway address.

**18. Why might one `parentRef` have `Accepted=True` while another has `Accepted=False`?**  
Each parent/listener/controller evaluates attachment, hostnames, `allowedRoutes`, and status independently; read the corresponding `status.parents[]` entry.

**19. If you just edited an HTTPRoute yet status hasn't changed, what should you check?**  
Compare `metadata.generation` with `conditions[].observedGeneration`, check controller reconciliation, and wait with a reasonable timeout.

**20. To split traffic 90/10 between stable and canary, which field is used?**  
Use `backendRefs[].weight` per implementation capability; it governs relative distribution and does not replace health checks or backend permissions.

## 20. Operations checklist and references

| Check | Resource/field/command |
| --- | --- |
| Is Gateway API available? | `kubectl api-resources --api-group=gateway.networking.k8s.io` |
| Which controller manages GatewayClass? | `GatewayClass.spec.controllerName` |
| Does Gateway have a dataplane? | `Gateway.status.conditions`, `addresses`, `listeners` |
| Which listener accepts the Route? | `Gateway.spec.listeners[].name` and `HTTPRoute.parentRefs[].sectionName` |
| Is Route namespace allowed to attach? | `listeners[].allowedRoutes.namespaces` |
| Is Route kind supported? | `listeners[].allowedRoutes.kinds` and `supportedKinds` |
| Do hostnames intersect? | `listener.hostname` / `HTTPRoute.hostnames` |
| What HTTP rules match? | `HTTPRoute.rules[].matches` / filters |
| Which backend Service? | `HTTPRoute.rules[].backendRefs` |
| Is Service port right? | `backendRefs.port` compared to `Service.spec.ports[].port` |
| Is cross-namespace backend permitted? | `ReferenceGrant` in the **target** namespace |
| Is cross-namespace TLS Secret permitted? | `Gateway→Secret` ReferenceGrant if supported |
| Was Route accepted? | `HTTPRoute.status.parents[].conditions[Accepted]` |
| Are references valid? | `HTTPRoute.status.parents[].conditions[ResolvedRefs]` |
| Is dataplane programmed? | `Gateway.status.conditions[Programmed]` |
| Is status stale? | `observedGeneration` vs. `metadata.generation` |
| Are backend endpoints ready? | `EndpointSlice` ready/serving/terminating and Pod probes |
| Can controller reach backend? | CNI/network policy/mesh permissions |
| Is HTTPS actually valid? | SNI/Host, `certificateRefs`, TLS termination/backend TLS |
| Can tenants edit Namespace labels? | Cluster RBAC/admission/ownership review |
| Is lab cleanup safe? | Delete only dedicated lab namespaces; check LB/billing |

Prefer **official specs and guides** matching your cluster's CRD/controller versions:

- [Gateway API — Concepts](https://gateway-api.sigs.k8s.io/concepts/api-overview/) — GatewayClass, Gateway, Routes, and backendRefs.
- [Gateway API — HTTP Routing](https://gateway-api.sigs.k8s.io/guides/http-routing/) — listeners, parentRefs, matches, rules, and hostnames.
- [Gateway API — Cross-Namespace Routing](https://gateway-api.sigs.k8s.io/guides/multiple-ns/) — separating Gateway, Route, and backend namespaces.
- [Gateway API — ReferenceGrant](https://gateway-api.sigs.k8s.io/api-types/referencegrant/) — governing cross-namespace references.
- [Gateway API — Gateway](https://gateway-api.sigs.k8s.io/api-types/gateway/) — listeners and allowedRoutes.
- [Gateway API — HTTPRoute](https://gateway-api.sigs.k8s.io/api-types/httproute/) — parentRefs, backendRefs, and conditions.
- [Gateway API — Implementations](https://gateway-api.sigs.k8s.io/implementations/) — verifying controller/GatewayClass capabilities.
- [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service ports and endpoints.
- [Kubernetes EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — backend readiness/ports.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — API object mutation permissions.
- [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — packet controls, distinct from ReferenceGrant.

**Conclusion:** For an HTTP request to travel from a Gateway to the right Pod, Kubernetes needs a **GatewayClass/controller**, a matching protocol/hostname **listener**, an **HTTPRoute** whose `parentRefs` are accepted by the listener via `allowedRoutes`, **`backendRefs`** resolving to the right Service port, and Ready Pods with live network connectivity. When route and backend reside in different namespaces, a **`ReferenceGrant` in the target namespace** provides the backend owner's explicit consent. Never confuse **Route→Gateway attachment** rights with **Route→Service/Secret reference** rights, and never treat an `Accepted` status as proof the app is serving cleanly. Layering permissions, checking conditions/`observedGeneration`, practicing in isolated environments, and monitoring real traffic form the foundation for safely operating Gateway API in multi-team clusters.
