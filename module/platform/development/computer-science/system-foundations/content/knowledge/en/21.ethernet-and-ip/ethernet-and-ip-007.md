# Packet Forwarding and Routing: Distinguishing the Data Plane and Control Plane

In an IP network, two tasks happen concurrently with distinct purposes. **Routing** finds paths to destination networks and decides which routes should be used. **Forwarding** processes each incoming packet, looks up the installed state, and sends the packet out the appropriate interface or next hop. These two tasks correspond primarily to the **control plane** and the **data plane**.

The control plane learns topology, exchanges routing information, computes paths, and builds forwarding state. The data plane uses that state to process packets at high speed. A router may continue forwarding packets using installed routes even if the routing process temporarily encounters an issue; conversely, the control plane may work properly while packets still fail to pass if the data plane, interfaces, queues, or links are broken.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish routing and forwarding, control plane and data plane.
- Explain the role of the management plane and how it configures the other two planes.
- Describe how the control plane learns routes, selects paths, and builds the RIB/FIB.
- Trace the packet-processing pipeline from ingress to egress.
- Explain longest-prefix match, next-hop resolution, and adjacency.
- Distinguish transit packets forwarded through the router from packets destined for the router itself.
- Describe how CPU, ASIC, TCAM, switching fabric, and queues participate in forwarding.
- Explain ECMP, ACLs, QoS, and common forwarding actions.
- Analyze the impact when either the control plane or data plane fails.
- Explain how SDN separates control logic from forwarding devices.
- Use Linux tools to inspect routes, neighbors, interfaces, queues, and packets.

## 1. Routing and Forwarding Answer Two Different Questions

Suppose Host A sends packets to Server B across two routers. The network needs to know a path to the prefix containing Server B; then each router must process each packet and send it to the next hop.

- **Routing:** "What paths exist to the destination network, and which path is selected?"
- **Forwarding:** "For this arriving packet with this destination address, where must it be sent right now?"

At the Ethernet layer, a switch also has a data plane: it looks up the MAC/FDB table by VLAN and destination MAC to forward frames in a Layer 2 domain. A Layer 3 router looks up the FIB by destination IP to forward packets between networks. A Layer 3 switch can perform both lookups; you must identify whether a packet is being bridged or routed.

```mermaid
flowchart LR
    A[Host A] --> R1[Router R1]
    R1 --> R2[Router R2]
    R2 --> B[Server B]
    CP[Control plane<br/>learns routes, selects paths] --> R1
    CP --> R2
    DP[Data plane<br/>looks up FIB and forwards packets] -.-> R1
    DP -.-> R2
```

The diagram shows that the control plane creates and updates the state used by the data plane. In a traditional router, the control plane typically runs on the router's CPU while the data plane may run on ASICs or specialized forwarding hardware. In an SDN system, control logic may reside in a separate controller that programs switches/routers through a control interface.

### Simple example

Router R1 has a route to `10.40.0.0/16` via next hop `192.0.2.2` on `eth1`. The control plane has learned this route and installed the result in the FIB. When a packet destined for `10.40.2.15` arrives, the data plane looks up the FIB, selects `eth1` and the corresponding adjacency, builds a new frame, and transmits the packet.

The data plane does not rerun OSPF or BGP for every packet. Routing protocols update state when topology or policy changes; forwarding uses the prepared state to handle each packet.

## 2. Three Planes: Data, Control, and Management

A common model divides functions into three planes:

| Plane | Responsibility | Example activities |
|---|---|---|
| Data plane | Processes and forwards packets/frames | FIB lookup, L2 header rewrite, ACL enforcement, egress queueing |
| Control plane | Computes network state and routing decisions | Running OSPF/BGP, selecting best paths, updating RIB/FIB |
| Management plane | Enables administrators to configure, monitor, and operate devices | CLI, SSH, NETCONF, REST API, telemetry, SNMP |

The management plane provides interfaces for humans or automation systems to change configuration, inspect state, and collect metrics. The control plane uses configuration and learned information to compute network state. The data plane executes actions on packets.

Example: an administrator adds a static route via CLI (management plane); the OS/router installs the route into the routing table and FIB (control plane or corresponding configuration mechanism); incoming packets for that prefix are forwarded out the chosen interface (data plane).

The planes are a functional classification. They do not necessarily correspond to three separate physical devices. A single router can run all three on the same chassis using distinct CPUs, ASICs, memory, and management interfaces.

