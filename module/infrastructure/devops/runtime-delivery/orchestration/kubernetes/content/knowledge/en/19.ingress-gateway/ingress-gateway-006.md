# Gateway API and the Requirement for Supporting CRDs and Controllers

> **Chapter: Ingress and Gateway.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: mastering Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads on clusters according to **desired state** and safe operational principles. The key focus is that **Gateway API does not run automatically merely because YAML contains `kind: Gateway`**: the cluster must serve **compatible CRDs/API versions**, run a **Gateway controller implementing those resources**, along with the matching **dataplane, networking, permissions, and configuration**.

## Learning objectives

After this lesson, you will be able to:

1. Explain that Gateway API is an **extension API via CRDs**, distinct from the built-in Ingress API, `LoadBalancer` Services, or a reverse proxy itself.
2. Separate the responsibilities of **Gateway API CRDs**, **Gateway controller**, **Gateway dataplane**, and standard Kubernetes components like Service, EndpointSlice, CNI, and DNS.
3. Identify `GatewayClass`, `Gateway`, `HTTPRoute`, and `ReferenceGrant`; understand namespace scope, ownership, and reference flows.
4. Inspect with `kubectl`: actual served API groups/versions, CRD presence, matching `GatewayClass.spec.controllerName`, `Accepted/Programmed/ResolvedRefs` states, and listener addresses.
5. Write sample manifests for HTTP routing to a Service, distinguishing `listener.port`, `HTTPRoute.backendRefs.port`, and `Service.targetPort`.
6. Explain how to handle **cross-namespace attachment**, `allowedRoutes`, and `ReferenceGrant` without accidentally opening unauthorized access.
7. Pick the right diagnostic direction when Gateway/HTTPRoute is accepted by the API yet lacks an address, the route fails to attach, backends fail to resolve, or requests return 404/503/timeout.
8. Evaluate TLS, exposure, controller-specific features, and version compatibility risks before applying to production clusters.

## 1. What is Gateway API, and why is "kubectl apply succeeded" not enough?

Kubernetes offers several ways to bring traffic to workloads:

- **`ClusterIP` Service**: logical cluster-internal address routing to backend Pods.
- **`NodePort`/`LoadBalancer` Service**: provides an L4 path at the Service level; external load balancer provisioning depends on infrastructure/provider integration.
- **Ingress**: built-in API resource declaring basic HTTP/HTTPS rules; still requires a compatible **Ingress controller**.
- **Gateway API**: a more structured extension API separating infrastructure governance from application routing, supporting diverse route and listener types per implementation capability.

**Gateway API is a specification and set of Kubernetes resources**, not a proxy executed by the API server. Core resources normally belong to the `gateway.networking.k8s.io` API group. They are provided by **CustomResourceDefinitions (CRDs)** installed on the cluster. A specific **Gateway controller** must watch those objects and program the actual forwarding/proxy system.

```mermaid
flowchart TB
    DEV["App team creates HTTPRoute"] --> API["Kubernetes API<br/>Gateway API CRDs"]
    PLATFORM["Platform team creates GatewayClass/Gateway"] --> API
    API --> CTRL["Gateway controller<br/>reconciles desired state"]
    CTRL --> STATUS["Writes status/conditions"]
    CTRL --> DP["Gateway dataplane<br/>proxy, listener, LB per implementation"]
    EXT["HTTP client"] -->|"DNS/routing/TLS"| DP
    DP -->|"backendRef"| SVC["Service: port"]
    SVC --> EP["EndpointSlice / Pod IP: targetPort"]
    EP --> APP["Application container"]
```

**Distinguish two paths:**

1. **Control plane:** API accepts YAML → controller reads resources → controller reconciles and reports status → configures dataplane.
2. **Data plane:** client sends HTTP/TCP → actual load balancer/proxy → Service/backend → application Pod.

**The API server accepting** a `Gateway` proves only that schema, RBAC, and write-time admission allow the object to exist. It **does not prove** a controller picked it up, listeners are configured, DNS points rightly, or backends respond.

### 1.1 Four different layers of "ready"

| Layer | Signal to look for | What that signal does not guarantee |
|---|---|---|
| **API/CRD** | `kubectl api-resources` lists `gateways`, `httproutes`. | That a running controller is installed. |
| **Controller accepts declaration** | `GatewayClass`/`Gateway`/`HTTPRoute` have appropriate conditions, e.g. `Accepted=True`. | That the dataplane receives external traffic. |
| **Dataplane programmed** | `Gateway.status.conditions` shows `Programmed=True` and valid listeners, if reported accurately by implementation. | That DNS/public routing/firewalls and external TLS work. |
| **End-to-end request** | Real clients access the right hostname/port and the backend returns expected status/response. | That all routes/backends are healthy or zero-downtime is guaranteed. |

Never equate `Gateway.status.addresses` with "has a public IP" on every cluster: a controller may report a private IP, hostname, internal network address, or leave it blank while provisioning resources.

## 2. Prerequisites: CRDs, versions, and controllers

### 2.1 Gateway API is not a built-in core cluster API

In Kubernetes, `Ingress` in the `networking.k8s.io` API group is defined as a built-in resource. By contrast, `GatewayClass`, `Gateway`, `HTTPRoute`, and `ReferenceGrant` from Gateway API require corresponding **CRDs** for the API server to understand them.

A fresh Kubernetes cluster **must not be assumed to have Gateway API CRDs**. Depending on the platform:

- A managed Kubernetes provider or platform team may preinstall CRDs.
- A Gateway controller chart/installer may install CRDs via its own workflow.
- CRDs may be managed **separately** from the controller, tied to a Gateway API version.
- A cluster may have CRDs yet **no controller**: objects can be saved with nothing enforcing them.
- A cluster may have a controller installed yet **missing/incompatible CRD versions**: manifests get rejected or the controller fails to reconcile properly.

Applications are **strongly discouraged** from installing or overwriting cluster-scoped CRDs in production. CRD upgrades must be coordinated with the running controller, served/storage API versions, conversion schemas, and existing routes across namespaces.

### 2.2 Standard and Experimental channels are not equivalent

Gateway API releases across channels such as **Standard** and **Experimental**. Available resource kinds and fields vary across bundles and releases:

| Component | Typical characteristics | What to verify |
|---|---|---|
| **GatewayClass, Gateway, HTTPRoute** | Core resources in modern Standard channel, usually served at `gateway.networking.k8s.io/v1`. | Actual CRD/version and whether the controller supports desired features. |
| **ReferenceGrant** | Authorizes certain cross-namespace references; many deployments serve `v1beta1`. | Version actually served by the CRD before authoring manifests. |
| **GRPCRoute, TCPRoute, TLSRoute, UDPRoute, and advanced features** | Stability/release channel and support depend on route type, Gateway API version, and controller. | Never assume every kind exists in Standard or is implemented by your controller. |
| **HTTPRoute filters, timeouts, retries, mirroring, policy extensions** | Core/extended/implementation-specific features per spec and release. | Real controller capabilities and conformance. |

**Version note:** Docs and examples here use `gateway.networking.k8s.io/v1` for `GatewayClass`, `Gateway`, and `HTTPRoute` on clusters serving that version. Older clusters may serve only `v1beta1` or lack CRDs altogether. **Do not blindly alter `apiVersion`**: inspect the schema for the running version.

Kubernetes version alone **is not enough** to infer Gateway API version: the two release lifecycles are independent. Likewise, identical CRD versions do not guarantee two Gateway controllers implement every optional feature identically.

### 2.3 Inspecting CRDs/API groups (read-only commands)

```bash
kubectl config current-context
kubectl version
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get crd \
  gatewayclasses.gateway.networking.k8s.io \
  gateways.gateway.networking.k8s.io \
  httproutes.gateway.networking.k8s.io
kubectl get gatewayclasses
```

If CRDs are absent, commands return `NotFound` / "the server doesn't have a resource type." That is a **deployment blocker**, not a simple HTTPRoute syntax bug.

Inspect served schemas if supported by the API:

```bash
kubectl explain gateway.spec --api-version=gateway.networking.k8s.io/v1
kubectl explain gateway.spec.listeners --api-version=gateway.networking.k8s.io/v1
kubectl explain httproute.spec --api-version=gateway.networking.k8s.io/v1
kubectl explain gatewayclass.spec --api-version=gateway.networking.k8s.io/v1
```

For optional CRDs:

```bash
kubectl get crd referencegrants.gateway.networking.k8s.io
kubectl api-resources --api-group=gateway.networking.k8s.io -o wide
```

**Caution:** `kubectl explain` succeeding proves only that the schema is present, not that your controller implements that field. A controller may leave an optional feature unimplemented even though the API server accepts the YAML.

### 2.4 Steps to confirm a controller beyond CRDs

Verify:

1. `kubectl get gatewayclass -o yaml` and check which Gateway controller owns `spec.controllerName`.
2. `GatewayClass.status.conditions`, especially `Accepted`, plus reason/message if unaccepted.
3. Controller Deployments/DaemonSets or control plane **actively running** per vendor docs. Controller namespace/pod names vary across products.
4. Services/LoadBalancers/proxy dataplanes created or managed by the controller per architecture.
5. Logs, metrics, events, and Gateway/Route conditions reflecting reconciliation.
6. Sufficient RBAC, certificates/Secrets, backend Services, CNI, firewalls, and DNS.

**Implementation family examples:** Envoy Gateway, Istio, Cilium, NGINX Gateway Fabric, Traefik, and various cloud Gateway controllers. These are **examples to recognize controller types**, not a guarantee that every installation of each product handles all Gateway API resources/filters or versions. Check the support matrix for your exact running controller/version.

## 3. Four key resources and governance responsibilities

### 3.1 Scope table

| Resource | Scope | Primary role | Typical administrator |
|---|---|---|---|
| **GatewayClass** | Cluster-scoped | Selects the implementation/controller handling a family of Gateways, optionally with implementation-specific parameters. | Platform/cluster administrator. |
| **Gateway** | Namespaced | Declares traffic entry points, listener hostname/port/protocol/TLS, and policies allowing Routes to attach. | Infrastructure/network team or gateway-owning team. |
| **HTTPRoute** | Namespaced | Declares host/path/header matching, filters, and backend forwarding to Services. | Application/service team. |
| **ReferenceGrant** | Namespaced, placed in the **target resource's** namespace | Permits a specific type of reference **from another namespace** to resources in this namespace. | Target resource/platform owner. |

Other route kinds such as `GRPCRoute` or `TLSRoute` serve other protocols/behaviors depending on CRDs/controllers. This lesson focuses on `HTTPRoute` to clarify universal prerequisites.

### 3.2 GatewayClass: picking who reconciles

**Conceptual** example—do not apply on a cluster without a confirmed controller:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: approved-gateway-class
spec:
  controllerName: example.net/approved-gateway-controller
```

`example.net/approved-gateway-controller` is only a **conceptually valid placeholder**, not a real controller name. A real controller publishes its **exact `controllerName`** in its docs or pre-created GatewayClass resources.

When a Gateway references it:

```yaml
spec:
  gatewayClassName: approved-gateway-class
```

the API server **does not verify** that the class name works simply because it exists. A real controller must accept the class, match `controllerName`, and support the desired listeners/routes.

**Never create a GatewayClass just to experiment** if you do not manage that controller. GatewayClass is cluster-scoped; creating a class with a fake `controllerName` gets accepted by the API without any controller processing it, leaving Gateways pointing to it stuck un-Programmed.

### 3.3 Gateway: declaring listeners, not Pods

`Gateway` describes where traffic is received. A Gateway can define HTTP/HTTPS listeners and, with supporting controllers, other TCP/TLS listeners. Common fields:

- `spec.gatewayClassName`: picks the controller via GatewayClass.
- `spec.listeners[].name`: listener name, used in `HTTPRoute.parentRefs[].sectionName`.
- `port` and `protocol`: listening port/protocol at the Gateway.
- `hostname`: restricts hostnames accepted by the listener.
- `tls`: TLS config (only when supported by protocol/mode).
- `allowedRoutes`: Route kinds and namespaces permitted to attach.

A Gateway resource **does not equal a specific Pod or Service**. A controller may deploy proxy Pods, cloud LBs, external infrastructure configs, or other dataplanes.

### 3.4 HTTPRoute: declaring host/path and backend Service

`HTTPRoute` typically links to a Gateway via `parentRefs` and routing rules:

- `parentRefs.name`: referenced Gateway name.
- `parentRefs.namespace`: specified when the Gateway lives in a different namespace from the HTTPRoute; defaults to the same namespace if omitted.
- `parentRefs.sectionName`: specific listener name to attach to.
- `hostnames`: hostnames requested by the Route; must intersect with the listener hostname.
- `rules[].matches[]`: HTTP matchers such as `PathPrefix` or `Exact` (per schema).
- `rules[].backendRefs[]`: backend Service name/namespace/port and optional weight.

**Important regarding ports:** `HTTPRoute.backendRefs.port` is the **Service port**, **not** the container port. The Service maps that port to the Pod's `targetPort`.

### 3.5 ReferenceGrant: cross-namespace reference authorization

When an HTTPRoute in namespace `app-a` wants to reference a **backend Service** in namespace `shared-backend`, permission is required from the **target namespace** via a matching ReferenceGrant.

However, when an HTTPRoute in another namespace wants to **attach to a Gateway**, the Gateway owner uses **`allowedRoutes`** to decide. For attachment, **do not use ReferenceGrant in place of `allowedRoutes`**. These are two separate authorization flows:

- **Route → cross-namespace Gateway attach:** controlled by `Gateway.spec.listeners[].allowedRoutes.namespaces`.
- **Route `backendRef` → cross-namespace Service:** controlled by `ReferenceGrant` in the **target Service's namespace**.

Do not add a `ReferenceGrant` just because "HTTPRoute and Gateway are in different namespaces" if the Route only attaches to the Gateway; check the exact reference type.

## 4. From YAML to an HTTP request: steps that must all succeed

```mermaid
flowchart LR
    U["Client: GET /api<br/>Host: demo.gateway.example.test"] --> DNS["Gateway DNS / IP"]
    DNS --> L["Gateway dataplane listener:80"]
    C["GatewayClass<br/>controllerName"] --> G["Gateway: listener http"]
    G --> R["HTTPRoute parentRef + host/path"]
    C -. "Gateway controller reconciles" .-> L
    R -. "Controller programs route" .-> L
    L -->|"Matched"| S["Service web:8080"]
    S -->|"targetPort http"| P["Pod web:80 (Ready)"]
