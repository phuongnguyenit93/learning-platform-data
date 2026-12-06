# Pod and Service Address Ranges and Avoiding Infrastructure Network Overlaps

> **Chapter:** Cluster Networking  
> **Context:** Kubernetes schedules Pods across multiple nodes and provides Services so applications can call each other using stable names. Behind `kubectl get pods -o wide` lies an **IP address planning** problem: where Pods get their IPs, which range Service ClusterIPs come from, which network addresses nodes use, how traffic flows through CNI and `kube-proxy`/eBPF, and what happens if these ranges overlap with office networks, VPNs, VPCs, or other clusters. Poor design can leave Pods `Running` yet unable to reach external systems, route to the wrong destination, or lose connectivity when networks are interconnected. This lesson presents the principles, CIDR calculations, hands-on cluster inspection, design workflow, and safe diagnostics.

## Learning Objectives

After this lesson, you can:

1. Distinguish **Pod IP**, **Service ClusterIP**, **node IP**, **LoadBalancer** addresses, and external client addresses.
2. Explain the Kubernetes network model and the roles of **CNI**, IPAM, routes, encapsulation, and Service traffic handling.
3. Identify differences between **Pod CIDR**, **Service CIDR**, and **subnet/VPC CIDR**, including when CNI allocates Pod IPs directly from a VPC.
4. Read and calculate IPv4 CIDR ranges such as `/12`, `/16`, `/20`, `/24`; evaluate scope and estimate address demand.
5. Detect **IP range overlaps** within the same routing domain without confusing valid child-subnet partitioning with unintended duplicate allocations.
6. Understand the impact of CIDR conflicts on DNS, Services, egress, VPNs, peering, multi-cluster, and on-premises routing.
7. Use `kubectl get/describe`, JSONPath, Pod DNS, and HTTP inside a lab namespace to inspect Pod, node, and Service IPs.
8. Distinguish **IP/IPAM exhaustion**, **routing errors**, **DNS**, **NetworkPolicy**, **NAT**, and **Service endpoints** using observable signals.
9. Plan networking for a new cluster and understand why changing CIDRs on a running cluster is usually a **migration project**, not a simple patch command.
10. Design checklists for working with networking/platform teams, pre-interconnection checks, and maintaining traceability during incidents.

---

## 1. Three Foundational Address Groups in a Kubernetes Cluster

A typical cluster has at least three address domains to identify:

| Address Group | Assigned To | Responsibility |
| --- | --- | --- |
| **Node IP / infrastructure subnet** | VMs, physical machines, NICs, control-plane and nodes | Node-to-node communication, control plane, CNI, and external systems |
| **Pod IP / Pod address pool** | Pod network interfaces in Kubernetes | Pod-to-Pod, Pod-to-Service, and Pod-to-external traffic per routing/NAT |
| **Service IP / ClusterIP pool** | Virtual frontends of `ClusterIP` Services | Stable addresses for traffic directed to sets of backend Pods |

In addition, there are:

- **LoadBalancer IPs** provisioned by infrastructure, public or private depending on Service type and provider.
- **External IPs** of dependent systems, such as on-prem databases or public APIs.
- **NodePort** is a **TCP/UDP port range**, not a CIDR.
- **DNS IP** such as the `kube-dns`/CoreDNS Service address, usually allocated from the Service IP range.
- **Tunnel/underlay/secondary interface addresses** managed by the CNI or provider, not necessarily matching Pod IPs or primary node IPs.

Do not try to infer the entire addressing structure from a single `kubectl get nodes` command: CNI config, API server config, cloud networking, and Service networking are distinct layers.

### 1.1. An Illustrative IPv4 Diagram

```mermaid
flowchart TB
    EXT["Office / VPN / on-prem: 10.20.0.0/16, 10.30.0.0/16"] --> ROUTER["Routers / VPN / firewall"]
    ROUTER --> VPC["Node network: 10.40.0.0/16"]
    VPC --> N1["worker-a: 10.40.1.11"]
    VPC --> N2["worker-b: 10.40.2.12"]
    N1 --> P1["Pod api-a: 10.244.1.10"]
    N1 --> P2["Pod cache-a: 10.244.1.11"]
    N2 --> P3["Pod api-b: 10.244.2.10"]
    S["Service api: 10.96.0.25"] -. "Virtual Service frontend" .-> P1
    S -. "Virtual Service frontend" .-> P3
    P2 -. "CNI route / network" .-> P3
```

The ranges in the diagram are **overlay design examples** only; Kubernetes does not assign these addresses by default. In environments using **VPC-native Pod IPs**, Pods can use addresses allocated directly from the VPC network instead of `10.244.0.0/16`.

### 1.2. A Quick Distinction Rule

```text
Pod IP      → actual IP carried by a Pod on its network interface
ClusterIP   → stable Service address, handled by the dataplane to select backends
Node IP     → address of the host/VM running Pods
Pod CIDR    → pool allocating Pod addresses per IPAM/CNI design
Service CIDR→ pool allocating ClusterIPs for Services
VPC subnet  → infrastructure network for NICs, nodes, and possibly Pods with native networking
```

**Pod CIDR and Service CIDR serve two different functions, not just two names for the same pool.**

---

## 2. Kubernetes Network Model: What Is Expected?

The foundational Kubernetes network model aims for:

- Every Pod has its own IP within the cluster network scope.
- Pods can communicate with other Pods, including across nodes, without applications manually managing NAT between Pods in the standard model.
- Containers in the **same Pod** share a network namespace and typically use `localhost` to call each other.
- Nodes and Pods can communicate according to the deployed networking conditions.
- Services allow clients to call workloads via stable endpoints even though Pod IPs may change.

Kubernetes does not implement all networking by itself just because Pod API objects exist: a cluster-compatible **CNI plugin** and a Service dataplane such as `kube-proxy` or an alternative are required.

### 2.1. What Does CNI Do?

**Container Network Interface (CNI)** is the plugin system and interface standard for attaching networking to containers/Pods. CNI can:

1. Create or configure a Pod's network interface.
2. Allocate Pod IPs via an appropriate IPAM mechanism.
3. Configure routes, veth pairs, bridges, tunnels, or other network interfaces.
4. Coordinate network policies, encapsulation, NAT, or routing according to the product's implementation.
5. Clean up network resources/IP allocations when a Pod terminates.

Not every CNI performs all functions identically or uses a single CIDR pool. For example, a CNI allocating addresses directly from a VPC subnet differs from an overlay CNI assigning per-node `/24` blocks from a separate pool.

### 2.2. What Is IPAM?

**IP Address Management (IPAM)** decides which address each Pod receives and tracks allocations and releases.

Common models:

- **Per-node PodCIDR:** a controller assigns a child subnet to each node, and CNI allocates Pod IPs from that subnet.
- **Cluster-wide CNI IP pool:** CNI manages allocations using its own resources/datastore.
- **VPC-native allocation:** Pod addresses are allocated from subnets/secondary IP ranges in the cloud network.
- **Multiple interfaces:** a Pod gets a primary interface from the default CNI and secondary interfaces from other plugins, each with its own pool scope.

`Node.spec.podCIDR` or `.spec.podCIDRs` **may or may not be populated**, depending on the allocation model. If empty, do not conclude that Pods lack IPs or the cluster lacks Pod networking.

### 2.3. The Service Layer Is Not a Separate Physical NIC

A ClusterIP is usually a **virtual destination**. When a client sends to a ClusterIP, the cluster dataplane applies Service selection/translation to forward to a suitable backend Pod IP.

Depending on the cluster, Service handling may be implemented using:

- `kube-proxy` with iptables, IPVS, or another configured mode.
- An eBPF dataplane from the CNI or a `kube-proxy` replacement.
- Other provider-managed mechanisms conforming to the Service contract.

Do not assume a ClusterIP appears on a node's physical NIC or is pingable from every network outside the cluster.

---

## 3. Pod IP and Pod CIDR: Actual Allocation Scope

### 3.1. Pod IPs Change Over the Pod Lifecycle

Example:

```bash
kubectl get pods -A -o wide
```

The `IP` column shows the Pod address assigned by the system. When a Pod is replaced by a Deployment/Job controller, the new Pod may receive a **different IP**, even with the same `app=api` label.

Therefore, application clients should use **Service/DNS** or a dedicated discovery mechanism, not hard-coded Pod IPs.

### 3.2. Pod CIDR Is Not Necessarily a Single API Field

Operators often say "Pod CIDR" to mean **the entire set of IP ranges** CNI reserves for Pods. However, the representation can vary:

| Model | Where Do Pod IPs Come From? | Signals to Check |
| --- | --- | --- |
| Controller-assigned per-node PodCIDR | One or more child subnets assigned to each node | `Node.spec.podCIDR/podCIDRs`, controller flags |
| CNI with dedicated IP pools | Pools managed by CNI via CRDs/config | CNI documentation and tools |
| Cloud VPC-native CNI | Subnets/secondary ranges in the VPC, attached to NICs/ENIs | Cloud subnets and CNI allocation |
| Dual-stack | Separate IPv4 and IPv6 pools/allocations | `podIPs`, node/CNI dual-stack support |

**Do not infer the Pod CIDR from a few Pod IPs**: observed addresses only show what has been allocated so far, not the full pool or remaining capacity.

### 3.3. Per-Node CIDR Splits a Pool into Blocks

An overlay example:

```text
Cluster Pod pool: 10.244.0.0/16

Node worker-a: 10.244.1.0/24
Node worker-b: 10.244.2.0/24
Node worker-c: 10.244.3.0/24
```

If the controller/CNI assigns each node a `/24`, Pods on that node are allocated from the corresponding block. This is a **calculation example**, not a mandatory format for every CNI.

In this case:

