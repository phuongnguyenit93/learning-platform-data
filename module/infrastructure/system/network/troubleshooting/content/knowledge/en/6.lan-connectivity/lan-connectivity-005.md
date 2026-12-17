# Identifying Native VLAN Mismatches and Disallowed VLANs on a Trunk

An uplink between two switches can still report **link up**, with hosts in VLAN 20 working normally while hosts in VLAN 10 cannot communicate. In another case, several tagged VLANs work while untagged traffic is routed into the wrong network. Both symptoms look like an “intermittent LAN”, yet they can stem from two distinct configuration errors: **the required VLAN is missing from the trunk's allowed list**, or **the two ends of the trunk disagree on the native VLAN**.

This lesson belongs to the **Local Area Network** chapter of the **NETWORK_TROUBLESHOOTING** module. It focuses on moving from symptoms and impact scope to concrete evidence—switch ports, VLANs, 802.1Q, MAC tables, ARP, spanning tree, and packet captures—to accurately distinguish the root cause before modifying configuration.

## 1. Foundations: Access Ports, Trunks, and 802.1Q Tags

**VLANs** divide an Ethernet network into multiple Layer 2 broadcast domains. An **access** port normally belongs to one VLAN: ordinary computers send and receive untagged Ethernet frames, and the switch assigns frames received on that port to the access VLAN. An **802.1Q trunk** can carry multiple VLANs over the same physical link or port-channel using VLAN tags inside Ethernet frames.

~~~mermaid
flowchart LR
    PC1["PC-A\nVLAN 10"] --- A["Switch A"]
    PC2["PC-B\nVLAN 20"] --- A
    A <-->|"Trunk 802.1Q\nVLAN 10, 20"| B["Switch B"]
    B --- PC3["PC-C\nVLAN 10"]
    B --- PC4["PC-D\nVLAN 20"]
~~~

On a trunk link, distinguish two settings:

- **Native VLAN** (or *PVID* on some platforms for incoming untagged frames): determines which VLAN is assigned to **untagged** frames arriving on an 802.1Q trunk port. On many switches, outbound traffic in the native VLAN is sent **untagged** by default; some platforms allow or require tagging the native VLAN as well. Verify the actual mode on both ends.
- **Allowed VLAN list**: the set of VLANs the trunk is permitted to carry. Frames belonging to a disallowed VLAN may be dropped on ingress or not transmitted on egress depending on direction and switch implementation. This list is **distinct** from which VLANs have been created, are active, or are in a spanning-tree forwarding state.

These concepts are not interchangeable: configuring the right native VLAN **does not automatically add VLAN 10 to the allowed list**; adding VLAN 10 to the allowed list **does not fix a mismatched native VLAN**.

### Which Frames Are Tagged?

Suppose a trunk port uses native VLAN 99 and allows VLANs 10, 20, and 99, with standard 802.1Q behavior sending native traffic untagged:

| Outbound trunk frame VLAN | Format on the wire | What the receiving device must understand |
| --- | --- | --- |
| VLAN 10 | 802.1Q tagged, VLAN ID 10 | Accept into VLAN 10 if allowed |
| VLAN 20 | 802.1Q tagged, VLAN ID 20 | Accept into VLAN 20 if allowed |
| VLAN 99 (native) | Untagged, per assumed default behavior | Assign frame to the **receiving port's native VLAN** |

If *tag native* is enabled, the VLAN 99 row changes. A packet capture showing **no VLAN tag** is not enough to infer VLAN ID 99; an untagged frame's VLAN is determined by the receiving port's configuration.

> **Key distinction:** native VLAN/PVID governs **how untagged frames are classified**; the allowed list is the **policy of which VLANs may traverse the link**. Both must be verified on the exact two ports directly connected to each other.

## 2. First Fault: Native VLAN Mismatch

A **native VLAN mismatch** occurs when the two ends of an 802.1Q trunk disagree on how to handle untagged frames. For example:

~~~text
Switch A                                       Switch B
Gi1/0/48                                      Gi1/0/48
Trunk, native VLAN 99        ────────────      Trunk, native VLAN 1
Allowed: 1,10,20,99                           Allowed: 1,10,20,99

A sends untagged frame from VLAN 99  ──────────>   B assigns frame to VLAN 1
A assigns untagged frame to VLAN 99  <──────────   B sends untagged frame from VLAN 1
~~~

