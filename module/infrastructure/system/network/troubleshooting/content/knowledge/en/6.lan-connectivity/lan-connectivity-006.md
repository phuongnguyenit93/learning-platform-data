# Correlating the MAC Table with Physical Ports and Device Location

## Learning Objectives

After completing this lesson, you will be able to:

- Explain how an Ethernet switch **learns source MAC addresses**, maintains a MAC forwarding table (MAC address table / FDB) per VLAN, and why an entry can move or expire.
- Correlate **IP → MAC → VLAN → switch port → downstream device → access port → wall jack/physical location** with timestamped evidence.
- Distinguish a **direct endpoint-facing port** from an uplink, port-channel, trunk, Wi-Fi access point, IP phone, hypervisor, or virtual network tunnel.
- Use endpoint and switch tools to verify IP/MACs, ARP/IPv6 Neighbor Discovery tables, MAC tables, LLDP, port status, and cabling records.
- Handle cases where a **MAC is missing, appears on multiple ports, moves/flaps**, or mismatches asset inventory without hastily changing VLANs, unplugging cables, or clearing the MAC table.
- Write a reproducible record and handoff for LAN/endpoint teams when physical port or device-location verification is needed.

This lesson belongs to the **Local Area Network** chapter of the **NETWORK_TROUBLESHOOTING** module. Within a troubleshooting workflow spanning symptoms and scope through DNS, IP, routing, TCP, TLS, and HTTP, MAC tracing isolates **which device or LAN segment is forwarding frames**—it does not by itself prove the final cause of a TCP timeout or HTTP error. Use MAC tables, logs, and measurements to determine where to check next instead of guessing at configuration changes.

## 1. What Does the MAC Table Tell You?

An Ethernet switch learns from the **source MAC address** of frames entering a port in a given VLAN/bridge domain. A learned entry typically records:

- **VLAN / bridge domain** to which the frame belongs.
- **MAC address** observed as the source.
- **Logical/physical interface** where the switch learned that MAC, e.g., `Gi1/0/18`, `Te1/1/1`, or `Po12`.
- **Entry type**: dynamic, static, secure, or remote depending on platform; some devices also show age, EVPN/VTEP details, or flags.

Example table on an access switch:

```text
VLAN    MAC address      Type       Port
120     0211.2233.4455   DYNAMIC    Gi1/0/18
120     02aa.bbcc.ddee   DYNAMIC    Gi1/0/24
210     0211.2233.4455   DYNAMIC    Po1
```

In this example, `02:11:22:33:44:55` is a sample MAC; switch notation `0211.2233.4455`, Linux notation `02:11:22:33:44:55`, and Windows notation `02-11-22-33-44-55` represent the exact same 48 bits. **Normalize formatting while preserving the value** before comparing. Never ignore the VLAN: the same MAC can hold entries in multiple VLANs depending on design and system behavior.

The MAC table answers: **“To forward a frame in this VLAN to this MAC, which port is the switch using?”** It does **not directly** answer “which room is the user sitting in?” or “does this IP belong to that MAC?”.

### 1.1. MAC Learning and Aging

- A frame from a device entering the switch with a **source MAC** updates the learned location of that MAC in the matching VLAN.
- For *dynamic* entries, the switch can age them out if no source traffic arrives within the configured aging timer.
- *Static*, *secure*, or control-plane/EVPN-programmed entries follow different rules than ordinary dynamic entries; inspect type and flags before interpreting.
- When a destination MAC is not yet learned, a switch may **flood unknown unicast** within the VLAN per configuration and policy. Thus “no MAC entry” does not always mean the endpoint is powered off or absent.
- When an endpoint moves, changes ports, roams APs, or topology shifts, the same MAC can be re-learned on a new port. Unexpected *MAC move* events must be correlated by timestamp, frequency, and path.

For example, a quiet host that only receives frames without transmitting any source-MAC frames during the measurement window may not appear in that switch's table. Note also that many switches enforce learning limits, port-security, storm control, or L2 policies that affect what you observe.

