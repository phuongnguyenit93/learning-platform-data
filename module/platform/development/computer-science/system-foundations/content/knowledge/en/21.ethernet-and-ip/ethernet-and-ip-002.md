# Switches, Address Learning, Forwarding Tables, and Link-Layer Loops

In wired Ethernet networks, devices typically connect via a **switch**. A switch receives a frame on a port, reads the MAC address, and decides which port to send the frame out of. To do so, the switch learns the locations of devices from source MAC addresses and stores the results in a **MAC address table** (also called a forwarding table).

Address learning and forwarding allow Ethernet to operate efficiently without sending every frame to every port. However, when switches are connected with multiple redundant links, a link-layer network can form loops. Because Ethernet transmits frames without a hop-limit field like IP's TTL, a link-layer loop can cause frames to circulate repeatedly, triggering broadcast storms and MAC table oscillation. Protocols such as **Spanning Tree Protocol (STP)** and **Rapid Spanning Tree Protocol (RSTP)** are used to prevent links from forming forwarding loops.

## 1. Switches Operate at the Data Link Layer

A traditional Ethernet switch operates primarily at the **Data Link layer (Layer 2)** of the OSI model. It processes Ethernet frames and uses MAC addresses to forward frames within the same link-layer domain or VLAN.

A typical Ethernet frame contains:

- Destination MAC address (*destination MAC*).
- Source MAC address (*source MAC*).
- Type or length field (*EtherType/Length*).
- Data load (*payload*).
- Error-checking FCS field at the end of the frame.

A switch normally does not need to inspect the IP address inside the payload to forward a Layer 2 frame. It looks up the destination MAC address in the forwarding table for the corresponding VLAN, then selects an outgoing port. Switches may support higher-layer functions, but basic MAC learning remains grounded in Ethernet frames.

### Hubs, switches, and routers

| Device | Primary processing | Forwarding scope |
|---|---|---|
| Hub | Repeats received signal out other ports; does not learn MACs | Single shared physical domain |
| Layer 2 Switch | Learns source MAC, looks up destination MAC, forwards frames by port | Link-layer domain / VLAN |
| Router or Layer 3 Switch | Looks up IP address and routing table to forward packets between IP networks | Across networks or VLANs |

A switch does not automatically forward an Ethernet frame into a different IP network. When the destination device lies outside the subnet or VLAN, a host typically sends the frame to the default gateway's MAC; a router or Layer 3 device processes the IP packet and builds a new frame on the next link.

## 2. What Is a MAC Address Table?

A **MAC address table** is the data structure a switch uses to map a MAC address to the port on which the switch observed that address. On many devices, this table also records VLAN information to distinguish the same address learned in different Layer 2 domains.

An entry in the table may look like:

| VLAN | MAC Address | Port | Entry Type |
|---:|---|---|---|
| 10 | `00:11:22:33:44:55` | Gi0/1 | Dynamic |
| 10 | `00:11:22:33:44:66` | Gi0/2 | Dynamic |
| 20 | `00:11:22:33:44:55` | Gi0/8 | Dynamic |

The example shows that the same MAC address can appear in different VLANs. The switch uses the pair of VLAN and MAC information to identify the matching entry.

Common entry types:

- **Dynamic entry:** learned automatically by the switch from incoming frames and usually removed after a period without refresh (*aging time*).
- **Static entry:** configured by an administrator, not learned dynamically in the usual manner, and remains until removed or reconfigured.
- **Local or system entry:** some devices retain internal entries for management or the switch's own protocol functions.

Naming, capacity, aging timers, and table display formats depend on the vendor and network operating system. The MAC table is commonly implemented using hardware lookup memory such as CAM or an equivalent structure, though not every platform uses the exact same design.

## 3. How Does a Switch Learn MAC Addresses?

A switch learns addresses from the **source MAC** of incoming frames. Upon receiving a frame, the switch determines the frame's VLAN, reads the source MAC, and records that the address is reachable via the ingress port.

General learning workflow:

1. A frame arrives on a switch port.
2. The switch identifies the VLAN the frame belongs to based on port configuration or a VLAN tag.
3. The switch reads the source MAC address.
4. The switch adds or updates the mapping: VLAN + source MAC → ingress port.
5. The switch reads the destination MAC to decide how to forward the frame.

