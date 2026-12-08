# Cloud Enterprise Network and Transit Router on Alibaba Cloud

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the roles of **Cloud Enterprise Network (CEN)**, **Transit Router (TR)**, and member network connections in hybrid cloud, multi-VPC, multi-account, and multi-region architectures.
2. Distinguish VPC attachments, Virtual Border Routers (VBR), IPsec-VPN, Cloud Connect Network (CCN), Express Connect Router (ECR), and inter-region connections by supported scope.
3. Describe how traffic traverses VPC route tables, TR attachments, and TR route tables; distinguish **route association**, **route propagation**, **route synchronization**, and **routing policy**.
4. Design hub-and-spoke topologies, production/development network isolation, data center connectivity, and cross-Region DR connectivity on Alibaba Cloud.
5. Build a checklist covering CIDRs, bidirectional paths, security, high availability, monitoring, RAM permissions, and cost.
6. Diagnose common issues such as overlapping CIDRs, missing return routes, wrong route tables, security group blocks, and inter-region bandwidth limits.

## 1. The Problem: Multiple Private Networks Must Exchange Data

An application in the **CLOUD_PROVIDERS_ALIBABA** module may use ECS or ACK to run APIs, ApsaraDB RDS to store data, OSS for files, and serverless, event, and monitoring services. Initially, all workloads might reside in a single VPC. However, as the system scales, engineering teams typically encounter requirements to:

- Separate VPCs for **production** and **development**, while sharing certain operational services.
- Separate Alibaba Cloud accounts across business units while still allowing authorized systems to communicate over private IPs.
- Connect an on-premises data center with VPCs to use internal services or gradually migrate workloads to the cloud.
- Connect VPCs across two Regions for data replication, centralized operations, or disaster recovery plans.
- Control network flows across many VPCs without creating pairwise peer-to-peer links for every pair.

For example: three VPCs in the same Region need selective exchange, a data center needs access to production, and a DR VPC in another Region needs to receive data. When every VPC connects directly pairwise, the number of links and manually defined routes grows rapidly. A central routing model reduces the number of connections to manage and provides a central place to govern routes.

**Cloud Enterprise Network (CEN)** is an Alibaba Cloud service used to connect private networks—including VPCs, data centers, and networks across multiple Regions/accounts—via supported network instance types. **Transit Router (TR)** is CEN's core routing component within a Region. For traffic to actually pass through, attachments, route tables, route propagation, filtering policies, and security layers must all be configured.

## 2. How Do CEN and Transit Router Work?

### 2.1. Core Components

| Component | Role | Key Point to Remember |
| --- | --- | --- |
| **CEN instance** | Logical management namespace for an enterprise network | Groups Transit Routers and related connections; a CEN instance has at most **one TR per Region** |
| **Transit Router (TR)** | Central routing hub within or between Regions | Each TR belongs to one Region; holds attachments and route tables |
| **Network instance attachment** | Connects a network resource to a TR | E.g., VPC, VBR, ECR, CCN, or IPsec-VPN depending on edition and Region |
| **Inter-region connection** | Links two Transit Routers in different Regions | Requires inter-region connection, routes, and appropriate bandwidth/billing |
| **TR route table** | Lookup table selecting the next hop for packets entering via an attachment | Includes a system table and, in Enterprise Edition, custom tables |
| **VPC route table** | Selects where to send IP packets leaving a vSwitch/VPC | Needs a path to the TR or associated ENIs to reach networks outside the VPC |
| **Routing policy** | Filters/modifies route advertisement | Does not replace security groups or application controls |
| **Network Intelligence Service (NIS)** | Analyzes paths based on network configuration | Assists diagnosis, but does not replace live packet testing |

### 2.2. Single-Region Hub-and-Spoke Diagram

~~~mermaid
flowchart TB
    subgraph SG["Singapore Region"]
      CEN["CEN instance"]
      TRSG["Transit Router Enterprise Edition"]
      CEN --- TRSG
      SHOP["VPC shop-prod\n10.64.0.0/16"]
      DEV["VPC shop-dev\n10.65.0.0/16"]
      SHARED["VPC platform-shared\n10.66.0.0/16"]
      SHOP -- "VPC attachment" --> TRSG
      DEV -- "VPC attachment" --> TRSG
      SHARED -- "VPC attachment" --> TRSG
    end
    IDC["Data center\n10.0.0.0/12"]
    IDC -- "Express Connect + VBR\nor IPsec-VPN" --> TRSG
~~~

Attachments are the **connection points** to the Transit Router. The TR receives packets from a source attachment, looks up the route table associated with that attachment, and forwards the packet to the destination attachment. This lets us intentionally allow production to access platform services while preventing development from connecting directly to production.

**Having an attachment does not mean traffic already flows.** You still need routes from the source VPC to the TR, routes on the TR to the destination network, return routes, and permitting security rules.

### 2.3. Transit Router Enterprise Edition vs. Basic Edition

Alibaba Cloud provides two Transit Router editions:

| Criterion | **Enterprise Edition** | **Basic Edition** |
| --- | --- | --- |
| Status | Recommended edition for new designs | Legacy edition, only available for new creation in supported CCN Regions |
| TR route tables | System table and **custom route tables** | System table only; does not support custom route tables like Enterprise |
| Route propagation | Learns routes via propagation settings between attachments and route tables | Older model, more limited |
| Network segmentation control | Supports association, propagation, custom routes, and routing policies | Fewer flexible isolation options |
| VPC connection | Has vSwitch/AZ rules and attachment ENIs | Different connection method and limitations from the newer edition |
| Direct IPsec-VPN attachment | Supported in eligible Regions | Not supported |
| Inter-region | Supports bandwidth plans or pay-by-data-transfer per terms | Has limits on bandwidth allocation modes |

