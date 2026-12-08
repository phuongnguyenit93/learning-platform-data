# Connecting Multiple VPCs in the Same Region

## 1. Problem Statement and Learning Outcomes

Each **Virtual Private Cloud (VPC)** on Alibaba Cloud is an isolated private network domain. Two applications with private IP addresses in different VPCs, even within the same Region and the same account, **do not communicate with each other via private IPs by default**. To connect them, architects must choose an appropriate interconnect mechanism, plan non-overlapping addressing, configure bidirectional routing, and set up traffic control layers.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning accounts, permissions, VPCs, ECS, OSS, and databases through containers, serverless, events, monitoring, and cost management. A real-world architecture may use separate VPCs for frontend/backend, shared services, data, and sandboxes. This lesson focuses on **connecting multiple VPCs within a single Region**, laying the groundwork for hybrid and inter-region network designs in subsequent lessons.

After this lesson, you will be able to:

- Explain why two VPCs in the same Region remain isolated; distinguish Region, Zone, VPC, vSwitch, route table, security group, and network ACL.
- Compare **VPC Peering Connection**, **Cloud Enterprise Network (CEN) with Transit Router (TR)**, and **PrivateLink** by scope, routing, scalability, and cost.
- Plan non-overlapping CIDRs; trace the forward and return paths of packets.
- Connect two VPCs using VPC Peering and multiple VPCs using an Enterprise Edition Transit Router in the same Region.
- Design TR route tables, **route table association**, **route propagation**, and **route synchronization** to prevent unintended connectivity.
- Diagnose connectivity failures using route tables, SGs/NACLs, Reachability Analyzer, and traffic observation.
- Propose a scalable, secure, and cost-effective architecture for systems spanning multiple application groups.

**Scope:** all VPCs in the examples are in the **same Region**. Inter-region connectivity requires additional design and is not implied merely because VPCs belong to the same CEN.

## 2. Network Concepts to Distinguish

| Concept | Meaning | Impact on Multi-VPC Connectivity |
| --- | --- | --- |
| **Region** | Geographic deployment area | This lesson assumes a single Region; services and pricing still depend on the specific Region |
| **Availability Zone (AZ)** | Infrastructure zone within a Region | Choose multiple AZs to reduce single-AZ failure risk |
| **VPC** | Independent virtual network with its own IPv4 CIDR block | Requires an interconnect when resources in two VPCs communicate via private IP |
| **vSwitch** | Subnet placed in one AZ inside a VPC | Associated with a route table; hosts ECS/ENI/endpoints |
| **Route table** | Set of routes selecting the next hop for packets | Must have a route to the peer VPC **and** a return route |
| **Security group (SG)** | Traffic filter at the instance/ENI level depending on service | Specifies allowed source, destination, protocol, and ports |
| **Network ACL (NACL)** | Traffic filter at the vSwitch level | Stateless; requires rules for both outbound and return traffic |
| **Peering connection** | Private link between a pair of VPCs | No transitive routing (*non-transitive*) |
| **CEN / Transit Router** | Model connecting network instances through a central router | Supports many VPCs; provides centralized route table policies |
| **PrivateLink** | Exposes/consumes a single service via a private endpoint | Suitable for sharing specific APIs/services without connecting full VPC CIDRs |

Private connectivity does not mean all ports are open. **Routing determines where packets go**, whereas **SGs/NACLs, host firewalls, and application permissions** determine whether traffic is processed.

For example, an ECS instance in an application VPC calls RDS via the private address of an RDS instance in another VPC. Before the DB connection succeeds, at minimum: RDS must support connectivity from the source VPC and provide an appropriate endpoint; bidirectional routes must be valid; network controls must allow the DB port; DB access permissions must be correct; and the DB domain name/address must resolve to a reachable target.

## 3. Comparing Three Connectivity Approaches

| Criterion | **VPC Peering** | **CEN Enterprise Edition TR** | **PrivateLink** |
| --- | --- | --- | --- |
| Purpose | Private IP connectivity between **two VPCs** | Connect **multiple VPCs** via a shared routing hub | Allow clients to call **one service** via an endpoint |
| Number of connections | Each VPC pair needs a peering link for direct communication | Each VPC attaches to the TR; route policies decide who sees whom | Each service has an endpoint service and corresponding endpoints |
| Transitive routing | **No** | Can route through TR per route tables and policies | Does not provide full-network transit |
| Route management | Routes on both VPC route tables | TR route tables + association/propagation + VPC routes | DNS/endpoints, service policies, SGs |
| Cross-account support | Yes, requires accepter approval | Yes, requires authorization from the VPC-owning account | Yes, via endpoint connection allowance mechanisms |
| Isolation between groups | Managed per pair and per route | Multiple TR route tables for segmentation | Isolated at the exposed service level |
| Intra-region cost | Per current documentation: **no intra-region peering fee** | **VPC connection and data forwarding fees** | Endpoint/service fees; check current pricing |
| Typical choice | 2 VPCs needing simple internal exchange | Many VPCs, multiple accounts, centralized network policies | Only needing access to a shared API across VPCs |

