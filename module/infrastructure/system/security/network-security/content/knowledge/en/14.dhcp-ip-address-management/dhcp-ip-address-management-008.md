# Network Inventory: Asset, IP Address, and Connectivity Relationship Management

A **network inventory** is a structured dataset of the assets, interfaces, addresses, services, network zones, connectivity paths, and accountable owners within a system. It is not merely a "list of pingable IPs," but an evidence-backed capability to answer: **which device is where, which address did it use at what time, who owns it, which zones can it reach, and which services is it authorized to expose?**

In the **DHCP and IP management** chapter of the **SECURITY_NETWORK_SECURITY** module, network inventory underpins the lifecycle of IPv4/IPv6 allocation, DHCP, DNS, and IPAM; it also forms the foundation for segmentation, firewalls, VPNs, IDS/IPS, NAC/802.1X, Wi-Fi protection, cloud security, and threat modeling. Without knowing who truly owns assets and addresses, security teams struggle to craft accurate rules or trace events over time.

This lesson builds a cohesive methodology from data modeling through collection, reconciliation, verification, change control, and security investigations. Examples use private or documentation ranges; inspection commands are strictly for systems owned or administered with authorization.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **network inventory**, **asset inventory**, **IP Address Management (IPAM)**, **DHCP**, **DNS**, and **CMDB**.
2. Propose data fields sufficient to manage devices, interfaces, VLANs/subnets, IPs, leases, hostnames, owners, and lifecycle states.
3. Explain why **IP ↔ device ↔ user** relationships shift over time—especially with DHCP, VPNs, Wi-Fi, NAT, and cloud.
4. Build workflows combining data from DHCP, DNS, switches/routers, NAC, EDR, firewalls, VPNs, IPAM, and cloud APIs.
5. Differentiate addresses that are **declared**, **allocated**, **observed**, and **verified**, avoiding conclusions from any single source.
6. Design reconciliation checks to surface ownerless assets, duplicate IPs, DNS drift, stale leases, ungrounded rules, and non-compliant devices.
7. Apply inventory to anomaly detection, threat modeling, east–west segmentation, firewall governance, and incident response.
8. Execute non-intrusive local network inspection commands and establish a data-maintenance checklist.

## 2. What Network Inventory Is—and Is Not

A network inventory spans physical devices, virtual machines, containers, cloud workloads, firewalls, switches, access points, load balancers, DNS resolvers, subnets, VLANs, VPN endpoints, and critical network services.

However, **the inventory unit does not have to be an IP address**. One host may have multiple NICs/IPs; one virtual IP fronts many backends; an ephemeral workload changes IPs upon recreation; one NAT address represents hundreds of clients. Effective inventories therefore separate **entities**, **attributes**, and **time-bounded relationships**.

### 2.1. Commonly Confused Systems

| Concept | Core Question | Typical Data Managed | Limitation If Used Alone |
|---|---|---|---|
| **Network inventory** | Which assets, interfaces, and links exist on the network? | Devices, NICs, IPs, VLANs, zones, locations, states, owners | May lack business-service configs or authoritative ownership |
| **Asset inventory** | Which assets does the organization own/manage? | Serials, models, OS, owners, lifecycle, sensitivity | Often lacks live IPs and actual network paths |
| **IPAM** | Which prefixes/subnets/IPs are allocated, reserved, or in use? | Prefixes, addresses, reservations, subnet owners, VRFs, states | An IPAM entry does not prove a host is present |
| **DHCP** | Which client was leased which IP, and during what window? | Leases, pools, client IDs, MAC/DUID, lifetimes | Leases can persist after a host leaves the network |
| **DNS** | Which name resolves to which records? | A/AAAA, CNAME, PTR, TXT, TTL, zones | DNS records can go stale; aliases are not asset identities |
| **CMDB** | Which Configuration Items relate to business services? | CIs, service owners, environments, dependencies, changes | May miss ad-hoc endpoints appearing on the wire |
| **NAC/802.1X** | Which devices or accounts are permitted onto the network? | Identity, posture, VLAN/role, authentication sessions | Auth success does not reveal which services were accessed |
| **Discovery/telemetry** | What did the infrastructure observe? | L2 neighbors, flows, interfaces, ARP/ND, hostnames, processes | A single observed signal does not always confirm identity |

**Inventory derives its power from cross-source linkage.** DHCP shows who was leased an IP; switches show which port saw the host; NAC shows the auth session; EDR provides host ID; firewalls see flows; CMDB/IPAM clarify business role and authorization.

### 2.2. Four States to Distinguish

- **Planned/allocated:** an address or prefix designated/reserved for a group, not necessarily attached to a live device yet.
- **Assigned/leased:** the allocation system records that a client holds the right to use an address for a window.
- **Observed:** telemetry observed an address, MAC, or flow at a specific timestamp.
- **Verified/approved:** corroborated against owners, configs, or trusted sources confirming the asset and authorized purpose.

An IP allocated in IPAM with an active DHCP lease and appearing in flow logs still does not automatically identify a **user** without corresponding VPN/NAC/endpoint data from that exact timeframe.

## 3. Data Model: Assets, Interfaces, Addresses, Networks, and Services

A durable model relies on **stable IDs** for entities and relational tables rather than a flat "IP → hostname" file.

~~~mermaid
flowchart LR
    ASSET[Asset / workload ID] --> IF[Interface / NIC]
    IF --> IP[IP assignment or lease]
    IP --> NET[Prefix / subnet / VRF]
    IF --> L2[Switch port / Wi-Fi AP / VLAN]
    ASSET --> OWN[Owner / service / business role]
    ASSET --> SVC[Service / listener]
    ASSET --> SEC[Security zone / policy]
    IP --> DNS[DNS record A/AAAA/PTR]
    ASSET --> EV[Observation / evidence]
    EV --> TIME[Observed_at / validity interval]
~~~

### 3.1. Entity Classes

| Entity | Recommended Fields | Example Meaning |
|---|---|---|
| **Asset/Workload** | `asset_id`, type, name, owner, environment, criticality, lifecycle | Production API virtual machine |
| **Interface** | `interface_id`, `asset_id`, MAC if applicable, network attachment, state | Virtual NIC on VM or LAN port |
| **IP assignment** | address, IP version, scope/VRF, interface, source, validity window | IPv4 leased from Staff DHCP pool |
| **Prefix/Subnet** | CIDR, VLAN, VRF/VPC, gateway, DHCP scope, zone, owner | 10.40.20.0/24 assigned to Staff |
| **L2 connection** | switch/AP, port, SSID, VLAN, observation timestamp | Host attached via AP on Guest VLAN |
| **DNS record** | zone, name, record type, value, TTL, owner | `app.corp.example` → private IP |
| **Service/Endpoint** | `service_id`, protocol/port, exposure, identity, backend | TCP/443 API behind load balancer |
| **Identity/Session** | user/workload ID, NAC/VPN session, start/end | User authenticated on WLAN |
| **Evidence/Source** | source, event ID, `observed_at`, `ingested_at`, confidence | DHCP ACK and switch port log |

**A MAC address is not an immutable global ID**: NIC swaps, cloned VMs, Wi-Fi MAC randomization, or virtualization can alter it. IPs are not immutable either. Every asset needs a managed system ID, with transient identifiers stored as time-bounded relationships.

