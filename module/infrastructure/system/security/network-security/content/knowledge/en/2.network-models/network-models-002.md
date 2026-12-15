# LAN, WAN, Internet, and private network

> **Chapter:** Network Models
>
> **Scope:** SECURITY_NETWORK_SECURITY — learn to identify network types, trace traffic paths, and select appropriate safeguards at each trust boundary.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **LAN**, **WAN**, **Internet**, and **private network** by connectivity scope, administrative authority, and accessibility; explain why these concepts can overlap.
2. Describe a packet's path within a single subnet, across VLANs, over a WAN, and out to the Internet; identify the roles of switches, routers, gateways, firewalls, DNS, and NAT.
3. Recognize private IPv4 addresses, public IPv4 addresses, and internal IPv6 addresses; avoid equating private addressing with security.
4. Design a baseline architecture connecting headquarters, branch offices, and cloud networks with segmentation, access policies, VPNs, and monitoring points.
5. Use network observation commands to isolate connectivity failures while distinguishing routing issues, name resolution issues, and traffic blocked by security policy.

## 1. Four concepts viewed from different angles

A **LAN (Local Area Network)** is a local network, typically connecting devices within a home, office, school, or campus with a relatively centralized scope of management. A **WAN (Wide Area Network)** connects networks or sites across large geographic distances, such as headquarters and branch offices. The **Internet** is the global system of interconnected autonomous networks exchanging traffic with one another. A **private network** is a network whose access scope is controlled by an organization or owner, often using addresses not directly routed on the public Internet.

The first three concepts primarily describe **scope and connectivity**, whereas the last speaks more to **access permissions and administrative boundaries**. A LAN can be a private network; multiple private LANs can connect over a WAN; a WAN can use the Internet as its underlying transport; a private network can span multiple locations or exist in the cloud.

| Concept | Question answered | Example | Security takeaway |
| --- | --- | --- | --- |
| **LAN** | How do devices connect locally? | PCs, printers, and APs on an office network | Being on the same LAN does not mean permission to access every device; internal segmentation and access control are needed. |
| **WAN** | How are distant sites or networks connected? | Headquarters connected to branches via leased line, MPLS, or VPN | Must check encryption level, mutual authentication, routing, and provider trust level. |
| **Internet** | How does our network exchange traffic with other networks globally? | Users accessing public websites | Must protect the network perimeter, DNS, application connections, and externally exposed services. |
| **Private network** | Who can reach internal resources? | Enterprise `10.20.0.0/16` network; cloud VPC | Having private IPs or a private network does not automatically create security; policies and monitoring are still required. |

**Short example:** A laptop in Hanoi connects to office Wi-Fi (LAN), accesses a database in Ho Chi Minh City over a site-to-site link (WAN), and also opens a public website on the Internet. The database may sit in a private network and only be accessible via VPN from authorized device groups.

## 2. Core components and basic packet path

To understand LANs, WANs, and the Internet, several foundational functions must be distinguished:

| Component | Typical role | Security perspective |
| --- | --- | --- |
| **Layer 2 switch** | Forwards Ethernet frames by MAC address within the same Layer 2/VLAN domain. | Port limits, rogue-device prevention, and VLAN segmentation; requires loop-prevention mechanisms. |
| **Access Point (AP)** | Connects Wi-Fi devices to the local network. | WPA2/WPA3-Enterprise, 802.1X, and separating guest networks from employee networks. |
| **Layer 3 router / gateway** | Forwards IP packets between subnets according to a routing table. | Can control routes, prevent source spoofing, and apply ACLs or steer traffic through a firewall. |
| **Firewall** | Decides whether to allow or block flows based on policy; usually tracks session state. | Protects boundaries between zones such as users, servers, DMZ, Internet, and cloud. |
| **DNS resolver** | Translates domain names into records such as A/AAAA. | Can filter malicious domains and log anomalous queries; DNS does not replace TLS certificate validation. |
| **NAT** | Maps addresses and/or ports, typically so private IPv4 hosts can reach the Internet. | Helps share public IPv4 addresses, but **does not replace a firewall** or authorization. |

### 2.1. Within the same subnet