For example, PC-A with MAC AA:AA:AA:AA:AA:AA connects to port Gi0/1 and sends a frame. The switch learns that in the corresponding VLAN, MAC AA:AA:AA:AA:AA:AA resides behind port Gi0/1. When a frame is later sent back to PC-A, the switch can use this entry to deliver the frame out the correct port.

If the switch already has an entry for the source MAC but a new frame arrives on a different port in the same VLAN, the switch can update the entry to the new port. This is useful when a device moves, but if a MAC alternates repeatedly across multiple ports, it may indicate a Layer 2 loop, misconfiguration, or abnormal device movement. This phenomenon is commonly called **MAC flapping**.

A switch does not need to wait for a packet from every device to build its table. It learns incrementally from live traffic. A silent device may not have a table entry yet; dynamic entries can also expire if not refreshed within the aging time.

## 4. How Does a Switch Forward Frames?

After learning the source MAC, the switch looks up the destination MAC in the MAC table of the corresponding VLAN. There are four key cases.

### 4.1. Known unicast

If the destination MAC is already in the table and the destination port differs from the ingress port, the switch forwards the frame out the learned port. The frame does not need to be sent to every port in the VLAN.

Example:

    PC-A -- Gi0/1 [Switch] Gi0/2 -- PC-B

If the MAC table indicates PC-B's MAC is on Gi0/2, a frame from PC-A to PC-B is forwarded out Gi0/2.

### 4.2. Unknown unicast

If the destination MAC is not in the table, the switch typically **floods** the frame out other ports belonging to the same VLAN, excluding the ingress port. When the destination device responds, the switch learns that device's source MAC and can forward subsequent frames as known unicast.

Unknown-unicast flooding is normal behavior that keeps the network delivering frames when the switch does not yet know the destination's location. Some devices have features to restrict or handle it differently by policy, so do not assume every switch floods under every configuration.

### 4.3. Broadcast

An Ethernet broadcast frame has destination MAC FF:FF:FF:FF:FF:FF. The switch floods broadcast frames to other ports in the same VLAN according to forwarding rules, excluding the ingress port. Broadcasts are not freely forwarded to other VLANs by a standard Layer 2 switch.

For example, an IPv4 ARP Request is normally sent as an Ethernet broadcast to find the MAC corresponding to an IPv4 address within the same Layer 2 network.

### 4.4. Multicast

A multicast MAC address represents a frame sent to a group of devices. Without multicast optimization mechanisms, a switch may flood multicast frames within the VLAN. Features such as IGMP snooping can help the switch send IPv4 multicast traffic only to ports with corresponding group members. Exact handling depends on the multicast protocol and device configuration.

### 4.5. Filtering frames on the ingress port

If the MAC table indicates the destination MAC lies on the same port the frame just entered, the switch typically does not send the frame back out that port. The frame is filtered because the destination device is on the same segment behind the ingress port, or the MAC entry indicates no cross-port forwarding is needed.

## 5. Step-by-Step Example: Two Computers Through One Switch

Suppose PC-A connects to port 1, PC-B connects to port 2, and both belong to VLAN 10. Initially, the switch's MAC table contains neither machine's address.

**First exchange:**

1. PC-A sends a broadcast ARP Request asking who has PC-B's IP address.
2. The switch receives the frame on port 1 and learns PC-A's source MAC → port 1, VLAN 10.
3. Because the destination MAC is broadcast, the switch floods the frame out other ports in VLAN 10, including port 2.
4. PC-B receives the ARP Request and sends a unicast ARP Reply back to PC-A.
5. The switch receives the Reply on port 2 and learns PC-B's source MAC → port 2, VLAN 10.
6. The Reply's destination MAC is PC-A, which is already in the table, so the switch forwards the frame out port 1.

After the exchange, the table may contain:

| VLAN | MAC | Port |
|---:|---|---|
| 10 | MAC-PC-A | 1 |
| 10 | MAC-PC-B | 2 |

Subsequent unicast frames between the two machines can be forwarded directly through the corresponding ports without flooding the entire VLAN.

## 6. VLANs and the Scope of the MAC Table

