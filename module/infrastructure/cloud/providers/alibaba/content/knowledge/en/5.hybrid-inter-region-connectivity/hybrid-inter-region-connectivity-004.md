# Multi-Region and Multi-Account Routing on Alibaba Cloud

## 1. Context and Learning Objectives

In the **Hybrid and Inter-Region Connectivity** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, learners explore how to connect Alibaba Cloud systems across different **regions** and **accounts**. This is the foundation for scaling applications using VPC, ECS, OSS, databases, containers, serverless, and event-driven services while preserving security segmentation, link observability, and cost control.

A real-world application may be distributed as follows:

- A transaction system runs in a production VPC under Account A in Hong Kong.
- A partner service lives in a separate VPC under Account B in Singapore.
- Analytics infrastructure under Account C, also in Singapore, must stay isolated from the transaction system.
- The enterprise data center connects to Alibaba Cloud via VPN or a dedicated circuit.

Each network has its own address space and administrator. The goal is not merely "every network sees every other network," but **routing exact sources and destinations, advertising only necessary networks, and avoiding turning all VPCs into one shared trust zone**.

After this lesson, learners will be able to:

1. Distinguish **region**, **VPC**, **vSwitch**, **Alibaba Cloud account**, and routing boundaries.
2. Choose between **VPC Peering Connection**, **Cloud Enterprise Network (CEN)** with **Transit Router (TR)**, and hybrid options for a given problem.
3. Trace packet forwarding steps across **VPC route tables**, **TR route tables**, **attachments**, and **inter-region connections**.
4. Design **association**, **route propagation**, static routes, and network segmentation by trust level.
5. Analyze prerequisites for connecting **cross-account** VPCs securely, including connection authorization permissions.
6. Plan non-overlapping CIDRs, prevent asymmetric paths, block unauthorized access, and estimate inter-region costs beforehand.
7. Test bidirectional connectivity, troubleshoot routing failures, and write an operational runbook.

This lesson presents design principles and **illustrative** diagrams. Specific Alibaba Cloud features and steps vary by TR type, region, source network, account permissions, and service version; verify official product documentation before deployment.

## 2. Regions, Accounts, and Network Boundaries Are Not Synonymous

### 2.1. Region and Availability Zone

A **Region** is a geographic deployment area for Alibaba Cloud services, typically comprising one or more **Availability Zones (AZ)**. A **VPC** belongs to a specific region; vSwitches live inside the VPC and map to AZs. Expanding from two AZs in one region to two different regions requires inter-region network design.

Example:

| Component | Location | Role |
| --- | --- | --- |
| VPC-HK-PROD | Hong Kong Region | Transaction application |
| VPC-SG-SERVICE | Singapore Region | Partner service API |
| VPC-SG-ANALYTICS | Singapore Region | Data analytics |
| Data center | Enterprise network | Legacy systems |

Being in the **same region** does not mean two VPCs automatically connect. Being in **different regions** does not mean they cannot connect over private IP: inter-region networking can be established using the right products, routes, and policies.

### 2.2. An Alibaba Cloud Account Is an Administrative Boundary

Two VPCs in two different accounts are governed by separate ownership. When one account lets another account connect its VPC, an appropriate **authorization/consent** workflow and RAM permissions for operators are required.

Do not confuse:

- **Configuration permissions:** Who can create connections, attach VPCs, edit route tables, or approve cross-account resources?
- **Forwarding permissions:** Once an attachment exists, which routes are accepted and advertised?
- **Application access permissions:** Once packets route to the destination, do Security Groups, ACLs, firewalls, service authentication, and data policies allow access?

For instance, Account B agreeing to attach `VPC-SG-SERVICE` to a CEN managed by Account A **does not mean every ECS in A can access every port in B**. Both routing and security rules must be managed at each layer.

### 2.3. Control Plane vs. Data Plane

The **Control plane** is where attachments are created, routes declared, links approved, and policies set. The **Data plane** is where actual application packets flow. Attachments and routes can be successfully configured in the control plane while TCP connections still fail due to return paths, SGs, firewalls, or DNS.

Verification model:

~~~mermaid
flowchart TD
    A["Administrators and RAM permissions"] --> B["Configure CEN/TR/Peering/routes"]
    B --> C["Control plane builds forwarding paths"]
    D["Application in source VPC"] --> E["Data plane: VPC route -> attachment -> inter-region -> dest VPC"]
    C -. "Provisions configuration for" .-> E
    E --> F["SG / ACL / firewall / target service"]
    F --> G["Application receives request and sends response"]
~~~

## 3. Choosing a VPC Connectivity Method

Not every architecture needs a large hub network. Select a model based on VPC count, region count, ownership, route sharing needs, and cost.

| Option | Best-Fit Scenario | Key Considerations |
| --- | --- | --- |
| **VPC Peering Connection** | Pairs of VPCs needing direct, relatively simple connectivity | Configure peering and routes on both sides; peering does not automatically transit through a third VPC |
| **CEN with Transit Router** | Many VPCs, multiple regions, multiple accounts, or extending to enterprise networks | Manages attachments and route tables via a central hub; requires association/propagation design and budgeting |
| **VPN Gateway / IPsec-VPN** | Connecting enterprise networks to Alibaba Cloud over encrypted Internet; can serve as backup | Check device compatibility, bandwidth, redundancy, and static or dynamic routing |
| **Express Connect and related links** | Hybrid connectivity over dedicated circuits for performance or policy requirements | Requires circuit/device design, BGP or routing, SLA, redundancy, and cost planning |
| **Application-level connectivity** | Only needing API calls or event ingestion without full IP routing | Can reduce inter-region network requirements; requires authentication and data transfer cost control |

**VPC peering** typically fits when direct paths are needed between only a few VPCs. With many VPCs, building a mesh increases pair counts rapidly. With **n** VPCs requiring full pairwise connectivity, the maximum number of full-mesh links is:

