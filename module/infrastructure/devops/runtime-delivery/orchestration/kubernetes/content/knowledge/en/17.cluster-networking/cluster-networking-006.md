# Overlays, Direct Routing, and Overview of Network Implementations

## 1. The Problem: How Do Two Pods on Different Nodes Communicate?

A Deployment has two replicas of the `orders-api` application. The first Pod is placed on `worker-a` and the second on `worker-b`. Both have their own IP addresses, such as `10.244.1.10` and `10.244.2.12`. Under the standard Kubernetes network model, they can communicate via Pod IP when cluster networking works properly, even though the two underlying nodes only know infrastructure network addresses such as `192.0.2.11` and `192.0.2.12`.

The question lies in the **packet path between the two nodes**:

- How does `worker-a` know Pod `10.244.2.12` lives on `worker-b`?
- Are Pod-to-Pod packets wrapped in VXLAN/Geneve/IP-in-IP?
- Without a tunnel, how does the physical or cloud network know the route to Pod CIDRs?
- Why can a Service be reachable while direct Pod IP connections fail, or vice versa?
- Why does a small HTTP request succeed while large data transfers time out due to MTU?
- Where do NetworkPolicy, DNS, `kube-proxy`, and eBPF sit in this picture?

This lesson belongs to the **Cluster Networking** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It provides foundational knowledge for deploying, updating, monitoring, and troubleshooting Kubernetes workloads safely, connecting concepts of Pods, Deployments, Services, networking, storage, scheduling, and RBAC around desired state.

After this lesson, you can:

1. Explain the core requirements of the Kubernetes Pod network model and the responsibilities of CNI/container runtimes.
2. Distinguish **same-node** and **cross-node** packet paths.
3. Compare overlays using encapsulation (VXLAN, Geneve, IP-in-IP) with direct routing via underlay, static routes, BGP, or cloud VPCs.
4. Understand variations such as Linux bridges, host routing, eBPF, cloud-native CNI, secondary networks, and SR-IOV without confusing them as a single protocol.
5. Analyze Pod CIDR, node reachability, IPAM, NAT/SNAT, MTU, and NetworkPolicy effects.
6. Separate Pod networking from Service load balancing, DNS, and Ingress/Gateway.
7. Run a small lab checking DNS, Services, Pod IPs, and cross-node connectivity if the cluster has multiple nodes.
8. Use Pod/Node/Service/EndpointSlice/Events and evidence from platform teams to isolate failures by layer.

> **Safety:** This lab does not install or swap CNIs, modify route tables, open firewall ports, edit node addresses, or delete `kube-system`. Those actions can disrupt the entire cluster and should only be performed by platform teams with a rollback plan. Resource-creation commands below run only inside a test namespace and verified context.

## 2. The Kubernetes Network Model and the Role of CNI

### 2.1. Core Networking Expectations

The Kubernetes Pod networking model sets common connectivity expectations:

- **Every Pod has its own network address** on the cluster's Pod network, except special cases like `hostNetwork`.
- Containers inside the **same Pod** share a network namespace and IP/port space, and can call each other using `localhost`.
- In standard cluster network configurations, **Pods communicate via Pod IPs** across nodes without applications manually managing source/destination translation to know physical hosts.
- Nodes and Pods require appropriate transport paths for workload management; exact flows and policies depend on CNI, node firewalls, and cluster design.
- **Services** provide stable logical addresses and distribute traffic to endpoints; this is a **separate** mechanism from making Pod IPs routable.

This design allows applications to run on any suitable node without hard-coding host addresses. Pod addresses normally change when a Pod is replaced by a new object; applications should use Services/DNS for endpoints needing stability.

**Do not infer from the model that every Pod can always reach every Pod.** NetworkPolicy, CNI policies, service meshes, firewalls, or other network segmentation controls can restrict traffic.

### 2.2. What Work Does CNI Perform?

**Container Network Interface (CNI)** is the specification and plugin ecosystem enabling runtimes to set up container/sandbox network connectivity. On Linux Kubernetes, the runtime/kubelet coordinates network config and plugins to prepare the network namespace, interfaces, IP addresses, and required paths for Pods.

Depending on the solution, plugins/agents may:

1. Create or attach one end of a **veth pair** inside the Pod network namespace and the other end into a host bridge or other datapath.
2. Allocate Pod IPs through **IPAM**, avoiding duplicate allocations within managed scope.
3. Configure routes/neighbors or tunnel metadata between nodes.
4. Apply datapath forwarding, policies, NAT, or load-balancing integration per product capabilities.
5. Clean up network state when a Pod sandbox is deleted, including handling retries/errors.

**CNI is not synonymous with "overlay."** There are overlay CNIs, direct-routing CNIs, cloud VPC-integrated CNIs, eBPF-based CNIs, and multi-mode hybrids. Plugin configuration determines the actual path.

### 2.3. Layers to Separate

| Layer | Question Solved | Examples |
| --- | --- | --- |
| **Pod interface and IPAM** | Which IP, interface, and range does the Pod get? | veth, per-node or subnet/VPC IPAM |
| **Pod-to-Pod forwarding** | How do packets get from a Pod on node A to a Pod on node B? | VXLAN/Geneve, IP-in-IP, static routes, BGP, VPC routes |
| **Service datapath** | Which endpoint gets packets sent to a ClusterIP? | iptables, IPVS in legacy/applicable setups, eBPF service LB |
| **Service naming** | What does `orders.default.svc.cluster.local` resolve to? | CoreDNS, DNS service discovery |
| **Network authorization** | Which flows are allowed through? | CNI-supported NetworkPolicy, policy at other layers |
| **Ingress/egress** | How does traffic enter/leave the cluster? | Gateway/Ingress, LoadBalancer, NodePort, routing/NAT |
| **Underlay** | Do nodes/infrastructure devices have paths to each other? | Ethernet/IP, cloud VPC/VNet, physical network BGP |

A failure in one layer does not prove another layer is broken. For instance, DNS can resolve a Service correctly while Pod IPs cannot reach each other; or Pod IPs can reach each other while NetworkPolicy blocks the specific application port.

## 3. Packet Path Between Two Pods on the Same Node

Suppose Pod A has IP `10.244.1.10` and Pod B has IP `10.244.1.11` on the same node `worker-a`. A traditional Linux implementation may connect each Pod to the node via a **veth pair**, then forward intra-node via a Linux bridge or host routing.

```mermaid
flowchart LR
    subgraph Node["worker-a: single node"]
      A["Pod A, eth0: 10.244.1.10"] --> VA["Pod A host-side veth"]
      VA --> DP["Bridge / route / eBPF datapath"]
      DP --> VB["Pod B host-side veth"]
      VB --> B["Pod B, eth0: 10.244.1.11"]
    end
```

A typical path:

1. Application A sends TCP/UDP to Pod B's IP.
2. Packets exit through Pod A's network namespace and interface.
3. The node receives packets via the veth and determines how to forward to B.
4. Packets arrive at Pod B's interface and the listening application socket.
5. Along or before the path, policy/filtering and dataplane functions may process traffic.

