# Inspecting Bridge Configuration and Forwarding Between Interfaces

On a virtualization host, two virtual machines may connect to the same bridge yet fail to reach each other. In another case, a VM can ping its gateway yet fails to reach an API over TCP/443. Both are frequently lumped together as “a network error”, even though the places to check are completely different. Immediately enabling IP forwarding, editing routes, disabling firewalls, or deleting VLANs may fail to fix the cause—and can disrupt other guests.

This lesson belongs to the **Local Area Network** chapter in `NETWORK_TROUBLESHOOTING`. It focuses on **Layer 2 bridge** mechanics and per-interface evidence collection: which ports belong to the bridge, whether ports are forwarding, which VLANs are permitted, where MAC addresses are learned, and at which hop packets actually stop. The consistent method is **identify symptom → inspect actual config → observe frames/packets → correlate logs and states → confirm hypothesis**, rather than guessing at config edits.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Distinguish a Layer 2 bridge from a Layer 3 router, NAT, and virtual switch; identify when `ip_forward` applies and when it does not.
- Inspect bridges and ports using `ip`, `bridge`, `ethtool`, `tcpdump`, and interface counters.
- Read the Forwarding Database (FDB), Spanning Tree Protocol (STP) state, VLAN filtering config, PVIDs, and ingress/egress flags.
- Trace ARP, ICMP, and TCP between two interfaces to pinpoint where frames disappear.
- Build an isolated network namespace/veth/bridge lab, inject a controlled fault, verify, and clean up resources.
- Write a diagnostic record documenting evidence, impact scope, candidate causes, and distinguishing tests.

## 2. How Does a Bridge Forward Frames?

An **Ethernet bridge** connects ports at **Layer 2**. It learns the **source MAC address** of incoming frames to build an FDB mapping **MAC → port/VLAN**, then uses the destination MAC to pick the egress port.

Example with two VMs in subnet `10.30.0.0/24` connected via bridge `br0`:

~~~mermaid
flowchart LR
    A["VM-A<br/>10.30.0.11<br/>MAC AA:..:11"] --> P1["tap-a<br/>bridge port"]
    P1 --> B["Linux bridge br0<br/>FDB, VLAN, STP"]
    B --> P2["tap-b<br/>bridge port"]
    P2 --> C["VM-B<br/>10.30.0.12<br/>MAC BB:..:12"]
    B --> P3["enp2s0<br/>uplink"]
    P3 --> S["Physical switch / external network"]
~~~

When VM-A sends IP traffic to VM-B on the same subnet, A normally emits a broadcast **ARP request** asking for `10.30.0.12`'s MAC. If both reside in the same valid VLAN domain, the bridge floods the broadcast across eligible ports. VM-B replies with an ARP reply; once A knows the MAC, A sends unicast frames. The bridge learns source MACs from permitted traffic and forwards frames to the matching port per its FDB.

| Frame type | Typical bridge behavior | What to verify |
| --- | --- | --- |
| Unicast with learned destination MAC | Forwarded out the port matching MAC/VLAN | Does the FDB hold the entry with the right port and VLAN? |
| Unicast with unknown destination MAC | Normally flooded to eligible ports in that VLAN except ingress | Is flooding disabled, or are port isolation/filters active? |
| Broadcast (e.g., ARP request) | Flooded within the matching broadcast domain/VLAN | Do ports share the VLAN without STP/filter blocks? |
| Multicast | May flood or be steered by multicast snooping | Are multicast groups, snooping, router ports, and memberships right? |

A bridge **does not need its own IP address to switch frames between ports**. When the host itself participates at Layer 3 on that network, the management/host IP is normally assigned to the **bridge interface `br0`**, rather than placing an IP from the same network directly on individual enslaved member ports. Non-standard setups can complicate ARP and routing behavior.

### How Does a Bridge Differ from a Router, NAT, and Switch?