**Quick rule of thumb:** two VPCs with clear needs and simple routes can use Peering; three or more VPCs, multiple operating teams, or centralized segmentation requirements warrant evaluating CEN Enterprise Edition TR; exposing a single backend API to many consumers can leverage PrivateLink.

CEN does not automatically create Zero Trust security; Peering does not automatically open all ports; PrivateLink applies only when the service type and product support endpoints.

## 4. Designing IP Addressing Before Deployment

**Overlapping CIDRs** are a foundational error that prevents connectivity or makes routes unresolvable. Two VPCs can exist independently with identical CIDRs, but if direct routing between them is needed, they must use **non-overlapping** address blocks. Being in the same Region does not resolve CIDR conflicts.

Example e-commerce system in the Singapore Region (`ap-southeast-1`), **values are for learning only**:

| VPC | Purpose | VPC CIDR | vSwitch AZ A | vSwitch AZ B |
| --- | --- | --- | --- | --- |
| `vpc-app` | ECS/ACK for APIs | `10.10.0.0/16` | `10.10.1.0/24` | `10.10.2.0/24` |
| `vpc-data` | Transaction storage services | `10.20.0.0/16` | `10.20.1.0/24` | `10.20.2.0/24` |
| `vpc-shared` | DNS, monitoring, shared services | `10.30.0.0/16` | `10.30.1.0/24` | `10.30.2.0/24` |
| `vpc-dev` | Labs and CI testing | `10.40.0.0/16` | `10.40.1.0/24` | `10.40.2.0/24` |

**Note:** AZ A/B only denote two distinct AZs that support the product in the selected Region, **not actual AZ names**. When creating an Enterprise Edition TR, select vSwitches in supported AZs and leave enough free IP addresses for TR ENIs.

When planning addressing for a real project:

1. Inventory existing VPCs, subnets/vSwitches, on-premises networks, VPNs, leased lines, and partner CIDRs.
2. Reserve non-overlapping CIDR blocks for each environment with room for expansion.
3. Allocate sufficient space for vSwitches, ACK pod/service CIDRs, node IPs, endpoints, and growth.
4. Check existing routes such as `0.0.0.0/0`, NAT routes, peering routes, and CEN routes before adding new ones.
5. Document CIDR owners, Regions, accounts, and purposes for architecture review.

Private IPv4 ranges per RFC 1918 include `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16`. When certain **default advanced settings** of Enterprise Edition TR are enabled, CEN may add three broad routes for these ranges to VPC route tables. You must check interactions with VPN/on-premises or existing routes. If destination routes conflict, configure manually or adjust the design. **Do not assume the TR only adds exact routes to each peer VPC.**

If two VPCs already have overlapping CIDRs, prioritize **re-addressing or migrating** one VPC. In some cases a VPC NAT Gateway can translate addresses, but NAT adds cost, changes source IP visibility, and is not equivalent to direct routing; it requires a separate design.

## 5. Pattern 1: VPC Peering for Pairwise Connectivity

**VPC Peering Connection** enables resources in two VPCs to communicate using private IPs without an internet gateway. Peering supports **same-account** or **cross-account**, same-region or inter-region connections. This lesson uses **same-region** only.

~~~mermaid
flowchart LR
    subgraph A["VPC app: 10.10.0.0/16"]
      EA["ECS app: 10.10.1.10"]
    end
    subgraph B["VPC data: 10.20.0.0/16"]
      EB["ECS test DB: 10.20.1.20"]
    end
    EA --> RA["VPC app route table"]
    RA --> P["Peering connection"]
    P --> RB["VPC data route table"]
    RB --> EB
    EB -. "Return path via reverse route" .-> EA
~~~

### 5.1. Prerequisites

- Both VPCs exist in the **same Region** and have non-overlapping CIDRs.
- Appropriate RAM permissions to create peering connections and manage route tables. For cross-account connections, the accepter VPC owner must **Accept** the connection request.
- Identify the vSwitches hosting the communicating resources along with the route tables bound to each vSwitch.
- Design SGs, NACLs, and host firewalls with **specific source CIDRs/ports**, avoiding `0.0.0.0/0` unless needed.
- If using for the first time, check **Cloud Data Transfer (CDT)** activation requirements or current console product conditions.

### 5.2. Console Deployment Steps

1. Open **VPC Console → VPC Peering Connection** and select the Region.
2. Click **Create VPC Peering Connection**; specify the requester VPC (`vpc-app`) and accepter VPC (`vpc-data`).
3. If same-account, the request is accepted automatically. If cross-account, the accepter VPC owner must **Accept** the request.
4. Add **bidirectional routes** on the exact route tables bound to the vSwitches containing source and destination; if the console offers automatic route addition, verify the actual result.
5. Configure SGs/NACLs for business traffic.
6. Test TCP/ICMP from the source ECS and in reverse; use **Reachability Analyzer** when supported.

Example route table:

| Route Table | Destination CIDR | Next Hop | Reason |
| --- | --- | --- | --- |
| App vSwitch route table | `10.20.0.0/16` | Peering `pcx-app-data` | App to data |
| Data vSwitch route table | `10.10.0.0/16` | Same peering `pcx-app-data` | Data replies to app |