Suppose host A has address `192.168.10.20/24`, host B is `192.168.10.55/24`, and the gateway is `192.168.10.1`. When A sends a packet to B, A determines B is on the same `192.168.10.0/24` network, finds B's MAC using ARP (over IPv4), and sends the frame through the switch. **This traffic does not have to pass through the default gateway**; to enforce policy between A and B, controls are needed inside the LAN, on the endpoints, or via an architecture that forces traffic through a policy enforcement point.

### 2.2. Across different subnets

If A needs to reach `192.168.20.40/24`, the destination lies outside A's subnet. The host sends the packet to its next hop, usually default gateway `192.168.10.1`. The router or firewall routes toward the destination network, may enforce inter-VLAN policy, and forwards the packet onward. Before a connection can succeed, there must be a **forward path, a return path, and an allowing policy**.

```text
Host A (192.168.10.20/24)
        │  Ethernet / Wi-Fi
        ▼
Switch / AP — VLAN USERS (192.168.10.0/24)
        │
        ▼
Gateway / Firewall (192.168.10.1)
        ├── VLAN SERVERS (192.168.20.0/24)
        └── ISP / WAN / Internet
```

On IPv6, the corresponding neighbor discovery mechanism uses **Neighbor Discovery (NDP)** instead of ARP; the principles of evaluating destination prefixes and choosing a next hop remain similar. Routers do not forward ordinary Layer 2 broadcasts between subnets.

## 3. LAN: geographically close, not the same trust level

LANs typically rely on wired Ethernet and Wi-Fi. Switches forward frames within a Layer 2 domain, while routers or Layer 3 switches connect subnets. In small networks, all devices might share one subnet; in enterprises, that increases blast radius and makes it easier for a compromised device to reach others.

### VLANs and segmentation

A **VLAN (Virtual LAN)** divides a physical switch infrastructure into multiple logical Layer 2 domains. Each VLAN usually uses its own subnet; communication between them requires Layer 3 routing. For example:

| Zone | VLAN | Illustrative subnet | Access principle |
| --- | ---: | --- | --- |
| Employees | 10 | `192.168.10.0/24` | Access to the Internet and approved business services. |
| Application servers | 20 | `192.168.20.0/24` | Accept connections only on required application ports. |
| Admin devices | 30 | `192.168.30.0/24` | Only authorized admin devices/accounts may connect. |
| Guest Wi-Fi | 40 | `192.168.40.0/24` | Internet only; block paths to internal subnets. |

VLANs create Layer 2 boundaries; **VLANs alone do not enforce authorization**. ACLs, firewalls, or endpoint controls are needed to decide which flows may cross Layer 3 boundaries. For sensitive applications, *microsegmentation* can also restrict flows between servers in the same zone.

### Notable LAN risks

- **ARP spoofing/poisoning:** a device forges IP–MAC mappings to intercept or redirect IPv4 traffic. Switches supporting *DHCP snooping* and *Dynamic ARP Inspection* can help reduce this risk when deployed properly.
- **Rogue devices and uncontrolled Wi-Fi access:** use 802.1X/NAC to verify device or user identity; create a separate guest SSID/VLAN with policies blocking internal access.
- **Lateral movement:** a malware-infected employee machine attempts SMB/RDP/SSH connections to other machines. Segmentation, least privilege, workstation firewalls, and internal traffic monitoring shrink the attack surface.
- **Layer 2 misconfiguration:** trunks allowing too many VLANs, misconfigured access ports, switching loops. Restrict VLANs on trunks, harden edge ports, and use loop prevention such as STP as designed.

## 4. WAN: connecting distant networks

A WAN is not a single technology. It refers to the scope of connecting geographically separated sites or systems. An enterprise may use multiple WAN types in parallel to balance cost, latency, reliability, and security:

| Technology / connection type | How it works | Security considerations |
| --- | --- | --- |
| **Leased line / dedicated link** | Carrier provides a circuit between sites. | Limits logical infrastructure sharing, but does not inherently guarantee end-to-end encryption. |
| **Carrier MPLS VPN** | Carrier forwards traffic over MPLS infrastructure and isolates routing per service. | Logical separation; **MPLS does not encrypt data by default**. |
| **Site-to-site VPN over Internet** | Gateways at two sites establish a tunnel, typically using IPsec. | Verify peer authentication, encryption algorithms, key management, allowed subnets, and availability. |
| **SD-WAN** | Steers traffic across multiple links such as Internet, MPLS, and 4G/5G by policy. | Encryption capabilities vary by product/configuration; protect the management plane and centralized controls. |

