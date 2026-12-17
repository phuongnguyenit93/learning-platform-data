# Detecting Unassigned Addresses, Wrong Subnets, and Duplicate Addresses

A computer showing a "network connected" icon does not mean it has received a valid IP address or is taking the right path to the service. A user may fail to open an application because the machine **has not received an address from DHCP**, **its address/subnet mask does not match the VLAN and gateway**, or **two devices are using the same IP**. These issues are easily mistaken for Internet outages, broken DNS, or firewall blocks because all of them can manifest as timeouts.

This lesson belongs to the **IP Configuration** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to build an inspection sequence from identifying symptoms and blast radius, collecting IPv4 configuration, reading routes, observing DHCP and ARP, to cross-referencing logs/captures to isolate the cause. Once IP is confirmed correct, the learner proceeds to check DNS, routing, TCP, TLS, and HTTP if application operations still fail. Do not make bulk configuration changes based purely on guesswork.

## 1. Distinguishing the Three Error Groups

| Error Group | Common Symptoms | Primary Diagnostic Question | Evidence to Look For |
| --- | --- | --- | --- |
| **Unassigned address** | Interface lacks expected IPv4; DHCP client is requesting a lease or self-assigns 169.254.x.x | Did the machine receive IP configuration from the correct allocation mechanism? | Interface state, lease, DHCP logs, Discover–Offer–Request–ACK sequence |
| **Wrong subnet** | IP looks valid but cannot reach gateway/service; ARP sent for destinations that should go through router; asymmetric return path | Do IP, subnet mask/prefix, and gateway match the actual subnet/VLAN? | IP/prefix, routes, ARP/neighbor table, DHCP options, VLAN diagram and address plan |
| **Duplicate address** | Intermittent connectivity; IP conflict alerts; ARP for the same IP returns different MACs | Are two devices simultaneously claiming/using the same IP on the same L2 domain? | ARP replies/announcements, conflict logs, DHCP bindings, switch MAC table, port locations |

The three groups can interact: DHCP pool exhaustion leaves machines without addresses; a static IP placed inside a DHCP pool can cause conflicts; handing out the wrong mask via DHCP gives many machines subnet errors at once. **Observing "ping gateway failed" is not enough to pick one group**: the gateway might drop ICMP, or the fault might still be at Layer 2, the switch port, VLAN, or ACL.

Distinguish two additional meanings of "unassigned":

1. **No IP assigned to the interface:** the client has not obtained a DHCP lease or static configuration is incomplete.
2. **Has an IP, but not validly allocated:** someone manually set an IP outside the range allocated for the VLAN, even though the OS displays that address. Cross-check inventory/IPAM, DHCP scope, and the address plan rather than only checking whether the IP is "syntactically valid."

In IPv4, `169.254.0.0/16` is the **link-local** range often auto-configured by the OS when no DHCP address is received; it is only suitable for local-link communication under appropriate conditions and is not normally forwarded by routers. Seeing `169.254.x.x` **suggests** DHCP failure on a network that relies on DHCP, though it is not always an error if the system intentionally uses IPv4 link-local. In IPv6, **`fe80::/10` is normal link-local** and must not be treated as evidence that a machine lacks IPv6 configuration; SLAAC/DHCPv6 have their own address assignment processes.

## 2. Scoping Before Taking Action

Ask and record:

- **Source and destination:** which device, which interface (Ethernet/Wi-Fi/VPN), which VLAN/SSID, which destination IP or hostname is accessed, and what is the expected gateway?
- **Scope:** one machine, one switchport, one VLAN, one floor, or an entire branch; do other machines on the same VLAN work?
- **Timing:** when did it start, continuous or intermittent; were there recent changes to DHCP scope, VLAN, trunk, port security, VM templates, or static addresses?
- **Actual outcome:** what IP, prefix, route, and DHCP server exist; did it fail at IP acquisition or at calling the service?
- **Control check:** same machine swapping cable/port per procedure, or another machine in the same VLAN; keep remaining variables constant where possible.

Example of a good description:

> "Since 09:10 (UTC+7), 7/10 newly plugged-in machines on switch SW3 VLAN 120 have not received IPv4 from DHCP. Three older machines with unexpired leases can still ping gateway 10.24.8.65. One new machine shows 169.254.38.21/16; client logs show repeated DHCP Discover with no Offer seen. Fault not yet isolated among DHCP scope, relay, ACL, or L2 path."

In that statement, the **symptoms** are backed by evidence. "DHCP server is dead" remains only a hypothesis.

## 3. Client-Side Inspection: What IP, Mask, and Routes Exist?

### Windows PowerShell

~~~powershell
Get-Date -Format o
Get-NetAdapter
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
ipconfig /all
route print -4
arp -a
~~~

Pay attention to Adapter Status, IPv4 Address, Subnet Mask/PrefixLength, Default Gateway, DHCP Enabled, DHCP Server, Lease Obtained/Expires, and DNS Servers. Windows can have multiple interfaces, secondary IPs, VPN interfaces, and routes with different metrics: **you must identify the interface actual traffic selects**, not just inspect the first adapter.

### Linux

~~~bash
date -Is
ip -br link
ip -4 addr show
ip -4 route show
ip route get 10.24.8.65
ip neigh show
~~~

On systems using NetworkManager, you can view manager-controlled settings:

~~~bash
nmcli -f GENERAL,IP4 device show
~~~

Not every distribution uses NetworkManager or the same DHCP client; systems may use systemd-networkd, dhclient, dhcpcd, or platform-specific tools. Read logs from the service actually running. When you see an IP address, confirm the **prefix**, VLAN, and physical/virtual interface it is attached to.

### Initial Decision Table

| Client Data | Initial Interpretation | Next Check |
| --- | --- | --- |
| No expected IPv4; DHCP enabled | Allocation incomplete | DHCP client logs, DHCP server/relay, VLAN, ACL |
| Has `169.254.x.x` on a network requiring private DHCP | May be using IPv4 link-local after failing to obtain lease | Capture DHCP, check lease and L2 connectivity |
| Has internal IP, unexpected prefix/gateway | DHCP options or static config may be wrong | Compare with subnet plan, scope/lease, routes |
| Correct IP and reachable gateway, hostname fails | Likely DNS, not IP allocation | DNS server/records; compare access by IP vs hostname |
| Correct IP, TCP connect fails | IP is only the first step; fault may be route, ACL, listener | Bidirectional routes, TCP SYN/RST, device and service logs |

**Do not treat ping as the only test.** Blocked ICMP does not prove an interface or TCP is broken. You can use `Test-NetConnection` on Windows or `curl`/`ss` on Linux to test a specific application port after verifying routes.

## 4. Detecting Unassigned Addresses: Tracing DHCP

DHCPv4 uses messages for clients to request IP configuration. A common allocation flow:

~~~mermaid
sequenceDiagram
    participant C as New client
    participant R as DHCP relay (if different subnet)
    participant S as DHCP server
    C->>R: DHCPDISCOVER
    R->>S: Forward Discover
    S-->>R: DHCPOFFER (IP, mask, lease, options)
    R-->>C: Forward Offer
    C->>R: DHCPREQUEST
    R->>S: Forward Request
    S-->>R: DHCPACK or DHCPNAK
    R-->>C: Forward response
~~~

The diagram illustrates the relay case. If the client and server share the same broadcast domain, packets can travel directly without a relay. DHCPv4 typically uses **UDP port 68 on the client** and **UDP port 67 on the server**; initially the client may send from `0.0.0.0` to `255.255.255.255`. The DHCP server may also validate addresses, decline, or omit allocation for various reasons.

### Reading Captures and Logs Instead of Guessing

On Linux on an authorized interface (replace `eth0` with the actual interface name):

~~~bash
sudo tcpdump -i eth0 -nn -e -vv \
  'udp port 67 or udp port 68'
~~~

In Wireshark, the DHCPv4 display filter can be **`bootp`** (historical protocol name) or **`dhcp`** depending on version. Correlate **DHCP transaction ID**, MAC/client identifier, timestamp, DHCP server identifier, offered address, subnet mask option, router, and DNS. A capture at the client only proves what the client observes; to determine where packets are dropped, compare captures at the SVI/relay, switch, and DHCP server.

