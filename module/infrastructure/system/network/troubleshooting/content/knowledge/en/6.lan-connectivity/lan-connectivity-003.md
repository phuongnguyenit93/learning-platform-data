# Detecting Duplicate IP Addresses, Wrong MAC Mappings, and Inconsistent ARP

## Learning Objectives

A workstation may hold a valid IPv4 address and ping its gateway successfully, yet reach a printer or server in the same VLAN only intermittently. In another scenario, every host loses connectivity to the gateway for a few seconds and then recovers on its own, while DNS and applications continue working from other networks. Causes may involve **duplicate IPv4 addresses**, an **ARP cache pointing to the wrong owner of an IP**, or **changing Layer 2 forwarding paths**, yet several legitimate mechanisms produce similar symptoms.

This lesson belongs to the **Local Area Network** chapter of the **NETWORK_TROUBLESHOOTING** module. It focuses on evidence-based investigation across hosts, switches, DHCP/IPAM, and ARP packets to isolate LAN issues before moving on to IP routing, TCP, TLS, HTTP, or application services.

After this lesson, you will be able to:

- Explain how ARP maps an **on-link peer's IPv4 address** to a MAC address and distinguish it from a switch's MAC forwarding table.
- Recognize signs of suspected duplicate IPv4s, stale neighbor caches, inconsistent ARP replies, and MAC flapping.
- Use Windows/Linux tools, DHCP records, ARP tables, and switch MAC tables to trace **IP → MAC → VLAN → port/device**.
- Read the direction of ARP request/reply messages, gratuitous ARP announcements, and neighbor states correctly; avoid treating a single MAC change as proof of an attack or conflict.
- Design low-impact corroborating tests and report the confidence level of your conclusion.

> **Principle:** Do not add static ARP entries, flush caches in bulk, reassign IP addresses, or disable ARP protection features the moment you spot an “unusual” ARP line. First confirm who owns the IP, on which port, in which VLAN, and since when.

## 1. Three Mappings to Distinguish

Suppose workstation **A** has IP `192.0.2.21/24`, server **B** is expected to own `192.0.2.50`, and both reside in VLAN 20. The prefixes `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` used here are **documentation-only addresses**. MACs `02:00:00:00:50:01` and `02:00:00:00:50:02` are likewise synthetic examples.

~~~text
                        VLAN 20 (same broadcast domain)

    Host A                       Switch S                    Host B
  192.0.2.21                   MAC/FDB table               192.0.2.50
  02:00:00:00:21:01          (VLAN, MAC) → port         02:00:00:00:50:01
       │                           │                            │
       └────── port Gi1/0/10 ──────┼────── port Gi1/0/24 ───────┘
                                   │
                             Gateway .1

  A needs to send to B:
  [1] A determines B is in the same subnet via the routing table
  [2] A sends ARP: "Who has 192.0.2.50?"
  [3] B replies: "192.0.2.50 is at MAC 02:00:00:00:50:01"
  [4] A stores IP .50 → MAC ...:50:01 in its neighbor cache
  [5] Switch learns source MACs and forwards frames per MAC/VLAN table
~~~

| Table/source | Mapping | Typical holder | Question it answers |
| --- | --- | --- | --- |
| **Routing table** | Destination prefix → interface/next hop | Host/router | Will packets go directly to an on-link peer or via a gateway? |
| **ARP / IPv4 neighbor cache** | IPv4 next hop → on-link MAC | Host/router | Which destination MAC must the Ethernet frame carry to reach the next hop? |
| **MAC/FDB/CAM table** | VLAN + MAC → forwarding port | Switch/bridge | Which port will frames with this destination MAC exit? |
| **DHCP lease / IPAM** | IP → client ID/MAC/owner and lease window | DHCP server/management system | Which device *was assigned/registered* this IP? Is there a duplicate assignment or static overlap? |

**These tables are not interchangeable.** DHCP records who *should or was expected to* use an address, ARP shows **which device actually answered**, and the switch shows **which port learned a MAC** at the time of observation. DHCP data alone does not confirm the address is actually used cleanly; the MAC table alone does not show which IP belongs to a MAC at Layer 2.