- One `/16` contains **256 `/24` blocks** by address division.
- Each `/24` has 256 IPv4 addresses arithmetically.
- Actual usable Pods are **not necessarily 256 per node** due to network overhead, reserved addresses, IPAM behavior, kubelet `maxPods`, provider limits, NICs, node memory/CPU, and system policies.
- Design must leave room for **new nodes during autoscaling, replacement nodes during nodepool rollouts, and growth**.

### 3.4. What If CNI Pulls Pod IPs Directly from a VPC Subnet?

This is an important practical exception to the simplified rule "Pod subnet must differ from node subnet."

In **VPC-native networking**, nodes and Pods can belong to the **same VPC address plan**, even using VPC subnets or related secondary ranges provisioned by the cloud provider. In that setup:

- Having the **VPC supernet encompass Pod IPs** can be intentional and valid.
- **Two endpoints** must never use the same IP, nor can independent allocators accidentally hand out duplicates.
- The cloud provider/CNI must consistently manage subnets, secondary IP ranges, NIC limits, and routes.
- You should not configure a second independent overlay Pod CIDR **overlapping** with another routed network without a mechanism to handle it.
- Service ClusterIP remains a separate function from Pod IP allocation even in the same cluster.

**Exact rule:** Avoid overlaps **between address spaces that are allocated or routed independently**; however, a child subnet inside a VPC supernet managed by the same IPAM system can be completely valid by design. Evaluate **ownership and routing domains**, not just CIDR string comparisons.

---

## 4. Service CIDR and ClusterIP: Stable Virtual Addresses

A ClusterIP Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Kubernetes allocates a ClusterIP from the appropriate Service CIDR, e.g., **hypothetically** `10.96.0.25`.

Then:

```text
api.demo.svc.cluster.local
         ↓ DNS
10.96.0.25:80  (ClusterIP)
         ↓ Service dataplane
10.244.1.10:8080 or 10.244.2.10:8080 (backend Pod)
```

The Service needs matching EndpointSlices/backends to forward traffic properly. Having a ClusterIP without Ready backends still causes requests to fail.

### 4.1. Service IP Is Not Pod IP

| Aspect | Pod IP | ClusterIP |
| --- | --- | --- |
| Owning object | Pod/network sandbox | Service |
| Allocation source | CNI/IPAM/provider | Service IP allocator/API |
| Changes when Pod is replaced? | Can change | Usually retained while the Service object exists |
| Used as backend endpoint | Yes | Virtual frontend, not a backend Pod |
| Where visible? | `pod.status.podIP/podIPs` | `service.spec.clusterIP/clusterIPs` |
| Routed outside cluster | Depends on CNI/VPC/routes/NAT | Usually cluster-internal only, not advertised to the Internet |
| Does having this address mean app is healthy? | No | No |

### 4.2. Where Is the Service CIDR Configured?

Depending on how the cluster is built, the API server has a ClusterIP range configuration, commonly tied to the flag:

```text
kube-apiserver --service-cluster-ip-range=<CIDR>
```

With kubeadm, the setting is provided via `networking.serviceSubnet` or equivalent bootstrap options and reflected in the control-plane configuration.

In Kubernetes versions supporting multi-Service-CIDR APIs/allocators, **ServiceCIDR** and **IPAddress** resources may exist to represent allocation ranges. **Do not assume a cluster supports dynamic Service CIDR expansion**: check version, features, provider, and upgrade plans.

### 4.3. Some Common Ranges Are Examples, Not Global Defaults

- `10.96.0.0/12` commonly appears as the default Service subnet in kubeadm examples.
- `10.244.0.0/16` commonly appears in certain overlay CNI docs.
- `192.168.0.0/16` or `172.16.0.0/16` may be used in other CNI guides.

**Do not copy these common ranges verbatim into production** if corporate networks, VPNs, or cloud networks already use or route them. "Tutorial ranges" are not universally safe recommendations for every enterprise.

### 4.4. Service Exceptions Without a Normal ClusterIP

- **Headless Services** use `clusterIP: None`; DNS can return eligible Pod endpoints instead of a virtual ClusterIP.
- **ExternalName Services** map DNS to another name and normally do not allocate a ClusterIP.
- `NodePort`/`LoadBalancer` Services usually still receive a ClusterIP alongside additional access surfaces; provider-allocated load balancer addresses are **not** drawn from the Service CIDR.

Do not count every Service object as consuming exactly one ClusterIP in every scenario; dual-stack and different Service types have distinct semantics.

### 4.5. The DNS Service Usually Resides in the Service IP Range

Pods are normally configured with a resolver pointing to the cluster DNS service. The `kube-dns`/CoreDNS address is usually a **ClusterIP**:

```bash
kubectl -n kube-system get service kube-dns -o wide
```

The Service name may vary by provider. If **NodeLocal DNSCache** is installed, Pods may use a local resolver address different from the ClusterIP. Therefore, inspect `/etc/resolv.conf` inside a Pod to see the actual DNS resolver, but do not deduce the entire Service CIDR solely from that resolver address.

---

## 5. Node Subnets, VPCs, VPNs, and External Network Paths

### 5.1. Node IP Is an Infrastructure Address

Nodes may have:

```text
worker-a InternalIP = 10.40.1.11
worker-b InternalIP = 10.40.2.12
```

These IPs typically come from a VPC subnet, VLAN, bare-metal network, or provider. Nodes use them for control-plane communication, tunnels, NodePort, or other infrastructure routing paths depending on architecture.

Check:

```bash
kubectl get nodes -o wide

kubectl get nodes \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.addresses[*]}{.type}{"="}{.address}{" "}{end}{"\n"}{end}'
```

The `INTERNAL-IP` column does not reveal the subnet mask or VPC route table. That information must come from cloud/networking documentation or subnet permissions, not guessed from two Node IPs.

### 5.2. External Networks May Use the Same RFC1918 Private Ranges

Three common private IPv4 ranges:

| RFC1918 Range | Size | Commonly Seen In |
| --- | --- | --- |
| `10.0.0.0/8` | 16,777,216 addresses | Large enterprises/VPCs |
| `172.16.0.0/12` | 1,048,576 addresses | VPCs, containers, or datacenters |
| `192.168.0.0/16` | 65,536 addresses | Home networks, branch offices, VPNs |

Private ranges **must never be assumed unused**. On-prem systems, site-to-site VPNs, peering, developer tools, and other clusters may already use portions of them. `100.64.0.0/10` belongs to shared address space per RFC6598, **not RFC1918**; using it requires understanding all route/NAT and provider constraints.

### 5.3. Example of a Clear Partitioning Plan

| Functional Domain | Example Range | Notes |
| --- | --- | --- |
| Office network | `10.20.0.0/16` | Employee workstations and internal systems |
| VPN users | `10.30.0.0/16` | VPN pool |
| Kubernetes node VPC | `10.40.0.0/16` | Includes node subnets such as `10.40.1.0/24` |
| Cluster A Pod overlay | `10.244.0.0/16` | CNI allocates Pod IPs |
| Cluster A Service pool | `10.96.0.0/16` | ClusterIPs |
| Cluster B Pod overlay | `10.245.0.0/16` | Avoids collision if inter-cluster Pod routing is needed |
| On-prem database network | `172.20.0.0/16` | Real range requiring routing |
| Partner network | `192.168.200.0/24` | Possibly over site-to-site VPN |

These ranges do not overlap **with each other** by CIDR, yet they are strictly a hypothetical plan. Before adopting a plan, cross-check the **entire inventory**, aggregate routes such as `10.0.0.0/8`, growth plans, and provider-allocated ranges. If an organization advertises a summary route covering Pod/Service ranges, **explicit address delegation and detailed route design** are required; never assume a sub-range is free.

---

## 6. Understanding CIDR: Prefix Length Determines Capacity

**CIDR (Classless Inter-Domain Routing)** uses the notation:

```text
IPv4-network / prefix-length
```

For example, `10.244.0.0/16`.

IPv4 has 32 bits. With prefix `/n`, the total number of IPv4 addresses in the range is:

\[
N = 2^{32-n}
\]

### 6.1. Table of Common CIDRs

| CIDR Prefix | IPv4 Addresses in Range | Example |
| --- | ---: | --- |
| `/8` | 16,777,216 | `10.0.0.0/8` |
| `/12` | 1,048,576 | `10.96.0.0/12` |
| `/16` | 65,536 | `10.244.0.0/16` |
| `/18` | 16,384 | `10.244.0.0/18` |
| `/20` | 4,096 | `10.244.16.0/20` |
| `/22` | 1,024 | `10.244.20.0/22` |
| `/24` | 256 | `10.244.1.0/24` |
| `/26` | 64 | `10.244.1.64/26` |
| `/28` | 16 | `10.244.1.0/28` |

These are **mathematical address counts**, not the actual usable number of Pods or Services. Network/broadcast addresses, cloud reserved addresses, IPAM bookkeeping, `maxPods`, and plugin mechanics affect actual usable allocations.

### 6.2. Determining the Exact Address Range

```text
10.96.0.0/16
  from 10.96.0.0
  to   10.96.255.255

10.96.0.0/12
  from 10.96.0.0
  to   10.111.255.255

10.244.1.0/24
  from 10.244.1.0
  to   10.244.1.255
```

With `/12`, it is not just the third octet that changes: the 12-bit prefix covers the entire first octet plus four bits of the second octet.

### 6.3. How Many `/24`s Fit in a `/16`?

Number of child subnets:

\[
2^{24-16}=256
\]

Example:

```text
10.244.0.0/16
  ├── 10.244.0.0/24
  ├── 10.244.1.0/24
  ├── ...
  └── 10.244.255.0/24
```

If IPAM reserves **one `/24` per node**, arithmetically a `/16` pool holds 256 blocks. However, do not promise 256 supported nodes because of node replacements, reservations, CNI allocation behavior, dual-stack, and real resource constraints.

### 6.4. Capacity Problem: 200 Nodes

Suppose:

```text
Current nodes:        120
Projected in 2 years: 200
Per-node block:       /24
```