\[
\frac{n(n-1)}{2}
\]

For example, 6 VPCs can require up to 15 direct links. This is why hub models like CEN/TR are considered—though attaching VPCs to a TR does not mean every VPC must see every other VPC.

**Do not assume peering transitivity:** VPC-A peering with VPC-B and VPC-B peering with VPC-C does not allow VPC-A to reach VPC-C through VPC-B. For multi-hop transit through a hub, use a product that supports transitive routing and configure it explicitly.

## 4. CEN and Transit Router: Components of a Multi-Region Architecture

**Cloud Enterprise Network (CEN)** helps organize private connectivity across Alibaba Cloud networks and external networks as supported. **Transit Router (TR)** serves as the central routing hub, typically deployed per region and linked to attached networks.

Key concepts:

| Concept | Purpose |
| --- | --- |
| **CEN instance** | Management scope for an enterprise network spanning regions and attachments |
| **Transit Router** | Central routing transit point within a region |
| **VPC attachment** | Connects a VPC to a TR when VPC type, region, and configuration are supported |
| **Other network attachment** | Connects other supported networks such as VBR, VPN/CCN, or corresponding extensions |
| **Inter-region connection** | Connects TRs across different regions, with bandwidth/billing per service model |
| **TR route table** | Determines forwarding to target prefixes/attachments for packets entering the TR |
| **Association** | Selects the TR route table used to look up traffic arriving from an attachment per supported TR model |
| **Route propagation** | Controls which TR route tables learn/receive routes advertised by an attachment per product mechanisms |
| **VPC route table** | Decides which next hop packets leaving a vSwitch/VPC take, such as to the TR |

Alibaba Cloud distinguishes Transit Router generations/editions, where **Enterprise Edition Transit Router** supports flexible route table management. Steps for creating associations, enabling propagation, and configuring links vary by TR type; do not apply one rigid procedure blindly across all regions.

### 4.1. Two-Region Topology

~~~mermaid
flowchart LR
    subgraph HK["Hong Kong region"]
      V1["VPC-HK-PROD\n10.16.0.0/16"]
      TR1["TR-HK\nRoute tables"]
      V1 <-->|"VPC attachment"| TR1
    end
    subgraph SG["Singapore region"]
      TR2["TR-SG\nRoute tables"]
      V2["VPC-SG-SERVICE\n10.24.0.0/16"]
      V3["VPC-SG-ANALYTICS\n10.32.0.0/16"]
      TR2 <-->|"VPC attachment"| V2
      TR2 <-->|"VPC attachment"| V3
    end
    TR1 <-->|"Inter-region connection"| TR2
~~~

The diagram shows **configurable links**, not confirmation that VPC-HK-PROD, VPC-SG-SERVICE, and VPC-SG-ANALYTICS can exchange arbitrary traffic. That depends on **VPC/TR route tables and security policies**.

### 4.2. Packets Crossing Multiple Route Table Layers

For a source ECS in Hong Kong to call a target ECS in Singapore via CEN/TR, typically you need:

1. A route in the **source VPC** directing off-VPC destination addresses to the TR or product-defined next hop.
2. A route in the source region's TR for the destination network pointing across the **inter-region connection**.
3. A route in the destination region's TR pointing to the **destination VPC attachment**.
4. A route in the destination VPC supporting the **return path** to the source network via the TR.
5. SGs, network ACLs, firewalls, and applications at both ends permitting the flow.

**An existing attachment does not replace route tables.** Even if all components reside in the right regions, missing a single route prevents packets from reaching the destination or returning.

## 5. Reading Routes: Destination, Next Hop, and Precedence

A route table maps **destination prefixes** to **next hops**. Example:

| Destination Prefix | Expected Next Hop | Meaning |
| --- | --- | --- |
| 10.16.0.0/16 | Local route | Internal network of VPC-HK-PROD |
| 10.24.0.0/16 | TR-HK | Traffic to the service VPC in Singapore |
| 10.32.0.0/16 | No route advertised | No direct routing from PROD to ANALYTICS |
| 0.0.0.0/0 | Approved egress next hop if needed | Default route; do not use as a substitute for inter-region routes without explicit design |

These sample routes describe the **intended path**; exact next-hop declarations depend on the interface, route table type, and CEN/TR model.

When multiple routes match an IP, standard IP routing follows **longest prefix match**: the most specific prefix wins. For instance, if both exist:

~~~text
10.24.0.0/16    -> next-hop-A
10.24.20.0/24   -> next-hop-B
~~~

a packet to **10.24.20.25** matches both prefixes and takes the **/24** route by longest prefix match. However, identical prefixes can involve route-type priority, route learning status, and CEN/TR conflict-resolution rules. Do not treat longest prefix match as the sole precedence rule in control-plane route governance.

### 5.1. Separating Routes at VPC and TR

The **VPC route table** is where instances in a vSwitch determine the next hop when sending packets outside the VPC. The **TR route table** is where the TR selects an attachment or inter-region connection for traffic arriving at the TR.

Having complete routes in the TR without a route in the source VPC still fails: ECS instances never forward packets to the TR. Conversely, a VPC route to the TR fails if the TR lacks a route to the destination.

### 5.2. Paths Must Be Bidirectional

For TCP, a request flow:

~~~text
SRC 10.16.10.10:52340
    -> DST 10.24.20.30:443
~~~

needs a return path:

~~~text
SRC 10.24.20.30:443
    -> DST 10.16.10.10:52340
~~~

Therefore, evaluate routes **from source to destination** and **from destination back to source**. A stateless ACL may also require return rules toward ephemeral ports. With NAT or stateful firewalls in the middle, asymmetric paths can prevent devices from tracking connection state properly.

## 6. Association and Propagation in Transit Router

In TR designs supporting multiple route tables, two commonly confused operations are **association** and **route propagation**.

### 6.1. Association Selects the Lookup Table for Inbound Traffic

