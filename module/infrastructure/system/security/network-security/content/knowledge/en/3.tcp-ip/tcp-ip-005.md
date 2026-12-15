# Routing Tables in TCP/IP

When a host needs to send an IP packet to another host, it must decide **which interface to send the packet out of** and **which next-hop router to hand it to**. The answer lies primarily in the **routing table**. Routers use this table to forward traffic between networks; workstations, servers, VPN appliances, and many other network devices also consult routing tables when sending traffic.

Within **SECURITY_NETWORK_SECURITY**, understanding routing tables is essential for analyzing traffic, segmenting networks, placing firewalls or IDS/IPS properly, verifying VPNs, protecting Internet egress, and designing secure cloud connectivity. A route helps the system *find a path* to a destination; a route **does not grant permission** for a connection, authenticate users, or replace security policy.

After this lesson, you will be able to:

- Read the key fields of a route: **destination prefix, next hop, interface, metric**, and route source.
- Explain route selection via **longest-prefix match**, the use of default routes, and the distinction between metric and prefix length.
- Trace traffic within the same subnet, across subnets, and over a VPN.
- View, inspect, and practice adding static routes on Linux in a lab environment.
- Analyze common routing errors and their impact on firewalls, monitoring, internal networks, and cloud environments.

## 1. What Is a Routing Table?

A **routing table** holds instructions that allow an operating system or routing device to determine the next hop for an IP packet. Each entry in the table is a **route** to an address or set of destination addresses. The device matches the **destination IP** against routes and picks a path according to the network stack's rules.

For example, an employee host has IP **10.10.10.25/24**, interface **eth0**, and gateway **10.10.10.1**:

~~~text
Destination       Next hop      Interface
10.10.10.0/24     on-link       eth0
0.0.0.0/0         10.10.10.1    eth0
~~~

The two lines mean different things:

1. Destinations within **10.10.10.0/24** can be reached directly on-link via **eth0**; the host does not need to send to a router to reach another host on the same link.
2. Destinations that do not match a more specific route can use the **default route** and are sent to **10.10.10.1**.

On IPv4 Ethernet, if the destination is directly on-link, the host resolves the MAC of the **destination IP** via ARP; if the destination goes through a gateway, the host resolves the MAC of the **gateway IP**. In both cases, the destination IP inside the packet remains the final destination unless a mechanism like NAT alters it.

### How Does Routing Differ from Forwarding?

- **Routing** is determining and maintaining paths, whether through static configuration or protocols such as OSPF, IS-IS, or BGP.
- **Forwarding** is the actual per-packet processing: looking up forwarding info, selecting an egress interface, and sending to the next hop.
- On many network devices, the **RIB** (*Routing Information Base*) stores learned and selected route information, while the **FIB** (*Forwarding Information Base*) is the optimized structure used to forward packets. Implementation details depend on the OS and hardware.

A device with a route to a destination may still fail to deliver packets: the interface may be down, the gateway unreachable, a firewall blocking traffic, or the destination lacking a return path.

## 2. Components of a Route

A route entry can be represented as follows:

~~~text
10.20.20.0/24 via 10.10.10.1 dev eth0 metric 100
~~~

| Component | Illustrative Value | Role |
| --- | --- | --- |
| **Destination prefix** | 10.20.20.0/24 | Set of destination IP addresses covered by the route |
| **Next hop / gateway** | 10.10.10.1 | Router that receives the packet to continue forwarding |
| **Outgoing interface** | eth0 | Interface out of which the packet is transmitted |
| **Metric** | 100 | Cost/preference used by system rules when comparing eligible routes |
| **Protocol / source** | kernel, static, DHCP, OSPF… | Where the route was created or learned from |
| **Scope / route type** | link, global, local; unicast, blackhole… | Usage scope and behavior of the route |

Not every operating system prints all fields; field names and metric calculations also vary. Some routes also include preferred source IP, MTU, weights for multiple next hops, or the applicable routing table.

**The next hop must have a valid way to be reached:** the host must know how to reach the gateway via a direct path or appropriate next-hop resolution mechanism. Configuring a route pointing to an unreachable gateway IP is usually rejected or causes connectivity loss; a route does not create a physical path by itself.

### Common Route Types

| Type | Example | When Does It Appear? |
| --- | --- | --- |
| **Connected / on-link** | 10.10.10.0/24 dev eth0 | Subnet directly attached to an interface, typically created when configuring an IP |
| **Local** | 10.10.10.25/32 local dev eth0 | Device's own address; the kernel may manage this in a separate table |
| **Static** | 10.20.20.0/24 via 10.10.10.1 | Manually declared by an administrator |
| **Dynamic** | Routes learned via OSPF or BGP | Router learns reachability info from peers via a protocol |
| **Default** | 0.0.0.0/0 via 10.10.10.1 | Fallback path when no more specific destination prefix exists |
| **Blackhole / unreachable** | blackhole 10.99.0.0/16 | Intentionally drops packets or signals unreachable depending on route type |