```

Steps to verify:

1. **API:** CRDs understand `GatewayClass/Gateway/HTTPRoute` at the right version.
2. **Class:** GatewayClass is accepted by a supporting controller.
3. **Gateway:** Listener is valid, route kind/namespace permitted, dataplane programmed.
4. **Route:** `parentRef` targets the right Gateway/listener, hostnames intersect, route is accepted.
5. **Refs:** backend Service exists, port is right, cross-namespace references are authorized.
6. **Backend:** Service has Ready EndpointSlices, Pods run the real app listening on `targetPort`.
7. **Network:** Clients reach the right Gateway address/hostname without firewall/LB/NAT/TLS blocks.
8. **HTTP:** Host, path, method, filters, and application return the expected result.

**A common mistake:** `kubectl get httproute` shows the object while `HTTPRoute.status.parents` has no entry/condition for the right controller. The Route **may not even be watched by any controller**. Inspect GatewayClass, Gateway, and Route status rather than checking only object existence.

## 5. Lab manifest: minimal Gateway and HTTPRoute

**Scope:** lab cluster with Gateway API `v1` CRDs and a **platform-approved Gateway controller/class**. Examples below do not install CRDs or controllers and **contain no fake GatewayClass to apply**.

**Infrastructure warning:** Creating a Gateway can cause the controller to provision a real load balancer, potentially with a public IP depending on the class. Before applying, confirm the class is meant for **lab/internal traffic**, plus exposure policy, cost, quotas, and permissions. If no suitable class exists, stop at reading manifests and analyzing status; never provision a production public gateway.

### 5.1 Prepare namespace and select class

Read-only commands:

```bash
kubectl config current-context
kubectl get gatewayclasses -o wide
kubectl get gatewayclasses -o yaml
kubectl get namespace gateway-lab
kubectl auth can-i create gateways.gateway.networking.k8s.io -n gateway-lab
kubectl auth can-i create httproutes.gateway.networking.k8s.io -n gateway-lab
```

Only if namespace `gateway-lab` does not exist and you have creation rights on the **lab cluster**, run:

```bash
# WRITE command, only on an authorized lab cluster:
kubectl create namespace gateway-lab
```

Choose an **Accepted** GatewayClass with the right controller that is permitted for lab Gateways. Note the exact class name and replace `REPLACE_WITH_APPROVED_GATEWAY_CLASS` in the manifests below. If no GatewayClass exists, **do not** invent a class name.

### 5.2 Create backend Deployment and Service

Save to `gateway-demo-backend.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: gateway-lab
  labels:
    app.kubernetes.io/name: gateway-demo-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: gateway-demo-web
  template:
    metadata:
      labels:
        app: gateway-demo-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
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
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: gateway-lab
spec:
  type: ClusterIP
  selector:
    app: gateway-demo-web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

Nginx in this example serves its default page on TCP/80. This is an **illustrative lab**; production requires pinned image digests, non-root execution, Pod Security, TLS, and appropriate policies. If the cluster blocks the image/port via security policies, use a platform-approved image instead of disabling production policies.

### 5.3 Create Gateway HTTP listener

Save to `gateway-demo.yaml`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
  namespace: gateway-lab
spec:
  gatewayClassName: REPLACE_WITH_APPROVED_GATEWAY_CLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: demo.gateway.example.test
      allowedRoutes:
        kinds:
          - kind: HTTPRoute
        namespaces:
          from: Same
```

Explanation:

- `gatewayClassName` must **match a real GatewayClass name** in the cluster; do not leave the placeholder when applying.
- `listeners[].name: http` names the listener so HTTPRoute can reference `sectionName: http`.
- `port: 80` is the client-facing **Gateway listener** port; not the Service port.
- `hostname: demo.gateway.example.test` is a **`.test` lab domain**; Kubernetes does not register public DNS for it.
- `allowedRoutes.namespaces.from: Same` permits only HTTPRoutes in the Gateway's own namespace to attach; this is a narrow, easy-to-control default.
- The controller determines how to provision the proxy/LB per GatewayClass; the Gateway resource does not invent a public IP by itself.

### 5.4 Create HTTPRoute pointing to Service port 8080

Save to `gateway-demo-route.yaml`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-route
  namespace: gateway-lab
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: http
  hostnames:
    - demo.gateway.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 8080
```

This HTTPRoute instructs the Gateway's `http` listener to accept HTTP requests for `demo.gateway.example.test` and forward paths starting with `/` to **Service `web`, port 8080**. The Service then forwards to **PodIP:80** via named targetPort `http`.

| Layer | Example | Meaning |
|---|---|---|
| Client/Gateway listener | `demo.gateway.example.test:80` | Gateway's incoming request port. |
| HTTPRoute `parentRef` | `demo-gateway`, `sectionName: http` | Attaches to the exact listener. |
| HTTPRoute `backendRef` | `name: web`, `port: 8080` | References the **Service port**. |
| Service `targetPort` | `http` | Maps to the Pod's named port, here TCP/80. |
| Pod `containerPort` | 80 | Port metadata; the real Nginx app must listen on TCP/80. |

