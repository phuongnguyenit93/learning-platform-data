# Distinguishing Service, Ingress, and Gateway in Application Exposure

A Deployment has two healthy web Pods and a `ClusterIP` Service `web-api`. From another Pod inside the cluster, calling `http://web-api` returns data; however, users opening a browser from the Internet cannot access it. The operations team proposes three approaches: changing the Service to `LoadBalancer`, creating an `Ingress`, or migrating to **Gateway API**. They share the goal of bringing traffic to the application, yet **they are not three completely interchangeable resources**.

**Service** is a stable network access point to backends, typically Pods that change continuously. **Ingress** is a declarative API for **HTTP/HTTPS** ingress acceptance and routing rules to Services, but it requires an **Ingress controller** to enforce them. **Gateway API** is the next-generation routing API family, separating infrastructure resources (`GatewayClass`/`Gateway`) from route resources (`HTTPRoute`) along with route attachment authorization mechanisms. It also **requires an actual controller/implementation and dataplane**, not just YAML.

This lesson belongs to the **Ingress and Gateway** chapter of the Kubernetes module, continuing from Pod, Deployment, Service, DNS, networking, storage, scheduling, RBAC, and autoscaling. The focus is understanding **which layers are involved in exposing an application**, deploying and updating safely according to desired state, as well as observing and troubleshooting instead of confusing application, backend, DNS, or traffic ingress infrastructure errors.

After this lesson, you will be able to:

- Accurately distinguish the responsibilities of `Service`, `Ingress`, `IngressClass`, `GatewayClass`, `Gateway`, and `HTTPRoute`.
- Describe the request path from browser, DNS/TLS, and external load balancer to controller/dataplane, Service, EndpointSlice, and Pod.
- Choose `ClusterIP`, `NodePort`, `LoadBalancer`, Ingress, or Gateway API based on network and protocol requirements.
- Understand host/path matching, TLS termination, route attachment, namespace boundaries, and ReferenceGrant.
- Write illustrative manifests that work when **the cluster already has a suitable controller**, without assuming that installing an API object provisions a proxy system.
- Practice verifying a backend Service and then exposing it via Ingress or Gateway depending on the components **actually present** in the lab cluster.
- Analyze failures across DNS, external address, controller, `Accepted`/`Programmed`, `ResolvedRefs`, EndpointSlice, readiness, port, NetworkPolicy, and application layers.

## 1. Start with one question: where is the client?

When talking about "exposing an application," you must determine **who the client is and which network can reach the backend**:

| Client and requirement | Typically suitable access point | Is Ingress/Gateway strictly required? |
| --- | --- | --- |
| Pod A calls Pod B in the same cluster | `ClusterIP` Service and internal DNS | **No** |
| Pod in another namespace calls an internal API | Service FQDN + NetworkPolicy/authorization | **No** |
| Users on an enterprise network need a TCP service | Internal `LoadBalancer` Service or managed network mechanism | Not mandatory; depends on protocol |
| Internet browser needs `https://shop.example.com` | Ingress controller or Gateway implementation combined with IP/LB/DNS/TLS | **Usually yes**, an HTTP gateway layer |
| Multiple web apps share one IP, routing by hostname/path | Ingress or Gateway API `HTTPRoute` | **Suitable** |
| Non-HTTP custom TCP protocol | LB/NodePort Service or suitable Gateway API route when supported by implementation | **Standard HTTP Ingress is not suitable** |
| Database members need to discover individual Pods | Headless Service/StatefulSet DNS | Not replaced by HTTP Ingress |

**External access does not automatically mean the public Internet.** An Ingress controller or Gateway can be attached to an **internal** load balancer, open only to a VPN/VPC. Conversely, a `LoadBalancer` Service can expose an application to the Internet even when **there is no Ingress or Gateway API**.

### 1.1. High-level diagram

~~~mermaid
flowchart TD
    OUT["Client outside cluster"] --> DNS["Public/internal DNS<br/>depending on exposure scope"]
    DNS --> LB["Address/VIP/load balancer<br/>or node entrypoint"]
    LB --> EDGE["Ingress controller dataplane<br/>or Gateway dataplane"]
    EDGE --> SVC["Service: web-api:80"]
    IN["Client Pod inside cluster"] --> SVC
    SVC --> EP["EndpointSlice: Ready backends"]
    EP --> P1["Pod A: dynamic IP"]
    EP --> P2["Pod B: dynamic IP"]
~~~

This is a **conceptual layer diagram**. In real deployments, the LB may forward to the controller via NodePort/ClusterIP, the Gateway dataplane may run in Pods, on nodes, or in the cloud, and proxies may use endpoint information directly rather than every packet sequentially traversing a Service VIP. Do not enforce a rigid network diagram onto every controller.

### 1.2. Two different kinds of "stability"

- **Backend Service:** The Service name and ClusterIP are generally stable **over the lifetime of the Service**, even when backend Pods/IPs change.
- **External entry point:** A DNS name such as `shop.example.com` and the listener/address managed by Ingress/Gateway/LB. If the load balancer is recreated or changes IP, DNS and related infrastructure must be updated.

Service solves **backend selection**. Ingress/Gateway additionally solves **who and how external traffic is brought into those backends**. Neither layer guarantees by itself that the application is bug-free or that data is replicated.

## 2. Comparison table: Service, Ingress, and Gateway API

| Aspect | Service | Ingress | Gateway API |
| --- | --- | --- | --- |
| Nature | Kubernetes API object describing a Service and port/backends | Kubernetes API object describing HTTP(S) routing | **API family** comprising GatewayClass, Gateway, HTTPRoute, and other route types |
| Primary management unit | Access point and load balancing/backends | HTTP host/path rules to Services | Separates listener infrastructure from application routing |
| Base protocol | TCP/UDP/SCTP as supported by platform | **HTTP/HTTPS**; TLS termination per controller | HTTPRoute is common; other routes depend on channel/implementation and protocol |
| Typical backend | Pod endpoints from selector/EndpointSlice | Service name + **Service port** | HTTPRoute backendRef to **Service port** |
| Internal address | ClusterIP/headless or other types | Typically uses Services behind it | Typically uses Services behind it |
| External address | Possible via NodePort/LoadBalancer | Provided by **Ingress controller and infrastructure** | Provided by **Gateway implementation and infrastructure** |
| Host/path declaration | No HTTP routing by Host/path | `rules.host`/`http.paths` | HTTPRoute `hostnames`/`matches` |
| TLS | Service usually only forwards transport traffic; app/LB handles TLS | `spec.tls` references a Secret and controller implements it | Gateway listener has TLS configuration/certificateRefs when supported |
| Needs controllers beyond standard Kubernetes controllers? | Service dataplane: kube-proxy/CNI/cloud LB accordingly | **Yes, an Ingress controller** | **Yes, Gateway API CRDs and a Gateway controller** |
| Separation between infra and app teams | Mainly via RBAC, namespaces, processes | Has `IngressClass`, but routing authorization is more limited | Designed with GatewayClass/Gateway/HTTPRoute/ReferenceGrant for multi-team models |
| Observable status | Service/EndpointSlice, LB address | Ingress status and controller logs/events | Conditions on Gateway/Route; listener/status/addresses per implementation |

**Do not follow the rule "Gateway replaces Service."** In standard Gateway API HTTP architectures, `HTTPRoute` still sends traffic to a **Service**. The same is true for Ingress. They add a traffic-receiving and distribution layer **in front**, without replacing Service backend discovery.

### 2.1. Is the Ingress API still usable?

Ingress remains a familiar API supported across many clusters. However, the Ingress model has long been considered **relatively stable/feature-frozen**, while Gateway API is being developed to express richer routing scenarios and clearer authorization boundaries. This **does not mean all Ingress objects immediately stop working** or that migrating to Gateway API is always the right choice today.

When deciding to migrate, base your decision on the controller, Kubernetes/Gateway API versions, actually supported route types, operational capability, and the organization's migration process—not merely on the newer API name.

## 3. Service: access point and backend list, not an HTTP gateway

A typical `ClusterIP` Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-api
spec:
  type: ClusterIP
  selector:
    app: web-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

The application has Pods carrying the label `app=web-api`, and the container defines a port named `http`, for example `containerPort: 8080`. The EndpointSlice controller watches Pods and readiness conditions, and the Service dataplane then uses the eligible endpoints when forwarding traffic.

~~~text
Client: http://web-api:80
                 |
              Service
          port: 80/TCP
       targetPort: http
                 |
       Current EndpointSlice
          /              \
      Pod A:8080       Pod B:8080
~~~

### 3.1. Service name does not automatically select a Deployment of the same name

Service selector `app=web-api` selects **Pod labels**, not a Deployment named `web-api` by an automatic rule. If the Deployment has Pod label `app=web-server`, the Service selects no Pods and usually has no Ready endpoints even though the Service itself has a ClusterIP.

Different fields:

| Field | Role |
| --- | --- |
| `Deployment.spec.selector` | Identifies the group of Pods managed by the workload controller |
| `Deployment.spec.template.metadata.labels` | Attaches actual labels onto new Pods |
| `Service.spec.selector` | Selects backend Pods for the Service |
| `Service.spec.ports[].port` | Port used by **clients/Ingress/HTTPRoute** to call the Service |
| `Service.spec.ports[].targetPort` | Destination port on the Pod/backend |

**Ingress/Gateway backendRefs point to the Service port, not the Pod containerPort.** With a Service port 80 forwarding to Pod port 8080, Ingress or HTTPRoute uses **80**, not 8080 unless the Service actually exposes port 8080.

