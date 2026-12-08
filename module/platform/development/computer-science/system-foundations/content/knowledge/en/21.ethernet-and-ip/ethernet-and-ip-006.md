# Routers, Default Gateways, and Longest Prefix Match Route Lookup

When a computer sends an IP packet, it must decide whether the packet can be delivered directly on the local network or must be sent to a router. The router then selects the outgoing interface and **next hop** based on its routing table. When multiple routes match the destination address, the **Longest Prefix Match (LPM)** rule chooses the route with the longest network prefix—that is, the most specific route.

On a personal computer, the **default gateway** is typically the nearest router the machine uses for traffic to networks lacking a more specific route. On a router, a default route can also serve as a fallback path when no more specific route matches. Understanding the relationship between the routing table, next hop, gateway, and LPM explains why a packet traverses a particular router, why a `/24` route beats a `/16`, and why a packet is dropped when no route exists.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish routing from forwarding and explain a router's role at the network layer.
- Explain the routing table, Routing Information Base (RIB), and Forwarding Information Base (FIB).
- Distinguish directly connected routes (*connected routes*), next-hop routes, and default routes.
- Explain the default gateway on a host and on a router.
- Apply longest-prefix match to overlapping IPv4 and IPv6 routes.
- Distinguish prefix length from metric, administrative distance, and ECMP.
- Explain how a router finds the next hop's MAC using ARP or IPv6 Neighbor Discovery.
- Describe link-layer and IP-layer changes when a router forwards a packet.
- Recognize policy routing and scenarios with multiple routing tables.
- Use `ip route`, `ip rule`, `ip neigh`, and `ip route get` to diagnose routing decisions on Linux.

## 1. What Problem Does a Router Solve?

An IP network is commonly divided into multiple subnets. Devices in the same subnet can send frames directly over the Layer 2 link. When the destination resides in a different subnet, the host sends the packet to a router so the router can forward it across one or more intermediate networks.

A **router** is a device that forwards packets between IP networks. It reads the destination IP address, consults routing information, and selects the next hop or outgoing interface. A router does not need to inspect full application payload contents to forward ordinary packets; forwarding decisions rely primarily on network headers and routing state.

```mermaid
flowchart LR
    A[Host A<br/>192.168.10.20/24] -->|LAN 1| R1[Router R1]
    R1 -->|Transit network| R2[Router R2]
    R2 -->|LAN 2| B[Server B<br/>10.40.2.15/24]
```

In the example, Host A wants to send to Server B in a different subnet. Host A sends the frame to the default router on LAN 1. R1 looks up the route to `10.40.2.15` and forwards the packet to next hop R2. R2 has a directly connected route to LAN 2 and sends the frame to Server B.

### Layer 2 switches vs. Layer 3 routers

- A Layer 2 switch forwards frames within an Ethernet/VLAN domain based on MAC addresses and a MAC table.
- A router forwards packets between IP networks based on IP addresses and a routing table.
- A Layer 3 switch combines switching functions with IP routing.

A single physical device can perform both types of functions. The key is distinguishing link-local frame switching from inter-subnet packet routing.

## 2. Routing and Forwarding

These two terms are related but distinct:

- **Routing:** the process of learning topology and computing or receiving paths capable of reaching destination networks. Routes can come from static configuration or protocols such as OSPF, IS-IS, BGP, or RIP.
- **Forwarding:** the action of processing each incoming packet and sending it out the chosen interface/next hop.

Routers typically maintain two logical structures:

- **RIB (Routing Information Base):** the collection of routes known to the router, including route source, prefix, next hop, metric, and related metadata. Multiple candidate routes may exist for the same prefix.
- **FIB (Forwarding Information Base):** a structure optimized for forwarding lookups; it holds the selected routes and information needed to forward packets quickly.

Not every route in the RIB is installed in the FIB. A router may learn multiple paths to the same network and choose only the best route, or install multiple equal-cost next hops if ECMP is supported.

