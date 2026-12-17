# Reading Routing Tables by Destination Address and the Longest Prefix Match Rule

When a host cannot reach a service, a common reflex is to see a valid default gateway and conclude that "routing is fine." In practice, a routing table can contain multiple overlapping routes; a more specific route can send **just one IP range** to the wrong next hop even though the default route is completely correct. In addition, policy routing, VRFs, source addresses, NAT, and the return path can cause two flows to the same destination to take different paths.

This lesson belongs to the **Routing** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to read routes accurately by **destination IP address and the longest prefix match (LPM) rule**, confirm forwarding decisions with the right commands, and then correlate DNS, IP, TCP, TLS, HTTP, packets, and logs to find the root cause with evidence before modifying configurations.

## 1. Objectives and Scope

After this lesson, you will be able to:

1. Read CIDR notation such as `10.20.4.0/24`, determine the covered address range, and check whether a destination IP lies within a prefix.
2. Select the matching route for an address using the **longest prefix** among eligible routes in the routing table being queried, rather than picking the lowest metric across the entire table.
3. Distinguish connected routes, via-next-hop routes, default routes, host routes, blackhole/unreachable routes, and backup paths; understand the roles of RIB, FIB, metric, administrative distance, and ECMP.
4. Use `ip route get`/`ip route show`, `ip rule`, `route print`/`Find-NetRoute`, and router commands to determine **which path is chosen for a specific packet**.
5. Inspect forwarding decisions in **both directions** and at each hop, including when policy routing, VRF, NAT, or a load balancer is present.
6. Document hypotheses, evidence, impact, change options, and verification methods using DNS → IP/routing → TCP → TLS → HTTP tests.

**Scope:** This lesson focuses on IPv4, with IPv6 examples and policy routing cases. The commands shown are **read-only commands**; do not add or delete routes in a user-serving environment just to test a hypothesis.

## 2. How Is an IP Packet's Forwarding Decided?

An originating host or a router receiving a packet must determine how to deliver it to the destination. For standard IP forwarding, the destination address is the primary input to route lookup:

~~~mermaid
flowchart TD
    A["IP Packet: source S, destination D, protocol and metadata"] --> B["Select lookup context: local / policy / VRF / table"]
    B --> C["Eligible routes in selected table"]
    C --> D["Find prefixes containing D"]
    D --> E["Select longest prefix among matching routes"]
    E --> F{"Usable route / valid action?"}
    F -- "Yes" --> G["Select next hop / interface, handle ECMP if present"]
    F -- "Drop/reject/none" --> H["Record non-forwarding outcome"]
    G --> I["ARP/ND for next hop if needed, L2 encapsulation, send out interface"]
~~~

The diagram is a general model for investigation; how a device executes lookups varies by OS, ASIC, policy, and control/data plane architecture. Specifically:

- A **route table** describes which destinations are reachable via which gateway/interface; a route does not by itself prove that the path beyond the gateway is working.
- **RIB** (*Routing Information Base*) holds routing information learned/selected by the control plane according to policy. **FIB** (*Forwarding Information Base*) is the data used by the data plane to forward packets; RIB–FIB discrepancies, routes not programmed into hardware, or unresolved adjacencies can cause failures.
- A **connected route** can indicate the destination is on the same subnet; in that case, the host usually needs ARP (IPv4) or Neighbor Discovery (IPv6) to find the **destination's** MAC address. For a `via gateway` route, the host typically runs ARP/ND for the **gateway**, not the destination IP on a remote network.
- A **default route** is simply the matching route when no more specific prefix applies; it has no special privilege of "always being selected."
- **Policy routing** can select a different routing table based on source address, ingress interface, fwmark, TOS, or VRF before performing LPM within that table; never assume every host has only a single `main` table.
- Routers make forwarding decisions per hop. Choosing the right next hop on the source host **does not confirm** that downstream routers or the return path are also right.

## 3. CIDR and the Meaning of Prefix Length

### 3.1. A Prefix Is the Leading Part of an Address

IPv4 has 32 bits. The notation `A.B.C.D/N` states that the **first N bits** identify the network prefix, while the remaining `32 - N` bits represent addresses within that prefix. The longer the prefix, the narrower and more specific the range.

| CIDR | IPv4 Netmask | Addresses in Block | Illustrative Range |
| --- | --- | ---: | --- |
| `0.0.0.0/0` | `0.0.0.0` | Entire IPv4 space | Default route |
| `10.0.0.0/8` | `255.0.0.0` | 16,777,216 | `10.0.0.0`–`10.255.255.255` |
| `10.20.0.0/16` | `255.255.0.0` | 65,536 | `10.20.0.0`–`10.20.255.255` |
| `10.20.4.0/24` | `255.255.255.0` | 256 | `10.20.4.0`–`10.20.4.255` |
| `10.20.4.128/25` | `255.255.255.128` | 128 | `10.20.4.128`–`10.20.4.255` |
| `10.20.4.192/26` | `255.255.255.192` | 64 | `10.20.4.192`–`10.20.4.255` |
| `10.20.4.201/32` | `255.255.255.255` | 1 | Only `10.20.4.201` |

*Addresses in block* differs from the number of usable hosts in traditional network configurations. This table is for **route match** analysis: for instance, a `/32` route is meaningful when pointing to a single IP. Do not mechanically apply the subtract-2-hosts rule to every prefix type, especially `/31` links or host routes.

### 3.2. Verifying /25 Yourself with Bitwise Operations

Suppose the destination is `10.20.4.201`, and a candidate route is `10.20.4.128/25`.

Last octet:

~~~text
201 decimal = 11001001 binary
128 decimal = 10000000 binary  (/25 mask in last octet)
AND         = 10000000 binary = 128

10.20.4.201 AND 255.255.255.128 = 10.20.4.128
=> Destination address belongs to prefix 10.20.4.128/25.
~~~

For `10.20.4.192/26`, the last octet mask is `11000000` (192). `11001001 AND 11000000 = 11000000`, which is `.192`, so the destination also matches `/26`. If a `10.20.4.201/32` route also exists, it is the most specific route for that exact IP.

A quick exercise on non-octet-aligned subnets:

- `172.16.8.32/27` spans `172.16.8.32` through `172.16.8.63`.
- `172.16.8.64/27` spans `172.16.8.64` through `172.16.8.95`.
- `172.16.8.63` belongs to the first prefix, not the second.
- `172.16.8.64` is the first address of the second prefix.