Per CEN documentation updated in 2026, **Enterprise Edition** is the appropriate default for new architectures. When maintaining legacy systems, verify each TR's edition before following guides that use custom route tables, propagation, or VPN attachments.

## 3. Which Networks Can Connect to a TR?

### 3.1. VPC Connection

A **VPC attachment** connects a VPC to a TR in the same Region. For instance, one VPC hosts ECS instances running APIs and another VPC hosts shared services; each VPC has an attachment to the same TR.

With **Enterprise Edition**, Alibaba Cloud creates an **Elastic Network Interface (ENI)** in each selected vSwitch to connect the VPC; each ENI consumes a private IP. In Regions with multiple Availability Zones supported for this TR type, creating a VPC connection typically requires **at least two vSwitches in two different AZs**; single-AZ Regions require at least one vSwitch. You must:

1. Check Regions and AZs/vSwitches supported by the TR.
2. Ensure selected vSwitches have available IPs for the TR to create ENIs.
3. Choose vSwitches in the same AZs as workloads to avoid hairpinning through another AZ's ENI and to reduce latency.
4. Check auto-added routes in the VPC; default settings may create broad RFC 1918 routes.
5. Review the VPC attachment configuration, TR route tables, and VPC route tables after connecting.

**Example:** VPC shop `10.64.0.0/16` in Singapore has two vSwitches `10.64.0.0/24` (AZ A) and `10.64.1.0/24` (AZ B). When attaching to an Enterprise Edition TR, ensure both vSwitches have free IPs for the attachment ENIs in addition to IPs for ECS/RDS/ACK.

### 3.2. VBR and Express Connect

**Express Connect** provides dedicated connectivity between a data center and Alibaba Cloud infrastructure within product scope. On the cloud side, a **Virtual Border Router (VBR)** is the network entity associated with the dedicated circuit; a VBR can attach to a TR.

~~~mermaid
flowchart LR
    DC["On-premises data center"] --> CE["Customer network device"]
    CE --> EC["Express Connect circuit"]
    EC --> VBR["Virtual Border Router"]
    VBR --> TR["Transit Router"]
    TR --> VPCA["VPC production"]
    TR --> VPCB["VPC shared"]
~~~

Items to verify:

- The physical line, customer equipment, and VBR are operational.
- Data center network CIDRs do not overlap with VPCs or other routed networks.
- BGP/static routes on the link and TR route tables are configured properly.
- Return routes exist from VPCs back to the data center.
- Cross-account connection permissions are granted if the VBR and TR are in different accounts.

A dedicated connection **does not by default encrypt the entire application payload**. Sensitive data may still require TLS or end-to-end encryption aligned with organizational requirements.

### 3.3. IPsec-VPN Attachment

**IPsec-VPN** connects a data center or external network to a TR over encrypted tunnels. In modern CEN designs, an IPsec-VPN connection can attach directly to an **Enterprise Edition Transit Router** where supported by the product/Region.

Typically required components:

1. **Customer Gateway** representing the customer-side device/endpoint.
2. **IPsec connection**, IKE/IPsec parameters, and peer details on both sides.
3. **Transit Router attachment** for the IPsec connection.
4. Routing paths from the data center to VPCs and return paths from VPCs to the data center.
5. Security groups, ACLs, firewalls, and access verification to target services.

According to Alibaba Cloud documentation, new IPsec connections since **November 26, 2024** default to a **dual-tunnel** design. This improves availability at the VPN layer, though you must still configure customer-side devices, routing, and execute failover tests. Never assume both tunnels work correctly without testing.

**Attention:** Direct VPN attachment to a Transit Router has specific Region/edition prerequisites and route policies. Connecting site-to-site via a VPN Gateway to a VPC and then to a TR is a different topology that requires verifying routing/NAT and billing rules.

### 3.4. CCN and ECR

- **Cloud Connect Network (CCN)** appears in scenarios using **Smart Access Gateway** networks or certain existing enterprise network designs; a CCN can connect to a TR in eligible Regions.
- **Express Connect Router (ECR)** organizes Express Connect connectivity in supported configurations; ECR attachments have different routing characteristics and support compared to VBRs.

Do not substitute VBR with ECR or CCN with IPsec-VPN just because they appear on the same CEN screen. Always verify on-premises topology, TR type, Region support, route sources, and account permissions.

### 3.5. Inter-Region Connectivity Between Two Transit Routers

When VPCs in two Regions need private connectivity:

1. Create or identify a **TR in each Region** within the same CEN instance.
2. Attach VPCs/data sources to their respective TRs.
3. Create an **inter-region connection** between the two TRs.
4. Choose an appropriate bandwidth mode and limit, and configure route association/propagation/synchronization.
5. Test bidirectionally and monitor bandwidth utilization, latency, and errors.

~~~mermaid
flowchart LR
    subgraph SG["Singapore Region"]
        SHOP["VPC shop-prod\n10.64.0.0/16"] --> TRSG["TR Singapore"]
        SHARED["VPC shared\n10.66.0.0/16"] --> TRSG
    end
    TRSG -- "Inter-region connection\nBandwidth / CDT" --> TRHK["TR Hong Kong"]
    subgraph HK["Hong Kong Region"]
        TRHK --> DR["VPC DR\n10.67.0.0/16"]
    end
