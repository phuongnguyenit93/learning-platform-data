# Distinguishing Link-Up Ports from Ports Permitted to Forward Data

## 1. Why Can Link Lights Be On While the User Has No Network?

A workstation plugs in an Ethernet cable, link LEDs light up on both the NIC and the switch, and the OS reports **Connected – 1.0 Gbps**, yet the machine gets no DHCP lease, cannot reach its gateway, or reaches only a guest network. There is **no contradiction**: a port can establish a physical link while user data is not yet permitted to forward through that port, VLAN, or end-to-end path.

In the **NETWORK_TROUBLESHOOTING** module, the goal is to isolate faults using evidence from clients, switches, logs, and packets before investigating DNS, IP/routing, TCP, TLS, and HTTP. This lesson in the **Local Area Network** chapter focuses on a frequently confused boundary:

- **Link up:** PHYs at both ends negotiated a link at a given speed/mode; on some platforms operational state also reflects certain logical conditions.
- **Permitted to forward data:** frames/packets for a **specific VLAN, direction, protocol, and session** satisfy STP, authentication, port policies, VLAN/trunk rules, LAG state, ACLs, and downstream devices.
- **Application working:** even after the LAN forwards frames, IP/routing, DNS, TCP, TLS, HTTP, and backend services can still fail.

**Lesson objectives:** accurately read and interpret link/admin/STP/authentication states; recognize “port up yet data blocked” conditions; verify with tests sharing the exact source, VLAN, direction, and time; and write conclusions limited strictly to what the evidence proves.

> Addresses `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` in examples are documentation-only addresses. Commands merely illustrate how to measure; substitute devices and targets you are authorized to test.

## 2. Four States to Separate Clearly

Never treat a single `up` field or green LED as the answer to everything. At minimum, separate **four state categories**:

| State category | Meaning | Example values | What remains unproven |
| --- | --- | --- | --- |
| **Administrative** | Whether the port is administratively enabled or shut down | `admin up`, `administratively down` | Admin up does not prove a cable is plugged in or forwarding is allowed |
| **Physical / operational link** | Whether link is established or signal is lost; may report speed/duplex | `connected`, `link up`, `1 Gbit/s full-duplex` | Link up does not prove the right VLAN or STP forwarding |
| **Control-plane / port eligibility** | Do STP, 802.1X/NAC, LACP, port security, and policies allow that specific flow? | `forwarding`, `discarding`, `authorized`, `unauthorized`, `selected` | One isolated forwarding/authorized flag does not prove all traffic is allowed |
| **Data-plane reachability** | Frames/packets actually travel from source to destination and return within the tested scope | ARP exchange, MAC learned, DHCP ACK, TCP connected | One passing test does not prove all VLANs, apps, times, or directions work |

An Ethernet port can show **link up, speed 1000 Mb/s**, while simultaneously:

- STP holds the port in **discarding** for a VLAN/instance to prevent loops;
- an **802.1X session is unauthorized**, restricting normal network traffic;
- the access port is in the wrong **VLAN**, or the uplink trunk omits that VLAN;
- the port belongs to an EtherChannel/LAG yet the member is **excluded from carrying data**;
- **port security**, ACLs, storm control, DHCP snooping, Dynamic ARP Inspection, or IP Source Guard drops a class of frames;
- the LAN forwards fine while missing routes, DNS, TCP listeners, TLS certificates, or broken apps cause failure.

Conversely, a port reporting **down** may reflect admin shutdown, err-disable, signal loss, or failed link negotiation—which belongs to a different investigation path. Some platforms report policy-disabled ports as operationally down, so **do not assume every port-security fault looks like “link up yet blocked”**.

### 2.1. Visualizing Control Plane vs. Data Plane

~~~mermaid
flowchart LR
    H["Host NIC<br/>Link: UP"] --> A["Switch access port<br/>Admin/oper: UP"]
    A --> B{"Is STP forwarding<br/>for this VLAN?"}
    B -->|No| X["User frames are not forwarded"]
    B -->|Yes| C{"Does 802.1X / policy<br/>allow this session?"}
    C -->|No| Y["Only policy-permitted traffic passes"]
    C -->|Yes| D{"Are VLAN, trunk, LAG,<br/>ACL, and guards valid?"}
    D -->|No| Z["Dropped or placed in wrong network"]
    D -->|Yes| E["Frame forwarded to next hop"]
    E --> F["Continue checking<br/>IP / DNS / TCP / TLS / HTTP"]
~~~

This diagram is a mental model, not a mandatory hardware pipeline for every ASIC/switch. A policy may apply before or after MAC learning, on ingress or egress, or per VLAN. Control frames such as **BPDUs, EAPOL, LACP, and LLDP** can still be processed in states where user data frames are blocked; seeing control traffic **does not mean** the port is forwarding application traffic.