An important distinction is **underlay** vs. **overlay**. The underlay is the physical/IP transport actually carrying packets; the overlay is the logical connectivity built on top. For example, the Internet can serve as the underlay for a site-to-site IPsec tunnel; applications see connectivity between two private subnets as a logical WAN link. A VPN protects data across the tunnel segment when properly configured, but does not prove every host inside the tunnel is trustworthy.

### Routing and cross-site reachability

Suppose headquarters uses `10.10.0.0/16` and a branch uses `10.20.0.0/16`. For branch machines to reach an internal service at HQ, the gateway needs a route to the remote network via the WAN link; HQ also needs a return route to the branch network. Firewalls must allow the exact source, destination, port, and business purpose. With many sites, dynamic routing protocols can be more convenient than configuring individual static routes, but route advertisement sources must be controlled and unnecessary prefix propagation avoided.

**Duplicate or overlapping** subnets complicate routing and VPNs. Plan non-overlapping IP ranges before connecting branch offices to HQ or the cloud. WAN incidents can stem from link outages, failed tunnels, mismatched MTU, asymmetric routing, DNS, or firewall policies; checking layer by layer is faster than guessing "the Internet is broken."

## 5. Internet: the global internetwork

The Internet connects networks managed by many organizations. Internet Service Providers (ISPs) supply transit; Autonomous Systems (ASes) exchange prefix reachability, usually via **BGP**. Internet routing determines direction between networks and does not guarantee all packets always follow the same path.

When someone opens `https://example.com` from an office, traffic typically goes through these steps:

1. The device uses a resolver to look up the appropriate IP address for the domain name (if not cached).
2. The device sends packets to its gateway if the destination IP is not in its directly attached subnet.
3. The firewall checks policy; for private IPv4 addresses, the edge device typically performs source NAT/PAT to a public address.
4. Traffic traverses the ISP and intermediate networks to the destination service's infrastructure.
5. The browser establishes HTTPS/TLS and validates the server certificate to authenticate the service and encrypt the session contents.

**DNS, BGP, NAT, TLS, and firewalls solve different problems.** DNS resolves names; BGP exchanges paths between ASes; NAT translates addresses/ports; TLS protects application sessions; firewalls enforce access policy. Network reachability to an IP address does not guarantee accurate name resolution, a running service, or successful TLS validation.

### Securing Internet connectivity

- **Reduce attack surface:** expose only services genuinely required externally; place public services in controlled zones like a DMZ or behind a reverse proxy/WAF where appropriate.
- **Egress filtering:** restrict outbound traffic by host role, application, and port; prevent internal hosts from freely using unnecessary protocols.
- **DNS security:** use trusted resolvers, monitor anomalous domains, and prevent unauthorized DNS configuration changes. DNS can be encrypted where appropriate, though encrypted DNS alone does not make destination domains safe.
- **Application protection:** HTTPS/TLS with certificate validation, software patching, strong authentication, limiting privileged accounts, and key/secret management.
- **Visibility and response:** aggregate firewall, DNS, proxy, NetFlow/IPFIX logs, and IDS/IPS alerts. Logging and detection must be paired with investigation and incident response processes.

## 6. Private network: controlled access scope

In practice, "private network" usually describes internal subnets that are not publicly routed and whose access is authorized through an enterprise, data center, or cloud platform. A private network can live entirely inside a LAN, span a WAN, or exist as a virtual network (VPC/VNet) in the cloud.

### 6.1. How do private IP addresses differ from public IPs?

RFC 1918 reserves three IPv4 ranges for private use:

| Private IPv4 range | CIDR | Theoretical capacity |
| --- | --- | ---: |
| `10.0.0.0` to `10.255.255.255` | `10.0.0.0/8` | 16,777,216 addresses |
| `172.16.0.0` to `172.31.255.255` | `172.16.0.0/12` | 1,048,576 addresses |
| `192.168.0.0` to `192.168.255.255` | `192.168.0.0/16` | 65,536 addresses |

These ranges **are not advertised as normal public Internet routes**; different organizations may reuse overlapping private addresses in independent networks. `172.20.1.5` is a private address, whereas `172.32.1.5` is **not** in RFC 1918. Addresses such as `127.0.0.1` (loopback) and `169.254.0.0/16` (link-local) serve other special purposes and are not RFC 1918 ranges.