When reading routes, do not look at a few matching leading octets and assume a match; check **all bits of the prefix**.

### 3.3. Thinking in "Prefix Contains Address," Not "Route Named Like Destination"

A routing table may not contain a line with the exact IP `10.20.4.201` and still have a valid route for it, such as `10.20.4.192/26`. Conversely, having a `10.20.4.0/24` route does not mean every IP in that range has an active host or accepts packets; a route only states **how the device will handle packets destined for that range**.

Distinguish:

- **Packet destination IP:** e.g., `10.20.4.201`.
- **Route prefix:** e.g., `10.20.4.192/26`.
- **Next hop:** e.g., `192.0.2.5`, the intermediate router to which the packet is sent.
- **Outgoing interface:** e.g., `eth0`, the interface transmitting the frame.
- **Selected source IP:** e.g., `192.0.2.10`, which can affect the return path or policy.

## 4. Main Example: Selecting a Route by Longest Prefix Match

Suppose a Linux host has IP `192.0.2.10/24` on `eth0`. An illustrative table is summarized below (gateways are assumed reachable on `192.0.2.0/24`):

| Prefix | Next Hop / Action | Interface | Illustrative Metric |
| --- | --- | --- | ---: |
| `192.0.2.0/24` | Connected, no gateway | `eth0` | 0 |
| `0.0.0.0/0` | `192.0.2.254` | `eth0` | 100 |
| `10.0.0.0/8` | `192.0.2.1` | `eth0` | 100 |
| `10.20.0.0/16` | `192.0.2.2` | `eth0` | 200 |
| `10.20.4.0/24` | `192.0.2.3` | `eth0` | 900 |
| `10.20.4.128/25` | `192.0.2.4` | `eth0` | 100 |
| `10.20.4.192/26` | `192.0.2.5` | `eth0` | 800 |
| `10.20.4.201/32` | `192.0.2.6` | `eth0` | 500 |

**This is a hypothetical table for calculation**, not instructions to install such routes on a real host. The `192.0.2.0/24` range is reserved for documentation, not an active next hop on the public Internet.

### 4.1. Comparing Each Destination Address

| Target Destination | Notable Matching Prefixes | Route Chosen by LPM | Why |
| --- | --- | --- | --- |
| `10.20.4.201` | /8, /16, /24, /25, /26, **/32** | `10.20.4.201/32` via `192.0.2.6` | `/32` is longest. |
| `10.20.4.200` | /8, /16, /24, /25, **/26** | `10.20.4.192/26` via `192.0.2.5` | `/26` is longer than `/25`. |
| `10.20.4.150` | /8, /16, /24, **/25** | `10.20.4.128/25` via `192.0.2.4` | `.150` is in `.128`–`.255` but not `.192`–`.255`. |
| `10.20.4.120` | /8, /16, **/24** | `10.20.4.0/24` via `192.0.2.3` | `.120` does not belong to `/25` starting at `.128`. |
| `10.20.7.9` | /8, **/16** | `10.20.0.0/16` via `192.0.2.2` | Different subnet from `10.20.4.0/24`. |
| `10.99.1.8` | **/8** | `10.0.0.0/8` via `192.0.2.1` | Not in `10.20.0.0/16`. |
| `203.0.113.80` | **/0** | Default via `192.0.2.254` | No more specific prefix in the hypothetical table. |
| `192.0.2.77` | **connected /24**, /0 | `192.0.2.0/24` directly on `eth0` | Sent directly on link after ARP for destination. |

This example illustrates an important principle: **a metric of 900 on the `/24` route does not make it lose to the `/16` route with metric 200 when the destination falls within `/24`**. When both routes are valid in the **same lookup context**, the longer prefix decides before metric comparison among routes of the *same prefix*.

### 4.2. Step-by-Step Reasoning for Destination 10.20.4.200

1. Obtain the **actual destination IP** of the connection: `10.20.4.200`.
2. List eligible prefixes containing the destination: `10.0.0.0/8`, `10.20.0.0/16`, `10.20.4.0/24`, `10.20.4.128/25`, `10.20.4.192/26`; route `10.20.4.201/32` does **not** contain `.200`.
3. Compare lengths: `26 > 25 > 24 > 16 > 8`.
4. Select `10.20.4.192/26`. Per the table, next hop is `192.0.2.5` and interface is `eth0`.
5. Check whether the next hop is reachable and ARP/neighbor resolution works. Selecting a route does not guarantee the packet left the port or reached the destination.
6. Continue checking the routing decision at router `192.0.2.5` and the **return path** if the flow still times out.

### 4.3. Display Line Order Is Not Priority Order

`ip route show`, `route print`, and some management consoles may display lines in different orders. Select routes by **prefix length**, not by which line appears first, last, or stands out as "default" on screen. When reading output, do not infer forwarding results from line position in the list.

## 5. LPM vs. Metric, Administrative Distance, and Route Source Priority

This is the easiest point to confuse during troubleshooting:

| Concept | Role | When It Matters |
| --- | --- | --- |
| **Prefix length** | Specificity of destination network; within a lookup table, a longer matching route takes priority. | Comparing **different** prefixes that both contain a destination IP. |
| **Route metric/cost** | Platform-specific path cost/preference, usually applied among routes to the **same prefix**. | Choosing among multiple next hops/routes for the same destination within the same context. |
| **Administrative distance / route preference** | Trustworthiness/priority among **sources** of routing info (connected/static/OSPF/BGP...). | When multiple sources supply competing routes for the same prefix on a router. |
| **Policy rule priority** | Selects the **routing table or action** before LPM inside a table. | Source-based routing, fwmark, VRF, custom routing tables. |
| **ECMP** | Multiple equal-cost next hops for the same prefix installed into forwarding. | May pick a branch by hash/flow; one destination has multiple valid paths. |
| **Route type** | Unicast/blackhole/unreachable/prohibit/local... | The most specific route may instruct to drop or return an error rather than forward. |

Specifically, administrative distance is a common term on many router platforms (such as Cisco); exact default values and route selection details are not identical across Linux, Windows, and all vendors. Do not apply one vendor's distance table to another OS.

### 5.1. Example: High-Metric /24 Still Beats Low-Metric /16

~~~text
10.20.0.0/16   via 192.0.2.2 metric 10
10.20.4.0/24   via 192.0.2.3 metric 900

