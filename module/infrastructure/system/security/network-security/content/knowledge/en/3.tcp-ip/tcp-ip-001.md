# Role of IP Addresses in TCP/IP Networks and Network Security

> **Chapter:** TCP IP  
> **Lesson:** Role of IP addresses  
> **Context:** Understand how IP addresses enable devices and services to communicate across multiple networks; apply this understanding to network segmentation, firewall/VPN policy design, traffic analysis, intrusion detection, and secure network infrastructure design.

## 1. What Problem Does an IP Address Solve?

Suppose an employee's computer needs to open an ordering application hosted on a server in a different network. How does the computer know where to send the data? As packets traverse multiple routers, what information does each router rely on to forward them? If the security team wants to prevent employee workstations from directly accessing the database, how do they describe the target to block?

An **IP address (Internet Protocol address)** is a logical address assigned to a network interface that **identifies the source and destination of an IP packet** and enables the routing system to forward packets across networks. The two common versions are **IPv4** (32-bit) and **IPv6** (128-bit).

An IP address serves two closely related roles:

1. **Network-level localization:** Indicates which network range the address belongs to so routers can select an appropriate forwarding path.
2. **IP-level endpoint identification:** Identifies which address sent the packet and which address it is destined for, so the target host and network control points can process it.

An IP address **is not an immutable identity of a user or device**. A single device may have multiple IP addresses; many users may access the Internet through the same public IP; an IP can change when DHCP renews or reassigns a lease, a device switches networks, a workload is recreated, or a user connects over a VPN. The source address in a packet can also be spoofed in certain scenarios.

### Learning Objectives

After this lesson, you will be able to:

- Explain the function of IP in the TCP/IP protocol suite and distinguish an IP address from a MAC address, TCP/UDP port, domain name, and user identity.
- Read IPv4/IPv6 addresses and understand network prefixes (*prefix*), subnets, and the role of a default gateway.
- Describe the packet path through routers, the effects of NAT, and what information appears in network logs.
- Identify why IP addresses matter for firewalls, segmentation, VPNs, DNS, monitoring, and traffic analysis.
- Recognize the limitations of IP-only controls, as well as the risks of spoofing, misrouting, and overlooking IPv6.

## 2. Where Does IP Fit in the TCP/IP Model?

In the TCP/IP model, **IP operates at the Internet layer** (roughly corresponding to Layer 3, the Network layer, of the OSI model). IP transports *datagrams* between network addresses across multiple links. This layer does not itself guarantee that packets will arrive, arrive in order, or not be duplicated. TCP, when used, adds transmission control mechanisms at the transport layer; UDP provides a simpler form of datagram delivery.

| Component | Question Resolved | Example |
|---|---|---|
| **Domain name / DNS** | Which address does this human-friendly name currently map to? | app.example.com → 203.0.113.80 |
| **IP address** | Which network interface/destination must the packet reach? | 203.0.113.80 |
| **MAC / link address** | On the current Ethernet/Wi-Fi link, which next device should receive the frame? | MAC of the default gateway |
| **TCP/UDP port** | On the destination host, which service or socket does the communication belong to? | TCP 443 |
| **TLS and application layer** | Which service handles session security and request processing? | HTTPS, certificate, HTTP request |
| **Identity & permissions** | Who or which application performs the action; is it authorized? | Employee account, service identity, policy |

> A connection is commonly described by the tuple: **source IP, source port, destination IP, destination port, and transport protocol**. This set of five fields is commonly called a *5-tuple* and is very useful for session tracking, flow classification, and reading firewall logs.

Simulated example of an HTTPS connection:

~~~text
Source IP      : 10.20.10.25
Source TCP port: 52144        (ephemeral port on the client)
Destination IP : 203.0.113.80
Dest TCP port  : 443
Protocol       : TCP
Application    : HTTPS
~~~

The two IP addresses identify the endpoints at the network layer; the two TCP ports help distinguish the service session. **You cannot determine who the specific user is from these five fields alone.**

## 3. Address Structure: IPv4, IPv6, and Network Prefixes

### 3.1. IPv4

IPv4 is **32 bits** long, commonly written as four decimal numbers from 0 to 255 separated by dots:

