# Subnet Segmentation

> **Chapter:** Segmentation  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Focus:** Designing subnet-based segmentation in a defense-in-depth architecture: IP/CIDR addressing, VLANs, routing, firewalls/ACLs, VPNs, DNS, Wi-Fi, IDS/IPS, and cloud networks; attack-path analysis and verifying actual isolation.

## 1. What Is Subnet Segmentation?

**Subnet segmentation** is the practice of dividing an IP address space into multiple **subnets** to organize devices, limit operational scope, and establish points where policies can be enforced between different asset groups. For instance, user machines, applications, databases, administrative devices, and guest Wi-Fi can be placed in separate subnets.

Each IPv4 subnet is typically described by a CIDR prefix such as **10.40.30.0/24**. Hosts in the same subnet can communicate directly within the same link domain if Layer 2 design allows; traffic bound for another subnet generally must be routed through a router or Layer 3 device. This creates opportunities to apply **ACLs, firewalls, zone-based controls, logging, and monitoring** at the boundary.

**Key takeaway:** *Dividing into multiple subnets does not automatically create a security boundary*. If a router allows all flows between subnets, a machine on the user network can still reach the management network or databases. Conversely, two hosts in the same subnet can still be isolated using Layer 2 controls or distributed host/workload policies. Protection comes from **path design and enforced policies**, not merely the number of subnets.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the relationship between **IP subnets, VLANs, broadcast domains, gateways, routing, and trust boundaries**.
2. Allocate non-overlapping IPv4/IPv6 CIDR blocks suited to scale and growth needs.
3. Propose a **source → destination → service → action** matrix to enforce inter-subnet controls.
4. Identify limitations of subnet-based segmentation in Wi-Fi, VPNs, data centers, cloud, and dynamic workloads.
5. Verify results by inspecting routing, active rules, logs, packet captures, and allow/deny tests.

## 2. Distinguishing Subnets, VLANs, Zones, and Microsegmentation

| Concept | Role | Guarantees Security Isolation on Its Own? |
|---|---|---|
| **IP subnet** | Address set sharing a routing prefix; supports IP assignment, routing, and network organization | **No.** Requires inter-subnet controls and intra-subnet controls where risk exists. |
| **VLAN (IEEE 802.1Q)** | Splits broadcast domains at Layer 2, tagging frames across trunks | **Not completely.** Routers/L3 switches can still route freely between VLANs. |
| **Security zone** | Group of assets sharing similar trust levels/control requirements | Depends on effective policy enforced at zone boundaries. |
| **VRF** | Provides separate routing tables on supported devices | Separates routing domains, but route leaking, shared services, and control plane design still need review. |
| **Firewall/ACL** | Enforces allow/deny by source, destination, protocol, state, or identity | Effective when traffic traverses the enforcement point and rules are accurate. |
| **Microsegmentation** | Applies granular policies at workload, endpoint, label, or service-identity level | Reduces dependence on IP location, but still requires coverage, configuration, and testing. |

In many enterprise networks, **one VLAN is assigned one IP subnet and one default gateway** placed on a router or Layer 3 switch. This is a common model, not a universal mandate: overlay architectures, virtual networking, or specialized designs may map them differently.

~~~mermaid
flowchart LR
    A[Users - VLAN 20 - 10.40.20.0/23] --> R[Router / L3 Switch]
    B[App - VLAN 30 - 10.40.30.0/24] --> R
    C[DB - VLAN 40 - 10.40.40.0/27] --> R
    R --> F[Firewall or inter-zone ACL]
    F --> X[Policy-permitted flows]
~~~

The diagram above illustrates only the components. **Actual enforcement points** may reside on an L3 switch SVI, a router, a central firewall, or workloads. If Users ↔ DB traffic is routed directly on the L3 switch **without traversing the intended firewall**, that firewall cannot control the flow; always inspect path diagrams, route tables, and policies on actual devices.

## 3. CIDR Foundations for IPv4 Subnet Design

An IPv4 address consists of **32 bits**. CIDR notation **/n** defines the number of network prefix bits; the number of host bits is **32 − n**. The corresponding subnet mask has n consecutive 1 bits. For example:

| CIDR | Subnet Mask | Total Addresses | Usable Traditional Hosts |
|---|---|---:|---:|
| /23 | 255.255.254.0 | 512 | 510 |
| /24 | 255.255.255.0 | 256 | 254 |
| /25 | 255.255.255.128 | 128 | 126 |
| /26 | 255.255.255.192 | 64 | 62 |
| /27 | 255.255.255.224 | 32 | 30 |
| /28 | 255.255.255.240 | 16 | 14 |
| /30 | 255.255.255.252 | 4 | 2 |