### 3.2. Service types and external exposure

| Type or form | Meaning | What must be checked |
| --- | --- | --- |
| `ClusterIP` | Internal VIP for the Service; the default choice | Reachability from Pods/clients inside the cluster |
| `NodePort` | Opens a configured port on nodes within network scope | Node routes, firewalls, port range, traffic policy |
| `LoadBalancer` | Requests LB infrastructure to provision an address/traffic path if a controller exists | IP/hostname, LB quota, network infrastructure, cost |
| `ExternalName` | DNS alias to an external name | Does not proxy HTTP; Host/SNI/certificate may require handling |
| Headless `clusterIP: None` | DNS for endpoint addresses, without a standard ClusterIP VIP | Client handles endpoint list directly; useful for StatefulSets |

**A `LoadBalancer` Service can certainly be exposed directly without an Ingress.** This is often appropriate for a TCP/UDP service or an application needing a dedicated listener. However, if 20 websites need to share a single IP and route by hostname/path, an HTTP Ingress/Gateway layer is usually more convenient.

### 3.3. A Service can have a VIP without Ready Pods

~~~text
Service web-api: 10.96.42.17:80
DNS web-api.demo.svc: resolves
EndpointSlice: no Ready endpoints
HTTP client: may time out or experience connection failure
~~~

**DNS success does not prove app success.** Check Pod readiness, EndpointSlice, Service selector, and port mapping before diving into Ingress/Gateway.

## 4. Ingress: a declarative HTTP route resource, not a self-running proxy

`Ingress` belongs to the `networking.k8s.io/v1` API. It describes HTTP(S) rules by hostname/path and certain TLS configurations, which a compatible **Ingress controller** then picks up and enforces.

An Ingress resource **does not spin up a proxy merely from running `kubectl apply`**. The cluster needs a controller/implementation such as Ingress NGINX, Traefik, HAProxy, a cloud-managed ingress controller, or an equivalent solution operated by the organization. Each implementation has its own capabilities and policies.

### 4.1. Minimal Ingress manifest by host/path

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web-ingress
spec:
  ingressClassName: REPLACE_WITH_INGRESS_CLASS
  rules:
    - host: web.demo.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-api
                port:
                  number: 80
~~~

This is a manifest **containing placeholders that must be replaced before applying**. The name `web.demo.test` is used for example/lab purposes, not a domain assigned to you.

Notes:

- `spec.ingressClassName` points to the IngressClass handled by the corresponding controller; it is not a node name or Deployment name.
- `rules[].host` is the HTTP hostname (Host header; with TLS it also relates to SNI/certificates), and **does not automatically create DNS records**.
- `pathType: Prefix` is a URL path matching type in the Ingress specification.
- `backend.service.name` selects a Service in the **same namespace as the Ingress** under the standard Service backend model.
- `backend.service.port.number: 80` is **Service port 80**; the Service continues forwarding to the Pod's targetPort.

### 4.2. IngressClass and controller are two separate concepts

`IngressClass` is a resource identifying an Ingress class and controller information:

~~~yaml
# Structure explanation only; DO NOT apply unless you own the controller
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: example-class
spec:
  controller: example.net/ingress-controller
~~~

Creating an `IngressClass` with an arbitrary `spec.controller` **does not install the corresponding controller**. The controller must exist, be configured to watch that class, and have an actual dataplane/entry point. A class can also be marked as default by an administrator; when an organization requires explicit class declarations, do not rely on an implicit default.

Pre-check commands:

~~~bash
kubectl get ingressclasses
kubectl get ingressclass CLASS_NAME -o yaml
~~~

If `Forbidden` is returned, note the RBAC limitation. If `No resources found`, **do not assume that merely applying Ingress YAML will serve traffic**. Check cluster documentation or ask the platform team to confirm which ingress controller is supported.

### 4.3. Host and PathType

| Field | Example | Key point |
| --- | --- | --- |
| `rules.host` | `shop.example.com` | Routes based on hostname sent by the client |
| `path: /api`, `pathType: Prefix` | `/api/orders` | Prefix match according to Ingress semantics (by path segments, not plain string prefix) |
| `path: /checkout`, `pathType: Exact` | `/checkout` | Exact path match |
| `pathType: ImplementationSpecific` | `/special` | Behavior depends on the IngressClass/controller |
| `defaultBackend` | Fallback Service | Handles requests not matching any rule if configured |

For `Prefix` and `Exact`, if multiple paths match, Kubernetes Ingress defines precedence for the **longest path**, and then `Exact` over `Prefix` when lengths tie. Advanced features such as URL rewrite, regex paths, rate limiting, IP allowlists, or sticky sessions are typically extended by controllers via custom annotations/CRDs; **there is no universal Ingress annotation valid across all controllers**.

**Core difference from Service:** Ingress understands hostname and HTTP path; a basic ClusterIP Service does not inspect the `Host` header or URL path to choose backends.

### 4.4. Two websites sharing one entry point

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shared-web-entry
spec:
  ingressClassName: REPLACE_WITH_INGRESS_CLASS
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web
                port:
                  number: 80
    - host: docs.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: docs-web
                port:
                  number: 80
~~~

This illustrative manifest assumes both Services `shop-web`/`docs-web` are in the **same namespace** as the Ingress, already exist, and have ready endpoints. DNS for both hostnames must point to the Ingress controller's actual entry point if clients want to reach them from outside the cluster.

### 4.5. TLS in Ingress

Ingress can declare TLS termination using a Secret:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web-https
spec:
  ingressClassName: REPLACE_WITH_INGRESS_CLASS
  tls:
    - hosts:
        - web.example.test
      secretName: web-example-tls
  rules:
    - host: web.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-api
                port:
                  number: 80
~~~

`web-example-tls` is an **expected Secret name**, not a certificate that has already been issued. In the standard model, a Secret of type `kubernetes.io/tls` needs valid `tls.crt`/`tls.key` entries and must belong to the Ingress's namespace. The controller must be configured to support TLS and a 443 listener; DNS/LB/firewall must allow it.

**TLS from client to Ingress does not automatically prove the Ingress → backend hop is encrypted.** If the backend Service uses HTTP port 80, internal connections may not use TLS. To achieve end-to-end TLS/mTLS or TLS to the backend, specific controller capabilities, certificates, trust stores, and security policies are required.

Do not commit private keys to Git, paste real certificates into lab examples, or pass `-k`/`--insecure` in test tools as a way to verify production HTTPS. To test TLS properly, verify the trust chain, SAN/hostname, expiration, and certificate management.

## 5. Where does an Ingress controller execute, and how does it receive traffic?

An Ingress controller typically has:

1. A **control plane** component watching Ingress/IngressClass, Service, and endpoint state.
2. A **data plane** component accepting HTTP(S) and forwarding to backends per rules.
3. One or more **Services/LoadBalancers/NodePorts/host networks** so external clients can reach the data plane.
4. Status/events/logs/metrics indicating whether the Ingress is processed or failing.

~~~mermaid
flowchart LR
    C["Browser"] --> D["DNS web.example.com"]
    D --> L["LB / ingress controller entrypoint"]
    L --> CTRL["Ingress dataplane: host/path/TLS"]
    CTRL --> S["Service web-api:80"]
    S --> P["Ready backend Pod:8080"]
    I["Ingress resource"] -.->|"Controller watches"| CTRL
    IC["IngressClass"] -.->|"Selects controller"| I
~~~

**Why does a `LoadBalancer` Service still appear in an Ingress architecture?** It may be the Service **in front of the Ingress controller itself**, exposing a shared set of listeners. Backend application Services behind it typically remain ClusterIP Services.

### 5.1. An Ingress resource is different from the controller's Service

| Object | Example | Meaning |
| --- | --- | --- |
| Application Ingress | `web-ingress` | Host/path rules to `web-api` |
| IngressClass | `public-web` | Configuration group/controller expected to handle the Ingress |
| Controller Service | `ingress-controller` of type LB/NodePort | Network entry point for clients to reach the data plane |
| Backend Service | `web-api` of type ClusterIP | Stabilizes connectivity to web Pods |

**Do not change backend Service `web-api` from ClusterIP to LoadBalancer just to "activate" Ingress.** If the controller already has a public entry point, exposing an additional LB for the backend can create an unintended attack surface.

### 5.2. Why can an Ingress have an empty address?

~~~bash
kubectl -n NAMESPACE get ingress INGRESS_NAME -o wide
kubectl -n NAMESPACE describe ingress INGRESS_NAME
~~~

An empty `ADDRESS` may occur because the controller has not updated status yet, the class is not handled, the controller is not running, or the implementation exposes traffic differently. **Do not assume an empty status field always proves there is no traffic path**, but inspect the controller and actual LB entry point.

If the infrastructure LB Service shows `EXTERNAL-IP: <pending>`, this is usually an LB provisioning/integration issue, **not necessarily a backend Pod selector error**.

## 6. Gateway API: separating ingress infrastructure and route declarations

Gateway API is a role-oriented resource family. In a basic HTTP example:

- `GatewayClass`: describes a **Gateway class** managed by a `controllerName`; cluster-scoped resource.
- `Gateway`: declares **listeners** such as HTTP:80 or HTTPS:443 and required address/infrastructure; namespaced resource.
- `HTTPRoute`: declares hostname, path, filters, and backend routing for HTTP; namespaced resource.
- `ReferenceGrant`: authorizes certain **cross-namespace references** from Gateway API resources to backend/target objects in another namespace, following the ReferenceGrant protection model.
- `Service`: still typically the backend referenced by HTTPRoute.