Destination: 10.20.4.88
=> Selects 10.20.4.0/24 because prefix /24 is longer than /16.
~~~

If the `/24` route is installed, valid for lookup, and not excluded by policy, the `/16`'s metric cannot "beat" `/24`. However, if the `/24` route is **no longer in the FIB** due to adjacency or policy/route-selection issues, the device may fall back to `/16`; this is why you must check both installation status and the actual selected route.

### 5.2. Two Routes with the Same Prefix

~~~text
10.20.4.0/24 via 192.0.2.3 metric 100
10.20.4.0/24 via 192.0.2.7 metric 200
~~~

If both belong to the OS's comparison context and are in a valid state, the route with the preferred metric is usually chosen. However, each system has its own rules for interface metric, administrative distance, route type, and gateway reachability. **Do not draw firm conclusions solely from two numbers without knowing the platform**; use a lookup command for the specific IP to verify.

If two equal-cost next hops are installed as **ECMP**, the device may load-balance by flow hash. In that case, a single successful `ping` does not prove every TCP flow will take the healthy branch. Group observations by source/destination, protocol, and source/destination port, and inspect per-next-hop statistics.

### 5.3. Blackhole/Unreachable Routes Still Participate in Matching

Example:

~~~text
10.20.4.0/24       via 192.0.2.3 dev eth0
blackhole 10.20.4.201/32
~~~

Packets to `10.20.4.201` match `/32`, so they **do not take `/24`** as someone new to reading tables might expect. Depending on route type, the kernel/router may silently drop or return an error. Routes like `blackhole`/`unreachable`/`prohibit` are sometimes used intentionally to control traffic or prevent loops, and are not "misconfigurations" by default. During investigation, document the **route type and reason for existence** before proposing removal.

## 6. Direct vs. Via Gateway: The Next Layer 2 Decision

The LPM result tells you not only "which port to exit" but also the **next Layer 2 target**:

### 6.1. Destination in a Connected Subnet

Suppose the host has `192.0.2.10/24` on `eth0`:

~~~text
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
~~~

When sending to `192.0.2.77`, the destination IP remains `192.0.2.77`. The host typically uses ARP to find `192.0.2.77`'s MAC on the link and encapsulates the Ethernet frame directly. If ARP fails, having a connected route **cannot save the connection**.

### 6.2. Destination Outside Subnet, Via Next Hop

~~~text
10.20.4.0/24 via 192.0.2.3 dev eth0
~~~

Destination `10.20.4.88` still appears in the IP header, but the Ethernet frame leaving the host is addressed to the **MAC of `192.0.2.3`**, not the MAC of `10.20.4.88`. The host ARPs the gateway first; the router receives the frame and consults its own table to pick the next hop.

Accordingly, if `ip route get` returns a sensible next hop yet connectivity still fails, distinguish:

1. Cannot resolve next-hop MAC (ARP/ND, VLAN, or link).
2. Reaches next hop, but the router lacks a matching route at the subsequent hop.
3. Firewall/ACL, MTU, tunnel, or intermediate device processes/drops the packet.
4. Return path does not route back to the source.
5. TCP/TLS/HTTP or target application fails despite correct IP routing.

## 7. Reading and Verifying Routes on Linux

The commands below are **observational commands** run on hosts you have permission to access. Interface names, IPs, and output must be adapted to your real environment; never copy example IPs into configuration-modifying commands.

### 7.1. Identifying IPs, Gateways, and Existing Tables

~~~bash
# List of host addresses.
ip -br address

# IPv4 routes in the main table.
ip -4 route show table main

# IPv6 routes in the main table.
ip -6 route show table main

# Policy rules in priority order.
ip -4 rule show

# Potentially relevant routing tables (if permissions allow).
ip -4 route show table all
~~~

Example combined output:

~~~text
default via 192.0.2.254 dev eth0 metric 100
10.0.0.0/8 via 192.0.2.1 dev eth0 metric 100
10.20.0.0/16 via 192.0.2.2 dev eth0 metric 200
10.20.4.0/24 via 192.0.2.3 dev eth0 metric 900
10.20.4.128/25 via 192.0.2.4 dev eth0 metric 100
10.20.4.192/26 via 192.0.2.5 dev eth0 metric 800
10.20.4.201/32 via 192.0.2.6 dev eth0 metric 500
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
~~~

This output is illustrative only; the kernel may also display `proto static`, `scope link`, `table`, `src`, multipath entries, or route flags.

### 7.2. Asking the Kernel: "Which Route Does a Packet to This IP Actually Select?"

Instead of inferring manually from a long routing table, use `ip route get` with the **known destination IP**:

~~~bash
ip -4 route get 10.20.4.201
ip -4 route get 10.20.4.200
ip -4 route get 10.20.4.120
ip -4 route get 203.0.113.80
~~~

Abbreviated example output:

~~~text
10.20.4.201 via 192.0.2.6 dev eth0 src 192.0.2.10
10.20.4.200 via 192.0.2.5 dev eth0 src 192.0.2.10
10.20.4.120 via 192.0.2.3 dev eth0 src 192.0.2.10
203.0.113.80 via 192.0.2.254 dev eth0 src 192.0.2.10
~~~

`ip route get` reports the **local lookup result at the time of measurement**. It is very useful to confirm the selected next hop, interface, and source address, but it does not describe the full end-to-end path or guarantee the gateway is reachable. If an interface goes down, a route is uninstalled, or policy changes, the result may differ.

### 7.3. Source IP Can Change the Decision

A host with multiple interfaces/source IPs can pick different routes for the same destination. If the host actually owns `192.0.2.10` and has a matching route:

~~~bash
ip -4 route get 10.20.4.201 from 192.0.2.10
~~~

Only supply `from` with a **valid source address in the context under test**. Do not assume `ip route get D` run from a host shell simulates a packet **transiting through the host as a router**; forwarding cases also depend on ingress interface, firewall mark, VRF, NAT, and policy at the forwarding point.

On Linux setups with port/protocol or mark-based routing, some `iproute2` versions support `ipproto`, `sport`, `dport`, `mark`, and `iif` fields to simulate lookups. Check `ip route help` and reproduce exact flow attributes rather than passing arbitrary parameters and treating them as production packets.

### 7.4. Distinguishing Policy Rules and the Main Table

A Linux host usually has default rules similar to:

~~~text
0:      from all lookup local
32766:  from all lookup main
32767:  from all lookup default
~~~

Rules vary by environment; **smaller priority numbers are evaluated first**. The `local` table contains routes for the host's own IPs and local route types. With source routing:

~~~text
100:    from 10.10.1.0/24 lookup 100
200:    from 10.10.2.0/24 lookup 200
32766:  from all lookup main
~~~

Packets with source `10.10.1.25` may look up table 100; packets to the same destination with source `10.10.2.25` may look up table 200. Having a `/24` route in `main` **does not guarantee** that route participates in lookup if policy already chose another path.

Subtle detail: policy rules do not always "pick one table and stop": a lookup may find no matching route and rule processing can continue in order, depending on route type and action. Therefore, **read both `ip rule` and all relevant tables, and use actual lookups**. Do not infer from a single `lookup 100` line that every packet matching that rule necessarily forwarded successfully.

### 7.5. VRFs, Namespaces, and Containers

On systems using VRFs, Linux network namespaces, Docker, or Kubernetes, the routes seen from the host are not necessarily the routes seen from the workload. For instance, a container has its own interface/veth and default route, while the host has routes to a CNI bridge and overlay. Identify where packets actually originate and query routes in the **proper authorized network context**.

Checks like `ip netns exec <name> ip route get <dest>` or equivalent runtime commands can help when namespaces are configured and you have permission. However, do not run commands assuming a namespace exists, and never modify CNI/VRF to "fix routes" before documenting the actual path.

## 8. Reading Routes on Windows

Windows provides IPv4/IPv6 tables and read-only query commands. In PowerShell:

~~~powershell
# IPv4 routing table with next hop, interface, metric.
Get-NetRoute -AddressFamily IPv4 |
    Format-Table ifIndex,DestinationPrefix,NextHop,RouteMetric,InterfaceMetric -AutoSize

# Related interface configuration and metrics.
Get-NetIPInterface -AddressFamily IPv4 |
    Format-Table ifIndex,InterfaceAlias,ConnectionState,InterfaceMetric -AutoSize

# Familiar Windows route format (includes Interface List and IPv4 Routing Table).
route print -4

# Find matching route for a destination on systems supporting NetTCPIP.
Find-NetRoute -RemoteIPAddress 10.20.4.201
~~~

On some Windows versions, `Find-NetRoute` output/availability varies; you can use `route print` and `Get-NetRoute` when the cmdlet is unavailable. Windows has both **route metric and interface metric**, which affect priority among equivalent routes; do not look at a single metric number while ignoring the selected interface.

The following example is a **conceptual table**, not verbatim `route print` output:

~~~text
Network destination     Netmask            Gateway         Interface
0.0.0.0                 0.0.0.0            192.0.2.254     192.0.2.10
10.20.0.0               255.255.0.0        192.0.2.2       192.0.2.10
10.20.4.0               255.255.255.0      192.0.2.3       192.0.2.10
10.20.4.128             255.255.255.128    192.0.2.4       192.0.2.10
~~~

Destination `10.20.4.150` matches `/16`, `/24`, and `/25`, so `/25` is preferred if valid. If the machine uses a VPN, VPN software can install more specific split-tunnel routes; checking only the Ethernet default gateway will miss routes pulled into the VPN.

When investigating on Windows, record verbatim `InterfaceAlias`, `NextHop`, mask/prefix, and source IP. `tracert` or `Test-NetConnection` are useful to extend testing, but do not replace proving the route lookup and TCP/TLS/HTTP results.

## 9. Reading Routes on L3 Routers/Switches

On actual router hardware, the key questions are **which table/VRF receives the packet and where the FIB actually forwards it**.

Examples on **Cisco IOS-like** platforms (exact syntax varies by device/version):

~~~text
show ip route
show ip route 10.20.4.201
show ip cef 10.20.4.201 detail
show ip interface brief
show arp
~~~

- `show ip route` reads the routing table from the control plane.
- `show ip route 10.20.4.201` (if the platform supports address lookup) finds the route matching a destination.
- `show ip cef ...` can show forwarding/adjacency details, useful for cross-checking the data plane when a route is in the RIB yet traffic still fails.
- `show arp` helps inspect L2 resolution to the next hop on Ethernet.

With VRFs, specify the right VRF in commands; never check the global table and conclude traffic in another VRF will use it. With BGP/OSPF, `learned`, `installed`, and `advertised` routes are three different states. A router learning a route without installing it in the FIB can be due to policy, next-hop recursion, preference, or hardware limits. Read the relevant platform details before blaming the routing protocol.

**Not every route appearing in control-plane logs is actively used for forwarding.** When investigating a time-sensitive failure, capture snapshots both during normal operation and during the fault, along with reconvergence events, next-hop/interface states, and config changes.

## 10. Reading Routing Tables for IPv6

IPv6 uses 128-bit addresses and similar CIDR notation. The **longest prefix** rule still applies, but IPv6 over Ethernet uses **Neighbor Discovery** instead of ARP and has differences regarding link-local gateways, Router Advertisements, scope, and source address selection policies.

Illustrative table:

| IPv6 Prefix | Illustrative Next Hop |
| --- | --- |
| `::/0` | `2001:db8:ffff::1` |
| `2001:db8:10::/48` | `2001:db8:ffff::2` |
| `2001:db8:10:20::/64` | `2001:db8:ffff::3` |
| `2001:db8:10:20::100/128` | `2001:db8:ffff::4` |

Selection examples:

- Destination `2001:db8:10:20::100` → `/128`.
- Destination `2001:db8:10:20::101` → `/64`.
- Destination `2001:db8:10:30::55` → `/48`.
- Destination `2001:db8:99::1` → default `::/0`.

`2001:db8::/32` is the IPv6 prefix reserved for documentation. In production environments, IPv6 gateways are often **link-local** addresses `fe80::/10` bound to a specific interface; in that case, the interface/scope is essential. The global next hops in the table above are solely to explain LPM.

Checking on Linux:

~~~bash
ip -6 address show
ip -6 rule show
ip -6 route show table main
ip -6 route get 2001:db8:10:20::101
ip -6 neigh show
~~~

For dual-stack applications, success over IPv4 **does not prove** IPv6 works. A hostname with both A and AAAA records may be preferred or raced by the client depending on OS and connection algorithm; record the **actual remote IP** of the failed attempt. IPv6-only failures can be caused by the `::/0` route, policies, IPv6 firewalls, or ND even when the IPv4 table is completely fine.

