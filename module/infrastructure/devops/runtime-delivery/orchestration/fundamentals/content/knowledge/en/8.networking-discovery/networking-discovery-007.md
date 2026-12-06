# Recognizing the Roles of Network Layers and Add-On Networking Solutions

An application in Kubernetes typically consists of multiple Pods running across different nodes. Pods need to call one another, locate services by stable names, receive external traffic, and access systems outside the cluster. Kubernetes provides networking objects and a common connectivity model; networking components such as CNI plugins, DNS, Service proxies, Ingress/Gateway, and service meshes handle distinct parts of completing the traffic path.

Understanding each layer's role helps choose the right solution and pinpoint failure locations. For example, a Pod may already have an IP assigned yet fail to reach a Pod on another node due to routing errors; a Service may exist without ready endpoints; DNS may resolve correctly while a NetworkPolicy blocks the connection; or an Ingress may receive requests without forwarding them to backends.

## 1. The Core Kubernetes Networking Model

Kubernetes establishes several networking principles for Pods:

- Every Pod has its own IP address in the cluster's Pod network.
- Pods can communicate with one another across the cluster network without source-address NAT between Pods under the Kubernetes networking model.
- Nodes can communicate with Pods under the cluster networking model; path details are implemented by the CNI and underlying network infrastructure.
- Containers within the same Pod share a network namespace, including IP address and network ports. They can communicate over `localhost`.
- A Pod's IP address can change when the Pod is recreated. Applications should use Services or an appropriate discovery mechanism rather than hardcoding Pod IPs.

This model creates a unified logical network for workloads. Kubernetes does not force every cluster to use the exact same dataplane implementation; clusters may use overlays, direct routing, cloud network integration, or a combination of mechanisms.

### Common Communication Scopes

| Scope | Example | Components involved |
| --- | --- | --- |
| Containers in the same Pod | API container calls a sidecar via `localhost` | Pod network namespace |
| Pod to Pod | `frontend` calls `backend` via Pod IP | CNI, routing, NetworkPolicy |
| Pod to Service | Client calls `orders.default.svc.cluster.local` | Service, EndpointSlice, kube-proxy or replacement dataplane, DNS |
| External client into the cluster | Users call an API over HTTPS | Load balancer, Ingress controller, or Gateway |
| Pod out to external systems | Workload calls an external database or API | CNI, routes, NAT/egress gateway, firewall, DNS |

```mermaid
flowchart LR
    U[External client] --> LB[Load balancer]
    LB --> GW[Ingress / Gateway]
    GW --> S[Service]
    S --> P1[Backend Pod A]
    S --> P2[Backend Pod B]
    P1 <-->|Pod network / CNI| P2
    P1 --> DNS[CoreDNS]
    P1 --> E[External API / database]
```

The diagram shows common layers. Actual paths depend on Service type, dataplane configuration, CNI, cloud infrastructure, and cluster security policies.

## 2. CNI: Pod Network Connectivity

Container Network Interface (CNI) is the standard interface used by container runtimes to invoke networking plugins when setting up or tearing down a Pod sandbox's network namespace. In Kubernetes, kubelet coordinates with the container runtime; the runtime calls the CNI plugin to configure Pod networking on the node.

A CNI implementation typically handles tasks such as:

1. Creating an interface for the Pod and connecting it to the node's dataplane.
2. Allocating an IP address to the Pod via an IP Address Management (IPAM) component.
3. Setting up routes, bridges, tunnels, or forwarding rules so Pods can communicate within the cluster.
4. Optionally implementing NetworkPolicy, network encryption, traffic observability, or other advanced features depending on the plugin.

CNI is an integration interface; Kubernetes does not bundle a single default CNI plugin for every cluster. Administrators select and install a solution tailored to their infrastructure, performance needs, network policies, and operational model.

### Overlay vs. Routed/Underlay Networking

Two common models for connecting Pods across nodes:

| Model | How it works | Advantages | Trade-offs |
| --- | --- | --- | --- |
| Overlay | Encapsulates Pod packets inside transport packets over the node network, often using VXLAN or Geneve | Creates a logical Pod network over existing IP infrastructure; reduces changes needed on physical routers | Adds encapsulation overhead, requires MTU planning and diagnosing an extra tunnel layer |
| Routed / underlay | Infrastructure network routes directly to Pod CIDRs or Pod addresses | Can reduce encapsulation overhead and leverage infrastructure routing | Requires integrating routes, IPAM, and routing table limits with the underlying network |
| Cloud VPC-native | Pods receive addresses or interfaces directly from the provider's VPC/VNet | Integrates with cloud routes, firewalls, and networking tooling | Subject to cloud platform IP, interface, and allocation limits |