### 3.2. Illustrative Record Model

This is **YAML representing inventory data**, not a mandatory import schema for a specific IPAM or CMDB product:

~~~yaml
asset:
  asset_id: "asset-app-vm-042"
  type: "virtual-machine"
  display_name: "order-api-02"
  environment: "production"
  owner_team: "orders-platform"
  business_service: "order-api"
  criticality: "high"
  lifecycle_state: "active"
  managed: true

network:
  routing_domain: "corp-prod-vrf"
  segment: "app-vlan-20"
  security_zone: "application"
  interface:
    interface_id: "nic-primary"
    mac_address: "02:00:00:00:20:2A"
    attachment: "vm-network-app"
  addresses:
    - ip: "10.40.20.42"
      version: 4
      assignment: "dhcp-reservation"
      source: "dhcp-scope-app"
      valid_from: "2026-11-28T00:00:00Z"
      valid_until: null

dns:
  names:
    - "order-api-02.corp.example"

evidence:
  - type: "dhcp-lease"
    observed_at: "2026-11-28T02:30:00Z"
    source_system: "dhcp-app-primary"
  - type: "cloud-instance-metadata"
    observed_at: "2026-11-28T02:31:00Z"
    source_system: "cloud-inventory"

review:
  last_verified_at: "2026-11-28T03:00:00Z"
  verification_status: "corroborated"
  next_review_due: "2026-12-28"
~~~

`10.40.x.x` is a private example and `corp.example` is an illustrative name. A MAC starting with `02:` is an example locally administered unicast address. Never use illustrative identifiers to query assets out of scope.

Avoid ambiguous fields like a bare `last_seen` without provenance. Prefer `last_seen_by_dhcp`, `last_seen_by_nac`, `last_seen_by_edr`, or a structured evidence list recording source, timestamp, and confidence.

## 4. IP-to-Device Relationships Always Have a Time Dimension

A firewall log stating "10.40.20.45 opened TCP to 10.40.30.15 at 10:05" does not identify the sender by itself. You must determine **which entity owned that IP at 10:05**, rather than consulting the IP's current owner.

### 4.1. DHCP Address Reassignment Example

~~~text
08:00  Host A receives lease for 10.40.20.45
10:10  Host A leaves network; lease is released or expires
11:00  Host B is leased 10.40.20.45
13:00  SOC investigates a firewall log recorded at 09:30
~~~

Checking only the **current** dashboard at 13:00 shows 10.40.20.45 belonging to **Host B**, misattributing the 09:30 event. Correlate timestamped lease history and supporting sources rather than assuming the host using the IP at 13:00 used it at 09:30.

Release, renewal, expiry, DHCP failover, and lease durations vary by configuration. A host leaving the network does not always release its lease immediately; conversely, an active lease does not prove the host is currently online.

### 4.2. Many-to-Many Relationships and NAT

- One **asset** may hold multiple IPs across multiple NICs or on one NIC.
- One **public IP** on a NAT gateway may represent many internal hosts.
- One load-balancer **VIP** fronts many backends.
- One **hostname** may resolve to multiple A/AAAA records; many hostnames can point to one IP.
- One **container/pod** holds a transient IP replaced during deployments.
- One **VPN client** gets different IPs across sessions as pool addresses recycle.

For attribution, **IP + timestamp + port + NAT mapping + routing domain + identity** beats an isolated IP address.

### 4.3. Record Validity Semantics

Distinguish clearly:

| Timestamp | Meaning |
|---|---|
| **`valid_from` / `valid_until`** | Time interval during which a relationship/assignment is considered active |
| **`observed_at`** | When the device or sensor actually recorded the event |
| **`ingested_at`** | When the inventory system received the data |
| **`updated_at`** | When the inventory database row was modified, not necessarily when the fact took effect |
| **`verified_at`** | When confirmed via workflow or corroborating sources |
| **`expires_at`** | When evidence/lease/policy is expected to become stale |

This is a **temporal inventory** design. When events arrive late, never overwrite `observed_at` with `ingested_at` silently, as doing so distorts investigation timelines.

## 5. How Does DHCPv4 Contribute to Network Inventory?

**DHCPv4** supplies client network parameters such as IP, subnet mask, default gateway, DNS servers, and lease time. Initial exchanges commonly follow **Discover, Offer, Request, Acknowledge (DORA)**, though real traffic involves renewals, rebinds, releases, and hosts reusing remembered addresses.

~~~mermaid
sequenceDiagram
    participant C as DHCP client
    participant R as DHCP relay (if present)
    participant S as DHCP server
    C->>R: Discover
    R->>S: Forward Discover
    S-->>R: Offer (proposed address)
    R-->>C: Offer
    C->>R: Request
    R->>S: Request
    S-->>R: ACK + config/lease
    R-->>C: ACK
    Note over S: Lease state and allocation log
~~~

Within the same broadcast domain, clients talk directly to the DHCP server without a relay. Relays appear here to show cross-subnet servers.

### 5.1. Useful DHCP Fields

| Attribute | Value for Inventory |
|---|---|
| Lease IP | IP assigned via DHCP |
| Client hardware address | Usable for MAC correlation where valid |
| Client identifier (DHCPv4 Option 61) | Client-supplied identifier; does not always match MAC |
| Scope/pool | Links IP to subnet or allocation range |
| Lease start/end | Allocation window per server logs |
| DHCP relay/`giaddr` | Indicates source subnet when relayed |
| Option 82 / relay agent information | Can carry circuit/remote ID metadata where supported |
| Hostname option | Client-claimed name; not inherently trustworthy |
| Server ID | DHCP server handling the transaction |
| Reservation | Intended static IP-to-client mapping rule |

**Client-supplied hostname/MAC/client ID can be spoofed or altered**, so never treat client-provided fields as strong identity authentication. Cross-check NAC, switch ports, EDR, hypervisors, or management systems.

### 5.2. A DHCP Lease Table Is Not an "Online Hosts" Table

An active lease persists even when a device powers off, sleeps, or leaves. Conversely, hosts using **static IPs** never appear in DHCP server leases.

Separate:
- **Address allocated/leased:** server granted time-bounded right to use the address.
- **Seen on network:** switch/AP/ARP/ND/flows observed traffic.
- **Authenticated:** device/user holds an active NAC/VPN session.
- **Actively managed:** EDR/MDM/CMDB confirms the asset is under governance.

Where DHCP servers run **failover**, multiple sites, or multiple scopes, collect full history retaining source IDs; never merge identical IPs from different routing domains into one object.

### 5.3. Rogue DHCP and Abnormal Churn

An unapproved DHCP server can inject unwanted gateways/DNS, causing outages or DNS redirection. Inventory detects **unrecognized DHCP server IDs, option changes, wrong pools, multiple issuers**, or endpoints appearing in unexpected VLANs.

Defenses include **DHCP snooping**, switch port controls, 802.1X/NAC, and network-layer detection policies. Capabilities depend on hardware; simply storing leases in IPAM does not block rogue DHCP.

## 6. How Does IPv6 Change Network Inventory?

In IPv6, an interface can simultaneously hold a **link-local address**, global addresses, stable addresses, and temporary/privacy addresses. Not every IPv6 address comes from DHCPv6.