At least 200 `/24` blocks are needed, before accounting for autoscaler surge and spare blocks. A `/16` pool has 256 blocks, leaving **56 blocks** arithmetically after allocating 200.

If growth could reach 300 nodes, a `/16` with `/24` per node will run out of blocks. A `/15` provides **512 `/24` blocks** mathematically, provided IPAM/CNI/cluster support it and it does not conflict with external networks.

**Do not expand a pool by changing one flag and expecting existing Pods to be re-IP'd.** Changing the address space of a running cluster is a far more complex operational undertaking.

---

## 7. How Is CIDR Overlap Precisely Understood?

Two CIDRs of the same IP family overlap if **at least one address** belongs to both. A child range contained wholly inside a parent range is also an *overlap* mathematically.

Example:

```text
10.96.0.0/16
10.96.8.0/21
```

The `/21` falls inside the `/16`, so they overlap.

Non-overlapping example:

```text
10.244.0.0/16
10.245.0.0/16
```

The two ranges share no IPs.

### 7.1. Valid Overlap from Hierarchical Address Structure

This structure is **valid** when managed by the same organization:

```text
VPC:           10.40.0.0/16
Node subnet A: 10.40.1.0/24
Node subnet B: 10.40.2.0/24
```

Node subnet A lies inside the VPC supernet—that is **intentional partitioning**, not a conflict. Subnets A and B are disjoint, and IPAM does not assign the same host IP to two endpoints.

Similarly, in cloud VPC-native environments, Pod secondary ranges can reside within a managed VPC supernet. A parent CIDR and its child subnets overlapping is **not** a bug.

### 7.2. Dangerous Overlap from Two Independent Allocation Domains

Example:

```text
Cluster Service CIDR: 10.96.0.0/16
On-prem database:     10.96.8.0/24
```

If a Pod calls `10.96.8.20` to reach the database, Service dataplane/routing processing may create a destination conflict. **There is no guarantee traffic will reach the real DB** merely because an on-prem route exists.

Or:

```text
Cluster Pod overlay: 10.244.0.0/16
VPN client pool:     10.244.20.0/24
```

If the two domains are connected, it may be impossible to distinguish whether an address is a Pod or a VPN client without NAT/VRF/translation design. A ping succeeding in one direction does not prove bidirectional flows are routed correctly.

### 7.3. Three Address Error Forms to Distinguish

| Form | Example | Risk |
| --- | --- | --- |
| **Two pools with different functions share IPs** | Service CIDR covers a separate Pod pool | Destination/routing/dataplane conflict |
| **Cluster pool matches a routed external network** | Pod CIDR matches VPN/on-prem | Broken connectivity, ambiguous return path |
| **Two interconnected clusters share Pod ranges** | Clusters A and B both use `10.244.0.0/16` | Cannot route Pod-to-Pod directly without ambiguity |

Some architectures use NAT, VRF, or overlays to intentionally isolate overlapping address spaces. That can be valid **when networks are not treated as the same routing domain and have explicit translation**. However, never confuse this intentional design with "overlap never hurts."

### 7.4. Longest-Prefix Match Is Not a Cure-All for Overlap

In standard IP routing, a route with a more specific prefix normally takes precedence. However:

- The Service dataplane may intercept ClusterIPs before/outside standard route selection logic.
- A more specific `/24` route can hijack traffic meant for another Pod CIDR.
- The return path may differ from the forward path.
- NAT can mask source IPs and make one-way checks appear to pass while two-way communication fails.
- Policies, VPN client routing, and split tunneling also interfere.

**Do not fix overlap by adding ad-hoc static routes** without analyzing the entire dataplane and return path.

---

## 8. Three Packet Paths to Inspect Separately

### 8.1. Pod → Pod Same Node

```text
Pod A: 10.244.1.10
        |
        | veth / local networking
        v
Pod B: 10.244.1.11
```

The exact path depends on CNI, bridge/veth/eBPF, and network policies. It does not need to traverse an inter-node tunnel when both Pods are on the same node.

### 8.2. Pod → Pod Cross-Node

```text
Pod A: 10.244.1.10 / worker-a
        |
        | CNI route / encapsulation / routed VPC network
        v
Pod B: 10.244.2.10 / worker-b
```

Common implementations may use:

- **Overlay encapsulation:** VXLAN/Geneve or another tunnel over the node network.
- **Routed/native networking:** BGP routes, cloud routes, or native VPC Pod IPs.
- **eBPF dataplane:** optimized forwarding/policy combined with tunneling or native routing.

**Do not assume a cluster uses VXLAN**. A single CNI product can vary its path depending on cluster configuration.

### 8.3. Pod → Service → Backend Pod

```text
Client Pod
   |
   | DNS: api.demo.svc → 10.96.0.25
   v
Virtual ClusterIP: 10.96.0.25:80
   |
   | Service handling: select backend
   v
Backend Pod: 10.244.2.10:8080
```

The dataplane may apply address translation or specialized forwarding. The key point is that the Service CIDR serves the **virtual frontend**, while the Pod CIDR serves **backend endpoints**.

### 8.4. Pod → External Network

```mermaid
flowchart LR
    POD["Pod 10.244.1.10"] --> CNI["CNI routing / egress policy"]
    CNI --> NODE["Node 10.40.1.11"]
    NODE --> NAT{"SNAT/masquerade?"}
    NAT -->|"Yes"| OUT1["External sees node/egress IP"]
    NAT -->|"No"| ROUTE["External needs route back to Pod CIDR"]
    ROUTE --> OUT2["On-prem / VPN / public destination"]
    OUT1 --> OUT2
```

Options:

- **SNAT/masquerade:** external systems see the node IP or egress gateway IP, not necessarily the Pod IP.
- **No SNAT, routed Pod CIDR:** the external network must know the **return route** back to the Pod IP.
- **Cloud-native Pod IP:** Pod IPs may be routed directly inside the VPC via provider mechanisms.

Connectivity investigations must check the **source address actually seen by the destination**. A firewall opened only for the node subnet will not permit traffic keeping the Pod source IP if the design does not use SNAT.

### 8.5. Why Overlap Affects Each Path Differently

| Flow | Common Conflict |
| --- | --- |
| Pod → Pod | Two Pods/clusters share addresses or route to the wrong node |
| Pod → Service | ClusterIP falls inside an external destination range that needs access |
| Pod → external | External destination overlaps Pod CIDR or return route does not know Pod range |
| External → Pod | External network cannot route Pod CIDR or has an overlapping range |
| External → LoadBalancer Service | LB IP, routes/firewall/NAT; sometimes Service CIDR is not directly involved |
| DNS lookup | DNS resolver unreachable or domain resolved incorrectly; may be unrelated to CIDR |

Diagnose from the **actual path**, rather than looking for a single error behind every connection type.

---

## 9. Overlay CNI and VPC-Native: Two Addressing Strategies

### 9.1. Overlay with an Independent Pod Pool

Example:

```text
Node underlay: 10.40.0.0/16
Pod overlay:   10.244.0.0/16
Service CIDR:  10.96.0.0/16
```

Advantages/characteristics:

- CNI allocates Pod IPs from its own pool.
- Node-to-node traffic can use tunnel encapsulation over the infrastructure network.
- Logically decouples Pod addressing from node subnets.
- Requires accounting for post-encapsulation MTU, routes, firewalls, and egress NAT policies.

In this model, **never** let the overlay Pod pool overlap a routed corporate/VPN network if interconnection is needed.

### 9.2. Native Routed or VPC-Native

Conceptual example:

```text
VPC address plan: 10.40.0.0/16

Node A primary IP: 10.40.1.11
Pod A IP:          10.40.3.21
Pod B IP:          10.40.3.22
```

These IPs can be allocated by a cloud CNI from valid VPC subnets/secondary ranges. Account for:

- Usable subnet addresses after provider-reserved IPs.
- NIC/ENI secondary IP capacity or prefix delegation.
- Max Pods per node and node pool scaling capability.
- Route tables, security groups, firewalls, and network policies.
- Egress SNAT and addresses seen by external clients.
- Secondary CIDRs/ranges when expanding infrastructure.

**Do not create a second `10.40.0.0/16` overlay** overlapping an already-used VPC IPAM unless the architecture/CNI actively manages it properly. The distinction is **one shared allocation system** versus **two competing allocation systems**.

### 9.3. Comparison Table

| Question | Overlay Pod Pool | VPC-Native Pod IP |
| --- | --- | --- |
| Where do Pod IPs usually come from? | Logical CNI pool | Cloud subnets/VPC secondary ranges |
| Can Pod IPs share the VPC supernet? | No need | Yes, usually intentional |
| Do underlay routes need to see every Pod IP? | Not necessarily; tunnels carry traffic | Usually depends on VPC routing |
| Primary capacity concerns | Pod pool, per-node blocks, CNI IPAM | Subnet IPs, NIC prefixes/ENIs, node pools |
| MTU | Encapsulation can reduce payload MTU | Depends on underlay/provider |
| Egress SNAT | Depends on CNI/IP masquerade | Depends on CNI/cloud routes/policies |
| Checking `Node.spec.podCIDR` | Can be informative | May be empty or not reflect the real pool |

Do not pick an architecture just because "overlay easily avoids IP conflicts"; when connecting VPNs or other clusters, an overlay CIDR must still be planned if it will appear in routing paths.

---

## 10. Planning Before Cluster Creation

A solid IP plan should document at minimum:

| Attribute | What to Record |
| --- | --- |
| Cluster/environment | `dev`, `staging`, `production`, region/zone |
| CNI/IPAM | Name, mode, pool owner, network model |
| Node subnet/VPC | CIDR, parent/supernet, cloud resource, router owner |
| Pod pool(s) | IPv4/IPv6, per-node division, and expandability |
| Service pool(s) | IPv4/IPv6 ClusterIPs, DNS Service IP, and allocator |
| Egress source IP | Node IP, NAT gateway, egress gateway, or Pod IP |
| External dependencies | On-prem DBs, VPN, office, peering, partners, CI runners |
| Multi-cluster routes | Advertised CIDRs, translation/VRF when used |
| Capacity | Current nodes/Pods/Services, HPA peak, and headroom |
| Operations | IPAM owner, exhaustion/overlap monitoring |
| Lifecycle | When scaling or migrating, is cluster rebuild required? |