When a VPC attachment sends packets into a TR, the TR needs to know which route table determines the next hop. **Association** links an attachment to a route table for this purpose, per the TR type's capabilities.

Association answers: **"Which table will packets from this attachment consult?"**

Example: the **VPC-HK-PROD** attachment is associated with **RT-PROD**; this table contains a route to **10.24.0.0/16** but no route to **10.32.0.0/16**. Thus `RT-PROD` expresses only the path to the service VPC.

### 6.2. Propagation Determines Which Routes Are Learned

**Route propagation** specifies whether routes from an attachment are learned/advertised into given TR route tables. It updates routing information in the table and does not directly grant application access.

Propagation answers: **"Which tables will routes advertised by this attachment appear in?"**

Example: prefix **10.24.0.0/16** from `VPC-SG-SERVICE` is propagated across CEN/TR components into the table consulted by `VPC-HK-PROD`. This does not force `VPC-SG-ANALYTICS`'s prefix to be learned as well.

**Important:** Some routes may require static creation, and inter-region routes follow different learning/propagation rules than intra-region routes. Before production rollout, verify route advertisement across inter-region connections, advertisement state, route filters/maps, rejected routes, and TR edition policies.

### 6.3. Illustrating Prod and Analytics Isolation

~~~mermaid
flowchart TD
    PROD["Attachment PROD"] --> RTP["Association: RT-PROD"]
    RTP --> SVC["Route 10.24.0.0/16 via Singapore"]
    RTP -. "No analytics route" .-> NO["10.32.0.0/16 unreachable"]
    ANA["Attachment ANALYTICS"] --> RTA["Association: RT-ANALYTICS"]
    RTA --> SHARED["Learns only approved prefixes"]
~~~

Even within a single CEN instance, an enterprise may require separate route tables for production, analytics, shared services, or testing. Nevertheless, **separate route tables alone do not guarantee strict isolation** if alternate routes, other cross-account attachments, or intermediate networks allow forwarding. Test from multiple sources and combine with Security Groups/firewalls.

### 6.4. Static vs. Automatically Learned Routes

| Aspect | Static Route | Learned/Propagated Route |
| --- | --- | --- |
| Creation | Explicitly declare prefix and next hop | Learned from attachments or supported route propagation mechanisms |
| Control | Explicit path determined by administrator | Updates automatically when links or prefixes change |
| Risk | Forgotten updates when topology changes; stale next hop | Unintended prefix learning, overly broad propagation, or route conflicts |
| Verification | Check prefix/next hop, priority, and reachability | Check propagation state, target receiving table, and dropped routes |

Whichever method you choose, maintain a **prefix inventory** and rules governing who may advertise which routes.

## 7. IP Planning and Handling Overlapping CIDRs

### 7.1. Avoid Overlap from the Start

Inter-region networks frequently encounter **overlapping CIDRs**: two accounts inadvertently create VPCs with the same **10.0.0.0/16** range. When connected, routers cannot disambiguate destinations; some products or attachment types reject connecting conflicting networks altogether.

Example plan:

| Network | Example CIDR | Owner |
| --- | --- | --- |
| VPC-HK-PROD | 10.16.0.0/16 | Account A |
| VPC-SG-SERVICE | 10.24.0.0/16 | Account B |
| VPC-SG-ANALYTICS | 10.32.0.0/16 | Account C |
| On-premises HQ | 172.20.0.0/16 | Network team |
| Planned staging VPC | 10.48.0.0/16 | Account A |

The networks do not overlap and leave room for additional vSwitches or new VPCs. In real designs, do not allocate the entire **10.0.0.0/8** block to every team when they only need a few small prefixes.

### 7.2. Why Cannot Overlapping CIDRs Be Fixed with a New Route?

Suppose Account A and Account B both use **10.16.0.0/16**. If a host in A needs to call **10.16.2.10** in B, that destination address looks like A's local network. Local VPC routes and routing rules prevent packets from leaving toward CEN as desired. Adding arbitrary static routes can break internal connectivity or be rejected by route constraints.

Commonly evaluated remedies:

- **Re-address IPs** for one side's VPC/applications where feasible.
- **Keep networks separate** and interact at the service layer via endpoints/APIs instead of direct IP routing.
- **NAT/address translation** in an Alibaba Cloud–supported and verified architecture if re-addressing is truly impossible; bidirectional routing, IP mapping, observability, and cost must all be addressed.

Do not assume CEN/TR natively performs overlap NAT just because an attachment succeeds. NAT must be configured at an appropriate network product/point and thoroughly tested.

### 7.3. IP Address Ledger

Organizations should maintain an **IPAM** or CIDR allocation ledger tracking: account, region, VPC, in-use ranges, advertised prefixes, environment, owner, and expansion plans. Check for overlaps before provisioning new VPCs or onboarding a partner into the hub.

Also account for IPv6 if used by services and the architecture. IPv6 routing, attachment support, routes, and firewalls must be verified separately rather than inferred from IPv4 configs.

## 8. Connecting Cross-Account VPCs: Ownership and Authorization

A central network account can connect network resources owned by other accounts when Alibaba Cloud workflows permit and valid authorization is granted. Cross-account connection procedures also depend on CEN/TR, sharing/authorization mechanisms, attachment types, and organizational policies.

### 8.1. Responsibility Model

| Role | Responsibility |
| --- | --- |
| VPC Owner (Account B) | Confirms VPC, CIDR, and data to share; approves attachment and routes on its side |
| CEN/TR Owner (Account A or network-hub account) | Creates/maintains authorized links, TR route tables, route propagation, and inter-region connections |
| Security Team | Reviews access scope, permitted flows, segmentation, logs, and recovery procedures |
| Application Owner | Defines endpoints, ports, sources/destinations, and runs business testing |
| Finance Team | Identifies the payer account for each component and forecasts bandwidth and traffic |