A **VLAN** (*Virtual LAN*) partitions a physical switch infrastructure into multiple logical Layer 2 domains. Each VLAN has its own broadcast domain. Access ports are typically assigned to one VLAN; trunk links can carry traffic for multiple VLANs using IEEE 802.1Q VLAN tags.

Switches normally maintain MAC information per VLAN. Therefore, a MAC learned in VLAN 10 does not automatically mean that device can be reached in VLAN 20. The same MAC can be learned on different ports in different VLANs.

    VLAN 10: PC-A ──┐                 ┌── PC-C
                    ├── Switch/Trunk ─┤
    VLAN 20: PC-B ──┘                 └── PC-D

VLANs can share the same physical switch or trunk link while keeping separate broadcast domains. For a device in VLAN 10 to communicate with a device in VLAN 20, **inter-VLAN routing** via a router or Layer 3 switch is required along with appropriate policies.

## 7. Aging: Why Must MAC Table Entries Expire?

Devices may power off, move to another port, or change network topology. If a switch kept all dynamic MAC entries forever, the table could retain stale entries and forward frames out the wrong port.

Therefore, dynamic entries typically have an aging timer. When the switch receives a new frame with the corresponding source MAC, the timer can be reset. If no frame refreshes the entry within the configured interval, the entry can be removed. Subsequent frames to that address are handled as unknown unicast until the switch relearns it.

The aging time is a configurable parameter, not a mandatory value identical across all devices. Some protocols or MAC entry types have their own lifetime rules.

## 8. How Do Link-Layer Loops Form?

Switches typically flood broadcast and unknown unicast frames within a VLAN. If switches are connected in a loop without a loop-prevention mechanism, a flooded frame can return to a switch that already forwarded it and continue being sent out other ports. Standard Ethernet frames have no TTL to decrement at each switch, so frames can circulate until dropped by another condition or until the network is overwhelmed.

For example, three switches connected in a triangle:

    Switch A -------- Switch B
       \                /
        \              /
         ------ Switch C

The triangle provides redundant paths if a link fails. But if all three links forward broadcasts uncontrollably, frames can loop around the switches and multiply rapidly.

### Consequences of a loop

- **Broadcast storm:** broadcasts loop and multiply, consuming link bandwidth and switch processing resources.
- **Spike in unknown-unicast flooding:** frames with unknown destinations can also loop across links.
- **MAC flapping:** switches repeatedly learn the same source MAC from different ports as looping frames arrive via multiple paths.
- **Duplicate frames:** destination hosts may receive multiple copies of the same frame.
- **Network instability:** latency spikes, packets are dropped, and services may become unreachable.

A single Layer 2 loop can bring nearly an entire VLAN to a halt even though physical links remain up and switches remain powered on.

## 9. Spanning Tree Protocol (STP)

**Spanning Tree Protocol (STP)** is designed to create a loop-free forwarding topology in an Ethernet network with redundant links. STP allows multiple physical paths to exist, but selects a subset of forwarding links forming a **spanning tree**. Redundant links are placed into a state that does not forward normal data traffic. When the topology changes, the protocol can recompute to open a backup path.

Classic STP is standardized in IEEE 802.1D. Modern deployments typically use RSTP or per-VLAN variants, yet the core principles of root bridge, path cost, and blocking redundant paths remain essential.

### 9.1. Bridge ID and root bridge

Switches exchange control messages called **BPDUs** (*Bridge Protocol Data Units*) to build the tree. Each bridge has a Bridge ID, typically formed from a bridge priority and a MAC address according to protocol rules.

The switch with the best Bridge ID by comparison order is elected as the **root bridge**. In STP, the root bridge serves as the reference point for all other switches to compute the lowest-cost path back to the root.

If an administrator does not configure priorities, a switch with a default value or the lowest/favorable MAC might unexpectedly become the root. Thus, in enterprise networks, administrators typically intentionally select a central or appropriately positioned switch as the primary root and another as a secondary backup root.

### 9.2. Root ports and designated ports

After determining the root bridge:

- Each non-root bridge selects one **root port**, the port with the best path to the root bridge.
- On each network segment, one port is selected as the **designated port**, responsible for forwarding frames from that segment toward/into the spanning tree.
- Remaining ports may be placed in a non-forwarding state to eliminate loops.