The name `pcx-app-data` here is an **illustrative alias**, not a real resource ID. Inspect the specific route table bound to each vSwitch containing source/destination resources; routes placed in an unused route table will not carry traffic.

### 5.3. Peering Is Non-Transitive

~~~mermaid
flowchart LR
    A["VPC A"] <-->|Peering A-B| B["VPC B"]
    B <-->|Peering B-C| C["VPC C"]
    A -.- X["No transit route A → C via B"]
    X -.- C
~~~

If VPC A peers with B and B peers with C, **A cannot use B as a router to reach C** across those two peering connections. For A and C to communicate directly, you must create an A–C peering connection with bidirectional routes, or choose a suitable CEN architecture.

With `n` VPCs requiring full pairwise connectivity, the maximum number of peering connections is:

\[
  N_{\text{peering}} = \frac{n(n-1)}{2}
\]

For example, 5 VPCs in a full mesh require **10 peering connections**, plus many route tables to manage. Peering is simple for two VPCs but quickly increases operational overhead as the network grows.

## 6. Pattern 2: CEN Enterprise Edition Transit Router

**Cloud Enterprise Network (CEN)** connects **network instances**. Within each CEN instance, a Region has **one Transit Router**; VPCs that need to communicate through the same TR must have connections (**attachments / VPC connections**) to that TR. Within the same Region, they use **intra-region connections**; **no inter-region connection or inter-region bandwidth plan is needed**.

Alibaba Cloud offers **Basic Edition** and **Enterprise Edition** TRs. Enterprise Edition is the recommended model for new designs; Basic Edition is legacy and is no longer available for new purchases in most Regions outside supported CCN Regions. Some routing behaviors differ between the two editions; the following sections cover **Enterprise Edition TR**.

~~~mermaid
flowchart TB
    subgraph R["Same Region – CEN instance cen-company"]
      TR["Enterprise Edition Transit Router"]
      A["VPC app: 10.10.0.0/16"] <-->|Attachment app| TR
      D["VPC data: 10.20.0.0/16"] <-->|Attachment data| TR
      S["VPC shared: 10.30.0.0/16"] <-->|Attachment shared| TR
      DEV["VPC dev: 10.40.0.0/16"] <-->|Attachment dev| TR
    end
~~~

Four attachments **do not mean all four VPCs are automatically allowed to access every other VPC**. Reachability depends on TR route table association, propagation, routes from VPC to TR, SGs, NACLs, and application policies.

### 6.1. Three Routing Elements of CEN TR

**(a) Attachment — connecting a VPC to a TR.** Enterprise Edition TR places ENIs in supported vSwitches within the VPC. In multi-AZ Regions, you are typically required to select **at least two vSwitches in two different AZs** supported by the TR with available IPs; this configuration supports recovery from an AZ failure.

**(b) Route table association — selecting the route table for inbound traffic.** An attachment associates with **one** TR route table. When a packet arrives at the TR from that attachment, the TR uses the associated route table to determine the next hop.

**(c) Route propagation — populating routes into a TR route table.** An attachment can advertise its VPC routes into TR route tables. A route table forwards to a destination only if it contains a matching route (learned or static).

~~~text
Source ECS in VPC A
  ↓ (VPC A route table: dest VPC B → TR)
Attachment A / ENI
  ↓ (Association decides which TR route table to look up)
Transit Router route table
  ↓ (Finds propagated or static route to attachment B)
Attachment B / ENI
  ↓ (VPC B / vSwitch / SG / NACL)
Destination ECS in VPC B

Reply from B to A: requires valid routes and policies in the reverse direction.
~~~

**Association is not the same as propagation.** An attachment associates with route table X to **read routes when sending traffic into the TR**, yet it can propagate its own CIDR into one or more other route tables. Separating these two operations enables network segmentation.

### 6.2. Route Synchronization and VPC Routes

A common mistake is that **the TR has learned VPC B's CIDR**, yet ECS instances in VPC A fail to send packets to the TR because VPC A's route table lacks the next hop. With Enterprise Edition TR:

- When creating a VPC connection, depending on **advanced settings**, the system may automatically add **three broad RFC 1918 routes** pointing to the TR in the VPC route tables. These routes do not replace route conflict checks.
- When **Route Synchronization** is enabled, routes from the TR route table are synchronized down to VPC route tables via supported mechanisms. This feature is **not enabled by default** simply because you created an attachment.
- If neither mechanism is used, create the required VPC routes **manually** with specific destinations and the corresponding VPC connection/TR as the next hop.
- Route synchronization consumes route quotas; disabling it can **withdraw synchronized routes**, disrupting network paths.

| Operation | Where It Applies | Question It Answers |
| --- | --- | --- |
| **TR route propagation** | From VPC attachment into a TR route table | Does the TR know the destination network address? |
| **TR route table association** | Which TR route table an attachment uses | Which route table will a packet entering the TR consult? |
| **VPC route / route synchronization** | Routes from sources inside the VPC toward the TR | Do packets from ECS reach the TR in the first place? |