Gateway API CRDs and an **actual Gateway controller** must be installed/managed on the cluster. A cluster with basic Kubernetes APIs **does not necessarily have Gateway API CRDs installed**.

~~~mermaid
flowchart TB
    GC["GatewayClass<br/>controllerName: implementation"]
    G["Gateway<br/>HTTP/HTTPS listeners"]
    R1["Shop team's HTTPRoute"]
    R2["Billing team's HTTPRoute"]
    S1["Service shop-web"]
    S2["Service billing-api"]
    CL["Client"] --> G
    GC -->|"Selects implementation"| G
    R1 -->|"parentRefs / attach"| G
    R2 -->|"parentRefs / attach"| G
    R1 -->|"backendRefs"| S1
    R2 -->|"backendRefs"| S2
~~~

The diagram uses arrows from route → Gateway to depict **route attachment** to a listener, not that requests flow backwards from the application to the Gateway. In the data plane, the client enters through the listener and is routed according to accepted HTTPRoutes to the backend.

### 6.1. GatewayClass does not spawn a Gateway on its own

An illustrative resource:

~~~yaml
# Shape example; controllerName is FAKE, do not apply
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: example-managed
spec:
  controllerName: example.net/gateway-controller
~~~

Declaring a class **does not install a controller**. A compatible controller must watch and reconcile GatewayClass/Gateway/Route. Administrators pick an existing class in the cluster or install an implementation via infrastructure procedures—**do not create a fake GatewayClass on a shared cluster to complete a lab**.

Verification:

~~~bash
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl get gatewayclass GATEWAY_CLASS_NAME -o yaml
~~~

If the API reports `the server doesn't have a resource type "gatewayclasses"` or `no matches for kind`, CRDs may not be installed. If it reports `Forbidden`, CRDs may exist but you lack permissions; **do not equate these two states**.

### 6.2. Gateway declares listeners and route attachment permissions

Example of an HTTP Gateway accepting HTTPRoutes only from the same namespace:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
spec:
  gatewayClassName: REPLACE_WITH_GATEWAY_CLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: gateway.demo.test
      allowedRoutes:
        namespaces:
          from: Same
        kinds:
          - kind: HTTPRoute
~~~

`gatewayClassName` must match a GatewayClass **supported by a controller**. `listeners[]` describes where traffic is received; `hostname` restricts matching hostnames. `allowedRoutes` specifies which Routes may attach to the listener—in this example restricted to the **same namespace** and kind `HTTPRoute`.

**A Gateway YAML alone does not prove a working public IP/HTTP listener exists.** The controller must also reconcile, create/configure the data plane, address or LoadBalancer per implementation, update status, and ensure network reachability.

### 6.3. HTTPRoute declares host/path and backend

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-web-route
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: http
  hostnames:
    - gateway.demo.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web-api
          port: 80
~~~

Here:

- `parentRefs.name` is the **Gateway** to which the Route wants to attach (defaults to the same namespace if namespace is omitted).
- `sectionName: http` selects the listener named `http` on the Gateway.
- `hostnames` requires an intersection between the route hostname and the listener hostname.
- `matches.path` defines how HTTP paths are matched.
- `backendRefs.name: web-api` is the backend Service in the same namespace as the Route unless a namespace is explicitly specified.
- `backendRefs.port: 80` is the **Service port**, not port 8080 on the Pod.

**Gateway and HTTPRoute are separate yet must be compatible.** Creating only an HTTPRoute does not create a Gateway; creating only a Gateway does not create an HTTPRoute for a backend. A Route can be rejected from attaching or have invalid references even though the manifest was accepted by the API server.

### 6.4. Ingress vs. HTTPRoute: differences in authorization model

Ingress usually bundles host/path and certain TLS configs into **a single object**. Gateway API separates them:

| Responsible team | Gateway API resource | Governance scope |
| --- | --- | --- |
| Platform/network operator | `GatewayClass` | Implementation selection, policy, and controller capabilities |
| Infrastructure/ingress admin team | `Gateway` | Listeners, ports, hostnames, TLS certificate refs, route attachment |
| Application owner | `HTTPRoute` | Host/path, backends, filters, weights, and permitted app rules |
| Target namespace owner | `ReferenceGrant` when needed | Approving certain cross-namespace references |

This is a **separation-of-concerns model supported by the API**, which does not automatically provide complete security. RBAC, admission policies, and controller enforcement must still be configured properly.

## 7. allowedRoutes and ReferenceGrant: two different permissions

This detail is easy to confuse when using Gateway API across multiple namespaces.

**`Gateway.spec.listeners[].allowedRoutes`** controls **which Routes are allowed to attach to the listener**. **`ReferenceGrant`** is used to authorize **certain cross-namespace references** (for example, an HTTPRoute in namespace `web` referencing a Service in namespace `backend`).

### 7.1. Route in another namespace attaching to a Gateway

Example of a Gateway in namespace `edge` accepting HTTPRoutes from namespaces selected by label:

~~~yaml
# Listener spec snippet, not a complete Gateway manifest
listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            expose-through-gateway: "true"
~~~

Namespaces bearing the matching label can attach HTTPRoutes to the Gateway, **provided other conditions are also met**. Allowing attachment **does not automatically grant the route permission to reference a Service in a third namespace**.

Do not set `allowedRoutes.namespaces.from: All` on a public Gateway just to "make it work easily" without route review workflows, hostname governance, security policies, and RBAC. Route attachment permissions affect exposure surface and hostname contention.

### 7.2. HTTPRoute referencing a Service cross-namespace

Suppose an HTTPRoute in namespace `frontend` wants to send traffic to Service `orders-api` in namespace `backend`:

~~~yaml
# Snippet in HTTPRoute.spec.rules[].backendRefs[]
backendRefs:
  - name: orders-api
    namespace: backend
    port: 80
~~~

Typically, the **owner of the backend namespace** needs to grant a suitable `ReferenceGrant`. Structural example:

~~~yaml
# Illustrative only; check cluster CRD for ReferenceGrant API version
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-frontend-route
  namespace: backend
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: frontend
  to:
    - group: ""
      kind: Service
      name: orders-api
~~~

**Do not apply this sample if the cluster does not support `v1beta1`**; served versions of Gateway API CRDs can vary by installation. Check available resources/served versions and controller documentation first. The main lab **does not require a cross-namespace ReferenceGrant**.

In the example, the ReferenceGrant must be created in the **target namespace `backend`**. It allows HTTPRoutes from the specified source group/namespace to reference the corresponding Service; it is not a general RoleBinding for HTTP clients and **does not replace `allowedRoutes`**.

### 7.3. Two independent authorization stages

~~~text
HTTPRoute in namespace frontend
        |
        | parentRefs to Gateway in namespace edge
        v
Does Gateway listener allowedRoutes allow attach?
        |
        | If allowed
        v
HTTPRoute backendRefs to Service in namespace backend
        |
        | Does backend namespace owner provide a matching ReferenceGrant?
        v
Route references can be accepted and programmed
~~~

Beyond these permissions, the controller must still check `kind`, port, hostname, policy, backend existence, and implementation constraints; status conditions are an essential observation source.

## 8. Status and conditions: API acceptance does not mean a running route

### 8.1. For Ingress

~~~bash
kubectl -n NAMESPACE get ingress
kubectl -n NAMESPACE describe ingress INGRESS_NAME
kubectl -n NAMESPACE get ingress INGRESS_NAME -o yaml
~~~

Inspect `spec.ingressClassName`, `rules`, `tls`, and `status.loadBalancer.ingress` if updated by the controller. The Ingress API lacks the same deeply standardized route/listener condition model as Gateway API; for many controllers, implementation-specific logs/events are essential evidence.

### 8.2. For Gateway API

~~~bash
kubectl -n NAMESPACE get gateways.gateway.networking.k8s.io
kubectl -n NAMESPACE describe gateway GATEWAY_NAME
kubectl -n NAMESPACE get gateway GATEWAY_NAME -o yaml
kubectl -n NAMESPACE get httproutes.gateway.networking.k8s.io
kubectl -n NAMESPACE describe httproute ROUTE_NAME
kubectl -n NAMESPACE get httproute ROUTE_NAME -o yaml
~~~

Possible statuses include:

| Resource | Notable condition/field | Interpretation |
| --- | --- | --- |
| GatewayClass | `Accepted` when reported by implementation | Whether the class is accepted by the controller |
| Gateway | `Accepted`, `Programmed` | Whether the Gateway is accepted and the data plane has been programmed per controller |
| Gateway | `status.addresses`, `status.listeners` | Addresses and listener status if provided by implementation |
| HTTPRoute | `status.parents[].conditions`, `Accepted` | Whether the Route is accepted to attach to the corresponding Gateway/listener |
| HTTPRoute | `ResolvedRefs` | Whether backend/filter/target references resolve validly |

A Route can be created successfully by the API server yet show `Accepted=False` because the listener disallows attach, or `ResolvedRefs=False` because the backend does not exist or lacks a ReferenceGrant. A Gateway can be `Accepted=True` while `Programmed=False` because the controller has not provisioned the dataplane yet.

**Standardized conditions do not replace real dataplane verification:** DNS may not point correctly yet, a firewall may block traffic, the LB may be unreachable, or the backend application may not be Ready.

### 8.3. Unavailable or empty status

Some statuses may appear late due to reconciliation, or vary by version/controller/supported capabilities. Do not hardcode production scripts to array index `conditions[0]` or look solely at the `ADDRESS` column. Read conditions by `type`, the corresponding `parentRef`/listener relationship, and update timing.

