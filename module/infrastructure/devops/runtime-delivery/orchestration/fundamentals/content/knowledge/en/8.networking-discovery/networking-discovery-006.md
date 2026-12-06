# Connection Flows Between Workloads on the Same Node and Across Nodes

In the `DEVOPS_ORCHESTRATION_FUNDAMENTALS` module, understanding network flows between workloads helps operators explain how Pods communicate within a cluster, pinpoint where failures arise, and distinguish Kubernetes responsibilities from network plugin responsibilities. Each Pod has its own IP address; containers within the same Pod share a network namespace. When two Pods reside on the same node, packets typically traverse the node's local network data plane. When two Pods reside on different nodes, packets must also traverse the inter-node network, potentially via direct routing or an overlay tunnel.

Kubernetes defines its networking model at the behavioral level: Pods can communicate with other Pods using Pod IP addresses according to cluster network policies; containers in the same Pod share a network namespace; Services provide a stable access point to a group of backends. Specific CNI plugins and data planes determine how interfaces are created, IPs are allocated, routes are configured, encapsulation is handled, and NetworkPolicy is enforced.

## 1. Addresses and Components Involved in Connectivity

Before tracing a packet, distinguish the address layers and objects:

- **Container:** an application process running in an isolated environment. Containers in the same Pod share a network namespace, so they share IP address, interfaces, routing table, and port space.
- **Pod:** the fundamental networking unit of Kubernetes. Each Pod typically has a Pod IP and can communicate directly with other Pods using this address.
- **Node:** a virtual or physical machine running kubelet and the container runtime. A node has an address on the infrastructure network and connects with other nodes.
- **CNI plugin:** configures networking for the Pod sandbox, typically creating interfaces and assigning addresses and routes; the networking solution's plugin/agent may also set up bridges, tunnels, routes, or policies.
- **Service:** a stable address and name representing a group of backend Pods. A Service is not a Pod, and a ClusterIP is typically a virtual IP handled by the data plane.
- **DNS:** resolves Service names or Pod names according to cluster configuration. DNS finds addresses; forwarding packets to those addresses is performed by the data plane.

A Pod typically has an `eth0` interface inside its network namespace. This interface is connected to the host side via a veth pair or an equivalent mechanism implemented by the CNI. The node also has physical or virtual interfaces connected to the infrastructure network. Actual interface names and wiring depend on the CNI; do not assume every cluster uses a Linux bridge or `cni0`.

```mermaid
flowchart TB
    subgraph NODE[Node A]
        subgraph P1[Pod A network namespace]
            A[Container A]
            AETH[eth0 / Pod IP A]
            A --> AETH
        end
        subgraph P2[Pod B network namespace]
            B[Container B]
            BETH[eth0 / Pod IP B]
            B --> BETH
        end
        VA[veth or equivalent endpoint A]
        VB[veth or equivalent endpoint B]
        DP[CNI data plane: bridge, route, or eBPF]
        HOST[Node network stack]
        AETH --- VA
        BETH --- VB
        VA --- DP
        VB --- DP
        DP --- HOST
    end
```

The diagram illustrates the concept that each Pod has its own network namespace wired into the node's data plane. Some CNIs use a Linux bridge; others use direct routing, Open vSwitch, or eBPF. Regardless of implementation details, the goal remains delivering packets from the source Pod to the destination Pod according to addressing and network policies.

## 2. Connectivity Between Two Containers in the Same Pod

Containers in the same Pod share a network namespace. They share the Pod IP and can call each other over `localhost` if the application listens on an appropriate port. Because they share the port space, two processes cannot bind the same IP address and port without special socket configuration.

For example, a Pod has an API container listening on port 8080 and a sidecar proxy listening on port 15000. The sidecar can call the API via `http://127.0.0.1:8080`; there is no need to go through a Service or route between two Pods. This is intra-Pod communication, not a Pod-to-Pod flow.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-with-proxy
spec:
  containers:
    - name: api
      image: ghcr.io/example/api:1.0.0
      ports:
        - name: http
          containerPort: 8080
    - name: proxy
      image: ghcr.io/example/proxy:1.0.0
      ports:
        - name: admin
          containerPort: 15000
