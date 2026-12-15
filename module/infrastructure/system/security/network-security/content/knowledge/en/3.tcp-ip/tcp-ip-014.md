# Network Namespaces in TCP/IP and Network Security

On Linux, multiple applications can run on the same kernel while needing to see completely different network environments. For instance, two containers might both bind TCP port `8080`, a group of workloads might be restricted to talking only with one another, or an engineer might build a test network without altering the live system's routing table. A **network namespace** is the kernel-level mechanism that creates such isolated network views.

Rather than merely assigning different IP addresses to two processes, a network namespace separates objects of the Linux network stack: interfaces, IPs, routes, neighbor tables, listening ports, and a substantial portion of firewall state. Each namespace operates as a **logically independent TCP/IP stack**; for traffic to flow between namespaces, administrators must create links and appropriate policies.

Within module **SECURITY_NETWORK_SECURITY**, understanding network namespaces helps analyze network segmentation, firewalls, IDS/IPS, VPNs, DNS, container networking, cloud infrastructure, and how packets cross trust boundaries. However, a namespace is an **isolation mechanism**, not a complete security boundary against privileged actors or misconfiguration.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a network namespace is and distinguish it from a process, host, VLAN, VRF, and container.
2. Identify which TCP/IP components are separated per namespace and which are not automatically separated.
3. Trace packet paths across `veth` pairs, Linux bridges, routes, and firewalls.
4. Create a two-namespace lab setup, verify connectivity, inspect settings, and clean up safely.
5. Analyze security limitations, privileges, and ways workloads can communicate outside a namespace.
6. Choose control enforcement points and collect evidence when investigating container connectivity issues.

## 1. What Is a Network Namespace?

Linux supports multiple namespace types so processes see distinct resource sets. A **network namespace** partitions the network stack: processes in namespace A see interfaces, addresses, routes, sockets, and network rules belonging to namespace A; processes in namespace B see those of B.

Each Linux process belongs to one network namespace at a time. Processes in the same namespace share that network environment. At boot, processes normally reside in the host's default network namespace (also called the *initial network namespace*). New namespaces can be created and processes executed inside them via tools like `ip netns` or Linux APIs.

### Simple Visualization

```mermaid
flowchart TB
    subgraph H["Same Linux kernel / host"]
        subgraph N1["Network namespace A"]
            P1["Process A"]
            S1["lo, IP A, socket A"]
            R1["Routes, neighbors, firewall A"]
            P1 --> S1 --> R1
        end
        subgraph N2["Network namespace B"]
            P2["Process B"]
            S2["lo, IP B, socket B"]
            R2["Routes, neighbors, firewall B"]
            P2 --> S2 --> R2
        end
        subgraph NH["Host network namespace"]
            IF["Host interfaces / bridge"]
            RH["Host routes and policies"]
        end
    end
    R1 <-->|"veth or configured link"| IF
    IF <-->|"veth or configured link"| R2
    IF --- RH
```

The diagram shows the **logical organization** of network objects. The kernel remains shared, and links between namespaces do not exist automatically just because namespaces were created.

Key properties to remember:

- Two processes in different namespaces can both bind `0.0.0.0:8080` without port collision, provided there is no collision within each namespace.
- `127.0.0.1` loops back only within the current namespace's stack. A process in A cannot reach a service bound only to `127.0.0.1` in B by connecting to `127.0.0.1` from A.
- A normal network interface resides in **one network namespace at a time**. Interfaces can be moved into another namespace, or namespaces can be connected via `veth` pairs.
- A new namespace typically has an `lo` interface that starts down and must be brought up; it has no automatic Internet egress, default route, or working DNS.
- Sharing the same kernel means kernel vulnerabilities, overly broad privileges, or namespace manipulation rights can weaken isolation boundaries.

## 2. Which TCP/IP Objects Are Isolated?

