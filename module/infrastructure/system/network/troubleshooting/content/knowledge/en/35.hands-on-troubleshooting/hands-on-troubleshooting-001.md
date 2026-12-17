# Diagnosing Connectivity Failures Caused by an Incorrect Prefix or Default Gateway

## 1. Objectives and Lab Scope

In the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module, learners must handle a very common scenario: **a host has an IP address and remains connected over Wi-Fi or Ethernet cable, yet cannot reach external networks or another subnet**. Some people rush to switch DNS to a public resolver, restart the router, disable the firewall, or manually change the IP. Such actions both carry risk and obscure the traces of the actual fault.

This lesson focuses on two configuration errors **on the source host side**:

1. **Incorrect prefix / subnet mask:** the host mistakes a destination address as **on-link** (on the same directly connected network), so it sends ARP/neighbor discovery instead of routing through a router; or the host treats an address on the same LAN as remote and unnecessarily forwards traffic to the gateway.
2. **Incorrect, missing, or unselected default gateway:** the host knows its IP/mask but lacks a valid default route to other networks; it may send packets to the wrong router, out the wrong interface, or have the default route overridden by a more specific route.

For depth in practice, we also distinguish these faults from **incorrect DHCP options, VLANs, ARP, DNS, specific routes, Wi-Fi isolation, firewalls, NAT, IPv6, VPNs, policy routing, and gateway-side failures**.

### Learning Outcomes

After studying this lesson, you will be able to:

- Calculate IPv4/on-link networks from an IP address and CIDR prefix, including `/23`, `/24`, `/25`, `/26`, and `/16`.
- Predict whether a host will **ARP for the destination IP** or **ARP for the next-hop gateway** based on route selection.
- Read actual IP addresses, prefixes, gateways, and routes on **Linux, Windows, and macOS**, cross-checking source interfaces and route priorities.
- Distinguish between **link up**, **IP on-link**, **gateway reachable**, **internet IP reachable**, **DNS resolve**, and **working HTTP/TLS applications**.
- Diagnose three scenarios: an overly broad prefix, an overly narrow prefix, and an incorrect/missing default gateway; never change configuration by default before preserving evidence.
- Use `ip route get`, `ip neigh`, `arp`, `route print`, `Find-NetRoute`, `traceroute/tracert`, and `tcpdump` while understanding the limits and interpretation of each tool.
- Build a two-vantage timeline to determine whether traffic never left the source host, reached the gateway, or was lost at a subsequent hop.
- Write an incident report with **Observed, Configured, and Hypothesis**, proposing remediation with **authorization, canary rollout, and rollback**.

> **Rule number one:** Before changing DNS or restarting devices, read **the address, prefix, routing table, and next-hop address that the host actually selects for the failing destination**.

### Lab Conditions and Safety

All address ranges in the examples are intended for documentation/lab use. The inspection commands below are primarily **read-only**; `ping`, `tracepath`, `traceroute`, and `curl` generate small amounts of test traffic and must only target **authorized endpoints**. This lesson does not require modifying routes/adapters/DHCP on production hosts. When illustrating fixes, we present **actions under a change plan**, not ad-hoc bulk configuration commands.

## 2. Reference Network Topology for Comparison

Consider a managed enterprise/lab network:

~~~text
   PC-A (failing host)                         LAN VLAN 10
   IP:       192.168.10.42/24
   Gateway:  192.168.10.1
   NIC:      Ethernet0
          |
          | L2 Ethernet / Wi-Fi LAN
          v
   Switch / Access Point
          |
          v
   Router R1 (LAN interface: 192.168.10.1/24)
          |
          +------ 192.168.20.0/24 via internal router / other route
          |
          +------ external network / Internet via upstream firewall / NAT
                         |
                         v
                    203.0.113.20 (illustrative test IP)
~~~

**Lab assumptions:** PC-A and R1 share the same broadcast domain, R1 is permitted to forward to subnet `192.168.20.0/24`, and firewall/NAT and the return path are verified. Real networks may involve VRFs, VPNs, multiple NICs, switch ACLs, proxies, or IPv6; do not assume this diagram applies universally to every system.

### 2.1. Reference Table for This Lesson

| Component | Expected value in lab | Role |
| --- | --- | --- |
| Host PC-A | `192.168.10.42/24` | Source host |
| PC-A LAN subnet | `192.168.10.0/24` | On-link network |
| Default gateway | `192.168.10.1` | Next-hop router for remote networks |
| Same-LAN host | `192.168.10.80/24` | On-link test target |
| Remote-subnet host | `192.168.20.80/24` | Routed path test target |
| External service IP (illustrative) | `203.0.113.20` | Route calculation sample; do not probe documentation IPs on the Internet |
| Internal HTTPS test | `https://app.lab.example.test/health` | Use only if an actual lab endpoint exists |

Addresses in `203.0.113.0/24` belong to **TEST-NET-3 reserved for documentation**; they do not represent a real Internet endpoint. When practicing on an authorized network, substitute a live, authorized target.

### 2.2. Five States That Must Not Be Equated

| Observation | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| NIC link UP, Wi-Fi connected | L1/L2 link exists according to driver indicators | IP/prefix/default route are correct |
| Has `192.168.10.42/24` | IP/prefix currently assigned on the interface | Gateway is reachable or DHCP is valid |
| Ping to same-LAN host succeeds | ICMP connectivity to that peer under test conditions | Default gateway/Internet works |
| Ping to gateway succeeds | Gateway IP responds to ICMP at test time | Gateway forwards/NATs/routes externally properly |
| External IP is reachable | One IP flow to that destination has a working path | DNS, TLS, HTTP, or all other destinations work |

A ping timeout **does not by itself prove** the target host/device is unreachable because ICMP filtering or rate limiting may exist. Every test must be placed in its **routing, protocol, port, and policy context**.

## 3. How the IPv4 Prefix Determines Which Network Is On-Link

IPv4 uses 32 bits. The notation `192.168.10.42/24` means the **first 24 bits** form the network portion under prefix partitioning. The remaining bits identify the host within the subnet.

~~~text
IPv4 address:   192.168.10.42
Binary:         11000000.10101000.00001010.00101010
Mask /24:       11111111.11111111.11111111.00000000
                255.255.255.0

Network AND:    11000000.10101000.00001010.00000000
                192.168.10.0/24
~~~

In a traditional IPv4 `/24` subnet model:

- **Network address:** `192.168.10.0`.
- **Host:** `192.168.10.42`.
- **Broadcast address:** `192.168.10.255`.
- **Common usable host range:** `192.168.10.1–192.168.10.254`, depending on reserved/service allocations in the network.

Special cases such as **/31 point-to-point**, **/32 host routes**, loopback, link-local, and certain cloud networks use different semantics; do not blindly apply "always subtract 2 addresses" to every IPv4 prefix.

### 3.1. Common Quick-Reference Table

| Prefix | IPv4 subnet mask | Total addresses in block | Example network containing `192.168.10.42` |
| --- | --- | ---: | --- |
| `/16` | `255.255.0.0` | 65,536 | `192.168.0.0/16` |
| `/23` | `255.255.254.0` | 512 | `192.168.10.0/23` |
| `/24` | `255.255.255.0` | 256 | `192.168.10.0/24` |
| `/25` | `255.255.255.128` | 128 | `192.168.10.0/25` |
| `/26` | `255.255.255.192` | 64 | `192.168.10.0/26` |
| `/27` | `255.255.255.224` | 32 | `192.168.10.32/27` |
| `/32` | `255.255.255.255` | 1 | Host route to `192.168.10.42/32` |

### 3.2. Mentally Computing Network and Broadcast by Block Size

With `/26`, the block size in the last octet is 64: networks start at `.0`, `.64`, `.128`, `.192`. Host `192.168.10.42/26` belongs to `192.168.10.0/26`, with broadcast `.63`, not `.255`.

With `/23`, the block size in the third octet is 2: `192.168.10.42/23` belongs to `192.168.10.0/23`, covering `192.168.10.0–192.168.11.255`. However, host `192.168.12.80` is still **not on-link** under this `/23`.

### 3.3. A Prefix Can Be "Too Broad" or "Too Narrow"

- **Too broad:** PC-A is configured as `192.168.10.42/16` instead of `/24`; it treats `192.168.20.80` as on-link even though that destination sits behind a router.
- **Too narrow:** PC-A is configured as `192.168.10.42/26`, while peer `192.168.10.80` actually shares the same VLAN under a `/24` design; the source host considers the peer to be on a different network and may forward traffic to the gateway.
- **Gateway prefix differs from host:** Router R1 has `192.168.10.1/24` while PC-A has `/26`; the two devices can hold **different views of the on-link subnet**. A successful ping to the gateway does not guarantee all LAN peers or return paths work properly.

### 3.4. A Gateway Is Not Simply the ".1" Address

`192.168.10.1` is merely the **gateway assigned in this lab**. Real networks may use `.254`, a virtual router IP, VRRP/HSRP, or a DHCP-assigned gateway. Do not "fix" a gateway to `.1` out of habit. Obtain the expected value from the **confirmed network design / DHCP options**, then verify that the IP corresponds to the active router.

## 4. How Does a Host Select a Route?

An IP packet is matched against candidate routes within the host's **routing context**. In a standard routing table, the host prioritizes **longest-prefix match** before comparing route metrics/priorities among competing routes under equivalent conditions. Policy routing rules, VRFs, source addresses, and OS-specific behavior may select a **different routing table first**.

Example of PC-A with the correct configuration:

~~~text
Destination           Next hop              Interface
192.168.10.0/24       on-link               Ethernet0
0.0.0.0/0             192.168.10.1          Ethernet0
~~~

- Destination `192.168.10.80` matches `192.168.10.0/24` → on-link.
- Destination `192.168.20.80` is outside `/24` → matches default route `0.0.0.0/0` → next hop `192.168.10.1`.
- External Internet destination (for example, an authorized lab IP) → also goes via `192.168.10.1` unless a more specific route exists.

### 4.1. Having a Default Route Does Not Mean All Traffic Uses That Gateway

The default route only applies when no **more specific** matching route exists in the selected table. A route for `192.168.20.0/24` over a VPN will beat the default route to `192.168.10.1`. A host route `203.0.113.20/32` over another interface also beats the `/0` default route. Therefore, checking only the default gateway line is insufficient; you must ask **which route is selected for the exact destination**.

### 4.2. Multiple Default Routes and Metrics

A machine with Ethernet, Wi-Fi, and VPN active simultaneously may hold multiple `0.0.0.0/0` routes with different metrics. Within an equivalent table and policy context, the OS typically chooses the route with the preferred metric; however, **route flags, interface metrics, policy routing / source selectors, and VPN split/full tunnels** also affect selection. Never assume "the first default route in the output" is the active route.

### 4.3. Source Address Selection Can Make Tests Differ from Application Behavior

If a host has both `192.168.10.42` and `10.8.0.9` (VPN), a `ping` or `curl` test might pick a different source IP than the one bound by the application. Linux `ip route get <dest> from <source>` helps verify this, provided the correct source IP and namespace are used. Never run a route query on the gateway as a substitute for querying routes on **the failing host**.

### 4.4. Route Decision Is Not Forwarding Success

The routing table shows the **next-hop decision**; it does not prove that ARP resolved the gateway's MAC address, that the gateway has a route/NAT, that firewalls permit the traffic, or that a listener exists at the destination. Once the route matches properly, diagnosis moves to neighbor resolution, L2, next hop, return path, and the TCP/TLS layers.