**Static** and **dynamic** describe how a route is created; **connected**, **default**, and **blackhole** describe its role or behavior. These are different classifications and are not always mutually exclusive: a default route can be statically configured or dynamically learned.

## 3. Prefixes, CIDR, and Longest-Prefix Match

A route's destination is usually written in **CIDR** format: network address plus prefix bit count. IPv4 is 32 bits, so prefix lengths range from **/0** to **/32**. IPv6 is 128 bits, from **/0** to **/128**.

Examples:

- **10.20.0.0/16** covers 10.20.0.0 through 10.20.255.255.
- **10.20.20.0/24** covers 10.20.20.0 through 10.20.20.255 and is a subset of 10.20.0.0/16.
- **10.20.20.7/32** matches only a single IPv4 address.
- **0.0.0.0/0** matches all IPv4 addresses, but is only used when no higher-priority route applies per table lookup policy.

When multiple routes **within the same lookup context** match the destination IP, the system normally chooses the route with the **longest prefix** (*longest-prefix match*, LPM), i.e., the most specific route.

Suppose a host's eth0 is on **10.10.10.0/24**, and both routers **10.10.10.1** and **10.10.10.254** are reachable on the link:

~~~text
10.10.10.0/24   dev eth0
10.20.0.0/16    via 10.10.10.254 dev eth0
10.20.20.0/24   via 10.10.10.1   dev eth0
10.20.20.7/32   via 10.10.10.254 dev eth0
default         via 10.10.10.1   dev eth0
~~~

| Destination IP | Selected Route | Explanation |
| --- | --- | --- |
| 10.10.10.60 | 10.10.10.0/24, on-link | Destination lies on the direct network |
| 10.20.20.8 | 10.20.20.0/24 via .1 | /24 is more specific than /16 |
| 10.20.20.7 | 10.20.20.7/32 via .254 | /32 is most specific |
| 10.20.30.8 | 10.20.0.0/16 via .254 | Matches /16 but not /24 |
| 8.8.8.8 | default via .1 | No more specific route |

**Metric does not override standard longest-prefix match:** a /24 route with a high metric still beats a /16 route matching the same destination simply because /24 is more specific. Metric normally matters when breaking ties among eligible routes with the same prefix, though processing order also depends on policy, protocol, and OS implementation.

### Which Routing Table Is Checked First?

On Linux, **policy routing** uses rules (*routing policy database* / RPDB) to select a routing table based on criteria such as source address, destination address, incoming interface, mark, or rule priority. LPM is applied **within the selected table**. Therefore, never assume every route on the machine competes in a single prefix comparison.

A typical Linux system has tables such as:

- **local**: routes for the host's own addresses, broadcast, and special destinations.
- **main**: standard connected routes, static routes, and default routes.
- **default**: secondary fallback table, usually empty in basic setups.
- **Custom tables**: used for policy routing, multi-WAN, containers, or VPNs.

If multiple equal-cost paths exist and **ECMP** (*Equal-Cost Multi-Path*) is configured, the device may distribute flows across multiple next hops using hashing; do not assume every packet of a single connection alternates across paths.

## 4. How Does an IP Packet Traverse the Routing Table?

Consider this system:

~~~mermaid
flowchart LR
    U["Laptop<br/>10.10.10.25/24"] --> SW["Switch<br/>Users VLAN"]
    SW --> F["Firewall / Router<br/>10.10.10.1<br/>10.20.20.1"]
    F --> APP["App server<br/>10.20.20.20/24"]
    F --> WAN["WAN / VPN Router"]
    WAN --> EXT["Other networks"]
~~~

The laptop has a route to **10.10.10.0/24** and a default route via **10.10.10.1**. The firewall has Layer 3 interfaces in subnets **10.10.10.0/24** and **10.20.20.0/24**.

When the laptop opens a TCP connection to **10.20.20.20:443**:

1. The application determines the destination IP. If using a domain name, DNS resolution normally runs first; DNS picks the destination IP, while the routing table decides how to reach that IP.
2. The OS consults the routing table. Destination **10.20.20.20** is not in **10.10.10.0/24**, so the laptop uses default gateway **10.10.10.1**.
3. On IPv4 Ethernet, the laptop uses ARP to get the MAC of gateway **10.10.10.1**, then sends the frame to that MAC. The packet's destination IP remains **10.20.20.20**.
4. The firewall receives the packet, evaluates applicable policies, looks up the route to **10.20.20.0/24**, and forwards out the App-side interface if permitted. The router decrements the IPv4 packet's TTL during forwarding.
5. The App server replies to **10.10.10.25** according to **the server's own** routing table, typically via gateway **10.20.20.1**. The firewall must be able to handle the return packet.

Two common points of confusion:

- **MAC addresses change at each Ethernet link**, while the source/destination IP pair can remain unchanged across routers; NAT and tunnels are exceptions that must be analyzed separately.
- **Having an outbound route is not enough:** if the destination lacks a return route, a firewall blocks it, a host policy denies it, or the service is not listening, the connection still fails.

### Same-Subnet Packets

If laptop **10.10.10.25/24** sends to **10.10.10.50/24**, the connected route sends traffic out eth0 directly to the MAC of **10.10.10.50** on the link, without router involvement for that flow. A firewall placed only at the boundary between subnets normally **does not see** traffic internal to the same VLAN. To control it, host firewalls, port ACLs, private VLANs, microsegmentation, or appropriately placed sensors may be needed.

## 5. Inspecting the Routing Table on Linux

The following commands **only read state**, suitable for analyzing paths in environments you are authorized to inspect:

~~~bash
# View addresses and states of interfaces
ip -br addr

# View the main routing table for IPv4/IPv6
ip -4 route show table main
ip -6 route show table main

# View all routes, including special tables
ip -4 route show table all

# View routing policy rules
ip rule show

# Check the actual route chosen for a destination
ip -4 route get 10.20.20.20

# Check the route when selecting a specific source address
ip -4 route get 10.20.20.20 from 10.10.10.25

# View neighbors resolved at the link layer
ip neigh show
~~~

On the illustrative laptop, abbreviated output might look like:

~~~text
$ ip -br addr
eth0     UP      10.10.10.25/24

$ ip -4 route show table main
default via 10.10.10.1 dev eth0 metric 100
10.10.10.0/24 dev eth0 proto kernel scope link src 10.10.10.25

$ ip -4 route get 10.20.20.20
10.20.20.20 via 10.10.10.1 dev eth0 src 10.10.10.25
~~~

This is **illustrative output**, not a log from a live machine. Key meanings:

- **via 10.10.10.1**: the packet will be sent to the next router on the link.
- **dev eth0**: the chosen outgoing interface.
- **src 10.10.10.25**: the source address proposed by the system in this lookup; applications or policies may affect source selection.
- **proto kernel scope link**: connected route created by the kernel for a directly reachable network.

On Windows, you can inspect using:

~~~powershell
# Familiar IPv4 routing table format
route print -4

# View routes in PowerShell
Get-NetRoute -AddressFamily IPv4
~~~

**Note:** Linux and Windows outputs do not necessarily present metrics or route choices identically. If results do not match expectations, also inspect routing rules, secondary tables, and VPN/virtualization software.

## 6. Practicing Static and Default Routes

Suppose a lab has host **10.10.10.25/24** and a secondary router **10.10.10.254** leading to network **10.40.0.0/16**. We want traffic to **10.40.0.0/16** to go through the secondary router, while most other destinations still use gateway **10.10.10.1**.

On Linux, an administrator can configure:

~~~bash
# Illustrative: requires admin privileges and router .254 must be reachable
sudo ip route add 10.40.0.0/16 via 10.10.10.254 dev eth0

# Verify result before testing the service
ip -4 route get 10.40.2.15

# Remove temporary route when finished experimenting
sudo ip route del 10.40.0.0/16 via 10.10.10.254 dev eth0
~~~

The route lookup result is expected to show **10.40.2.15 via 10.10.10.254 dev eth0** unless other tables/policies govern. **ip route add/del** commands modify the active routing table and normally **do not persist across reboots**; persistent configuration is managed via NetworkManager, systemd-networkd, or the distribution's network tooling.

Only test on lab machines or authorized environments: modifying routes, especially the **default route**, can sever SSH, VPN, or management access. Record current state and keep a recovery method ready before editing routes on a remote machine.

### Metrics with Two Outbound Paths

Example of two default routes to two gateways:

~~~text
default via 192.0.2.1 dev wan0 metric 100
default via 198.51.100.1 dev wan1 metric 200
~~~

Assuming both interfaces/gateways are valid and the OS accepts this configuration, the **metric 100** path is normally preferred over **metric 200** for the same default prefix. However, a lower metric **does not guarantee** that the gateway still has Internet connectivity. If the primary WAN loses upstream connectivity while its interface remains UP, failover may require link health checks and route updates.