## 11. A Route Lookup Does Not Describe the Entire Path

A route lookup check gives the *decision at the observation point*. To isolate a connection, distinguish:

~~~mermaid
flowchart LR
    C["Client"] -->|"Dest IP D; client's route"| G1["Gateway 1"]
    G1 -->|"lookup D at G1"| G2["Gateway 2"]
    G2 -->|"lookup D at G2"| S["Server"]
    S -->|"lookup actual source IP"| R["Return path"]
    R --> C
~~~

Suppose the client picks a valid next hop, but an intermediate router has a wrong `10.20.4.0/24` route—the client will still time out. You must inspect routes **on the router where packets were last observed**, not only on the source host.

### 11.1. Using traceroute/tracert Informally and Carefully

On Linux:

~~~bash
traceroute 10.20.4.201

# If the tool supports it, use a TCP probe to the service port.
traceroute -T -p 443 10.20.4.201
~~~

On Windows:

~~~powershell
tracert 10.20.4.201
Test-NetConnection 10.20.4.201 -Port 443
~~~

A hop displaying `*` may be due to a router not replying with ICMP Time Exceeded or rate-limiting ICMP, and **does not prove application packets were dropped at that hop**. Traceroute may use a different 5-tuple/protocol than application traffic; on ECMP networks, each probe may take a different path. If the destination has an ACL blocking ICMP, ping/traceroute results likewise do not directly prove TCP/443 is broken.

When proof is needed, capture SYN/SYN-ACK packets, firewall/flow logs, ingress/egress captures at authorized points, and interface counters over the same time window.

### 11.2. Differences Between Forward Path and Return Path

The client-to-server path and the reply path **do not have to be symmetric**:

- Client sends SYN to server IP D; routers look up **D** at each hop.
- Server sends SYN-ACK to the source IP S that it sees; return-path routers look up **S**, which may not pass through the routers seen on the forward path.
- If NAT is present, the server may see a **public IP after SNAT** instead of the original private IP; the return route must be checked for the translated source IP.
- If stateful firewalls/NAT exist without shared state, return packets traversing a different branch may be dropped even though routes exist in both directions.

For example, client `10.10.1.25` passes through SNAT `198.51.100.25` when connecting to `203.0.113.80`. The server sends SYN-ACK back to **`198.51.100.25`**, not `10.10.1.25`. If you check the server's route to private IP `10.10.1.25` and find it missing/wrong, that **does not explain** the real flow; you must inspect the route to the translated IP and the corresponding NAT mapping.

Minimum two-way checks:

1. On the client, record the remote IP and route lookup to that IP.
2. At the gateway/NAT, verify packets in/out and pre-/post-translation 5-tuples.
3. At the server, confirm the **actual** source IP, the route back to that source IP, and which interface replies leave.
4. Compare captures/logs at the last point still seeing SYN-ACK and the first point not seeing it, avoiding assumptions from a generic timeout.
5. After fixing, re-test with the exact source, destination, protocol, and conditions that failed.

## 12. Policy Routing and ECMP: When One Destination Has Multiple Outcomes

### 12.1. Source-Based Routing

Suppose a firewall/router has two WAN links:

~~~text
Source 10.10.1.0/24 -> table 100 -> default via ISP-A
Source 10.10.2.0/24 -> table 200 -> default via ISP-B
Table main          -> default via ISP-A
~~~

Two clients access the same `203.0.113.80` yet may go over two different ISPs. Reading only `main` and seeing ISP-A misses faults occurring only for the `10.10.2.0/24` group. Beyond source IP, `fwmark` (set by firewall before lookup), ingress interface, and VRF can also switch tables.

Investigation:

- Record source IP, ingress interface, timestamp, and actual TCP session.
- Read policy rules and the **routing table of the matching rule**.
- Run lookup simulations matching source/interface/mark when supported by the OS.
- Check both NAT and routes back to the source; different source NAT across ISPs often affects the return path.
- If failover is configured, check whether the route exists with an unreachable gateway or was withdrawn from the FIB.

### 12.2. ECMP and "One Flow Fails, Another Succeeds"

A route may be installed with multiple equal-cost next hops. Devices typically hash certain flow fields to distribute load; details vary by platform and config:

~~~text
10.20.4.0/24
  nexthop via 192.0.2.3 dev eth0 weight 1
  nexthop via 192.0.2.4 dev eth0 weight 1
~~~

This is an **illustrative description**, not a guarantee that output looks identical on every kernel/device. If the branch via `192.0.2.4` is broken, some TCP flows may time out while others work. A long-lived session can retain the same hash, so retrying on the **same** source/destination port lacks coverage; multiple new flows with different source ports can take different branches.

Evidence needed:

- FIB/multipath group and hash policy on the device.
- Flow logs/per-next-hop counters by branch.
- Packet captures at the egress interface/port of each next hop.
- Timing and failure rates grouped by 5-tuple, not merely reporting "intermittent."

Do not conclude ECMP causes the fault solely because traceroute changes paths; traceroute probes themselves vary source/destination ports and may yield different paths than real traffic.

### 12.3. PBR, Firewall, and VRF Can "Precedence" Main Routes

On many devices, policy-based routing (PBR) can force a next hop/VRF by ACL, DSCP, source, or application; a firewall may apply rules and NAT before/after lookup depending on architecture. If the main route looks "right" yet captures show packets exiting a different port, inspect **PBR, policy priorities, VRFs, NAT, and the FIB** before claiming the OS ignored LPM. LPM still holds within the table context the data plane actually uses; investigation must locate that exact context.

## 13. Diagnosing by Symptom: Routing or Another Layer?