Path selection relies on STP criteria such as total path cost, Bridge ID, and Port ID. Path cost typically reflects link speed, though specific tables and calculation rules depend on the standard version and configuration.

### 9.3. Port states

In classic STP, ports have states such as Blocking, Listening, Learning, Forwarding, and Disabled. A port in the Learning state can learn MAC addresses but does not yet forward regular data frames. A Forwarding port both learns MACs and forwards frames.

In RSTP, states are simplified to Discarding, Learning, and Forwarding. RSTP also classifies port roles such as Root, Designated, Alternate, and Backup to achieve faster convergence in many scenarios.

### 9.4. When a primary link fails

Suppose in the triangle topology, STP puts link A–C in a non-forwarding state while path A–B–C is active. If link A–B fails, the protocol detects the topology change and can transition link A–C into the forwarding state after completing the necessary calculations or exchanges.

In this way, STP preserves physical redundancy while allowing only a loop-free logical forwarding structure at any given time. Convergence time depends on STP/RSTP, topology, configuration, and device implementation.

## 10. RSTP and Additional Protection Mechanisms

**Rapid Spanning Tree Protocol (RSTP)** was standardized in IEEE 802.1w and later integrated into bridging standards. RSTP improves convergence speed over classic STP through clearer BPDU handshakes and port role classification.

Common protection features in switched networks include:

- **PortFast or edge port:** allows ports connected to end devices to transition to forwarding faster, assuming the port does not connect to another switch. It should not be enabled carelessly on switch-to-switch links.
- **BPDU Guard:** puts an edge port into a protected/error-disabled state if an unexpected BPDU is received, preventing unauthorized switches plugged into user ports from altering the topology.
- **Root Guard:** prevents a port from unexpectedly becoming a better path toward the root bridge.
- **Loop Guard:** helps detect certain situations where BPDUs stop arriving on a port expected to receive BPDUs, reducing the risk of a port erroneously transitioning to forwarding.
- **Storm control:** rate-limits or alerts on broadcast, multicast, or unknown-unicast traffic exceeding thresholds; this mitigates impact and does not replace STP.

Feature names and exact behaviors vary by vendor. Protection settings must align with port roles and topology design.

## 11. Observing the MAC Table and STP on a Switch

On Cisco IOS or devices with similar CLIs, the following commands are commonly used for inspection. Syntax may vary by model and software version.

    # View the entire MAC address table
    show mac address-table

    # Filter dynamic MAC entries
    show mac address-table dynamic

    # View spanning tree information
    show spanning-tree

    # View spanning tree for a specific VLAN
    show spanning-tree vlan 10

    # View port status and configuration
    show interfaces status

When troubleshooting, you can follow this sequence:

1. Verify that the end device has a physical link and belongs to the right VLAN.
2. Generate traffic from the device so the switch has a chance to learn its source MAC.
3. Check the MAC table to confirm the address is learned on the expected VLAN and port.
4. Check the spanning tree status of the relevant ports.
5. Look for signs of MAC flapping, abnormal broadcast spikes, or continuous topology changes.
6. Check port protection features and trunk/access configuration if errors appear.

Do not conclude there is a loop solely from a single MAC entry changing ports. Cross-check topology, BPDUs, logs, and traffic counters to identify the root cause.

## 12. Self-Check

1. Does a switch learn MAC addresses from a frame's source field or destination field? Why?
2. How does a switch handle known unicast, unknown unicast, and broadcast differently?
3. Why does a MAC table typically associate addresses with both a VLAN and a port?
4. What happens when a dynamic MAC entry reaches its aging timeout?
5. Why can a Layer 2 loop cause broadcast storms and MAC flapping?
6. What roles do the root bridge, root port, and designated port play in STP?
7. How does STP retain redundant links while preventing loops?
8. Why is PortFast suitable for end-device ports but requires caution on switch-to-switch links?

By answering these questions, learners can describe how a switch learns MAC addresses and forwards frames, identify the flooding scope within a VLAN, explain the consequences of Layer 2 loops, and explain how STP/RSTP maintains a loop-free Ethernet forwarding topology.