For standard IPv4 subnets, two addresses are reserved for the **network address** and **broadcast address**; thus traditional usable hosts equal **2^(32−n) − 2**. Exceptions exist: **/31** can be used for point-to-point links per RFC 3021, while **/32** represents a single host address or host route. Some cloud providers reserve additional IPs per subnet, so allocatable IP counts must follow **platform specifications**, not merely the table above.

### 3.1. Dividing a /24 Network into /26 Subnets

Suppose a team has the **10.40.100.0/24** range and wants to divide it into four smaller networks. Borrowing two bits from the host portion creates **four /26 subnets**, each with 64 addresses:

| Subnet | Network Address | Traditional Host Range | Broadcast |
|---|---|---|---|
| A | 10.40.100.0/26 | 10.40.100.1 – 10.40.100.62 | 10.40.100.63 |
| B | 10.40.100.64/26 | 10.40.100.65 – 10.40.100.126 | 10.40.100.127 |
| C | 10.40.100.128/26 | 10.40.100.129 – 10.40.100.190 | 10.40.100.191 |
| D | 10.40.100.192/26 | 10.40.100.193 – 10.40.100.254 | 10.40.100.255 |

Note that **10.40.100.64** is the network address of subnet B, not a regular host. Gateways are commonly the first or last host address in a subnet, though **there is no mandatory rule that gateways must be .1 or .254**.

### 3.2. Choosing Subnet Sizes

- **Accommodate projected hosts**, including addresses reserved for gateways, HA devices, VIPs, DHCP leases, platform-reserved IPs, and growth.
- **Use VLSM** (Variable Length Subnet Mask) when groups have different sizing needs; do not allocate a /24 to every group unnecessarily.
- **Avoid overlap** across domains that may connect via routing, VPNs, cloud peering, or partner networks unless a clear address-conflict resolution design exists.
- **Leave room for growth** to expand subnets or add zones, and manage ranges via IPAM rather than ad-hoc allocation.
- **Consider route summarization** by site, zone, or region, without aggregating prefixes in a way that opens overly broad firewall permissions.

Do not use **unowned public addresses** as private ranges. For internal IPv4, use RFC 1918 ranges: **10.0.0.0/8**, **172.16.0.0/12**, and **192.168.0.0/16**.

## 4. Subnet Segmentation Tied to Packet Flow

A user network at **10.40.20.0/23** wants to access server **10.40.30.10/24**. The user machine checks its routing table: the destination is outside its subnet, so it sends packets to its **default gateway**. The router selects the next hop; if an appropriate ACL/firewall resides there, rules inspect the flow. If permitted, packets are forwarded to the application subnet.

~~~mermaid
sequenceDiagram
    participant U as User Machine
    participant G as Gateway/L3
    participant F as Policy Enforcement
    participant A as App Server
    U->>G: TCP SYN to App:443
    G->>F: Forward through inter-zone policy
    alt Permitted
        F->>A: TCP SYN
        A-->>F: TCP SYN-ACK
        F-->>U: Response per state/route
    else Blocked
        F--xA: DROP or REJECT per policy
    end
~~~

The diagram shows the **logical flow**: the gateway and firewall may be the same device or separate devices. The return path must have valid routes; with **stateful firewalls**, also analyze connection state and potential **asymmetric forward/return paths**. With **stateless** devices, appropriate return rules are required.

### 4.1. Intra-Subnet Traffic Can Bypass Inter-Subnet Firewalls

If two machines share the same VLAN and IP subnet, the sender normally resolves the destination MAC via **ARP (IPv4)** or **Neighbor Discovery (IPv6)** and sends Layer 2 frames directly. In that case, a firewall located only at the default gateway may **never see** traffic between those two machines.

For example: servers A and B sit in the same application subnet; if A is compromised, it can open TCP connections to B without crossing the inter-VLAN firewall. To restrict **east–west traffic** within the same subnet, **private VLANs, port isolation, host firewalls, hypervisor/distributed firewalls, or microsegmentation** may be required.

### 4.2. How Segmentation Affects Broadcast Domains

Separate VLANs normally create separate broadcast domains; ARP requests in the Users VLAN do not naturally flood into the DB VLAN. However, **IP subnetting by itself does not guarantee** broadcast domain separation if multiple subnets share an improperly configured Layer 2 infrastructure.

Segmentation limits the scope of certain broadcast/Layer 2 incidents, but does not eliminate DoS, routing failures, multicast forwarding, or permitted lateral access.

## 5. Reference Design for an Enterprise System