| Symptom | Possible Routing Hypothesis | Evidence Needed to Distinguish |
| --- | --- | --- |
| One IP range loses connectivity, adjacent range works | A more specific `/25` or `/32` route goes to the wrong next hop. | `ip route get`/router lookup for working and failing IPs; compare prefix, gateway, policy. |
| Can ping gateway, cannot reach server | Gateway knows how to receive L2 packets for itself, but lacks/has wrong onward route or firewall blocks. | Routes on gateway, ARP/ND, traceroute/capture/logs per flow. |
| Fails only on IPv6 | IPv6 table/RA/ND/firewall differs from IPv4. | Remote IP, `ip -6 route get`, IPv6 neighbor, logs, and captures. |
| One source subnet fails, another works | Source-based policy routing, VRF, different firewall/NAT. | Read rules/tables by source, actual routes, NAT mappings, and return paths. |
| Some TCP flows fail, some succeed | Broken ECMP branch or asymmetric stateful firewall. | Multipath FIB, hash/next hop, flow logs, bidirectional captures. |
| Route exists yet connection times out | ARP/ND failure, downstream hop error, ACL, MTU, return path, or service. | Check neighbors, interfaces, SYN/SYN-ACK, packet counters, and TLS/HTTP logs. |
| DNS returns wrong or stale IP | Client is looking up routes to a **different IP** than you think. | Resolver/answer, TTL, actual destination IP, route lookup for that exact IP. |
| TCP completes, TLS fails | Routing worked for that TCP handshake; TLS version/SNI/cert or large packets may fail. | TLS alert, cert, MTU/retransmission, packet capture, and server logs. |
| Receives HTTP 503/504 | Some HTTP component responded; gateway/backend or upstream path may fail. | Request ID, upstream timings, proxy/backend logs, route of the **separate upstream connection**. |

**Avoid baseless backward inference:** seeing HTTP 504 does not prove the default route is wrong. Seeing a valid `via` route also does not prove HTTP must succeed. Each piece of evidence only supports inference within its own scope.

## 14. Practice Scenarios

### Scenario A — A Specific Host Is Hijacked by a /32 Route

**Hypothetical context:** Hosts in subnet `10.20.4.0/24` are reachable from network A except server `10.20.4.201`. DNS for `api.example.com` correctly returns `10.20.4.201`. TCP to this IP times out; other IPs in `/24` still work.

Illustrative table on gateway A:

~~~text
10.20.4.0/24 via 192.0.2.3 dev eth0
10.20.4.201/32 via 192.0.2.6 dev eth0
~~~

**Investigation:**

1. Record the DNS result and the **actual server address called**; do not assume hostnames match only one IP.
2. Run lookup for `10.20.4.201` and a control IP `10.20.4.202`.
3. For `.201`, lookup picks `/32` via `192.0.2.6`; for `.202`, it picks `/24` via `192.0.2.3`.
4. Check next hop `192.0.2.6`: interfaces, neighbors, route to `.201`, ACLs, and captures. Determine why the `/32` route was created (testing, host migration, failover...).
5. Once proven that the `/32` next hop no longer serves the server and with a rollback plan ready, edit during a change window per procedure.

**Evidence-backed conclusion:** "Packets to IP `.201` are forwarded via `/32` instead of `/24`; the `/32` next hop does not forward to the server per logs/captures." Do not simply report "gateway is wrong," as the default gateway may still be right.

**Verification:** After remediation, a new lookup for `.201` selects the expected path, SYN/SYN-ACK succeed, and HTTPS returns valid responses from the affected source group. Also check other hosts impacted by the route change.

### Scenario B — Main Route Is Right, Source Traffic Uses Another Table

**Hypothetical context:** Two VLANs access the same service. VLAN 10 (`10.10.1.0/24`) succeeds, VLAN 20 (`10.10.2.0/24`) times out. The gateway's `main` table has default via WAN-A, so operators initially suspect a client firewall.

Illustrative routing policy:

~~~text
100: from 10.10.1.0/24 lookup 100
200: from 10.10.2.0/24 lookup 200

table 100: default via WAN-A
table 200: default via WAN-B
main:      default via WAN-A
~~~

**Investigation:**

1. Obtain the client's actual source address, ingress interface, and destination IP, recording timestamps.
2. Correlate `ip rule` with tables 100/200; verify lookup by source.
3. Observe SYN leaving WAN-B from VLAN 20. If the server receives SYN and sends SYN-ACK yet the gateway does not receive it or NAT mappings mismatch, inspect the **return path and WAN-B state**.
4. Check failover routes, ISP policies, NAT, and next-hop health. Do not withdraw routes for other VLANs without knowing the impact.

**Conclusion:** The `main` route does not represent policy-routed flows. Pinpointing the specific root cause requires captures/logs: WAN-B gateway may be down, return path wrong, or NAT state broken; **policy routing explains the path difference**, but does not by itself prove which WAN-B component drops packets.

**Verification:** Re-test from both VLAN 10 and 20; check next hop, flow logs, TCP/TLS/HTTP, and policy impact during failover.

### Scenario C — Random Per-Flow Failures Due to ECMP

**Hypothetical context:** Users send API requests to `203.0.113.80:443`. Roughly 30% of new TCP sessions time out while others finish. DNS and server CPU are stable; the gateway has two ECMP branches for the same prefix to the service.

**Hypothetical data:**

| Flow Group by Next Hop | Tested Sessions | Timeouts | Rate |
| --- | ---: | ---: | ---: |
| Via next hop A | 100 | 0 | 0% |
| Via next hop B | 100 | 58 | 58% |

**Investigation:**

1. Confirm the FIB has two next hops for the same route and how hashing distributes flows.
2. Tag new flows with IDs; record source port, destination, protocol, and actual next hop (not just gateway IPs on paper).
3. Capture SYN/SYN-ACK on both branches. Suppose B sees SYN traverse with no reply, or replies arrive through another firewall lacking state.
4. Inspect return routes/NAT/firewalls, interface state, and device logs on branch B; only assign root cause once the packet-loss point is found.

**Interim conclusion:** Intermittent failures correspond to **ECMP next-hop B**, needing evidence explaining why that branch fails to complete TCP. Do not conclude the entire routing protocol is broken when the table may still reflect paths the control plane believes are valid.

**Verification:** After remediating the next-hop/infrastructure per procedure, test multiple new flows with varying source ports under comparable load; confirm both branches complete TCP/TLS/HTTP.

### Scenario D — IPv4 Works, IPv6 Takes Wrong Default

**Hypothetical context:** A service has both A and AAAA records. Some clients succeed over IPv4; clients preferring IPv6 report timeouts. Staff only checked IPv4 `ip route get` and saw nothing unusual.

**Measurement:** Record DNS A/AAAA, the remote IP of each attempt, and compare:

~~~bash
ip -4 route get 203.0.113.80
ip -6 route get 2001:db8:10:20::100
~~~

