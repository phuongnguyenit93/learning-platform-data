# Roles of GatewayClass, Gateway, and HTTPRoute

## 1. From an internal Service to an application HTTP entry point

A `catalog-api` Deployment has three Pods behind a `ClusterIP` Service `catalog`. Other Pods inside the cluster can call `http://catalog:80` via DNS and the Service dataplane. However, the application also needs to accept requests from browsers or systems **outside the cluster**, for example:

- `https://shop.example.com/catalog` routed to Service `catalog`;
- `https://shop.example.com/checkout` routed to Service `checkout`;
- Both using HTTPS, with separate hostname, path, and deployment permission policies.

Creating only a `ClusterIP` Service is not enough to provide an external HTTP entry point. A structured option is the **Kubernetes Gateway API**. This API models how infrastructure receives traffic and how applications route requests across three resource kinds with clear responsibilities:

1. **`GatewayClass`:** selects the **controller/implementation** realizing the Gateway and its infrastructure policies.
2. **`Gateway`:** declares a **traffic entry point** with listeners (protocol, port, hostname, TLS) and rules governing which Routes may attach.
3. **`HTTPRoute`:** declares **HTTP rules** by hostname, path, headers, etc., and forwards requests to backend Services.

```text
     Infrastructure team                 Application team
  ┌─────────────────────┐      ┌──────────────────────────────┐
  │ GatewayClass        │      │ HTTPRoute catalog            │
  │ selects controller  │      │ host + path + backendRefs    │
  └──────────┬──────────┘      └──────────────┬───────────────┘
             │                                │ parentRefs
             v                                v
  ┌──────────────────────────────────────────────────────────┐
  │ Gateway                                                  │
  │ HTTP/HTTPS listeners + allowedRoutes + TLS               │
  └─────────────────────────┬────────────────────────────────┘
                            │ L7 routing per HTTPRoute
                            v
                 Service catalog (ClusterIP)
                            │
                            v
                  EndpointSlice → Pod
```

This lesson belongs to the **Ingress and Gateway** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The overall objective is mastering Kubernetes orchestration from Pod, Deployment, and Service through networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads per **desired state** and **safe operational** principles.

### Learning objectives

You will be able to:

1. Read accurately the cluster/namespace scope and roles of `GatewayClass`, `Gateway`, and `HTTPRoute`.
2. Explain the relationship `controllerName → gatewayClassName → listeners → parentRefs → backendRefs`.
3. Design routing by hostname and path, understanding why HTTPRoute backends reference **Service ports** rather than container ports.
4. Distinguish **Route attachment** permissions via `allowedRoutes` from **cross-namespace resource reference** permissions via `ReferenceGrant`.
5. Recognize `Accepted`, `Programmed`, and `ResolvedRefs` conditions and know how to respond when a Gateway/Route is not yet serving.
6. Distinguish Gateway API from traditional Ingress, Service/NodePort/LoadBalancer, and what controllers actually deploy.
7. Practice a Gateway + HTTPRoute in a lab namespace **only when the cluster already has Gateway API and a suitable controller**, inspecting status and testing HTTP from a client.

## 2. What is Gateway API? API objects do not create a dataplane themselves

Gateway API is a collection of **Kubernetes API resources** defined via CustomResourceDefinitions (CRDs). They form a declarative model for network routing; a **controller** must watch those resources, validate configs, and program an **actual dataplane** such as a proxy, load balancer, or implementation-managed network device.

For example, a valid HTTPRoute will not spontaneously produce a reachable listener if:

- Gateway API CRDs are not installed in the cluster;
- No Gateway controller manages the chosen GatewayClass;
- The GatewayClass has not been accepted by the controller;
- The Gateway has not finished provisioning;
- The HTTPRoute is not permitted by the listener to attach;
- Backend Service name, port, endpoints, or security policies are misconfigured.

```mermaid
flowchart LR
    GWC["GatewayClass (cluster-scoped)"] -->|controllerName| CTRL["Gateway controller"]
    G["Gateway (namespaced)"] -->|gatewayClassName| GWC
    R["HTTPRoute (namespaced)"] -->|parentRefs| G
    CTRL -->|Reconcile| DP["Dataplane: proxy / LB / CNI"]
    R -->|backendRefs| S["Service (ClusterIP)"]
    S --> EP["EndpointSlice / Pod"]
    C["HTTP client"] --> DP
    DP --> S
```

### 2.1. Three layers of responsibility and scope

| Resource | Scope | Who typically manages it? | Question it answers |
| --- | --- | --- | --- |
| **GatewayClass** | **Cluster-wide** | Infrastructure admins / platform team | "Which controller and infrastructure type realize the Gateway?" |
| **Gateway** | **Single namespace** | Platform or entry-point-owning team | "Which hostname/port/protocol receive traffic, how is TLS handled, and which Routes may attach?" |
| **HTTPRoute** | **Single namespace** | Application team / API owner | "Which HTTP requests match rules and go to which backend Services?" |
| **Service** | Single namespace | Application team | "Which backend Pods serve behind which logical port?" |
| **ReferenceGrant** | **Target referenced** namespace | Target namespace owner | "Which specific resources may Routes from another namespace reference?" |

This is a **separation-of-responsibilities model**, not a guarantee that every cluster assigns roles identically. Actual RBAC and admission policies dictate who can read/edit these objects.

### 2.2. Differences from Ingress

The traditional `Ingress` resource provides HTTP/HTTPS routing, yet many advanced features were historically expressed via **controller-specific annotations**. Gateway API separates **infrastructure**, **listeners**, **Route policies**, **backend references**, and **acceptance status** far more explicitly.

| Aspect | Traditional Ingress | Gateway API |
| --- | --- | --- |
| Implementation selection | `IngressClass` / controller | `GatewayClass` with `controllerName` |
| Entry point definition | Mostly implicit in Ingress + controller config | `Gateway` with multiple listeners |
| HTTP rules | `Ingress.spec.rules` | `HTTPRoute` with `parentRefs`, `matches`, `filters`, `backendRefs` |
| Infra vs. app delegation | Limited separation inside one resource | Can separate Gateway from HTTPRoute by namespace and `allowedRoutes` |
| Config acceptance tracking | Controller/events/status per implementation | Rich `status.conditions` per resource/parent |
| Extensions | Usually custom annotations | Structured Route/filter/policy model, though support still varies by controller |