| Mechanism | Primary forwarding decision | Forwarding/routing state | Example |
| --- | --- | --- | --- |
| Ethernet bridge (L2) | Destination MAC, VLAN, port state | FDB, bridge VLAN/STP | `tap-a` ↔ `tap-b` on the same network |
| Router (L3) | Destination IP, route/policy, TTL/Hop Limit | Routing table, interface/next hop | `10.30.0.0/24` ↔ `10.40.0.0/24` |
| NAT | Address/port translation on IP flows | NAT/conntrack state and policies | VM using private IP reaches Internet |
| Virtual switch / vSwitch | Software switching inside hypervisor/OS | Port groups, VLANs, policies, MAC learning | Linux bridge, OVS, or Hyper-V vSwitch |

**A common misconception:** `net.ipv4.ip_forward=0` **does not stop a Linux bridge from forwarding Layer 2 frames**. `ip_forward` controls Linux **Layer 3 IP forwarding**; a bridge switches frames using its own L2 logic. A host can both bridge locally and route/NAT at a boundary, so determine the exact packet path before touching sysctl settings.

## 3. Practice Scenario and Initial Hypotheses

A Linux host uses `br0` to join two VMs plus an uplink to a physical switch:

| Object | Example address/config | Role |
| --- | --- | --- |
| VM-A on `tap-a` | `10.30.0.11/24`, MAC `02:00:00:00:00:11` | Traffic source |
| VM-B on `tap-b` | `10.30.0.12/24`, MAC `02:00:00:00:00:12` | Target destination |
| Bridge `br0` | VLAN-aware bridge; host may hold IP on `br0` | Switches frames among ports |
| `enp2s0` | Uplink to physical switch | Connects to LAN outside the host |
| Service VLAN | VLAN `30` | Expected broadcast domain for both VMs |

**Symptom:** VM-A cannot ping VM-B, yet both guest interfaces show “UP”. That is only the starting clue. Hypotheses to distinguish:

1. A virtual port is not attached to the right bridge, or a physical/virtual port lacks carrier.
2. STP is blocking a port, or the port is not in a forwarding state.
3. VLAN `30` / PVID / untagged settings mismatch across ports or uplink.
4. Frames are dropped by a bridge firewall, switch policy, port isolation, or hypervisor rule.
5. The FDB learned a MAC on the wrong port, hasn't learned it due to lack of traffic, or experiences a loop/MAC flapping.
6. The bridge forwards frames normally, while the target VM blocks ARP/ICMP, has wrong IP/subnet settings, or fails at a higher layer.

Interface names, IPs, and VLANs here are **illustrative**, not pre-existing configs on your machine. Run every measurement on the exact host, namespace, VM, or switch showing the symptom.

## 4. Inspecting Bridge Configuration Before Generating Traffic

### 4.1. List Bridges, Ports, and Link States

On Linux with `iproute2`:

~~~bash
# Which bridges exist? Inspect details including vlan_filtering and stp_state
ip -d link show type bridge

# See which bridge each port belongs to and its STP/bridge-port state
bridge link show
bridge link show master br0

# Check administrative UP, LOWER_UP/carrier, MTU, and master
ip -d link show dev br0
ip -d link show dev tap-a
ip -d link show dev tap-b
ip -d link show dev enp2s0

# Inspect interfaces and IPs (if host has an IP on the bridge)
ip address show
~~~

Look for:

- `master br0` on `tap-a`, `tap-b`, and the uplink: are the ports attached to the right bridge?
- `UP` is administrative state enabling the interface; `LOWER_UP` indicates lower-layer link/carrier where applicable. Never treat `UP` alone as proof of network reachability.
- `state forwarding` on a bridge port: the port is allowed to forward frames per bridge/STP logic; `blocking`/`listening`/`learning` indicates it is not forwarding yet. State depends on STP enablement and bridge configuration.
- `vlan_filtering 1` on the bridge: the bridge enforces VLAN filtering via its bridge VLAN table. When `0`, do not assume bridge VLAN entries represent enforced filtering policy.
- MTU across interfaces: check when small packets work and large packets fail, especially with VLAN tags, tunnels, or overlays.