**What happens logically:** each end places incoming untagged frames into **its own** native VLAN. Consequently, on this link, VLAN 99 traffic from A risks entering VLAN 1 on B and vice versa. Tagged VLANs such as VLAN 10 and 20 **can still work**; the mismatch does not necessarily bring down the entire trunk.

Impact depends on network topology and switch behavior:

- **Layer 2 domain leakage or cross-bridging:** untagged broadcast/ARP frames can appear in an unintended VLAN, creating segmentation and access-policy issues.
- **Connectivity loss or wrong MAC learning in the native VLAN:** when frames enter the wrong VLAN, the intended gateway and peers may miss expected ARP/broadcasts.
- **Neighbor protocol or spanning-tree warnings:** some Cisco devices log `%CDP-4-NATIVE_VLAN_MISMATCH`. Under certain spanning-tree modes (especially PVST/PVST+ variants), a PVID inconsistency can place the port into a non-forwarding state to protect topology. Never assume all vendors emit the same alert or react identically.
- **Tagged traffic stays healthy:** successful pings in VLAN 10 **do not rule out** a native VLAN mismatch when VLAN 10 is tagged and forwarding normally.

Native VLAN mismatch involves both **outbound tagging rules** and **inbound untagged classification rules**. If one end enables native VLAN tagging while the other does not, comparing VLAN IDs alone is insufficient—you must check each platform's tagging policy too.

### Clues Suggesting a Native VLAN Error

| Observation | Suggestive strength | What to verify next |
| --- | --- | --- |
| Opposite ends report native VLAN 99 and 1 | Direct configuration evidence of mismatch | Confirm ports are genuinely peers on the same trunk and check native-tagging mode |
| CDP log reports native VLAN mismatch | Strong clue on supported platforms | Cross-check port IDs, timestamps, neighbor port; CDP is not used by all vendors |
| Only untagged/native traffic is affected | Consistent with hypothesis | Compare tagged VLANs and untagged frame mapping at both ends |
| STP reports PVID inconsistency or blocks port | Potentially tied to VLAN/trunk config | Inspect spanning-tree state and exact reason; never silence warnings by disabling STP |
| VLAN 10 hosts work while native VLAN fails | Insufficient by itself | Check allowed VLANs, gateway, DHCP, ARP, and native config on both sides |

**Caution:** VLAN 1 is not always the native VLAN; it is merely a common default on certain vendors. Never guess the native VLAN from device model, habit, or absence of tags in a capture.

## 3. Second Fault: Required VLAN Missing from Allowed List

Suppose PC-A is in access VLAN 10 on Switch A and PC-C is in access VLAN 10 on Switch B, linked by a trunk:

~~~text
PC-A --access VLAN 10-- Switch A ==802.1Q trunk== Switch B --access VLAN 10-- PC-C
                             |                       |
                     allowed: 10,20              allowed: 20
                     native: 99                 native: 99
~~~

Both ends agree on native VLAN 99, yet **Switch B does not allow VLAN 10 on the trunk**. VLAN 10 frames may be dropped on ingress or withheld on egress at B depending on how the switch enforces VLAN filtering. What matters is that **no valid Layer 2 forwarding path exists for VLAN 10 across this link**.

Typical symptoms:

- The physical link and trunk port remain `up/up`, and VLAN 20 passes normally.
- PC-A and PC-C have valid IPs in VLAN 10's subnet but cannot exchange ARP or ICMP across the trunk.
- The far-side MAC table fails to learn the VLAN 10 host's MAC over the uplink, **assuming no other path exists**.
- One or both ends lack VLAN 10 in their allowed list; the port may report VLAN 10 as “not allowed” or absent from “allowed and active”, depending on CLI output and VLAN state.

You cannot conclude solely from “VLAN 10 MAC not seen”: idle traffic, MAC aging, STP blocking, an uncreated VLAN, a wrong access port VLAN, or security policies can also prevent MAC learning.

Across multi-trunk paths, inspect **every hop**:

~~~text
Host VLAN 10 ── SW-A ── trunk 1 ── SW-B ── trunk 2 ── SW-C ── Gateway VLAN 10
                              ^                       ^
                       allows 10               missing 10
~~~