### What If the Destination Is Off-Subnet?

For example, A sends to `198.51.100.60`: if the route goes via gateway `192.0.2.1`, A normally **ARPs for gateway .1**, not directly for `198.51.100.60`. Therefore:

- For failures reaching a **host in the same VLAN**, inspect the neighbor entry for the destination host's IP.
- For failures reaching **the Internet or another VLAN**, inspect the neighbor entry for the **route-selected next hop**, then check routing and Layer 3 devices.
- With **proxy ARP** or special on-link routing, an intermediate device may reply to ARP for another IP. Do not treat every proxy ARP reply as a duplicate IP.

ARP applies primarily to **IPv4 on Ethernet and compatible links**. IPv6 uses **Neighbor Discovery Protocol (NDP)** over ICMPv6, including IPv6 Duplicate Address Detection; do not look for ARP messages when investigating IPv6 address conflicts.

## 2. Why Duplicate IPs or Wrong ARP Cause Intermittent Failures

### 2.1. Two Devices Using One IPv4 Address

Suppose B is the legitimate owner of `192.0.2.50` (`02:00:00:00:50:01`), and another device C is accidentally statically configured with `192.0.2.50` (`02:00:00:00:50:02`).

In the same VLAN, both B and C may answer “Who has .50?”, or emit ARP announcements for the address. Depending on timing and OS behavior, A's ARP table may hold B's MAC for a period and then switch to C's MAC. Connections to the same URL/IP may then hit two different devices, causing timeouts, wrong responses, TCP resets, or failed logins.

**Not every duplicate-IP host responds the same way.** Some OSes or duplicate-address detection mechanisms block use of the conflicting IP, log an error, and stop answering like a normal server. Symptoms also depend on firewalls, ARP policies, and neighbor cache expiration timing.

### 2.2. Stale Neighbor Cache or Unexpected Mapping

Suppose B replaced its NIC or migrated to another host, changing its real MAC address while other hosts still cache the old MAC. Traffic may wait for cache timeout, an ARP update, or a refresh mechanism. A stale cache causes failures until refreshed, **without two devices necessarily sharing the IP**.

In Linux, the `STALE` neighbor state only means “the entry has not been recently verified”; the kernel can still use it and verify reachability via Neighbor Unreachability Detection. **`STALE` is not proof of a fault.** By contrast, persistent `INCOMPLETE` or `FAILED` during reproduction indicates neighbor resolution did not succeed under the test conditions, prompting checks of VLANs, routes, ARP filters, ACLs, or the destination host.

### 2.3. MAC Flapping in the Switch Table

A switch learns source MAC addresses on ingress ports per VLAN. If the same MAC repeatedly appears on two different ports, the switch may log **MAC move/flap**. Causes include Layer 2 loops, misconfigured LAG/vSwitch links, roaming devices, failover links, VM migrations, or MAC spoofing.

**MAC flapping differs from duplicate IP:** one involves **the same MAC on multiple ports**, while the other involves **the same IPv4 claimed by multiple devices**—often with **two different MACs**. Use **both ARP and the MAC table** to identify what is actually changing.

## 3. Initial Clues and Distinguishing Questions