~~~

Inter-region connectivity **does not automatically synchronize data or fail applications over to DR**. It only provides network connectivity; RDS replication, backups, DNS/failover, and recovery procedures must be designed and tested separately.

## 4. Packet Flow Through a Transit Router

Assume:

- VPC **shop-prod = 10.64.0.0/16** hosts ECS **10.64.16.10**.
- VPC **platform-shared = 10.66.0.0/16** hosts logging service **10.66.20.20**.
- Both VPCs are attached to the Singapore Enterprise Edition TR.

Expected path:

~~~mermaid
flowchart LR
    SRC["ECS 10.64.16.10"] --> VRT["Source vSwitch/VPC route table"]
    VRT --> ATTA["VPC attachment shop"]
    ATTA --> TRT["TR route table bound to shop attachment"]
    TRT --> ATTB["VPC attachment shared"]
    ATTB --> DRT["Destination VPC shared route table"]
    DRT --> DST["Service 10.66.20.20"]
    DST -. "Requires corresponding return route" .-> SRC
~~~

1. **Source VPC:** The ECS sends a packet to `10.66.20.20`, which is outside the local CIDR. The VPC route table selects the next hop toward the TR/attachment.
2. **TR:** Using the **route table associated with the source attachment**, the TR looks up destination `10.66.0.0/16` and selects the shared VPC attachment.
3. **Destination VPC:** The packet enters the shared VPC and reaches the destination service via internal routing.
4. **Return path:** The shared service replies to `10.64.16.10`. Route tables on the shared side and TR must have routes leading back to shop.
5. **Security:** Security groups, network ACLs, host/OS firewalls, and application policies must permit the exact flow. Correct routes only prove an intended forwarding path exists; they do not prove the application port is allowed or the application is healthy.

**Key checkpoint:** Two route tables are involved: the **VPC route table** and the **TR route table**. They serve distinct functions; configuring one does not guarantee the other is right.

## 5. Four Commonly Confused Route Concepts

### 5.1. Route Association: Which Table Does an Attachment Use for Forwarding?

**Association** binds a network instance attachment to **one TR route table used for lookups when traffic enters the TR from that attachment**. With Enterprise Edition, you can use the system route table or create custom route tables.

For example, the `shop-prod` attachment is associated with table **rt-prod**. When packets from `shop-prod` arrive at the TR, the TR consults **rt-prod**, not all tables simultaneously.

Changing an association can reroute traffic immediately. If route synchronization is enabled, changing an association can also **withdraw synchronized routes from the VPC** and sync routes from the new table, causing disruption. Inspect all routes thoroughly before modifying.

### 5.2. Route Propagation: Where Does the TR Learn Routes From?

**Propagation** allows a TR route table to **learn/receive routes from an attachment**. Different sources advertise routes differently:

| Attachment | Routes Learned by Default Design or Configuration |
| --- | --- |
| **VPC** | VPC **system routes**; custom routes in the system route table may require explicit publishing, while custom routes in custom VPC route tables do not auto-publish like system routes |
| **VBR** | Certain VBR static routes whose next hop is Express Connect and BGP routes |
| **ECR** | Routes whose next hop is a VBR depending on connection type |
| **IPsec-VPN** | Destination routes and BGP routes of the IPsec connection |
| **Inter-region connection** | Peer TR routes subject to route synchronization/propagation rules |

Through propagation, `rt-prod` can learn `10.66.0.0/16` from the shared VPC instead of operators manually adding static routes for every subnet. Disabling propagation may **withdraw routes learned via that relationship**, breaking traffic paths.

### 5.3. Route Synchronization: Pushing Routes from TR Back to Network Instances

**Route synchronization** pushes routes from an associated TR route table back down into supported network instance route tables. This operates in the opposite direction from route propagation above.

- **Propagation:** network instance → TR route table.
- **Synchronization:** TR route table → VPC/VBR/IPsec route tables or peer TR depending on attachment type and support.

Not all attachments enable route synchronization the same way. For VPC connections, options appear directly in the attachment settings; for inter-region connections, they are configured in the connection details. Verify actual route status rather than assuming that if a route appears on one side, the other side automatically knows it.

**Example:** The TR has learned `10.67.0.0/16` to the DR Region. If the shop VPC lacks a route to the TR for `10.67.0.0/16` (or a covering prefix), packets from shop will never enter the TR. Route synchronization or a manually added VPC route resolves this depending on the design.

### 5.4. Routing Policy: Which Routes Are Permitted to Be Advertised?

**Routing policies** can filter routes by prefix/source/attributes and modify routing attributes per supported features. Use routing policies to:

- Prevent development environment routes from being advertised to production.
- Allow only approved production networks to be advertised to the data center.
- Prevent unwanted routes from traversing an inter-region connection.
- Adjust route preferences in multi-path topologies.

Routing policies operate on the **routing control plane**; they do not replace packet-filtering controls such as security groups, ACLs, or firewalls.

### 5.5. Quick Comparison Table

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Association** | Which table do packets entering the TR from this attachment consult? | shop attachment → rt-prod |
| **Propagation** | Which attachment prefixes does this table learn? | rt-prod learns 10.66.0.0/16 from shared |
| **Synchronization** | Are TR routes pushed back to the network instance? | DR route synced into shop VPC route table |
| **Static/custom route** | Do destination and next hop need manual entry? | rt-prod has 10.67.0.0/16 → inter-region attachment |
| **Routing policy** | Which routes are allowed to advertise, and with what attributes? | block dev 10.65.0.0/16 toward prod |