For VLAN 10 to traverse the Layer 2 path end to end, **every relevant hop** must allow VLAN 10, the VLAN must exist/be active, and spanning tree must forward along the needed path. The intersection of allowed lists is a necessary condition, **not a sufficient one**, for connectivity.

### Comparing the Two Fault Types

| Criterion | Native VLAN mismatch | Allowed VLAN mismatch |
| --- | --- | --- |
| Core issue | Trunk ends map untagged frames to **two different VLANs**, or have incompatible native-tagging rules | A required VLAN is omitted from the **allowed VLAN set** on at least one hop |
| Traffic typically affected | Untagged/native traffic; may trigger STP blocks or L2 leakage | The omitted VLAN; other allowed VLANs can continue working |
| 802.1Q tagged frames for VLAN 10 | May still work if VLAN 10 is allowed and STP forwarding | Blocked if VLAN 10 is not allowed on one end or hop |
| Primary evidence | Native VLAN/PVID and tagging mode on **both ends** | Allowed list + operational VLAN state across **all hops** |
| Controlled remediation | Align native/PVID and tagging rules per design | Add the missing VLAN to the allowed list **if** required by design |

Both errors **can exist at the same time**, so finding one does not rule out the other.

## 4. Diagnostic Workflow: Trace the Path Instead of Guessing

~~~mermaid
flowchart TD
    A["Record symptom, affected VLANs, host pair, and timestamp"] --> B["Identify every switch link / port-channel on the L2 path"]
    B --> C{"Are both ports actually up and in trunk mode?"}
    C -- "No" --> D["Investigate physical link, negotiation, port-channel, access/trunk mode"]
    C -- "Yes" --> E{"Are native VLAN/PVID and tag-native rules compatible?"}
    E -- "No" --> F["Isolate native VLAN mismatch"]
    E -- "Yes" --> G{"Is the required VLAN allowed at every end/hop?"}
    G -- "No" --> H["Isolate allowed VLAN mismatch"]
    G -- "Yes" --> I{"Is the VLAN active and STP forwarding?"}
    I -- "No" --> J["Investigate VLAN existence, pruning, STP/guards, and port-channel"]
    I -- "Yes" --> K["Trace MAC/ARP and bounded packet capture; check IP/routing if needed"]
~~~

### Step 1 — Describe Symptom and Scope

Record reproducible facts:

1. **Source/destination hosts and expected VLAN:** MAC, IP, access port, gateway, subnet. Do not treat same-subnet IPs as proof that two hosts actually share a VLAN.
2. **Layer 2 path:** which two ports connect, and are port-channels/LAGs, intermediate switches, MLAG, or fabric overlays involved? Port numbers in examples below are illustrative.
3. **Working vs. failing VLANs:** contrast broken VLAN 10 with working VLAN 20 on the same link; note timestamps and any recent changes.
4. **Raw state:** link status, MAC tables, ARP, STP, trunk config, and native VLAN/PVID logs collected at both ends at the same time.

Before focusing on the trunk, verify that the host's access port really belongs to the expected VLAN and that the host is generating traffic. Fixing a trunk will not fix a host plugged into a VLAN 20 access port.

### Step 2 — Read Trunk State on Both Ends

Examples using **Cisco IOS/IOS XE** read-only syntax (do not alter config):

~~~text
show interfaces trunk
show interfaces gigabitEthernet1/0/48 switchport
show interfaces gigabitEthernet1/0/48 status
show vlan brief
show spanning-tree vlan 10
show spanning-tree vlan 99
show mac address-table dynamic vlan 10
show logging
~~~

Syntax, formatting, and supported commands vary across vendors, OS versions, and platforms. On switches using port-channels, inspect **both the logical port-channel interface and its physical members** per platform design; never inspect one physical member while overlooking trunk settings on the logical interface.

In `show interfaces trunk`, distinguish at least three sections:

- **VLANs allowed on trunk:** VLANs permitted by configuration.
- **VLANs allowed and active in management domain:** VLANs permitted **and currently active** on the switch as reported.
- **VLANs in spanning-tree forwarding state and not pruned:** VLANs actually eligible to forward per STP and switch pruning.

For instance, seeing VLAN 10 under “allowed” but missing from “forwarding” is **not enough evidence** to blame the allowed list; check whether VLAN 10 was created, STP is blocking, or pruning removed it. Inspect both ends, since allowed lists are not automatically synchronized across trunks.