IPv6 has **Unique Local Addresses (ULA)** in `fc00::/7`; in current deployments, locally generated ULAs commonly fall within `fd00::/8`. IPv6 also has *link-local* addresses `fe80::/10` meaningful only on the corresponding link. With IPv6, do not assume NAT is required for security: global addresses can be used alongside a firewall that blocks unauthorized inbound connections by default.

Remember that **private IP does not mean "already secure."** Malware on an internal machine, compromised VPN credentials, or overly broad inter-subnet policies can still lead to unauthorized access. Conversely, a server with a public IP can still be tightly protected with firewalls, authentication, and secure application design.

### 6.2. Private networks in the cloud

A VPC/VNet is a logical network defined by the customer within a cloud provider's infrastructure, consisting of subnets, routing tables, and traffic-control layers. A "private" subnet generally means workloads have no direct inbound path from the Internet under the current configuration; the exact behavior depends on route tables, public IPs, internet gateways, NAT gateways, load balancers, and platform security policies.

For example, an application server in a private subnet can call an Internet API via a NAT gateway without being directly reachable from the Internet. Administrative access should go through authorized mechanisms such as a bastion, VPN, or identity-aware administrative channel with logging. When connecting cloud to on-premises, site-to-site VPN or dedicated interconnects are typically used; avoid overlapping CIDRs and enforce policy on both sides.

### 6.3. Does a VPN make a network a private network?

A **VPN (Virtual Private Network)** establishes a protected logical connection between endpoints or networks, typically over untrusted infrastructure. Two common types:

- **Remote-access VPN:** user devices connect to enterprise resources. Requires strong authentication (preferably MFA), device posture checks, and per-group/application authorization.
- **Site-to-site VPN:** connects gateways of different networks, such as HQ and branches. Requires restricting advertised subnets and permitted flows between both sides.

A VPN is **a connectivity mechanism**, whereas a private network is **an access-scope model**. A VPN does not replace segmentation, application authentication, or monitoring. With *split tunneling*, part of the traffic goes through the tunnel while the rest can go directly to the Internet; understand the design so policies and log collection are placed accurately.

## 7. Architectural picture: HQ, branch, cloud, and Internet

Consider an enterprise with headquarters, one branch office, and an application system in the cloud. The ranges below are **assumptions for this lesson**, not a live system configuration:

| Area | Example range | Function |
| --- | --- | --- |
| HQ — employees | `10.10.10.0/24` | Workstations, user devices |
| HQ — management | `10.10.30.0/24` | Authorized management workstations |
| Branch — employees | `10.20.10.0/24` | Branch workstations |
| Cloud VPC | `10.30.0.0/16` | Application and data subnets |
| Cloud app server | `10.30.2.10` | Internal HTTPS service on TCP/443 |

```mermaid
flowchart TB
    HQ["HQ LAN<br/>10.10.10.0/24"] --> FWHQ["HQ Firewall / gateway"]
    ADMIN["Admin LAN<br/>10.10.30.0/24"] --> FWHQ
    FWHQ --> ISP["ISP / Internet"]
    ISP --> WEB["Public Internet services"]
    BR["Branch LAN<br/>10.20.10.0/24"] --> FWBR["Branch Firewall / gateway"]
    FWBR -. "WAN: IPsec tunnel over Internet" .- FWHQ
    FWHQ -. "IPsec tunnel / private link" .- CLOUDGW["Cloud gateway"]
    CLOUDGW --> VPC["Private network / VPC<br/>10.30.0.0/16"]
    VPC --> APP["Internal app<br/>10.30.2.10:443"]
```

The diagram illustrates **logical connectivity**. The dashed tunnel paths may run over the Internet itself, even though individual ISP routers are omitted. A VPC can contain multiple subnets, route tables, and security groups rather than a single flat network. Access flows must be approved per business need, such as:

| Flow | Action | Reason |
| --- | --- | --- |
| Branch `10.20.10.0/24` → app `10.30.2.10:443` | Conditional allow | Branch employees use authorized HTTPS application. |
| Guest Wi-Fi → `10.10.0.0/16`, `10.20.0.0/16`, `10.30.0.0/16` | Deny | Guests have no business need to reach internal networks. |
| Regular workstation → server management services (SSH/RDP) | Default deny | Reduce lateral movement and unauthorized privileged access. |
| Authenticated admin station → approved management services | Allow only required source/port/destination | Apply least privilege and log activity. |

A vendor-neutral illustrative policy can be represented in pseudodata as follows (this is **pseudocode**, not syntax to load directly into a firewall):

```yaml
rules:
  - name: branch-to-internal-app
    source: 10.20.10.0/24
    destination: 10.30.2.10/32
    protocol: tcp
    port: 443
    action: allow
    log: true
  - name: deny-other-branch-to-cloud
    source: 10.20.10.0/24
    destination: 10.30.0.0/16
    action: deny
    log: true
```

On a stateful firewall, return traffic for an allowed session is normally handled by session state; do not read the pseudocode above as a complete configuration for every traffic direction. In the cloud, policies across security groups, network ACLs, and perimeter devices may combine; check the actual evaluation order and semantics for each provider.

### Analyzing an application access request

Suppose a branch host `10.20.10.25` wants to access `10.30.2.10:443`:

1. The branch host determines the destination is outside its subnet and sends the packet to its default gateway.
2. The branch gateway looks up the `10.30.0.0/16` route through the corresponding tunnel/WAN and checks access policy.
3. If traversing the Internet via IPsec, the inner packet is protected inside the tunnel between gateways; intermediate routers mainly forward the outer tunnel packet.
4. The cloud gateway receives and decapsulates the tunnel, checks routes and policies, and forwards to application `10.30.2.10`.
5. The application replies via the appropriate return path; the client must also pass authentication and authorization at the **application layer**. Simply opening TCP/443 does not mean every user may read the data.

Threat modeling this flow should ask: Who controls the client machine? Who authenticates the VPN connection? Is the branch permitted to access the entire VPC? If a branch account is compromised, which subnets could an attacker scan? Which logs help distinguish legitimate errors from intrusion attempts?

## 8. Observing and troubleshooting: tracing layer by layer

When an application is unreachable, inspect from the device, addressing, and routes through DNS, TCP/TLS connectivity, and policy. The examples below are only for **observation on hosts you are authorized to administer**, not for scanning or modifying other systems.

| What to check | Windows | Linux/macOS (OS-dependent) | How to interpret |
| --- | --- | --- | --- |
| IP, subnet, gateway, DNS | `ipconfig /all` | `ip addr`, `ip route`; macOS: `ifconfig`, `netstat -rn` | Wrong IP/mask/default gateway can prevent leaving the subnet. |
| Routing table | `route print` | `ip route`; macOS: `netstat -rn` | Shows which interface/next hop a destination network will use. |
| Name resolution | `nslookup example.com` | `dig example.com` (if installed), `nslookup example.com` | Broken DNS does not mean IP connectivity is down. |
| Reachability to a destination | `ping <IP>` | `ping <IP>` | Ping failure may be due to blocked ICMP and does not prove the service is unreachable. |
| Observable hops | `tracert <IP>` | `traceroute <IP>` (if available) | Some hops do not reply to probes; that does not mean traffic stops there. |
| Service TCP connectivity | `Test-NetConnection <host> -Port 443` (PowerShell) | `curl -v https://<host>` | Failure can stem from route, firewall, TCP, TLS, or service; read the error carefully to classify. |

**Practical note:** Replace `<IP>` and `<host>` with targets in a lab environment or systems you are authorized to test. `tracert`/`traceroute` is not an absolute map of the path, because routers may ignore probes, alter paths, or rate-limit responses.

A typical fault-isolation flow looks like:

```text
Valid IP and active link/Wi-Fi?
  ├─ No  → check DHCP, physical link, AP, VLAN
  └─ Yes → Route to subnet/destination exists?
           ├─ No  → check gateway, routing table, tunnel/WAN
           └─ Yes → DNS resolves properly (if using a name)?
                    ├─ No  → resolver, records, DNS policy
                    └─ Yes → TCP/TLS/application working?
                             ├─ No  → firewall, service, certificate, logs
                             └─ Yes → check application permissions and link quality
```