| Symptom | Hypotheses to distinguish | Priority evidence |
| --- | --- | --- |
| Only one same-VLAN IP is intermittently reachable | Duplicate IP, ARP cache flipping MACs, app running on two endpoints, bad port | Neighbor entries over time, ARP capture, DHCP/IPAM owner, port per MAC |
| Host reports “IP address conflict” / “duplicate address” | Two hosts on same IP, bad DHCP reservation/lease, static IP overlapping DHCP pool | Host logs, leases, ARP replies, and config on involved endpoints |
| Many hosts lose the gateway simultaneously | Gateway mapping changed, FHRP failover, port/uplink/VLAN issue, ARP security | Expected gateway MAC, ARP across multiple hosts, router/VRRP/HSRP and switch logs |
| Same-subnet ping fails with `INCOMPLETE` | No ARP reply, wrong VLAN, host offline, ARP filtered | Route/source interface, ARP capture, switch MAC/VLAN, peer state |
| Switch logs MAC move between two ports | Loop, LAG/vSwitch issue, endpoint roaming/migration, or spoofing | MAC table with VLAN/port/timestamp, topology, and STP/LAG logs |
| ARP changes MAC after HA role switch | Legitimate gratuitous ARP, VIP/virtual MAC, or conflict | Failover timestamp, VIP config, virtual MAC, cluster logs on both nodes |
| DHCP issues a valid IP but host sees ARP from another MAC | Static IP inside pool, stale lease, proxy ARP, NAT/middlebox | Lease + actual endpoint configs + packet capture |
| ARP stops resolving right after enabling security controls | Dynamic ARP Inspection (DAI) blocking due to missing/wrong binding, untrusted VLAN/port | DAI logs, DHCP snooping bindings, static ARP ACLs, dual-ended capture |

**Do not conclude from a single symptom.** “Ping fails” may mean ICMP is blocked, the peer is offline, or a route is missing; “unfamiliar MAC in ARP table” may be a NIC swap, HA device, proxy ARP, or valid config. Conclusions require observing the exact *address, VLAN, timestamp, and responding device*.

## 4. Measuring on a Linux Workstation

Suppose the issue involves Host B (`192.0.2.50`) on the LAN. Replace `enp1s0` with the real interface and the example addresses with authorized targets.

~~~bash
# 1. Inspect addresses, prefixes, and interface states
ip -br link
ip -4 addr show dev enp1s0

# 2. Check routing: which interface/next hop will the kernel use for .50?
ip -4 route get 192.0.2.50

# 3. Inspect IPv4 neighbor cache mappings on the relevant interface
ip -4 neigh show dev enp1s0
ip -4 neigh show to 192.0.2.50 dev enp1s0

# 4. Monitor neighbor entry changes while reproducing the issue
ip monitor neigh dev enp1s0
~~~

`ip monitor neigh` runs continuously until stopped; run it only as long as needed and record timestamps separately. If the host uses bridges, bonds, VLAN subinterfaces, or VMs, inspect the **interface actually used by the route**, and identify the underlying physical port when correlating with a switch.

Common neighbor states:

| Linux neighbor state | Common meaning | How to read it |
| --- | --- | --- |
| `REACHABLE` | Recent confirmation that the neighbor is reachable | Positive signal, but does not verify TCP/TLS/HTTP services |
| `STALE` | Entry exists but was not recently re-verified | Normal in many situations; not an error by itself |
| `DELAY` / `PROBE` | Waiting to probe / actively probing reachability | Watch whether it returns to `REACHABLE` or becomes `FAILED` during reproduction |
| `INCOMPLETE` | MAC not yet resolved for neighbor | Inspect ARP requests/replies and check VLAN/peer |
| `FAILED` | Neighbor resolution/verification failed | Correlate with capture and timing; do not blindly blame the peer |
| `PERMANENT` / `NOARP` | Entry or interface does not use standard dynamic ARP | Inspect configuration; may be intentional |

### Observing Live ARP Packets

~~~bash
# Capture ARP on an authorized interface with source/destination MACs,
# bounded packet count, without capturing application payloads.
sudo tcpdump -eni enp1s0 -tttt -c 100 'arp'

# Narrow the ARP filter to the IP under investigation:
sudo tcpdump -eni enp1s0 -tttt -c 60 'arp and host 192.0.2.50'
~~~

Standard Ethernet ARP requests are broadcast to `ff:ff:ff:ff:ff:ff`, and ARP replies are usually unicast, though unsolicited announcements may be broadcast. For accurate assessment, check **sender protocol address (SPA), sender hardware address (SHA), target IP, request/reply opcode, interface, and VLAN**. On VLAN trunks, ensure the capture point and filter see the intended VLAN; a host on an access port normally sees only its own VLAN's traffic.

**Synthetic** example illustrating changing replies:

~~~text
10:03:21  ARP, Request who-has 192.0.2.50 tell 192.0.2.21
10:03:21  ARP, Reply 192.0.2.50 is-at 02:00:00:00:50:01
10:03:26  ARP, Request who-has 192.0.2.50 tell 192.0.2.21
10:03:26  ARP, Reply 192.0.2.50 is-at 02:00:00:00:50:02
~~~

This is **evidence of two different mappings for the same IP**, not yet proof of two endpoints directly colliding on the IP. Proxy ARP, an HA appliance, or a forwarding component could be replying intentionally. Next, verify the IP owner, the role of both MACs, the switch ports, and any failover timestamps.

### Should You Use `arping`?

`arping` sends ARP probes to check responses from an IPv4 address on the local link; flags and exit codes vary by implementation. Example with **iputils arping** on Linux:

~~~bash
# Run only within authorized VLANs, interfaces, and scope.
arping -I enp1s0 -c 3 192.0.2.50

# With iputils -D: duplicate address detection check before assigning a new IP.
# Do not treat a single run as proof that an address is unused.
arping -D -I enp1s0 -c 3 192.0.2.60
~~~

Do not assign `192.0.2.60` to a host while another host is suspected of using it; survey according to IP allocation procedures. A device may ignore ARP due to ACLs, traffic filters, or sleep state, and some networks enforce protections that drop probes. Check the documentation for your `arping` version and cross-check DHCP/IPAM, switches, and logs; **never treat no reply as proof an address is free**.

## 5. Measuring on Windows and Identifying the Right Network Adapter

Windows provides commands to inspect IP configuration, routes, and ARP/neighbor tables:

~~~powershell
# IPv4 addresses, interfaces, and default gateways
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4

# Inspect network adapters and link states
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription

# IPv4 neighbor cache by interface
Get-NetNeighbor -AddressFamily IPv4
Get-NetNeighbor -InterfaceAlias "Ethernet" -AddressFamily IPv4

# Classic view: ARP cache per interface
arp -a

# Tests ICMP only; do not assume ping success confirms the application
ping -4 192.0.2.50
~~~

Use the exact `InterfaceAlias` on the live host, such as `Ethernet 2` or the Wi-Fi adapter; do not confuse Wi-Fi with a VPN adapter when the route selects another path. When troubleshooting an off-subnet IP, inspect `Get-NetRoute` to find the gateway requiring ARP rather than looking for the remote server's IP in the neighbor cache.

If Windows detects an IPv4 address conflict, record the exact message and OS event log entry along with IP, MAC, interface, and timestamp. Event names and IDs vary across Windows versions, drivers, and conflict-detection mechanisms; avoid relying on a generic Event ID without verifying the actual event.

**Limitation:** `Get-NetNeighbor`/`arp -a` shows mappings cached on the **measured host**, not whether the responder is the legitimate owner. Ping can trigger ARP resolution even if ICMP Echo is blocked; corroborate with packet captures and independent endpoint checks. When packet capture is needed on Windows, use Wireshark or an organization-approved capture tool.

## 6. Cross-Checking the Switch: From MAC to Port and VLAN

To find which device is transmitting frames with a given MAC, inspect the switch MAC/FDB table **in the right VLAN**.

Example commands on **some Cisco IOS/IOS XE platforms** (syntax and support depend on device):

~~~text
show mac address-table vlan 20
show mac address-table address 0200.0000.5001
show interfaces status
show interfaces GigabitEthernet1/0/24
show logging
~~~

Other switches provide equivalent commands or centralized monitoring dashboards. The MAC table contains **aged entries updated from source MAC learning**, so a missing MAC at query time does not prove the device left the network: it may be quiet, aged out, or reachable via another switch.

### Verifiable Tracing Sequence

1. **Identify the IP and VLAN** where the host fails; do not rely solely on written subnet notation if overlays, proxy ARP, or special routing exist.
2. **Read ARP/neighbor state on the affected host**, recording the MAC used for the destination IP or default gateway.
3. **Verify the expected MAC** against asset inventory, DHCP leases, the legitimate owning device, or HA logs.
4. **Locate the MAC on the switch** in the matching VLAN; if it appears on an uplink/trunk, follow across to the peer switch until reaching the access port or virtualization host.
5. **Correlate timestamps**, MAC-move logs, STP/LAG/port-security state, link status, and recent IP changes.
6. **Reproduce under control** when possible, capturing ARP replies and MAC tables before and after the symptom.