```mermaid
flowchart TD
    STATIC[Static routes] --> RIB[RIB: candidate routes]
    OSPF[OSPF / IS-IS] --> RIB
    BGP[BGP] --> RIB
    RIB --> SELECT[Select route by policy and preference]
    SELECT --> FIB[FIB: routes used for forwarding]
    PACKET[Incoming packet] --> LOOKUP[Look up destination IP]
    FIB --> LOOKUP
    LOOKUP --> ACTION[Select next hop and outgoing interface]
```

Routing protocols govern which routes the router learns and selects in the control plane. When a packet needs forwarding, the forwarding plane uses the FIB to find the matching route for the destination address.

## 3. What Does a Routing Table Entry Contain?

A route entry typically describes:

- **Destination prefix:** target network and prefix length, e.g., `10.40.0.0/16`.
- **Next hop / gateway:** the next router to send the packet to, if the route goes through another router.
- **Outgoing interface:** the interface used to transmit the frame, e.g., `eth0`.
- **Metric / cost:** value used to compare routes in certain selection contexts.
- **Route source / protocol:** whether the route was statically configured, derived from a directly connected interface, or learned via a protocol.
- **Flags / scope / type:** additional information about the route's scope and action.

Illustrative routing table:

| Destination | Next hop | Interface | Meaning |
|---|---|---|---|
| `192.168.10.0/24` | direct | `eth0` | LAN network attached to the interface |
| `10.40.0.0/16` | `192.168.10.1` | `eth0` | Send 10.40.0.0/16 via the next router |
| `172.20.5.0/24` | `192.168.10.254` | `eth0` | Send specific subnet via a different gateway |
| `0.0.0.0/0` | `192.168.10.1` | `eth0` | Default route for remaining IPv4 destinations |

The addresses in the table are documentation examples. The next hop must be resolvable on the outgoing interface; simply entering a gateway address does not guarantee packets can reach that gateway.

### Recursive next-hop resolution

For a route via a gateway, the router must also know how to reach the gateway address itself. For example, a route to `10.40.0.0/16` via `192.168.10.1` works only if the router has another route that reaches `192.168.10.1`, typically the connected route on LAN `192.168.10.0/24`. Looking up a route to resolve the next-hop address is called **recursive next-hop resolution**.

Resolution must terminate at an interface/link capable of sending frames. If the next hop cannot be resolved, the route may not be installed as active in the FIB or packets cannot be sent; exact behavior depends on the platform. Configuring a route via an unreachable gateway typically leads to errors or an inactive route.

## 4. Connected Routes, Gateway Routes, and Default Routes

### Directly connected route (connected route)

When an interface is configured with `192.168.10.20/24`, the OS automatically creates a directly connected route to `192.168.10.0/24`. If the destination is `192.168.10.55`, the host can transmit directly on Ethernet after resolving the destination's MAC via ARP.

For a connected route, the link-layer next hop is the destination device itself on the link; no intermediate router is needed for that subnet.

### Route via a gateway

If the destination is `10.40.2.15`, it does not belong to `192.168.10.0/24`. The host selects a route via a gateway, such as `192.168.10.1`. The host does not resolve the remote server's MAC; it resolves the gateway's MAC and sends the frame to the gateway.

### Default route

The default route has the shortest prefix, matching all addresses when no more specific route exists:

- IPv4: `0.0.0.0/0`
- IPv6: `::/0`

The default route typically points to a router the host can reach directly. On a host, that is usually the default gateway provided by DHCP, Router Advertisement, or manual configuration.

The default route does not mean "send packets to IP address 0.0.0.0." `0.0.0.0/0` is the prefix representing all IPv4 addresses; the next hop is the gateway address listed in the route.

## 5. How Does a Default Gateway Work on a Host?

Suppose a laptop has the configuration:

```text
IPv4 address : 192.168.10.20
Subnet mask  : 255.255.255.0 (/24)
Gateway      : 192.168.10.1
DNS resolver : 192.168.10.53
```

When sending to `192.168.10.80`, the laptop sees the destination lies in the `/24` subnet, so it sends directly on the LAN. When sending to `203.0.113.40`, the laptop sees the destination lies outside the subnet and uses the default route via `192.168.10.1`.