For Pods on the **same node**, an inter-node tunnel is typically unnecessary since both endpoints reside on that host. Still, do not assert every CNI uses a Linux bridge or hits the exact same netfilter hooks; routing/eBPF/virtual switch implementations can differ.

### 3.1. Containers in the Same Pod Are a Different Case

If Pod A has two containers `api` and `sidecar`, they **share the Pod IP and network namespace**. Container `api` calls `localhost:15000` to talk to `sidecar` when `sidecar` listens on that port. Two containers in different Pods do not share `localhost`, even when scheduled onto the same node.

This is why splitting an app and sidecar from one Pod into two separate Pods changes connectivity: you must use Pod IP, Service, or an appropriate discovery mechanism.

### 3.2. Potential Intra-Node Failure Points

- Pod interface/veth creation failed or CNI plugin returned a setup error.
- Routes or neighbor entries are incorrect.
- NetworkPolicy blocks ingress/egress between the two Pods.
- Application binds only `127.0.0.1` instead of an accessible address.
- Application is not listening on the port or the Pod is not actually running.
- Some environments use non-bridge datapaths or multiple interfaces; inspect real config.

If Pods on the same node cannot reach each other, do not start with cross-node BGP/tunnels; inspect Pod specs, applications, policies, and node-local datapath first.

## 4. Cross-Node Pod Path: The Underlay Question

Suppose:

| Component | Illustrative Address |
| --- | --- |
| `worker-a` node IP | `192.0.2.11` |
| `worker-b` node IP | `192.0.2.12` |
| Pod A on `worker-a` | `10.244.1.10` |
| Pod B on `worker-b` | `10.244.2.12` |

**These addresses are documentation examples only** and do not represent your current cluster.

When A sends to `10.244.2.12`, node A needs to know how to reach Pod B. There are two broad approaches:

1. **Overlay/encapsulation:** Wrap the Pod packet inside an outer packet carrying node addresses and send it across the already-reachable node-to-node network. The destination node decapsulates and delivers the packet into Pod B.
2. **Direct routing:** Typically, infrastructure networking or nodes know routes to Pod CIDRs; Pod IP packets are forwarded along appropriate routes **without wrapping inside such an overlay tunnel**.

These two categories do not exhaust every variant. CNIs can pick different modes for same-subnet vs. cross-subnet, use eBPF for forwarding/policy, or integrate with VPC-native addressing.

### 4.1. What Is the Underlay?

The **underlay** is the actual network transporting packets between nodes: Ethernet, node IPs, routes, switches/routers, cloud VPCs/subnets, firewalls, and physical/virtual links.

For an overlay to work, the underlay still needs **reachability between node endpoints** on the encapsulation protocol/ports. Direct routing requires the underlay or node routing **to know how to reach Pod IPs/Pod CIDRs**. Neither option eliminates underlay faults such as unreachable nodes, blocked subnets, wrong MTUs, or misconfigured firewalls.

## 5. Overlay Networking: Building a Logical Pod Network Above Node Networking

### 5.1. Encapsulation Principle

With an overlay, an "inner" packet carrying Pod addresses gets wrapped with an "outer" header carrying node addresses:

```text
Application sends:
  inner IP src = 10.244.1.10 (Pod A)
  inner IP dst = 10.244.2.12 (Pod B)

Node worker-a encapsulates:
  outer IP src = 192.0.2.11 (node A)
  outer IP dst = 192.0.2.12 (node B)
  [tunnel header]
  [inner packet: Pod A -> Pod B]

Underlay network:
  only needs to route outer node IPs

Node worker-b decapsulates:
  extracts inner packet and forwards to Pod B
```

```mermaid
flowchart LR
    PA["Pod A 10.244.1.10"] --> NA["Node A: encapsulate"]
    NA --> U["Underlay IP: node A -> node B"]
    U --> NB["Node B: decapsulate"]
    NB --> PB["Pod B 10.244.2.12"]
```

To the application, it still sends to the destination Pod IP. To underlay routers, the flow may look strictly like traffic between two nodes, since Pod IP headers sit inside the encapsulated payload.

### 5.2. VXLAN, Geneve, and IP-in-IP

| Technology | Characteristics | Things to Note |
| --- | --- | --- |
| **VXLAN** | Encapsulates Layer 2 frames inside UDP/IP, creating an L2 overlay over L3 underlay | Introduces overhead, MTU impact, and UDP ports; CNIs may use VXLAN for Pod networks |
| **Geneve** | Flexible encapsulation format often carrying extensible virtual networking metadata | Overhead depends on options and virtual switch/datapath implementation |
| **IP-in-IP** | Wraps an IP packet inside another IP packet; not Ethernet-over-UDP like VXLAN | Has IP overhead, and firewall/NAT/underlay policies differ from UDP tunnels |
| **WireGuard or encrypted tunnels** | Encapsulates and can encrypt inter-node traffic per solution | Not synonymous with VXLAN; introduces key lifecycle, CPU, and MTU considerations |
| **Virtual-switch-based overlays** | E.g., certain OVN/Open vSwitch deployments | Tunnel/routing/policy control follows platform configuration |

Common reference ports: VXLAN uses UDP `4789`, Geneve uses UDP `6081`; BGP uses TCP `179` in some direct-routing setups. **This is not a mandatory port list to open for every CNI.** Products may change ports, skip BGP, use different encapsulation, or use managed networking. Always read official cluster config before changing firewalls.

### 5.3. Why Are Overlays Attractive?

- Minimal requirement for infrastructure routers to know every Pod CIDR.
- Allows provisioning logical Pod IP ranges more independently from node addresses.
- Often fits when Kubernetes teams cannot configure underlay routers directly or environments span many subnets where advertising Pod routes is hard.
- Can support Pod mobility across nodes as long as overlay agents/configs update endpoint mappings.
- Sometimes simplifies deploying clusters across diverse infrastructures with bundled network policy and IPAM.

However, overlays **are not free**:

- Encapsulation increases packet size and lowers effective MTU.
- CPU, throughput, offloads, and tunnel-handling capability vary across nodes/kernels/NICs.
- Harder to observe Pod IPs directly from external network gear since outer packets may show only node IPs.
- Tunnel endpoint mappings, encapsulation, key rotation (if encrypted), and CNI agents become operational components.
- Some offload/fragmentation behaviors can grow more complex when combining network policy, encryption, and service dataplanes.

**Do not conclude overlays are always slow.** Performance depends on kernel, NICs, offloads, node count, packet sizes, route scale, workloads, and dataplane. Benchmark in a representative environment.

### 5.4. Overlays Can Still Be Blocked by Firewalls

If node A and node B can ping each other, yet a firewall blocks the UDP tunnel used by CNI, cross-node Pods still cannot communicate. Meanwhile, same-node Pods work fine. This is a key symptom for isolating **cross-node** issues.