```

Two containers can share volumes declared in the Pod in addition to the network namespace. However, they remain separate containers with separate filesystems and container lifecycles. Sharing a network namespace does not mean two containers share the same filesystem or the same process.

## 3. Packet Flow Between Two Pods on the Same Node

Suppose Pod A and Pod B are scheduled on Node A. Pod A sends a TCP packet to B's Pod IP. Conceptually, the flow goes through these steps:

1. The application in Pod A creates a socket and sends data to Pod IP B.
2. The kernel inside Pod A's network namespace looks up the routing table and sends the packet out through interface `eth0`.
3. The packet traverses the host end of the veth pair or equivalent network endpoint.
4. The CNI data plane on Node A looks up the destination address and decides to forward the packet to Pod B's interface.
5. The packet enters Pod B's network namespace via `eth0`; Pod B's kernel delivers the data to the listening socket.

```mermaid
sequenceDiagram
    participant A as Process in Pod A
    participant NA as Network namespace A
    participant DP as Node A data plane
    participant NB as Network namespace B
    participant B as Process in Pod B
    A->>NA: send() to Pod IP B
    NA->>DP: Packet via eth0 and host endpoint
    DP->>DP: Lookup route / bridge / eBPF policy
    DP->>NB: Forward packet to Pod B endpoint
    NB->>B: Deliver data to socket
    B-->>A: Response along reverse path
```

On the same node, packets generally do not need to leave the node via a physical NIC. Depending on the CNI, packets may be bridged at Layer 2, routed at Layer 3, or processed via eBPF. Some solutions apply policies, conntrack, NAT, or service translation within the same data plane. Therefore, when investigating, know which CNI is in use instead of looking for a `cni0` interface by default.

If Pod A calls Pod B by Pod IP and cannot connect, check whether Pod B is Ready and the application is listening on the right port; then check routes, NetworkPolicy, local firewalls, veth/bridge endpoints, or CNI agent status on the node. If TCP connection succeeds yet the application returns an error, the root cause likely lies in the protocol or application rather than routing.

## 4. Packet Flow Between Two Pods on Different Nodes

Suppose Pod A is on Node A and Pod B is on Node B. Pod A still sends to Pod IP B. The packet leaves Pod A's network namespace, passes through Node A's data plane, traverses the infrastructure network between the two nodes, and is delivered by Node B into Pod B's network namespace.

The biggest difference is that between the two nodes there must be a routing mechanism to reach the target node's Pod CIDR. CNIs typically implement one of two common models:

- **Native routing (direct routing):** the infrastructure network knows routes to Pod CIDRs or Pod addresses via configured routes, BGP, or an equivalent mechanism. Packets can retain original Pod source/destination IPs as they traverse the node network.
- **Overlay/encapsulation:** the CNI wraps Pod packets inside outer packets carrying source and destination node addresses. The infrastructure network only needs to deliver outer packets to the destination node; Node B decapsulates and delivers inner packets to Pod B. Common protocols include VXLAN, Geneve, or IP-in-IP, depending on the solution.

```mermaid
flowchart LR
    subgraph NA[Node A]
        PA[Pod A<br/>Pod IP A]
        DPA[CNI data plane A]
        PA --> DPA
    end
    NET[Inter-node network]
    subgraph NB[Node B]
        DPB[CNI data plane B]
        PB[Pod B<br/>Pod IP B]
        DPB --> PB
    end
    DPA -->|Native route or tunnel| NET
    NET --> DPB