**Note:** if the Service doesn't exist yet or `backendRef` port uses `80` while the Service declares only `8080`, the route may be marked `ResolvedRefs=False` or fail forwarding depending on the controller. Never alter `containerPort` trying to "match" the HTTPRoute port.

## 6. Verifying that Gateway API actually works

### 6.1 Check API/CRD and schema before applying

```bash
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl explain gateway.spec --api-version=gateway.networking.k8s.io/v1
kubectl explain httproute.spec --api-version=gateway.networking.k8s.io/v1
kubectl get gatewayclass REPLACE_WITH_APPROVED_GATEWAY_CLASS -o yaml
```

The placeholder on the last line **must be replaced with a real class**. If CRDs are not served or the class is not Accepted, stop and consult the platform team. Do not run ad-hoc cluster-scoped CRD installs to fix it.

### 6.2 Server dry-run and controlled apply

```bash
kubectl apply --dry-run=server -f gateway-demo-backend.yaml
kubectl apply --dry-run=server -f gateway-demo.yaml
kubectl apply --dry-run=server -f gateway-demo-route.yaml

kubectl diff -f gateway-demo-backend.yaml
kubectl diff -f gateway-demo.yaml
kubectl diff -f gateway-demo-route.yaml

# WRITE commands, only once cluster/class/lab namespace are approved:
kubectl apply -f gateway-demo-backend.yaml
kubectl rollout status deployment/web -n gateway-lab --timeout=180s
kubectl apply -f gateway-demo.yaml
kubectl apply -f gateway-demo-route.yaml
```

**Server dry-run** validates only API/admission at check time; it does not verify external DNS, dataplane provisioning, TLS, or end-to-end app behavior. `kubectl diff` normally returns exit code 1 when changes are detected.

A Route can be created **before** its backend Service/Gateway and temporarily report `ResolvedRefs=False`; in the lab we deploy the backend first for a clear sequence, not because the API strictly enforces that order.

### 6.3 Inspect status of class, Gateway, and HTTPRoute

```bash
kubectl get gatewayclasses
kubectl get gateways -n gateway-lab
kubectl get httproutes -n gateway-lab

kubectl describe gateway demo-gateway -n gateway-lab
kubectl describe httproute web-route -n gateway-lab

kubectl get gateway demo-gateway -n gateway-lab -o yaml
kubectl get httproute web-route -n gateway-lab -o yaml

kubectl get svc web -n gateway-lab
kubectl get endpointslices -n gateway-lab \
  -l kubernetes.io/service-name=web -o yaml
kubectl get pods -n gateway-lab -l app=gateway-demo-web -o wide
```

With Gateway API resources, do not inspect only `metadata.creationTimestamp`. Check:

- `GatewayClass.status.conditions`: was the class accepted by the controller, and what are reason/message?
- `Gateway.status.conditions`: `Accepted`, `Programmed` per schema/controller; has an address been published?
- `Gateway.status.listeners[]`: which listener, `Accepted/ResolvedRefs/Programmed/Conflicted` conditions or equivalents, attached route count?
- `HTTPRoute.status.parents[]`: **`controllerName`**, `parentRef`, and `Accepted/ResolvedRefs` conditions.
- `conditions[].observedGeneration`: do conditions reflect the latest spec revision?
- `EndpointSlice.endpoints[].conditions.ready`: are backend Pods Ready?

**Important:** conditions only matter when reported by the **controller you intend to use** and updated for the right generation. A route can have multiple `status.parents` entries when attached to multiple Gateways; never mix results across different parents/controllers.

### 6.4 Test HTTP request with the right Host and Gateway address

Once the Gateway is programmed by the controller and **has a real address** in `status.addresses`, first confirm the address is routable from an **authorized lab client** to listener port 80.

With a reachable **IPv4** address from the client:

```bash
# Replace <gateway-ip> with the real IP from Gateway.status.addresses.
# --resolve forces curl to use this IP while sending the right Host.
curl -v --connect-timeout 5 \
  --resolve demo.gateway.example.test:80:<gateway-ip> \
  http://demo.gateway.example.test/
```

Or with an endpoint whose DNS was already set up by the platform team:

```bash
curl -v --connect-timeout 5 http://demo.gateway.example.test/
```

**Note:** `.test` is a testing domain with no automatic public DNS record. The second `curl` works only if the **lab environment configured matching DNS**, such as a private resolver or approved test record. If Gateway reports a hostname rather than an IP, use internal DNS or platform-provided tooling; `--resolve` with an unresolved placeholder IP does not apply directly.

Interpreting HTTP outcomes:

- **200 and demo Nginx page:** listener → route → backend path works for that request.
- **404:** request likely reached Gateway/proxy yet **did not match host/path/listener**, or the app itself returned 404. Inspect response headers and logs.
- **503:** route likely matched yet backend/EndpointSlice is unavailable, or proxy/app errored. Inspect conditions and logs.
- **Timeout:** could be DNS, LB/firewall, gateway listener, network route, or backend; isolate layer by layer.
- **TLS/certificate error:** applies to HTTPS only, not this HTTP listener sample.

Never judge a Gateway by running `curl http://<gateway-ip>/` **without sending the right Host** when the listener restricts hostname; requests may be rejected/404 even when the Gateway operates normally.

### 6.5 When there is no Gateway address

Some controllers assign an address after provisioning an LB; others require separate infra config or expose only on an internal network. If `status.addresses` is empty:

1. Check GatewayClass Accepted and Gateway conditions.
2. Inspect controller logs/events per permissions and any LB/proxy resources managed by the controller.
3. Read the exact implementation's docs: does the Gateway need a `LoadBalancer` Service, static IP, or class parameters?
4. Check quotas, IAM, cloud integration, firewalls, and IP pools.
5. **Never manually patch an arbitrary IP into `Gateway.status`**; status is managed by the controller.

If you lack permission to view the controller, report conditions/status and namespace to the platform team; **never install a second controller with the same `controllerName`**.

## 7. HTTPS, TLS, and certificates: the controller does not issue certs automatically

Gateway API can declare HTTPS listeners and TLS termination, yet:

- A **controller supporting HTTPS/TLS mode** as declared is required.
- A valid certificate/key in a **Kubernetes Secret** or implementation-supported store is required.
- The Secret must be in an allowed namespace scope with controlled read access; cross-namespace references need proper authorization mechanisms.
- Gateway API **does not run ACME/issue certificates** automatically just because `protocol: HTTPS` is set; cert-manager or a separate certificate platform may be needed.