## 6. Caveats About Automatic Routes When Creating a VPC Attachment

In the Enterprise Edition TR VPC connection creation UI, Alibaba Cloud offers advanced options that are often **enabled by default**, including:

1. Associate with the **default TR route table**.
2. Propagate the VPC's system routes into the **default TR route table**.
3. Automatically create routes pointing to the TR in the VPC's route tables.

The third option may insert three prefixes—**10.0.0.0/8**, **172.16.0.0/12**, and **192.168.0.0/16**—into VPC route tables with the TR as next hop. These are **three very broad routes** covering most of the private IPv4 space. They give private traffic a path into the TR, yet they can also interfere with existing topologies or send traffic into the TR unintentionally.

When a VPC already has overlapping/conflicting routes for these prefixes, the console may stop auto-creating routes and require operators to add routes manually. Do not assume auto routes are always installed.

**Recommendation:** For systems requiring strict network isolation, inspect the three checkboxes beforehand, choose route tables according to your design, consider specific destination static routes, and verify via **Route Entry** after attaching. Production route changes should follow tested change management.

## 7. Designing Network Segmentation with Custom TR Route Tables

Enterprise Edition lets you create **custom route tables** to control forwarding. This is the standard way to implement a segmented hub-and-spoke topology.

### 7.1. E-Commerce Network Example

| Network | CIDR | Purpose | Allowed Connectivity |
| --- | --- | --- | --- |
| **VPC shop-prod** | 10.64.0.0/16 | Production APIs/DBs | shared, required IDC, DR |
| **VPC shop-dev** | 10.65.0.0/16 | Development and testing | shared; no access to production |
| **VPC platform-shared** | 10.66.0.0/16 | Controlled DNS/logging/monitoring | prod, dev, IDC as needed |
| **On-premises IDC** | 10.0.0.0/12 | Legacy systems | prod and shared per policy |
| **VPC DR** | 10.67.0.0/16 | Cross-region backup/recovery | prod and selected platform systems |

All CIDRs in the table **do not overlap**. If on-premises already uses `10.64.0.0/16`, it must be renumbered before connecting; having CEN does not solve routing when destination addresses collide.

### 7.2. Suggested TR Route Tables

To enforce "dev only reaches shared; prod reaches shared/IDC/DR," create route tables as follows:

| TR Route Table | Attachment Association | Prefixes Needed in Table for Intended Flows |
| --- | --- | --- |
| **rt-prod** | VPC shop-prod | 10.66.0.0/16 → shared; 10.0.0.0/12 → IDC; 10.67.0.0/16 → DR |
| **rt-dev** | VPC shop-dev | 10.66.0.0/16 → shared; **no** route to 10.64.0.0/16 |
| **rt-shared** | VPC platform-shared | 10.64.0.0/16 → prod; 10.65.0.0/16 → dev; 10.0.0.0/12 → IDC if needed |
| **rt-idc** | VBR/IPsec connection from IDC | 10.64.0.0/16 → prod; 10.66.0.0/16 → shared; **no** route to dev |
| **rt-dr** (on DR Region TR) | DR VPC | 10.64.0.0/16 → inter-region connection to Singapore; other routes per policy |

Note that this is a **target routing matrix**, not a complete configuration. You must configure propagation/association/synchronization across **both TRs**, define return paths, and filter route advertisements. With dynamic routes, ensure tables only learn allowed prefixes. With static routes, maintain them throughout their lifecycle. A shared network capable of intermediate forwarding must be controlled so it does not accidentally bridge prod and dev.

### 7.3. Why Cannot Segmentation Be Checked in One Direction Only?

Suppose `dev` has a route to `shared`, but `shared` lacks a return route to `dev`. Consequently, a TCP SYN from `10.65.20.10` may reach `10.66.20.20`, yet the TCP reply never returns to the source. Similarly, a network may be routable yet blocked by a firewall on port 443.

To verify a flow **A → B** works, check:

1. Route from A to B in the source VPC/IDC table.
2. Association of attachment A with a TR route table.
3. Route in that TR table to attachment B.
4. Return route from B to A in the destination VPC/IDC and corresponding TR tables.
5. Bidirectional security controls for the flow and an application actually listening at the destination.
6. If cross-Region, routes and status of the inter-region connection on both TRs, bandwidth, and policies.

## 8. Multi-Region Connectivity and DR Design

### 8.1. Two-Region Topology

~~~mermaid
flowchart LR
    subgraph A["Singapore"]
      AP["VPC prod 10.64.0.0/16"] --> TRA["TR SG"]
    end
    TRA -- "Inter-region connection" --> TRB["TR HK"]
    subgraph B["Hong Kong"]
      TRB --> DR["VPC DR 10.67.0.0/16"]
    end
    TRA -. "Routing policy / bandwidth" .-> TRB
~~~

Design steps:

1. Build a global IP plan and guarantee **zero overlap**.
2. Confirm Regions support Enterprise TR, available AZs, and data residency rules.
3. Attach VPC prod to TR Singapore and VPC DR to TR Hong Kong.
4. Create an inter-region connection between the two TRs.
5. Choose bandwidth/billing mode; set limits aligned with RPO/RTO and expected replication rate.
6. Configure routes in each direction—especially return paths—and restrict advertised prefixes.
7. Assess route impact inside each VPC, security groups, DNS, and firewalls.
8. Test with real applications; add link verification to the DR runbook.

### 8.2. Two Inter-Region Bandwidth Allocation Modes