Check node reachability, inter-node firewall paths, encapsulation mode, and **actually configured** ports/protocols. Do not blindly open all UDP or disable firewalls in production just to "test."

## 6. Direct Routing: Making Pod CIDRs Routable Addresses

### 6.1. Principle

In a direct-routing design, nodes or infrastructure know routes to Pod CIDRs. Example:

```text
Pod A: 10.244.1.10 on worker-a
Pod B: 10.244.2.12 on worker-b

Logical path:
  Pod A -> worker-a network stack
  worker-a looks up route: 10.244.2.0/24 via worker-b
  underlay/next-hop forwards IP packet to node B
  worker-b forwards packet to Pod B

No mandatory VXLAN/Geneve tunnel wrapping the inner packet.
```

```mermaid
flowchart LR
    PA["Pod A: 10.244.1.10"] --> NA["Node A: route to Pod CIDR B"]
    NA --> R["Underlay/router knows path to Pod CIDR"]
    R --> NB["Node B: route to Pod B"]
    NB --> PB["Pod B: 10.244.2.12"]
```

Packets may still traverse multiple physical/virtual routers; "direct" does not mean two Pods share a physical cable or travel one hop. It describes **avoiding an extra overlay encapsulation layer for that Pod-to-Pod path**.

### 6.2. How Routes Are Distributed

| Method | Idea | Operational Risks |
| --- | --- | --- |
| Static routes on nodes/routers | Declare Pod CIDR → next hop via managed procedures | Hard to update when nodes/Pod CIDRs change, poor scalability |
| BGP between nodes and routers or route reflectors | Advertise Pod CIDR prefixes and update topology dynamically | Needs BGP config permissions, route policies, ASNs, peer health, route limits |
| Cloud VPC/VNet routing | Use cloud-supported route/subnet/IP integration | Route table/IP limits, subnet sizing, cloud permissions, and cost |
| Pod IPs allocated directly from infrastructure subnets | Every Pod is a network-recognized underlay/VPC address | Needs sufficient IPs, ENI/secondary IP mechanisms, quotas, security groups/routes |

A CNI can run hybrid modes: direct routing when nodes share L2, tunneling across subnets; or using BGP only to advertise service routes while Pod datapaths differ. Thus, **seeing BGP running is not enough to prove all Pod packets travel directly**.

### 6.3. Advantages

- Avoids an encapsulation layer on directly routed Pod-to-Pod paths, reducing overhead/MTU penalties.
- Underlay can see Pod IPs/prefixes directly, aiding certain observability tools and infrastructure ACLs.
- Fits datacenters/clouds with controlled routing and workloads needing measured performance tuning.
- Avoids maintaining tunnels between every pair of nodes in applicable designs.

### 6.4. Costs and Prerequisites

- The underlay must know/permit Pod CIDRs, including route advertisements, updates during node changes, and route policies.
- Routers/clouds may limit route counts, prefixes, IP addresses, or throughput.
- Must avoid Pod CIDRs overlapping existing networks, VPNs, site-to-site links, other regions, and other clusters if cross-network routing is required.
- With BGP, route reflectors/peers, convergence, and control-plane protection become part of operations.
- NetworkPolicy, inter-node firewalls, and cloud security groups can still block traffic even when routes are valid.
- If a node leaves the cluster, stale routes must be withdrawn or updated cleanly to prevent blackholing.

**Distinguish "routes exist" from "service succeeds."** Routes prove only routing reachability; Pods must still run, listen on ports, and be permitted by policy.

## 7. Variants and Pod Network Implementations

### 7.1. Bridges, Veths, and Host Routing

A simple CNI may use a Linux bridge to connect Pods on one node, while another mechanism routes across nodes. **An intra-node bridge does not solve cross-node Pods on its own** without routes/tunnels/underlay.

Some CNIs forward via host routing or eBPF instead of traditional bridges. The outcome still satisfies the Pod IP model without traversing the exact same kernel datapath.

### 7.2. eBPF Is a Datapath Technique, Not One Routing Method

**eBPF** runs verified programs at kernel hooks to handle forwarding, policy, load balancing, and traffic observability, depending on CNI and configuration. An eBPF solution can:

- Use direct routing when the underlay supports it.
- Use tunnels/overlays when Pod IPs are not routed by the underlay.
- Replace or augment Service load balancing typically handled by `kube-proxy`.
- Enforce network policies or provide flow observability.

Do not frame "eBPF vs. overlay" as two mutually exclusive opposites. **eBPF is how packets are processed; overlay/direct routing is how packets travel between nodes.** The two design axes can combine.

### 7.3. Cloud-Native Pod IPs

Some managed Kubernetes CNIs assign Pod IPs from cloud subnets/VPCs using network interfaces/secondary IPs or provider network constructs. Here, cloud routing and security controls integrate more tightly with Pod IPs.

Benefits include reducing overlay needs and leveraging cloud networking features. Tradeoffs:

- Pod density is bounded by IP/subnet/ENI/quota limits.
- Cloud IAM/networking permissions can affect Pod IP allocation.
- Multi-node-pool / multi-AZ setups require careful IP capacity planning.
- Cloud security groups, route tables, and MTUs must be understood alongside NetworkPolicies.

Do not assume every cloud-native CNI avoids encapsulation in every mode.

### 7.4. Multus and Multiple Interfaces

A Pod can have **secondary network interfaces** via multi-network solutions (such as Multus plus a secondary CNI) if supported by the cluster. Additional networks may use macvlan, ipvlan, bridges, SR-IOV, or other mechanisms.

This serves NFV, high-speed packet processing, dedicated storage networks, or specialized traffic isolation. However, **primary network Service IPs and NetworkPolicies** do not automatically apply intact to every secondary interface. Inspect each plugin's semantics, routes, and policies.

### 7.5. Overview of Implementation Ecosystems

| Tool / Approach | Conceptual Notes |
| --- | --- |
| **Flannel** | Focuses on basic Pod networking; backends like VXLAN or host-gw impose different underlay requirements |
| **Calico** | Supports multiple datapath/routing/policy modes, including routed/BGP or encapsulation configs depending on environment |
| **Cilium** | Relies on eBPF for many datapath/policy features; can use overlays or native routing by design |
| **Antrea / OVN-Kubernetes** | Provides virtual network datapaths and policies via virtual switch/tunnel/routing mechanisms |
| **Managed cloud CNIs** | Ties Pod networking to VPC/VNet or provider IP allocation methods |
| **Multus + secondary CNI** | Used when a Pod requires multiple networks/interfaces beyond the default Pod network |

This table only suggests **ecosystems to study**. Never infer active modes, default ports, security features, or performance from a CNI name alone. Capabilities vary by version, OS, kernel, addons, and configuration.

## 8. IPAM, Pod CIDR, and Address Scalability

### 8.1. How Are Pod IPs Allocated?

Depending on the CNI, each node may receive its own Pod CIDR block, or Pods draw from shared subnets/cloud IP pools. Hypothetical example:

```text
Cluster Pod CIDR: 10.244.0.0/16

worker-a: 10.244.1.0/24
  pod-a1: 10.244.1.10
  pod-a2: 10.244.1.11

worker-b: 10.244.2.0/24
  pod-b1: 10.244.2.12
```

This is **one IPAM model**, not a universal rule that every cluster gives each node a `/24`. Some CNIs do not use `spec.podCIDR` the way you might expect.

IPAM must prevent assigning duplicate IPs to active Pods within network scope, update allocations when Pods are deleted/recreated, and handle nodes joining or leaving the cluster.

### 8.2. CIDR Collisions Can Cause Complex Failures

During design, verify:

- Do Pod CIDR and Service CIDR overlap?
- Does Pod CIDR overlap node networks, on-prem networks, VPNs, VPCs, peering, or other clusters?
- With hybrid/multi-cluster routing, must Pod CIDRs be **globally unique** across interconnected networks?
- Are cloud subnet/IP quotas sufficient for maximum Pods and nodes?
- IPv4 space is finite; do dual-stack/IPv6 designs alter routing, firewalls, and DNS?

**Do not change the Pod CIDR on a running cluster** by editing a random field. Changing CIDRs affects IPAM, CNI state, routes, firewalls, Services, network policies, and running workloads; a dedicated migration is required.

### 8.3. Node, Pod, and Service Addresses Are Three Distinct Entities

| Address | Bound To | Stability |
| --- | --- | --- |
| **Node IP** | Node underlay interface/address | Can change if node is replaced/re-IP'd |
| **Pod IP** | Pod sandbox/network for Pod lifetime | Can change when Pod object is replaced |
| **ClusterIP** | Kubernetes Service | Persists over Service lifetime unless recreated/changed per mechanism |
| **ExternalIP / LoadBalancer IP** | Exposes Service outside cluster | Provided by infrastructure/controllers, distinct from Pod IP |

Do not configure external systems to call Pod IPs directly if endpoints must survive rollouts. Services or appropriate gateways mask Pod IP churn.

## 9. MTU: Why Small HTTP Works While Large Requests Hang

### 9.1. Encapsulation Has Overhead

**MTU** is the maximum packet size on a link before fragmentation or size-reduction signaling is needed. If the underlay MTU is 1500 bytes and an overlay adds tunnel headers, the **effective Pod MTU must be lower than 1500** in many configurations.

Illustrative example with VXLAN over IPv4/Ethernet, where overhead is often around **50 bytes**:

```text
Underlay MTU: ~1500 bytes
Example tunnel overhead: ~50 bytes
Usable Pod MTU: ~1450 bytes
```

Actual numbers depend on IPv4/IPv6, VLANs, Geneve options, encryption, cloud networks, and NIC/CNI settings. **Do not blindly set MTU=1450 across every cluster from this formula.** Rely on CNI documentation and measurements along the real path.

### 9.2. Path MTU and the "Only Large Packets Break" Symptom

If devices block ICMP required for Path MTU Discovery or MTU settings disagree across Pods, nodes, tunnels, and underlay:

- Ping or tiny HTTP requests succeed.
- TCP handshakes complete, yet large uploads/downloads hang.
- Large transfers crawl due to retransmissions or fragmentation.
- Failures occur only cross-node, while same-node traffic runs fine.

For observability, correlate flow logs, TCP retransmits, packet sizes, interface MTUs, and tunnel counters. Run measurement tools in the **right namespace/node** with least privilege. Never disable ICMP or change node-wide MTUs without approval.

### 9.3. Neither Overlay nor Direct Routing Has an Absolute Performance Verdict

Direct routing avoids an encapsulation layer, yet still incurs:

- Route lookups, policies, NAT, encryption, or firewalls.
- Cloud routing hops, virtual NICs, and infrastructure quotas.
- CPU/kernel load from eBPF/iptables/conntrack or other components.
- Network quality across availability zones/regions.

Overlays can leverage NIC offloads, CNI optimizations, and short paths. Measure **throughput, latency, packet loss, CPU cost, p99 latency, and debuggability** under production-like conditions before deciding.

## 10. Service, DNS, and NetworkPolicy Do Not Replace Pod Routing

### 10.1. Direct Pod IP vs. Service ClusterIP

Suppose there are two web Pods:

```text
web-a Pod IP: 10.244.1.10:80
web-b Pod IP: 10.244.2.12:80

Service ClusterIP: 10.96.10.20:8080
Endpoints: 10.244.1.10:80, 10.244.2.12:80
```

A client calling `http://web.default.svc.cluster.local:8080` will:

1. Resolve the Service name to its ClusterIP via in-cluster DNS.
2. Traverse the Service load-balancing datapath to pick an eligible endpoint.
3. Reach the **real Pod IP** of the chosen endpoint over the Pod network.
4. Receive responses along the datapath-managed connection state.

```mermaid
flowchart LR
    C["Client Pod"] --> DNS["CoreDNS: web -> ClusterIP"]
    C --> VIP["ClusterIP:8080"]
    VIP --> LB["Service dataplane: iptables/IPVS/eBPF..."]
    LB --> A["Endpoint Pod A:80"]
    LB --> B["Endpoint Pod B:80"]
```

This is a conceptual diagram; DNS resolution and packet forwarding are separate operations—application packets do not pass through CoreDNS.

**Conclusion:** Service load balancing relies on the underlying Pod network to deliver packets to endpoints. A Service with a valid ClusterIP yet no Ready endpoints, or broken Pod-to-Pod routing, cannot succeed.

### 10.2. Separating Layers During Debugging

| Scenario | What to Check First |
| --- | --- |
| Both Pod IP and Service IP unreachable | Is Pod listening, policies, Pod routing, node/datapath |
| Pod IP works, Service IP fails | Service selector/ports, EndpointSlice, Service datapath |
| Service IP works, DNS name fails | CoreDNS, `kube-dns` Service, `resolv.conf`, DNS policy |
| Same-node Pods connect fine, cross-node fails | Underlay/tunnels/direct routes, MTU, cross-node policy |
| Only one node cannot pull images | Node registry/egress, node DNS/TLS; not necessarily Pod overlay |
| Pod-to-Pod works, Internet fails | Egress routing, SNAT/masquerade, firewalls, gateways |
| DNS works, TCP rejected | App port, NetworkPolicy, firewall, endpoint health |
| Only large payloads fail | MTU/PMTU, drops, TCP retransmissions, packet fragmentation |

### 10.3. NetworkPolicy Is an Independent Control

Kubernetes NetworkPolicy describes permitted ingress/egress by Pod/namespace/IPBlock/port within the NetworkPolicy model. Enforcement depends on a network plugin **capable of enforcing NetworkPolicy**.