Do not use a MAC address OUI to definitively identify a vendor or physical device. MACs can be locally administered, randomized for privacy, virtualized, or spoofed; treat the OUI only as a **clue**, not proof of identity.

| Corroborating source | What it directly proves | What remains unknown |
| --- | --- | --- |
| Host A caches `192.0.2.50 → ...:50:02` | A currently uses that mapping in its neighbor cache | Is `...:50:02` the legitimate owner? |
| ARP reply on the wire says `.50 is-at ...:50:02` | Some node or middlebox sent a message claiming that mapping | Is it a real host, a proxy, or an HA device? |
| Switch learns `...:50:02` on Gi1/0/18 VLAN 20 | Frames with that source MAC arrived on Gi1/0/18 when measured | Does the port lead directly to an endpoint or another switch/vSwitch? |
| DHCP lease assigns `.50` to `...:50:01` | DHCP assigned/assigned-historically per that record | Is there a static IP, stale lease, different client ID, or out-of-band misuse? |
| Host B configures `.50` on NIC `...:50:01` | B configured that address locally | Is a second device also using it? Which MAC do other hosts learn? |

### DHCP, IPAM, and Static Addresses

Duplicate IPs frequently occur when a static IP is placed inside a DHCP pool, two DHCP servers have overlapping ranges, reservations are wrong, cloned VMs keep identical configs, or an offline device returns after its IP was reallocated.

Inspect at minimum:

- Active leases and lease history on the **DHCP server for the matching scope/VLAN**; compare client identifiers, MACs, and lease/expiration times.
- Reservations, exclusions, pools, and IPAM/CMDB records; note that static IPs may not appear in DHCP leases.
- DHCP relays/VLANs and active DHCP servers; a rogue DHCP server can hand out conflicting IPs, gateways, or DNS, though not every conflict is caused by a rogue server.
- Actual configuration on both suspect devices and when they booted or joined the network.

On Windows DHCP Server, DHCP administration cmdlets (with appropriate modules and permissions) can query leases and scopes, though they need not be run from a workstation. Without access, request time-bounded scope/lease logs from the DHCP administrators.

## 7. Legitimate Cases Easily Misdiagnosed

### 7.1. VRRP/HSRP Redundant Gateways and Virtual IPs

Gateway redundancy protocols often use a **virtual IP (VIP)** and **virtual MAC**. When the active router fails over, it may emit gratuitous ARP to refresh neighbor caches and Layer 2 forwarding tables. Depending on protocol and configuration, a virtual MAC may stay constant or the advertised MAC may change.

If multiple hosts simultaneously see the gateway MAC change, check FHRP/HA logs, active/standby states, failover timestamps, and approved VIP IP/MAC designs before calling it a conflict. Legitimate failover can cause a brief interruption; the actual issue to diagnose may be slow convergence or inconsistent HA config.

### 7.2. Gratuitous ARP Is Not Automatically Spoofing

Gratuitous ARP / ARP announcements are routinely used for duplicate-address detection, announcing a newly bound address, or updating mappings after failover. A message saying “`192.0.2.50 is-at 02:...`” without a preceding ARP request **is not sufficient** to prove malicious behavior.

What matters is **who sent it**, **in which VLAN**, **when**, **whether that MAC/IP matches approved design**, and **which hosts were affected**. If an unidentified source continuously advertises the gateway IP, escalate as a potential security incident with the security team; do not run ARP spoofing tools yourself to “test”.

### 7.3. Proxy ARP, Load Balancers, Overlays, or NAT

A router configured for proxy ARP can answer ARP for off-segment IPs. Load balancers or clusters may serve one VIP across multiple nodes; anycast designs and virtualized fabrics have specific mapping behaviors. A switch might not show the workload's inner MAC at all—it may learn the MAC of a hypervisor, tunnel uplink, or gateway.

