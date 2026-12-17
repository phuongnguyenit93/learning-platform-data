# Reading the ARP Table and Identifying Unresolvable Neighbor States

## Lesson Objectives

In the **Local Area Network** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson explains how to use the ARP/neighbor table as evidence when troubleshooting IPv4 connectivity issues on a LAN. After studying this lesson, you will be able to:

- Explain **why a device must resolve an IPv4 address to a MAC address** before sending an Ethernet frame to a next-hop node on the same link.
- Distinguish the **ARP cache**, **neighbor table**, **IP routing table**, and **switch MAC/FDB table**; determine whether the address that needs resolution is a **direct destination or the default gateway**.
- Read Linux neighbor states such as `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `INCOMPLETE`, `FAILED`, and `PERMANENT`; identify which states are normal and which require further corroboration.
- Use `ip neigh`, `arp`, `Get-NetNeighbor`, `tcpdump`, `arping`, and route/interface checks to distinguish addressing mistakes, Layer 2 connectivity problems, VLAN issues, security policies, and destination host issues.
- Write conclusions grounded in **measurement point, observed ARP packets, neighbor state, and corroborating evidence**, avoiding guesswork and sweeping configuration changes.

In network troubleshooting, the neighbor table is one piece of the **IP → routing → ARP/link layer → TCP/TLS/HTTP** path. Lacking a valid ARP entry can explain why later steps fail, yet a valid ARP entry **does not prove** that higher-layer applications are working.

## 1. What Problem Does ARP Solve?

On an IPv4 Ethernet network, the sender usually knows the **next hop's IP address** from its routing table. However, to transmit an Ethernet frame on the local link, it also needs the **corresponding MAC address**. **Address Resolution Protocol (ARP)** queries the MAC address for an IPv4 address on the same link-layer domain.

Example: Host A has IPv4 `192.0.2.10/24`, gateway `192.0.2.1`, MAC `02:00:00:00:00:10`. Host A needs to communicate with `192.0.2.20` in the same subnet:

```text
Host A: 192.0.2.10/24                         Host B: 192.0.2.20/24
MAC 02:00:00:00:00:10                         MAC 02:00:00:00:00:20
           |                                              |
           +--------------- Ethernet/VLAN ----------------+
                            |
A does not yet know 192.0.2.20's MAC:
    ARP Request (broadcast): "Who has 192.0.2.20? Tell 192.0.2.10"
B replies:
    ARP Reply:               "192.0.2.20 is at 02:00:00:00:00:20"
A records IP -> MAC in the neighbor table and can send frames to B's MAC.
```

This example uses the documentation range `192.0.2.0/24` and synthetic MAC addresses, not a live network. An ARP Request is typically sent as an **Ethernet broadcast** (`ff:ff:ff:ff:ff:ff`) within the broadcast domain; an ARP Reply is normally unicast back to the requester. Valid variations include unsolicited/gratuitous ARP and proxy ARP.

**Important:** ARP does not resolve the MAC address of an Internet IPv4 destination from a user workstation. If Host A accesses `198.51.100.30` outside its subnet, it normally ARPs for **gateway `192.0.2.1`**, then encapsulates the IP packet destined for `198.51.100.30` inside an Ethernet frame addressed to the **gateway's MAC**:

```text
Accessing 192.0.2.20 (same subnet):
  IP destination: 192.0.2.20
  Ethernet destination: MAC of 192.0.2.20

Accessing 198.51.100.30 (off-subnet):
  IP destination: 198.51.100.30
  Ethernet destination: MAC of gateway 192.0.2.1
