# Distinguishing Internal Connectivity from External Cluster Access

In Kubernetes, Pods often need to communicate with one another to handle a request: a frontend calls an API, the API queries a cache or database, and a worker sends results to another service. At the same time, users and external systems also need an access path to the application running inside the cluster. These two types of connectivity are related, yet they differ in addressing, entry points, routing mechanisms, and security boundaries.

**Internal cluster connectivity** is traffic between workloads or components residing within the network provided by the cluster. **External cluster access** is traffic originating from clients outside the cluster's Pod network entering a published service endpoint. Kubernetes provides multiple layers to achieve both goals, ranging from Pod IPs and Services to NodePort, LoadBalancer, Ingress, and the Gateway API.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners study workload discovery and lifecycle on a cluster. Distinguishing internal traffic paths from external access paths helps in designing Services, DNS, routing, network controls, and troubleshooting connectivity failures when deploying applications on Kubernetes.

## 1. Looking from the Client's Perspective

Before choosing a Service type, determine where the client is located and where it needs to connect:

- A Pod calling another Pod in the same namespace.
- A Pod calling a Service in another namespace.
- A process on a node or an administrative component accessing an application's API.
- Internet users accessing a public website or API.
- A system in an organization's private network accessing the application over a private network or VPN.
- A workload inside the cluster calling an external service such as a payment API, managed database, or object storage.

Two directions are frequently confused:

- **Inbound to the cluster:** an external client initiates a connection to an application inside the cluster.
- **Egress out of the cluster:** a Pod initiates a connection to an external service.

An Ingress or LoadBalancer Service primarily solves publishing an inbound entry point. They do not automatically define egress policies for Pods. To control outbound traffic, you need to consider NetworkPolicies, firewalls, NAT, egress gateways, or infrastructure network policies.

| Traffic type | Example | Commonly used components |
|---|---|---|
| Pod to Pod | An API calling a worker or another Pod | Pod IP, CNI, and cluster network routing |
| Pod to internal Service | Frontend calling orders-api | ClusterIP Service and internal DNS |
| External client to application | Browser opening a website | NodePort, LoadBalancer, Ingress, or Gateway |
| Pod to external service | Worker calling a partner API | Egress routing, NAT, firewall, proxy, or egress gateway |

## 2. Pod Network and Pod IP Addresses

Kubernetes relies on a network plugin (CNI) to provide networking for Pods. In the standard Pod networking model, each Pod has its own IP address, and Pods can communicate with each other over the cluster network without application-level address translation.

For example:

- Pod frontend has IP 10.244.1.12.
- Pod orders-api has IP 10.244.2.23.
- Pod cache has IP 10.244.3.18.

The frontend can send requests to the API's Pod IP if network routing allows it. However, Pods can be deleted and recreated during rollouts, self-healing, or autoscaling. A new Pod may receive a different IP. Therefore, applications should generally not store Pod IPs as long-term addresses.

A Pod IP is the address of a running instance. It is not a stable service name and does not replace Service discovery.

### Pod-to-Pod Communication

A basic communication flow:

1. The application in the source Pod opens a connection to the IP and port of the destination Pod.
2. The Pod's network namespace sends packets out through the Pod network interface.
3. The cluster's CNI and data plane route the packets to the destination node or Pod.
4. The destination Pod receives the packets on the port where the process is listening.

Implementation details depend on the CNI. Some plugins use an overlay network; some route directly over the underlay network; some use eBPF or other mechanisms. Learners should understand that Kubernetes defines the Pod networking model, while the network plugin implements the concrete transport path.

`containerPort` in a Pod spec describes the container's port and can be used by Services or other tools. Declaring `containerPort` by itself does not open a firewall, does not create a Service, and does not expose the application externally.

## 3. Service: A Stable Access Point for Workloads

A Service provides a stable address and port for clients to call a matching group of endpoints. For a standard Service, a selector picks Pods by label; Kubernetes maintains EndpointSlices to represent the endpoints used by the Service.

Internal Service example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

In this example:

- `port: 80` is the port clients use to call the Service.
- `targetPort: 8080` is the destination port on the Pod endpoint.
- `selector` selects Pods with the label `app=orders-api`.
- `type: ClusterIP` creates a cluster-internal access point.

When a Pod is replaced, the Pod address may change, but the Service keeps a stable access point. The controller updates EndpointSlices according to matching Pods and their readiness states.

### Internal DNS

Kubernetes typically integrates DNS service discovery. For a Service named `orders-api` in the `shop` namespace, the full DNS name usually takes the form:

~~~text
orders-api.shop.svc.cluster.local
~~~

The `cluster.local` suffix is a common default but can be configured differently in a cluster. Pods in the same namespace can usually call the short name `orders-api`; Pods in other namespaces should use `orders-api.shop` or the full name.

Example of a frontend in the `web` namespace calling the API:

~~~text
http://orders-api.shop.svc.cluster.local
~~~

DNS helps clients locate a Service address without knowing individual Pod IPs. If the Service is `ClusterIP`, DNS typically returns the ClusterIP; the cluster's data plane forwards the connection to an eligible endpoint.

### Headless Service

A Headless Service is declared with `clusterIP: None`. It does not provide a single shared virtual IP for load balancing traffic. DNS can return the addresses of individual endpoints instead of a ClusterIP.

A Headless Service is useful when clients need to discover individual Pods, such as a StatefulSet with stable network identities for each replica. When using this type, the application or client library may need to select endpoints and handle load balancing itself.

### ExternalName

An `ExternalName` Service creates a DNS CNAME alias to an external domain name:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: billing-provider
  namespace: shop
spec:
  type: ExternalName
  externalName: api.partner.example
~~~

Clients inside the cluster can access `billing-provider.shop.svc.cluster.local`, and DNS returns an alias to `api.partner.example`. `ExternalName` does not create a proxy, does not allocate a ClusterIP, and does not forward packets itself. Clients still need to resolve and connect to the external destination address; egress policies and TLS must still be handled appropriately.

## 4. ClusterIP: Internal Cluster Connectivity

`ClusterIP` is the default Service type. It creates a virtual IP address reachable from the cluster network according to the network configuration, suitable for communication between workloads.

Typical flow:

~~~mermaid
flowchart LR
    A["Pod frontend"] --> B["DNS: orders-api.shop"]
    B --> C["Service ClusterIP"]
    C --> D["Service data plane"]
    D --> E["EndpointSlice"]
    E --> F["Pod orders-api"]
~~~

The client does not need to know which Pod handles the request. The Service data plane selects an eligible endpoint based on configuration and endpoint status. Forwarding can be implemented by kube-proxy with iptables/IPVS or another data plane such as eBPF, depending on the cluster.

`ClusterIP` is not a public exposure point to the Internet. External clients normally have no route to the Service/Pod network and cannot reach a ClusterIP directly. Private network setups or tunnels may allow external access, but those are additional infrastructure configurations, not the default meaning of `ClusterIP`.

### When to Use ClusterIP?

- Internal APIs called only by workloads inside the cluster.
- Caches or databases that only need to be accessed by applications inside the cluster.
- Backend components that do not need a public address.
- Backend targets for an Ingress or Gateway controller.

For multi-tier systems, keep backend services as `ClusterIP` and expose only the entry points that truly need external access.

## 5. NodePort: Exposing via a Port on Nodes

A `NodePort` Service opens a port on every node in the cluster. External clients can reach `NodeIP:NodePort` if routing and firewalls permit.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-nodeport
spec:
  type: NodePort
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      nodePort: 30080
~~~

In common default configurations, the `NodePort` range is `30000-32767`, though a cluster can configure a different range. If `nodePort` is omitted, the API server typically assigns a port within that range automatically.

Clients can call:

~~~text
http://<node-ip>:30080
~~~

The Service data plane on the node receives traffic on the NodePort and forwards it to an eligible endpoint. The actual path depends on `externalTrafficPolicy`, kube-proxy, or the cluster's data plane.

### Advantages and Limitations

`NodePort` is simple and useful for lab environments, self-managed clusters, or when an external load balancer needs a stable target port. However:

- Clients need to know node addresses and the NodePort.
- Opening firewalls on the node network may require separate operations.
- Node changes or unstable node IPs complicate client configuration.
- Each Service requires its own NodePort within the configured range.
- Managing TLS, host/path routing, and multiple applications typically requires an additional proxy layer.

`NodePort` does not automatically create public DNS, does not provision a load balancer, and does not configure infrastructure provider firewalls.

### externalTrafficPolicy

For `NodePort` or `LoadBalancer` Services, `externalTrafficPolicy` can be `Cluster` or `Local`:

- `Cluster` allows the node receiving traffic to forward it to an endpoint on another node. The path may add an extra hop across the cluster network, and the client's source IP may be altered depending on the data plane.
- `Local` forwards traffic only to local endpoints on the node receiving the traffic. This often preserves the client's source IP, but a node without a local endpoint cannot serve traffic; proper load balancer/health checks are needed to avoid sending traffic to nodes with no endpoints.

Choosing `Local` requires examining Pod distribution and load balancer health check behavior. Do not switch to it solely to preserve source IP without verifying traffic distribution capability.

## 6. LoadBalancer: An Entry Point from External Infrastructure

A `LoadBalancer` Service requires the Kubernetes environment to integrate with an external load balancer. In cloud environments, a cloud controller or corresponding integration can request the provider to provision a load balancer and assign an access address.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-public
spec:
  type: LoadBalancer
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

After infrastructure provisions the load balancer, the address usually appears in `status.loadBalancer`. Provisioning time and configuration options depend on the cloud provider or bare-metal solution such as MetalLB.

### External and Internal LoadBalancers

A `LoadBalancer` can be public or private depending on the provider integration and annotations/configuration. An internal load balancer accepts traffic only from connected private networks, such as a VPC or corporate network. A public load balancer can accept traffic from the Internet if firewalls and network policies allow it.

Do not assume every `LoadBalancer` Service is public on the Internet. Check the assigned address, load balancer type, subnets, firewall/security groups, and provider configuration.

### When to Use LoadBalancer?

- Exposing a TCP/UDP service directly.
- Needing a stable IP or DNS address provisioned by infrastructure.
- Wanting an external entry point to the cluster without manually managing proxies on each node.
- Needing a private load balancer for clients on a private network.

Each `LoadBalancer` Service may create a separate load balancer and incur cost. For multiple HTTP services, using a single L7 entry point such as Ingress or Gateway is often more cost-effective than creating a dedicated load balancer for each application, depending on the architecture and provider.

## 7. Ingress: HTTP/HTTPS Routing to Multiple Services

Ingress is a Kubernetes API that describes HTTP/HTTPS routing rules from outside the cluster to Services inside it. An Ingress resource itself does not process packets. An **Ingress controller** must be installed and configured to watch Ingress resources and enforce those rules.

An Ingress controller is often exposed via a `LoadBalancer` or `NodePort` Service. The access flow can look like:

~~~mermaid
flowchart TD
    A["Browser or API client"] --> B["Public DNS"]
    B --> C["Load balancer / entry point"]
    C --> D["Ingress controller"]
    D --> E["Host and path rules"]
    E --> F["Service ClusterIP"]
    F --> G["Backend Pod"]
~~~

Ingress example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop
  namespace: shop
spec:
  ingressClassName: public
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 80
          - path: /
            pathType: Prefix
            backend:
              service:
                name: storefront
                port:
                  number: 80
~~~

The Ingress controller can route `shop.example.com/api` to the `orders-api` Service and remaining paths to `storefront`. Support for path rewriting, timeouts, rate limiting, authentication, and advanced features depends on the controller and corresponding annotations.

### TLS

An Ingress can reference a Secret containing a certificate and private key so the controller can terminate TLS. DNS, the certificate, the Secret, and the controller configuration must match the hostname. Declaring TLS in an Ingress does not automatically purchase or renew certificates; a system such as cert-manager can be used to automate certificate lifecycle if installed.

### Limitations