```mermaid
flowchart TD
    START[Application requests send to dest IP] --> ROUTE[Consult routing table]
    ROUTE --> MATCH{Matching route exists?}
    MATCH -->|No| NOROUTE[No route: report error or drop packet]
    MATCH -->|Yes| PREFIX{Connected or via gateway?}
    PREFIX -->|Connected| DESTMAC[Find MAC of destination IP]
    PREFIX -->|Via gateway| GWMAC[Find MAC of next-hop gateway]
    DESTMAC --> SEND[Build frame and transmit]
    GWMAC --> SEND
```

The gateway usually resides in the same subnet as the host because the host must send frames to the gateway on the current link. With IPv6, the default router is typically advertised via Router Advertisement and may use a link-local address such as `fe80::1`; when inspecting or configuring it, the interface must also be specified because link-local addresses are meaningful only within their link.

### DNS is not the gateway

A DNS resolver translates domain names into IP addresses. A gateway forwards packets to other networks. The two configurations play distinct roles: DNS can resolve names accurately while connections still fail if the route or gateway is wrong; conversely, a valid route will not resolve domain names if DNS is broken.

## 6. Longest Prefix Match (LPM)

A router may have multiple routes that match the same destination address. **Longest Prefix Match** selects the route with the highest number of prefix bits among the matching routes.

Example:

- `10.0.0.0/8` covers a broad address block.
- `10.20.0.0/16` is more specific and sits inside `10.0.0.0/8`.
- `10.20.30.0/24` is even more specific.
- `10.20.30.128/25` is more specific than `10.20.30.0/24` for the upper half of those addresses.

Prefix `/25` is longer than `/24`, `/16`, and `/8`, so if all match the same destination, `/25` is selected.

### IPv4 routing table example

Suppose a router has the following routes:

| Destination prefix | Example next hop | Prefix length |
|---|---|---:|
| `10.0.0.0/8` | `192.0.2.1` | 8 |
| `10.20.0.0/16` | `192.0.2.2` | 16 |
| `10.20.30.0/24` | `192.0.2.3` | 24 |
| `10.20.30.128/25` | `192.0.2.4` | 25 |
| `0.0.0.0/0` | `192.0.2.254` | 0 |

The next hops are documentation examples. Assume all are reachable and belong to the same routing table being queried.

| Destination address | Notable matching prefixes | Selected route |
|---|---|---|
| `10.20.30.200` | `/8`, `/16`, `/24`, `/25` | `10.20.30.128/25` |
| `10.20.30.70` | `/8`, `/16`, `/24` | `10.20.30.0/24` |
| `10.20.40.9` | `/8`, `/16` | `10.20.0.0/16` |
| `10.21.1.1` | `/8` | `10.0.0.0/8` |
| `8.8.8.8` | `/0` | `0.0.0.0/0` |

Address `10.20.30.200` falls in `10.20.30.128` through `10.20.30.255`, matching `/25`. Address `10.20.30.70` is inside the `/24` subnet but not `/25`, so `/24` is selected.

### Summary routes and more-specific routes

Hierarchical routing commonly uses **route aggregation** to advertise a summary prefix instead of many smaller subnets. For instance, `10.20.0.0/16` can represent many `/24` networks inside it. If a router also has a specific route `10.20.30.0/24`, packets to that subnet choose `/24`; packets to other subnets inside `/16` use the summary route unless a longer prefix exists.

LPM allows a more specific route to override the forwarding behavior of a summary route. This is useful when routing most of an address block one way while steering a single subnet along a different path.

### Bit-level view

Prefix `/24` compares the first 24 bits of the destination address against the first 24 bits of the network. Prefix `/25` compares the 25th bit as well. The more bits matched, the more specific the route.

```text
10.20.30.0/24       00001010.00010100.00011110.0xxxxxxx
10.20.30.128/25     00001010.00010100.00011110.1xxxxxxx
                                                ^
                                    25th bit distinguishes upper half
```