Suppose an enterprise has a site and an application network connected over VPN to the cloud. We choose the management block **10.40.0.0/16** and allocate the following example subnets; addresses are for educational purposes only.

| Zone / Asset Group | IPv4 Subnet | Illustrative Gateway | Function |
|---|---|---|---|
| **Users** | 10.40.20.0/23 | 10.40.20.1 | Employee laptops/desktops; ~510 traditional IPv4 hosts |
| **Application** | 10.40.30.0/24 | 10.40.30.1 | APIs, backends, and application workloads |
| **Database** | 10.40.40.0/27 | 10.40.40.1 | Databases and protected data nodes |
| **Guest Wi-Fi** | 10.40.50.0/24 | 10.40.50.1 | Untrusted guest devices |
| **VPN-admin** | 10.40.60.0/24 | Per VPN architecture | Post-auth IP pool for administrators |
| **Security / SOC** | 10.40.70.0/24 | 10.40.70.1 | Sensors, log collectors, monitoring systems |
| **Shared services** | 10.40.80.0/24 | 10.40.80.1 | DNS, NTP, DHCP relay/backend, PKI if present |
| **Management** | 10.40.90.0/27 | 10.40.90.1 | Jump hosts, router/switch management, admin tools |

These ranges are **non-overlapping** and illustrate subnet planning; real deployments must consider host counts, sites/regions, VPN/partner ranges, and platform IP allocation policies. A VPN using **per-session assigned addresses** is not necessarily an Ethernet VLAN or subnet with a default gateway identical to LAN hosts.

### 5.1. Proposed Trust Boundaries

~~~mermaid
flowchart TB
    U[Users: 10.40.20.0/23] --> P[Inter-zone policy gateway]
    G[Guest Wi-Fi: 10.40.50.0/24] --> P
    V[VPN-admin: 10.40.60.0/24] --> P
    P --> A[Application: 10.40.30.0/24]
    P --> D[Database: 10.40.40.0/27]
    P --> M[Management: 10.40.90.0/27]
    P --> S[Shared services: 10.40.80.0/24]
    A --> L[Telemetry to SOC: 10.40.70.0/24]
    D --> L
    P --> L
~~~

**Architectural note:** the connecting lines represent *potential flows subject to policy evaluation*, **not that every path is permitted**. For example, Guests are not allowed to reach Database/Management merely because the diagram connects both to the policy gateway.

### 5.2. Inter-Subnet Access Matrix

| Source | Destination | Example Service | Decision | Rationale |
|---|---|---|---|---|
| Users | Application VIP | TCP 443 | **ALLOW** | Employees use applications over HTTPS |
| Application (10.40.30.10) | Database (10.40.40.10) | TCP 5432 | **ALLOW** | Backend queries PostgreSQL |
| Users | Database | TCP 5432 and admin ports | **DENY** | Only the application tier accesses DB |
| Guest Wi-Fi | Application, DB, Management | Any port | **DENY** | Guests are not in the trusted internal zone |
| Guest Wi-Fi | Internet and designated resolver | Strictly needed services | **Restricted ALLOW** | Web/DNS access with egress control |
| Eligible VPN-admin | Jump host (10.40.90.10) | TCP 22 or 3389 per OS | **Conditional ALLOW** | Administration via bastion, requires MFA/role |
| Users | Management | SSH/RDP/admin APIs | **DENY** | Prevent direct access from endpoints |
| Application, Database | Internal DNS (10.40.80.53) | UDP/TCP 53 | **ALLOW** | Organization-managed resolver |
| Workloads/Sensors | SOC collector | Defined telemetry ports | **Source-restricted ALLOW** | Monitoring and incident investigation |
| All zones | Remaining cross-zone targets | Other protocols | **Default DENY** | Least privilege between subnets |

This is a **logical matrix** and does not yet include every supporting flow for authentication, backup, time synchronization, health checks, software updates, DNS/PKI, DHCP relay, monitoring, and legitimate ICMP messages. During deployment, add minimal justified exceptions and test per service; do not treat the table as a complete firewall configuration file.

### 5.3. Policy Pseudocode

~~~text
# Illustrative pseudocode. Not directly runnable on appliances.
allow  Users        -> App_VIP        tcp/443
allow  App_Server   -> DB_Server      tcp/5432
allow  VPN_Admin    -> Jump_Host      tcp/22   when identity/device permitted
allow  App_and_DB   -> DNS_Resolver   udp,tcp/53
allow  Telemetry_Sources -> SOC       approved_log_ports
allow  required ICMP errors / PMTUD and IPv6 on-link control traffic
deny   Guest        -> Internal_Protected_Zones  any
deny   Users        -> Management     any
deny   Users        -> DB             any
deny   other cross-zone traffic
~~~

