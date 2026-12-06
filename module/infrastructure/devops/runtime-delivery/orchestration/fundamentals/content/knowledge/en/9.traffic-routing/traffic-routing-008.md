# Separating Responsibilities Across Orchestration, API Gateway, and Service Mesh

## 1. Three Distinct Concerns in a Cluster System

When an application is deployed on Kubernetes, multiple layers collaborate so workloads run and receive traffic. The orchestration platform manages workload lifecycles on the cluster; an API gateway manages how external clients access APIs; a service mesh manages how services communicate with one another in a distributed environment.

All three layers can coexist in a single architecture, yet they answer different questions:

- **Orchestration:** Which workloads should run, on which nodes, with how many replicas, using what resources, and how should they be recovered or updated?
- **API gateway:** Which APIs can a client call, which service receives a request, and how are authentication, rate limiting, and edge policies enforced?
- **Service mesh:** How do internal services identify and authenticate one another, and how is traffic between them routed, encrypted, observed, and controlled?

Conflating these three concerns leads teams to expect a Kubernetes Service to perform API authentication, expect an API gateway to manage replica counts, or expect a service mesh to create and schedule workloads. Understanding the boundaries helps you choose the right tool and pinpoint where to troubleshoot when a request fails.

## 2. Orchestration Manages Workload State and Lifecycle

Orchestration focuses on maintaining the desired state of applications on infrastructure. In Kubernetes, operators declare resources such as Deployment, StatefulSet, DaemonSet, Job, Service, ConfigMap, Secret, and PersistentVolumeClaim. Controllers continuously reconcile actual state with desired state; the scheduler selects nodes for Pods; kubelet and the container runtime run workloads on nodes.

Typical responsibilities include:

1. **Scheduling:** selecting nodes satisfying CPU, memory, topology, affinity, taint/toleration, and Pod constraints.
2. **Maintaining workloads:** keeping configured replica counts, replacing lost Pods, and managing rollouts.
3. **Resource allocation:** using requests/limits for scheduling and controlling container resource usage.
4. **Basic service discovery:** Services and DNS provide stable names and access points for groups of Pods.
5. **Configuration and storage:** attaching ConfigMaps, Secrets, volumes, and PVCs as declared.
6. **Scaling and self-healing:** coordinating HPA, controllers, and node provisioning mechanisms to preserve serving capacity.
7. **Governance:** namespaces, RBAC, quotas, and cluster-wide policies defining who can manage which resources.

Orchestration can create and maintain Pods running an API gateway or service mesh proxies. However, a gateway Pod being `Running` does not mean the gateway has applied the right API policies; a proxy Pod being `Ready` does not prove service connections are authenticated and routed properly. Those belong to the traffic layers.

## 3. API Gateway Manages API Access at the System Edge

An API gateway serves as a centralized entry point for clients calling system APIs. It typically receives traffic from the Internet, mobile apps, partners, or external systems and forwards requests to the right backend.

Common API gateway capabilities:

- **HTTP routing:** selecting backends by hostname, path, method, headers, or API version.
- **Authentication and access control:** validating API keys, tokens, OAuth 2.0/OIDC, or delegating authentication to an identity provider.
- **Rate limiting and quotas:** capping request rates or total volume by client, credential, tenant, or API.
- **TLS termination:** terminating TLS at the edge and establishing backend connections per policy.
- **Request/response transformation:** normalizing headers, transforming payloads, adding metadata, or handling version compatibility.
- **Protection policies:** enforcing request size limits, filtering specific traffic patterns, integrating WAFs, or mitigating abuse depending on the product.
- **API observability:** recording access logs and measuring latency, status codes, traffic volume, and usage per client/API.

An API gateway primarily addresses **north-south** traffic: traffic entering the system from external clients or leaving to external targets. A gateway can also route across internal networks or handle egress as an extended deployment pattern, though its primary role remains managing API entry points.

The gateway is not responsible for maintaining three replicas of `orders-api`, picking nodes for Pods, or launching a replacement Pod when a container crashes. It can detect unhealthy backends and stop sending traffic to them, while orchestration controllers remain responsible for keeping workloads at desired state.

## 4. Service Mesh Manages Service-to-Service Communication

In a microservices architecture, services constantly call one another. For instance, `orders-api` calls `inventory-service`, which calls `warehouse-service`, while `payment-service` connects to an external payment provider. These **east-west** connections require routing, service identity verification, encryption, fault limits, and observability.