Also inspect physical link/carrier if an uplink is involved:

~~~bash
ip -s link show dev enp2s0
ethtool enp2s0
~~~

`ethtool` may not support all virtual interfaces and often needs elevated privileges. On physical NICs, check link detected, speed/duplex, and error/drop counters; on veth/tap interfaces, inspect both ends and the process owning the tap device. A port with clean carrier can still be blocked by a switch VLAN or ACL.

### 4.2. Read VLAN Membership, PVID, and Egress Tagging

~~~bash
# Show the full bridge VLAN table per port
bridge vlan show

# Inspect specific ports
bridge vlan show dev tap-a
bridge vlan show dev tap-b
bridge vlan show dev enp2s0

# Depending on iproute2 version, -d shows additional details
bridge -d vlan show
~~~

On a bridge with `vlan_filtering 1`, distinguish:

- **VID (VLAN ID):** VLANs the port is permitted to carry.
- **PVID:** VLAN assigned to **incoming untagged** frames on that port (per ingress rules).
- **Egress Untagged:** frames in that VLAN leave the port **without a VLAN tag**.
- **Tagged egress:** outbound frames carry a VLAN tag, typical on trunks; the far end must expect the same VLAN.

Expected configuration example:

| Port | Intended usage | VLAN 30 | Interpretation |
| --- | --- | --- | --- |
| `tap-a` | VM does not tag VLANs itself | `30 PVID Egress Untagged` | Untagged frames from VM-A enter VLAN 30 |
| `tap-b` | VM does not tag VLANs itself | `30 PVID Egress Untagged` | VM-B shares the same L2 domain |
| `enp2s0` | Uplink trunk | `30` tagged | Far-side switch must carry VLAN 30 |

If `tap-a` has PVID 30 while `tap-b` has PVID 40, the two VMs are in separate broadcast domains despite sharing an IP subnet. If the uplink trunk omits VLAN 30, the two local VMs can still talk while external VLAN 30 hosts remain unreachable.

**Do not stop at seeing `30` in the output:** check whether VLAN filtering is enabled, PVID handles untagged ingress, egress tagging/untagging matches, and the external switch/hypervisor matches. Never add or remove VLANs on a production bridge before checking impact on other active VMs.

### 4.3. Check MAC Learning and the FDB

~~~bash
# FDB for the specific bridge; includes dynamic and system entries depending on driver
bridge fdb show br br0

# Inspect a specific port when needed
bridge fdb show dev tap-a
bridge fdb show dev tap-b
~~~

Suppose after generating traffic the FDB shows dynamic entries like this (illustrative only):

~~~text
02:00:00:00:00:11 dev tap-a vlan 30 master br0
02:00:00:00:00:12 dev tap-b vlan 30 master br0
~~~

A bridge **learns source MACs from incoming frames** rather than polling the network for all MACs. Thus **a missing MAC before traffic is generated does not prove the bridge is broken**. Entries marked `self`, `permanent`, `local`, `static`, or multicast entries serve different purposes than dynamic VM entries.

If the same MAC jumps continuously between ports (*MAC flapping*), suspect an L2 loop, miswired links, bonding/teaming issues, or duplicate MACs; gather bridge/switch logs and captures to confirm. If VM-A's MAC is absent even after VM-A emits ARP, check whether frames actually enter `tap-a`, whether learning is enabled on the port, and how VLANs are classified.

### 4.4. Verify STP and Special Port Attributes

STP prevents L2 loops by keeping redundant links out of forwarding in cyclic topologies. On STP-enabled setups, a `blocking` port may reflect **active loop protection**, not a malfunction. When multiple switches/vSwitches exist, inspect states on both sides.

~~~bash
# Bridge: stp_state, vlan_filtering, and related options
ip -d link show dev br0