The standard Ingress API focuses on HTTP/HTTPS and basic host/path rules. Extended behaviors generally depend on the controller. An Ingress resource does not replace NetworkPolicies, firewalls, or egress mechanisms.

## 8. Gateway API: A More Extensible Exposure and Routing Model

The Gateway API is a set of Kubernetes APIs aimed at a more flexible routing model with clearer separation of responsibilities. Key resources include:

- **GatewayClass:** describes a class of Gateways implemented by a controller.
- **Gateway:** defines an entry point, listeners, ports, protocols, and related configuration.
- **HTTPRoute:** describes HTTP routing rules to backends.

The Gateway API requires a supporting controller and the corresponding CRDs to be installed. Creating a Gateway or HTTPRoute without a compatible controller will not automatically create a working entry point.

Concise example:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-gateway
  namespace: shop
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      allowedRoutes:
        namespaces:
          from: Same
~~~

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shop-route
  namespace: shop
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - shop.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api
      backendRefs:
        - name: orders-api
          port: 80
~~~

The example uses `example-gateway-class` for illustration; replace it with the actual `GatewayClass` provided by the controller in the cluster. The Gateway API supports multiple route types and models for sharing a Gateway across teams, though specific features still depend on the controller.

### Choosing Between Ingress and Gateway API

Ingress fits basic HTTP/HTTPS needs and existing controller ecosystems. The Gateway API fits scenarios needing a clearer listener/route model, permission separation between infrastructure and application teams, or advanced route types supported by the controller.

Do not choose based solely on the API name. Check the controller running in the cluster, supported features, TLS management, security policies, and entry-point costs.

## 9. Comparing Service Exposure Approaches

| Mechanism | Primary scope | Access point | Best suited for |
|---|---|---|---|
| Pod IP | Pod network | Individual Pod IP | Direct communication, debugging, or applications intentionally discovering endpoints |
| ClusterIP | Cluster internal | Virtual IP and Service DNS | Internal-only APIs/backends |
| Headless Service | Internal discovery | DNS returns endpoints | StatefulSets or clients needing to know individual Pods |
| ExternalName | Internal DNS alias to external name | CNAME | Mapping an internal service name to an external hostname |
| NodePort | Node network and clients with routes to nodes | Node IP + NodePort | Labs, bare-metal, or backends for an external load balancer |
| LoadBalancer | Infrastructure outside the cluster | Load balancer IP/DNS | Exposing TCP/UDP or dedicated entry points for a service |
| Ingress | L7 HTTP/HTTPS | Host/path via Ingress controller | Multiple web/API services sharing an entry point |
| Gateway API | HTTP/TCP/TLS depending on controller and supported routes | Listeners and routes via Gateway controller | Role-separated routing and extensibility |

No single option fits every service. A common architecture uses `ClusterIP` for internal backends, Ingress or Gateway for external HTTP/HTTPS, and `LoadBalancer` directly for services requiring specific protocols or exposure methods.

## 10. Distinguishing Inbound, Internal, and Egress in an Architecture

Suppose an e-commerce application consists of `storefront`, `orders-api`, `inventory`, and an external payment API:

- `storefront` calls `orders-api.shop.svc.cluster.local` over `ClusterIP`.
- `orders-api` calls `inventory.shop.svc.cluster.local` over `ClusterIP`.
- Users access `shop.example.com` via public DNS, a load balancer, and Ingress/Gateway.
- `orders-api` calls `api.partner.example` through the cluster's egress path.

Overall diagram:

~~~mermaid
flowchart TD
    U["Internet user"] --> DNS["Public DNS"]
    DNS --> LB["Public Load Balancer"]
    LB --> GW["Ingress / Gateway controller"]
    GW --> SVC["Service ClusterIP: storefront"]
    SVC --> FRONT["Pod storefront"]
    FRONT --> API_SVC["Service ClusterIP: orders-api"]
    API_SVC --> API["Pod orders-api"]
    API --> INV_SVC["Service ClusterIP: inventory"]
    INV_SVC --> INV["Pod inventory"]
    API --> EGRESS["Egress gateway / NAT / firewall"]
    EGRESS --> PARTNER["External payment API"]