A **cross-account attachment** should only proceed after the VPC owner and hub owner agree on the connection scope. When a project ends, have procedures to revoke authorization, detach attachments, and clean up routes.

### 8.2. High-Level Connection Workflow

1. **Identify both accounts and the target CEN.** Verify account IDs and VPC IDs in authorized management tools; avoid pasting sensitive IDs into public documents.
2. **Verify compatibility.** Ensure the region supports the needed TR/attachment type, CIDRs do not conflict, and VPC/vSwitches meet product requirements.
3. **Prepare least-privilege RAM permissions.** Operators get only the permissions needed to create, view, and edit associations/propagations and attachments; do not use root/master credentials in scripts.
4. **Establish cross-account authorization.** The VPC owner grants authorization or configures Resource Directory/resource sharing as supported by the product.
5. **Create the attachment and wait for ready state.** Record attachment owner, region, related fees, and route config.
6. **Configure VPC and TR route tables.** Include only approved prefixes.
7. **Configure SGs, ACLs, and services.** Open only ports required by the real application.
8. **Test bidirectional traffic and archive evidence.** Then update diagrams and operational handoff records.

Button names, approver roles, and permission steps in the Console may vary. Never guess permissions solely from a RAM user's "Administrator" label; check effective policies and cross-account feature docs.

### 8.3. Why Do RAM Permissions Not Replace Routes?

Granting a RAM user permission to create attachments or edit routes is strictly **control-plane administrative access**. That RAM policy does not inject routes into route tables or open TCP/443 across ECS instances. Conversely, a connected network does not automatically allow applications to read OSS objects, databases, or secrets in another account; data policies remain independent.

## 9. Inter-Region Flows and Cross-Region Route Propagation

When two TRs reside in different regions, an **inter-region connection** links them under the supported CEN model. This link has its own regional availability, bandwidth, routing policy, and billing rules.

### 9.1. Conditions for Traffic to Actually Flow

Check in order:

1. Both regions have eligible TRs connected under the CEN architecture.
2. The inter-region connection exists and is active.
3. The source region TR route table points the destination network to the inter-region connection.
4. The destination region TR route table points to the target VPC attachment.
5. Destination VPC routes support replies, and return inter-region routes are usable.
6. Filtering policies (SGs, ACLs, firewalls) permit forward and return packets.

Some inter-region routing mechanisms work only when propagation/route synchronization is properly enabled. If a connection shows **Available** yet the TR table lacks expected prefixes, inspect **route advertisement**, associations, propagation, and route-rejection rules.

### 9.2. Bandwidth and Latency

Intra-region latency differs from inter-region latency. Between Hong Kong and Singapore, latency also depends on actual physical paths, services, incidents, applications, and time of day; **do not assume an SLA or fixed millisecond figure** from geographic distance alone.

Account for:

- **Required bandwidth:** average throughput, peak hours, backup traffic, and burst capacity.
- **Bidirectional volume:** small requests returning large responses or vice versa.
- **Latency sensitivity:** synchronous database calls, cross-region transactions, or chatty microservices can perform poorly.
- **Redundancy:** leverage multi-AZ and multi-path/connection states supported by the product; test failover rather than relying on an HA label.
- **Cost:** under current service pricing, charges may apply to connections, bandwidth, traffic processing, and inter-region transfer.

Before locking in the architecture, verify fees and regional limits on the official pricing schedule/Console. Do not apply an outdated rate across all regions.

### 9.3. Avoid Sending Every Flow Cross-Region Unnecessarily

For instance, an application in Hong Kong querying a database in Singapore per small request inflates latency and cross-region traffic. Alternatives include **coarse-grained APIs**, caching, policy-compliant data replicas, or asynchronous events—each carrying its own consistency and security design requirements.

The goal is not always to build IP tunnels between every component. Choose the **right service boundary** to minimize connections requiring management.

## 10. Full Scenario: Three VPCs, Three Accounts, Two Regions

Consider a system spanning three accounts:

| Network | Account | Region | CIDR | Purpose |
| --- | --- | --- | --- | --- |
| VPC-HK-PROD | A | Hong Kong | 10.16.0.0/16 | Frontend and application |
| VPC-SG-SERVICE | B | Singapore | 10.24.0.0/16 | Partner API |
| VPC-SG-ANALYTICS | C | Singapore | 10.32.0.0/16 | Analytics data |

**Business requirements:**

- Application at **10.16.10.10** (A) may call API **10.24.20.30:443** (B).
- API in B can reply to requests from A.
- Analytics in C must have no direct access path from A via the hub network.
- Direct Internet access to the ECS API in B is prohibited.
- The system requires observability and clean connection teardown when the project ends.

### 10.1. Connectivity Design

1. Build or use an eligible CEN/TR topology; TR-HK attaches VPC A, TR-SG attaches VPC B and C if valid needs exist.
2. Establish an **inter-region connection** between TR-HK and TR-SG.
3. Since VPCs B and C belong to different accounts, complete cross-account authorization/attachment workflows.
4. Create environment-specific route tables, ensuring C's routes are not learned into the table used by A.
5. Advertise only **10.16.0.0/16** and **10.24.0.0/16** in the tables needed for A↔B communication.
6. Create no A→C or C→A routes through other tables/paths unless explicitly approved.
7. Restrict SGs and firewalls on B to accept HTTPS only from authorized A hosts/SGs; relying on CEN paths alone is insufficient.

### 10.2. Expected Route Entries at Each Layer

| Checkpoint | Destination Prefix | Expected Next Hop |
| --- | --- | --- |
| VPC-HK-PROD route table | 10.24.0.0/16 | TR-HK |
| TR-HK table receiving packets from VPC A | 10.24.0.0/16 | Inter-region connection to TR-SG |
| TR-SG table receiving packets from HK | 10.24.0.0/16 | VPC-SG-SERVICE attachment |
| VPC-SG-SERVICE route table | 10.16.0.0/16 | TR-SG |
| TR-SG table receiving packets from VPC B | 10.16.0.0/16 | Inter-region connection to TR-HK |
| TR-HK table receiving packets from SG | 10.16.0.0/16 | VPC-HK-PROD attachment |
| Route tables serving A/B connectivity | 10.32.0.0/16 | No route to C in the A/B routing domain |

