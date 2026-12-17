# Checking Same-Subnet Connectivity Before Traversing a Router

## Learning Objectives

In the **Local Area Network** chapter of the **NETWORK_TROUBLESHOOTING** module, the first step when two hosts on the same LAN cannot communicate is to determine **whether they are actually on the same direct IP link (on-link)**. Many cases reported as “the router is down” actually stem from an incorrect subnet mask/prefix, mismatched VLANs, an isolated switch port, failed ARP/Neighbor Discovery, or a host firewall on the destination. Without checking the local network segment first, changing the default gateway, DNS, or core routing can easily introduce further misconfiguration without resolving the symptom.

This lesson trains a diagnostic workflow grounded in **observation, measurement, packets, and logs**, aligned with the module's goal: identify the symptom and scope, check from the physical link up through IP, routing, TCP, TLS, and HTTP, and reach an evidence-based conclusion instead of guessing at configuration changes.

After this lesson, you will be able to:

- Explain what **same subnet** and **same broadcast domain/VLAN** mean, and why those two concepts are not automatically synonymous.
- Determine from the IP/prefix and routing table on **each end** whether the OS will send packets directly to the peer or to a next hop.
- Use ARP on IPv4 and Neighbor Discovery (ND) on IPv6 to observe Layer 2 address resolution.
- Distinguish physical link issues, VLAN mismatches, ARP/ND failures, subnet mask errors, host firewalls, ICMP filtering, and TCP service issues.
- Choose low-impact tests and collect evidence before replacing cables, changing VLANs, flushing neighbor caches, or modifying gateways.
- Write an incident report that clearly documents what was measured, remaining hypotheses, and the next test.

## 1. What Does “Same Subnet” Mean?

For IPv4, a subnet is determined by the **IP address and subnet mask/prefix** configured on each host's interface. For example:

~~~text
Host A: 192.168.10.25/24
Host B: 192.168.10.80/24
Router: 192.168.10.1/24

192.168.10.0/24: range 192.168.10.0 to 192.168.10.255
Network: 192.168.10.0 ; broadcast: 192.168.10.255
~~~

Both Host A and Host B consider each other's address to fall within `192.168.10.0/24`. Provided **no special route, policy routing, proxy, or overlay alters the behavior**, the operating system selects an `on-link` path: A needs to learn B's MAC address and send the Ethernet frame directly to that MAC across the switch. **The default gateway does not normally forward A → B packets** in this situation.

~~~text
                Same VLAN 10, same IP subnet
+-------------------+                  +-------------------+
| Host A            |                  | Host B            |
| 192.168.10.25/24  |                  | 192.168.10.80/24  |
| MAC AA:...        |                  | MAC BB:...        |
+---------+---------+                  +---------+---------+
          |                                      |
          +----------- Switch VLAN 10 -----------+
                           |
                    +------+------+
                    |  Gateway    |
                    | .10.1/24    |
                    +-------------+

A → B: ARP resolves B's MAC; Ethernet frame goes to B
A → Internet/off-subnet: Ethernet frame goes to gateway's MAC
~~~

**Being in the same subnet by IP math does not guarantee being in the same Layer 2 domain.** If A and B are on two isolated VLANs yet assigned addresses from the same `192.168.10.0/24`, A still tries to ARP for B on its own VLAN; ordinary ARP broadcasts do not cross a router between two VLANs. As a result, connectivity can fail even though the addresses are “in the same /24”.

Conversely, being on the **same physical switch** does not mean being in the same VLAN; and being in the same VLAN does not guarantee that IP/prefix settings on both ends are correct or that port isolation/ACLs are absent. Therefore, always check **both sides**: the host's Layer 3 decision and Layer 2 reachability.

### 1.1. “Same Subnet” Must Be Verified from Both Sides

Consider an asymmetric configuration:

| Device | IP/prefix | How the device views the peer |
| --- | --- | --- |
| A | `192.168.10.25/24` | Sees `192.168.10.200` as on-link |
| B | `192.168.10.200/25` | Sees `192.168.10.25` as outside `192.168.10.128/25` |