## 3. STP: Link Up While Forwarding Depends on VLAN or Instance

### 3.1. Why Can STP Block Data?

Layer 2 switches often have redundant links. If every path forwarded simultaneously in a broadcast domain without control, loops would trigger broadcast storms and MAC flapping. **Spanning Tree Protocol (STP)** selects which paths forward and blocks redundant paths to maintain a loop-free logical topology.

In RSTP/MSTP, common port states are:

| State | Receives/processes control frames? | Learns MAC addresses from data frames? | Forwards user data frames? |
| --- | --- | --- | --- |
| **Discarding** | May receive/process BPDUs per port role | No, under normal STP operation | **No** |
| **Learning** | Yes | **Yes** | **Not yet** |
| **Forwarding** | Yes | **Yes** | **Yes**, if other policies also permit |

Older STP implementations use **blocking, listening, learning, forwarding, and disabled**. Do not treat state names across different standards/vendors as strictly identical in every edge case.

Crucially, **forwarding can be per-VLAN or per-STP-instance**:

- With PVST+/Rapid-PVST+, a trunk port can be forwarding for VLAN 10 while blocking/discarding for VLAN 20.
- With MSTP, VLANs map into instances; verify **which instance owns each VLAN** and the port's state in that instance.
- On devices or bridges without per-VLAN STP, use that platform's topology view.

**Example:** trunk SW-A ↔ SW-B is link up; VLAN 10 applications work while VLAN 20 traffic does not cross this branch. Checking only `show interfaces status` (`connected`) misses the cause; you must inspect STP for VLAN 20 on the exact port/instance. If STP blocks one branch, VLAN 20 **may** still flow via another forwarding path—never assume the entire VLAN 20 is down.

### 3.2. Edge Ports and BPDU Guard

User-facing ports are commonly configured as **edge/PortFast** so they enter forwarding quickly when safe. If an edge port receives a BPDU while **BPDU Guard** is active, many platforms transition it to err-disable or policy-disabled, which typically shows up as link down rather than staying link up.

Do not “fix” this by disabling BPDU Guard or forcing forwarding without understanding the topology. Someone plugging a small switch under a desk can form a real loop; the protection policy is doing its job.

### 3.3. What to Record When Reading STP State

Record **port, VLAN/instance, role, state, timestamp, and recent topology changes**. Saying “STP is forwarding” is useful only when you specify **for which VLAN**. Check topology change logs, alternate paths, and link flaps; STP transitions right after a topology change can be normal during convergence, while prolonged outages require finding the underlying cause.

## 4. Authentication and Access Control: 802.1X, NAC, MAB, Port Security

### 4.1. 802.1X: The PHY Lights Up Before the User Is Authorized

In 802.1X, the client **supplicant** talks to the **authenticator** (usually the switch), while an authentication server such as RADIUS decides access rights. Before authorization completes, the switch may permit authentication frames (like EAPOL) while blocking regular network traffic by policy.

Typical symptoms:

- NIC reports connected, switch reports link up.
- Host gets no DHCP lease or lands in a guest/quarantine network.
- The 802.1X session reports `unauthorized`, `authentication failed`, `no response`, or gets assigned an unexpected VLAN/policy.
- Another machine on the same port **may** behave differently due to identity, certificate, MAC, policy group, or session state.

**MAB (MAC Authentication Bypass)** evaluates devices by MAC address when 802.1X is unavailable; access rights depend on policy. Recognizing a MAC does not automatically grant full network access.

Read `authenticated` and `authorized` according to your platform's definitions: a session can authenticate identity successfully yet receive only a **restricted VLAN, dynamic ACL, or Security Group**. Link up and an IP address are still not enough for the intended business flow.

### 4.2. Port Security Can Limit, Drop Frames, or Disable the Port

Depending on config, port security caps learned/allowed MACs and takes a configured violation action:

| Illustrative action mode | Observable behavior |
| --- | --- |
| **Protect** | Frames from violating source MACs are dropped, often with little or no logging depending on platform |
| **Restrict** | Violating frames are dropped while incrementing counters/logs/traps depending on device |
| **Shutdown / err-disable** | Disables the port or forwarding; link/operational state may go down |

Exact mode names and behavior vary by switch and OS version. Inspect **violation rules and counters** before calling a port bad. Frequent triggers include swapping laptops, using docks/IP phones, running hypervisor/VM bridges, or plugging in a mini-switch that introduces extra MACs.

Never disable port security or raise MAC limits in production without authorization; doing so weakens access control.

## 5. VLANs and Trunks: Port Forwarding Yet Frames Go Astray or Drop on Uplink

A port can be STP-forwarding and still lack a path to its intended gateway because of VLAN or trunk settings.

### 5.1. Access Ports, Trunks, and VLAN Tagging

