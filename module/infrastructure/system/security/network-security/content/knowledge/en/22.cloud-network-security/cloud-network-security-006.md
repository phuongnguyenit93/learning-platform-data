# Route Tables and Inter-Subnet Routing in Cloud Network Security

In the **Cloud Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, a **route table** helps virtual network platforms determine **which path an IP packet takes, to which next hop, and within which network scope**. A cloud architecture may create multiple subnets to separate public edge, application, database, and management tiers; however, simply being in "different subnets" **does not guarantee security isolation**. If subnets have routing paths to each other and access policies permit traffic, workloads in one subnet can still connect to another.

The challenge goes far beyond adding a `0.0.0.0/0` route to the Internet. Designers must understand **local/system routes, subnet associations, longest-prefix match, bidirectional paths, peering/transit/VPNs, routing policies, firewalls/security groups, NAT, IPv6**, and how to verify live paths. An overly broad route or wrong next hop can expose sensitive zones, steer traffic around inspection appliances, cause asymmetry, or create blackholes.

After completing this lesson, you will be able to:

- Distinguish **VPC/VNet, subnet CIDR, route table, route entry, destination prefix, next hop, association, and effective routes**.
- Explain **routing between subnets inside the same virtual network**, across VPCs/VNets, through transit hubs, peering, VPNs, and on-premises connections.
- Apply **longest-prefix match**, recognizing the roles of local/system routes, IPv4 default route **0.0.0.0/0**, and IPv6 default route **::/0**.
- Distinguish **routes indicating path reachability** from **security groups/NSGs/firewalls enforcing access permissions**.
- Assess risks of **route leaks, inspection bypass, asymmetric routing, blackholes, overlapping CIDRs, and misconfigured default egress**.
- Design and verify **user → application → database** paths, governing both east–west and north–south traffic.
- Apply **effective route inspection, flow logs, firewall/NVA logs, reachability analysis, IaC reviews**, and authorized testing.

## 1. Nature of subnets in the cloud

A **subnet** is a partition of IP address space allocated to workloads or network components inside a cloud system. The parent virtual network is typically a **VPC (Virtual Private Cloud)** or **VNet (Virtual Network)** depending on platform. A subnet normally carries a CIDR range and resource deployment rules, though **region/zone scope and route-attachment models** vary across providers.

IPv4 design example:

~~~text
Virtual network:      10.40.0.0/16

Edge subnet:          10.40.10.0/24
Application subnet:   10.40.20.0/24
Database subnet:      10.40.30.0/24
Management subnet:    10.40.90.0/24

Remaining ranges: reserved for growth or other services
~~~

These addresses are **private network examples**, not real resources. In production, choosing CIDRs requires ensuring **no overlap** with on-premises environments, user VPNs, other VPCs/VNets, partners, and future expansion.

### 1.1. Subnets partition addresses; they do not automatically impose firewalls

Separate application and database subnets may:

- **Have routes to each other** via cloud-created or propagated internal routes.
- **Avoid traversing an Internet gateway** when communicating over private IPs.
- **Not be automatically blocked** merely because each subnet is named private.
- **Be blocked or permitted** by security groups, NSGs, subnet ACLs, firewalls, endpoint policies, or application layers depending on architecture.

Splitting subnets organizes boundaries and creates policy enforcement points; achieving **effective segmentation** requires combining routing **and** access control.

### 1.2. Subnets, Availability Zones, and cloud regions

Do not equate subnets with zones or regions:

- On some platforms, a subnet resides within one specific **Availability Zone**; other platforms allow **regional** subnets.
- VPCs/VNets have platform-defined scope; routes may apply by **subnet, interface, or entire VPC**.
- Cross-zone flows may traverse different forwarding paths, policies, or control points depending on architecture.

Therefore, saying "two subnets are in the same cloud" is **insufficient** to determine routing. You must know the **provider, region, zone, VPC/VNet, and effective route scope**.

## 2. What does a route table contain?

A route entry typically comprises:

| Component | Meaning | Conceptual example |
|---|---|---|
| **Destination / prefix** | Destination address range matched by the route | `10.40.30.0/24` |
| **Next hop / target** | Component forwarding traffic toward destination | `local`, virtual appliance, transit hub, VPN, NAT gateway |
| **Address family** | IPv4 or IPv6 | `0.0.0.0/0`; `::/0` |
| **Route origin** | System/local, user-defined/static, dynamic/BGP, propagated | Virtual network local route; VPN-learned route |
| **Association/scope** | Which subnet/interface/VRF/network is governed | Application subnet |
| **Preference/priority** | Tie-breaking attribute when routes compete | Per cloud provider rules |
| **Status** | Active, invalid, blackhole, or unavailable | Next-hop appliance was deleted |
| **Owner/change source** | Person or automation accountable | IaC deployment, network team |

**A route table is not a list of firewall rules.** A route to the database subnet can exist even while firewalls deny all database connections; conversely, a firewall allow cannot deliver packets without a route or reachable next hop.

### 2.1. Route table example from a subnet's perspective

~~~text
Subnet: 10.40.20.0/24 (APP)

Destination      Next hop                Meaning
10.40.0.0/16     local/system            Prefixes inside the virtual network
172.20.0.0/16    VPN/transit gateway     Approved on-premises network
0.0.0.0/0        Egress NAT/firewall     Remaining IPv4 destinations
::/0             (none)                  Default IPv6 egress not provisioned
~~~

This is a **conceptual table**, not exact output formatting from AWS, Azure, or GCP. Not every provider assigns a separate table per subnet, and limits on overriding local/system routes differ.

### 2.2. Why inspect effective routes?

An operator-declared route table may represent only part of routing decisions. Systems also incorporate:

- **System-generated local/subnet routes**.
- **Dynamic routes** learned via VPN/BGP or transit.
- **Propagated or imported routes** from other connections.
- **Routing policies** and provider precedence rules.
- **Route associations** on subnets or network interfaces.

An **effective route** is the combined result of those mechanisms applied to a specific resource/scope. During investigations, check the **actual routes active for the exact source, destination, and IP version**, not a single IaC file in isolation.

## 3. Longest-prefix match and route selection

In standard IP routing, a route with a **more specific prefix** takes precedence over a less specific prefix among eligible routes:

~~~text
Destination IP: 10.40.30.25

10.40.30.0/24   -> virtual appliance   MATCH, longest prefix
10.40.0.0/16    -> local               MATCH
0.0.0.0/0       -> egress gateway      MATCH

Conceptual outcome: the more specific /24 route is selected.
~~~

Whether **a `/24` route through an appliance can override local route behavior** depends on cloud provider rules and features; never assume every VPC/VNet allows arbitrary overrides of internal forwarding.

### 3.1. Three mandatory questions

When device A connects to device B:

1. **Which route table/scope governs packets at the source?** Do subnet associations, routing policies, VRFs, or interface routes apply?
2. **Among eligible routes, which route is selected for the destination IP?** Check longest prefix and provider tie-breaking priorities when prefixes compete.
3. **Does the next hop exist and remain healthy?** A route pointing to a failed appliance or deleted endpoint drops/blackholes packets.

When multiple routes share the **exact same prefix**, precedence among static/system/BGP/propagated routes differs across providers and route types. **Do not apply a traditional router administrative-distance table verbatim across all clouds.**

### 3.2. `0.0.0.0/0` and `::/0`

- **0.0.0.0/0** is the IPv4 default route, matching any IPv4 destination lacking a more specific route.
- **::/0** is the IPv6 default route under the corresponding rule.
- **A default route does not grant a public IP**, open firewalls, create NAT, or confirm Internet traffic succeeded.
- A subnet may **lack an Internet default route** yet still communicate with subnets/networks covered by more specific routes.