A can ARP directly for B, but B will look for a return path via a gateway or another route. If the gateway does not support this layout, traffic may fail or take a detour. **You must inspect both the forward path and the return path**; never conclude that both sides share a subnet based only on one address and one mask.

Similarly, a host with **multiple NICs**, `/32` host routes, a VPN, a VRF, a network namespace, or policy routing may choose a different egress interface than the one the operator is inspecting. The statement “same prefix means direct delivery” is only valid after checking the **actual selected route**.

## 2. Local-First Diagnostic Sequence

Follow this sequence for a specific request from A to B:

~~~text
Record the original error and identify A, B, time, port/service
                       |
                       v
         Do A and B have an active physical link?
            | No → cables, NIC, switch,
            |       admin/oper state
            v Yes
       Are IP/prefix/interface correct on both ends?
            | Not yet → read configuration,
            |           do not blindly modify
            v Yes
       Are both A→B and B→A routes on-link?
            | No → check prefix,
            |       host route, gateway, VPN/VRF
            v Yes
       Does ARP/ND resolve the peer's MAC?
            | No → check VLAN, isolation,
            |       switch port, neighbor, endpoint
            v Yes
       Does ICMP/TCP to B succeed on the right interface?
            | Fails → host firewall, policy,
            |         service, packet capture
            v Succeeds
        Continue to DNS/TLS/HTTP/application if needed
~~~

This is an **evidence-collection order**, not a claim that every failure fits neatly into a single decision tree. ICMP may be blocked while TCP works; a neighbor table may hold a stale entry; proxy ARP may make A see the router's MAC instead of B's MAC; or an overlay may obscure the underlying Layer 2 behavior.

If the application actually uses a DNS hostname, record the hostname, but **verify same-subnet connectivity using the verified IP address** to separate LAN issues from name resolution issues. Return to DNS and the application layer only after the local layer is clear.

## 3. Step 1 — Confirm Both Endpoints and Link State

Before running `ping`, record:

- Client A, destination B, IP addresses, hostname (if used), interfaces, switch ports, VLANs, and environment.
- User-visible error, UTC timestamp, and impact scope: one host, one VLAN, an entire building, or multiple subnets.
- **Admin/oper** link state, speed, duplex, switch port, link flap count, and whether CRC/FCS error counters are increasing.
- Connection path: wired Ethernet, Wi-Fi, VM/bridge, container, VLAN tag, VPN, gateway, overlay, or intermediate devices.
- Active firewalls/ACLs and any recent changes to DNS, subnets, VLANs, routes, or policies.

On Linux, read link status without toggling the interface:

~~~bash
ip -br link
ip -s link show dev enp3s0
# If ethtool is available and the interface is Ethernet:
ethtool enp3s0
~~~

On Windows PowerShell:

~~~powershell
Get-NetAdapter | Select-Object Name, Status, LinkSpeed, InterfaceDescription
Get-NetIPConfiguration
~~~

**Seeing “link up” only proves that the PHY/adapter is up as reported by the platform.** It does not prove the VLAN is right, forwarding is permitted, the IP address is correct, or the application works. If the link is down, collect logs and state from both ends before replacing cables or restarting; if the link is up, proceed to inspect IP addresses and routes.

## 4. Step 2 — Read Addresses, Subnet Masks, and Actual Routes

### 4.1. Linux

~~~bash
# Replace enp3s0 with the confirmed interface.
ip -4 addr show dev enp3s0
ip -4 route
ip -4 route get 192.168.10.80

# When investigating IPv6:
ip -6 addr show dev enp3s0
ip -6 route
ip -6 route get 2001:db8:10::80
~~~

Illustrative output on A:

~~~text
192.168.10.80 dev enp3s0 src 192.168.10.25 uid 1000
    cache
~~~