```

Therefore, when Internet or off-LAN DNS fails and the neighbor entry for `192.0.2.1` is `FAILED`, investigate the **gateway or the link to the gateway**—do not look for an ARP entry for the remote Internet server's IP. The actual rule depends on the **selected route** (including static routes, policy routing, VPN, and VRF), not by visually guessing whether two addresses look “in the same range”.

### 1.1. How Do ARP, Routing, and Switch MAC/FDB Tables Differ?

| Data source | Primary mapping | Where it lives | Question it answers |
|---|---|---|---|
| **Routing table** | IP prefix → next hop / interface | Host, router, firewall | “To reach this IP, where should the packet be sent?” |
| **ARP / IPv4 neighbor table** | IPv4 next hop → MAC on an interface/link | Hosts, routers, and OSes with an IP stack | “On this link, which MAC receives frames for the next-hop IPv4?” |
| **MAC address table / FDB** | MAC → switch port / VLAN | Switch or bridge | “Out of which port in this VLAN should frames to this MAC be forwarded?” |
| **DNS cache** | Domain name → IP address (and other DNS records) | Resolver, application, OS | “What address did this name resolve to?” |

The ARP table can be accurate while switch forwarding is broken, or the route may select the wrong interface. Therefore, check the **route before interpreting neighbor entries**, and only then inspect the Ethernet layer and security policies. A host with multiple interfaces/VLANs can hold **multiple neighbor entries for the same IPv4 on different interfaces**; omitting the interface in a report easily leads to wrong conclusions.

### 1.2. IPv6 Uses Neighbor Discovery, Not ARP

For IPv6, link-layer address resolution is handled by **Neighbor Discovery Protocol (NDP)** over ICMPv6 Neighbor Solicitation/Advertisement rather than ARP broadcasts. `ip -6 neigh` also displays neighbor states, but when capturing packets you must inspect **ICMPv6**—never filter for `arp` and conclude IPv6 resolution is broken. This lesson focuses on **ARP for IPv4** and references NDP where needed to distinguish symptoms between the two protocols.

## 2. How the OS Builds and Uses the Neighbor Table

When there is an IPv4 packet to send:

1. The host selects a **route** toward the destination IP via a specific interface and next hop.
2. If an Ethernet frame must be sent on that interface, the host looks up a neighbor entry for the **next-hop IPv4 address**.
3. If a usable entry exists, it can send immediately. If no MAC is known yet, the host sends an ARP Request and briefly queues/waits for resolution.
4. Upon receiving a valid ARP Reply according to OS validation rules, the host updates the IP → MAC mapping and transmits queued packets.
5. Over time, the mapping is re-verified or reused, transitions between states, expires, or is marked failed if the neighbor cannot be confirmed.

Exact timers, retry counts, caching, and verification mechanisms vary by operating system and configuration; **never assume every host waits a fixed number of seconds**. Linux describes this lifecycle as **Neighbor Unreachability Detection (NUD)**, which applies to both IPv4 and IPv6 neighbors via their respective protocols.

### 2.1. Linux Neighbor States to Read Accurately

| State shown by `ip neigh` | Practical meaning | Diagnostic action |
|---|---|---|
| `REACHABLE` | The OS has fairly recent NUD evidence that the neighbor is reachable | Ready to send frames; still need to check IP/TCP/service |
| `STALE` | A MAC is known, but reachability confirmation is no longer fresh | **Normal** for infrequently contacted neighbors; do not treat as an outage |
| `DELAY` | A stale entry was used; the OS waits briefly before probing if no reachability proof arrives | Observe state transition; do not declare failure from a transient state |
| `PROBE` | The OS is actively sending probes to verify the neighbor | If still unanswered, may transition to `FAILED`; capture and compare |
| `INCOMPLETE` | Resolving MAC; address resolution has not finished | Watch ARP Request/Reply and timing; investigate if persistent |
| `FAILED` | Recent neighbor resolution or verification failed | Investigate link/VLAN/route/destination/policy; this is a symptom, not the culprit |
| `PERMANENT` | Static/pinned entry that does not age out like dynamic entries | Verify the MAC is still accurate; this entry does not guarantee the peer is alive |
| `NOARP` | Special state for entries/interfaces not using dynamic ARP resolution | Interpret according to interface type and config; avoid assuming an error |

Illustrative Linux output (synthetic):

```text
$ ip -4 neigh show dev eth0
192.0.2.1   lladdr 02:00:00:00:00:01 REACHABLE
192.0.2.20  lladdr 02:00:00:00:00:20 STALE
192.0.2.30  INCOMPLETE
192.0.2.40  FAILED
192.0.2.50  lladdr 02:00:00:00:00:50 DELAY
192.0.2.60  lladdr 02:00:00:00:00:60 PROBE
192.0.2.254 lladdr 02:00:00:00:00:fe PERMANENT
```

How to read it:

- The first column is the **IPv4 neighbor**, after `dev` is the interface, and `lladdr` is the link-layer address when known.
- A `STALE` entry still holds a MAC and can be used to attempt packet transmission; do not label it “network down”.
- `INCOMPLETE` usually means **no MAC has been resolved yet**. `FAILED` means a previous resolution/verification attempt failed; both must be correlated with the **exact time of the error**, because states change with network activity.
- A missing entry is not necessarily an error: the host may not have contacted that IP yet, the entry may have aged out, or traffic to that IP may go via a different gateway.
- A `PERMANENT` entry having a MAC does not mean an actual ARP response was received during your check.

**Common mistake:** seeing `STALE` and immediately flushing the ARP cache. Transitioning from `REACHABLE` → `STALE` is normal state management; flushing the cache only destroys transient evidence and generates extra ARP traffic.

## 3. Check Addresses, Links, and Routes Before Reading ARP

Suppose a technician gets a report: “Cannot reach an internal server on the LAN” or “All off-LAN apps time out”. Before hunting for a `FAILED` entry, verify which interface the host is actually using to send.

### 3.1. On Linux

```bash
# List link states and IPv4 addresses across interfaces.
ip -br link
ip -br -4 address