## 3. Control Plane: Learning Routes and Building Routing State

The control plane gathers information about reachable networks. Information sources can include:

- **Connected routes:** generated from interface addresses and link state.
- **Static routes:** configured by administrators or configuration management systems.
- **Dynamic routing protocols:** OSPF, IS-IS, BGP, RIP, and other protocols.
- **Policy:** route preference, route maps, prefix filters, VRFs, and path-selection rules.

### What do routing protocols do?

Routing protocols exchange information so routers build knowledge of topology and prefix reachability.

- **OSPF/IS-IS:** IGP protocols typically used within an autonomous system; routers exchange topology or link-state information and compute paths via corresponding algorithms.
- **BGP:** routing protocol used to exchange routes between autonomous systems via eBGP and distribute routes inside an AS via iBGP; path selection relies on attributes and policies such as AS_PATH, LOCAL_PREF, MED, and other rules.
- **RIP:** distance-vector protocol using hop count as its metric in its basic model.

Routing protocols do not forward application packets on behalf of the data plane. They exchange control protocol messages so the control plane can compute and update routes.

### Best path and policy

A prefix can be learned from multiple sources or through multiple next hops. The control plane applies platform and protocol preference rules to choose the appropriate route. Outcomes also depend on configuration, metric, administrative distance/route preference, and policy.

Note: best-path selection in the control plane and longest-prefix match in forwarding are two separate steps. Best-path selection picks a candidate route for a given prefix; forwarding picks the most specific matching prefix for a destination address in the applied lookup table.

### Convergence and FIB updates

When a link goes down or a new route is learned, the control plane must detect the change, exchange updates with peer routers, recompute paths, and update the RIB. Results are then installed into the FIB/kernel or forwarding hardware. The interval between a topology change and devices using the new path is called **convergence time**.

During convergence, some routers may have updated their FIBs while others still use old paths. Packets may be temporarily dropped, loop, or follow asymmetric paths. Mechanisms such as fast reroute, BFD, graceful restart, and timer tuning can reduce disruption, though effectiveness depends on protocol, topology, and device.

## 4. RIB and FIB

Two critical structures connect the control plane and data plane: the RIB and the FIB.

### RIB — Routing Information Base

The RIB is the logical database of routes known to the router. It may hold multiple candidate routes for the same prefix, along with details such as:

- Destination prefix and prefix length.
- Next hop and expected interface.
- Route source: connected, static, OSPF, BGP, etc.
- Metric, route preference, and protocol attributes.
- Validity state and metadata for best-path selection.

The RIB primarily serves the control plane for route computation and management. A route present in the candidate database is not necessarily used to forward packets.

### FIB — Forwarding Information Base

The FIB is the structure optimized for forwarding lookups. It contains the outcome required for the data plane to decide an action for a packet, typically including:

- Prefix or equivalent lookup structure.
- Resolved next hop or information to select an adjacency.
- Outgoing interface.
- Actions such as forward, drop, punt, or redirect to special processing.

The FIB is commonly installed in forwarding hardware or a fast lookup structure in the kernel. Not every route in the RIB is in the FIB: a route may not be selected, its next hop may be unreachable, or hardware resources may be exhausted.

```mermaid
flowchart TD
    C[Connected routes] --> RIB[RIB]
    S[Static routes] --> RIB
    O[OSPF / IS-IS] --> RIB
    B[BGP] --> RIB
    RIB --> BEST[Best path and policy]
    BEST --> RESOLVE[Next-hop resolution]
    RESOLVE --> FIB[FIB]
    PACKET[Incoming packet] --> LOOKUP[Data plane FIB lookup]
    FIB --> LOOKUP
    LOOKUP --> ACTION[Forward / drop / punt]
```

### The FIB is not simply a raw copy of the RIB

The RIB holds information for route selection and administration. The FIB is organized to fit the packet-processing path and may be merged, compressed, or mapped into hardware tables. Some devices also maintain separate adjacency tables, neighbor tables, or next-hop groups to complete forwarding actions.

## 5. Data Plane: Packet-Processing Pipeline

A packet traversing a router typically goes through a sequence of operations. Exact details depend on device architecture and enabled features, but a conceptual pipeline includes:

1. **Ingress:** the frame arrives at an ingress port; MAC/PHY receives the signal and passes data into the device.
2. **Parse:** parses Ethernet, VLAN, IP, transport, or tunnel headers as needed.
3. **Ingress processing:** error checks, ACLs, classification, policing, or metadata tagging.
4. **Lookup:** queries the FIB by destination address and relevant fields/policies.
5. **Resolve action:** selects next hop, adjacency, outgoing interface, and rewrite actions.
6. **Switching fabric:** transfers the packet/buffer to the outgoing port or pipeline.
7. **Egress processing:** applies QoS, shaping, queue scheduling, ACLs, or required encapsulation.
8. **Transmit:** the NIC/port transmits the frame onto the wire.

```mermaid
flowchart TD
    IN[Ingress port receives frame] --> PARSE[Parse headers and classify]
    PARSE --> ACL[Ingress ACL / policing]
    ACL --> LOOKUP[FIB lookup: LPM and policy]
    LOOKUP --> DECIDE{Action}
    DECIDE -->|Forward| ADJ[Select next hop and adjacency]
    DECIDE -->|Drop| DROP[Drop packet and increment counter]
    DECIDE -->|Punt| CPU[Send to CPU/control plane]
    ADJ --> FABRIC[Switching fabric]
    FABRIC --> QUEUE[Egress queue and QoS]
    QUEUE --> OUT[Transmit out egress port]
```

Not every packet traverses the entire pipeline in the same way. Packets addressed to the router itself can be sent to local input/control plane; packets needing special handling can be punted to the CPU; packets blocked by ACLs are dropped before reaching the egress port.

## 6. Longest-Prefix Match in the Data Plane

When querying an IPv4/IPv6 FIB by destination address, a router typically picks the route with the longest matching prefix (**Longest Prefix Match — LPM**). A longer prefix describes a more specific network.

Suppose the FIB contains:

| Prefix | Next hop |
|---|---|
| `10.0.0.0/8` | R1 |
| `10.20.0.0/16` | R2 |
| `10.20.30.0/24` | R3 |
| `0.0.0.0/0` | R4 |

A packet to `10.20.30.45` matches `/8`, `/16`, and `/24`; the data plane picks `/24` via R3. A packet to `10.20.40.10` matches `/8` and `/16`; it picks `/16` via R2. A packet to `8.8.8.8` matches only the default route `/0`.

LPM is a forwarding decision on the FIB. It differs from control-plane best-path selection among multiple routes for the same prefix. If multiple equivalent next hops exist for the same prefix, the data plane can use ECMP to pick one next hop via a flow hash.

## 7. Next-Hop Resolution and Adjacency

The FIB indicates which next-hop IP the packet must go through. To transmit an Ethernet frame, the router needs the next hop's MAC address on the outgoing link.

- IPv4 uses **ARP** to find the MAC corresponding to the next-hop IPv4 address.
- IPv6 uses **Neighbor Discovery (NDP)** via ICMPv6 to find the link-layer address.
- **Adjacency** is the precomputed link-layer forwarding information, such as destination MAC, source MAC, VLAN/encapsulation, and outgoing port.

For example, consider a route to `10.40.0.0/16` via `192.0.2.2` on `eth1`. The router must know how to reach `192.0.2.2`, then resolve that next hop's MAC on `eth1`. The router does not ARP for the MAC address of a server on a remote network.

If the neighbor is not yet resolved, the packet may be buffered briefly, trigger ARP/NDP, or be dropped after a timeout. Neighbor resolution can generate control packets requiring CPU or hardware support; not every data packet triggers ARP/NDP.

## 8. What Does a Router Modify When Forwarding?

For standard IP forwarding without NAT:

- Source and destination IP addresses generally remain unchanged across routers.
- The incoming frame's Ethernet header is stripped; a new frame is built for the outgoing link.
- Source/destination MAC addresses change at every hop.
- IPv4 TTL is decremented by at least one and the header checksum is updated.
- IPv6 Hop Limit is decremented; IPv6 has no header checksum.

```text
Host A -> Router R1:
  Ethernet: MAC_A -> MAC_R1_LAN
  IP:       IP_A  -> IP_B

Router R1 -> Router R2:
  Ethernet: MAC_R1_OUT -> MAC_R2_IN
  IP:       IP_A       -> IP_B

Router R2 -> Host B:
  Ethernet: MAC_R2_LAN -> MAC_B
  IP:       IP_A       -> IP_B
```