| Object | Inside a Network Namespace | Operational and Security Implications |
| --- | --- | --- |
| Network interfaces | Each namespace sees only interfaces attached to it, including `lo`, `veth`, or moved physical NICs. | Interfaces in other namespaces are not visible via normal interface listings. |
| IPv4/IPv6 addresses | Bound to interfaces inside that namespace. | Two namespaces can even use identical IP ranges if connectivity is designed accordingly. |
| Routing & policy routing tables | Each namespace has its own routes and routing rules. | Host routes do not automatically appear inside a new namespace. |
| Neighbor cache | ARP (IPv4) and Neighbor Discovery (IPv6) are scoped to that network context. | MAC/IP analysis must run in the exact namespace. |
| TCP/UDP sockets & listeners | Sockets belong to the network context where created; bind/port scopes are per-namespace. | `ss -lntup` must run inside the right namespace to observe services. |
| Loopback interface | Each namespace has its own `lo`. | A's `localhost` differs from B's `localhost`. |
| Firewall/netfilter | Many tables, chains, conntrack state, and rules are maintained per namespace. | Policies inside the namespace and on the host/bridge can affect different segments of the path. |
| Other TCP/IP state | Many `net.*` sysctls, protocol settings, and tunnel devices are namespace-scoped. | Verify individual sysctls/devices rather than assuming every parameter is independent. |
| Process/PID, filesystem, user identity | **Not isolated by network namespaces alone.** | Require PID, mount, user namespaces, cgroups, and other protections per deployment model. |
| Config files like `/etc/resolv.conf` | Filesystem objects; not automatically separated just by creating a netns. | DNS may be misconfigured if apps share a common resolver file. |

When inspecting `/proc/<PID>/ns/net`, processes in the same network namespace share the same namespace inode identifier. This shows which network space a process belongs to, even for unnamed namespaces not created via `ip netns add`.

### Interface Separation vs. Process Separation

`ip netns` provides **convenient names** for managed network namespaces. Meanwhile, processes can be placed into unnamed namespaces by container runtimes or APIs. Thus `ip netns list` does not necessarily list *all* network namespaces currently alive in the kernel.

A namespace also remains alive as long as any process or reference holds it open, even if its management name was deleted. Before cleanup, check which processes are still running inside the namespace.

## 3. How Do Network Namespaces Relate to the TCP/IP Stack?

A network namespace changes the **processing context** of packets: which interface receives the packet, which routing table is consulted, which firewall rules apply, which neighbors are resolved, and which sockets can receive traffic. It does not redefine IP or TCP.

For a packet sent by a program in namespace A:

1. The app opens a socket and sends data; the kernel uses the socket's network context.
2. The IP stack looks up the destination address, policy routing, routes, and outgoing interface **of A**.
3. If the destination goes out a `veth` interface, the packet emerges at the other end of the `veth` pair.
4. The peer end may sit in the host namespace, where a bridge, router, firewall, or tunnel handles the packet next.
5. After crossing to namespace B, the kernel processes the packet on B's interface, applies relevant policies, and delivers it to B's socket.

A crucial detail: if A **has no route** to the destination IP, the fact that the host can route to it is insufficient. A needs its own route to a gateway or destination network; the gateway/host then forwards per policy.

### `localhost` Is Private to Each Namespace

Suppose process A binds `127.0.0.1:9000` inside namespace A. When process B in namespace B connects to `127.0.0.1:9000`, B looks only inside namespace B. B will not reach service A, even on the same physical host.

For B to reach A, there must be a connecting interface, routable addresses, A bound to an appropriate address, and firewall rules permitting the flow. Binding `0.0.0.0` inside A binds **all IPv4 addresses present in A**, not all host interfaces automatically.

## 4. Veth: The Virtual Cable Linking Two Namespaces

`veth` (*virtual Ethernet*) is a **pair of virtual Ethernet interfaces**. A packet entering one end emerges on the other end. Each end can reside in a different namespace.

```text
Namespace A                   Host Namespace                   Namespace B
 10.200.0.11                    Linux bridge                   10.200.0.12
    │                             br-nslab                         │
 veth-ns-a ──[veth pair]── vh-ns-a ──┬── vh-ns-b ──[veth pair]── veth-ns-b
                                     │
                            Ethernet forwarding
```

A `veth` pair provides a point-to-point link; a Linux bridge can attach multiple `veth` ends to form a Layer 2 domain. If using an L3 router on the host instead of a bridge, namespaces can use separate subnets; that requires routes and typically enabling IPv4/IPv6 forwarding wherever routing occurs.

### `veth` and Bridges Are Not Firewalls