**This does not mean every Ingress automatically converts to Gateway API.** A cluster can run both mechanisms. When migrating, review host/path/TLS, legacy annotations, controller behaviors, permissions, rollback paths, and DNS/traffic cutovers.

## 3. GatewayClass: selecting an implementation, not a traffic entry point

`GatewayClass` is a **cluster-scoped** resource describing a class of Gateways an implementation controller can realize. Its most critical field is `spec.controllerName`, identifying the controller responsible for Gateways referencing that class.

**Read-only structural example—do not apply to a cluster:**

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: illustrative-gateway-class
spec:
  controllerName: gateway.example.invalid/illustrative-controller
```

`gateway.example.invalid/illustrative-controller` is a **fictitious illustrative name** with no real controller behind it. Creating a GatewayClass with an arbitrary string **does not make Kubernetes install a controller**. In real clusters, `controllerName` must match the identifier actually watched by an installed controller.

### 3.1. When is GatewayClass used?

An organization may provide multiple GatewayClasses:

- A class backed by a cloud load balancer exposing an external cluster address.
- A class using an in-cluster proxy or eBPF solution with different address allocation.
- An internal-environment class with different policies from a public-API class.
- Different controllers offering distinct **Gateway API features** and behaviors.

Class names, `controllerName`, configuration options, assigned addresses, and costs depend on the implementation. **There is no universal default GatewayClass named `nginx` or `istio` across every cluster.**

### 3.2. Checking whether a GatewayClass is accepted

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get gatewayclasses -o wide
kubectl --context LAB_CONTEXT describe gatewayclass LAB_GATEWAYCLASS
kubectl --context LAB_CONTEXT get gatewayclass LAB_GATEWAYCLASS -o yaml
```

Replace `LAB_CONTEXT` and `LAB_GATEWAYCLASS` with verified real values. Inspect:

- Does `spec.controllerName` match an installed controller?
- Does `status.conditions` show `type: Accepted` with `status: "True"`?
- Are there `reason` or `message` details showing rejection, missing config, or unprocessed state?
- If `parametersRef` is present, does it point to controller-specific config and does that resource exist?

`GatewayClass.status.conditions` is a key signal, yet **`Accepted=True` does not prove a specific Gateway has opened ports or has a reachable address**. You must check the Gateway and test real traffic.

### 3.3. `parametersRef` and implementation coupling

Some GatewayClasses specify `parametersRef` pointing to an infrastructure configuration resource, such as a controller-specific policy. This is an implementation **extension point**, not a uniform set of parameters across all controllers. Never copy `parametersRef` across systems or assume identical values provision identical load balancers.

**Safe operations:** changing a GatewayClass can affect many Gateways cluster-wide; only authorized teams should manage it. The lab below **references an existing GatewayClass only**, never creating, editing, or deleting a GatewayClass.

## 4. Gateway: managed entry points and listeners

`Gateway` is a namespaced resource referencing a GatewayClass and declaring **listeners** to accept traffic. Each listener defines protocol, port, and optionally hostname, TLS, and Route attachment policies.

Example:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: shop-gateway
  namespace: edge
spec:
  gatewayClassName: EXISTING_GATEWAY_CLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: shop.example.test
      allowedRoutes:
        namespaces:
          from: Same
```

This is an **illustrative manifest**, valid to deploy only after replacing `EXISTING_GATEWAY_CLASS` with a real class managed by an active controller. `shop.example.test` is a testing hostname and **does not automatically point public DNS to the Gateway**.

### 4.1. Key fields

| Field | Role | Notes |
| --- | --- | --- |
| `metadata.namespace/name` | Gateway identity | HTTPRoutes can reference by name and namespace |
| `spec.gatewayClassName` | Selects GatewayClass | Not `controllerName` directly |
| `spec.listeners[].name` | Listener name, e.g., `http`/`https` | HTTPRoute can use `parentRefs[].sectionName` to pick an exact listener |
| `protocol` | `HTTP`, `HTTPS`, or other API/controller-supported protocols | HTTPRoute fits HTTP/HTTPS listeners |
| `port` | Port where the Gateway listener receives traffic | Distinct from the backend Service port |
| `hostname` | Hostname enforced by the listener | Intersects with `HTTPRoute.hostnames` |
| `tls` | TLS configuration when required/supported by protocol | `certificateRefs` must be issued and secured properly |
| `allowedRoutes` | Which Route kinds and namespaces may attach | Does not automatically grant cross-namespace backend permissions |
| `status.addresses` | Addresses published by the controller if available | Does not guarantee reachability from every network |
| `status.listeners/conditions` | Listener and overall Gateway status | Used for debugging attachment/provisioning |

In multi-domain systems, one Gateway can have multiple listeners. However, listener limits, protocols, address/port sharing, and TLS support depend on the implementation. Never assume a controller accepts arbitrary listener combinations.

### 4.2. HTTP and HTTPS listeners

A Gateway can declare an HTTPS listener with TLS termination:

```yaml
listeners:
  - name: https
    protocol: HTTPS
    port: 443
    hostname: shop.example.test
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: shop-tls
    allowedRoutes:
      namespaces:
        from: Same
```

This is a **`Gateway.spec` snippet** for explanation, not a complete manifest. Secret `shop-tls` must hold a valid cert/key for the hostname in the expected namespace scope (here, Gateway namespace `edge`). Cross-namespace Secret references must obey ReferenceGrant rules when supported by the implementation. Never create fake TLS Secrets for production or commit private keys to repos.

**TLS termination at the Gateway differs from Gateway-to-backend TLS**: if the Gateway accepts HTTPS and calls a backend Service over HTTP, encryption covers only client-to-Gateway. Protecting internal hops requires designing backend TLS/mTLS and corresponding implementation policies/capabilities—not just adding `protocol: HTTPS`.

### 4.3. Gateways are not Internet-facing by default

A controller may create a LoadBalancer, an internal Service/Proxy, or attach to an existing infrastructure gateway. `Gateway.status.addresses` may show an IP, a hostname, or remain blank before provisioning. A Gateway listening on port 80 **does not mean external DNS is configured**, nor does it guarantee that port is reachable from your laptop.

**Especially on cloud platforms:** creating a Gateway in certain classes can cause the controller to provision billable or publicly exposed resources. Check GatewayClass/controller policies and lab scope before applying manifests.

## 5. HTTPRoute: attaching to a Gateway, matching requests, and picking backends

`HTTPRoute` is a namespaced resource declaring **HTTP routing**. It does not create listeners on its own, nor does it replace Services.

Route example:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-route
  namespace: edge
spec:
  parentRefs:
    - name: shop-gateway
      sectionName: http
  hostnames:
    - shop.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /catalog
      backendRefs:
        - name: catalog
          port: 80
```

