# Host, interface, subnet, and route

In a network, a computer does not send packets directly to every IP address it knows. The machine must determine which addresses belong to a directly connected network, which ones need to go through a router, and which interface to send the data frame out of. The four concepts **host**, **interface**, **subnet**, and **route** describe those decisions.

This is the foundation of **SECURITY_NETWORK_SECURITY**: to segment a system, deploy a firewall/VPN/IDS/IPS, authenticate connections, or protect DNS, Wi-Fi, or cloud networks, you must first know which host a traffic flow originates from, which interfaces and subnets it traverses, and which route it follows. When analyzing packets or threat modeling, these four concepts also help identify trust boundaries and where to place control points.

After this lesson, you will be able to:

- Distinguish between host, interface, IP address, subnet, gateway, and route.
- Read CIDR notation and recognize whether two addresses are in the same subnet.
- Explain the path of a packet within the same subnet and across subnets.
- Read a basic routing table and understand longest-prefix match and the default route.
- Use routing knowledge to design network segmentation and isolate connectivity faults.

## 1. The four concepts and their relationships

| Concept | Meaning | Example | Security perspective |
| --- | --- | --- | --- |
| **Host** | Device or system participating in network communication; may have multiple interfaces | Laptop, server, VM, container | Source/destination of a flow, identity, and trust level |
| **Interface** | Network connection point of a host or router, physical or virtual | Ethernet eth0, Wi-Fi wlan0, loopback lo, VLAN interface, VPN tunnel | Traffic entry/exit point and where configurations and filtering rules are attached |
| **Subnet** | IP address range defined by a network prefix and prefix length | 10.10.10.0/24 | Unit of address planning and segmentation at the IP layer |
| **Route** | Rule pointing the path to a destination prefix via an interface, optionally via a next hop | default via 10.10.10.1 dev eth0 | Determines which control devices a flow will pass through |

A host can have multiple interfaces; an interface can carry multiple IP addresses. An interface's address usually lies within a configured subnet. A host relies on its routing table to decide the outgoing interface and, when needed, the **next hop** (the next router). A router itself is also a host in the sense that it has interfaces and addresses, while additionally performing the function of forwarding traffic between networks.

**Important distinction:** a subnet is a Layer 3 (IP) concept; a VLAN is a separation mechanism at Layer 2 (Ethernet). In typical designs, each VLAN is paired with a dedicated subnet, but they are not synonymous and do not automatically create each other.

## 2. Host and interface: where is an address attached?

Suppose a laptop uses an Ethernet card with the following configuration:

| Attribute | Illustrative value |
| --- | --- |
| Host | Employee's laptop |
| Interface | eth0 |
| IPv4/prefix | 10.10.10.25/24 |
| Default gateway | 10.10.10.1 |
| MAC of eth0 | 02:00:00:00:10:25 |

**Host** is the entire laptop, whereas **eth0** is a specific network connection of the laptop. **10.10.10.25** is the IPv4 address bound to that interface; **/24** is the network prefix length. A MAC address belongs to the data link layer and is used to forward frames within a Layer 2 domain, which differs from the role of an IP address.

A server may simultaneously have eth0 connected to the internal network, eth1 connected to the management network, lo for internal loopback communication, and tun0 for VPN. The path to a destination can change depending on the routing table, routing policies, and interface states. Therefore, knowing only the hostname is not enough to conclude which address traffic originates from or which network it traverses.

Two practical notes:

- An **UP** interface does not guarantee the destination is reachable: addressing, VLAN, ARP/Neighbor Discovery, routes, firewalls, and the destination service can all cause failures.
- An interface can carry multiple IP addresses; a multi-interface system can have multiple egress paths. When writing security policies, you need to inspect both the source address and the actual path.

## 3. Subnet and CIDR: what is a directly connected network?

**CIDR** writes an address in the form **address/prefix-length**. For IPv4, the prefix length ranges from /0 to /32; the leading bits determine the network portion. For example:

- **10.10.10.25/24** belongs to subnet **10.10.10.0/24**; the corresponding subnet mask is **255.255.255.0**.
- A /24 subnet has **256** IPv4 addresses. In the standard Ethernet subnet model, the network address 10.10.10.0 and the broadcast address 10.10.10.255 are not assigned to hosts; **254** usable unicast addresses remain.
- **10.10.11.20/24** belongs to **10.10.11.0/24**, so it is not in the same subnet as 10.10.10.25/24.

You cannot check whether two addresses are on the same network merely by counting matching octets. You must apply the prefix:

| Address/prefix | Network | Notes |
| --- | --- | --- |
| 192.0.2.10/25 | 192.0.2.0/25 | Range .0 to .127 |
| 192.0.2.100/25 | 192.0.2.0/25 | Same subnet as .10/25 |
| 192.0.2.130/25 | 192.0.2.128/25 | Different subnet despite sharing the first three octets |