NAT can rewrite addresses or ports; tunnels add/remove encapsulation headers; proxies can terminate one connection and open another; firewalls can filter packets and in some setups combine NAT. Those operations are additional functions, not required behavior of basic IP forwarding.

### MTU and oversized packets

If a packet exceeds the outgoing link's MTU, handling depends on the IP version and related flags:

- IPv4 may fragment at the router if DF is not set; if fragmentation is disallowed, the router can drop it and send ICMP Destination Unreachable — Fragmentation Needed.
- IPv6 routers do not fragment transit packets. If a packet is too large, the router drops it and sends ICMPv6 Packet Too Big so the source can adjust packet size.

This illustrates that the data plane does more than pick an outgoing port; it also enforces forwarding rules and protocol exception handling.

## 9. CPU, ASIC, TCAM, and Switching Fabric

In high-speed routers, processing every packet on a general-purpose CPU may fail to meet required throughput. Devices typically rely on specialized hardware for the fast path.

### CPU / control processor

The CPU typically runs the network OS, routing protocols, configuration management, and control tasks. It can also process special packets punted upward, such as certain control protocols, packets addressed to the router itself, or exceptions requiring software handling.

### ASIC / NPU

An ASIC or Network Processing Unit (NPU) can perform packet operations at high speed, such as header parsing, table lookups, rewrites, ACLs, QoS, and transfer across the switching fabric. Exact partitioning depends on device design.

### TCAM and lookup tables

TCAM (*Ternary Content-Addressable Memory*) supports bit-pattern lookups containing 0, 1, or "don't care," useful for certain ACLs, policies, and prefix lookups. Not all routers use TCAM for the entire FIB; devices may use SRAM, hash tables, tries, or combinations of structures.

The FIB has hardware capacity limits. When route, ACL, or adjacency counts exceed hardware resources, some entries may fail to install into the fast path, fall back to slower processing, or be unsupported. Thus, FIB capacity is a critical operational metric.

### Switching fabric

The switching fabric interconnects ingress and egress ports inside the device. It can be implemented as a bus, crossbar, or multi-stage fabric. When multiple ingress ports send to one egress port simultaneously, contention and buffering can occur.

## 10. Queues, QoS, and Congestion

Even when the FIB selects the right outgoing port, packets may still wait in an egress queue. If aggregate ingress rate exceeds egress port speed, buffers accumulate and can fill up.

- **Queueing:** temporarily buffers packets before transmission.
- **Scheduling:** decides which queue is served next, e.g., strict priority or weighted fair queuing.
- **Shaping:** smooths transmission rate to match a profile.
- **Policing:** meters and handles excess traffic, potentially dropping or remarking it.
- **QoS classification/marking:** classifies traffic and assigns priority levels.

Having the right route does not guarantee immediate packet delivery. Queue congestion can increase latency, jitter, or packet loss. When diagnosing issues, distinguish routing errors from egress congestion.

## 11. Control Packets, Transit Packets, and Punt to CPU

Not every packet arriving at a router is meant to be forwarded to another network.

- **Transit packet:** a packet whose destination lies beyond the router; the data plane looks up the FIB to forward it.
- **Local-destination packet:** a packet addressed to the router itself; processed by the local stack/control plane depending on service type.
- **Routing/control packet:** e.g., OSPF Hello or a BGP TCP session targeting the router; delivered to the control plane rather than forwarded like transit traffic.
- **Exception packet:** a packet requiring special processing, such as expired TTL/Hop Limit or neighbor resolution; may be punted to the CPU.

Punting does not mean all traffic passes through the CPU. If too many packets are punted, the CPU can overload and slow down routing protocols or management. Devices typically implement rate limiting or control-plane policing to protect the CPU.

### Control-plane policing (CoPP)

CoPP limits or classifies traffic destined for the control plane. For example, a router can rate-limit ICMP or routing protocol packets handled by the CPU. Too strict a policy can break control protocols; too loose a policy leaves the CPU exposed under floods.

## 12. ECMP and Next-Hop Groups

When the control plane installs multiple equal-cost paths to the same prefix, the FIB can contain a next-hop group (**ECMP — Equal-Cost Multi-Path**).

The data plane typically hashes on flow tuples, such as source/destination IP, source/destination port, and protocol, to select a next hop. Per-flow hashing keeps packets of the same flow on the same path, reducing packet reordering. Hash algorithms and included fields vary by device.

