# Distinguishing Service Discovery, Load Balancing, and Network Access Policy

## Three Different Questions When Workloads Communicate

When multiple applications run on a Kubernetes cluster, a workload needs to locate the service it depends on, traffic needs to be distributed to eligible replicas, and only permitted connections should traverse the network. These three needs are related yet solve three distinct problems:

- **Service discovery:** a client locates the name, address, or set of endpoints of a service it needs to call.
- **Load balancing:** the system selects one or more endpoints to receive traffic in order to distribute connections or requests.
- **Network access policy:** the system decides which Pods are allowed to send or receive traffic based on addresses, namespaces, ports, and protocols.

In Kubernetes, DNS and Services support service discovery; Services together with the data plane or gateways handle forwarding and distributing traffic; NetworkPolicy restricts connections at the network layer. Configuring only one of the three layers can still leave an application unable to work: locating a service name does not mean the connection is permitted, and permitting a connection does not mean traffic is distributed properly.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to clearly separate these responsibilities to design inter-workload communication, control traffic, and diagnose incidents on a cluster.

## Service Discovery: Finding the Right Service

Each Pod has its own IP address, yet that address can change when the Pod is recreated, scaled, or moved to another node. Clients therefore need a name or discovery mechanism more stable than individual Pod IPs.

Kubernetes typically uses a Service to provide a stable DNS name for a group of endpoints. CoreDNS provides internal DNS so Pods resolve Service names. For example, a Pod in the shop namespace can call the catalog Service by its short name catalog; when calling from another namespace, the client can use catalog.shop or the full name catalog.shop.svc.cluster.local depending on the cluster domain.

A standard Service uses a selector to match Pods by label. Controllers watch Services and Pods and update EndpointSlices reflecting the corresponding endpoints. Clients can keep calling the same Service name while backing Pods are replaced or scaled up and down.

~~~mermaid
flowchart LR
    Client[Client Pod] -->|Lookup name| DNS[CoreDNS]
    DNS -->|ClusterIP or endpoint list| Client
    Client -->|Connect to ClusterIP| DP[Service data plane]
    ES[EndpointSlice] -->|Endpoint set| DP
    DP --> P1[Catalog Pod 1]
    DP --> P2[Catalog Pod 2]
    DP --> P3[Catalog Pod 3]
~~~

The diagram illustrates the logical relationship. For a ClusterIP Service, DNS normally returns the Service's ClusterIP; the data plane then forwards traffic to an endpoint. For a headless Service, DNS can return the addresses of individual endpoints so the client chooses its destination directly.

### ClusterIP and Headless Service

A ClusterIP Service provides a stable virtual IP for the lifecycle of the Service. Clients resolve the DNS name to the ClusterIP and connect to the Service port. This is the common choice when clients only need to know how to reach a service without tracking individual backend Pods.

A headless Service is declared with clusterIP: None. It does not allocate a virtual IP as a shared entry point; DNS returns the addresses of endpoints. This is useful when clients need to discover individual members, such as database nodes or brokers with stable identities. Clients or application libraries must pick endpoints themselves and handle errors when members change.

DNS only provides name resolution data. Returning multiple addresses from DNS does not by itself guarantee clients will balance load evenly, detect failed endpoints instantaneously, or retry properly. Outcomes also depend on DNS caching, TTLs, address ordering, and the client's endpoint selection algorithm.

### EndpointSlice Is Endpoint Discovery Data

EndpointSlice represents the addresses and ports of endpoints belonging to a Service. Controllers update EndpointSlices when Pods are added, removed, or change readiness conditions. The data plane and related components use this information to know which endpoints can receive traffic.

You can inspect discovery data with these commands:

~~~bash
kubectl get services -n shop
kubectl get endpointslices -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=catalog
kubectl describe service catalog -n shop
~~~

If a Service exists yet has no endpoints, check the selector, Pod labels, and readiness status. DNS can still resolve a Service name to a ClusterIP even when the endpoint set is empty. Therefore, successful DNS resolution does not prove backends can serve requests.

## Load Balancing: Choosing Endpoints to Receive Traffic

Service discovery tells a client which address to call. Load balancing decides which endpoint receives the traffic. In Kubernetes, a ClusterIP Service provides a virtual address; the cluster's data plane selects an endpoint from the ready endpoint set.