### 1.2. Distinguishing the MAC Table from ARP and IPv6 Neighbor Discovery

Three data sources are frequently confused:

| Data source | Primary mapping | Held by | Notes |
| --- | --- | --- | --- |
| **FDB / MAC address table** | `(VLAN, MAC) → port` or remote next hop | L2 switch / bridge | Learned from frames; gives L2 direction, not IP or room location. |
| **ARP table** (IPv4) | `IPv4 → MAC` of neighbor on the L2 link | Host / router / SVI | Can be stale, incomplete, or reflect VRRP/anycast or proxy ARP. |
| **Neighbor Discovery cache** (IPv6) | `IPv6 → link-layer address` where applicable | Host / router / SVI | Has states like REACHABLE, STALE, INCOMPLETE; not a physical location map. |

If a host accesses an **IP on another network**, its neighbor cache typically stores the **default gateway's MAC**, not the remote server's MAC on the distant subnet. At each routed hop, Ethernet source and destination MACs change for that link. Therefore, you cannot trace an endpoint's MAC across routers/VLANs as if it were a single continuous Layer 2 frame.

A MAC in ARP can also represent a virtual gateway (VRRP/HSRP), proxy ARP, or middlebox. Confirm the target is the real endpoint before tracing.

### 1.3. A Port in the FDB Is Not Necessarily the Endpoint's Port

```text
Laptop
  |
Jack 3F-A-024 -- patch panel -- Gi1/0/18 [SW-ACCESS-03]
                                      |
                                  Po1 / trunk
                                      |
                                  Po12 [SW-DIST-01]
                                      |
                                      +---- VLAN 120 gateway / router
```

If you look up the laptop's MAC on `SW-DIST-01` and see `Po12`, that usually means **the MAC lies behind port-channel Po12**. Identify the peer on `Po12`, move to the access switch, and look up the MAC again in the same VLAN. Only when the switch nearest the endpoint points to a direct access port—and topology/cabling records confirm it—can you tie it to a wall jack.

With Wi-Fi APs, IP phones with PC pass-through, unmanaged hubs/switches, or hypervisors, even an access port can sit in front of multiple devices. A single FDB line does not prove who is using the machine.

## 2. Information to Prepare Before Tracing

At minimum you need **timestamps**, **target device identifiers**, and **observation vantage points**. Collection template:

| Field | Example | How to verify |
| --- | --- | --- |
| Symptom and scope | One laptop cannot reach internal API; peers in same VLAN work. | Ticket, user report, control test. |
| Timestamp | `2026-12-08T14:18:20+07:00`. | Endpoint/switch clocks; check clock skew. |
| Endpoint IP | `192.0.2.45/24`. | Read IP config on endpoint or verified lease. |
| Target NIC MAC | `02:11:22:33:44:55`. | Read directly from active NIC/VLAN/adapter; cross-check ARP/ND/DHCP. |
| VLAN / bridge domain | VLAN `120`. | Switchport/SVI, learned table, verified network data. |
| Nearest known switch | `SW-DIST-01`, management IP in inventory. | Network diagram/inventory, authorized discovery. |
| Expected cabling/location | `SW-ACCESS-03 Gi1/0/18` → jack `3F-A-024`. | Patch panel records, LLDP, cable labels, on-site check. |
| Question to answer | Where does the MAC appear and is it actually this endpoint? | Combine multiple sources; do not guess from IP. |

The prefix `192.0.2.0/24` and `02:` MACs in this lesson are illustrative examples only. In live environments, use only authorized addresses and device names; do not record secrets, personal data, or out-of-scope details.

### 2.1. Confirming the Right NIC and MAC on the Endpoint

**Linux:**

```bash
date --iso-8601=seconds
ip -br addr
ip -br link
ip -d link show
```