The table above represents the **logical target design**. Exact attachment names, route entry details, and propagation mechanisms vary by actual setup; some tables learn prefixes automatically via enabled propagation, while others need static routes or extra configuration.

### 10.3. Traffic Matrix

| Source | Destination | Protocol/Port | Expected | Control |
| --- | --- | --- | --- | --- |
| 10.16.10.10 (A) | 10.24.20.30 (B) | TCP/443 | Allow | Bidirectional routes and SG/firewall on B |
| 10.24.20.30 (B) | 10.16.10.10 (A) | TCP response | Allow reply | Valid symmetric routes and reply rules if stateless ACL |
| 10.16.10.10 (A) | 10.32.20.10 (C) | TCP/443 | Deny | No path in A/C routing domain, plus firewall/SG controls |
| Internet sources | 10.24.20.30 (B) | TCP/443 | Deny direct access | No unapproved public endpoint, SGs, and ACLs |
| 10.24.20.30 (B) | Other CEN networks | All unneeded ports | Deny | Intentional routes and egress controls |

A **"no route"** row restricts connectivity scope but must be backed by SGs/firewalls and audits for alternate paths. If a resource in C has a public endpoint or another peering link, blocking it in one TR route table does not block all paths.

### 10.4. Tracing a Request

~~~text
Client in A:        10.16.10.10:52014
API in B:           10.24.20.30:443

1) Client ECS in VPC A
2) VPC A route: 10.24.0.0/16 -> TR-HK
3) TR-HK route table: 10.24.0.0/16 -> inter-region to SG
4) TR-SG route table: 10.24.0.0/16 -> VPC B attachment
5) VPC B / SG / ACL / firewall inspect traffic to 10.24.20.30:443
6) API B sends response to 10.16.10.10:52014
7) VPC B route -> TR-SG -> inter-region -> TR-HK -> VPC A
8) Client A receives response if filters and return path permit
~~~

If requests reach B yet responses never return to A, inspect the **B→A route**, return ACLs, intermediate NAT/firewalls, and TCP session state. Checking only the A→B route is insufficient.

## 11. Segmentation and Security on Multi-Account Networks

A CEN/TR network lets multiple accounts connect quickly, which also amplifies the blast radius of **advertising wrong prefixes or overly permissive SGs**. Segmentation must be built in from day one.

### 11.1. Separating Environments and Trust Levels

One organizational pattern:

- **Shared services:** internal DNS, monitoring, and shared utilities used by approved consumers.
- **Production:** production apps and data, holding only necessary routes.
- **Staging/Development:** restricted access to production; prevent test networks from having lateral paths to live data.
- **Partner:** partner VPCs or external accounts, advertising the minimum possible prefixes.
- **On-premises:** enterprise network with independent firewalls and route policies.

On Enterprise TR supporting multiple route tables, use association/propagation to separate domains as required. Even so, isolation must be verified in practice via **negative tests** and checks for alternate links.

### 11.2. Routing Is Not Application Access Permission

CEN/TR delivering packets to the right network does not authorize an ECS to access every service. For instance, app A sending TCP to VPC B still passes SGs, ACLs, host firewalls, TLS, authentication, authorization, and database rules. If the API accesses Account B's OSS or RDS, corresponding service/RAM policies still govern data access.

When designing flow A→B:

- Allow only actual sources, e.g., **10.16.10.0/24**, rather than all of **10.0.0.0/8**.
- Open only required API ports, e.g., TCP/443.
- Consider service-to-service authentication across accounts/microservices instead of trusting IP alone.
- Monitor route changes so no bypass paths appear outside governed zones.

### 11.3. Default Routes and Centralized Egress

Do not propagate **0.0.0.0/0** across CEN/TR as a convenience shortcut. An accidentally learned or advertised default route can pull all VPC Internet traffic through the hub, causing outages, raising costs, breaking symmetric routing, or losing egress control.

If centralized egress is required, explicitly design NAT, firewalls, capacity, availability, monitoring, and route policies. Otherwise, keep inter-region routing scoped to **specific prefixes**.

### 11.4. Asymmetric Traffic

A session might travel **A→TR-HK→TR-SG→B** yet return via a **VPN/Express Connect** or another peering path. Stateful firewalls or NAT on one branch may miss half the session and drop packets; latency measurements and cost forecasts also become inaccurate.

Check return paths whenever multiple attachments, BGP-learned routes, backup links, or differing route priorities exist. Never "fix" asymmetric return-path drops by opening all SGs.

## 12. Relationship to Hybrid Connectivity: VPN, Express Connect, and BGP

Because this lesson belongs to the **Hybrid and Inter-Region Connectivity** chapter, learners should see how multi-region/multi-account routing integrates with **on-premises** networks.

For example, headquarters using **172.20.0.0/16** needs to call an API in `VPC-SG-SERVICE`. The organization can connect on-premises to Alibaba Cloud via a supported method and integrate routes into the CEN/TR architecture, provided components, regions, and attachment types are compatible.

~~~mermaid
flowchart LR
    DC["On-premises\n172.20.0.0/16"] --> EDGE["VPN or dedicated circuit"]
    EDGE --> TRHK["Transit Router / central hub"]
    TRHK --> TRSG["Inter-region connection"]
    TRSG --> SGVPC["VPC-SG-SERVICE\n10.24.0.0/16"]
~~~

**The figure is a logical diagram** and does not claim every VPN/Express Connect option follows the exact same sequence or attachment type.

### 12.1. Static Routes and BGP

In hybrid links, **BGP** can exchange routes between enterprise networks and Alibaba Cloud where supported by products and devices. Compared to static routes, BGP automates prefix learning across published networks, yet it demands strict prefix and route policy control.