In many clusters, kube-proxy configures forwarding rules using iptables or IPVS. Some platforms use alternative data planes, such as eBPF-based implementations. Implementations vary, yet the goal is forwarding traffic from the Service to a valid endpoint.

Distinguish three layers of load balancing:

| Layer | Common mechanism | Decision made |
| --- | --- | --- |
| L4 Service | ClusterIP, NodePort, LoadBalancer, and cluster data plane | Selects an endpoint for IP/TCP/UDP connections |
| L7 Gateway or Ingress | HTTP host/path, TLS, routes, and policies at the gateway | Selects a backend based on configured HTTP or TLS information |
| Client or service mesh | Client libraries, sidecar proxies, or node proxies | Can select endpoints per request, by latency, retries, or advanced policies |

### Load Balancing at the Service Layer

A ClusterIP Service typically balances at the connection or network flow level, not necessarily per HTTP request. Once a TCP connection is forwarded to a Pod, packets belonging to that connection usually continue going to the same Pod for the duration of the connection.

This means a client using a long-lived HTTP keep-alive connection may send many requests through the same backend. A Service does not automatically redistribute individual requests within that connection. If routing per request, by header, or by path is required, an L7-capable gateway, reverse proxy, or service mesh is needed.

A Service can configure ClientIP session affinity to keep connections from the same client address directed to the same endpoint for a period of time. This mechanism can help applications dependent on local session state, though it can also skew load distribution. For applications able to store sessions in shared stores or use stateless tokens, it is usually better to minimize reliance on affinity.

### Load Balancing from Outside the Cluster

Several Service types and APIs provide access points outside the cluster:

- **NodePort** opens a port on nodes so external traffic can enter the Service.
- **LoadBalancer** asks the platform or an integrated controller to provision an external load balancer.
- **Ingress** provides HTTP/HTTPS routing rules, typically by hostname and path; requires an Ingress controller to enforce.
- **Gateway API** models gateway and route resources in a more structured way, allowing separation between infrastructure and application teams depending on controller support.

NodePort and LoadBalancer generally operate at the network or transport layer. Ingress and Gateway API generally handle HTTP/HTTPS at the application layer. An external LoadBalancer can forward traffic to a gateway or nodes; the gateway then selects a backend Service.

Not every cluster automatically has an external load balancer or Ingress controller. Actual capabilities depend on the cloud provider, installed controllers, and the organization's network configuration.

### Client-Side Load Balancing

With a headless Service, DNS supplies endpoint addresses instead of a shared ClusterIP. Clients can pick an endpoint themselves, rotate among addresses, or use algorithms based on latency and connection health. Some RPC libraries can also perform client-side load balancing.

Client-side balancing offers greater control, yet applications must handle DNS caches, stale endpoints, timeouts, retries, and endpoint list updates. If a client retains Pod addresses too long, it may keep calling a Pod that has already been deleted or replaced.

## NetworkPolicy: Deciding Which Connections Are Allowed

NetworkPolicy is a Kubernetes resource used to describe Pod-level traffic policies. Policies can control:

- **Ingress:** traffic entering selected Pods.
- **Egress:** traffic leaving selected Pods.
- Sources or destinations by Pod selector, namespace selector, or IP block.
- Ports and protocols such as TCP, UDP, or SCTP in supported cases.

NetworkPolicy does not replace Service discovery and does not perform load balancing. It does not create DNS records, pick backends, or distribute requests. It restricts network connections between workloads. Enforcement depends on a network plugin (CNI) that supports NetworkPolicy.

### Default Behavior and How Policies Combine

If no NetworkPolicy isolates the ingress or egress direction for a Pod, the corresponding traffic direction is generally allowed by default. When one or more NetworkPolicies select a Pod for a direction, the Pod becomes isolated in that direction; permitted traffic is the union of allow rules across all applicable policies.

Standard Kubernetes NetworkPolicy expresses allow rules and has no explicit deny rule with higher priority than another allow policy. Consequently, multiple policies selecting the same Pod combine their permitted flows additively. One broad policy can inadvertently reopen a network path another team assumed was blocked.