`ip -br link` shows interfaces and MAC addresses (where applicable); `ip -d link show` helps identify VLAN subinterfaces, bonds, bridges, or virtual interfaces. On Wi-Fi, an adapter may use a distinct MAC per SSID. If a host has multiple adapters or a VPN, record the **NIC sending traffic on the LAN under investigation**, not blindly the first MAC listed.

**Windows PowerShell:**

```powershell
Get-Date -Format o
Get-NetAdapter | Format-Table Name, Status, MacAddress, LinkSpeed -AutoSize
Get-NetIPConfiguration
```

Compare `InterfaceAlias/InterfaceIndex`, IP, and MAC of the connected adapter. Wi-Fi adapters or hosts with MAC randomization may present a different address than the factory label. Any address inferred from a DHCP lease must also be checked to ensure the lease is still active and not reassigned.

### 2.2. If You Only Know the IP, Verify the IP–MAC Mapping

On Linux, from a host/router **with proper Layer 2 adjacency** to the endpoint's VLAN/segment:

```bash
ip neigh show
ip -4 neigh show to 192.0.2.45
```

On Windows:

```powershell
Get-NetNeighbor -AddressFamily IPv4
Get-NetNeighbor -IPAddress 192.0.2.45
```

Or `arp -a` for a traditional view. Distinguish fresh entries from stale or incomplete ones. If you query from a host on **another subnet**, you may see only the gateway's MAC or no direct neighbor entry. In that case, query ARP/ND on the SVI/router serving the target VLAN or from an authorized host in the same LAN.

For IPv6, record full scope/interface details; for example, link-local `fe80::/10` can repeat across interfaces and must specify the link. Use `ip -6 neigh show` on Linux or `Get-NetNeighbor -AddressFamily IPv6` on Windows. Do not assume an IPv6 suffix encodes the MAC address: privacy/stable addressing and modern IID generation methods do not embed the MAC.

**Cross-check the mapping:** correlate direct endpoint inspection, active DHCP leases, ARP/ND on the gateway/SVI, and asset management data when available. These sources may briefly diverge due to caching, movement, or NIC replacement; timestamp every observation.

## 3. Tracing a MAC from Distribution Switch to Access Port

### Step 1 — Confirm the Matching VLAN or Bridge Domain

Before querying the FDB, know which VLAN carries the endpoint's frames on **the switch you are inspecting**. Trunks carry many VLANs; the same MAC in another VLAN may not even represent the same path. Check access/native/tagged VLANs, QinQ, or bridge domains where used.

Record the measurement point: `SW-DIST-01`, device OS/version if relevant, timestamp, VLAN 120. Never infer a VLAN purely from an IP octet; subnet and VLAN are separate concepts.

### Step 2 — Query the MAC Table on the Accessible Switch

On **some Cisco IOS/IOS XE devices**, reference commands:

```text
show mac address-table address 0211.2233.4455
show mac address-table vlan 120
show interfaces status
```

Syntax and MAC formatting vary across vendors, OSes, versions, and L2/L3 platforms. On other systems, use the equivalent `show bridge/FDB/ethernet-switching table` command. Never paste configuration commands into unfamiliar environments.

Example on `SW-DIST-01`:

```text
Switch: SW-DIST-01
VLAN    MAC address      Type       Port
120     0211.2233.4455   DYNAMIC    Po12
```

**Current conclusion:** the distribution switch learned this MAC in VLAN 120 via port-channel `Po12`. This is likely an uplink toward an access switch; **it is not the laptop's physical location**. Record the MAC, VLAN, type, interface, and query timestamp.

Because the port is `Po12`, inspect its member interfaces, neighbors, and far-side peer. Never pick one physical member of a port-channel as the sole path: traffic is distributed by hashing algorithms and the FDB reports only the logical interface.

### Step 3 — Discover the Peer via LLDP/CDP and Topology Records

Reference commands on LLDP-capable switches:

```text
show lldp neighbors
show lldp neighbors detail
show interfaces port-channel 12
```