Example `Gateway.spec.listeners` snippet (apply only in an environment with Secret `gateway-lab-tls` and a compatible controller):

```yaml
spec:
  listeners:
    - name: https
      hostname: demo.gateway.example.test
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: gateway-lab-tls
      allowedRoutes:
        kinds:
          - kind: HTTPRoute
        namespaces:
          from: Same
```

This snippet **is not a full Gateway manifest**; using it requires `apiVersion`, `kind`, `metadata`, and `spec.gatewayClassName`. An HTTPRoute wishing to attach to the new listener must specify `sectionName: https` or matching parent criteria.

### 7.1 TLS pitfalls

| Issue | Consequence | Check |
|---|---|---|
| TLS Secret missing or wrong namespace | Listener may report `ResolvedRefs=False` or fail to become Programmed. | Secret metadata, `certificateRefs`, Gateway status. |
| Expired/wrong-name certificate | Client TLS verification fails. | SAN, expiry, SNI, and certificate chain using safe tools. |
| Gateway has HTTP listener only | Calling `https://...:443` fails. | `Gateway.spec.listeners`, dataplane addresses/ports. |
| Listener hostname differs from HTTPRoute hostnames | Route fails to attach/match as expected. | Gateway listener hostname, HTTPRoute hostname, route status. |
| TLS Secret private key logged/shared | Sensitive credential leak. | RBAC, audit, never paste `kubectl get secret -o yaml` into tickets. |
| Multiple listeners/routes overlap hostname | Conflict or selection via precedence rules. | Gateway listener conditions, route matches, controller docs. |

**Never** commit real private key values into Git or paste them in chat. When checking whether a Secret exists, use metadata, RBAC, and approved TLS probing tools; Base64 is not secure encryption.

## 8. Multi-tenancy: allowedRoutes and ReferenceGrant are two distinct permission layers

A common design:

- The platform team owns `Gateway` in namespace `edge-gateway`.
- Product teams own `HTTPRoute` and backend `Service` in namespace `app-a`.
- Multiple teams share one gateway, yet **must not hijack hostnames or reach sensitive backends arbitrarily**.

### 8.1 Allowing HTTPRoutes in another namespace to attach to a Gateway

A Gateway in `edge-gateway` can declare a listener:

```yaml
listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      kinds:
        - kind: HTTPRoute
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: shared
```

Then an HTTPRoute in `app-a` references it:

```yaml
spec:
  parentRefs:
    - name: shared-gateway
      namespace: edge-gateway
      sectionName: http
```

Attachment requirement: namespace `app-a` carries label `gateway-access=shared` and the Gateway listener allows HTTPRoute; the controller must support/bind the route. **No** ReferenceGrant is needed **just for an HTTPRoute to attach to a Gateway** here.

**Risk:** if users can arbitrarily edit namespace labels or create Routes on sensitive hostnames, they could cause collisions or hijack traffic. Namespace attachment labels should be platform-governed, paired with hostname reviews, RBAC/admission, and controller policies. Avoid defaulting to `allowedRoutes.namespaces.from: All` on shared gateways.

### 8.2 Allowing HTTPRoute to reference a Service backend in another namespace

Suppose an HTTPRoute in `app-a` wants to use backend Service `shared-api` in `shared-backend`.

In the **target namespace `shared-backend`**, the Service owner can create an illustrative ReferenceGrant (check CRD for exact API version):

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-app-a-httproutes
  namespace: shared-backend
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: app-a
  to:
    - group: ""
      kind: Service
      name: shared-api
```

HTTPRoute in `app-a` references:

```yaml
rules:
  - backendRefs:
      - name: shared-api
        namespace: shared-backend
        port: 8080