~~~

In the diagram:

- The path from the Internet to the Gateway is inbound.
- The paths between Pods via `ClusterIP` are internal traffic.
- The path from `orders-api` to the partner is egress.

These flows can pass through different network components and policies. Exposing a Service does not automatically allow every Pod or client to access it; NetworkPolicies and firewalls can still restrict the paths.

## 11. NetworkPolicy: Controlling Who Can Connect

Services and Ingress/Gateway help locate and route to an application. `NetworkPolicy` controls L3/L4 traffic to or from selected Pods. They solve two different problems.

For example, allow only Pods with label `role=frontend` to call `orders-api` Pods on TCP port 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

In this example, the policy-level `podSelector` selects destination Pods in the `shop` namespace. The selector inside `from` also selects source Pods in the same namespace because no `namespaceSelector` is declared. To allow Pods from another namespace, declare an appropriate `namespaceSelector` and verify namespace labels.

Key principles:

- A `NetworkPolicy` takes effect only if the network plugin supports policy enforcement.
- A Pod is isolated in a given direction only when a policy selects that Pod for that direction.
- Once a Pod is isolated, only traffic allowed by applicable policies is permitted through.
- Standard `NetworkPolicy` focuses on L3/L4; it does not replace a WAF or HTTP path/header policies.
- An ingress policy does not by itself create an access point from the Internet and does not open firewalls outside the cluster.

To protect an application, consider both ingress and egress policies. For example, `orders-api` might accept traffic only from `storefront` and be permitted to egress only to `inventory`, DNS, and required partner APIs.

## 12. Source IP, TLS, and Security Boundaries

### Source IP

The IP address seen by the application may differ from the original client IP due to NAT, proxies, or load balancers. `externalTrafficPolicy: Local` can help preserve source IP on some NodePort/LoadBalancer paths, though behavior depends on the data plane and provider. With HTTP proxies, headers such as `X-Forwarded-For` or `Forwarded` can carry client information; applications should trust these headers only when arriving from configured trusted proxies.

Do not rely on observed source IP as the sole proof of client identity. Application authentication, TLS, and access policies remain necessary.

### TLS Termination

TLS can be terminated at the load balancer, Ingress/Gateway controller, or the application inside the Pod itself. Each choice creates different trust boundaries:

- **TLS at the load balancer:** the leg from the client to the load balancer is encrypted; the leg from the load balancer into the cluster may be HTTP or TLS depending on configuration.
- **TLS at Ingress/Gateway:** the proxy receives TLS and can forward HTTP or HTTPS to the backend.
- **End-to-end TLS to the Pod:** the backend application terminates TLS itself; the proxy can pass the connection through or establish a separate TLS connection to the backend.

If sensitive data traverses multiple networks, clearly identify which legs are encrypted and how certificates are verified at each hop.

### Do Not Confuse Service Exposure with Authorization

Reachability of an address does not mean the caller is authorized to use an API. `LoadBalancer`, `Ingress`, and `Gateway` establish the path; authentication, authorization, `NetworkPolicy`, firewalls, and application security controls decide who is permitted access.

## 13. Troubleshooting Internal and External Connectivity

When a request fails, identify the first point where the path breaks. Avoid changing DNS, Services, NetworkPolicies, and firewalls simultaneously, as that makes it hard to pinpoint the cause.

### Pod Cannot Call an Internal Service

Check:

~~~bash
kubectl get svc -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=orders-api
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe svc orders-api -n shop
~~~

Common causes:

- The Service selector does not match Pod labels.
- Pods are not Ready and are excluded from normal endpoints.
- `targetPort` does not match the port the application is listening on.
- The application binds only to loopback instead of the Pod network interface.
- DNS fails to resolve or the client uses the wrong namespace/name.
- A `NetworkPolicy` blocks ingress or egress.
- The CNI/data plane or node is experiencing issues.

### Pod Cannot Resolve DNS Names

~~~bash
kubectl get pods -n kube-system
kubectl get svc -n kube-system
kubectl describe pod <client-pod> -n shop
~~~