No single model is best for every cluster. Overlays are often easier to deploy on infrastructure that cannot route Pod CIDRs; routed networking fits when an organization controls the fabric and wants to avoid encapsulation. VPC-native fits cloud platforms with dedicated CNI integration. Always check MTU, IP address capacity, route scalability, and security requirements.

### Examples of Common CNI Families

| Solution | Typical role |
| --- | --- |
| Calico | CNI, routing or overlay depending on configuration, and NetworkPolicy enforcement |
| Cilium | eBPF-based CNI, NetworkPolicy, traffic observability, and optional replacement of some kube-proxy functions |
| Flannel | Simple Pod networking, commonly overlay-based; policy features typically require another component |
| Cloud provider CNI | Allocates IPs and connects Pods using the cloud's VPC/VNet or proprietary dataplane |

Exact capabilities vary by version and configuration. When choosing, consult the deployment documentation of the solution in use rather than inferring all features solely from product names.

## 3. Service: Stable Address for a Group of Pods

Pod IPs are unstable across a Pod's lifecycle. A `Service` provides a stable access point for a group of Pods selected by a label selector. When Pods are replaced or readiness changes, the Service's endpoints are updated according to workload state.

When creating a ClusterIP Service, Kubernetes allocates a stable virtual IP address within the cluster. Clients call the Service by IP or DNS; the dataplane forwards traffic to an eligible endpoint.

### Primary Service Types

| Service type | Purpose | How it is accessed |
| --- | --- | --- |
| `ClusterIP` | Internal service access inside the cluster; the default type | ClusterIP or internal DNS |
| `NodePort` | Opens a port on nodes to access the Service | `NodeIP:NodePort`, often paired with a load balancer |
| `LoadBalancer` | Requests integration with an external or cloud load balancer | Environment-provisioned IP address/hostname |
| `ExternalName` | Maps a Service name to an external hostname via DNS CNAME | Service DNS name |
| Headless Service | Does not allocate a ClusterIP; publishes DNS for endpoints | DNS returns endpoint addresses, often used with StatefulSets |

### Example Service for an API

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

The Service above receives TCP connections on port 80 and forwards them to port 8080 on Pods carrying the `app: orders` label that are eligible as endpoints. `port` is the Service port; `targetPort` is the destination port inside the Pod. If the selector does not match labels or no Pods are ready, the Service can exist without serving endpoints.

### EndpointSlice

EndpointSlice stores information about a Service's endpoints in grouped slices. The control plane updates EndpointSlices when Pods are created, deleted, or change readiness state. The dataplane uses endpoint data to forward traffic.

```bash
kubectl get services
kubectl get endpointslices -l kubernetes.io/service-name=orders
```

When a Service fails to work, inspect the selector and EndpointSlices before concluding the fault lies in CNI or kube-proxy. A Service does not launch Pods on its own; workload controllers are responsible for maintaining Pods.

## 4. Service Dataplane: kube-proxy and Alternatives

A Service IP is a virtual address. To forward packets addressed to a ClusterIP to a Pod endpoint, the cluster requires a dataplane performing address translation and traffic balancing.

In the common model, `kube-proxy` watches Services and EndpointSlices and programs forwarding rules on nodes. Common modes include:

- **iptables:** uses netfilter rules to forward and distribute connections to endpoints.
- **IPVS:** uses Linux IP Virtual Server for network-layer load balancing with supported algorithms.
- **Alternative dataplanes:** some CNIs use eBPF or custom mechanisms to handle Services, potentially removing the need for kube-proxy.

Kube-proxy is not an HTTP proxy sitting in the path of each request like a typical reverse proxy. It primarily configures the dataplane on nodes. Some CNIs can replace this functionality; do not assume every cluster runs kube-proxy Pods.

## 5. DNS and Service Discovery

CoreDNS typically provides internal DNS for the cluster. When a Service is created, DNS can publish names of the form:

```text
<service>.<namespace>.svc.cluster.local
```

For example, the `orders` Service in the `commerce` namespace can be accessed via `orders.commerce.svc.cluster.local`. Pods in the same namespace can usually use the short name `orders`, depending on search domains in the Pod's DNS configuration.

DNS enables applications to locate services by name instead of knowing ClusterIPs or Pod IPs. When endpoints change, Service DNS keeps a stable name while the dataplane uses current endpoints.

### Headless Service and StatefulSet