Do not lump these concepts into a single "enable CEN" step. When troubleshooting, inspect each route table along the **specific path**.

## 7. CEN Hands-On: Connecting Three VPCs in the Same Region

Suppose only three VPCs—`vpc-app`, `vpc-data`, and `vpc-shared`—need to communicate over private IPs. The environment is a **lab with test accounts and resources**, in a Region supporting Enterprise Edition TR.

### 7.1. Prerequisites

1. Three existing VPCs with **non-overlapping** CIDRs (`10.10.0.0/16`, `10.20.0.0/16`, `10.30.0.0/16`).
2. Each VPC has vSwitches in AZs supported by the TR; in multi-AZ Regions, prefer two AZs with free IPs for TR ENIs.
3. Sufficient RAM permissions to create CEN, TR, VPC connections, and configure routes. In multi-account setups, obtain authorization from the VPC owners.
4. Defined endpoints/ports for testing (e.g., app ECS → mock DB ECS over TCP 3306); do not test against unapproved live databases.
5. Known default routes, peering connections, and VPNs to avoid conflicts.

### 7.2. Create CEN and TR

1. Open the **CEN Console**, select **Create CEN Instance**, and name it `cen-company-lab`.
2. Inside the CEN instance, select **Create Transit Router** in the Region hosting the three VPCs.
3. Choose **Enterprise Edition** when supported by the Region; record the TR ID and Region.
4. Verify that the TR status is active/ready before attaching VPCs.

### 7.3. Create VPC Connections

1. Open TR details and select **Create Connection → Intra-region Connection**.
2. Choose type **VPC**, select `vpc-app`, and set an attachment name such as `app-attach`.
3. Choose vSwitches in supported AZs with sufficient IPs. Verify the billing account if a **payer** option is present.
4. For a full-connectivity lab, you may keep **association with the default TR route table** and **propagation to the default table** for simplicity; check the **auto-add routes to VPC** option because it may create three RFC 1918 routes.
5. Repeat for `vpc-data` and `vpc-shared`; check **Intra-region Connections** to verify all three connections are active.
6. Go to **TR route tables → route entries** to confirm the three VPC CIDRs are learned. Check each VPC's route table to confirm routes to peer CIDRs have the TR as next hop.

**Do not follow lab full-connectivity shortcuts directly on production.** The default route table suffices for a lab but can give every attachment routes to every other attachment. Real environments should configure route tables/propagation on the principle that **only permitted flows have routes**, then enforce further controls in SGs/NACLs and applications.

### 7.4. Verify Network Layers

| Check | Location | Expected Result |
| --- | --- | --- |
| Attachments A/B/C | TR → Intra-region Connections | All three connections active |
| TR association | TR route table | Each attachment bound to the expected table |
| TR propagation / route entry | TR route table | Three VPC CIDRs present in needed tables, no overlap/conflict |
| Routes from VPC A | Route table of ECS A's vSwitch | Routes to `10.20.0.0/16` and `10.30.0.0/16` via TR |
| Routes from VPC B | Route table of ECS B's vSwitch | Return route to `10.10.0.0/16` |
| SGs and NACLs | ECS/vSwitch on each side | Allow expected traffic and return direction |
| Connectivity test | ECS A → ECS B | TCP connection succeeds on the business port |

If the lab used **automatic advanced settings**, VPC routes may appear as broad RFC 1918 prefixes instead of specific CIDRs. When verifying, evaluate **actual routes matching the destination and next hop**, rather than assuming the route must literally use `/16` notation.

## 8. Traffic Segmentation Using TR Route Tables

In multi-account models, successful connectivity **does not mean every network should cross-access every other network**. A common pattern is *hub-and-spoke*: `vpc-app`, `vpc-data`, and `vpc-dev` are spokes; `vpc-shared` holds approved DNS, monitoring, or inspection services.

Example objectives:

- `app` needs to reach `data` on designated application ports and use certain services in `shared`.
- `dev` only needs certain `shared` services and must **not** have a network path to production `data`.
- `data` only replies to valid flows from `app` and does not allow access from the test spoke.

~~~mermaid
flowchart TB
    A["Attachment app"] --> TA["TR route table: rt-app"]
    D["Attachment data"] --> TD["TR route table: rt-data"]
    S["Attachment shared"] --> TS["TR route table: rt-shared"]
    DEV["Attachment dev"] --> TV["TR route table: rt-dev"]
    TA -. "Allowed routes" .-> D
    TA -. "Allowed routes" .-> S
    TD -. "Allowed return path" .-> A
    TV -. "Shared routes only" .-> S
    TV -.- X["Does not learn data-prod routes"]
~~~

**Target** matrix, implemented via association + propagation/static routes on **specific tables**:

| Source → Destination | App | Data | Shared | Dev |
| --- | ---: | ---: | ---: | ---: |
| **App** | Internal | Yes | Yes | No |
| **Data** | Yes, for valid return flows | Internal | Yes if needed | No |
| **Shared** | Yes per service | Yes if needed | Internal | Yes per service |
| **Dev** | No | No | Yes | Internal |