Bridges learn MACs and forward Ethernet frames using an FDB table. Placing interfaces on the same bridge creates a **connectivity path** between namespaces—it does not block one host from accessing another.

To enforce access control, apply policies where traffic actually passes: firewalls inside namespaces, host firewalls, bridge filtering, eBPF, or distributed/CNI firewalls. On Linux, bridged traffic traverses different netfilter hooks depending on configuration and modules such as `br_netfilter`; do not assume all bridged packets pass through the host's IPv4 `FORWARD` chain.

## 5. Lab: Creating Two Network Namespaces and Testing Connectivity

The setup below is for study on a **Linux machine or lab VM you are authorized to administer**. Commands create and delete test namespaces/interfaces; do not run on production hosts without checking existing names and components. They require `root` privileges or capabilities such as `CAP_NET_ADMIN`.

Goal: create namespaces `ns-lab-a`, `ns-lab-b`, and bridge `br-nslab` on the host; link each namespace to the bridge with a `veth` pair, assign two IPs in `10.200.0.0/24`, and ping from A to B. This is an internal lab network; the example **does not configure Internet/NAT**.

### 5.1. Target Topology

```mermaid
flowchart LR
    subgraph A["Network namespace ns-lab-a"]
       APP1["Application socket"]
       V1["veth-ns-a<br/>10.200.0.11/24"]
       APP1 --> V1
    end
    subgraph HOST["Host network namespace"]
       H1["vh-ns-a"]
       BR["br-nslab<br/>L2 Linux bridge"]
       H2["vh-ns-b"]
       H1 --- BR --- H2
    end
    subgraph B["Network namespace ns-lab-b"]
       V2["veth-ns-b<br/>10.200.0.12/24"]
       APP2["Application socket"]
       V2 --> APP2
    end
    V1 <--> H1
    H2 <--> V2
```

### 5.2. Create Namespaces and Bridge

Commands below assume a privileged shell; otherwise use an authorized elevation method in your lab.

```bash
# Create two named network namespaces
sudo ip netns add ns-lab-a
sudo ip netns add ns-lab-b

# Create a Linux bridge in the host network namespace
sudo ip link add br-nslab type bridge
sudo ip link set br-nslab up

# Verify namespace list
ip netns list
```

Right after creation, the namespaces are not connected to the bridge yet. Each namespace has its own loopback interface, typically in `DOWN` state.

### 5.3. Create Two `veth` Pairs and Attach to Bridge

```bash
# veth pair for namespace A
sudo ip link add veth-ns-a type veth peer name vh-ns-a
sudo ip link set veth-ns-a netns ns-lab-a
sudo ip link set vh-ns-a master br-nslab
sudo ip link set vh-ns-a up

# veth pair for namespace B
sudo ip link add veth-ns-b type veth peer name vh-ns-b
sudo ip link set veth-ns-b netns ns-lab-b
sudo ip link set vh-ns-b master br-nslab
sudo ip link set vh-ns-b up
```

The `veth-ns-a` end now resides inside namespace A and no longer appears in the host's `ip link show`; inspect it by running commands inside A. Same for B. Both `vh-ns-a` and `vh-ns-b` remain on the host side as bridge ports.

### 5.4. Configure Loopback, IPs, and Bring Interfaces Up

```bash
# Namespace A
sudo ip netns exec ns-lab-a ip link set lo up
sudo ip netns exec ns-lab-a ip addr add 10.200.0.11/24 dev veth-ns-a
sudo ip netns exec ns-lab-a ip link set veth-ns-a up

# Namespace B
sudo ip netns exec ns-lab-b ip link set lo up
sudo ip netns exec ns-lab-b ip addr add 10.200.0.12/24 dev veth-ns-b
sudo ip netns exec ns-lab-b ip link set veth-ns-b up
```

Assigning an IP with a `/24` prefix makes the kernel automatically create a connected route for `10.200.0.0/24` in each namespace. Since both hosts sit on the same L2 subnet linked by a bridge, this lab **needs no default route, host IP forwarding, or NAT**.

### 5.5. Inspect Each Namespace's Independent TCP/IP Stack