On **first-match** firewalls, the ordering of specific allows versus broad denies is crucial. On **allow-only, priority-ordered, or other policy platforms**, apply rules according to that platform's semantics. A subnet plan needs not only addresses, but also **who controls policy and where policy is enforced**.

## 6. Establishing Boundaries in LANs and Data Centers

### 6.1. VLANs and Inter-VLAN Routing

On access switches, each port or SSID is assigned to an appropriate VLAN. 802.1Q switch trunks carry frames for multiple VLANs between properly configured devices. Each VLAN typically has an **SVI (Switched Virtual Interface)** or router subinterface acting as its gateway.

**Risk:** if a Layer 3 switch holds SVIs and performs inter-VLAN routing, Users can reach Database without crossing the Internet perimeter firewall. Therefore, SVI ACLs, routing through a segmentation firewall, or an appropriate enforcement architecture is needed. Assigning different VLAN IDs alone does not prove lateral movement has been reduced.

### 6.2. Physical and Logical Boundaries

| Organization Method | Strengths | Limitations / Conditions |
|---|---|---|
| Dedicated hardware/cabling/switches | Clear operational boundary, minimal Layer 2 sharing | Costly; interconnections and management paths still need protection |
| VLANs + ACLs on L3 switch | Flexible, easy to scale, well-suited for LANs | Must verify exact SVIs, ACL ordering, IPv6, and bypass paths |
| Inter-zone firewall | Stateful policy, logging, sometimes L7 IDS/IPS | Effectiveness depends on path traversal; may introduce bottlenecks or asymmetry |
| VRF routing separation | Useful for tenants or management networks | Route leaks and shared services can create cross-paths |
| Host/distributed firewall | Granular intra-subnet and east–west control | Requires consistent policy management and active agents/enforcement |

The management network requires special protection: it can use a dedicated subnet, separate VRF, jump hosts, MFA, least privilege, and an **out-of-band** channel for recovery if the primary management path fails.

## 7. Subnet Segmentation in Wi-Fi and VPNs

### Wi-Fi

Separating **Corporate SSID**, **Guest SSID**, and **IoT SSID** into appropriate VLANs/subnets helps govern access scope. In enterprise Wi-Fi, **802.1X/RADIUS** can dynamically assign VLANs or policies by identity and device posture, depending on the controller/AP.

However, a separate SSID or VLAN still requires:

- **Client isolation** if guest devices do not need to communicate directly with one another.
- Explicit rules from Guest/IoT to internal networks, with default deny where appropriate.
- Control over DNS, DHCP, default gateway, and required Internet access.
- Rogue AP management, Wi-Fi authentication, and oversight of unexpected physical links.
- IPv6 verification: devices may auto-configure IPv6 via RA if a router advertises on the link.

### VPN

A VPN encrypts or protects the transport channel according to its type and configuration, but **does not grant safe access to every subnet**. A compromised VPN account can become a pivot point if routes and firewalls grant overly broad access.

Good designs include **separate pools/zones per group**, role-based authorization, device checks, MFA, split-tunnel policies, and allowed destination lists. Control **both client-to-internal routes and return paths**. For site-to-site VPNs/peering, check **CIDR overlap**, NAT if needed, route propagation, and MTU effects.

~~~text
VPN_Admin  -> Jump_Host      : allow per identity/policy
VPN_Admin  -> Database       : deny directly
VPN_User   -> App_HTTPS      : allow
VPN_User   -> Management     : deny
Guest_WiFi -> Internal_Zones : deny
~~~

## 8. IPv6 Segmentation: You Cannot Just Copy IPv4 Thinking

IPv6 has a different address space and neighbor discovery mechanism than IPv4. On a LAN, **/64 is typically the standard prefix for SLAAC** (Stateless Address Autoconfiguration) and suits many IPv6 functions. Cases using other prefix lengths must follow protocol requirements and link design.

An illustrative design using **2001:db8:40::/48** (a documentation IPv6 range, **not for real public networks**):

| Zone | Illustrative IPv6 Prefix |
|---|---|
| Users | 2001:db8:40:20::/64 |
| Application | 2001:db8:40:30::/64 |
| Database | 2001:db8:40:40::/64 |
| Guest | 2001:db8:40:50::/64 |
| Management | 2001:db8:40:90::/64 |