Especially in dual-stack clouds, **IPv4 traversing a NAT firewall** does not ensure **IPv6 traverses the same control point**. Check IPv4 and IPv6 independently.

### 3.3. Specific destination routes can override the default route

If APP has a route to **172.20.0.0/16** via VPN and default via NAT, requests to **172.20.10.15** take the VPN route rather than NAT. This is normally desired for hybrid connectivity.

Conversely, if someone advertises **0.0.0.0/0 over VPN** when the architecture does not intend **forced tunneling**, all IPv4 egress without a more specific route may shift paths. Consequences can include Internet outages, higher costs, bypassed egress inspection, or changed public source IPs seen by partners.

## 4. Packet flow between two subnets in the same virtual network

Consider two workloads:

~~~text
Application VM/Pod IP:  10.40.20.15
Database VM IP:         10.40.30.25
DB service:             TCP 5432

Application subnet:     10.40.20.0/24
Database subnet:        10.40.30.0/24
Virtual network CIDR:   10.40.0.0/16
~~~

~~~mermaid
flowchart LR
    U["User / client"] --> E["Public edge / application gateway"]
    E --> A["APP subnet 10.40.20.0/24"]
    A -->|Private IP, TCP 5432| D["DB subnet 10.40.30.0/24"]
    A -. "Local/system route" .-> R["Cloud virtual routing fabric"]
    R --> D
    D -. "DB policy" .-> F["Firewall / SG / NSG controls"]
    A -. "APP policy" .-> F
~~~

This diagram shows layers of responsibility, **not a data path forced through a visible router VM**. Clouds typically execute routing inside provider-operated virtual network fabric.

### 4.1. Step-by-step analysis

1. The application needs to reach **10.40.30.25:5432**.
2. The workload's network stack determines the host/virtual-interface next hop per configuration.
3. The cloud platform selects the effective route matching **destination 10.40.30.25**.
4. The fabric forwards the packet toward the target workload if a valid path exists.
5. Source and destination **security groups/NSGs/firewalls**—or inline policy layers—decide whether traffic is allowed or dropped.
6. The database service listens on the port, checks authentication/authorization, and requires a **return path**.

**An internal local route does not automatically permit TCP 5432.** Inspect both network policies and the application.

### 4.2. Why public/private subnets do not equate to Internet/no Internet

In architectures like AWS, "public subnet" typically describes a subnet with an appropriate route to an **Internet gateway**, while workloads still need public addresses/conditions for direct Internet communication. "Private subnet" typically prevents direct Internet access via an Internet gateway and may use a **NAT gateway/egress proxy** for outbound connections.

Yet public/private are **architectural labels**, not universal cross-cloud security flags. Verify **routes, public endpoints/addresses, ingress/egress firewalls, NAT, and service configurations**.

A DB subnet lacking an Internet default route can still be reached from another subnet in the same virtual network if policies allow it. Thus **data isolation must be enforced explicitly**, never inferred from lacking an Internet egress route.

## 5. Routing and security controls: who decides what?

| Layer | Primary decision | Example |
|---|---|---|
| **Route table** | Which next hop receives the packet? | `10.40.30.0/24` via `local` |
| **Security group / NSG** | Which flows may a workload or interface send/receive? | DB accepts TCP 5432 only from approved APP role/subnet |
| **Subnet network ACL** | Rules for traffic crossing subnet boundary if provider offers one | Blocks CIDR/port per inbound/outbound policy |
| **Firewall/NVA** | Inspection, stateful filtering, application controls at forwarding point | Egress permits HTTPS to approved services |
| **IAM / cloud control plane** | Who may edit routes, subnet associations, SGs/NSGs? | Only network deployment role updates route tables |
| **Application authorization** | Does the user/service identity have permission for the action? | DB role may read only granted datasets |
| **DNS policy** | Which IP/endpoint does a service name resolve to? | Internal API resolves to private IP, not public endpoint |
| **Observability** | Can actual paths and activity be verified? | Flow logs, gateway logs, route change audits |

### 5.1. Stateful and stateless: distinguish by product

Some systems use **stateful security groups**: permitted connections accept return traffic via connection tracking. Some **subnet ACL** models are **stateless**, requiring explicit forward and return rules with matching ports.

Never generalize one conclusion across all providers:

- AWS **security groups** are typically stateful at the ENI level, whereas **network ACLs** at subnets are stateless.
- Azure **NSGs** apply rules at subnets/NICs per platform behavior and support connection state tracking in most scenarios; system, UDR, and BGP routes operate independently.
- GCP enforces **VPC firewall policies/rules** and corresponding network security layers; routes operate under different scopes and mechanics than AWS.

Verify exact semantics of the active **service and version**, especially when steering traffic through third-party virtual appliances.

### 5.2. Routes can bypass security inspection

Suppose the network team deploys a **central firewall** to inspect APP → DB. If routing selects a **direct local path** instead of steering through the intended NVA/inspection tier, the firewall may **see zero packets of that flow**.

A tight firewall rule **has no effect on traffic that bypasses it**. Thus, a requirement to "inspect east–west traffic" must be proven via **route selection, enforcement placement, and live path testing**.

## 6. Route association: attaching the right table to the right subnet

A frequent failure occurs when a **route table is configured properly yet never attached to the target subnet**, or the subnet inherits an unexpected default table.

### 6.1. Association model

~~~text
Subnet EDGE (10.40.10.0/24) -> Route policy/table EDGE
Subnet APP  (10.40.20.0/24) -> Route policy/table APP
Subnet DB   (10.40.30.0/24) -> Route policy/table DATA

Goals:
  EDGE:    egress/inbound per Internet edge policy
  APP:     routes to DB/internal + approved egress inspection
  DB:      private/internal routes; no direct Internet egress
~~~

This model expresses per-subnet routing boundaries. **Not every cloud uses identical "one route table per subnet" objects**; translate intent to the provider's native route associations/policies.

### 6.2. AWS: main and explicit route table associations

In the standard AWS VPC model:

- Every VPC has a **main route table**; any subnet lacking an explicit association inherits the main table.
- You can create **custom route tables** and explicitly associate them with subnets to control applied routes.
- Route tables contain **local routes** for VPC CIDRs plus user-defined or propagated routes as configured.
- Paths to Internet gateways, NAT gateways, peering connections, Transit Gateways, VPNs, or firewall appliances require **valid route targets**.

**Risk:** a sensitive subnet lacking an explicit association may inherit a main table carrying a default route to an unintended egress path. Before changes, review **actual associations** and **return paths**.

### 6.3. Azure: system routes, UDRs, and effective routes

In Azure VNets, the platform generates **system routes** for network prefixes and baseline paths. Administrators can attach **User-Defined Routes (UDRs)** to subnets to override forwarding—for example, pointing to a **virtual appliance** or supported next-hop types.

Routes learned via **BGP/on-premises gateways** also enter effective routing. Actual precedence and limits depend on route type, prefix, and Azure rules; rely on **NIC/subnet effective routes** for verification rather than inspecting user-defined UDRs alone.

### 6.4. GCP: VPC-scoped routing differs from AWS subnet route tables

In Google Cloud VPCs, **subnet routes, static routes, and dynamic routes** are managed at the VPC network level with route-type scopes, priorities, and network policies. Subnets **do not use separate per-subnet route-table associations** like AWS.

When translating architectures across providers, distinguish:

- Actual **route resource/policy scope** in the provider.
- **Static/dynamic/system-generated routes**.
- Rules governing **route priority, next-hop validity, peering, and dynamic routing mode**.
- Firewall rules/policies operating independently of routing decisions.