LLDP can reveal peer hostname, sending port, management IP, and capabilities; CDP is an alternative on certain ecosystems. **Seeing no LLDP/CDP does not mean there is no cable or neighbor**: the protocol may be disabled, filtered, or unsupported by the peer.

Cross-check output against rack/patch-panel diagrams, port-channel mappings, change logs, and inventory. In our example, `Po12` on distribution connects to `Po1` on `SW-ACCESS-03`.

### Step 4 — Query the MAC Again in the Same VLAN on the Access Switch

On `SW-ACCESS-03`:

```text
show mac address-table address 0211.2233.4455
show mac address-table interface GigabitEthernet1/0/18
show interfaces GigabitEthernet1/0/18 status
show interfaces GigabitEthernet1/0/18 switchport
```

Commands vary by platform; stick to **show/read-only** commands first. Example:

```text
Switch: SW-ACCESS-03
VLAN    MAC address      Type       Port
120     0211.2233.4455   DYNAMIC    Gi1/0/18
```

Continue verifying:

- Is `Gi1/0/18` an access port, trunk/hybrid port, or port-channel member?
- Is the port up with the right VLAN/PVID? Are port-security, 802.1X/MAB, voice VLAN, ACLs, or err-disable active?
- How many MACs are learned on the port? One MAC suggests a single endpoint, whereas multiple MACs may mean an IP phone with PC pass-through, an AP, a mini-switch, or a VM host.
- Were there link flaps, CRC/FCS errors, input drops, or MAC-move events around the incident window?

This identifies the **physical switch port clue**, not yet the user's physical desk. If the port connects to another device, keep following the topology.

### Step 5 — Map the Switch Port to Physical Device Location

Look for a verifiable chain of records:

```text
SW-ACCESS-03 / Gi1/0/18
        ↓ patch cord label
Patch panel PP-03 / P18
        ↓ horizontal building cable
Wall jack 3F-A-024 / 3rd floor, Zone A
        ↓ on-site verification
Managed laptop / asset
```

Evidence sources include port-to-jack schedules, asset inventory, LLDP/CDP (if peer supports it), cabling sign-off records, and confirmation from local site staff. **Switch interface descriptions** (e.g., `description 3F-A-024`) are just labels that may be outdated; verify against at least one independent source before confirming location.

Never unplug/replug cables or shut down ports to “see who loses network” without authorization and full awareness of downstream devices. A port may serve multiple users, IP phones, cameras, APs, or production equipment. If physical cable tracing is needed, coordinate with authorized staff during an appropriate window.

### Step 6 — Cross-Check Backward and Confirm Consistency

At this point you should have three linked pieces of evidence:

1. The endpoint/IP or management record confirms the target MAC at time T.
2. VLAN 120 FDBs on the involved switches trace the MAC consistently from distribution → access per topology.
3. Cabling/location records or on-site checks tie that access port to the wall jack or device.

If one piece contradicts the others, mark **“final location unverified”** and re-check caches, sources, VLANs, or recent changes. If authorized, send a lightweight test from the endpoint (such as an ARP/ICMP frame to the default gateway) to refresh MAC learning; note the timestamp and avoid generating heavy traffic.

## 4. Additional Tools on Linux Bridges and Virtual Environments

Physical switches are not the only devices with FDBs. Linux bridges and vSwitches maintain forwarding tables as well.

On a Linux host running a bridge, if you have administrative privileges:

```bash
date --iso-8601=seconds
ip -br link
bridge link show
bridge vlan show
bridge fdb show
```

The `bridge` commands reveal bridge ports, VLAN memberships, and the FDB. Do not confuse `self`/`permanent` entries belonging to the bridge or NIC itself with dynamic guest MACs. On a VLAN-aware bridge, match the VLAN alongside MAC and port; output varies by kernel and `iproute2` version.