Conditions for routing to work in this example: listener `http` on Gateway `shop-gateway` is programmed by the controller; the Route is allowed to attach; hostnames intersect; backend Service `catalog` exists in namespace `edge` with **Service port 80** and Ready endpoints.

### 5.1. `parentRefs`: where does the Route ask to attach?

`spec.parentRefs` states where the HTTPRoute wants to bind. For a same-namespace Gateway, `name` can suffice; `sectionName` can target a specific listener:

```yaml
parentRefs:
  - name: shop-gateway
    sectionName: http
```

When the HTTPRoute resides in a **different namespace** from the Gateway, add the Gateway's `namespace`:

```yaml
parentRefs:
  - name: shared-gateway
    namespace: edge
    sectionName: https
```

**Adding `parentRef` does not guarantee the Gateway accepts the Route.** The listener still evaluates `allowedRoutes` and namespace, kind, and hostname constraints; the controller must validate all of them.

An HTTPRoute can list multiple parents/listeners where appropriate, with each parent producing its own entry in `status.parents[]`. When debugging, check the exact parent's `controllerName`/conditions rather than merely checking that the HTTPRoute exists.

### 5.2. `hostnames`: matching Host/authority and listener hostname

Suppose listener uses `shop.example.test` and HTTPRoute specifies `hostnames: [shop.example.test]`. Clients must send requests with a matching **Host header** (HTTP/1.1) or authority. Calling the Gateway IP directly without setting the right Host can yield 404 or a proxy default response, even when all resources are valid.

With HTTPS, TLS SNI, certificates, and hostnames must also align; **right Host header with wrong TLS SNI** can still fail or pick a different listener/certificate. Never use `curl -k` to hide certificate errors in real systems.

### 5.3. `rules.matches`: hostname is not the only condition

HTTPRoute supports HTTP matching forms per API/controller capability, including:

- **Path:** `Exact` or `PathPrefix`; `RegularExpression` has implementation-specific support.
- **Header:** e.g., matching headers by exact name/value.
- **Query parameter:** matching query params when supported by API/controller.
- **Method:** restricting HTTP methods in supporting versions/features.

Example path-based dispatch:

```yaml
rules:
  - matches:
      - path:
          type: PathPrefix
          value: /api/catalog
    backendRefs:
      - name: catalog-api
        port: 80
  - matches:
      - path:
          type: PathPrefix
          value: /api/checkout
    backendRefs:
      - name: checkout-api
        port: 80
```

This is an `HTTPRoute.spec` snippet, not a full resource. With `PathPrefix`, semantics operate on path segments rather than arbitrary character prefixes; check actual paths and Gateway API precedence rules. If multiple Routes/rules match, never rely on YAML file order to predict the backend: follow API and controller precedence/tie-break rules.

### 5.4. `backendRefs` targets the **Service port**, not the container port

Example flow:

```text
HTTP client
  |
  | http://shop.example.test/catalog      (Gateway listener port 80)
  v
HTTPRoute catalog-route
  |
  | backendRefs: name=catalog, port=80
  v
Service catalog: port=80, targetPort=http
  |
  | named containerPort http=8080
  v
Pod catalog: PodIP:8080
```

In `HTTPRoute.backendRefs[].port`, `80` is the **Service port**. A very common configuration mistake happens when the app listens on 8080, so an operator sets `backendRefs.port: 8080` while the Service exposes only `port: 80`. The HTTPRoute may report `ResolvedRefs=False` due to an invalid backend ref or fail to forward traffic as expected. Always verify all **three ports**: listener, Service port, and Pod `targetPort`.

### 5.5. Backend weights and filters

HTTPRoute can split traffic across multiple backends:

```yaml
rules:
  - matches:
      - path:
          type: PathPrefix
          value: /api
    backendRefs:
      - name: api-v1
        port: 80
        weight: 90
      - name: api-v2
        port: 80
        weight: 10
```

This configures **relative weights** for backend selection, commonly for canaries. It does not guarantee that out of every 100 HTTP requests, exactly 90 hit v1 and 10 hit v2 under all conditions, especially with small sample sizes or connection/proxy behaviors.

`filters` can perform redirects, rewrites, or header mutations, for example:

```yaml
filters:
  - type: RequestRedirect
    requestRedirect:
      scheme: https
      statusCode: 301
```

This is an illustrative filter snippet, **not a live lab to apply**. For HTTP→HTTPS redirects, a working HTTPS listener, DNS, and valid TLS certificate must already exist before enabling it. Some filters/extensions lie outside the core feature set; **check controller support** and status conditions rather than assuming every manifest accepted by the API server works on the dataplane.

## 6. Who can attach Routes? `allowedRoutes` and namespace restrictions

Gateway API authorization has a subtle rule: **an HTTPRoute created in an arbitrary namespace does not automatically attach to every Gateway**. A Gateway's listener defines which Routes are allowed via `allowedRoutes`.

### 6.1. Same-namespace Routes only

```yaml
listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      kinds:
        - kind: HTTPRoute
      namespaces:
        from: Same
```

With this setting, only Routes in the **same namespace as the Gateway** matching the Route kind can attach. This is ideal for labs or when one team manages both Gateway and HTTPRoutes.

### 6.2. Allowing Routes from multiple namespaces

If a platform team places a shared Gateway in namespace `edge` so multiple app teams can define routes in their own namespaces, they might configure:

```yaml
listeners:
  - name: https
    protocol: HTTPS
    port: 443
    hostname: "*.example.test"
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: wildcard-example-test-tls
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: approved
```

This is an **illustrative snippet** without a real Secret/certificate and must not be deployed directly. It selects namespaces bearing label `gateway-access=approved`, making **permission to edit namespace labels** a sensitive privilege. With `from: All`, scope widens further: HTTPRoutes in any namespace are considered for attachment if other conditions match. Use only with explicit governance policies.

**Independent requirements:** a cross-namespace HTTPRoute must specify `parentRefs[].namespace` pointing to the Gateway's namespace, and the Gateway listener must permit the Route's namespace. Adding `parentRef` alone does not bypass `allowedRoutes`.

### 6.3. Layered controls to combine