```

With an overlay, the inner packet can carry source Pod A and destination Pod B, while the outer packet carries source Node A and destination Node B. Node B receives the outer packet, decrypts or decapsulates it, and routes the inner packet to Pod B. With native routing, the infrastructure network forwards packets to the destination node according to routes to the Pod CIDR without tunneling.

Using an overlay adds header overhead and reduces usable MTU for inner packets. If MTU is not configured appropriately, some connections may succeed for small transfers while hanging or timing out on large transfers. With native routing, ensure routers and the infrastructure network have routes to Pod CIDRs and do not block the Pod address range.

## 5. Role of CNI and IPAM

CNI (Container Network Interface) is the interface and plugin ecosystem for configuring container network connectivity. When kubelet requests Pod sandbox creation, the runtime coordinates with CNI per node configuration to provision Pod networking. The plugin can create interfaces, assign IPs, install routes, and configure required network components.

IPAM (IP Address Management) manages IP address allocation. Each Pod needs a non-conflicting address within the cluster scope or designed network scope. Pod CIDR ranges must be planned so they do not overlap with node ranges, Service CIDR, corporate networks, or external networks that may connect to the cluster.

In many clusters, each node is allocated a slice of the Pod CIDR. CNI/IPAM allocates addresses from that slice to Pods on the node. Some solutions use centralized IPAM or another allocation model. Do not assume every cluster assigns a `/24` subnet per node; slice size and allocation depend on configuration and maximum Pods per node.

If CNI cannot allocate an IP, the Pod may remain stuck in sandbox/network setup failure even though the scheduler assigned a node. Events and kubelet/runtime logs typically indicate `FailedCreatePodSandBox` or plugin errors. In that case, inspect CNI configuration, IPAM, available address space, plugin API permissions, and node agent health.

## 6. Service: Accessing a Group of Pods via a Stable Address

Pod IPs can change when Pods are recreated. If clients hardcode a Pod's IP, connectivity can break after a rollout or self-healing. A Service provides a stable name and address so clients can reach the backend group matching a selector.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  type: ClusterIP
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

The Service above accepts connections on port 80 and forwards them to port 8080 on Pods carrying the `app: catalog-api` label. Kubernetes maintains EndpointSlices to represent backends. EndpointSlices hold endpoint addresses and condition flags such as ready, serving, and terminating.

A `ClusterIP` Service is typically implemented by a data plane such as kube-proxy in iptables/IPVS mode or an equivalent CNI/eBPF solution. ClusterIP is not necessarily an address assigned to a physical interface; it is a virtual IP processed by nodes to select a backend. Backend selection may use conntrack to maintain flow consistency.

When a client calls `catalog-api` via DNS, DNS resolves the Service name to the ClusterIP. Packets to the ClusterIP are then forwarded by the data plane to a Pod endpoint. If the Service has no matching endpoints, the cause usually lies in the selector, Pod labels, readiness, or EndpointSlice state.

## 7. Connection Flow via a Service on the Same Node and Across Nodes

When a client calls a Service instead of a Pod IP, the flow includes an additional backend selection step:

1. The application resolves the Service name via DNS if using a name.
2. The client sends packets to the Service's ClusterIP and port.
3. The data plane on the node handles the virtual IP, looks up synchronized Service/EndpointSlice state, and selects a backend.
4. Packets are forwarded to the backend Pod. The backend may reside on the same node or another node.
5. If the backend is on another node, packets continue across the inter-node network via native routing or overlay.

```mermaid
flowchart TD
    C[Client Pod] --> DNS[DNS resolves Service]
    DNS --> VIP[ClusterIP:ServicePort]
    VIP --> DP[Service data plane on source node]
    DP --> PICK{Where is backend located?}
    PICK -->|Same node| LOCAL[Forward to local backend Pod]
    PICK -->|Different node| ROUTE[Native route or overlay via node network]
    ROUTE --> REMOTE[Backend Pod on target node]
    LOCAL --> APP[Backend application]
    REMOTE --> APP
```

Whether kube-proxy or CNI uses eBPF, packet processing details differ; however, the goal is mapping the Service virtual IP/port to a backend endpoint. `targetPort` specifies the destination container port; it does not require the application to bind on the Service `port`.

## 8. DNS and Workload Discovery

CoreDNS typically provides DNS service discovery in Kubernetes. Clients in the same namespace can call a Service using its short name such as `catalog-api`; clients in other namespaces typically use `catalog-api.<namespace>` or the full name `catalog-api.<namespace>.svc.<cluster-domain>`.

For a standard Service with a ClusterIP, DNS returns the Service's ClusterIP. The data plane then selects a backend Pod. For a headless Service (`clusterIP: None`), DNS can return the addresses of Pod endpoints instead of a ClusterIP; clients or application libraries can select endpoints directly.

Example of a headless Service often used with a StatefulSet when clients need to discover individual Pods:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: database-peers
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: client
      port: 5432
      targetPort: 5432
```

DNS only resolves names to addresses. DNS success does not prove backends are ready or NetworkPolicy permits the connection. If a client resolves a ClusterIP yet connections time out, continue inspecting the Service, EndpointSlices, data plane, and network path to Pods.

## 9. NetworkPolicy Controls Who Can Connect

NetworkPolicy lets you declare ingress and egress policies at the Pod level. Policies select Pods with `podSelector` and specify permitted traffic by namespace, Pod selector, or CIDR. NetworkPolicy takes effect only when the CNI plugin supports policy enforcement; creating a NetworkPolicy resource in a cluster whose plugin lacks support does not automatically block traffic.