For the example above to be consistent, wan0 and wan1 must have addresses in subnets matching their respective gateways. A low-metric route also does not override a policy routing rule selecting a different table.

## 7. Routing Tables, Firewalls, NAT, and Network Segmentation

Each mechanism solves a different problem:

| Mechanism | Primary Question | Example |
| --- | --- | --- |
| **Routing table** | Which path reaches the destination IP? | 10.30.0.0/16 via internal firewall |
| **Firewall / ACL** | Is this packet or connection permitted? | Only App may connect to DB TCP 5432 |
| **NAT** | Must addresses/ports be rewritten on the flow? | Private network reaches Internet via public IP |
| **DNS** | Which address corresponds to the domain name? | app.example.test resolves to service IP |
| **IDS/IPS** | Which flows are inspected or blocked? | Sensor inspects traffic between two zones |

Do not interpret a route to a subnet as default permission to access all hosts in that subnet.

Three-zone model example:

| Zone | Subnet | Purpose |
| --- | --- | --- |
| Users | 10.10.10.0/24 | Workstations |
| App | 10.20.20.0/24 | Web/API services |
| DB | 10.30.30.0/24 | Data |

If all three subnets have connected routes on the same firewall/router, the device **knows paths** between them. Yet policy should restrict:

1. Users → App: only required application ports (e.g., TCP 443).
2. App → DB: only authorized hosts/services and the corresponding DB port (e.g., TCP 5432).
3. Users → DB: deny by default, barring approved exceptions.

App → DB packets need an appropriate route on the firewall/router and a **return route** from DB. If a stateful firewall sits on one direction while return packets take a different path, the device may miss the full session and drop packets; this is a problem of **asymmetric routing**.

In multi-router environments, also check whether a more specific route causes traffic to shortcut and bypass an intended firewall or IDS/IPS. To assess risk, map out **source → interface → next hop → destination subnet → return path** rather than looking only at logical zone diagrams.

## 8. Routing Tables in VPNs and Cloud Networks

### VPN: Split Tunnel and Full Tunnel

When a VPN connects, the OS may create a **tunnel interface** like tun0/wg0 and add routes. Example:

~~~text
10.10.10.0/24      dev eth0
172.16.0.0/16      dev wg0
default            via 10.10.10.1 dev eth0
~~~

In this illustrative configuration, **172.16.4.20** is routed via the VPN, while other destinations matching default go out eth0. This is the principle of **split tunneling**: only specific networks are routed through the tunnel.

With **full tunneling**, the VPN typically sends most or all protected traffic through the tunnel using a default route or broad covering routes, sometimes with exceptions so the VPN endpoint remains reachable. Exact implementation varies by OS and VPN client.

Three common security issues:

- **Subnet overlap:** home and corporate networks both use 192.168.1.0/24, causing on-link or more specific routes to send traffic to the wrong place.
- **Traffic/DNS leakage:** DNS resolver routes or IPv6 traffic bypass the VPN contrary to design, skewing visibility and control policies.
- **Path vs. access rights:** a route into the tunnel only means packets can pick the tunnel; ACLs, user identity, device auth, and VPN-side policies still determine actual access.

You cannot assess VPN security solely from having a tunnel IP address. Inspect **routes to each specific destination**, routing rules, DNS, and firewalls on both sides.

### Cloud: Route Tables Are Part of Network Policy

In VPC/VNet environments, there may be route tables for subnets, Internet/NAT gateways, VPN or private-link networks, and internal routing entries. However, how route tables attach, priority rules, next-hop types, and forwarding capabilities **depend on the provider**.

Example cloud network routing:

~~~text
10.50.0.0/16      local
10.60.0.0/16      virtual-network-gateway
0.0.0.0/0         egress-firewall
~~~

This is a **logical diagram**, not a specific provider's route table syntax. The goal is understanding intent: internal traffic stays inside the virtual network, branch traffic traverses the private gateway, and everything else goes through the egress firewall.

When auditing a cloud path, cross-check route tables **against** security groups, network ACLs, VM host firewalls, gateways, peering/transit, and NAT rules. A route forwarding to a gateway does not prove the gateway can route or filter properly at the next hop.

## 9. IPv6 Routing Tables

IPv6 uses the same concepts of **destination prefix, next hop, interface, default route**, and **longest-prefix match**, though addresses and neighbor discovery differ from IPv4.

Example host with address **2001:db8:10::25/64**:

~~~text
2001:db8:10::/64 dev eth0
default via fe80::1 dev eth0
~~~