In real networks, use **validly allocated** IPv6 prefixes or **ULA (Unique Local Addresses)** per RFC 4193 where appropriate for internal goals. In dual-stack environments, create and test **equivalent policies for both IPv4 and IPv6**; enabling IPv6 without controlling its traffic can open paths outside intended segmentation.

**ICMPv6 is not just ping:** Neighbor Solicitation/Advertisement, Router Solicitation/Advertisement, and Packet Too Big are vital for IPv6 connectivity. Blocking all ICMPv6 can break NDP or Path MTU Discovery; filter by message type, interface role, and on-link scope. For Wi-Fi/LAN, consider **RA Guard** and appropriate Layer 2 protections to reduce rogue RA risk; they do not replace authentication or monitoring of on-link devices.

## 9. Subnets in Cloud Infrastructure

In the cloud, a subnet is typically an address-allocation unit attaching resources to a virtual network domain. However, effective security depends on **route tables, security groups/NSGs, network ACLs, cloud firewalls, network policies, IAM, and service access points**.

| Component | Role in Cloud | Security Question |
|---|---|---|
| VPC/VNet | Cloud-scoped virtual network space | Are there peering, transit gateways, hybrid VPNs, or external access points? |
| Subnet | Address block for resources within platform scope | Does the subnet have routes to the Internet, NAT, private links, or other networks? |
| Route table | Determines traffic next hops | Do flows traverse the designed firewall or bypass it via another route? |
| Security group / NSG | Platform-specific access policy attached to resources or interfaces | Are rules overly broad, applied to both IPv4/IPv6, and attached to the right workloads? |
| NACL / subnet ACL | Policy at subnet boundaries where supported | Stateful/stateless? Rule order, return traffic, and default action? |
| Cloud firewall / gateway | Centralized or distributed enforcement | Does it inspect all east–west traffic and peering/tunnel flows? |
| Host firewall / container policy | Controls directly on the workload | Can it block intra-subnet and pod/container flows when enforced? |

**AWS example:** security groups typically use **stateful allow rules**, whereas network ACLs are **stateless** and evaluate ordered allow/deny rules; a "private" subnet whose route table lacks a direct Internet route **does not automatically block traffic from peering, VPNs, or other resources in the VPC**. Specific behaviors must be verified per service and provider.

**In Kubernetes:** NetworkPolicy, when enforced by the CNI implementation, can segment pods by label/namespace and traffic direction. Dividing node or pod subnets **does not automatically create a deny policy between workloads**. Test actual policies alongside DNS, the control plane, ingress, and egress.

## 10. Threat Modeling for Subnet Segmentation

Segmentation reduces **lateral movement** potential and limits the blast radius when a host is compromised. However, no segmentation guarantees an attacker cannot cross boundaries: identity permissions, overly broad rules, application flaws, and administrative paths can create alternative avenues.

~~~mermaid
flowchart TD
    A[Attacker compromises laptop in Users] --> B{Can Users connect directly to DB?}
    B -- Yes --> C[Attempt DB or service account exploit]
    B -- Blocked --> D[Direct path is restricted]
    D --> E{Is there a permitted App/API path?}
    E -- Yes --> F[Must control app auth, authz, input, and DB permissions]
    E -- No --> G[Further reduces lateral movement surface]
    C --> H[Telemetry, detection, and response]
    F --> H
~~~

### Scenarios to Evaluate

| Scenario | Segmentation Bypass Mechanism | Risk Mitigation |
|---|---|---|
| Compromised user laptop | Overly broad ACL permitting Users → DB or Management | Inter-zone default deny, test denied paths, and least privilege |
| Compromised app server | App requires DB access, DB account is over-privileged | Restrict source IP/service, DB permissions, mTLS/auth, query monitoring |
| Guest Wi-Fi reaches internal net | SSID mapped to wrong VLAN, bad route/ACL, missing client isolation | Proper auth/VLAN assignment, deny to internal, test from real guest device |
| Partner VPN expands access | CIDR overlap, overly broad routes, or any-any rules | Scope routes/permissions, segment roles, review inter-org links |
| Uncontrolled cloud egress | Overly broad egress, route changes, public endpoints, or service roles | Egress filtering, policy-as-code, inventory, drift detection |
| Lateral movement within same subnet | Traffic travels directly at Layer 2, bypassing gateway firewall | Host firewalls, private VLANs, distributed policies, or smaller segments |
| IPv6 bypasses IPv4 rules | IPv4-only policy while hosts acquire valid IPv6 | Dual-stack design, IPv6 rules, RA/NDP controls, testing |
| Accidental DNS/ICMP breakage | Overzealous deny rules break shared services/PMTUD | Model minimal infrastructure flows, functional tests, error logs |