Example allowing only Pods labeled `role: frontend` in the namespace to access TCP port 8080 on the backend:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: catalog-api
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
```

In this example, `podSelector` inside `from` selects source Pods in the same `shop` namespace because no `namespaceSelector` is specified. To allow Pods from another namespace, combine `namespaceSelector` with `podSelector`. When a Pod is selected by an ingress policy, incoming traffic is restricted to permitted rules; review all applicable policies because multiple policies add together their allowed permissions.

NetworkPolicy is a Pod connectivity control layer and does not replace node firewalls, cloud security groups, TLS, or application-layer authentication. For inter-node connections, both policies and the underlying network path must allow packets through.

## 10. MTU, Encapsulation, and Failures Affecting Only Large Packets

MTU is the maximum packet size on a link that does not require IP-layer fragmentation. When CNI uses VXLAN, Geneve, or IP-in-IP, encapsulation adds an outer header, reducing the usable payload size that can safely fit inside the physical network's MTU.

If a Pod interface is configured with an MTU too large for the path, small packets may pass while large packets are dropped or fragmented unexpectedly. TCP may manifest as a successful handshake followed by stalls on large file transfers; some applications see intermittent timeouts between nodes.

When suspecting MTU issues:

- Compare MTU values on Pod interfaces, node interfaces, and tunnel interfaces.
- Determine whether CNI uses encapsulation or native routing.
- Use `ping` with appropriate payload sizes and the don't-fragment flag if permitted by the environment.
- Check whether firewalls block ICMP messages needed for Path MTU Discovery.
- Compare packet captures on source and destination nodes to locate where packets are dropped.

Do not arbitrarily increase MTU on Pod interfaces. MTU must remain compatible with the entire path and tunnel overhead.

## 11. Layer-by-Layer Connectivity Troubleshooting

When Pod A cannot connect to Pod B, isolate whether the error is in DNS, Service, Pod network, node network, or the application. The commands below are a starting point; some commands inside network namespaces or packet captures require node administration privileges.

```bash
# Identify which node and IP each Pod has
kubectl get pods -o wide -A

# Check labels and status of the target Pod
kubectl describe pod <pod-b> -n <namespace>

# Check Service and selector
kubectl get service <service-name> -n <namespace> -o yaml

# Check EndpointSlices of the Service
kubectl get endpointslice -n <namespace> \
  -l kubernetes.io/service-name=<service-name> -o yaml

# Test DNS from a Pod with appropriate tools
kubectl exec -n <namespace> <client-pod> -- \
  nslookup <service-name>.<namespace>.svc

# Test TCP connectivity to a Service or Pod IP
kubectl exec -n <namespace> <client-pod> -- \
  nc -vz <service-name> <port>

# Check node status and events
kubectl get nodes -o wide
kubectl get events -A --sort-by=.lastTimestamp
```

If the application image lacks `nslookup`, `curl`, or `nc`, you can use an approved debug Pod in the namespace to inspect. Avoid arbitrarily installing tools into production containers solely for diagnostics.

| Symptom | Layer to check first | Possible causes |
|---|---|---|
| Cannot resolve Service name | DNS/CoreDNS and Pod resolver configuration | Unhealthy CoreDNS, wrong name/namespace, DNS policy, or NetworkPolicy blocking DNS. |
| DNS returns ClusterIP but connection fails | Service and EndpointSlice | Selector mismatch, no Ready endpoints, wrong `port`/`targetPort`. |
| Pods on same node communicate, cross-node fails | CNI and inter-node network | Missing Pod CIDR routes, tunnel/encapsulation failure, firewall or security group blocking. |
| Only one node cannot communicate | Node and CNI agent | Agent error, incorrect route/interface, conntrack full, or inconsistent node firewall. |
| TCP connection succeeds but application fails | Container and application protocol | Wrong protocol, TLS, authentication, port listener, or dependency issue. |
| Small packets pass, large packets time out | MTU and Path MTU Discovery | Improper tunnel MTU, blocked ICMP, or dropped packets. |
| Connection refused immediately | Application or port mapping | No listening process, wrong targetPort, or application bound only to localhost. |

## 12. Using Packet Capture to Trace Packets

When you need to determine where packets disappear, capture inside the Pod network namespace, host-side veth, node interface, or tunnel interface. On Linux, `tcpdump` is commonly used to inspect SYN, SYN-ACK, RST, retransmissions, and ICMP.

Illustrative commands on a node:

```bash
# Observe traffic to the target Pod IP on the node
sudo tcpdump -ni any host <pod-b-ip>

# Observe traffic on the node's physical network interface
sudo tcpdump -ni <node-interface> host <node-b-ip>