~~~text
10.20.10.25
~~~

An address must always be interpreted together with its **prefix/network mask** when determining subnet boundaries. In CIDR notation:

~~~text
10.20.10.25/24
~~~

- **/24** means the first 24 bits form the network prefix, and the remaining 8 bits belong to the host/subnet portion.
- The equivalent IPv4 mask is **255.255.255.0**.
- The network address in the example is **10.20.10.0/24**.
- The subnet address range is **10.20.10.0 to 10.20.10.255**.
- In a typical IPv4 /24 subnet, **10.20.10.0** is used as the network address and **10.20.10.255** is the broadcast address; normal host addresses can fall in the range **10.20.10.1–10.20.10.254**.

Do not treat the host count formula as an absolute rule for every network type: special cases such as IPv4 /31 or /32 links and certain cloud environments have their own allocation rules.

Example of dividing a network:

| Subnet | Address Range | Illustrative Meaning |
|---|---|---|
| 10.20.10.0/24 | 10.20.10.0–10.20.10.255 | Entire hypothetical initial user network |
| 10.20.10.0/25 | 10.20.10.0–10.20.10.127 | User group A |
| 10.20.10.128/25 | 10.20.10.128–10.20.10.255 | User group B |

Subnetting allows different policies to be designed, but **merely placing hosts in two different subnets does not automatically enforce access control**: ACLs, firewalls, or corresponding enforcement mechanisms must be present on the traffic path.

### 3.2. IPv6

IPv6 is **128 bits** long, commonly represented as eight groups of hexadecimal numbers separated by colons:

~~~text
2001:0db8:0010:0000:0000:0000:0000:0025
~~~

Leading zeros in each group can be omitted, and **a single contiguous sequence** of all-zero groups can be compressed using "::":

~~~text
2001:db8:10::25/64
~~~

Here **/64** is the network prefix length; the remaining portion is 64 bits. The IPv6 prefix is expressed in bits, following the same principle as IPv4 CIDR. The **2001:db8::/32** range is reserved for documentation and examples, not as a public address range for production deployment.

An IPv6 interface can simultaneously have a **link-local** address, a global address, temporary addresses for privacy, and other addresses. IPv6 does not use broadcast like IPv4; some functions use **multicast**.

### 3.3. Important Address Types

| Address/Range | Role | Security Notes |
|---|---|---|
| **10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16** | Private IPv4 for internal networks | Not directly routed on the public Internet; security policies between zones are still required |
| **127.0.0.0/8**, commonly 127.0.0.1 | IPv4 loopback | Used for internal communication on the same device |
| **169.254.0.0/16** | IPv4 link-local | Common when link addresses are auto-configured; not forwarded across routers |
| **0.0.0.0** | Unspecified IPv4 address; in configuration, may also represent all interfaces on a host | Meaning depends on context: packet, listening configuration, or routing table |
| **255.255.255.255** | IPv4 limited broadcast | Broadcast not forwarded by routers in the normal manner |
| **224.0.0.0/4** | IPv4 multicast | Requires appropriate multicast rules and routing |
| **100.64.0.0/10** | IPv4 shared address space, commonly used for CGNAT | Not RFC 1918; not treated as a public Internet-routable address |
| **::1/128** | IPv6 loopback | Loopback address on the device |
| **fe80::/10** | IPv6 link-local | Used for communication on the local link, including certain ND functions |
| **fc00::/7** | IPv6 unique local | Local address, not routed on the global Internet |
| **2000::/3** | Common currently allocated IPv6 global unicast block | Access is not inherently secure just because an address is global |
| **ff00::/8** | IPv6 multicast | Requires understanding multicast/ICMPv6 traffic; avoid blocking unconditionally |

Documentation ranges used in this lesson such as **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24** (IPv4) and **2001:db8::/32** (IPv6) do not represent active production system addresses.

## 4. Role of IP in Packet Forwarding and Routing

### 4.1. Same Subnet vs. Different Subnet

Suppose:

- The client has address **10.20.10.25/24**.
- The client's default gateway is **10.20.10.1**.
- The application server is at **10.20.20.15/24**.