# Port: state, learning, flood, hairpin, guard, root_block, etc., depending on version
bridge -d link show
~~~

Port attributes often overlooked:

| Attribute | Potential effect | When to check |
| --- | --- | --- |
| STP state | Blocking/learning ports do not forward normal user traffic | Redundant links, loops, or newly brought-up links |
| `learning` | Enables/disables source MAC learning | FDB remains empty despite traffic |
| `flood` / `bcast_flood` / `mcast_flood` | Suppresses unknown unicast, broadcast, or multicast flooding | ARP/broadcast or unknown unicast fails to reach port |
| `isolated` | Isolates traffic among ports marked isolated | Two VMs on the same bridge cannot communicate |
| `hairpin` | Allows frames to leave out the same port they entered | Multiple endpoints behind one port, certain NAT/virtualization setups |
| `guard`, `root_block` | STP protection controls | Port locked after unexpected BPDUs/topology events |

Never disable STP, flood controls, or port isolation just to make a ping pass. Careless changes can spark broadcast storms or break network boundaries. Understand the design intent, failure domain, and change window first.

## 5. Tracing Frames to Pinpoint the First Failing Hop

**The strongest evidence** when suspecting a bridge fault is observing the same traffic on both the **ingress port** and **egress port**. Capture simultaneously at relevant points with `tcpdump` or another authorized tool.

From VM-A, emit recognizable traffic:

~~~bash
# Run inside VM-A if authorized to test
ping -c 3 10.30.0.12

# Inspect ARP/neighbor state inside VM-A
ip neigh show
~~~

On the Linux host, open two terminals:

~~~bash
# Terminal 1: ingress from VM-A into the bridge
sudo tcpdump -eni tap-a 'arp or icmp'

# Terminal 2: egress from the bridge toward VM-B
sudo tcpdump -eni tap-b 'arp or icmp'
~~~

`-e` prints Ethernet MAC headers; `-n` keeps numeric addresses; `-i` selects the interface. To inspect a VLAN-tagged uplink, use:

~~~bash
sudo tcpdump -eni enp2s0 'vlan or arp or icmp'
~~~

**Capture caveats:** hardware offloading, VLAN stripping, kernel capture placement, and capturing on `any` can alter how VLAN tags, checksums, or packet copies appear compared to the physical wire. When results conflict, compare across points (VM, tap/veth, uplink, switch), account for offloading, and verify with counters/logs; never assume “no tag in `tcpdump`” proves no tag exists on the wire.

### 5.1. Read the ARP → ICMP Sequence Instead of Just a Ping Result

On the same subnet, the normal sequence is:

~~~text
VM-A   → ARP who-has 10.30.0.12 tell 10.30.0.11
VM-B   → ARP reply 10.30.0.12 is-at 02:00:00:00:00:12
VM-A   → ICMP echo request 10.30.0.11 -> 10.30.0.12
VM-B   → ICMP echo reply   10.30.0.12 -> 10.30.0.11
~~~

Observations narrow down causes:

| Evidence | Valid conclusion | Next check |
| --- | --- | --- |
| No ARP from A seen on `tap-a` | Traffic never reached the observed ingress | VM route/subnet, VM NIC, tap mapping, capture interface |
| ARP seen on `tap-a` but missing on `tap-b` | Dropped/blocked between the two points | VLAN, STP, flooding, bridge rules, port isolation |
| ARP request reaches `tap-b`, no reply seen | Request reached B's side; no response from B | B's IP/NIC config, guest firewall, ARP policy, capture inside B |
| ARP reply appears at B's side but not A's | Return path blocked/dropped | FDB, return VLAN, port state, filters, uplink |
| ARP completes, ICMP request reaches B, no reply | L2 delivered the request to B; fault likely in B or ICMP policy | Guest firewall, ICMP settings, IP stack, capture inside B |
| Bidirectional ICMP works, app TCP fails | L2 works for tested traffic; inspect layers 3/4/7 | TCP port, asymmetric route, DNS, TLS, HTTP, backend logs |