Do not copy AWS's "one route table per subnet" Terraform patterns or diagrams onto GCP and assume identical security boundaries.

## 7. Comparing AWS, Azure, and GCP route models

| Aspect | AWS VPC | Azure VNet | Google Cloud VPC |
|---|---|---|---|
| **Typical routing scope** | Route tables attached to subnets; main/custom associations | System routes and UDRs attached to subnets; effective routes at NIC | Route resources and subnet routes inside VPC model; no AWS-style per-subnet table |
| **Internal paths** | Local route for VPC CIDR per capabilities and policies | System routes for applicable prefixes | System-generated subnet routes and cloud fabric |
| **Internet egress** | IGW/NAT gateway or other targets per architecture | Internet route/NAT gateway/firewall/NVA per topology | Default internet gateway, Cloud NAT, or other next hop per config |
| **Hub/transit** | Transit Gateway, peering, Cloud WAN/VPN, and equivalents | Hub-and-spoke, peering, VPN/ExpressRoute, Route Server, and NVA | VPC peering, Network Connectivity Center, VPN/Interconnect, and equivalents |
| **Security enforcement** | Security groups, network ACLs, Network Firewall/appliances | NSGs, Azure Firewall/NVAs, related policies | VPC firewall policies/rules, Cloud NGFW, and related components |
| **Dynamic route sources** | BGP/VPN, propagated routes per gateway/table | BGP/gateway/Route Server and effective routing | Cloud Router/BGP and dynamic routing modes |
| **Key QA checks** | Subnet associations, route targets, return paths, SG/NACL | UDR + system + propagated, effective NIC routes, NVA forwarding | VPC route scope/priority, route eligibility, firewalls, next-hop reachability |

**This table summarizes architecture only**; capabilities and service names change by product, account type, region, version, and new releases. Never substitute this table for provider documentation or live effective-route output.

### 7.1. "Route table" can refer to different objects

AWS also has **Transit Gateway route tables** governing routing across attachments; these **are not** subnet route tables inside each VPC. In Azure/GCP hub-and-spoke models, route propagation and policies control reachability at multiple tiers.

When a flow traverses transit, inspect **every routing domain and every attachment**, not just the source subnet.

## 8. Public subnets, private subnets, NAT, and egress paths

### 8.1. Distinguishing outbound and inbound

A **default route through a NAT gateway/egress firewall** typically serves outbound connections initiated by private workloads toward the Internet or external services. It **does not permit external hosts to initiate inbound sessions** to private workloads.

~~~mermaid
flowchart LR
    A["APP private subnet"] --> N["NAT / Egress security"]
    N --> I["Internet / external API"]
    I -. "Return traffic for existing flow" .-> N
    N -. "Translated return path" .-> A
    U["Unsolicited Internet client"] -. "No default inbound mapping" .-> A
~~~

**NAT is not a firewall or authentication.** Using private IPs and NAT does not protect an app if firewall/identity policies are weak; NAT performs address translation and connection setup.

### 8.2. Does a DB subnet need a default route?

That depends on dependencies. A database may need to contact **backup, update, logging, KMS, identity, or monitoring services**. Options include:

- Provisioning only **private routes** to approved service endpoints/network paths.
- Using **private endpoints/PrivateLink or equivalent mechanisms** where supported by provider and service.
- If Internet egress is needed, routing through a **narrowly scoped egress firewall/proxy/NAT**, rather than opening "everywhere" out of habit.
- Checking **DNS, routes, and firewalls** for required dependencies before deleting default routes.

**Omitting `0.0.0.0/0`** strengthens isolation yet can cause outages if dependencies lack paths. Base designs on **inventoried network flows**.

### 8.3. IPv6 requires separate routes and policies

IPv6 can provide globally routable addresses without traditional IPv4 NAT. Routes for **::/0**, IPv6 firewalls, public endpoints, and egress-only capabilities (where supported) must be evaluated independently.

An application with an **AAAA** record and an outbound IPv6 route may select IPv6 even when operations tested only IPv4 NAT/inspection. **Dual-stack cannot be proven secure from an IPv4 table alone.**

## 9. Inter-VPC/VNet routing: peering, transit, and hybrid networks

When source and destination subnets sit in **two different virtual networks**, internal routes of one VPC/VNet **do not automatically connect** to the other. A valid networking mechanism and matching routing policies are required.

~~~mermaid
flowchart LR
    A["VPC APP 10.40.0.0/16"] --> H["Transit / Hub / Peering / VPN"]
    H --> B["VPC DATA 10.50.0.0/16"]
    H --> O["On-premises 172.20.0.0/16"]
    A -. "Source route + SG" .-> X["Security / Flow validation"]
    B -. "Destination route + SG" .-> X
    O -. "Return path + firewall" .-> X
~~~

### 9.1. Peering does not create full transit by default

VPC/VNet peering enables private connectivity between two networks per provider rules. However:

- **Peering does not automatically allow all subnets to talk.**
- Many platforms restrict **transitive routing** across peering; never assume A peered with B and B peered with C lets A reach C.
- Check **route propagation, DNS resolution, firewall policies, and return paths**.
- Overlapping CIDRs can prevent peering or cause indeterminate routing under provider rules.

For large hub-and-spoke transit, use **managed transit/hub routing** designed for that role with explicit segmentation and route policies.

### 9.2. Transit Gateways/hubs maintain their own route tables

An APP → DATA flow across transit typically follows:

~~~text
1. APP subnet effective route: 10.50.0.0/16 -> transit attachment
2. Transit/hub route domain:  10.50.0.0/16 -> DATA attachment
3. DATA network routing:      packet reaches destination subnet/workload
4. DATA firewall/policy:      decides whether flow is allowed
5. Return route:              10.40.0.0/16 back to APP via valid path
~~~

If **step 2 or 5** is missing, packets drop even when source routes and security groups look valid.

### 9.3. VPN/Interconnect and BGP route propagation

On-premises links typically use **site-to-site VPNs, dedicated/private circuits, or SD-WAN**. Gateways may receive routes via **BGP** or static configuration.

Typical risks:

- On-premises inadvertently advertises **0.0.0.0/0**; cloud workloads shift Internet egress path.
- Overly broad partner CIDRs expose internal zones.
- Missing return routes on on-premises firewalls/routers.
- Tunnel is UP yet **BGP session/route propagation** lacks the required paths.
- Asymmetric paths across dual VPN links cause stateful firewalls to drop replies.

Restrict **imported/exported prefixes**, separate VRFs/route domains, and verify effective routes at both ends.

## 10. NVAs/Cloud Firewalls and forced tunneling

A **Network Virtual Appliance (NVA)** is a VM or security/routing service placed in the forwarding path to perform inspection, NAT, routing, or other controls. Clouds may also offer **managed firewalls** alongside third-party appliances.

### 10.1. East–west inspection vs. north–south inspection

- **North–south:** traffic between workloads and the Internet/on-premises/outside the trust boundary.
- **East–west:** traffic between subnets, workloads, or VPCs/VNets inside or across internal zones.

Placing a firewall solely at the **Internet edge** may miss an **APP → DB** flow routed directly via local fabric routes. If the threat model requires east–west inspection, engineer **traffic steering** matching provider capabilities.

### 10.2. Keep forward and return paths symmetric

Abstract example:

~~~text
APP 10.40.20.15
   |
   | route DB prefix -> NVA
   v
NVA 10.40.90.10
   |
   v
DB  10.40.30.25

If DB reply returns directly to APP via local route:
   DB -> APP (skips NVA)

Result can be asymmetric routing.
~~~

A **stateful firewall** typically needs to see connection state in both directions unless specialized state-sharing/symmetry features apply. A return path diverging from the forward path can drop responses or break session tracking.