```

**Other mandatory conditions:** Service `shared-api` must exist, expose **port 8080**, have Ready backends, the Route must be permitted to attach to the Gateway, and the controller must enforce this backendRef type. ReferenceGrant does not create Services or network connectivity, nor replace Gateway `allowedRoutes`.

**Security boundary:** The grant should permit only the exact source group/namespace and target kind/name needed. A `ReferenceGrant` permitting a Service reference does not grant Kubernetes API `get secrets` or application-level call rights; RBAC, NetworkPolicy, and authentication are still needed separately.

### 8.3 Namespace of the TLS certificate Secret

Gateway certificate references to a Secret in the **same namespace as the Gateway** are the common, least-surprising setup. If a design needs cross-namespace Secrets, check the API reference policy and **ReferenceGrant in the target Secret's namespace** (when supported), along with controller permissions; never assume a Gateway in `edge-gateway` can read arbitrary Secrets in `app-a`.

## 9. Comparing Ingress vs. Gateway API to pick the right tool

| Aspect | Ingress | Gateway API |
|---|---|---|
| API resource | `networking.k8s.io/v1, kind: Ingress` built in per Kubernetes version. | CRDs in `gateway.networking.k8s.io` must be installed. |
| Enforcing component | Ingress controller. | Gateway controller and corresponding dataplane. |
| Role separation model | `IngressClass` + Ingress; often relies on annotations/controller-specific configs. | `GatewayClass` (class), `Gateway` (listener/infra), `HTTPRoute` (routing), `ReferenceGrant` (reference authorization). |
| HTTP routing | Common host/path, TLS per controller. | Clearer separation across listener/`parentRefs`/host/path/filters. |
| Advanced protocols/routes | Mainly HTTP/HTTPS in core API; extended via controller. | Multiple Route kinds per CRD/version/controller; not always available. |
| Support scope | Each Ingress controller differs in annotations/features. | Must read **Gateway API conformance**, core/extended features, and controller docs. |
| Multi-tenancy | Achievable via namespaces/RBAC and controller conventions. | `allowedRoutes` and `ReferenceGrant` formalize part of linking permissions. |
| Deployment path | No Ingress CRD install needed, **still needs an Ingress controller**. | **Needs both CRDs and a Gateway controller** (plus infrastructure dataplane). |

Not every cluster using Ingress needs to migrate to Gateway API immediately. When replacing Ingress/controllers with Gateway API, plan migration of hosts/paths/TLS, auth policies, rewrites, rate limits, and old annotations; never translate YAML blindly assuming feature parity.

## 10. Diagnosing state across CRD → controller → dataplane → backend

### 10.1 Which conditions should you read?

Gateway API uses **status conditions** for controllers to report reconciliation state. A condition typically has:

- `type`: condition type (e.g., `Accepted`, `Programmed`, `ResolvedRefs`).
- `status`: `True/False/Unknown`.
- `reason`: short programmatic code per API/controller.
- `message`: human-readable summary for debugging.
- `observedGeneration`: spec generation reflected by the condition.
- `lastTransitionTime`: when the condition status last changed.

Never infer that an absent condition means `True`. If an object's `generation` exceeds `observedGeneration` in status, the controller **may not have processed the latest edit yet**.

| Object | Conditions/fields to read | Suggested failure area |
|---|---|---|
| `GatewayClass` | `status.conditions[type=Accepted]` | No controller accepts the class, `controllerName` mismatch, or class parameters rejected. |
| `Gateway` | `Accepted`, `Programmed`, `status.addresses` | Class/listener valid yet LB/proxy unprogrammed or no address assigned. |
| `Gateway.status.listeners[]` | `Accepted`, `ResolvedRefs`, `Programmed`, `Conflicted`, and `attachedRoutes` where present | Listener TLS ref error, port/hostname conflict, or zero routes attached. |
| `HTTPRoute.status.parents[]` | `parentRef`, `controllerName`, `Accepted`, `ResolvedRefs` | Parent/listener disallowed, non-intersecting host, wrong `backendRef`, or missing cross-ns grant. |
| `Service/EndpointSlice` | Selector, Service port, Ready endpoints | No backend Pods or wrong target port. |
| `Pod` | `Ready`, events, app logs | App image/probe/listener/resource failures. |

Depending on controller/version, available conditions and lag vary. Use **both `reason`/`message` and controller docs**, not just a single summary column in `kubectl get`.

### 10.2 Typical failure table

| Symptom | First layer to inspect | Appropriate action |
|---|---|---|
| `no matches for kind "Gateway"` | CRD/API version. | Check `api-resources`/CRDs, consult platform on compatible install; do not guess API versions. |
| `HTTPRoute` created, no parent status | Controller not reconciling, wrong class, route unwatched, or RBAC. | GatewayClass/controller logs per permissions, `parentRef`, generation. |
| GatewayClass `Accepted=False/Unknown` | `spec.controllerName` or controller mismatch. | Pick the official class provided by platform. |
| Gateway `Accepted=True` yet `Programmed=False` | LB/proxy/listener/infra unconfigured. | Gateway conditions, provider quotas, networking, controller logs/events. |
| Gateway has address yet client times out | DNS, firewall/LB, route to listener, TLS, or dataplane. | Test exact IP/port/Host from an authorized client network. |
| HTTPRoute `Accepted=False` | Gateway/listener mismatch, `allowedRoutes` rejected, invalid host/kind. | `ParentRefs`, `sectionName`, hostname intersection, listener policy. |
| HTTPRoute `ResolvedRefs=False` | Missing backend Service/port or missing ReferenceGrant. | Compare `backendRefs` with Service port, namespace, and grants in target namespace. |
| HTTP 404 from Gateway | No host/path route match or app returned 404. | Host header, listener hostname, route rules, response headers/logs. |
| HTTP 503 from Gateway | Unready backends, no endpoints, wrong `targetPort`, or proxy error. | Service selector, EndpointSlice, app listener, route status. |
| TLS Secret missing | `certificateRefs` fails to resolve. | Gateway listener status, Secret metadata in exact namespace. |
| Cert wrong hostname/expired | TLS verification failed. | SNI, SAN, cert expiry, chain, cert manager per permissions. |
| Cross-namespace route fails to attach | `allowedRoutes.namespaces` disallows it. | Gateway listener policy, namespace labels, route `parentRefs`. |
| Route to cross-namespace Service rejected | ReferenceGrant missing/wrong namespace/type. | Grant in Service's namespace, exact from/to group-kind-name. |
| Gateway has CRDs yet no controller | Objects have no reconciliation/dataplane. | Class `Accepted`/`Programmed`, actual controller implementation. |
| `kubectl port-forward svc/web` works yet Gateway fails | Port-forward bypasses Gateway proxy/route. | Test Gateway hostname/address and conditions directly. |
| Web Service Ready yet Gateway 404 | HTTP host/path/listener/route issue. | HTTPRoute accepted, Host header, Gateway listener. |
| Route Programmed per controller yet traffic fails | Status does not prove external network or app responses. | DNS/firewall/LB, HTTP test, and end-to-end monitoring. |
| Duplicate hostname across Routes | Conflict/precedence and hostname ownership. | Route match/attached status, controller docs, tenancy policy. |

### 10.3 Safe observation runbook

```bash
kubectl config current-context
kubectl api-resources --api-group=gateway.networking.k8s.io

kubectl get gatewayclass -o yaml
kubectl get gateway demo-gateway -n gateway-lab -o yaml
kubectl get httproute web-route -n gateway-lab -o yaml

kubectl get svc web -n gateway-lab -o yaml
kubectl get endpointslices -n gateway-lab \
  -l kubernetes.io/service-name=web -o yaml