A default-deny ingress and egress policy can be used to start from a closed posture and then open required flows:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This policy selects every Pod in the shop namespace and isolates both ingress and egress. Pods will need matching allow NetworkPolicies to communicate with DNS, frontend, databases, monitoring systems, or external services.

### Allowing Frontend to Call API

The following example allows Pods labeled app=api to receive TCP port 8080 only from Pods labeled app=frontend in the same shop namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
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
~~~

Here, the policy selects target Pods with app=api. Within a single from entry, podSelector limits sources to the same namespace as the policy. To allow sources from another namespace, combine namespaceSelector and podSelector.

When both selectors sit inside the same item of the from list, they combine with AND: the source must belong to the selected namespace and carry the matching Pod label. If placed as two separate items in the list, the two branches combine with OR.

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: web
        podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

The example above allows frontend Pods in the web namespace to call the API Pods selected by the policy. The namespace label kubernetes.io/metadata.name is usually attached automatically by Kubernetes; verify actual labels in the cluster.

The egress example below assumes frontend is also in the shop namespace. If frontend is in the web namespace as in the cross-namespace example above, the egress policy must be created in the web namespace and select target APIs in the shop namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api-egress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api-egress
  namespace: web
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: shop
          podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
~~~

The ingress policy on the API and the egress policy on frontend must both match for the connection flow to succeed. If frontend has egress isolation and the API has ingress isolation, missing either side can block the connection.

### Allowing API to Call Database

For the API to call the database, verify both directions. An egress policy on API Pods permits outbound connections; an ingress policy on database Pods permits inbound connections. Example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-to-database-egress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-to-database-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 5432
~~~

The two policies above permit TCP port 5432 connections between API and database within the shop namespace. They do not automatically permit DNS, metrics, backups, or other flows. When applying default-deny, enumerate all actual dependencies to avoid disrupting workloads.

### Allowing DNS When Egress Is Isolated

If Pods are egress-isolated, DNS queries can also be blocked. Pods must be allowed to reach the DNS resolver in use. The following example assumes CoreDNS Pods reside in the kube-system namespace, carry label k8s-app=kube-dns, and listen on UDP/TCP port 53:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-egress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

CoreDNS labels and the DNS path can vary across distributions or cluster configurations. Some environments use NodeLocal DNSCache or another resolver; inspect Pod DNS config, actual labels, and how the CNI enforces policies before applying. Opening DNS ports to the wrong target will still leave Pods unable to resolve names.

## NetworkPolicy Is Not an Application Authentication Mechanism

NetworkPolicy primarily controls network traffic at the address, namespace, Pod, port, and protocol layers. It does not authenticate end users, inspect application tokens, understand HTTP path permissions, or replace TLS.

For instance, a policy permitting frontend to connect to the API on port 8080 does not mean every frontend user is authorized to read all data. The API still requires application-layer authentication and authorization. For service-to-service communication, TLS or mTLS may be needed to verify workload identity and protect data in transit.

Distinguish protection layers:

| Mechanism | Question addressed | Scope |
| --- | --- | --- |
| Service discovery | Which name or endpoints does a service have? | DNS, Service, and EndpointSlice |
| Load balancing | Which backend receives the traffic? | Service data plane, gateway, or client |
| NetworkPolicy | Which Pod may connect to which Pod, on which port? | Ingress/egress network traffic |
| TLS/mTLS | Is the connection encrypted and is peer identity verified? | Connection session |
| Application authn and authz | Which actions is the user or service allowed to perform? | Business logic and API |

Never treat one protection layer as a complete replacement for the others. Each layer mitigates a distinct risk.

## Combining the Three Mechanisms in a Request Flow

Suppose frontend in the web namespace needs to call API in the shop namespace. The API has three replicas, each running on a different node. Communication may proceed in this sequence:

1. Frontend looks up the DNS name of the API Service in the shop namespace.
2. DNS returns the ClusterIP of the ClusterIP Service.
3. Frontend opens a connection to the ClusterIP and Service port.
4. The data plane uses the endpoint set from EndpointSlice to pick an eligible API Pod.
5. NetworkPolicy controls the connection by source, destination, port, and protocol; if the flow is not permitted by policy, the connection is blocked.
6. The API Pod accepts the connection, authenticates the request at the application layer, and processes business logic.
7. When an API Pod becomes unready or is replaced, EndpointSlice is updated; new connections are directed to remaining eligible endpoints.