In hypervisors/vSwitches, many VM MACs may share one physical uplink; trace further into port groups, vNICs, and VMs using authorized hypervisor tools. If a MAC resides behind a remote VTEP in EVPN/VXLAN, the table may point to a **tunnel endpoint**, not a local physical access port. Further tracing must use VNI/bridge domain, MAC routes, and VTEP state—never infer a final physical switch port from a remote tunnel next hop.

On Wi-Fi, Ethernet switches usually learn the AP's or bridge's MAC on the uplink; controller/tunnel architectures can change which MAC the wired switch sees. To locate a wireless laptop's AP, prioritize the AP/controller association table using the **client MAC active on that SSID**, timestamp, BSSID, AP name, and uplink port. Endpoint MAC randomization can change the client MAC across SSIDs or profiles.

## 5. Worked Synthetic Case Study: Tracing a Host That Cannot Reach a Service

### 5.1. Symptom

At `2026-12-08T14:18:20+07:00`, a 3rd-floor user reports laptop `client-3f-17` (`192.0.2.45/24`) cannot reach an internal API. Another host in VLAN 120 works normally. The endpoint confirms its Ethernet NIC uses MAC `02:11:22:33:44:55`.

The goal of the LAN check is to **pinpoint the exact port and attachment point** so we can inspect VLAN state, link status, events, and counters. There is no evidence yet to blame a firewall, DNS, or the application.

### 5.2. Chained Evidence Collection

| Step | Source | Evidence | Interpretation |
| --- | --- | --- | --- |
| 1 | Endpoint / IPAM or valid DHCP lease | `192.0.2.45` uses `02:11:22:33:44:55`, `Ethernet` NIC. | Provisional network identity; verify freshness and exact NIC. |
| 2 | VLAN 120 SVI / router | ARP `192.0.2.45 → 0211.2233.4455`. | IPv4/MAC mapping seen at gateway; subject to cache timing. |
| 3 | `SW-DIST-01` | VLAN 120 FDB shows `0211.2233.4455` on `Po12`. | Device is behind uplink/port-channel, not yet the access port. |
| 4 | LLDP / topology | `Po12` leads to `SW-ACCESS-03 Po1`. | Moves inspection point to the right peer switch. |
| 5 | `SW-ACCESS-03` | VLAN 120 FDB shows MAC on `Gi1/0/18`. | MAC learned on this access port at query time. |
| 6 | Port and cabling records | `Gi1/0/18 → PP-03/P18 → jack 3F-A-024`. | Likely physical path; needs label/patch and endpoint confirmation. |
| 7 | Interface logs/counters | 2 link flaps at 14:17–14:19, rising RX FCS on port. | Points toward physical branch to inspect; not yet proven cable vs. PHY. |

Once traced, the network team can inspect **the exact port `Gi1/0/18`** and its cabling run. If counters climb alongside the symptom, measure both ends over a clear window; swap only one variable in a controlled test (such as a verified patch cord) when authorized. If link and counters are clean, proceed to check DNS, IP routing, TCP, TLS, and HTTP from the failing source.

### 5.3. Read-Only Command Illustration

```text
# On SW-DIST-01:
show mac address-table address 0211.2233.4455
show lldp neighbors detail

# On SW-ACCESS-03:
show mac address-table address 0211.2233.4455
show mac address-table interface GigabitEthernet1/0/18
show interfaces GigabitEthernet1/0/18 status
show interfaces GigabitEthernet1/0/18
```

These illustrate syntax on some switch families; use equivalent commands on your real platform. Save **actual command outputs with timestamps and device names**, never substituting template examples for real evidence.

## 6. When MAC Data Does Not Match Expectations

### 6.1. MAC Not Found

Common reasons:

- The endpoint has not sent source frames recently; the dynamic entry aged out.
- Queried the wrong VLAN, bridge domain, switch, or VRF outside the traffic path.
- Initial IP–MAC info is stale; the host switched NICs, enabled Wi-Fi, randomized its MAC, or renewed DHCP.
- The endpoint sits behind a router, NAT, proxy, controller, or tunnel; the inspected switch only learns the next hop's MAC.
- The port is down, the VLAN is blocked, port-security limits learning, or the host is not actually connected.
- The MAC exists as static, secure, or EVPN remote rather than dynamic if the command filters dynamically.

**Next measurement:** re-verify the MAC directly on the exact endpoint, VLAN, observation point, and timestamp; observe authorized source frames or check SVI/switch logs. Never clear the entire MAC table just to “refresh” it; doing so causes flooding and erases existing evidence.

### 6.2. Multiple MACs on One Port

This can be normal behavior for:

- A trunk port or switch uplink.
- An IP phone daisy-chained to a PC via pass-through, sometimes across voice and data VLANs.
- A Wi-Fi AP, unmanaged switch, or IoT gateway.
- A hypervisor hosting VMs, a Docker bridge, or a device with an internal bridge.

Check port mode, MAC count, associated VLANs, LLDP neighbors, and downstream device type. **Multiple MACs do not automatically prove a loop or rogue device**, though they may require review under port-security/802.1X policies if contrary to design.

### 6.3. Same MAC Appears/Moves Between Two Ports

Distinguish carefully:

| Observation | Hypothesis | Additional data needed |
| --- | --- | --- |
| MAC moves right when a laptop is plugged into another wall jack. | Legitimate move. | Link-down/up events, desk-move ticket, LLDP/new port, timestamps. |
| MAC alternates continuously across two switch uplinks. | Layer 2 loop, multi-chassis design, EVPN mobility, LAG issue, or duplicate MAC. | STP events, MAC move logs, topology, LACP/MLAG state, bridge domain. |
| Two endpoints report the same MAC. | MAC spoof/clone, duplicate vNIC config, or replacement hardware. | Asset inventory, endpoint logs, 802.1X/MAB, DHCP/ARP bindings. |
| Wi-Fi MAC shifts across APs as user moves. | Normal roaming or per-client MAC behavior. | Controller association history, AP/BSSID, timestamps. |

MAC flapping can disrupt forwarding, yet **it does not automatically prove a loop**. Before shutting down uplinks or changing STP, check topology, event evidence, and impact scope; follow incident coordination if broad user outage is possible.

### 6.4. FDB Points to One Port While Asset Inventory Lists Another

Do not cherry-pick whichever source is convenient. The MAC table reflects learned state **at measurement time**; inventory reflects **documented** location, which may be stale. Verify timestamps, VLAN, live endpoint MAC, peer info, patch panel, and port labels; check whether desks, switches, ports, or patches were recently moved.

If on-site staff must verify physically, hand off the **port chain and evidence** for a controlled check. Never hunt by shutting down ports at random.

### 6.5. Can You Always Trace Back to a MAC from an IP?

No. ARP/ND requires the right Layer 2 context and valid data. In networks with Layer 3 segmentation, overlays, proxy ARP, NAT, DHCP relay, or Wi-Fi tunnels, the MAC seen at a given point may belong only to a next hop or middlebox. **Stop your conclusion where the traceable Layer 2 path ends.** Pivot to Layer 3 tables, VTEPs, controllers, or appropriate management records once frames cross a Layer 2 boundary.

## 7. Measurements to Combine When Verifying a Port

| Evidence group | Helps answer | Limitations |
| --- | --- | --- |
| FDB / MAC table (`VLAN, MAC, port, type`) | Which direction is the switch learning/forwarding the MAC? | Dynamic with aging/moves; port may be an uplink or tunnel. |
| ARP / IPv6 ND or DHCP lease | Which MAC is mapped to the target IP? | Cache/lease may be stale or belong to a gateway/proxy. |
| LLDP/CDP, network diagrams | Which peer is connected to this port? | May be disabled or outdated; does not identify end users. |
| Switch interface status/counters | Does the port show carrier, FCS errors, drops, or link flaps? | Rising counters alone do not name one cause; compare timed deltas. |
| 802.1X/MAB, port-security logs | What identity or authorization was recorded on the port? | Identity may be an intermediate device; access requires authorization. |
| Wi-Fi controller/client association | Which SSID, AP, and BSSID holds the client MAC? | Roaming and MAC randomization change observations over time. |
| Hypervisor/vSwitch/EVPN | Which vNIC, port group, VTEP, or segment holds the MAC? | Cannot deduce a physical local switchport from a remote MAC entry alone. |
| CMDB / patch-panel map / field check | Which wall jack and area match the switch port? | Records can be stale; confirm physically on site. |