### 10.1. Prioritize Inventory Over Guessing "Free" Ranges

Before choosing CIDRs:

1. Gather existing VPCs/subnets, secondary IP ranges, and cloud-assigned CIDRs.
2. Gather route tables, BGP prefixes, site-to-site VPNs, and relevant network advertisements.
3. Gather on-prem, office, CI/CD runner, and partner network IP plans.
4. Gather Pod/Service pools of other clusters needing connectivity.
5. Check **aggregate prefixes** encompassing the new pools.
6. Propose new ranges with clear ownership, names, and future growth plans.
7. Obtain sign-off from network/platform owners.
8. Test bidirectional reachability and return routes in staging.

Without a reliable inventory, picking an arbitrary RFC1918 range is just **gambling on luck**.

### 10.2. Size Headroom for Growth

Suppose the plan is:

```text
Current nodes:       80
Future peak nodes:   180
Replacement/surge:   20
Per-node pool:       /24
```

Reserve at least roughly **200 `/24` blocks** under this allocation model. A `/16` has 256 blocks, leaving about 56 spare blocks arithmetically before accounting for IPAM reservations and CNI specifics.

If node counts could reach 400, a larger pool or different IPAM design is needed; do not simply raise `maxPods` expecting to fit more addresses into a CIDR.

### 10.3. Do Not Size Service Pools by Pod Count

If an application has 500 Pods behind a single Service, it normally consumes **one ClusterIP** for the IPv4 family (if a standard ClusterIP Service). Conversely, tens of thousands of Services can consume many Service IPs even with relatively few Pods.

Size the Service CIDR based on **Service/ClusterIP count**, dual-stack needs, reserved addresses, namespace/service growth, and cluster API features.

### 10.4. Separate Subnet Allocation from Routing Ownership

A range can be assigned in IPAM yet still be shadowed by another system's route. The IP plan must record **who advertises that range**, over which links, and whether source/destination addresses are NATted or preserved.

In environments sharing `10.0.0.0/8` as an aggregate route across sites, placing a Pod pool at `10.244.0.0/16` requires the organization to **explicitly carve out a sub-range and implement matching routes**, rather than checking a few `/24` subnets and assuming it is safe.

---

## 11. Bootstrap Parameters Related to Pod CIDR and Service CIDR

### 11.1. kubeadm and Bootstrap Flags

In kubeadm environments, you may encounter:

```yaml
apiVersion: kubeadm.k8s.io/v1beta4
kind: ClusterConfiguration
networking:
  podSubnet: 10.244.0.0/16
  serviceSubnet: 10.96.0.0/16
  dnsDomain: cluster.local
```

This is an **illustrative configuration snippet** for a compatible kubeadm API version, not a recommendation to use these ranges or a manifest to apply with `kubectl`.

Equivalent CLI flags in many guides:

```text
kubeadm init --pod-network-cidr=<POD_CIDR> \
             --service-cidr=<SERVICE_CIDR>
```

The lines above are a **syntax template**, not a command to run. Never run `kubeadm init` on an active cluster to "change ranges" or reinitialize the control plane.

### 11.2. API Server, Controller Manager, and CNI Must Agree

Related components may use settings such as:

| Component | Common Option / Resource | Meaning |
| --- | --- | --- |
| `kube-apiserver` | `--service-cluster-ip-range` | Service ClusterIP allocation range |
| `kube-controller-manager` | `--cluster-cidr`, `--allocate-node-cidrs`, and node mask flags when used | Allocates Pod CIDRs to nodes in some models |
| CNI/IPAM | Pool config, mode, CRDs/provider settings | Actually allocates Pod IPs and configures routes |
| CoreDNS/`kube-dns` | Service ClusterIP or DNS setup | Pod resolver |
| `kube-proxy`/eBPF dataplane | Service IPs/backends and traffic rules | Handles traffic to virtual Service IPs |
| Cloud provider networking | VPC/subnets, secondary ranges, routes | Native node/Pod addresses and external connectivity |

**No single flag guarantees changes across all layers.** For instance, having controller-manager assign node PodCIDRs while CNI uses a different pool can lead to broken routes or unreachable Pods depending on the CNI.

### 11.3. Managed Kubernetes May Not Expose These Flags

On managed clusters, providers may hide apiserver flags and manage Pod/Service CIDRs through cluster creation APIs, subnet configs, or CNI addons. How CIDRs can be modified and whether the Service IP range can expand depend on the product/version.

Do not assume from kubeadm docs that managed Kubernetes users can SSH into the control plane and edit `--service-cluster-ip-range`.

### 11.4. Changing CIDRs After a Cluster Is Running?

This is typically a **high-risk change**:

- Old Pod IPs and new Pod IPs may coexist.
- Node PodCIDR assignments, CNI IPAM/routes, and policies require synchronization.
- Existing Service IPs may be referenced by many Pods, CoreDNS, app configs, firewalls, or external clients.
- `Service.spec.clusterIP` largely cannot be changed arbitrarily on existing Services.
- New ClusterIPs/different allocators may conflict with legacy Services.
- Multi-cluster routes and NAT rules must be updated and tested.

Some newer APIs support managing multiple Service CIDRs under specific rules, but that does **not** mean every cluster can swap its entire Service IP range in place with zero downtime. If ranges were chosen incorrectly, consider **cluster migration / blue-green cluster**, rather than patching flags without an approved runbook.

---

## 12. Dual-Stack IPv4/IPv6: Plan Both Address Families

A dual-stack cluster can allocate Pod and Service IPs for both IPv4 and IPv6 when supported by the control plane, CNI, and provider.

Illustrative representation:

```text
Pod IPv4 pool:      10.244.0.0/16
Pod IPv6 pool:      fd12:3456:789a:1::/64
Service IPv4 pool:  10.96.0.0/16
Service IPv6 pool:  fd12:3456:789a:2::/112
```

These are **illustrative ranges only**, not prefixes allocated to an organization or guaranteed to work with every CNI. Actual IPv6 prefix sizes and subnet counts must follow provider/CNI requirements. Do not copy a `/112` as a Service pool if your API/provider does not support that structure.

### 12.1. `clusterIPs`, `ipFamilies`, and Policy

A dual-stack Service may be structured as:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: demo
spec:
  ipFamilyPolicy: PreferDualStack
  ipFamilies:
    - IPv4
    - IPv6
  selector:
    app: api
  ports:
    - port: 80
      targetPort: 8080
```

When the cluster supports dual-stack and the policy is satisfied, the API can allocate both IPv4 and IPv6 ClusterIPs. Do **not** assume every cluster has IPv6 or that the policy always creates two addresses if unsupported. Inspect actual `spec.clusterIPs`, `ipFamilies`, endpoints, and Pod addresses.

### 12.2. Overlap Is Checked Within the Same IP Family

IPv4 CIDRs and IPv6 CIDRs cannot overlap mathematically because they belong to different address families. However, two independently assigned IPv6 ULA prefixes can still collide when networks are interconnected.

IPv6 has a vast address space, yet still requires:

- Prefix ownership and region/cluster conventions.
- Routing/security groups/firewalls for IPv6.
- MTU, ICMPv6, and DNS AAAA records.
- Dual-stack service exposure, NAT64/DNS64 if required by design.
- Testing client IPv6 selection and actual return paths.

**Dual-stack does not fix IPv4 CIDR overlap**: clients can still use IPv4 if DNS/applications pick IPv4, and the IPv6 path must also be secured.

---

## 13. Multi-Cluster, VPN, Peering, and External Services

### 13.1. Two Clusters Using the Same Pod CIDR When Fully Isolated

If Cluster A and Cluster B **have no Pod-to-Pod routing path** and each has its own Services/DNS, they can use identical Pod IP ranges in two **isolated routing domains**, provided external access paths are unambiguously designed.

However, once you want to:

- Use multi-cluster service mesh with direct Pod routing.
- Peer VPCs between clusters.
- Connect VPNs so Pods directly call Pods in another cluster.
- Advertise Pod CIDRs over BGP.
- Migrate workloads to another cluster while keeping routing between them.

overlapping Pod CIDRs will cause conflicts. **Do not plan each cluster in isolation** if interconnection is on the roadmap.

### 13.2. Does Service CIDR Need to Be Unique Across Clusters?

If Service IPs remain strictly internal to each cluster, identical Service CIDRs can exist in independent clusters. However, if you want to route/resolve or forward **Service IPs directly across multi-cluster links**, overlap is a major risk.

Multi-cluster Service models can use DNS/service import and dedicated translation to map frontends per cluster, subject to specific product behavior. **Identical Service CIDRs do not create multi-cluster connectivity on their own.**

For systems requiring interconnection or shared VPNs, **prefer allocating non-overlapping ranges per an org-wide IP plan** unless the network is intentionally designed for isolation/translation.

### 13.3. Laptop VPNs Can Conflict with Pod or Service CIDRs

For example, a laptop connecting to a VPN receives a route:

```text
10.96.0.0/16 → corporate VPN
```

Inside the cluster, Service IPs also belong to `10.96.0.0/16`. If an employee connects through a tunnel/port-forward/proxy, destination conflicts can arise depending on the path. An in-Pod application calling `10.96.8.10` as a corporate destination can be affected by Service handling or conflicting routes.

Do not hack around it by adding host routes on the laptop while ignoring the conflict in the cluster. Determine whether traffic actually originates from the laptop, node, or Pod, and where the control-plane dataplane processes it.

### 13.4. Does Egress NAT Solve Every Conflict?

No. SNAT can mask the source Pod IP when calling external endpoints, but:

- It does not fix **destination IP** conflicts when an external destination falls inside a Service/Pod pool.
- It does not ensure external-to-Pod return traffic where direct connectivity is required.
- It does not resolve uniqueness between two Pod networks needing direct routing.
- It may cause audits/firewalls to see only the egress gateway IP instead of the Pod.
- It does not fix DNS or NetworkPolicy errors on its own.

NAT/VRF/translation can be a **valid architecture** when required, but it must be documented and tested bidirectionally.

---

## 14. Lab A — Inspecting Real Pod IPs, Node IPs, and ClusterIPs

> **Safe scope:** Start with **read-only** commands. You do not need direct host network access or CNI config edits. Commands touching nodes/`kube-system` may be restricted by RBAC; if unauthorized, note the limitation rather than bypassing policy.

### 14.1. Check Context and Permissions

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i list nodes
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i list services --all-namespaces
kubectl auth can-i list endpointslices.discovery.k8s.io --all-namespaces
```