`ip neigh show` reporting `INCOMPLETE` or `FAILED` indicates neighbor resolution failed, yet **is not enough to blame the bridge**. VM-B might ignore ARP due to wrong IP, guest policy, or frames never reaching the guest. Rely on dual-ended captures.

If traffic crosses the uplink, compare `tap-a` → `enp2s0` → external switch port → destination. Never blame the Linux bridge without observing the far side of the switch.

### 5.2. Use Counters to Corroborate Captures

~~~bash
ip -s link show dev tap-a
ip -s link show dev tap-b
ip -s link show dev enp2s0
ip -s link show dev br0
~~~

Record values before and after a brief test. Rising RX/TX or dropped/error counters show where traffic or drops occur, though bridge, veth/tap, NIC, and offload counters behave differently. **Counters do not replace packet captures**, and rising RX/TX does not prove the guest accepted application frames.

## 6. When Config Looks Right Yet Frames Still Drop

### 6.1. Layer 2 Firewalls, Bridge Netfilter, and System Policies

Beyond VLANs and STP, frames can be dropped by bridge or host filtering policies. On modern Linux, `nftables` includes a `bridge` family for L2 traffic. If the `br_netfilter` kernel module is loaded and enabled, bridged IP traffic may also pass through traditional IP firewall hooks. Virtualization and container engines may install their own rules or policies as well.

**Inspect only—do not delete rules:**

~~~bash
# View active ruleset (may require root)
sudo nft list ruleset

# Check if bridge netfilter module is loaded
lsmod | grep br_netfilter

# This sysctl key may not exist if the module is not loaded
sysctl net.bridge.bridge-nf-call-iptables
~~~

If `sysctl` reports a missing key, that may simply mean `br_netfilter` is unloaded; do not assume the bridge is broken. On systems using legacy iptables/ebtables or hypervisor-managed rules, inspect the active framework and hooks. Seeing a `drop` rule in a ruleset **is not enough**: prove the rule matches the failing traffic/port/VLAN using counters, traces, or logs.

### 6.2. Physical Switch, VLAN Trunks, and Port Protection

When traffic traverses `enp2s0`, Linux config may be spotless while the external switch sets the port to a different access VLAN, omits VLAN 30 from the trunk, or triggers port security, MAC limits, or BPDU Guard. When ARP leaves `enp2s0` yet never reaches the peer, check switchport config, VLAN status, MAC address table, error/discard counters, and switch logs. Do not blame a device without evidence.

### 6.3. Wi-Fi and Virtualization Environments

A bridge attaching guests over a **Wi-Fi client (station)** interface often does not behave like wired Ethernet bridging: standard 3-address STA mode forbids transparently carrying multiple MACs behind one station. Check whether 4-address (WDS) mode or another hypervisor networking mode is needed. Never assume “same bridge means guest MACs pass over Wi-Fi”.

Some virtual switches (Open vSwitch, Hyper-V, other hypervisor vSwitches) maintain flow tables, port groups, VLANs, and security policies **separate from Linux bridge tools**. If interfaces belong to OVS or another vSwitch rather than the kernel Linux bridge, `bridge fdb show` will not reflect that datapath. Verify the actual datapath first and use the matching toolset.

### 6.4. Signs of Loops and MAC Flapping

Sudden spikes in broadcast/unknown-unicast traffic, MACs jumping across ports, elevated switch/host CPU, or duplicate frames signal a possible L2 loop. When a loop is suspected, **prioritize containment under approved incident procedures**, inspecting STP/root topology, physical/virtual links, and logs. Never blindly disable STP or force all ports to forwarding, as that can worsen the outage.

## 7. Isolated Lab: Building a Bridge Between Two Network Namespaces

