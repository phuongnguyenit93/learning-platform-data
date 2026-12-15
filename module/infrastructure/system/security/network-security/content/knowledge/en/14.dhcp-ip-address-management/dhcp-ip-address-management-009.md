# Zone-Based Address Allocation in DHCP and IP Address Management

An enterprise operates employee networks, guest Wi-Fi, IoT devices, internal servers, and a management network. If every device were handed an address arbitrarily from a single flat range, administrators could not easily tell which boundary an asset belongs to, firewall rules would become error-prone, and one misconfigured DHCP setting could give clients the wrong gateway or DNS. Conversely, when each zone has a governed addressing plan and allocation policy, networks scale, operate, and support incident investigations far more cleanly.

**Zone-based address allocation** is the design and operation of assigning IP addresses, subnets, gateways, DNS, and lease lifecycles across predefined domains—such as **security zones, VLANs, subnets, VRFs, tenants, or sites**. This topic belongs to the **DHCP and IP management** chapter in the **SECURITY_NETWORK_SECURITY** module. It connects address management to segmentation, firewalls, network access control (NAC), VPNs, IDS/IPS, DNS, wireless networking, cloud, and threat modeling to achieve a secure, verifiable network architecture.

**Core principle:** an IP address is routing and resource-governance metadata; **receiving an IP from a pool is not proof that a user or device has been authenticated or authorized to access data**. Zones must be protected through network, identity, and authorization controls at the appropriate layers.

## 1. What Is a Zone in Address Allocation?

The term *zone* varies in scope depending on architectural design:

| Concept | Meaning | Relationship to Address Allocation |
|---|---|---|
| **Security zone** | Group of assets sharing similar trust levels and traffic policies | Governs who may talk to whom; does not necessarily equal a single subnet |
| **VLAN** | Ethernet broadcast domain with a VLAN ID | Usually maps to one or more IPv4 subnets; DHCP broadcasts remain in L2 unless relayed |
| **IP subnet/prefix** | Set of addresses sharing a network prefix | Foundation for DHCP scopes/pools and gateway selection |
| **VRF/routing domain** | Isolated routing table separating IP forwarding paths | Identical IPs can coexist across VRFs if overlaps are designed deliberately |
| **Tenant** | Customer/organizational unit with separate data and permission boundaries | Maps tenants to network zones and identities; one tenant may span multiple subnets |
| **Site/region** | Office, data center, or cloud region | Location-based prefix planning aids routing and route summarization |
| **DHCP scope** | Configuration set for a network: pool, options, lease policy | Tied to subnet/relay association; does not create a firewall zone on its own |
| **IPAM** | System governing addresses, prefixes, subnets, states, and owners | Authoritative registry for conflict detection, allocation, and auditing |

A simple design may map **one VLAN ↔ one subnet ↔ one security zone**, yet that is a design choice rather than a forced technical rule. A security zone can span multiple VLANs/sites; a virtualized subnet can hold workload groups requiring additional microsegmentation.

### 1.1. Design Objectives

1. **Zero address collisions** within the same routing domain and no allocation of reserved addresses.
2. **Accurate configuration per domain**: subnet mask/prefix, default gateway, DNS, lease lifetime, and required options.
3. **Contained blast radius**: misconfiguration or overload in the guest zone does not unnecessarily impact management/server zones.
4. **Clean policy alignment**: firewalls, ACLs, VPN/VRFs, and DNS can reference accurate prefixes and asset groups.
5. **Traceability**: identify who/what used which address, in which zone, and during which timeframe with supporting evidence.
6. **Scalability**: sufficient address headroom for new devices, Wi-Fi, tenants, branches, or workloads.

## 2. Reference Architecture: Multiple Zones, One Controlled DHCP Service

Suppose an enterprise runs core routing/firewalls, access switches, and centralized DHCP. This illustrative design uses organization-managed private address ranges.

~~~mermaid
flowchart TB
    subgraph L2["Access / connectivity domains"]
        E["Employee VLAN 110"]
        G["Guest Wi-Fi VLAN 120"]
        I["IoT VLAN 130"]
        S["Server VLAN 140"]
        M["Management VLAN 150"]
    end
    subgraph BOUNDARY["Trust boundary: core / firewall / L3 gateway"]
        GW["L3 interfaces, VRF, DHCP relay, and firewall policies"]
    end
    subgraph CONTROL["Control plane and allocation systems"]
        D["DHCPv4/DHCPv6 services"]
        IPAM["IPAM: prefixes, zones, reservations, owners"]
        DNS["Internal DNS / DDNS when permitted"]
        LOG["Lease, relay, and audit logs"]
    end
    E --> GW
    G --> GW
    I --> GW
    S --> GW
    M --> GW
    GW -->|"DHCP relay / controlled paths"| D
    IPAM -->|"Approved allocations / change workflow"| D
    D -.->|"Lease records"| LOG
    D -.->|"Authorized DNS changes"| DNS
~~~

This is a **logical architecture**, not a requirement that every zone use dynamic DHCP. For instance, servers and management may favor static addresses or reservations, while employees and guests rely mostly on dynamic pools. Across multiple VRFs, relays, DHCP servers, and management paths need independent routing or scope-identification support; a central server cannot bypass routing isolation automatically.

### 2.1. Trust Boundaries to Mark