A common mistake is advertising **0.0.0.0/0** or **10.0.0.0/8** when only **172.20.0.0/16** is needed. That can create an unintended default route or attract traffic toward on-premises.

Review:

1. **Prefixes advertised and accepted** on each side.
2. **Return paths** from on-premises to VPC and from VPC to on-premises.
3. **Link redundancy** and route selection when one path fails.
4. **Firewalls/NAT devices** and whether connections maintain state during failover.
5. **Permissions and segmentation** in both the enterprise network and Alibaba Cloud.

### 12.2. DNS Across Domains

IP reachability does not mean applications can resolve hostnames. If API B is called by a private name such as **api.internal.example.invalid**, design DNS resolvers, private DNS zones, forwarders, or cross-network name resolution using supported services.

Avoid creating a private name that resolves only inside VPC B and expecting ECS instances in VPC A to resolve it automatically. DNS resolution, endpoint IPs, TTLs, DNS firewall rules, and DNS administrative ownership require dedicated planning.

### 12.3. Data Sovereignty and Compliance

Inter-region connections can cause **data to cross geographic boundaries**. When handling sensitive data or residency/processing constraints, assess organizational policies and applicable regional legal obligations. The technical ability to link regions does not mean every dataset may legally replicate across them.

## 13. Controlled Configuration Procedure

The workflow below applies at the architecture level regardless of whether deployment uses Console, API, or Infrastructure as Code (IaC).

### Step 1 — Inventory the Topology

Document:

- Account owners, VPC IDs, regions, AZs, and relevant vSwitches.
- VPC CIDRs, on-premises prefixes, partner prefixes, and IPv6 ranges if applicable.
- CEN/TR instances, TR types, planned attachments, and creation permissions.
- Existing active links: peering, VPN, Express Connect, Internet/NAT.
- Traffic requirements, ports/applications, bandwidth, cost estimates, and approvers.

### Step 2 — Build the Flow Matrix and IPAM

Create an application **flow matrix**: source, destination, protocol/port, traffic volume, latency target, and business justification. Confirm **no CIDR overlap** among connected domains. Agree on which prefixes each account is permitted to advertise.

### Step 3 — Choose the Topology

For a few VPCs, consider direct peering. For multiple regions/accounts/hybrid links, evaluate CEN/TR capabilities and cost. Organize route tables by trust level, not merely by region.

### Step 4 — Establish Cross-Account Permissions

VPC owners and the central hub owner confirm authorization via Alibaba Cloud–supported mechanisms. Verify operator RAM permissions, change approval policies, and attachment revocation procedures. Use least privilege for automation tooling.

### Step 5 — Create Connections and Attachments

Create the CEN/TR, VPC attachments, hybrid attachments if needed, and inter-region connections. Wait for connections to report ready. Record connection types, regions, bandwidth, and key attributes. Avoid deploying too many large changes in parallel, which complicates fault isolation.

### Step 6 — Configure Route Tables Intentionally

Inspect **VPC route tables**, **TR route tables**, associations, and propagation. Introduce only needed prefixes into the connectivity domain, considering static/dynamic routes, overlaps, route priority, and acceptance conditions. Verify both forward and return paths.

### Step 7 — Lock Down Security Boundaries

Update SGs, network ACLs where applicable, firewalls, DNS, and application-layer controls. Restrict unnecessary egress. Do not open **0.0.0.0/0** just because actual source CIDRs are unknown; identify the exact IPs seen by target endpoints behind NAT/LBs.

### Step 8 — Test Before Production Cutover

Test one approved positive flow, one flow that must be blocked, and one return-path case. Verify attachment/route status and archive evidence from monitoring and logs. Never simulate faults by destructively modifying live production resources.

### Step 9 — Operations and Handoff

Store network diagrams, route tables, ownership records, rollback paths, emergency contacts, and review schedules. Configure alert thresholds for bandwidth/cost, connection counts, and application errors in your monitoring tools.

## 14. Route Profile Template and Configuration Checklist

The **design-intent declaration** below uses YAML for readability and review. It is **not** direct input syntax for the Alibaba Cloud API, Terraform, or the Console.

~~~yaml
network_design:
  name: prod-hk-to-service-sg
  owner: cloud-network-team

  source:
    account_ref: account-a
    region: hong-kong
    vpc_ref: vpc-hk-prod
    cidr: 10.16.0.0/16

  destination:
    account_ref: account-b
    region: singapore
    vpc_ref: vpc-sg-service
    cidr: 10.24.0.0/16

  connectivity:
    service: cen-transit-router
    inter_region_required: true
    cross_account_authorization: required

  allowed_flows:
    - source_prefix: 10.16.10.0/24
      destination_prefix: 10.24.20.0/24
      protocol: tcp
      destination_port: 443
      purpose: partner-api

  route_intent:
    source_vpc_to_destination: via-tr-hk
    tr_hk_to_singapore: inter-region-connection
    tr_sg_to_destination_vpc: service-vpc-attachment
    return_path: via-tr-sg-and-tr-hk
    analytics_prefix_propagation_to_prod: false

  verification:
    positive: app-a-to-api-b-443
    negative: app-a-to-analytics-c-443
    response_path: validated
    cost_owner: network-budget-owner
~~~

This template helps reviewers verify sources/destinations and intended scope before inspecting live configurations. The field **analytics_prefix_propagation_to_prod: false** is purely **intent**—it must be confirmed by reading real route tables and running negative tests.

### 14.1. Route Management Table