The addresses **192.0.2.0/24** and **2001:db8::/32** in technical examples are reserved for documentation; they are not addresses for direct use on the Internet.

Although /24 is common, not every subnet has 254 hosts: **/30** often appears in router-link examples, **/31** is used for some point-to-point links, and **/32** represents a single IPv4 address. The rule of subtracting two addresses does not apply mechanically to every prefix length.

### Being in the same subnet does not guarantee communication

Normally, hosts in the same Ethernet subnet can communicate directly through a switch after Layer 2 address resolution. However, **different VLANs, private VLANs, client isolation, port ACLs, or host firewalls** can still prevent communication. Conversely, overlapping subnet configurations, proxy ARP, or virtual networks can make the path differ from intuition. Check the actual configuration and routes instead of inferring connectivity solely from IP addresses.

## 4. Route: how does a host choose a path?

A route typically includes the following information:

- **Destination prefix:** the set of IP addresses to which the route applies, e.g., 10.20.20.0/24.
- **Next hop/gateway:** the address of the next router if the destination is not directly on-link.
- **Outgoing interface:** the interface out of which the packet will be sent.
- **Metric/preference and route source:** helps select a path when multiple matching routes exist according to OS rules; a route may be connected, static, or learned from a routing protocol.

A host with IP 10.10.10.25/24 and gateway 10.10.10.1 typically has an IPv4 table similar to:

~~~text
Destination        Next hop       Interface
10.10.10.0/24      on-link        eth0
0.0.0.0/0          10.10.10.1     eth0
~~~

The **on-link/connected route** indicates that the subnet is directly attached via eth0; when sending to 10.10.10.50, the host resolves the MAC of 10.10.10.50 itself. The **default route (0.0.0.0/0)** applies when no more specific route exists; for 10.20.20.20, the host sends the Layer 2 frame to the MAC of gateway **10.10.10.1**, while **the packet's destination IP address remains 10.20.20.20**.

In a standard routing table, **longest-prefix match** prefers the longest prefix matching the destination. Consider an illustrative table with two different routers on the same LAN:

~~~text
10.10.10.0/24    dev eth0
10.20.0.0/16     via 10.10.10.254 dev eth0
10.20.20.0/24    via 10.10.10.1   dev eth0
default          via 10.10.10.1   dev eth0
~~~

- Destination **10.20.20.20** matches /24, /16, and default, so it selects **10.20.20.0/24 via .1**.
- Destination **10.20.30.20** matches /16 and default, so it selects **10.20.0.0/16 via .254**.
- Destination **8.8.8.8** matches only default in this table, so it goes via **.1**.

The example above assumes both next hops **10.10.10.1** and **10.10.10.254** are reachable on the local subnet. On systems with **policy routing**, rules that select routing tables by source, interface, packet mark, or other criteria can take effect before the prefix-matching step. A route does not imply access permission: firewalls and other policies can still block the packet even when a valid path exists.

### Steps to send an IPv4 packet

1. The application determines the **destination IP**; if the user enters a domain name, DNS resolution usually happens first.
2. The host looks up its routing table and selects the **outgoing interface**, an **appropriate source address**, and the **next hop**, if needed.
3. On Ethernet, the host uses **ARP** to find the MAC of the next-hop IP: the destination's MAC if on-link, or the gateway's MAC if going to another network.
4. The switch forwards the Ethernet frame to the appropriate port. The router inspects the IP packet, selects the next hop, decrements **TTL**, and re-encapsulates it in a Layer 2 frame suitable for the next network.
5. Firewalls, VPN gateways, IDS/IPS, or host-level policies may allow, block, log, or process the flow at the corresponding points. The destination replies according to **its own routing table**; two-way connectivity requires a return path and policy permitting the return direction.

ARP only resolves IP to MAC within the scope of an IPv4 link; it does not directly find the MAC of a server in a remote subnet. In IPv6, **Neighbor Discovery (ND)** over ICMPv6 performs a similar role and also participates in router discovery.

## 5. Practical model: Users, App, and Database segmentation

Suppose an enterprise organizes three subnets, each paired with a VLAN, and all inter-subnet traffic must pass through a firewall acting as a router:

~~~mermaid
flowchart LR
    U["User host<br/>10.10.10.25/24"] --> V10["VLAN Users<br/>10.10.10.0/24"]
    V10 --> FW["Firewall / L3 Router"]
    FW --> V20["VLAN App<br/>10.20.20.0/24"]
    V20 --> A["App server<br/>10.20.20.20"]
    FW --> V30["VLAN DB<br/>10.30.30.0/24"]
    V30 --> DB["Database<br/>10.30.30.30"]
~~~