- **Endpoint ↔ access network:** a device emitting a DHCP broadcast is not necessarily authenticated yet; 802.1X NAC, switch, and Wi-Fi policies can determine VLANs or entitlements before/after IP assignment.
- **VLAN/subnet ↔ gateway/firewall:** the gateway handles routing and L3/L4 enforcement; keeping guests out of servers requires explicit firewall rules, **not merely different subnets**.
- **Gateway/relay ↔ DHCP service:** only authorized relays may forward requests to the service; relay metadata must be trusted only from verified sources.
- **DHCP ↔ IPAM/DNS:** processes updating leases, reservations, or DNS records need least privilege, preventing clients from shifting zones merely by claiming a name.
- **Operator/automation ↔ control plane:** creating scopes, changing gateway/DNS options, or modifying management pools are sensitive privileges requiring auditing and change control.

## 3. Verifiable Prefix Planning by Zone

### 3.1. Sample IPv4 Allocation Table

Suppose an organization is allocated private block **10.48.0.0/16** internally. Zones are partitioned as follows:

| Zone | Sample VLAN | Subnet | Typical IPv4 Hosts | Sample Gateway | Allocation Method |
|---|---:|---|---:|---|---|
| Employee | 110 | `10.48.10.0/24` | 254 | `10.48.10.1` | DHCP pool + select reservations |
| Guest | 120 | `10.48.20.0/23` | 510 | `10.48.20.1` | Dynamic DHCP, shorter lease |
| IoT | 130 | `10.48.30.0/24` | 254 | `10.48.30.1` | Reservations or controlled pool |
| Servers | 140 | `10.48.40.0/26` | 62 | `10.48.40.1` | Static/IPAM or reservations |
| Management | 150 | `10.48.50.0/26` | 62 | `10.48.50.1` | Static or tightly controlled reservations |
| DMZ | 160 | `10.48.60.0/27` | 30 | `10.48.60.1` | Static/reservations by service |

This is an **illustrative plan**, not a recommended template for a specific organization. Prefixes in this table do not overlap. Always check the rest of `10.48.0.0/16`, interconnected sites/VRFs, VPNs, cloud peerings, and partners before selecting live ranges.

In standard IPv4 networks:

\[
\text{Total addresses in IPv4 /p} = 2^{32-p}.
\]

A **/24** has 256 addresses; network and broadcast addresses are not used for hosts on standard IPv4 Ethernet subnets, leaving **254 potential host addresses** before subtracting gateways, reservations, and exclusions. A **/23** has 512 addresses, typically 510 hosts; `10.48.20.0/23` spans through `10.48.21.255`, with network address `10.48.20.0` and broadcast `10.48.21.255`.

A common pitfall: **`10.48.20.255` and `10.48.21.0` are both valid host addresses inside this /23 subnet**. Never assume every address ending in `.0` or `.255` is a network or broadcast address without checking prefix length.

### 3.2. Subnet Size Differs from DHCP Pool Size

For Employee /24:

~~~text
Subnet:            10.48.10.0/24
Network address:   10.48.10.0
Gateway:           10.48.10.1
Reserved infra:    10.48.10.2 - 10.48.10.49
DHCP pool:         10.48.10.100 - 10.48.10.230
Other excluded:    10.48.10.50 - 10.48.10.99,
                   10.48.10.231 - 10.48.10.254
Broadcast:         10.48.10.255
~~~

The example pool from `.100` to `.230` contains:

\[
230 - 100 + 1 = 131\ \text{addresses}.
\]

Not all 254 host addresses of a /24 are distributed by DHCP. Portions are held for gateways, network gear, stable systems, growth reserves, and other allocation mechanisms. Avoid creating **unowned gaps**: record all excluded/reserved blocks in IPAM even before devices occupy them.

### 3.3. Prefix Selection Criteria

- **Concurrent endpoint count**, growth forecasts, and planned AP/device expansion.
- **DHCP lease duration** and device churn across employee, guest, and IoT zones.
- **Routing:** site/zone route summarization, broadcast limits, and VRF architecture.
- **Segmentation:** devices with different trust levels must not be lumped together merely because IPs are spare.
- **Hybrid connectivity:** check collisions with cloud, VPN clients, partners, containers, or employee home networks.
- **Cloud platforms:** providers reserve extra addresses in each subnet; **do not use standard IPv4 host math as cloud allocatable IP counts** when provider rules differ.

Avoid sizing subnets excessively large simply to reduce scope administration, as doing so enlarges blast radius, broadcast domains, and policy complexity.

## 4. Choosing Assignment Methods by Zone

| Method | How It Works | Suitable Zones | Controls Required |
|---|---|---|---|
| **DHCP dynamic lease** | Picks from pool and grants time-limited lease | Employee, guest, dynamic device groups | Pool capacity, conflicts, renewals, options |
| **DHCP reservation** | Server prioritizes pre-mapped address by client identifier | Printers, IoT, devices needing stable IPs | Identifiers can change/spoof; inventory and access controls |
| **Static manual** | IP configured directly on device/workload | Network appliances, servers, select management gear | Register in IPAM; avoid pool collisions |
| **Orchestrator/cloud-managed** | Cloud/VPC, hypervisor, or container platform manages IPs | VMs, pods, managed services | Sync IPAM state and control-plane permissions |
| **SLAAC/DHCPv6** | IPv6 addresses from RA/SLAAC and/or DHCPv6 per architecture | IPv6 endpoints, dual-stack networks | RA Guard, prefixes, DUIDs, privacy addresses, L3/L4 policy |

**DHCP reservations are not strong authentication.** In DHCPv4, reservations usually match client-presented identifiers or MACs, which can be modified or spoofed under certain conditions. Never grant administrative privilege just because an IP matches a reservation; enforce NAC, device identity, mTLS, firewalls, and configuration governance.

### 4.1. Different Goals and Lease Durations