## 8. Template for Tracing a MAC to Port and Location

The YAML below shows **synthetic data** structuring an investigation—not evidence of a live incident:

```yaml
incident_id: NET-20261208-031
topic: "Correlating MAC address with switchport and physical device location"
reported_symptom: "Laptop cannot access an internal service"
impact: "One machine; other hosts in VLAN 120 show no issue"
observation_time: "2026-12-08T14:18:20+07:00"
clock_sync: "not yet verified"
endpoint:
  asset: "client-3f-17"
  interface: "Ethernet"
  ipv4: "192.0.2.45/24"
  mac_normalized: "02:11:22:33:44:55"
  identity_confirmed_by:
    - "read MAC directly on NIC"
    - "cross-checked ARP on VLAN 120 gateway"
segment:
  vlan: 120
  bridge_domain: "3F Zone A LAN"
traces:
  - device: "SW-DIST-01"
    mac_type: "dynamic"
    learned_port: "Po12"
    next_hop_verified_by: "LLDP and uplink diagram"
    peer: "SW-ACCESS-03/Po1"
  - device: "SW-ACCESS-03"
    mac_type: "dynamic"
    learned_port: "Gi1/0/18"
    switchport_mode: "access"
    interface_vlan: 120
physical_mapping:
  switch_port: "SW-ACCESS-03 Gi1/0/18"
  patch_panel: "PP-03/P18"
  wall_jack: "3F-A-024"
  physical_device_verified: "not yet verified on site"
observations:
  - "MAC appears in VLAN 120 at two measurement points"
  - "Access port shows link transitions near the failure window"
  - "Have not yet compared FCS/counter deltas on both ends"
uncertainty:
  - "Have not verified cabling at jack 3F-A-024 connects to the right asset"
  - "Have not determined physical layer fault vs. DNS/TCP/application"
changes_made: "no configuration changes"
next_action: >-
  Correlate logs/counters on Gi1/0/18 with failure timestamps,
  verify patch panel mapping on site,
  then re-test from laptop and inspect DNS/TCP/TLS/HTTP if link is stable.
handoff_owner: "LAN/endpoint team"
```

In a real record, include collector name, exact commands and outputs, sanitized log/screenshot IDs, timezone, measurement window, data access scope, and receiving team acknowledgment. When user devices randomize MACs, avoid using a MAC as personal identification evidence. Store only data required by internal policy.

## 9. Field Investigation Checklist

1. **Confirm the target:** capture IP, MAC of the exact interface, and timestamp from the endpoint or an authoritative management source; note IPv4/IPv6 and VLAN.
2. **Identify vantage points:** router/SVI, distribution switch, or access switch; do not trace an endpoint MAC across a routing boundary.
3. **Query the right MAC + VLAN pair:** check FDB, entry type, port, and timestamp; do not confuse static/remote with dynamic.
4. **Follow the topology:** if the entry points to an uplink, trunk, port-channel, or tunnel, locate the peer and continue on the next appropriate device.
5. **Verify the access port:** mode, VLAN, link state, MAC count, LLDP, identity, and downstream devices.
6. **Check physical records:** patch panel maps, cable labels, wall jacks, location, asset records, and authorized confirmation.
7. **Correlate fault signals:** link transitions, FCS/CRC errors, drops, security events, and MAC moves within the exact incident window; old historical counters do not prove a current fault.
8. **Test hypotheses safely:** when testing, change one variable under control, record before/after, and keep a rollback plan.
9. **Hand off cleanly:** supply the IP/MAC/VLAN/switchport/jack chain, evidence, unknowns, assigned owner, and next measurement.
10. **Return to the service:** once LAN health is verified, test DNS, routing, TCP, TLS, and HTTP from the affected source before closing.