| Route ID | Enforcement Point | Destination CIDR | Next Hop | Origin | Owner | Reason |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | VPC-HK-PROD | 10.24.0.0/16 | TR-HK | Static or supported VPC mechanism | Team A | API connectivity |
| R02 | TR-HK/RT-PROD | 10.24.0.0/16 | Link to TR-SG | Propagated/static per design | Network team | Inter-region |
| R03 | TR-SG/RT-TO-SERVICE | 10.24.0.0/16 | VPC B attachment | Propagated/static | Team B | Reach destination |
| R04 | VPC-SG-SERVICE | 10.16.0.0/16 | TR-SG | Static or supported VPC mechanism | Team B | Return path |
| R05 | TR-SG/RT-SERVICE | 10.16.0.0/16 | Link to TR-HK | Propagated/static | Network team | Return path |
| R06 | TR-HK/RT-FROM-SG | 10.16.0.0/16 | VPC A attachment | Propagated/static | Team A | Return path |

**Note:** Route IDs and table names above are documentation identifiers. Real entities may have distinct names and routing mechanisms.

### 14.2. Testing Along the Connectivity Path

Tools like **ping**, **traceroute**, **tracert**, **nc**, **curl**, or Console network analysis tools gather useful signals, though they do not expose all CEN internals. Some underlying infrastructure hops do not appear in traceroute, and ICMP may be blocked even while TCP/443 works.

On an authorized Linux test ECS:

~~~bash
# Check DNS for the target API
getent hosts api.internal.example.invalid

# Check TCP to the target IP/private endpoint
nc -vz -w 3 10.24.20.30 443

# Check HTTPS when the test service has a matching certificate/hostname
curl --connect-timeout 3 -I https://api.internal.example.invalid
~~~

The domain **example.invalid** is illustrative; substitute a real private hostname in your test environment. Never assume the setup is healthy from a ping alone: verify the exact protocol/port and response.

## 15. Troubleshooting Multi-Region and Multi-Account Routing

### 15.1. Common Symptoms

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Attachment shows ready, yet TCP times out | Missing VPC/TR route, SG/ACL block, or bad return path | Inspect actual route tables at every hop, check SGs/ACLs and new connections |
| A can call B, but B cannot initiate to A | Allow rules or routes only support A-initiated flows | Distinguish **same-session replies** from **new connections from B**; check reverse-initiation rules |
| B works, yet C is accidentally reachable | Overly broad route-table propagation, wide CIDR in SG | Check association, propagation, and run negative tests from C |
| Cross-account attachment creation fails | Missing authorization, RAM permission, or incompatible VPC/region | Check permissions on both owners and product prerequisites |
| Remote prefix route missing | Propagation/synchronization disabled, prefix conflict, or route filter | Check route advertisement, route status, and target table |
| Specific target IPs take the wrong path | Overlapping CIDRs or a more specific route | Compare longest prefix match, route priority, and entire table |
| IP works, yet hostname fails | Private DNS zone/forwarder not designed | Check resolvers and DNS query permissions across domains |
| Fails only after failover | Asymmetric path, NAT/firewall session state lost | Check active/standby routes, return path, and session tracking |
| Application slow on cross-region API calls | RTT, chatty requests, bandwidth, or connection limits | Measure p50/p95 latency, throughput, round trips, and API timing |
| Unexpected network cost spike | Backup/sync traffic, inter-region hairpinning, wrong egress route | Cross-reference usage/billing and traffic matrix |

### 15.2. Bottom-Up Troubleshooting Approach

~~~mermaid
flowchart TD
    A["Connection fails"] --> B{"Source/dest/CIDRs valid?"}
    B -->|No| C["Fix IP plan or DNS"]
    B -->|Yes| D{"Attachments and inter-region connection active?"}
    D -->|No| E["Check status, permissions, bandwidth, and service"]
    D -->|Yes| F{"Source VPC has route to TR?"}
    F -->|No| G["Check vSwitch/VPC route table"]
    F -->|Yes| H{"Outbound and target TR routes correct?"}
    H -->|No| I["Check association, propagation, route conflicts"]
    H -->|Yes| J{"Return path and filters valid?"}
    J -->|No| K["Check reverse route, SG, ACL, NAT, firewall"]
    J -->|Yes| L["Check listener, TLS, DNS, and app authorization"]
~~~

This diagram is an **investigation methodology**, not the physical hop order of every packet. If a layer does not support the current attachment or route type, adjust the design to a compatible one rather than piling on rules.

### 15.3. Distinguishing Routing Errors from Application Errors

- **No route/unreachable:** May indicate the prefix is absent from the table or the next hop is down; can also be returned actively by a target system.
- **Timeout:** May result from missing routes, blocked return paths, ACLs/firewalls, an unresponsive service, or latency exceeding timeouts.
- **Connection refused:** Often indicates the target host or firewall actively rejects the TCP session, though details must still be verified.
- **HTTP 401/403:** TCP/TLS likely succeeded; the issue lies in application authentication/authorization, not automatically CEN.
- **DNS failure:** Hostname failed to resolve even though the private IP may be reachable.

When investigating, record timestamps, regions, accounts, VPCs/vSwitches, source/destination IPs, ports, attachment types, effective routes, and recent changes. Compare the **running configuration** against the design rather than trusting that CLI or IaC runs completed cleanly.

## 16. Monitoring, Redundancy, and Cost Control

### 16.1. Inter-Region Network Observability

Depending on products and configuration, you can use CEN/TR bandwidth statistics, CloudMonitor, flow logging/traffic analysis, ActionTrail change audit logs, and link health metrics. These sources measure different phenomena:

- **Metrics:** bandwidth, throughput, errors, or connection status per service.
- **Flow logs:** IP flow metadata on supported network interfaces/attachments; does not necessarily capture payloads or every hop.
- **Change audit:** who created/modified routes, attachments, or policies, and when.
- **Application telemetry:** latency, error rates, timeouts, and request counts.

Verify regional availability, logging fees, retention periods, and sensitive-data limits. Do not assume enabling a monitoring tool automatically captures every route change and every packet in full.

### 16.2. High Availability and Failover

Connecting two regions does not automatically provide **application resilience**. Applications also depend on DNS, database replication, startup order, bandwidth limits, and failover mechanisms.