- **Access port:** normally places untagged host frames into a configured VLAN. Some setups also run a voice VLAN for IP phones; do not assume every access port carries strictly one traffic type.
- **Trunk:** carries multiple VLANs via 802.1Q according to allowed lists, active state, pruning, and STP forwarding. Native VLAN / untagged rules must match on both ends.
- **Allowed on the port is not enough:** the VLAN must also exist/be active on involved switches, forward along the entire path, reach a valid gateway/peer, and pass other policies.

Example path:

~~~mermaid
flowchart LR
    H["PC<br/>VLAN 20"] --> A["SW-A<br/>Gi1/0/12 ACCESS VLAN 20"]
    A --> T["SW-A trunk<br/>VLAN 10,20"]
    T --> U["SW-B trunk<br/>VLAN 10 only"]
    U --> G["Gateway VLAN 20"]
~~~

In this illustration, the host port and both trunk ends can all show link up. Yet VLAN 20 is missing from one side's trunk allowed list, so VLAN 20 frames stop crossing that hop. This can cause **ARP to the VLAN 20 gateway to get no reply**, while VLAN 10 keeps working normally.

Never conclude from `show interfaces trunk` on one side alone: compare **both ends and the full path**, including allowed/active/STP state. On an access port, being absent from trunk listings is expected.

### 5.2. Native VLAN, Tagged/Untagged, and Dynamic VLANs

If two trunk ends disagree on native VLAN, untagged frames may map into the wrong VLAN, causing leaks/drops and platform warnings. Verify via configuration checks and authorized captures; **never tweak native VLANs on a production trunk as guesswork**.

With 802.1X/NAC, VLANs can be assigned dynamically post-authentication. Thus “running config says access VLAN 20” may not show the VLAN enforced on the active session. Always check both the **session authorization result** and live forwarding.

### 5.3. MAC Learning Does Not Equal End-to-End Reachability

Switches normally learn source MACs from eligible frames entering a port and VLAN. When checking the MAC table:

- **MAC absent:** host may not have sent frames recently, entry aged out, control policy dropped frames, port is STP discarding, VLAN is wrong, or you checked the wrong switch/VLAN.
- **MAC present on expected port/VLAN:** proves the switch learned that source MAC there; **does not prove** frames reached the gateway or application.
- **MAC moves continuously between ports:** could be mobility, a loop, misconfigured LAG/MLAG, or moved hardware; inspect logs and topology rather than crying “loop” immediately.

If a host belongs in VLAN 20 yet the switch learns its MAC in VLAN 30, that is strong evidence to inspect ingress classification, NAC sessions, or tagging.

## 6. LAG/LACP, Protections, and Layer 2 Policies

### 6.1. Individual LAG Members Can Be Up Yet Not Forwarding

In a **Link Aggregation Group (LAG/EtherChannel)**, multiple physical links form one logical channel. LACP controls which members join the bundle; depending on implementation, a member can show link up while **standby, individual, suspended, or unselected**, carrying no port-channel data traffic.

Check together:

- Both **member link** status and **logical port-channel** status;
- LACP partner/system IDs, keys, and member parameter compatibility;
- VLAN/trunk/STP/policy settings on the logical port-channel per design;
- Per-member traffic distribution counters.

Never unplug uplink/port-channel cables one by one without understanding HA design; changing members can disrupt multiple VLANs. Also, do not expect every flow to spread evenly across members: LAG hashing often sends a single test flow down only one member.

### 6.2. Other Data-Plane Filtering Mechanisms

| Mechanism | What can happen despite link up | Clues to inspect |
| --- | --- | --- |
| **PACL / VACL / ACL, L2–L3 policies** | Drops a specific address, protocol, direction, or VLAN while other traffic passes | Rule/hit counters, policy order, ingress/egress, targets, timestamps |
| **Storm control** | Drops excess broadcast/multicast/unknown unicast; some platforms can shut down the port | Drop counters, thresholds, logs, traffic under load |
| **DHCP snooping** | Drops DHCP server messages on untrusted ports or rule-violating DHCP packets | Trust state, binding table, violation counters, DHCP logs |
| **Dynamic ARP Inspection (DAI)** | Drops invalid ARP packets per binding/policy rules | ARP inspection counters, DHCP snooping bindings, enabled VLANs |
| **IP Source Guard** | Blocks IP traffic whose source mismatches permitted bindings | Bindings, applied policy, and drop counters |
| **Port isolation / private VLAN** | Blocks peer-to-peer traffic within a segment by design | Port type, community/isolated roles, allowed destinations |
| **MACsec or specialized link protection** | Physical link up while data plane lacks valid auth/encryption | Session state, encrypt/decrypt counters, policies on both ends |