| Zone | Characteristics | Reasonable Policy Direction |
|---|---|---|
| Employee | Managed machines moving between wired and Wi-Fi | Moderate lease; track network/NAC shifts |
| Guest | Rapid arrival/departure, volatile connection volume | Shorter leases and spacious pools; monitor renewal load |
| IoT | Stationary devices, diverse firmware | Reservations or tightly controlled scopes; alert on device-type anomalies |
| Server | Addresses need easy lookup for backups, ACLs, services | Static/reservations + IPAM change control |
| Management | High privilege and blast radius | Low churn, forbid ad-hoc allocation, strict segmentation |

There is no single ideal lease lifetime for all systems. Short leases reclaim addresses faster when devices leave, but increase DHCP traffic and reliance on server/relay availability. Long leases curb renewal load yet hold IPs for departed devices. Tune durations against real load and device dwell cycles.

## 5. How Does DHCPv4 Determine a Client's Scope?

### 5.1. DORA Within and Across Networks

For an IPv4 client without an address, the basic lifecycle normally starts with:

~~~mermaid
sequenceDiagram
    participant C as DHCP client
    participant R as L2 / L3 gateway / relay
    participant D as DHCPv4 server
    C->>R: DHCPDISCOVER (broadcast in access VLAN)
    R->>D: Forward if needed, attach relay info
    D-->>R: DHCPOFFER (address and options)
    R-->>C: Forward offer to client
    C->>R: DHCPREQUEST (request selected offer)
    R->>D: Forward request
    D-->>R: DHCPACK (confirm lease)
    R-->>C: Forward lease and options
~~~

**DORA** stands for Discover → Offer → Request → Acknowledge. The relay appears to illustrate centralized DHCP; if the server shares the broadcast domain, relay steps are bypassed. DORA does not encompass all DHCP messages such as NAK, DECLINE, RELEASE, INFORM, or renew/rebind sequences.

Clients typically require:

- IPv4 address and subnet mask.
- Default router/gateway (DHCP Option 3 when used).
- Recursive DNS servers (Option 6) and search domain where appropriate.
- Lease time (Option 51) and associated server/renewal timers.
- Supplemental options only when needed and supported, e.g., PXE/VoIP.

Incorrect **gateway or DNS options** can leave a client holding a valid IP yet unable to reach services, resolve internal names, or route properly.

### 5.2. Role of DHCP Relay and `giaddr`

Client broadcast DHCPDISCOVER packets normally **do not cross routers**. When the DHCP server resides in another zone, an L3 device or relay service forwards packets across routed links.

In DHCPv4, the **`giaddr` (gateway IP address)** field is set by relays per protocol rules; servers typically use it—or link/relay metadata depending on system capabilities—to select the matching subnet/scope. Example:

~~~text
Client:    in Employee VLAN 110, no IP yet
Relay:     Employee SVI 10.48.10.1
giaddr:    10.48.10.1 (standard relay flow)
Server:    maps subnet 10.48.10.0/24 -> Employee pool
Offered:   10.48.10.118/24, router 10.48.10.1
~~~

If a relay sends an incorrect `giaddr` or the DHCP server lacks a matching scope, clients receive no offer or unintended policies depending on product. With **VRFs**, verify paths between relay and server, source addresses, routing instances, relay selection, and how the server disambiguates overlapping networks.

### 5.3. DHCP Option 82 and Access Port Context

**Relay Agent Information Option (Option 82)** can add *circuit ID* and *remote ID* metadata supporting location- or port-based policies. In some designs, access switches/relays insert VLAN, port, or circuit details, and the DHCP server applies pool-selection rules.

However:

1. Option 82 is **relay/network-element metadata**, not a user identity certificate.
2. Distinguish **trusted ports** from metadata arriving on untrusted client/uplink ports vulnerable to spoofing.
3. Insertion, replacement, stripping, forwarding, and evaluation of Option 82 vary across vendors and configs.
4. Never let an unverified circuit ID grant access to a sensitive security zone.
5. If an access switch changes config or trunk/VLAN wiring, Option 82 ↔ zone mappings can drift even while IPAM looks unchanged.

**Example fault:** a guest switch sends metadata mapped erroneously to a server scope. That is a **control-plane/relay policy error**; increasing pool size will not fix it.

## 6. Where Should Authoritative Zone Assignment Come From?

In enterprise networks, zone mapping should be layered:

~~~mermaid
flowchart TD
    A["Device connects to port/Wi-Fi"] --> B["Switch / AP / NAC checks policy"]
    B --> C["Authoritative VLAN, VRF, or access role"]
    C --> D["L3 gateway / DHCP relay"]
    D --> E["DHCP server: selects scope via link + relay policy"]
    E --> F["Issues IP, gateway, DNS, and lease"]
    F --> G["Firewall/ACL enforces connectivity rights"]
    B -.->|"Verified identity/role if available"| G
~~~

Exact sequence depends on the NAC system. Under **802.1X/EAP-TLS**, devices authenticate via certificates and switches/APs receive policies from AAA/RADIUS, assigning VLANs/dynamic ACLs per entitlements. In guest/captive-portal modes, clients may receive an IP before completing application authentication. Thus **"authenticate before DHCP" is not an absolute universal sequence**.

Items that must never be treated as proof of entitlement:

- A client claiming hostname `server-admin` in DHCP.
- A presented MAC/Client Identifier matching a reservation.
- An IP resembling the management prefix configured statically by the client.
- DHCP Option 82 arriving from an untrusted port.
- DNS returning an internal hostname or a DHCP server issuing a valid IP.