A headless Service is declared with `clusterIP: None`. Instead of returning a representative ClusterIP, DNS can return the addresses of the endpoints. Combined with a StatefulSet, each Pod can receive a stable DNS name based on its ordinal, which is useful for applications needing to identify individual members.

Common naming examples:

```text
db-0.db-headless.data.svc.cluster.local
db-1.db-headless.data.svc.cluster.local
```

Whether DNS publishes endpoints also depends on readiness status and Service configuration, including `publishNotReadyAddresses` if applications need to discover unready members. Consider carefully, as publishing unready endpoints can cause clients to connect to Pods not yet able to serve.

### DNS Does Not Replace Network Connectivity

Successful name resolution only proves DNS returned a record. It does not guarantee:

- Endpoints are healthy.
- NetworkPolicy permits the connection.
- Routes, firewalls, or the dataplane are error-free.
- The application is listening on the expected port and protocol.

Therefore, when DNS returns the right IP yet requests fail, inspect TCP/UDP connectivity, Service endpoints, policies, and the application layer by layer.

## 6. Ingress and Gateway: Bringing External Traffic Into the Cluster

A ClusterIP Service only provides an internal access point. To expose HTTP/HTTPS applications externally, clusters typically use a LoadBalancer together with an Ingress controller or a Gateway implementation.

### Ingress

Ingress is an API describing HTTP/HTTPS routing rules to Services, typically by hostname and path. The Ingress resource itself is just configuration; an Ingress controller is required to watch the resource and enforce routing using a reverse proxy or load balancer.

Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop
spec:
  ingressClassName: public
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
                  number: 80