```bash
# Inspect addresses, routes, neighbors, and sockets in namespace A
sudo ip netns exec ns-lab-a ip -brief address
sudo ip netns exec ns-lab-a ip route
sudo ip netns exec ns-lab-a ip neigh
sudo ip netns exec ns-lab-a ss -lntu

# Test connectivity from A to B
sudo ip netns exec ns-lab-a ping -c 3 10.200.0.12

# Re-check neighbor cache after traffic exchange
sudo ip netns exec ns-lab-a ip neigh show

# Inspect bridge ports on the host
bridge link show
```

Expected result: a direct route to `10.200.0.0/24` via `veth-ns-a`, ping to `10.200.0.12` succeeds unless additional lab policies block ICMP, and A's neighbor cache shows B's MAC.

Try inspecting loopback inside both namespaces:

```bash
sudo ip netns exec ns-lab-a ip address show lo
sudo ip netns exec ns-lab-b ip address show lo
```

Both have `lo`, yet they are separate interfaces. You can run `ip netns exec ns-lab-a ss -lnt` and the equivalent in B to compare TCP listeners; by default no app services were started by the lab.

### 5.6. Observe the Packet Path

If the lab host has `tcpdump` and you are authorized to capture packets, open Terminal 1:

```bash
sudo tcpdump -ni vh-ns-a icmp
```

In Terminal 2:

```bash
sudo ip netns exec ns-lab-a ping -c 3 10.200.0.12
```

At host-side `vh-ns-a`, you can observe ICMP requests/replies traversing the `veth` pair. If no packets appear, verify the capture interface, `UP` state, bridge membership, and any offload/filter mechanisms in the lab. On systems carrying real traffic, packet captures may contain sensitive data; capture only within authorized scope.

### 5.7. Clean Up Lab Resources Properly

Exit any shells/processes running inside `ns-lab-a` and `ns-lab-b` before deleting them. Check with:

```bash
sudo ip netns pids ns-lab-a
sudo ip netns pids ns-lab-b
```

Once no lab processes hold the namespaces, delete them and remove the bridge:

```bash
sudo ip netns del ns-lab-a
sudo ip netns del ns-lab-b
sudo ip link del br-nslab
```

Destroying the `veth` inside a namespace automatically tears down its peer `veth` end. If a process still holds a namespace reference, `ip netns del` removes the management name while the namespace remains alive until processes exit. Never kill processes or delete namespaces not belonging to the lab.

## 6. From L2 to L3: When Are Routing and NAT Needed?

The lab above uses an L2 bridge, so IPs in `10.200.0.0/24` communicate directly via ARP and Ethernet forwarding. In real systems, two namespaces may be in **different subnets**, e.g., A `10.201.1.0/24` and B `10.201.2.0/24`. That requires a router or gateway along with valid outbound and return routes.

If the host acts as router, you need:

1. Host-side interfaces in each subnet or an appropriate router/tunnel; a bridge alone does not create an L3 gateway.
2. Routes inside each namespace pointing to the gateway, plus return routes toward destinations.
3. IP forwarding enabled in the namespace performing routing.
4. Firewall policies permitting required `FORWARD` flows, including return paths under stateful policies.

**NAT is not mandatory** for two internal subnets to communicate if they are mutually routable. NAT is commonly used when private-addressed namespaces need Internet access via the host's source IP, or to resolve address overlaps/specific network constraints. Neither NAT nor tunnels replace authorization and firewalls.

Simple flow in a gateway setup:

```text
Process A
   │  IP packet src 10.201.1.11, dst 10.201.2.12
Namespace A: select default route or target route
   │
veth A → Router/Gateway on host or router namespace
   │  Route lookup + FORWARD policy + (NAT if designed)
veth B
   │
Namespace B: receive-side policy → app B socket
```

Having a route in one direction is insufficient: stateful firewalls, missing return routes, or NAT/conntrack rules can break connectivity. When reading logs, distinguish pre-NAT from post-NAT packets, incoming vs. outgoing interfaces, and which namespace owns the conntrack table.

## 7. DNS in Network Namespaces: An Easily Misunderstood Point

A network namespace governs interfaces and DNS packet routing, yet **does not create a separate `/etc/resolv.conf` file**. Application resolvers still read config files from the filesystem/mount namespace visible to the process.

The iproute2 utility `ip netns exec <name>` includes per-namespace config support: files under `/etc/netns/<name>/` are bind-mounted over `/etc` for the executed command via a mount namespace. Container runtimes configure DNS through their own mechanisms.