- A namespace **does not isolate** traffic simply because Pods sit in different namespaces.
- Without a policy selecting a Pod, Kubernetes NetworkPolicy does not isolate it by default; however, the cluster may enforce CNI or infrastructure-level policies.
- Once selected in ingress/egress, matching allow rules are required; end-to-end flows may require both source egress and destination ingress allowances.
- Some CNIs add extended policies (L7, DNS, FQDN...) beyond standard Kubernetes NetworkPolicy; consult product documentation.

**Do not "disable all NetworkPolicies" to prove CNI works** in production. Inspect policies, Pod labels, and ports; request testing in a lab namespace or use policy observability tools.

### 10.4. Egress and SNAT

When Pods send to the Internet or networks outside the Pod CIDR, CNIs/clusters may **SNAT/masquerade** to a node IP or use an egress gateway or direct Pod IP, depending on design. External systems may therefore see the **Node IP or egress IP**, not necessarily the Pod IP.

This differs from in-cluster Pod-to-Pod, which is designed for direct Pod IP connectivity. For external database allowlists, verify the **actual source address** after NAT. Never assume `kubectl get pod -o wide` shows the IP seen externally.

### 10.5. Ingress/Gateway and External Cluster Access

Ingress, Gateway API, LoadBalancer, and NodePort bring traffic **into** the cluster. They build atop Services and Pod networking, yet do not dictate whether Pod-to-Pod uses overlays or direct routing. When external access fails, separate:

1. Public DNS and gateway/load balancer TLS.
2. Backend Service and EndpointSlice.
3. Pod IP routing/policy.
4. Application/readiness.
5. Return path and SNAT/route symmetry.

Do not test NodePort alone and conclude whether CNI tunnels are healthy.

## 11. Choosing Overlay, Direct Routing, or Integrated Solutions

### 11.1. Tradeoff Matrix

| Criterion | Overlay/Tunnel | Direct Routing / Native Underlay | Cloud-Native IP Integration |
| --- | --- | --- | --- |
| Underlay awareness of Pod CIDR | Usually less | Usually more | Depends on VPC/subnet/provider |
| Encapsulation overhead | Yes, per tunnel type | Usually avoided on direct paths | Depends on mode |
| MTU | Must subtract tunnel overhead | Often easier to match underlay MTU, still check policy/encryption | Follows cloud network and CNI |
| Route distribution | Endpoint/tunnel mapping inside CNI | Static/BGP/router/cloud routes | Cloud IPAM/route tables/security |
| Pod addressing | Can use separate overlay range | Pod CIDR must be routable | Usually tied to cloud IP pools/subnets |
| Infrastructure visibility | Often sees outer node IPs | Can see Pod IPs | Depends on provider |
| Firewall requirements | Permit actual tunnel protocols/ports | Permit Pod CIDR, BGP if used, east-west ACLs | Security groups/NACLs/route tables/cloud controls |
| Scale | Bound by tunnel state, CPU/MTU, IPAM | Bound by routes, convergence, IPAM | Bound by IP/ENI/subnet/route quotas |
| Complexity | CNI agents/tunnels/datapath | Coordinating underlay routes/BGP/IP plan | Tied to provider infrastructure and IAM |
| Typical fit | Underlay cannot/will not route Pod CIDRs | Self-managed infra with routing and measured tuning | Managed cloud with tight network integration |

No single option is "best for every cluster." Two environments running the same CNI product can use completely different packet paths if one enables tunneling and the other uses native routing.

### 11.2. Decision Questions

1. **Who manages the underlay?** Is the Kubernetes team permitted to configure routers/VPC routes/BGP?
2. **Pod IP plan:** Is there enough space, zero overlap, and hybrid/multi-cluster compatibility?
3. **Topology:** Are nodes on one L2/subnet or spread across zones/subnets/regions? Are there firewalls between nodes?
4. **Workloads:** Do they require low p99 latency, high throughput, L3/L4 or L7 policies, encryption, or multi-network?
5. **MTU:** Can MTU be configured consistently across nodes/CNI/overlays?
6. **Scale:** Node counts, Pod density, route tables, BGP peers, IPAM quotas, and cloud interface limits?
7. **Observability:** Are there flow logs/tunnel counters/route monitors the on-call team can actually operate?
8. **Operations:** Who upgrades CNI, validates kernel compatibility, switches modes, rolls back, and responds to cluster-wide outages?
9. **Security:** What are the boundaries for NetworkPolicy enforcement, TLS/encryption, egress SNAT, firewalls, and node admin access?

### 11.3. Typical Decisions

- **Small labs with constrained underlays:** Overlays are often easier to start with because infrastructure routers need no Pod CIDR routes, provided tunnel reachability and MTU are sound.
- **Self-managed datacenters with BGP and dedicated network teams:** Direct routing can make sense when IP plans, route convergence, and policies meet requirements; test node failures and scale.
- **VPC-integrated managed Kubernetes:** Use provider-supported CNIs and evaluate IP quotas/subnets/identities; do not swap datapaths without understanding support guarantees.
- **Specialized high-throughput workloads:** Investigate eBPF tuning or SR-IOV/secondary networks, accepting higher complexity and extra security/policy/visibility checks.

These are **exploration directions**, not final prescriptions. Test packet paths, SLOs, MTUs, controlled fault injection, and rollback capability.

## 12. Lab A: Pod-to-Pod and Service Connectivity in a Test Namespace

This lab verifies that **networking works**, without directly identifying the CNI mode. It runs under either overlays or direct routing. On a single-node cluster, you verify intra-node only; with multiple nodes and cross-node Pod placement, you gain inter-node evidence.

### 12.1. Safe Preparation

Prerequisites:

- Lab cluster with `kubectl`, at least one `Ready` Linux node, and permissions to create Namespaces/Deployments/Services/Pods.
- Ability to pull `nginx:stable-alpine` and `busybox:1.36`.
- CNI/CoreDNS/Service dataplane already installed by the platform; this lab **does not install CNI**.
- Examples assume context `kind-lab-k8s`. **Replace with your actual test cluster context** when running.

Verify context and nodes before creating anything:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s get nodes -L kubernetes.io/os
```

Do not proceed on production clusters. If no `Ready` Linux node is available or resource creation is disallowed, stick to theory/diagnostics.

Create the lab namespace:

```bash
kubectl --context=kind-lab-k8s create namespace network-path-lab
kubectl --context=kind-lab-k8s -n network-path-lab auth can-i create deployments
kubectl --context=kind-lab-k8s -n network-path-lab auth can-i create pods
kubectl --context=kind-lab-k8s -n network-path-lab auth can-i create services
```

If `network-path-lab` already exists, verify ownership and existing objects before using it; never overwrite shared namespaces.

### 12.2. Create Web Deployment and ClusterIP Service

Save as `network-lab-web.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: net-web
  namespace: network-path-lab
  labels:
    app: net-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: net-web
  template:
    metadata:
      labels:
        app: net-web
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: net-web
      containers:
        - name: nginx
          image: nginx:stable-alpine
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
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: net-web
  namespace: network-path-lab