Always gather network diagrams, VIP/HA records, bridge/vSwitch details, and approved configurations before declaring “MAC differs from asset inventory = spoofing”.

### 7.4. Dynamic ARP Inspection (DAI) and DHCP Snooping

Switch DAI validates ARP packets against DHCP snooping bindings or configured ARP ACLs. If a host uses a static IP without a valid binding or ACL entry, its ARP traffic may be dropped even though host, cable, and port are healthy. Symptoms resemble an unresolvable neighbor; DAI logs can identify the blocked port, VLAN, and packet.

Remediation must align with organizational IP allocation and trust policies, such as adding proper bindings/ACLs or fixing the IP setup. **Do not disable DAI across the board, mark all ports trusted, or bypass policy** just because ARP is blocked on the switch.

### 7.5. MAC Randomization, NIC Swaps, and VM Migration

Wi-Fi clients may use randomized MACs per SSID; VMs may migrate across hosts or change vNICs; NIC replacements introduce new MACs. ARP caches and DHCP records may show different MACs over time without two devices simultaneously claiming one IP. Correlate events against change windows and live endpoint state.

## 8. From ARP to IP, TCP, and Service Troubleshooting

Suppose users cannot reach `https://app.example.com`. Choose the next measurement based on destination location:

| Observation | Next verification step | Scope limit of conclusion |
| --- | --- | --- |
| No matching route / wrong interface | `ip route get` or `Get-NetRoute`, VLAN/VPN check | Fault may be IP/routing config, not necessarily ARP |
| Same VLAN, ARP for peer IP is `INCOMPLETE/FAILED` | Capture ARP, check link/VLAN, switch MAC table, peer state | Unresolved ARP does not by itself prove the peer is offline |
| ARP alternates between two MACs outside HA/proxy design | Verify MACs, IP owner, DHCP/IPAM, ports, and logs | Suggests duplicate IP or anomalous ARP replies; requires proof |
| Gateway ARP is stable, route is right, TCP SYN gets no answer | Capture source/destination, check ACL/NAT/firewall/path | Healthy ARP only confirms frame delivery to the next hop |
| TCP connects and TLS completes, HTTP 503 | Inspect ingress, backend, request ID | Do not treat a clean ARP table as proof of service health |
| DNS fails while testing with preserved hostname + verified IP works | Inspect resolver, split DNS, proxy | ARP to gateway may be fine; suspect DNS |

If the destination is on another VLAN or the Internet, the ARP cache only verifies the **local next hop**. It does not guarantee subsequent hops have valid routes or policies. Both ARP failures and DNS failures can make users report “cannot find server”, so tests must clearly separate each layer:

- **DNS**: does the domain name resolve to the expected IP in this context?
- **ARP**: is the local next-hop IP resolved to a MAC and able to exchange frames?
- **TCP**: does the session to the target IP:port complete the handshake?
- **TLS/HTTP**: do hostname, certificate, request, and application behavior succeed?

Do not use direct `https://IP` requests as an equivalent test for `https://hostname`: replacing the hostname with an IP in the URL changes TLS SNI, certificate name validation, and the HTTP `Host` header. To isolate DNS from connectivity, use a hostname-preserving test such as `curl --resolve` with a verified service IP, noting that a proxy may still perform target resolution/connection on the client's behalf.

## 9. Evidence-Driven Investigation Workflow

### Step 1 — Lock Down Scope and Reproduction

Record destination/gateway IP, hostname and failing action, VLAN, interface, network, affected devices, time window, frequency, and a working control host. Ask whether others on the same VLAN see the same issue or only one device.

### Step 2 — Identify Which IP Needs ARP

Read the host's routing table. For same-subnet/on-link destinations, the destination IP is the neighbor; for routed destinations, the neighbor is the next-hop IP. Record the actual interface and source IPv4 used.

### Step 3 — Record Neighbor State Before and During the Fault

Take two or more timestamped snapshots of the neighbor cache; compare IP → MAC and `REACHABLE/STALE/FAILED` states. If rapid flipping is suspected, run a time-bounded ARP capture to observe **actual replies**, not just the final cached state.