**How to read it:** for this lookup, the selected route uses `dev enp3s0` with no `via` next hop, matching an on-link path. If the output shows `via 192.168.10.1`, packets are sent via that next hop according to the selected route, even if you assumed the destination was “on the same LAN”. In environments with policy routing, VRFs, or multiple source addresses, you must test with the application's actual source, interface, and namespace; a default `route get` command does not represent all traffic.

### 4.2. Windows PowerShell

~~~powershell
Get-NetIPAddress -AddressFamily IPv4 |
  Select-Object InterfaceAlias, IPAddress, PrefixLength

Get-NetRoute -AddressFamily IPv4 |
  Select-Object InterfaceAlias, DestinationPrefix, NextHop, RouteMetric

route print -4

# If IPv6 testing is needed, inspect similarly:
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
~~~

In an IPv4 routing table, an on-link route typically shows `NextHop=0.0.0.0` in PowerShell or `On-link` in `route print`. This describes **how the host routes**, not whether the switch actually delivers frames to B.

### 4.3. Cross-Check Addresses and Routes on B

Do not inspect A alone. Destination B must have the right IP address on an active interface and an appropriate return route to A. If B has two NICs in the same or overlapping subnets, replies may leave out a different interface or hit reverse-path filtering (on systems where it is enabled). If A and B use different prefixes, document that clearly before changing configuration.

Common configuration warning signs:

| Observation | Possibilities to examine | Next check |
| --- | --- | --- |
| A has `169.254.x.x/16` (IPv4 link-local), B uses `192.168.10.x/24` | DHCP failed to assign the expected IPv4 or client self-configured link-local | Check DHCP leases/logs, VLAN, and DHCP relay; do not assume gateway failure |
| Both hosts are `192.168.10.x` with different prefixes | Inconsistent on-link determination | Compare actual routes A→B and B→A |
| Route A→B includes `via gateway` | Specific route, different prefix, or policy routing | Inspect routes/VRF/VPN and the role of the next hop |
| Two hosts share the same IP | Duplicate IP address, unstable ARP/ND, intermittent connectivity | Correlate IP/MAC, DHCP leases, and duplicate-address logs |
| A and B share a prefix but are in different VLANs | ARP/ND broadcasts do not reach the peer by standard design | Inspect access/trunk port VLANs, bridges/SSIDs, and isolation |

**Do not** arbitrarily change a `/25` mask to `/24` or swap gateways just to “test connectivity”. Altering IP configuration can break network segmentation or create wrong routes; verify the design first and follow change control.

## 5. Step 3 — Understand the ARP Path on IPv4

Ethernet IPv4 uses **ARP (Address Resolution Protocol)** to resolve the MAC address of an on-link next hop. When A considers B on-link and lacks a usable neighbor entry, typical behavior is:

1. A sends an Ethernet broadcast **ARP Request**: “Who has `192.168.10.80`? Tell `192.168.10.25`.”
2. The switch forwards the broadcast within the appropriate VLAN/broadcast domain, unless restricted by policy.
3. B, if it receives the request and owns that IP on the matching interface, sends an **ARP Reply** containing B's MAC address.
4. A learns the IP → MAC mapping in its neighbor cache and then sends unicast frames to that learned MAC.
5. Switch forwarding is based on MAC/VLAN; forwarding between ports in the same VLAN normally does not require a router.

~~~text
A (.10.25)                     Switch VLAN 10                    B (.10.80)
    | ---- ARP who-has .10.80? ------ broadcast --------------------> |
    | <--- ARP reply .10.80 is-at BB:BB:... ------------------------ |
    | ---- Ethernet dst MAC BB:BB, IP dst .10.80 ------------------> |
    | <------------------- ICMP/TCP/UDP reply if permitted --------- |
~~~

### 5.1. Reading the Neighbor Cache Properly

Linux:

~~~bash
ip -4 neigh show
ip -4 neigh show to 192.168.10.80 dev enp3s0
~~~

Windows PowerShell:

~~~powershell
Get-NetNeighbor -AddressFamily IPv4 |
  Select-Object InterfaceAlias, IPAddress, LinkLayerAddress, State

Get-NetNeighbor -IPAddress "192.168.10.80"
arp -a
~~~

Linux states such as `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `INCOMPLETE`, or `FAILED` show how neighbor discovery is progressing; Windows displays states differently. **Having an ARP entry does not prove the peer is currently reachable.** A cache entry may be stale, static, or a proxy ARP MAC, and state can change between two reads.

If resolution repeatedly fails or stays `INCOMPLETE` during testing, reasonable hypotheses are that the ARP Request did not reach B, B did not reply, or the Reply did not return to A. Do not immediately blame a bad cable, because VLAN mismatches, security policies, a powered-off peer, a wrong IP, or a duplicate address produce similar symptoms.

### 5.2. Proxy ARP and Exceptions

If a gateway answers ARP on behalf of B (**proxy ARP**), A may learn the **gateway's MAC**, even though B's IP appears on-link. In some designs, L3 devices or overlay fabrics proactively answer ARP/ND on behalf of endpoints. Therefore, when you need to prove “A sends directly to B”, verify the neighbor MAC against the topology, proxy ARP / ARP suppression policies, and switch logs. Seeing an ARP Reply alone does not prove frames reach host B.

**Do not flush the entire ARP/neighbor cache at the start of an investigation.** Existing cache contents have diagnostic value. Capture a snapshot first; if you need to trigger a fresh query, use a bounded test and remember that cached entries may prevent an ARP Request from appearing in a capture.

## 6. Step 4 — IPv6 Uses Neighbor Discovery Instead of ARP

IPv6 does not use ARP. Hosts use **Neighbor Discovery (ND)** built on ICMPv6, using messages such as **Neighbor Solicitation (NS)** and **Neighbor Advertisement (NA)**. Determining whether an address is **on-link** depends on prefixes and route/RA information; you cannot simply compare leading hex groups of two addresses to assume direct reachability.

Example of two hosts in a test network:

~~~text
A: 2001:db8:10::25/64
B: 2001:db8:10::80/64
Link-local A: fe80::...%enp3s0 (meaningful only on this interface)
~~~

Linux commands:

~~~bash
ip -6 addr show dev enp3s0
ip -6 route get 2001:db8:10::80
ip -6 neigh show dev enp3s0
ping -6 -c 2 2001:db8:10::80
~~~

Windows commands:

~~~powershell
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-NetNeighbor -AddressFamily IPv6
ping -6 2001:db8:10::80
~~~

For `fe80::/10` (link-local) addresses, specify the **zone/interface** when required by the OS, such as `fe80::1234%enp3s0` on Linux. Do not use a link-local address to infer destination placement beyond a specific link.

**Important characteristic:** ICMPv6 carries essential messages for ND and Path MTU Discovery. Blocking all ICMPv6 can break IPv6 even when application TCP traffic is “allowed” in the firewall. Inspect filtering policies and scoped packet captures; do not disable security controls or turn off IPv6 just to make an error “disappear”.

## 7. Step 5 — Use ICMP and TCP Within Proper Scope

### 7.1. ICMP Echo: A Convenient Test, Not Ground Truth

From A, after recording the timestamp and route:

~~~bash
# Linux: send two echo requests with a bounded timeout.
ping -c 2 -W 1 192.168.10.80
~~~

~~~powershell
# Windows PowerShell / CMD: 2 packets, 1000 ms timeout per packet.
ping -n 2 -w 1000 192.168.10.80
~~~

**If Echo Reply arrives:** at the time of measurement, Echo and Reply traversed a working path; this still does not prove HTTP/TLS or any specific port works, nor does it rule out intermittent loss.

**If no Echo Reply arrives:** possible causes include a host firewall blocking Echo, an ACL, an asymmetric/wrong return route, failed ARP/ND, B being powered off, VLAN isolation, or packet loss. Do not conclude “the router is dead” or “the LAN is down” from a single failed ping. Check neighbor state, packet captures, and test the real service.

### 7.2. TCP: Test the Actual Service Port

If B exposes an authorized TCP service, test the **exact IP and port** failing for the user:

~~~powershell
Test-NetConnection -ComputerName "192.168.10.80" -Port 443 -InformationLevel Detailed
~~~

~~~bash
# Linux/macOS if netcat/nc is available; single connection attempt with timeout.
nc -vz -w 3 192.168.10.80 443
~~~

A successful TCP test proves the connection handshake reached the test endpoint; **it does not prove TLS validity or an HTTP 200 response**. A fast TCP refusal may mean the host/device sent an RST because nothing is listening on the port or policy actively rejects it; a timeout may indicate packet loss or filtering. Distinguish them with logs and packet captures at both ends when needed.

If traffic goes through an **HTTP proxy** or service mesh, a direct TCP test from host A may not follow the application's actual path. Document the application path, then verify at the appropriate layer.

### 7.3. Do Not Mistake a Gateway Ping for a Host-to-Host Test

The fact that both A and B can ping `192.168.10.1` **does not prove they can ping each other**. The gateway is a separate endpoint that may span multiple VLANs, use proxy ARP, or enforce different policies. On Wi-Fi with **client isolation** or a switch with **private VLAN/port isolation**, A and B can both reach the gateway while direct peer-to-peer traffic is intentionally blocked.

## 8. Step 6 — Check VLAN, Port, Bridge, and Switch Forwarding

If routes on both ends are on-link yet ARP/ND fails, focus on Layer 2 scope:

| Check point | Measurement/source | Why it matters |
| --- | --- | --- |
| VLAN of ports A and B | Switch running config, access/trunk VLAN, allowed VLAN, native VLAN | Broadcast and unicast frames do not cross VLANs arbitrarily |
| Uplink/trunk links | Trunk status, tagged/untagged, forwarding VLANs | Matching VLAN IDs on two switches still require the VLAN to be carried across the uplink |
| STP | Port forwarding/blocking state and topology change events | Physical link may be up while a port is not forwarding |
| MAC table/CAM | Which VLAN/port learned each MAC, entry age | Distinguishes which host frames the switch has seen and where |
| LACP/bond/teaming | Active/standby members, hashing, port state | A broken aggregation member can cause flow-dependent failures |
| Security/segmentation | Port security, DHCP snooping/IP source guard, Dynamic ARP Inspection, private VLAN, Wi-Fi client isolation | Can filter ARP/traffic even when cabling is intact |
| Virtualization | vSwitch/bridge, VM/container VLAN tags, network policies | Packets may be dropped before reaching the physical switch |

Examples of **read-only** commands using Cisco IOS-style syntax (options vary by model):

~~~text
show interfaces status
show interfaces gigabitEthernet1/0/12
show interfaces gigabitEthernet1/0/12 switchport
show vlan brief
show interfaces trunk
show mac address-table vlan 10
show spanning-tree vlan 10
show logging
~~~

**Limitation:** a MAC appearing in the switch table proves the switch previously learned that address on that VLAN/port until the entry ages out or is overwritten; it does not prove the application is responding, nor does it by itself prove an ARP Reply reached host A. If a MAC appears on an unexpected port, check patch records, VMs, Wi-Fi, MAC moves, or mispatched cables.

Policies such as Dynamic ARP Inspection can block ARP due to invalid DHCP snooping bindings. Do not disable those controls as a casual “test”; collect the drop reason logs and verify bindings.

## 9. Bounded Packet Analysis for ARP/ICMP/ND

When status commands cannot pinpoint the failure, a short capture on **A and, if possible, B** shows whether packets left the host and reached the peer. Capturing requires appropriate privileges, bounded duration/packet count, the right interface, and proper handling of sensitive data.

For example, on Linux after confirming `enp3s0` is A's interface:

~~~bash
# Capture at most 60 packets related to ARP, ICMPv4, or ICMPv6.
# May require sudo and waits until count is reached unless stopped;
# run supervised or use a 10-second timeout as shown.
sudo timeout 10 tcpdump -ni enp3s0 -c 60 'arp or icmp or icmp6'
~~~

Then, from another terminal, run **one** authorized ICMP or TCP test. Do not run an unbounded loop of requests just to “generate evidence”.

### 9.1. How to Read an ARP Capture Pattern

~~~text
10:00:00.000  A → broadcast  ARP who-has 192.168.10.80 tell 192.168.10.25
10:00:00.002  B → A          ARP 192.168.10.80 is-at 02:00:00:00:00:80
10:00:00.004  A → B          ICMP echo request
10:00:00.006  B → A          ICMP echo reply
~~~

When the capture shows all four matching steps, you have evidence **for that test** of neighbor discovery and ICMP exchange. Keep these caveats in mind:

- **A sees ARP Request, no Reply:** the request may not have reached B, B did not reply, the reply was filtered, B is down, or the capture missed the flow; capture on B and check VLAN/port settings.
- **B sees Request and sent Reply, A does not see it:** suspect the Layer 2 return path, filtering, wrong port/VLAN, or wrong capture point; not yet enough to blame a specific switch.
- **No ARP Request seen during the test:** a usable cache entry may already exist, routing may go through a gateway, a proxy/overlay may suppress ARP, or the capture is on the wrong interface. Do not conclude ARP is “broken”.
- **ARP Reply present, no ICMP reply:** check B's firewall, ICMP policy, return path, host stack, and network policies; do not immediately replace the cable.
- **ICMP Reply present, TCP/443 times out:** ICMP worked for the test, while the TCP port/service, ACL, or asymmetric TCP traffic needs separate analysis.
- **IPv6:** look for NS/NA and ICMPv6; verify solicited-node multicast, neighbor entries, routes, and ND policies for the specific technology in use.

If you need to save a `.pcap`, filter by host/port, limit size and duration, and avoid capturing an entire VLAN for a single host issue. Packet captures can contain sensitive IPs, MACs, and payloads; enforce access control, retention limits, and redaction before sharing.

### 9.2. Purpose of Dual-Ended Captures

Capture A answers “what did A send and what came back?”. Capture B answers “did B see that packet and how did it respond?”. With a capture on A alone, a missing ARP Reply cannot fully distinguish “request never reached B” from “reply never returned to A”. If A's capture shows the Request and B's does not, verify the capture interface on both sides and the switch/VLAN/virtualization path between them; do not immediately blame a single device.

## 10. Four Practice Scenarios

### Scenario A — Same /24 but Different VLANs

**Parameters:**

~~~text
Host A: 192.168.10.25/24, switch port VLAN 10
Host B: 192.168.10.80/24, switch port VLAN 20
Gateway A: 192.168.10.1 (VLAN 10)
~~~

**Illustrative observations:**

- Both A and B show link up.
- `ip route get 192.168.10.80` on A selects the direct interface, not the gateway.
- Capture on A shows repeated ARP Requests `who-has 192.168.10.80` with no ARP Reply.
- Switch configuration confirms A and B are on separate VLANs with no special bridging or ARP suppression.

**Interpretation:** IP configuration tells A to look for B directly on VLAN 10, while B is in VLAN 20. ARP broadcasts do not cross from VLAN 10 to VLAN 20 in a standard VLAN design.

**Bounded conclusion:** there is a mismatch between subnet assignment and VLAN segmentation; there is not yet enough basis to decide unilaterally whether to move B to VLAN 10 or assign a different subnet to VLAN 20. Cross-check the segmentation design, IP/VLAN owner, and security policy before changing anything. Do not merge two VLANs into one just because ping failed.

### Scenario B — Two Hosts Ping the Gateway but Cannot Ping Each Other

**Parameters:** A and B have `192.168.20.11/24` and `192.168.20.12/24` on the same wireless SSID. Both ping `192.168.20.1` successfully, but A→B fails.

**Competing hypotheses:**

1. Wi-Fi **client isolation** or an NAC/ACL policy is blocking peer-to-peer traffic.
2. Host firewall on B blocks the ICMP or TCP traffic A is testing.
3. A or B has a special route, another interface, or a VPN.
4. AP/controller and network policy issues affect forwarding between the two clients.

**Measurement order:** read IP/route configuration on both hosts; inspect neighbor/ND tables; observe requests/replies on both ends; check client isolation state and security logs on the controller/AP. If an authorized TCP/443 service on B succeeds, ICMP may simply be blocked; if even neighbor discovery is blocked, examine the Layer 2 path and policies. **A successful gateway ping does not rule out client isolation.**

### Scenario C — Wrong Subnet Mask Causes Asymmetric Paths

~~~text
A: 192.168.30.20/24, gateway 192.168.30.1
B: 192.168.30.200/25, gateway 192.168.30.129
~~~

A treats B as on-link because it falls within `192.168.30.0/24`; B treats A as outside `192.168.30.128/25` and selects a gateway or another route if available. Symptoms can be complete failure or a detoured path depending on topology.

**Observations to collect:** actual IP/prefix on both ends, `route get` A→B and B→A, A's neighbor entry for B and B's neighbor entry for its next hop, and packet captures if needed. **Appropriate conclusion:** forward and return directions make different routing choices; you cannot declare “the router is broken” or choose which mask to fix before checking the addressing plan.

### Scenario D — ARP Succeeds but HTTP Fails

A and B are on the same VLAN, both routes are on-link, and A has a valid neighbor entry for B's MAC; `ping` gets replies, yet `curl https://192.168.10.80/` fails.