# View directly attached networks and default route.
ip -4 route show

# Ask the kernel for the path to a same-LAN and off-LAN destination.
ip -4 route get 192.0.2.20
ip -4 route get 198.51.100.30

# Inspect neighbor entries, including interface and state.
ip -4 neigh show
ip -4 neigh show dev eth0
ip -s -4 neigh show dev eth0

# Filter only unresolved entries.
ip -4 neigh show nud incomplete
ip -4 neigh show nud failed
```

`eth0` is just an example name; real hosts may use `enp0s3`, `ens160`, `bond0`, `br0`, or a VLAN interface such as `eth0.20`. `ip route get` describes the kernel's routing choice under given conditions; by itself it does not guarantee ARP succeeds or packets pass firewalls.

Example for host `192.0.2.10/24` with default route via `192.0.2.1`:

```text
$ ip -4 route get 192.0.2.20
192.0.2.20 dev eth0 src 192.0.2.10

$ ip -4 route get 198.51.100.30
198.51.100.30 via 192.0.2.1 dev eth0 src 192.0.2.10
```

The first destination requires resolving the MAC of `192.0.2.20`; the second requires resolving the MAC of **`192.0.2.1`**. If the route has a wrong prefix or goes out a different interface, checking neighbor entries on `eth0` may be unrelated to the real connection.

`ip -s -4 neigh` can show additional metrics or status depending on OS version. When you need to observe state transitions in real time:

```bash
ip monitor neigh
```

This monitors neighbor changes over netlink until stopped with Ctrl+C; start it before reproducing the issue to catch transitions such as `INCOMPLETE` → `FAILED`. It does not replace a packet capture: a `FAILED` entry does not tell you whether the ARP Request actually went out onto the wire.

### 3.2. On Windows (PowerShell)

```powershell
# Record adapters, IPs, gateways, and DNS.
Get-NetAdapter
Get-NetIPConfiguration

# View IPv4 routes, including the selected default route.
Get-NetRoute -AddressFamily IPv4

# View IPv4 neighbor/ARP cache and states.
Get-NetNeighbor -AddressFamily IPv4

# Traditional ARP cache view per interface.
arp -a

# Inspect entries for a specific IP if needed.
Get-NetNeighbor -AddressFamily IPv4 -IPAddress 192.0.2.1
```

Windows neighbor state names may differ somewhat from Linux labels and depend on OS version. `arp -a` may only show IP/MAC mappings and dynamic/static type without the full NUD lifecycle. If multiple adapters exist, check **InterfaceIndex/InterfaceAlias** carefully so you do not confuse Wi-Fi, Ethernet, VPN, or virtual adapters.

### 3.3. On macOS and BSD Systems

```bash
# View ARP entries currently held by the OS.
arp -an

