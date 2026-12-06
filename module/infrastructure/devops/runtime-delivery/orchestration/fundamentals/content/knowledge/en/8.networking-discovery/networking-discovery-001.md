# Distinguishing Node Network, Workload Network, and Service Addresses

## Why Is It Necessary to Distinguish Address Layers?

In a Kubernetes cluster, an application may simultaneously involve node IP addresses, Pod IP addresses, and Service addresses. These three types of addresses serve different purposes. If a node address is mistakenly used instead of a Pod IP, or if a Pod IP is hardcoded in client configuration, the application can lose connectivity when a Pod is recreated or moved to another node.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand how workloads communicate, are discovered via DNS, and receive traffic through Services. The foundation of that is distinguishing the three layers:

| Network or address layer | Represented object | Primary purpose |
|---|---|---|
| Node network | Physical or virtual machine participating in the cluster | Connects nodes to the control plane, other nodes, infrastructure networks, and external clients |
| Workload network (Pod network) | Running Pods on the nodes | Enables Pods to communicate with other Pods according to the cluster networking model |
| Service address | Logical Service and its set of endpoints | Provides a stable access point, hides Pod IP changes, and distributes traffic to eligible Pods |

A cluster may also use an external address provided by a load balancer or public DNS. This address is an external entry point and is not identical to a node IP, Pod IP, or ClusterIP.

## 1. Three Common Address Types in a Cluster

### Node IP: Address of a Machine Participating in the Cluster

Each node has one or more network interfaces and IP addresses on the infrastructure network. Kubernetes typically publishes node addresses via the Node status field:

- **InternalIP:** the node address used for internal communication within the infrastructure or cluster.
- **ExternalIP:** an address that can be used to reach the node from outside if the environment allocates and configures that address.
- **Hostname:** the machine name that Kubernetes records for the node.

The node IP belongs to the host network, such as a VPC subnet, a data center network, or an enterprise private network. It is typically used for node-to-node connectivity, kubelet access, NodePort traffic paths, and certain cluster control flows.

A node IP exists for the lifecycle of the machine or instance. When a node is replaced, its address may change depending on how the infrastructure allocates addresses.

### Pod IP: Address of a Pod

Each regular Pod has its own network namespace and is assigned an IP address in the Pod network. Containers within the same Pod share that network namespace, so they share the same IP address and network port space. Two containers in a Pod cannot bind the same address/port pair on the same protocol and namespace.

Pod IPs are allocated through the node's network integration, typically a CNI plugin along with an IPAM mechanism. Pods may be recreated during rollouts, self-healing, or replica scaling; a new Pod may receive a different IP. Therefore, a Pod IP is typically used for internal communication and diagnostics, and should not be persisted as a long-term service address.

According to the Kubernetes networking model, Pods can communicate with other Pods using Pod addresses without NAT at the model level. CNI plugins implement this model using direct routing, bridges, overlay tunnels, or another dataplane. NetworkPolicy can restrict permitted communication flows if the networking solution supports enforcement.

### Service IP: Stable Logical Address

A Service provides a stable logical address for a group of endpoints. For a standard Service, the API server allocates a **ClusterIP** from the cluster's Service CIDR. Clients access the ClusterIP and Service port; the cluster dataplane selects an eligible endpoint and forwards traffic to the corresponding Pod IP and target port.

ClusterIP is typically a virtual address handled by the dataplane, not an address assigned directly to a node's network interface. A Service can outlive its backend Pods. When a Pod is replaced, the endpoint set is updated, while clients continue using the same Service name and ClusterIP.

Some Service types have additional access addresses such as NodePort or LoadBalancer. These addresses extend the entry points of the Service but still represent the logical service, not the individual address of each Pod.

## 2. Node Network: The Network of Cluster Hosts

The node network is the network layer used by the node's operating system. It consists of physical or virtual interfaces, routing tables, gateways, firewalls, and infrastructure network policies. On a Linux node, this information can be observed with OS tools.

A node typically needs connectivity to:

- The API server so kubelet can register the node, receive Pod information, and report status.
- Other nodes to forward Pod traffic or control plane data according to the cluster architecture.
- Registries, DNS, storage backends, metadata services, or infrastructure services depending on the workload.
- Clients or external networks if the node is used as a traffic-receiving point.

The node network is not the Pod network. A Pod has its own address inside its network namespace; a node has its own address on the host network. CNI can bridge the two layers via veth pairs, bridges, routes, tunnels, or other dataplane mechanisms.

### InternalIP and ExternalIP Addresses

You can inspect node addresses with:

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
~~~