**Key takeaway:** IP/ICMP worked in a single test; HTTPS failure may stem from a TCP port not listening, a firewall, a TLS certificate mismatch (hostname mismatch when connecting by IP), a reverse proxy, the HTTP service itself, or per-process host routing. Test TLS/HTTP using a hostname with proper DNS/Host/SNI configuration—never call HTTPS by IP and conclude “the LAN is broken” when the certificate is only valid for a domain name.

## 11. Sample Incident Report: From Observation to Evidence-Based Conclusion

~~~text
Incident ID: INC-LAN-EXAMPLE
Time (UTC): 2026-12-08 03:00:00
Request/symptom: A cannot connect TCP/443 to B; user reports "LAN broken"
Endpoint A: IP/prefix, interface, VLAN/SSID, switch port, route to B
Endpoint B: IP/prefix, interface, VLAN/SSID, switch port, return route to A
Link admin/oper state, errors/CRC/flaps on both ends:
Proxy/VPN/namespace/VRF/overlay if applicable:
Original error and tool error code:
Observation E1: A routes to B without via, src=...
Observation E2: A sends ARP Request for B, no Reply in bounded capture
Observation E3: B is in VLAN 20 while A is in VLAN 10 (show config)
Observation E4: Expected VLAN/IP design from approved documentation
Hypothesis: VLAN/subnet mismatch prevents normal neighbor discovery
Unknowns: whether proxy ARP, overlay, or ACL is intentionally configured
Next check: verify network design and ACLs, decide the intended config
Changes made: none (or document explicitly if any)
Post-change verification and rollback plan if needed:
Evidence collector and secured log/pcap references:
~~~