## 9. TLS, DNS, and published addresses: three separate tasks

To let users access `https://shop.example.com`, at minimum you must coordinate:

1. **DNS:** `shop.example.com` must resolve to an entry point IP/hostname reachable by clients.
2. **Networking:** appropriate 443 listener, LB/routes/firewalls/security groups/NetworkPolicy.
3. **TLS:** certificate with valid SAN/hostname, protected private key, trust chain, and rotation.
4. **Routing:** host/path mapped to the right backend Service.
5. **Backend health:** Service has Ready EndpointSlices/Pods and the application actually responds.

### 9.1. DNS is not created by Ingress/Gateway by default

~~~text
Ingress/Gateway declares host: shop.example.com
                |
                v
Controller configures listener/route
                |
                X
     Public DNS is not necessarily created
~~~

Some clusters use external-dns or cloud integrations to manage DNS automatically, but that is an **additional component** requiring its own permissions, domain/zone configuration, and policies. Do not assume applying an Ingress/HTTPRoute means DNS records are ready.

### 9.2. TLS in Ingress and Gateway sits in different configuration places

Ingress typically references `spec.tls[].secretName`. Gateway API can place TLS termination on the **Gateway listener**:

~~~yaml
# Gateway spec.listeners[] snippet; HTTPS illustration only,
# requires a suitable Secret and Gateway controller
listeners:
  - name: https
    protocol: HTTPS
    port: 443
    hostname: shop.example.com
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: shop-tls
    allowedRoutes:
      kinds:
        - kind: HTTPRoute
~~~

Here `shop-tls` is an example TLS Secret name that must be provided according to Gateway API and controller namespace/reference rules. **Do not create a fake TLS Secret containing a real private key in a repository.** If `certificateRef` resides in another namespace, cross-namespace reference rules and appropriate ReferenceGrants must be reviewed.

TLS termination at the listener lets the controller read HTTP and apply HTTPRoutes. If the application requires TLS further to the backend, **backend TLS** and appropriate certificates/trust must be designed according to version/implementation capabilities; client → Gateway TLS does not automatically mean Gateway → Pod TLS.

### 9.3. Is port 80 redirect to HTTPS enabled by default?

No. A route/filter/annotation or controller configuration may be required for HTTP→HTTPS redirects, depending on Ingress/Gateway API and the implementation. Do not assume merely adding `tls` will consistently redirect all HTTP requests to HTTPS.

With Gateway API, redirects can often be expressed via the HTTPRoute `RequestRedirect` filter when supported by the controller. With Ingress, many solutions use controller-specific annotations/policies; **do not copy annotations from controller A to controller B** without verification.

## 10. Advanced routing decisions

### 10.1. Host and path

In a web application, you might want:

~~~text
shop.example.com/            → storefront Service
shop.example.com/api/        → orders-api Service
docs.example.com/            → docs-web Service
~~~

Ingress has `rules[].host` and `paths[]`. Gateway API `HTTPRoute` uses `hostnames` and `matches`; multiple routes can attach to a shared listener when permitted. Both require backend Services with proper ports/endpoints and a controller supporting the route.

### 10.2. Weighted traffic splitting

A Gateway API HTTPRoute can express distribution across two backends:

~~~yaml
# Illustrative HTTPRoute.spec.rules[] snippet;
# both Services must exist and the route must be accepted
rules:
  - matches:
      - path:
          type: PathPrefix
          value: /
    backendRefs:
      - name: shop-stable
        port: 80
        weight: 90
      - name: shop-canary
        port: 80
        weight: 10
~~~

Weights express **relative proportions** for the controller to distribute according to implementation semantics. They **do not guarantee an exact 90/10 split of requests in every time window**, especially with low traffic, keep-alive, session affinity, and retry behavior. Ingress controllers typically have their own canary configuration mechanisms, with no single universal canary annotation across all Ingresses.

### 10.3. Filters and policies

HTTPRoute can support filters such as redirect, rewrite, or header addition/removal depending on the Gateway API/controller feature set. The Ingress API has a smaller core routing scope and typically relies on controller annotations/CRDs to configure these features.

**Do not blindly assume every controller supports every filter.** Check conformance/capabilities, status conditions, versions, and implementation documentation. In particular, an incorrect path rewrite filter can cause the backend to receive a URL different from application logic, resulting in hard-to-trace 404 errors.

### 10.4. Who holds exclusive rights to a hostname?

In a multi-team cluster, two routes claiming `shop.example.com` may contend if listener/namespace configurations allow it. Gateway API specifies precedence/attachment rules, while actual behavior also depends on route kind, listener, hostname match, creation timing, and status.

**Do not use manifest apply order as a hostname ownership mechanism.** Establish host/domain allocation workflows, namespaces, RBAC, allowedRoutes, and reviews of attached routes. Inspect `status.parents`, `listeners`, and controller events when a route does not receive expected traffic.

## 11. Application exposure security: a created route is not automatically protected

Ingress/Gateway opens an additional **access surface**. Separate security layers:

| Layer | Tool/mechanism | What needs protection |
| --- | --- | --- |
| Kubernetes API | RBAC, admission policies | Who can create/modify Ingress, Gateway, HTTPRoute, Secret |
| Route attachment | IngressClass, Gateway allowedRoutes, ReferenceGrant | Which listener/backend an app team can attach to |
| Network | LB/firewall, security groups, NetworkPolicy | Which client sources and Pods can send traffic |
| TLS | Certificate manager, Secret/KMS, trust store | Confidentiality and endpoint identity |
| HTTP application | Authentication, authorization, WAF/rate limiting if present | Which users can read/write data |
| Operations | Audit, access logs, metrics, incident response | Who changed routes and detecting anomalous traffic |

**RBAC `get services` is not permission to call an HTTP Service.** RBAC controls the API server; network access and business authorization must be designed separately. A ClusterIP Service behind an Ingress can still be called directly by internal Pods if NetworkPolicy/application auth does not restrict it.

### 11.1. Be careful with Host/SNI and wildcards

A listener `hostname: "*.example.com"` can cover a broader scope than a single hostname. Do not let arbitrary namespaces attach routes to a wildcard/public listener without proper authorization and host ownership policies.

A wildcard TLS certificate also does not mean a Route is permitted to use every subdomain. Separate **permission to use a certificate**, **permission to declare a hostname**, and **permission to attach a backend**.

### 11.2. TLS Secrets must be protected

Private keys are typically provided via Kubernetes Secrets or an integrated secret manager. Do not treat Base64-encoded Secret data as secure encryption, and do not print keys into logs/tickets. Grant Secret read/write permissions only to the controller and necessary principals, and verify encryption at rest, rotation, and backups per policy.

### 11.3. Reverse proxy headers must be trusted conditionally

When an app sits behind a proxy, client IP/scheme may be passed via `X-Forwarded-For`, `X-Forwarded-Proto`, or `Forwarded`. If the backend blindly trusts every header sent by an external client, an attacker can spoof an IP or scheme.

Configure a **trusted proxy chain**, normalize/overwrite headers at the trusted boundary, and verify actual source IP conditions. `externalTrafficPolicy`, NAT, and LB infrastructure also determine whether client IP preservation works at the transport layer.

## 12. Rolling updates, readiness, and graceful shutdown still determine availability

Externally, users may call a stable hostname through Ingress/Gateway. Behind the scenes, however:

1. Deployment creates a new Pod and waits for readiness.
2. EndpointSlice publishes currently Ready backends.
3. Ingress/Gateway dataplane updates backend configuration per controller.
4. Old Pods enter termination and stop receiving new traffic per policy.
5. Clients must handle closed/timed-out connections and retry appropriately.

~~~mermaid
flowchart LR
    C["Client https://shop.example.com"] --> EDGE["Ingress/Gateway listener"]
    EDGE --> S["Service shop-web"]
    S --> OLD["v1 Pod still Ready"]
    S --> NEW["v2 Pod now Ready"]
    D["Deployment rollout"] -.-> OLD
    D -.-> NEW
~~~

Service/Ingress/Gateway does not automatically:

- Transfer an existing TCP connection from a dying Pod to a new Pod without data loss.
- Make a readiness probe accurate if the application misdeclares it.
- Preserve login sessions stored only in Pod RAM when a Pod is replaced.
- Guarantee idempotency for a retried payment POST.
- Guarantee that a database has proper replication or leader election.

### 12.1. Why can 502, 503, or 504 appear?

Exact meanings depend on the proxy/controller, but commonly:

| Code or symptom | Isolation direction |
| --- | --- |
| **404** | Host/path did not match any route, or the backend actually returned 404 |
| **502** | Proxy could not get a valid response from upstream; connection reset, protocol/TLS mismatch |
| **503** | No available backend, upstream unready, or rejected by controller |
| **504** | Gateway/upstream timeout per proxy policy |
| **TLS certificate mismatch** | DNS/SNI/hostname/certificate SAN or TLS listener misconfigured |
| **Connection refused/timeout** | LB/listener/firewall/NetworkPolicy/dataplane or app listener |

**Do not attribute a failure to a single component using only a status code.** Determine whether the response was generated by the proxy or the backend, and correlate request IDs, access logs, and backend logs to locate the failing layer.

### 12.2. Timeouts and retries per business semantics

Ingress/Gateway may offer timeout/retry policies, but **defaults and configuration capabilities vary**. Retrying HTTP GET is usually much safer than retrying operations with side effects; for payments or writes, clients/proxies need idempotency keys and proper semantics.