In the output, InternalIP and ExternalIP are the addresses Kubernetes records for the node. Not every cluster has an ExternalIP; many clusters use only private addresses and route external traffic through load balancers or gateways.

Some Pods need to use the node's network namespace directly via the hostNetwork field. In that case, the Pod shares the host network, typically sees node addresses, and can bind ports on the node. This configuration reduces network isolation between the Pod and the node and introduces a risk of port conflicts with other processes. Use hostNetwork only when there is a clear requirement.

The hostPort field differs from hostNetwork. hostPort maps a port on the node to a container port; the Pod can still have its own network namespace and Pod IP. Both hostPort and hostNetwork require considering port conflicts and node security policies.

## 3. Workload Network: Pod IP and How Pods Communicate

### Network Namespace and Pod IP

Each regular Pod has its own network namespace. The CNI plugin is invoked by the runtime when creating the Pod sandbox to configure the network interface and allocate an IP address. A Pod may have an interface such as eth0 inside its network namespace; the address and routes are configured so the Pod communicates according to the cluster networking model.

Containers in the same Pod share:

- The Pod's IP address.
- The network namespace and routing table.
- The TCP/UDP port space.

This allows helper containers to communicate with the main container over localhost. For example, a sidecar proxy can accept connections from the application on loopback within the same Pod. If two containers listen on the same port and protocol, they can conflict.

### Pod-to-Pod on the Same Node and Across Nodes

When two Pods are on the same node, the CNI dataplane can forward traffic through a bridge, route, or another mechanism on the node. When two Pods are on different nodes, traffic must traverse the network between nodes. Depending on the CNI, packets may be encapsulated in an overlay tunnel or routed directly over the infrastructure network.

~~~mermaid
flowchart LR
    subgraph NA[Node A - Node IP A]
        subgraph PA[Pod A - Pod IP A]
            A[Container A]
        end
        DA[CNI dataplane A]
        A --- DA
    end
    subgraph NB[Node B - Node IP B]
        DB[CNI dataplane B]
        subgraph PB[Pod B - Pod IP B]
            B[Container B]
        end
        DB --- B
    end
    DA <-->|Route or overlay via node network| DB
~~~

The diagram illustrates the high-level relationship. A CNI may use eBPF, overlays, pure routing, or another implementation; not every cluster has a bridge exactly as drawn. The key point is that Pod IPs are routed via the cluster dataplane and the node network provides the transport path between nodes.

Pod IPs are reachable from other Pods in the cluster, but are not directly reachable from the Internet by default. External access depends on routes, firewalls, NAT, gateways, and environment policies. External clients typically use a LoadBalancer or NodePort Service, or an entry point such as Ingress/Gateway.

### CNI and NetworkPolicy

Container Network Interface (CNI) is the plugin interface for runtimes to configure networking for a Pod sandbox. A CNI plugin or cluster networking solution can:

- Allocate and release IP addresses for Pods.
- Create interfaces and configure routes inside the network namespace.
- Connect Pods to the node network and the Pod network on other nodes.
- Provide or coordinate enforcement of NetworkPolicy.

NetworkPolicy describes permitted ingress/egress traffic by selector, namespace, protocol, and port. Enforcement capability depends on the CNI or network dataplane in use. Creating a NetworkPolicy object in the API is not sufficient to guarantee traffic filtering if the network plugin does not support enforcement.

NetworkPolicy controls Pod-layer communication within the scope supported by the plugin. It does not replace node firewalls, VPC security groups, API server access controls, or application-layer authentication.

## 4. Service Address: A Stable Access Point for Workloads

Pod IPs change with the Pod lifecycle. If clients store Pod IPs directly, clients must continuously update addresses when workloads roll out or self-heal. Service solves this problem with a stable logical address and a mutable set of backends.

For a Service with a selector:

1. The operator creates a Service and declares a selector matching Pod labels.
2. The EndpointSlice controller watches Pods and updates EndpointSlices containing addresses, ports, and endpoint conditions.
3. kube-proxy or a replacement dataplane watches Services and EndpointSlices.
4. When a client sends traffic to the Service IP and port, the dataplane selects an endpoint and forwards it to the Pod.

A Service is not a Pod or an application proxy process. It is an API abstraction; traffic forwarding is performed by kube-proxy or the networking solution's dataplane. Many clusters use iptables, IPVS, or nftables; some CNIs replace kube-proxy with an eBPF dataplane.

### Distinguishing ClusterIP, port, and targetPort

A Service can have multiple ports. Three fields are commonly confused:

| Field | Meaning |
|---|---|
| clusterIP | Stable virtual address of the Service within the cluster |
| port | Port that clients use when calling the Service |
| targetPort | Port on the endpoint Pod to which traffic is forwarded |
| nodePort | Port opened on nodes for NodePort or LoadBalancer Services |

For example, a client calls the Service on port 80, while the application inside the Pod listens on port 8080. The Service receives on port 80 and forwards to targetPort 8080. If targetPort uses a name, that name must match a named containerPort in the Pod template.

The containerPort field primarily describes the port the container is expected to use and supports port name references. It does not automatically open a socket in the application, nor does it guarantee that a process is actually listening on that port.

## 5. Service Types and Access Scope

| Service type | Address or entry point | Usage scope |
|---|---|---|
| ClusterIP | ClusterIP from the Service CIDR | Default; intra-cluster access |
| NodePort | NodeIP:NodePort, along with Service ClusterIP | Opens a port on nodes; requires appropriate firewalls and routes |
| LoadBalancer | External address provisioned by infrastructure or controller | Provides an entry point from outside the cluster if supported by the environment |
| ExternalName | DNS CNAME to an external hostname | Maps a DNS name; does not create a proxy to Pods |

### ClusterIP

ClusterIP is the default choice for internal communication. Pods can call the Service by DNS name or ClusterIP. This address remains stable for the lifecycle of the Service; backend Pods can change without the client needing to know.

### NodePort

NodePort opens a port on nodes within the cluster's configured range. Clients can send traffic to a node address and NodePort; the Service dataplane forwards traffic to an endpoint. NodePort is often used as a simple entry point or as the foundation for certain load balancer implementations.

NodePort is not synonymous with Pod IP and does not guarantee that nodes are reachable from the Internet. Firewalls, routes, security groups, and infrastructure network configurations still determine whether external clients can reach the nodes.

### LoadBalancer

A LoadBalancer Service requires integration with a cloud provider or a load balancer controller in self-managed environments. The controller or provider may allocate an external IP address or hostname, then forward traffic to nodes or directly to Pods depending on the architecture.

Not every cluster has a LoadBalancer controller. If the environment does not support it, the Service may remain pending an external address. How the load balancer preserves source IP, performs health checks, and forwards traffic depends on the implementation.

### ExternalName

ExternalName maps a Service name to a DNS CNAME pointing to an external hostname. It does not allocate a ClusterIP, create backend Pod EndpointSlices, or proxy connections. Clients must support this DNS behavior and be able to reach the target hostname on their network.

## 6. DNS: Finding a Service Address by Name

In a cluster, CoreDNS typically provides DNS service discovery. Pods are configured to use the internal DNS resolver; when an application queries a Service name, CoreDNS returns the appropriate record.

A Service named **catalog** in namespace **store** typically has these DNS names:

- Within the same namespace: **catalog**
- From another namespace: **catalog.store**
- Full name: **catalog.store.svc.cluster.local**

The default cluster domain is usually cluster.local, though it can be configured differently. Therefore, when using full names in applications or scripts, verify the environment's cluster domain.

For a standard Service with a ClusterIP, DNS returns the Service address. The client then connects to the ClusterIP and the Service dataplane selects an endpoint. DNS does not directly pick a Pod per connection in this case.

### Headless Service

A Service with the clusterIP field set to None is called a headless Service. It does not allocate a virtual ClusterIP and does not use a Service VIP to forward traffic. DNS can return the addresses of the Pod endpoints instead of a single ClusterIP.

Headless Services are often useful for StatefulSets or applications that need to discover individual members. Each Pod can have its own DNS identity based on Pod name and governing Service, depending on configuration and readiness. The client is responsible for choosing endpoints and handling endpoint changes.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database
  namespace: data
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: db
      port: 5432
      targetPort: 5432
~~~

### DNS and the Dataplane Are Two Separate Steps

If an application successfully resolves a Service name to a ClusterIP but the connection still fails, the issue may lie in the Service selector, EndpointSlice, port, NetworkPolicy, or dataplane. Conversely, if the name fails to resolve, inspect the DNS resolver, CoreDNS, and DNS reachability before checking backend Pods.

## 7. Traffic Flow Across Network Layers

### Pod Calling a Pod IP Directly

Suppose Pod A calls Pod B using Pod B's Pod IP:

1. The application in Pod A initiates a connection to B's Pod IP.
2. The packet leaves Pod A's network namespace via the Pod's interface.
3. The CNI dataplane on node A determines the path to Pod B.
4. If Pod B is on another node, the packet traverses the node network via routing or an overlay tunnel.
5. Node B delivers the packet into Pod B's network namespace.