If the IPv6 lookup chooses `::/0` via an unreachable gateway or hits a wrong more-specific `/64` route, check RA/ND, the IPv6 next hop, IPv6 firewall logs, and capture SYN/SYN-ACK (if HTTP over TCP) or the relevant protocol. Never treat IPv4 results as validating the entire dual stack.

**Verification:** Both IPv4 and IPv6 take expected paths, and TCP/TLS/HTTP succeed—not just reporting "general connectivity is fine."

## 15. LPM Calculation Exercise

Suppose a **single routing table** has the following entries; all routes are valid with no other policies:

~~~text
0.0.0.0/0           via G0
172.16.0.0/12       via G1
172.16.8.0/24       via G2
172.16.8.128/25     via G3
172.16.8.160/27     via G4
172.16.8.170/32     via G5
192.168.0.0/16      via G6
~~~

Determine the next hop and longest matching route for these destinations:

| Destination Address | Notable Matching Prefixes | Correct Next Hop |
| --- | --- | --- |
| `172.16.8.170` | /12, /24, /25, /27, /32 | **G5** via /32 |
| `172.16.8.177` | /12, /24, /25, /27 | **G4** via /27 (range .160–.191) |
| `172.16.8.144` | /12, /24, /25 | **G3** via /25 (range .128–.255) |
| `172.16.8.100` | /12, /24 | **G2** via /24 |
| `172.19.10.2` | /12 | **G1** via /12 (172.16.0.0–172.31.255.255) |
| `192.168.10.20` | /16 | **G6** via /16 |
| `198.51.100.20` | /0 | **G0** via default |

**Self-check:** to compute the range of `172.16.8.160/27`, `/27` uses 27 network bits leaving 5 host bits → blocks of 32 addresses in the last octet. Consecutive blocks are `.128`–`.159`, **`.160`–`.191`**, `.192`–`.223`. Address `.177` lies in the block starting at `.160`; `.144` does not.

If you replace `172.16.8.170/32` with a `blackhole` route, `.170` will not go to G4 even though `/27` contains it; the `/32` route wins on specificity, and its action is drop.

## 16. Commands to Correlate DNS, Routes, Next Hop, and Service

A short workflow on Linux when users report "cannot access `app.example.com`":

### 16.1. Determine Actual Destination and Source IP

~~~bash
# DNS is only the first step; record A/AAAA and resolver.
dig +time=2 +tries=1 app.example.com A
dig +time=2 +tries=1 app.example.com AAAA

# Check IPs/interfaces and policy.
ip -br address
ip -4 rule show
ip -4 route show table main
~~~

`dig` may use a different resolver than the application, especially if a browser uses DNS-over-HTTPS or its own cache. Record the IP **actually connected to**, such as cURL's `remote_ip`, PCAP, or client logs, rather than assuming all requests use the A record just returned.

### 16.2. Query the Route for the Exact Destination IP

~~~bash
# Example uses documentation IPs only; substitute the authorized endpoint IP.
ip -4 route get 203.0.113.80

# Check neighbor/ARP if the next hop is over Ethernet.
ip neigh show
~~~

If output states `via 192.0.2.254 dev eth0` yet `ip neigh` shows the gateway as `FAILED` or `INCOMPLETE`, inspect VLAN/L2/ARP on that link. Once the gateway ARPs properly yet the destination still times out, investigate downstream hops and the return path.

### 16.3. Check TCP, TLS, and HTTP

~~~bash
# Can TCP port 443 be opened?
nc -vz -w 3 app.example.com 443

# Verify TLS with proper SNI and hostname.
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -brief </dev/null

# Record remote IP, HTTP code, and phase timings.
curl --retry 0 -sS --connect-timeout 3 --max-time 15 \
  -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

A successful `nc` only proves a TCP connect; `s_client` checks TLS against OpenSSL's trust store/hostname; cURL/HTTP evaluates the real response. With cURL, timing metrics are **cumulative from the start of the request**; do not add `tcp + tls` to get total. An HTTP 503 can be an upstream or app error and does not prove a bad route.

If DNS returns multiple IPs and some have distinct routes, run controlled tests per IP while keeping hostname/SNI:

~~~bash
curl --resolve app.example.com:443:203.0.113.80 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -o /dev/null -w 'http=%{http_code} remote=%{remote_ip}\n' \
  https://app.example.com/health
~~~

`--resolve` can be affected by proxies/cURL config; document the actual connection path. Never use `-k` to bypass TLS verification just because a connection fails.

### 16.4. Before Concluding a Routing Fault

Ask in order:

1. Which exact destination IP and source IP does the packet use? Are NAT/proxy/VPN involved?
2. Did you read the right table, VRF/namespace, and policies?
3. Which prefix was selected? Are there more specific/host/blackhole routes?
4. Are that gateway and interface actually up, neighbor resolved, and counters normal?
5. Which prefix does the next router look up? Are ACLs, tunnels, ECMP, MTU, or firewall state affecting it?
6. Does the server receive the packet and reply to the actual source IP? What is the return path?
7. If TCP works, is the fault in TLS/HTTP/backend?
8. Is the result reproducible from both the failing source and a control source under comparable timing?

Without sufficient evidence, record "**not yet determined whether routing or firewall at the next hop is at fault**" rather than altering gateways.

## 17. Routing Fault Isolation Report Template

~~~text
INCIDENT:
Ticket ID / UTC time, timezone, investigator:
Symptom and affected user group:
Application/hostname/port, IPv4 or IPv6:
ACTUAL destination IP of failing request:
Pre-NAT / post-NAT source IP (if applicable):
Packet origin point (host/container/VRF/interface):
Proxy/VPN/LB present or not:

DNS:
Resolver, A/AAAA, TTL/answer and timestamp:
Does the IP actually used match the newly resolved IP?

ROUTE LOOKUP AT SOURCE:
ip rule/PBR/VRF/namespace:
Queried table, longest matching prefix:
Route type, gateway, outgoing interface, source IP:
Metric/distance/ECMP (only when relevant):
Neighbor/ARP/ND and interface counters:

DOWNSTREAM HOPS:
Points with SYN/traffic packet captures:
Next hop used on each router:
RIB vs. FIB, policy/NAT/ACL/tunnel where relevant:
Last point still seeing packets and first point not seeing them:

RETURN PATH:
Which source IP does the server see?
Route lookup from server to that source IP:
Do reply packets leave the server and reach the right NAT/client?
Are stateful firewalls, different policies, or asymmetric paths involved?