# Check the route to a destination, if the route command supports it.
route -n get 192.0.2.20
```

Syntax and state labels vary across platforms. Before interpreting an entry, verify the interface and path; do not compare Windows, Linux, and macOS hosts by state name alone.

## 4. When Is a Neighbor Truly “Unresolvable”?

The phrase “unresolvable neighbor” usually covers two distinct situations:

1. **MAC resolution not yet finished:** the entry is `INCOMPLETE` while the host is trying to resolve a next hop's MAC.
2. **Resolution/verification failed:** the entry is `FAILED`; the OS did not receive sufficient evidence to use the neighbor during that attempt.

However, a single `FAILED` entry **does not prove** the destination host is dead or the switch is faulty. Evaluate these conditions:

| Possibility | Supporting clues | Additional evidence to gather |
|---|---|---|
| Wrong subnet mask, IP, or route | Host ARPs for an unexpected IP instead of the expected next hop, or uses the wrong interface | `ip address`, `ip route get`, Windows routing table |
| Interface/link down, Wi-Fi disconnected | No carrier, adapter down, or attached to wrong SSID/VLAN | `ip -br link`, `Get-NetAdapter`, switch port logs |
| Wrong VLAN / port isolation | Multiple hosts on the same segment fail; broadcasts do not arrive | Switch VLAN mapping, MAC/FDB, SPAN/TAP on the right VLAN |
| Destination offline or NIC unresponsive | ARP Request reaches the segment, but no ARP Reply from destination host | Capture at destination, destination NIC/OS state |
| Blocked by ACL, Dynamic ARP Inspection, or security policy | Firewall/switch logs show deny/drop matching source, VLAN, or ARP packet | Policy logs, ARP inspection / DHCP snooping config |
| ARP suppression, proxy ARP, EVPN/VXLAN overlay | Reply comes from an intermediate node or broadcast handling differs from plain Ethernet | Overlay/proxy config and control-plane logs |
| Duplicate IP or anomalous ARP | Same IP alternates across MACs, unexpected replies appear | Timestamped capture, DHCP leases, IPAM, switch MAC/FDB |
| Stale static MAC entry | `PERMANENT` entry holds an old MAC after hardware replacement | Verify actual hardware, static records, change authorization |
| Issue isolated to one namespace/VRF | Containerized app does not use the default host routing/neighbor table | Inspect the right namespace, VRF, bridge, or virtual switch |

In particular, a **duplicate IP** is not automatically an ARP spoofing attack. A MAC can legitimately change during failover, VRRP/HSRP transitions, high availability events, or VM migration; corroborate with system state and change logs.

## 5. Using `tcpdump` to Read ARP Questions and Answers

When the neighbor table shows `INCOMPLETE`/`FAILED`, the next step is to observe **whether Requests go out, whether Replies return, and where Replies come from**, tied to the capture point.

### 5.1. Capture on the Right Interface and Time Window

```bash
# On the interface the kernel selects to reach the next hop.
# Requires appropriate capture privileges; stop with Ctrl+C.
sudo tcpdump -ni eth0 -e -tttt arp

# Watch only ARP traffic involving the example gateway.
sudo tcpdump -ni eth0 -e -tttt \
  'arp and (host 192.0.2.1 or host 192.0.2.10)'

# Save a PCAP for review; start before reproducing the issue.
sudo tcpdump -ni eth0 -e -s 0 -w lan-arp.pcap \
  'arp'