**Residual risk:** even when Users cannot reach the DB directly, they can send requests through the legitimate application. If the API has authorization or injection flaws, data can still be exposed. Subnet segmentation is **one defense layer** and must be paired with authentication, application authorization, encryption, privilege restrictions, and intrusion monitoring.

## 11. Controlled Deployment Process

Do not start by rapidly carving up IP blocks and hoping applications continue working. A practical workflow:

1. **Inventory assets and flows:** IP/MAC, device type, owner, environment, gateway, routes, applications, DNS/DHCP/NTP/PKI, and related links.
2. **Classify trust zones:** Users, Guests, IoT, Application, Database, Management, SOC, Partner, VPN; review data sensitivity and admin paths.
3. **Plan IPAM/CIDR:** ensure sufficient IPs, zero overlap across sites/cloud/VPN/partners, room for growth, and IPv6 readiness.
4. **Build VLAN/subnet/gateway topology:** define switches/trunks, VRFs, route tables, enforcement points, and backup paths.
5. **Create flow matrix:** source, destination, protocol/port, business rationale, trust level, return direction, and owner.
6. **Design rules:** restrict inter-zone rights, check stateful/stateless behavior, NAT, IPv4/IPv6, operational flows, and time-bound exceptions.
7. **Deploy in small batches:** use pilot/canary stages, pick low-risk windows, prepare management access and rollback.
8. **Test allow/deny and dependencies:** reachability, auth, DNS, logs, applications, failover, PMTU, and bidirectional flows.
9. **Monitor and tune:** flow logs, hit counters, anomalies, error rates, assets changing subnets, route changes, and policy drift.
10. **Document decisions and state:** updated diagrams, owners, verification dates, residual risks, and change-triggered review conditions.

### 11.1. Considerations When Migrating Subnets

Moving a machine from one subnet to another typically changes its **IP address, default gateway, DHCP reservation, DNS records, firewall objects, and service discovery mechanisms**. It can also impact third-party allowlists, active TCP sessions, advertised routes, and authentication policies. Test dependencies and prepare a rollback plan in case services fail.

For critical servers or network devices, prepare **out-of-band management or a reliable rollback method**; a mistaken VLAN or route change can sever control over the device being configured.

## 12. Verifying and Diagnosing Segmentation

Verification aims to prove **legitimate traffic passes**, **unauthorized traffic is blocked**, and the outcome comes from the **intended policy point**.

### 12.1. Example Test Matrix

| Test | Source | Destination | Expected Result | Verification Check |
|---|---|---|---|---|
| T-01 | Users | App TCP 443 | **ALLOW** | TLS/HTTP succeeds and logs record it |
| T-02 | Users | DB TCP 5432 | **DENY** | Direct connection fails; matching deny rule/hit/log |
| T-03 | App 10.40.30.10 | DB 10.40.40.10 TCP 5432 | **ALLOW** | DB connection and application operate |
| T-04 | Guest | Management TCP 22 | **DENY** | No SSH path; observed at enforcement point |
| T-05 | Eligible VPN-admin | Jump host 10.40.90.10 TCP 22 | **ALLOW** | Normal SSH connection and authentication |
| T-06 | Regular Users | Jump host TCP 22 | **DENY** | ACL blocks properly despite internal user IP |
| T-07 | App/DB | DNS 10.40.80.53 UDP/TCP 53 | **ALLOW** | Resolver returns valid responses |
| T-08 | Guest | Another Guest (with client isolation) | **DENY** | Intra-gateway-bypassing packets remain isolated |
| T-09 | Dual-stack workload | IPv6 connection to prohibited zone | **DENY** | Independent verification of IPv6 rules |
| T-10 | Application over VPN | Large packets / PMTU | **WORKS** | Essential ICMP MTU messages are not dropped |

**Only test from authorized locations and accounts.** A timeout alone is insufficient to conclude a firewall blocked traffic: it could stem from missing routes, an unresponsive host, DNS failure, a non-listening app, or a broken return path. Always check logs, counters, and packet captures.

### 12.2. Verification Commands from a Linux Host

~~~bash
# View addresses, subnets, default gateway, and routes
ip -br address
ip route
ip -6 route

# Check the route chosen to reach DB
ip route get 10.40.40.10

# View ARP/NDP neighbor cache
ip neigh

# Probe a specific TCP port from an authorized test zone
nc -vz -w 3 10.40.40.10 5432

# Query domain via the designated DNS resolver
dig @10.40.80.53 example.com

# Discover the path when needed
traceroute -n 10.40.40.10
~~~

If authorized and packet observation on an interface is needed (replace **eth0** with the actual interface):