Enforce authorization via **NAC, segmentation, firewalls, identity, and application authorization**, using IPAM/lease state as supporting investigative context.

### 6.1. DHCP Snooping Protects the Allocation Path

On switches supporting **DHCP snooping**, mark ports trusted to receive DHCP server/relay replies and block server-origin allocations arriving on unauthorized user ports. DHCP snooping can build a binding table tying MAC, IP, VLAN, and port to support **Dynamic ARP Inspection (DAI)** or **IP Source Guard** where supported.

Distinguish carefully:

- **Trusted ports must be chosen accurately**: marking a user port trusted lets rogue servers distribute offers.
- **The binding table is runtime state**: it can vanish across switch reboots or miss static-IP hosts lacking static bindings.
- DHCP snooping **does not authenticate users or filter general IP traffic**; 802.1X, VLANs, ACLs, and firewalls remain mandatory.
- With distributed DHCP relays, test Option 82 and packet handling across trunks/uplinks end-to-end per vendor docs.

## 7. IPAM: Governance Registry for Prefixes and Address State

**IP Address Management (IPAM)** must consistently answer: which prefix belongs to which zone, which system holds it, who owns it, which IPs are active or reserved, and which system issues leases.

### 7.1. Recommended IPAM Data Model

| Attribute | Example | Why Needed |
|---|---|---|
| Prefix/subnet | `10.48.10.0/24` | Detect duplicates/overlaps |
| Site, VRF, zone, VLAN | `HCM-DC`, `corp-vrf`, Employee, `110` | Track routing and access boundaries |
| Gateway, DNS, DHCP relay | `10.48.10.1`, internal resolver, relay ID | Spot option/path misconfigurations |
| Pool and exclusions | `.100-.230`, reserved ranges | Prevent overwriting fixed IPs |
| Lease/reservation status | active, reserved, available, deprecated | Separate expected from observed state |
| Asset ID, owner | `laptop-001`, IT team | Support investigations and changes |
| Change ticket and timestamp | `NET-CHG-042`, timestamp | Audit who modified prefixes/scopes |
| Source of truth | DHCP service, cloud VPC, orchestrator, IPAM | Prevent tools from overwriting each other |
| Security policy references | Zone rule set, NAC group | Align connectivity paths with allocation intent |

No single IPAM acts as the **sole source of truth for every operational detail**. Live leases live on DHCP servers; cloud/VM and container networks have dedicated control planes. Designate **which system holds write authority per field**, sync mechanisms, and mismatch handling.

### 7.2. Zone Allocation Specification Example (Not an Executable DHCP File)

~~~yaml
# Pseudo-policy for design/review; not part of any DHCP product schema.
zone: employee
site: hcm-campus
vrf: corp
vlan: 110
ipv4:
  prefix: 10.48.10.0/24
  gateway: 10.48.10.1
  allocationMode: dynamic-with-approved-reservations
  poolStart: 10.48.10.100
  poolEnd: 10.48.10.230
  leasePolicy: calibrated-from-usage
dns:
  resolvers: ["10.48.0.53", "10.48.0.54"]
  searchDomain: corp.example.test
relay:
  expectedLink: employee-vlan110
security:
  nacRole: managed-employee
  firewallZone: employee
  allowDirectToManagement: false
management:
  owner: network-platform-team
  changeApprovalRequired: true
~~~

`10.48.0.53` and `10.48.0.54` are **hypothetical resolvers**: they work only if deployed, routed, and permitted by firewalls. `allowDirectToManagement: false` expresses **policy intent** and does not configure a firewall itself. Never paste this pseudo-policy into Kea, Windows DHCP, dnsmasq, or switches expecting an engine to parse it.

### 7.3. Change Management Workflow

~~~mermaid
flowchart LR
    NEED["Request for new zone, subnet, or device"] --> REVIEW["Check inventory, routing, VRF, conflicts"]
    REVIEW --> APPROVE["Owner + security review/approval"]
    APPROVE --> IPAM["Reserve prefix/pool and version it"]
    IPAM --> APPLY["Update DHCP, relay, DNS, firewall/NAC"]
    APPLY --> TEST["Positive/negative tests and audit"]
    TEST --> SYNC["Reconcile leases, IPAM, and cloud inventory"]
~~~

When changing VLANs or moving a client across zones, inspect **old addresses/leases, DNS caches, firewall sessions, routes, and NAC state**. A host may keep an old IP briefly after switching networks; never treat a stale lease as current proof of zone membership.

## 8. IPv6: Do Not Copy DHCPv4 Designs Verbatim

In IPv6 networks, devices can acquire addresses via **SLAAC (Stateless Address Autoconfiguration)** using Router Advertisements (RAs), via **stateful DHCPv6**, or via combined modes depending on network and client. DHCPv6 can also supply additional options, yet **IPv6 default routers are typically learned from RAs**, not DHCPv6 like DHCPv4 Option 3.

### 8.1. Planning IPv6 Prefixes by Zone

Suppose a lab has documentation block `2001:db8:48::/48`, organized hierarchically:

~~~text
Employee:   2001:db8:48:110::/64
Guest:      2001:db8:48:120::/64
IoT:        2001:db8:48:130::/64
Servers:    2001:db8:48:140::/64
Management: 2001:db8:48:150::/64
~~~

`2001:db8::/32` is **strictly for documentation**, never routed on the Internet. Real deployments use ISP/RIR-assigned or organizationally allocated prefixes, or ULAs (`fc00::/7`) per appropriate procedures for internal networks. **/64** is standard for SLAAC-capable LANs; never treat enormous host capacity as an excuse to skip endpoint governance.