```

An Ingress controller must be installed and configured for the corresponding class. The name `public` in the example must match an actual `IngressClass`. TLS can be declared in Ingress and requires a Secret containing certificates as configured by the controller.

### Gateway API

Gateway API is a more role-oriented and extensible networking API supporting diverse routing types. Common core objects include:

| Object | Role |
| --- | --- |
| `GatewayClass` | Specifies the controller/implementation managing a Gateway type |
| `Gateway` | Describes entry points, listeners, ports, protocols, and related config |
| `HTTPRoute` | Defines HTTP routing rules to backends |
| `GRPCRoute`, `TLSRoute`, `TCPRoute`, `UDPRoute` | Route types for respective protocols, depending on API version and implementation support |

Gateway API fits when responsibilities need to be separated between infrastructure teams and application teams, or when advanced routing features are required. Ingress remains widely used; the choice depends on controller capabilities and organizational needs.

### LoadBalancer, NodePort, and Internet Entry Paths

External load balancers typically deliver traffic to NodePorts or a dataplane integrated with a `LoadBalancer` Service. Ingress/Gateway receives HTTP/HTTPS traffic and forwards it to backend Services. For TCP/UDP protocols or L4 requirements, a `LoadBalancer` Service or a Gateway implementation supporting those protocols can be used.

Do not confuse LoadBalancer, Ingress, and Service: LoadBalancer provides an entry point from external networks; Ingress/Gateway applies routing rules; Service represents the group of backend endpoints.

## 7. NetworkPolicy: Controlling Which Pods Can Communicate

NetworkPolicy is an API for declaring L3/L4 network policies for Pods. Policies can restrict ingress (incoming traffic to Pods) and egress (outgoing traffic from Pods) by namespace, Pod selector, IP block, and port.

A key point: NetworkPolicy resources only take effect when the cluster's CNI or networking component supports enforcing NetworkPolicy. The API server accepting a manifest does not mean the dataplane is enforcing the policy.

### How Policies Are Applied

- A Pod selected by one or more NetworkPolicies becomes isolated in the ingress or egress direction specified by the policies.
- Allow rules from multiple policies are additive; another policy cannot define a deny rule to override an allow rule like an ordered ACL.
- If no policy selects a Pod for a given direction, that direction defaults to allowing all connections under the standard NetworkPolicy model.
- Once a Pod is isolated in a direction, traffic is permitted only if a matching rule exists across the policies selecting that Pod.

### Example: Allowing Only Frontend to Call Backend

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-orders
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

This policy selects Pods with `app: orders` in namespace `commerce` and only allows TCP port 8080 ingress from Pods with `app: frontend` in the same namespace. Other connections to the selected Pods will be blocked on ingress unless another policy permits them.

To create a default deny, you can select all Pods in a namespace with `podSelector: {}` and declare the ingress/egress directions to isolate without adding allow rules. Then add the necessary allow policies. Check dependent flows such as DNS, metrics, health checks, and external service access to avoid accidentally blocking them.

Standard NetworkPolicy does not provide filtering by URL, HTTP method, JWT, or request payload. L7 requirements call for Ingress/Gateway, a service mesh, or an appropriate firewall/proxy.

## 8. Service Mesh and Add-On Networking Solutions

A service mesh adds a traffic-control layer between services, typically via data proxies alongside each Pod or an alternative proxy architecture. A mesh can provide mTLS, workload identity authentication, retries, timeouts, circuit breaking, traffic splitting, and telemetry.

Common components:

- **Data plane:** proxies handling actual traffic between workloads, such as sidecar proxies or proxies deployed in an ambient model.
- **Control plane:** distributes configuration, certificates, policies, and discovery information to proxies.
- **Identity and mTLS:** authenticates workloads and encrypts service-to-service connections.
- **Traffic management:** percentage-based traffic splitting across versions, timeouts, retries, connection limits, and circuit breaking.
- **Observability:** provides metrics, traces, and logs for inter-service connections.

A service mesh does not replace CNI or Services. CNI provides basic IP connectivity; Services and DNS locate backends; a mesh adds application- or transport-layer policies and traffic control. Some meshes integrate deeply with CNI/eBPF or gateways, yet responsibility boundaries must remain clear.

### When Is a Service Mesh Needed?

A mesh is useful when many services require mutual TLS, consistent identity policies, traffic splitting, or end-to-end telemetry. For small clusters, few services, or simple networking needs, the operational overhead of proxies, certificates, a control plane, and debugging may outweigh the benefits.

Retries must be configured carefully. If the client retries on its own and the mesh also retries, request volume can spike sharply. Retrying non-idempotent write operations can cause duplicate side effects. Define total timeouts, retry limits, and circuit breaker policies based on the application's latency budget.

## 9. Egress and Connectivity to External Systems

Pods often need to call external APIs, databases outside the cluster, or cloud services. The egress path may include:

1. The Pod sends packets through the CNI-configured interface.
2. The node or dataplane routes packets toward the external network.
3. If the external network cannot route Pod CIDRs, the node or an egress gateway may perform SNAT to use a routable address.
4. Firewalls, security groups, NAT gateways, or proxies inspect and forward traffic.
5. DNS resolves the target hostname before connecting.

For workloads needing a stable source IP for allowlisting, a NAT gateway, egress gateway, or controlled SNAT solution can be used. Check whether the CNI/cloud provider preserves Pod IPs, uses node IPs, or assigns dedicated egress addresses.

Egress NetworkPolicy can restrict Pods to calling only needed CIDRs or ports if supported by the CNI. However, L3/L4 policies generally do not understand hostnames or URLs; domain-based egress control may require a proxy or specialized solution.

## 10. Choosing a Solution Based on Requirements

| Requirement | Typical component | What to verify |
| --- | --- | --- |
| Assigning IPs and connecting Pods across nodes | CNI plugin | IPAM, routing, overlay/underlay, MTU, performance, and NetworkPolicy support |
| Calling services by stable names | Service and CoreDNS | Selectors, EndpointSlice, DNS search domains, and TTL/caching |
| Accessing internal cluster services | ClusterIP | Service dataplane, endpoints, and policies |
| Exposing HTTP/HTTPS applications | LoadBalancer paired with Ingress or Gateway | Controller, TLS, hostnames, routing, and health checks |
| Providing external addresses for L4 services | `LoadBalancer` Service or NodePort with LB | Cloud support, firewalls, source IP preservation, and health checks |
| Network segmentation between Pods | NetworkPolicy with supporting CNI | Ingress/egress directions, namespace selectors, DNS, and allow rules |
| mTLS, traffic splitting, inter-service telemetry | Service mesh | Identity, proxy overhead, retries, certificate lifecycle, and operations |
| Egress with a stable source IP | NAT gateway or egress gateway | SNAT, routes, allowlists, and logs/auditing |

Start from concrete requirements: Pod connectivity, discovery, service exposure, security segmentation, or L7 control. Avoid stacking extra layers if an existing component already meets the goal and operates reliably.

## 11. Layer-by-Layer Troubleshooting

When requests fail to travel from client to backend, trace the traffic path rather than changing multiple settings simultaneously.

| Symptom | Layer to inspect | Clues and suggested commands |
| --- | --- | --- |
| Pod gets no IP or fails to reach `Running` | CNI / IPAM | `kubectl describe pod`; CNI and kubelet logs on the node; check available IP range |
| Pod fails calling another Pod on a different node | CNI / routing / MTU / NetworkPolicy | Test Pod IP connectivity; inspect routes, tunnels, policies, and MTU |
| Service exists yet has no backends | Selector / EndpointSlice / readiness | `kubectl get endpointslices`; verify labels and Pod `Ready` status |
| Service works by IP but fails by name | CoreDNS / DNS config | `kubectl exec` to check `/etc/resolv.conf`, DNS queries, and CoreDNS logs |
| DNS returns the right IP yet connection times out | Dataplane / policy / firewall / app | Check TCP/UDP, NetworkPolicy, routes, port listener, and app logs |
| Pod fails calling the Internet | Egress / NAT / DNS / firewall | Check DNS, default routes, SNAT, NAT gateway, and egress policies |
| External cluster access to Ingress fails | LoadBalancer / Ingress controller / Gateway | Check LB address, controller Pods, IngressClass/Gateway, TLS, and backend Services |
| Only some nodes cannot reach a Service | Node dataplane / CNI agent | Compare routes, kube-proxy or eBPF maps, agents, and firewalls between healthy/unhealthy nodes |

Basic commands:

```bash
# Check Pods, nodes, and Services
kubectl get pods -A -o wide
kubectl get services -A
kubectl get endpointslices -A