Do not run `apply`, `patch`, or `delete` on production clusters without confirming cluster/namespace.

### 14.2. Inspect Pod and Node Addresses

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
```

Retrieve multiple Pod IPs if the cluster supports dual-stack:

```bash
kubectl get pods -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,POD:.metadata.name,NODE:.spec.nodeName,PRIMARY_IP:.status.podIP,POD_IPS:.status.podIPs[*].ip'
```

If `.status.podIPs` is missing or empty on a Pod, check the Pod's state and API version before concluding dual-stack is broken.

### 14.3. Inspect Per-Node Pod CIDR If Present

```bash
kubectl get nodes \
  -o custom-columns='NODE:.metadata.name,POD_CIDR:.spec.podCIDR,POD_CIDRS:.spec.podCIDRs'
```

Example values:

```text
NODE       POD_CIDR        POD_CIDRS
worker-a   10.244.1.0/24   [10.244.1.0/24]
worker-b   10.244.2.0/24   [10.244.2.0/24]
```

This is **illustrative output**, not real observed data. If the fields are empty on VPC-native or CNI-managed IPAM clusters, check CNI/provider configuration under granted permissions rather than assuming the network has no Pod pool.

### 14.4. Inspect Service ClusterIPs

```bash
kubectl get services -A -o wide

kubectl get services -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,TYPE:.spec.type,CLUSTER_IP:.spec.clusterIP,CLUSTER_IPS:.spec.clusterIPs'
```

Output may include:

```text
default      kubernetes       ClusterIP     10.96.0.1
kube-system  kube-dns         ClusterIP     10.96.0.10
```

These IPs are examples only. Do not assume DNS is always `10.96.0.10` or the Service allocator always uses `10.96.0.0/12`.

### 14.5. Read the `ServiceCIDR` API If Supported by the Cluster

Resource discovery:

```bash
kubectl api-resources | grep -i servicecidr
```

If `servicecidrs.networking.k8s.io` is present and RBAC permits:

```bash
kubectl get servicecidrs.networking.k8s.io
kubectl get servicecidrs.networking.k8s.io -o yaml
```

If the resource does not exist, that may be a version/feature/provider difference and does **not** mean the cluster lacks a Service CIDR. Consult cluster bootstrap/provider documentation verified by the network/platform team.

### 14.6. Read the ClusterIP of the `kubernetes` Service

```bash
kubectl -n default get service kubernetes -o wide

kubectl -n default get service kubernetes \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
```

The `kubernetes` Service is normally created by default to provide the internal API server endpoint. It is a good example of a Service IP, though that IP alone **cannot** deduce the prefix and full allocator range.

### 14.7. What Can and Cannot Be Concluded

After these commands, you can determine:

- Which addresses Pods receive and which nodes they run on.
- Which InternalIP/ExternalIP nodes advertise.
- Which Services have virtual ClusterIPs or are headless.
- Whether nodes carry per-node PodCIDRs.
- Whether the cluster exposes `ServiceCIDR` resources.

You **cannot** yet confirm with certainty:

- All IP pools CNI actually uses and unallocated blocks.
- Complete infrastructure route tables/VPCs/firewalls.
- Whether Pod egress traffic is SNATted or preserves IP.
- Whether any CIDR overlaps partner/VPN networks not listed.
- Capacity to add Nodes/Pods/Services under provider quotas.

To finalize a network plan, combine Kubernetes API observations with the **inventory managed by network/platform owners**.

---

## 15. Lab B — Creating a Small Pod/Service to Observe Address Layers

> **Run only on a test cluster.** This manifest creates a Namespace, a two-replica NGINX Deployment, and a ClusterIP Service. It neither creates nor alters CIDRs/nodes/CNI. If cluster admission requires non-root or an internal registry, swap in an approved image while keeping the exercise concept intact.

### 15.1. Check Permissions and Create the Namespace

```bash
kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps -n network-cidr-lab
kubectl auth can-i create services -n network-cidr-lab
kubectl auth can-i create pods -n network-cidr-lab

kubectl create namespace network-cidr-lab
```

If the namespace already exists with unknown ownership, **do not reuse and delete it**; pick another authorized lab namespace and update the name in manifests/commands.

### 15.2. File `network-cidr-demo.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cidr-web
  namespace: network-cidr-lab
  labels:
    app: cidr-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: cidr-web
  template:
    metadata:
      labels:
        app: cidr-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: cidr-web
  namespace: network-cidr-lab
spec:
  type: ClusterIP
  selector:
    app: cidr-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

The Service omits `spec.clusterIP` so the Kubernetes allocator picks an appropriate ClusterIP. Do not hard-code a fake Service IP into the lab file: allocation must come from the real cluster pool.

### 15.3. Dry-Run and Apply

```bash
kubectl apply --dry-run=client -f network-cidr-demo.yaml
kubectl apply --dry-run=server -f network-cidr-demo.yaml
kubectl apply -f network-cidr-demo.yaml

kubectl -n network-cidr-lab rollout status \
  deployment/cidr-web --timeout=180s

kubectl -n network-cidr-lab get deployments,pods,services -o wide
```

If Pods are not Ready, check `describe pod`, Pod Events, and image pull policy; do not assume a CIDR error merely because this lesson covers networking.

### 15.4. Read Pod IPs, Node IPs, and Service IP

```bash
kubectl -n network-cidr-lab get pods -l app=cidr-web -o wide

kubectl -n network-cidr-lab get service cidr-web \
  -o jsonpath='{.spec.clusterIP}{"\n"}'

kubectl -n network-cidr-lab get service cidr-web \
  -o jsonpath='{.spec.clusterIPs}{"\n"}'

kubectl get nodes -o wide
```

Fill out an observation table:

| Resource | Value to Fill In | Which Pool Does It Belong To? |
| --- | --- | --- |
| `cidr-web` Pod A | `________` | Pod IP/IPAM |
| `cidr-web` Pod B | `________` | Pod IP/IPAM |
| `cidr-web` Service | `________` | Service ClusterIP allocator |
| Node hosting Pod A | `________` | Node/VPC subnet |
| Node hosting Pod B | `________` | Node/VPC subnet |

Pods may land on the same node or different nodes depending on the scheduler/capacity. A two-replica Deployment **does not guarantee** Pods are spread evenly across nodes.

### 15.5. Inspect EndpointSlice

```bash
kubectl -n network-cidr-lab get endpointslices \
  -l kubernetes.io/service-name=cidr-web -o wide

kubectl -n network-cidr-lab get endpointslices \
  -l kubernetes.io/service-name=cidr-web -o yaml
```

The EndpointSlice normally lists **backend Pod IPs** once Pods match the selector and readiness. Compare the IPs in EndpointSlice against `kubectl get pods -o wide`.

This is an important illustration:

```text
Service ClusterIP  → virtual frontend
EndpointSlice IPs  → Pod backend addresses
```

If the EndpointSlice has no Ready endpoints, requests to the ClusterIP can fail even though the Service object holds a valid address.

### 15.6. Create a Client Pod to Test DNS/HTTP Inside the Cluster

```bash
kubectl -n network-cidr-lab run cidr-client \
  --image=busybox:1.36 --restart=Never \
  --command -- sleep 3600

kubectl -n network-cidr-lab wait \
  --for=condition=Ready pod/cidr-client --timeout=120s
```

Check DNS:

```bash
kubectl -n network-cidr-lab exec cidr-client -- \
  nslookup cidr-web.network-cidr-lab.svc.cluster.local
```

`cluster.local` is common, though not mandatory on every cluster. If the domain differs, try the short name within the same namespace:

```bash
kubectl -n network-cidr-lab exec cidr-client -- \
  nslookup cidr-web
```

Check HTTP:

```bash
kubectl -n network-cidr-lab exec cidr-client -- \
  wget -qO- http://cidr-web/
```

If HTTP returns the default NGINX page, Service DNS/dataplane and at least one backend are serving. This **does not prove the entire cluster is free of CIDR conflicts** with untested external networks.

### 15.7. Inspect the DNS Resolver Used by the Client

```bash
kubectl -n network-cidr-lab exec cidr-client -- \
  cat /etc/resolv.conf
```

Compare `nameserver` with the DNS Service ClusterIP (if readable) or the cluster's NodeLocal DNSCache architecture. Do not assume `nameserver` always equals `kube-dns.spec.clusterIP`.

### 15.8. Test Pod Replacement and IP Changes

Without breaking networking, you can scale the Deployment up by one replica in the lab (if quota allows) and observe:

```bash
kubectl -n network-cidr-lab scale deployment/cidr-web --replicas=3

kubectl -n network-cidr-lab rollout status deployment/cidr-web \
  --timeout=180s

kubectl -n network-cidr-lab get pods -l app=cidr-web -o wide
kubectl -n network-cidr-lab get service cidr-web -o wide
```