A service mesh adds an infrastructure layer to manage service-to-service connections. Common capabilities include:

- **Service identity:** issuing and verifying cryptographic identities for workloads.
- **mTLS:** mutual encryption and authentication between workloads when required by policy.
- **Traffic management:** routing by version, traffic splits, headers, or other criteria; enabling canary and controlled traffic shifting.
- **Timeouts and retries:** bounding wait times and retrying eligible requests per policy.
- **Circuit breaking and outlier detection:** curbing traffic sent to backends showing signs of errors or overload.
- **Telemetry:** collecting metrics, access logs, and traces for inter-service connections.
- **Authorization policies:** allowing or denying connections based on identity, namespace, workload, and request attributes depending on implementation.

A service mesh usually consists of two parts:

- **Mesh control plane:** manages identities, certificates, policies, and traffic configurations, distributing configuration to data plane components.
- **Data plane:** proxies or network components sitting on the traffic path and enforcing policies.

In the common sidecar model, each application Pod runs alongside a companion proxy handling inbound and outbound traffic. Some meshes use an ambient or node-level proxy model to reduce sidecars. Implementation details vary across products and versions, yet the core principle remains separating policy/configuration from actual traffic handling.

A service mesh does not replace Deployments, StatefulSets, or the scheduler. It may run proxies, agents, and gateways as Kubernetes-managed workloads, yet it does not define application business logic or guarantee applications process data correctly.

## 5. Comparing Responsibilities Across the Three Layers

| Criterion | Orchestration | API gateway | Service mesh |
| --- | --- | --- | --- |
| Primary question | How do workloads run and stay healthy? | How do clients access APIs? | How do internal services communicate securely and reliably? |
| Traffic scope | Provides baseline networking and service discovery for workloads | Primarily north-south, at the API edge | Primarily east-west, between services; may also support ingress/egress gateways |
| Managed units | Pods, Deployments, nodes, Services, volumes, namespaces | APIs, routes, clients, credentials, policies | Workload identities, services, connections, traffic policies |
| Routing | Services select backends via selectors and cluster networking | HTTP/API routing by host, path, method, headers, and policy | Service-to-service routing, versions, traffic weights, and mesh policies |
| Security | RBAC, Secrets, NetworkPolicies, and workload security mechanisms | Client authentication, API keys/tokens, quotas, WAF, or API policies | mTLS, service identity, and workload-to-workload authorization |
| Resilience | Recreating Pods, maintaining replicas, rollouts | Stopping traffic to unhealthy backends when health checking is enabled | Timeouts, retries, circuit breaking, outlier detection per configuration |
| Scaling | Scaling Pods and nodes | Scaling gateway/data plane for request load | Scaling proxies/control plane and workloads per mesh topology |
| Execution components | API server, controllers, scheduler, kubelet, runtime, and CNI plugins | Gateway data plane and gateway controller/config engine | Data plane proxies and mesh control plane |

Certain capabilities appear to overlap, such as health checking or traffic routing. The difference lies in scope and context. Kubernetes checks Pod health to manage workloads; the gateway checks backends to decide whether to forward API requests there; the mesh evaluates service-to-service connections to enforce traffic and reliability policies.

## 6. Distinguishing Kubernetes Service, Gateway API, and API Gateway

These three terms are often confused because each includes "service" or "gateway."

### 6.1. Kubernetes Service Provides a Stable Access Point for Pods

Pods can be replaced and their IP addresses change. A Kubernetes Service provides a stable DNS name and access point for a group of backends, usually identified by a label selector. EndpointSlices reflect the endpoints matching the Service; the cluster networking layer routes traffic to eligible backends.

A `ClusterIP` Service is normally used for internal network-layer communication, primarily TCP/UDP/SCTP depending on configuration and support. It does not perform OAuth, API key checks, per-client quotas, payload transformation, or complex API-level routing.

### 6.2. Kubernetes Gateway API Is a Configuration API, Not a Standalone Data Plane

The Gateway API is a standardized set of Kubernetes resources for declaring listeners and routes. Common resources include:

- `GatewayClass`: identifies the class of gateway and the controller responsible for implementing it.
- `Gateway`: declares listeners, ports, protocols, hostnames, and related settings.
- `HTTPRoute`: describes HTTP routing rules to backends.
- Additional route types such as `GRPCRoute`, `TLSRoute`, `TCPRoute`, or `UDPRoute` depending on version and controller support.