**Technical note:** route tables only restrict routing reachability and are **unaware of session state**. If a B→A route exists for replies, purely at the routing layer B can also initiate packets toward A. Use SGs (stateful), NACLs (stateless), firewalls, or service policies to enforce access direction and ports.

**Implementation procedure:**

1. Create TR route tables for each security domain or group sharing the same connectivity permissions.
2. **Associate** each group's attachment with the route table that traffic **originating from** that group will consult.
3. Configure **propagation** or static routes into each table only for necessary destinations, including return routes.
4. Configure appropriate VPC-to-TR routes; if using route synchronization, confirm routes sync from the intended TR route table.
5. Configure SGs/NACLs with minimal sources and ports; run both **positive** and **negative** tests against the matrix.

In large enterprises, an **inspection VPC** and Cloud Firewall can be deployed, but forward and return paths must be designed to avoid asymmetry and ensure HA at the inspection point. Simply placing a firewall in the shared VPC does not guarantee all traffic passes through it.

## 9. Connecting Cross-Account VPCs in the Same Region

An organization using **Resource Directory** may have separate member accounts for production, development, security, and a network hub. Cross-account connectivity supports Peering or CEN, but administrative permissions must be separated from data access permissions.

**Cross-account VPC Peering:**

1. The requester VPC's account creates a peering connection pointing to the accepter account/VPC.
2. The accepter VPC owner **Accepts** the request.
3. Each side configures routes on the route tables it owns.
4. Both sides verify SGs, NACLs, routes, and service policies.

**Cross-account CEN:**

1. Identify the account owning the **CEN/TR** (typically a network-hub account) and the accounts owning the VPCs.
2. The VPC-owning account **authorizes** the designated account/TR to connect to its VPC via supported Alibaba Cloud mechanisms.
3. From the CEN/TR, create attachments to the authorized VPCs.
4. Configure association, propagation, VPC routes, and traffic controls; authorization alone **does not automatically establish network connectivity**.
5. Confirm which account pays connection/data forwarding fees and establish a change approval process.

RAM permissions to **administer** connectivity (who can attach or edit routes) are distinct from SGs/NACLs and application permissions to **use** connectivity. If a developer has read access to CEN, that does not mean their ECS can connect to a DB; open network paths also do not grant DB accounts or OSS permissions.

Within the same Region, no inter-region connection is needed simply because two VPCs belong to **different accounts**; proper authorization, attachments, and routes are what is required.

## 10. Security: IP Connectivity Does Not Equal Application Access

| Layer | Essential Check | Example |
| --- | --- | --- |
| CEN TR / Peering routes | Routes exist only between permitted groups | `dev` has no route to `data-prod` |
| Source SG | Allow egress to required destination/port | App ECS → TCP 3306 on data-test |
| Destination SG | Allow ingress from valid CIDR/SG per product support | Mock DB ECS allows TCP 3306 from `10.10.1.0/24` |
| Both-side NACLs | Allow both request and response at the vSwitch | Stateless: open appropriate reply ports |
| Host firewall | Does not drop packets after network transit | `firewalld`/`iptables`/Windows Firewall |
| DNS | Internal name resolves to the right private IP in target VPC | `db.internal.example` → `10.20.1.20` |
| TLS and app auth | Encryption, service identity, least-privilege secrets | DB connection over TLS, DB account with minimal privileges |
| RAM/Resource policy | Permissions to access control/OSS/RDS APIs | RAM role calling management APIs; bucket policy for objects |
| Logging and monitoring | Observe traffic and configuration changes | Flow logs, ActionTrail, CloudMonitor, alerts |

**Security groups are stateful**: return traffic for valid connections is permitted by state tracking. **Network ACLs are stateless**: ingress/egress rules must be configured in both directions including reply ports (typically ephemeral ports). When both SG and NACL are present, all required conditions in both must permit the traffic.

For backends using **OSS or RDS**, communication paths may use **dedicated endpoints and policies**. Do not assume every managed service follows the same IP model as ECS. Check the specific product guide: accessing RDS from another VPC may require supported features/endpoints and whitelists or extra configuration; OSS uses regional endpoints and may not require VPC-to-VPC routing like direct ECS communication.

**Test the actual port** rather than relying solely on `ping`: many hosts/SGs block ICMP, and a successful ping does not prove TCP 3306 or HTTPS 443 is open.

## 11. Observation, Path Testing, and Troubleshooting

### 11.1. Testing Connectivity from a Source ECS

Commands on a Linux ECS in a lab—replace placeholder addresses with real target host IPs:

~~~bash
# ICMP is only meaningful if allowed by the target SG/NACL/OS.
ping -c 4 10.20.1.20

# Test the business TCP port on a real listening test service.
# nc must be pre-installed, or use an equivalent tool.
nc -vz -w 3 10.20.1.20 3306

# If testing HTTP(S), a real application endpoint is required.
curl --connect-timeout 5 --max-time 10 -v http://10.30.1.30:8080/health
~~~

PowerShell example on a Windows ECS:

~~~powershell
Test-NetConnection -ComputerName 10.20.1.20 -Port 3306
~~~

The commands above **are not live execution output**; IPs and ports must be replaced for your lab environment. If nothing is listening on port 3306, "connection refused" can prove the network path reaches the host, but it does **not** prove database connectivity works.

### 11.2. Using Reachability Analyzer and Logs

- **Network Intelligence Service (NIS) Reachability Analyzer** analyzes network path configurations, routes, SGs/NACLs, and peering to pinpoint blocks without necessarily sending live traffic.
- For CEN, inspect **Network Topology**, VPC attachment status, **TR route tables**, route conflicts, and **CEN flow logs** if supported by the Region/product.
- For traffic and cost, check **monitoring/metering** metrics on the TR's VPC connections and cross-reference CloudMonitor.
- **ActionTrail** helps trace who modified routes, attachments, or SGs when corresponding configurations and API calls are logged.
- Collect **timestamp, source IP/vSwitch/SG, destination IP/port, VPC/route table ID, attachment ID, and traffic direction** when opening a support ticket.

### 11.3. Outside-In Isolation Runbook

| Symptom | Common Cause | Where to Check |
| --- | --- | --- |
| Peering creation fails | Overlapping CIDRs, missing permissions, cross-account not Accepted | VPC Peering, RAM, accepter account |
| Peering Active but no connectivity | Missing one-way route or route placed in wrong table | Each side's vSwitch route table |
| CEN has two Active attachments but ping fails | Wrong association/propagation, missing VPC→TR route | TR route tables, VPC route tables |
| Some subnets work, others fail | vSwitches use different route tables; partial CIDR overlap | vSwitch bindings, route conflicts |
| Traffic works in one direction only | Missing return route or NACL blocks reply packets | Bidirectional routes, SGs/NACLs, firewalls |
| TCP times out while ICMP works | Port blocked or service not listening | SGs, NACLs, host firewall, service port |
| Breaks after adding peering | Overlapping/prioritized routes between peering and CEN | System/custom routes, route conflicts |
| Cross-account CEN authorized but unreachable | Both VPCs not attached to same CEN/TR, missing routes | CEN instance/Region/TR/attachments |
| Higher latency in one AZ | TR ENI in a different AZ or hairpin path | AZ/vSwitch attached to TR, per-AZ latency |
| Path lost after enabling route sync | Routes added/withdrawn, quota hit, TR route table changed | Route synchronization, quotas, before/after diff |
| Cost rises after adding VPCs | Enterprise Edition TR connection + data forwarding fees | Pricing, metering, payer account |

**Diagnostic conclusion workflow:** confirm the exact `source → destination`, check the source vSwitch route, TR/peering, destination vSwitch, return path, and finally SG/NACL/host/service. A single `timeout` alone is insufficient to blame CEN.

## 12. CEN Route Conflicts and Overlapping CIDRs

Alibaba Cloud may report a **Route Conflict** on a VPC or CEN when:

- Two VPCs have **overlapping CIDRs or vSwitch CIDRs** and are connected to the same CEN.
- A VPC uses both CEN and VPC Peering with **overlapping destination routes** (exact precedence/behavior varies between Basic and Enterprise Edition).
- **Route quotas** are exceeded or the network configuration contains duplicate overlapping prefixes.

Resolution steps:

1. Identify the conflicting route, origin CIDR, and vSwitches using that CIDR.
2. If two VPCs overlap, prioritize redesigning CIDRs or migrating. Do not add an overlapping `/16` route to "override" it.
3. If peering and CEN coexist, inspect **system routes** and **custom routes**, prefix specificity, and edition-specific priority rules.
4. If quotas are exhausted, check CloudMonitor system events or Quota Center; avoid unnecessary route duplication.
5. If using a NAT Gateway, verify one-way/multi-way flows and address translation rules.

Do not mix Peering and CEN for the same network pair without documenting **routing intent**: parallel paths can cause asymmetry and become difficult to debug.

## 13. Availability and Change Operations

### 13.1. Multi-AZ

For Enterprise Edition TR in multi-AZ Regions, Alibaba Cloud requires vSwitches in **two supported AZs** when creating a VPC connection. Each vSwitch consumes an IP for a TR ENI; choose the AZs/vSwitches hosting your workloads to avoid cross-AZ hops that increase latency. Ensure subnets have free IPs and can withstand an AZ power/network outage.

With VPC Peering, application availability still depends on ECS count, databases, load balancers, and AZ placement. Good network connectivity cannot save a system whose instances all reside in one failed AZ.

### 13.2. Safe Change Procedures

- Changing **TR route table association** while route synchronization is enabled alters synchronized routes.
- **Disabling route synchronization** can withdraw all synchronized routes.
- Changing vSwitches of a VPC connection may cause brief interruption; read product warnings.
- Deleting peering/attachments or editing routes in production can sever connectivity between systems.

Before changing: export route configs and dependency maps, approve a maintenance window, prepare a rollback plan, and monitor metrics and connectivity tests from multiple points. After changing: verify **forward** and **return** paths, business TCP checks, metrics/flow logs, and update network documentation.