The new Pod receives an IP from IPAM; the Service's ClusterIP **stays the same**. If namespace/capacity is insufficient, the Pod may go `Pending`—check Events instead of assuming the IP pool is exhausted.

Afterward, scale replicas back down to 2:

```bash
kubectl -n network-cidr-lab scale deployment/cidr-web --replicas=2
```

---

## 16. Lab C — Checking CIDR Overlap Outside the Cluster Without Network Risk

A basic overlap check can be run on the **assigned IP plan** before creating a cluster. No node route or iptables commands are needed.

### 16.1. Reading CIDRs with Standard Python for Self-Checking

The snippet below is strictly an **offline calculation tool**; it does not connect to Kubernetes or modify network settings:

```python
from ipaddress import ip_network

exclusive_pools = {
    "office": "10.20.0.0/16",
    "vpn": "10.30.0.0/16",
    "node-subnet-pool": "10.40.0.0/16",
    "pod-overlay-A": "10.244.0.0/16",
    "service-A": "10.96.0.0/16",
    "pod-overlay-B": "10.245.0.0/16",
}

entries = [
    (name, ip_network(cidr, strict=True))
    for name, cidr in exclusive_pools.items()
]

for i, (name_a, net_a) in enumerate(entries):
    for name_b, net_b in entries[i + 1:]:
        if net_a.version == net_b.version and net_a.overlaps(net_b):
            print(f"OVERLAP: {name_a} {net_a} <> {name_b} {net_b}")
```

With the sample ranges above, the script should print no overlaps. If you change `service-A` to `10.244.128.0/17`, it will detect an overlap with `pod-overlay-A`.

**Limitations of the script:**

- Only put **allocation ranges that must remain independent** into `exclusive_pools`; do not include both a parent VPC and its intentional child subnets and treat that as an error.
- It does not check route tables, BGP advertisements, NAT, VRF, or DNS.
- It cannot know subnets already allocated to cloud providers, partners, or other clusters if the inventory is incomplete.
- It does not verify that CIDRs are large enough for future Pod/Service counts.
- It does not replace sign-off from network/IPAM owners.

### 16.2. Checking by Hand Without Tools

Example A:

```text
10.96.0.0/16
10.96.8.0/21
```

The second range shares the first two octets and lies within `/16`, so they overlap.

Example B:

```text
10.244.0.0/16
10.245.0.0/16
```

The second octet differs and `/16` covers the first two octets, so there is no overlap.

Example C:

```text
10.244.0.0/15
10.245.0.0/16
```

`/15` spans `10.244.0.0` through `10.245.255.255`, so they **do overlap**. Do not assume two ranges are disjoint just because the strings look different.

### 16.3. Computing Exact Prefix Boundaries

CIDRs must be expressed on their proper network boundaries. Example:

```text
10.96.8.0/21  → valid network boundary
10.96.9.0/21  → address inside the same /21, not the network address
```

Some libraries with `strict=False` normalize `10.96.9.0/21` to `10.96.8.0/21`. When designing IPAM, enforce `strict=True` or equivalent validation to avoid allocations based on non-standard notation.

---

## 17. Distinguishing Overlap from IP Exhaustion

**CIDR overlap** and **IP exhaustion** can both cause networking failures, yet their causes are fundamentally different.

### 17.1. What Is IP Exhaustion?

CNI/IPAM has no valid addresses left to assign to new Pods in the corresponding pool/subnet.

Causes:

- Pod pool is too small.
- Per-node IP blocks have all been assigned.
- VPC subnet ran out of usable addresses.
- Node hit NIC/ENI, secondary IP, or prefix delegation limits.
- CNI IPAM leak left addresses unreleased.
- HPA/Jobs burst-created more Pods than anticipated.
- Secondary network pool or reserved block ran out of capacity.
- Node lifecycle / rolling node replacement requires incoming IPs before reclaiming old ones.

### 17.2. Address Exhaustion Can Appear After Scheduling

A Pod may already be **assigned a node** by the scheduler because resource requests fit, yet CNI fails to allocate an IP during sandbox creation.

Typical related symptoms:

```text
Pod phase: Pending
Pod event: FailedCreatePodSandBox / CNI failed to allocate IP
Pod nodeName: already assigned
```

This is an **illustrative pattern**, not an identical message from every CNI. Here the issue sits at **post-scheduling network setup/IPAM**, unlike `FailedScheduling: Insufficient cpu`.

### 17.3. Running Out of Service IPs Differs from Running Out of Pod IPs

A cluster may still have plenty of Pod IPs while the Service IP allocator has no free ClusterIPs for new Services; the API server may reject creating Services/ClusterIPs.

Conversely, a spacious Service IP pool cannot help CNI create new Pods when Node/VPC subnets run out of addresses. Both pools need separate monitoring alongside cloud quotas.

### 17.4. Comparison Table

| Issue | Common Signal | Layer to Address |
| --- | --- | --- |
| Pod unscheduled due to CPU/memory | `FailedScheduling`, `.spec.nodeName` empty | Scheduler/capacity |
| Pod assigned to node, CNI cannot allocate IP | `FailedCreatePodSandBox`, CNI IPAM error | Kubelet/CNI/subnet |
| ClusterIP allocation fails | API Service create/update error | Service allocator/API |
| Pod has IP but calls wrong destination | Routing, CIDR conflict, NAT/policy | CNI, infrastructure, Service dataplane |
| Pod DNS fails to resolve | Resolver/CoreDNS/NetworkPolicy | DNS/network |
| Service has no backends | Empty/unready EndpointSlice | Service selector, readiness |
| Cross-node Pod-to-Pod fails | Tunnel/BGP/routes/MTU/firewall | CNI/underlay |
| Pod-to-external fails | Destination overlap, egress NAT, firewall, return route | CNI/infrastructure |

Never stop at "the network is broken." Identify **which layer failed**.

---

## 18. Step-by-Step CIDR and Routing Troubleshooting

### 18.1. Step 1 — Identify Source, Destination, and Behavior

Record:

```text
Source: Pod name/namespace/node/Pod IP
Destination: DNS name or IP:port
Protocol: TCP/UDP/ICMP
Timing: at Pod creation, after scaling, or after VPN connection?
Error: DNS timeout, connection timeout, refused, reset, HTTP 5xx?
Scope: same-node, cross-node, internal Service, external?
```

A failed DNS lookup and a TCP connection timeout are **not synonymous**.

### 18.2. Step 2 — Inspect API Objects

```bash
kubectl get pods -A -o wide
kubectl get svc -A -o wide
kubectl get nodes -o wide

kubectl -n network-cidr-lab describe pod cidr-client

kubectl -n network-cidr-lab get endpointslices \
  -l kubernetes.io/service-name=cidr-web -o yaml

kubectl -n network-cidr-lab get events \
  --sort-by=.lastTimestamp
```

Use Pods in the relevant namespace if investigating production under granted permissions. Do not delete Pods to "reset networking" before capturing Events and logs.

### 18.3. Step 3 — Test Three Independent Paths

From a client Pod with suitable tools:

```bash
# Resolver and Service name
kubectl -n network-cidr-lab exec cidr-client -- \
  nslookup cidr-web

# ClusterIP Service HTTP
kubectl -n network-cidr-lab exec cidr-client -- \
  wget -qO- http://cidr-web/

# DNS resolver config
kubectl -n network-cidr-lab exec cidr-client -- \
  cat /etc/resolv.conf
```

To test **direct Pod IP**, fetch an actual Pod IP from `get pods -o wide` and test HTTP to `<POD_IP>:80` if NetworkPolicy allows:

```text
http://<POD_IP>:80/
```

Comparison method:

- Pod IP works but Service IP fails → suspect Service selector/EndpointSlice/dataplane.
- Service IP works but DNS name fails → suspect DNS/resolver/search path.
- Same-node works but cross-node fails → suspect cross-node CNI routes/tunnels/firewalls/MTU.
- All internal paths work, on-prem destination fails → suspect egress routing/NAT/overlap/firewall/return path.

These are **layer-isolation hints**, not proof of a single root cause.

### 18.4. Step 4 — Inspect Routes from the Right Network Namespace

In an approved debug image, you can run:

```text
ip addr
ip route
ip route get <DESTINATION_IP>
```

Do not assume BusyBox/nginx images include `ip` or `tcpdump`. When using `kubectl debug`/ephemeral containers to inspect network namespaces, ensure proper permissions, approved images, and Pod Security compliance; do **not** spin up privileged `hostNetwork` Pods on production without authorization.

Routes inside the Pod, on the node, and on the infrastructure **may differ**; `ip route` inside a Pod is no substitute for VPC/VPN/remote network route tables.

### 18.5. Step 5 — Check Source Address After NAT

If a Pod calls an on-prem database:

1. Verify which IP the DB/firewall logs see.
2. Compare it with the Pod IP, node IP, or egress gateway.
3. Check whether the destination IP overlaps Pod/Service CIDRs.
4. Check return paths and firewalls in both directions.
5. Inspect NAT/session policies, route advertisements, and DNS.
6. If packet capture is required, scope it narrowly and use approved tooling.

An outbound packet carrying source `10.40.1.11` instead of `10.244.1.10` may be **intentional SNAT**; do not treat it as an error if the design requires masquerading.

### 18.6. Step 6 — Conclude with Evidence

Document at minimum:

- IPs and CIDRs on both ends.
- Source Pod's node and namespace.
- Service ClusterIP and backend EndpointSlice.
- DNS lookup results.
- Route/NAT/firewall evidence.
- CNI/IPAM/scheduler Events if Pods are not running yet.
- Relevant config/provider/versions.
- Last change prior to incident onset.

Do not manually edit CNI ConfigMaps, routes, or `kube-proxy` rules before identifying ownership and impact.

---

## 19. Common Misconfigurations and Misconceptions