The Gateway API does not process packets or requests itself. The cluster requires a supporting controller/implementation, which configures or provisions a gateway data plane to execute routes. A commercial API gateway or Ingress controller can act as a Gateway API implementation if it supports those resources.

Therefore, **the Gateway API is a declarative configuration interface**, whereas **an API gateway is a traffic-handling capability or product**. Do not treat the two terms as synonymous.

### 6.3. Ingress and Gateway API

Kubernetes Ingress is an older API mainly describing external HTTP/HTTPS routing to Services. Ingress requires an ingress controller to execute rules. The Gateway API extends the declarative model with richer route types, clearer role boundaries between infrastructure and application teams, and greater extensibility for complex routing. Both mechanisms can coexist in a cluster depending on controllers and architecture.

## 7. Request Flow When All Three Layers Work Together

Suppose a client calls `https://api.example.com/orders/123`. The API gateway accepts the connection, validates the token and rate limit, and forwards the request to the `orders-api` Service. The Kubernetes Service selects a ready Pod endpoint. If a service mesh is enabled, data plane proxies handle the connection to the Pod, verify identity, enforce mTLS, and emit telemetry. The `orders-api` app then calls `inventory-service`; that internal call is governed by the mesh's east-west policies.

```mermaid
flowchart LR
    C[External client] -->|HTTPS| G[API gateway\nAuth, quota, API routing]
    G -->|Backend request| S[Kubernetes Service\nDNS and backend discovery]
    S --> P1[Mesh proxy\nData plane]
    P1 --> A[Pod orders-api\nApplication]
    A --> P2[Mesh proxy\nOutbound policy, mTLS]
    P2 --> I[Kubernetes Service\ninventory-service]
    I --> P3[Mesh proxy]
    P3 --> W[Pod inventory-service]
```

This diagram is a logical model. Actual packet paths depend on the gateway implementation, CNI, kube-proxy or its replacement, mesh mode (sidecar vs. ambient), and proxy placement. In some architectures, the API gateway itself serves as the service mesh's ingress gateway, allowing one data plane to enforce both edge and mesh policies. Responsibilities still need clear separation in configuration and administrative permissions.

### 7.1. Without a Service Mesh

Without a mesh, an API gateway can still forward requests to Kubernetes Services, and applications can call other Services via DNS and the cluster network. Inter-service security, timeouts, retries, telemetry, and authorization must be handled by application libraries, dedicated proxies, gateways, or other network/security mechanisms.

### 7.2. Without an API Gateway

Applications in the cluster can still communicate via Services and a mesh. However, entry points from the Internet or partners need another mechanism such as a load balancer, ingress controller, reverse proxy, or platform-provided gateway. Without an API gateway, centralized API policies like client authentication, quotas, and versioning may end up scattered across applications or other layers.

### 7.3. Without Kubernetes Orchestration

An API gateway and service mesh can exist outside Kubernetes, such as managed services or proxies on VMs. Yet whenever those components run as containers inside a Kubernetes cluster, they still rely on orchestration to manage their own Pods, resources, rollouts, node placement, and resilience.

## 8. Example: Declaring an API Entry Point with the Gateway API

The following example shows how the Gateway API routes `/orders` requests to the `orders-api` Kubernetes Service. It assumes the cluster already has a Gateway API controller installed with a matching `controllerName` supporting `v1` `Gateway` and `HTTPRoute` resources.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: public-gateway
spec:
  controllerName: gateway.example.com/controller
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-api
  namespace: edge
spec:
  gatewayClassName: public-gateway
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-route
  namespace: edge
spec:
  parentRefs:
    - name: public-api
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /orders
      backendRefs:
        - name: orders-api
          port: 80