In enterprise environments, firewall logs show whether flows were blocked or allowed, flow logs/NetFlow/IPFIX show source–destination–port and traffic volume, and IDS/IPS help detect signs of attack. **IDS** typically focuses on alerting; **IPS** can block traffic depending on deployment. Traffic visibility depends on sensor placement, collection technique, and encryption; a sensor on the Internet egress path may miss flows between hosts in the same VLAN.

## 9. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "WAN is the Internet." | WAN refers to wide-area connectivity scope. It can run over leased lines, MPLS, the Internet, or multiple link types simultaneously. |
| "Hosts on the same LAN can communicate freely." | VLANs, host firewalls, ACLs, and segmentation controls can restrict access even within a LAN. |
| "Having a 192.168.x.x address means it's secure." | Private addressing only governs local addressing/public routing; it does not authenticate users or stop attackers inside the network. |
| "Having NAT means having a firewall." | NAT translates addresses/ports; allow/deny policies must be designed and verified separately. |
| "MPLS VPN always encrypts traffic." | MPLS VPN services normally isolate traffic logically, not automatically end-to-end encrypted. |
| "Opening a VPN for the whole subnet means all access is secure." | A VPN protects transit/peer identity per configuration; application authorization, segmentation, device checks, and monitoring are still needed. |
| "If ping fails, the network is definitely down." | ICMP may be blocked or rate-limited; verify with routes, DNS, TCP/TLS, and logs. |
| "A cloud private network cannot connect to the Internet." | Workloads may have outbound Internet access via NAT/proxy/gateway depending on routes and policies, even without accepting direct inbound connections. |

## 10. Self-check exercises and solutions

**Scenario:** An office network has VLAN 10 (`192.168.10.0/24`) for employees, VLAN 20 (`192.168.20.0/24`) for servers, and VLAN 40 (`192.168.40.0/24`) for guests. Gateways for all VLANs run on a firewall; the office connects to VPC `10.30.0.0/16` via a site-to-site VPN. Guest host `192.168.40.50` must not access internal resources, while employee host `192.168.10.25` needs to access `10.30.2.10:443`.

**Question 1.** `192.168.10.25` sends traffic to `192.168.10.60`. Must it go through the default gateway?

**Answer:** No, if both are in the same subnet and Layer 2 operation is normal; the hosts can communicate directly within VLAN 10. Controlling this flow requires appropriate internal protection mechanisms.

**Question 2.** Wi-Fi guest `192.168.40.50` attempts to connect to `192.168.20.10:443`. Where should the policy be enforced?

**Answer:** At the routing or firewall point between VLAN 40 and VLAN 20, paired with a default-deny policy from the guest network to internal subnets. Host firewalls on the servers can also be added.

**Question 3.** An employee host cannot reach the application in the VPC even though the VPN tunnel is "up." What should be checked?

**Answer:** Check forward and return routes, subnets included in the tunnel, CIDR overlap, firewall/security group/network ACL policies, DNS if accessing by name, TCP/443 connectivity, and application logs. Tunnel status alone reflects only part of the connection.

**Question 4.** Why shouldn't the entire guest subnet be granted access to the VPC even though both networks use private IPs?

**Answer:** Using private IPs provides neither authentication nor authorization. Flows must be restricted by role, destination, and business purpose; the guest network is a low-trust zone.

## 11. Design principles to remember

When designing a secure network, start with an **asset and business-flow map**: which device talks to which service, on which port, who manages it, and whether the path stays within the LAN, crosses a WAN, or goes out to the Internet. Next, divide trust zones, choose non-overlapping address ranges, place policy enforcement points, authenticate connections, and open only proven-necessary flows. Protect both **north–south** traffic (entering/leaving the network) and **east–west** traffic (between internal workloads/zones).

For WAN or VPN, clearly define transport, encryption, peer identities, redundant paths, and access limits. For the Internet, control exposed services, egress, DNS, and TLS. For LANs and private networks, prioritize segmentation, user/device authentication, internal firewalls, and visibility to detect lateral movement. Test both permitted connections **and** connections that must be blocked, and inspect logs to confirm policies behave as designed.

**Key takeaway:** LAN, WAN, and Internet describe how networks connect; private network describes controlled access scope. Network security comes from defining trust boundaries, granting least-privilege access, protecting data in transit, and continuously observing traffic — not from what a network is called or whether it uses private IP addresses.