| Mode | Billing/Control Mechanism | Best Suited When |
| --- | --- | --- |
| **Allocate from bandwidth plan** | Purchase a bandwidth plan and allocate bandwidth to the inter-region connection; billed by plan and lease duration | Steady, long-term services with relatively predictable peak demand |
| **Pay-by-data-transfer** | Billed per GB transferred between Regions via **Cloud Data Transfer (CDT)**; has a configurable bandwidth cap | Bursty traffic, testing, temporary links, or avoiding fixed commitments |

**Enterprise Edition** supports both modes within product terms/quotas; **Basic Edition** has different limits. Pricing, Mbps caps, quota availability, and Gold/Platinum lines vary by Region, time, and connection type. Never assume a single fixed bandwidth limit applies to every Region pair.

**Illustrative calculation:** You need to send 500 GB of logs/backups between two Regions per month. Average monthly bytes do not show **peak** bandwidth; if the system transfers 250 GB in one hour after an incident, you must size for throughput during that hour. When evaluating options, measure actual data, retransmission volume, peak bandwidth, and cost under the active billing mode.

### 8.3. Network Connectivity Does Not Equal Application High Availability

A system with a CEN inter-region connection can still fail to recover if:

- The DB lacks policy-compliant replication/backups.
- DNS or application endpoints have not shifted to the DR Region.
- Security groups in DR do not permit service flows.
- The application depends on hardcoded IPs from the primary Region.
- ECS/ACK/RDS capacity in DR is insufficient and quotas were not prepared.
- DR routes have not been allowed to be learned or advertised to production.

**RPO** (maximum tolerable data loss) and **RTO** (maximum tolerable recovery time) must be set by the business and verified through testing. CEN is one piece of a DR design; it does not satisfy RPO/RTO by itself.

## 9. Multi-Account and On-Premises Connectivity

### 9.1. Cross-Account Attachment

In enterprises, the central network account often differs from accounts owning production VPCs. When attaching a **cross-account** resource, the resource owner must authorize the designated account/TR following the **cross-account authorization** workflow.

Prerequisites to prepare:

- Account IDs of the CEN/TR owner and the VPC/VBR owner.
- RAM authorization, service-linked roles, or permissions per the network instance type's guide.
- Agreement on who pays **connection fees / data processing fees** when the tool lets you select the billing owner.
- Clear owners for updating route tables, security groups, and monitoring on both sides.

**Never share AccessKeys** as a workaround for cross-account authorization; use official roles/authorizations and least-privilege principles.

### 9.2. Hybrid via VPN or Express Connect?

| Criterion | **IPsec-VPN over Internet** | **Express Connect + VBR** |
| --- | --- | --- |
| Cloud connection | IPsec tunnels over public networks | Dedicated circuit per supported product and infrastructure |
| Transport security | IPsec encrypts tunnels when configured properly | Dedicated circuit is not end-to-end encrypted by default |
| Latency / stability | Depends on Internet routing and bandwidth at both ends | Depends on leased line, hardware, carrier, and topology |
| Best suited for | Labs, branch connectivity, flexible setups, or backup | Main data centers, long-term links, dedicated SLA/throughput needs |
| CEN component | IPsec connection attachment supported on Enterprise TR | VBR attachment (plus dedicated circuit) |
| Operations | Manage tunnels, IKE/IPsec parameters, BGP/static routes, keys | Manage VBR, physical circuit, BGP/static routes, network gear |

Many organizations deploy both for redundancy, but you must verify route preferences, BGP policies, prevent **asymmetric routing** through stateful inspection devices, and drill failover. Two links do not provide HA if they share a physical failure point or have misconfigured failover rules.

### 9.3. Hybrid Network Security

Because CEN routes across private infrastructure, do not assume data is already encrypted at the application layer. For architectures carrying sensitive data:

- Use **TLS/mTLS** or appropriate encryption in transit, even over dedicated links.
- Advertise only necessary CIDRs; avoid advertising the entire private address space unnecessarily.
- Segment networks with custom TR tables, routing policies, and firewalls/security groups.
- Restrict IAM/RAM access to CEN, TR, attachments, route tables, and VPN/VBR resources.
- Track routing and configuration changes via proper audit logs.
- Separate the platform team's network ownership from ECS, RDS, and application administration privileges.

## 10. Cost, Monitoring, and Scalability

### 10.1. Potential Fee Categories

Under Alibaba Cloud's current CEN billing model, primary cost components for **Enterprise Edition TR** include:

| Fee Category | Scope | How to Model |
| --- | --- | --- |
| **Connection fee** | Intra-region attachments such as VPC, VBR, VPN, ECR per product terms | Unit price × attachment count × connection hours |
| **Traffic processing fee** | Inbound traffic entering the TR from billable network instances | Rate per GB × billable traffic volume |
| **Inter-region bandwidth/data transfer fee** | Traffic across an inter-region connection | Bandwidth plan lease or per-GB via CDT depending on mode |
| **Related service fees** | VPN Gateway, Express Connect circuit, ECS, EIP, monitoring, etc. | Billed separately per product and configuration |

**Hypothetical calculation example (not an official Alibaba Cloud price list):**

- 3 VPC attachments in one Region over 30 days.
- Illustrative connection unit rate: **$0.01 USD/attachment/hour**.
- Reference connection fee: \(3 \times 30 \times 24 \times 0.01 = 21.60\) USD.
- If 200 GB of traffic incurs a processing fee at an illustrative rate of **$0.02 USD/GB**, illustrative traffic fee is **$4 USD**.
- Combined illustrative subtotal: **$25.60 USD**, **excluding** inter-region, other services, taxes, discounts, and actual billable items.