During handoff, separate **sourced observations** from **hypotheses**. Do not use a single successful ping to declare the entire LAN healthy, nor use a single failed ping to declare the router broken. Modify VLANs, subnets, or routers only after verifying the network design and impact scope.

## 12. Self-Assessment Exercises

### Exercise 1 — Does It Really Go Through the Default Gateway?

A: `192.168.50.10/24`; B: `192.168.50.99/24`; gateway: `192.168.50.1`. No special routes or policies exist. A sends TCP traffic to B: normally, whose MAC address does A put as the frame destination?

**Answer:** **B's MAC address**, resolved via ARP (or from a still-valid neighbor entry), not the gateway's MAC. B must be in a reachable Layer 2 domain or served by a proxy/overlay mechanism for the request to succeed.

### Exercise 2 — Same IP Prefix but ARP Fails

A and B are both in `192.168.60.0/24`; A captures its ARP Request with no Reply, yet both can ping the gateway. Is that enough to conclude B's cable is faulty?

**Answer:** No. B could be in a different VLAN, blocked by port/client isolation, filtered by a firewall or DAI, not configured with that IP, receiving proxy replies from the gateway, or the capture may be mis-scoped. Check B, switch VLANs, and policy logs before replacing the cable.

### Exercise 3 — Asymmetric Routes in Two Directions