### Step 3 — Confirm the Two Ports Are Actually Peers

On supported devices, use read-only commands such as:

~~~text
show cdp neighbors detail
show lldp neighbors detail
show interfaces status
show etherchannel summary
~~~

CDP/LLDP helps confirm neighbor hostname and local/remote port IDs, though it may be disabled or unsupported. Missing neighbor output **does not mean** the cable is cut. With MLAG, LAG, or switch stacks, check both logical interfaces and physical member mappings to avoid comparing the wrong trunk.

### Step 4 — Compare Native VLAN and Allowed Lists

Example output:

~~~text
Switch A Gi1/0/48:
  Operational mode: trunk
  Native VLAN: 99
  Allowed VLANs: 10,20,99

Switch B Gi1/0/48:
  Operational mode: trunk
  Native VLAN: 1
  Allowed VLANs: 20,99
~~~

From these facts, there are **two independent findings**:

- Native VLAN **99 ≠ 1**: the two ends risk misclassifying untagged traffic; verify native-tagging mode and intended design.
- VLAN 10 **absent on Switch B**: if applications require VLAN 10 over this link, this is a well-supported cause of VLAN 10 outage regardless of the native VLAN mismatch.

Never arbitrarily pick one fault as the “sole root cause” when evidence points to both.

### Step 5 — Check MACs, ARP, and Forwarding State

The goal is to prove whether frames for the broken VLAN reach the right port and are learned on the far side:

~~~text
show mac address-table dynamic vlan 10
show interfaces gigabitEthernet1/0/48 counters
show spanning-tree vlan 10
~~~

With authorized access on a Linux host in VLAN 10, run bounded read/test commands:

~~~bash
# Check IP/interface addresses and neighbor table:
ip -br address
ip neigh show

# Send a controlled number of ICMP packets to an authorized target host:
ping -c 3 192.0.2.10
~~~

`192.0.2.10` is a documentation address; substitute the real target IP. **Do not treat ping as sole proof**: the destination may block ICMP while ARP/MAC learning and other traffic work. When IP packets fail to reach the gateway because ARP is unresolved, investigate Layer 2 before assuming routing is broken.

On the switch, a missing MAC may result from no host traffic, MAC aging, STP blocking, port-security, or learning on another port. Correlate the MAC table with timestamped ARP packets and traffic direction before drawing conclusions.

### Step 6 — If Needed, Capture Packets to See VLAN Tags on the Wire

On a Linux host **authorized to observe the trunk path** (such as a properly configured mirror/SPAN port):

~~~bash
# Capture a bounded 50 frames, printing Ethernet info if libpcap/NIC provides it:
sudo tcpdump -eni eth1 -c 50 'vlan or arp'

# Observe only frames matched as carrying 802.1Q tags:
sudo tcpdump -eni eth1 -c 50 'vlan'
~~~

In Wireshark, filter with `vlan`, `vlan.id == 10`, `arp`, or `stp`. Important caveats:

- **Capture point:** a host on an ordinary access port does not see trunk 802.1Q tags. Mirror/SPAN ports may preserve, strip, or alter tags depending on configuration and hardware.
- **Offloading:** drivers/NICs can strip VLAN tags before passing packets to libpcap. Not seeing `vlan.id` in a capture **does not prove** wire frames lacked tags.
- **Untagged frames:** a capture can show untagged Ethernet frames, yet **cannot by itself tell whether they belong to VLAN 1 or 99**; read PVID/native VLAN on the receiving port.
- **Filters:** a `vlan` filter can miss untagged frames; an `arp` filter alone cannot distinguish networks if ARP was misclassified into the wrong VLAN. Use timestamps and source/destination MACs to correlate with switch MAC tables.
- **Privileges and data:** packet capture may require elevated privileges and can expose sensitive data; bound scope/duration and protect capture files.

Packet captures are **supporting evidence** alongside configuration and switching tables, not a substitute for inspecting both ends of the trunk.

## 5. Two Worked Examples with Observed Data

### Example A — VLAN 10 Fails Across the Uplink While VLAN 20 Keeps Working

**Topology:** PC-A in VLAN 10 on SW-A; VLAN 10 gateway on SW-B. The switches connect via trunk Gi1/0/48.