This flow does not require a Service VIP. It is useful for direct communication or network diagnostics, but unsuitable as a stable discovery address if Pods can be replaced.

### Pod Calling a ClusterIP Service

~~~mermaid
sequenceDiagram
    participant A as Client Pod
    participant DNS as CoreDNS
    participant DP as Service dataplane
    participant EP as Endpoint Pod
    A->>DNS: Query catalog.store.svc
    DNS-->>A: Service ClusterIP
    A->>DP: Connect ClusterIP:port
    DP->>EP: Select endpoint and forward to PodIP:targetPort
    EP-->>A: Response via dataplane
~~~

The Service dataplane typically uses forwarding rules or an equivalent mechanism to map the destination address from the ClusterIP to a Pod endpoint. Endpoint selection, load balancing, connection tracking, and SNAT/DNAT details depend on the backend. ClusterIP is usually not an address bound to an interface; the dataplane recognizes and handles it as a virtual IP.

### External Client Calling NodePort or LoadBalancer

With NodePort, clients send traffic to NodeIP:NodePort. With LoadBalancer, clients send traffic to the external address provided by the load balancer. Depending on the implementation, the load balancer may forward to NodePort on nodes or directly to Pod endpoints.

Options such as externalTrafficPolicy can affect endpoint selection and source IP preservation. With externalTrafficPolicy: Local, external traffic is forwarded to endpoints on the node receiving the traffic; if that node has no eligible local endpoints, traffic may not be served. This setting is often considered when client source IP preservation is needed, but it must be paired with appropriate health checks and endpoint distribution.

## 8. Deployment and Service Example

The example below deploys an application listening on port 8080 inside the container and exposes it via a Service on port 80:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: store
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: app
          image: example/catalog:v1
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: store
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Access flow:

1. The Deployment controller maintains three Pods labeled app=catalog.
2. The Service selects Pods carrying that label.
3. The EndpointSlice controller updates the addresses and ports of matching endpoints.
4. A client in namespace store calls catalog:80.
5. DNS resolves the name catalog to the ClusterIP.
6. The Service dataplane forwards the connection to a Pod endpoint on port 8080.

Pod IP addresses may change when Pods are recreated, yet clients continue using the name catalog and port 80. The Service only includes endpoints in the serving set according to their status and relevant policies; the readiness probe tells Kubernetes whether a container is ready to receive traffic.

## 9. CIDRs That Must Be Planned

A cluster typically uses distinct address ranges for:

- **Node network:** host or infrastructure network subnets.
- **Pod CIDR:** IP range allocated to Pods, which may be subdivided per node.
- **Service CIDR:** virtual IP range used to allocate ClusterIPs for Services.

These ranges must be planned to avoid overlapping with each other and with networks the cluster needs to connect to, such as VPC peering, VPNs, on-premises networks, or partner networks. If two networks have overlapping CIDRs, routers may fail to determine the correct path or packets may be sent to the wrong destination.

Pod CIDR and Service CIDR are usually configured at cluster creation time; changing them later can be complex and depends on the distribution. Do not choose address ranges solely from an example without checking the overall network diagram.

Some CNIs use Pod IPs that are directly routable on the infrastructure network; others use overlays and encapsulate traffic. IP allocation, routing, and firewall requirements differ, so review the cluster's networking documentation before designing inter-cluster connectivity or connections to external systems.

## 10. Security Boundaries Across Node, Pod, and Service

The three network layers also create distinct security boundaries:

| Boundary | Commonly applied mechanisms |
|---|---|
| External client to node | Firewalls, security groups, ACLs, load balancers, and perimeter policies |
| Pod to Pod | NetworkPolicy, CNI dataplane, and application-level authentication/encryption |
| Client to Service | Service exposure, ingress/gateway, TLS termination, and access policies |
| Pod to Kubernetes API | ServiceAccount, RBAC, network paths, and API protection policies |
| Pod to external services | Egress NetworkPolicy, NAT gateway, firewalls, and DNS policies |

A Service is not an authentication mechanism. Having a stable ClusterIP does not mean every Pod is allowed to call the service under business policy. Use NetworkPolicy and application-layer authentication when callers need to be restricted.

Similarly, NodePort or LoadBalancer only creates a network entry path. Protecting external services requires designing appropriate TLS, authentication, rate limiting, and source access controls.

## 11. Troubleshooting by Address Layer

When an application cannot connect, identify which address it is using and at which step the failure occurs:

| Symptom | Layer to check first | Diagnostic questions |
|---|---|---|
| Node is NotReady or cannot reach the API server | Node network | Are InternalIP, routes, DNS, firewalls, and connectivity to the API server working? |
| Pod has no IP or is stuck in ContainerCreating | Pod network/CNI | Is the runtime creating the sandbox, can CNI/IPAM allocate an IP, is the node out of addresses? |
| Pod A cannot connect to Pod B via Pod IP | Pod network | Are inter-node routes, CNI dataplane, NetworkPolicy, port, and target application correct? |
| Service name cannot be resolved | DNS | Which DNS resolver is the Pod using, is CoreDNS Ready and receiving queries? |
| Service name resolves to ClusterIP but connection fails | Service dataplane | Are Service port/targetPort, selector, EndpointSlice, policies, and dataplane correct? |
| Service has no endpoints | Service and workload | Does the selector match Pod labels, are Pods Ready and in the right namespace? |
| NodePort is unreachable from outside | Node network and Service exposure | Is NodeIP routable, does the firewall allow NodePort, does the Service have endpoints and allowing policies? |
| LoadBalancer has no external address yet | Controller/infrastructure | Does the cluster have a supporting controller, and are subnets and load balancer quotas valid? |

### Useful Inspection Commands

~~~bash
# View node and Pod addresses
kubectl get nodes -o wide
kubectl get pods -A -o wide

# View Services and EndpointSlices
kubectl get services -A
kubectl get endpointslices -A
kubectl describe service catalog -n store

# View network policies
kubectl get networkpolicies -A

# View DNS and networking components in kube-system
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system

# View Pod and namespace events
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

From a client Pod, you can test DNS and TCP connectivity using appropriate tools present in the image or an approved debug Pod:

~~~bash
# Test DNS if the image includes nslookup
nslookup catalog.store.svc.cluster.local

# Test HTTP connectivity if the image includes curl
curl -v http://catalog.store.svc.cluster.local:80/
~~~

Not every application image includes nslookup, curl, or a shell. You can use a debug image approved in the environment to run checks, while ensuring the debug Pod complies with security policies and NetworkPolicy.

## 12. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Node IP and Pod IP are the same | Node IP belongs to the host; Pod IP belongs to the Pod's network namespace |
| Pod IP is a stable address for applications | Pods can be recreated and receive new IPs; use Service DNS for stable access |
| ClusterIP is the IP of a proxy Pod | ClusterIP is a virtual address of the Service, handled by the dataplane |
| DNS selects a backend Pod for every Service | For standard ClusterIP Services, DNS returns the ClusterIP; the dataplane selects the endpoint |
| Service port must equal containerPort | Service port is the port clients call; targetPort is the backend port |
| containerPort automatically opens a port in the container | The application must actually bind and listen on that port |
| NodePort is a Pod IP | NodePort is a port on nodes used as an entry point for the Service |
| ExternalName forwards TCP to a hostname | ExternalName only creates a DNS CNAME mapping and does not proxy traffic |
| NetworkPolicy is always enforced upon object creation | The CNI or dataplane must support enforcement |
| Pod IPs are always reachable from the Internet | External reachability depends on routes, NAT, firewalls, and configured entry points |

## 13. Self-Check Questions

1. A Pod is recreated and receives a different Pod IP. Which address should clients use to continue calling the application? **The DNS name or ClusterIP of the corresponding Service.**
2. How does a Node IP differ from a Pod IP? **A Node IP belongs to the host's network; a Pod IP belongs to the Pod's network namespace and is allocated by CNI.**
3. What does a Service with port 80 and targetPort 8080 mean? **Clients call the Service on port 80; the dataplane forwards traffic to port 8080 on the endpoint Pods.**
4. CoreDNS returns a ClusterIP successfully, but the client cannot connect. What should be checked? **Service selector, EndpointSlice, targetPort, NetworkPolicy, and the Service dataplane.**
5. How does a headless Service differ from a ClusterIP Service? **A headless Service does not allocate a ClusterIP; DNS can return the Pod endpoint addresses so clients discover them directly.**
6. Does NodePort automatically make nodes reachable from the Internet? **No. Routes, firewalls/security groups, and external network configurations must allow traffic to the nodes and that port.**

The node network provides transport between machines and to infrastructure; the workload network assigns addresses to Pods and connects Pods according to the cluster model; Services provide a stable access point for a dynamic set of endpoints. DNS helps workloads find Services by name, while the dataplane handles forwarding traffic to backends. When troubleshooting, first identify which address is being used, then trace through the node network, Pod network, DNS, Service, and endpoints to locate the exact layer causing the failure.