```

Options explained:

- `-i eth0`: capture interface; must match the route and environment under investigation.
- `-n`: do not resolve addresses to names; avoids confusion when DNS is unhealthy.
- `-e`: print Ethernet link-layer headers, including source/destination MACs when available.
- `-tttt`: print full date-and-time timestamps for log correlation.
- `-w`: write packets to a file; read back with `tcpdump -r` or Wireshark.

Once written with `-w`, read the file back with `-r` without attaching to a live capture interface; **reading an existing file does not require `sudo` if file permissions allow it**, for example:

```bash
tcpdump -nne -tttt -r lan-arp.pcap
```

Abbreviated example output (simulated):

```text
2026-12-08 09:05:01.100 ARP, Request who-has 192.0.2.1 tell 192.0.2.10
2026-12-08 09:05:01.101 ARP, Reply 192.0.2.1 is-at 02:00:00:00:00:01
```

**Proportionate interpretation:** the capture observed a Request and Reply for the gateway IP during that time window; this is evidence of ARP exchange at the capture point. Cross-check against the neighbor state and a connection test to confirm the OS **accepted/used** the mapping, then move on to higher layers.

### 5.2. Generating Test Traffic After Starting the Capture

```bash
# From a same-subnet host: ICMP to the gateway may trigger OS ARP resolution.
ping -c 2 -W 1 192.0.2.1

# Targeted alternative: send ARP probes in a lab/authorized network.
# Syntax matches common Linux iputils arping.
sudo arping -I eth0 -c 3 192.0.2.1

# Inspect neighbor table after the test.
ip -4 neigh show dev eth0
```

If a usable neighbor entry already exists, `ping` **may not trigger a new ARP Request**. Failing to receive an ICMP Echo Reply also does not prove ARP failed: a device may answer ARP while blocking ICMP. `arping` tests ARP responses on the **same link**; do not use it as a routing tool to probe off-subnet IPs.

When an expected ARP line does not appear in the capture, check whether traffic was actually generated, whether the capture interface was right, whether a cached entry prevented ARP, whether VLANs/namespaces/NAT altered the observation point, and whether the capture dropped packets.

### 5.3. Distinguishing 4 Packet Capture Patterns

| Capture observed on client | Reasonable interpretation | Next thing to verify |
|---|---|---|
| Request → Reply with expected IP/MAC | ARP resolution received a response at the capture point | Did the OS update its entry? Do IP/TCP layers work? |
| Repeated Requests, no Reply seen | Client did not observe an ARP response | Capture on gateway/destination; check link/VLAN/policies and peer status |
| No Request seen, entry is `REACHABLE`/`STALE` | Host may be reusing a known entry | To force a fresh check, use a controlled test; avoid immediately flushing cache |
| Reply for an IP with unexpected or changing MAC | Possible duplicate IP, proxy ARP, failover, or stale info | DHCP/IPAM, HA/proxy config, FDB, multi-timestamp captures |

ARP Requests are broadcasts on a standard Ethernet VLAN, but virtualized environments, Wi-Fi, or overlays may proxy or suppress ARP. Therefore, **not seeing broadcasts on a mirrored port** does not guarantee the host did not send a request.

## 6. Decision Flow When Encountering INCOMPLETE or FAILED

```text
Symptom: cannot connect to IPv4 destination
                    |
          Check IP/link/route
                    |
            What is the next-hop IP?
                    |
         Check neighbor for exact IP + interface
                    |
     +--------------+----------------+
     |                               |
 REACHABLE/STALE                   INCOMPLETE/FAILED
     |                               |
Do not blame ARP yet         Capture at source before retrying
     |                               |
Test real ICMP/TCP           Does ARP Request leave source?
     |                        |               |
Check DNS/TCP/TLS/HTTP       No              Yes
if connection still fails     |               |
                       Check route/cache,   Does ARP Reply return
                       link, namespace,     to capture point?
                       capture filter        |          |
                                            Yes         No
                                             |           |
                                      Check OS accept   Compare at peer,
                                      mapping, entry,   VLAN, switch,
                                      driver            ACL, link, proxy
```

This diagram only guides the **next measurement**. In networks with multiple interfaces, HA, or asymmetric paths, you may need observations from multiple locations. If the capture shows an ARP Reply arriving at the client yet the neighbor remains `FAILED`, check whether the reply matches the address, VLAN/interface, packet format, and kernel/driver policies; do not automatically blame the switch.

## 7. Four Practice Scenarios

### Scenario A — Workstation Has No Internet, Gateway Neighbor Is FAILED

**Assumed context:** Host A has `192.0.2.10/24`, default gateway `192.0.2.1`. DNS returns an IP for a public website, but HTTPS connections time out. Host A shows:

```text
$ ip -4 route get 198.51.100.30
198.51.100.30 via 192.0.2.1 dev eth0 src 192.0.2.10