## 10. Practice Exercises and Guided Answers

### Exercise A — MAC Appears on an Uplink

**Problem:** VLAN 120 gateway shows `192.0.2.45 → 02:11:22:33:44:55`. On `SW-DIST-01`, the VLAN 120 FDB shows the MAC on `Po12`. A colleague says: “Po12 is where the laptop is plugged in.”

**Question:** What conclusion is valid, and what is the next step?

**Guided answer:** The valid conclusion is that the distribution switch learned the MAC via port-channel `Po12` at query time. That is normally an uplink toward downstream network devices, not the laptop's physical location. Use topology/LLDP to identify the peer, query the FDB in the same VLAN on the next switch, continue down to the endpoint-facing port, and then correlate patch-panel records.

### Exercise B — MAC Missing from the Table

**Problem:** The MAC does not appear on the access switch, even though the endpoint reports holding an IP. You consider clearing the entire MAC address table and rebooting the switch.

**Question:** List at least four lower-impact checks.

**Guided answer:** Verify IP/MAC on the exact interface and confirm freshness; confirm you are checking the right VLAN and switch; check whether the host is actually sending frames on the link; inspect dynamic/static/remote FDB entries, aging, and port status; cross-check ARP/ND on the right gateway, LLDP/topology, and port-security. If authorized, generate a tiny amount of traffic from the endpoint and watch MAC learning. Never flush tables or reboot just to test.

### Exercise C — One Port Holds Multiple MACs

**Problem:** `SW-ACCESS-03 Gi1/0/18` learns four MACs in VLAN 120, including the laptop's MAC. Are three unauthorized devices using the port?

**Guided answer:** Not enough to conclude. Check whether the port is an uplink, phone pass-through, AP, mini-switch, or hypervisor; inspect LLDP, port mode, asset records, and authentication policies. If contrary to design, escalate to the LAN/security team with evidence instead of shutting down the port yourself.

### Exercise D — Two Switches Log Continuous MAC Moves

**Problem:** One MAC moves between two uplinks several times per minute while the LAN experiences packet loss. Is a Layer 2 loop definitely occurring?

**Guided answer:** It is a strong signal to investigate, not proof of a loop. Collect MAC-move logs with VLAN, timestamps, peer ports, STP/LACP/MLAG state, and topology; check client roaming, EVPN mobility, or duplicate MACs. If LAN impact is spreading, trigger incident coordination and change control.

### Exercise E — IP and MAC in ARP Do Not Match Laptop Label

**Problem:** A laptop's printed factory NIC MAC is `00:aa:bb:cc:dd:ee`, while the Wi-Fi controller records client MAC `02:11:22:33:44:55`. Can you state the controller is seeing a different device?

**Guided answer:** Not yet. Wi-Fi clients may use private/randomized MACs per SSID. Verify the active MAC on the Wi-Fi interface, SSID/BSSID, controller association record, and timestamp; do not treat the printed label MAC as the sole identifier for wireless sessions.

## Takeaways

**The MAC table only tells you on which port and in which VLAN a switch learned a MAC address at a given time.** Finding the real physical location requires tying together accurate IP/MAC mappings, tracing the Layer 2 path across uplinks/peers, confirming the endpoint-facing port, and verifying cabling records and physical hardware. A MAC is not sole proof of identity, and a port in the FDB is not automatically a user wall jack. When records disagree, document what has been verified and measure at the next appropriate point instead of editing VLANs, clearing MAC tables, or shutting ports by guesswork.