### 6.1. SLAAC, RA, and DHCPv6

- **Router Advertisement (RA):** router advertises prefixes and parameters for IPv6 configuration; may enable **SLAAC**.
- **SLAAC:** hosts self-generate addresses from announced prefixes without needing a DHCPv6 address lease.
- **DHCPv6:** can assign addresses/state or supplemental parameters depending on environment.
- **Link-local:** link-scoped, typically **`fe80::/10`**, not routed like global addresses.
- **Temporary/privacy address:** rotates over time to limit tracking a device via a fixed IPv6 address.

**An inventory reading only DHCPv6 will miss many active IPv6 addresses** generated via SLAAC, including temporary addresses. Gather data from endpoints, ND/neighbor caches, switches/routers, and infrastructure management sources.

### 6.2. DUID, IAID, and IPv6 Identifiers

In DHCPv6, **DUID** identifies clients/servers and **IAID** distinguishes identity associations per client. They do not map 1:1 to MAC addresses and must be interpreted within allocation context.

For SLAAC/privacy addresses, you cannot reliably deduce asset identity from the IPv6 interface identifier alone. Modern OS address-generation schemes vary by platform and config.

### 6.3. Lab IPv6 Prefix Example

~~~text
Routing domain: corp-v6-lab
Illustrative prefix: 2001:db8:40:20::/64
Interface may hold:
  fe80::...             (link-local)
  2001:db8:40:20::42    (managed address)
  2001:db8:40:20::...   (temporary/privacy address)
~~~

**2001:db8::/32** is reserved for IPv6 documentation, not live Internet routing. Inventory records need **IP version, prefix, zone/routing domain, evidence source, and validity interval**. IPv4 policies do not protect IPv6 automatically; segment and log IPv6 flows explicitly.

### 6.4. Neighbor Discovery and RA Security

IPv6 uses **Neighbor Discovery (ND)** via ICMPv6 to discover neighbors and routers. Enterprise switch features such as **RA Guard** help block unauthorized RAs where supported. Hosts and switches must monitor anomalous prefixes/routers without blindly dropping essential ICMPv6 traffic, which breaks connectivity.

**Seeing an IPv6 address in an ND cache does not prove it is an approved asset.** Correlate with endpoint identity and ownership over time.

## 7. DNS, Hostnames, and IPAM Must Be Reconciled

IPAM describes **how addresses are governed**; DNS describes **how names are published**; DHCP describes **when addresses were leased**. These three sources are closely related, yet not equivalent.

### 7.1. A, AAAA, PTR, and CNAME

| Record | Role | Common Mistake |
|---|---|---|
| **A** | Name → IPv4 address | Treating an A record as proof the host is online |
| **AAAA** | Name → IPv6 address | Missing IPv6 when querying only A |
| **PTR** | Address → reverse DNS name | Treating PTR as verified identity |
| **CNAME** | Alias → canonical name | Treating an alias as a separate physical host |
| **SRV** | Service discovery by name, protocol, port where used | Assuming an SRV record means the listener is active |

An **A/AAAA** record may point to a VIP, load balancer, CDN, multiple IPs, or short-lived container. A **PTR** may lag after IP reassignment. **DNS does not replace an asset ID**; it is a managed record set with TTLs, owners, and update timestamps.

### 7.2. Dynamic DNS Updates

Some networks let DHCP or clients update DNS automatically. Policies must specify:

- Who is authorized to create/modify/delete A/AAAA/PTR records?
- When a lease expires, are records properly scavenged?
- Are name collisions and name ownership checked?
- Are public/private zones and split DNS separated?
- Are updates logged with actor and timestamp?
- Are DNSSEC validation and secure updates appropriate for the environment?

**Never assume a DHCP ACK guarantees accurate DNS.** If update mechanisms fail or policies misalign, DNS and leases diverge.

### 7.3. Reconciliation Example

~~~text
IPAM: 10.40.20.45 intended for host-app-01
DHCP: 10.40.20.45 leased to client-id of host-laptop-15
DNS:  host-app-01.corp.example -> 10.40.20.45
NAC:  Interface currently in Staff VLAN, not App
~~~

This is a **conflict requiring investigation**; none of the four sources can be blindly declared absolute truth. Inspect lease history, DNS update timestamps, reservation rules, switch ports, owners, and routing context. A stale IPAM entry and uncleaned DNS record can explain this without assuming an attack.

## 8. Data Sources for Building Inventory

Do not rely on a single tool across the entire environment. Each source answers a distinct question.

| Source | What It Can Provide | Limitations |
|---|---|---|
| DHCPv4/DHCPv6 server | Leases, scopes, client IDs, DUID/IAID, timestamps | Misses static IPs and many SLAAC IPv6 addresses |
| DNS server/resolver | Names, records, query activity, zones/owners | Records can be stale; queries do not prove endpoint exists |
| Switch/router | Interfaces, VLANs, MAC forwarding database, LLDP, ARP/ND, routes | Dynamic tables age out; MAC is not user identity |
| Wi-Fi controller/AP | SSIDs, APs, client associations, VLANs, timestamps | MAC randomization, roaming, changing sessions |
| NAC/802.1X/RADIUS | Identity, sessions, posture, roles/VLANs | Requires timestamp and authorization correlation |
| Firewall/flow logs | Source–destination–port flows, zones, NAT, actions | Blind to non-transiting traffic; does not prove owner |
| VPN gateway | User/device sessions, IP pools, start/end | IP reuse; tunnel access differs from service authorization |
| EDR/MDM/agent | Asset ID, OS, NICs, processes, management state | Misses unmanaged endpoints; agents can go offline |
| Hypervisor / VM inventory | VM UUID, vNICs, vSwitches, clusters, power state | Does not always reflect live traffic or guest IP |
| Cloud API / config inventory | Instances, ENIs/NICs, IPs, VPC/VNet, SGs, tags, LBs | Ephemeral resources; tags may be missing/wrong |
| Kubernetes API / CNI | Pod UIDs, nodes, namespaces, services, labels, IPs | Pods churn rapidly; Service IP is not pod identity |
| CMDB / ticketing system | Owners, services, criticality, lifecycle, approvals | Manual entries may lag reality |
| LLDP/CDP | Physical/logical link neighbors per protocol | Not on all endpoints; advertised strings can be spoofed |
| SNMP / streaming telemetry | Interface counters, device types, device configs | Requires auth, RBAC, version/schema alignment |

### 8.1. Active vs. Passive Discovery

**Passive discovery** consumes existing logs, flows, switch tables, DHCP events, agent inventories, and APIs. It imposes minimal load on devices, though it cannot see completely silent hosts or assets outside telemetry coverage.

**Active discovery** sends probes/queries to authorized assets, such as ICMP reachability, management protocols, or service checks. It clarifies live state but requires **strict scope and rate limits**, particularly on OT networks, legacy gear, IoT, or sensitive production systems.

**Never run blanket subnet scans without authorization.** Start with passive telemetry and administrative APIs, adding small scoped checks aligned with operational change windows.

### 8.2. SNMP, LLDP, and Device Management

**SNMP** supplies interface, device, and counter telemetry. In enterprise networks, prefer **SNMPv3 with authentication and encryption** where feasible, read-only permissions, and restricted collector access; never store community strings or credentials in plain documentation or public inventories.