**These controls differ in layer, direction, and scope.** For instance, DAI dropping ARP prevents a host from learning the gateway's MAC, stopping IP packets to the gateway—a Layer 2 block with Layer 3 symptoms. DHCP snooping can stop IP assignment, yet swapping DHCP servers will not fix wrong trust port settings.

Link up also reveals nothing about **egress queues**: congestion drops or QoS policing can discard frames under load even while STP and VLANs are forwarding.

## 7. Reading State from the Client: Link vs. Actual Transmission

### 7.1. Windows: Identify Adapter, IP, Gateway, and Neighbor

Read-only PowerShell examples:

~~~powershell
# Find the right adapter; VPNs, virtual NICs, or multiple Ethernet cards may exist
Get-NetAdapter |
    Format-Table Name, InterfaceDescription, Status, LinkSpeed -AutoSize

# Inspect IP/gateway/DNS on the actual interface
Get-NetIPConfiguration -InterfaceAlias "Ethernet"

# Driver-reported frame/packet and error statistics
Get-NetAdapterStatistics -Name "Ethernet" | Format-List *

# Neighbor table (IPv4/IPv6): filter by InterfaceIndex if multiple NICs exist
Get-NetNeighbor |
    Select-Object InterfaceIndex, IPAddress, LinkLayerAddress, State
~~~

These commands **do not prove** the switch is forwarding. `Status=Up` and `LinkSpeed=1 Gbps` only reflect what the NIC reports; IP/gateway/neighbor entries guide the next layer.

Verify service paths with targeted tests:

~~~powershell
# Illustrative gateway IP; ICMP ping may be rate-limited or blocked
ping -n 10 192.0.2.1

# Test TCP to a real service after confirming hostname and path
Test-NetConnection -ComputerName app.example.com -Port 443
~~~

**Getting no ping reply does not prove the switch port is blocking frames:** the gateway may drop ICMP, the host may hold a wrong IP/subnet, ARP may be unresolved, or routes may exit another interface. Correlate neighbor tables and live traffic at the same timestamp.

### 7.2. Linux: Inspect Link, Addresses, Neighbors, and Packets

~~~bash
# Identify interfaces, admin/oper states, and addresses
ip -br link
ip -br addr

# Inspect detailed link status and counters on the right adapter
ip -s -s link show dev enp3s0
sudo ethtool enp3s0

# Selected route to gateway and target service
ip route get 192.0.2.1
ip route get 198.51.100.20

# Neighbor table for that interface
ip neigh show dev enp3s0

# Check gateway responsiveness (if ICMP is permitted)
ping -c 10 192.0.2.1
~~~

If the host uses VLAN subinterfaces, bridges, bonds, or namespaces, identify the **interface actually transmitting frames**. For example, `enp3s0.20` may carry VLAN 20 tagged traffic while `enp3s0` is the physical NIC; tag observations depend on probe placement and offloading.

**Do not read a `STALE` neighbor entry as a “network error”:** it may simply be a cached entry awaiting re-verification. Likewise, `REACHABLE` does not prove connectivity at all times or for all protocols; anchor conclusions to the current test.

### 7.3. ARP/DHCP as Useful Distinguishing Tests

When a host has no IP or cannot reach its gateway, ask:

1. Does the host emit **DHCP Discover/Request** and receive Offer/Ack (within the designed VLAN)?
2. With a valid IP, does the host send an **ARP request** for the gateway and receive an ARP reply?
3. Does the switch learn the source MAC in the right VLAN/port, increment ingress counters, and forward out the egress?

An **authorized** Linux capture can run:

~~~bash
# Capture only ARP and DHCP on the verified interface; stop after the test window
sudo tcpdump -ni enp3s0 -e -vv \
  'arp or (udp and (port 67 or port 68))'
~~~

For IPv6, inspect **Neighbor Discovery (ICMPv6 NS/NA)** in the equivalent link-resolution role; never cite missing ARP as proof IPv6 is broken, and never blindly block ICMPv6 since NDP relies on it.

**Capture limits:** host captures prove what the host/capture point observed; they do not prove frames crossed the switch or pinpoint which hop dropped them. Switch SPAN/mirroring requires authorization, understanding of ingress/egress direction, and awareness of mirror limits; hardware offload or NIC drivers may strip VLAN tags from view. Capture only what is needed, as DHCP, ARP, and other traffic can carry host/user metadata.

## 8. Reading State from the Switch: Link, VLAN, STP, and Forwarding Eligibility

Examples below use **Cisco IOS/Catalyst-style read-only syntax**; actual commands, state names, and availability vary by OS version and platform. Replace `GigabitEthernet1/0/12` and VLAN `20` to match your infrastructure, and use only authorized commands.

### 8.1. Inspect Port Link and Config

~~~text
show interfaces status
show interfaces GigabitEthernet1/0/12
show interfaces GigabitEthernet1/0/12 switchport
show running-config interface GigabitEthernet1/0/12
show logging
~~~