$ ip -4 neigh show to 192.0.2.1 dev eth0
192.0.2.1 dev eth0 FAILED
```

**Procedure:**

1. Verify `eth0` has link and that its IP/prefix/default route match expected configuration.
2. Start `tcpdump -ni eth0 -e arp` before generating a test toward the gateway.
3. Run one controlled test using `arping` or an off-LAN connection attempt requiring the gateway. Record Request/Reply counts and timestamps.
4. From another host B **in the same VLAN**, check ARP to the gateway; record IP config, switch port, and VLAN on both hosts.
5. If A gets no reply while B does: prioritize checking A's port, VLAN, port isolation, NIC, or per-port ARP policies. If neither A nor B gets a reply: prioritize the gateway, SVI, shared VLAN, or broadcast forwarding path.
6. If a valid Reply appears in the packet capture yet Linux stays `FAILED`, check which interface actually received it, reply validity, host firewall/ARP settings, driver, and logs.

**Sample conclusion:** “On Host A, the next hop for off-LAN traffic is `192.0.2.1`. The neighbor entry is `FAILED` and the capture records ARP Requests with no Reply on the measured interface. There is not yet enough data to conclude the gateway is down; we will cross-check from Host B and the network devices.” This conclusion is **verifiable** and avoids guessing at fixes.

### Scenario B — One Same-Subnet Server Is Unreachable While Gateway Works

**Assumed context:** A (`192.0.2.10/24`) reaches gateway `192.0.2.1` and other hosts, but cannot reach B (`192.0.2.20`) on the same subnet.

**Do not look only at the gateway's ARP entry.** Because the route to B is on-link, A needs a neighbor entry for **`192.0.2.20`**.

```bash
ip -4 route get 192.0.2.20
ip -4 neigh show to 192.0.2.20 dev eth0
sudo tcpdump -ni eth0 -e 'arp and host 192.0.2.20'
```

If A repeatedly asks `who-has 192.0.2.20` with no reply, check next whether B's NIC is up, whether both share the same VLAN/broadcast domain, and whether ACLs, private VLANs, or port security block traffic. If a capture **on B itself** sees no incoming ARP Request, check the Layer 2 path between A and B. If B sees the Request and sends a Reply yet A never receives it, inspect the return path, switch FDB, and blocking policies.

**Note:** A server might have a different subnet mask or special route and thus not respond as expected. Do not treat “same 192.0.2.x range” as proof of sharing a subnet; verify prefixes and routes on both sides.

### Scenario C — STALE Is Not an Error; Failed Ping Is Not an ARP Failure

**Assumed context:** While checking an application, `192.0.2.1 dev eth0 lladdr ... STALE` appears. `ping 192.0.2.1` gets no ICMP reply, yet `curl` to an off-LAN HTTPS service succeeds.

**Analysis:**

- `STALE` means reachability freshness needs re-verification; **it does not mean the MAC is gone**.
- The gateway may drop or rate-limit ICMP Echo Requests while forwarding Ethernet frames normally.
- A successful off-LAN `curl` is useful evidence that the host is forwarding over a working path; verify the route for that exact test to confirm it uses this gateway.
- To observe NUD if needed, use `ip monitor neigh` alongside `tcpdump`; do not flush the cache or bounce a switch port just to turn `STALE` into `REACHABLE`.

**Conclusion:** There is insufficient evidence of an ARP fault. Investigate ARP only when actual symptoms and supporting evidence warrant it.

### Scenario D — One IP Alternates Between Two MACs

**Assumed context:** A capture on VLAN 20 shows ARP replies for `192.0.2.50` alternating between two different MACs; TCP connections drop intermittently, with some clients reaching the app and others failing.

**Hypotheses to distinguish:** duplicate IPv4, intentional HA failover, proxy ARP, VM migration, or inconsistent client neighbor caches.

**Verification steps:**

1. Record timestamps, source MACs, ARP sender IPs, interfaces/VLANs, and any unsolicited/gratuitous ARPs.
2. Check DHCP lease/IPAM history and HA/VRRP/cluster configuration for that address.
3. Check the **switch MAC/FDB** to see which ports learn each MAC; check port-flapping, security, or state-change logs.
4. Inspect neighbor entries on several clients at the same time and test TCP to the service along equivalent routes.
5. Only when evidence shows two hosts independently configured with the same IP outside an HA design should you declare a duplicate IP and coordinate re-addressing.

**Sample conclusion:** “IP `192.0.2.50` was observed with two MACs at different times; this is insufficient to confirm ARP spoofing. We must check failover mechanisms, IPAM, and actual switch ports before making changes.”

## 8. Common Analytical Traps

### 8.1. Confusing the Gateway with the Destination IP

When the destination IP is off-subnet according to the active route, the host only needs to resolve the **local next hop**. When static routes point to another gateway or a VPN installs specific routes, do not assume the next hop is the default gateway. Use `ip route get <IP>` or the equivalent routing command to confirm.

### 8.2. Confusing an Empty Neighbor Table with a Fault

The neighbor table is a cache and may be empty for hosts that have not communicated recently. Some OSes do not retain entries for long. Trigger a test **after starting observation** and inspect the response, rather than guessing from a random point-in-time cache snapshot.

### 8.3. Confusing ARP Reachability with Application Connectivity

Receiving an ARP Reply only proves some device answered address resolution on the observed link. It **does not verify** that a TCP port is listening, a TLS certificate is valid, or an HTTP endpoint is healthy. When neighbor resolution works yet the app fails, continue troubleshooting routes, firewalls, DNS, TCP, TLS, HTTP, and relevant logs.

### 8.4. Ignoring VLANs, Proxy ARP, and Overlays

In simple Ethernet, ARP broadcasts stay within a broadcast domain. On networks with proxy ARP or ARP suppression, a switch/router may reply on behalf of a host. With EVPN/VXLAN, hosts in the same logical subnet do not necessarily share physical broadcasts the way classic switches do. Thus a MAC received via ARP may be a valid proxy MAC rather than the target server's NIC MAC.

### 8.5. Jumping to an Attack Conclusion Too Early

Gratuitous ARP traffic can occur when a machine boots, changes IP, or fails over. One MAC answering for multiple IPs can also be normal router/proxy behavior. Identify spoofing or duplicate IPs only after comparing against network design, configuration, and multi-point observations.

### 8.6. Forgetting IPv6 or Separate IP Stacks

An application may pick an AAAA/IPv6 address while the engineer checks only ARP/IPv4. Verify whether the connection uses IPv4 or IPv6. For IPv6, use `ip -6 neigh` and capture Neighbor Discovery with `tcpdump`/Wireshark; inspect ICMPv6, routes, and network policies. Likewise, containers, VMs, network namespaces, and VRFs maintain separate routing and neighbor tables; inspect inside the application's **actual network namespace**, not only on the host.

### 8.7. Overlooking Capture Loss or NIC Offload

Under heavy traffic, capture tools can drop packets; on a host, offloading or drivers can alter how frames appear to capture hooks. Check capture drop statistics, choose the right interface, and compare captures from the peer side before claiming “the Request went out and no Reply exists”. Do not arbitrarily disable offloading in production without justification and a change plan.

## 9. Diagnostic Report Template for Unresolvable Neighbors

The report should separate **what was observed from what is hypothesized**:

```text
Symptom            : Host A cannot reach services outside VLAN 20
Time               : 2026-12-08 09:05–09:10 ICT (UTC+07:00) [illustrative example]
Source             : 192.0.2.10/24, eth0, VLAN 20
Test destination   : 198.51.100.30:443
Route next hop     : 192.0.2.1 via eth0
Neighbor entry     : 192.0.2.1 dev eth0 FAILED
Source capture     : Repeated ARP Request "who-has 192.0.2.1 tell 192.0.2.10",
                     no ARP Reply seen on eth0