LPM does not choose the route with the fewest hops or lowest metric across all prefixes. LPM first selects the longest matching prefix; other preference rules apply only when multiple candidate routes share the same prefix or due to system routing policy.

## 7. LPM with IPv6

IPv6 uses 128-bit addresses and also applies longest-prefix match. Suppose a table contains:

| IPv6 prefix | Length |
|---|---:|
| `2001:db8::/32` | 32 |
| `2001:db8:1200::/40` | 40 |
| `2001:db8:1234::/48` | 48 |
| `::/0` | 0 |

Result:

| Destination address | Longest matching route |
|---|---|
| `2001:db8:1234:abcd::1` | `2001:db8:1234::/48` |
| `2001:db8:12ff::1` | `2001:db8:1200::/40` |
| `2001:db8:abcd::1` | `2001:db8::/32` |
| `2001:4860:4860::8888` | `::/0` |

`2001:db8::/32` prefixes are reserved for documentation and examples, not public Internet routing.

The IPv6 default route is `::/0`. On a host, the default router is normally learned via IPv6 Router Advertisement; DHCPv6 can assign other parameters but does not always provide a default router. Router Advertisement and IPv6 configuration mechanisms should be considered separately from DHCPv4.

## 8. Prefix Length, Metric, and Route Preference

Three commonly confused concepts:

- **Prefix length:** length of the network prefix; determines route specificity in LPM.
- **Metric / cost:** value used to compare routes to the same destination according to OS or routing protocol rules.
- **Administrative distance / route preference:** concept used by some router platforms to rank trustworthiness/priority across different route sources, such as static, OSPF, and BGP. Naming and rules vary by vendor.

For example, a router has two routes for the same prefix `10.40.0.0/16`:

| Prefix | Next hop | Example metric |
|---|---|---:|
| `10.40.0.0/16` | `192.0.2.10` | 20 |
| `10.40.0.0/16` | `192.0.2.20` | 50 |

If both routes have the same source/priority and the platform prefers lower metrics, the route via `192.0.2.10` is chosen. However, a `/24` route with a higher metric still normally beats a `/16` route when both match, because `/24` is more specific under LPM.

There is no universal metric rule across all protocols and operating systems. OSPF uses cost, RIP uses hop count, and BGP uses its own path attributes and selection algorithm. Those rules determine which candidate route is installed for a prefix; LPM determines which prefix best matches at forwarding time.

## 9. Equal-Cost Multi-Path (ECMP)

If multiple next hops share the same prefix and are considered equivalent by policy, a router can install multiple paths in the FIB using **ECMP** (*Equal-Cost Multi-Path*).

Example:

```text
10.50.0.0/16
  via 192.0.2.10 dev eth0
  via 198.51.100.10 dev eth1
```

A router can distribute flows across multiple next hops. Many devices hash on IP addresses, ports, and protocol so packets belonging to the same flow follow the same path, avoiding packet reordering. Hashing algorithms and input fields depend on the platform.

ECMP does not mean every packet is strictly round-robined per packet across paths. Nor does it mean paths of different prefix lengths are treated equally; LPM still identifies the most specific prefix before considering that route's next hops.

## 10. From Selected Route to Next-Hop MAC Address

Route lookup answers "which interface and next-hop IP should the packet be sent through?" To transmit an Ethernet frame, the device also needs the destination MAC on the current link.

- For IPv4 on Ethernet, **ARP** finds the MAC corresponding to the next-hop IPv4 address.
- For IPv6, **Neighbor Discovery (NDP)** uses ICMPv6 to find the neighbor's link-layer address.

If the route is a connected route, the on-link next hop is the destination IP itself. If the route goes through a gateway, the next hop is the gateway's IP. A host does not ARP for a remote server's IP; it ARPs for the gateway.

### Example packet traversing two routers

Host A sends to Server B via R1 and R2:

```text
Hop 1: Host A -> R1
  Ethernet source MAC = Host A MAC
  Ethernet dest MAC   = R1 LAN interface MAC
  IP source           = Host A IP
  IP destination      = Server B IP

Hop 2: R1 -> R2
  Ethernet source MAC = R1 outgoing interface MAC
  Ethernet dest MAC   = R2 next-hop MAC
  IP source           = Host A IP
  IP destination      = Server B IP

Hop 3: R2 -> Server B
  Ethernet source MAC = R2 LAN interface MAC
  Ethernet dest MAC   = Server B MAC
  IP source           = Host A IP
  IP destination      = Server B IP
```

There is no NAT in this example, so source/destination IPs are preserved across routers. Source/destination MACs change per link because each router strips the incoming frame and encapsulates the packet in a new frame for the next link.

### Routers update TTL or Hop Limit

Each IPv4 router decrements the TTL field by at least one when forwarding and updates the IPv4 header checksum. For IPv6, routers decrement Hop Limit; IPv6 has no header checksum. If TTL/Hop Limit reaches zero, the router drops the packet and typically sends ICMP Time Exceeded subject to conditions and policy.

TTL/Hop Limit prevents packets from looping indefinitely when routing errors occur. This is also the basis for traceroute/tracert tools.

## 11. When Does a Router Have No Route?

If no prefix matches and no default route applies, the router does not know where to forward the packet. Depending on device type, policy, and context, the packet may be dropped; the router may send ICMP Destination Unreachable or another error message.

Explicit routes such as `unreachable`, `prohibit`, or `blackhole` can be configured to define custom behavior:

- **unreachable:** drops the packet and reports destination unreachable per OS semantics.
- **prohibit:** drops the packet and reports administratively prohibited.
- **blackhole:** drops the packet silently without sending error replies.

These special routes are commonly used in network administration, loop prevention, or policy enforcement. Exact syntax and responses depend on the platform.

## 12. Multiple Interfaces, Multiple Gateways, and Asymmetric Routing

A machine can have Ethernet, Wi-Fi, VPN, and virtual interfaces active simultaneously. In that situation, multiple default routes or multiple routes to the same prefix may exist. The final decision can depend on:

- Destination prefix and LPM.
- Metric or route preference.
- Incoming interface, source address, firewall mark, or other policy criteria.
- Selected routing table.
- VRF or network namespace.

Outbound and return paths can differ (**asymmetric routing**). This is not automatically an error; the Internet routinely exhibits asymmetric routing. However, stateful firewalls, NAT, or stateful applications can encounter issues if return traffic passes through a device that lacks the corresponding state.

### Policy routing

Some systems select a routing table based on source, destination, incoming interface, mark, or other rules before performing prefix lookup in the chosen table. This is called **policy routing**. On Linux, `ip rule` displays rules in the Routing Policy Database (RPDB), while `ip route` displays routes within each table.

Therefore, when troubleshooting Linux, inspecting only the `main` table may be insufficient. You must check `ip rule show` and the relevant tables. LPM is applied within the table selected by the rule; the outcome also depends on route type and policy.

## 13. Reading the Linux Routing Table

The following commands only inspect state:

```bash
ip -4 route show
ip -6 route show
ip rule show
ip neigh show
```

Sample IPv4 output:

```text
default via 192.0.2.1 dev eth0 proto dhcp metric 100
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
10.40.0.0/16 via 192.0.2.254 dev eth0 metric 50
```

Interpretation:

- `default via 192.0.2.1`: default route via gateway `192.0.2.1`.
- `dev eth0`: transmit out interface `eth0`.
- `192.0.2.0/24 dev eth0 scope link`: subnet directly attached to the interface.
- `src 192.0.2.10`: preferred source address suggested for this route in appropriate contexts.
- `proto dhcp` or `proto kernel`: route origin information.
- `metric 100`: relative priority value used by Linux when selecting routes in the corresponding context.

### Querying which route the kernel will choose

```bash
ip route get 203.0.113.40
ip -6 route get 2001:db8:1234::10
```

`ip route get` asks the kernel to perform a route lookup for the specified destination and prints the chosen interface, next hop, and source info. Source or interface parameters can be added to simulate policy lookups.

### Viewing the neighbor cache

```bash
ip neigh show
```