kubectl get pods -n gateway-lab -l app=gateway-demo-web -o wide
kubectl get events -n gateway-lab --sort-by=.metadata.creationTimestamp
```

**You do not need to access secret payloads** to verify the HTTP Gateway lab. For HTTPS, avoid sharing `kubectl get secret -o yaml` outputs; metadata and safe certificate probes suffice for most debugging.

Many Gateway controllers expose Prometheus metrics, access logs, or admin endpoints. Command names and formats **are not uniform**; check only the controller actually installed on your cluster. Never try using an Envoy-specific debug tool on every implementation.

### 10.4 Eight-step failure triage workflow

1. **Right cluster?** Current context, namespace, manifest/GitOps source accurate?
2. **Does API have CRDs/versions?** Are `GatewayClass`/`Gateway`/`HTTPRoute` kinds served?
3. **Which controller is responsible?** GatewayClass `controllerName` and `Accepted`?
4. **Is Gateway programmed?** Listeners, addresses, `Programmed`, TLS refs, and controller events?
5. **Did Route attach?** `parentRefs`/`sectionName`, `allowedRoutes`, intersecting hostname, and `Accepted`?
6. **Did Refs resolve?** Backend Service name/port, ReferenceGrant, `ResolvedRefs`?
7. **Are backend and network healthy?** Ready Service/EndpointSlice, Pod listener, CNI/NetworkPolicy, LB/firewall?
8. **Did client send the right request?** DNS, IP, Host header/SNI, protocol/port, path, HTTP status, and application logs?

Never fix a "missing CRDs" error by restarting Nginx, nor fix "HTTPRoute missing ReferenceGrant" by opening all NetworkPolicies. Isolating the exact layer minimizes risk to other workloads.

## 11. Production operations: permissions, lifecycle, and upgrades

### 11.1 Multi-tier authorization

A common model:

- **Platform team:** installs Gateway API CRDs/controllers, manages GatewayClasses and shared infrastructure Gateways.
- **Gateway owner:** manages listeners, domains, TLS `certificateRefs`, and which namespaces may attach.
- **Application owner:** creates HTTPRoutes targeting their Services, editing paths/matches/filters within approved permissions.
- **Backend owner:** uses ReferenceGrant to authorize Service/Secret references from other namespaces when justified.
- **Security/SRE:** governs RBAC, namespace labels, certificates, metrics, audits, quotas, exposure, and rollbacks.

A user authorized to create HTTPRoutes in their namespace **must not automatically** be able to claim arbitrary hostnames on a public Gateway. `allowedRoutes`, namespace policies, hostname ownership, admission, and reviews must work together. Likewise, permissions to edit Services/Pods can alter app traffic even when Gateway/Route stay untouched.

### 11.2 CRDs and controllers must be upgraded as a pair

Before upgrading Gateway API versions or switching implementations:

1. **Inventory:** GatewayClasses, Gateways, HTTPRoutes, ReferenceGrants, other Route kinds, and extended/controller-specific features in use.
2. **Cross-check compatibility matrices:** Gateway API release, served/stored CRD versions, Kubernetes version, Gateway controller, and dataplane.
3. **Read migration notes:** changed fields, deprecated API versions, conformance profiles, and default behaviors.
4. **Test in staging:** verify all conditions, listeners, TLS, cross-ns attachment, and backend routing keep working.
5. **Manage upgrade order:** follow exact controller docs to avoid installing newer CRDs that an older controller cannot parse.
6. **Prepare rollback:** Helm/GitOps manifests, controller/chart, CRD conversion/storage plan, certs, and route ownership.
7. **Observe:** 4xx/5xx rates, TLS failures, route Programmed/Accepted, LB target health, and DNS.
8. **Never delete CRDs to "clean up"**: deleting a CRD deletes **all custom resources** of that kind cluster-wide, impacting multiple teams.

**Important:** deleting a controller is not merely stopping a Deployment; Gateway dataplanes/LBs may be altered or orphaned depending on installation mode. Conversely, reinstalling a controller does not guarantee automatic recovery of old addresses/routes if resources or secrets were deleted.

### 11.3 Conformance and controller support

Gateway API defines **Core**, **Extended**, or implementation-specific capabilities per spec version. A controller may pass conformance for one feature set without supporting every kind/feature.

Capabilities requiring explicit verification: HTTP header modification, redirects, URL rewrites, request mirroring, backend TLS policy, weighted routing, `GRPCRoute`, `TCPRoute`, `TLSRoute`, and extension filters. Do not apply a manifest using a filter merely because the `Gateway API CRD` accepts it. The Route may show `Accepted=False` or `ResolvedRefs=False` if unsupported.

For apps requiring advanced L7 features (JWT auth, WAF, rate limiting, canary header matching, observability), check exact controller docs/policy CRDs. Gateway API does not guarantee identical APIs or behaviors for every L7 solution.

### 11.4 TLS, DNS, and exposure are three separate problems

- **Gateway HTTPS listener:** declares where TLS terminates and `certificateRefs`.
- **Certificate provisioning:** cert-manager/internal PKI/cloud workflow; needs permissions, renewal, secrets, and expiry monitoring.
- **External DNS:** DNS records must point to the right Gateway address/hostname; Gateway API does not register DNS automatically unless an integration is deployed.
- **Network access:** firewalls, LoadBalancer type (public/private), VPNs, and security groups must allow intended sources.
- **Backend auth:** opening a gateway does not protect backend services from unauthorized calls.

Never disable client TLS verification to hide hostname/certificate errors; verify SAN/SNI/chain and proper certificate issuance.

## 12. Scenario exercises

### Scenario A — Cluster accepts Ingress yet does not recognize Gateway

A team has working Ingresses, yet `kubectl apply -f gateway-demo.yaml` fails with `no matches for kind Gateway`.

**Question:** Why doesn't the running Ingress controller solve this? Which team handles it?

**Hint:** Built-in Ingress resources and Ingress controllers do not automatically install Gateway API CRDs or deploy a Gateway controller. Inspect API groups/CRDs and ask the platform team to provide compatible CRDs and a controller.

### Scenario B — Gateway object exists yet has no address

A GatewayClass was created with a team-invented `controllerName`; the API accepted the YAML, yet the Gateway lacks `Programmed` status.

**Question:** Which prerequisite was satisfied and what is missing?

**Hint:** The API/CRD accepted the object, yet no controller accepted the class or configured a dataplane. Use an official GatewayClass managed by the platform instead of inventing a dummy class.

### Scenario C — Route has parentRef yet fails to attach

Gateway `shared-gateway` lives in `edge-gateway`; HTTPRoute lives in `app-a`. The Gateway listener uses `allowedRoutes.namespaces.from: Same`.

**Question:** Why can the Route show `Accepted=False` and where should the fix occur?

**Hint:** The listener accepts Routes only from the Gateway's namespace. The Gateway owner must allow `app-a` to attach in a controlled way, such as via a platform-managed Selector. Never use ReferenceGrant to replace listener `allowedRoutes`.

### Scenario D — Route attaches yet backendRef is invalid

HTTPRoute in `app-a` has `backendRef` to Service `shared-api` in `shared-backend`, yet reports `ResolvedRefs=False` even though the Service exists with the right port.

**Question:** Which resource is needed, where must it be created, and who should own it?

**Hint:** A ReferenceGrant in **namespace `shared-backend`** allowing HTTPRoutes from `app-a` to reference Service `shared-api`, granted by the backend owner as justified.

### Scenario E — HTTP 404 even though Gateway has an address

A client calls `http://<gateway-ip>/` directly; the listener and HTTPRoute require hostname `demo.gateway.example.test`.

**Question:** Is the Gateway broken?

**Hint:** The request likely lacks the matching Host header so it fails to match. Test with `curl --resolve` or Host header over the lab network, and inspect `HTTPRoute.status` and response logs before editing the Gateway.

### Scenario F — HTTPRoute port 80 while Service exposes 8080

Someone enters `backendRefs.port: 80` because the Nginx container listens on 80, while the Service declares `port: 8080, targetPort: http`.

**Question:** Where is the mistake?