### 8.2. Router Advertisements and DHCPv6

| Component | Role | Common Mistake |
|---|---|---|
| **RA / ICMPv6** | Supplies default router and prefix/flag metadata | Rogue RA injects wrong gateway/prefix, or blocking ICMPv6 breaks connectivity |
| **SLAAC** | Devices self-generate addresses per prefix and algorithm | Clients use privacy/temporary addresses; IPs rotate over time |
| **Stateful DHCPv6** | Issues addresses/options per client support and policy | Client support varies; does not replace RA's default-router role |
| **Stateless DHCPv6** | Supplies extra options when addresses come from another method | Not all clients query DHCPv6 for DNS |
| **DHCPv6 relay** | Forwards requests between link/zone and DHCPv6 server | Requires matching link/context, routing, and policy |
| **Prefix Delegation (PD)** | Assigns prefixes to routers/CPEs to subdivide downstream | Requires tracking prefix hierarchy, revocation, and renumbering |

The **M (Managed)** and **O (Other configuration)** flags in RAs signal DHCPv6 preferences, yet actual behavior depends on OS/device support. Never assume all devices (especially mobile/IoT) handle stateful DHCPv6 identically. Test each major client class.

### 8.3. IPv6 Security by Zone

- **RA Guard** on supporting switches helps drop unauthorized RAs on endpoint ports; verify device limits and do not assume it blocks all forms of ND spoofing.
- **DHCPv6 Guard**, ND inspection, and access-layer IPv6 protections vary by hardware vendor.
- **IPv6 ACLs/firewalls** require dedicated policies; blocking IPv4 guest → management does not automatically block IPv6 traffic.
- Never block all **ICMPv6** simply to shrink attack surface: Neighbor Discovery, Path MTU Discovery, and core network functions depend on permitted ICMPv6 types.
- Retain **prefixes, stable/temporary addresses, device identity, and zone** as needed for investigations; never treat a single IPv6 address as an immutable user ID.

## 9. Aligning Addressing with Segmentation and Firewall Policies

Example connectivity matrix enforced **independently** of DHCP scopes:

| Source → Destination | Purpose | Logical Policy |
|---|---|---|
| Employee → internal DNS | Internal name resolution | ALLOW to managed resolvers, exact ports/protocols |
| Employee → application API | Business application usage | ALLOW by port/service and identity where available |
| Employee → management zone | Administrative access | DENY by default; exceptions via authorized bastion/ZTNA |
| Guest → Internet | Web and approved services | Controlled egress ALLOW; DNS/web filtering per policy |
| Guest → server/management | No business need | DENY on both IPv4 and IPv6 where applicable |
| IoT → collector | Send designated telemetry | ALLOW to exact required IPs/identities/ports |
| IoT → Employee | Unnecessary | DENY by default |
| Management → network devices | Controlled administration | Narrow ALLOW by account, source host, and audit |

**IPAM documents ownership and allocation intent; firewalls enforce connectivity; NAC/IdP authenticate and authorize subjects; applications enforce data permissions.** An attacker can statically set IP `10.48.50.23` (inside the example management `10.48.50.0/26`); a firewall checking only source IP cannot verify the sender genuinely belongs to the management zone. Enforce port/VLAN/VRF controls, anti-spoofing, and identity layers.

### 9.1. Zones, VRFs, and Overlapping Addresses

Two VRF-separated tenants sometimes reuse `10.0.0.0/24`. This is **routing-domain-isolated overlap**, not a single shared scope:

- IPAM must key records uniquely on **VRF/tenant + prefix + IP**, rather than `IP` alone.
- DHCP relays/servers must select the right routing context; lacking disambiguation risks issuing from the wrong pool.
- When interconnecting VRFs, resolve overlaps via **NAT, proxies, intermediate services, or renumbering** per requirements; never merge overlapping route tables directly.
- Audits and logs must record **VRF, interface, tenant, and timestamp**; otherwise one IP can refer to multiple distinct endpoints.

Avoid overlap as a default convenience since it complicates operations, DNS, SIEM, and partner links. Analyze the entire IP plan and route summarization before connecting clouds, VPNs, or sites.

## 10. DHCP, DNS, and Device Name Registration

DHCP can deliver recursive DNS servers, search domains, and—in some architectures—trigger **Dynamic DNS (DDNS)** updates for A/AAAA or PTR records. While useful for tracking devices by hostname, watch these sensitive points:

1. Client-supplied hostnames are **not inherently trustworthy** and must never grant administrative privileges.
2. Permit only authorized DHCP servers/automation to update specific zones using strong mechanisms (e.g., TSIG where supported).
3. Never let guest devices create records in sensitive internal namespaces.
4. Distinguish forward/reverse DNS, stale PTRs, and expired leases.
5. Maintain private/split-horizon zones so employee records do not leak onto public DNS.
6. Across multiple VRFs/tenants, a bare hostname or IP cannot uniquely identify an asset without scope context.

With DHCPv6 and SLAAC, IPAM may not observe every RA-derived address; incorporate supplemental telemetry from network sensors, NAC, Neighbor Discovery, and endpoint management in compliance with privacy policies.

## 11. Securing Address Allocation Services and Threat Modeling

### 11.1. Common Abuse Paths