spec:
  type: ClusterIP
  selector:
    app: net-web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

**Meaning:** The Deployment creates two web Pods; the Service maps port `8080` to port `80` on Pods. `ScheduleAnyway` only prefers spreading by hostname and **does not guarantee** two Pods land on two separate nodes. Selectors on both Deployment and Service match the Pod template labels so the Service creates endpoints once Pods are Ready.

Validate and apply:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f network-lab-web.yaml
kubectl --context=kind-lab-k8s apply -f network-lab-web.yaml
kubectl --context=kind-lab-k8s -n network-path-lab \
  rollout status deployment/net-web --timeout=180s
kubectl --context=kind-lab-k8s -n network-path-lab \
  get deployment,pods,service -o wide
```

Server dry-run validates API/admission without running containers; HTTP testing is only valid once Pods are Ready.

### 12.3. Create a Client Pod for In-Cluster Testing

Save `network-lab-client.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: net-client
  namespace: network-path-lab
  labels:
    app: net-client
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 36000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

Apply and wait for Ready:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f network-lab-client.yaml
kubectl --context=kind-lab-k8s apply -f network-lab-client.yaml
kubectl --context=kind-lab-k8s -n network-path-lab \
  wait --for=condition=Ready pod/net-client --timeout=180s
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pods -o wide
```

If the client is not Ready, troubleshoot image pull/scheduling before testing networking; `kubectl exec` requires a running container.

### 12.4. Test DNS and Service

```bash
kubectl --context=kind-lab-k8s -n network-path-lab \
  exec pod/net-client -c client -- nslookup net-web.network-path-lab.svc.cluster.local
kubectl --context=kind-lab-k8s -n network-path-lab \
  exec pod/net-client -c client -- wget -T 5 -qO- http://net-web:8080/
kubectl --context=kind-lab-k8s -n network-path-lab \
  get service net-web -o wide
kubectl --context=kind-lab-k8s -n network-path-lab \
  get endpointslice -l kubernetes.io/service-name=net-web
```

Expected:

- `nslookup` returns the Service ClusterIP if cluster DNS works.
- `wget` returns default nginx HTML via the Service on port 8080.
- EndpointSlice lists Service-managed endpoints; more than one EndpointSlice may exist when endpoint counts grow.
- If a Pod is not Ready yet, its endpoint is excluded from load balancing; inspect Pod readiness and EndpointSlice conditions.

**Distinction:** Success only proves **the Service and Pod network path work well enough for this request**; it does not prove whether CNI uses VXLAN, BGP, or eBPF.

### 12.5. Test Direct Pod IP

Fetch Pod IPs and nodes:

```bash
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pods -l app=net-web -o wide
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pods -l app=net-web \
  -o custom-columns='NAME:.metadata.name,IP:.status.podIP,NODE:.spec.nodeName'
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pod net-client -o wide
```

Pick a web Pod with a real IP and substitute `POD_IP` below:

```bash
kubectl --context=kind-lab-k8s -n network-path-lab \
  exec pod/net-client -c client -- wget -T 5 -qO- http://POD_IP:80/
```

If nginx HTML returns, you tested Pod-to-Pod TCP via **direct Pod IP**, bypassing the Service VIP.

If `net-client` and the web Pod sit **on the same node**, this primarily tests intra-node connectivity. If on **different nodes**, it tests the cluster's cross-node path. If all Pods share one node, **do not claim** inter-node networking was tested.

**Do not edit node labels or add hard required anti-affinity on a single-node cluster** just to force cross-node output. In authorized multi-node environments, you may use node affinity on a *new* Pod targeting a verified real hostname using a separate manifest after checking capacity/constraints.

### 12.6. Comparing Results

| Test | What Is Confirmed | What Cannot Yet Be Concluded |
| --- | --- | --- |
| `nslookup net-web...` | Service DNS resolves inside the Pod | Whether Pod endpoints serve requests |
| `wget http://net-web:8080` | Connectivity via Service VIP and at least one serving endpoint | CNI tunnel vs. native routing mode |
| `wget http://POD_IP:80` | Pod IP accepts TCP from the client Pod on the tested path | That all Pods on all nodes connect or no NetworkPolicy exists |
| EndpointSlice shows two Ready endpoints | Service controller sees two eligible backends | That network paths to both backends are healthy |

To tell precisely which backend the Service picked, the app must return Pod-specific identity or you need flow tracing. Default nginx HTML is identical across replicas, so a single `wget` does not prove balancing across both Pods.

## 13. Lab B: Reading Clues to Identify Networking Mode (Without Modifying Nodes)

Lab A only verifies connectivity. Knowing whether overlay or direct routing is in use requires **confirming the actual CNI and mode** with operational evidence. In lab/managed clusters, learners may lack read access to `kube-system` or node networking; that is a normal security boundary.

### 13.1. Gathering Non-Credential Information

```bash
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s get nodes -o yaml
kubectl --context=kind-lab-k8s -n kube-system get daemonsets
kubectl --context=kind-lab-k8s -n kube-system get pods -o wide
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pods -o wide
```

Before sharing outputs, scrub internal IPs, hostnames, provider IDs, and internal metadata. If RBAC denies `kube-system` or nodes, ask the platform team to confirm the **CNI name, version, and mode** instead of granting `cluster-admin`.

**Do not guess the mode:** Seeing a Pod named `cilium`, `calico`, or `flannel` does not prove whether it uses tunnels or direct routing. Some managed clusters package agents differently or abstract provider plugins.

### 13.2. Inspecting CNI Configuration per Platform Guidance

Checklist:

1. CNI name and deployed version?
2. IPAM mode and how Pod CIDRs are distributed?
3. Cross-node datapath: VXLAN, Geneve, IP-in-IP, native routes, cloud VPC, or hybrid?
4. For direct routing, what distributes routes: BGP, cloud routes, static, or subnet-native?
5. For overlays, which tunnel endpoints and ports/protocols are actually enabled?
6. Pod interface and underlay MTUs, and whether encryption is enabled?
7. Is the Service dataplane handled by `kube-proxy` or a CNI/eBPF replacement?
8. Which component enforces NetworkPolicy?
9. How are egress SNAT/masquerade and egress gateways configured?
10. Are flow observability and alerts available for CNI agents/control plane?

Answer these from **cluster configuration / platform teams** rather than guessing from Node IPs.

### 13.3. Privileged Node Tools (Reference Only, Do Not Run by Default)

With proper authorization on a **dedicated managed lab node**, platform teams may use tools like:

```bash
# REFERENCE ONLY: run on lab nodes via approved channels
ip addr
ip route
ip -d link
ip -s link
```

Depending on the CNI, you may see tunnel interfaces, Pod CIDR routes, eBPF maps, or virtual switch tables. However:

- Seeing a tunnel interface does not prove every Pod packet uses the tunnel.
- Seeing a BGP peer does not prove Pod traffic uses direct routing.
- Routes and kernel policies can vary per node.
- `tcpdump`, `bpftool`, editing routes/MTUs/firewalls, or privileged containers require separate authorization and fall outside this basic lab.