**LLDP** reveals link-level neighbor relationships among supporting devices, but is self-advertised on the link; never assume it is tamper-proof or sufficient for authentication. Combine LLDP with switch port configs, hardware inventories, and physical locations for trustworthy topology maps.

### 8.3. Trust Level by Source

Illustrative evaluation table:

| Evidence | Typical Value | What to Verify |
|---|---|---|
| Cloud instance ID from control-plane API | High confidence for VM/workload identity inside managed account | Account/region scope, API permissions, resource lifetime |
| Managed EDR agent ID | High confidence for a managed endpoint | Whether agent was spoofed/cloned or offline |
| DHCP lease from trusted server | Strong for IP assignment at that timestamp | Client ID/MAC can change; does not verify user |
| Authenticated NAC session | Strong for network access identity during session | Identity–IP/VLAN mapping must stay time-synced |
| ARP/ND cache | Network indicator of on-link neighbor | Can be stale/spoofed; not proof of owner |
| DNS PTR | Hostname hint | May be stale or reflect wrong host |
| Banner/service fingerprint | Application/OS hint | Does not prove asset ID, version, or access rights |

**Confidence depends on your threat model and control over the source**, not a universal fixed ranking.

## 9. Network Inventory Across LAN, Wi-Fi, and VPN

### 9.1. LAN with VLANs and Switch Ports

A LAN device record may link:

~~~text
asset_id: laptop-managed-041
interface: ethernet-0
switch: sw-floor-02
switch_port: Gi1/0/24
vlan: staff-20
ip: 10.40.20.45
observed_by: switch FDB + NAC + DHCP
time: 2026-11-28T03:00:00Z
~~~

A single switch port can sit upstream of an **IP phone, docking station, hypervisor, or bridge** carrying multiple MACs. A MAC forwarding entry merely indicates the switch learned that MAC on that port—not necessarily that each MAC is a separate laptop.

### 9.2. Wi-Fi and MAC Randomization

Modern Wi-Fi devices can use per-SSID randomized MACs or rotate MACs per OS policy. Thus one physical device can appear under multiple MACs across times or SSIDs.

Correlate **802.1X identity, device certificates/IDs, DHCP leases, AP associations, and MDM/EDR** rather than tying full history solely to MAC. On Guest Wi-Fi, identity data may be sparser; document attribution limits and privacy retention rules.

### 9.3. VPN and Virtual Addresses

VPN concentrators assign tunnel IPs from per-session pools. Inventory should record:

- VPN session ID, authenticated identity, and device posture if collected.
- Assigned tunnel IP, routing domain, and session start/end timestamps.
- Gateway/region and full-tunnel vs. split-tunnel mode.
- Group/role entitlements and reachable subnets.
- Correlation with timestamped firewall/flow logs.

**Successful VPN login does not automatically authorize access to every network.** Combining inventory with policy pinpoints which sources may reach management servers or databases and attributes VPN-pool logs accurately.

## 10. Network Inventory in Cloud, Containers, and Kubernetes

### 10.1. Cloud Infrastructure Inventory

In cloud environments, ingest from **management APIs**: account/project/subscription, region/zone, VPC/VNet, subnet, NIC/ENI, private/public IP, instance ID, image, IAM role, network/security groups, load balancers, and owner tags.

~~~mermaid
flowchart TD
    ACC[Cloud account / project] --> VPC[VPC / VNet]
    VPC --> SUB[Subnet]
    SUB --> NIC[Network interface]
    NIC --> VM[VM / Workload ID]
    NIC --> IP[Private/public IP]
    NIC --> SG[Security group / policy]
    VM --> TAG[Owner, service, environment]
    VM --> LOG[Flow + audit + monitoring]
~~~

Auto-scaled resources may live only minutes. Never rely on monthly scans to refresh inventory. Combine **cloud events + API polling/reconciliation** to preserve live state and change history.

**Cloud resource tags can be missing or misapplied.** Confirm ownership/criticality using CI/CD metadata, account ownership, service catalogs, and tag-modification permissions.

### 10.2. Kubernetes: Never Use Pod IP as a Stable ID

A **Pod UID** identifies one pod instance's lifetime, while deployment names/namespaces/labels describe workload groups. Pods get replaced with new IPs; Services hold **ClusterIPs/VIPs** fronting shifting endpoint sets.

Track:
- Cluster ID, namespace, node ID.
- Deployment/StatefulSet/Job and owner references.
- Pod UID, creation/deletion timestamps, labels.
- Pod IP, node IP, Service IP, ingress/gateway endpoints.
- Enforced NetworkPolicies and CNI behavior.
- Workload/service account identity.
- Flow evidence from CNI or proxies.

When investigating **10.244.2.15 at 09:30**, determine which Pod UID held that address at 09:30. Querying currently running pods cannot reliably attribute historical events.

### 10.3. Overlapping CIDRs and Network Context

**10.40.20.0/24** can exist in two independent VPCs or in both lab and production networks. IP **10.40.20.42** in VPC A is not the same asset as that IP in VPC B.

Inventory address keys must include **routing domain/VRF, VPC/VNet or tenant, IP version, address, and validity window**—never the IP alone.

### 10.4. Non-Host Network Endpoints

Load balancers, CDNs, NAT gateways, service VIPs, DNS aliases, and private endpoints are **network entities** worth inventorying. They hold IPs without being end-user application hosts.

Map **public endpoint → load balancer → target group/backend → application → data dependency** so firewall design and investigations never mistake a VIP for a single host.

## 11. Normalizing and Reconciling Multi-Source Data

### 11.1. General Pipeline

~~~mermaid
flowchart LR
    D[DHCP/DNS/IPAM] --> ING[Ingest]
    N[NAC/Switch/VPN] --> ING
    C[Cloud/Kubernetes API] --> ING
    H[EDR/CMDB/Telemetry] --> ING
    ING --> PARSE[Normalize + timestamp + identity map]
    PARSE --> MATCH[Correlate / reconcile]
    MATCH --> INV[(Inventory + history)]
    MATCH --> ERR[Conflict / review queue]
    INV --> SOC[Firewall, SOC, IPAM, risk, operations]
~~~

Make stages modular and auditable:

1. **Collect:** APIs, event streams, syslogs, or authorized exports.
2. **Normalize:** IP version, CIDR, hostname casing, asset ID, UTC timestamps, and routing domain.
3. **Preserve raw evidence:** source event ID, reference payload, `observed_at`/`ingested_at`.
4. **Correlate entities:** match identifiers by confidence and exact time window.
5. **Reconcile:** flag contradictions between expected and observed addresses.
6. **Classify:** confirmed, inferred, unverified, conflict, stale, decommissioned.
7. **Route to workflow:** ask owners to verify, update IPAM/CMDB/DNS, or open tickets.
8. **Retain history:** preserve historical records needed for investigations.

### 11.2. Time-Bounded Event Correlation Pseudocode

~~~text
input:
  event_time, source_ip, ip_version, routing_domain
  optional: source_port, mac, client_id, vpn_session, interface

candidates = assignments WHERE
  address == source_ip
  AND ip_version == event.ip_version
  AND routing_domain == event.routing_domain
  AND valid_from <= event_time
  AND (valid_until IS NULL OR event_time < valid_until)