| Control layer | What does it restrict? | What does it **not** automatically restrict? |
| --- | --- | --- |
| `allowedRoutes` | Which namespaces/kinds of Routes may attach to a listener | Access to backend Service contents or cross-namespace Secrets |
| API RBAC | Who can create/modify Gateways, Routes, Namespaces, Services | Whether HTTP traffic itself is authenticated |
| `ReferenceGrant` | Cross-namespace object references within granted scope | Route attachment to a listener or end-user authorization |
| NetworkPolicy | Ingress/egress packet flows between Pods if enforced by CNI | Who can create HTTPRoutes/Gateways |
| TLS + app auth | Encryption and user/service identity per design | Scheduling, selectors, or Service readiness |

Separating concerns by namespace is helpful, yet **creates no automatic security**. Anyone permitted to edit a Route on a shared Gateway can change paths/hostnames/backends within their allowed bounds; platform teams must govern conflicts, namespace selection, route ownership, and admission policies.

## 7. `ReferenceGrant`: permission to reference resources in another namespace

By default, `backendRefs` inside an HTTPRoute target a **Service in the same namespace**. If a Route in namespace `frontend` wants to send traffic to Service `catalog` in namespace `backend`, merely adding `namespace: backend` to `backendRef` **is not enough**.

Example Route in `frontend`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-from-frontend
  namespace: frontend
spec:
  parentRefs:
    - name: shared-gateway
      namespace: edge
  hostnames:
    - shop.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /catalog
      backendRefs:
        - name: catalog
          namespace: backend
          port: 80
```

To allow HTTPRoute `frontend/catalog-from-frontend` to reference Service `backend/catalog`, the **owner of target namespace `backend`** can create a corresponding ReferenceGrant. Illustrative snippet (verify installed cluster CRD API version before applying):

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-frontend-catalog
  namespace: backend
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: frontend
  to:
    - group: ""
      kind: Service
      name: catalog
```

**Version note:** `ReferenceGrant` may be served under different API versions depending on the Gateway API release/CRDs installed in the cluster. This example illustrates `from/to` structure, **not a directive to manually install a CRD or assume `v1beta1` is present**. Check:

```bash
kubectl --context LAB_CONTEXT api-resources --api-group=gateway.networking.k8s.io
kubectl --context LAB_CONTEXT explain referencegrant --api-version=gateway.networking.k8s.io/v1beta1
```

If that version does not exist, use the API version served by the cluster/controller after verifying implementation docs; **never alter cluster-wide CRDs solely for practice**.

### 7.1. Distinguishing ReferenceGrant and allowedRoutes

These two authorization flows are **two separate decisions**:

1. **HTTPRoute → Gateway listener:** decided by the Gateway's `allowedRoutes`. For a Route in another namespace, no ReferenceGrant is required merely to point `parentRefs` at the Gateway; the Gateway owner governs attachment.
2. **HTTPRoute → cross-namespace backend Service:** decided by a `ReferenceGrant` in the **target Service's namespace**.

If the Route is rejected by the listener, adding a ReferenceGrant for the backend **will not fix attachment**. Conversely, if the Route attaches yet reports `ResolvedRefs=False` due to an unauthorized cross-namespace backend, opening `allowedRoutes` further **will not fix backend resolution**.

### 7.2. Cross-namespace TLS Secrets

Similarly, when a Gateway wants to reference a certificate Secret in another namespace, the controller must enforce reference rules and permissions, usually requiring a ReferenceGrant managed by the target namespace owner. Do not scatter Secret read rights across namespaces or grant wildcards to controllers casually just to bind an HTTPS listener.

**The lab in this lesson places Gateway, HTTPRoute, Service, and Secret (if any) in the same namespace**, avoiding unnecessary cross-namespace permissions. ReferenceGrant is covered so you know how to design real shared Gateways.

## 8. Status and conditions: an existing object is not necessarily serving

In Gateway API, `status.conditions` is not decorative metadata: it reports how far the controller has **observed, accepted, resolved references for, and programmed** the configuration.

### 8.1. Conditions to inspect

| Resource | Conditions / status to check | How to interpret |
| --- | --- | --- |
| GatewayClass | `Accepted` | Did a controller accept the class? |
| Gateway | `Accepted`, `Programmed`, `status.addresses` | Was Gateway config accepted, dataplane programmed, and address assigned? |
| Gateway listener | `Accepted`, `Programmed`, `ResolvedRefs`, `Conflicted` where present | Is the listener valid, deployed, resolving refs, and conflict-free? |
| HTTPRoute | `status.parents[].conditions` such as `Accepted`, `ResolvedRefs` | Did the parent/listener allow attachment and are backends/filters valid? |
| Service + EndpointSlice | Selector, port, Ready backend | Even a valid Gateway path fails if no serving Pods exist |

**Read conditions together with `reason`, `message`, `observedGeneration`, and update timestamps.** Controllers reconcile asynchronously; status from an older generation does not prove a newly edited spec succeeded.

### 8.2. Common symptom-to-cause chains

| Symptom | Where to look first | Likely cause |
| --- | --- | --- |
| `kubectl get gatewayclass` returns `No resources found` | Controller/cluster setup | No Gateway API/controller/class installed |
| `error: the server doesn't have a resource type "gateway"` | Gateway API CRDs | API resources not installed/served |
| GatewayClass `Accepted=False` | GatewayClass condition | Controller rejected class, missing config/`parametersRef` |
| Gateway `Programmed=False` or no address | Gateway status, implementation | Dataplane unprovisioned, missing permissions, infra, or unsupported |
| HTTPRoute `Accepted=False` | `status.parents[]` and Gateway listener | Wrong `parentRef`, `allowedRoutes`, hostname, protocol, or `sectionName` |
| HTTPRoute `ResolvedRefs=False` | `backendRefs`/filter/secret reference | Service/port missing, cross-namespace lacks ReferenceGrant, invalid ref |
| Gateway/HTTPRoute both Accepted yet client fails | DNS/TLS/Gateway address/backend | Route status does not prove public DNS/network/Service Pods are healthy |
| Route accepted yet backend unready | Service, EndpointSlice, Pods | Wrong selector, readiness, rollout, port, or policy |

Exact condition names, reason strings, and status completeness vary across Gateway API versions and implementations. If a resource lacks an expected condition, **never assume it is True**.

### 8.3. Inspection commands

```bash
kubectl --context LAB_CONTEXT get gatewayclasses -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab get gateways -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab describe gateway echo-gateway
kubectl --context LAB_CONTEXT -n gwapi-lab get gateway echo-gateway -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab describe httproute echo-route
kubectl --context LAB_CONTEXT -n gwapi-lab get httproute echo-route -o yaml
```