Address **10.20.20.15** is not in the same **10.20.10.0/24** subnet as the client. Therefore, the client sends the frame on the link to the **MAC address of the default gateway**; the IP packet inside still carries destination **10.20.20.15**. The gateway looks up its routing table and forwards the IP packet toward network **10.20.20.0/24**, if a route exists and policy permits.

Conversely, when two devices are on the same directly connected network, the operating system can deliver the frame to the destination device over that link without going through the default gateway. Network controls must also account for **traffic between hosts on the same subnet**, because a firewall placed only at the gateway may not see this flow.

### 4.2. Packet Path Diagram

~~~mermaid
flowchart LR
    Client["Client\n10.20.10.25/24"]
    GW["Gateway / Firewall\n10.20.10.1"]
    FW["Segmentation Firewall"]
    App["Application Server\n10.20.20.15/24"]
    Db["Database\n10.20.30.12/24"]
    Client -->|"Dest IP: 10.20.20.15"| GW
    GW -->|"Routing table lookup / ACL check"| FW
    FW -->|"Allow only authorized flows"| App
    App -->|"Dest IP: 10.20.30.12"| Db
~~~

Note that the destination IP address in each packet **is normally preserved across routers** (unless an address-translating mechanism like NAT modifies it). By contrast, **the MAC address changes at each hop** because the link-layer frame is reconstructed on each link segment.

A router typically performs:

1. Receives the IP packet on an interface.
2. Validates required header fields and looks up the routing table by **destination IP address**.
3. Selects the best matching route using **longest prefix match**: among matching routes, prefer the longest prefix.
4. Decrements IPv4 **TTL** or IPv6 **Hop Limit**; handles expiration if the value reaches zero.
5. Forwards toward the next hop if the route, link state, and policy permit.

IP enables sending packets across multiple networks, but **having a route does not mean having access permission**. A router may know the path to the data subnet, while a firewall must actively deny connections from the user network to that subnet.

### 4.3. Prefix, Default Route, and Path Selection

Abbreviated routing table example:

~~~text
Destination prefix   Next hop           Meaning
10.20.10.0/24        directly connected Host's local network
10.20.20.0/24        10.20.10.1         Specific route to the application zone
0.0.0.0/0            10.20.10.1         IPv4 default route
~~~

If the routing table contains both **10.20.20.0/24** and **10.0.0.0/8**, a packet sent to **10.20.20.15** prefers **/24** because it is the more specific prefix. **0.0.0.0/0** represents the IPv4 default route; **::/0** is the IPv6 default route.

Errors in prefixes, default routes, routing policies, or route propagation in cloud networks can lead to **loss of connectivity**, **routing to the wrong zone**, or **paths that bypass security controls**. Therefore, reading IP addresses always goes hand in hand with understanding their routes.

## 5. How Are IP Addresses Assigned and Mapped?

### 5.1. Static Addressing, DHCP, SLAAC

IP addresses can be configured **statically** or assigned dynamically:

- **IPv4 DHCP:** A host receives an IPv4 address along with related parameters such as subnet mask, gateway, and DNS as configured on the DHCP server.
- **IPv6 SLAAC:** A device uses information from Router Advertisements to autoconfigure one or more addresses according to the advertised prefix.
- **DHCPv6:** Can provide IPv6 addresses and/or configuration parameters depending on deployment mode.
- **Cloud/container networks:** Addresses may be bound to virtual interfaces, instances, pods, or short-lived resources; allocations and changes must be tracked.

DHCP, SLAAC, and interface state changes mean IPs are often **not stable over time**. For incident investigation, operations teams need to know **which user/asset held an IP address at a given point in time**, rather than only checking current allocation records.

### 5.2. ARP and Neighbor Discovery

IP operates at the network layer but still requires mechanisms to map to link-layer addresses in many environments:

| Environment | Common Mechanism | Purpose | Typical Risks |
|---|---|---|---|
| IPv4 on Ethernet | **ARP** | Find the MAC address corresponding to an IPv4 address on the same link | ARP spoofing/poisoning can misdirect frame forwarding |
| IPv6 on Ethernet | **Neighbor Discovery (ND)** based on ICMPv6 | Neighbor resolution, router discovery, duplicate address detection, and related functions | Rogue Router Advertisements, ND spoofing, or misconfigured protections |