## 5. ARP / Neighbor Discovery: Key Evidence of an Incorrect Prefix

On ARP-capable IPv4 Ethernet/Wi-Fi links, when a host sends a packet via an **on-link** route, it generally needs the MAC address of the **destination IP**. When routing via a gateway, it needs the MAC address of the **next-hop gateway**. Thus, which IP an ARP request queries is a strong clue to whether the host considers the destination **on-link or off-link**.

~~~text
Correct /24 case:
  PC-A 192.168.10.42/24
  Destination 192.168.20.80 (remote)

  route -> via 192.168.10.1
  ARP who-has 192.168.10.1?
  PC sends IP packet dst=192.168.20.80 in frame dst-MAC=R1

Incorrect /16 prefix case:
  PC-A 192.168.10.42/16
  Destination 192.168.20.80 (falsely considered on-link)

  route -> directly connected 192.168.0.0/16
  ARP who-has 192.168.20.80?
  PC may not send an IP packet to R1 because no ARP reply
~~~

### 5.1. An ARP Request Alone Is Not 100% Proof of Failure

A network running **Proxy ARP** may allow a router to answer ARP requests on behalf of an IP outside the local L2 segment. An overlay or virtual networking stack may also handle neighbor resolution differently. Therefore, ARP for a remote IP **supports the hypothesis of an overly broad prefix / incorrect on-link route**, but must be corroborated with the routing table, ARP replies, L2 topology, and gateway policy to conclude.

### 5.2. When the Gateway Is Wrong or Nonexistent

If a host has the right IP/prefix `192.168.10.42/24` but its default gateway is set to `192.168.10.254` while the real router is `192.168.10.1`, the host may behave as follows:

~~~text
route to external IP -> via 192.168.10.254
ARP who-has 192.168.10.254?
(no response)
external TCP SYN never leaves Ethernet as an IP packet toward a router
~~~

However, `.254` might actually exist as a different router; if an ARP reply arrives, you must still verify **whether that router forwards traffic properly**. Having a MAC address from ARP does not prove the gateway has Internet connectivity.

### 5.3. The ARP Cache Is Not the DNS Cache

The ARP/neighbor cache maps **next-hop IPv4 → link-layer MAC**, the DNS cache maps **hostname → IP**, and the routing table selects **next-hop IP/interface**. A DNS query returning the right IP still cannot overcome an ARP failure at the gateway. Flushing the ARP cache mutates state; there is no need to flush it just to inspect current state.

### 5.4. Neighbor States Change Over Time