ECMP can increase aggregate bandwidth and provide alternate paths. However, flows may distribute unevenly due to hash collisions or large elephant flows; ECMP does not guarantee exact byte-for-byte load balancing.

## 13. SDN: Separating Control Logic from Forwarding Devices

**Software-Defined Networking (SDN)** organizes the control plane and data plane with a clearer separation. A controller can maintain network-wide topology and policy, then program flow rules or forwarding entries into switches.

```mermaid
flowchart TD
    APP[Network applications / policy] --> CTRL[SDN Controller]
    CTRL <-->|Northbound API| APP
    CTRL -->|Southbound protocol / API| SW1[Switch 1 data plane]
    CTRL -->|Southbound protocol / API| SW2[Switch 2 data plane]
    SW1 <-->|Data traffic| SW2
```

In some architectures, OpenFlow serves as the southbound protocol allowing the controller to install flow entries in switches. Other architectures use P4Runtime, NETCONF, gNMI, or proprietary APIs. A "centralized control plane" usually means logically centralized policy/state; the controller itself may be deployed as a distributed cluster for high availability.

### Benefits and trade-offs

- Policies can be coordinated consistently across multiple devices.
- The controller has a network-wide view to optimize paths.
- The data plane can be simpler and focused on executing rules.
- The controller and southbound channel become critical assets requiring protection and redundancy.
- If controller connectivity is lost, switches may continue using installed flows/FIBs or act according to fallback policy depending on the platform.

SDN does not eliminate the need for forwarding in switches. It changes how control logic is structured and distributed.

## 14. What Happens When One Plane Fails?

The control plane and data plane can fail independently to a certain degree.

| Scenario | Observable impact | How to investigate |
|---|---|---|
| Routing daemon stops, old FIB still active | Packets keep following old routes; new routes are not learned or updated | Check process, neighbor adjacency, RIB, and protocol logs |
| FIB fails to install or misses entries | RIB has route, but packets drop/punt or take wrong path | Compare RIB vs. FIB, check hardware resources/counters |
| Interface/cable/optic fault | Route may be withdrawn from FIB; link down or packet loss | Check link state, error counters, optics, and neighbors |
| Egress queue full | Route is right, but packets drop and latency rises | Check queues, QoS, congestion, and interface counters |
| CPU flooded by punted packets | Routing/management responds slowly; data fast path may still work | Check CPU, CoPP, punt counters, and packet types |
| SDN controller disconnected | Switches may keep old flows but stop receiving new policies | Check controller cluster, channel, and flow tables |

### A control-plane failure does not necessarily halt the data plane immediately

If the FIB is already programmed in an ASIC, the ASIC can continue forwarding on existing entries while the routing process or CPU is impaired. However, the system can no longer update routes when topology changes. When a link fails, old entries may become invalid or lack backup paths.

Conversely, the control plane may compute good routes while the data plane fails to forward packets due to FIB programming failures, missing adjacencies, faulty ports, or congested queues.

## 15. End-to-End Example: Packet Through Two Routers

Illustrative topology:

```text
Host A                R1                    R2                Server B
192.168.10.20/24      192.168.10.1          10.0.12.2         10.40.2.15/24
                      10.0.12.1/30          10.0.12.2/30      10.40.2.1
```

Suppose R1 learns route `10.40.2.0/24` via R2 using OSPF. Steps:

1. R1 receives OSPF LSAs and updates its topology database.
2. OSPF computes the path to `10.40.2.0/24`; the route enters the RIB if it wins selection rules.
3. Next hop `10.0.12.2` is resolved over the transit interface.
4. The control plane installs the prefix, next hop, and adjacency into the FIB/forwarding hardware.
5. Host A sends a packet to `10.40.2.15`; the host's default gateway is `192.168.10.1`.
6. R1 looks up the FIB, selects the `/24` route, and forwards the packet via `10.0.12.2`.
7. R2 looks up the FIB, sees `10.40.2.0/24` is connected, resolves Server B's MAC, and sends the frame on the LAN.
8. Server B receives the packet with the original source/destination IPs if no NAT is present.

Throughout this process, OSPF does not reprocess individual packets. OSPF maintains control-plane state; the FIB and forwarding hardware handle the data plane.

## 16. Observing Control Plane and Data Plane on Linux

Linux does not necessarily have discrete ASICs like dedicated routers; the kernel networking stack performs many forwarding functions in software. Nevertheless, distinguishing the control and data planes remains useful: route/protocol daemons update routing state, and the kernel FIB looks up routes for packets.