Common mistakes:

- A namespace can ping IPs yet cannot resolve names because the resolver points to an unreachable address.
- `127.0.0.53` or `127.0.0.1` in `resolv.conf` works only if a DNS stub actually listens on loopback inside **that exact namespace** (or another routing mechanism exists).
- The namespace has a route to DNS yet a firewall/ACL blocks UDP/TCP 53, DNS-over-TLS/HTTPS, or other resolver traffic.
- Over VPNs or overlays, split DNS, search domains, and routes to internal DNS may require separate setup.

Inspection steps: check which DNS server the process reads; test reachability to that DNS IP from inside the exact namespace; verify where the resolver is actually listening; then check DNS security policies and logs. Do not edit host DNS blindly to fix one namespace without knowing where config is managed.

## 8. Integration with Containers, Kubernetes, and Cloud

### 8.1. Containers

A container runtime can create a network namespace for a container, place one `veth` end inside it, assign IP and routes, and attach the other end to a bridge, router, overlay, or cloud network. Still, **a container is more than a network namespace**: PID namespaces, mount namespaces, user namespaces, cgroups, seccomp, AppArmor/SELinux, and capability limits all contribute to isolation.

Two containers can have separate network namespaces or be configured to **share one network namespace**. When shared, they share interfaces, IPs, and TCP/UDP port space; `localhost` and listeners reside in that common network.

### 8.2. Kubernetes

In the standard Pod model, containers within one **Pod** share a network namespace, Pod IP, and port space. Sidecars and main apps can talk over `localhost`. Different Pods normally have separate network spaces, though exact forwarding depends on the CNI.

Examples:

- Container A in Pod P binds `127.0.0.1:15000`; Container B **in the same Pod P** can connect to that endpoint.
- A container in Pod Q cannot treat `127.0.0.1:15000` as Pod P's service; it sees Q's own loopback.
- Two containers in the same Pod P normally cannot bind the same TCP IP/port; they share Pod P's port space.

CNIs implement Pod networking via direct routing, bridges, overlays like VXLAN/Geneve, or eBPF. **Network namespaces do not dictate whether a CNI uses an overlay**; they operate at different layers. Likewise, Kubernetes `NetworkPolicy` has no effect if the CNI does not enforce it, and exact protection depends on the policy and datapath.

`hostNetwork: true` places a Pod into the node's network namespace—a major difference in addressing, ports, and attack surface. Whether a Pod process can reconfigure host networking also depends on privileges/capabilities and other defense layers.

### 8.3. Overlays, VPNs, and Cloud

Network namespaces operate **inside one Linux kernel**. Overlays like VXLAN/Geneve, VPNs like WireGuard/IPsec, or cloud virtual networks connect across hosts/sites. A tunnel interface can be created in or moved into a network namespace, though the tunnel still relies on underlay reachability and security policies.

For example, a Pod on Node A has its own netns, sending packets out `veth`/CNI; Node A may encapsulate them into VXLAN across an IP fabric to Node B. Multiple layers apply:

```text
Application → TCP/IP inside Pod's network namespace
            → veth / CNI policy
            → overlay tunnel (if used by CNI)
            → underlay IP between Node A and Node B
            → decapsulation → veth / target Pod network namespace
```

Thus, when analyzing traffic, separate `Pod IP`, `node IP`, veth interfaces, tunnel endpoints, and the policies enforced at each hop.

## 9. Is a Network Namespace a Complete Security Boundary?

**No.** It narrows what a process can see and interact with directly on other network stacks, yet valid or overly permissive connectivity paths may still exist. Actual isolation and blast radius also depend on privileges, the kernel, and remaining security layers.

| Common Fallacy | Reality to Verify |
| --- | --- |
| "Different namespaces cannot communicate." | Configured `veth`, bridges, routes, VPNs, overlays, proxies, or sockets/IPC can carry data between them. |
| "Separate namespace means secure segmentation." | Segmentation requires explicit policies on sources, destinations, protocols, identities, and east–west flows. |
| "Interfaces are hidden so the host can't see traffic." | Host may observe at `veth` peers, bridges, tunnels, or elsewhere depending on datapath/privileges. |
| "Having a separate namespace removes the need for permissions." | Processes with broad capabilities or weak host management can alter networking. |
| "Port 8080 in namespace A is already exposed to the Internet." | Appropriate routing/NAT/proxy/service mapping and firewall rules are needed for external reachability. |
| "A container with its own netns is secure." | Must still harden kernel, capabilities, mount/user/PID namespaces, images, secrets, and workload policies. |
| "DNS names inside a namespace are isolated." | Resolver files and DNS services must be arranged intentionally; netns only handles network paths. |