| Observed Data | Hypotheses to Distinguish | Next Test |
| --- | --- | --- |
| Client sends repeated Discover, no Offer seen | Wrong VLAN; server not receiving; relay not forwarding; ACL/DHCP snooping blocking; scope exhausted | Check port/VLAN, relay, server logs, pool utilization, flow logs |
| Server receives Discover and sends Offer, client sees nothing | Return path error, VLAN/ACL, relay, or intermediate device policy | Capture both sides with matching transaction ID, counters, and policy |
| Client sees Offer, no ACK | Request not reaching server, server NAK/rejection, reply packet lost | Read full sequence, server logs, and lease/bindings |
| ACK received, wrong IP/mask/gateway | Misconfigured options; wrong scope selected; rogue server; client retaining another config | Check server identifier, options, interface, and DHCP binding |
| Old machines work, new machines get no IP | Old leases remain usable; DHCP scope/relay may fail for new requests | Check unexpired leases and test a new client in the same VLAN |

In particular, **DHCP scope exhausted** is only confirmed by checking the pool/leases on the server or related logs, not inferred from a single client lacking an IP. DHCP snooping, relay address (`giaddr`), Option 82, DHCP reservations, and group allocation policies can cause different clients to receive different results.

### Actions Requiring Caution

Renewing a lease, disabling/enabling an interface, clearing ARP, or flushing caches all **alter the current state** and can destroy evidence. When investigating a multi-machine outage, first save `ipconfig`/routes, logs, a short capture, and timestamps. Only run renew operations after taking baseline measurements and assessing impact on active hosts. Renewing will not fix the root cause if the DHCP server or relay remains broken.

## 5. Wrong Subnet: Check IPs Mathematically, Not by Intuition

The subnet mask/prefix determines which addresses a client treats as **on-link** and which must go through a router. Two IPs that look similar are not necessarily in the same subnet; an IP "in the right range" with the wrong mask can make the client send ARP instead of sending traffic to the gateway.

### Example /26 Subnet Calculation

Suppose the client address is **`10.24.8.70/26`** and the expected gateway is **`10.24.8.65`**:

~~~text
IP:                  10.24.8.70
Prefix:              /26 = 255.255.255.192
Block size:          256 - 192 = 64 addresses / subnet
Last octet blocks:   0-63 | 64-127 | 128-191 | 192-255
Network address:     10.24.8.64
IPv4 broadcast:      10.24.8.127
Usable hosts:        10.24.8.65 - 10.24.8.126
Gateway:             10.24.8.65 (same subnet, valid per example)
~~~

In a standard `/26` subnet, the first address of the block is the network address and the last is the directed broadcast; neither is assigned to ordinary hosts. **Do not mechanically apply the "subtract two addresses" rule to every prefix**: `/31` has dedicated rules for point-to-point links; `/32` represents a single address.

### Wrong Mask Causes Wrong On-Link Decisions

Two segments separated by a router:

- VLAN A intended as **`10.24.8.64/26`**, gateway **`10.24.8.65`**, client **`10.24.8.70/26`**.
- VLAN B intended as **`10.24.8.128/26`**, with server **`10.24.8.150/26`**.

Client A with the right `/26` mask sees `10.24.8.150` as **off-subnet**, so it sends packets via gateway `10.24.8.65`. If Client A is misconfigured with **`/24`**, it considers `10.24.8.150` **on the same link** and typically sends ARP for the MAC of `10.24.8.150` inside VLAN A. Since Device B is actually on another VLAN, that ARP never reaches B; connectivity can fail even when all L3 routes are correct.

~~~text
Correct: Client A 10.24.8.70/26 -> gateway 10.24.8.65 -> L3 -> B 10.24.8.150
Wrong:   Client A 10.24.8.70/24 -> direct ARP for 10.24.8.150 on VLAN A
                                            (B is not in VLAN A)
~~~

Verification point: compare the **route chosen by the OS** and the ARP/neighbor table before fixing. Linux:

~~~bash
ip route get 10.24.8.150
ip neigh show
~~~

Windows:

~~~powershell
Find-NetRoute -RemoteIPAddress 10.24.8.150
Get-NetNeighbor -AddressFamily IPv4
~~~