```

In this example:

1. `GatewayClass` selects the implementation via `controllerName`. The value shown is illustrative; replace it with the actual controller name.
2. `Gateway` declares an HTTP listener on port 80 and permits only routes in the same `edge` namespace to attach.
3. `HTTPRoute` accepts hostname `api.example.com`, matches paths starting with `/orders`, and forwards requests to Service `orders-api` on port 80.
4. Service `orders-api` selects backend Pods via its selector. The Gateway does not directly manage Deployment replicas.

In production, listeners normally require HTTPS with properly managed certificates; configure TLS, DNS, authentication policies, request limits, and observability according to your gateway implementation's capabilities. The example omits those policies to keep focus on routing boundaries.

## 9. How Orchestration Manages Gateways and Meshes

When an API gateway or service mesh runs inside Kubernetes, orchestration manages their execution components like any other workload:

- Deployments or DaemonSets create and maintain gateways, proxies, or agents.
- Requests/limits specify CPU, memory, and ephemeral storage needs.
- Probes reflect container health and readiness of gateways and proxies.
- Services and EndpointSlices provide access points and backend discovery.
- HPA can adjust replica counts of gateways or eligible components based on metrics.
- PodDisruptionBudgets and rollout strategies support maintenance and controlled updates.
- ConfigMaps, Secrets, RBAC, and CRDs store configurations, certificates, and access-controlled policies.

The mesh control plane watches Pods and Services to track participating workloads and distribute proxy configs. This is an integration between two control planes: Kubernetes manages resource state; the mesh manages communication policies. The mesh updating proxy configs does not mean it replaces Kubernetes controllers, and Kubernetes creating proxy Pods does not mean it understands full mTLS or traffic splitting policies.

Similarly, a Gateway controller watches `Gateway` and `HTTPRoute`, validates Service references, and programs the data plane. The controller interprets API resources; the gateway data plane processes actual requests. If the controller stops working, new configurations may never take effect even though route resources exist in the API server.

## 10. Deciding Where to Place Policies

Each policy should live in the layer that has sufficient context to enforce and observe it:

| Requirement | Typical appropriate layer | Example |
| --- | --- | --- |
| Keep three API replicas running on the cluster | Orchestration | Deployment `replicas: 3` |
| Place Pods on GPU nodes or specific zones | Orchestration | Node affinity, taints/tolerations |
| Provide a stable name for a group of Pods | Orchestration / cluster networking | Kubernetes Service and DNS |
| Authenticate clients calling public APIs | API gateway or integrated identity layer | OAuth/OIDC, API key, JWT validation |
| Rate-limit requests by tenant or API key | API gateway | Rate limits and quotas |
| Route `/v1/orders` and `/v2/orders` to different backends | API gateway or HTTP routing layer | Host/path/header routing |
| Encrypt and mutually authenticate microservices | Service mesh or equivalent service identity solution | mTLS between `orders-api` and `inventory-service` |
| Canary split between two internal versions | Service mesh or gateway matching the traffic path | 90%/10% split by destination |
| Bounded retries on internal service calls | Service mesh or client library | Timeouts and retries per request type |
| Block unauthorized Pods from connecting to a Pod group at the network layer | Orchestration / network policy | Kubernetes `NetworkPolicy` with a supporting CNI |

Do not enable retries at every layer without accounting for compounding effects. If the client, API gateway, mesh proxy, and application all retry independently, a single failed request can multiply into many backend calls. Designate one primary layer for retries, cap total duration, and ensure business operations are safe to repeat.

Similarly, TLS can terminate at the gateway and be re-encrypted to backends, or forwarded under another model. The mesh can encrypt east-west connections. Your architecture should specify clearly where each connection leg is encrypted, which identities are verified, and where authorization is enforced.

## 11. Choosing an Architecture by Scale and Requirements

Not every cluster needs both a dedicated API gateway and a service mesh. Choose based on service count, traffic complexity, security requirements, and operational capacity.

### 11.1. Orchestration and Basic Services Only

For small applications with few microservices and simple traffic, Kubernetes Deployments, Services, Ingress, or a basic Gateway implementation can suffice. Applications can handle timeouts and authentication themselves when connection counts do not yet create heavy policy overhead.

### 11.2. Adding an API Gateway

An API gateway pays off when serving many clients or partners and needing centralized API management, per-tenant quotas, uniform authentication, version routing, request transformation, or API usage tracking. The gateway can run as an external managed service or as a workload inside the cluster.

### 11.3. Adding a Service Mesh

A service mesh delivers value when there are many service-to-service connections requiring consistent mTLS, identity, policy enforcement, traffic shifting, telemetry, or fault handling. A mesh also introduces operational overhead: proxies, certificates, control planes, policies, resource footprint, and upgrade procedures. Adopt it only when security, reliability, or operational benefits outweigh that cost.

### 11.4. Combining a Gateway with a Service Mesh

Some service meshes provide an ingress gateway or integrate with the Gateway API. In that setup, a single implementation can accept external traffic and apply mesh policies toward backends. Clearly define who owns public listeners and routes versus internal identities and policies, and how permissions split between platform and development teams.

## 12. Layer-by-Layer Troubleshooting

When requests fail to reach an application or are rejected, locate the first layer in an unhealthy state. Avoid starting by restarting all Pods, which can mask root causes and cause further disruption.

| Symptom | Layer to check | Example checks |
| --- | --- | --- |
| Gateway has no address or gateway Pod is Pending | Orchestration / infrastructure | `kubectl get pods`, `kubectl describe pod`, events, resource requests, and node capacity |
| Host/path fails to match route | Gateway routing | `Accepted`/`Programmed` status of Gateway and HTTPRoute, hostnames, listeners, `parentRefs` |
| Route is valid but has no backend | Service discovery / orchestration | Service selector, EndpointSlice, namespace, and Pod readiness |
| Gateway returns 401/403 | API / identity policy | Tokens, issuer, audience, API keys, authorization policies, and gateway logs |
| Gateway returns 429 | Rate limiting / quotas | Applied key or tenant, rate window, and quota configuration |
| Inter-service connection fails on certificates | Service mesh / identity | Certificate status, trust domain, mTLS mode, and proxy logs |
| Internal requests time out or retry repeatedly | Mesh and application | Timeouts, retry budgets, circuit breakers, backend latency, and idempotency |
| App Pod is Ready yet mesh forwards no traffic | Mesh data plane / configuration | Proxy injection/enrollment, endpoints, policies, and proxy config sync state |
| Some replicas receive traffic while others do not | Service / mesh / gateway | EndpointSlices, readiness, locality, subset labels, and traffic policies |

Basic commands to inspect Kubernetes state:

```bash
# Check Pods and Services
kubectl get pods,services -A