Record:

- **Admin/oper status**, speed, duplex, and link flaps;
- Access VLAN or trunk mode, native VLAN, and actual operational mode;
- Allowed VLAN limits and port policies;
- Errors, discards, and ingress/egress counters during the failure window.

Never assume “mode access = right VLAN” when dynamic NAC authorization may apply. Never read `show running-config` alone: check **operational state**, because control planes can alter active VLANs, STP states, or forwarding rights.

### 8.2. Check VLAN/Trunk and STP

~~~text
show vlan brief
show interfaces trunk
show spanning-tree interface GigabitEthernet1/0/12 detail
show spanning-tree vlan 20
show mac address-table interface GigabitEthernet1/0/12
~~~

Some platforms support `show spanning-tree vlan 20 interface ... detail`, though syntax differs across switches. Verify that **VLAN 20 is forwarding on the specific port/instance**, rather than assuming VLAN 1 or another instance represents VLAN 20.

`show interfaces trunk` typically lists only ports operating in trunk mode; **an access port not appearing in trunk output is normal**. Check allowed/active/forwarding status per VLAN across every needed uplink. `show mac address-table` may omit a MAC if the host is quiet or entries aged out; do not immediately assume the port is blocked.

### 8.3. Check Authentication, Security, LAG, and Policies

~~~text
show port-security interface GigabitEthernet1/0/12
show etherchannel summary
show ip dhcp snooping binding
show ip arp inspection statistics
show logging
~~~

Depending on switch OS version, 802.1X/NAC session status may use commands like:

~~~text
show authentication sessions interface GigabitEthernet1/0/12 details
show access-session interface GigabitEthernet1/0/12 details
~~~

Platforms may support only **one of these** or use completely different syntax. When reading NAC sessions, record `method` (dot1x/MAB), `authorization status`, applied VLAN/dACL/SGT, failure reason, session timestamp, and RADIUS logs. For LAGs, distinguish **logical port-channel up** from whether each member is `bundled/selected` or `suspended`. For DHCP snooping/DAI, inspect counters **per VLAN and interface** and confirm whether they increment during the test.

**Multi-day cumulative drop counters** alone do not prove a current fault. Sample values at `t1` and `t2`, compute the delta, and correlate with traffic during that exact window. Never clear counters or reset sessions before recording baseline evidence.

## 9. Isolation Workflow from Link Up to Forwarded Frames

~~~mermaid
flowchart TD
    A["Record source/dest, timestamp, expected VLAN, host, and switch port"] --> B{"Admin/oper link up on both ends?"}
    B -->|No| C["Isolate physical link / admin down / err-disable / link flap"]
    B -->|Yes| D{"STP forwarding for this VLAN/instance?"}
    D -->|No| E["Check topology and alternate forwarding path"]
    D -->|Yes| F{"802.1X/NAC, port security, LAG member permitted?"}
    F -->|No| G["Correlate session, policy, counters, and logs"]
    F -->|Yes| H{"VLAN/trunk both ends and filters/guards valid?"}
    H -->|No| I["Check allowed VLANs, ACLs, snooping, DAI, IPSG"]
    H -->|Yes| J["Measure ARP/DHCP/ND and traffic to gateway"]
    J --> K{"Evidence of reaching peer and returning?"}
    K -->|No| L["Measure next boundary: host, access switch, uplink, gateway"]
    K -->|Yes| M["Continue to IP/routing, DNS, TCP, TLS, HTTP if app still fails"]
    C --> N["Document hypothesis and distinguishing test"]
    E --> N
    G --> N
    I --> N
    L --> N
    M --> N
~~~

### Step 1 — Confirm the Right Port, VLAN, and Direction

Starting from a ticket like “PC-07 has no network”, first confirm the active NIC, MAC, switch port, and patch panel path (if any). Do not reuse conclusions from an old port if the user moved desks. Record **expected VLAN** per design alongside actual access/trunk/NAC VLANs; if an IP phone, dock, or VM sits in front, identify the true frame source.

### Step 2 — Separate Link Failure from Forwarding Policy

If the link is down, inspect admin state, err-disable, cable/PHY, link logs, and speed—do not waste time running DNS/TLS tests yet. If the link is up, check conditions most likely to **eliminate broad hypotheses**:

- STP state **on the specific VLAN/instance**;
- 802.1X/NAC/port security and assigned VLAN/dACL;
- LAG member and port-channel state if applicable;
- allowed/active/STP VLAN status across all trunks along the path;
- ACL, storm control, DHCP snooping, DAI, and IP Source Guard drop counters.

Adjust order based on clues. If 802.1X failure logs match the timestamp and the switch reports unauthorized, inspect the access session before auditing all of STP. If every VLAN 20 host on an access switch fails simultaneously while VLAN 10 works, check VLAN/trunk/STP on the uplink for VLAN 20 first.