Do not set large timeouts just to "fix" a hanging application. Compare timeouts across client, LB, Gateway/Ingress, backend Service, and dependencies, while measuring actual latency.

## 13. Foundational lab: build a backend Deployment + Service before exposing externally

Every Ingress/Gateway option depends on a working backend. Thus, the lab begins with **two simple HTTP Pods and one ClusterIP Service**, then creates a client Pod to verify internal DNS, Service, and EndpointSlice. The Ingress and Gateway parts are **two optional branches** based on available controllers/CRDs.

**Safety scope:** lab cluster, dedicated namespace `edge-lab`, no changes to Node labels/taints, firewalls, real DNS systems, system ConfigMaps/Secrets, or cluster-wide controllers. Do not create real certificates or use sensitive data. If Ingress/Gateway infrastructure is missing, record **BLOCKED for that branch** instead of installing controllers outside established procedures.

### 13.1. Check context and permissions

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace edge-lab
~~~

If the namespace does not exist yet, the last command may return `NotFound`. If the namespace already exists and does not belong to you, **do not delete or reuse it**. Create the namespace only after confirming the lab cluster and permitted scope:

~~~bash
kubectl create namespace edge-lab
kubectl auth can-i create deployments -n edge-lab
kubectl auth can-i create services -n edge-lab
kubectl auth can-i create pods -n edge-lab
kubectl auth can-i create pods/exec -n edge-lab
kubectl auth can-i get endpointslices.discovery.k8s.io -n edge-lab
kubectl auth can-i create ingresses.networking.k8s.io -n edge-lab
~~~

If you lack permission to create a namespace, use a lab namespace assigned by your administrator and **update the namespace name consistently across all commands/manifests**. Do not escalate RBAC to bypass checks.

### 13.2. Two-replica HTTP backend manifest

Save file `demo-web.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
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
              set -eu
              mkdir -p /work/www
              printf 'hello-from=%s\n' "$HOSTNAME" > /work/www/index.html
              exec httpd -f -p 8080 -h /work/www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: work
              mountPath: /work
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
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: work
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
spec:
  type: ClusterIP
  selector:
    app: demo-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Deployment commands:

~~~bash
kubectl -n edge-lab apply -f demo-web.yaml
kubectl -n edge-lab rollout status deployment/demo-web --timeout=180s
kubectl -n edge-lab get deployment,pods,services -o wide
~~~

**Configuration purpose:**

- Two Pods run BusyBox `httpd` on **8080**, serving simple HTML containing the Pod hostname.
- Service `demo-web` selects label `app=demo-web`, opens **port 80**, and forwards to named targetPort `http`.
- `readinessProbe` polls HTTP on the application port; unready backends are normally excluded as endpoints.
- `emptyDir` holds test content and `fsGroup: 10001` supports write permissions for the non-root UID via kubelet volume ownership.
- The container does not need a Kubernetes API token; it does not run as root and adds no unnecessary Linux capabilities.
- During rollout, `maxSurge: 1` may require capacity for a third Pod; the cluster must have sufficient resources.

If the cluster enforces Pod Security Admission, registry policies, or different image mirror requirements, the manifest may be blocked. Document the reason clearly; do not bypass production policies just to make the lab Ready.

### 13.3. Inspect Service, Pods, and EndpointSlice

~~~bash
kubectl -n edge-lab get service demo-web -o wide
kubectl -n edge-lab get service demo-web \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
kubectl -n edge-lab get pods -l app=demo-web -o wide
kubectl -n edge-lab get pods -l app=demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
kubectl -n edge-lab get endpointslices \
  -l kubernetes.io/service-name=demo-web -o yaml
~~~

`get endpointslices` requires RBAC permission to read `endpointslices.discovery.k8s.io`. If permission is missing, do not treat that as a Service error; check `kubectl -n edge-lab describe service demo-web` or ask the platform team for the necessary details.

Record `spec.clusterIP`, Pod UID/IP list, and endpoint addresses. Pod IPs/UIDs may change during a rolling update, whereas the Service name/ClusterIP normally stays unchanged unless the Service is deleted/recreated.

### 13.4. Create a client Pod and test ClusterIP over the cluster network

Save `demo-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-client
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl -n edge-lab apply -f demo-client.yaml
kubectl -n edge-lab wait --for=condition=Ready pod/demo-client --timeout=120s
kubectl -n edge-lab exec demo-client -- nslookup demo-web
kubectl -n edge-lab exec demo-client -- wget -qO- http://demo-web/
~~~

Expect `nslookup` to resolve the Service name and `wget` to receive output similar to:

~~~text
hello-from=demo-web-<pod-suffix>
~~~

This is only a **placeholder**; the actual hostname string depends on the Pod. Test a few times using **multiple connections**:

~~~bash
kubectl -n edge-lab exec demo-client -- sh -c \
  'for n in 1 2 3 4 5; do wget -qO- http://demo-web/; done'
~~~

Do not expect every call to hit a different Pod or an exact 50/50 split. Services typically balance traffic per flow/connection depending on the dataplane and connection handling.

**Foundational PASS:** backend Pods are Ready, Service has a ClusterIP, EndpointSlice matches if viewable, and the in-cluster client resolves and receives an HTTP response. If this step fails, **do not deploy Ingress/Gateway to mask a backend error**; fix the underlying layer first.

### 13.5. Service remains stable while Pods change

~~~bash
kubectl -n edge-lab get pods -l app=demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
kubectl -n edge-lab rollout restart deployment/demo-web
kubectl -n edge-lab rollout status deployment/demo-web --timeout=180s
kubectl -n edge-lab get pods -l app=demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
kubectl -n edge-lab get service demo-web \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
kubectl -n edge-lab exec demo-client -- wget -qO- http://demo-web/
~~~

**Expected:** New Pod UIDs appear after restart; IPs may change or happen to be reused; Service ClusterIP **does not change**. Clients continue calling `http://demo-web/` without updating Pod addresses. This is the prerequisite allowing Ingress/HTTPRoute to point to a stable Service.

## 14. Ingress lab: run only when an Ingress controller exists

This section **does not install an Ingress controller**. If the cluster does not support a managed IngressClass, record `BLOCKED: no supported Ingress controller` and skip to the Gateway section if available.

### 14.1. Check available IngressClass/entry point

~~~bash
kubectl get ingressclasses
kubectl auth can-i create ingresses.networking.k8s.io -n edge-lab
~~~

Select only a class designated by the platform team for **lab workloads**; record the class name and how to reach the controller entry point. An existing class **is not absolute proof that a controller is still running**.

If the cluster has multiple classes, do not test classes randomly to claim a public hostname. If you lack permission to list classes, ask an administrator to confirm the permitted class and scope.

### 14.2. Ingress manifest routing to the lab Service