**Synthetic measurements:**

~~~text
SW-A: trunk up, native 99, allowed 10,20,99
SW-B: trunk up, native 99, allowed 20,99
SW-A: learns PC-A's MAC in VLAN 10 on access port
SW-B: does not learn PC-A's MAC in VLAN 10 on uplink while PC-A sends traffic
SW-A/SW-B: VLAN 20 exchanges traffic normally
~~~

**Reasoning:** the physical link is up, native VLANs match, and VLAN 20 traverses cleanly, yet VLAN 10 is missing from SW-B's allowed list. The missing VLAN 10 is a **probable cause strongly supported by configuration**. Before changing anything, check the design to confirm VLAN 10 is actually supposed to extend to SW-B, and verify VLAN 10 is active and STP-forwarding on both ends.

**Verification after approved remediation:** both ends report VLAN 10 allowed/active/forwarding; SW-B learns PC-A's MAC in the right VLAN across the uplink under traffic; PC-A resolves ARP to the gateway and real application traffic succeeds. Do not consider “`show` lists 10 as allowed” sufficient proof that the fix is complete.

### Example B — Native VLAN Mismatch While Tagged VLANs Keep Working

**Topology:** SW-A native VLAN 99, SW-B native VLAN 1; VLANs 10 and 20 allowed on both ends.

**Synthetic measurements:**

~~~text
SW-A Gi1/0/48: trunk up, native 99, allowed 1,10,20,99
SW-B Gi1/0/48: trunk up, native 1,  allowed 1,10,20,99
SW-A log: %CDP-4-NATIVE_VLAN_MISMATCH ... (if platform emits alert)
VLAN 10 PCs: communicate across the trunk cleanly
Devices using untagged/native traffic: ARP/broadcasts appear in wrong VLAN
~~~

**Reasoning:** healthy tagged VLAN 10 traffic does not refute a native VLAN error. Untagged frames from SW-A are classified into VLAN 1 by SW-B, while untagged frames from SW-B are classified into VLAN 99 by SW-A. Verify native-tagging mode, actual frame scope, and logs on both switches. If STP blocked the port due to PVID inconsistency, fix the configuration mismatch instead of disabling STP.

**Verification after approved remediation:** both ends agree on native/PVID and native-tagging policy per design; no new mismatch warnings appear; STP settles into valid states; and required VLANs remain properly isolated.

## 6. Controlled Remediation and Risks of Misoperation

Changing a native VLAN or allowed list on an active trunk can impact numerous VLANs, management access, and inter-switch traffic. Remediation begins by **verifying the design**, then modifying the exact ports on both ends under operational change control, followed by post-change verification.

On devices using Cisco IOS/IOS XE syntax, **purely illustrative** example of a trunk designed to allow VLANs 10, 20, 99 with native VLAN 99:

~~~text
interface GigabitEthernet1/0/48
 switchport mode trunk
 switchport trunk native vlan 99
 switchport trunk allowed vlan 10,20,99
~~~

Do not copy this verbatim into a live network without checking current config, port-channels, and change policies. On many switches, `switchport trunk allowed vlan 10,20,99` **overwrites the entire existing list**; if the goal is merely adding VLAN 10, platforms often provide `switchport trunk allowed vlan add 10`. Verify exact syntax and behavior for your network OS and version beforehand. A trunk may intentionally omit VLAN 10 for segmentation policy: never add a VLAN simply because it looks “missing”.

Guidelines:

- **Align native VLAN/PVID and tagging behavior on both ends**; never change only one side and call it fixed.
- **Permit only required VLANs across trunks**; keep the native VLAN dedicated and unused by endpoints if design and policy permit. Many environments choose an unused native VLAN and/or tag native on all trunks, but compatibility between both ends must be confirmed.
- **Check uplinks, port-channels/LAGs, and management paths before editing** so you do not sever switch management access; prepare a rollback or console path if needed.
- **Never disable STP, BPDU protection, VLAN pruning, or trunk security** just to silence alerts. Those controls may be protecting the network from loops or Layer 2 leaks.
- **Assess blast radius** before changes: allowing VLAN 10 on a trunk affects not just one PC, but potentially bridges Layer 2 domains previously kept separate intentionally.

## 7. Distinguishing from Commonly Confused Causes