### Privileges and Network Manipulation

Creating and administering interfaces, routes, or firewalls generally requires `CAP_NET_ADMIN` within the user namespace owning the network namespace, or corresponding system permissions. `ip netns exec` typically requires permission to enter the namespace and execute commands under current privileges. User namespaces allow certain unprivileged models, though not every environment permits arbitrary netns/veth creation.

A workload granted `CAP_NET_ADMIN` can alter routes or firewall rules inside the namespace where that capability applies; if sharing a network namespace with other workloads, changes affect all co-located processes. In sensitive environments, enforce least privilege, restrict host networking, harden runtime/API access, and avoid unneeded network capabilities.

### Attack Surface for Threat Modeling

1. **Connectivity interfaces:** which endpoints bridge the namespace to the host, other networks, or the Internet?
2. **Trust boundaries:** who is allowed across bridges, routers, gateways, Services, and CNI policies?
3. **Identity controls:** which tokens, OS permissions, or workload identities authenticate service calls?
4. **Admin privileges:** who can create namespaces, move interfaces, add routes, change firewalls, or edit CNI configs?
5. **Intrusion visibility:** can IDS/IPS on the host/bridge/eBPF/Pod inspect traffic before or after encapsulation/encryption?
6. **Egress restrictions:** to what extent can workloads reach DNS, cloud metadata endpoints, the Internet, and management networks?
7. **Shared kernel limits:** are capabilities, syscalls, filesystems, and resources restricted to contain compromised processes?

For sensitive services, application-layer controls like authentication, authorization, and TLS/mTLS remain essential. Private networks are one condition of secure design, not proof that incoming requests are trustworthy.

## 10. Firewalls, Conntrack, and Per-Hop Policies

No single "namespace firewall" governs the entire path from container to Internet. Rules can exist at multiple points:

- **Inside source namespace:** outbound traffic filters, local routing, or endpoint-enforced CNI policy.
- **At host or router namespace:** `FORWARD`, NAT, conntrack, bridge filtering, `tc`/eBPF; exact hooks depend on datapath.
- **Inside destination namespace:** input filters or ingress/egress policies on the target interface.
- **Off-host:** physical firewalls, cloud gateways, security groups, ACLs, IDS/IPS, and partner networks.

Many netfilter tables/chains and conntrack state are **scoped per network namespace**. To inspect a container's firewall, run commands in the right namespace with proper privileges; `nft list ruleset` on the host does not automatically display rules in other namespaces.

**Read-only** inspection commands:

```bash
# Display sockets, routes, and nftables rules inside namespace A
sudo ip netns exec ns-lab-a ss -lntu
sudo ip netns exec ns-lab-a ip route
sudo ip netns exec ns-lab-a nft list ruleset

# Display host ruleset for comparison
sudo nft list ruleset
```

`nft` may not be installed, or the system may use iptables/legacy backends, eBPF, or runtime-managed firewalls. Seeing no rules inside namespace A **does not mean** packets are unfiltered elsewhere. Ask "which hooks/policies does the packet traverse along the actual path?" and verify with counters/logs.

### Scenario: Namespace A Cannot Reach the Internet

First verify A has an address and default route; next verify the gateway has routes and forwarding enabled, whether NAT is needed, whether `FORWARD` policy blocks traffic, and whether DNS works. If pinging a public IP works while domain names fail, inspect resolvers and DNS paths. Over VPN/overlay tunnels, check routes to the tunnel peer, tunnel state, and MTU.

## 11. Observing Networks and Troubleshooting from the Right Namespace

A common mistake is running all commands on the host and concluding a container service isn't listening or lacks routes. Because each network namespace maintains its own socket and routing tables, identify the **exact namespace the process belongs to**.

### 11.1. Finding a Process's Network Namespace