for each candidate:
  correlate with DHCP / NAC / EDR / cloud / NAT evidence
  compare timestamps and source confidence
  report all consistent candidates and contradictions

if no trusted candidate:
  mark "unresolved" and request investigation
else if multiple conflicting candidates:
  mark "conflict" and preserve evidence
else:
  return asset candidate with confidence and source trail
~~~

This is conceptual logic, not a production query. For NAT, include **source port, point-in-time translation mapping, and public/private hops**; for duplicate private ranges, always filter by routing domain.

### 11.3. Never Blindly Use "Last Writer Wins"

**Last writer wins** can overwrite accurate historical evidence. For instance, a delayed DHCP log arriving late will corrupt current asset state if ingestion time is mistaken for event time. Define **source of authority** per attribute type:

| Attribute | Likely Primary Authority | Cross-Check With |
|---|---|---|
| Prefix owner / subnet purpose | Approved IPAM / network design | Router/VPC config, CMDB |
| DHCP allocation | Authoritative DHCP server for scope | NAC, switch/AP, client logs |
| Asset lifecycle | CMDB / cloud control plane / MDM per asset type | EDR, CI/CD, owner confirmation |
| User connected at time T | Contextual NAC/VPN/IdP session logs | DHCP assignment, endpoint identity |
| Actual reachability | Flow logs and authorized path checks | Firewall ACLs, listeners, routing |
| Service owner | Service catalog / CMDB or operations team | Repo/CI/CD metadata and tickets |
| IP currently answering | Timestamped observation source | Asset ID, lease, NAT, topology |

Store **provenance** and explicit precedence rules rather than a bare `owner` column with no explanation of trust.

## 12. Detecting Drift and Security Issues from Inventory

A valuable inventory surfaces everything **inconsistent with design**.

### 12.1. Patterns Worth Monitoring

| Indicator | Possible Meaning | Verify Before Concluding |
|---|---|---|
| Observed IP absent from IPAM | Unregistered static IP, shadow IT, new asset | Check VRF, owner, DHCP/EDR/cloud |
| DHCP lease bound to unlisted identifier | BYOD, unmanaged machine, or rotated ID | NAC, MAC randomization, MDM |
| Duplicate IP in same routing domain | Address conflict or skewed telemetry timing | Interface state, ARP/ND, lease timestamps |
| PTR/A record points to reassigned IP | Stale DNS | DNS TTL, DDNS updates, release/renew |
| Unknown device on AP/switch port | Guest/unmanaged endpoint or bridge | SSID/VLAN, NAC session, owner |
| New public IP on internal machine | Unplanned service exposure | Cloud LB/SG, router policy, service owner |
| Management device lacks owner | Governance and patching gap | CMDB, site owner, switch location |
| Cloud resource missing tags | IaC/deployment omitted metadata | Account/CI pipeline and actor |
| Decommissioned workload still emits flows | Reused IP, unstopped service, or wrong ID | Timestamps, NAT, routes |
| Firewall rule targets unused subnet | Orphaned rule or shifted dependency | Rule hits, owner, change history |
| VPN source IP maps to no session | Missing logs, clock skew, or IP reuse | VPN logs, timezone/clock, IP pool |

**Inventory is a drift-detection tool, not an automated verdict on maliciousness.** An unlisted IP may be a freshly deployed legitimate host; never auto-quarantine without workflow verification, especially on critical systems.

### 12.2. Rogue DHCP, IP Spoofing, and Telemetry Spoofing

In networks lacking adequate L2 controls, clients can spoof MACs or send packets from unassigned source IPs. Therefore, a DHCP lease **does not prove** every packet bearing that IP came from the leased client.

Protective layers include:

- **DHCP snooping** to build allocation bindings on supporting switches.
- **IP Source Guard** or equivalent to restrict port source IPs against trusted bindings.
- **Dynamic ARP Inspection** on applicable IPv4 LANs.
- **802.1X/NAC**, posture/identity checks, and role-based segmentation.
- **RA Guard** and appropriate IPv6 controls.
- **Host firewalls, ACLs, monitoring, and IDS/IPS** to spot unexpected traffic.

Each feature carries prerequisites and misconfiguration risks. Never roll them out across production from an inventory table alone; design trusted ports, DHCP relays, virtual switches, IPv6, and special exceptions carefully.

## 13. Using Inventory to Design Segmentation and Firewalls

A **source → destination → protocol/port** policy has value only when sources and destinations map accurately to assets/services:

~~~mermaid
flowchart LR
    STAFF[Staff VLAN 20] -->|HTTPS/443| WEB[Frontend]
    APP[App VLAN 30] -->|TCP/5432| DB[(Database)]
    GUEST[Guest VLAN 50] -.DENY.-> DB
    VPN[Admin VPN] -->|Role-based SSH| J[Jump Host]
    INV[(Inventory + IPAM + Identity)] -.Role/owner/source truth.-> WEB
    INV -.Role/owner.-> DB
    INV -.Access context.-> J
~~~

When an application workload changes IP or migrates to cloud, legacy IP-based rules grow stale. Network inventory helps:

1. List **services and owners** occupying each network zone.
2. Narrow overly broad **Any** rules down to manageable subnets, hosts, service groups, or workload identities.
3. Spot subnets/VLANs placed in the wrong trust zone.
4. Identify which flows must traverse firewalls, VPNs, or distributed policies.
5. Reconcile rule edits against deployments and IPAM plans.
6. Prune leftover rules after asset decommissioning.
7. Assess **blast radius** if a permitted source is compromised.

**Changing or pinning IPs never replaces application identity verification.** Workloads in an allowed subnet must still authenticate and hold least-privilege rights to DBs/APIs.

### 13.1. Subnet-Based vs. Workload-Identity Policies

For stable services, IPs/CIDRs effectively express network boundaries. In cloud/Kubernetes with ephemeral workloads, use **security group references, labels, workload identities, or service accounts** where the platform enforces them reliably.

Inventory should capture both **current addresses** and **business-meaningful role groups**, recognizing both IPs and labels can be abused by unauthorized actors. Protect control planes and audit policy edits.

### 13.2. Never Confuse an Asset Record with an Open Service Port

Knowing an asset holds IPv4 `10.40.30.15` does not prove TCP/5432 is listening or reachable from every zone. Inventory stores **expected services/ports**, while actual exposure must be verified via listeners, network policies, flow logs, or authorized tests.

## 14. Network Inventory for Threat Modeling and Incident Response

### 14.1. Mapping Assets and Attack Paths

Threat modeling asks:

- Which sensitive data or capabilities does the asset hold?
- Which subnet, zone, account, and environment does it inhabit?
- Whom does it communicate with, over which ports/protocols?
- What can a compromised device in Guest/Staff/App reach?
- Who holds permissions to alter routing, DHCP options, DNS records, VLANs, security groups, or CNI policies?
- Which sensors/IDS/EDR tools actually observe that traffic?
- Can an event IP be traced back to the exact asset and identity at that time?

Inventory turns abstract diagrams into **real entities with owners and evidence**, supporting lateral-movement analysis, test scoping, and discovery of forgotten assets.

### 14.2. Investigating a Firewall Event

Suppose a firewall logs:

~~~text
2026-11-28T03:10:00Z
source=10.40.20.45:53124
destination=10.40.30.15:5432
protocol=tcp action=deny rule=STAFF-TO-DB-DENY
~~~

A sound investigation workflow:

1. Identify the firewall/zone and pre-/post-NAT IPs/ports per logs.
2. Query IPAM: which **routing domain**, subnet, and zone does 10.40.20.45 belong to?
3. Query **DHCP lease history at 03:10 UTC**, not just the current lease.
4. Join DHCP client identifier with NAC/802.1X, switch port/AP, and EDR at that exact timestamp.
5. Check asset owner, management state, and deployment/change tickets.
6. Cross-check related logs from that asset: DNS, VPN, EDR, firewall, DB if available.
7. Classify as unauthorized connection attempt, misconfiguration, or suspicious activity; record confidence.
8. If containment is needed, coordinate with the owner and follow an authorized runbook.

**Measured conclusion:** the firewall denied a flow from the IP observed at that time. Never write "Person X tried to attack the DB" without corroborating user authentication from the same timestamp.

### 14.3. Measuring Monitoring Coverage

Inventory helps answer:

- How many production servers have active EDR?
- How many subnets have firewall/flow logging enabled?
- Are any public VMs missing an owner?
- How many network devices run SNMPv3/streaming telemetry?
- Are any Guest Wi-Fi clients reaching management VLANs?
- Do critical hosts hold IPv6 addresses lacking corresponding rules/logs?

**Never measure coverage solely by IPAM row counts.** Establish an authoritative denominator—expected assets from cloud/control planes, DHCP/ARP/ND, NAC, hypervisors, CMDB, etc.—and document blind spots explicitly.

## 15. Assessing Network Inventory Quality

Evaluate inventory quantitatively rather than treating "data imported" as done.

| Metric | Meaning | Example Measurement |
|---|---|---|
| **Coverage** | Share of in-scope assets with records | Recorded cloud VMs / total VMs from managed API |
| **Completeness** | Share of records containing key fields | Assets with owner, zone, environment, ID |
| **Freshness** | Recency of corroborating evidence | Age of latest verification by source |
| **Accuracy** | Alignment against ground truth | Sample of records confirmed by owners |
| **Conflict rate** | Rate of contradictory records | IPAM vs. DHCP vs. DNS mismatches |
| **Uniqueness** | Absence of erroneous duplicate IDs | Unique asset IDs; IPs scoped by VRF and time |
| **Attribution quality** | Share of events mappable to asset/identity with proof | Firewall flows with valid mappings |
| **Orphan rate** | Share of assets lacking an owner | Unowned VMs, network gear, prefixes |
| **Lifecycle hygiene** | Whether retired assets are reclaimed | Decommissioned assets retaining IPs/DNS/rules |
| **Discovery latency** | Delay from appearance to inventory visibility | Cloud event time → inventory ingest |

### 15.1. Coverage Calculation Example

If a managed cloud API reports **200 VMs** at audit time and the inventory holds valid records for **188 VMs**, coverage for that source is:

\[
\text{Coverage}_{VM} = \frac{188}{200}\times 100\% = 94\%.
\]

This figure **does not represent** endpoints, physical switches, pods, IoT, or assets outside that API's scope. Always state the **scope and denominator source** in reports.

### 15.2. Owner Completeness Example

If inventory holds 500 in-scope records and 445 have a verified owner:

\[
\text{Owner completeness} = \frac{445}{500}\times 100\% = 89\%.
\]

A non-empty owner field is not necessarily **verified**; it may be an obsolete team name. Define clear verification criteria before measuring.

### 15.3. Freshness Thresholds by Asset Type

A pod IP or VPN session may change within minutes, whereas a switch serial rarely changes. Therefore, **freshness thresholds must vary by field and asset class**:

- Cloud VMs/pods/leases: near real-time or event-driven plus periodic reconciliation.
- Switches/routers/interfaces: periodic polling plus immediate post-change sync.
- Owners/criticality: verified per workflow and review cadence.
- DHCP leases/VPN sessions: retain full historical trails per policy for event attribution.

Never apply a single 30-day TTL across all fields and declare the inventory "up to date."

## 16. Operating Inventory from Allocation to Retirement

### Phase 1 — Design and Address Allocation

1. Approve subnet/prefix, VRF/VPC, VLAN/zone, and purpose.
2. Define DHCP ranges, reservations, static assignments, and DNS naming conventions.
3. Assign subnet owner, service owner, gateway, DNS/DHCP services, and IPv6 policy.
4. Record planned allocations in IPAM before opening business connectivity.
5. Define corresponding firewall/ACL and NAC policies.

### Phase 2 — Asset Onboarding

1. Generate stable asset ID and assign valid owner.
2. Attach NIC/vNIC and network segment.
3. Record IP assignment mode: static, DHCPv4, DHCPv6, SLAAC, or cloud-allocated.
4. Correlate DHCP/DNS/switch/NAC/EDR/cloud evidence.
5. Verify the device is authorized inside its assigned zone.
6. Record onboarding date and configuration version.

### Phase 3 — Maintenance and Observation

1. Ingest change events from DHCP, cloud, hypervisors, Wi-Fi, VPN, and CMDB.
2. Periodically reconcile against authoritative APIs/sources.
3. Attach evidence and timestamps to every update.
4. Open tickets for orphan assets, IP conflicts, and DNS mismatches.
5. Review firewall rules and service entitlements when IPs/roles change.
6. Monitor telemetry loss and inventory freshness.

### Phase 4 — Change / Migration

When a VM moves subnets or resources shift VPCs:

1. Record the new desired state and change plan.
2. Identify DNS, IPAM, DHCP, security group/ACL, routing, monitoring, backup, and certificate dependencies.
3. Execute under an approved change workflow.
4. Verify intended connectivity, deny boundaries, and DNS state.
5. Close out old/new assignment validity intervals cleanly.
6. Reclaim old rules or addresses after confirming zero remaining dependencies.

### Phase 5 — Decommission

1. Confirm owner approval to retire the asset.
2. Shut down/decommission workload and revoke credentials.
3. Reclaim IP reservations/leases as appropriate, DNS records, and related routes.
4. Review security groups, firewall rules, monitoring, backups, licenses, and secrets.
5. Retain inventory, lease, and audit history per retention policy for future investigations.
6. Set `lifecycle_state` to `decommissioned` and close out active assignment windows.

**Never purge history** when an IP is re-allocated; doing so destroys your ability to investigate past events.

## 17. Safe Practice: Inspecting Network Info on Administered Hosts

The commands below are **read-only observations** for machines you own or are authorized to administer. Never scan networks or log into third-party devices. Commands and output vary by OS, distribution, privileges, and installed tools.

### 17.1. Linux

~~~bash
# Brief summary of interfaces and IPv4/IPv6 addresses
ip -br addr

# View IPv4 routes
ip -4 route show

# View IPv6 routes
ip -6 route show

# View neighbor entries cached by the host
ip neigh show

# If using NetworkManager, view interface config and DHCP properties
nmcli device show

# If using systemd-resolved, view DNS config
resolvectl status
~~~

**How to read output:** addresses on one machine represent **local observation**. They cannot confirm prefix ownership, authoritative DHCP server lease states, NAC identity, or silent peers on the subnet. Neighbor caches miss quiet hosts and can hold stale entries, so they are never a full device list.