~~~mermaid
sequenceDiagram
    participant FE as Frontend Pod
    participant DNS as CoreDNS
    participant SVC as Service / Data plane
    participant EP as EndpointSlice
    participant API as API Pod

    FE->>DNS: Resolve api.shop.svc
    DNS-->>FE: ClusterIP
    FE->>SVC: Connect ClusterIP:80
    SVC->>EP: Fetch ready endpoints
    EP-->>SVC: List of API Pods
    SVC->>API: Forward connection to selected backend
    Note over FE,API: CNI enforces NetworkPolicy on ingress and egress flows
    API-->>FE: Response
~~~

The diagram summarizes the logic; how the data plane and CNI coordinate at the packet level depends on the implementation. In practice, NetworkPolicy is enforced on the network path and can block connections before the application ever receives a request. Successful name lookup does not imply policies allow the connection.

## Layer-by-Layer Troubleshooting

When a request fails to reach a service, determine whether the fault lies in discovery, load balancing, or access policy instead of randomly changing multiple settings.

| Symptom | Layer to check first | How to check |
| --- | --- | --- |
| Service name fails to resolve | Service discovery / DNS | Check name, namespace, CoreDNS, and Pod DNS config |
| DNS resolves to ClusterIP yet Service has no backends | Discovery / EndpointSlice | Check selector, labels, Pod readiness, and EndpointSlice |
| Endpoints are available yet connection times out | NetworkPolicy or network path | Check ingress/egress policies, CNI, routes, and firewalls |
| Connection to a backend is always refused | Application or targetPort | Check listening port, protocol, and application logs |
| Load piles onto a single backend | Load balancing or client behavior | Check long-lived connections, session affinity, gateway, and client-side balancing |
| DNS returns stale endpoints | DNS cache or headless discovery | Check TTL, client cache, and how clients refresh endpoints |
| Only one namespace cannot call the service | Namespace selector or policy | Check namespace labels, selectors, and applied policies |

Helpful commands:

~~~bash
# Discovery and endpoints
kubectl get svc -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=api
kubectl get pods -n shop --show-labels

# Active network policies
kubectl get networkpolicy -A
kubectl describe networkpolicy allow-frontend-to-api -n shop

# Check Pod config and events
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp

# Test DNS resolution and connectivity from a client Pod with suitable tools
kubectl exec -n web <frontend-pod> -- nslookup api.shop.svc.cluster.local
kubectl exec -n web <frontend-pod> -- wget -S -O- http://api.shop.svc.cluster.local
~~~

Connectivity checks require the client image to include the corresponding tools. Not every production container includes nslookup, curl, or wget; an organization-approved debug Pod in the same namespace under similar network policies can be used.

When reviewing NetworkPolicy, inspect all policies selecting the source Pod and destination Pod. Because allow policies combine additively, reading a single policy in isolation can lead to false conclusions about the final allowed connectivity. Also confirm the CNI actually supports NetworkPolicy and has enforcement enabled.

## Design Principles

- Use Services and DNS so clients locate services by stable names.
- Use EndpointSlices and readiness to observe and update the set of backends eligible for traffic.
- Choose ClusterIP for internal communication; use a headless Service when clients need to discover individual endpoints.
- Understand that L4 Services generally distribute connections, whereas per-HTTP-request routing requires an appropriate gateway, proxy, or service mesh.
- Do not treat multi-record DNS as a complete load-balancing mechanism; clients must handle caching, failed endpoints, and backend selection.
- Base network policies on actual communication needs, opening only required ports and directions.
- When isolating egress, inspect and permit DNS along with mandatory dependencies.
- Remember that standard NetworkPolicy combines allow rules additively and does not replace application authentication or TLS.
- Check both destination ingress policies and source egress policies when a connection is blocked.
- Monitor discovery, backend health, load distribution, and connection errors as distinct signals.

Service discovery helps workloads locate services; load balancing steers connections to eligible backends; NetworkPolicy restricts permitted communication paths. When these three layers are understood and configured properly, operations teams can build clear communication flows, distribute load predictably, and minimize unnecessary network exposure across the Kubernetes cluster.