UPPER-LAYER EVIDENCE:
TCP SYN/SYN-ACK/ACK and timeouts:
TLS handshake/certificate/SNI if applicable:
HTTP code, upstream logs, and request ID if applicable:

CONCLUSION AND VERIFICATION:
Hypotheses tested and control checks:
Proven cause / remaining uncertainty:
Approved change, impact, and rollback:
Before/after route lookup, before/after TCP/TLS/HTTP:
Verification with affected users/sources and monitoring window:
~~~

Example of a clear conclusion: **"At 09:10 UTC, connections from VLAN A to `10.20.4.201` follow a `/32` route via gateway X, whereas `10.20.4.202` follows `/24` via gateway Y. Gateway X does not forward packets to the server per egress interface capture. Evidence isolates the fault along the `/32` path; must confirm the route owner before making changes."** This report explains *why one IP fails* and *which segment to check*, instead of writing "network has an issue."

## 18. Self-Check Exercises and Answers

### Exercise 1 — Metric and Prefix

A routing table has `10.50.0.0/16 via A metric 10` and `10.50.8.0/24 via B metric 500`. Which next hop does destination `10.50.8.42` use?

**Answer:** If both routes are valid in the queried table, **B** is chosen because `/24` is longer than `/16`. The `/16`'s metric of 10 does not beat `/24`; metrics apply among routes to an equivalent destination/prefix per platform rules.

### Exercise 2 — /27 Notation

Routes `172.16.8.160/27 via G1` and `172.16.8.128/25 via G2` coexist. Where does `172.16.8.190` go? Where does `172.16.8.200` go?

**Answer:** `.190` falls in `.160`–`.191`, matching `/27`, so it goes to **G1**. `.200` is outside `/27` but inside `.128`–`.255`, so it goes to **G2**.

### Exercise 3 — Missing Default Route

A host has `10.20.0.0/16` and `192.168.1.0/24`, no `0.0.0.0/0`, and no more specific route for `203.0.113.80`. What happens according to that table?

**Answer:** There is no matching route for the destination in the hypothetical context, so the host/router cannot forward per that table; the OS may report "network unreachable" or emit ICMP errors depending on where it occurs. Still check policies/VRFs, other tables, and actually installed routes before declaring the whole system has no path.

### Exercise 4 — /32 Route with Blackhole

There are `10.20.4.0/24 via A` and `blackhole 10.20.4.201/32`. Why is `10.20.4.200` reachable while `.201` fails?

**Answer:** `/32` matches only `.201` and is more specific than `/24`, so the drop action applies; `.200` matches `/24` and goes to A. Verify whether the blackhole route is intentional or a bad change before touching the configuration.

### Exercise 5 — Source Policy

Two hosts with different source IPs call the same `api.example.com` with different outcomes; on the gateway, `main` has default via ISP-A. What check is missing?

**Answer:** Read policy rules, the table selected by source/mark/VRF, and run lookups with the exact source; also correlate NAT/return path. A valid `main` table does not guarantee flows from both hosts use ISP-A.

### Exercise 6 — ECMP and Testing

A TCP flow always succeeds; retrying the same IP and port multiple times keeps succeeding. Can you rule out a broken ECMP branch?

**Answer:** No. Hashing may consistently select the same branch for flows with identical characteristics. Test additional valid flows with different source ports/sources in a controlled manner; collect next-hop counters and capture both branches to see where failing flows go.

### Exercise 7 — Return Path Through NAT

Client `10.10.1.25` accesses the Internet via SNAT `198.51.100.25`. The server sees source `198.51.100.25`. To check the return path on the server, which IP should you look up?

**Answer:** Look up **`198.51.100.25`**, the actual source IP of the connection seen at the server; check the NAT mapping to verify replies translate back to the client. Looking up private IP `10.10.1.25` on the server does not simulate this flow's return path.

### Exercise 8 — Valid Route Yet TLS Times Out

`ip route get` returns the expected next hop and `ping` to the gateway succeeds. `curl` to HTTPS times out during the TLS handshake. Can you conclude routing is valid end-to-end?

**Answer:** Not yet. `route get` only reflects local lookup; pinging the gateway does not prove TCP/TLS to the server. Separate TCP SYN/SYN-ACK, TLS packets, packet loss/MTU, return path, firewalls, server TLS logs, and actual DNS/destination IP.

### Exercise 9 — IPv6 and Dual-Stack

A hostname has A and AAAA records. IPv4 cURL succeeds, while IPv6 cURL fails. An engineer checks only the IPv4 table and concludes "the network is healthy." Where is the mistake?

**Answer:** Each address family has its own routing tables/policies/firewalls/neighbors. You must find the remote IP of the IPv6 request, run `ip -6 route get`, check ND, RA/gateway, IPv6 firewall, and compare with the return path; IPv4 success does not guarantee IPv6.

## 19. Verification Checklist Before Closing an Incident

- [ ] Identified the actual destination IP of the failing request, IP version, source, and proxy/NAT/VPN context.
- [ ] Calculated CIDR accurately and identified the **longest prefix matching the destination**; checked host, blackhole, connected, default routes, and route types.
- [ ] Checked the corresponding **policy/VRF/table**; did not assume only the `main` table exists.
- [ ] Distinguished LPM from metric/route preference and ECMP; did not pick routes by display order.
- [ ] Checked next hop/interface, ARP/ND, link status, and FIB if needed.
- [ ] Observed relevant hops and the **return path** to the actual source IP, especially with NAT or stateful firewalls.
- [ ] Correlated routing results with TCP/TLS/HTTP evidence, logs, and captures; did not blame every timeout on routing.
- [ ] If routes/policies were changed, followed change procedures with impact assessment, controls, and rollback.
- [ ] Re-measured with the same source/destination/port/conditions and affected user group; checked peak hours/failover if intermittent.
- [ ] Report clearly distinguishes collected evidence, proven causes vs. remaining hypotheses, and ongoing monitoring window.

**Closing principle:** Route lookup by destination IP prioritizes the **longest eligible matching prefix within the active table and policy**. A lookup result is only a **decision at a single point**; you must verify the next hop, downstream routers, the return path, and the actual service. When you consistently tie the specific destination, specific source, selected route, and observed packets onto a single timeline, isolating routing faults becomes reproducible verification rather than guesswork.