In suitable networks, techniques such as DHCP snooping, Dynamic ARP Inspection, RA Guard, rogue router monitoring, and switch port controls can mitigate certain risks, though supportability and operational context must be verified. **Do not block all ICMPv6**: many critical IPv6 functions depend on ICMPv6, including ND and routing/MTU notifications.

## 6. DNS: Service Names and IP Addresses Are Not One-to-One

Users normally enter a **domain name**, rather than remembering an IP address. DNS can return **A** (IPv4) or **AAAA** (IPv6) records so the client knows which addresses can be used to connect. A single domain name can map to multiple addresses; returned addresses may change due to load balancing, CDNs, failover, or cloud services.

~~~text
User enters: app.example.com
              |
              v
DNS lookup A / AAAA
              |
              v
A suitable destination address, e.g. 203.0.113.80
              |
              v
Establish IP + TCP/QUIC + TLS connection per application
~~~

**DNS does not itself authenticate whether a user is allowed into an application**, and the fact that an IP once served a given domain does not mean it always belongs to the same owner or service. DNSSEC helps authenticate the integrity/origin of DNS data within a chain of trust when properly validated, but does not encrypt query contents. DoH/DoT can protect queries in transit to a resolver; enterprise policy still needs to specify which resolvers are permitted.

In network security, **DNS logs** and **IP traffic** should be combined to correlate domain lookups with actual connections. For services whose IPs change frequently, policies pinned to a single IP may break or create hard-to-manage exceptions; choosing controls based on service identity, domain name, or proxy must match system capabilities.

## 7. NAT Changes How Source and Destination Addresses Appear

**Network Address Translation (NAT)** modifies IP address fields, and in many deployments also maps ports, at an intermediate point. A common form is **NAPT/PAT**: multiple hosts in a private network share a single public IPv4 address by distinguishing sessions via port numbers.

Example of an internal client connecting to an HTTPS server:

~~~text
Before NAT at the client:
  10.20.10.25:52144  -> 203.0.113.80:443  TCP

After NAT at the network gateway:
  198.51.100.25:61001 -> 203.0.113.80:443 TCP

Return response:
  203.0.113.80:443 -> 198.51.100.25:61001 TCP

NAT translates back to:
  203.0.113.80:443 -> 10.20.10.25:52144 TCP
~~~

The addresses from documentation blocks here are **hypothetical examples** and do not represent live connections. The NAT system maintains mapping state to route responses back to the corresponding client.

Consequences:

- The Internet-side server may only see the **public IP of the NAT gateway**, not the client's private IP directly.
- Firewalls positioned before and after NAT may **log different addresses/ports** for the same flow.
- Attributing an event to an internal client may require **timestamp, IP, port, protocol, NAT logs, and DHCP/VPN allocation logs**.
- NAT can change direct reachability between two endpoints, but **must not be treated as an authorization mechanism or a replacement for a firewall**.

IPv6 generally provides enough address space that traditional IPv4-style NAT is unnecessary. An IPv6 address may be global unicast yet still subject to firewall policies and access controls; **a global address does not mean Internet-accessible by default**.

## 8. Why IP Matters in Defense-in-Depth Architecture

IP addresses are a foundational input for many network controls, but each mechanism should be combined with other evidence rather than treating IP as sole proof of identity.

### 8.1. Segmentation and Firewalls

**Network segmentation** divides infrastructure into zones with different trust levels, functions, and access permissions: user networks, public services, applications, databases, management, and guest networks. **IP prefixes** help describe zones and flows at the network layer; firewalls/ACLs enforce policy.

Illustrative segmentation plan:

| Zone | CIDR | Role | Primary Access Policy |
|---|---|---|---|
| Users | 10.20.10.0/24 | Employee workstations | Call required APIs only; no direct DB access |
| App | 10.20.20.0/24 | Application services | Reach only DB, DNS, and approved dependencies |
| Data | 10.20.30.0/24 | Databases | Accept connections only from authorized applications |
| Admin | 10.20.40.0/24 | Bastion, administration | Restricted by role, MFA, and audit logging |
| Guest | 10.20.50.0/24 | Guest Wi-Fi | Policy-controlled Internet access, no internal zone access |