| Zone | Subnet | Gateway on firewall | Resource |
| --- | --- | --- | --- |
| Users | 10.10.10.0/24 | 10.10.10.1 | Laptop 10.10.10.25 |
| App | 10.20.20.0/24 | 10.20.20.1 | Web/API 10.20.20.20 |
| DB | 10.30.30.0/24 | 10.30.30.1 | Database 10.30.30.30 |

The gateways in the table above are the Layer 3 interface addresses of the firewall in each subnet. Every server needs an appropriate route to send responses back to the source subnet; typically this is a default route via its own subnet's gateway.

### Tracing an HTTPS request

1. Laptop **10.10.10.25** wants to connect to **10.20.20.20:443**. The destination IP is outside **10.10.10.0/24**, so the laptop selects the default route via **10.10.10.1**.
2. The laptop sends an Ethernet frame to the MAC of the Users interface on the firewall. Source/destination IP addresses remain **10.10.10.25 → 10.20.20.20** if no NAT is applied.
3. The firewall evaluates the **Users → App** policy, determines the route to **10.20.20.0/24** via the App interface, and forwards the packet if permitted.
4. The App server receives the request and replies to **10.10.10.25** via gateway **10.20.20.1**. A stateful firewall typically permits return packets belonging to an already-allowed connection according to its state table.

A minimal rule set following the **least privilege** principle might look like:

| Flow | Example policy | Reason |
| --- | --- | --- |
| Users → App, TCP 443 | Allow per business need | Users access the application |
| App → DB, TCP 5432 | Allow only from authorized App | Application accesses PostgreSQL |
| Users → DB, all ports | Deny | Prevent direct access to the database |
| Other inter-zone flows | Default deny, open on request | Reduce lateral movement |

**Ports are illustrative only** and should be replaced with those of the actual services. Authentication should be enforced at the application layer and at the database; IP/port policies do not replace authentication and authorization. Without a gateway, route, or policy for the App → DB flow, having both subnets present on the same firewall does not automatically ensure the application can reach the database.

### Why are boundaries important here?

- **VLANs** limit Ethernet broadcast/ARP scope and isolate Layer 2 domains when configured properly.
- **Routers/firewalls** are inter-subnet control points where ACLs, stateful inspection, logging, and IDS/IPS monitoring can be applied.
- **Host firewalls** are still necessary because two hosts in the same subnet can communicate without traversing the inter-subnet firewall.
- **IDS/IPS** can only observe or act on flows along its path; intra-VLAN traffic may not pass through a sensor placed at the firewall.
- **VPNs** create interfaces/tunnels and can add dedicated routes; routes determine which traffic enters the tunnel, while authorization policies determine which destinations may be accessed.

Always check the **return path**: a missing return route or asymmetric path through stateful firewalls can cause connections to fail even when the forward route and rule are valid.

## 6. IPv6: same model, some different mechanisms

IPv6 still has hosts, interfaces, subnets, and routes. For example, an interface with address **2001:db8:10::25/64** belongs to subnet **2001:db8:10::/64**. /64 is common on IPv6 LANs, though not every link is strictly required to use /64; some point-to-point links use other prefix lengths.

Compared with IPv4:

| Item | IPv4 | IPv6 |
| --- | --- | --- |
| Address length | 32 bits | 128 bits |
| Example default route | 0.0.0.0/0 | ::/0 |
| Finding a neighbor's MAC address | ARP | Neighbor Discovery using ICMPv6 |
| Broadcast mechanism | Has IPv4 broadcast | No IPv4-style broadcast; uses multicast |
| Router discovery and autoconfiguration | Typically DHCPv4 or static configuration | Router Advertisement, SLAAC, DHCPv6, or static configuration depending on environment |

IPv6 has **link-local addresses** (typically within fe80::/10), used on the link itself; a route to an IPv6 router may reference a link-local gateway tied to a specific interface. Do not block all ICMPv6, because Neighbor Discovery and essential IPv6 error messages depend on it. All IPv4 segmentation and rules should be reviewed equivalently for IPv6 if dual-stack is enabled.

From a security perspective, **RA spoofing** and **ND spoofing** are risks to consider at the link layer; controls such as RA Guard can be helpful when hardware, topology, and configuration support them.

## 7. Inspecting network state on Linux

The following commands are **read-only** and suitable for discovery or troubleshooting in authorized environments:

~~~bash
# List interfaces and their assigned IPs
ip -br addr

# IPv4 and IPv6 routing tables
ip -4 route show
ip -6 route show

# See how the OS expects to reach a destination
ip -4 route get 10.20.20.20

# View neighbor cache: ARP (IPv4) or ND (IPv6)
ip neigh show

# Check whether any policy routing rules apply
ip rule show
~~~

In the three-VLAN model above, the laptop might show output similar to:

~~~text
$ ip -br addr
eth0             UP             10.10.10.25/24