### Step 3 — Verify with Specific Frames

Pick a specific frame or application test that must cross the boundary:

- **DHCP:** did the host send Discover? Did the switch see ingress? Did the server send Offer? Did the relay/gateway receive it? If Offer never returns, check trust ports, policies, and return path.
- **IPv4 ARP:** did the gateway ARP request leave the host? Did the switch learn the source in the right VLAN? Did the request reach the gateway? Did the reply return?
- **IPv6 NDP:** are NS/NA processed, and do IPv6 VLAN/RA/policies match design?
- **TCP to the real endpoint:** if gateway ARP works yet TCP/443 fails, trace routes/ACLs at higher layers; LAN link forwarding may already be healthy for that scope.

Every test must specify **source, destination, VLAN, protocol, port, direction, and timestamp**. Pinging a public IP outside the application path can serve as a control, yet does not prove the full VLAN-to-application path works.

### Step 4 — Divide the Path into Observation Boundaries

~~~text
Host -> Access port -> Access switch forwarding -> Uplink trunk
     -> Distribution switch -> Gateway/SVI -> Route/Firewall -> Service
~~~

Ask distinguishing questions at each boundary:

1. Did the host transmit the frame? (capture / NIC counters)
2. Did the access switch receive it and learn the MAC in the right VLAN? (MAC table, ingress counters, security logs)
3. Does the uplink forward that VLAN? (trunk allowed/active/STP)
4. Did the gateway see ARP/ND/IP? (neighbor table, authorized capture/counters)
5. Did the gateway reply, and does the return path follow the right route? (routing, ACLs, reverse path)

If the host capture shows an ARP request that the gateway capture never sees, the fault lies across **one or more segments between those two points**, not yet isolating a single box. If both captures see request and reply yet the host misses the reply, check return path and capture placement. In overlay/EVPN/MLAG environments, include those domains and check VLAN/VNI mappings and control-plane state per design; do not force a simple topology model onto every network.

### Step 5 — Record Conclusions at the Exact Evidence Level

Standard example entry:

> 14:10–14:18 (UTC+7), PC-07 link 1 Gbit/s full-duplex to SW-A Gi1/0/12. Switch shows access VLAN 20 and STP forwarding for VLAN 20, yet the 802.1X session is unauthorized and assigned an isolation VLAN per policy. DHCP Discover leaves the host; no Offer arrives during the window. Control PC-08 authorized cleanly and received DHCP. Next check: NAC/RADIUS status and policy applied to PC-07's session. Insufficient evidence to blame cabling or switch PHY.

Saying “the switch port is green yet has no network, must be the switch” hides the actual mechanism and invites harmful edits.

## 10. Real-World Scenarios

### Scenario A — STP Blocks Redundant Branch While VLAN Travels Another Path

**Symptom:** an engineer notices uplink `Gi1/0/48` is link up yet a VLAN 20 test fails to traverse that branch; VLAN 10 crosses the same uplink normally.

**Synthetic evidence:** `show interfaces` shows `connected`; `show spanning-tree vlan 20` shows `Gi1/0/48` in `discarding` for VLAN 20 while VLAN 10 is `forwarding`. Topology shows VLAN 20 has an alternate forwarding path.

**Interpretation:** physical link is up, and STP intentionally keeps VLAN 20 user frames off this branch. That **may be completely by design**, not a fault. Only if all of VLAN 20 loses connectivity should you check whether the alternate forwarding branch is healthy and VLAN/instance settings match.

**Next check:** inspect root bridge, VLAN 20 roles/states across relevant uplinks, and timestamped topology changes—never force forwarding just to “test”.

### Scenario B — 802.1X Unauthorized Despite Link Light

**Symptom:** a newly plugged laptop on `Gi1/0/12` has a 1 Gbit/s link yet cannot reach internal apps.

**Synthetic evidence:** switch reports session `unauthorized`, and RADIUS logs reject an invalid client certificate. A control PC on the same VLAN with valid credentials/certificate authorizes cleanly and accesses the app. The port shows zero FCS errors.

**Interpretation:** prioritize NAC/authentication policy for the laptop's session. Link presence and another PC working on the same port **rule out** prioritizing cabling swaps; also do not grant a policy bypass without proper approval.

**Next check:** inspect client certificate, system clock, supplicant config, RADIUS, and session policy, then re-verify after controlled remediation.

### Scenario C — Access Port Correct, Trunk Omits the VLAN

**Symptom:** 20 hosts in VLAN 30 on Floor 4 get no DHCP; VLAN 10 on the same floor works fine.

**Synthetic evidence:** access ports are link up, STP forwards VLAN 30, and MACs learn in VLAN 30. Trunk `SW-Access-04` ↔ `SW-Dist-01` is link up, yet the distribution side's allowed VLANs **omit VLAN 30**. The VLAN 30 gateway/DHCP relay never sees Discovers from these hosts.