### 17.2. Windows PowerShell

~~~powershell
# Current IP addresses and interfaces
Get-NetIPAddress |
  Select-Object InterfaceAlias, AddressFamily, IPAddress, PrefixLength

# Network interfaces and available MAC info
Get-NetAdapter |
  Select-Object Name, Status, MacAddress, InterfaceDescription

# Active routes
Get-NetRoute |
  Select-Object DestinationPrefix, NextHop, InterfaceAlias

# Host neighbor cache
Get-NetNeighbor |
  Select-Object InterfaceAlias, IPAddress, LinkLayerAddress, State

# DNS servers configured on interfaces
Get-DnsClientServerAddress

# Overview from ipconfig, including DHCP where active
ipconfig /all
~~~

Do not treat `ipconfig /all` output as a "network-wide inventory"; it reflects only the local client's current config and certain lease properties, never replacing DHCP server history and IPAM.

### 17.3. Reading Kubernetes Info in an Authorized Cluster

~~~bash
# List pods, nodes, and current pod IPs
kubectl get pods -A -o wide

# List services (Service IPs/VIPs)
kubectl get services -A -o wide

# List nodes and Kubernetes-advertised addresses
kubectl get nodes -o wide

# View NetworkPolicies in the cluster
kubectl get networkpolicy -A
~~~

These commands only read Kubernetes resources under proper RBAC permissions. Pod IPs show current state; investigating past events requires **Pod UID history and event/flow telemetry**, not just a live query.

### 17.4. Practice Result Recording Template

| Field | Illustrative Value | Evidence |
|---|---|---|
| Asset ID | lab-laptop-01 | Lab asset record |
| OS | Linux | Endpoint observation |
| Interface | eth0 | `ip -br addr` |
| IPv4 | 10.40.20.45/24 | `ip -4 addr` |
| IPv6 | fe80::... | `ip -6 addr` |
| Default gateway | 10.40.20.1 | `ip route` |
| DNS resolver | 10.40.1.53 | `resolvectl status` |
| DHCP lease | Verify on server | DHCP lease log, never infer from IP |
| VLAN/zone | Verify | Switch/NAC/port profile |
| Owner | Lab team | Service/asset catalog |
| Evidence time | 2026-11-28T03:00:00Z | Timestamp at observation |

During labs, record **`observed_at`** with the real lab timestamp and attach provenance. Never paste real production serials, personal identifiers, MACs, internal IPs, or sensitive data into shared public documents.

## 18. Building a Small-Lab Reconciliation Scenario

Suppose a lab network has:

| Zone | Prefix | Convention |
|---|---|---|
| Management | 10.40.99.0/24 | Network management gear |
| Staff | 10.40.20.0/24 | NAC-managed workstations |
| Application | 10.40.30.0/24 | Service VMs |
| Guest | 10.40.50.0/24 | Guest devices |
| IPv6 lab | 2001:db8:40:20::/64 | Illustrative prefix |

Observed data:

~~~text
DHCP log:
  09:00  10.40.20.45 -> client-id C1, lease active

NAC log:
  09:02  session N1, role Staff, device-id laptop-01

Switch log:
  09:03  MAC M1 observed at port Gi1/0/24, VLAN 20

IPAM:
  10.40.20.45 marked "reserved for retired-laptop-07"

DNS:
  retired-laptop-07.corp.example -> 10.40.20.45
~~~

**Question:** can we conclude `laptop-01` hijacked `retired-laptop-07`'s IP improperly?

**Analysis:** insufficient evidence. IPAM or DNS may be stale; the current lease could be valid if the old reservation was retired in DHCP without updating IPAM. Check the live DHCP scope/reservation, matching client ID, MAC/DUID, NAC identity binding timestamp, switch port, owner, and change tickets.

**Data-remediation workflow:** once the authoritative source and true state are confirmed, update IPAM/DNS per workflow, retain the old record's history, attach the ticket, and re-verify. If signs of rogue DHCP or identity spoofing appear, escalate to SOC/NOC via runbook rather than blindly purging all leases.

### 18.1. A NAT Problem in Investigations

A perimeter firewall sees **198.51.100.24:53124** initiating connections; many clients sit behind the NAT gateway. Attributing the event to a specific client requires the **NAT translation mapping of source IP/port and timestamp**. Never pick arbitrarily from a table of currently online clients.

Range **198.51.100.0/24** is for documentation and does not represent a live public IP in a lab.

## 19. Security and Privacy of Inventory Data

Network inventory exposes infrastructure layout, host locations, subnets, owners, services, and access paths. If leaked, it maps your network surface for adversaries. Some sources also carry user identities, device details, and usage behavior.

### 19.1. Inventory Protection Principles

1. **Least privilege:** IPAM readers do not automatically get write rights to DHCP, DNS, firewalls, or IAM.
2. **Separation of duties:** subnet owners, DHCP operators, CMDB admins, SOC, and auditors hold distinct scopes.
3. **Authenticate collection sources:** API tokens, SNMPv3, syslog/agent trust, and sender verification.
4. **Protect data in transit and at rest:** strong encryption, key management, and secure backups.
5. **Audit changes:** log actor, before/after state, reason, timestamp, target object, and approval.
6. **Minimize PII:** store identity fields only as needed for approved purposes; restrict queries on DHCP/VPN/NAC histories.
7. **Explicit retention:** keep histories long enough for investigations per policy, then securely purge expired records.
8. **Control exports:** avoid exporting full topologies/subnets/credentials into widely shared spreadsheets.
9. **Protect control planes:** anyone altering tags, labels, DHCP reservations, DNS, or firewall rules can subvert security-critical metadata.
10. **Resilience:** maintain backups, integrity checks, incident recovery, and anomaly detection on ingestion.

Never store SNMP community strings, API secrets, VPN tokens, TLS keys, or credentials in plaintext inside inventory records. Store **references to a managed secrets store** instead.

### 19.2. Sensitive Historical Data

Histories linking **IP → user → AP/physical location** can constitute personal data. Define who may query them, for what purpose, and retention limits. Security teams may require investigation access, but that does not mean every operations group should see granular personal timelines.

**Data minimization** and **purpose limitation** curb privacy risk while preserving sufficient evidence to investigate events under organizational policy.

## 20. Common Mistakes