~~~bash
sudo tcpdump -ni eth0 'host 10.40.40.10 and tcp port 5432'
~~~

Do not automatically treat **no ping reply** as a segmentation error; Echo may be blocked or rate-limited by policy while service TCP traffic works normally.

### 12.3. Verification via Windows PowerShell

~~~powershell
Get-NetIPConfiguration
Get-NetRoute
Get-NetNeighbor

# Test a TCP service authorized for testing
Test-NetConnection -ComputerName 10.40.40.10 -Port 5432

# Query DNS via designated resolver
Resolve-DnsName example.com -Server 10.40.80.53

# Basic path trace
tracert -d 10.40.40.10
~~~

### 12.4. Reading Logs to Find Root Causes

For each test, compare the **5-tuple** (source IP, destination IP, protocol, source/destination port), traffic direction, zone, rule ID, action, timestamp, NAT, session state, and network/host logs. For ICMP, analyze type/code instead of TCP/UDP ports.

When prohibited access succeeds, possible causes include:

- A broader allow rule matched before the deny rule on a first-match firewall.
- Traffic bypassed the intended firewall via **direct routing, overlay, or backup paths**.
- Both machines sit in the **same subnet** and communicate at Layer 2, bypassing the gateway.
- A stateful session already existed prior to the rule change.
- Cloud policy semantics differ (allow-only or non-ordered evaluation), or another layer permits it.
- IPv6 or an alternate address falls outside the controlled IP set.

When legitimate access is blocked, inspect routes, DHCP, gateway, DNS, NAT, stateful return paths, actual ports, service discovery, health checks, MTU, and supporting services. **Only widen rules after confirming the exact required connection path.**

## 13. Monitoring, IDS/IPS, and Evaluating Effectiveness

Segmentation is a preventive control, and it also creates clear vantage points to observe anomalous behavior at boundaries.

| Signal | Possible Meaning | Verification Method |
|---|---|---|
| Users repeatedly connecting to multiple DBs or admin ports | Scanning, misconfiguration, or unauthorized software | Correlate IP/user, maintenance schedules, firewall logs, and EDR |
| Guest sending packets to Management/Database | Misconfigured guest device or segmentation bypass attempt | Check Wi-Fi VLAN/SSID, ACLs, device source, and NAC events |
| App calling addresses outside the matrix | New service, hidden dependency, or anomalous behavior | Check owner, flow logs, rollouts, and source code if appropriate |
| VPN access to undesigned subnets | Overly broad rules/routing or misassigned permissions | Cross-check VPN groups, pools, routes, identity, and policy |
| Flow log spike right after a change | Rule blocking legitimate app or attack traffic | Check change tickets, error metrics, and packet captures |
| No logs seen at enforcement point | Traffic bypass or broken telemetry | Verify path, sensor coverage, log collection |

**IDS/IPS and NDR** can detect behaviors within permitted flows, but coverage depends on sensor placement and encrypted traffic visibility. Monitoring that sees only north–south traffic at the Internet edge can miss **east–west traffic** inside the data center or cloud.

Useful tracking metrics include: percentage of inter-zone flows with an owner and rationale, count of any-any rules or expired exceptions, number of out-of-matrix permitted paths, allow/deny test pass rate, flow-log coverage per subnet, and time to detect drift.

## 14. Common Design Mistakes

| Misconception / Mistake | Consequence | Remediation |
|---|---|---|
| "Splitting VLANs means we are secure." | Inter-VLAN routing stays wide open | Identify enforcement point; apply zone ACLs/firewalls and test |
| "Only cross-subnet hosts need protection." | Lateral movement between same-subnet hosts | Add host firewalls, port isolation, or microsegmentation |
| "A private cloud subnet is isolated automatically." | Peering/VPN/routes/SGs can still provide access paths | Inventory routes, endpoints, and effective rules |
| "NAT replaces a firewall." | Only translates addresses; does not enforce least privilege | Design policies independently of NAT |
| "One IPv4 firewall rule covers dual-stack." | IPv6 traffic can bypass | Verify IPv6, RA/NDP, and equivalent policies |
| "More subnets always mean more security." | Operational complexity, many exceptions, inconsistent enforcement | Segment by trust boundaries and evidence-based access needs |
| "Just deny all traffic between subnets." | DNS, auth, management, backups, PMTU, or monitoring may break | Inventory dependency flows and allow minimal tested exceptions |
| "Non-overlapping subnets per site is enough." | VPN/peering/partners using the same CIDR cause conflicts | Ecosystem-wide IPAM, plan sites and cloud before interconnecting |
| "Internet edge ACLs protect all east–west flows." | Internal flows traverse switches/cloud fabric directly | Verify actual routes and place controls at the right points |
| "Ping failed, so segmentation blocked it." | ICMP is filtered while service ports may remain open | Test actual ports and verify logs/captures |