**Interpretation:** the fault is isolated to VLAN 30 trunk forwarding. No need to swap NICs or touch DNS; DHCP fails because VLAN 30 never reaches its gateway.

**Next check:** compare allowed/active/STP on both trunk ends and recent config changes; after the network team updates under change control, verify DHCP, gateway ARP, and real services.

### Scenario D — Port Security Drops Dock/VM Frames

**Symptom:** a host behind an Ethernet dock has link, yet its guest VM cannot reach the network while the host still reaches some services.

**Synthetic evidence:** port security limits the port to one MAC; switch `security violations` counter increments whenever the VM transmits from a second MAC. Stopping the VM test halts counter growth, and the host continues operating normally under current policy.

**Interpretation:** MAC limit is a strong hypothesis for the VM traffic; exact behavior depends on protect/restrict/shutdown mode. Do not declare the switch broken or raise MAC limits in production without authorization.

**Next check:** verify approved design for hypervisors/docks/voice VLANs, authorized MACs, and security policy before proposing changes.

### Scenario E — DHCP Snooping/DAI Breaks DHCP or ARP

**Symptom:** a host has link and the right VLAN, yet a few static-IP devices cannot ping the gateway.

**Synthetic evidence:** DHCP snooping is enabled and DAI validates ARP against bindings; static-IP hosts lack matching bindings. ARP inspection drop counters rise precisely when those hosts emit ARP requests; DHCP-assigned hosts with valid bindings reach the gateway normally.

**Interpretation:** DAI/binding policy warrants review, yet still verify the **exact dropped frames, VLAN, and interface** before concluding. Static hosts may need static bindings or ARP ACLs per design; never turn off DAI across the VLAN recklessly.

**Next check:** inspect trust ports, static bindings/policies, logs, and authorized captures; adjust policy per design and re-verify gateway ARP afterward.

### Scenario F — LACP Member Up Yet Excluded from Forwarding Group

**Symptom:** an uplink has two physical links; one member shows `connected`, yet under load all traffic rides the other member.

**Synthetic evidence:** `show etherchannel summary` shows one member `suspended` due to mismatched config; the logical port-channel stays up via the remaining member. Counters on the suspended member carry no user data traffic.

**Interpretation:** the member link has physical carrier yet fails eligibility to join the LAG. If total capacity is halved, this can affect throughput, though full connectivity remains via the active member.

**Next check:** inspect LACP state, partner, keys, and required trunk/MTU/speed consistency for that model; schedule a consistent fix and re-measure both traffic and member state.

## 11. Diagnostic Traps to Avoid

| Hasty conclusion | Why it is wrong or incomplete | More valuable verification |
| --- | --- | --- |
| “Green port LED means the VLAN passes.” | LEDs usually indicate PHY/link, not STP/NAC/VLAN | Check per-VLAN STP state, 802.1X status, VLAN, and data plane |
| “Admin up means forwarding.” | Port can be oper down, err-disabled, or STP discarding | Inspect admin, oper, and relevant role/state |
| “Trunk up means all VLANs pass.” | Allowed/active VLANs and STP vary per VLAN and side | Compare both ends and per-VLAN forwarding state |
| “MAC absent from table means port is blocking.” | Host may be quiet, MAC aged out, or wrong VLAN checked | Trigger controlled traffic, check MAC table, counters, capture |
| “MAC is in the table, so TCP/443 will succeed.” | MAC learning proves only partial ingress handling | Test ARP/ND, gateway, and TCP to exact target |
| “DHCP unanswered means DHCP server is down.” | VLAN, relay, snooping, ACL, or NAC may block it | Trace Discover/Offer at boundaries and check policy drops |
| “Gateway ping timeout means STP blocking.” | ICMP may be filtered, IP wrong, ARP broken, or L3 policy | Correlate ARP/neighbors, STP state, flows, and TCP services |
| “Link up on LAG member means it carries traffic.” | Member may be standby/suspended/unselected | Inspect member selected/bundled state and counters |
| “Err-disabled port means faulty physical NIC.” | BPDU Guard, port security, or storm control may disable by policy | Check violation logs, policy, and recent events |
| “Change VLANs and disable ACLs right away to test.” | Destroys evidence and creates access security risks | Capture logs/counters/packets first; edit only under change control |

## 12. Practice: Distinguishing Link State from Forwarding Eligibility

### Exercise 1 — Reading a State Matrix

Four ports have synthetic states:

| Port | Link | STP VLAN 20 | 802.1X | VLAN and policy |
| --- | --- | --- | --- | --- |
| P1 | Up | Forwarding | Authorized | Access VLAN 20 valid |
| P2 | Up | Discarding | N/A | Trunk allowing VLAN 20 |
| P3 | Up | Forwarding | Unauthorized | Only policy-allowed EAPOL/traffic |
| P4 | Down | Not forwarding | Stale authorized session | No physical connection |