1. **Treating one IP as one device.** NAT/VIPs, multi-NIC hosts, and IP reuse break naive 1:1 assumptions.
2. **Treating an active DHCP lease as an online host.** Leases persist while hosts are offline.
3. **Relying solely on DHCP and ignoring static IPs and IPv6 SLAAC.** Leaves assets invisible.
4. **Using MAC as an immutable identifier.** MAC randomization and VM cloning alter or duplicate IDs.
5. **Treating DNS records as proof of ownership.** A/AAAA/PTR records go stale or point to VIPs.
6. **Using IPAM as live network telemetry.** IPAM reflects planned/managed allocations, not real-time traffic.
7. **Attributing old logs using current IP owners.** DHCP/VPN IP reuse skews attribution.
8. **Omitting routing domain/VRF/VPC.** Overlapping private ranges get erroneously merged.
9. **Conflating `observed_at` with `ingested_at`.** Delayed logs distort timelines.
10. **Deleting records upon decommissioning.** Destroys audit and IP-attribution trails.
11. **Relying solely on active scans for discovery.** Risks load, misses quiet hosts, and lacks identity.
12. **Not monitoring data-source health.** Dead sensors/agents make inventories look artificially "clean."
13. **Trusting client-claimed hostnames.** Easily spoofed and not authentication.
14. **Omitting owner and criticality.** Bare IP lists cannot guide patching or incident triage.
15. **Confusing expected service with live listener.** A CMDB port entry does not guarantee it is open.
16. **Updating cloud/pod inventories manually each quarter.** Ephemeral resources churn far too quickly.
17. **Failing to govern tag/label write permissions.** Actors can re-tag assets to bypass identity policies.
18. **Measuring coverage by raw row count.** One asset can hold many IPs; one IP can front many backends.
19. **Overlooking privacy controls.** IP/VPN/Wi-Fi histories tie to individuals and locations.
20. **Assuming inventory equals enforcement.** Inventory detects and informs policy; firewalls/NAC/OS/apps enforce access when properly configured.

## 21. Analysis Exercises with Suggested Answers

### Scenario A — Reassigned Lease Causes SOC to Blame Wrong Host

A log at 09:10 shows `10.40.20.45` connecting to a DB; the live dashboard at 13:00 says that IP belongs to Host B.

**Hint:** query DHCP/VPN/NAC history at **09:10**, including VRF and NAT mappings if applicable. Never assign past logs using the current owner. If evidence is insufficient, mark attribution **unresolved** rather than guessing.

### Scenario B — Device Missing from DHCP Records

A firewall sees a host using `10.40.99.25`, yet the DHCP server has no lease.

**Hint:** could be a valid static management IP, cloud static IP, or an out-of-policy device. Check IPAM reservations, switch ports, interfaces, device owner, and anti-spoofing indicators; missing a DHCP lease does not automatically prove a rogue device.

### Scenario C — Unlisted IPv6 Addresses

A host has one managed IPv4 and several IPv6 temporary addresses; IPAM tracks only IPv4.

**Hint:** identify the IPv6 prefix/router, SLAAC/RA source, endpoint identity, and IPv6 firewall policy. Never demand a DHCPv6 lease for a SLAAC-generated address and conclude it is spoofed.

### Scenario D — Overlapping Subnets Across VPCs

Two independent VPCs both use `10.40.20.0/24`; cloud APIs report `10.40.20.42` for two distinct VMs.

**Hint:** IP keys must include **VPC/VRF/routing domain and validity interval**. Never merge VMs merely because IPs match. Track cloud resource IDs and accounts/regions separately.

### Scenario E — Cloud VM Gains a New Public IP

A production VM just received a public IP while the service catalog marks it "internal only."

**Hint:** check subnets, routes, internet gateways, security groups, load balancers, firewalls, and owner. A public IP attachment is a signal to review, not automatic proof of active Internet exposure or a breach.

### Scenario F — DNS PTR Still Shows Retired Hostname

IP `10.40.20.45` was leased to a new laptop, yet PTR returns `retired-laptop-07.corp.example`.

**Hint:** check dynamic DNS updates, TTLs, zone update permissions, leases, and CMDB before updating DNS. PTR is name-resolution data, not absolute identity.

### Scenario G — Guest Wi-Fi Mistaken for Employee Device

A device using MAC randomization appears on Guest and then Staff SSIDs at different times.

**Hint:** never link two MACs by guesswork. Use 802.1X authentication, device IDs, MDM, AP sessions, and timestamps while respecting privacy rules.

### Scenario H — Pod Changes IP After Deployment

A NIDS alert at 10:00 flags `10.244.2.15`; by 11:00 that IP belongs to another pod.

**Hint:** locate the Kubernetes Pod UID, owner, namespace, node, and lifetime at 10:00, correlated with CNI flow logs. Never attribute the alert to the currently running pod.

### Scenario I — IPAM and DHCP Report Conflicting Owners

IPAM marks an address reserved for a server; DHCP shows a laptop leased the same address.

**Hint:** investigate reservation/scope config, routing domain, timestamps, change logs, and owners first. Never blindly overwrite the owner with whichever record arrived most recently.

### Scenario J — Stale Firewall Rule Remains Unremoved

An application subnet was decommissioned, yet the firewall still allows that subnet into the DB.

**Hint:** use IPAM, network inventory, flow logs, and change tickets to confirm zero remaining dependencies; obtain owner approval to remove the rule and test both allow and deny flows afterward.

## 22. Network Inventory Deployment and Maintenance Checklist

- [ ] Defined scope across on-prem, Wi-Fi, VPN, cloud, Kubernetes, and exclusion zones.
- [ ] Separate entity models for assets, interfaces, IP assignments, subnets, DNS, and services.
- [ ] Stable asset IDs used rather than defaulting to IP/MAC/hostname as unique keys.
- [ ] Recorded routing domain/VRF/VPC/tenant, IP version, and validity intervals for every IP.
- [ ] Coverage for DHCPv4/DHCPv6, static IPs, SLAAC IPv6, and network attachments as needed.
- [ ] Stored DHCP lease start/end, `observed_at`, `ingested_at`, and evidence provenance.
- [ ] Reconciled DNS A/AAAA/PTR, reservations, IPAM, DHCP, and owners.
- [ ] Ingested switch/LLDP/ARP/ND, NAC, AP, VPN, firewall, EDR, and cloud APIs where feasible.
- [ ] Defined source of authority per attribute group; avoided arbitrary last-writer-wins.
- [ ] Workflows in place for duplicates, conflicts, stale records, and orphan assets.
- [ ] Tagged environment, criticality, business service, owner, lifecycle, and network zone.
- [ ] Inventoried VIPs/load balancers/NAT/public endpoints in addition to servers.
- [ ] Tracked time-bounded cloud instance/pod/service records, especially ephemeral workloads.
- [ ] Monitored coverage, completeness, freshness, accuracy, and discovery latency.
- [ ] Audited onboarding, change, migration, and decommissioning workflows.
- [ ] Capable of linking firewall/VPN/NIDS alerts to assets at **exact event time** or flagging unresolved.
- [ ] Used inventory to verify segmentation, egress, rules, and inter-zone policies.
- [ ] Enforced rogue DHCP/spoofing defenses and network control-plane write protections as needed.
- [ ] Protected inventory and identity histories via access control, encryption, and retention.
- [ ] Assigned accountable reviewers for data quality and exception handling.

## 23. Summary

A **network inventory** is an actively maintained model of **assets, addresses, connectivity paths, and operational accountability** backed by clear evidence provenance and validity windows. In **DHCP and IP management**, it connects IPAM, DHCP leases, DNS, VLANs, switches/APs, NAC, VPNs, cloud, and Kubernetes instead of relying on an easily outdated IP–hostname table.

Security value emerges when inventory is used to **attribute the right entity at the right time, uncover unmanaged assets, validate segmentation/firewalls, tighten access, prioritize IDS/IPS monitoring, and accelerate investigations**. Achieving reliability requires preserving history, reconciling multiple sources, protecting sensitive metadata, and measuring data quality continuously. Network inventory does not replace enforcement controls—it provides the visibility and evidence needed to design and operate them accurately.