### 10.3. Requirements for an NVA

1. **IP forwarding** or appropriate network appliance mode enabled on cloud resources and inside the OS/appliance as needed.
2. Proper **interfaces, route tables, and next hops** to forward toward destinations.
3. **Firewall policies** allowing approved flows with default deny for others.
4. **Return-path symmetry**, NAT/SNAT if chosen, and stateful session handling.
5. **HA/failover** across zones/regions, route failover, and health checks.
6. Capacity for **throughput, concurrent sessions, TLS inspection**, logging, and growth.
7. Explicit failure behavior: **fail-open vs. fail-closed**, properly approved with known security/availability trade-offs.

**Setting a VM's IP as next hop does not automatically make a working firewall.** Without forwarding enabled, return routes, and valid policies, flows become blackholes.

### 10.4. Bypass paths must be tested

Verify whether workloads can:

- Take a **local/peering path** bypassing the intended firewall?
- Use **secondary network interfaces**, public endpoints, or separate IPv6 egress?
- Traverse **private service endpoints** governed by different security policies?
- Follow **more-specific routes** propagated from another gateway?
- Continue using **existing connection state** on an old path after a route change?

A sound test proves **live flows actually traverse the enforcement point** via logs/session evidence, never from diagrams alone.

## 11. Threat model: how routing errors affect cloud safety

| Threat / scenario | Risk source | Potential impact | Prevention and detection |
|---|---|---|---|
| **Cross-zone route leak** | Overly broad CIDR or route-target import/propagation | Unintended reachability across tenants/VRFs/VPCs | Prefix allowlists, segmentation, route domain reviews |
| **Direct egress bypass** | Subnet has default route via gateway outside egress firewall | Missing inspection/egress policy, higher exfiltration risk | Approved next-hop policy, flow validation, config guardrails |
| **Local east–west bypass** | APP → DB routes directly even though policy requires NVA | Central firewall never sees flows | Provider-compatible traffic steering, end-to-end tests |
| **Blackhole** | Next hop deleted, NVA down, invalid route target | API/DB outage, retry storms | Route health/blackhole alerts, IaC dependencies, failover runbooks |
| **Asymmetric routing** | Forward via firewall, return via local/other zone | Stateful session drops and harder triage | Return-path mapping, intentional SNAT, symmetry tests |
| **Default route injection** | BGP/propagation injects unapproved `0/0` | Shifted egress, outage, or routing via partner | Prefix filters, explicit acceptance, change monitoring |
| **CIDR overlap** | On-prem, peering, VPN, cloud networks collide | Wrong routing, split routing, or connectivity failures | Global IPAM, non-overlapping CIDR allocation |
| **Over-permissive connectivity** | Routes open while SG/NSG/firewall too broad | Lateral movement to data/management subnets | Default deny, role identity, negative tests |
| **Unauthorized route modification** | Compromised IAM or over-privileged IaC token | Switching next hops/associations to bypass controls | Least-privilege IAM, MFA, approvals, audits, policy-as-code |
| **Improper Internet exposure** | Public IP + inbound rule + uncontrolled Internet route | Sensitive workload externally reachable | Asset exposure inventory, firewall/SG checks, public endpoint controls |
| **IPv6 escape path** | IPv4 inspected while `::/0` or public IPv6 goes direct | Traffic exits outside intended policy | Dual-stack route/firewall reviews, IPv6 negative tests |
| **DNS mismatch** | Private DNS returns public IP/wrong VPC | Traffic picks unintended route | Split DNS/Private DNS policies, query + route correlation |
| **Transit route table mismatch** | Attachments and route domains misaligned | Flows hit wrong spoke or lose return path | Attachment inventory, propagated route audits, reachability analysis |

### 11.1. A route leak does not prove traffic bypassed the firewall

A leaked route can **create routing reachability** to an unintended subnet while still being blocked by SGs/NSGs/firewalls. Distinguish:

- **Potential reachability:** a path exists if other policies permit it.
- **Permitted network flow:** policy enforcement allows the specific connection.
- **Observed successful access:** the endpoint/app actually received and processed the action.

Never conclude data was accessed solely because a route was added.

### 11.2. Route tampering may be an automation bug

A buggy deployment altering a route table can mimic a security incident. During triage, gather **actor, API action, role, resource ID, config revision, and change window** to distinguish misconfiguration from unauthorized access.

### 11.3. Not every wrong route should be fixed by "blocking the Internet"

If a business service must call external APIs, deleting the default route causes an outage. The right fix may be **pointing the next hop to an egress firewall**, exposing only specific endpoints/services, or adopting private connectivity. Defenses must keep **authorized flows** operating within SLO.

## 12. Designing verifiable APP–DB–MGMT segmentation

Suppose a service consists of:

~~~text
VPC / VNet:    10.40.0.0/16
EDGE subnet:   10.40.10.0/24
APP subnet:    10.40.20.0/24
DB subnet:     10.40.30.0/24
MGMT subnet:   10.40.90.0/24
On-prem:       172.20.0.0/16

Allowed business flows:
Internet -> EDGE        TCP 443 to approved public entry
EDGE     -> APP         TCP 8443 or approved app port
APP      -> DB          TCP 5432 from permitted APP identity only
MGMT     -> APP/DB      Only via bastion/JIT management path
APP      -> Internet    Via approved egress/NAT policy
DB       -> Internet    Default deny, evaluated exceptions only
~~~

### 12.1. Route and enforcement matrix

| Source → destination | Route/next hop to examine | Required enforcement | Mandatory tests |
|---|---|---|---|
| **Internet → EDGE** | Public endpoint/edge route per design | WAF/LB/SG/firewall ingress | Only HTTPS 443 from permitted scope |
| **EDGE → APP** | Local/private route | App SG/NSG, mTLS if applicable | Only app port; block unauthorized SSH/RDP |
| **APP → DB** | Local or NVA/inspection if intentional | DB SG/NSG and DB auth; NVA if mandatory | 5432 allowed by identity, other ports denied |
| **USER → DB direct** | Local route may exist | DB policy must block | Negative test from USER subnet |
| **MGMT → APP/DB** | Bastion/management path per architecture | PAM/JIT, admin auth, firewall, audit | Valid admin accounts only |
| **APP → Internet** | Default via egress firewall/NAT | Egress allowlist, DNS, and logs | Outbound reaches right targets, expected source IP |
| **DB → Internet** | No direct default or via exception path | Restricted egress + audit | Negative direct egress; positive backup/KMS if needed |
| **APP → on-prem** | `172.20.0.0/16` via VPN/transit | Routing policy + on-prem firewall | Exact site/port, return path, and DNS |

**This matrix is a design target**, to be validated against current provider and platform capabilities. In many clouds, intra-network traffic follows system local routes, so "forcing via NVA" requires **dedicated traffic steering** rather than arbitrarily adding any route line.

### 12.2. Do not substitute overly broad CIDRs for identity

A rule allowing "DB accepts entire `10.40.0.0/16`" is easy to configure yet admits too many sources in the same VPC/VNet. Wherever supported, prefer **security group references, workload identities, tags/service accounts, or role-based policies**, while maintaining **DB authentication**.

CIDRs remain useful for route/ACL boundaries, yet **identity and access purpose** provide stronger signals for application policy.

### 12.3. Always model the return path

In a healthy state:

~~~text
APP 10.40.20.15:51000  ->  DB 10.40.30.25:5432
DB  10.40.30.25:5432   ->  APP 10.40.20.15:51000
~~~

If the path through an NVA applies SNAT, packets reaching the DB may carry the **NVA's source IP** instead of APP's real IP. That affects **auditing, firewall allowlists, connection correlation**, and the app's ability to log accurate caller identity. Never turn on ad-hoc SNAT merely to mask routing flaws if doing so breaks investigative traceability.