### View interfaces and addresses

```bash
ip -br link
ip -br address
ip -s link show dev eth0
```

Verify whether interfaces are UP, addresses/prefixes are right, and error/dropped counters are increasing.

### View RIB/kernel routes and policy rules

```bash
ip -4 route show table all
ip -6 route show table all
ip rule show
```

These commands display routes in kernel tables and rule selection. On hosts running FRRouting or another routing daemon, the daemon's RIB may hold candidate routes not installed in the kernel; use the daemon's tools to compare.

### Query the kernel for forwarding decisions

```bash
ip route get 10.40.2.15
ip -6 route get 2001:db8:40::15
```

`ip route get` simulates a route lookup for the specified destination and prints the chosen interface, next hop, or source. With policy routing, add source, mark, or interface options as appropriate to match the real context.

### View neighbors/adjacencies

```bash
ip neigh show
```

Inspect ARP/NDP entries and neighbor states. A valid route with a neighbor in `INCOMPLETE` or `FAILED` state can prevent packets from being transmitted onto the link.

### View queues and traffic control

```bash
tc -s qdisc show dev eth0
tc -s class show dev eth0
tc -s filter show dev eth0
```

These commands show qdiscs, classes, filters, and counters managed by traffic control. Queue drops or backlogs may indicate egress/host-path congestion rather than routing errors.

### View firewall and packets

```bash
nft list ruleset
tcpdump -ni eth0
tcpdump -ni eth1
```

`nft list ruleset` reads the active nftables ruleset. `tcpdump` can compare packets at ingress and egress to determine whether packets enter the router, exit the expected interface, or disappear in between. Capture permissions and interface names depend on the environment.

### Check IPv4/IPv6 forwarding

```bash
sysctl net.ipv4.ip_forward
sysctl net.ipv6.conf.all.forwarding
```

These values show whether the kernel has forwarding enabled for each address family. This is a configuration check, not proof by itself that the entire data path works; routes, firewalls, neighbors, and interfaces still must be checked.

## 17. Troubleshooting Procedure: Route Exists but Packets Do Not Arrive

1. **Confirm ingress:** do packets appear at ingress via `tcpdump` or counters?
2. **Check interface state:** link status, addresses, MTU, error/drop counters.
3. **Check control plane:** is the route learned, are protocol neighbors stable, what is the best path?
4. **Compare RIB and FIB:** is the selected route actually installed in the forwarding table?
5. **Check lookup:** what next hop/interface does `ip route get` or device tooling choose?
6. **Check adjacency:** does ARP/NDP resolve the next hop's MAC?
7. **Check ACLs/firewalls:** are packets dropped by ingress or egress policy?
8. **Check queues/QoS:** are queue drops, shaping, or policing dropping packets?
9. **Confirm egress:** do packets appear at egress with expected MAC, TTL/Hop Limit?
10. **Check return path:** do reverse routes, NAT, and stateful firewalls allow responses back?

Do not alter routes or firewalls before pinpointing where packets are lost. Hasty edits can break management access or obscure the root cause.

## 18. Common Misconceptions

**Treating routing and forwarding as one operation.** Routing computes paths; forwarding looks up results and processes packets.

**Thinking routers run BGP/OSPF for every packet.** Routing protocols update control-plane state; the data plane uses the installed FIB.

**Thinking RIB and FIB are always identical.** The RIB may hold candidate routes; the FIB holds installed forwarding results and may be constrained by hardware capacity.

**Thinking a control-plane failure instantly stops packets.** The fast path can keep using the old FIB, though it stops adapting to topology changes.

**Thinking a FIB route guarantees packet delivery.** Interfaces, adjacencies, ACLs, MTU, queues, links, and the return path can all cause failures.

**Thinking every packet arriving at a router is processed by the CPU.** Transit packets are typically handled in the fast path; only local/control/exception traffic requires the CPU or slow path depending on the device.

**Thinking TCAM holds every route on every router.** Lookup designs can use TCAM, SRAM, tries, hashes, or combinations.

**Thinking SDN eliminates the data plane.** Switches still need a data plane to execute flow/forwarding entries; SDN changes how control logic is organized.

## 19. Practice Exercise

A router has the following routes in its RIB:

| Prefix | Source | Next hop | Metric |
|---|---|---|---:|
| `10.0.0.0/8` | OSPF | `192.0.2.1` | 20 |
| `10.20.0.0/16` | OSPF | `192.0.2.2` | 30 |
| `10.20.30.0/24` | Static | `192.0.2.3` | 5 |
| `0.0.0.0/0` | Static | `192.0.2.254` | 1 |

Assume all routes are valid, next hops are reachable, and all are installed in the same forwarding table. Answer:

1. Which prefix does a packet to `10.20.30.50` use?
2. Which prefix does a packet to `10.20.40.50` use?
3. Why does metric 1 on the default route not beat the `/24` route?
4. If the static `/24` is in the RIB but fails to install in the FIB, which route might the packet use? You must inspect the device's actual FIB state and policy to answer accurately.
5. If `ip route get` picks the right next hop but the neighbor is in `FAILED` state, which plane/function should you investigate next?

### Answer hints

- `10.20.30.50` selects `10.20.30.0/24` per LPM.
- `10.20.40.50` selects `10.20.0.0/16`.
- Metrics across different prefixes do not override LPM; the default route is only a fallback.
- If `/24` is absent from the FIB, the actual outcome depends on installed entries and failure mode; inspect the FIB/counters rather than inferring solely from the RIB.
- Neighbor resolution/adjacency in the data path must be investigated: inspect ARP/NDP, VLANs, interfaces, and Layer 2 connectivity.

## 20. Operational Checklist

- Identify clearly whether the fault lies in the control plane, data plane, or management plane.
- Compare candidate routes in the RIB against live entries in the FIB.
- Monitor routing neighbor states, route updates, and convergence time.
- Check FIB/TCAM/adjacency utilization if exposed by the device.
- Monitor punt rates and CPU load to catch control-plane overload.
- Monitor interface errors, queue drops, congestion, and QoS counters.
- Verify MTU, TTL/Hop Limit, ARP/NDP, and firewall policies.
- For SDN, monitor controller health, southbound sessions, and flow-table programming.
- Test failover to verify the data plane updates when routes or links fail.
- Save configuration, route state, and packet captures before making changes for comparison.

## Self-Check Questions

1. How do routing and forwarding differ in the questions they solve?
2. How do the control plane and management plane differ?
3. Why can a router continue forwarding for a while after a routing daemon stops?
4. How do the RIB and FIB differ in purpose and contents?
5. Name the main stages in the packet-processing pipeline from ingress to egress.
6. Where is longest-prefix match performed, and how does it differ from best-path selection?
7. What information does an adjacency provide after the FIB selects a next hop?
8. Which fields does a router modify during normal IPv4 and IPv6 forwarding?
9. Why can a valid route still suffer packet loss due to egress queues?
10. In SDN, what are the controller and switch data plane each responsible for?

### Answer hints

- Routing finds/selects paths; forwarding handles individual packets using installed state.
- Management plane provides configuration/monitoring interfaces; control plane computes network state and routes.
- ASICs/FIBs can retain old entries while a control process is down; old entries fail only when changes occur or entries are removed.
- RIB stores routes known to the control plane; FIB is optimized for data-plane lookups and packet forwarding.
- Ingress, parse, policy, lookup, next-hop/adjacency, switching fabric, egress queue, and transmit.
- LPM picks the longest matching prefix during forwarding; best-path picks a candidate route for a prefix in the control plane.
- Adjacency holds link-layer details such as MAC, VLAN/encapsulation, and outgoing port.
- IPv4 decrements TTL and updates header checksum; IPv6 decrements Hop Limit and has no header checksum.
- Queues can fill when ingress rate exceeds egress rate, dropping packets despite a valid route.
- The controller computes/directs policy; the switch data plane enforces flow and forwarding entries on packets.

## Key Takeaways

Routing and forwarding are complementary functions. The control plane learns topology, runs routing protocols, selects routes, and builds the RIB/FIB; the data plane uses the FIB and adjacencies to process packets from ingress to egress. The management plane provides configuration and monitoring access. In high-speed routers, ASICs/NPUs and the switching fabric typically handle the fast path, while the CPU manages routing protocols, control tasks, and certain exception packets. A valid route alone is not enough to guarantee delivery: neighbors, ACLs, MTU, queues, links, and return paths all matter. When diagnosing faults, separate control-plane issues from data-plane issues, compare the RIB with the FIB, and trace packets across ingress and egress points.