### 13.3. Ongoing Monitoring

Track connection status, route synchronization, route conflicts, dropped traffic, packet loss, inter-AZ p95/p99 latency, application errors, and network capacity growth. Tag VPCs/attachments by application, environment, account, and owner for cost allocation.

## 14. Cost Models and Selection Guidance

For **intra-region VPC Peering**, current product documentation states **no peering fee** applies regardless of same-account or cross-account usage. However, ECS, endpoints, logs, data transfer, and supporting products may still incur separate charges.

For **Enterprise Edition TR**, intra-region scenarios include at least two fee categories: **connection** and **data forwarding**. Identify the **payer account** when attaching cross-account VPCs. Do not include an **inter-region bandwidth plan** in estimates for a single-Region design.

Reference TCO model (not an official invoice):

~~~text
TCO_network_per_month =
  recurring_connection_fees
  + traffic_forwarding_fees
  + private_endpoint_or_NAT_fees_if_used
  + monitoring_and_log_retention
  + network_inspection_and_operations
~~~

| Requirement Pattern | Option to Evaluate | Trade-offs |
| --- | --- | --- |
| 2 VPCs, 1 traffic flow, cost-sensitive | Peering | Bidirectional routes, non-transitive |
| 5–20 VPCs, multi-account, centralized routes | CEN Enterprise Edition TR | Connection/traffic fees, requires propagation/association governance |
| Many VPCs needing one API from shared | PrivateLink | Check endpoint service support, DNS, pricing, and permissions |
| VPCs with overlapping CIDRs | Re-address/migrate; consider NAT if required | NAT adds complexity and loses IP transparency |
| Centralized inspection required | CEN/TR, security VPC, firewall | Needs symmetric paths, HA, routes, and cost budgeting |

When migrating from Peering to CEN, compare the number of connection pairs, frequency of adding/removing VPCs, isolation needs, traffic volume, and operational effort. Do not count connection rental fees alone: troubleshooting route conflicts also consumes engineering time.

## 15. Case Study: Application, Data, and Shared Platform VPCs

**Hypothetical scenario:** an e-commerce platform in Alibaba Cloud Singapore has:

- `vpc-app`: APIs running on ECS/ACK.
- `vpc-data`: mock data store ECS; DB services provided with appropriate endpoints.
- `vpc-shared`: DNS and monitoring.
- `vpc-dev`: learning/testing environment.

**Requirements:** API needs TCP access to data services; monitoring needs metrics from app/data; dev only uses shared services and must not see production data; the network team manages multiple accounts.

Proposed design:

1. Keep CIDRs non-overlapping: app `10.10.0.0/16`, data `10.20.0.0/16`, shared `10.30.0.0/16`, dev `10.40.0.0/16`.
2. Use **CEN Enterprise Edition TR** in a network-hub account in the same Region, with authorization from member VPCs.
3. Attach each VPC via attachments, select appropriate AZs, and organize TR route tables by security domain.
4. Ensure return routes among app/data/shared while not propagating data routes to the dev TR route table. Do **not** rely solely on the absence of a specific route if broad RFC 1918 routes exist on the VPC; verify next hops/TR tables alongside SGs/NACLs.
5. Data SG opens the DB port only from needed app subnets; shared SG opens only required service ports; maintain host firewalls and DB auth/TLS.
6. Use NIS Reachability Analyzer, TCP tests, and CEN topology/flow logs to prove valid flows work and **dev → data** is blocked.
7. Monitor costs, Route Conflicts, route changes, and response times.

### Acceptance Test Table

| Test | Source | Destination/Port | Expected Result |
| --- | --- | --- | --- |
| A1 | ECS app | Mock DB ECS `10.20.1.20:3306` | Allowed |
| A2 | ECS data | ECS app, health port | Per matrix, new connections may be blocked; A1 return traffic still works |
| A3 | ECS app | Shared metrics `10.30.1.30:8080` | Allowed if service is listening |
| A4 | ECS dev | Mock DB ECS `10.20.1.20:3306` | Blocked |
| A5 | ECS dev | Approved shared metrics | Allowed |
| A6 | ECS app after disabling one lab AZ | Redundant service in another AZ | Operates within defined RTO |

Test results must record **lab environment configuration and evidence**; do not cite latency or success statuses from Alibaba Cloud documentation as real measurements.

## 16. Self-Practice Exercise

Given four VPCs in the same Region:

~~~yaml
# Exercise data, not a direct configuration manifest for Alibaba Cloud.
region: ap-southeast-1
vpcs:
  - { name: app, cidr: 10.11.0.0/16 }
  - { name: data, cidr: 10.12.0.0/16 }
  - { name: shared, cidr: 10.13.0.0/16 }
  - { name: sandbox, cidr: 10.14.0.0/16 }
requirements:
  - app -> data: TCP 3306
  - app -> shared: TCP 443
  - sandbox -> shared: TCP 443
  - sandbox -> data: DENY
~~~

**Tasks:**