For critical infrastructure:

1. Separate AZs where supported and design redundant attachments/hybrid links.
2. Check TR/connection limits per region, hardware, and standby configurations.
3. Measure actual recovery time via safe drills.
4. Test the return path after failover as well.
5. Verify application resources in the standby region have sufficient data and permissions.

Do not assume CEN automatically fails over workloads across two regions; cross-region traffic shifting and data synchronization must be engineered separately.

### 16.3. Forecasting and Capping Costs

Factors affecting costs:

| Cost Category | Questions to Answer |
| --- | --- |
| Connections/TR/attachments | Are there charges by resource type, hours, or processed traffic volume? |
| Inter-region bandwidth/traffic | Is billing via bandwidth package, connection, traffic volume, or another pricing rule in the current region? |
| Hybrid links | Are there VPN, Express Connect, hardware, or carrier circuit costs? |
| NAT/Internet egress | Does traffic unexpectedly hairpin to the Internet or through NAT? |
| Logging/monitoring | Do log ingestion, retention, dashboards, and alerts incur charges? |
| Application architecture | Are there many small chatty requests or cross-region backup transfers? |

Alibaba Cloud pricing models and quota limits vary over time, by region, and by product. Before deploying, the cost owner should review **current pricing schedules, quotas, and Billing/Cost Management**. Never rely on unverified unit prices or SLAs.

## 17. Hands-On Exercise: Designing and Verifying A↔B Connectivity While Isolating C

**Context:** A development team runs an application in Hong Kong (A), a partner API in Singapore (B), and an analytics system (C) also in Singapore. The objective is for A to call B over private IP while keeping C isolated at the routing and security layers. The team has three properly authorized accounts.

**Exercise data:**

- **A / Hong Kong / 10.16.0.0/16**, test ECS **10.16.10.10**.
- **B / Singapore / 10.24.0.0/16**, API ECS **10.24.20.30:443**.
- **C / Singapore / 10.32.0.0/16**, analytics ECS **10.32.20.10**.
- No overlapping prefixes; only **A→B:TCP/443** and its return replies are required.

### Part A — Topology Design

1. Diagram each account, region, VPC, and TR.
2. Select CEN/TR or an alternative solution, explaining why it fits two regions and multiple accounts.
3. Document VPC owners, the hub network owner, and who must approve cross-account attachments.
4. Identify traffic sources, estimated bandwidth, and the cost-owning team.
5. Mark firewall, SG, ACL, and DNS checkpoints.

### Part B — Route Tables and Route Isolation

Build tables for each component:

- VPC A: route to **10.24.0.0/16**.
- TR-HK: route to B via the inter-region connection.
- TR-SG: route to B via the target attachment.
- VPC B: return route to **10.16.0.0/16**.
- TR-SG/TR-HK: return routes to A.
- A/B connectivity domain: verify C's route **10.32.0.0/16** is not learned.

Explain how **association** picks the lookup table for packets from A/B and **propagation** controls which prefixes appear in each table. If your platform or TR type has different capabilities, note the exact differences from the theoretical model.

### Part C — Testing Forward, Return, and Prohibited Cases

| Test | Checkpoint | Expected Result |
| --- | --- | --- |
| T01 | A calls B:443 | TCP/TLS succeeds if API, routes, and security are valid |
| T02 | B replies to A-initiated session | Reply packets return to A |
| T03 | A calls C:443 | Cannot establish access under the approved model |
| T04 | A attempts B:5432 | Blocked if unrequired and disallowed by rules |
| T05 | B initiates a new connection to A outside approved flows | Disallowed unless an explicit flow is approved |
| T06 | Simulate removing return route in a mock table | Correctly predict requests arrive yet responses never return |
| T07 | Point B's DNS hostname to a wrong IP in simulation | Distinguish DNS failure from routing failure |

Operate only in a sandbox or approved environment. Tests that disrupt routes/attachments must be performed in simulation unless you have a dedicated maintenance window and rollback plan.

### Part D — Change Drill

Suppose A also needs to access B's API on TCP/8443 for one week. Address:

1. Who must approve opening the new flow?
2. Must routes change if B's prefix stays unchanged?
3. What SG/firewall changes are needed on B, and which sources should be whitelisted?
4. How do you verify access logs, metrics, and incremental costs?
5. After one week, who is responsible for revoking the temporary rule?

**Hint:** If the route to `10.24.0.0/16` already exists and is valid, adding port 8443 is normally a **network/service access permission** change rather than a routing change. Even so, check SGs/ACLs, firewalls, and the live listener state.

### Completion Criteria

- Correctly trace every layer: **VPC route → source-region TR → inter-region connection → destination-region TR → destination VPC**.
- Include return routes and understand asymmetric routing effects.
- Distinguish **cross-account authorization**, **association**, **propagation**, and **SGs/ACLs/firewalls**.
- Prove C's route does not appear in the A/B routing domain and controls block alternate paths.
- Include IPAM, owners, cost, observability, and rollback plans.
- Include at least one positive test, one negative test, and one return-path check or equivalent reasoning.

## 18. Summary for Real-World Infrastructure

Multi-region and multi-account routing is a problem of **paths + ownership + access control + operations**. A connection is reliable only when engineers can answer:

- **What are the source/destination addresses, and do any CIDRs overlap?**
- **Where do routes in the source VPC, source TR, destination TR, and destination VPC point?**
- **Does the return flow have a valid path without being blocked by firewalls/ACLs?**
- **Which account owns each attachment, and who authorized connectivity?**
- **Which prefixes are association and propagation exposing or learning?**
- **Which networks must stay isolated, and are there alternate peering/VPN/Internet paths?**
- **How are latency, bandwidth, logs, recovery, and costs monitored?**

This is the core mindset for securely connecting Alibaba Cloud applications across multiple regions, accounts, and on-premises environments while scaling to real-world demand without losing control over networking, resources, or budget.