# Filter TCP connections to the application port
sudo tcpdump -ni any 'host <pod-b-ip> and tcp port 8080'
```

Interface names and where packets appear depend on CNI, offloading, bridges, tunnels, and eBPF. Some packets may be processed inside the kernel and not appear as expected on the interface being captured. Capture on both source and destination nodes to determine whether packets left the source, reached the destination, and whether responses returned.

When inspecting TCP connections, distinguish:

- No SYN leaving the source Pod: check the application, routes inside the Pod, and egress policies.
- SYN seen on source node but missing on destination node: check routes, tunnels, firewalls, and infrastructure networking.
- SYN reaches destination node but not the Pod: check CNI data plane, ingress policies, and Pod endpoint.
- SYN reaches Pod but receives RST: typically no listener on that address/port or the application actively rejects it.
- Handshake completes yet data does not transfer reliably: check MTU, retransmissions, conntrack, and the application.

## 13. Common Misconfigurations

**Service selector does not match Pod labels.** The Service exists and DNS still returns a ClusterIP, yet EndpointSlice has no backends. Compare `spec.selector` with the Pod's `metadata.labels`.

**Application binds only to `127.0.0.1`.** The process only accepts loopback connections inside the Pod; traffic from a Service or another Pod to the Pod IP cannot reach the listener. For services that must accept connections via Pod IP, applications usually must bind `0.0.0.0` or an appropriate interface address.

**Confusing `port` with `targetPort`.** Clients call the Service port, while the Service forwards to the Pod's targetPort. If targetPort is wrong or the application listens on another port, connections can be refused or time out.

**Pod is not Ready.** A Pod may already have an IP yet not be included in normal serving endpoints because its readiness probe has not succeeded. Check container state and probes.

**NetworkPolicy blocks traffic.** An ingress or egress policy can restrict flows even when routing and Services are correct. Inspect all applicable policies and verify that the CNI enforces NetworkPolicy.

**Pod CIDR overlaps external networks.** Overlapping addresses make routing ambiguous or send packets down the wrong path. Design Pod CIDR, Service CIDR, and corporate network ranges without overlap.

**Inconsistent MTU.** Especially when an overlay adds headers, an overly large configured MTU can cause large packets to be dropped on inter-node paths.

## 14. Practical Scenario: API and Worker Across Two Nodes

Suppose `frontend` on Node A calls `catalog-api` via ClusterIP. DNS resolves `catalog-api` to the ClusterIP. The Service data plane on Node A picks an API Pod endpoint from EndpointSlice. If the API Pod resides on Node B, CNI forwards packets across the inter-node network via native routing or overlay. Node B receives packets and delivers them into the API Pod's network namespace. The API replies along the reverse path, potentially tracked via conntrack to preserve Service mapping for the connection flow.

After a rollout, the old API Pod is deleted and the new Pod gets a different address. EndpointSlice is updated as endpoint status changes; the Service IP and DNS name remain stable. Clients continue calling the Service without needing to know which node hosts the new Pod. If the new endpoint is not Ready yet, the Service should not send regular traffic to that endpoint.

If frontend can call the API when both are on Node A yet fails after the API moves to Node B, compare the same-node and cross-node paths. Check routes to Node B's Pod CIDR, tunnels or BGP, inter-node firewalls, MTU, and CNI agent status on both nodes. This comparison isolates the issue to inter-node networking instead of unnecessarily modifying Services or applications.

## 15. Key Concepts to Master

- Containers in the same Pod share a network namespace, Pod IP, and port space; they can communicate via `localhost`.
- Each Pod has its own IP address; CNI/IPAM configures interfaces, addresses, and routes for the Pod.
- Two Pods on the same node exchange traffic via a local data plane such as bridging, routing, or eBPF; details depend on the CNI.
- Two Pods on different nodes require routes to Pod CIDRs over the infrastructure network, using native routing or overlay encapsulation.
- Overlays add headers and can reduce usable MTU; mismatched MTU commonly causes failures with large packets.
- Services provide a stable address; EndpointSlices represent backends; DNS resolves Service names to addresses for clients to connect.
- NetworkPolicy controls ingress/egress at the Pod level when the CNI supports enforcement; it does not replace firewalls or TLS.
- When diagnosing, check in order: DNS, Service/EndpointSlice, Pod listener, policies, CNI, inter-node routes, MTU, and the application.

By tracing the path from the source Pod's socket to the destination Pod's socket, operators can distinguish name resolution failures, backend selection issues, local networking, inter-node networking, and application bugs. This provides the basis for operating reliable service discovery and workload connectivity on a cluster.