| ID | Weakness | Scenario | Consequence | Defensive Controls |
|---|---|---|---|---|
| T01 | **Rogue DHCP server** | Unauthorized device emits DHCPOFFER on access VLAN | Clients get bogus gateway/DNS, outage, or traffic diversion | DHCP snooping, trusted ports, access protection |
| T02 | **DHCP starvation** | Flood of requests/identifiers drains pool | Legitimate clients cannot obtain IPs | Port security, access rate limits, pool monitoring, NAC |
| T03 | **MAC/client-ID spoofing** | Client spoofs identifier of a reservation | Claims reserved IP, causes lease contention | Never treat reservations as auth; 802.1X and anti-spoofing |
| T04 | **Misplaced trust in Option 82** | Metadata from untrusted path selects scope | Assigns wrong zone/policy | Trusted relay boundaries, verify insertion/stripping |
| T05 | **Relay misconfiguration** | Wrong `giaddr`/VRF mapping; relay fails to reach server | Missing offers or wrong subnet | Inspect SVIs, routing, scope associations, end-to-end |
| T06 | **Tampered gateway/DNS options** | DHCP options manipulated or misdeployed | Redirection, broken DNS, downtime | Admin access controls, peer review, option-diff audits |
| T07 | **Overlapping pool / static IP** | Unexcluded fixed IPs or uncoordinated HA servers | IP conflicts, outages | IPAM reconciliation, coordinated failover, conflict alerts |
| T08 | **Unauthorized zone change** | Port/VLAN/NAC role or scope altered improperly | Device lands in privileged zone | IAM/RBAC, change approval, logging |
| T09 | **Rogue IPv6 RA** | Fake IPv6 gateway/prefix on client VLAN | Unexpected IPv6 traffic path | RA Guard where supported, IPv6 ACLs, endpoint monitoring |
| T10 | **Control-plane outage** | DHCP service/relay or DNS fails | New and expiring clients impacted | HA, backups, capacity, failover drills |
| T11 | **IPAM drift** | Address registry diverges from live DHCP/cloud | Duplicates/exhaustion and wrong incident attribution | Reconciliation and source-of-truth ownership |
| T12 | **Static-IP bypass** | Endpoint manually sets IP from sensitive zone | False assumption device is authorized | 802.1X, port bindings, firewalls, and identity |
| T13 | **Contextless logs** | Logs capture IP without timestamp/VRF/lease | Cannot attribute device during investigations | Log lease windows, sources, zones, and sync clocks |
| T14 | **Guest scope bleeds into another zone** | Wrong pool/mask or overlapping prefix | Routing, broadcast, and segmentation failures | Validate prefix math, peer review, negative tests |

### 11.2. Hypothetical Incident Sequence: Rogue Gateway via DHCP

~~~mermaid
sequenceDiagram
    participant C as Guest client
    participant S as Access switch
    participant R as Rogue DHCP endpoint
    participant D as Authorized DHCP
    C->>S: DHCPDISCOVER
    S->>D: Forward along authorized service path
    R-->>S: Unauthorized DHCPOFFER
    Note over S: DHCP snooping / trusted-port enforcement if configured
    S--xC: Drop offer from untrusted port
    D-->>C: Valid lease and options over authorized path
~~~

This diagram shows **desired defensive behavior**, not a claim that every switch blocks rogue DHCP automatically. If a switch lacks or disables DHCP snooping, rogue offers reach clients. Lab testing must be authorized and never introduce rogue servers onto live corporate networks.

### 11.3. Data Requiring Protection

Lease logs can correlate **IP, MAC, Client Identifier, hostname, switch port, user/device identity, location, tenant, and timestamp**. While vital for investigations, this constitutes potentially sensitive personal or topology metadata. Restrict access, enforce retention, synchronize clocks, redact where appropriate, and audit lookups.

## 12. Calculating Capacity, Churn, and Pool Monitoring

### 12.1. Pool Utilization

With an Employee DHCP pool of **131** addresses and 105 leases counted as occupied by the server:

\[
\text{Pool utilization} = \frac{105}{131}\times100\% \approx 80.15\%.
\]

This percentage **differs** from total /24 subnet utilization. When monitoring, verify whether "occupied" counts *active bindings*, reserved, declined, quarantined, or excluded addresses, as vendors define metrics differently.

Never set one static 80% threshold for every zone. High-churn guest pools serving many APs need generous headroom; server scopes containing fixed reservations carry different operational meaning.

### 12.2. Forecasting Address Requirements

One initial planning formula:

\[
N_{\mathrm{planned}} = \left\lceil N_{\mathrm{peak}} \times (1+g) \right\rceil + N_{\mathrm{reserve}},
\]

where:

- `N_peak`: **measured** peak concurrent leases within an hour/day, accounting for multiple devices per person.
- `g`: projected growth factor over the planning horizon, e.g., 0.25 for 25%.
- `N_reserve`: operational buffer for spikes, maintenance, and churn.

Example: peak 180, 25% growth, 30 reserve addresses:

\[
N_{\mathrm{planned}} = \lceil 180\times1.25\rceil + 30 = 255.
\]

A standard /24 subnet has at most 254 IPv4 host addresses **before subtracting gateways and reservations**, making it insufficient for 255 usable DHCP addresses. Consider a larger subnet, multiple subnets, or multiple VLANs/zones per policy—never lazily expand a scope to overlap another zone.

### 12.3. Dashboards and Alerts

| Metric | Meaning | Causes to Distinguish |
|---|---|---|
| Pool utilization / available | How many allocatable addresses remain? | User growth, overly long leases, stale bindings, starvation |
| DHCP success/NAK/timeout | Request success vs. error rate | Scope, relay, ACL, DNS, HA, conflicts |
| Discover/Offer/Request/Ack rate | Allocation and renewal patterns | Peak hours, network drops, client retries, anomalies |
| Lease churn and age | IP recycling speed and lease lifetime | Guest density, randomized MACs, device swaps |
| Relay health | Path and error rate per VLAN/VRF | Gateway failover, broken routing, missing ACLs |
| Duplicates/conflicts/declines | Clients reporting unusable addresses | Static overlaps, DHCP HA, rogue networks |
| IPAM reconciliation drift | Desired vs. live allocation mismatch | Sync lag, manual provisioning, cloud orchestration |
| Rogue server / IPv6 RA events | Unauthorized provisioning sources | Rogue gear plugged in, wrong trusted ports, topology shifts |