### Step 4 — Verify MACs and Owners via Independent Sources

Cross-check DHCP/IPAM, expected host configs, VIP/HA records, switch MAC tables, and physical ports/VLANs. Determine whether two MACs belong to two separate hosts, an HA pair, proxy ARP, or one device whose NIC changed.

### Step 5 — Correlate Impact and Timestamps

Align MAC changes or ARP replies with TCP timeouts, dropped app sessions, DHCP/DAI logs, MAC moves, HA events, and configuration changes. If the issue cannot be reproduced, document what was not observed; an old ARP record alone does not confirm the current cause.

### Step 6 — Form Hypotheses and Choose a Distinguishing Test

For example, “B and C both use `192.0.2.50`” predicts **two actual endpoints configured** with that IP or distinct non-HA/non-proxy ARP evidence. “Stale neighbor cache” predicts only one legitimate endpoint, with the difference explained by NIC swap, migration, or aging. Pick the least disruptive test that distinguishes the hypotheses.

### Step 7 — Remediate Under Change Control and Re-Measure

Only after confirming the legitimate IP owner should administrators coordinate updates to static configs, reservations, pools, VLANs, or ARP policies. In production, changing IPs, disabling NICs, flushing ARP globally, adding static neighbors, or disabling DAI can sever other devices. Verify remediation using **the same test, same vantage point, and same scope**, paired with logs and monitoring across multiple cache intervals.

## 10. Worked Practice Scenarios

### Scenario A: Printer Sharing an IP with a Monitoring Appliance

**Synthetic context:** A warehouse printer's IP is `192.0.2.50`, legitimate MAC `02:00:00:00:50:01`, registered as static in IPAM. After a new monitoring device is installed, users report intermittent printing failures.

| Observation source | Evidence in the 10:03–10:08 window |
| --- | --- |
| Host A in VLAN 20 | Neighbor entry for `.50` alternates between `...:50:01` and `...:50:02` |
| ARP capture on A | ARP replies for `192.0.2.50` arrive from both MACs in VLAN 20 |
| DHCP/IPAM | `.50` is registered to the printer; no DHCP lease exists for `.50` |
| Switch | `...:50:01` learned on printer port; `...:50:02` learned on monitoring device port |
| Monitoring device config | Found statically configured with `192.0.2.50` |
| HA/proxy ARP | No VIP or proxy design associated with this IP |

**Conclusion:** Strong evidence of **two physical devices configured with the same IPv4 address**, consistent with intermittent traffic redirection away from the printer. Coordinate with the monitoring device owner to assign a valid IP, re-verify ARP on A, and confirm stable printing. Do not force static MAC entries on every workstation, as that only masks the underlying conflict.

### Scenario B: Gateway MAC Changes After Failover

**Synthetic context:** Multiple hosts report the gateway `192.0.2.1` changed MAC briefly, with one dropped TCP session. HA logs confirm the active router completed a planned role switch.

**What to check:** Is it an HSRP/VRRP VIP? Does the new MAC match design? Was gratuitous ARP sent from the right router/VLAN at the exact failover time? What interruption duration is expected for failover?

**Bounded conclusion:** The MAC change is **plausibly** explained by normal HA failover. If TCP sessions drop longer than expected or some hosts fail to update their neighbor caches, analyze convergence and caching on those hosts; do not assume an ARP attack or two misconfigured gateways.

### Scenario C: Static Host Blocked by DAI

**Synthetic context:** A controller using a static IP moves to a new switch port; link is up and host IP/route settings are right, yet peers on the same VLAN cannot ARP for it. The switch logs DAI drops on the new port and shows no DHCP snooping binding for that static IP.

**Assessment:** Likely ARP blocked by **DAI/binding policy**, with no evidence of duplicate IP. Coordinate with the network team to configure the appropriate binding/policy per static-IP standards and verify afterward. Do not disable ARP protection across the entire VLAN as a “quick test”.

### Scenario D: MAC Flapping Without a Duplicate IP