Linux `ip neigh` can report `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `FAILED`, or `INCOMPLETE`. `STALE` **does not mean broken**: it may simply be an entry not recently confirmed that will still be used and re-verified when needed. `FAILED/INCOMPLETE` right after testing the relevant hop is meaningful evidence; do not infer end-to-end packet loss from a single neighbor snapshot.

## 6. Walkthrough Scenario A: Overly Broad Prefix Causes ARP for the Wrong Target

### 6.1. Facts

A user reports being unable to reach the accounting host `192.168.20.80`, while the network uses router R1 to interconnect `192.168.10.0/24` and `192.168.20.0/24`. PC-A has:

~~~text
Interface: Ethernet0
IPv4:      192.168.10.42
Mask:      255.255.0.0 (/16)       <-- deviates from /24 design
Gateway:   192.168.10.1
Destination 192.168.20.80 (remote behind R1)
~~~

An illustrative route snapshot:

~~~text
192.168.0.0/16 dev Ethernet0 scope link src 192.168.10.42
default via 192.168.10.1 dev Ethernet0
~~~

### 6.2. The Host Picks the Wrong Route Even Though the Default Gateway Looks Right

Destination `192.168.20.80` falls inside `192.168.0.0/16`. The `/16` route is **more specific** than `/0`, so the host selects `scope link` instead of default gateway `192.168.10.1`. This explains why changing the default gateway to another IP **will not fix** reachability to `192.168.20.80` as long as the `/16` route still wins.

### 6.3. Expected L2 / Packet Trace

~~~text
Client:
  ARP Who has 192.168.20.80? Tell 192.168.10.42
  ARP Who has 192.168.20.80? Tell 192.168.10.42
  (no reply in ordinary non-Proxy-ARP LAN)

At R1:
  May see ARP broadcast from PC-A
  Does NOT necessarily receive IP packet dst=192.168.20.80
~~~

**Do not equate an ARP broadcast observed at R1 with the router having received an IP packet to forward.** A router can receive an ARP broadcast frame without ever receiving a TCP SYN destined for the target IP.

### 6.4. A Discriminating Control Check

Query the route for **both destinations**:

~~~bash
# Linux: inside the exact network namespace of the source host.
ip -4 route get 192.168.10.80
ip -4 route get 192.168.20.80
~~~

If both report `dev eth0 ... scope link` with no `via`, while the confirmed design places `192.168.20.80` behind a router, there is solid ground to investigate an **overly broad `/16` prefix**. Use route output only as evidence of **route decision**; to confirm L2 behavior, inspect ARP/neighbor tables or an authorized capture.

### 6.5. Appropriately Scoped Conclusion

> PC-A currently has `192.168.10.42/16` instead of the standard `/24` subnet. The routing table selects `192.168.0.0/16` on-link for `192.168.20.80`, so PC-A sends ARP directly for the remote destination instead of forwarding to next hop `192.168.10.1`. The prefix configuration source (DHCP/static/VPN) must be verified before applying an approved change. There is currently no evidence implicating DNS or a firewall for this flow.

## 7. Walkthrough Scenario B: Wrong or Unselected Default Gateway

### 7.1. Facts

PC-B:

~~~text
Interface: Ethernet0
IPv4:      192.168.10.52/24
Gateway configured: 192.168.10.254
Expected router R1: 192.168.10.1
Same-LAN host: 192.168.10.80
Off-LAN target: 192.168.20.80
~~~

- PC-B can reach `192.168.10.80`.
- DNS can resolve hostnames via an on-link resolver.
- All destinations on other networks time out.
- Route lookup for `192.168.20.80` selects `via 192.168.10.254`.

### 7.2. Evidence Matrix Separating Three Possibilities

| Observation | Suggests | Next check |
| --- | --- | --- |
| No `0.0.0.0/0` present | Missing default route | Verify routing table, interface, VPN/policy |
| Default via `192.168.10.254`, neighbor FAILED | Wrong gateway IP, L2/VLAN/ARP issue | ARP/capture, DHCP/static config source |
| Neighbor `.254` has MAC and responds to ping | A router is responding | Forwarding policy, return route, NAT, firewall |
| Default via `.1` but remote still fails | Likely failure beyond the gateway | Gateway routes, ACL/NAT, remote route/return path |
| Default `.1` present, `/24` route via VPN wins | Specific route override | Longest-prefix match, policy tables |
| Ethernet and Wi-Fi have two defaults | Incorrect route/metric/source selection | `route get` to exact IP and interface |

### 7.3. The Gateway Must Be Reachable via Next-Hop Resolution

In a standard Ethernet IPv4 setup, the default gateway should be an **on-link next hop** so the host can resolve its MAC address. However, some operating systems allow **on-link host routes, point-to-point tunnels, or gateway configurations outside the host's prefix** using special semantics. Do not conclude a configuration is broken solely from "gateway is not in the `/24`" if the interface/route has special characteristics; for the standard LAN in this lesson, it is a strong signal to cross-check.

### 7.4. Distinguishing a Wrong Gateway from a Gateway Not Forwarding

If the host successfully ARPs `192.168.10.1`, a SYN/ICMP packet leaves the NIC addressed to R1's MAC, and the gateway receives the IP packet, then **the host's prefix and route may already be correct**. The remaining failure could lie in R1's ACLs, routing, NAT, provider, firewall, or return path. Do not modify the host's IP/prefix when evidence shows the next hop is right.

### 7.5. Do Not Use Gateway Ping as the Sole Criterion

A router may disable or rate-limit ICMP Echo; a failed gateway ping does not prove MAC resolution or forwarding failed. A short trace capturing ARP for the gateway, IP packets addressed to the gateway's MAC, and gateway-side captures/logs can be far more decisive, within authorized scope and controlled impact.

## 8. Six-Layer Localization Procedure Before Modifying Configuration

Follow each layer in order to avoid confusing DNS with routing:

| Layer | Question | Primary evidence |
| --- | --- | --- |
| 1. Link | Is the interface connected/up on the right SSID/VLAN? | OS adapter status, switch/AP logs if available |
| 2. Addressing | Do IP/prefix/lease/source match the designed subnet? | IP config, DHCP lease/options, duplicate address events |
| 3. Route | Is the destination treated as on-link or via which next hop? | Route lookup **to the failing IP** |
| 4. Neighbor | Does the host ARP the destination IP or gateway IP; is a MAC resolved? | ARP/neighbor table + bounded capture |
| 5. Forward/reply | Do packets reach the router, and do router route/NAT/ACL allow forward and reply? | Gateway logs/PCAP/routes, client capture |
| 6. Name/application | Are DNS, TCP, TLS, HTTP/gRPC working once the IP path is valid? | Resolver result, socket connect, TLS/app logs |

**Rule to avoid misdirection:** if an application fails by hostname, first record the **actual resolved IP**, then check the route to **that IP**. A hostname with multiple A/AAAA records, proxies, or split DNS can direct the app to a different IP than the one you manually ping. If only the IP route is broken, do not change DNS as your first fix.

## 9. Linux Diagnostics Practice: Observe First, Conclude Later

On Linux, the `iproute2` suite exposes address, route, policy, and neighbor state. All commands below are primarily **read-only**, but must be run in **the exact host/network namespace** running the failing application; inspecting from a debug Pod or a separate SSH bastion does not represent the source host.

### 9.1. Collecting a Baseline Without Altering Network State

~~~bash
# Record UTC timestamp before comparing multiple devices.
date -u '+%Y-%m-%dT%H:%M:%SZ'

# Link and IPv4 addresses with CIDR.
ip -br link
ip -4 -br addr

# All IPv4 routes in the main table / common context.
ip -4 route show table main

# Policy routing rules: critical when VPN/VRF/multi-homing exist.
ip -4 rule show

# Neighbor/ARP table:
ip -4 neigh show
~~~

Abbreviated example output for PC-A misconfigured with `/16`:

~~~text
$ ip -4 -br addr
eth0 UP 192.168.10.42/16

$ ip -4 route show table main
default via 192.168.10.1 dev eth0
192.168.0.0/16 dev eth0 proto kernel scope link src 192.168.10.42
~~~

An interface can show `UP` while **carrier is DOWN**; both states must be read from the right OS/driver fields. If the app runs inside a container, `eth0` in the container is not the host's `eth0`.

### 9.2. Core Command: Route Lookup to the Exact IP

~~~bash
# Destination on the same LAN by design:
ip -4 route get 192.168.10.80

# Destination in a remote subnet:
ip -4 route get 192.168.20.80

# Authorized test IP; replace with an actual IP when running:
ip -4 route get 203.0.113.20

# If the application binds a specific source IP:
ip -4 route get 192.168.20.80 from 192.168.10.42
~~~

If the system returns `192.168.20.80 dev eth0 src 192.168.10.42` with no `via` next hop, the host is choosing an **on-link path** for that destination. If the output shows `via 192.168.10.1 dev eth0`, traffic is routed through the gateway. This is a **route decision**—it does not prove next-hop MAC resolution or packet forwarding.

Do not run `ip route get` from router R1 to infer PC-A's routing. `ip route get` has semantics specific to tables/marks, VRFs, source addresses, and kernel versions; for applications using socket marks or VRFs, analyze within that exact context.

### 9.3. Distinguishing Gateway vs. Destination Neighbor Entries

~~~bash
# May have no entry yet if no traffic has been sent.
ip -4 neigh show dev eth0

# Filter entries by IP if supported by the tool:
ip -4 neigh show to 192.168.10.1 dev eth0
ip -4 neigh show to 192.168.20.80 dev eth0
~~~

If PC-A is misconfigured with `/16`, you may see `192.168.20.80 INCOMPLETE/FAILED` because the host attempted to ARP the remote destination. If configured properly with `/24`, on a normal link the host ARPs `192.168.10.1` as its next hop. Note that `STALE` is not by itself an error; an empty entry may mean no traffic was sent, the cache expired, Proxy ARP is in use, or another route was selected.

### 9.4. Small Active Probes

~~~bash
# In lab / authorized targets; bound packet count and deadline.
ping -n -c 2 -W 2 192.168.10.80
ping -n -c 2 -W 2 192.168.10.1
ping -n -c 2 -W 2 192.168.20.80

# Trace to an authorized target, bounding TTL/hops.
# Syntax and behavior vary across traceroute implementations.
traceroute -n -m 8 -w 1 192.168.20.80

# If tracepath is available:
tracepath -n 192.168.20.80
~~~

**Do not treat a failed ping as L3 packet loss if ICMP is blocked.** If ARP `FAILED` for the gateway after probing and no reply arrives on the right LAN, prioritize L2/neighbor/gateway IP checks. If ARP succeeds but gateway ping times out, inspect ICMP policy and data-plane forwarding before declaring the gateway dead.

### 9.5. Multiple Routing Tables or VRFs

~~~bash
# Inspect policy rules and named routing tables:
ip -4 rule show
ip -4 route show table all

# If VRFs are known on the system, inspect interface/VRF mappings:
ip -d link show type vrf
~~~

`table all` can be very long and expose topology; ensure proper authorization and redact before pasting into tickets. When an application runs inside a specific VRF or network namespace, `ip route get` in the default shell may not represent it. Do not hastily change metrics or the default gateway if a policy rule directs that flow into a separate routing table.

### 9.6. Inspecting DHCP / NetworkManager Read-Only

~~~bash
# Only when NetworkManager/nmcli is present:
nmcli -f GENERAL,IP4 device show eth0

# Read current DNS/resolver; not proof of correct routing:
cat /etc/resolv.conf
resolvectl status
~~~

`resolvectl` may not be installed or the system may not use `systemd-resolved`. Interface name `eth0` is only illustrative; real systems may use `enp3s0`, `ens160`, bridges, bonds, VLANs, or `veth`.

### 9.7. Operations That Are **Not** Read-Only Observations

`ip addr add/del`, `ip route add/replace/del`, `nmcli connection modify/up`, `dhclient -r`, and `ip neigh flush` alter network state, can drop SSH sessions, and destroy evidence. **Do not run them** on production just because a route lookup looked wrong; preserve current state and verify owner and rollback first.

## 10. Windows Diagnostics Practice: IPv4 PrefixLength and `route print`

Windows uses equivalent concepts, though output and metrics differ from Linux. A host may have Wi-Fi, Ethernet, VPN adapters, Hyper-V/WSL virtual adapters, and competing default routes. In PowerShell, prioritize checking **InterfaceAlias, InterfaceIndex, PrefixLength, and NextHop** rather than relying on the Wi-Fi "Connected" icon.

### 10.1. Basic Inspection Commands

~~~powershell
# Inspect address/gateway/DHCP/DNS across interfaces:
ipconfig /all

# IPv4 address/prefix:
Get-NetIPAddress -AddressFamily IPv4 |
  Select-Object InterfaceAlias,InterfaceIndex,IPAddress,PrefixLength,AddressState

# IPv4 routes (including default 0.0.0.0/0):
Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric

# Traditional route output:
route print -4
~~~

`ipconfig /all` displays **Subnet Mask** in dotted decimal (`255.255.0.0`) whereas `Get-NetIPAddress` reports `PrefixLength` (`16`). These values must match on **the selected adapter**—do not compare a mask from a VPN adapter against `Ethernet0`.

### 10.2. Route Selected for a Destination

~~~powershell
# If supported by the OS / NetTCPIP module version:
Find-NetRoute -RemoteIPAddress 192.168.20.80

# Another destination on the same host:
Find-NetRoute -RemoteIPAddress 192.168.10.80
~~~

`Find-NetRoute` shows how Windows predicts route/source selection under specific conditions. If the cmdlet is unavailable, inspect `route print -4` combined with longest-prefix match, interface metrics, and adapter details. Do not read only the `0.0.0.0/0` row while overlooking a more specific `/16` or `/24` route.

### 10.3. Neighbor / ARP on Windows

~~~powershell
# OS neighbor cache:
Get-NetNeighbor -AddressFamily IPv4 |
  Select-Object InterfaceAlias,IPAddress,LinkLayerAddress,State

# Familiar CLI tool:
arp -a
~~~

If the configured gateway is `192.168.10.254` and the ARP entry for `.254` is unreachable/incomplete, verify it on **the right adapter/VLAN** within the same test window. A resolved MAC still does not prove the router forwards packets.

### 10.4. TCP Testing to Avoid Depending on ICMP

~~~powershell
# Only when a TCP service exists on that port and testing is authorized:
Test-NetConnection -ComputerName 192.168.20.80 -Port 443 -InformationLevel Detailed

# Bounded path trace:
tracert -d -h 8 192.168.20.80
~~~

`TcpTestSucceeded=True` confirms a TCP connect succeeded along **that test's path**; it does not prove DNS, TLS, or HTTP success. `tracert` on Windows uses ICMP TTL-expired/Echo by default, so firewalls may cause intermediate hops to time out even when application traffic works.

### 10.5. Multiple Default Gateways on Windows

A PC with `Ethernet0` and `Wi-Fi` may receive two default routes. Windows route selection also accounts for **effective metric / interface metric and address selection**. Inspect:

~~~powershell
Get-NetIPInterface -AddressFamily IPv4 |
  Select-Object InterfaceAlias,InterfaceIndex,AutomaticMetric,InterfaceMetric,ConnectionState
~~~

Reading `RouteMetric` alone without `InterfaceMetric` can misidentify the preferred interface. A VPN client may inject specific routes or a full-tunnel default. Identify **the real destination**, source IP / app binding, and route decision at failure time.

### 10.6. Do Not "Fix" by Resetting Configuration Before Saving Baseline

`netsh interface ipv4 set address`, `New-NetRoute`, `Remove-NetRoute`, `ipconfig /release`, `ipconfig /renew`, or disabling/enabling adapters are state changes that can disconnect the user or drop a remote support session. Perform them only under an approved change plan, never as read-only checks.

## 11. macOS and BSD: Inspecting Interfaces, Routes, and ARP with Different Syntax

macOS typically uses `en0`/`en1` interfaces, `utunX` virtual interfaces for VPNs, and a prioritized network service order. The example commands below should be adjusted to the macOS/BSD version; GNU/Linux flags such as `ip -4 route get` **cannot be used verbatim** on macOS.

~~~bash
# Read link and addresses (replace en0 with the actual interface):
ifconfig en0

# IPv4 routes:
netstat -rn -f inet

# Route selected to a destination:
route -n get 192.168.20.80

# IPv4 ARP/neighbor table:
arp -an

# Inspect DNS resolver contexts without altering routes:
scutil --dns

# Map service names to physical interfaces:
networksetup -listallhardwareports
~~~

### 11.1. Which Fields Matter?

When running `route -n get 192.168.20.80`, examine `gateway`, `interface`, `flags`, and the corresponding route attributes. If the machine has `/16` and treats `192.168.20.80` as on-link, output may point directly out the interface instead of via R1; if a default via `192.168.10.1` applies, output should show that next hop.

### 11.2. macOS VPN Routes and Service Order

macOS can route via `utun` (VPN), Ethernet, or Wi-Fi depending on the routing table and policy. Do not infer from service order alone that every destination uses the same interface; check the route for the specific IP. `scutil --dns` reflects DNS contexts and **does not** prove the default gateway is right.

### 11.3. Do Not Rely Arbitrarily on Ping to Prove ARP Failure

Some gateways drop ICMP; route and ARP evidence carries more weight. If macOS shows a stale neighbor entry and remote pings time out, check IP/prefix, route, and next hop before asking the user to flush ARP or reset network services.

## 12. DHCP and Static Configuration: Tracing **Why** the Prefix or Gateway Is Wrong

A displayed IP address does not reveal **where it came from**. A host may get its configuration from DHCPv4, static IP settings, IPv4 link-local fallback (APIPA), a VPN profile, container/`cloud-init` provisioning, or an endpoint management agent.

### 12.1. DHCPv4 Delivers More Than an IP Address

In DHCPv4:

- **Option 1 (Subnet Mask)** specifies the IPv4 mask.
- **Option 3 (Router)** typically lists default routers.
- **Option 6 (DNS Servers)** provides DNS resolvers; distinct from the gateway.
- **Options 15/119** relate to domain name / search list depending on client support.
- **Option 121 (Classless Static Routes)** can install specific routes depending on the client; interaction with Option 3 / route policy depends on implementation.

Thus DHCP can hand out the **right IP with the wrong subnet mask**, or the right mask with **the wrong router option**. Do not assume every DHCP fault is DNS Option 6.

### 12.2. Configuration Source Audit Table

| Situation | Read-only check | Proposed next step after verification |
| --- | --- | --- |
| DHCP delivers `/16` instead of `/24` | Lease options, DHCP server scope, relay/VLAN, client config | Fix allocation source via owner; canary renew |
| DHCP delivers gateway `.254` instead of `.1` | Option 3, relay/server scope, routing design | Verify intended gateway then update DHCP |
| Host has incorrect static IP | Adapter/network profile, config management, change history | Fix static config with backup/rollback |
| Two DHCP servers reply differently | DHCP server ID/lease logs, subnet scope, timestamps | Investigate rogue/misconfigured DHCP per procedure |
| VPN overrides route | VPN profile, route table before/after connect | Review split/full tunnel, metrics, and policy |
| Host self-assigns `169.254.x.y` | DHCP acquisition failure or fallback | Check DHCP Discover/Offer/reachability; do not immediately blame gateway |

### 12.3. Old DHCP Leases Can Retain Faults Already Fixed on the Server

After a DHCP scope is corrected, clients may keep their old lease until renewal or profile refresh. Always compare the **actual lease/IP config on the host** against the **desired server configuration** at incident time. Never promise all hosts will switch immediately upon updating the scope. Renewing or disabling an adapter mutates state and can drop SSH/VPN.

### 12.4. Router Option Does Not Guarantee the Router Is Alive

DHCP Option 3 returning `192.168.10.1` is only the **configured next hop**; it does not prove `.1` has a valid MAC, forwarding, or NAT. You still need neighbor/capture/gateway logs; a shut-down router or misconfigured VLAN ACL will break connectivity even when DHCP settings are valid.

### 12.5. "Having `169.254.x.y`" Does Not Mean Having a Usable Internet IP

IPv4 link-local `169.254.0.0/16` is used when a client fails to obtain a regular IPv4 address and the OS falls back; it is intended only for link-local communication within that segment. If a host expected `192.168.10.42/24` and instead holds `169.254.x.y`, investigate **DHCP, VLAN/SSID, switchport, and Wi-Fi isolation**—do not simply configure default gateway `.1` on a link-local address.

## 13. Multi-NIC, VPN, Split Tunnel, and Policy Routing

A laptop with Ethernet, Wi-Fi, and VPN may display a valid default gateway while traffic still takes the wrong path due to **more specific routes, route metrics, source address selection, or policy rules**.

### 13.1. Example: VPN Overriding the Route to an Internal Subnet

~~~text
Ethernet0:
  192.168.10.42/24
  default via 192.168.10.1

VPN tun0:
  10.8.0.9/32
  route 192.168.20.0/24 via VPN

Destination:
  192.168.20.80
~~~

The `192.168.20.0/24` route over the VPN beats `0.0.0.0/0` over Ethernet, **even though Ethernet's default gateway is correct**. If `192.168.20.0/24` is supposed to route via R1, this is a route policy / VPN conflict rather than simply a "wrong default gateway."

### 13.2. Overlapping Private CIDRs

An office `192.168.10.42/24` address can overlap with a home, VPN, or cloud subnet. A laptop may receive two `192.168.10.0/24` networks on different interfaces; route metrics and policy make interface selection hard to predict. Widening the subnet mask to `/16` is **not** a safe solution to overlap, because it causes the host to ARP mistakenly for even more destinations.

### 13.3. Split DNS and Split Routing Must Be Checked Independently

DNS may return **private IP `10.80.2.20`** for `api.internal.example.test`, yet the route to `10.80.2.20` goes out the Internet default gateway instead of the VPN. Conversely, the VPN route may be right while DNS returns a public endpoint, sending requests outside the VPN. Always record **the actual DNS answer + route lookup to that answer + source application**.

### 13.4. Route Cache and Active Connections

The routing table after a VPN disconnects does not necessarily describe the path used by **an already established TCP socket** or the state of a network stack/proxy. For intermittent issues, pin exact timestamps: when requests started, interfaces went up/down, DHCP renewed, VPN connected/disconnected, and routes changed. Do not assume a snapshot taken 10 minutes later matches the routes at failure time.

### 13.5. Source Interface Issues

If a host holds both `192.168.10.42` and `10.8.0.9`, an application may bind `10.8.0.9` for an Internet flow or vice versa; return routing and firewalls may treat them differently. Investigate the actual local socket IP and OS route selection, not only the destination.

## 14. IPv6: Prefix and Default Router Differ from IPv4 ARP

IPv6 also performs prefix and route selection, but neighbor discovery uses **ICMPv6 Neighbor Solicitation/Advertisement**, not ARP. The default router is often learned via **Router Advertisement (RA)**, which may install a **link-local IPv6 address** such as `fe80::1` as next hop paired with an interface scope.

~~~text
IPv6 host:
  2001:db8:10:1::42/64
  default via fe80::1 dev eth0

IPv6 remote:
  2001:db8:20:1::80

Expected:
  route lookup -> default via fe80::1%eth0
  Neighbor Solicitation for fe80::1 (not ARP)
~~~

Addresses in `2001:db8::/32` are reserved for **documentation**, not live Internet targets to probe. `/64` is standard for SLAAC LANs, but it is not a universal rule that "every IPv6 interface is always `/64`": P2P links, tunnels, host routes, and cloud designs may differ.

### 14.1. Linux IPv6 Read-Only Checks

~~~bash
ip -6 -br addr
ip -6 route show table main
ip -6 rule show
ip -6 route get 2001:db8:20:1::80
ip -6 neigh show
~~~

The IPv6 default next hop is normally link-local `fe80::...`, which often requires an interface scope. Do not conclude the gateway is wrong because the link-local address is outside `2001:db8:10:1::/64`; that is normal IPv6 behavior.

### 14.2. IPv6 Router Advertisement and DHCPv6

RAs provide default-router information and Prefix Information Options; standard DHCPv6 **is not a default-gateway source equivalent to DHCPv4 Option 3**. A network with valid DHCPv6 addresses and DNS but missing RAs/default routes may communicate on-link while failing externally. Do not apply the "change IPv4 mask to `/24`" fix to an IPv6-only failure.

### 14.3. IPv4 Success Does Not Guarantee IPv6 Success

When a hostname has both A and AAAA records, clients may prefer or race IPv6 depending on the library. Having a valid IPv4 address and IPv4 default gateway does not guarantee IPv6 routing, RAs, or NDP work. Analyze each address family and the actual remote IP separately.

### 14.4. Do Not Block ICMPv6 Indiscriminately

Neighbor Discovery and Packet Too Big rely on ICMPv6 to keep IPv6 operational. Blocking all ICMPv6 under the assumption that it is just nonessential ping can break NDP and PMTUD. Any adjustments to ACLs, RA Guard, or NDP inspection require owner and security review.

## 15. VLANs, Switches, and Wi-Fi: L2 Faults That Mimic Prefix/Gateway Errors

A host with the right IP/prefix placed on the wrong VLAN, restricted by Wi-Fi client isolation, or blocked by a switchport ACL may fail to ARP its gateway. This differs from **the host choosing the wrong IP to ARP due to an incorrect prefix**, even though both produce lost connectivity.

### 15.1. Three States to Distinguish

| Host observation | Primary candidate | Next check |
| --- | --- | --- |
| ARPs `192.168.20.80` even though destination is behind router | `/16` prefix, on-link host route, or Proxy ARP | Route lookup, prefix, intended topology |
| ARPs gateway `192.168.10.1`, no reply | Gateway lacks L2 reachability, VLAN/port isolation, wrong gateway | ARP capture, switchport/VLAN, router LAN status |
| ARPs gateway, gets MAC, IP packets leave host | Host route/neighbor largely working | Gateway forwarding/NAT/firewall/return path |

### 15.2. DHCP Assigned from the Wrong VLAN

A device joining a "Guest" SSID might receive `192.168.50.20/24` with gateway `192.168.50.1` when corporate policy expects SSID/VLAN 10. This is not necessarily a **prefix error**: the host may be configured **correctly for the Guest VLAN**, while the user is in the wrong network access context. Check SSID, 802.1X/auth profile, VLAN assignment, and switch/AP logs if authorized.

### 15.3. Right Gateway IP with an ARP Conflict

If two devices use `192.168.10.1` contrary to design, the ARP/neighbor entry can flap between MAC addresses, causing intermittent failures. Do not assume every MAC change is a conflict: VRRP/HSRP failovers and legitimate MAC moves happen. Check switch MAC tables, gateway HA timelines, gratuitous ARP logs, and the authoritative design source.

### 15.4. The Return Path Can Be Broken Even with a Valid Next Hop

PC-A sends packets cleanly to R1 and R1 forwards to the remote subnet; however, remote host `192.168.20.80` has an **incorrect default gateway**, preventing replies from returning. That is a **destination-side** gateway error, not a source error. To diagnose thoroughly, check routing at both endpoints or capture at both sides across hops.

## 16. Packet Capture: Confirming ARP to Destination vs. Gateway

Packet capture is most valuable when distinguishing **on-link** from **routed** decisions, or when route output looks healthy yet neighbor resolution or forwarding still fails.

### 16.1. Bounded Capture on Linux

~~~bash
# Right source interface, authorized access, 10 seconds or 100 packets.
# Lab ARP and ICMP; narrow filter to protect sensitive data.
sudo timeout -s INT 10 tcpdump -ni eth0 -nn -c 100 -s 128 \
  'arp or (icmp and (host 192.168.10.1 or host 192.168.20.80))'
~~~

For authorized application TCP traffic:

~~~bash
# Restrict to the exact lab backend IP and TCP port:
sudo timeout -s INT 10 tcpdump -ni eth0 -nn -c 100 -s 128 \
  'tcp and host 192.168.20.80 and port 443'
~~~

`timeout` syntax is GNU/Linux-specific and not present identically on every macOS/BSD system; on Windows, use approved capture tools such as Wireshark or `pktmon` with explicit time and scope limits. Never capture on shared multi-tenant interfaces without authorization.

### 16.2. Read the ARP Question Before Jumping to Conclusions

Example trace with a wrong prefix:

~~~text
00.000 ARP Request: Who has 192.168.20.80? Tell 192.168.10.42
01.002 ARP Request: Who has 192.168.20.80? Tell 192.168.10.42
02.018 ARP Request: Who has 192.168.20.80? Tell 192.168.10.42
(no ARP reply)
~~~

Whereas with the expected `/24` configuration:

~~~text
00.000 ARP Request: Who has 192.168.10.1? Tell 192.168.10.42
00.001 ARP Reply: 192.168.10.1 is-at aa:bb:cc:dd:ee:01
00.002 IP 192.168.10.42 > 192.168.20.80: ICMP echo request
       Ethernet dst=aa:bb:cc:dd:ee:01 (MAC of router R1)
~~~

These examples are **illustrative**; exact ARP retry intervals and caching vary by OS and timing. If the neighbor cache already holds the MAC, sending a packet will not necessarily emit a new ARP request. Pair `ip neigh` with capture and route lookup rather than concluding from a negative trace alone.

### 16.3. An ARP Reply Does Not Guarantee IP Forwarding

If PC-A successfully ARPs R1, the next question is whether the gateway receives the **IP packet destined for the remote network** and routes it onward. If the source capture shows packets sent to R1's MAC while R1's ingress interface sees no IP packet, check capture quality, VLANs, and L2 security. If R1 receives the packet but does not forward it, inspect gateway routing, ACLs, NAT, and VRFs; do not alter the host mask once the next hop is verified.

### 16.4. Two-Point Capture to Separate Host Faults from Gateway Faults

| Source capture | Gateway LAN capture | Gateway WAN / next capture | Primary diagnosis |
| --- | --- | --- | --- |
| ARPs remote IP, no reply | Only ARP broadcast, no remote IP packet | No IP packet | Host prefix / on-link route |
| ARPs gateway, no reply | No gateway ARP reply seen | No IP forwarding | L2/VLAN/gateway IP/capture |
| IP packet to gateway MAC | IP packet arrives at R1 | No forwarded packet | R1 routing/ACL/NAT/state |
| IP packet leaves R1 WAN | Packet seen | Packet continues, no reply seen | Remote/return path/next hop |
| Reply reaches gateway, not source | R1 sees return packet | Reply seen on WAN | Reverse route/ACL/ARP on LAN |

**A PCAP missing a packet is not automatically network packet loss.** NIC drops, mirror/SPAN oversubscription, wrong interface, capture filters, `snaplen`, offloads, and capture tooling can cause missing or altered records. Record drops, duration, interface, BPF filter, and clock alignment before blaming any hop.

### 16.5. Do Not Flush the Neighbor Table Just to Produce a "Clean" Trace

`ip neigh flush`, `arp -d`, or restarting the network adapter wipes cached state and can briefly disrupt active sessions. To observe neighbor resolution, send only a **single authorized probe** and capture state/counters rather than flushing production neighbor tables to force ARP.

## 17. Do Not Confuse Routing Config with DNS, Firewall, NAT, or Proxy

A host reporting "no internet" may actually suffer from DNS, TCP connect, TLS, HTTP proxy, firewall, or destination server failures. A prefix or default gateway fault must be verified through **routing decisions and neighbor paths**, not merely a browser failing to load a page.

### 17.1. Low-Impact Test Order

In the lab, proceed in this sequence:

1. Read **IP, PrefixLength, adapter, gateway, and routes** (sending no traffic).
2. Record the **actual destination IP** the application targets; if starting from a hostname, measure DNS resolution separately.
3. Check route selection to a **same-LAN IP** and an **off-LAN IP**; see whether each is on-link or via gateway.
4. Inspect neighbor state, then send a **bounded** ping/TCP probe if needed.
5. If the host chooses the right next hop but the app still fails, check gateway-side routing/ACL/NAT and the return path.
6. Once TCP succeeds, check TLS SNI/certificates/HTTP status or proxy behavior.

### 17.2. "What It Proves / What It Does Not Prove" by Tool

| Measurement | Proves under valid conditions | Does not prove |
| --- | --- | --- |
| `ip addr` / `Get-NetIPAddress` | Configured IP/prefix | Remote destination is reachable |
| `ip route get` / `Find-NetRoute` | Predicted route/source/interface selection | Next-hop L2 MAC is resolved |
| `ip neigh` / `arp -a` | Neighbor cache at snapshot time | Forwarding and return path work |
| Ping same-LAN peer | One ICMP flow to peer (if replying) | Default route is valid |
| Ping gateway | Gateway interface ICMP reachability (if replying) | Router NAT/firewall/Internet works |
| Ping off-LAN IP | One ICMP flow to destination (if replying) | DNS/TLS/HTTP work |
| `dig` / `nslookup` | DNS resolver returned data for that query | IPv4 routing to that IP works |
| `traceroute` / `tracert` | Some hops return TTL-expired/responses | Silent hops are dropping packets |
| `curl` / `Test-NetConnection` | TCP/HTTP status for that test client/path | Production JVM/app/proxy behaves identically |
| Gateway firewall/flow log `ACCEPT` | Policy verdict at that specific point | Backend actually replied |

### 17.3. Incorrect DNS Can Coexist with an Incorrect Prefix

A host with `192.168.10.42/16` may still resolve `api.internal.example.test` via an on-link DNS server at `192.168.10.53`, and then fail while ARPing the backend IP `192.168.20.80`. **Successful DNS cannot rescue a broken route.** Conversely, if the DNS server sits outside `/24`, a `/16` prefix causes the host to ARP the remote DNS server directly and fail lookups as well; in that case DNS failure is a **symptom** of the wrong prefix.

### 17.4. Correct Gateway While Policy Blocks ICMP

If the route to `192.168.20.80` goes cleanly via `192.168.10.1`, the gateway neighbor is `REACHABLE`, and application TCP/443 succeeds while pings time out, ICMP may simply be blocked by firewall/security policy. Never change the gateway when **the application service is already reachable**. Investigate ICMP only if monitoring or business requirements depend on it.

### 17.5. NAT Is a Gateway/Edge Function, Not Replaced by Host Prefix

If PC-A routes to R1 properly, yet IP packets hit the WAN with private source `192.168.10.42` where the external path expects NAT, the fault may lie in **NAT, firewall, or ISP routing** on the gateway. Changing PC-A's mask from `/24` to `/16` does not create NAT. Proving this requires pre/post-NAT tuples or WAN flow logs along with the return path.

### 17.6. HTTP Proxies Can Make Direct IP Tests Differ from Browsers

A browser using a proxy opens TCP to `proxy.corp.example.test:3128` rather than directly to the service hostname. In that case, check the route to **the proxy IP**, proxy DNS/`CONNECT` logs, and upstream routing from the proxy. Differences between `curl --noproxy` and a proxied browser do not automatically mean the host route is broken. Record the actual socket remote IP.

### 17.7. A Host Firewall Can Block Connections Despite Valid Routing

A host may have valid routing/gateway and a resolved gateway MAC, yet a local firewall drops outbound TCP/53 DNS or inbound replies. Only move to firewall logs/policies after routing, neighbor state, and packet evidence rule out prefix/gateway faults. Never disable the entire firewall on production "to rule it out."

## 18. Ten-Step Runbook: A Reusable Investigation Path

This runbook starts at the **failing source host**. If the machine has multiple NICs/VPNs or only one app fails, always use the exact **source address, interface, network namespace, and destination IP:port** of that application.

### Step 1 — Record Symptom and Scope

Record the hostname/IP/port/protocol, verbatim error (DNS timeout, no route, connect timeout, HTTP 503, etc.), UTC timestamp, affected users/devices, start time, and whether it followed a Wi-Fi roam, VPN connect, DHCP renew, image deploy, or network change.

### Step 2 — Collect L1/L2 State

Read adapter link state, carrier, SSID/BSSID/VLAN if available, IPv4/IPv6 addresses, DHCP/static source, and interface identity. Do not toggle the adapter off/on. If the link is down, troubleshoot cabling, Wi-Fi, AP, or switchport before blaming routing.

### Step 3 — Calculate Expected and Observed Subnets

From the **source host's** IP/prefix, compute the network and on-link range and compare against the confirmed LAN design. Never assume the prefix is right simply because two hosts share the first three octets. For `/23`, `/26`, or `/27`, compute using a bitwise mask or block size.

### Step 4 — Inspect the Full Routing Table

Read connected routes, default routes, host routes, static routes, DHCP classless routes, VPN/VRF/policy rules, and metrics. Determine whether multiple default gateways or a more specific route override the gateway.

### Step 5 — Look Up Routes for Two Control Destinations

Pick (a) an authorized host on the same real subnet, and (b) an IP on a remote subnet known to route via R1. Record the route, source, and next hop for each. If the remote IP is marked on-link, suspect an **overly broad prefix**; if the same-LAN peer is sent via the gateway, suspect an **overly narrow prefix / missing on-link route**.

### Step 6 — Check ARP/Neighbor for the Right Target

Inspect neighbor entries for both the gateway IP and remote IP, sending only a small probe if needed. ARP for an off-LAN destination suggests an incorrect on-link route; ARP for the gateway with no reply suggests gateway/L2/VLAN; gateway ARP replies while flows still fail points toward forwarding.

### Step 7 — Correlate a Packet on Source and Gateway

If authorized, take a brief capture of ARP/ICMP/TCP filtered to the right interface. If the source never emits IP packets to the gateway's MAC and only broadcasts ARP for the remote IP, focus on host prefix/routing. If packets reach R1, inspect R1 routing, ACLs, NAT, forwarding, and the return path.

### Step 8 — Identify the Source of Misconfiguration

Was it DHCP Option 1/3/121, a static profile, VPN pushed routes, a duplicate DHCP server, `cloud-init`, MDM, or an operator edit? Capture lease/config snapshots/logs from the relevant timeframe. Do not mask the symptom by slipping in an undocumented host route without an owner.

### Step 9 — Verify Upper Layers After the IP Path Is Valid

Once the host selects the right next hop and basic forwarding/return paths have evidence, test DNS using the real resolver, TCP to the exact IP:port, TLS/SNI/certs, HTTP/gRPC status, and proxy settings. Note test limits; avoid claiming "the network is 100% healthy" from a single response.

### Step 10 — Report and Remediate Under Change Control

Document Observed/Configured/Hypothesis, impact, evidence for the failing hop, and unknowns. Fix **at the configuration source** (DHCP scope, static profile, route/VPN policy) after owner/approval sign-off; canary on a single host with an alternate support path, back up config, prepare rollback, and run before/after validation. Remote sessions can drop when changing a default gateway; ensure out-of-band access.

## 19. Eighteen Diagnostic Scenarios with Solutions

### Scenario A — `/16` Instead of `/24`, Remote Subnet Treated as On-Link

**Facts:** PC `192.168.10.42/16`, gateway `192.168.10.1`, destination `192.168.20.80` on a subnet behind R1. Route lookup returns connected `192.168.0.0/16`; the PC ARPs for `192.168.20.80`.

**Analysis:** The overly broad prefix makes `/16` beat `/0`. The host tries to resolve the remote destination's MAC instead of the gateway's MAC, so it may never send a TCP SYN to the router. Check the DHCP/static prefix source; do not modify DNS or change the gateway by guesswork.

### Scenario B — `/26` Instead of `/24`, Same-VLAN Host Treated as Remote

**Facts:** PC `192.168.10.42/26`, router `.1`, peer `192.168.10.80` on the same VLAN designed as `/24`. Route to `.80` goes via router `.1`; peer `.20` stays on-link.

**Analysis:** The PC's `/26` block only spans `.0–.63`, so `.80` is treated as off-link. The router might **hairpin/forward/Proxy-ARP** traffic so some connections still succeed; do not assume total failure. The discrepancy between the route decision and network design proves the mask mismatch; inspect gateway forwarding and return routing to explain observed behavior.

### Scenario C — Missing Default Gateway, Local LAN Works

**Facts:** Host `192.168.10.42/24` can ping `.80`, but has no `0.0.0.0/0` route or specific route to `192.168.20.80`.

**Analysis:** The host has on-link connectivity but lacks a path to other networks. Do not blindly add `.1` out of habit; obtain the intended next hop from DHCP or the network owner, rule out VPN/policy routes, and remediate with approval.

### Scenario D — Wrong Default Gateway Within the Same Subnet

**Facts:** PC gateway `192.168.10.254`, R1 design `.1`; neighbor `.254` shows `FAILED` after an off-LAN TCP attempt.

**Analysis:** Strong basis to suspect a wrong gateway IP or an L2/VLAN without a `.254` device. Check DHCP Option 3, `route get`, an ARP trace, and switch/router logs. Do not conclude solely from a failed ping to `.254` since ICMP policy differs from ARP.

### Scenario E — Right Gateway, but ARP Receives No Reply

**Facts:** PC `192.168.10.42/24`, default via `.1`, repeated `ARP who-has .1` in capture with no reply from gateway; Wi-Fi shows strong signal.

**Analysis:** Route and prefix may be right; the issue lies at L2, VLAN/SSID isolation, gateway down, MAC filtering, or capture scope. Do not change `/24` to `/16`. Gather switch/AP VLAN state, router interface/ARP status, and broadcast-domain evidence.

### Scenario F — Router Answers ARP but Does Not Forward

**Facts:** PC routes via `.1`, neighbor `.1` is `REACHABLE`, Ethernet frames reach R1 with IP dst `192.168.20.80`; R1 shows no forwarded packet.

**Analysis:** The host next hop is selected and L2 works. Investigate R1 IP forwarding, VRFs, ACLs, route selection, NAT, and route policy; do not change the host gateway when evidence points to the router. First verify the gateway capture filter/collector is not dropping packets.

### Scenario G — Return Path on the Destination Host Is Wrong

**Facts:** PC-A sends properly through R1 and remote host `192.168.20.80` receives SYN; the target host has gateway `192.168.20.254`, which lacks a route back to `192.168.10.0/24`.

**Analysis:** **Return-path** failure; PC-A never receives SYN-ACK even though source routing is valid. Check the destination host's routes, neighbor state, stateful policies, and return packets on R1; do not blame PC-A's mask once source routing is proven.

### Scenario H — Wrong DHCP Option 1 While IP and Option 3 Look Right

**Facts:** DHCP assigns IP `192.168.10.42`, mask `255.255.0.0`, router `192.168.10.1`; designed scope is `/24`.

**Analysis:** An "apparently right" IP and gateway cannot override a wrong mask; the connected `/16` route beats the default for `192.168.20.0/24`. Inspect DHCP lease Option 1, relay/server scope, and fix at the provisioning source via a change plan.

### Scenario I — Wrong DHCP Option 3

**Facts:** Host receives `192.168.10.42/24` and router `192.168.10.254`; multiple clients in the same pool fail off-LAN while static `.1` clients work.

**Analysis:** Suspect a misconfigured DHCP router option or a rogue DHCP server. Verify server IDs, lease options, and intended router, grouping by lease/server/SSID. Do not force all clients to renew before fixing the scope and preparing rollback.

### Scenario J — Host Gets `169.254.x.y` After Losing DHCP

**Facts:** Laptop expects `192.168.10.0/24` but holds `169.254.21.9/16` with no valid DHCP lease.

**Analysis:** Investigate DHCP Discover/Offer, relay/VLAN, Wi-Fi isolation, and DHCP server availability. Adding gateway `192.168.10.1` onto an IPv4 link-local configuration is not a valid fix.

### Scenario K — Specific VPN Route Beats Ethernet Default

**Facts:** Ethernet default via `192.168.10.1`; VPN injects `192.168.20.0/24` over the tunnel. While VPN is connected, `.20` fails; disconnecting VPN restores access.

**Analysis:** Longest-prefix match makes `/24` over VPN beat `/0` on Ethernet. Investigate VPN policy/pushed routes and network overlap. Do not conclude the Ethernet default gateway is wrong just because `.20` times out; evaluate split tunneling with the security/network owner.

### Scenario L — Two Default Routes with Different Interface Metrics

**Facts:** Laptop has both Ethernet and Wi-Fi gateways; route lookup for an Internet IP picks Wi-Fi even though Ethernet is expected for corporate traffic.

**Analysis:** Depends on metrics, routing policy, and source selection. On Windows inspect `RouteMetric` alongside `InterfaceMetric`; on Linux inspect routes, rules, and source binding. Changing a single gateway IP will not help if interface priority keeps choosing the other interface.

### Scenario M — Mac Uses VPN `utun` for an Internal Destination

**Facts:** Mac `route -n get 192.168.20.80` selects `utun3`, whereas LAN R1 is the intended path; DNS also returns a private IP.

**Analysis:** Routing via VPN could be intentional profile design or a conflict; confirm the expected path with the owner. A private DNS record does not guarantee the LAN interface is chosen. Never delete VPN routes arbitrarily in production.

### Scenario N — Misreading `/23` Subnet Boundaries

**Facts:** Host `192.168.10.42/23`; the investigator assumes only `.10` is on-link. Host `192.168.11.90` actually shares `192.168.10.0/23`.

**Analysis:** `/23` spans both `.10` and `.11` in the third octet; ARPing `.11.90` directly is **correct** if they share L2 by design. Do not call an ARP wrong just because the third octet differs; calculate the bitwise subnet first.

### Scenario O — Gateway Outside Prefix with a Special On-Link Route

**Facts:** Host has `10.0.0.5/32`, default via `10.0.0.1` paired with a host/on-link route or point-to-point tunnel; connectivity works.

**Analysis:** Do not blindly apply the standard LAN rule "gateway must fall inside the assigned subnet" while overlooking `/32` and host routes in cloud/P2P setups. Read the entire routing table, interface flags, provider design, and actual neighbor/forwarding behavior. Do not change the mask to `/24` by assumption.

### Scenario P — IPv4 Works, IPv6 Lacks an RA Default Router

**Facts:** Host has IPv4 `192.168.10.42/24` and gateway `.1`, IPv4 HTTP works; it has an IPv6 SLAAC address but no IPv6 default route.

**Analysis:** IPv6-only fault; check Router Advertisements, ICMPv6/NDP, IPv6 policy/firewall, and the actual AAAA destination. DHCPv6 does not automatically provide an IPv6 default router like DHCPv4 Option 3. Do not modify the working IPv4 mask/gateway.

### Scenario Q — Browser via Proxy Succeeds, Direct `curl` Fails

**Facts:** Browser uses an HTTP `CONNECT` proxy on the LAN; CLI app connecting directly to an external IP times out. The proxy has an outbound route while the client lacks a default gateway.

**Analysis:** The browser only needs a route to the **on-link proxy IP**, and the proxy reaches the Internet on its behalf. The two tests are not equivalent. Check the actual TCP destination, proxy env/system config, and source route to the API IP; do not use browser success to prove the host's Internet default route works.

### Scenario R — Gateway IP Changes MAC During HA Failover

**Facts:** `192.168.10.1` changes MAC around a failover; some hosts experience brief timeouts until gratuitous ARP updates caches.

**Analysis:** Could be normal VRRP/HSRP behavior or an IP/ARP conflict. Verify router HA topology, virtual MAC/VIP, failover timeline, switch MAC learning, and neighbor caches. Do not jump to "rogue gateway" solely from a MAC change; do not mass-flush ARP before measuring.

## 20. Twenty Self-Assessment Exercises with Answers

Each exercise uses the lab diagram from Section 2 unless stated otherwise. When answering, state **the network address, selected route, next hop / ARP target, and discriminating check**, rather than simply writing "wrong mask."

### Exercise 1 — Calculate Network from `/24`

**Prompt:** A PC has `192.168.10.42/24`. What are the network address, broadcast address, and standard host range?

**Answer:** Network `192.168.10.0/24`, mask `255.255.255.0`, broadcast `192.168.10.255`, standard host range `192.168.10.1–192.168.10.254`. Reserved/service assignments depend on the actual environment.

### Exercise 2 — `/16` Prefix Instead of `/24`

**Prompt:** PC `192.168.10.42/16` wants to reach `192.168.20.80`, with gateway `192.168.10.1`. Assuming no more specific route, which IP does it ARP?

**Answer:** `192.168.20.80`, because `192.168.0.0/16` is an on-link route that beats default `/0`. The host will not automatically use gateway `.1` for that flow unless special policy/routes exist.

### Exercise 3 — `/26` Prefix: Calculate Block

**Prompt:** PC `192.168.10.42/26`. What are the network and broadcast addresses?

**Answer:** `/26` = `255.255.255.192`, block size 64; `.42` falls in `192.168.10.0/26`, broadcast `192.168.10.63`. Peer `192.168.10.80` is outside this `/26`.

### Exercise 4 — `/27` Prefix: Find Boundaries

**Prompt:** Which subnet does `192.168.10.42/27` belong to? Does it include `192.168.10.31`?

**Answer:** `/27` has a block size of 32 addresses; `.42` belongs to `192.168.10.32/27` (range `.32–.63`). `.31` is in the `.0–.31` block, so it is **not** in `.42`'s subnet.

### Exercise 5 — `/23` Prefix Spanning Two Octets

**Prompt:** Host `192.168.10.42/23`; is peer `192.168.11.90` on the same on-link network according to this prefix?

**Answer:** Yes: `192.168.10.0/23` spans `192.168.10.0–192.168.11.255`. However, "on-link by route" does not guarantee **the same physical VLAN** if the configuration violates the design; verify topology.

### Exercise 6 — Longest-Prefix Match

**Prompt:** A host has connected `192.168.0.0/16`, default `0.0.0.0/0` via `.1`, and route `192.168.20.0/24` via VPN. Where does destination `192.168.20.80` go?

**Answer:** Provided all routes live in the same valid routing table/policy context, `192.168.20.0/24` via VPN beats `/16` and `/0` because it has the longest prefix. This may be intended or a VPN conflict depending on design.

### Exercise 7 — Default Gateway Is Only a Fallback

**Prompt:** Host `192.168.10.42/24`, default via `192.168.10.1`, wants to reach `192.168.10.80`. Does it send the IP packet through `.1`?

**Answer:** Normally **no**; `192.168.10.80` belongs to on-link `192.168.10.0/24`. The host resolves `.80`'s MAC via neighbor discovery and sends directly. Special routes, Proxy ARP, or bridging policies can alter this.

### Exercise 8 — Missing Default Route

**Prompt:** `192.168.10.42/24` communicates fine on the LAN; its routing table contains only connected `192.168.10.0/24`. What happens when accessing `192.168.20.80` if no other routes exist?

**Answer:** With no matching route, the OS typically returns a no-route / network-unreachable error and never sends the flow to a router. Verify the expected gateway/static/VPN route rather than assuming the source IP is wrong.

### Exercise 9 — Gateway in Subnet That Does Not Exist

**Prompt:** A `/24` PC has default via `192.168.10.254` while the real router is `.1`, and neighbor `.254` is `FAILED`. What is the most discriminating next step?

**Answer:** Inspect DHCP Option 3 / static config, capture `ARP who-has .254`, and check switch/router LAN config. If `.254` is not provisioned as a router, this is a wrong next hop. No need to alter DNS.

### Exercise 10 — ARP for a Remote IP

**Prompt:** A PC capture shows `Who has 192.168.20.80? Tell 192.168.10.42` on a `.10/24` LAN. What should you suspect?

**Answer:** Suspect the host selected an **on-link route** for `.20.80` due to an overly broad prefix, host route, policy, or Proxy ARP topology. Check IP/prefix and route lookup; ARP alone does not prove the root cause if Proxy ARP is intentionally used.

### Exercise 11 — Gateway Ping Fails

**Prompt:** Gateway `.1` has a resolved ARP MAC and remote TCP/443 succeeds, yet pinging `.1` times out. Is the gateway broken?

**Answer:** Insufficient evidence; the router may block or rate-limit ICMP Echo addressed to itself while forwarding normally. Do not change the gateway when application data-plane traffic succeeds.

### Exercise 12 — DHCP Options

**Prompt:** What do DHCPv4 Option 1, Option 3, and Option 6 typically carry?

**Answer:** Option 1 = subnet mask, Option 3 = router/default gateway(s), Option 6 = DNS server(s). They control distinct functions; a valid DNS server does not guarantee a valid default gateway.

### Exercise 13 — DHCP Option 121

**Prompt:** DHCP provides the right default gateway, but Option 121 installs static route `192.168.20.0/24` via a different next hop. Could a host using this option take the wrong path to `.20.80`?

**Answer:** Yes, because `/24` is more specific than `/0`. Check whether the client accepted and installed Option 121, inspect effective routes and route ownership, and do not look at Option 3 alone.

### Exercise 14 — Windows Route and Interface Metrics

**Prompt:** Windows has two default routes across Ethernet and Wi-Fi. Is seeing a lower `RouteMetric` on Wi-Fi enough to know which route wins?

**Answer:** Not yet; inspect `InterfaceMetric`, effective route/source selection, policy/VPN, and the route to **the exact destination** using `Find-NetRoute` or `route print`. Do not rely on display order.

### Exercise 15 — Linux `ip route get` vs. Ping

**Prompt:** `ip route get 192.168.20.80` returns `via 192.168.10.1 dev eth0`, yet remote ping times out. What remains unproven?

**Answer:** Route lookup only reveals the intended next hop; it does not prove neighbor MAC resolution, gateway forwarding, ACL/NAT permission, return path, or destination ICMP policy. Gather neighbor, capture, router, and return-path evidence.

### Exercise 16 — Source Binding Changes Route Selection

**Prompt:** A Linux host has both Ethernet and VPN IPs. An app binds the VPN source IP, but the operator runs `ip route get` without `from`. Could the conclusion be wrong?

**Answer:** Yes. Actual source/interface policy may differ from the default lookup. Inspect the socket source IP and run `route get` with `from` in the exact namespace/VRF or equivalent diagnostics.

### Exercise 17 — Link-Local IPv6 Gateway

**Prompt:** Host `2001:db8:10:1::42/64` uses default via `fe80::1`. Since the gateway is outside the global `/64`, is the configuration wrong?

**Answer:** No. An IPv6 default router is **commonly link-local** on the interface, and Neighbor Discovery uses ICMPv6 NDP. Check interface scope and RAs rather than mechanically applying IPv4 subnet mask rules.

### Exercise 18 — IPv6 Missing Default Route Despite SLAAC Address

**Prompt:** A host has a global IPv6 address and valid DNS AAAA resolution, but no `::/0` or specific route to the destination. Why does IPv6 HTTPS fail?

**Answer:** The host lacks an IPv6 route to remote networks. Check RAs/default router, IPv6 routing policy, interface, NDP, and ICMPv6 rules; do not edit IPv4 gateway `.1` to fix IPv6.

### Exercise 19 — Proxied Browser vs. Direct CLI

**Prompt:** A browser using an internal proxy loads web pages, whereas direct CLI connections to external IPs fail. Can you conclude the host's default gateway works because the browser succeeded?

**Answer:** No. The browser may only need a route to the **on-link** proxy, which connects externally on its behalf. Record actual TCP remote IPs and routes for both browser and CLI contexts.

### Exercise 20 — Remediating a Remote Host

**Prompt:** While administering a host over SSH, route lookup reveals an incorrect default gateway; the operator wants to run `ip route replace default via ...` immediately without console backup. What is the safer action?

**Answer:** Save full IP/route/neighbor/DHCP baselines, confirm the intended next hop with the network owner, prepare out-of-band/console access, set up automatic rollback or a scheduled maintenance/canary per procedure, and verify afterward. Abruptly changing the default route can **sever the SSH session itself** and disrupt other workloads.

## 21. Three Integrated Labs with Data, Checks, and Sample Conclusions

These are **simulated scenarios for practicing skills**, not instructions to disrupt a live production network. You may reproduce them in an authorized sandbox/VM with virtual routers, **but never change the IP/gateway of your primary laptop or a production server**. If you only have read-only access, analyze the provided outputs and answer without making changes.

### Lab A — Remote Subnet Unreachable Due to Overly Broad Prefix

#### Objective

Demonstrate that an **accurately configured** default gateway still goes unused for a remote subnet when the connected prefix is mistakenly too broad.

#### Network-Confirmed Design

~~~text
Router R1 LAN: 192.168.10.1/24
PC source:     192.168.10.42/24 (intended)
Remote server: 192.168.20.80/24 via R1
NIC:           eth0
~~~

#### Misconfigured State Provided in Scenario

~~~text
$ ip -4 -br addr
eth0 UP 192.168.10.42/16

$ ip -4 route show
default via 192.168.10.1 dev eth0
192.168.0.0/16 dev eth0 proto kernel scope link src 192.168.10.42

$ ip -4 route get 192.168.10.80
192.168.10.80 dev eth0 src 192.168.10.42

$ ip -4 route get 192.168.20.80
192.168.20.80 dev eth0 src 192.168.10.42
~~~

#### Questions to Answer Before Checking the Solution

1. Which line in `ip addr` differs from the design?
2. Does destination IP `192.168.20.80` fall inside the connected network currently understood by the host?
3. Why is default gateway `192.168.10.1` not selected?
4. Which IP will the host tend to ARP when attempting to reach the remote server?
5. If ARP receives a reply via Proxy ARP, can you still claim traffic is **guaranteed** to fail?
6. What evidence is sufficient to confirm an **incorrect host prefix**, and what additional evidence is needed to prove why the service failed?

#### Lab Checks (If Authorized)

~~~bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
ip -4 -br addr
ip -4 route get 192.168.10.80
ip -4 route get 192.168.20.80
ip -4 neigh show dev eth0

# Active, only against lab host with bounded packet count:
ping -n -c 2 -W 2 192.168.20.80

# Only if packet capture is authorized:
sudo timeout -s INT 8 tcpdump -ni eth0 -nn -c 60 -s 128 \
  'arp or (icmp and host 192.168.20.80)'
~~~

When debugging over remote SSH via `eth0`, **do not test changing the mask on the active interface** without console access and rollback. The commands above primarily inspect state; the last two generate bounded traffic/capture.

#### Simulated Trace

~~~text
ARP, Request who-has 192.168.20.80 tell 192.168.10.42
ARP, Request who-has 192.168.20.80 tell 192.168.10.42
192.168.20.80 dev eth0 FAILED
~~~

#### Solution and Conclusion

- The host is configured with `/16` instead of the intended `/24`.
- Under `/16`, `192.168.20.80` falls within on-link `192.168.0.0/16`, beating default route `/0`.
- The host ARPs for **`192.168.20.80`** rather than **`192.168.10.1`**.
- On a normal LAN without Proxy ARP, ARP for the remote IP receives no reply, so IP packets never traverse router R1.
- **The host-config root cause hypothesis is supported by two pieces of evidence**: the actual `/16` prefix violating design, and the wrong on-link route lookup / ARP target. To explain the exact failing app request/timestamp, also record the actual destination and capture/log of that flow.
- **Remediation path:** trace DHCP Option 1 or the static profile and correct to `/24` **via an approved change plan**; verify routing, ARP, and application service afterward.

#### Expected Before/After Evidence When Canary Is Authorized

| Before fix | After fix to `/24` | Meaning |
| --- | --- | --- |
| `192.168.10.42/16` | `192.168.10.42/24` | Host connected prefix corrected |
| Connected `192.168.0.0/16` | Connected `192.168.10.0/24` | Overly broad on-link route removed |
| Route `.20.80`: `dev eth0`, no `via` | Route `.20.80`: `via 192.168.10.1 dev eth0` | Correct gateway selected |
| ARP target `.20.80` | ARP target `.10.1` when needed | Correct L2 next hop |
| App timeout | App succeeds **if** R1 and remote path are healthy | Do not promise full success if router/firewall faults remain |

### Lab B — Same-LAN Works, All Off-LAN Flows Fail Due to Wrong Gateway

#### Reference Design

~~~text
PC source:    192.168.10.52/24
Peer local:   192.168.10.80/24
Router true:  192.168.10.1/24
Remote:       192.168.20.80/24
Wrong route:  default via 192.168.10.254
~~~

#### Provided Snapshot

~~~text
$ ip -4 route
default via 192.168.10.254 dev eth0
192.168.10.0/24 dev eth0 scope link src 192.168.10.52

$ ip -4 route get 192.168.10.80
192.168.10.80 dev eth0 src 192.168.10.52

$ ip -4 route get 192.168.20.80
192.168.20.80 via 192.168.10.254 dev eth0 src 192.168.10.52

$ ip -4 neigh show to 192.168.10.254
192.168.10.254 dev eth0 FAILED
~~~

#### Analysis Prompts

1. Why is the LAN peer still reachable despite the wrong `.254` gateway?
2. Does `neighbor FAILED` prove with certainty that device `.254` does not exist?
3. Why is this **not** a DNS issue to fix first?
4. Which configuration sources could supply an incorrect gateway?
5. Which command distinguishes an incorrect default route from another `/24` route overriding it?
6. If `.254` answers ARP and ICMP Echo, what else is needed to conclude?

#### Solution

- The path to `192.168.10.80` uses connected `/24`, bypassing the default route.
- The path to `192.168.20.80` uses the default via `.254`.
- `FAILED` indicates neighbor resolution failed under observed conditions; by itself it does not prove `.254` **does not exist** (could be VLAN isolation, ARP filtering, IP on another interface, or link fault).
- Check **DHCP Option 3**, static gateway profiles, rogue DHCP, VPN policies, and R1 design.
- Route lookup + ARP targeting `.254` + confirmed intended gateway `.1` establish **a misconfigured next hop**.
- If `.254` replies to ARP, measure `.254`'s forwarding and return path. An existing router may still lack routes or NAT.
- After an approved change, verify route `via 192.168.10.1`, gateway MAC resolution, and requests from PC-B to the remote server; do not stop at pinging the gateway.

#### Control to Avoid Confusion

If `192.168.20.0/24 via 10.8.0.1 dev tun0` also exists, the `/24` VPN route beats default `.254`. In that case, the wrong default gateway may break other Internet traffic **without directly deciding the path to `.20.80`**. Always verify the exact destination.

### Lab C — Windows with Right Prefix Where a VPN Route Beats Ethernet

#### Topology and Facts

~~~text
Ethernet0  192.168.10.42/24, default 192.168.10.1
VPN       10.8.0.9/32
VPN route 192.168.20.0/24 via tunnel
Remote    192.168.20.80 should be reached via R1 in this lab
Problem:  Remote application fails only while VPN connected
~~~

#### Windows Observation Commands

~~~powershell
ipconfig /all
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
Find-NetRoute -RemoteIPAddress 192.168.20.80
Get-NetIPInterface -AddressFamily IPv4
Get-NetNeighbor -AddressFamily IPv4
~~~

#### Questions

1. Should you change `Ethernet0`'s subnet mask from `/24` to `/16` to "encompass" the remote subnet?
2. Should you delete Ethernet default route `.1` while VPN is connected?
3. Why does the `/24` VPN route beat `/0` via Ethernet?
4. If a hostname resolves to `192.168.20.80` via split DNS, does that prove TCP traverses R1?
5. If disconnecting VPN makes the error vanish, what remains unproven?
6. What evidence and action should be sent to the network/VPN owner?

#### Solution

- Do not widen `/24` to `/16`: it causes the host to ARP directly across a large remote range.
- Do not delete the default route by guesswork: other flows rely on it.
- `192.168.20.0/24` is more specific than `0.0.0.0/0`, so it wins within the same policy context.
- A DNS answer is only **an address**; it does not prove the route to that address.
- Disconnecting VPN is a **state change** that simultaneously alters resolvers, routes, proxies, and firewall policies. It supports VPN interference but does not independently prove the `/24` route was the cause without before/after route lookups.
- Capture VPN pushed routes, `Find-NetRoute`, `route print`, application source IP/timestamps, and policy expectations, then hand off to the VPN owner to address split routing / overlap via a change plan.

### Lab D — An IPv6 Destination Fails While IPv4 Succeeds

Although this lesson focuses on IPv4, real network troubleshooting often encounters dual-stack IPv4/IPv6:

~~~text
IPv4:
  192.168.10.42/24, default 192.168.10.1
  TCP/443 IPv4 works

IPv6:
  2001:db8:10:1::42/64
  No default IPv6 router route
  Remote IPv6 destination: 2001:db8:20:1::80
  Application prefers/tries AAAA, times out or reports unreachable
~~~

**Question:** Should you edit the IPv4 default gateway? **Answer:** No; IPv4 is working. Inspect RAs/NDP, IPv6 `::/0`, IPv6 source/destination, ICMPv6/NDP firewall rules, and client address-family selection. When a hostname has A and AAAA, record which IP the application actually selected rather than treating a successful IPv4 ping as representative of IPv6.

## 22. Field Report Template and Validation Criteria

An investigation must allow another engineer to **reproduce your reasoning**. When lacking permissions to inspect a router or PCAP, explicitly record unknowns instead of filling in guessed values.

### 22.1. Technical Form

~~~text
Incident ID / investigator / owner:
UTC start/end, source clock skew if known:
User symptom and verbatim error:
Device/OS/version/source app/process:
Adapter/interface index/alias, VLAN/SSID, link/carrier:
Actual IPv4, prefix/mask, IPv6 prefix if present:
IP assignment source: DHCP/static/VPN/profile:
DHCP lease/server ID, Option 1/3/6/121 if relevant:
Default gateway configured, MAC/neighbor state:
Expected subnet/router based on confirmed design:
Actual DNS answer A/AAAA and request destination IP:
Destination IP:port/protocol, source IP/port if available:
Actual connected route(s), default route(s), static/VPN routes:
Policy routing/VRF/metrics/interface source selection:
Route lookup SAME-LAN host: selected interface/next hop:
Route lookup OFF-LAN host: selected interface/next hop:
ARP/neighbor to destination IP and gateway IP:
Gateway ICMP response if any; reason ICMP may be blocked:
Source capture point, timestamp/filter/packets/dropped:
ARP asked for which IP? MAC learned from which device?:
Gateway LAN input IP packet seen?:
Gateway WAN/next hop forwarded IP packet seen?:
Reply traffic observed at which capture point?:
Router forwarding/routing/NAT/firewall/ACL evidence:
Application DNS/TCP/TLS/HTTP/Proxy tests after IP path:
Observed O1/O2/O3 (source + timestamp):
Configured C1/C2 (source + snapshot time):
Hypothesis H1/H2 and falsifying test:
Evidence gaps (no capture, no DHCP logs, no access to R1):
Proposed smallest safe next action:
If change: owner/approval/out-of-band access/rollback:
After-change verification and remaining issues:
Result limited to which flow/host/time:
~~~

### 22.2. Well-Founded Conclusion: Wrong Prefix

> At 08:42–08:45 UTC, PC-A `192.168.10.42` has prefix `/16` while the VLAN 10 design specifies `/24`. Route lookup to remote `192.168.20.80` returns on-link `dev eth0`, and a trace records `ARP "who-has 192.168.20.80"` with no reply during the observation window. Because the `/16` route beats default `/0`, PC-A does not use `192.168.10.1` as next hop for this destination. This is strong evidence for an overly broad prefix on the host. The misconfiguration source (DHCP vs. static) is not yet determined; the next check is inspecting lease options and adapter profile, followed by remediation via the owner/canary with rollback.

### 22.3. Well-Founded Conclusion: Wrong Gateway

> PC-B `192.168.10.52/24` reaches same-subnet peers, but routing to `192.168.20.80` selects default gateway `192.168.10.254`. The DHCP lease carries Router Option 3=`.254`, whereas the approved design lists the VLAN 10 router as `192.168.10.1`; neighbor resolution to `.254` fails in a bounded test. There is no evidence DNS is the cause. Option 3 must be corrected at the source with the DHCP owner, tested on a canary, and verified across routing, neighbor, and remote application behavior; do not release-renew all hosts before fixing the scope.

### 22.4. When Information Is Insufficient

If you only see `ping 8.8.8.8 timeout` while the route shows default `.1`, you **cannot yet conclude** whether the prefix/gateway is right or wrong. You must check IP/prefix, real destination, connected routes, neighbor state, source interface, router-side evidence, and ICMP policy. A good report states "possibility X requires measuring Y" rather than prematurely naming a root cause.

### 22.5. Post-Fix Verification Criteria (With Approval)

Do not stop at "changed mask/gateway in the UI." Verify:

1. Actual IP/prefix/route are updated and the source lease/profile is right.
2. The selected route for **the previously failing remote destination** switches to the intended next hop.
3. Neighbor resolution targets the right gateway, with no spurious ARP for remote IPs if the topology does not use Proxy ARP.
4. The gateway receives/forwards packets and a valid return path exists if authorized to measure.
5. TCP/TLS/HTTP or real application calls to the exact IP:port recover, not just ICMP.
6. Same-LAN connectivity, VPN/split routes, DNS, and other flows remain intact; monitor over a window appropriate to recurrence.
7. Owner sign-off and rollback readiness are confirmed if needed.

## 23. Change Safety and Minimizing User Impact

### 23.1. Actions That Can Cause Immediate Disconnects

- Changing the subnet mask/prefix on an active interface.
- Deleting or replacing the default route during an SSH/RDP session.
- Disabling/enabling an Ethernet/Wi-Fi/VPN adapter.
- Releasing/renewing a DHCP lease or switching DHCP→static without backup.
- Flushing ARP/neighbor tables or resetting the TCP stack.
- Resetting routing daemons, firewall/NAT tables, or switchport VLANs.
- Editing a gateway/DHCP scope affecting many clients at once.

These actions are **not read-only tests**. On remote hosts, ensure out-of-band console access, network owner alignment, and rollback before altering routes; otherwise you risk cutting off the very channel needed to recover.

### 23.2. Controlled Change Process

| Phase | Required work |
| --- | --- |
| Before change | Save IP/mask/route/neighbor/DHCP baseline, failing app details, and UTC time |
| Confirmation | Owner agrees on intended subnet/gateway and provisioning source |
| Scope | Pick an authorized single canary/host, avoiding whole VLAN/SSID blast radius |
| Recovery | Prepare rollback plan, console/out-of-band access, and restoration steps |
| Execution | Authorized operator applies change via standardized OS/config management |
| Verification | `route get`, neighbor, gateway packet, remote TCP/app response, plus LAN/VPN sanity |
| Monitoring | Watch error metrics/tickets over an adequate window; roll back on degradation |
| Reporting | Document evidence-backed cause, gaps, timestamps, and impact scope |

### 23.3. Do Not Change DNS as a Default "Network Fix"

If routing to a public or internal IPv4 IP is broken, switching DNS to `8.8.8.8` or `1.1.1.1` will not repair IPv4 routing. It can also leak private domain queries to external resolvers, break split-horizon DNS, or violate corporate policy. Change DNS only when evidence implicates the resolver/source context and the change is authorized.

### 23.4. Do Not Open the Whole Firewall or NAT

If the gateway neighbor resolves and packets enter the router but are dropped by an ACL, identify the **exact rule, source/destination/protocol, timestamp, and policy owner**. Never disable the firewall or open all ports. If NAT is broken, measure pre/post tuples and return paths; do not widen host prefixes to compensate.

### 23.5. Privacy of Packet Captures and Router Logs

Captures can contain MAC addresses, private IPs, hostnames, and cookies/tokens if `snaplen` is large or traffic is unencrypted. Use narrow filters, short windows, authorization, and secure storage; never paste full ARP/routing tables or PCAPs exposing internal topology into public tickets. Record metadata needed to reproduce while redacting out-of-scope details.

## 24. Final Checklist and Decision Diagram

### 24.1. Quick Checklist Before Labeling "Wrong Prefix/Gateway"

- [ ] I have the verbatim error, UTC time, exact affected host, and application.
- [ ] I know the actual destination IP:port, not just the hostname.
- [ ] I identified the right interface/SSID/VLAN and link state.
- [ ] I read the actual IPv4 address and `PrefixLength`, not just the first three octets.
- [ ] I calculated the network/prefix with a bitmask, including `/23`, `/26`, or `/27`.
- [ ] I confirmed the expected subnet/gateway from network design or authoritative DHCP.
- [ ] I distinguished DHCP Option 1 (mask), Option 3 (router), and Option 6 (DNS).
- [ ] I checked Option 121 / static routes where applicable.
- [ ] I read the full routing context before trusting a default route.
- [ ] I checked the route **to the exact failing remote IP**.
- [ ] I checked source IP, interface metrics, and VPN/policy rules when multiple NICs exist.
- [ ] I distinguished on-link routes from via-gateway routes.
- [ ] I did not assume the gateway must end in `.1`.
- [ ] I did not conclude the gateway is wrong solely because gateway ping timed out.
- [ ] I checked neighbor state for both the gateway and the destination IP when relevant.
- [ ] I checked whether ARP queried **the remote IP** or **the next-hop gateway**.
- [ ] I did not treat a `STALE` neighbor entry as lost connectivity.
- [ ] I did not treat an ARP reply as proof the router forwards Internet traffic.
- [ ] I distinguished overly broad `/16` from overly narrow `/26` prefixes.
- [ ] I considered special cases like `/31`, `/32`, and on-link host routes.
- [ ] I considered wrong VLANs, Wi-Fi isolation, Proxy ARP, and gateway HA.
- [ ] I checked the return path, not just outbound SYN/requests.
- [ ] I did not use DNS success to prove IP path health.
- [ ] I did not substitute a proxied browser for a direct CLI/app route test.
- [ ] I separated IPv4 routing from IPv6 RA/NDP/default-router mechanics.
- [ ] I did not treat IPv4 ping success as proof of a healthy IPv6 path.
- [ ] If capturing packets, I recorded interface, filter, snaplen, time, and drops.
- [ ] I did not claim packet loss for missing records without ruling out capture loss.
- [ ] I did not change IP/route/DHCP or restart gateways just to test a guess.
- [ ] I separated **Observed / Configured / Hypothesis** and noted missing data.
- [ ] For any remediation, owner/approval, baseline, out-of-band access, rollback, and post-change verification are in place.

### 24.2. Text Decision Diagram

~~~text
USER: "Host has network link but cannot reach remote service"
    |
    v
[1] Link UP? Current IP/prefix?
    |-- NO  -> check Wi-Fi/cable/VLAN/DHCP first
    |
    v
[2] What is the exact destination IP?
    |
    v
[3] Route lookup to that IP:
    |-- No route -> missing default/static/VPN route?
    |-- On-link  -> Does real IP belong to designed prefix?
    |               |-- NO  -> overly broad prefix / wrong on-link route
    |               |-- YES -> direct neighbor / L2
    |-- Via GW   -> Does gateway match design?
                    |-- NO  -> DHCP/router/static/VPN policy source
                    |-- YES -> gateway neighbor/MAC?
                                  |-- FAIL -> L2/VLAN/ARP/gateway
                                  |-- OK   -> gateway route/ACL/NAT/reply
    |
    v
[4] Are both IP path and return path valid for the real flow?
    |-- NO  -> isolate via two-sided capture/logs
    |-- YES -> DNS, TCP, TLS, HTTP/proxy/app
    |
    v
[5] Sufficient evidence? Fixing at the right source? Rollback ready?
~~~

This diagram is a **triage guide**, not a replacement for specific network design. For VPN/VRF, IPv6, Proxy ARP, ECMP, cloud `/32` gateways, or multiple routing tables, verify platform semantics before concluding.

### 24.3. Five Wrap-Up Questions for the Lab

1. **What prefix does the host see and what is the designed prefix?** Where is the evidence for both?
2. **Does the OS treat this destination IP as on-link or off-link?** Which route wins and why?
3. **Whose MAC address is the host trying to resolve?** The destination IP or the next-hop gateway? What does neighbor state report?
4. **How far did the packet and reply travel?** Source NIC, gateway LAN, gateway WAN, backend?
5. **Which change addresses the true source with minimal impact and clean rollback?** DHCP/static/VPN/gateway policy?

A strong answer states **the right route, right ARP target, right measurement point, and scoped limits**. It is far more valuable than "changing the IP fixed it" without knowing why the fault occurred or whether it will recur.


## Conclusion

**Lesson takeaway:** An incorrect prefix makes a host misjudge which addresses are on-link; an incorrect default gateway makes a host choose the wrong next hop for remote destinations. Strong evidence pairs **the host's IP/prefix and selected route for the exact destination** with **neighbor/ARP state** showing whether the host queries the destination or gateway MAC, followed by **two-sided captures/logs** to separate host faults from post-router faults. Only once the IP path is verified should investigation move up to DNS, TCP, TLS, and HTTP; before any change, ensure a baseline, authorization, bounded impact, and rollback.