Use this calculation solely to understand invoice structure; before deploying, consult the **Billing Overview**, pricing calculator, and your specific Region pair.

### 10.2. What Drives Costs Up?

- Leaving unused attachments active.
- Sending large data volumes cross-Region or hairpinning through the TR repeatedly due to poor topology.
- Continuous replication, backups, log forwarding, or DB sync to another Region.
- Provisioning a larger bandwidth plan than needed or using pay-by-data-transfer for an unsuitable traffic pattern.
- Layering multiple VPN/Express Connect components that each incur charges.

Tag supported CEN/connection resources, allocate by **project/owner/costcenter**, and set budgets and alerts. Monitor actual traffic, as CIDRs and routes do not reveal how many GBs are transferred.

### 10.3. Monitoring Links

Signals to observe:

1. Status of the **Transit Router** and every network attachment.
2. Learned/synchronized route counts, route conflicts, and unexpected route changes.
3. Bandwidth utilization, throughput, latency, and inter-region packet loss.
4. Status of VPN tunnels, BGP sessions, or Express Connect circuits.
5. Application latency, DB/API connection errors, and service response times.
6. Costs per attachment/connection and data transfer.

Depending on service support, use **CloudMonitor**, CEN monitoring capabilities, and **NIS** for network diagnostics. Configure alerts with clear recipients and a runbook identifying the owner of each link.

### 10.4. Path Analysis and Live Testing

**NIS Path Analysis** evaluates paths between a source and destination based on network state and configuration—including routes, security groups, network ACLs, and forwarding resources.

Critical limitation: **Path Analysis does not send real traffic and does not test the data plane**. After configuration analysis shows a valid path, you must still test:

- Accessing the exact hostname/IP and TCP/UDP application port from the source host.
- Testing both forward and return paths, especially for data center, VPN, and DR links.
- Verifying DNS resolves to a reachable endpoint.
- Checking that the application or database actually processes requests.
- Re-measuring latency and throughput under realistic load after route/bandwidth changes.

## 11. Controlled CEN Deployment Procedure

The following procedure fits a lab or an approved rollout:

### Step 1 – Gather Requirements

List VPCs, accounts, Regions, owners, CIDRs, AZs, subnets, communicating sources/destinations, ports, and expected bandwidth. Document **allowed** flows and flows that **must be blocked**. For DR, document RPO/RTO and replication volume.

### Step 2 – Verify IPs and Permissions

- CIDRs of VPCs, IDCs, and pod/service networks do not overlap within the routed domain.
- RAM permissions exist to manage CEN/TR, plus cross-account authorization where needed.
- VPCs have valid vSwitches in supported AZs with free IPs for ENIs.
- VBR/VPN/ECR/CCN products are supported in the chosen Region and edition.
- Identify payer account, billing mode, and budget.

### Step 3 – Create CEN and TR

In the CEN console, create a CEN instance or select an approved one. Create an Enterprise Edition TR in each Region needing connectivity. A CEN instance has one TR per Region; verify edition and settings after creation.

### Step 4 – Create Attachments