This command displays learned IPv4/IPv6 neighbors, reachability states, and link-layer addresses. If a route selects a gateway whose neighbor entry fails to resolve, packets may be queued or dropped after resolution times out.

### Tracing paths through routers

```bash
traceroute 203.0.113.40
tracepath 203.0.113.40
```

On Windows:

```powershell
route print
tracert 203.0.113.40
```

Traceroute incrementally increases TTL/Hop Limit to observe routers returning ICMP Time Exceeded. Some routers filter or rate-limit ICMP, so `*` does not necessarily mean data packets cannot traverse that router.

## 14. Configuring Routes: Illustrative Examples

On Linux, the commands below illustrate route-addition syntax. They modify live network state, so run them only in a lab or once the exact interface and gateway are verified.

```bash
# Route to a specific subnet via a gateway
sudo ip route add 10.40.0.0/16 via 192.0.2.254 dev eth0

# IPv4 default route
sudo ip route add default via 192.0.2.1 dev eth0

# IPv6 route via a link-local router; interface must be specified
sudo ip -6 route add default via fe80::1 dev eth0
```

To remove a route added in a lab, the typical syntax is `ip route del ...` with matching prefix/next-hop/interface. If routes are managed by NetworkManager, systemd-networkd, DHCP, or a routing daemon, manual changes may be overwritten when configuration reapplies.

On Linux, `ip route replace` can replace or add a matching route. Avoid replacing the default route on a machine accessed remotely without a recovery path, as management connectivity can be lost.

## 15. LPM Practice Exercise

Consider the following routes in the same routing table:

| Prefix | Next hop |
|---|---|
| `0.0.0.0/0` | `192.0.2.1` |
| `172.16.0.0/12` | `192.0.2.2` |
| `172.20.0.0/16` | `192.0.2.3` |
| `172.20.8.0/21` | `192.0.2.4` |
| `172.20.10.0/24` | `192.0.2.5` |

Determine the selected route for each destination:

| Destination address | Selected route | Reason |
|---|---|---|
| `172.20.10.25` | `172.20.10.0/24` | Matches `/12`, `/16`, `/21`, `/24`; `/24` is longest |
| `172.20.9.10` | `172.20.8.0/21` | Matches `/12`, `/16`, `/21`; `/21` is longest |
| `172.20.40.1` | `172.20.0.0/16` | Outside `/21`; `/16` is longer than `/12` |
| `172.25.1.1` | `172.16.0.0/12` | Matches `/12`, does not match `/16` |
| `8.8.8.8` | `0.0.0.0/0` | Matches only the default route |

### Reasoning questions

1. If `172.20.10.0/24` is added with metric 500, will it lose to `172.20.0.0/16` with metric 10 for destination `172.20.10.25`? Explain.
2. If two next hops share the same `/24` prefix and equal priority, what can the router do?
3. If the default route is deleted, is there any matching route left for `8.8.8.8`?
4. If a `/24` route exists but its gateway fails MAC resolution, does LPM automatically fall back to another `/16` route? This depends on FIB installation behavior and platform; do not assume every system falls back automatically when the best route's next hop fails.

Hint: LPM selects the most specific prefix before evaluating metrics among equivalent routes. ECMP can utilize multiple next hops if paths are considered equal. Without a matching route, a packet has no normal forwarding path.

## 16. Common Mistakes When Troubleshooting Routing

**Confusing the default gateway with the DNS resolver.** A gateway forwards packets to other networks; DNS resolves domain names.

**Thinking the default route is always used.** More specific routes such as `/24` or `/16` are chosen ahead of `0.0.0.0/0` within the same table and lookup scope.

**Picking the lowest metric across all prefixes.** LPM determines the most specific prefix first; metric compares routes within the same destination/priority context per platform rules.

**Thinking a router needs the final destination host's MAC.** A router only needs the MAC of the next hop on the current outgoing link; MACs change at every hop.

**Thinking the IP header always changes at every router.** Standard routers preserve source/destination IP, decrement TTL/Hop Limit, and update related fields. NAT or certain tunneling mechanisms alter addresses differently.