**"Pod CIDR must always lie completely outside the VPC CIDR."**  
Inaccurate for **VPC-native CNIs**, where Pod IPs are managed within VPC/secondary ranges. For independent overlays, avoid pools matching routed networks. The general rule is consistent IPAM and routing without independent duplicate allocations.

**"Node IP, Pod IP, and ClusterIP only differ in what we call them."**  
False. These are three address groups with different lifecycles, ownership, and traffic handling.

**"Service CIDR = NodePort range."**  
False. Service CIDR holds virtual IPs; NodePort range holds **port numbers**, such as `30000–32767` in many clusters, which can be configured differently.

**"A new Pod getting an IP outside `Node.spec.podCIDR` means CNI is broken."**  
Insufficient evidence. Some CNIs allocate IPs from other pools or the VPC and do not rely on that field.

**"Just running `kubectl get pods -o wide` tells you the cluster CIDR."**  
False. Observed Pod IPs are only currently assigned addresses, not the full pool or mask.

**"Once a Service has a ClusterIP, it definitely receives requests."**  
False. DNS, Service dataplane, EndpointSlice, NetworkPolicy, and readiness can all affect traffic.

**"Every Service has one ClusterIP."**  
False for headless/ExternalName Services; dual-stack Services can have multiple ClusterIPs across IP families.

**"Picking `10.244.0.0/16` is safe because tutorials use it."**  
False if corporate VPNs, on-prem networks, or other clusters already use it, or if the CNI/provider requires otherwise.

**"Two CIDRs with different digits never overlap."**  
False. `10.244.0.0/15` and `10.245.0.0/16` overlap.

**"A child subnet inside a VPC supernet is always a conflict."**  
False. Intentional child subnets are how VPCs are partitioned. Conflicts arise when two independent allocators/routes contend for the same addresses.

**"If Pods can reach the Internet, there are no IP conflicts."**  
False. Egress SNAT can enable Internet access while an on-prem subnet overlapping the Pod/Service range remains unreachable.

**"NetworkPolicy can fix two networks using overlapping CIDRs."**  
False. NetworkPolicy controls allowed traffic; it does not create address uniqueness or fix ambiguous routing.

**"Adding one static route fixes any overlap."**  
False. Service interception, return paths, NAT, and overlapping address domains still need analysis.

**"A Pod CIDR with 65,536 addresses lets a cluster run 65,536 Pods."**  
False. IPAM blocks, reserved addresses, `maxPods`, resource/node limits, and operational headroom make usable capacity differ from raw arithmetic.

**"To change the Pod CIDR, patch `Node.spec.podCIDR`."**  
Not a valid runbook. Controllers/CNI/IPAM/routes and running Pods must all coordinate; manual edits can cause severe disruption.

**"Service IPs can be routed from the office into the cluster like a regular VPC address."**  
Not by default. ClusterIPs are usually internal virtual addresses; for external access use Gateway/Ingress, LoadBalancer, private connectivity, or an appropriate mechanism.

**"Dual-stack solves IPv4 CIDR overlap automatically."**  
False. Clients may still select IPv4, and dual-stack brings its own IPv6 requirements.

**"Connecting two clusters with the same CIDR only requires changing DNS."**  
Insufficient if direct IP routing is needed. Address translation, network isolation, or re-IP/migration may be required.

---

## 20. Real-World Architectural Scenarios

### 20.1. Scenario A — New Cluster Connecting to an On-Prem Database

**Information:**

```text
On-prem DB subnet:     10.96.8.0/24
Proposed Pod overlay:  10.244.0.0/16
Proposed Service CIDR: 10.96.0.0/16
Node VPC:              10.40.0.0/16
```

**Problem:** The Service CIDR encompasses the DB subnet. When Pods try to call `10.96.8.20`, the destination risks colliding with virtual Service addressing/dataplane interception.

**Proper design:** Change the Service pool **before cluster creation** to a range assigned by the organization and verified conflict-free from IPAM inventory; test routing/NAT/firewalls bidirectionally. Never assume an IP is "safe just because no ClusterIP is using it yet" when the range is reserved for the Service allocator.

### 20.2. Scenario B — Scaling a Managed Cluster, Pods Stuck Pending

**Information:**

```text
Node CPU/memory still available
CNI uses VPC-native Pod IPs
Subnet has very few usable IPs left
```

**Symptom:** Pods are assigned nodes but hit `FailedCreatePodSandBox`, with CNI reporting IP allocation errors.

**Resolution path:** Cross-check CNI logs per procedure, available IPs in cloud subnets, NIC limits/prefix delegation, and node pool design. Additional subnets/secondary ranges or node pool migration per provider guidance may be needed. Do **not** alter the Service CIDR to fix Pod IP exhaustion.

### 20.3. Scenario C — Two Clusters Need Direct Pod Connectivity

**Information:**

```text
Cluster A Pod pool: 10.244.0.0/16
Cluster B Pod pool: 10.244.0.0/16
```

**Problem:** Advertising both Pod CIDRs into the same routing domain makes destination `10.244.1.5` ambiguous between Cluster A and Cluster B.

**Resolution path:** Plan unique pools, or design explicit translation/VRF/mesh contracts. For already-running clusters, evaluate cluster migration or multi-cluster networking technologies instead of hand-editing routes.

### 20.4. Scenario D — ClusterIP Test Succeeds, On-Prem DB Times Out

**Symptom:** Pods reach internal Services normally. Calling DB `172.20.20.15:5432` times out.

**Do not conclude:** "CNI is definitely fine so the DB must be down."

**What to check:** Actual Pod egress source after NAT, node gateways, VPC/VPN routes, firewalls, DB listen/bind, return path, DNS resolution, NetworkPolicy, and destination CIDR conflicts. A cluster with healthy internal Services can still have broken egress routing to on-prem.

### 20.5. Scenario E — Changed Pod Pool in Git, Old Pods Keep Old IPs

**Explanation:** Pod IPs are bound to each Pod's network sandbox and do not change automatically en masse when editing a CNI config file. Changing pools requires coordinating IPAM, node routing, deployment replacements, health checks, active connections, and rollback.

**Runbook:** Check whether your CNI/provider supports pool migration; if unclear, evaluate a blue-green cluster with the new network plan. Never mass-delete stateful Pods just to force IP changes.

### 20.6. Scenario F — Dual-Stack Cluster, Yet Service Only Gets IPv4

**Symptom:** Pods have v4/v6 `podIPs`, while Service `clusterIPs` only has one IPv4 address.

**What to check:** `ipFamilyPolicy`, `ipFamilies`, cluster dual-stack API support, allocator ranges, provider/CNI readiness, and Service lifecycle. Do not assume dual-stack Pods force every Service to allocate an IPv6 ClusterIP.

---

## 21. Design and Change Management Checklist

### 21.1. Before Creating a Cluster

| Item | Verification |
| --- | --- |
| **IPAM ownership** | Who approves node/Pod/Service ranges? |
| **Network model** | Overlay, routed, VPC-native, or multi-interface? |
| **Node subnets** | Parent VPC/VLAN, AZ/region, usable IPs, and growth |
| **Pod pool(s)** | CNI IPAM, per-node blocks, `maxPods`, native/overlay |
| **Service pool(s)** | ClusterIP allocator, DNS IP, service count, dual-stack |
| **RFC1918 conflicts** | Any overlap with VPC/VPN/on-prem/partner/CI? |
| **Aggregated routes** | Does any `10/8` or other prefix encompass the new pool? |
| **Other clusters** | Is direct inter-cluster Pod IP routing / Service mesh needed? |
| **NAT/egress** | Will external targets see Pod IP, node IP, or egress IP? |
| **Capacity** | Peak Nodes/Pods/Services, replacement surge, headroom |
| **Security** | Firewalls, NetworkPolicy, RBAC, segmentation, IPAM access |
| **DNS** | Cluster domain, CoreDNS/NodeLocal, search paths |
| **Operations** | CNI/IPAM exhaustion alerts, observability, and runbooks |
| **Migration** | If pools fill up or overlap, is the plan cluster replacement or extension? |

### 21.2. During Deployment

1. Confirm cluster bootstrap/provider/CNI settings match **one unified IP plan**.
2. Verify there are no duplicate IP allocations or conflicting route advertisements.
3. Deploy a small test workload across at least two nodes if cross-node testing is needed.
4. Test Service DNS and Service HTTP, not just Pod IPs.
5. Test Pod-to-Pod (same/cross-node), Service-to-backend, and Pod-to-external.
6. Verify return paths to systems communicating with Pod IPs.
7. Verify egress NAT policies, non-masquerade destinations, and firewalls.
8. Measure MTU/paths if overlay/VPN encapsulation is present.
9. Test a modest scale-up to see IPAM allocate new IPs without exhausting shared clusters.
10. Record route/IPAM owners, cluster versions, and test results.

### 21.3. During Operations

- Monitor allocated/remaining Pod IPs, available subnet IPs, and CNI allocation failures.
- Monitor the Service allocator if the cluster exposes metrics/APIs.
- Monitor Pod sandbox creation errors, DNS error rates, and Service endpoint health.
- Track route advertisement/NAT/firewall changes when connecting VPNs/VPCs.
- Keep IP inventories synchronized when adding clusters, subnets, node pools, or regions.
- Record root causes and impact when encountering `Pending`, `FailedCreatePodSandBox`, timeouts, or destination misrouting.
- Plan capacity/migrations well before pools approach exhaustion.

### 21.4. When Overlap Is Discovered in a Running Cluster

**Do not:**

- Arbitrarily patch network flags on the control plane.
- Manually delete CNI CRDs/IPAM allocations.
- Change node PodCIDR without understanding CNI ownership.
- Hand-edit `kube-proxy`/eBPF rules to patch around a specific target.
- Delete PVCs/stateful Deployments just to "clean up addresses."
- Disable NetworkPolicy/RBAC/admission for quick debugging.

**Do:**