- **2001:db8:10::/64** is the local IPv6 subnet.
- **::/0** is the IPv6 default route.
- **fe80::1** is the gateway's link-local address; link-local addresses are meaningful only on one link, so **dev eth0** is needed to identify scope.
- IPv6 uses ICMPv6-based **Neighbor Discovery (ND)** instead of ARP to find neighbors, and routers can advertise prefixes/default routers via Router Advertisements.

The **2001:db8::/32** block in the example is reserved for documentation. Do not block all ICMPv6: Neighbor Discovery and essential error messages will break. In **dual-stack** networks, inspect both routing tables separately because IPv4 and IPv6 may take different outbound paths.

### IPv6 Routing and Security

Rogue Router Advertisements can cause hosts to learn an unintended default router; missing IPv6 policies can create paths bypassing IPv4-only controls. Measures such as RA Guard, router config authorization, and route/RA monitoring should be considered based on hardware and actual topology.

## 10. Common Mistakes When Reading or Configuring Routes

| Symptom | Possible Routing Cause | What to Check |
| --- | --- | --- |
| Can reach same subnet, cannot reach other networks | Missing default route, wrong gateway, or gateway not forwarding | ip route, gateway address, router policy |
| Specific subnet unreachable | More specific route points to wrong interface/next hop | ip route get to an IP in the failing subnet |
| Connection A to B leaves, no reply received | B lacks return route or firewall/state drops packets | Routes on both ends, policies, logs, and traces |
| Fails only when VPN is enabled | Overlapping VPN routes, split tunnel, DNS/IPv6 taking different path | Routes pre/post VPN, policy rules, DNS |
| Intermittent connectivity drops | Unstable link, ECMP/policy, dynamic route flapping | Metrics, next-hop state, route history and logs |
| Route exists yet TCP fails | Firewall, NAT, MTU/PMTUD, service, TLS, or auth | Multi-layer logs, traces, TCP handshake |
| Packets take an unmonitored path | More specific route or source policy diverts flow onto another branch | Bidirectional route/rule tables and sensor placement |

### Step-by-Step Troubleshooting Workflow

1. **Identify the exact flow:** source, destination, protocol, port, timestamp, and host location. If using a domain name, verify which IP DNS returned.
2. **Check interfaces:** IP/prefix, state, VLAN/Wi-Fi/tunnel. Do not rely on the word **UP** alone to conclude end-to-end connectivity works.
3. **Ask what path the OS picks:** run **ip route get** with the destination IP and inspect routing tables and rules if output differs from expectations.
4. **Check the next hop:** is the gateway reachable on-link? Has ARP/ND resolved the neighbor? If VPN, is the tunnel active?
5. **Trace hop by hop:** inspect router/firewall logs, more specific routes on intermediate routers, NAT, interface states, and policies.
6. **Verify the return path:** are destination-side routes and firewalls suitable for return packets; is there asymmetric routing across a stateful firewall?
7. **Check the application layer:** even with valid routing, a non-listening service or failed authentication will still fail.

**ping**, **traceroute**, or **tracepath** can provide extra signals within authorized scope, though filtered ICMP or devices not replying on TTL expiry can omit hops. **tcpdump/Wireshark** and flow logs aid observation, yet only see traffic at the capture point.

## 11. Synthesis Scenario

A workstation has IP **192.168.10.20/24** with this routing table:

~~~text
192.168.10.0/24    dev eth0
172.16.0.0/16      via 192.168.10.254 dev eth0
172.16.20.0/24     via 192.168.10.1   dev eth0
default            via 192.168.10.1   dev eth0
~~~

Assuming **192.168.10.1** and **192.168.10.254** are both reachable on eth0 and no other policy routing applies:

| Destination | Path Chosen by Workstation | Reason |
| --- | --- | --- |
| 192.168.10.50 | eth0 direct | Connected /24 route |
| 172.16.20.8 | Gateway 192.168.10.1 | 172.16.20.0/24 route is more specific than /16 |
| 172.16.30.8 | Gateway 192.168.10.254 | Matches 172.16.0.0/16 route |
| 203.0.113.8 | Gateway 192.168.10.1 | Uses default route |

Now suppose **172.16.20.8** is an internal database that only applications may access. The fact that routing selects **192.168.10.1** only proves it is the **next hop** in the lookup; policies on the firewall, ACL, or database can still deny the workstation. You must also confirm the database knows a return path back to **192.168.10.20**.

This is how to read a routing table in a secure network architecture: first answer **"where does the packet go?"**, then check **"is the packet allowed to go there?"**, and finally verify **"does the reply return along a valid path and get accepted?"**.