This lab helps separate **working bridge config**, **port down**, and **application-layer failure** with direct evidence. It requires Linux with `iproute2`, `CAP_NET_ADMIN`/sudo privileges, and an isolated test host. These commands **create and delete interfaces and namespaces**, so **never run them on production hosts or hosts with colliding interface names**. The lab does not touch physical NICs.

### 7.1. Create Two Simulated VMs Using Namespaces and Veths

Run sequentially on the lab host:

~~~bash
# Two namespaces acting as Host A and Host B
sudo ip netns add ns-lan-a
sudo ip netns add ns-lan-b

# Two veth pairs: one end inside each namespace, the other on the host
sudo ip link add veth-a type veth peer name veth-a-br
sudo ip link add veth-b type veth peer name veth-b-br

# Create the bridge on the host
sudo ip link add name br-lab type bridge

# Move one end of each veth pair into its namespace
sudo ip link set veth-a netns ns-lan-a
sudo ip link set veth-b netns ns-lan-b

# Attach the remaining ends to the bridge
sudo ip link set veth-a-br master br-lab
sudo ip link set veth-b-br master br-lab

# Bring up the bridge and bridge ports
sudo ip link set br-lab up
sudo ip link set veth-a-br up
sudo ip link set veth-b-br up

# Assign IPs to both endpoints in the same subnet
sudo ip netns exec ns-lan-a ip link set lo up
sudo ip netns exec ns-lan-a ip address add 10.99.0.11/24 dev veth-a
sudo ip netns exec ns-lan-a ip link set veth-a up

sudo ip netns exec ns-lan-b ip link set lo up
sudo ip netns exec ns-lan-b ip address add 10.99.0.12/24 dev veth-b
sudo ip netns exec ns-lan-b ip link set veth-b up
~~~

In this lab we **assign no IP to `br-lab`**, configure no gateway, do not enable `ip_forward`, and configure no NAT. Both namespaces communicate across the L2 bridge because they share a subnet.

### 7.2. Verify Port Table, FDB, and Packets

~~~bash
bridge link show master br-lab
ip -d link show dev br-lab

# Ping endpoint B from endpoint A
sudo ip netns exec ns-lan-a ping -c 3 10.99.0.12

# After generating traffic, inspect MACs learned on the bridge
bridge fdb show br br-lab

# Inspect endpoint A's ARP neighbor entry
sudo ip netns exec ns-lan-a ip neigh show
~~~

If ping succeeds, it proves **L2 forwarding between the two veths works** in the lab. It does not validate production networks, physical uplinks, or external TCP/TLS/HTTP.

To watch exact ARP/ICMP frames, open two terminals **before pinging**, capturing one port in each:

~~~bash
# Terminal 1
sudo tcpdump -eni veth-a-br 'arp or icmp'

# Terminal 2
sudo tcpdump -eni veth-b-br 'arp or icmp'
~~~

If the neighbor cache still holds an entry, subsequent pings may not emit fresh ARP Requests. You can observe ICMP or test a fresh endpoint; to force new ARP in the lab, do so strictly inside the lab namespace—never flush neighbor tables on production hosts.

### 7.3. Inject a Controlled Fault, Measure, and Recover

Inside the **isolated lab**, take down B's bridge port, re-test, and bring it back up:

~~~bash
sudo ip link set veth-b-br down

# Check port state and test traffic from A
bridge link show master br-lab
sudo ip netns exec ns-lan-a ping -c 2 -W 1 10.99.0.12

# Restore the port and re-test
sudo ip link set veth-b-br up
sudo ip netns exec ns-lan-a ping -c 3 10.99.0.12
~~~

While `veth-b-br` is down, traffic from A has no bridge path to endpoint B. Captures on `veth-a-br` still see ARP/ICMP from A, while B's port sees nothing forwarded. This verifies the **non-forwarding port** hypothesis via a single known change. After bringing the port back up and letting state settle, the test should pass unless another fault exists.