Given the PID of a process you are authorized to inspect, check its namespace reference:

```bash
# Replace 12345 with an actual PID within authorized scope
readlink /proc/12345/ns/net

# Compare with the current shell's network namespace
readlink /proc/self/ns/net
```

Output typically looks like `net:[inode]`. If identical, both processes share the same network namespace at inspection time. To inspect network state from inside that process's namespace, use `nsenter` with appropriate privileges:

```bash
# Read-only inspection inside the target PID's netns
sudo nsenter --target 12345 --net ip -brief address
sudo nsenter --target 12345 --net ip route
sudo nsenter --target 12345 --net ss -lntup
```

With `nsenter --net`, the command enters only the target PID's network namespace; other namespaces (mount/user/PID...) do not automatically match that PID. File paths, PID listings, and permissions may therefore differ from the target process.

### 11.2. Investigation Order by TCP/IP Model

| Symptom | Check Inside Source Namespace | Check Outside Namespace |
| --- | --- | --- |
| `connect: Network is unreachable` | IP address, routes, default gateway, policy routing. | Does host/gateway have reachability to destination? |
| `Connection refused` | Right IP/port, service listening, TCP socket state. | Is NAT/proxy pointing to wrong port; is a firewall using REJECT? |
| Connection timeout | Route, neighbors, local policy, source IP, retransmissions. | `veth` peer, bridge, FORWARD/ACLs, return route, security groups. |
| IP ping works, domain fails | DNS resolver, `resolv.conf`, route to DNS, UDP/TCP 53. | Where does the resolver actually sit and is access allowed? |
| Namespace A reaches B, B cannot reach A | Return route, bidirectional firewall, service bound to right interface. | NAT/conntrack, stateful policy, asymmetric routing. |
| Small packets pass, large packets fail | Interface MTU, PMTUD, TCP MSS. | Bridge MTU, tunnel encapsulation, ICMP needed for PMTUD. |
| Host IDS misses app details | Observe prior to encapsulation or at endpoint if permitted. | Sensor placement, overlays, TLS/VPN, and decryption capabilities. |
| Two supposedly isolated workloads talk | Workload/CNI routes and policies, target listener. | Bridges, inter-VRF gateways, hostNetwork, proxies, bypass paths. |

### 11.3. Tracing Flows Hop by Hop

When troubleshooting `A:client → B:443`, document: source/dest IP & port, namespace A, outgoing interface, host-side `veth` peer, bridge/router, incoming interface on B, and namespace B. Check counters, flow logs, or captures where authorized. A host-level capture may see the **outer packet** if the CNI uses an overlay, whereas a Pod-near `veth` capture normally sees the **inner packet**.

Path diagram for attaching evidence:

```text
Application A
  │  (1) TCP socket and routes in netns A
  ▼
veth A
  │  (2) Host-side veth: frame/packet before tunnel
  ▼
Bridge / Router / CNI / eBPF
  │  (3) Policy, conntrack, NAT; possible overlay encapsulation
  ▼
Underlay / Cloud network
  │  (4) Routes, tunnel peers, security groups, firewalls
  ▼
Target host → veth B
  │  (5) Decapsulation/policy on destination datapath
  ▼
netns B → App B socket
```

The exact order of NAT, tunneling, policies, and hooks varies by runtime/CNI. Treat this diagram as an **analytical framework** and verify against your actual deployment before stating where a rule executes.

## 12. Common Misconceptions and Config Errors

1. **Forgetting to bring `lo` up:** many services use `localhost`; a `DOWN` loopback breaks apps even when `veth` works.
2. **Configuring IP without setting `veth` up:** both link ends must be `UP` and attached to the right bridge/routes.
3. **Confusing host addresses with namespace addresses:** `ip address` on the host does not display IPs inside other namespaces.
4. **Assuming a namespace gets external connectivity automatically:** without a default route, gateway, and forwarding/NAT, packets won't reach the Internet.
5. **Confusing DNS with reachability:** pinging an IP does not prove the resolver points to the right DNS server.
6. **Over-granting network privileges:** giving `CAP_NET_ADMIN`, `privileged`, or host networking unnecessarily expands attack surface.
7. **Assuming all traffic hits host `FORWARD`:** bridge datapaths, `br_netfilter`, eBPF, or offloads can change where policies apply.
8. **Thinking separate namespaces mean separate kernels:** namespaces still share the Linux kernel and unisolated resources.
9. **Forgetting to verify the return path:** TCP requires bidirectional flows; return routes, NAT, and stateful firewalls all matter.
10. **Neglecting lifecycle cleanup:** deleting a namespace name while processes remain leaves the namespace allocated; cleanup scripts must target resources cleanly.