Do not log into production nodes or launch privileged Pods just to inspect packet paths without organizational approval.

## 14. Layered Troubleshooting: From Pod IP Down to Nodes

### 14.1. Six-Step Troubleshooting Runbook

1. **Right cluster and namespace:** record context, Pod name/UID, source/dest IPs, source/dest nodes, timestamp, protocol, and port.
2. **Confirm Pod health:** is the Pod `Running/Ready`, binding the right port/interface, or affected by a sidecar/proxy?
3. **Separate DNS/Service from Pod routing:** test DNS name, Service ClusterIP, then direct Pod IP if policies allow; inspect Service selectors/EndpointSlices.
4. **Check network policies and firewalls:** source/dest ingress/egress, CNI policies, namespace labels, node/security groups.
5. **Isolate same-node vs. cross-node:** if only cross-node fails, examine tunnels/direct routes, node reachability, MTU, and CNI agents.
6. **Coordinate with platform team to fix config at source:** routes/BGP/VPC/CNI/MTU must change only via change management with rollback; verify with tests and monitoring.

### 14.2. Common Read-Only Commands

```bash
kubectl config current-context
kubectl -n network-path-lab get pods -o wide
kubectl -n network-path-lab describe pod net-client
kubectl -n network-path-lab get service net-web -o yaml
kubectl -n network-path-lab get endpointslices \
  -l kubernetes.io/service-name=net-web
kubectl -n network-path-lab get networkpolicies
kubectl -n network-path-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide
```

Even if `kubectl get networkpolicies` is empty, extended CNI policies, egress controls, or infrastructure firewalls may still apply. If the lab Service/Pods were already cleaned up, substitute authorized target workloads; never create new resources on production just to capture output.

### 14.3. Root-Cause Isolation Table

| Symptom | Suspect Layer | Evidence to Gather |
| --- | --- | --- |
| Pod has no IP or sandbox creation fails | CNI IPAM/setup, runtime, node | Pod Events, CNI agent status, exhausted IP pool |
| Pod IP works same-node, fails cross-node | Overlay tunnel or direct routing/underlay | Node IP reachability, routes, tunnels, firewalls, CNI errors |
| Cross-node fails on only one node | That node's CNI agent, routes, firewall, or MTU | Compare Node conditions, CNI logs/config, and path |
| Pod IP works, Service IP fails | Service selector, EndpointSlice, Service datapath | Service port/targetPort, endpoint readiness, `kube-proxy`/eBPF |
| Service IP works, DNS fails | CoreDNS, DNS policy, `resolv.conf` | `nslookup`, DNS Service/Pods/Events |
| Pod resolves name but TCP times out | NetworkPolicy, ACL, route, or app port | Pod-to-Pod test on exact port, flow/policy logs |
| Small HTTP works, large payloads time out | MTU/PMTU, fragmentation, retransmissions | End-to-end MTU, TCP drops/retransmits, tunnel overhead |
| Pod-to-Pod works, Internet egress fails | NAT/SNAT, routes, firewalls/egress gateway | Observed egress IP, node routes, provider ACLs |
| Unbalanced traffic after Pod rollout | Service endpoints/readiness, connection stickiness | EndpointSlice, readiness, session behavior |
| After node scale-up, Pods on new node fail | IPAM, route advertisement, CNI initialization | Node-specific CNI events, route/BGP/VPC updates |
| Pod CIDR overlaps VPN network | IP plan and route ambiguity | Prefix overlap, route priority, NAT/peering |
| Enabling encryption breaks large packets | MTU overhead or encryption datapath | Interface MTUs, tunnel config, protocol drops |
| NetworkPolicy has no effect | CNI lacks enforcement or wrong selector | CNI capabilities, Pod labels, ingress/egress scope |
| Removed policy yet still fails | Underlay/Service/DNS/app or policy at another layer | Flow traces and remaining layer checks |

### 14.4. Do Not Blame CNI When the Fault Is in the App

A refused connection to `PodIP:8080` may simply mean the app binds `127.0.0.1:8080` inside the Pod. DNS is right and Pod networking is healthy. Before asking the networking team to change CNI, verify:

- Container is Running and listening on the port.
- HTTP path/protocol matches; check if server expects TLS.
- Readiness succeeds.
- Service `targetPort` matches Pod port name or number.
- NetworkPolicies affecting source and destination.
- Source/destination nodes to distinguish intra-node from cross-node.

**A failed ping does not prove Pod networking is broken either.** ICMP may be blocked by policy/firewalls or images may lack `ping`, while application TCP still works. Test using the actual application protocol/port.

## 15. Production Operations: Verification, Security, and Change Management

### 15.1. Maintain Cluster Network Documentation

Record at minimum:

| Item | Questions to Answer |
| --- | --- |
| CNI + mode | Name, version, plugins/agents, overlay/direct/cloud integration |
| Pod CIDR/IPAM | Pools, allocator, remaining capacity, dual-stack status |
| Underlay | Node CIDRs, subnets/zones, routes, firewalls, and node reachability |
| Tunnel/direct routing | Protocols/ports or BGP route distribution and node peers |
| MTU/encryption | Pod/node/underlay MTUs, encrypted traffic status, key rotation |
| Service dataplane | `kube-proxy`/iptables/IPVS/eBPF, EndpointSlice, and proxy mode |
| NetworkPolicy | Enforcing plugin, supported policy types, namespace scope |
| Egress | SNAT/egress IPs, gateways, allowlists, private endpoints |
| Observability | Metrics, flow logs, CNI status, Pod/node events, SLOs |
| Ownership | Who may modify CNI, routing, firewalls, node images, and rollbacks |

Update this documentation whenever upgrading Kubernetes/kernel/CNI, adding zones/node pools, changing IPAM pools, or switching networking modes.

### 15.2. Upgrading CNI Is Not Like Updating an Application Deployment

CNI underpins the **dataplane path** for many Pods. A bad change can disconnect workloads en masse. Before upgrading/migrating:

1. Check compatibility matrices across Kubernetes, kernel, container runtime, CNI, and policies/APIs.
2. Verify control-plane/node management paths remain reachable if Pod networking breaks.
3. Prepare a rollback that does not depend entirely on the Pod network being modified.
4. Test on a cluster/staging environment with representative topology, MTU, policies, and traffic volume.
5. Monitor cross-node traffic, DNS, Services, egress, CNI agent health, and packet loss.
6. Check interactions with CSI/storage, admission, observability, and autoscaling.
7. Roll out cleanly with clear owners, rollback triggers, and post-change validation.

**Never install a second CNI alongside an active one** or edit node CNI config files just to "test." That causes interface/IPAM conflicts, Pod outages, and difficult recovery.

### 15.3. Security and Data Boundaries