## 15. Subnet Segmentation Deployment Checklist

- [ ] Asset inventory exists with owners, applications, management paths, and data sensitivity.
- [ ] Zones are grouped by trust level and business need, not merely org chart structure.
- [ ] CIDRs do not overlap across potentially interconnected networks; capacity and growth are planned.
- [ ] IPAM records subnets, VLANs/SSIDs, gateways, VRFs, sites/cloud regions, and owners.
- [ ] An **actual path** diagram exists, covering inter-VLAN routing, VPN, cloud peering, NAT, and backup paths.
- [ ] **Policy enforcement points** sit directly on the paths traffic actually traverses.
- [ ] An allow/deny matrix documents source, destination, port, protocol, and rationale.
- [ ] **Intra-subnet** traffic is controlled appropriately if hosts in the same subnet do not trust one another.
- [ ] Both IPv4 and IPv6 are accounted for; necessary ICMP/ICMPv6 for PMTU/NDP is preserved by role.
- [ ] DNS, DHCP, NTP, PKI, logging, backups, health checks, and shared services are verified.
- [ ] VPN, Guest/IoT Wi-Fi, and management access are restricted; MFA/NAC used where appropriate.
- [ ] Positive and negative tests executed, comparing enforcement logs and captures where needed.
- [ ] Rollback plans, change management, configuration drift detection, and time-bound exception reviews are in place.
- [ ] Residual risks and triggers for re-evaluation (new subnets/workloads) are documented.

## 16. Self-Check Questions

**1. Why can two different subnets still communicate completely freely?**  
Because a router or Layer 3 switch can route between them without restrictive rules. Different CIDRs do not constitute a deny rule on their own.

**2. Does placing two servers in the same subnet let an inter-VLAN firewall block access between them?**  
Not necessarily. They can communicate directly at Layer 2. Controls at the port, host, hypervisor, or microsegmentation level are required if isolation is needed.

**3. If 10.40.100.0/24 is split into four equal subnets, what is the new prefix?**  
**/26**, each with 64 addresses and traditionally 62 usable hosts. The network addresses are .0, .64, .128, and .192.

**4. Why is creating a dedicated Database subnet in the cloud insufficient to call it "isolated"?**  
Because routes, security groups/NSGs, ACLs, peering, VPNs, and endpoints may still permit unintended access paths. Effective policy must be audited and tested.

**5. A VPN user can reach the application subnet but not management. Should the default route be changed to expand access?**  
No. First confirm whether this is the intended policy behavior; if so, keep the deny. If a legitimate management need exists, evaluate role/MFA/device, routes, and an approved minimal policy.

**6. Why must segmentation testing cover both permitted and prohibited connection scenarios?**  
Testing only allows fails to prove isolation; testing only denies fails to prove the system still operates. Both are needed along with logs, routes, application checks, and session state.

**7. Why shouldn't all ICMPv6 be blocked at a subnet boundary?**  
ICMPv6 handles error reporting such as Packet Too Big and link-local NDP functions. Indiscriminate blocking can break IPv6 or PMTUD; policies must filter by message type and placement.

## 17. References

- [RFC 1918 — Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918): private IPv4 address ranges.
- [RFC 4632 — Classless Inter-domain Routing (CIDR)](https://www.rfc-editor.org/rfc/rfc4632): CIDR concepts and prefix aggregation.
- [RFC 3021 — Using 31-Bit Prefixes on IPv4 Point-to-Point Links](https://www.rfc-editor.org/rfc/rfc3021): /31 case for point-to-point links.
- [RFC 4193 — Unique Local IPv6 Unicast Addresses](https://www.rfc-editor.org/rfc/rfc4193): ULA addressing in IPv6.
- [RFC 4861 — Neighbor Discovery for IPv6](https://www.rfc-editor.org/rfc/rfc4861): router and neighbor discovery.
- [RFC 8201 — Path MTU Discovery for IPv6](https://www.rfc-editor.org/rfc/rfc8201): role of PMTUD and Packet Too Big messages.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall policies and network access control.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): verification and least-privilege principles beyond IP location.

**Remember:** Subnet segmentation provides address structure and candidate locations for access boundaries; **actual segmentation is proven by paths, enforced rules, allow/deny testing, and continuous monitoring**. Designs must both preserve essential business connectivity and restrict lateral movement paths when a host or identity is compromised.