### 7.4. Clean Up Lab Resources Properly

Run only if you used the exact lab names above:

~~~bash
# Delete namespaces; veth interfaces inside and their host peers are removed
sudo ip netns del ns-lan-a
sudo ip netns del ns-lan-b

# Delete the empty lab bridge
sudo ip link del br-lab
~~~

If the lab stopped partway, check which objects were actually created before deleting. Never run wildcard deletions or touch a bridge serving real VMs.

## 8. Operational Diagnostic Workflow

When a VM or container fails to communicate across a bridge, follow this sequence:

1. **Bound the symptom:** record source/destination, subnet, VLAN, port, protocol, and timestamp; how many endpoints are affected? Is it host-local only or also across the uplink?
2. **Verify topology:** confirm the exact bridge/vSwitch in use; map VM NIC → tap/veth → bridge port → uplink and switch port. Check `master`, carrier, port state, and MTU.
3. **Inspect L2 policies:** for VLAN-aware bridges, verify `vlan_filtering`, VID, PVID, and tagged/untagged settings; check STP, isolation, hairpin, and flood/learning flags as relevant.
4. **Generate a small, recognizable test:** ARP or ping between two verified same-subnet IPs; for TCP tests, record target IP and port. Capture on both sides of the suspect boundary.
5. **Correlate FDB/neighbor/counters/logs:** which port learns the source MAC, does an ARP reply return, which drop counters rise, and do firewall/switch logs match the packet?
6. **Write conclusion and distinguishing test:** identify the last hop showing valid frames and the first hop missing them; list evidence and hypotheses before proposing a controlled change.

~~~mermaid
flowchart TD
    A["Connectivity failure between two endpoints"] --> B["Confirm subnet, VLAN, and bridge path"]
    B --> C{"Right bridge, port UP and forwarding?"}
    C -->|"No"| D["Inspect master, link, STP, and port mapping"]
    C -->|"Yes"| E{"Are VID/PVID/tagging compatible on both ends?"}
    E -->|"No"| F["Inspect VLAN design, trunk/access config"]
    E -->|"Yes"| G["Capture ARP/traffic at ingress and egress"]
    G --> H{"Did frames cross the bridge boundary?"}
    H -->|"No"| I["Investigate FDB, flooding, isolation, ACLs, and bridge firewall"]
    H -->|"Yes"| J["Inspect destination endpoint, return path; then IP/TCP/TLS/HTTP"]
    D --> K["Collect more evidence; change only after confirming cause"]
    F --> K
    I --> K
    J --> K
~~~

### Quick Symptom Identification Table

| Symptom | Well-supported suspect | Additional evidence needed |
| --- | --- | --- |
| Bridge exists but VM port is missing | Tap/veth mapping, hypervisor config | `bridge link`, `ip -d link`, VM NIC mapping |
| Port on right bridge but lacks carrier | Veth peer, tap owner, cable/NIC/switch uplink | `ip link`, `ethtool`, link up/down logs |
| ARP present on ingress, missing on egress | VLAN, STP, flooding/filter, port isolation | `bridge vlan`, `bridge link`, dual-port capture, rule counters |
| ARP present on egress, peer never replies | Peer IP/guest NIC, guest firewall, or endpoint ARP policy | Capture inside guest, IP/subnet, neighbor state |
| MAC appears on unexpected port | Wrong VM mapping, loop, duplicate MAC, unusual uplink | FDB over time, switch MAC table, cabling topology |
| Same-host VMs talk, off-host endpoints fail | Uplink, switchport, trunk VLANs, security policy | Capture on uplink and switch, VLAN/ACL/counters |
| ARP and ping succeed while TCP fails | Listener, return route, IP/TCP firewall, or service | SYN/SYN-ACK/RST, firewall logs, `ss`/`curl` |
| TCP/TLS succeed while HTTP fails | Reverse proxy, backend, app, auth | HTTP status, request ID, access/error logs |