## 13. IaC and policy-as-code for route tables

Route changes should be reviewed as **security boundary changes**, especially for production, data subnets, and external connections.

### 13.1. Illustrative policy model (not cloud provider syntax)

~~~yaml
# Specification for architecture review; not directly deployable.
control_id: CLOUD-NET-ROUTES-006
environment: production
virtual_network: "10.40.0.0/16"
address_families: [IPv4, IPv6]

subnet_policies:
  edge:
    cidr: "10.40.10.0/24"
    internet_egress: "approved edge gateway only"
  app:
    cidr: "10.40.20.0/24"
    internet_egress: "egress inspection / NAT"
    allowed_internal_destinations:
      - "database service via approved private path"
      - "management services only by policy"
  data:
    cidr: "10.40.30.0/24"
    direct_internet_egress: false
    permitted_dependencies:
      - "approved private backup/KMS/monitoring endpoints"
  management:
    cidr: "10.40.90.0/24"
    access: "bastion / privileged identity with audit"

route_security:
  forbid_unapproved_default_route_to_internet: true
  forbid_unapproved_cross_tenant_route_import: true
  require_return_path_review_for_stateful_nva: true
  deny_overlapping_cidr_allocations: true
  require_ipv6_route_review: true
  require_route_change_audit: true

validation:
  - "Effective routes match approved architecture"
  - "APP-to-DB allowed on required service only"
  - "USER-to-DB and Internet-to-DB are denied"
  - "Egress flows traverse approved inspection path"
  - "Transit/VPN return routes remain symmetric"
owner: "Cloud Network Platform + Information Security"
review_trigger: "New subnet, peering, route propagation, VPN, IPv6 or NVA change"
~~~

### 13.2. Pull request and deployment checks

An IaC review should ask:

1. Does the **route destination CIDR** match an approved prefix without overlap?
2. Does the **next hop** still exist, belong to the right environment, and actively forward?
3. Did **associations/scopes** change on sensitive subnets or fall back to a default table?
4. Do **IPv4/IPv6 default routes** shift egress away from security gateways?
5. Does **peering/transit/VPN propagation** introduce off-allowlist CIDRs?
6. Could the change cause **asymmetric routing or break return paths**?
7. Does it impact **DNS, SGs/NSGs, firewall rules, NAT, and private endpoints**?
8. Are **reachability simulations, positive/negative tests, canary, and rollback** ready?
9. Does the applying IAM principal hold **excessive permissions**?

**IaC plan success does not prove packet flows work properly.** Resources can provision while route targets are unhealthy, firewalls drop packets, DNS is wrong, or propagation fails.

### 13.3. Detecting drift

Compare **desired state in IaC** against **live/effective cloud configuration**. Manual edits can inject routes outside the repo; dynamic propagation can also alter effective routes whenever BGP sessions change.

Detection pipelines should collect **audit logs, route table snapshots/effective routes, and resource relationships**, alerting against security baselines rather than relying solely on git diffs.

## 14. Verifying cloud routing without modifying production

Use inspection operations strictly on **authorized accounts/projects/subscriptions and resources**. Begin with **read-only control-plane inspection**, then run appropriately scoped connectivity tests.

### 14.1. Control-plane inspection checklist

~~~text
Source:
  Account/project/subscription:
  VPC/VNet and subnet:
  NIC/ENI + private/public IPv4/IPv6:
  Source security policy:
  Effective route scope / table association:

Destination:
  Account/project/subscription:
  VPC/VNet and subnet:
  IP, port, service identity:
  Destination security policy:

Path:
  Route prefix / next hop at source:
  Peering/transit/VPN route domain (if any):
  NVA/firewall/NAT path (if required):
  Return route / response path:
  DNS resolution and private endpoints:
  Provider reachability/flow test results:
~~~

### 14.2. AWS: route tables and reachability

Useful tools/approaches include:

- **VPC route tables** and associations for source/destination subnets.
- **Transit Gateway** route tables and attachment states if flows cross TGW.
- **VPC Reachability Analyzer** or equivalent reachability diagnostics when supported.
- **VPC Flow Logs**, firewall logs, NAT Gateway metrics, and CloudTrail audits for route/control-plane changes.
- **Security groups, network ACLs, and endpoint policies**, not routes alone.

Read-only examples—substitute IDs with authorized resources:

~~~bash
# AWS CLI: inspect route tables for an authorized VPC.
aws ec2 describe-route-tables \
  --filters "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region YOUR_REGION

# AWS CLI: inspect subnet metadata and VPC association.
aws ec2 describe-subnets \
  --subnet-ids subnet-EXAMPLE \
  --region YOUR_REGION
~~~

When a subnet lacks an explicit custom route-table association, check the **main association** rather than assuming a table named after the subnet applies.

### 14.3. Azure: UDRs, subnets, and NIC effective routes

In Azure, inspect:

- Which subnets attach **User-Defined Route tables**.
- **Effective routes** on the NIC/workload, covering system, user-defined, and dynamic/BGP routes within effective scope.
- **Effective NSG rules**, Azure Firewall/NVA policies, and network troubleshooting/connection monitor features.
- VPN/ExpressRoute route propagation, peering configuration, and per-subnet constraints.

Read-only examples:

~~~bash
# Azure CLI: inspect subnet and route-table association.
az network vnet subnet show \
  --resource-group YOUR_RESOURCE_GROUP \
  --vnet-name YOUR_VNET \
  --name YOUR_SUBNET

# Azure CLI: view effective route table of an authorized NIC.
az network nic show-effective-route-table \
  --resource-group YOUR_RESOURCE_GROUP \
  --name YOUR_NIC
~~~

Depending on IAM permissions, VM/NIC state, and CLI version, effective route diagnostics may be unavailable; use equivalent portal/provider mechanisms when needed.

### 14.4. Google Cloud: VPC routes and firewalls

In GCP, inspect **VPC networks, subnet routes, static/dynamic routes, Cloud Router/BGP, route priorities, VPC peering, and firewall policies**. Routes are not attached per-subnet like AWS; investigations must account for **network scope and route applicability**.

~~~bash
# Google Cloud CLI: list route resources in selected project.
gcloud compute routes list --project=YOUR_PROJECT

# List subnet resources in project and corresponding regions.
gcloud compute networks subnets list --project=YOUR_PROJECT
~~~

When verifying traffic over peering, VPNs, hybrid links, or next-hop services, check the platform's route distribution/priority rules and effective reachability. Gcloud CLI route listings **do not output complete firewall decisions or packet-forwarding outcomes**.

### 14.5. Do not rely on traceroute as sole proof

Cloud fabrics may not emit ICMP TTL-expired replies at every hop, and traffic is also shaped by **ECMP, overlays, NAT, and firewalls**. Traceroute failing at one hop does not prove the application path is broken.

Prefer combining **effective routes + reachability tools + flow logs + firewall session/NAT logs + authorized application tests**.

## 15. Data-plane verification and interpreting evidence

A route on the console shows **intended configuration**, not necessarily proof that traffic actually reached the application.