## 13. Case Study Exercise: Two Services on the Same Host

A company runs an ordering app and an admin tool on the same Linux server:

- `orders` sits in its own network namespace, IP `10.80.1.10`, HTTP service `8080`.
- `admin` sits in another network namespace, IP `10.80.2.10`, admin UI `8443`.
- The host routes between the two subnets. Ordering needs to call a restricted admin API on TCP `8443`, while the admin tool must not reach `orders`'s database port `5432`.
- An engineer notices `orders` cannot resolve `internal.example.test` yet can ping the host gateway IP.
- An IDS on the host's physical NIC logs zero traffic between `orders` and `admin`.

### Analysis Tasks

1. Trace the path from an `orders` socket to `admin:8443`, naming the interfaces and namespaces to inspect.
2. Why can two services use the same TCP port if placed in separate network namespaces?
3. Where must the firewall sit to block `admin → orders:5432` while allowing the intended API flow? Are there any bypass paths to check?
4. Give at least three possible causes for DNS resolution failing while gateway ping succeeds.
5. Why might the physical-NIC IDS miss traffic between the two namespaces? Where would you add sensors/telemetry?
6. Which privileges should not be granted to a process that does not need to modify interfaces, routes, or firewalls?

### Reference Solutions

| Issue | Analysis | Verification / Action |
| --- | --- | --- |
| Flow `orders → admin:8443` | `orders` route sends via veth/host gateway, host forwards to `admin` subnet, reaching listener on `10.80.2.10:8443`. | Read `ip route` in each netns, host routes/forwarding, listeners, and active rules at each hop. |
| Same port on two services | Sockets and port bindings are scoped per network namespace. | Compare `ss -lnt` per netns; identical port does not mean shared IP or access path. |
| Block `admin → orders:5432` | Segmentation policy on host router or distributed/endpoint firewall must explicitly deny and cover all links. | Test from `admin` subnet, inspect counters/logs; ensure no bridge or proxy bypass exists. |
| DNS failure | `resolv.conf` uses host loopback DNS, DNS server unroutable, firewall blocks DNS port, or internal domain needs split DNS. | Check process's resolver, test DNS connectivity from that IP/namespace, inspect DNS logs. |
| IDS misses traffic | Two namespaces communicate internally via veth/host routing; packets need not exit the physical NIC. | Place visibility on `veth`, bridge, host routing path, CNI/eBPF, or endpoints per authority and goals. |
| Over-broad privileges | Normal HTTP apps do not need `CAP_NET_ADMIN` or host network admin rights. | Drop capabilities, apply user/mount namespaces and host/runtime policies. |

### Self-Check Questions

1. Does a network namespace give each process its own separate Linux kernel?
2. Why can `127.0.0.1` in namespace A not reach `127.0.0.1` in namespace B by default?
3. Can one `veth` end reside in both the host and namespace A simultaneously?
4. When is a bridge alone sufficient, when is routing required, and is NAT always mandatory?
5. Why might `ip netns list` omit a namespace used by a container process?
6. Does running `nft list ruleset` on the host guarantee seeing every rule inside a Pod's network namespace?
7. Does a network namespace automatically isolate `/etc/resolv.conf`? Which tool helps manage per-named-namespace configs?
8. Do two containers inside the same Kubernetes Pod share `localhost` and port space?
9. Why are segmentation, firewalls, and application authentication still needed even when each workload has its own netns?
10. If a namespace can ping a target IP yet API calls time out, at which hops would you gather evidence?

**Key takeaway:** Network namespaces enable Linux to maintain logically separate TCP/IP stacks on one shared kernel. `veth`, bridges, routers, tunnels, and CNIs connect those stacks; routing and firewalls decide where packets travel; process privileges, segmentation policies, and monitoring determine security posture. When evaluating or troubleshooting, always verify **the exact namespace, interface, path, and policy enforcement point**.