# View DNS and NetworkPolicy
kubectl get pods -n kube-system
kubectl get networkpolicies -A

# View configuration and events
kubectl describe pod <pod-name>
kubectl describe service <service-name>
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Check Ingress/Gateway configuration
kubectl get ingress,ingressclass -A
kubectl get gateways,httproutes -A
```

Some commands may return "resource type not found" if the cluster has not installed Gateway API CRDs or enabled the corresponding resource types. Verify which resources are actually installed before treating that as an application error.

## 12. Common Misconceptions

- **CNI and Service do the same job:** incorrect. CNI connects Pods to the network; Services provide a stable access point for a group of endpoints.
- **Services create or repair Pods themselves:** incorrect. Workload controllers manage Pods; Services only select and expose endpoints.
- **CoreDNS forwards packets to backends:** incorrect. DNS resolves names; the Service dataplane and network forward connections.
- **An Ingress resource opens an Internet port on its own:** incorrect. An Ingress controller and usually a load balancer or appropriate network entry point are required.
- **NetworkPolicy is enforced simply because the API server accepts the manifest:** incorrect if the CNI does not support policy enforcement.
- **NetworkPolicy controls URLs and HTTP methods:** incorrect. Standard NetworkPolicy primarily restricts L3/L4; L7 control requires a proxy, gateway, or mesh.
- **A service mesh replaces all Pod networking:** incorrect. A mesh adds traffic control and security, while baseline Pod networking still must be deployed.
- **Successful DNS resolution means the service is healthy:** incorrect. Check endpoints, routes, policies, and the application.
- **Every cluster runs kube-proxy:** incorrect. Some CNI dataplanes can replace kube-proxy's Service functions.

## Self-Check

**Scenario 1:** Two Pods on different nodes cannot call each other via Pod IP. Which network-layer components should be checked first?

**Scenario 2:** Service `orders` has a ClusterIP and DNS resolves properly, yet requests time out. In what order would you inspect EndpointSlice, NetworkPolicy, and the dataplane?

**Scenario 3:** An organization wants to allow only frontend to call backend over TCP 8080, while also encrypting and authenticating identities between services. Which parts do NetworkPolicy and a service mesh handle?

**Scenario 4:** An application is reachable via ClusterIP inside the cluster but unreachable by Internet users. Which service exposure layers should be checked?

Suggested answers:

1. Check CNI/IPAM, Pod interfaces and inter-node routes, overlay/underlay, MTU, firewalls, and NetworkPolicy. Confirm both Pods have valid IPs and network state.
2. Check EndpointSlice for ready endpoints and correct ports; check ingress/egress policies; then check kube-proxy or replacement dataplane, routes, and the backend listener.
3. NetworkPolicy restricts L3/L4 connections to TCP 8080 from frontend Pods. A service mesh can provide mTLS, workload authentication, certificate management, and telemetry; configure both layers compatibly so legitimate flows are not blocked.
4. Check the Service type, LoadBalancer address, firewalls/security groups, Ingress controller or Gateway, listeners, TLS, routes to the backend Service, and endpoint readiness.

When designing workload networking, distinguish the Pod connectivity layer, the Service/discovery layer, the service exposure layer, and the security/traffic-control layer. CNI, Services, DNS, Ingress/Gateway, NetworkPolicy, and service meshes complement each other; choosing the right role keeps clusters manageable and failures easy to isolate.