| Evidence | Question answered | Limitations |
|---|---|---|
| **Effective routes** | Which next hop will the destination match in cloud context? | Does not show firewall allows or app replies |
| **Effective SG/NSG/ACL policy** | Does policy allow the 5-tuple? | Does not prove the route works |
| **VPC/VNet flow logs** | Was the flow observed, accepted/rejected, with what metadata? | Provider-dependent sampling, aggregation, and sensor placement |
| **NVA/firewall session logs** | Did real traffic cross the inspection point? | Missing logs could mean route bypass or telemetry coverage gap |
| **NAT translations** | Pre/post-NAT source/destination and return path? | Requires matching time window and connection mapping |
| **VPN/BGP logs** | Are tunnels/sessions UP and prefixes learned/advertised? | Tunnel UP does not equal app reachability |
| **DNS logs** | Which private/public IP did the service name resolve to? | Caches/DoH/split DNS can alter observed sources |
| **App/DB audits** | Was the request processed and under which privileges? | Must correlate user/workload identity to network flow |
| **Cloud control-plane audits** | Who added/deleted routes or changed associations? | Does not measure data-plane outcomes directly |

### 15.1. Simulated event example

~~~json
{
  "caseId": "CLOUD-ROUTE-006",
  "timestamp": "2026-11-28T04:10:12Z",
  "sourceSubnet": "10.40.20.0/24",
  "destinationIp": "10.40.30.25",
  "destinationPort": 5432,
  "effectiveRoute": "10.40.0.0/16",
  "nextHop": "local",
  "securityDecision": "deny",
  "policyId": "DB-ALLOW-APP-ONLY",
  "observation": "Synthetic test from non-approved source",
  "result": "No database session established"
}
~~~

This is a **self-constructed sample schema**, not raw provider output. Distinguish **policy evaluation**, **flow accept/reject**, and **application outcome**. One firewall deny does not prove all paths are blocked if an alternate route/endpoint bypass exists.

### 15.2. Inspect both directions

For an APP → DB TCP connection, capture:

~~~text
Forward:
  APP 10.40.20.15:51000 -> DB 10.40.30.25:5432
  Effective route / security decision / NVA logs

Return:
  DB 10.40.30.25:5432 -> APP 10.40.20.15:51000
  Effective return route / stateful policy / NAT translation
~~~

When SNAT applies, source/destination IPs in logs change at each hop. Use **NAT mappings, session IDs, and time windows** to avoid mistaking one translated connection for two unrelated flows.

### 15.3. Why are firewall logs missing?

Possible reasons:

1. Traffic **skipped the firewall** via a local route or another peering path.
2. Firewall **logging level** is disabled on that rule.
3. Flow never reached the firewall due to an upstream **DNS/route/NVA failure**.
4. Logs sit in another **region/account/device** or suffer sampling/retention limits.
5. Connection was handled by a **managed endpoint/service** emitting separate telemetry.

Verify **sensor placement and coverage** before treating empty logs as proof of zero traffic.

## 16. Case study: APP cannot reach DB after adding an NVA

### 16.1. Simulated scenario

An app at **10.40.20.15** previously connected to DB **10.40.30.25:5432** over internal routes. Security introduced an NVA to inspect east–west traffic. Post-change, application connections time out even though the DB remains healthy.

### 16.2. Chronological evidence

| Evidence | Observation | Interpretation |
|---|---|---|
| **E1 – Change record** | APP route to DB prefix redirected via NVA | APP forwarding hop changed |
| **E2 – APP effective route** | `10.40.30.0/24` selects NVA per provider policy | Forward path begins via appliance |
| **E3 – NVA forward log** | Sees SYN from APP and forwards to DB | Proves NVA sees one direction |
| **E4 – DB security policy** | Permits TCP 5432 from post-NAT or APP source per design | DB policy not necessarily at fault |
| **E5 – DB effective route** | Response to APP subnet selects local route, skipping NVA | Risk of asymmetric routing |
| **E6 – NVA stateful log** | Session sees no return traffic or marks incomplete | NVA lacks bidirectional flow state |
| **E7 – Post-adjustment pilot** | Both directions steered symmetrically; API/DB queries pass | Negative tests still required |

This is a **simulated educational case**. Adding a more specific route via an NVA must be supported by the provider's architecture; not all clouds allow identical overrides.

### 16.3. Remediation steps

1. **Snapshot** pre/post routes and policy attachments for APP/DB subnets.
2. Verify the NVA has **IP forwarding** enabled and valid routes to both DB and return networks.
3. Check whether the NVA **receives and forwards SYNs**, and whether the DB replies.
4. Check the **DB effective route** back to the real source (APP or SNAT IP) and how the stateful firewall tracks sessions.
5. Engineer **return paths through the intended control point** or apply approved symmetry/SNAT techniques.
6. Check **SGs/NSGs/ACLs, DB authentication, and host firewalls**, not routes alone.
7. Run **APP → DB positive**, **USER → DB negative**, multi-zone/AZ, and failover tests.
8. Keep a safe rollback ready if inspection paths disrupt production.

### 16.4. Lesson

**Steering one direction of traffic is insufficient for stateful inspection.** Every route change must account for **forward flow, return flow, HA, and security policies**. Once timeouts are resolved, prove the NVA is actually traversed along **every required path**, not merely that the app works.

## 17. Case study: private subnet reaches the Internet directly by mistake

### 17.1. Simulated scenario

An infrastructure team creates **APP subnet 10.40.20.0/24** requiring **all Internet egress to traverse approved security inspection and NAT**. After an IaC refactor, the subnet attaches to a default route table sending `0.0.0.0/0` to a different egress gateway. The app continues calling external APIs cleanly, so the flaw goes unnoticed at first.

### 17.2. Evidence

~~~text
Expected:
  APP subnet -> 0.0.0.0/0 -> Egress firewall/NAT A

Observed:
  APP subnet -> 0.0.0.0/0 -> Alternative egress gateway B

Symptoms:
  - External API still returns HTTP 200
  - Egress firewall A sees fewer APP sessions
  - Source public IP seen by partner differs from approved IP
  - Route association changed in infrastructure audit
~~~

HTTP 200 proves only that the remote service responded—**not that requests passed through security inspection**.

### 17.3. Response

1. Identify the **new route association, actor, and timestamp** via cloud audits/IaC diffs.
2. Inspect source/destination IPs, egress gateways, and **flow logs** to bound potentially bypassed traffic.
3. Restore the **approved next hop** via change/incident processes without deleting routes before a valid egress path exists.
4. Check **IPv6**, peering, alternate NICs, and other subnets sharing that association.
5. Review **accessed data/endpoints**, security impact, and residual risk based on evidence.
6. Add **policy guardrails** preventing APP subnets from attaching off-allowlist route tables and alert on drift.
7. Run **positive/negative tests** verifying source IPs, firewall logs, and valid business flows.

### 17.4. Lesson

A system **still running cleanly** does not mean it adheres to **security architecture**. Monitor route drift via control-plane audits and **data-plane evidence**, not availability checks alone.

## 18. Controlled route and segmentation test checklist

Run tests below strictly against **authorized accounts/subscriptions/projects, networks, and endpoints**. For tests involving route shifts, failovers, or traffic blocks, prefer staging/canary with out-of-band access and rollback.