Attach VPCs to the TR in the same Region, choosing vSwitches/AZs. For on-premises, attach VBR via Express Connect or IPsec-VPN connections (following each type's workflow). For cross-account resources, complete authorization first.

### Step 5 – Design Route Tables

Decide between system and custom tables, assign associations per attachment, configure propagation from necessary sources, and inspect learned routes. Do not blindly keep all automatic options if prod/dev isolation is required.

### Step 6 – Configure Source/Destination Network Routes

Check that VPC route tables have next hops pointing to the TR for target networks. Enable route synchronization or add manual routes as supported. Ensure return routes reach the source accurately, and confirm routing policies do not accidentally filter out required prefixes.

### Step 7 – Inter-Region Connectivity

If spanning Regions, create an inter-region connection between the two TRs. Select the bandwidth mode, verify bidirectional route advertisement, quotas, costs, and any cross-border requirements.

### Step 8 – Verify Security and Application Flows

Review security groups, ACLs, firewalls, TLS/mTLS, and IAM/RAM. Test both allowed flows and flows that must be blocked; use NIS Path Analysis for configuration checks, followed by data-plane tests.

### Step 9 – Operations

Create dashboards/alerts, incident runbooks, route change management, route conflict resolution procedures, and cost reports. In a lab environment, clean up only the resources you created per your permissions and check for lingering connection charges.

## 12. Comprehensive Exercise: Connecting Production, Shared, IDC, and DR

**Context:** An e-commerce company operates:

| Network Segment | CIDR | Hypothetical Components |
| --- | --- | --- |
| **VPC shop-prod (Singapore)** | 10.64.0.0/16 | API ECS 10.64.16.10, private RDS |
| **VPC shop-dev (Singapore)** | 10.65.0.0/16 | Test API 10.65.16.10 |
| **VPC shared (Singapore)** | 10.66.0.0/16 | Logging 10.66.20.20 |
| **Data center** | 10.0.0.0/12 | Legacy system 10.1.20.20 |
| **VPC DR (Hong Kong)** | 10.67.0.0/16 | Standby app 10.67.16.10 |

**Requirements:** prod → shared, prod ↔ IDC, prod ↔ DR; dev → shared; **dev must not access prod, IDC, or DR**. Intra-region and inter-region VPC/IDC connectivity must go through CEN/TR. The platform team wants cost tracking and link-loss drills.

### Task A – Draw the Topology

Draw a diagram containing at least:

1. One **CEN instance**.
2. Enterprise Edition **TR Singapore** and **TR Hong Kong**.
3. Four VPC attachments in the respective Regions.
4. One on-premises attachment via **VBR/Express Connect** or **IPsec-VPN**.
5. One **inter-region connection** between the two TRs.
6. Custom route tables or policies restricting dev flows.

Explain why VPC peering does not need to be created for every VPC pair in this model.

### Task B – Build the Route Table Matrix

Fill in for each flow:

| Flow | Source Route → TR | TR to Destination | Return Route | Expected Outcome |
| --- | --- | --- | --- | --- |
| Prod 10.64.16.10 → Shared 10.66.20.20 | Yes | Has 10.66.0.0/16 | Has 10.64.0.0/16 | **Allow** |
| Dev 10.65.16.10 → Shared 10.66.20.20 | Yes | Has 10.66.0.0/16 | Has 10.65.0.0/16 | **Allow** |
| Dev 10.65.16.10 → Prod 10.64.16.10 | May enter TR | **No route / blocked by policy** | N/A | **Deny** |
| Prod 10.64.16.10 → IDC 10.1.20.20 | Yes | Has 10.0.0.0/12 | Has 10.64.0.0/16 | **Allow** |
| Prod 10.64.16.10 → DR 10.67.16.10 | Yes | Inter-region connection | Return route via TR Hong Kong | **Allow** |

After the route columns, add a **security group/firewall** column, because having a route is only a necessary condition. For RDS communication, open the DB port only from actual consumer sources.

### Task C – Diagnose an Incident

Scenario: after attaching the shared VPC, prod ECS cannot connect to logging service `10.66.20.20:443`.

Check sequentially:

1. Do CIDRs overlap? `10.64/16` and `10.66/16` are distinct.
2. Does the prod vSwitch/ECS route table have a next hop to the TR for `10.66/16` or a valid covering route?
3. Is the prod attachment associated with **rt-prod**?
4. Has **rt-prod** propagated `10.66/16` from shared?
5. Is the shared attachment associated with a table containing the return route `10.64/16`?
6. Do the shared security group and firewall allow TCP/443 from prod sources?
7. Is the logging service listening on TCP/443 on the right IP?
8. What does NIS Path Analysis report? Does a live TCP test succeed?

If you fix it merely by enabling route propagation while the source VPC still lacks a route to the TR, the outage **may persist**. This is how you distinguish routes learned on the TR from routes inside the VPC.

### Task D – Estimate and Safeguard Costs

Draft an estimate table covering VPC/VBR/VPN attachment counts, usage hours, GB processed through TR, inter-region GB volume, peak Mbps, and bandwidth plan vs. pay-by-data-transfer. Compare two scenarios:

- **Steady scenario:** Continuous replication, fairly uniform traffic → evaluate a bandwidth plan.
- **Bursty scenario:** Large transfers only during DR tests → evaluate pay-by-data-transfer and bandwidth caps.

Do not generate real traffic or purchase an actual bandwidth plan in a lab. The exercise requires **explaining the formulas and metrics to measure**, not incurring service charges.

### Pass Criteria

A design passes when it includes a clear network diagram and flow matrix; valid forward/return routes; prod/dev segmentation; valid cross-account permissions; an HA plan, cost limits, and live traffic test procedures. For inter-region, RPO/RTO and application recovery must be addressed separately.

## 13. Common Mistakes

| Mistake | Symptom | Resolution |
| --- | --- | --- |
| **Overlapping VPC/on-premises CIDRs** | CEN route conflict, unreachable target network | Re-plan addressing; if NAT is mandatory, design explicit mappings and test bidirectionally |
| **VPC attached but missing VPC route to TR** | TR has the route, yet ECS does not send packets to the attachment | Check VPC route table, auto routes, or static routes |
| **Confusing association with propagation** | Route exists in one table while traffic consults another | Check attachment association and which route table holds the route |
| **Missing return route** | SYN reaches destination, yet TCP times out | Add return route on the corresponding VPC/TR/VBR/VPN |
| **Auto-propagating routes too broadly** | Dev unexpectedly sees routes to production | Use custom tables, routing policies, and review default settings |
| **Security group/ACL block** | Ping or routes look valid, yet application TCP fails | Open exact source, port, direction, and verify app listener |
| **Insufficient IPs for TR ENIs** | VPC attachment creation fails | Pick a vSwitch with free IPs in a supported AZ |
| **Wrong TR edition** | Missing custom route tables or VPN attachments | Verify Enterprise vs. Basic Edition and Region support |
| **Forgot inter-region connection** | Two VPCs in different Regions attached to TRs cannot communicate | Create connection between TRs, set bandwidth, and check bidirectional routes |
| **Insufficient inter-region bandwidth or quota** | Low throughput, packet loss, or slow transfers | Monitor usage and adjust bandwidth/quota per connection mode |
| **Sensitive data unencrypted on link** | Missing TLS/mTLS at application layer over private link | Add appropriate data-in-transit encryption |
| **Over-relying on Path Analysis** | Simulation reports reachable, yet app still fails | Test data plane, DNS, services, and permissions at both ends |
| **Not measuring attachment and traffic cost** | Bills jump after adding VPCs/DR | Track connection-hours, GB processing, and inter-region transfer |

## 14. Self-Check Questions

**1. How many Transit Routers can a single CEN instance have in the same Region?**

At most **one TR per Region** within the same CEN instance. One CEN instance can use TRs across multiple Regions for inter-region connectivity.

**2. Two VPCs are attached to an Enterprise TR—why might they still fail to communicate?**

Possible causes include missing VPC-to-TR routes, missing association or propagation, missing return routes, overlapping CIDRs, or security group/ACL blocks. Attachment is only part of the configuration.

**3. How does association differ from propagation?**

**Association** selects the table the TR uses to forward traffic entering from an attachment. **Propagation** determines which routes a route table learns from an attachment.

**4. Is route synchronization the same as propagation?**

No. Propagation pushes routes from a network instance **into a TR table**, whereas synchronization pushes routes from a TR table **out to a supported network instance**.

**5. Can a `10.64.0.0/16` VPC and a `10.64.128.0/17` VPC connect directly via CEN without handling overlap?**

No. The `/17` block falls inside `/16`; the two networks overlap, causing routing conflicts. Re-plan addressing or implement an explicit address-translation design.

**6. How do custom route tables help separate dev and prod?**

They allow dev and prod attachments to consult different tables, each learning/receiving only permitted routes. Security groups/firewalls are still required for enforcement.

**7. Does a CEN inter-region connection automatically replicate RDS and fail over applications?**

No. It provides network connectivity. Data replication, DNS redirection, standby capacity, and DR runbooks belong to the application/data layer.

**8. When inter-region traffic is very uneven, which billing mode should be evaluated?**

Compare **pay-by-data-transfer** with a **bandwidth plan** based on total GB, peak Mbps, duration, pricing, and quotas for that Region pair; do not decide on average GB alone.

**9. Does NIS Path Analysis confirm live traffic succeeds, or only check configuration?**

NIS Path Analysis evaluates **paths based on state and configuration** without sending real packets. Live TCP/UDP and application tests must follow.

## 15. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **CEN** | Cloud Enterprise Network, Alibaba Cloud's private network connectivity service |
| **TR / Transit Router** | CEN's routing component within a Region |
| **VPC attachment** | Connects a VPC to a TR in the same Region |
| **VBR** | Virtual Border Router, component linked to Express Connect in hybrid networks |
| **ECR** | Express Connect Router, Express Connect connectivity component in supported topologies |
| **CCN** | Cloud Connect Network, connectivity model for supported enterprise network scenarios |
| **IPsec-VPN** | Network connectivity over encrypted IPsec tunnels |
| **Inter-region connection** | Connects two Transit Routers in two different Regions |
| **Association** | Binds an attachment to the TR route table used for forwarding lookups |
| **Propagation** | TR route table learning routes from an attachment |
| **Route synchronization** | Syncing routes from a TR to a network instance where supported |
| **Routing policy** | Rules filtering/modifying route advertisements |
| **ENI** | Elastic Network Interface, virtual network interface used to bind network resources |
| **Hub-and-spoke** | Architecture where multiple spoke networks connect through a central routing hub |
| **NIS** | Network Intelligence Service, network path analysis and diagnostics tool |
| **CDT** | Cloud Data Transfer, usage-based data billing mechanism in supported scenarios |
| **RPO/RTO** | Recovery Point Objective (tolerable data loss) / Recovery Time Objective (target recovery time) |

## Official References

The Alibaba Cloud pages below were cross-checked against documentation updated in **2026**. Menu names, pricing, quotas, edition features, and regional availability may change; verify in the console before live deployment.

1. [Transit routers and how they work](https://www.alibabacloud.com/help/en/cen/product-overview/how-transit-routers-work).
2. [Create and manage Transit Routers](https://www.alibabacloud.com/help/en/cen/user-guide/transit-routers).
3. [Create a VPC connection](https://www.alibabacloud.com/help/en/cen/user-guide/connect-vpcs).
4. [Route propagation](https://www.alibabacloud.com/help/en/cen/user-guide/route-learning).
5. [Route synchronization](https://www.alibabacloud.com/help/en/cen/user-guide/route-synchronization).
6. [Custom Transit Router route tables](https://www.alibabacloud.com/help/en/cen/user-guide/custom-route-tables).
7. [Routing policies](https://www.alibabacloud.com/help/en/cen/user-guide/routing-policy-overview/).
8. [Create an inter-region connection](https://www.alibabacloud.com/help/en/cen/user-guide/manage-inter-region-connections).
9. [Create a VBR connection](https://www.alibabacloud.com/help/en/cen/user-guide/connect-vbrs).
10. [Connect on-premises via IPsec-VPN](https://www.alibabacloud.com/help/en/cen/user-guide/attach-an-ipsec-vpn-connection-to-a-transit-router).
11. [Example of hybrid connectivity in a single Region](https://www.alibabacloud.com/help/en/cen/getting-started/connect-network-instances-in-the-same-region).
12. [CEN billing overview](https://www.alibabacloud.com/help/en/cen/product-overview/billing-rules).
13. [Use NIS Path Analysis for diagnostics](https://www.alibabacloud.com/help/en/cen/user-guide/work-with-the-reachability-analyzer).
14. [Alibaba Cloud VPC route tables](https://www.alibabacloud.com/help/en/vpc/vpc-route-table/).

**Takeaway:** CEN provides the private connectivity foundation, Transit Router determines how packets are forwarded between attachments, and route tables define reachability boundaries. For a hybrid or multi-region system to operate reliably, you must combine **non-overlapping CIDRs**, **correct forward/return routes**, **least-privilege access controls**, **availability monitoring**, and **connection cost governance**.