Run these commands only after confirming the context and creating the lab resources. `describe`/`get` are read-only, though Gateway descriptions can include internal hostnames and topology details; follow organizational log-sharing rules.

## 9. Lab: existing GatewayClass → Gateway → HTTPRoute → Service

### 9.1. Mandatory prerequisites and safety limits

**This lab does not install Gateway API CRDs, install a Gateway controller, or create a GatewayClass.** You need a **dedicated test cluster** (such as kind/minikube with a compatible Gateway API controller installed) and an **Accepted `GatewayClass`** capable of serving HTTP listeners.

If the cluster lacks CRDs/classes/controllers, **stop at the architecture and runbook sections**. Never use a production GatewayClass for testing. On cloud platforms, a controller may immediately provision a **billable or public** LoadBalancer when a Gateway is created; apply only when the lab environment and provisioning behavior are approved.

Tests use HTTP and hostname `echo.lab.example.test` with dummy/non-sensitive data only. **Do not create or edit real certificates, open production traffic, or touch CNI/Nodes.**

Commands use placeholders `LAB_CONTEXT`, `LAB_GATEWAYCLASS`, and `GATEWAY_IP`. Replace them with real values **only after verifying**.

### 9.2. Preflight: do the API, controller, and class exist?

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT api-resources --api-group=gateway.networking.k8s.io
kubectl --context LAB_CONTEXT get gatewayclasses -o wide
kubectl --context LAB_CONTEXT describe gatewayclass LAB_GATEWAYCLASS
kubectl --context LAB_CONTEXT get namespace gwapi-lab
```

Minimum requirements:

1. `api-resources` lists `gatewayclasses`, `gateways`, and `httproutes` at compatible versions.
2. The target GatewayClass has `Accepted=True`, is managed by a live controller, and supports HTTPRoute/HTTP listeners.
3. You know what the controller provisions (proxy/Service/LoadBalancer) and whether it incurs cost or creates a public address.
4. Namespace `gwapi-lab` **is not owned by anyone else**. If it already exists with shared resources, pick a new name and replace it consistently across all manifests/commands.
5. You have permissions to create namespaces, Deployments, Services, Pods, Gateways, HTTPRoutes, and read status; no permission to edit GatewayClasses or CRDs is required.

`NotFound` for the namespace is normal if the lab hasn't been created yet. If `get gatewayclasses` returns `Forbidden`, ask an administrator for **read access or confirmation**; never grant `cluster-admin` just to practice.

### 9.3. Backend and Gateway/HTTPRoute manifests

Save the following to `gateway-api-lab.yaml`. **Before applying, replace `REPLACE_WITH_LAB_GATEWAYCLASS` accurately with a valid GatewayClass in the lab cluster**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gwapi-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo-web
  namespace: gwapi-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: echo-web
  template:
    metadata:
      labels:
        app: echo-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        fsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'gateway-api-ok pod=%s\n' "$POD_NAME" > /www/index.html
              exec httpd -f -p 0.0.0.0:8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: web-content
              mountPath: /www
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: web-content
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: echo-web
  namespace: gwapi-lab
spec:
  type: ClusterIP
  selector:
    app: echo-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: echo-client
  namespace: gwapi-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: echo-gateway
  namespace: gwapi-lab
spec:
  gatewayClassName: REPLACE_WITH_LAB_GATEWAYCLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: echo.lab.example.test
      allowedRoutes:
        kinds:
          - kind: HTTPRoute
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: echo-route
  namespace: gwapi-lab
spec:
  parentRefs:
    - name: echo-gateway
      sectionName: http
  hostnames:
    - echo.lab.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: echo-web
          port: 80
```

**Mapping the components:**

- `Gateway.spec.gatewayClassName` points to an **existing class**, not an arbitrary controller name.
- The Gateway listener accepts **HTTP port 80**, accepts HTTPRoutes from the **same namespace**, and requires hostname `echo.lab.example.test`.
- `HTTPRoute.parentRefs` binds to the **exact `http` listener**, `hostnames` matches the listener hostname, and `PathPrefix /` matches all paths from root per API semantics.
- `backendRefs.port: 80` targets **Service port 80**; Service `targetPort: http` targets **named `containerPort` 8080**. Never set `backendRefs.port` to 8080 just because the container listens on 8080.
- The two backend Pods use `emptyDir` for response files, run non-root under Pod Security `restricted`, mount no API token, and use no `privileged`/`hostNetwork`/`hostPath`.
- The client Pod tests the internal Service; the Gateway address may **not be reachable from the client Pod** depending on controller topology. The Gateway path is tested separately if a reachable address exists.

### 9.4. Apply and verify backend first

After replacing the GatewayClass placeholder:

```bash
kubectl --context LAB_CONTEXT apply -f gateway-api-lab.yaml
kubectl --context LAB_CONTEXT -n gwapi-lab \
  rollout status deployment/echo-web --timeout=180s
kubectl --context LAB_CONTEXT -n gwapi-lab \
  wait --for=condition=Ready pod/echo-client --timeout=120s
kubectl --context LAB_CONTEXT -n gwapi-lab get deployments,pods,services -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab get endpointslices \
  -l kubernetes.io/service-name=echo-web
```

Before testing HTTP routing at the Gateway, prove the backend Service works:

```bash
kubectl --context LAB_CONTEXT -n gwapi-lab exec pod/echo-client -c client \
  -- wget -q -T 3 -O - http://echo-web:80/
```

Expected:

```text
gateway-api-ok pod=echo-web-...
```

If this step fails, **do not blame the Gateway**: inspect Pod readiness, Service port/`targetPort`, EndpointSlice, server bind address, and image.

### 9.5. Inspect GatewayClass, Gateway, HTTPRoute, and conditions

```bash
kubectl --context LAB_CONTEXT get gatewayclass LAB_GATEWAYCLASS -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab get gateway echo-gateway -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab describe gateway echo-gateway
kubectl --context LAB_CONTEXT -n gwapi-lab get gateway echo-gateway -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab describe httproute echo-route
kubectl --context LAB_CONTEXT -n gwapi-lab get httproute echo-route -o yaml
```

Expected under a configured controller:

- GatewayClass is **Accepted**.
- Gateway listener `http` is accepted; Gateway shows `Accepted=True`, and `Programmed=True` once the dataplane is programmed by the controller.
- HTTPRoute `status.parents[]` shows `Accepted=True` and `ResolvedRefs=True` for parent `echo-gateway`.
- `Gateway.status.addresses` may show an IP/hostname, **or be empty** if the controller does not surface addresses directly here.

**Status converges asynchronously.** If status fails, check `reason/message` and `observedGeneration`. Do not test external HTTP before the Gateway is Programmed or a reachable address is known.

### 9.6. Test HTTPRoute from a real client

Because `echo.lab.example.test` is a testing name, public DNS **does not automatically point** to the Gateway. If `Gateway.status.addresses` publishes an **IPv4 address reachable from the lab workstation**, you can run:

```bash
curl --resolve echo.lab.example.test:80:GATEWAY_IP \
  -i http://echo.lab.example.test/
```

Replace `GATEWAY_IP` with the address reported by the controller. `curl --resolve` forces the URL hostname to resolve to the given IP **for that command**, while sending the right HTTP Host header. If `status.addresses` returns a **hostname** instead of an IP and that hostname is reachable, you can run:

```bash
curl -i -H 'Host: echo.lab.example.test' \
  http://GATEWAY_HOSTNAME/
```

Replace `GATEWAY_HOSTNAME` with the verified Gateway hostname; this command illustrates HTTP only and does not apply to HTTPS TLS validation. If your lab machine lacks `curl`, use another HTTP tool capable of setting the Host header, still targeting the **Gateway frontend address** rather than the backend ClusterIP.

Expect HTTP 200 and body:

```text
gateway-api-ok pod=echo-web-...
```

If the Gateway exposes only an **internal address unreachable from your laptop**, do not open firewalls, switch GatewayClasses, create a public LoadBalancer, or use privileged containers just to make the test pass. Test from a **client Pod able to reach the Gateway address** if permitted, e.g., with an internal IPv4 Gateway:

```bash
kubectl --context LAB_CONTEXT -n gwapi-lab exec pod/echo-client -c client \
  -- wget -q -T 3 -O - \
  --header='Host: echo.lab.example.test' http://GATEWAY_IP/
```

Note that BusyBox `wget` and network policies must allow it; if no reachable frontend address exists, **document the lab limit and verify only controller status and the backend Service**. Accessing via port-forward to a Gateway's proxy/Service is **implementation-specific**, with no single universal Service name across all Gateway controllers.

### 9.7. Control test for Host header and path

To observe `HTTPRoute.hostnames` in action, call the Gateway with a **different Host header**:

```bash
curl -i -H 'Host: wrong.lab.example.test' http://GATEWAY_IP/
```

Expect it not to be handled by the declared `echo-route`. Exact HTTP code (e.g., 404 or default response) depends on the controller; if other routes share the Gateway address/listener, responses might come from another route, so test in an isolated lab.

Calling `/sample` should still match because the Route uses `PathPrefix: /`:

```bash
curl --resolve echo.lab.example.test:80:GATEWAY_IP \
  -i http://echo.lab.example.test/sample
```

**Result warning:** BusyBox `httpd` in the test backend serves files by URL path; because only `/www/index.html` exists, calling `/sample` may return **404 from the backend** even though the HTTPRoute matched and forwarded properly. To verify route path matching with HTTP 200, use `/` in this lab; for other paths, configure the backend to serve them or use a controller-supported rewrite filter.

### 9.8. Failure scenarios and recovery (read-only on lab cluster)

In `gwapi-lab`, the following scenarios can be checked **without altering cluster infrastructure**:

| If you observe... | Check in the lab |
| --- | --- |
| HTTPRoute `Accepted=False` | `parentRefs.name/sectionName`, `allowedRoutes`, listener hostname, `status.parents[].message` |
| HTTPRoute `ResolvedRefs=False` | `backendRefs.name`, **Service port 80**, namespace or ReferenceGrant if any |
| Gateway `Programmed=False` | GatewayClass Accepted, listener status, controller/provisioning; do not edit CRDs |
| HTTP returns unexpected response per host | Host header/Route hostname, listener, conflicting Routes |
| HTTPRoute Accepted yet request returns 503 | Service backend endpoints/Pod readiness; topology/policy and proxy |
| Backend Service test passes yet Gateway test times out | Gateway address reachability, listener provisioning, network path, policy, DNS |

Never modify `GatewayClass` or open public endpoints to test failure scenarios. When testing backend/path/rule edits, modify only lab manifests with a clear revert path and watch status until `observedGeneration` catches up.

### 9.9. Safe cleanup

Delete namespace `gwapi-lab` only if **created specifically by you and holding no other users' resources**. Deleting a Gateway may cause the controller to delete the lab LoadBalancer/proxy (if provisioned); confirm cleanup in infrastructure tools where applicable.

```bash
kubectl --context LAB_CONTEXT get namespace gwapi-lab
kubectl --context LAB_CONTEXT -n gwapi-lab \
  get gateways,httproutes,deployments,services,pods
kubectl --context LAB_CONTEXT delete namespace gwapi-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/gwapi-lab --timeout=180s
```

If using a shared namespace, **do not delete the namespace**. Delete only the Gateway `echo-gateway`, HTTPRoute `echo-route`, Deployment `echo-web`, Service `echo-web`, and Pod `echo-client` created for the lab after confirming ownership/managed resources. **Never delete shared GatewayClasses**, CRDs, or organizational controllers.

If the namespace gets stuck in `Terminating` while the controller/external resources clean up, inspect finalizers and infra state before intervening. **Never force-remove finalizers just to "finish cleaning up"** because that can orphan billable load balancers.

## 10. Runbook: Gateway/HTTPRoute not serving requests

### 10.1. Inspect along the exact dependency chain

**Step 1 — API and controller.** Do `GatewayClass`, `Gateway`, and `HTTPRoute` exist? Does the Gateway API version match and is a controller watching the class? If CRDs/controller are missing, do not tweak backend Services to fix a Gateway API infra gap.

**Step 2 — GatewayClass.** Check `controllerName`, `Accepted`, `parametersRef`, and condition messages. An unaccepted class prevents every Gateway using it from becoming Programmed.

**Step 3 — Gateway.** Check `gatewayClassName`, listener name/protocol/port/hostname, `allowedRoutes`, TLS refs, `status.addresses`, and listener conditions. If the Gateway is not Programmed, clients lack a valid listener.