| Test | Scenario | Expected outcome |
|---|---|---|
| **P1 – Valid APP → DB** | Approved APP identity connects on TCP 5432 | Routes/SGs/DB auth permit and application works |
| **N1 – USER → DB** | Unapproved user subnet attempts DB connection | Denied at intended policy boundary with logs |
| **N2 – Internet → DB** | Inspect external exposure and run authorized DB test | No unintended public inbound path |
| **P2 – APP → Internet** | APP calls approved external API | Egress traverses firewall/NAT; source IP/logs match |
| **N3 – Egress bypass** | Check alternate routes, IPv6, public NICs, and peering | No paths bypass inspection points |
| **P3 – APP → on-prem** | Private connectivity over granted prefixes | Traverses VPN/transit; return path and firewalls align |
| **N4 – Unapproved route import** | Simulate off-policy BGP/prefix propagation in lab | Route excluded from effective routing |
| **N5 – Subnet association drift** | IaC test attaches wrong default table to data subnet | Policy-as-code rejects or flags pre-deploy |
| **F1 – NVA failover** | Make primary NVA unavailable in staging | Backup path preserves policy; no unapproved bypass |
| **F2 – Transit path failure** | Reroute a hybrid connection in lab | No unexpected asymmetry/blackholes breaching SLO |
| **N6 – CIDR overlap** | Test overlapping CIDR config in plan check | IPAM/policy guardrail detects and blocks |
| **P4 – IPv6** | Dual-stack workload uses valid IPv6 service | `::/0` and IPv6 firewall/inspection match policy |
| **N7 – IPv6 bypass** | Unapproved IPv6 destination | Cannot exit via uncontrolled IPv6 path |
| **O1 – Route change alert** | Perform approved route diff in staging | Audit logs actor, prefix, old/new next hop, subnet |
| **O2 – Flow correlation** | Issue tagged test request with request ID | Correlates route, firewall/NVA flow, and app outcome |

### 18.1. What evidence does a negative test require?

If a DB connection test fails, it might be **broken DNS, unreachable routes, a firewall deny, or a stopped DB**. "Connection failed" **does not prove a security policy is properly enforcing**.

A negative test must capture:

- Exact source/destination/port from the **specific subnet/identity under test**.
- **Effective route** output and actual source/destination addresses.
- **Deny event/policy ID** or equivalent enforcement evidence at the target boundary.
- A **positive control** proving the target app/service is up and valid routes work.
- Timestamp/region and test conditions, preventing outages from being mistaken for "security passed."

### 18.2. Do not test by triggering widespread outages

Never delete production default routes, crash NVAs, or inject bogus BGP routes just to prove defenses work. Use **provider reachability analyzers, policy simulations, staging, change previews, and historical incident logs** before scheduled failover drills.

## 19. Troubleshooting: routes exist yet connectivity still fails

| Symptom | Causes to consider | First verification steps |
|---|---|---|
| APP cannot reach DB in same VPC/VNet | SGs/NSGs, subnet ACLs, local route override, host firewall, DB listener | Effective routes + packet/flow logs + policies |
| APP gets DB reply yet connection times out | Return path/NVA symmetry, NAT, stateful session | Bidirectional forward/return paths and firewall logs |
| On-prem to cloud works one-way | Cloud routes, VPN/BGP prefix import, on-prem routes/ACLs | Effective routes at both ends + session evidence |
| Private DB subnet fails calling external service | Missing egress route, NAT, DNS/private endpoint | DNS, default/specific routes, firewall/endpoints |
| Unexpected Internet egress IP | Route association changed or different gateway/NAT | Route audit, NAT/egress logs, public source IP |
| One subnet takes different path than peers | Different association/UDR/policy or region/zone | Compare effective routes per subnet/NIC |
| VPN tunnel UP yet resources unreachable | BGP/propagation/route targets missing or firewall | Prefix tables, return paths, SGs/NSGs |
| Route blackhole | Next-hop attachment/NVA/endpoint deleted or inactive | Route state, resource health, deployment history |
| Only IPv6 connects unexpectedly | Different `::/0`, public IPv6, DNS AAAA | IPv6 route/policy/flow logs |
| Central firewall sees zero flows | Local bypass, sampling, log policy, upstream fail | Route/inspection path + telemetry coverage |
| Peering A↔B works, A↔C via B fails | Lacks transitive routing per architecture/provider | Peering limits, transit design, per-domain routes |
| App uses public IP despite private path | Split DNS/view/private endpoint mapping wrong | DNS answers, resolved IP, effective route |
| Surge of 502/504 after failover | NVA capacity, NAT, session state, routing asymmetry | Proxy timing, NVA logs, source IPs, path tests |

### 19.1. Seven-step investigation workflow

1. **Identify the flow:** source workload, source subnet, destination IP/port, protocol, and timestamp.
2. **Determine post-DNS IP:** which private/public IPv4/IPv6 does the name resolve to; is split DNS involved?
3. **Check source effective routes:** selected prefix, target, route-table association, propagated/policy routes.
4. **Check intermediate hops:** peering/transit/VPN/NVAs, route domains, and firewalls/NAT.
5. **Check return path:** destination effective routes and policies back to source, especially across stateful appliances.
6. **Verify enforcement:** SGs/NSGs/ACLs, host firewalls, application auth, cloud flow/session logs.
7. **Verify under control:** positive/negative tests; document root cause, scope, edits, rollback, and post-fix telemetry.

Never switch entire SGs/firewalls to **Any–Any** merely to test "whether it is a route or firewall issue"; that creates real exposure and rarely isolates root causes cleanly.

## 20. Monitoring, change management, and incident response

### 20.1. Events to alert on

| Signal | Security rationale | Context to include |
|---|---|---|
| **`0.0.0.0/0` or `::/0` next-hop changed** | Can redirect all egress traffic | Subnet/route domain, actor, approved target |
| **Route table association changed** | Can open or sever reachability for an entire subnet | Old/new tables, affected subnets, change ticket |
| **New route to DATA/MGMT CIDR** | Risk of route leak or unintended reachability | Source network/attachment, prefix, policy |
| **Transit attachment/propagation changed** | Alters reachability across VPCs/VNets/tenants | Hub table, associated/propagated attachments |
| **NVA/managed firewall unhealthy** | Risks blackholes or bypass fail-open | HA group, fallback mode, impacted flows |
| **Firewall sessions drop abruptly** | Traffic may have shifted to a bypass path | Egress/inspection paths and logging coverage |
| **Public IP/NAT source changed** | Egress policy or subnet route may have shifted | Affected workloads/partner allowlists |
| **Anomalous BGP learned prefix** | May import default or overly broad prefixes | Neighbor, route origin, accepted/denied |
| **Cloud IAM route-edit permissions altered** | Someone gained power to move network boundaries | Role/principal, approvals, audit |
| **Unplanned IPv6 route/SG change** | IPv6 path may bypass IPv4 inspection | IPv6 subnet, `::/0`, endpoints, and AAAA |

### 20.2. Routing incident record

~~~text
Case ID / severity:
UTC time window:
Affected cloud account/project/subscription:
Virtual network and subnet(s):
Source identity/IP:
Destination identity/IP/port:
Expected route and security enforcement:
Observed effective route and next hop:
All intermediate transit/peering/VPN/NVA domains:
Return path and NAT identity:
Firewall/SG/NSG policy IDs:
Cloud audit actor/action/config revision:
Flow logs, gateway logs, app result:
Changes applied / rollback:
Positive & negative tests:
Residual risk, owner, follow-up:
~~~

Logs may contain sensitive IPs, workload details, usernames, domains, and network architecture. Safeguard evidence via **least privilege, retention, timezone-aware timestamps, provenance, and redaction of unneeded data**. Never paste credentials/tokens or private keys into tickets while troubleshooting routing.

## 21. Common misunderstandings