## 9. Incident Record Template and How to Conclude

~~~text
Timestamp, timezone:
Source/destination (VM, container, host), interfaces and MACs:
Subnet, VLAN, and expected behavior:
Actual bridge/vSwitch, ingress/egress ports, uplink:
UP/carrier/forwarding state, STP:
vlan_filtering, VID/PVID, tagged/untagged:
Source/destination FDB MACs and ARP neighbors:
Ingress capture (frames, timestamps):
Egress capture (frames, timestamps):
Firewall, switch, and hypervisor counters/logs:
Last hop confirmed working:
First hop where traffic was not observed:
Hypotheses and distinguishing test:
Conclusion, impact, and change plan if needed:
~~~

**Example of an evidence-backed conclusion:**

> **Symptom:** VM-A (`10.30.0.11`) cannot ping VM-B (`10.30.0.12`); both guest NICs show UP.
>
> **Observations:** `tap-a` and `tap-b` are both ports on `br0` in forwarding state. The bridge has `vlan_filtering 1`; `tap-a` classifies untagged frames into VLAN 30, while `tap-b` classifies untagged frames into VLAN 40. A capture on `tap-a` shows ARP requests from A; a simultaneous capture on `tap-b` shows no corresponding request.
>
> **Provisional conclusion:** The two ports are in different VLAN domains, so ARP is not forwarded from A to B. **Verification check:** verify the VLAN design for both VMs and the VLAN settings on both ports; only after confirming both hosts should share a VLAN should a config change be proposed for an approved maintenance window.

This example shows how **port state + VLAN + capture** pinpoint the fault. There is zero reason here to enable `ip_forward` or alter guest routes first.

## 10. Self-Check Exercises

**Q1.** Two namespaces in the same subnet attach to a Linux bridge with no IP on the bridge, and `net.ipv4.ip_forward=0`. Can they ping each other?

**Hint:** Yes, provided the bridge, ports, VLANs, ARP, and endpoints work; Layer 2 forwarding does not depend on Layer 3 IP forwarding.

**Q2.** `bridge fdb show br br0` does not list VM-B's MAC immediately after VM-B boots. Can you conclude VM-B cannot connect?

**Hint:** Not yet. Dynamic FDB entries are learned from source MACs of traffic. Send a controlled packet and capture ingress; also distinguish system/permanent entries from dynamic ones.

**Q3.** `tap-a` and `tap-b` both have `master br0` and are `UP`. The bridge has `vlan_filtering 1`; `tap-a` uses VLAN 30 PVID untagged and `tap-b` uses VLAN 40 PVID untagged. Why does A's ARP broadcast not appear on B?

**Hint:** Frames entering A are classified into VLAN 30, and port B is not in VLAN 30. Before modifying anything, check whether network design actually intends both endpoints to share a VLAN.

**Q4.** A capture on `tap-a` sees the ARP request, and `tap-b` also sees the request, yet no reply appears. Which hop is proven working and where should you measure next?

**Hint:** Frames from A crossed the bridge to port B. Next, measure inside guest B and check its IP, interface, ARP, and guest firewall; there is not enough evidence to blame the bridge.

**Q5.** A switch port is STP blocking due to a cyclic topology. Should you force it to forwarding to restore connectivity quickly?

**Hint:** Never edit by guesswork. Blocking may be actively preventing a loop; inspect the STP root/topology, redundant links, and logs. Uncontrolled forced forwarding can trigger a broadcast storm.

## Takeaways

**Bridges forward by MAC/VLAN and port state; routers forward by IP/route.** To diagnose failures between interfaces, inspect from ingress to egress: is the port on the right bridge, is it forwarding, do VLAN/PVID settings match, does the FDB learn the MAC properly, and does ARP/traffic cross the boundary? Only with concrete evidence should you pivot to firewalls, routing, TCP, TLS, and HTTP or propose config changes. That keeps LAN isolation verifiable and repeatable.