If there is a more specific route or policy routing, the result can differ from the simple example. Therefore check the **actual routing table** instead of claiming every `/24` machine must ARP in one specific way.

### Wrong Default Gateway and Wrong VLAN

If client **`10.24.8.70/26`** has gateway **`10.24.8.1`**, the gateway address lies outside subnet **`10.24.8.64/26`**. Many operating systems will reject routes through a non-on-link next hop or require special routes/flags; do not assume all operating systems behave identically. Read the routing table to see whether the gateway was actually installed.

If IP, mask, and gateway match the documentation yet the switchport is assigned to the wrong VLAN, the client may still fail to ARP the right gateway. Check access VLAN/trunk, SVI, ARP table, DHCP relay, and port descriptions per device administration procedures. A correct subnet mask does not prove the Layer 2 path is right.

### Subnet Suitability Checklist

| Component | Mandatory Questions |
| --- | --- |
| IP address | Is it within the range assigned to the VLAN/host? Is it the network/broadcast address of this prefix? |
| Prefix/subnet mask | Does it match the address plan and approved DHCP Option 1 or static configuration? |
| Gateway | Is it reachable via a valid on-link path? Is the gateway using the right SVI/VLAN? |
| Connected route | Is there a direct route to the expected subnet on the right interface? |
| Default route | Are the next hop and metric appropriate? Does a VPN/other interface take precedence? |
| ARP/neighbor | Is the client looking up the gateway's MAC or mistakenly ARPing for a destination on another VLAN? |
| DHCP assignment | Is the server/relay returning the wrong mask/router option or the wrong scope? |

## 6. Detecting Duplicate IPs: Observing ARP and Allocation Sources

Two devices using the same IPv4 address on the **same L2 domain** can reply to ARP for that same address, causing other hosts to overwrite their IP → MAC mapping, send traffic to the wrong device, and suffer erratic connectivity. This contention can trigger duplicate address warnings, disconnects, TCP resets, or intermittent outages; exact behavior depends on the OS and when ARP caches update.

Example: machines A (MAC **`02:00:00:00:00:0a`**) and B (MAC **`02:00:00:00:00:0b`**) are both configured with **`10.24.8.70/26`** on VLAN A.

~~~text
09:12:10   ARP reply: 10.24.8.70 is-at 02:00:00:00:00:0a
09:12:12   ARP reply: 10.24.8.70 is-at 02:00:00:00:00:0b
09:12:14   Client C changes ARP cache for 10.24.8.70
09:12:15   Connectivity to 10.24.8.70 becomes intermittent
~~~

This is **strong suspicion of a duplicate IP** if both MACs are actively claiming the same address at the same time. However, legitimate cases must be ruled out: **VRRP/HSRP**, virtual IPs for HA/failover, proxy ARP, live migration, or intentional hardware replacement. Multiple MACs appearing sequentially for an IP after failover is **not necessarily** a conflict.

### How to Gather Evidence

1. **From an affected host:** record ARP entries over time with `arp -a` (Windows) or `ip neigh show` (Linux). Do not flush the cache before recording evidence.
2. **From an authorized SPAN/mirror point:** capture ARP requests/replies/announcements at the time of conflict.
3. **From the switch:** look up the MAC table by MAC address, VLAN, and switchport; check MAC move logs if available. The MAC table primarily maps **MAC → port** and does not itself confirm IP addresses.
4. **From DHCP/IPAM:** inspect leases/bindings, reservations, and allocation ranges; check whether a static IP sits inside a dynamic pool or a rogue DHCP server is issuing duplicates.
5. **From both suspected devices:** verify actual configuration and simultaneous usage. Do not shut down any interface before confirming its production role.

A short capture on Linux:

~~~bash
sudo tcpdump -i eth0 -nn -e -vv -c 200 arp
~~~

In Wireshark you can use:

~~~text
arp
arp.src.proto_ipv4 == 10.24.8.70
~~~

If you need to probe an **address planned for assignment but not yet configured**, on some Linux systems with the `arping` utility (syntax varies by distribution), a Duplicate Address Detection check can be:

~~~bash
sudo arping -D -I eth0 -c 3 10.24.8.90
~~~