Correlate **timestamps, relay IDs, subnets, VRFs, lease identifiers, and client context** minimally, without logging passwords, tokens, or unrelated private data.

## 13. High Availability, Failover, and Recovery

DHCP is foundational infrastructure. During DHCP outages, hosts with unexpired leases keep working temporarily while new or renewing hosts face failures. Exact behavior depends on lease stage and client implementation.

**Never run two independent DHCP servers issuing from the same pool without coordination.** Without state sync, both can hand the same address to two clients and disrupt the network.

Platform-dependent options include:

- DHCP failover/HA supporting **lease-state replication** and partner-down policies.
- Deliberate non-overlapping split pools with matching relay architecture (not a full substitute for failover protocols).
- Multiple relay/helper targets ensuring DHCP servers preserve accurate scope/VRF context.
- Backups of zone configs, lease databases, and IPAM metadata per recovery policy.
- Monitoring acquisition latency and errors during site/VRF shifts or gateway failovers.

### 13.1. What to Test Before Relying on HA

1. New clients receive leases in the right zone when one server stops.
2. Active clients renew/rebind smoothly during backend role switches.
3. Reservations, exclusions, DHCP options, and DNS updates stay identical across both nodes.
4. Lease databases avoid duplicate allocation, clocks stay synced, and conflicts are handled.
5. Guest networks do not receive employee scopes when relay targets shift.
6. IPv6 RA/DHCPv6/PD, if deployed, undergo dedicated HA validation.
7. Logs and IPAM accurately capture node, timestamp, and failover cause.

Never test by powering off production DHCP outside an approved change window. Use a lab or coordinated drill with rollback.

## 14. Practical Verification and Troubleshooting

### 14.1. Read-Only Commands on Endpoints

On Windows:

~~~powershell
# View client IP, gateway, and DNS configuration state.
ipconfig /all
Get-NetIPConfiguration
Get-DnsClientServerAddress
~~~

On Linux (if the corresponding utilities are installed):

~~~bash
# View current interface addresses and routes.
ip -br address
ip -4 route show
ip -6 route show

# View systemd-resolved DNS settings if the host uses this service.
resolvectl status
~~~

These commands **do not alter leases**. If the host lacks `resolvectl` or uses another DNS manager, use the OS-appropriate inspection method. Never run `release/renew` or alter DNS/gateways on critical hosts without a test plan.

### 14.2. Reading an Authorized DHCPv4 PCAP

Example using a **lab PCAP with clear origin and authorization**:

~~~bash
# Analyze an existing capture file; no live sniffing and no DHCP injection.
tcpdump -nn -vv -r /path/to/approved-dhcp-lab.pcap 'udp port 67 or udp port 68'
~~~

Paths are placeholders; an actual file in an authorized environment is required. DHCP PCAPs can contain MACs, hostnames, and sensitive network options; store and share strictly under approval. In DHCPv4 flows, inspect **DHCP Message Type**, server identifier, offered/assigned IP, subnet mask, gateway, DNS, `giaddr`, and Option 82 (if present).

Never assume the DHCP server failed from one missing packet: captures can miss half of the offer/ack path, especially across relays, NAT, or asymmetric routes.

### 14.3. Zone-Based Test Matrix

| ID | Source / Device | Test | Expected Outcome |
|---|---|---|---|
| P01 | Employee laptop in VLAN 110 | Obtain DHCPv4 lease | IP in `10.48.10.0/24`, right gateway/DNS |
| P02 | Guest in VLAN 120 | Obtain lease | IP in `10.48.20.0/23`, guest policy applied |
| P03 | Authorized IoT in VLAN 130 | Obtain assigned reservation/pool | IoT IP, reaches only permitted collectors |
| N01 | Guest | Connect to management API | Blocked by firewall/access control despite valid guest IP |
| N02 | Guest or unknown client | Manually set management IP | Denied management access; anti-spoofing triggers where supported |
| N03 | Untrusted user port | Emit rogue DHCP offer in lab | Blocked by access control/snooping per design |
| N04 | Mis-mapped relay VRF | Request scope not matching true link | Server refuses wrong pool; appropriate error logged |
| P04 | Client moves from Employee to Guest | Receive new zone config | Clean release/renew or transition; loses prior entitlements |
| P05 | One HA DHCP server stops in lab | New client requests lease | Surviving server serves right scope without duplicate IP |
| P06 | IPv6-capable client | Receive RA/SLAAC/DHCPv6 per design | Prefix/gateway/DNS/IPv6 ACLs match zone |
| N05 | Guest IPv6 | Access management IPv6 address | Denied per firewall/RA policy |
| P07 | Employee client | Resolve internal service name | Uses authorized internal resolver; no private DNS leak via guest |
| P08 | Post scope change | Reconcile IPAM and lease logs | Zero prefix/pool conflicts; owners and audit accurate |

**Receiving the right IP is insufficient to declare a zone secure.** Every privilege-related case must also verify routing, firewalls/ACLs, NAC, and application behavior.

### 14.4. Troubleshooting Table