Conceptual flow matrix:

| Source | Destination | Illustrative Service | Decision |
|---|---|---|---|
| Users | App | TCP 443 | **ALLOW** if the application is published internally |
| App | Data | TCP 5432 | **ALLOW** only from approved workloads |
| Users | Data | TCP 5432 | **DENY + LOG** |
| Guest | Admin | TCP 22/3389 | **DENY + LOG** |
| Admin via bastion | Managed hosts | Approved management ports | **Conditional ALLOW** |
| App | Arbitrary Internet | Any | **DENY**, granting only required egress exceptions |

The ports and subnets in the table are illustrative only; production systems must be based on actual architecture, protocols, and business requirements.

An illustrative policy, **not vendor-specific firewall syntax**:

~~~yaml
default: deny
rules:
  - source: 10.20.10.0/24
    destination: 10.20.20.0/24
    protocol: tcp
    destination_port: 443
    action: allow
  - source: app-workload-identity
    destination: data-service
    protocol: tcp
    destination_port: 5432
    action: allow
  - source: 10.20.10.0/24
    destination: 10.20.30.0/24
    action: deny
    log: true
~~~

Rules may reference IPs, subnets, workload labels, or identities depending on the product. For hosts or services whose IPs change frequently, **relying solely on static IPs** can break connectivity or open overly broad access. The closer segmentation gets to the workload, the more it needs service identity and dynamic policy.

### 8.2. VPN, ZTNA, and Identity

A VPN can assign an IP address from a **VPN pool** to a remote host. Systems may use this pool for routing and applying rules, but **possessing an IP from the pool does not prove the user is trustworthy**. Additional checks are needed for account, MFA, device posture, role, session, and destination.

ZTNA typically focuses on granting access to specific applications or services. In both VPN and ZTNA, logs mapping **IP ↔ session ↔ identity ↔ timestamp** help investigate a suspicious connection.

### 8.3. DNS, Wi-Fi, and Cloud Networks

- **DNS:** Resolvers, query policies, domain names, and returned IPs help identify anomalous connections; caching, CDNs, and encrypted resolution must be accounted for.
- **Wi-Fi:** Access points and network policies can place guests or managed devices into separate VLANs/subnets; a guest IP must never gain access to internal assets merely for sharing the same wireless infrastructure.
- **Cloud:** VPC/VNet, subnets, route tables, security groups, network ACLs, private endpoints, and NAT gateways all use addresses/prefixes. Even a subnet designed as "private" must still have its actual routes and any public endpoints verified.
- **Containers/Kubernetes:** Pod IPs can change. Effective access restriction should use NetworkPolicy, labels, or workload identities if enforced by the network platform, rather than manually maintaining pod IP lists.

### 8.4. Packet Monitoring, IDS/IPS, and Response

In monitoring, **source IP**, **destination IP**, **protocol**, **port**, **timestamp**, **action**, and **interface/zone** show where a flow was observed and how it was handled. IDS/IPS can use IPs to correlate indicators of port scanning, communication with suspicious endpoints, or anomalous lateral connections.

An alert such as "10.20.10.25 attempted to reach 10.20.30.12:5432" must be correlated with firewall, DNS, DHCP/VPN, endpoint, and application logs. An IP alone is not enough to conclude who used the machine, whether it was compromised, or whether the behavior is an attack.

## 9. Security Implications: IP Is Useful but Can Be Abused

### 9.1. IP Address Spoofing (*IP Spoofing*)

An attacker can craft packets containing a **forged source IP**. This technique can appear in certain DDoS/reflection attacks or attempts to bypass mechanisms that overly trust IP addresses.

Spoofing a source IP does not automatically grant the ability to receive responses at the forged address: TCP handshakes and return packet routing impose practical constraints; however, source IP should still never be treated as strong authentication.

Supporting countermeasures include:

- **Ingress/egress filtering:** Verify whether the source address is plausible for the network/link receiving the packet; reduce propagation of packets with forged sources.
- **uRPF** where appropriate: Validate the reverse path toward the source; use caution in networks with asymmetric routing.
- **Higher-layer authentication:** TLS/mTLS, user authentication, managed keys or tokens, and application-level authorization.
- **Anomaly monitoring:** Detect traffic with out-of-range sources, private addresses appearing on Internet-facing interfaces, or events inconsistent with the routing topology.

### 9.2. Confusing IP with Identity and Access Rights

A single public IP can represent thousands of devices behind CGNAT; a service can use a shared CDN IP; private IPs can be reused across different VPCs or VPN networks; a device can change IPs within the same day.

Consequently, a rule like "address X is person A" easily leads to **misattribution of events**, **erroneous access grants**, or **erroneous blocks**. An IP allowlist is useful as a layer to reduce attack surface, but must be paired with strong authentication/authorization and list maintenance processes.

### 9.3. Address Scanning and Lateral Movement

Once an attacker compromises a host, probing destination addresses within a subnet or across multiple subnets can help locate unprotected services. **Segmentation** limits reachable scope; **internal firewalls** block unnecessary ports; **IDS/telemetry** detects anomalous traffic; **application authentication** limits damage even if network connectivity reaches the service.

### 9.4. Attack Surface Exposure from Misrouting or Misconfiguration

Typical mistakes include:

- Placing management interfaces in an Internet-reachable subnet, or unintentionally exposing a public IP.
- Allowing overly broad **0.0.0.0/0** or **::/0** ranges in sensitive access rules.
- Defining separate subnets while routes/firewalls allow unrestricted inter-zone communication.
- Writing only IPv4 policies while overlooking enabled IPv6.
- Misinterpreting the source IP shown after NAT/proxy as the user's true address.
- Blocking all ICMP/ICMPv6, breaking certain network functions, error reporting, and Path MTU Discovery.

A key principle is to **verify both configuration and actual traffic paths**: a deny rule is only effective if real traffic passes through the enforcement point.

## 10. Reading Network Logs: From One IP to the Full Event Picture

Suppose a firewall records this illustrative event:

~~~text
time=2026-11-28T09:00:00+07:00
src_ip=10.20.10.25 src_port=52341
dst_ip=10.20.30.12 dst_port=5432 protocol=tcp
src_zone=users dst_zone=data
action=deny rule=block-users-to-data
~~~

Interpretation:

1. **Source IP 10.20.10.25** belongs to the Users zone in the hypothetical diagram; correlate which device was assigned that address **at the time of the log**.
2. **Destination IP 10.20.30.12** belongs to the Data zone; port **5432** is commonly associated with PostgreSQL, though port alone does not prove the actual service.
3. **action=deny** indicates the control point rejected the traffic under the rule named in the log.
4. Check whether this was an application misconfiguration, authorized testing, or a device probing for services.
5. If signs of attack exist, further investigate DNS, VPN/DHCP, endpoint, and IDS logs, as well as flows from the same source within the relevant time window.

Notes on observation point:

| Log Location | Visible IPs | Implications |
|---|---|---|
| Client before NAT | Client private IP and external destination IP | Easy to correlate with process, account, and internal address allocation |
| Firewall before NAT | Usually sees private addresses, depending on architecture and processing order | Useful for attributing flows to internal subnets |
| Firewall after NAT | May see public IP and translated port | Requires NAT translation logs to trace back to the originating host |
| Reverse proxy / load balancer | May see IP of proxy or nearest peer | Requires trusted mechanism for forwarding client info; do not trust self-asserted headers from the Internet |
| IDS via mirror port | Sees only traffic passing the mirrored point | May miss east-west traffic within the same subnet or encrypted segments |

With IPv6, logs may contain multiple addresses for the same device due to temporary addresses or multiple interfaces. Always record **accurate timestamps**, timezone, interface, network zone, and device/user identifiers when available, and protect logs against tampering.

## 11. Practice: Observing IPs and Packet Paths

This is a **read and verify** exercise in a network/lab you are authorized to manage. Addresses in the examples are documentation or hypothetical internal addresses.