# View endpoints of a Service
kubectl get endpointslices -l kubernetes.io/service-name=orders-api

# Check Gateway API resources (if CRDs are installed)
kubectl get gatewayclass,gateway,httproute -A

# View route conditions and events
kubectl describe httproute orders-route -n edge

# View gateway or proxy logs; substitute appropriate Pod/container names
kubectl logs <gateway-pod> -n edge -c <gateway-container>
kubectl logs <application-pod> -c <mesh-proxy>
```

Mesh-specific commands for inspecting proxy state, policies, or certificates depend on the product in use. Use the corresponding diagnostic tools and correlate logs across both the data plane and control plane.

## 13. Common Misconceptions

- **Treating a Kubernetes Service as an API gateway:** Services provide access points and backend selection via cluster mechanisms; they do not authenticate clients or enforce API quotas.
- **Treating the Gateway API as a pre-installed running gateway:** the Gateway API is a set of declarative resources; a controller and data plane implementation are required to execute them.
- **Treating a service mesh as an orchestration tool:** a mesh manages traffic and identity between services; Kubernetes or an equivalent platform still manages workloads.
- **Assuming all internal traffic automatically goes through the mesh:** Pods must be enrolled in the mesh according to the deployment model; traffic can be excluded or bypassed depending on configuration.
- **Assuming gateways and meshes cannot coexist:** gateways typically manage API entry points while meshes manage internal connections; one implementation may integrate both roles.
- **Enabling retries at multiple layers:** cascading retries amplify load and can cause duplicate business side effects.
- **Confusing Kubernetes readiness with API health:** Kubernetes readiness reflects probe-defined conditions; gateways and meshes may maintain separate health policies.
- **Assigning all policies to one layer:** place each policy where the proper identity, context, and enforcement capabilities exist.

## 14. Self-Check Questions

1. Which questions about the workload lifecycle does orchestration answer?
2. What type of traffic does an API gateway typically handle, and what policies does it provide?
3. What does a service mesh add to east-west communication between microservices?
4. How does a Kubernetes Service differ from an API gateway in routing and security capabilities?
5. Is the Gateway API a data plane that executes requests? Which components are required to realize routes?
6. Why might a system use both an API gateway and a service mesh at the same time?
7. If an `HTTPRoute` exists yet the gateway does not forward requests to the backend, which layers should be checked?
8. Why should you avoid configuring independent retries at the client, gateway, mesh, and application without a shared retry budget?

Orchestration, API gateways, and service meshes work together to move an application from deployed to serving traffic under control. Orchestration maintains workloads and provides baseline networking; an API gateway manages entry points and API policies; a service mesh governs service-to-service communication. Clearly separating responsibilities keeps architectures operable, prevents overlapping policies, and shortens time to root cause during incidents.
