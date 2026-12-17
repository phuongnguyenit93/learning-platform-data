# Checking Access VLANs, Trunks, and Tagging on the Wire

A PC plugs in a cable, link lights turn on, and the OS reports the NIC as **Up**, yet the machine fails to obtain a DHCP address or can reach only part of the network. In another office, the staff VLAN works normally while the camera VLAN cannot cross the uplink between two switches. These symptoms can stem from an **access port assigned to the wrong VLAN**, a **trunk not allowing the required VLAN**, **both ends of a trunk interpreting untagged traffic differently**, or an entirely different issue such as DHCP relay, ACLs, or routing.

This lesson belongs to the **Local Area Network** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to use configuration, traffic, and log observations to isolate network issues from the link layer up through IP, routing, TCP, TLS, and HTTP—prioritizing systematic verification over guessing at VLAN changes. Device names, VLAN numbers, addresses, and simulated outputs in this lesson are illustrative examples, not live infrastructure data.

## 1. What Will You Be Able to Do?

After this lesson, you will be able to:

1. Distinguish **access ports**, **trunk ports**, **VLAN IDs**, **native/untagged VLANs**, **PVID**, and the structure of an IEEE 802.1Q tag.
2. Trace a frame's path from a workstation across switches and identify where it is tagged, untagged, or dropped.
3. Inspect both ends of a trunk link: port mode, allowed VLANs, native VLAN, STP/LACP state, MAC tables, and counters.
4. Combine DHCP, ARP/NDP, IP, gateway, route, packet capture, and service tests to distinguish VLAN faults from Layer 3–7 faults.
5. Write an incident report containing source, destination, hypotheses, control tests, diagnostic evidence, and post-fix verification criteria.

## 2. Background: What Is a VLAN and What Does It Do?

A **VLAN (Virtual LAN)** divides a switched Ethernet infrastructure into separate logical broadcast domains. Two hosts in the same VLAN can normally exchange Layer 2 frames across switches that have a valid forwarding path. Two hosts in **different VLANs** generally need a Layer 3 device (router, firewall, or L3 switch) for **inter-VLAN routing**, subject to ACLs and policies.

Example:

| VLAN | Simulated purpose | Example IPv4 subnet | Expected gateway |
|---|---|---|---|
| `10` | Device management | `10.10.10.0/24` | `10.10.10.1` |
| `20` | Staff | `10.10.20.0/24` | `10.10.20.1` |
| `30` | Cameras | `10.10.30.0/24` | `10.10.30.1` |
| `999` | Dedicated native VLAN, unused for endpoints | No user subnet configured | Gateway not required |

This is purely a design convention. **A VLAN ID does not automatically dictate a subnet**; networks can use different subnets and policies. Two hosts with IPs in the same subnet but on two isolated VLANs still cannot exchange ARP directly. Conversely, hosts in the same VLAN may still fail to communicate due to wrong subnet masks, host firewalls, or NAC restrictions.

### 2.1. Access Port: Connecting Endpoints

A switch port in **access** mode is typically used for PCs, printers, cameras, or ordinary endpoints:

- Ethernet frames **without an 802.1Q tag** arriving on the port are assigned to the access VLAN (or the port's PVID, depending on vendor terminology).
- When the switch forwards frames belonging to that VLAN out an access port, they are usually transmitted **without an 802.1Q tag**.
- The switch still tracks the frame's internal VLAN to learn MACs, make forwarding decisions, and enforce broadcast domain boundaries.
- Deployments with a **voice VLAN**, IP phones, APs, hypervisors, or “hybrid/general” modes may accept both tagged and untagged frames; do not assume every port labeled “access” carries strictly one frame format across all vendors.

Crucially, an ordinary Windows workstation plugged into an access port will **not necessarily see any VLAN tag** in Wireshark. Not seeing tags on a workstation does not prove the switch is misconfigured.

### 2.2. Trunk Port: Carrying Multiple VLANs Over One Link

A **trunk** between switches, a router-on-a-stick, a firewall, an access point, or a hypervisor typically uses **802.1Q tags** to distinguish frames from multiple VLANs sharing one cable/link.

Example of two switches connected via `Gi1/0/48`:

```text
 PC-A                         SW-A                          SW-B                     PC-B
10.10.20.11             Gi1/0/1 | Gi1/0/48            Gi1/0/48 | Gi1/0/2       10.10.20.12
  VLAN 20  ------------------ [Access VLAN 20] ==== [802.1Q trunk] ==== [Access VLAN 20] -----+
                                untagged in     tagged VLAN 20         untagged out
```

Path of a frame from PC-A to PC-B when healthy:

1. PC-A sends a normal Ethernet frame, **untagged**.
2. SW-A receives the frame on the VLAN 20 access port and classifies it into **VLAN 20**.
3. SW-A forwards the frame over the trunk, **inserting VLAN ID 20 tag** on the wire (assuming VLAN 20 is sent tagged).
4. SW-B reads the tag, identifies the frame as belonging to VLAN 20, and looks up the destination port within VLAN 20.
5. SW-B transmits the frame out the VLAN 20 access port, **stripping the tag** before it reaches PC-B.

The same uplink can carry VLAN 10 and VLAN 30 as well, but only when configuration and forwarding states on both ends support those VLANs.

### 2.3. What Is Inside an 802.1Q Tag?

In standard 802.1Q Ethernet, the tag is **4 bytes** long, inserted between the source MAC address and the original EtherType/Length field:

```text
+----------+----------+-------------+----------------+--------------------+
| Dst MAC  | Src MAC  | TPID (2 B)  | TCI (2 B)      | EtherType + Payload|
+----------+----------+-------------+----------------+--------------------+
                          0x8100       PCP | DEI | VLAN ID
                                       3 b   1 b   12 b
```

- **TPID (Tag Protocol Identifier):** typically `0x8100` for standard 802.1Q.
- **PCP (Priority Code Point, 3 bits):** 802.1p priority information; does not determine the VLAN.
- **DEI (Drop Eligible Indicator, 1 bit):** drop eligibility under congestion, per device policy.
- **VID (VLAN ID, 12 bits):** identifies the VLAN; normal usable range is **1–4094**. `0` indicates a priority-tagged frame (carrying priority only, not an independent VLAN 0); `4095` is reserved.
- With **Q-in-Q / 802.1ad**, a frame may carry outer and inner tags (for instance outer TPID `0x88a8`); behavior depends on platform, so do not assume every trunk uses double tagging.

802.1Q increases Ethernet frame length on the wire. When evaluating MTU, jumbo frames, or large-frame failures, distinguish **IP MTU** from total Ethernet frame size including tags and related overhead.

## 3. Native VLAN, PVID, Tagged, and Untagged

### 3.1. What Is a Native VLAN?

In many enterprise IEEE 802.1Q trunk designs, a **native VLAN** specifies which VLAN is assigned to **untagged frames** received on a trunk port. On many platforms, egress traffic for the native VLAN is also sent **untagged** by default; some platforms allow enabling native VLAN tagging or rejecting untagged traffic. Always verify actual behavior from device configuration and documentation.

**PVID (Port VLAN ID)** is the value used to classify incoming untagged or priority-tagged frames on a port in many implementations; on some switch OSes, a trunk's PVID corresponds to the VLAN receiving untagged traffic, though “native VLAN” and “PVID” are not strictly identical across all vendors.

### 3.2. Consequences When Trunk Ends Disagree

Suppose SW-A sets native VLAN 999 while SW-B sets native VLAN 10:

```text
SW-A trunk native VLAN 999   === link ===   SW-B trunk native VLAN 10
          untagged frame ------------------> classified by SW-B into VLAN 10
```

If an untagged frame actually traverses the trunk, **the two ends can classify it into different VLANs**. Exact behavior depends on the platform: switches may log mismatch warnings, drop frames, enforce native tagging, or block the port by policy. Never assume every system automatically causes a “VLAN leak”; check counters, logs, and forwarding state.

In operational designs, it is common practice to **align the native VLAN and tagged/untagged policy on both ends**, avoid using the native VLAN for user traffic when organizational standards allow, and permit only required VLANs on trunks.

### 3.3. Allowed VLANs Do Not Equal Operational Forwarding VLANs

A trunk might be configured as:

```text
SW-A: allowed VLAN 10,20,30
SW-B: allowed VLAN 10,30
```

Here, VLAN 20 **cannot forward normally across SW-B's trunk**, even though both trunk interfaces show `up` and VLAN 10 hosts work fine. Conversely, a VLAN appearing in the allowed list does not guarantee the VLAN exists on the switch, STP is forwarding, LACP is bundled, or MACs are reachable.

Clearly distinguish **three states**: VLANs configured as allowed; VLANs actually created/active; and VLANs actively forwarding.

## 4. Components That Affect the VLAN Path

| Component | Role | Why check it |
|---|---|---|
| Access VLAN / PVID | Assigns VLAN for untagged frames arriving on an access port | Wrong VLAN causes L2 isolation, DHCP from wrong scope, or no DHCP |
| Trunk allowed VLANs | Restricts which VLANs may cross the trunk link | A VLAN missing on one end fails while other VLANs work |
| Native VLAN / untagged policy | Governs how untagged frames are classified and sent on a trunk | Mismatch between ends can drop or misclassify frames |
| STP / RSTP / MSTP | Prevents loops by blocking or forwarding per port/VLAN or instance | Trunk link can be up while a VLAN's traffic is blocked |
| LACP / port-channel | Bundles multiple physical links into one logical link | Member mismatch or port-channel policy causes erratic behavior |
| MAC address table | Learns source MACs per VLAN and port | Missing MAC in expected VLAN suggests frames are not arriving there |
| 802.1X / NAC / port-security | Authorizes access, assigns dynamic VLANs, limits devices | Link stays up while user traffic is restricted or placed in another VLAN |
| L3 switch/router SVI and ACLs | Connects subnets/VLANs | Same-VLAN ARP works while cross-VLAN fails may be routing/ACLs |
| DHCP server / relay | Leases IPs per VLAN scope or relays DHCP across L3 | Link up with `169.254.x.x` does not prove a bad cable |
| Hypervisor / vSwitch / AP | May add or strip VLAN tags before reaching guests/clients | The VM or client view does not reflect tags on the physical uplink |

Not every device supports all of these features. Switches may use modes named `access`, `trunk`, `general`, or `hybrid`; always translate configuration into the **actual ingress/egress tagged and untagged VLAN sets** rather than relying solely on the mode name.

## 5. Lock Down the Diagram and Scope Before Running Commands

An effective way to isolate the fault is to sketch the path **port by port and VLAN by VLAN**:

```text
                  VLAN 20: 10.10.20.0/24
  PC-A (VLAN20)                                 PC-B (VLAN20)
10.10.20.11                                       10.10.20.12
      |                                                 |
SW-A Gi1/0/1 access 20                         SW-B Gi1/0/2 access 20
      |                                                 |
       \---- SW-A Gi1/0/48 ==== SW-B Gi1/0/48 ---------/
              trunk 10,20,30      trunk 10,20,30
                     |
             Router/SVI VLAN 20
                 10.10.20.1
                     |
                other network/VLAN 10
```

Before troubleshooting, record:

- **Source:** hostname, IP/MAC, NIC, actual switch and port, expected VLAN.
- **Destination:** IP/MAC, subnet, expected port and VLAN; if on a different VLAN, record the gateway/L3 device address.
- **Link chain:** access → trunk → trunk → access; are port-channels, APs, hypervisors, firewalls, or tunnels involved?
- **Measured symptom:** DHCP failure, gateway ping failure, unanswered ARP, only VLAN 20 broken, HTTP timeout, etc.
- **Scope / control check:** does VLAN 10 work over the same trunk? Does another PC on the same switch and VLAN work?
- **Timeline:** events before/after trunk changes, switch additions, re-patching, AP/VM deployments, or NAC policy updates.

For **PC-A → PC-B in the same VLAN**, ARP between the two hosts and MAC learning checks are directly informative. For **PC-A VLAN 20 → server VLAN 10**, the client normally **ARPs for the VLAN 20 gateway MAC**, and the router forwards IP packets to VLAN 10; do not expect PC-A to ARP for an off-subnet server's MAC.

## 6. Procedure for Inspecting an Access Port

### 6.1. Verify the Physical Port and Actual VLAN

Never assume the port number noted in a ticket is the real port: cables may have been moved, patched through panels, or relocated by users. With proper administrative access, verify using learned MACs, LLDP/CDP (if enabled), port descriptions, and cabling records.

**Read-only example commands in Cisco IOS-like syntax (syntax depends on device and version):**

```text
show interfaces status
show interfaces GigabitEthernet1/0/1 switchport
show vlan brief
show mac address-table interface GigabitEthernet1/0/1
show interfaces GigabitEthernet1/0/1 counters errors
show logging
```

Check in order:

1. **Link/admin state:** is the port `connected/up` and not `err-disabled`?
2. **Operational mode:** is it actually operating as access, or trunk/dynamic? Do not rely only on intended administrative mode.
3. **Current access VLAN:** does it match the device's intended VLAN, and is that VLAN active on the switch?
4. **Learned MAC:** does the device's MAC appear in the right VLAN on that interface? An empty MAC table may simply reflect idle traffic, aging, or policy—generate a single authorized test frame and re-check.
5. **Policies:** did 802.1X/NAC assign a dynamic VLAN? Are port-security or ACLs blocking traffic? Is STP forwarding?
6. **Counters:** are RX/TX frames, CRC/errors, or discards incrementing during the test window?

A port showing `link up` with its MAC learned in the right VLAN shows **some frame exchange succeeded**; it still does not confirm the gateway or end-to-end application works.

### 6.2. Distinguish Wrong Access VLAN from DHCP or Wrong IP

Suppose a PC expected in VLAN 20 (`10.10.20.0/24`) receives `169.254.8.19` after DHCP fails. Possibilities include:

- The port is assigned to VLAN 30 (where the VLAN 20 DHCP scope does not exist).
- VLAN 20 is right on the access port, but the uplink trunk does not carry VLAN 20.
- The DHCP server or relay is down or misconfigured.
- 802.1X failed to authorize, placing the port in a guest/quarantine VLAN.
- NIC/driver issue, DHCP filtering, or exhausted DHCP pool.

**Do not conclude “wrong VLAN” from APIPA alone.** Check port state, uplink tagged/untagged configuration, DHCP Discover/Offer at available capture points, and DHCP relay/server logs.

## 7. Procedure for Inspecting Both Ends of a Trunk

### 7.1. Read Configuration and Forwarding State

Read-only examples on a Cisco IOS-like switch:

```text
show interfaces trunk
show interfaces GigabitEthernet1/0/48 switchport
show vlan brief
show interfaces GigabitEthernet1/0/48
show spanning-tree vlan 20
show mac address-table vlan 20
show etherchannel summary
show logging
```

Not every command exists on every platform; on Junos, Aruba, NX-OS, or other switch OSes, use the equivalent `show` commands. If the trunk is a port-channel member, inspect both the **logical port-channel interface** and its physical members rather than checking only one member link.

Compare **SW-A and SW-B** at the same time:

| Attribute | SW-A | SW-B | Verification required |
|---|---|---|---|
| Physical interface | `Gi1/0/48` | `Gi1/0/48` | Confirm the matching physical link pair |
| Admin/oper mode | trunk/trunk | trunk/trunk | Both ends actually operate as trunk |
| Tagged VLANs | `10,20,30` | `10,20,30` | Required VLANs allowed on both ends |
| Native/untagged | `999` | `999` | Consistent untagged interpretation |
| Active VLANs | `10,20,30,999` | `10,20,30,999` | VLAN 20 exists and is active |
| STP state VLAN 20 | forwarding | forwarding | Not blocked along the path being checked |
| Port-channel | none | none | If LACP is used, member state is consistent |
| Errors/discards | stable | stable | No rising media errors, queue drops, or policer drops |

This table is a **template of expected state**, not live evidence. Native VLAN 999 is simply one organization's choice; there is no universal rule requiring VLAN 999.

### 7.2. “Allowed” and “Forwarding” Can Differ

A switch often separates VLANs **allowed on trunk**, **allowed and active**, and **forwarding (not pruned)**. If VLAN 20 appears in the allowed list yet is **absent** from the forwarding set, check whether VLAN 20 was created, whether STP is blocking it, VTP pruning (if used), port-channel status, or hardware limits. Do not alter the allowed list based on a single line.

VLAN 20 working on SW-A yet failing beyond SW-B can also result from another hop's trunk, a misconfigured downstream port, or an alternate path blocked by STP. Map the **entire actual flow path**, not just the nearest uplink.

### 7.3. Sample Configuration for Reading Comprehension (Not Commands to Apply)

The **illustrative** snippet below uses Cisco IOS-style syntax solely to help read expected configuration during audits:

```text
interface GigabitEthernet1/0/1
 description PC-A
 switchport mode access
 switchport access vlan 20

interface GigabitEthernet1/0/48
 description uplink-to-SW-B
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30,999
 switchport trunk native vlan 999
```

Production configs may depend on additional factors (VLAN existence, DTP policy, QoS, port-channel settings, native VLAN tagging, security). Only authorized operators may modify devices through approved change control; never paste example snippets into production.

## 8. Checking from Linux and Windows Hosts

### 8.1. Linux: IP, Routes, Neighbors, and VLAN Interfaces

**Read-only commands (no configuration changes):**

```bash
ip -br link
ip -br addr
ip route
ip route get 10.10.20.1
ip neigh show

# VLAN interfaces if Linux acts as a router, hypervisor, or trunk-connected host
ip -d link show type vlan
ip -d link show dev enp3s0.20

# If using Linux bridge with bridge-vlan filtering
bridge vlan show
bridge link show
```

If `ip -d link show dev enp3s0.20` reports the interface does not exist, that **does not prove trunk/VLAN 20 is broken**: an ordinary workstation on an access port does not need a VLAN subinterface. Only a Linux host **receiving tagged traffic from a trunk** needs VLAN subinterfaces or a matching bridge config.

Simulated VLAN interface output:

```text
enp3s0.20@enp3s0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500
    vlan protocol 802.1Q id 20
```

This shows the OS has a logical `802.1Q id 20` interface bound to `enp3s0`; it **does not yet** prove the switch passes VLAN 20 or that the peer receives frames.

### 8.2. Windows: NIC and VLAN Info May Live in Drivers or Hypervisors

```powershell
Get-NetAdapter | Format-Table Name, InterfaceDescription, Status, LinkSpeed
Get-NetAdapterAdvancedProperty -Name "Ethernet"
Get-NetIPConfiguration -InterfaceAlias "Ethernet"
Get-NetNeighbor
Get-NetRoute
```

Some Windows NIC drivers expose `VLAN ID` in advanced properties and others do not; NIC teaming, Hyper-V vSwitch, or SDN layers may handle tagging **outside what the guest OS sees**. Lacking a “VLAN ID” property in the driver does not prove the host is on VLAN 1.

With Hyper-V, **on a host with admin rights and the required module installed**, this read-only cmdlet helps check a VM NIC's VLAN mode:

```powershell
Get-VMNetworkAdapterVlan -VMName "Lab-VM"
```

Inside a guest VM, the vSwitch may have already stripped tags; a capture inside the guest will not necessarily match a capture on the physical uplink.

### 8.3. Verifying Services at the Right Layer

After confirming VLAN settings and forwarding, verify IP, gateway, and application connectivity:

**Linux:**

```bash
# Check the route chosen to the gateway and server
ip route get 10.20.8.15

# Ping tests ICMP only; may be filtered
ping -c 3 -W 2 10.10.20.1

# Test the real application while keeping hostname for SNI/HTTP Host
curl -v --connect-timeout 5 --max-time 15 \
  https://app.internal.test/health
```

**Windows PowerShell:**

```powershell
ipconfig /all
Test-Connection -ComputerName 10.10.20.1 -Count 3
Test-NetConnection -ComputerName app.internal.test -Port 443 -InformationLevel Detailed
curl.exe -v --connect-timeout 5 --max-time 15 https://app.internal.test/health
```

**Reading results accurately:** a gateway ARP reply shows frames reached the gateway on that VLAN at the time of testing, not that routes to other networks work. A successful TCP/443 test proves the TCP handshake reached an answering endpoint, not that TLS or HTTP works. HTTP `503` means an application or proxy response was received; do not go back and change VLANs without Layer 2 evidence.

## 9. Observing Live Tagging with Packet Captures

### 9.1. Captures Are Meaningful Only at the Right Vantage Point

| Capture point | Typically observed | Important limitations |
|---|---|---|
| PC NIC on access VLAN 20 | Untagged frames, ARP, DHCP, IP | **Seeing no tags** is normal |
| Port mirror/SPAN of trunk SW-A↔SW-B | May show tagged VLAN 10/20/30 depending on mirror setup | Some switches/drivers strip, rewrite, or omit tags/overhead when mirroring |
| Linux host receiving trunk via VLAN subinterface | May show tags on physical NIC or separated on subinterface | NIC hardware VLAN offload may strip/insert tags before capture hooks |
| Hypervisor vSwitch or guest | Sees traffic per VM port VLAN policy | Guest may see only untagged frames |
| Router SVI / firewall | Sees IP/L3 after VLAN classification | Not ideal for proving raw Ethernet tags on the wire |

**Example `tcpdump` filters** (use only on authorized traffic):

```bash
# Display MAC addresses and Ethernet headers; -e prints link-layer headers
sudo tcpdump -eni enp3s0 -c 30

# Filter frames with VLAN ID 20 if tags are visible at the capture point
sudo tcpdump -eni enp3s0 -c 30 'vlan 20'

# Observe ARP and DHCP broadcasts during IP assignment tests in the VLAN
sudo tcpdump -eni enp3s0 -c 60 'arp or (udp port 67 or udp port 68)'
```

Common Wireshark display filters: `vlan`, `vlan.id == 20`, `arp`, `bootp` (or `dhcp` depending on Wireshark version/dissector), `icmpv6`, `eth.addr == aa:bb:cc:dd:ee:ff`.

**Important:** a `vlan 20` filter returning zero packets **does not prove the trunk drops VLAN 20**. You might be capturing on an access port, the switch mirror might strip tags, NIC/hypervisor **VLAN offload** might strip tags, the interface might be wrong, or there may simply be no matching traffic at that moment.

On Linux, inspect offload capabilities **without modifying configuration**:

```bash
ethtool -k enp3s0
```

Look for `rx-vlan-offload` / `tx-vlan-offload` if exposed by the driver. Changing offload or mirror settings can disrupt traffic; perform changes only under approved procedures.

### 9.2. Reading a VLAN Tag Inside an Ethernet Frame

Illustrative output when the capture point preserves tags:

```text
Ethernet II
  Destination: ff:ff:ff:ff:ff:ff
  Source:      02:11:22:33:44:55
  802.1Q Virtual LAN:
    Priority: 0
    DEI:      0
    ID:       20
  Type:       ARP
  ARP Request: Who has 10.10.20.1? Tell 10.10.20.11
```

What this tells us: this is a broadcast frame carrying **VLAN ID 20 at the capture point**, asking for the gateway's MAC. We **do not yet know** whether the gateway received or answered it, nor whether it crossed subsequent trunks. Check captures, neighbor tables, and MAC tables at downstream points to answer those questions.

If a captured frame on the trunk carries **VLAN ID 30** when the source was expected in VLAN 20, inspect the access port, trunk tagging, and AP/hypervisor mapping. A single capture point can also be misplaced and fail to reflect the path you are diagnosing.

## 10. Reading MAC and ARP/NDP Tables to Trace Frames

Switches normally **learn source MAC addresses** per VLAN and ingress port. The MAC table answers: “Did frames from this source MAC appear in the expected VLAN on this switch?”

Simulated output on SW-A:

```text
SW-A# show mac address-table vlan 20
Vlan    Mac Address       Type       Ports
----    -----------       ----       -----
 20     0211.2233.4455    DYNAMIC    Gi1/0/1
 20     02aa.bbcc.ddee    DYNAMIC    Gi1/0/48
```

MAC `02:11:22:33:44:55` appears on PC-A's port, and `02:aa:bb:cc:dd:ee` appears toward the trunk. This suggests those devices transmitted frames; it **does not** prove SW-B learned that MAC in the same VLAN.

### Ordered Verification Test

1. Generate controlled traffic from the source host (such as an ARP request to the same-subnet gateway).
2. Check SW-A: is the source MAC learned in **VLAN 20** on the expected access port?
3. Check SW-B: is that source MAC learned in **VLAN 20** on the trunk from SW-A?
4. If SW-B does not learn it, compare **allowed VLANs, native/untagged rules, STP, port-channels, port errors**, and use mirror/captures if authorized.
5. If SW-B does learn it, inspect the egress/destination port and ARP replies from the gateway or PC-B.
6. Once ARP succeeds while the application still fails, pivot to **IP routing, ACLs, TCP/TLS/HTTP** rather than clinging to a wrong-VLAN assumption.

**Caution:** MAC tables have aging timeouts; a missing MAC may mean the host sent no traffic, used another interface, was learned via an alternate path, hit port-security, or was checked at the wrong time. MACs can also move (MAC flapping) due to loops, VM migration, or network design; use logs and topology to distinguish them.

In IPv6 networks, **Neighbor Discovery** uses ICMPv6 Neighbor Solicitation/Advertisement and multicast rather than ARP broadcast. A wrong-VLAN IPv4 DHCP issue may manifest differently in IPv6; confirm which protocol is actually affected.

## 11. Distinguishing Intra-VLAN Failure from Inter-VLAN Failure

### 11.1. Same VLAN, Cannot Reach Each Other

Hosts A and B are both in `10.10.20.0/24`, yet cannot learn each other's ARP. Prioritize checking: matching access VLANs on both ends, VLAN 20 forwarding across trunks, per-VLAN MAC tables, port-isolation/private VLANs, STP, 802.1X, L2 ACLs, or guest Wi-Fi client isolation.

Having **different IP subnets or netmasks** despite sharing a VLAN also breaks IP tests logically. Check subnet/mask and VLAN together; **never assume** a strict one-to-one mapping between subnets and VLANs on every network.

### 11.2. Same VLAN Works, Different VLAN Unreachable

PC-A (`10.10.20.11`) pings PC-B (`10.10.20.12`), yet `10.10.10.11` in VLAN 10 is unreachable. Here VLAN 20 **has confirmed forwarding** along the tested segment; remaining possibilities include:

- The VLAN 20 or VLAN 10 SVI/gateway is down.
- A route is missing or the return route is asymmetric/wrong.
- A firewall/ACL blocks VLAN 20 → VLAN 10 traffic.
- The destination blocks ICMP/TCP or enforces service restrictions.
- DNS returns a different IP than expected.

Inspect `ip route`/`route print` on the host, routing/ARP tables on the gateway, firewall logs, TCP port reachability, and live HTTP behavior. **Do not ask to allow every VLAN on trunks just because an off-subnet server is unreachable**; traffic may already be reaching the gateway and being blocked intentionally by policy.

### 11.3. DHCP Fails While Same-VLAN Static Ping Works

This weakens the hypothesis of **total Layer 2 forwarding loss**, pointing instead toward DHCP snooping/ACLs, relay issues, server issues, VLAN-specific DHCP policies, or a missing path to the DHCP server. Trace DHCP Discover/Offer/Request/Ack on client, switch/relay, and server as permissions allow. Do not use a successful static-IP ping to declare all DHCP and routing healthy.

## 12. Scenario A: VLAN 20 Missing from Trunk Allowed List

**Simulated context:** PC-A is on SW-A and PC-B is on SW-B, both designed for VLAN 20. VLAN 10 works across the two switches. Both uplink ports show `link up`; PC-A and PC-B cannot ARP for each other. `app.internal.test` fails only from PC-B.

### Step 1 — Preserve Initial Evidence

```text
Time: 09:30 GMT+7
Source: PC-A 10.10.20.11/24, access SW-A Gi1/0/1 VLAN 20
Destination: PC-B 10.10.20.12/24, access SW-B Gi1/0/2 VLAN 20
Trunk: SW-A Gi1/0/48 <-> SW-B Gi1/0/48
Control check: VLAN 10 works over the same trunk
Symptom: VLAN 20 ARP gets no Reply; link up on both ends
```

### Step 2 — Inspect Each Hop

Suppose `show interfaces trunk` outputs:

| Attribute | SW-A | SW-B |
|---|---|---|
| Operational mode | trunk | trunk |
| Native VLAN | 999 | 999 |
| Allowed VLANs | 10,20,30,999 | **10,30,999** |
| STP VLAN 20 | forwarding | No VLAN 20 forwarding on trunk |
| PC-A source MAC (VLAN 20) | Learned on access port | Not learned on trunk |

**Reasoning:** the missing VLAN 20 in SW-B's allowed list strongly explains why VLAN 20 frames fail to traverse from SW-A to SW-B while VLAN 10 continues working. To be sure, verify VLAN 20 exists on SW-B, check counters/logs, and capture tagged VLAN 20 at both ends of the uplink if needed.

### Step 3 — Verify Scoped Change

Administrators verify the network design document to confirm VLAN 20 **is intended to cross this trunk**, then update the configuration under approved change control. Do not allow all VLANs on a trunk when only VLAN 20 is needed; trunk pruning is part of segmentation control.

### Step 4 — Post-Fix Verification

Verification checks:

- SW-B receives and learns PC-A's MAC in **VLAN 20** on the right uplink.
- ARP completes between PC-A and PC-B with no unexpected STP/port-security blocks.
- DHCP (if used) and same-VLAN IP connectivity work.
- Application TCP/TLS/HTTP succeeds from both PC-A and PC-B.
- VLAN 10 and VLAN 30 remain healthy per baseline, with no mismatch logs.

**Lesson learned:** a trunk showing `up` and another VLAN working **does not prove** VLAN 20 is allowed and forwarding on that link.

## 13. Scenario B: Wrong Access VLAN Assigns Unexpected IP

**Simulated context:** `PC-C` is supposed to be in VLAN 20 with gateway `10.10.20.1`. After moving desks to another switch, it receives `10.10.30.77/24` with gateway `10.10.30.1`, while link comes up normally at 1 Gbps.

**Collected data:**

```text
Windows PC-C:
  Ethernet: Up, 1 Gbps
  IPv4: 10.10.30.77/24
  Gateway: 10.10.30.1
  DHCP server: 10.10.30.10

Switch access port:
  Operational mode: access
  Access VLAN: 30

Confirmed design:
  PC-C must belong to VLAN 20, gateway 10.10.20.1
```

**Reasoning:** the device is receiving configuration from VLAN 30 consistent with an access port in VLAN 30. There is concrete evidence to propose checking/correcting **PC-C's switch port VLAN** per design. Still distinguish whether NAC assigned a dynamic VLAN or whether the host had a wrong static IP; the address `10.10.30.77` **alone** is not enough.

After administrators apply the change, verify DHCP/neighbors/routes, domain policies, and HTTP/TLS requests within VLAN 20—do not stop merely because the PC got a new IP.

## 14. Scenario C: Native VLAN Mismatch or Unexpected Tag Handling

**Simulated context:** SW-A trunk native VLAN 999, SW-B trunk native VLAN 10. Management devices on one network are flaky, while several tagged VLANs still communicate.

**Observation steps:** inspect mode/allowed/native on both ends, native mismatch warnings in logs, trunk packet captures preserving tags, learned MACs per VLAN, and STP state. Ask **whether untagged frames are traversing the trunk**, and which VLAN each end classifies them into.

**Possibilities to distinguish:**

- If untagged frames cross and both ends classify them differently, traffic may enter an unintended VLAN domain.
- If both ends **tag all VLANs**, a native VLAN config mismatch might not directly affect tagged frames; check platform policy and logs.
- If the platform blocks frames/ports on mismatch, observed errors will differ from silent misclassification.
- If config is fixed yet the app still fails, continue investigating routing/NAC/firewalls or other hops.

Do not apply a “quick fix” by resetting native VLAN to VLAN 1 on every trunk. Follow network design, ensure both ends match, and verify impact on active VLANs.

## 15. Scenario D: Trunk Is Healthy Yet the Application Still Fails to Connect

Suppose both switches allow VLAN 20, MACs are learned properly on both ends, PC-B ARPs for the VLAN 20 gateway cleanly, and DHCP provides the right IP and gateway. Yet `curl` to `https://app.internal.test/health` times out on TCP/443.

Instead of continuing to tweak VLANs, pivot to:

```bash
# On simulated Linux PC-B
ip route get 10.20.8.15
ping -c 3 10.10.20.1
curl -v --connect-timeout 5 --max-time 15 \
  https://app.internal.test/health
```

Because the app at `10.20.8.15` is on a different network, check whether the gateway/firewall has forward and return routes; whether ACLs permit TCP/443 from VLAN 20; whether DNS returns the expected IP; whether SYN/SYN-ACK occurs or only retransmissions; and what TLS/HTTP status is returned.

**Lesson learned:** Layer 2 forwarding within VLAN 20 has been proven for the needed hops, so hypotheses must move up to the appropriate layer. Reaching the gateway does not prove inter-VLAN routing or application reachability.

## 16. Common Diagnostic Mistakes

| Hasty statement | Problem | Better verification |
|---|---|---|
| “Link light is up, so VLAN is right.” | Physical carrier carries no access/allowed VLAN info | Inspect mode, VLAN, MAC table, forwarding |
| “Trunk up means all VLANs pass.” | Allowed lists, active VLANs, and STP differ per VLAN | Compare per-VLAN state on **both ends** |
| “Wireshark on PC shows no tag, so switch isn't tagging.” | Access ports normally send untagged; NIC offload/VM can strip tags | Capture at trunk vantage point, check offload |
| “Cannot ping gateway, must be wrong VLAN.” | ICMP may be filtered, or route/policy may be wrong | Check ARP/NDP, neighbors, capture, real TCP port |
| “MAC is in the table, so destination received it.” | Learned MAC reflects ingress source frames on that port/VLAN | Check MAC on next switch and peer reply |
| “Two VLANs share a subnet, so they talk directly.” | VLANs separate broadcast domains; IP config does not merge L2 | Check VLANs, ARP, gateway/routing |
| “DHCP failed, so trunk is broken.” | Could be DHCP relay, pool, ACL, NAC, or access VLAN | Capture DORA + server/relay logs + switch state |
| “Native VLAN must always be VLAN 1.” | Designs and policies vary across organizations | Compare native/untagged on both ends vs internal standards |
| “Allowing VLAN 20 on SW-A is enough.” | SW-B must also allow and forward VLAN 20 | Check allowed/active/STP on both ends |
| “Just allow all VLANs to test.” | Expands broadcast/access scope and destroys evidence | Identify exact VLAN and apply approved config |

## 17. Practice Questions with Answers

**Exercise 1.** PC-A and PC-B are both in VLAN 20 across two switches. Both access ports are VLAN 20, uplink is `up`, VLAN 10 works over the uplink, yet SW-B does not learn PC-A's MAC in VLAN 20. What do you check first?

*Suggested answer:* Compare allowed VLAN 20 on both trunk ends, confirm VLAN 20 is active, check STP/port-channel, native/tagging, and counters. Trigger an ARP test from PC-A and observe MAC/captures at each hop. Do not claim “broken cable” just from a missing MAC.

**Exercise 2.** A capture on PC-A connected to access VLAN 20 shows no 802.1Q tag. Is that abnormal?

*Answer:* Usually normal, because switches send untagged frames out access ports. To inspect trunk tags, capture at an appropriate trunk point, noting that SPAN, NIC offload, or vSwitches may strip tags from captures.

**Exercise 3.** SW-A trunk native VLAN is 999, SW-B native VLAN is 10, while VLAN 20 is sent properly tagged on both ends. Can you conclude all VLAN 20 traffic will definitely drop?

*Answer:* No. Tagged VLAN 20 frames may still forward; mismatch impact primarily affects untagged frames and platform STP/policy checks. Verify logs, forwarding state, captures, and live tests instead of assuming total failure.

**Exercise 4.** PC-C was expected in VLAN 20 but got `10.10.30.77` via DHCP. Can you conclude the access port is misconfigured?

*Answer:* It is a strong clue if that subnet belongs to VLAN 30, but you still must check access VLAN, dynamic NAC VLAN assignment, DHCP server/relay config, and IP/VM settings. Propose a fix only after confirming the physical port and design.

**Exercise 5.** Both trunk ends allow VLAN 20, MACs learn properly, gateway ARP works, yet HTTP returns `403`. What should you investigate?

*Answer:* HTTP `403` is a response from the HTTP stack; check auth/policy, reverse proxy/WAF, application config, and logs with the request ID. There is no meaningful evidence to change VLANs just because access was denied.

**Exercise 6.** Why do hosts in different VLANs need a gateway for IP communication even when two switches are linked by a trunk carrying both VLANs?

*Answer:* A trunk transports **multiple separate VLAN domains**; it does not bridge between VLAN 10 and VLAN 20. IP communication between subnets normally requires L3 routing permitted by policy; host frames go to the gateway's MAC on the source VLAN.

**Exercise 7.** Why is a PC's MAC missing from the switch's VLAN 20 MAC table insufficient proof that the trunk is broken?

*Answer:* MAC tables learn **source MACs when traffic arrives**, age out entries, and may point elsewhere due to topology, vSwitches, LACP, or policies. Generate controlled traffic from the source, check timestamps, and inspect hop by hop.

## 18. Sample VLAN Diagnostic Record

| Field | Example entry |
|---|---|
| Incident / time | INC-204, 09:30 GMT+7, test date (simulated) |
| Source / destination | PC-A `10.10.20.11` / PC-B `10.10.20.12` |
| VLAN, source/dest ports | VLAN 20, SW-A `Gi1/0/1` / SW-B `Gi1/0/2` |
| Relevant trunk | SW-A `Gi1/0/48` ↔ SW-B `Gi1/0/48` |
| Measured symptom | No ARP Reply, while VLAN 10 still works |
| Measured access VLANs | Both access VLAN 20 |
| Trunk allowed/native | SW-A 10,20,30,999 / SW-B 10,30,999; native 999 |
| STP / MAC / packet capture | SW-B did not learn PC-A MAC in VLAN 20 during test |
| Hypothesis | VLAN 20 missing from SW-B's trunk allowed list |
| Unknowns | Whether another hop or policy also affects traffic |
| Verification action | Cross-check design, logs, configs, then propose scoped change |
| Post-fix | SW-B learns MAC, ARP works, HTTP/TLS service completes |

A record is valuable when every statement cites **device, timestamp, command, and output**, rather than an accidental point-in-time snapshot. If packet capture is required, capture only authorized flows and avoid exposing internal MACs/IPs, hostnames, cookies, tokens, or sensitive payloads.

## 19. End-of-Isolation Checklist

- [ ] Confirmed **devices, cables, ports**, and physical topology match reality.
- [ ] Confirmed **expected VLAN/subnet**, MACs, IPs, gateway, source, and destination.
- [ ] Checked **access port** mode and state, active VLAN, and 802.1X/NAC if present.
- [ ] Checked **both ends of the trunk**: mode, allowed VLANs, native/PVID, tag policy, active VLANs.
- [ ] Checked STP/port-channel, MAC learning, errors, discards, and per-VLAN forwarding state.
- [ ] Saved ARP/NDP or DHCP evidence at appropriate points, without relying on a single ping.
- [ ] If capturing for tags, documented **capture location** and offload/SPAN/VM limitations.
- [ ] For inter-VLAN traffic, checked SVI/gateway, routes, ACLs, and return paths.
- [ ] Verified TCP/UDP, TLS, and HTTP **against the real service** when applications are affected.
- [ ] Included control tests, timestamps, open hypotheses, and post-change verification criteria.
- [ ] Proposed changes **strictly scoped to the right VLAN/port** based on design and evidence; re-checked other VLANs afterward.

**Key takeaway:** A VLAN is not merely a number in a config file. To know whether traffic stays in the intended network domain, trace frames from **access ingress → internal VLAN → trunk tagged/untagged → trunk ingress → access egress**, then verify ARP/DHCP, gateway, and the application at the right layer. Physical link `up` and trunk mode enabled are only starting points; the strongest evidence comes from **both ends of the link and actual traffic behavior**.