### 11.1. Observing Addresses, Prefixes, and Routes

On Linux:

~~~bash
# View IPv4/IPv6 addresses on interfaces
ip -br address

# View IPv4 and IPv6 routes
ip route
ip -6 route

# Check which route the OS selects to an example IPv4 destination
ip route get 10.20.20.15
~~~

On Windows PowerShell:

~~~powershell
# View IPv4/IPv6 addresses and prefix lengths
Get-NetIPAddress

# View IP routing table
Get-NetRoute

# Test TCP port connectivity to an authorized lab service
Test-NetConnection -ComputerName 10.20.20.15 -Port 443
~~~

Look for the active address, prefix length, default gateway/route, and selected interface. **Do not assume that having a route means the connection will succeed**; firewalls, non-listening services, DNS, TLS, or application permissions can all cause communication to fail.

### 11.2. Observing Domain-to-IP Mapping

On Linux (if appropriate utilities are installed):

~~~bash
dig A example.com
dig AAAA example.com
~~~

On Windows:

~~~powershell
Resolve-DnsName example.com -Type A
Resolve-DnsName example.com -Type AAAA
~~~

Check whether the same name has multiple records, what the DNS response TTL is, and whether returned addresses change over time. Results are not necessarily identical across different resolvers or network locations.

### 11.3. Safe Segmentation Lab

In a test network with two subnets **10.20.10.0/24** and **10.20.30.0/24**:

1. Place a test client in the Users zone and a test server in the Data zone.
2. Configure policy to allow only valid lab flows while denying Users → Data to unapproved ports.
3. Verify from the client that access to permitted services succeeds and access to prohibited services fails.
4. Correlate firewall logs at the time of testing, noting source IP, destination IP, port, decision, and observation point.
5. If the lab has VPN/NAT, test again to see which IPs are logged before and after address translation.

Expected policy outcomes:

~~~text
10.20.10.25 -> 10.20.20.15:443    ALLOW (if approved)
10.20.10.25 -> 10.20.30.12:5432   DENY + LOG
10.20.20.15 -> 10.20.30.12:5432   ALLOW (if required by app)
~~~

These are **simulated outcomes**, not actual logs captured from a system. When evaluating a real network, consider return paths, existing connections, IPv6, backup routes, and management/monitoring flows.

### 11.4. Self-Check Questions

1. Why does a host with IP **10.20.10.25/24** typically need a default gateway to communicate with **10.20.20.15/24**?
2. Why does a router change the frame's MAC address when forwarding, while normally leaving the destination IP unchanged?
3. For a host assigned a dynamic IP via DHCP, which logs are needed to determine who used that IP at a past point in time?
4. Why is a public IP address behind NAT insufficient to prove which user initiated a connection?
5. In what ways can IPv6 cause an IPv4-only filtering architecture to miss controls?
6. If a firewall already blocked connections to the DB but an IDS still alerts on bulk IP scanning, how do these two signals complement each other?

**Hint:** When answering, always separate address, subnet, route, service, identity, and timestamp. These are distinct factors even though they may appear in the same network event record.

## 12. Key Takeaways

- **IP addresses locate source and destination at the network layer**, helping routers decide paths across networks; they do not by themselves prove identity or guarantee packet delivery.
- **Prefixes/CIDR and routing tables** determine which range an address belongs to and where packets go; firewalls/ACLs decide which flows are permitted across boundaries.
- **Both IPv4 and IPv6 must be protected**. Differences in allocation, Neighbor Discovery, multicast, and temporary addresses affect policies and investigation.
- **DNS, NAT, DHCP, VPNs, and proxies** introduce additional mappings between domains, users, addresses, and sessions; incident investigation must preserve exact timestamps and observation points.
- **Defense-in-depth cannot rely on IP alone**: combine segmentation, authentication, application permissions, TLS, egress controls, IDS/IPS, logging, and response procedures.

When encountering an unfamiliar packet, the three most useful questions are: **Where does this address currently belong? Which boundaries does the packet cross? Besides IP, what evidence confirms this is an authorized connection?** Answering these three questions helps you read traffic accurately and place security controls in the right places.