**Use only when authorized, on the exact interface/VLAN and candidate IP.** An ARP reply can indicate the address is in use by another host, but **no reply does not prove the IP is completely free**: the target host might be offline, ARP might be filtered, proxy ARP might exist, or network conditions might interfere. For official allocation, check IPAM, DHCP bindings, and address management policy. Do not use address probing tools for arbitrary scanning on production networks.

### Distinguishing Duplicate IP from MAC Flapping

**IP conflict:** two entities simultaneously use the **same IP**, typically with two MACs replying to ARP for that IP.

**MAC flapping:** a switch repeatedly learns the **same MAC** on multiple ports; causes can include an L2 loop, VM migration, NIC teaming, or LAG issues. The two events can co-occur, but **are not interchangeable**. A cloned VM keeping both a duplicate IP and duplicate MAC is even harder to spot via the "two MACs for one IP" heuristic; cross-check ports, hypervisor logs, and inventory.

### Common Root Causes

- Assigning a static IP inside a DHCP pool without a reservation/exclusion.
- Two cloned VMs retaining identical static addresses or network identity configurations.
- Two uncoordinated DHCP servers/scopes or a rogue DHCP server issuing overlapping addresses.
- Managing IP allocations with manual spreadsheets out of sync with IPAM/DHCP.
- Inconsistent HA/virtual IP configuration causing two nodes to hold the address outside the design.

These are **common hypotheses**, not root causes that can be confirmed from a single ARP line. Check configuration logs, change timestamps, and evidence from both devices.

## 7. Layered Diagnostic Workflow: IP Is Only One Link in the Chain

~~~mermaid
flowchart TD
    A["Identify source, VLAN, timestamp, and fault scope"] --> B{"Does interface have right IP/prefix?"}
    B -->|No| C["Check DHCP/static, lease, relay, VLAN, logs"]
    B -->|Yes| D{"Are routes to gateway and target valid?"}
    D -->|No| E["Calculate subnet, compare mask/gateway, routing table"]
    D -->|Yes| F{"Is ARP/neighbor mapping stable?"}
    F -->|No| G["Check conflict, MAC/port, ARP capture"]
    F -->|Yes| H["Check DNS, TCP, TLS, HTTP, and server side"]
    C --> I["Only fix with evidence; re-measure"]
    E --> I
    G --> I
    H --> I
~~~

The diagram is a **suggested investigation order**, not an assertion that layers are completely isolated. One misconfigured VLAN port can break DHCP, ARP, and DNS simultaneously. A machine with a valid IP can still have TCP blocked by a firewall.

In practice, categorize records into three columns:

| Observed Symptom | Measured Direct Mechanism | Candidate Root Causes to Verify |
| --- | --- | --- |
| New machine has no internal IP | Client sends DHCP Discover but receives no Offer | Relay unconfigured; ACL blocking; pool exhausted; DHCP server not processing |
| Machine `10.24.8.70` cannot reach `10.24.8.150` | Client has wrong `/24` so it ARPs for IP in another VLAN | DHCP scope sends wrong mask or static machine image misconfigured |
| Connectivity to `10.24.8.70` is intermittent | Two MACs simultaneously reply to ARP for the same IP on VLAN A | Static IP overlaps DHCP pool; VM clone; rogue DHCP |

**Direct mechanisms require evidence:** "No Offer seen at client" is an observation, not sufficient to conclude **it was blocked by an ACL**. Compare whether the server sent it, whether the relay forwarded it, and how the return path behaves. Similarly, "two MACs replying for the same IP" must distinguish legitimate virtual IPs from actual conflicts.

## 8. Three Practice Scenarios with Control Data

### Scenario A — New Machine Gets 169.254 After VLAN Change

**Hypothetical context:** the accounting department moved to VLAN 120. Machines with old leases still work temporarily; new machines receive `169.254.45.12`; machines on VLAN 110 still get DHCP normally.

**Illustrative results:**

~~~text
09:10  Switch access Gi1/0/20: VLAN 120, link up.
09:11  New client: DHCP Discover x4, no Offer seen.
09:12  DHCP server: no Discover seen from VLAN 120.
09:13  SVI VLAN 120: no DHCP relay/helper configured to server.
09:14  VLAN 110: relay configured and issuing leases normally.
~~~