Save `demo-ingress.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-ingress
spec:
  ingressClassName: REPLACE_WITH_INGRESS_CLASS
  rules:
    - host: ingress.demo.test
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

Replace `REPLACE_WITH_INGRESS_CLASS` with a permitted IngressClass name. `ingress.demo.test` is a **lab** hostname under the reserved `.test` domain; it has no public DNS. This section tests HTTP only in a lab environment; HTTPS requires a Secret/certificate and dedicated listener approved by infrastructure.

~~~bash
kubectl -n edge-lab apply -f demo-ingress.yaml
kubectl -n edge-lab get ingress demo-ingress -o wide
kubectl -n edge-lab describe ingress demo-ingress
kubectl -n edge-lab get ingress demo-ingress -o yaml
~~~

**Conditional expectation:** the controller watches the Ingress with the right class, programs the host/path route to Service `demo-web:80`, and provides an entry point per the cluster's model.

If Ingress status `ADDRESS` is empty, inspect controller/class, LB/Service entry point, and Events. Do not add a NodePort or modify public DNS to force an address.

### 14.3. Test HTTP Host without creating real DNS

**Option A — from a client able to reach the controller entry point.** When infrastructure provides an IP or hostname actually reachable from the test network:

~~~bash
# Run on a machine with curl; replace REACHABLE_INGRESS_ADDRESS with the provided address
curl -H 'Host: ingress.demo.test' http://REACHABLE_INGRESS_ADDRESS/
~~~

Expect response `hello-from=...`. If the entry point is HTTPS-only or the controller enforces a redirect policy, use an appropriate HTTPS test method with a **trusted certificate**—do not declare failure just because HTTP:80 is disallowed.

**Option B — port-forward to the actual Ingress controller Service.** Use only when the platform team specifies the exact namespace/Service name and you have permission:

~~~bash
# Terminal 1: Controller Service name is a placeholder, NOT the demo-web backend
kubectl -n CONTROLLER_NS port-forward svc/CONTROLLER_SERVICE 18080:80
~~~

In a second terminal:

~~~bash
curl -H 'Host: ingress.demo.test' http://127.0.0.1:18080/
~~~

Notes:

- Port-forwarding to the **controller Service** lets you test part of the routing path through the **controller dataplane**.
- It **does not test public DNS, firewalls, or external load balancers**, since traffic travels over a Kubernetes API port-forward tunnel.
- The controller Service may not use port 80; check the actual port first rather than copying commands blindly.
- `kubectl port-forward svc/demo-web` only tests the backend Service/Pods over a tunnel, **not that the Ingress route works**.

### 14.4. Results to record

| Observation | Meaning |
| --- | --- |
| Ingress object created | API accepted the YAML |
| Correct IngressClass and controller processed it | System is capable of configuring routing |
| Request with right Host to entry point returns `hello-from` | Traffic flows through Ingress to backend |
| Non-matching host/path returns fallback/404 per controller | Controller enforces rules; exact status code depends on implementation |
| Service `demo-web` remains ClusterIP | Ingress does not require backends to become LoadBalancer |
| Gateway API was not used in this branch | No need to create GatewayClass/Gateway/HTTPRoute for Ingress to work |

**Do not claim PASS external exposure** if you only tested via port-forward. Record **PASS controller routing, EXTERNAL PATH NOT TESTED** if real LB/DNS was not traversed.

## 15. Gateway API lab: run only when CRDs and a compatible controller exist

This branch is **independent of Ingress** and uses a different hostname `gateway.demo.test` to avoid route conflicts. You do not need to delete the Ingress first if infrastructure permits both and they have separate entry points.

### 15.1. Check whether Gateway API is installed

~~~bash
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl auth can-i create gateways.gateway.networking.k8s.io -n edge-lab
kubectl auth can-i create httproutes.gateway.networking.k8s.io -n edge-lab
~~~

Possibilities:

- API reports **no resource type**: Gateway API CRDs may not be installed; stop this branch.
- API reports **Forbidden**: missing RBAC; no basis to conclude CRDs are missing.
- GatewayClass exists but is not `Accepted`, or has no controller/entry point: requires infrastructure team action.
- Approved GatewayClass exists for the lab namespace: you can proceed.

**Do not install CRDs, a Gateway controller, open a public LB, or modify cluster-wide GatewayClasses** just to finish the lab.

### 15.2. Gateway + HTTPRoute manifest in the same namespace

Save `demo-gateway.yaml`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
spec:
  gatewayClassName: REPLACE_WITH_GATEWAY_CLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: gateway.demo.test
      allowedRoutes:
        namespaces:
          from: Same
        kinds:
          - kind: HTTPRoute
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-web-route
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: http
  hostnames:
    - gateway.demo.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: demo-web
          port: 80
~~~

Replace `REPLACE_WITH_GATEWAY_CLASS` with a **valid, authorized** class name. Both objects belong to `edge-lab` when applied with `kubectl -n edge-lab apply`, pointing to Service `demo-web` also in `edge-lab`, so **no ReferenceGrant is needed** for this example.

~~~bash
kubectl -n edge-lab apply -f demo-gateway.yaml
kubectl -n edge-lab get gateway demo-gateway -o yaml
kubectl -n edge-lab get httproute demo-web-route -o yaml
kubectl -n edge-lab describe gateway demo-gateway
kubectl -n edge-lab describe httproute demo-web-route
~~~

If `apiVersion: gateway.networking.k8s.io/v1` is not served for Gateway/HTTPRoute in the cluster, check served versions and supported controller versions. Do not guess an API version on a shared cluster.

### 15.3. Inspect status accurately across two distinct objects

Look inside Gateway for:

- `status.conditions`, especially `Accepted` and `Programmed` when reported by the controller.
- `status.listeners[]`, the `http` listener and its conditions.
- `status.addresses[]`, if the implementation publishes addresses there.

Look inside HTTPRoute for:

- `status.parents[]` pointing to the right `demo-gateway` and listener.
- Condition `Accepted` indicating whether the Route is attached.
- Condition `ResolvedRefs` indicating whether the backend Service/port and references are valid.

**If Route is `Accepted=False`**, do not test DNS as if the route were active; check `parentRefs`, namespace, listener hostname, `allowedRoutes`, and route kind. **If `ResolvedRefs=False`**, check backend `demo-web`, Service port 80, or ReferenceGrant if cross-namespace.

If Gateway `Programmed=False`, this may be a controller/dataplane/LB issue even when the HTTPRoute YAML is valid.

### 15.4. Test via the provisioned Gateway entry point

When the Gateway implementation reports a reachable address/entry point and the lab network allows it:

~~~bash
# Replace REACHABLE_GATEWAY_ADDRESS with an IP/hostname confirmed by infrastructure
curl -H 'Host: gateway.demo.test' http://REACHABLE_GATEWAY_ADDRESS/
~~~

If the LB supports HTTPS only or enforces a redirect policy, use an appropriate test path. With HTTPS, the URL hostname/SNI and certificate must match; you can use `curl --resolve` or `--connect-to` with **valid DNS and certificates** to test without creating public DNS records.

If the controller allows port-forwarding to the dataplane Service, you can test similarly to the Ingress section, but you must identify the **exact Gateway Service and listener** rather than assuming a Service named `demo-gateway` or port 80.

**PASS Gateway branch:** Gateway and HTTPRoute are accepted/programmed by the controller under appropriate conditions, and an HTTP request through the **Gateway dataplane** returns the correct backend response. **NOT TESTED EXTERNAL ACCESS** if real public DNS/LB/firewall was not traversed.

### 15.5. Comparison after running both branches

| Observed result | Ingress | Gateway API |
| --- | --- | --- |
| Application routing resource | `Ingress` | `HTTPRoute` |
| Implementation selection resource | `IngressClass` | `GatewayClass` |
| Dedicated listener/entry point config | Mostly organized by controller/infra outside Ingress resource | `Gateway.spec.listeners` |
| Route attachment and owner boundaries | Via class/controller/RBAC | `parentRefs` + `allowedRoutes` + RBAC |
| Backend | `Service demo-web:80` | `Service demo-web:80` |
| Status | `Ingress.status` + controller logs/events | `Gateway.status` + `HTTPRoute.status.parents` |
| Requires Ready backend Pods | Yes | Yes |
| Requires real DNS/TLS/network for full public exposure | Yes | Yes |

This lab **does not decide which API is "faster" or "more secure"** from a single request. Performance and capabilities depend on the data plane, network configuration, and actual deployment.

## 16. Application exposure failures: locate the right layer before editing YAML

An error on `https://shop.example.com` can occur **before the request reaches the cluster**, **at the Gateway/Ingress**, **at Service/endpoints**, or **inside the Pod**.

~~~mermaid
flowchart TD
    A["Cannot reach published URL"] --> DNS{"Does DNS match entrypoint address?"}
    DNS -->|No| D["DNS record/cache/domain"]
    DNS -->|Yes| L{"Is LB/listener/port reachable?"}
    L -->|No| N["Firewall, routing, LB, node, TLS port"]
    L -->|Yes| R{"Is host/path route accepted?"}
    R -->|No| H["IngressClass/controller or<br/>Gateway Accepted/Programmed/ResolvedRefs"]
    R -->|Yes| S{"Are Service and port correct?"}
    S -->|No| SP["service.name, service.port,<br/>backendRefs, namespace"]
    S -->|Yes| E{"Does EndpointSlice have Ready backends?"}
    E -->|No| EP["Pod labels, readiness, termination"]
    E -->|Yes| P["Dataplane, NetworkPolicy,<br/>app listener, TLS/upstream, timeout"]
~~~

### 16.1. Step 1 — is the backend Service healthy?

~~~bash
kubectl config current-context
kubectl -n NAMESPACE get deployment,pods,services -o wide
kubectl -n NAMESPACE describe service BACKEND_SERVICE
kubectl -n NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=BACKEND_SERVICE -o yaml
~~~

If there are no Ready endpoints, check:

1. Does the Service selector match Pod labels?
2. Are Pods `Ready=True`, and does the readiness probe truly reflect serving ability?
3. Does `targetPort` resolve to the right port number?
4. Are Pods terminating or is a rollout stuck?
5. Is the app listening on the right port/protocol/address?

Only after the backend Service works inside the cluster should focus shift up to Ingress/Gateway, unless evidence clearly points to another upstream issue.

### 16.2. Step 2 — DNS and external address

Cross-check:

- Client hostname DNS A/AAAA/CNAME records.
- Actual address of LB/Gateway/Ingress controller.
- Ports 80/443, firewalls, and public/internal scope.
- DNS TTL/caching and record change timing.
- Client and listener IPv4/IPv6 IP families.

A hostname pointing to a **Service ClusterIP** does not make the service reachable from the Internet: ClusterIP is generally not routable outside the cluster.

### 16.3. Step 3 — TLS/SNI and certificate

If TLS connections fail, inspect certificate validation errors and listeners:

- Do hostname/SNI match `rules.host`/Gateway listener `hostname` and certificate SANs?
- Has the certificate expired or is the chain missing an intermediate CA?
- Are HTTP port 80 and HTTPS port 443 being mixed up?
- Has the controller mounted/read the TLS Secret in the right namespace/reference?
- Are Gateway listener `tls.mode`/`certificateRefs` valid?
- If TLS continues to the backend, does the proxy use the proper trust store/backend hostname/protocol?

**Do not use `curl -k` as a security PASS criterion.** Use TLS inspection tools to verify the chain without exposing private keys or ignoring errors.

### 16.4. Step 4 — IngressClass/controller or Gateway controller

For Ingress:

~~~bash
kubectl get ingressclasses
kubectl -n NAMESPACE get ingress INGRESS_NAME -o yaml
kubectl -n NAMESPACE describe ingress INGRESS_NAME
~~~

For Gateway:

~~~bash
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl -n NAMESPACE get gateway GATEWAY_NAME -o yaml
kubectl -n NAMESPACE get httproute HTTPROUTE_NAME -o yaml
~~~

**Do not treat API object existence as proof that the data plane has updated.** Check which controller owns the class, controller health, Route/Gateway conditions, logs/events, and the implementation's entry point.

### 16.5. Step 5 — did the controller route to the right Service port?

Example mistake:

~~~text
Service:
  port: 80
  targetPort: 8080

HTTPRoute:
  backendRefs:
    - name: web-api
      port: 8080     <- WRONG if Service has no port 8080
~~~

`backendRef` must reference **Service port 80**, not Pod containerPort 8080. Similarly in Ingress `backend.service.port.number`.

### 16.6. Step 6 — NetworkPolicy and request flow

A client Pod might reach a Service directly while the Ingress/Gateway controller cannot reach the backend because egress/ingress policies only allow certain sources. Inspect the **actual network source of the proxy dataplane** and backend Pod policies; do not open an entire namespace simply because source labels are unclear.

If the failure only happens from one region/client:

- It could be LB firewalls, client IP policies, DNS caching, or traffic topology.
- It could also be a specific failing node/backend.
- Collect request IDs, source context, status codes, timestamps, proxy/backend logs, and endpoint distribution.

## 17. Symptom and root-cause matrix

| Symptom | Suggested fault location | First check |
| --- | --- | --- |
| In-cluster Pod calls Service fine; Internet client cannot | DNS/LB/Ingress/Gateway/network boundary layer | DNS/entry point/firewall/route |
| Ingress YAML exists but no traffic flows | Missing/wrong IngressClass/controller or unreachable listener | `get ingressclasses`, controller health, Events |
| Gateway/HTTPRoute created, Route `Accepted=False` | Listener attachment/hostname/allowedRoutes | `status.parents.conditions` and `Gateway.listeners` |
| HTTPRoute `ResolvedRefs=False` | Invalid Service/port/ReferenceGrant/filter reference | `backendRefs`, Service port, and cross-namespace grant |
| Gateway `Programmed=False` | Controller has not provisioned data plane | Gateway conditions, controller logs, LB provisioning |
| LB `EXTERNAL-IP: <pending>` | Missing/unhealthy cloud LB controller or quota | Controller/events/cloud resources |
| DNS resolves to wrong IP | DNS record or cache | Compare authoritative DNS vs. ingress/gateway address |
| HTTPS wrong hostname/cert | TLS listener, SNI, certificate | Cert SAN/chain, TLS Secret reference |
| 404 when calling host/path | Route mismatch or backend actually returns 404 | Host header, route matches, access/backend logs |
| 502 after rollout | Upstream protocol, terminating Pod, connection reset | Proxy upstream logs, readiness/drain |
| 503 when backend scaled to 0 | No available endpoints | EndpointSlice ready, Deployment replicas |
| 504 on slow requests | Timeout or unresponsive upstream | Latency, app logs, proxy timeout config |
| ClusterIP has Ready backends, proxy still cannot connect | NetworkPolicy/CNI/dataplane/port | Source Pod network, policy, app listener |
| Ingress regex/rewrite not working | Controller-dependent annotation/feature | Controller documentation, rendered config/status |
| HTTPRoute cross-namespace backend rejected | Missing/wrong ReferenceGrant | Target namespace and valid grant |
| Route attaches, no TLS available | HTTPS listener/cert unconfigured | Gateway listener/Ingress TLS and Secret |
| NodePort unreachable externally | Node reachability/firewall, trafficPolicy | Node address, Service NodePort, policy |
| Client hits same Pod repeatedly | Keep-alive/sessionAffinity/flow routing | Multiple fresh connections, dataplane mode |
| Only one backend Pod returns 5xx | Pod-specific issue or version mismatch | EndpointSlice targetRefs, Pod logs/metrics |

### 17.1. Avoid changing five layers at once

When encountering 503:

1. Identify whether the response came from the proxy or the backend.
2. Inspect the Service and EndpointSlice.
3. Check readiness, labels, targetPort, and backend listener.
4. Inspect controller route/status.
5. Read logs/metrics wherever the failure points.

If you simultaneously edit DNS, change Service ports, remove readiness probes, and open NetworkPolicies, it becomes very difficult to identify the true cause and you may introduce security holes. Prefer **one hypothesis, one controlled change, one verification**.

## 18. Choosing tools for common architectures

### 18.1. Internal microservices in one cluster

Application `billing` calls `orders-api` internally via Service DNS:

~~~text
billing Pod → orders-api.commerce.svc → Service → Ready orders Pod
~~~

You do not need Ingress or Gateway just for two in-cluster Pods to communicate. Use NetworkPolicy, authentication, and retries appropriate to the business logic.

### 18.2. A publicly accessible HTTP API

You can use a managed Ingress controller:

~~~text
HTTPS Client → DNS → LB → Ingress controller
                        → API Service → Pod
~~~

Or Gateway API if the implementation and permission split are ready:

~~~text
HTTPS Client → DNS → Gateway listener + HTTPRoute
                        → API Service → Pod
~~~

You should not have both Ingress **and** Gateway handle the same hostname simultaneously without coordination. When migrating between the two models, design a clear DNS/LB/traffic migration to avoid competing routes.

### 18.3. Multiple teams sharing ingress infrastructure

The platform team owns public listeners/certificates; app teams can only create routes within approved namespaces and hostnames. Gateway API often expresses this cleanly via GatewayClass/Gateway, HTTPRoute `parentRefs`, `allowedRoutes`, and ReferenceGrant.

However, if the organization already runs an Ingress controller with reliable policies, migrating to Gateway API must account for **feature parity**, controller support, cost, monitoring, admission, and training.

### 18.4. Non-HTTP TCP/UDP

Standard Ingress mainly describes HTTP(S). A TCP database, UDP DNS, or game protocol may need a LoadBalancer/NodePort Service; some other Gateway API route types such as TCPRoute/TLSRoute/UDPRoute have capabilities and support levels depending on version/channel and implementation.

**Do not create an `HTTPRoute` for a non-HTTP protocol expecting the controller to understand it automatically.** Check supported route kinds on Gateway listeners/controllers and choose a compatible dataplane.

### 18.5. StatefulSet peer discovery

StatefulSets typically require a headless Service so each Pod has a relatively stable network identity, for example:

~~~text
db-0.db-headless.data.svc.cluster.local
db-1.db-headless.data.svc.cluster.local
~~~

HTTP Ingress/Gateway does not replace database replication, quorum, leader election, or network peer protocols. Expose management/query endpoints externally only when proper authentication, TLS, network permissions, and operational requirements are in place.

### 18.6. Managed Kubernetes environments

A cloud provider may offer:

- Service LoadBalancer controller.
- Managed or add-on Ingress controller.
- Gateway API controller/implementation and LB integration.
- Separate DNS/certificate integrations.

These **do not exist automatically just because the cluster is managed Kubernetes**; check enabled features, versions, and organizational permissions.

## 19. Common misconceptions

**"Service, Ingress, and Gateway are three identical ways to route."** No. Service identifies backends; Ingress and Gateway API express external exposure/routing.

**"Simply applying Ingress gives you a reverse proxy."** No. You need a running Ingress controller and a reachable entry point.

**"IngressClass is the proxy Pod itself."** No. Class identifies the controller; the proxy is the data plane provided by the implementation.

**"GatewayClass is a load balancer IP address."** No. Class describes the controller; Gateway listeners and implementation handle ingress infrastructure.

**"Gateway API no longer needs Services."** No. HTTPRoute still typically references backend Services.

**"A Gateway HTTPRoute can attach to any Gateway in another namespace automatically."** No. You must consider `allowedRoutes`, hostname, listener, RBAC, and other conditions.

**"ReferenceGrant and allowedRoutes are the same."** No. `allowedRoutes` controls route attachment; `ReferenceGrant` authorizes cross-namespace references to eligible targets.

**"ReferenceGrant replaces NetworkPolicy."** No. It authorizes configuration references, not runtime network packet flows.

**"A backend Service must be LoadBalancer for Ingress to call it."** No. ClusterIP is usually sufficient and reduces exposure.

**"In Ingress, `backend.port` uses the Pod containerPort."** No; it uses the **Service port**.

**"Putting a host in Ingress creates DNS automatically."** Not by default. ExternalDNS or a DNS system must be configured separately.

**"Adding a TLS Secret means every hop is encrypted."** No. Client→edge and edge→backend must be checked separately.

**"HTTPRoute Accepted=True guarantees HTTP 200."** No. There are still ResolvedRefs, Programmed, networking, endpoints, app, and policies.

**"Gateway Programmed=True means the public Internet can connect."** No. DNS, firewalls, LB reachability, and valid TLS are also required.

**"Ingress turns any TCP service into HTTP."** No. Standard Ingress is primarily for HTTP(S); other protocols require appropriate tools.

**"LoadBalancer is always public Internet."** No. An LB can be internal depending on infrastructure.

**"Port-forwarding to a backend Service proves Ingress/Gateway works."** No. It bypasses the external routing layer.

**"Removing readiness probes to stop 503s is the right fix."** No. That can send traffic to unready backends.

**"Newer Gateway API is definitely faster than Ingress."** No general conclusion exists; it depends on the implementation, dataplane, and workload.

## 20. Self-assessment exercises