Inspect DNS Pods, CoreDNS or the corresponding DNS service, `dnsPolicy`, resolver configuration, DNS `NetworkPolicy`, and Service/namespace names. For Pods using `hostNetwork`, check `dnsPolicy` appropriately if cluster DNS is needed.

### External Client Cannot Connect

Check in order:

1. Does public DNS point to the expected address?
2. Has the `LoadBalancer` been assigned an IP/hostname and is its status ready?
3. Do firewalls/security groups allow the required ports?
4. Is the `NodePort` or Ingress/Gateway listener receiving traffic?
5. Does the `IngressClass`/`GatewayClass` have an active controller?
6. Do the host/path/route match the request?
7. Does the backend Service have Ready endpoints?
8. Does `NetworkPolicy` allow the controller or traffic source to reach the Pods?
9. Are the TLS certificate, hostname, and chain valid?

Useful commands:

~~~bash
kubectl get svc -A
kubectl get ingress -A
kubectl describe ingress <ingress-name> -n <namespace>
kubectl get gateway,httproute -A
kubectl get pods -A -o wide
kubectl get networkpolicy -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
~~~

If the cluster does not have Gateway API CRDs installed, `kubectl get gateway,httproute` may report unrecognized resources. That is not necessarily an application error; verify whether the API/controller is deployed.

### Pod Cannot Call an External Service

This is an egress issue, not an Ingress issue. Check:

- Does DNS resolve the target hostname?
- Does the Pod have an egress `NetworkPolicy` allowing it?
- Do the node or cluster have outbound routes/NAT?
- Is a firewall, proxy, or egress gateway blocking traffic?
- Does the target service enforce a source IP allowlist?
- Are the TLS certificate, SNI, and system time valid?

## 14. Common Misconceptions

**"A Pod IP is a stable address for applications to store."** Pods can be recreated and receive different IPs. Use Service DNS for a stable access point.

**"ClusterIP can be accessed from the Internet."** `ClusterIP` is an internal address under the standard model. External exposure requires `NodePort`, `LoadBalancer`, Ingress/Gateway, or configured private networking.

**"containerPort opens a port externally."** `containerPort` only documents a port in the Pod spec. It does not create a Service, configure firewalls, or allocate an external access address.

**"An Ingress resource creates a load balancer on its own."** Ingress requires a controller. The controller may be exposed via `LoadBalancer` or `NodePort`, depending on deployment.

**"A LoadBalancer Service is always public."** A `LoadBalancer` can be internal/private or public depending on the integration and infrastructure configuration.

**"Tolerations or NetworkPolicies create access paths."** Tolerations relate to scheduling; `NetworkPolicy` filters traffic. Neither replaces a Service or an external entry point.

**"Ingress and egress are the same direction."** Ingress is traffic entering a workload; egress is traffic initiated by a workload going out. Network paths and policies can differ.

**"NetworkPolicy can be used to route HTTP by URL."** Standard `NetworkPolicy` controls L3/L4. Host/path routing belongs to Ingress, Gateway, or an L7 proxy.

## 15. Self-Check

1. A frontend Pod calls an API in a different namespace. What address should be used to avoid depending on Pod IPs? Why must the namespace be specified?
2. Why is `ClusterIP` suitable for internal backends but not a default Internet entry point?
3. How does `NodePort` differ from `LoadBalancer` in terms of access address and infrastructure components?
4. An Ingress resource has been created, but the hostname is unreachable. Which components should be verified first?
5. A Pod can call internal Services but cannot reach a partner API. Why should you investigate egress instead of modifying Ingress?
6. Does a `NetworkPolicy` allowing frontend to call `orders-api` automatically expose `orders-api` to the Internet? Explain.
7. When an application needs the original client IP behind a proxy, why must source IP or forwarded headers be configured in a controlled way?

By distinguishing internal connectivity, inbound, and egress traffic, learners can choose the right Service type, use stable DNS, expose applications as needed, and place network policies at the proper layer. This forms the foundation for deploying secure, scalable, and diagnosable traffic routing in Kubernetes.