Control check      : Host B in same VLAN / Host C in different VLAN (record actual results)
Hypothesis         : ARP resolution to the next hop does not complete from Host A
Not yet confirmed  : Whether gateway is offline, ARP is filtered, or VLAN/return path is wrong
Next check         : Compare gateway capture and switch VLANs, inspect link/ACLs
Post-fix verify    : Re-test ARP and connection to 198.51.100.30:443,
                     measure multiple times, record success rate and timestamps
```

Addresses and times in this template are **illustrative examples**. With real incident data, store PCAPs and logs in controlled locations, redact sensitive addresses or data before wide sharing, synchronize clocks across measurement points, and record the owner responsible for the next step.

## 10. Guided Practice Exercises

### Exercise 1 — Identify the Right Next Hop

A host has `192.0.2.10/24` and gateway `192.0.2.1`. State **which IP's MAC address** must be resolved when sending packets to:

- `192.0.2.20`;
- `198.51.100.30`.

**Answer:** With a standard on-link/default route, the MAC of `192.0.2.20` and the MAC of `192.0.2.1`, respectively. Always verify against the routing table if static or policy routes are present.

### Exercise 2 — Distinguish STALE and FAILED

A host displays:

```text
192.0.2.1 dev eth0 lladdr 02:00:00:00:00:01 STALE
192.0.2.20 dev eth0 FAILED
```

**Task:** Which line deserves investigation first if an application cannot reach `192.0.2.20` on the same subnet? What will you check before modifying the network?

**Hint:** The `FAILED` entry for the direct destination IP is more relevant; capture ARP on the interface and inspect routes, link/VLAN state, and peer responsiveness on B. A `STALE` gateway entry is not enough to call a fault.

### Exercise 3 — Pair Neighbor Table and Packet Capture

In an authorized lab, capture ARP on Host A before testing connectivity to Host B in the same VLAN. Record:

1. Source/destination IPs and MACs of the Request and Reply (if any).
2. Neighbor state before and after.
3. Request count and intervals between attempts (if any).
4. A scoped conclusion based on evidence at **Point A**, and the measurement needed at **Point B** to verify.

If no Request appears, distinguish among **cached entry present**, **wrong capture filter**, **wrong route/interface**, **no traffic generated**, and **proxy/suppression on the network**.

### Exercise 4 — One IP, Two MACs

In a capture, `192.0.2.50` is associated with two different MAC addresses. List at least **three legitimate or anomalous causes**, the evidence sources to distinguish them, and why you should not immediately declare an attack.

**Hint:** HA/failover, VM migration, duplicate IP, proxy ARP; verify using IPAM/DHCP, HA config, switch MAC/FDB, and capture timestamps.

## 11. Self-Check Questions

1. Why can a `FAILED` ARP entry for the default gateway break all off-subnet connections even while DNS resolution succeeds?
2. When `ping` gets no ICMP reply yet ARP receives a reply, what have you proven and what have you not proven?
3. Why is a `STALE` entry usually not a fault?
4. Why can `tcpdump` on the source host alone not always pinpoint where packets are dropped?
5. How do Linux `ip -4 neigh` and a switch MAC/FDB differ in the type of mapping they hold?
6. If an application uses IPv6, which protocol should you look for instead of ARP?

**Suggested answers:** (1) the next hop's MAC is unresolved, so frames for off-LAN IPs cannot be sent along the normal route; (2) link-layer mapping worked during the test, while ICMP/TCP/application layers remain unverified; (3) it is a normal cache state indicating reachability will be re-verified over time; (4) a single capture point only sees traffic at its own interface, and forward/return paths may differ; (5) IP→MAC per interface versus MAC→switch port/VLAN; (6) ICMPv6 Neighbor Discovery.

---

**Key takeaway:** To read an ARP table properly, always start with **“which route does this packet take, what is the next-hop IPv4, and which interface sends the frame?”**. `INCOMPLETE` and `FAILED` are signals worth investigating, but they only carry diagnostic weight when correlated with ARP Requests/Replies, link/VLAN states, routing tables, and measurements from another vantage point. That is how you isolate root causes with evidence before modifying network configurations.