1. Identify the exact two ranges and their intersection.
2. Determine whether the two allocation/routing systems truly share the same routing domain.
3. Document impact by traffic flow, source NAT, and return path.
4. Determine whether pools can change via supported configuration or require migration.
5. Coordinate networking, platform, security, and application owners.
6. Test the new design in staging with matching topology.
7. Prepare a change window, rollback/fail-forward plan, and observability.
8. Execute through approved change processes and verify end-to-end bidirectionally.

---

## 22. Thought-Practice Exercises

### Exercise 1 — Pod CIDR vs. Service CIDR

Given:

```text
Pod pool:     10.244.0.0/16
Service pool: 10.96.0.0/16
Node subnet:  10.40.1.0/24
```

**Question:** A new Pod gets `10.244.1.5`, and a Service gets `10.96.0.25`. Which IP belongs to the Pod, and which is the virtual frontend?  
**Hint:** Pod IP is the backend/end-host Pod address; ClusterIP is the Service frontend, while nodes use IPs from the infrastructure subnet.

### Exercise 2 — Overlapping Child Subnet

```text
Service CIDR: 10.96.0.0/16
VPN range:    10.96.128.0/17
```

**Question:** Do the two ranges overlap?  
**Hint:** Yes, `/17` lies inside `/16`.

### Exercise 3 — Two Similar-Looking CIDRs

```text
A: 10.244.0.0/16
B: 10.245.0.0/16
```

**Question:** Do they overlap?  
**Hint:** No, because the `/16` prefix fixes the first two octets.

### Exercise 4 — How Many `/24`s Are in a `/16`?

**Hint:** \(2^{24-16}=256\) `/24` blocks. Actual Pod capacity is lower than raw addresses due to IPAM/policy/node constraints.

### Exercise 5 — 300 Nodes with Per-Node `/24` Allocation

You need 300 node blocks, and CNI assigns one `/24` per node.

**Question:** Is one `/16` enough?  
**Hint:** No, it has only 256 blocks. A larger network or different IPAM architecture is required, along with headroom and overlap checks.

### Exercise 6 — VPC-Native CNI

Pod IP `10.40.3.21`, node IP `10.40.1.11`, VPC supernet `10.40.0.0/16`.

**Question:** Is this definitely a conflict?  
**Hint:** No. Pods and nodes can share a provider-managed VPC address plan. Ensure unique IPs and proper subnets/routes.

### Exercise 7 — Pod-to-Service Works, Pod-to-DB Times Out

Internal Services work, while the on-prem DB does not respond.

**Question:** What are the first three groups of data to collect?  
**Hint:** Destination/route/actual NAT source; firewall and return path; CIDR overlap plus DNS/NetworkPolicy state.

### Exercise 8 — New Pod Pending While Nodes Have Free CPU

The Pod is already assigned to a node, and Events report CNI failed to allocate an IP.

**Question:** Is this `FailedScheduling` due to CPU?  
**Hint:** No; check IPAM/subnet/NIC limits after scheduling.

### Exercise 9 — Service Has No Endpoints

A Service has `10.96.0.25`, yet its EndpointSlice has no Ready backends.

**Question:** Is the CIDR definitely wrong?  
**Hint:** No. Inspect selectors, Pod readiness, and the endpoint controller.

### Exercise 10 — Node Subnets Inside a VPC

```text
VPC:      10.40.0.0/16
Subnet A: 10.40.1.0/24
Subnet B: 10.40.2.0/24
```

**Question:** Does parent/subnet overlap mean duplicate IP assignments?  
**Hint:** No; subnets A/B are distinct child blocks under the same VPC parent.

### Exercise 11 — Two Clusters with Identical Pod CIDRs

Clusters A and B both use `10.244.0.0/16` and are preparing a direct cross-cluster mesh.

**Question:** What is the primary risk?  
**Hint:** Routing cannot distinguish destination addresses; unique Pod pools or explicit translation/segmentation is required.

### Exercise 12 — IPv6 Missing from Service

Pods have IPv4 and IPv6, while the Service has only IPv4.

**Question:** What should be checked?  
**Hint:** Dual-stack API/provider/CNI support, `ipFamilyPolicy`, `ipFamilies`, cluster allocator ranges, and Service lifecycle.

### Exercise 13 — DNS ClusterIP

Pod `/etc/resolv.conf` points to a local cache address instead of the `kube-dns` ClusterIP.

**Question:** Is `kube-dns` necessarily broken?  
**Hint:** No. The cluster may use NodeLocal DNSCache or another resolver path.

### Exercise 14 — Out of Service IPs While Pods Still Have IPs

The API reports it cannot allocate ClusterIPs, yet Pods still start normally.

**Question:** Which pool needs attention?  
**Hint:** Investigate the Service allocator, not Pod IPAM; expansion options depend on version/provider.

### Exercise 15 — SNAT Makes a Request Succeed

An overlay Pod uses `10.244.1.10`, and the external service sees `10.40.1.11`.

**Question:** What is happening, and does it prove no CIDRs overlap?  
**Hint:** Likely SNAT/masquerade; it does not prove other destination/return paths lack conflicts.

### Exercise 16 — Attempting to Change Service CIDR via `kubectl patch svc`

A team plans to change ClusterIPs on thousands of Services to avoid a VPN conflict.

**Question:** Is this a normal safe operation?  
**Hint:** No. Service IP allocation and lifecycle must follow API/version/provider support and a cluster-wide migration plan rather than arbitrarily patching individual ClusterIPs.

### Exercise 17 — Picking Addresses from a Tutorial

A learner plans to use `10.244.0.0/16` because a CNI example uses it.

**Question:** What must be checked first?  
**Hint:** Inventory of VPC/office/VPN/partner/other clusters, aggregate routes, CNI pool owner, future connectivity, and capacity.

### Exercise 18 — A Pod Without `.spec.nodeName`

A Pod is Pending and the scheduler reports insufficient memory, with no Node selected.

**Question:** Has it reached the CNI Pod IP allocation step yet?  
**Hint:** Not in the normal sequence; resolve scheduling requests/allocatable resources before diagnosing IPAM.

---

## 23. Summary and Recall Workflow

### 23.1. Summary Table

| Concept | Key Takeaway |
| --- | --- |
| **Pod IP** | Pod's IP assigned by CNI/IPAM/provider; can change when Pod is replaced |
| **Pod CIDR / Pod pool** | One or more ranges reserved for Pods; not necessarily a single `Node.spec.podCIDR` |
| **Service CIDR** | Range allocating virtual ClusterIPs, distinct from the Pod pool |
| **Node/VPC CIDR** | Infrastructure underlay addresses; may include Pod IPs with native networking |
| **CNI** | Sets up Pod networking and IPAM/routes per plugin |
| **Service dataplane** | Forwards traffic destined for ClusterIP to eligible backend Pods |
| **Overlay** | Logical independent Pod pool, possibly tunneled over node underlay |
| **VPC-native** | Pod IPs allocated from the VPC addressing system |
| **CIDR overlap** | Shared IPs; dangerous when independent pools/routes must interact without translation |
| **Valid child subnet** | Parent VPC and child subnet overlap mathematically, yet are not an error when managed by the same IPAM |
| **IP exhaustion** | Out of addresses for Pods/Services, distinct from conflicts |
| **SNAT** | Translates source IP on egress; does not fix destination conflicts on its own |
| **Dual-stack** | Requires planning both IPv4/IPv6 and full-stack support |
| **Multi-cluster** | If Pod IP/Service IP need direct reachability, prefer unique ranges or intentional translation |
| **CIDR migration** | Usually complex; requires runbook/provider support or cluster replacement |

### 23.2. Decision Workflow

```text
1. Choose network model: overlay or VPC-native?
2. Collect inventory of VPC/subnets, VPNs, offices, on-prem, partners, multi-cluster
3. Distinguish parent supernets from pools that truly must stay independent
4. Choose node/pod/service ranges aligned with IPAM and route ownership
5. Calculate node counts, Pod blocks, Service counts, and headroom
6. Check mathematical overlap and relevant aggregate routes
7. Verify flags/API/CNI/provider support the chosen address plan
8. Provision cluster/lab and verify Pods, Services, DNS, EndpointSlices
9. Test Pod↔Pod, Pod→Service, Pod→external, and return paths
10. Monitor IPAM, CIDR growth, NAT, NetworkPolicy, and VPN route changes
```

**Conclusion:** Kubernetes has at least two distinct application addressing functions: **Pod IP** is the endpoint address allocated by CNI, while **ClusterIP** is the virtual address allocated by the Service allocator. **Node IP** belongs to the infrastructure network; in overlays, the Pod pool is typically separated from the underlay, whereas in VPC-native setups Pod IPs can reside inside the same VPC address plan. There is no mechanical rule like "every nested CIDR is a bug": what must be avoided is **independent allocation or routing to the same IP space without an explicit design**. To operate clusters safely, plan addresses alongside network/platform owners, size headroom, test packet paths **bidirectionally**, separate exhaustion from overlap, and treat any CIDR change on a running cluster as a major infrastructure change.

### References

- [Kubernetes Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — Cluster networking model.
- [Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Overview of Services, Ingress/Gateway, and networking.
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, headless, NodePort, and LoadBalancer.
- [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/) — Service dataplanes and virtual IPs.
- [Network Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/) — CNI and Pod networking.
- [Cluster Networking with kubeadm](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm/) — Bootstrap and CNI requirements.
- [Dual-stack Networking](https://kubernetes.io/docs/concepts/services-networking/dual-stack/) — IPv4/IPv6 Pods, Services, and policies.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — Backend IPs per Service.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — Service DNS and Pod DNS.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Traffic policies, not a replacement for IP routing.
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918) — Private IPv4 address space.
- [RFC 4632](https://www.rfc-editor.org/rfc/rfc4632) — CIDR and route aggregation.
- [RFC 6598](https://www.rfc-editor.org/rfc/rfc6598) — Shared address space `100.64.0.0/10`.