- **Namespaces are not firewalls.** Apply NetworkPolicy, extended CNI policies, identity, and application-layer access control per threat model.
- **Overlays do not encrypt by default.** VXLAN/Geneve/IP-in-IP provide encapsulation only; protecting data on the underlay requires verified encryption/TLS/secure transport.
- **Direct routing does not imply open access.** Underlay routing may enforce ACLs/security groups that must be configured and tested.
- **Pod IPs are not durable app identities.** Addresses change when Pods are replaced, so security and observability need identities/labels/certificates beyond raw IPs.
- **Node and egress IPs** may be the network identity seen externally; guard allowlists and rotation during node replacements.
- **Kubernetes RBAC is not NetworkPolicy.** `get pods` permission and TCP connection permission to a Pod are distinct controls.

### 15.4. SLOs and Useful Measurements

Depending on the system, platform teams should monitor:

- Success rate and latency for **cross-node Pod-to-Pod** across representative protocols.
- Success rates for DNS, Service VIPs, and egress.
- CNI agent restarts, IP allocation failures, and route/tunnel convergence.
- Packet loss, retransmissions, MTU drops, and node interface saturation.
- NetworkPolicy denials and flow logs by label/namespace where authorized.
- Time for a new Pod to receive an IP, working routes, and Ready Service endpoints.
- Error distribution by node, zone, subnet, and CNI/kernel version.

Do not lump everything under "network flakiness." Correlate paths, config changes, and failure domains to pick the right fix.

## 16. Cleaning Up the Lab Namespace

Before cleaning up, confirm context and ensure only your lab objects exist:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pods,deployments,services
kubectl --context=kind-lab-k8s get namespace network-path-lab
```

**Only when `network-path-lab` was created solely for this lesson**, holds no one else's resources, and you are authorized to delete it:

```bash
kubectl --context=kind-lab-k8s delete namespace network-path-lab
```

Deleting a namespace removes **all namespaced resources** inside it. On a shared namespace, delete only the confirmed lab Deployment, Service, and Pod rather than the namespace.

This cleanup **does not change CNI or node routes**. Do not take out-of-scope actions like deleting CNI DaemonSets, modifying routes, or clearing firewalls.

## 17. Questions and Scenario Exercises

### Exercise 1 — Diagram the Pod-to-Pod Path

Node A has `NodeIP=192.0.2.11`, Pod A `10.244.1.10`; Node B has `NodeIP=192.0.2.12`, Pod B `10.244.2.12`. Trace a TCP request:

- VXLAN overlay case: identify inner IPs and outer IPs.
- Direct routing case: which prefixes must routers/nodes have routes to?
- Why can cross-node fail even while same-node Pods work?

### Exercise 2 — MTU and Encapsulation

Underlay MTU is 1500, and a tunnel has hypothetical 50-byte overhead. Compute the illustrative effective MTU. Why shouldn't this exact number be applied blindly across every cluster with IPv6, Geneve options, or WireGuard? If small requests succeed while large ones time out, what signals should you collect?

### Exercise 3 — Are BGP and Overlays Mutually Exclusive?

A cluster runs a CNI with BGP peers and a VXLAN interface. Can you conclude all Pod traffic uses direct routing, or all uses VXLAN? List evidence to check from mode config, routes, tunnel interfaces, and flow observability.

### Exercise 4 — Service Fails While Pod IP Works

A client Pod reaches `http://10.244.2.12:80`, yet `http://orders:8080` times out. Write an inspection order covering DNS, Service selector, EndpointSlice readiness, port mapping, `kube-proxy`/eBPF service datapath, and NetworkPolicy.

### Exercise 5 — Outbound Path Outside the Cluster

Pod A has IP `10.244.1.10`, yet an external database sees connections from `203.0.113.17`. Explain how SNAT/egress gateways produce that address. Why should database allowlists not necessarily use Pod IPs?

### Exercise 6 — Cloud IP Tradeoffs

A cloud-native CNI allocates Pod IPs from a VPC subnet with 120 available addresses remaining. A team plans to scale to 200 Pods and add another zone. Which limits must be reviewed: IP pools, node ENI/interface capacity, route tables, zone-specific subnets, quotas, and scheduling?

### Exercise 7 — Choosing a Mode by Infrastructure

Two environments:

- Datacenter A: the cluster team cannot modify underlay routers and is only allowed node-to-node connectivity on specific UDP ports.
- Datacenter B: the network team manages BGP, has non-overlapping Pod CIDRs, and wants router-level observability.

Propose whether to evaluate overlay or direct routing for each environment, noting MTU, firewall, and operational risks to test before deciding.

### Exercise 8 — NetworkPolicy Does Not Mean Choosing Overlay

A team proposes "switching to VXLAN to get network isolation." Explain why encapsulation does not replace NetworkPolicy, TLS, or application authorization. Which CNI/policy capabilities must be confirmed?

### Exercise 9 — What Does a Single-Node Lab Prove?

A lab runs two web Pods and one client on the same node; DNS, Service, and Pod IP all succeed. What have you proven, and what have you **not** proven regarding cross-node traffic, tunnel ports, and native routing?

### Exercise 10 — Investigating an Incident After a CNI Upgrade

After upgrading CNI, several nodes pass small Pod-to-Pod traffic yet time out on large uploads; one zone fails more than another. Draft a runbook covering node/zone/IP, MTU, tunnel/encryption overhead, dropped packets, policies, routes, config diffs, rollback, and verification tests.

## 18. Key Takeaways

- **Pod networking and Service networking are related yet distinct layers.** Service ClusterIP/DNS does not replace the path to actual Pod IPs.
- **CNI does not mean overlay.** Plugins may use bridge/veth, overlays, native routing, cloud VPCs, or eBPF, and combine modes.
- **Overlays encapsulate** Pod packets inside node packets; the underlay usually only needs to route node IPs, yet must allow tunnels and sufficient MTU.
- **Direct routing** requires nodes/underlay to know paths to Pod CIDRs via static routes, BGP, or cloud routing; it avoids encapsulation while raising IP planning and route management needs.
- **eBPF is a datapath technology** capable of handling Service LB/policy/forwarding in both overlay and direct-routing modes.
- **MTU and PMTU** matter: small requests passing do not rule out network faults; encapsulation, encryption, and ICMP filtering can break large packets.
- **NetworkPolicy, DNS, egress SNAT, and Ingress/Gateway are separate layers.** Isolate each layer when diagnosing.
- **Pod-to-Pod lab success does not reveal the CNI mode on its own.** Verify cluster configuration and packet path evidence, especially across multiple nodes.
- **Changes to CNI/routes/firewalls are high-risk infrastructure changes.** Use change processes, monitoring, and rollbacks, never testing blindly in production.

### References

- [Kubernetes — Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/)
- [Kubernetes — Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Linux Kernel Virtual Networking](https://www.kernel.org/doc/html/latest/networking/)
- [CNI — Container Network Interface Specification](https://github.com/containernetworking/cni)
- [Kubernetes — Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/)
- [Kubernetes — Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