1. **"Two different subnets are automatically isolated."** Local/system routes may connect them; check firewalls and identity.
2. **"A route table is a firewall."** Routes only determine paths, never granting or denying access permissions.
3. **"A private subnet cannot contact the Internet."** Outbound paths can exist via NAT, firewalls, proxies, or service endpoints.
4. **"`0.0.0.0/0` automatically creates a public IP."** Default routes do not allocate public addresses.
5. **"Having a route to DB means permission to use DB."** SGs/NSGs/ACLs, host firewalls, and DB authentication still apply.
6. **"Firewall allow means packets definitely reach destination."** Missing routes, dead next hops, or broken return paths still stop traffic.
7. **"Checking APP's route alone suffices."** Return routes, transit domains, NAT, and stateful firewalls can break connections.
8. **"Every cloud uses one route table per subnet like AWS."** AWS, Azure, and GCP use distinct scoping models.
9. **"Peering automatically transits third networks."** Check transitivity limits and use hubs where required.
10. **"VPN tunnel UP means prefixes are reachable."** Verify route propagation, security policies, and data plane.
11. **"An NVA having an IP means it forwards packets."** IP forwarding, routes, firewalls, symmetry, and HA must all align.
12. **"Local routes always pass through central firewalls."** Not necessarily; cloud fabric may forward directly.
13. **"Routing APP → NVA suffices for stateful inspection."** Return traffic might travel directly DB → APP.
14. **"NAT is a complete security boundary."** NAT does not replace firewalls and application authentication.
15. **"SG/NSG allowing `10.40.0.0/16` is least privilege because it's private."** A VPC/VNet can host multiple roles/tenants.
16. **"Empty VPC Flow Logs prove no traffic occurred."** Check sensor placement, sampling, and logging coverage.
17. **"Secure IPv4 egress means IPv6 is secure too."** `::/0`, public IPv6 endpoints, and IPv6 firewalls need separate checks.
18. **"Successful DNS resolution proves routing works."** DNS can succeed even when packets to the resolved IP cannot route.
19. **"No Internet default route means a subnet is totally isolated."** Local/specific routes to other networks may still exist.
20. **"Route edits skip security review because SGs didn't change."** Changing next hops/associations can bypass every inspection control.
21. **"IaC apply succeeded means traffic is right."** Effective routes, next-hop health, NAT, firewalls, and return paths still matter.
22. **"A route change caused timeouts so open the firewall Any–Any."** Collect layer-specific evidence to make scoped fixes with rollback.

## 22. Practice exercises and hints

### Exercise 1 — Can two subnets talk?

VPC `10.40.0.0/16` contains APP **10.40.20.0/24** and DB **10.40.30.0/24**. Local routes allow intra-VPC forwarding; DB SG accepts TCP 5432 only from the APP role.

**Question:** can a VM in a USER subnet inside the same VPC access the DB purely because a local route exists?

**Hint:** not automatically. Local routes establish reachability, while DB SGs and other policies restrict callers; prove via negative tests showing denial at the enforcement point.

### Exercise 2 — Which prefix wins?

An effective route table contains **10.40.0.0/16 → local**, **10.40.30.0/24 → inspection NVA**, and **0.0.0.0/0 → NAT**. Which route will traffic destined for `10.40.30.25` select?

**Hint:** if the `/24` route is supported by the provider and active, the more specific **/24** wins. However, verify provider support for internal route steering and return paths rather than relying on prefix math alone.

### Exercise 3 — APP reaches Internet yet firewall sees zero logs

The application gets HTTP 200 from an external API, while the expected egress firewall records no flows. Operations wants to declare the system healthy.

**Hint:** insufficient. Inspect effective default routes, subnet associations, NAT/public source IPs, IPv6, alternate egress, firewall log coverage, and cloud audits. App success does not prove traffic took the security path.

### Exercise 4 — Adding an NVA creates an asymmetric path

APP routes through an NVA to DB, yet DB replies directly to APP. Why can connections fail?

**Hint:** a stateful NVA may miss replies and fail to track valid connection state; design return-path symmetry or approved SNAT and test both forward and reverse flows.

### Exercise 5 — Route leak over hybrid connectivity

On-premises advertises **0.0.0.0/0** over BGP instead of just **172.20.0.0/16**. What must be checked?

**Hint:** route import filters/priorities and effective routes, Internet egress paths, NAT/firewalls, on-prem dependencies, rollback, and logging. Never accept default routes unless forced tunneling is explicitly approved.

### Exercise 6 — Dual-stack

APP uses IPv4 default via an egress firewall, yet IPv6 **::/0** points to a different gateway. An external API publishes a DNS AAAA record. Question: can the system bypass the IPv4 inspection path?

**Hint:** yes, depending on resolver results and client IP selection; inspect IPv6 routes, public IPv6s, firewall/NVA policies, DNS AAAA, and IPv6 flow logs.

### Exercise 7 — Threat → control → evidence map

Design a cloud network with **EDGE, APP, DB, MGMT**, **on-premises via VPN/transit**, and centralized Internet egress. Build a table detailing:

- Effective routes at every subnet/network and **return paths**.
- **Permitted flows** by user/service identity and flows that must be denied.
- IAM permissions controlling route creation, association edits, or BGP prefix imports.
- Inspection points observing **east–west and north–south**.
- Behavior when the **NVA fails**, ensuring no unapproved policy bypass.
- Positive/negative/failover tests and logs proving the exact paths.

**Hint:** start from the flow matrix and trust boundaries, verify provider-specific route scopes, and assemble hop-by-hop evidence via route inspection, firewall logs, and app tests.

## 23. Short pre-approval design checklist

| Question | Expected evidence |
|---|---|
| Is IPAM/CIDR non-overlapping across VPCs/VNets, on-prem, and partners? | CIDR inventory and peering/VPN review |
| Which effective routes apply to each subnet/workload? | Associations/scopes and provider output |
| Are local/system routes and override limits properly understood? | Provider-specific topology/validation |
| Do IPv4 and IPv6 default egress align with security policy? | `0.0.0.0/0`, `::/0`, NAT/NVA/IGW, and firewalls |
| Is APP → DB protected by identity/SG/NSG and DB auth? | Positive/negative connection tests |
| Does east–west traffic actually traverse the NVA when required? | Route selection, NVA session logs, flow evidence |
| Do return paths stay symmetric without dropping stateful flows? | Reverse effective routes, NAT/session correlation |
| Do transit/peering/VPNs enforce prefix import/export filters? | Attachment/route-table/BGP policy audit |
| Are direct-origin/public endpoint/secondary NIC bypasses blocked? | Network asset inventory and negative tests |
| Do private/public DNS answers align with intended routes? | DNS answers, private endpoints, and route lookups |
| Are SGs/NSGs/NACLs/firewalls least-privilege without Any–Any? | Effective policy reviews and deny logs |
| Have NVA and next-hop targets passed HA/failover testing? | Health/failure simulations and rollback |
| Does policy-as-code block route drift and wrong default routes? | IaC reviews/checks, alerts, and control-plane audits |
| Can cloud flow, firewall, NAT, and app logs be correlated? | Timestamps, workload/flow IDs, source/dest mappings |
| Does the change carry an owner, maintenance window, and rollback? | Ticket, architecture diff, test report |

## 24. Summary

**Route tables and inter-subnet routing** let the cloud decide packet paths using **local/system routes, user-defined routes, dynamic propagation, next hops, and routing domains**. Within the same VPC/VNet, subnets can exchange traffic over internal routes; **smooth routing does not mean access is permitted**. Real security rests on **security groups/NSGs, firewalls/NVAs, subnet ACLs, application authentication, IAM, and observability**.

When expanding across **peering, transit hubs, VPN/on-premises, or IPv6**, inspect **source routes, all intermediate hops, return paths, and policies at every trust boundary**. Poor designs invite **route leaks, inspection bypasses, asymmetric routing, blackholes, or unintended egress shifts**. Route models differ across AWS, Azure, and GCP; never apply a single route-table association pattern uniformly across all platforms.

A secure **SECURITY_NETWORK_SECURITY** architecture must prove via **effective routing, flow/firewall/NAT logs, control-plane audits, and positive/negative tests** that **legitimate business flows take approved paths**, **unauthorized zones remain blocked at exact enforcement points**, and **route/next-hop changes are governed, monitored, resilient, and free of control bypasses**.