**Thinking having a gateway route is sufficient.** The gateway must be reachable on the interface/link; ARP/NDP must resolve its link-layer address.

**Checking only one routing table on a multi-homed host.** Policy routing, VPNs, VRFs, and network namespaces can select different tables.

**Concluding a route is broken because traceroute shows `*`.** Routers may filter or rate-limit ICMP responses while still forwarding data packets.

**Assuming routers automatically fall back to shorter prefixes when the longest route's next hop fails.** Behavior depends on route validity marking, next-hop tracking, and implementation; inspect the actual FIB.

## 17. Procedure for Investigating an Unreachable Destination Network

1. **Verify address and prefix:** check IP, subnet mask/prefix, and active interfaces.
2. **Identify destination address:** use the actual destination IP; if the application uses a domain name, test DNS separately.
3. **Check kernel-selected route:** use `ip route get DESTINATION` or an equivalent tool.
4. **Check default gateway:** confirm the gateway belongs to the right link and the route to the gateway resolves.
5. **Check neighbors:** use `ip neigh show` to inspect ARP/NDP and next-hop MAC status.
6. **Check more-specific routes:** look for overlapping prefixes, metrics, blackhole routes, or policy rules affecting selection.
7. **Trace the path:** use traceroute/tracepath and check whether the first router responds.
8. **Check the return path:** asymmetric routing, NAT, or firewall state can prevent responses from returning.
9. **Check forwarding routers:** verify FIB, next hop, interface, TTL/Hop Limit, and firewall policies.

Analyzing in this order separates host configuration issues, neighbor resolution failures, routing issues, forwarding failures, and application-layer errors.

## Self-Check Questions

1. How does a router's forwarding decision differ from a Layer 2 switch's?
2. How do RIB and FIB differ?
3. Why does a host send a packet destined for another network to the gateway's MAC instead of the destination server's MAC?
4. How are IPv4 and IPv6 default routes written?
5. When `/8`, `/16`, `/24`, and `/25` routes all match an address, which route wins?
6. Why can a `/24` route beat a `/16` route even if the `/24` has a larger metric?
7. Which two distinct routing questions do metric and prefix length answer?
8. At what step after route lookup determines the next hop are ARP and NDP used?
9. Which header fields do routers modify when forwarding IPv4 and IPv6 packets?
10. When do you need to check `ip rule show` instead of only `ip route show`?

### Answer hints

- Layer 2 switches forward frames by MAC within a VLAN; routers forward packets by IP between networks.
- RIB stores routes known to the router and candidate paths; FIB is the structure installed for forwarding.
- MACs are meaningful only on the current link; the gateway is the reachable next hop on the LAN.
- IPv4 default is `0.0.0.0/0`; IPv6 is `::/0`.
- `/25` wins if all prefixes match because it is the longest.
- LPM selects the prefix first; a lower metric does not let a shorter prefix beat a longer prefix.
- Prefix length selects network specificity; metric/cost compares candidate routes for the same destination context per platform rules.
- ARP resolves the next-hop MAC for IPv4; NDP does the equivalent in IPv6.
- Routers decrement IPv4 TTL and update the header checksum; IPv6 decrements Hop Limit and has no header checksum.
- Check `ip rule` when policy routing selects tables based on source, mark, interface, or other conditions.

## Key Takeaways

Routers forward packets between networks by looking up the destination IP address in the FIB. Hosts typically use a default gateway as the next hop for destinations lacking a more specific route. Directly connected routes send frames to the destination's MAC on the same link; gateway routes send frames to the next hop's MAC. When multiple prefixes match, Longest Prefix Match picks the longest prefix—for instance, `/24` beats `/16` and `/8`; the default route `/0` is used only when no more specific route exists in the queried table. Metric, route preference, and ECMP govern selection among equivalent routes per platform policy. After route lookup, ARP or IPv6 Neighbor Discovery resolves the next hop's MAC. Routers replace frames hop by hop, decrement TTL/Hop Limit, and continue forwarding. When diagnosing issues, inspect the selected route, policy rules, next-hop neighbor, and return path rather than checking only the default gateway.