1. Draw a **CEN TR** diagram with four attachments and at least two TR route tables. Label associations and propagations.
2. Write the required route tables for the app, data, shared, and sandbox vSwitches; explain return paths and the risk of `10.0.0.0/8` routes.
3. Draft a **test matrix** with source IP, destination IP, TCP port, SG/NACL, and both directions.
4. Suppose `sandbox` and `data` share CIDR `10.14.0.0/16`: explain why direct routing fails and describe two architectural changes to resolve it.
5. If each VPC is in a different account: who authorizes, who creates attachments, and who pays?
6. Compare the number of Peering connections needed for a **4-VPC full mesh** against TR attachments; explain routing and cost.
7. Write a 6–10 step runbook for the issue: "all attachments are Active, yet app cannot reach data."

**Pass criteria:** no CIDR overlap; understands VPC-to-TR, association, propagation, and return routes; specifies SGs/NACLs; isolates sandbox/data properly; knows peering non-transitivity, intra-region pricing, and positive/negative testing.

## 17. Self-Check Questions

**1. Can two VPCs in the same Region ping each other by private IP by default?** No. They require peering or CEN with appropriate routes and network filters.

**2. Why does A peering with B and B peering with C not allow A to reach C?** Peering **does not support transitive routing**; you must create A–C or use a different architecture.

**3. CEN has two attachments up, why can't data still flow?** Check CIDRs, attachments, TR association/propagation, VPC→TR routes, return routes, and SGs/NACLs.

**4. Does TR route propagation automatically add every route to VPC route tables?** No. Propagation into TR differs from VPC routes; route synchronization or auto-add/manual routes are separate mechanisms.

**5. Is opening TCP 443 in the destination VPC's SG enough?** No. You also need routes, return paths, NACL/host firewall rules, a listening service, and application authentication.

**6. Why should CIDRs not overlap?** Routers cannot unambiguously distinguish destinations sharing the same prefix without a NAT strategy or architectural change.

**7. Does connecting two VPCs in the same Region with Enterprise Edition TR cost money?** Yes, connection and data forwarding fees apply. Intra-region peering is currently documented with no peering fee.

**8. Does CEN replace TLS or DB authentication?** No. CEN builds network paths; the application layer still needs permissions, encryption, and auditing.

## 18. Alibaba Cloud Documentation to Verify Before Deployment

The following official sources describe edition-specific steps and limits. Console names, quotas, supported Regions, and pricing may change; verify against your exact account and deployment date.

1. [CEN – Connect VPCs in the same region](https://www.alibabacloud.com/help/en/cen/getting-started/connect-vpcs-in-same-region-with-transit-router): lab connecting VPCs in the same Region via TR.
2. [CEN – Create a VPC connection](https://www.alibabacloud.com/help/en/cen/user-guide/connect-vpcs): ENI/vSwitch, AZs, cross-account, advanced settings, and default routes.
3. [CEN – How transit routers work](https://www.alibabacloud.com/help/en/cen/product-overview/how-transit-routers-work): Enterprise Edition vs. Basic Edition.
4. [CEN – Associated forwarding](https://www.alibabacloud.com/help/en/cen/user-guide/associated-forwarding): attachment association with TR route tables.
5. [CEN – Route synchronization](https://www.alibabacloud.com/help/en/cen/user-guide/route-synchronization): synchronizing routes from TR to network instances, quotas, and caveats.
6. [CEN – Configure route entries for a network instance](https://www.alibabacloud.com/help/en/cen/user-guide/configure-a-route-for-a-network-instance): manual routes for VPC/VBR.
7. [VPC – VPC peering connection](https://www.alibabacloud.com/help/en/vpc/vpc-peer-to-peer-connection): intra-region, cross-account, bidirectional routes, non-transitive behavior, Reachability Analyzer, and pricing.
8. [CEN – Troubleshoot route conflict](https://www.alibabacloud.com/help/en/cen/why-does-a-vpc-route-table-or-cen-prompt-the-route-conflict-error-message): CIDR/peering/CEN conflicts and quotas.
9. [CEN – Why VPCs in different accounts cannot communicate](https://www.alibabacloud.com/help/en/cen/why-do-vpcs-within-different-alibaba-cloud-accounts-fail-to-access-each-other-after-the-required-authorization-is-completed): cross-account authorization.
10. [CEN – FAQ about billing](https://www.alibabacloud.com/help/en/cen/product-overview/billing-rules-faq): connection/data forwarding fees, Basic Edition.
11. [VPC – Access control](https://www.alibabacloud.com/help/en/vpc/access-control): stateful SGs and stateless NACLs.
12. [PrivateLink – Overview](https://www.alibabacloud.com/help/en/privatelink/what-is-a-private-network-connection): service access vs. network connectivity.
13. [CEN – View network instance connections](https://www.alibabacloud.com/help/en/cen/user-guide/view-network-instance-connections): status, monitoring, and route association.

**Key takeaways for the next lesson:** multi-VPC design starts with **non-overlapping addressing**, choosing the **topology**, building **bidirectional routing**, applying **traffic controls**, measuring **reachability**, and tracking **costs**. These principles remain true when adding on-premises networks or inter-Region links, though product specifics and limits must be checked for each scenario.