1. A Deployment has a ClusterIP Service and Ready Pods. Why can external users outside the cluster still not open `http://web-api` using the short name from inside Pods?
2. Distinguish backend Service `web-api:80` from the LoadBalancer Service used to expose the Ingress controller. What purpose does each Service serve?
3. Why is `kubectl apply -f ingress.yaml` succeeding not enough to conclude the hostname is public?
4. An Ingress has `backend.service.port.number: 8080`, while the Service actually exposes `port: 80` to `targetPort: 8080`. Which value needs fixing in the Ingress?
5. An IngressClass exists, yet `Ingress.status.address` is empty. List at least three groups of causes to check.
6. Does `rules.host: shop.example.com` automatically create a DNS record or TLS certificate?
7. How does Ingress `pathType: Prefix` differ from `Exact`? Why does `ImplementationSpecific` require checking the controller?
8. Which teams own GatewayClass, Gateway, and HTTPRoute in the separation-of-concerns model?
9. An HTTPRoute has `parentRefs` pointing to a Gateway in another namespace. What must be checked for the route to attach?
10. An HTTPRoute in namespace `frontend` references a Service in namespace `backend`. The Gateway's `allowedRoutes` is already `All`. Does that eliminate the need for a ReferenceGrant for the backend?
11. Gateway shows `Accepted=True` but `Programmed=False`. Should you prioritize investigating the backend Service or the Gateway controller/dataplane?
12. HTTPRoute shows `Accepted=True` but `ResolvedRefs=False`. What are the possible causes?
13. HTTPRoute points correctly to Service `orders:80`, and EndpointSlice has no Ready Pods. Why might clients still receive 503?
14. Why can calling 10 HTTP requests over a single keep-alive connection not be used to evaluate 50/50 distribution across two Pods?
15. TLS terminates at the Ingress and the backend uses internal HTTP. Can you say the entire path is TLS-encrypted?
16. Can a `LoadBalancer` Service be used without Ingress/Gateway? Give an example.
17. Should a non-HTTP TCP system use `HTTPRoute`? When should you use a Service LB or another route type?
18. Why does combining a wildcard Gateway listener with `allowedRoutes: All` require careful security review?
19. You test `kubectl port-forward svc/web-api` and get HTTP 200. Why does this not prove external DNS/LB/Ingress works?
20. Users report HTTPS certificate errors while backend Pods are Ready. Which components need checking?
21. During a rolling update, why can 502/503 appear briefly even though the Service and hostname remain stable?
22. Name at least six items to check when `https://shop.example.com/api` returns 404/503 after a route change.
23. If Gateway API CRDs are absent or you lack RBAC, how do you distinguish the two and handle it properly without modifying a shared cluster?
24. When an organization migrates from Ingress to Gateway API, why should you avoid simultaneously exposing the same hostname across two entry points without a plan?

### Answer hints

- **Q1:** ClusterIP and short DNS names normally only have meaning inside cluster network/search domains; external clients need an appropriate entry point/DNS.
- **Q2:** The backend Service selects Pods; the controller/LB Service provides a network address for the reverse proxy receiving traffic.
- **Q3:** Only the API object was accepted; you still need a controller, entry point, DNS, listener, TLS/network, and healthy backend.
- **Q4:** Change the Ingress backend port to **80**, matching the Service port.
- **Q5:** Class has no live controller, controller does not watch the class, LB has not provisioned an address, status implementation hasn't updated, or missing permissions/infrastructure.
- **Q6:** No; DNS and TLS Secret/certificate lifecycle are separate tasks.
- **Q7:** Prefix matches structurally by path prefix; Exact matches identically; ImplementationSpecific depends on the controller.
- **Q8:** GatewayClass belongs to the platform/controller model; Gateway belongs to the listener/infrastructure team; HTTPRoute belongs to app teams within permitted scope.
- **Q9:** `parentRefs` namespace/name, Gateway listener, `allowedRoutes`, route kind/hostname, RBAC/admission, and status.
- **Q10:** No; `allowedRoutes` only authorizes attachment, while cross-namespace backends typically require a ReferenceGrant from the target namespace owner.
- **Q11:** Gateway controller/dataplane programming and entry point first; backend can still be checked afterward.
- **Q12:** Wrong Service/port, nonexistent backend, cross-namespace reference missing ReferenceGrant, or invalid reference/filter.
- **Q13:** No available backend exists, even though the route/Service name and port are right.
- **Q14:** The proxy may keep the flow/TCP connection pinned to one backend; it does not guarantee per-HTTP-request balancing.
- **Q15:** No; client→edge has TLS, while edge→backend must be verified separately.
- **Q16:** Yes, for example a dedicated TCP service exposed via an internal or public LB per procedure.
- **Q17:** No; use an LB/NodePort or a route type/controller matching the protocol when supported.
- **Q18:** Many namespaces can attach routes affecting the published domain, easily causing hostname/ownership contention.
- **Q19:** Port-forwarding the backend bypasses Ingress/Gateway/controller LB/DNS; it only verifies connectivity to the backend through an API tunnel.
- **Q20:** DNS, SNI/hostname, TLS listener, certificate SAN/expiry/chain, Secret refs, and HTTPS policy.
- **Q21:** Asynchronous readiness/endpoint updates, Pod termination, connection resets, upstream timeouts, or protocol mismatch.
- **Q22:** DNS, LB/listener, TLS, class/controller or Gateway/Route conditions, host/path, Service port, EndpointSlice, NetworkPolicy, and app logs.
- **Q23:** Distinguish `no resource type` from `Forbidden`; ask admins to confirm CRDs/controller and grant minimal lab permissions instead of self-installing.
- **Q24:** It can split traffic unexpectedly, cause competing routes, or trigger unsynchronized DNS caching; clear staging, cutover, metrics, and rollback are needed.

## 21. Application design and release checklist

| Item | How to check | Criteria |
| --- | --- | --- |
| Right cluster/namespace | `kubectl config current-context`, use `-n` | Not exposing to the wrong environment |
| Backend Deployment Ready | `rollout status`, Pod Conditions, app metrics | App actually accepts requests |
| Service selector/ports correct | `get service`, Pod labels, EndpointSlice | Ready backends exist; route uses Service port |
| Appropriate exposure type | ClusterIP/LB/NodePort/Ingress/Gateway | Not exposed publicly beyond need |
| Controller/CRD exists | IngressClass or GatewayClass/controller | Not just applying empty YAML |
| Clear route authorization | RBAC, `allowedRoutes`, `ReferenceGrant` | App teams cannot claim out-of-scope hosts/backends |
| Host/path accurate | Ingress rules or HTTPRoute hostnames/matches | Requests route to the right app |
| DNS points to entry point | A/AAAA/CNAME, domain owner, TTL | Clients reach the right entry point |
| Trusted TLS | SAN/chain/expiry/certificateRefs/Secret rotation | No validation bypass; private keys secured |
| Proper NetworkPolicy/firewall | Test allowed/blocked clients | Traffic follows least privilege |
| Healthy proxy/controller state | Ingress events/status or Gateway/Route conditions | Route is enforced, not just API Accepted |
| Readiness and termination | HTTP probes, SIGTERM, drain, grace period | Backends do not get traffic too early/late |
| Controlled timeouts/retries | Client/edge/upstream settings, idempotency | No duplicate transactions or blind timeouts |
| Observability | Edge access logs, request IDs, backend metrics | Isolate DNS/LB/proxy/Service/app |
| No Pod IP dependency | Clients call DNS/Service | Pods can be replaced without client config changes |
| Migration/rollback plan | Route versioning, DNS cutover, canary, alerts | Safe fallback on failure |

## 22. Cleaning up lab resources

Before deleting, verify that namespace `edge-lab` contains only your resources and is not used by another team:

~~~bash
kubectl -n edge-lab get deployment,pods,services
kubectl -n edge-lab get ingress
kubectl -n edge-lab get pvc
kubectl -n edge-lab get secrets,configmaps
~~~

If Gateway API CRDs exist on the cluster and you have read permission:

~~~bash
kubectl -n edge-lab get gateway,httproute
~~~

Delete only the **specific lab resources created**; commands may report missing resource types if Gateway API is not installed—in that case skip the Gateway lines:

~~~bash
# Only when Gateway API CRDs exist
kubectl -n edge-lab delete httproute demo-web-route --ignore-not-found
kubectl -n edge-lab delete gateway demo-gateway --ignore-not-found
kubectl -n edge-lab delete ingress demo-ingress --ignore-not-found
kubectl -n edge-lab delete pod demo-client --ignore-not-found
kubectl -n edge-lab delete deployment demo-web --ignore-not-found
kubectl -n edge-lab delete service demo-web --ignore-not-found
~~~

If `edge-lab` was created specifically by you and you verified no other resources need to be kept, you can delete the namespace:

~~~bash
kubectl delete namespace edge-lab
~~~

**Do not delete shared namespaces.** Deleting a namespace removes many namespaced objects that `kubectl get all` does not fully display, including PVCs and Secrets. Do not delete IngressClasses, GatewayClasses, CRDs, or controllers/LBs deployed by the organization: they are shared infrastructure, **outside this lab's scope**.

## Key takeaways

**Service provides a stable logical name/port and set of backend Pods; Ingress declares HTTP(S) host/path rules into a Service and requires an Ingress controller; Gateway API separates GatewayClass/Gateway (listener infrastructure) from HTTPRoute (application rules), with `allowedRoutes`/`ReferenceGrant` to manage cross-team/namespace relationships.** Neither Ingress nor Gateway API automatically creates DNS, TLS certificates, load balancers, or healthy backends simply from creating YAML. They typically continue using Services and EndpointSlices to reach Ready Pods. When exposing an application, inspect sequentially: DNS → LB/listener → controller and route status → Service port/EndpointSlice → Pod/app, while protecting with RBAC, NetworkPolicy, TLS, authorization, and proper readiness/graceful shutdown practices. **Choosing the right responsibility boundaries across Service, Ingress, and Gateway enables safe Pod changes, controlled scaling, and evidence-based troubleshooting.**