**Symptom:** new machines in VLAN 120 do not receive the expected IP.

**Direct mechanism (once verified on both ends):** Discover from the client is not relayed from VLAN 120 to the DHCP server, so the client receives no Offer.

**Candidate root cause:** the new VLAN deployment step omitted relay configuration and end-to-end DHCP testing. Compare the change record against intended configuration before confirming. Controlled remediation is to add the correct relay, verify firewall/routing to the DHCP server, and then test lease acquisition on a test client. If the server actually did receive Discover, the "missing relay" conclusion must be revisited.

### Scenario B — Wrong Mask Causes ARP for Wrong Target

**Hypothetical context:** machine A in VLAN A has `10.24.8.70/`**`24`**, whereas the network plan requires `/26`; gateway `10.24.8.65`. API `10.24.8.150` is in VLAN B, subnet `10.24.8.128/26`.

~~~text
Client A: ip route get 10.24.8.150
=> 10.24.8.150 dev eth0 src 10.24.8.70

Packet capture client A:
=> Who has 10.24.8.150? Tell 10.24.8.70
=> No ARP reply because server is in VLAN B.
~~~

**Symptom:** Client A cannot reach the API, while another client with `/26` accesses it normally. **Direct mechanism:** wrong on-link route due to `/24` mask causes A to ARP for an off-link target. **Root cause to trace:** wrong DHCP subnet mask option or mistyped client static configuration template. Inspect the configuration source before fixing; verify the route switches to the gateway, ARP learns the gateway MAC, and TCP to the API establishes.

**Important counter-evidence:** if a more specific route to the API via the gateway exists, machine A could still transmit properly despite the wide `/24` connected route. Therefore read the actual routing table rather than deducing behavior absolutely from the mask alone.

### Scenario C — Static Address Overlaps DHCP Lease

**Hypothetical context:** a printer has static IP `10.24.8.90` in VLAN A; the DHCP pool also includes `10.24.8.90` and leases it to a new laptop.

~~~text
10:05  DHCP lease: laptop MAC 02:00:00:00:00:2a -> 10.24.8.90
10:06  Printer MAC 02:00:00:00:00:9b retains static IP 10.24.8.90
10:06  Capture: both MACs appear in ARP replies for 10.24.8.90
10:07  Machines sending print jobs intermittently succeed and fail
~~~

**Symptom:** intermittent printing. **Direct mechanism:** two hosts using the same address destabilize ARP mappings. **Root cause:** the static address was not excluded from the DHCP pool or given a matching reservation, once verified against the server scope and IP management history.

**Controlled remediation:** agree on valid IPs for each device, update IPAM, and configure DHCP exclusion/reservation per policy; then change the address/renew the lease only on the affected machine during an approved window, verifying ARP and the printing workflow. Do not simply clear the ARP cache or reboot the printer because the IP conflict will recur.

## 9. Safe Operation Rules and Post-Fix Verification

| Action | Why Caution Is Needed | Reasonable Verification Test |
| --- | --- | --- |
| Renew/release DHCP lease | Can temporarily disconnect an active machine and erase prior state evidence | Save config/lease first; check Discover–ACK and new IP/prefix |
| Change static IP | Can disrupt sessions, create a new conflict, or break ACL/DNS | Check IPAM, range, hostname/DNS, routes, and applications |
| Change mask/gateway | Can cut off remote management access | Confirm console/out-of-band/rollback; test routes to gateway and targets |
| Modify DHCP scope/relay | Affects many clients and active leases | Check options, server logs, new client in right VLAN; monitor post-change |
| Clear ARP/neighbor table | Destroys data needed to identify IP conflict | Record IP–MAC pairs and timestamps first; verify stability after fixing conflict source |

To confirm an incident is resolved, test from the **same source and destination that were affected**:

1. The machine has IP, prefix, gateway, and DNS matching the **address plan** and a valid lease if using DHCP.
2. Routes to the gateway/destination are selected properly; ARP/neighbor entries show no abnormal instability.
3. No conflicts remain in DHCP/IPAM, ARP captures, and logs of relevant hosts over a reasonable monitoring window.
4. Actual user workflows recover: DNS resolves, TCP connects, TLS handshakes, HTTP responds, or internal applications work as required.
5. Record preventive measures: DHCP exclusions/reservations, VM template controls, unified IPAM, testing relay and subnet options when creating VLANs, and conflict alerting.