**Synthetic context:** A switch reports one MAC alternating between two uplink ports, with no evidence of two hosts claiming the same IP. An inter-switch LAG configuration was recently modified.

**Assessment:** Prioritize checking topology, LAG/STP, MAC learning paths, and potential loops or switch misconfiguration. Add a “duplicate IP” hypothesis only if packet captures and IP configs show multiple hosts claiming one IP. This illustrates why **MAC move and duplicate IPv4 cannot be equated**.

## 11. Report Template and Handoff Rules

~~~text
Incident / failing operation: ...
Time and timezone: ...
Source host / source IP / interface / VLAN: ...
Destination IP or gateway next hop requiring ARP: ...
Verified route: ...
Neighbor entry at t1: IP -> MAC, state ...
Neighbor entry at t2: IP -> MAC, state ...
ARP capture: sender IP, sender MAC, target IP, op, timestamp, VLAN ...
DHCP lease / IPAM owner / static assignment: ...
Switch MAC table: VLAN, MAC, port/uplink, timestamp ...
Related logs: MAC move, DAI, DHCP, HA, recent changes ...
Working control check: ...
Assessment: duplicate IP / stale ARP / HA / proxy ARP / MAC move / unclear
Supporting evidence and exceptions: ...
Business impact and next verification step: ...
Assigned owner / next update: ...
~~~

Do not paste packet captures or logs containing unnecessary customer data, passwords, tokens, or user identifiers into tickets. Capture only on authorized interfaces/VLANs with bounded duration and packet counts. Separate **direct observations** (ARP replies, MAC tables, leases, host configs) from **inferences** (which device caused the conflict).

## 12. Self-Check Questions

**Q1.** From host `192.0.2.21/24`, accessing server `198.51.100.60` via default gateway `192.0.2.1`. Which address should you look for first in the workstation's ARP cache?

**Answer:** `192.0.2.1`, because Ethernet frames go to the gateway next hop. Under normal routing, the workstation will not ARP directly for an off-subnet server.

**Q2.** Linux reports neighbor `192.0.2.50` as `STALE`. Does that mean the mapping is wrong?

**Answer:** No. `STALE` usually just means the entry has not been recently re-verified. Observe refresh behavior, actual traffic, and ARP replies when reproducing the fault.

**Q3.** A capture shows the same IPv4 claimed by two different MACs. Is that enough to conclude two physical hosts share a duplicate IP?

**Answer:** Not yet. Rule out proxy ARP, VIP/HA, legitimate transitions, and verify the actual IP configuration on the involved devices.

**Q4.** A switch reports the same MAC learned alternately on port 10 and port 24. Does this prove an IP conflict?

**Answer:** No. That is a Layer 2 MAC move/flap; check LAG, STP, loops, VM migration, uplinks, and topology. Duplicate IP is a separate hypothesis requiring IP→MAC evidence.

**Q5.** Other hosts cannot ARP for a static-IP machine; switch logs show DAI denies because no DHCP binding exists. What should you do?

**Answer:** Verify the DAI/DHCP snooping design and the host's static IP status, coordinate updating the binding/ARP ACL per policy, and re-measure. Do not disable DAI globally or pin static MACs network-wide.

**Q6.** After an HA failover, many hosts see the gateway MAC change and receive gratuitous ARPs. Is this always ARP spoofing?

**Answer:** No. Cross-check VIP, virtual MAC, active/standby logs, and failover timestamps; gratuitous ARP plays a legitimate role in updating mappings. Investigate spoofing only if the source or behavior violates design.

**Closing practice task:** In an authorized test VLAN, choose source host A and a valid destination/gateway IP. Record the route, neighbor entry, a short ARP capture window, IP ownership from DHCP/IPAM, and the switch MAC port (or simulated data if switch access is unavailable). Formulate **two competing hypotheses**, pick one measurement to distinguish them, and write a conclusion stating **evidence, limitations, and the next verification step**. Declare “duplicate IPv4” only after confirming multiple devices are configured with the address and ruling out legitimate mechanisms such as proxy ARP and HA.