**Step 4 — HTTPRoute.** Check `parentRefs`, `sectionName`, namespace, hostnames, matches, filters, `backendRefs`, and `status.parents[]`. When `Accepted=False`, fix attachment; when `ResolvedRefs=False`, fix referenced resources.

**Step 5 — Backend Service.** Verify `backendRefs.port` matches the **Service port**, Service selector, Ready EndpointSlice, Pod readiness, `targetPort`, and app listener on the Pod IP.

**Step 6 — Network/DNS/TLS.** Did the client send the right DNS and Host header/SNI? Is the Gateway address routable from the client? Are TLS secret/certificate valid? Do NetworkPolicy/firewall/cloud LB permit traffic? Gateway API status never replaces testing from a real client.

**Step 7 — Controlled change.** Edit the desired-state source (manifest/Helm/GitOps) with a planned rollback; never edit shared CRDs, classes, or multi-team LBs to fix one broken Route.

### 10.2. Read-only diagnostic commands

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT api-resources --api-group=gateway.networking.k8s.io
kubectl --context LAB_CONTEXT get gatewayclasses -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab get gateways,httproutes -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab describe gateway echo-gateway
kubectl --context LAB_CONTEXT -n gwapi-lab describe httproute echo-route
kubectl --context LAB_CONTEXT -n gwapi-lab get gateway echo-gateway -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab get httproute echo-route -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab get service echo-web -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab get endpointslices \
  -l kubernetes.io/service-name=echo-web -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab get pods -l app=echo-web -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab get events \
  --sort-by=.metadata.creationTimestamp
```

For compact conditions:

```bash
kubectl --context LAB_CONTEXT -n gwapi-lab \
  get gateway echo-gateway -o jsonpath='{.status.conditions}{"\n"}'
kubectl --context LAB_CONTEXT -n gwapi-lab \
  get httproute echo-route -o jsonpath='{.status.parents}{"\n"}'