| Symptom | Causes to Check | Evidence |
|---|---|---|
| Client receives no IPv4 lease | Missing DHCP service, relay, route, ACL, exhausted pool | DORA capture, relay logs, DHCP server health |
| Client receives IP in wrong zone | Wrong VLAN/NAC role, wrong `giaddr`/Option 82, overlapping scope | Port/VLAN, relay mapping, scope selection |
| Right IP, no Internet access | Wrong gateway option, default route/NAT/firewall | DHCP options, routes, firewall logs |
| Right IP, DNS broken | Wrong DNS option/ACL/forwarder, split DNS | Assigned DNS servers, query path, DNS logs |
| Frequent IP conflicts | Static overlap, broken HA state, rogue DHCP | Lease DB, IPAM, DHCPOFFERs, conflict logs |
| Pool exhausted with few users | Long leases, MAC randomization, stale bindings, starvation | Active lease count/churn, discover rate |
| Only guests fail | Missing relay for VLAN 120, guest VRF lacks path to server | VRF routes, ACLs, helper, scope |
| IPv4 fine yet IPv6 bypasses | Unconfigured RA/AAAA/IPv6 ACLs | RA capture, IPv6 routes, firewall counters |
| Cloud VM IP differs from IPAM | Cloud control plane owns allocation, sync lag | Cloud inventory, IPAM reconciliation |
| Clients lose connectivity post-failover | Unsynced relay targets, lease state, or DNS policy | HA events, lease DB, resolver logs |

## 15. Practice Scenario: Expanding Guest Network Without Breaking Segmentation

**Context:** an enterprise has Employee `10.48.10.0/24` with a 131-IP DHCP pool and Guest `10.48.20.0/23`. During a conference, heavy Wi-Fi guest traffic drives the Guest pool to 95%, while some employee laptops occasionally receive Guest DNS servers. An administrator proposes "expanding the Employee scope into `10.48.20.0/23` to borrow spare addresses" and slashing all lease times to 60 seconds.

Evaluate:

1. Why can two scopes **not** simply share each other's address space?
2. How must VLAN assignment, relay/`giaddr`, Option 82, and IPAM be checked when employees get the wrong DNS?
3. Beyond increasing pool size, what factors affect how many IPs can serve Guests?
4. What happens to DHCP servers, relays, and clients if lease time is cut too short?
5. Which policies must still be verified after expansion?

**Reference hints:**

- Employee and Guest have **separate security boundaries**; overlapping pools or changing prefixes without matching VLANs/routing/firewalls creates conflicts and risks loss of control. Expand Guest via a valid prefix plan or add guest subnets/VLANs rather than borrowing Employee space.
- Inspect access port/SSID mappings, AAA/NAC roles, L3 SVIs/relays, `giaddr`, and server policies, then verify DNS options inside DHCPACKs per zone.
- Evaluate peak concurrent leases, guest departure rates, randomized MACs, lingering leases after departure, excluded/reserved IPs, DHCP declines, and server load capacity.
- A 60-second lease triggers heavy renew/rebind and DHCP load, worsening relay/HA outages; measure real churn and select balanced lifetimes.
- Positive: both groups receive correct subnet/gateway/DNS. Negative: Guests cannot reach Employee/servers/management, spoofed MAC/IP clients cannot bypass ACLs, IPv6 creates no bypass path; verify IPAM/leases/HA and audits too.

## 16. Zone-Based Address Allocation Checklist

- [ ] Zones explicitly defined by trust level, VLAN, subnet, VRF, site, and tenant where applicable.
- [ ] Every prefix and pool has an owner, purpose, capacity, exclusions, reservations, and IPAM status.
- [ ] Zero overlaps outside intentional VRF models; checked VPN, cloud, partner, and container spaces.
- [ ] Accurately calculated usable IPv4 hosts per prefix and actual DHCP-allocatable IP counts.
- [ ] Chosen dynamic/reservation/static mechanisms matched to device lifecycle and criticality.
- [ ] DHCP servers select scopes accurately by link/`giaddr`/relay/VRF; Option 82 trusted only at valid boundaries.
- [ ] DHCP snooping, trusted ports, NAC/802.1X, and anti-spoofing evaluated at the access layer.
- [ ] IP allocation never grants implicit access: firewalls, segmentation, identity, and authorization remain enforced.
- [ ] DHCP options (gateway, DNS, domain, lease) reviewed per zone.
- [ ] IPv6 designed cleanly with RA/SLAAC/DHCPv6, /64 prefixes where appropriate, RA Guard, and IPv6 ACLs.
- [ ] DHCP → DNS/DDNS updates follow least privilege and never leak private names/zones.
- [ ] Clear source-of-truth boundaries across IPAM, DHCP lease DB, and cloud/orchestrators with regular reconciliation.
- [ ] Monitored capacity by peak/churn/growth, pool alerts, and HA/relay health.
- [ ] DHCP HA avoids duplicate leases, backed by backups, failover tests, and rollback.
- [ ] Lease logs capture timestamps, zone, relay, VRF, and client context while protecting privacy.
- [ ] Positive/negative test matrix covers Employee, Guest, IoT, Server, Management, and IPv6.
- [ ] Scope/VLAN changes verify old leases, routing, DNS, firewall state, and user impact.
- [ ] Never run disruptive rogue DHCP, exhaustion, or failover tests on production outside approved change windows.

**Takeaway:** **Zone-based address allocation is far more than carving one IP block into multiple pools.** Proper design links **prefixes/subnets, relays, access identity, IPAM, and DNS** to **security zones, routing domains, firewalls, and real access controls**. Consistent, observable, and dual-stack-tested allocation lets an organization scale its network without accidentally expanding access privileges.