A successful `ping` proves only part of the path at one point in time; one successful DHCP lease does not prove the entire pool or relay is free of defects.

## 10. Investigation Sheet Template and Practice Questions

### Minimum Record Template

~~~text
Incident ID, timestamp, and timezone:
Source, interface, switchport/VLAN, location:
Impact scope and failing operation:
IPv4 address / prefix / gateway / DHCP server / DNS:
Subnet/VLAN plan and validly allocated address:
Route to gateway/destination and ARP/neighbor:
DHCP transaction ID, Discover/Offer/Request/ACK/NAK:
DHCP server/relay/snooping logs, pool/binding:
MAC/IP conflict evidence, switchport, and timestamp:
Competing hypotheses, tests to refute them:
Evidenced direct cause:
Root cause/contributing conditions (if verified):
Workaround, formal change, and rollback:
Post-fix verification, user application, monitoring period:
Preventive actions, owner:
~~~

### Exercise 1 — Calculate and Compare Subnet

Client IP **`10.24.8.70/26`**, gateway **`10.24.8.65`**, server **`10.24.8.150/26`** on a different VLAN. Should the client ARP directly for the server?

**Hint:** no, because `10.24.8.70/26` belongs to network `10.24.8.64–127`, while `10.24.8.150` is in `10.24.8.128/26`. The normal route is to send via gateway `10.24.8.65`. Check the routing table since more specific routes and policy can alter the decision.

### Exercise 2 — Missing Offer Does Not Necessarily Mean Server Failure

A VLAN 200 client sends Discover three times, sees no Offer. VLAN 100 clients still receive new leases. Can you conclude the DHCP server is "dead"?

**Hint:** not yet. Check whether server logs show Discover arriving from VLAN 200, the DHCP relay on SVI VLAN 200, ACLs, DHCP snooping, return path, scope, and pool. A client capture alone cannot tell where the packet was blocked.

### Exercise 3 — Does a MAC Change Guarantee a Duplicate IP?

A virtual IP `10.24.8.99` is shared by two HA nodes to serve a service; the MAC changes once during a failover with valid logs. Users experience no errors. Should you label it "duplicate IP"?

**Hint:** not from this information alone. Verify the HA design, active/standby state, timestamp of the IP–MAC change, and whether both nodes simultaneously reply to ARP for that IP. Valid failover can change the mapping.

### Exercise 4 — Has IP, Cannot Access by Name

A machine has the right IP/mask/gateway; calling the API by IP succeeds, calling by hostname fails because DNS returns NXDOMAIN. What is the primary fault group?

**Hint:** evidence points primarily to DNS name resolution failure; do not intuitively change the mask or DHCP pool. Check the DNS resolver/zone, records, suffixes, and authoritative answers under relevant conditions. If the HTTPS app uses a domain name, also note TLS SNI/hostname when comparing by IP.

### Exercise 5 — Finding the Root Cause of a Duplicate IP

A laptop receives `10.24.8.90` from DHCP and conflicts with a printer's static IP. Classify the three levels and propose preventive actions.

**Hint:** symptom: intermittent connectivity to printer; direct cause: same IP used simultaneously by two hosts causing unstable ARP mapping; root cause: printer's static IP was not recorded/excluded from the dynamic pool, if confirmed by inventory and scope. Prevent via synchronized IPAM, DHCP reservations/exclusions, testing, and address-allocation controls.

## Takeaways

An IP address that looks "well-formed" is not enough for the network to work. Check whether the **address was actually assigned**, whether the **prefix and gateway match the network domain**, and whether the **IP is currently claimed by multiple devices simultaneously**. DHCP logs and packet captures explain allocation; routing tables and ARP show how the host sends traffic; DHCP/IPAM and switch MAC tables trace the source of conflicts. Only after linking symptoms to direct mechanisms with evidence and verifying root-cause hypotheses should configuration be changed. Testing the application after the fix—not just a ping result—closes the diagnosis.