| Symptom | Alternative hypothesis to rule out | Distinguishing evidence |
| --- | --- | --- |
| VLAN 10 does not cross uplink | VLAN 10 not created/active, or pruned / STP-blocked | Compare “allowed” vs. “active” and “STP forwarding”; check VLAN database |
| VLAN 10 fails while VLAN 20 works | PC access port is in VLAN 20 despite VLAN 10 IP | Inspect host's access switchport and which VLAN learns its MAC |
| Trunk drops all VLANs | One end in access mode, trunk negotiation mismatch, or LAG mismatch | Check operational mode, link state, LACP/port-channel, and logs |
| Uplink shows STP blocking | Loop protection or PVID inconsistency, not necessarily missing allowed VLAN | `show spanning-tree`, logs, topology, and native VLAN on both ends |
| No MAC from remote host | Host sent no traffic, MAC aging, port-security, wrong VLAN, or wrong capture | Generate authorized traffic; inspect MAC/ARP tables and counters together |
| Valid IP/network yet TCP fails | Could be routing, firewall, gateway, or ACL after L2 succeeds | Prove ARP/MAC and gateway reachability before debugging TCP |
| Capture shows no VLAN tag | Frame is actually native/untagged, or SPAN/NIC offload stripped tag | Check mirror port config, tag mode, and PVID/802.1Q config |

A trunk can also be affected by VTP/pruning, VLAN translation, QinQ (802.1ad), private VLANs, or fabric/overlay mechanisms. Where those features exist, confirm how the platform maps VLANs rather than assuming every frame follows a simple 802.1Q trunk model.

## 8. Classification Exercises and Answers

For each case, identify the **confirming evidence**, **what remains unproven**, and the **next check**.

| Case | Initial observation | Sound diagnostic direction |
| --- | --- | --- |
| **1** | Both trunk ends native 99; SW-A allows 10,20,99, SW-B allows 20,99; VLAN 10 cannot communicate | **Allowed VLAN mismatch** for VLAN 10. Confirm design requires VLAN 10, active VLAN state, and STP state before adding it |
| **2** | SW-A native 99, SW-B native 1; tagged VLAN 10 traffic still passes | **Native VLAN mismatch**. Inspect untagged mapping, tag-native mode, and STP/CDP warnings |
| **3** | Both ends allow VLAN 10 yet `show interfaces trunk` omits VLAN 10 from forwarding | Insufficient to blame allowed list; check active VLANs, STP blocking, and pruning |
| **4** | PC has a VLAN 10 subnet IP yet its MAC appears in VLAN 20 on the access port | **Wrong access VLAN / patching**, no evidence of trunk fault yet; inspect the PC's access switchport |
| **5** | A SPAN capture sees no VLAN tags while both trunk ends report native 99 | Neither stripped tags nor wrong native is proven yet. Verify SPAN config, offload, frame direction, and tagged/untagged rules |
| **6** | After editing the allowed list, the management gateway on VLAN 30 loses connectivity | Suspect VLAN 30 was dropped by an **overwrite-entire-list** command; inspect new config and restore management path per rollback procedure |

### Sample Incident Record Template

~~~text
Time and timezone:
Symptom / affected VLAN / healthy control VLAN:
Source host / MAC / IP / access port / gateway:
L2 path and trunk port pair or logical port-channel:
Both trunk ends: operational mode, native VLAN/PVID, tag native:
Both trunk ends: allowed list, active VLANs, STP forwarding/pruning:
MAC/ARP and interface counters with timestamps:
CDP/LLDP, STP/PVID logs or packet capture (if available):
Confirming evidence:
Unverified hypotheses:
Approved change and verification / rollback criteria:
~~~

## 9. Key Takeaways

To diagnose trunk issues accurately, ask: **“Which VLAN does this frame enter on, is it allowed to cross the link, and which VLAN will the far end place it into?”** A native VLAN mismatch makes the two ends interpret untagged frames differently; an allowed VLAN mismatch blocks a required VLAN on one or more hops. These two settings are independent and can both be wrong at once.

A trustworthy conclusion rests on **both ends of the trunk**, actual ports and port-channels, VLAN/STP states, MAC/ARP tables, and measurements from the right vantage point. Only once evidence is solid should you consult the design and apply the smallest scoped fix, rather than guessing at VLAN changes or disabling protection mechanisms.