$ ip -4 route show
default via 10.10.10.1 dev eth0
10.10.10.0/24 dev eth0 proto kernel scope link src 10.10.10.25

$ ip -4 route get 10.20.20.20
10.20.20.20 via 10.10.10.1 dev eth0 src 10.10.10.25
~~~

This is **illustrative output**, not execution output from your machine. Interface names, metrics, additional routes, and formatting may differ by OS or tool version.

To analyze across layers, you can combine **ping** or **traceroute** with firewall logs, DHCP info, and packet captures via **tcpdump/Wireshark** within authorized scope. Ping does not prove that application TCP/UDP works; many devices filter ICMP. Traceroute may also omit some routers due to filtering policies or how networks handle TTL.

## 8. Common issues and how to isolate them

| Symptom | Suspects to check | Useful evidence |
| --- | --- | --- |
| Cannot reach a host in the same subnet | Wrong subnet mask, VLAN/port, duplicate IP, ARP/ND, or host firewall | IP/prefix of both hosts, switch VLAN, neighbor table |
| Reaches gateway but not another network | Missing route, firewall block, router not forwarding, or missing return route | Routing tables at both ends, firewall logs, trace |
| Can ping IP but application fails | Port/protocol policy, service not listening, TLS or auth failure | TCP connection to destination port, service and firewall logs |
| Reachable by IP but not by domain name | DNS resolver, DNS records, or DNS policy | Name resolution output and actual destination IP |
| Fails only after connecting VPN | VPN routes/split tunnel, overlapping subnets, tunnel policy | VPN interface, ip route get, DNS over VPN |
| IPv4 works but IPv6 fails or takes unexpected path | IPv6 default route, RA/ND, missing or differing IPv6 rules | ip -6 route, ip -6 addr, IPv6 firewall logs |

A diagnostic workflow can proceed in order:

1. **Identify the flow:** source IP, destination IP, protocol/port, interface, and timestamp; avoid drawing conclusions from a domain name before knowing the resolved IP.
2. **Check interface and addressing:** is the interface up, and are the IP/prefix and VLAN correct?
3. **Check route at the source:** is the destination treated as on-link or sent to a gateway? The route lookup command must match the destination being tested.
4. **Check each hop and filtering point:** router routes, NAT if present, firewall ACL/state, host firewall, destination service, and monitoring sensor placement.
5. **Check the return path:** which gateway does the server use to reply, is routing reasonably symmetric, and does policy allow the response?

Note that **NAT does not replace routing**: NAT translates address/port information according to rules, while the routing table is still required to forward the packet to the next network. A successful route likewise does not mean firewalls allow access.

## 9. Applying this when designing secure networks

When building a network architecture, draft a table of **source → destination → protocol/port → subnet/VLAN → next hop → control point → return flow** before configuring rules. This representation helps uncover paths that bypass the firewall, overlapping subnets, or access broader than needed.

Practical principles:

- **Separate trust zones:** employee devices, application servers, databases, management systems, and guest Wi-Fi should have address ranges and policies matched to access requirements.
- **Enforce controls where traffic actually passes:** an inter-subnet firewall does not see all intra-VLAN flows; combine host firewalls, switch port controls, and internal monitoring where needed.
- **Protect the link layer:** consider DHCP snooping, Dynamic ARP Inspection, and rogue RA mitigation according to device capabilities to reduce gateway/neighbor spoofing.
- **Control routes and configuration changes:** avoid overly broad routes, unexpected default gateways, overlapping routes, and duplicate subnets across internal networks, VPNs, and partners.
- **Design for cloud networks:** in a VPC/VNet, subnets, route tables, gateways, security groups, and network ACLs are distinct mechanisms; you must inspect both the path and each platform's policy.
- **Maintain visibility and verification:** reconcile routing tables, flow logs, firewall logs, DNS, and IDS/IPS sensors against real flows; verify both forward and return paths.

### Closing reasoning example

Host A is **10.10.10.25/24**, host B is **10.10.10.80/24**, and host C is **10.20.20.20/24**. A has default gateway **10.10.10.1**.

- **A → B:** A recognizes B belongs to 10.10.10.0/24, so it attempts to send directly on the link using B's MAC. If the switch or policy enforces client isolation, the connection can still be blocked.
- **A → C:** C is outside A's subnet, so A sends the packet to the MAC of gateway 10.10.10.1. The router/firewall must have an appropriate route and policy to C's subnet.
- **C → A:** C does not automatically use A's route; it needs its own gateway/route and policies permitting the reply. Inspecting only the A → C route is insufficient to confirm successful connectivity.

Mastering these four concepts lets you turn a vague question like "why can't the server connect?" into concrete checks: **which host, which interface, which subnet, which route, and which policy is governing that flow's path?**