**Question:** which port meets preliminary conditions to forward VLAN 20 user data? Can you confirm a user on P1 can open web apps?

**Guided answer:** P1 satisfies the conditions **listed in the table** to forward VLAN 20 frames on this port; you still must verify uplinks, gateway, ACLs/guards, and services. P2 is blocked by STP for VLAN 20 on that port; P3 is unauthorized by auth policy; P4 has no link. You cannot infer HTTP success from P1 alone.

### Exercise 2 — Locating a Dropped VLAN Along the Path

Path: PC VLAN 20 → SW-A access port → SW-A trunk → SW-B trunk → VLAN 20 gateway. PC link is up, SW-A learns PC's MAC in VLAN 20, and PC sends ARP requests. Gateway sees no ARP; SW-A allows VLAN 20 on the trunk, while SW-B allows only VLAN 10.

**Question:** what is the strongest hypothesis? Which test confirms it at the boundary without editing configuration?

**Hint:** data points to VLAN 20 being disallowed on SW-B's trunk; re-verify allowed/active/STP VLAN state on **both ends**, counters, or authorized captures near uplink ingress/egress and gateway. Propose synchronizing allowed VLANs per design only after confirmation.

### Exercise 3 — Recognizing NAC Failure Instead of a Physical Fault

PC-A has NIC link up and gets no DHCP; switch access port shows `802.1X unauthorized`, and RADIUS logs show a certificate error. PC-B on an equivalent port/path with a valid certificate gets an IP and accesses apps.

**Question:** should you swap cables, force speed/duplex, or disable 802.1X as a “quick test”? Suggest two next measurements.

**Hint:** no reason to prioritize physical swaps. Check supplicant/certificate/trust/clock and RADIUS/authorization status for PC-A; compare PC-B's session VLAN/dACL; verify DHCP and TCP after controlled remediation of auth state.

### Exercise 4 — Separating ACLs, DAI, and Services

A host has a valid IP and receives ARP replies from the gateway, yet TCP/443 to the app times out. Switch access port is link up, VLAN is right, STP is forwarding, and session is authorized. DAI drop counters do not rise; firewall logs show a deny for TCP/443 from the host's subnet.

**Question:** is the port “permitted to forward data”? Can you declare the entire LAN healthy?

**Hint:** measurements support that frames needed to reach the gateway were forwarded **within the tested scope**, while a firewall policy drops TCP/443 to the application. You cannot declare “the whole LAN is healthy”, nor should you blame the switch port. Record the exact denied flow, source/destination/port/timestamp, and verify firewall rules against business requirements.

### Exercise 5 — Writing a Handoff-Ready Diagnostic Ticket

Use this template for an authorized practice run on a test network:

~~~text
Incident ID, user symptom:
Start/end timestamps, timezone:
Host, NIC/interface, IP/prefix, MAC (per collection policy):
Switch, port, patch panel, media, relevant uplink:
Expected VLAN and actual VLAN (including dynamic/NAC VLAN):
Admin state / oper state / link speed-duplex:
STP instance/VLAN, port role/state:
802.1X/MAB/NAC session, applied VLAN/dACL:
Port security / LAG / member state:
Trunk allowed/active/STP forwarding on both ends:
ACL, snooping, DAI, IPSG, storm-control: before/after counters:
MAC learning, ARP/ND, DHCP: results and timestamps:
Observation boundaries: host -> access -> uplink -> gateway:
Control check and controlled differences:
Leading hypothesis and supporting evidence:
What remains inconclusive / misinterpretation risks:
Next distinguishing test:
Owner and post-change verification plan:
~~~

**Passing criteria:** from this record, another engineer knows clearly **which port is up**, **which VLAN/session is forwarding**, **whether specific frames reach the gateway**, and sees conclusions bounded to actual measurements instead of vague claims like “switch has network”.

## 13. Field Reminders for On-Call Triage

**Link up is a necessary condition on physical Ethernet, not sufficient proof that user data is forwarding successfully.** Always distinguish admin state, PHY/oper state, per-VLAN/instance STP forwarding, 802.1X/NAC authorization, VLAN/trunk rules, LAG state, ACLs, and protection policies. Definitive proof comes from checking **specific frames/transactions** across each boundary, backed by timestamped logs, counters, and control checks.

When ARP, DHCP, or NDP fails to pass, locate the last point where traffic is still observed. When gateway communication is proven yet the application still fails, pivot to IP/routing, DNS, TCP, TLS, HTTP, and server logs. Never guess at configuration edits: **each test must answer a concrete question about the fault domain and yield verifiable evidence**.