A is `192.168.70.25/24`; B is `192.168.70.200/25`. A treats B as same-subnet, while B treats A as off-subnet. Why must you inspect routes on B?

**Answer:** Because replies may go to a different gateway, be dropped, or be filtered; success in the outbound direction does not guarantee the return path. A pair of IP addresses alone does not confirm symmetric routing.

### Exercise 4 — ARP Has a MAC, but Ping Times Out

A's neighbor cache has an entry for B in `STALE` state; two pings time out. Can you confirm B is online?

**Answer:** No. `STALE` indicates the MAC was previously known and needs re-verification when reused; it does not prove current reachability. Check routes, live traffic/logs during the test, and an authorized TCP service port; ICMP may be blocked.

### Exercise 5 — Choosing the Least Invasive Step

An application on A loses connectivity to B in the same /24. A colleague proposes: (A) change the default gateway, (B) flush all ARP caches, (C) inspect IP/prefix, routes, neighbor state on both sides, and switch VLANs, (D) restart the router.

**Answer:** Prioritize **C**. Preserve existing state before changing anything; by on-link design, A and B may not even need the router for direct communication. Options A, B, and D alter state and can mask the root cause.

### Exercise 6 — TCP Works but HTTPS Fails

`Test-NetConnection B -Port 443` reports `TcpTestSucceeded: True`, but the browser shows a TLS certificate name error when accessed by IP. What do you conclude?