```

To verify who can read/edit:

```bash
kubectl --context LAB_CONTEXT auth can-i get gateways -n gwapi-lab
kubectl --context LAB_CONTEXT auth can-i update httproutes -n gwapi-lab
kubectl --context LAB_CONTEXT auth can-i get gatewayclasses
```

`auth can-i` reflects **your current kubeconfig identity** and grants no new permissions. In real production systems, who can edit TLS certificate refs, hostnames, and backends must be governed just like public routing changes.

### 10.3. Symptom and remediation matrix

| Symptom | Primary hypothesis | Decisive evidence |
| --- | --- | --- |
| No resource type `gateway` | Gateway API CRDs not installed or API not served | `api-resources`, API access rights, distribution docs |
| GatewayClass exists yet Gateway un-Programmed | Controller/class/infra/provisioning | `GatewayClass.status`, Gateway conditions, controller logs per permissions |
| Listener `Conflicted` or `Accepted=False` | Port/hostname/protocol/listener conflict or unsupported config | `Gateway.status.listeners[].conditions` |
| Route `Accepted=False` | Wrong `parentRef`, `allowedRoutes` rejected, or hostname/listener mismatch | `HTTPRoute.status.parents[].conditions` |
| Route `ResolvedRefs=False` | Wrong backend/Service port, missing ReferenceGrant, bad Secret ref | `reason/message`, `backendRefs`, Service |
| Route accepted yet request returns 404 | Host header/path mismatch or backend HTTP 404 | L7 request, Route matches, proxy/backend logs |
| Route accepted yet request returns 503 | No Ready backend or proxy/backend unavailable | EndpointSlice, Pod Ready, listener/route |
| Direct Service works, Gateway fails | Gateway address/path/Host/SNI/controller/network | `Gateway.status.addresses`, curl with right Host, frontend reachability |
| Gateway serves HTTP yet HTTPS fails | Port 443/TLS listener, Secret cert, DNS/SNI, TLS policy | Listener `ResolvedRefs`, cert hostname, handshake |
| Cross-namespace `parentRef` fails to attach | Gateway `allowedRoutes`/Route namespace | Listener namespace policy and `parentRefs` |
| Cross-namespace backend invalid | Target namespace ReferenceGrant hasn't permitted it | `ResolvedRefs=False`, Grant/actual Service |
| Editing Route has no traffic effect | Controller hasn't reconciled, stale generation, GitOps reverted | `observedGeneration`, controller status, source manifest |

### 10.4. Actions prone to causing major outages

- Never create a fake `GatewayClass` or edit `controllerName` on a real cluster to "turn on Gateway."
- Never install cluster-wide CRDs/controllers just because a lab namespace lacks Gateway API.
- Never use `allowedRoutes.namespaces.from: All` to fix a rejected Route when only one namespace needs permission.
- Never add wide wildcard ReferenceGrants because a single cross-namespace Service backend failed to resolve.
- Never bypass TLS certificate/hostname checks by disabling TLS verification in production clients.
- Never open a public cloud LoadBalancer/IP or change real DNS before Gateway, Route, backend, RBAC, and policies are reviewed.
- Never delete a shared Gateway, GatewayClass, or LB while troubleshooting a single HTTPRoute failure.
- Never treat `Accepted=True` as an SLO: monitor HTTP latency, error rates, endpoint readiness, active connections, and infrastructure costs.

## 11. Organizational design: splitting ownership and keeping state consistent

### 11.1. Platform team and application team model

A typical design:

1. **Platform team** owns the controller, GatewayClass, and infrastructure policies; controls DNS, certificates, network addresses, and costs.
2. **Gateway owner** owns the Gateway in namespace `edge`, configuring HTTP/HTTPS listeners, hostnames, `allowedRoutes`, and frontend lifecycle.
3. **Application team** owns HTTPRoutes in the app namespace, declaring paths/hosts/`backendRefs` per the agreed contract.
4. **Backend namespace owner** approves or denies cross-namespace references via ReferenceGrant when justified.
5. **Security/SRE** verifies RBAC, admission, namespace label governance, NetworkPolicy, TLS, audits, metrics, and rollback procedures.

This is a recommended model, not a built-in role set created automatically by Kubernetes. It must be implemented via RBAC and operational workflows.

### 11.2. Gateway and HTTPRoute are desired state; status is observation

Applying a resource declares **intent**; the controller must reconcile that state into the real dataplane. Under GitOps/Helm:

- Version Gateway listeners and HTTPRoute rules as code.
- Validate syntax/API version, class support, namespace attachment, and backend refs before merging.
- Separate shared infrastructure from individual team routes to shrink blast radius.
- After applying, inspect `status.conditions` and `observedGeneration`; then test from a **real client**.
- Roll out backends with readiness probes and graceful shutdown so an active Gateway doesn't lose Service endpoints.
- When rolling back, do not assume traffic or DNS caches flip instantaneously; monitor metrics, logs, and route/proxy status.

### 11.3. HTTPS and defense in depth

Gateway is often a convenient TLS termination point, yet:

- **TLS listeners** require validly issued certificates, protected private keys, and managed rotation.
- **TLS to backends** requires separate configuration if end-to-end encryption is mandated.
- **HTTPRoute path matching** is not authentication/authorization; backends must still verify user/service permissions.
- **NetworkPolicy** does not always cover `hostNetwork` or every dataplane path; depends on CNI.
- **RBAC** governs who edits routing objects, not HTTP client authentication.
- **Quotas/policies** keep one team from monopolizing listeners/hostnames or attaching Routes to unauthorized Gateways.

## 12. Self-check questions and summary

1. **Is `GatewayClass` namespaced?** No. It is a **cluster-scoped** resource selecting an implementation via `controllerName`.
2. **If a GatewayClass exists, is port 80 open automatically?** Not yet. You need a real controller, an accepted/programmed Gateway listener, and a reachable network path.
3. **How do `Gateway.spec.gatewayClassName` and `GatewayClass.spec.controllerName` differ?** Gateway references the **class name**; the class points to the **controller identifier**.
4. **Can `Gateway` and `HTTPRoute` live in different namespaces?** Yes, if `parentRef` specifies the namespace and the Gateway's `allowedRoutes` allows the Route's kind/namespace.
5. **What does `HTTPRoute.parentRefs` do?** Specifies the Gateway/parent and optionally the listener (`sectionName`) to which the Route wants to attach.
6. **Is `HTTPRoute.backendRefs.port` the Service port or container port?** It is the **Service port**. The Service's `targetPort` maps to the Pod/backend port.
7. **What happens if Gateway listener `hostname` and `HTTPRoute.hostnames` do not intersect?** The Route will not attach/match on that listener; inspect `status.parents[]` and listener conditions.
8. **Can an Accepted Route pointing to a nonexistent Service still serve?** No guarantee. Inspect `ResolvedRefs`, Service/port, and EndpointSlice.
9. **Does `allowedRoutes` replace `ReferenceGrant`?** No. `allowedRoutes` governs **Route attachment**, while `ReferenceGrant` governs **cross-namespace object references**.
10. **Who should create a ReferenceGrant for a Service in namespace `backend`?** The owner of **target namespace `backend`**, never arbitrarily from the source namespace.
11. **If Gateway lacks `status.addresses`, is it definitely broken?** You cannot jump to that conclusion; address/provisioning depends on implementation. Check `Programmed`, controller docs, and real frontend paths.
12. **Can sending an HTTP request to a Gateway IP without the right Host header fail?** Yes. HTTPRoute/Listener enforces hostname matching; HTTPS also checks SNI/certificates.
13. **Does Gateway API replace Service?** No. HTTPRoute normally points to a Service, and the Service selects Pods via EndpointSlice.
14. **Does Gateway API automatically protect a Route from edits by other users?** No. It requires RBAC, `allowedRoutes`, admission/policy, and namespace governance.
15. **Should you install a Gateway controller on an active cluster just because `kubectl get gatewayclasses` shows none?** No. Confirm architecture and change approvals because controllers/CRDs are broad infrastructure changes.
16. **Does HTTPRoute weight 90/10 guarantee an exact 90/10 split over 100 requests?** No. Weights are relative targets; actual counts depend on sample size and implementation.
17. **Is HTTPRoute port 80, Service port 80, Pod port 8080 a misconfiguration?** No. Gateway listener, Service port, and container `targetPort` sit at different layers.
18. **What must be verified after applying a Gateway/Route?** Conditions, `observedGeneration`, backend readiness, DNS/Host/TLS, and requests from a client with a real network path.

### Checklist before publishing traffic through a Gateway

| Question | Verification criterion |
| --- | --- |
| Are Gateway API and controller ready? | Right CRDs/version/class, `GatewayClass.Accepted=True` |
| Does Gateway have right class and listeners? | Matching `gatewayClassName`, protocol/port/hostname/TLS |
| Has the controller deployed the frontend? | `Gateway.Programmed`, reachable address/path per implementation |
| Can HTTPRoute attach? | `parentRefs`, `allowedRoutes`, `status.parents[].Accepted` |
| Are backend refs valid? | `ResolvedRefs`, Service name/namespace/**Service port** |
| Is the Service actually serving? | Ready EndpointSlice, Pod listener, readiness, resource capacity |
| Is HTTPS properly protected? | Certificate/SNI/hostname, Secret/RBAC, backend TLS if needed |
| Do clients reach the right host/path? | DNS and Host header/authority/SNI, path matches, policies |
| Are cross-team permissions controlled? | Namespace labels, `allowedRoutes`, `ReferenceGrant`, RBAC/admission |
| Is there a rollback/cleanup plan? | GitOps source, traffic SLOs, controller infra, cloud costs |

### Key takeaways

- **`GatewayClass` selects the controller**, **`Gateway` defines the entry point/listeners**, and **`HTTPRoute` defines HTTP matching and backends**.
- **Gateway API is declarative**, and does not operate without CRDs/controller/dataplane. `Accepted=True` does not guarantee live traffic.
- **`parentRefs` + `allowedRoutes`** govern Route attachment; **`ReferenceGrant`** is a separate layer for cross-namespace resource references.
- **`backendRefs.port` is the Service port**, not the container port; backends still depend on Service/EndpointSlice/Ready Pods.
- **Hostname, Host header, and SNI/TLS** matter just as much as path rules; Gateway addresses and public DNS do not appear automatically together.
- **Separating infrastructure ownership from app routing** shrinks blast radius, yet takes effect only when RBAC, admission, namespace policies, and reviews are enforced.
- **Safe operations:** never modify GatewayClass/controller or open a public LoadBalancer without evaluating permissions, cost, risk, and rollout conditions.

GatewayClass, Gateway, and HTTPRoute form a clear contract between **traffic-receiving infrastructure**, **network entry points**, and **application routing rules**. When diagnosing, trace that contract in order: **class/controller → gateway/listener → route attachment → backend reference → Service/Pod → real request**. That lets you fix the right layer, keep desired state consistent, and avoid wide outages when operating Kubernetes at scale.