**Hint:** HTTPRoute `backendRefs` uses the **Service port**, not `containerPort`. It needs `8080`; the Service maps that to Pod TCP/80.

### Scenario G — HTTPS listener has no certificate yet

Gateway `https:443` declares `certificateRefs.name: gateway-lab-tls`, yet the Secret does not exist yet.

**Question:** Does the controller issue a certificate automatically? What should you inspect?

**Hint:** It does not issue automatically per spec. Check Secret lifecycle, TLS config, Gateway listener `ResolvedRefs/Programmed`, and the organization's certificate issuance tooling.

### Scenario H — Gateway controller upgraded, old route returns 503

After a controller upgrade, CRDs remain, GatewayClass is Accepted, Gateway is Programmed, yet clients receive 503.

**Question:** Which signals reveal whether the issue is in the backend or controller capabilities?

**Hint:** HTTPRoute parent conditions/`ResolvedRefs`, Ready Service/EndpointSlices, controller logs, route filter compatibility, backend port, and request traces. Never assume `Programmed=True` guarantees every HTTP response succeeds.

### Scenario I — Multiple teams sharing a Gateway

A team wants every namespace to be able to attach any HTTPRoute to the public Gateway and pick any hostname.

**Question:** What are the risks and what policies are needed?

**Hint:** Hostname/route hijacking, unauthorized backend access, and conflicts with other systems. Restrict namespaces via `allowedRoutes`, govern namespace labels, enforce Route permissions, and review domain ownership.

## 13. Self-check questions

1. Why isn't `Gateway` recognized natively by the core Kubernetes API?
2. How do `Ingress` and Gateway API differ in CRD requirements?
3. What three separate roles do CRD, controller, and dataplane fulfill?
4. Does `kubectl apply` succeeding on an HTTPRoute guarantee HTTP requests work? Why?
5. What is the role of `GatewayClass.spec.controllerName`?
6. Why shouldn't you create a GatewayClass with a made-up `controllerName` when no implementation exists?
7. Is `GatewayClass` cluster-scoped or namespaced?
8. What scopes do `Gateway`, `HTTPRoute`, and `ReferenceGrant` have?
9. Why might `Gateway.status.addresses` be empty even when the Gateway object exists?
10. How does `Gateway.spec.listeners[].name` relate to `HTTPRoute.parentRefs[].sectionName`?
11. Does `HTTPRoute.backendRefs.port` target the Service port or `containerPort`?
12. What relationship must Gateway listener hostname and HTTPRoute hostnames have for the route to accept requests?
13. When a Route attaches to a Gateway in another namespace, where is attachment permission controlled?
14. When a Route's `backendRef` points to a Service in another namespace, in which namespace must the ReferenceGrant live?
15. Does `ReferenceGrant` automatically allow arbitrary Routes to attach to a Gateway?
16. How does `Accepted=True` differ from `Programmed=True`?
17. What does `ResolvedRefs=False` suggest?
18. What does `observedGeneration` inside a condition signify when debugging?
19. Does Gateway API automatically issue TLS certificates or register public DNS?
20. Why can hitting a Gateway IP without sending the right Host return 404?
21. Why does `kubectl port-forward svc/web` succeeding still not prove the Gateway route works?
22. When are `Gateway API Standard CRDs` insufficient for `GRPCRoute`/`TCPRoute`/filters?
23. Why is a Gateway controller compatibility matrix needed before upgrading CRDs?
24. What cluster-wide risk comes from deleting Gateway API CRDs?
25. Before using a GatewayClass in a lab, what exposure/cost/security questions must be checked?

**Answer hints:** (1) It is a custom resource defined by a CRD. (2) Ingress has a built-in API; Gateway API CRDs must be installed. (3) API schema/storage; controller reconciliation; dataplane traffic handling. (4) No; requires controller, programmed gateway, valid route/backend, and networking. (5) Selects the implementation/controller owning the class. (6) Nothing reconciles it. (7) Cluster-scoped. (8) Namespaced. (9) LB/address not yet provisioned or implementation-specific behavior. (10) Selects the exact listener. (11) Service port. (12) Must intersect and match the Host. (13) Gateway `allowedRoutes`. (14) Target Service's namespace. (15) No. (16) Spec accepted vs. dataplane configured. (17) Missing backend/certificate/ref, wrong port, or missing grant. (18) Which spec generation the controller observed. (19) Not by default. (20) Route/listener hostname mismatch. (21) Bypasses the Gateway proxy. (22) CRD/channel/controller-specific support varies. (23) Avoids breaking features or creating invalid configs. (24) Deletes all corresponding custom resources. (25) Approved class, public/private LB, quotas, identity, firewalls, policies, and controller ownership.

## References

- [Kubernetes: Gateway API](https://kubernetes.io/docs/concepts/services-networking/gateway/) — Gateway API context and controller role.
- [Gateway API: Overview](https://gateway-api.sigs.k8s.io/) — official docs, APIs, guides, and releases.
- [Gateway API: API Overview](https://gateway-api.sigs.k8s.io/concepts/api-overview/) — GatewayClass, Gateway, Route, and ReferenceGrant.
- [Gateway API: Getting Started](https://gateway-api.sigs.k8s.io/guides/) — deployment guides and controller options.
- [Gateway API: Specification](https://gateway-api.sigs.k8s.io/reference/spec/) — schemas and conditions by version.
- [Gateway API: Conformance](https://gateway-api.sigs.k8s.io/concepts/conformance/) — core/extended profiles/capabilities and real support levels.
- [Kubernetes: Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — Ingress resource and ingress controller requirement.
- [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/) — backend Services, ports, and load balancing.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — backend sets and readiness conditions.
- [Kubernetes: Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) — API extension mechanism, CRDs, and custom resource lifecycle.

## Conclusion

**Gateway API is a declarative API model, not a built-in proxy inside Kubernetes.** For routing to work, the cluster must **have the right CRDs/versions installed**, run a **Gateway controller accepting the GatewayClass**, and the controller must **program the dataplane** for the Gateway/listeners/HTTPRoutes. Beyond that, the data path still depends on **Gateway address, DNS, LB/firewall, TLS, Service, EndpointSlice, readiness, and the application**. Across multiple namespaces, `allowedRoutes` determines which Routes may attach to a Gateway, while `ReferenceGrant` authorizes eligible cross-namespace references to target resources. In operations, verify **CRD → GatewayClass `controllerName`/`Accepted` → Gateway listener/`Programmed` → HTTPRoute parent/`ResolvedRefs` → Service/Pod Ready → real request**, rather than treating `kubectl apply` output as proof that a service is published.