**Answer:** TCP/443 connected in the test, while TLS hostname validation failed in the browser flow. Use the proper hostname/SNI and inspect the certificate/trust chain; do not blame Layer 2 LAN issues or open additional firewall rules.

## 13. End-of-Lesson Checklist

- [ ] Recorded **both endpoints A/B**, UTC timestamp, links/interfaces, VLANs, and impact scope.
- [ ] Checked **IP/prefix and selected routes for both A→B and B→A**, rather than inferring from one side's IP.
- [ ] Distinguished same IP subnet, same VLAN, and actual forwarding path; did not assume they are identical.
- [ ] Checked ARP/neighbor state for IPv4; checked ND and interface routes/zones for IPv6.
- [ ] When ARP/ND failed, evaluated VLANs/trunks, STP, port/client isolation, policies, proxy/suppression, and the remote host.
- [ ] Recognized that failed ping does not prove TCP/HTTP failure, and successful gateway ping does not prove peer-to-peer reachability.
- [ ] When capturing packets, bounded the interface, packet count, and duration, and protected sensitive data.
- [ ] Preserved original errors, commands, codes, routes, neighbor entries, counters, logs, and traceable request IDs.
- [ ] Did not flush caches, edit masks/default gateways, change VLANs, or restart devices before collecting evidence and a verification plan.
- [ ] Separated **observed facts**, **working hypotheses**, and **next actions** in the conclusion.

**Core takeaway:** before investigating routers or the Internet, prove whether the two devices are genuinely on the same direct network according to **both sides' routing configuration** and whether Layer 2 neighbor discovery succeeds. This step rapidly isolates LAN faults, prevents unnecessary configuration changes, and hands off cleanly to IP routing, TCP, TLS, or HTTP when evidence confirms the local layer is working.
