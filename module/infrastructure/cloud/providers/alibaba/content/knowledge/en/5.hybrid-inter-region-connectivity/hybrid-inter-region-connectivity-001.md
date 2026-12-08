# Choosing Between VPC Peering, CEN, VPN Gateway, and Express Connect on Alibaba Cloud

## 1. Context and Learning Objectives

Applications on Alibaba Cloud rarely operate within a single VPC. When an enterprise has a Production VPC, a Development VPC, shared services, multiple Regions, or an on-premises data center, architects must choose the appropriate connectivity method. A poor connectivity choice can lead to hard-to-control routing, unstable links, an expanded attack surface, or sharply increased cross-region costs.

In the **Hybrid and Inter-Region Connectivity** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, we compare four key options:

1. **VPC Peering Connection:** direct connection between two VPCs over Alibaba Cloud's private network.
2. **Cloud Enterprise Network (CEN):** a multi-network connectivity platform based on **Transit Router (TR)** and centralized routing management.
3. **VPN Gateway / IPsec-VPN:** encrypted VPN tunnels, commonly used for site-to-site connectivity between a data center and the cloud; IPsec also has a mode that attaches directly to TR.
4. **Express Connect:** dedicated connectivity over physical circuits between an enterprise network and an Alibaba Cloud access point, combined with components such as Virtual Border Router (VBR), Express Connect Router (ECR), or TR depending on the architecture.

After this lesson, learners can select a service based on topology, number of VPCs, number of Regions, throughput, latency, encryption, HA, operations, and budget; explain packet paths; build CIDR/route tables; and design hybrid networks serving ECS, OSS, RDS, ACK, serverless, and event-driven systems.

**Fundamental principle:** Having network-layer connectivity does not mean applications can automatically access each other. The path is also governed by bidirectional routing, Security Groups, Network ACLs, firewalls, DNS, IAM, and the target service's own policies.

## 2. Classifying Requirements Before Choosing a Technology

A good starting point is identifying the **two endpoints of the connection** and the complexity of the network.

| Requirement | Example | Options to Consider |
| --- | --- | --- |
| Two VPCs communicating privately, same Region | Application VPC calling internal APIs in a shared VPC | VPC Peering |
| Two VPCs in different Regions | Production in two Regions synchronizing private services | Inter-region VPC Peering or CEN |
| Multiple VPCs, multiple units, requiring rule-based connectivity | Production, Analytics, Security, Shared Services | CEN with Transit Router |
| A branch/data center connecting to the cloud over the Internet | Office accessing private applications | IPsec-VPN via VPN Gateway or TR |
| Multiple VPCs must reach the same on-prem network | Data at an IDC serving multiple VPCs/Regions | IPsec-VPN attached to TR + CEN, or Express Connect + CEN/ECR |
| High, stable, predictable hybrid traffic | Large data synchronization and transactions requiring stability | Express Connect, optionally with VPN backup |

Do not conflate the decision axes: **VPC Peering/CEN** primarily solves connecting cloud networks; **VPN/Express Connect** solves getting into Alibaba Cloud from an external network. They can be combined: Express Connect brings the IDC into the cloud; CEN then distributes routes to multiple VPCs.

## 3. VPC Peering: Direct Connection Between Two VPCs

### 3.1. How It Works

According to Alibaba Cloud documentation, VPC peering supports **same-account or cross-account**, **same-region or inter-region** connections. Two VPCs are isolated by default; after creating a peering connection, outbound and return routes must be configured so resources can communicate using private IP addresses.

```text
VPC A 10.10.0.0/16                  VPC B 10.20.0.0/16
┌─────────────────┐                ┌─────────────────┐
│ ECS A           │                │ API B           │
│ Route:          │                │ Route:          │
│ 10.20.0.0/16    │                │ 10.10.0.0/16    │
│   → Peering AB  │<-- Peering --> │   → Peering BA  │
└─────────────────┘                └─────────────────┘
```

If across accounts, the owner of the peer (accepter) VPC needs to accept the peering request following the console/API workflow. Routes must be configured on the route tables associated with the vSwitches hosting the workloads. Then verify Security Groups/ACLs, application permissions, and DNS at both ends.

### 3.2. Decisive Characteristics

- **Point-to-point:** directly connects two VPCs; easy to understand and suitable for small topologies.
- **Non-transitive routing:** if A peers with B and B peers with C, A does **not** automatically reach C through B. To connect A–C via peering, a separate A–C peering connection with the necessary routes must be established.
- **No overlapping CIDRs:** the two peered VPCs must have compatible, non-overlapping CIDR blocks; secondary CIDRs and planned expansion ranges must also be considered according to product capabilities.
- **Does not automatically open ports:** private connectivity still requires network policies for each workload.
- **Location-dependent cost:** per current documentation, intra-region connection/data exchange is billed differently from inter-region; cross-region traffic may incur data transfer fees. Always check the pricing/CDT schedule at deployment time.

### 3.3. When Should You Use It?

Choose peering when there are **few VPCs**, communication relationships rarely change, transitive routing is not needed, and you want easy-to-control configuration. For example, an application VPC reading an internal service placed in another VPC in the same Region.

If there are (n) VPCs and every pair must connect directly, the number of full-mesh connections is (n(n-1)/2). With 2 VPCs that is 1 connection; 5 VPCs is 10; 10 VPCs is 45. As the number of VPCs grows, the volume of peering/route configuration and troubleshooting increases rapidly. This is a sign to consider CEN.

### 3.4. Common Mistakes

- Creating a peering connection but forgetting the return route.
- Configuring the wrong route table for the source/destination vSwitch or using the wrong destination CIDR.
- Having overlapping CIDRs between the two VPCs, preventing clear path construction.
- Assuming B acts as a transit network between A and C even though peering is non-transitive.
- Routes are open, but Security Groups, Network ACLs, or application firewalls block the traffic.

## 4. CEN: Large-Scale Connectivity via Transit Router

### 4.1. Components of CEN

**Cloud Enterprise Network** provides private connectivity across multiple VPCs, across Regions, and from cloud to on-premises via appropriate network attachments. In the current model:

1. **CEN Instance** is the enterprise network management scope.
2. **Transit Router (TR)** is the routing component within a Region that accepts attachments from supported network instances.
3. **Network Instance Connection/Attachment** connects a VPC, VBR, ECR, IPsec-VPN, or other supported network type to a TR when permitted by the Region/edition.
4. **Inter-region Connection** connects TRs in two Regions and has corresponding bandwidth/billing configurations.
5. **TR Route Table, association, route learning/propagation** control which networks are visible to and reachable from which networks.

```mermaid
flowchart LR
    subgraph R1["Region A"]
       VA["VPC Apps\n10.10.0.0/16"]
       VS["VPC Shared\n10.11.0.0/16"]
       TA["Transit Router A"]
       VA --- TA
       VS --- TA
    end
    subgraph R2["Region B"]
       VB["VPC Analytics\n10.20.0.0/16"]
       TB["Transit Router B"]
       TB --- VB
    end
    TA <-->|"Inter-region connection"| TB
```

Each attachment and inter-region connection must have appropriate routes. The diagram does not imply that all VPCs will automatically reach each other after attachment; the outcome depends on association, route learning, propagation, route policies, and security restrictions. A TR has a system route table and, with a supported edition, can use custom route tables to isolate network groups.

### 4.2. Why Is Hub-and-Spoke Useful?

When there are many VPCs, CEN reduces the number of logical links to manage by connecting networks into a TR in a hub-and-spoke model. An enterprise can have `Production`, `NonProduction`, `Security`, and `Shared Services` groups without having to create peering for every pair.

However, **a shared hub does not mean all spokes can communicate freely**. A good architecture must enforce segmentation rules; for example, Dev may only access testing tools in Shared Services and have no route to Production databases.

| CEN Operation | Purpose | What to Verify |
| --- | --- | --- |
| Attach VPC to TR | Bring the VPC network into the connectivity domain | Correct account, Region, and vSwitches/subnets per attachment requirements |
| Associate attachment with route table | Determine which route table is used to forward incoming traffic | Do not attach to a sensitive group's route table by mistake |
| Route learning/propagation | Receive or advertise CIDRs between components | Do not propagate unauthorized prefixes |
| Inter-region connection | Connect TRs in different Regions | Bandwidth, quota, line type, bidirectional routes |
| Routing policy/segmentation | Allow or restrict paths and control route advertisement | Test both allowed paths and paths that must be blocked |
| Monitoring/logging | Observe status, errors, capacity, and route changes | Alerts routed to the right team with sufficient data for investigation |

Alibaba Cloud offers Transit Router editions with different capabilities and regional availability. **Enterprise Edition** is suited for designs requiring custom route tables and advanced routing governance; verify the available edition, deployment region, attachment limits, and vSwitch requirements before configuring.

### 4.3. Inter-Region CEN

To connect VPCs across two Regions via CEN, the general design is:

```text
VPC A -> TR Region A -> Inter-region connection -> TR Region B -> VPC B
```

You need a TR in each Region, VPC attachments on both sides, an inter-region connection, and valid routes. Data traverses the private network according to service capabilities; **CEN does not automatically replicate RDS, OSS, sessions, or application data**. If DR is required, replication, backups, and traffic failover must be configured per service.

Costs typically have multiple components: intra-region attachment/connection fees, traffic processing fees, and inter-region bandwidth or data transfer fees depending on the billing mode. Do not compare only per-connection pricing while ignoring actual data volume.

### 4.4. When Should You Use It?

CEN is appropriate when:

- You have many VPCs, multiple accounts, or multiple Regions, and the topology changes frequently.
- You have shared networks and need to isolate application groups using route tables/policies.
- You want centralized connectivity to an IDC via VPN or Express Connect, then controlled forwarding to multiple VPCs.
- You need centralized route governance and observability instead of many point-to-point peering links.

In return, you need operational skills for TR route tables, propagation, cross-account permissions, quotas, and cost management. A routing error at the hub can impact many workloads; review carefully and roll out in narrow scopes.

## 5. VPN Gateway and IPsec-VPN: Encrypted Connectivity to External Networks

### 5.1. Nature of IPsec-VPN

IPsec-VPN creates encrypted tunnels between an enterprise gateway device (**Customer Gateway**) and an Alibaba Cloud endpoint. It is a common way to connect a data center or office to a VPC over the Internet or a transport environment supported by the IPsec mode.

```text
Office / IDC 172.16.0.0/16
        |
  Customer Gateway
        |
   IPsec tunnels (IKE/IPsec, encrypted)
        |
  Alibaba Cloud gateway / TR
        |
  VPC 10.10.0.0/16
```

Both sides must agree on IKE/IPsec parameters, authentication keys, peer addresses, algorithms, and routing mode. Both ends also need routes to the peer CIDR, appropriate policies/firewalls, and capable Internet connectivity and on-prem equipment.

### 5.2. Distinguishing the Two IPsec Binding Modes

In current documentation, Alibaba Cloud IPsec-VPN has two main attachment modes—avoid treating them as identical:

| Characteristic | IPsec Attached to **VPN Gateway** | IPsec Attached to **Transit Router** |
| --- | --- | --- |
| Cloud attachment point | A VPN Gateway instance bound to a VPC | An IPsec connection attached directly to a TR, **no VPN Gateway instance required** |
| Suitable scenario | IDC to a single VPC or relatively compact topology | IDC needing access to multiple VPCs, with CEN/route policies |
| Current dual-tunnel behavior | Active/standby | Both tunnels operate in ECMP when conditions are met |
| Route orchestration | Follows VPN Gateway model, routes, and associated tunnel config | Via TR route table/association/propagation and IPsec config |
| Features/limits | Depends on Standard/Enhanced and Region | Depends on Enterprise TR, Region, and supported features |

With VPN Gateway dual-tunnel, one tunnel typically carries traffic while the other acts as standby. With TR-attached dual-tunnel IPsec, both tunnels can carry traffic simultaneously via ECMP; when one tunnel fails, the other takes over according to routing capabilities. **Both tunnels must be configured and operational** to leverage redundancy. Some legacy VPN resources use a single-tunnel model and require an upgrade plan.

When a Region has multiple AZs, the two tunnels are designed to be distributed across multiple AZs in supported modes; however, end-to-end availability still depends on the Internet link, Customer Gateway, ISP, and on-prem network equipment.

### 5.3. Static Routes and BGP

For small networks, static routing may suffice: define CIDRs at each end and point them to the appropriate VPN connection. When there are many prefixes or dynamic failover is needed, consider BGP if supported by the edition and VPN mode. BGP does not replace prefix review; you must control which networks are advertised and path preferences to avoid routing loops or accepting unintended routes.

Example connectivity requirement:

```yaml
# Design record, not an API config or deployment file
on_prem_cidr: 172.16.0.0/16
cloud_vpc_cidr: 10.10.0.0/16
connectivity: ipsec-vpn
cloud_attachment_mode: transit-router
routing: bgp-if-supported
security:
  - "Use approved IKE/IPsec algorithms and protect shared keys"
  - "Restrict traffic to approved destination ports and networks"
availability:
  - "Configure and test both tunnels"
  - "Check on-prem gateway and ISP redundancy"
```

This template is only for documenting requirements. Actual configuration must follow the IPsec-VPN console/API specifications, and pre-shared keys should never be placed in documentation or source code.

### 5.4. Pros and Cons

IPsec-VPN deploys flexibly and is often suitable as an initial connection, branch connectivity, or a backup path for a dedicated line. On the other hand, when running over the Internet, **latency, jitter, packet loss, and ISP quality** are harder to guarantee than on a dedicated circuit. Bandwidth is also affected by encryption hardware, service specs, tunnel count, overhead, and links at both ends.

If the requirement is **encryption**, IPsec provides tunnel encryption. If the requirement is a **stable, high-throughput dedicated link**, evaluate Express Connect; these two requirements are distinct and can coexist.

## 6. Express Connect: Dedicated Connectivity for Hybrid Systems

### 6.1. Connection Architecture

**Express Connect** provides dedicated connectivity over physical line infrastructure between on-premises and Alibaba Cloud, keeping dedicated-circuit traffic off the public Internet. Key components in current documentation:

- **Express Connect Circuit / Physical Connection:** physical circuit/connection to an Alibaba Cloud access point.
- **Access Point:** location housing access devices supported by Alibaba Cloud; must be selected based on Region, carrier, location, and port requirements.
- **Virtual Border Router (VBR):** border routing component on the cloud side bound to the physical connection.
- **Express Connect Router (ECR)** or **CEN Transit Router**: components that can be combined to further connect the on-prem network to VPCs according to a supported topology.

```text
On-prem IDC 172.16.0.0/16
     |
Customer Router (BGP / route)
     |
Private physical circuit (carrier / colocated link)
     |
Alibaba Cloud Express Connect access point
     |
VBR ---- ECR / TR (depending on architecture)
               |
       VPC A / VPC B / inter-Region via CEN
```

Express Connect supports high-speed link designs with more predictable latency than standard Internet options and suits always-on hybrid systems. However, **a dedicated path does not by default mean data is encrypted end-to-end**. If security requirements demand encryption in transit, apply TLS/HTTPS or an appropriate network/application-layer encryption mechanism.

### 6.2. Routing and Redundancy Design

With a dedicated circuit, the network team typically coordinates connection addressing, BGP/ASN or supported routing, port configuration, VLANs, and paths to the VBR/ECR/TR. These details depend on the circuit type, carrier, and Region.

For critical systems, a single circuit remains a single point of failure. Consider:

1. Two distinct physical paths, ideally traversing independent devices/access points/carriers where feasible.
2. Two Customer Routers and redundant power/ports.
3. Clearly designed and tested BGP and route preference/failover rules.
4. IPsec-VPN as a backup connection or a second dedicated circuit, with sufficient bandwidth to sustain minimum service levels.
5. Monitoring circuit status, BGP, packet loss, latency, throughput, and active routes.

You must run actual failover tests: disconnect one circuit in an authorized environment and verify whether packets shift to the remaining path, and whether convergence time, security, and bandwidth meet targets.

### 6.3. When to Choose Express Connect?

Suitable when the IDC and cloud exchange data continuously, with high/steady traffic volumes, low-latency requirements, and established enterprise network processes. In return, cost and deployment lead time typically include cloud services, hardware/ports, carrier circuits, line fees, and ongoing operations. Not every one-off test connection requires a dedicated physical line.

## 7. Comparison Table of the Four Options

| Criterion | VPC Peering | CEN + TR | IPsec-VPN | Express Connect |
| --- | --- | --- | --- | --- |
| Primary scope | VPC ↔ VPC | Multiple VPCs/networks, multi-Region, hybrid | IDC/branch ↔ cloud | IDC ↔ cloud via dedicated circuit |
| Intra-region connectivity | Yes | Yes | Yes, depending on topology | Yes, when attached to appropriate VPC/TR |
| Inter-region connectivity | Yes | Yes, via inter-region connection | Can combine with TR/CEN to reach other Regions | Can combine with TR/CEN to reach other Regions |
| Transitive routing | No over peering | Yes, per permitted routes/attachments | Via cloud attachment and designed routing | Via ECR/TR/CEN when configured |
| Relies on public Internet for data path | No, under private peering model | No, under private CEN network model | Typically yes for public IPsec; some private modes supported | No, uses dedicated circuit |
| Built-in encryption per described mechanism | Not an encrypted VPN by default | Not an encrypted VPN by default | Yes, via IKE/IPsec | Dedicated circuit does not provide end-to-end encryption by default |
| Centralized routing management | Low, per VPC pair | High, via TR route tables/policies | Depends on VPN Gateway vs. TR binding | Via combined routers |
| Suitable topology | Small, infrequently changing | Large, complex, scalable | One/many hybrid sites needing secure tunnels | High-volume, steady hybrid traffic |
| Notable costs | Inter-region data transfer if applicable | Connections, traffic processing, inter-region | Gateway/IPsec, bandwidth, and data | Circuit, ports, carrier, router components |

**Note on reading the table:** this is an architectural role comparison. Details on cross-account connectivity, maximum VPCs, bandwidth, encryption types, supported Regions, and pricing schedules vary by edition, time, market, and service terms. Do not use this table as a substitute for checking current quotas and pricing.

## 8. Decision Tree

```mermaid
flowchart TD
    A["Which networks need to connect?"] --> B{"Is there an on-prem IDC / branch?"}
    B -->|No| C{"Only a few VPCs, simple topology?"}
    C -->|Yes| P["Consider VPC Peering"]
    C -->|No| N["Consider CEN + Transit Router"]
    B -->|Yes| D{"Need a stable dedicated circuit / high throughput?"}
    D -->|Yes| E["Consider Express Connect"]
    D -->|No| V["Consider IPsec-VPN"]
    E --> F{"Must IDC reach multiple VPCs/Regions?"}
    V --> F
    F -->|Yes| H["Add CEN / TR per topology"]
    F -->|No| G["Verify routes, HA, security, and cost"]
    H --> G
    P --> G
    N --> G
```

The diagram suggests an **initial choice** and is not meant to replace detailed design. For example, a company with few VPCs but strict route governance requirements may still choose CEN; a company with Express Connect may still use IPsec-VPN as a backup.

## 9. Reference Architectures

### 9.1. Two VPCs Needing Direct Connectivity

**Context:** Production `10.10.0.0/16`, Shared Services `10.20.0.0/16`, same Region. Production needs to call internal APIs in Shared Services.

**Choice:** VPC Peering.

**Logical configuration:**

```text
VPC-Prod route table:
  Destination 10.20.0.0/16 -> VPC Peering Connection

VPC-Shared route table:
  Destination 10.10.0.0/16 -> VPC Peering Connection

Security controls:
  Shared API 10.20.1.10:443 accepts only from approved Production sources
  All other ports and hosts remain blocked per policy
```

Both VPCs must use non-overlapping CIDRs; both forward/return routes and Network ACLs/Security Groups must be valid. CEN is unnecessary for a simple topology if peering meets the requirements.

### 9.2. Multiple VPCs Across Two Regions

**Context:** Region A has `Prod-App 10.10.0.0/16`, `Security 10.11.0.0/16`; Region B has `Analytics 10.20.0.0/16`, `Shared-Tools 10.21.0.0/16`.

**Choice:** CEN, a TR in each Region, and an inter-region connection.

**Routing design:** allow Prod-App to send aggregated data to Analytics on approved ports; Security can read logs from the VPCs; Dev/Shared-Tools has no direct route to sensitive Production databases. Clearly document which route table each attachment binds to, which prefixes are learned/advertised, and rules prohibiting reachability between groups.

**Security:** each VPC still needs Security Groups, service policies, IAM, and application encryption. **CEN provides a private path, not a data replication mechanism**; application data synchronization must be implemented separately.

### 9.3. IDC to a Single VPC with IPsec-VPN

**Context:** Office `172.16.0.0/16` needs to access private APIs in VPC `10.10.0.0/16`, moderate traffic, prioritizing flexible deployment.

**Choice:** IPsec-VPN attached to VPN Gateway.

**Logical configuration:** create a Customer Gateway with the on-prem device's public address, choose dual-tunnel IPsec, configure matching IKE/IPsec parameters, advertise or set static routes on both ends, and restrict destinations/ports from the office to the API. Verify both tunnels, test routing failover, and test IDC device failure. Do not assume raw Internet bandwidth equals usable tunnel throughput.

### 9.4. IDC Connecting to Multiple VPCs and Scaling Inter-Region

**Context:** IDC `172.16.0.0/16` serves `Orders-Prod`, `Payments`, and `Analytics` across two Regions; requires long-term operation and high data volume.

**Choice:** Express Connect to Alibaba Cloud, VBR/ECR, and/or TR/CEN to connect approved VPCs. Consider two independent circuits or a backup VPN path per RTO.

```text
IDC / Core Router
    |           \
    |            \  Backup IPsec VPN (if designed)
Express Connect  \
    |             \
VBR / ECR -------- TR Region A ------ VPC Orders
                     |
              Inter-region
                     |
                 TR Region B -------- VPC Analytics
```

**Operational conditions:** coordinate ISP, circuit, and routing/BGP; apply route filters per group; verify primary/backup path priority, encryption of sensitive data, and cross-region cost impact.

## 10. General Design Principles

### 10.1. Non-Overlapping CIDRs

Before connecting, build an IP plan for all VPCs, branches, and IDCs:

| Network | Example CIDR | Role |
| --- | --- | --- |
| VPC Prod Region A | `10.10.0.0/16` | Production applications |
| VPC Security Region A | `10.11.0.0/16` | Audit and monitoring |
| VPC Analytics Region B | `10.20.0.0/16` | Data analytics |
| VPC Tools Region B | `10.21.0.0/16` | CI/CD and tooling |
| On-premises | `172.16.0.0/16` | Data center |

The networks in the table do not overlap. In practice, you must also account for secondary IPv4 ranges, IPv6, NAT, pod/container addresses, remote offices, and future CIDR blocks. With peering, CIDR overlap is a direct blocker; with a CEN hub or hybrid network, CIDR overlap causes ambiguous routing or restrictions depending on service capabilities.

**Do not solve CIDR conflicts merely by adding a broader prefix route.** If re-addressing is impossible, carefully evaluate NAT/translation mechanisms or flow isolation based on service capabilities, keeping in mind DNS and operational consequences.

### 10.2. Bidirectional Routing and Asymmetry

When packets travel from an IDC to an ECS inside a VPC, verify that:

1. The IDC has a route to the destination VPC/endpoint.
2. The VPN/VBR/TR gateway accepts and advertises the route as designed.
3. The VPC/vSwitch route table has a return route to the IDC CIDR.
4. Firewalls, Security Groups, Network ACLs, and applications allow all required directions.
5. The return path does not veer onto a different link causing stateful devices or tunnel checks to drop packets.

The key point is the **forward path and return path**. In multi-homed, ECMP, or primary/backup setups, asymmetric routing can break connections even when every individual link is healthy.

### 10.3. Least-Privilege Access Restrictions

- Only open network paths to required services; do not advertise entire networks by default without justification.
- VPC Security Groups and Network ACLs must still restrict source/destination/port.
- Grant least-privilege RAM roles/policies to accounts creating/deleting peering, TR attachments, VPNs, VBRs, or modifying routes.
- Protect IPsec pre-shared keys, BGP configurations, device details, and audit evidence.
- Re-evaluate when adding VPCs, Regions, or changing ownership across accounts.

For connections between two Alibaba Cloud accounts, handle the respective service's **cross-account authorization**; do not assume accounts in the same Resource Directory can connect freely.

### 10.4. DNS and Endpoints

Private routing guarantees only one layer of connectivity. Domain names like `api.orders.internal` still need to resolve to the correct private address or endpoint. When linking VPCs and IDCs, evaluate PrivateZone, DNS resolvers/forwarders, and cross-network resolution supported by the service.

Many managed services have dedicated endpoints with Region/VPC constraints; having network connectivity to a VPC does not mean every OSS, RDS, serverless, or management API is reachable. Verify each service's endpoint, resource policy, TLS, and authentication mechanism.

### 10.5. MTU, Bandwidth, and Latency

VPNs incur encryption and encapsulation overhead; link components may have an MTU smaller than the application expects. If large transfers stall while small requests succeed, check path MTU, MSS, fragmentation, firewalls, and tunnel settings. Across Regions, physical network latency also affects replication and synchronous transactions.

Do not design a synchronous multi-Region database solely because a CEN link has high throughput; evaluate RPO/RTO, consistency, engine characteristics, and appropriate replication mechanisms.

## 11. High Availability and Failover Planning

Fault tolerance must be designed at each layer:

| Layer | Failure Points to Review | Mitigation |
| --- | --- | --- |
| Cloud Region/AZ | Workloads or endpoints in a single AZ | Multi-AZ per service, failover and capacity testing |
| VPC Peering | Route or configuration changes in either VPC | IaC management, route modification permissions, connectivity checks |
| CEN/TR | Misconfigured attachment/route table/propagation | Route segmentation, change review, monitoring, and rollback |
| VPN | Single tunnel, single ISP, single Customer Gateway | Dual-tunnel, redundant devices/ISPs, DPD, and drills |
| Express Connect | Single circuit, single access point, or single router | Two independent circuits/devices/ISPs where feasible, VPN backup |
| Application | No replicas, single-AZ database | App and data HA/DR, backups, replicas, health checks |

**Failover is not just having a backup link exist.** You must measure convergence time, session continuity, and bandwidth when running on a single link. If the primary link is a 1 Gbps Express Connect and the backup VPN is much smaller, you cannot expect full throughput during an outage.

Set empirical targets: for example, the application tolerates connectivity loss no longer than the agreed RTO, critical flows recover on the right path, and no unauthorized access is opened after path switchover. Concrete thresholds must be driven by business requirements.

## 12. Cost Control and Operations

Hybrid and inter-Region networking costs can span multiple products, not just the VPC bill.

| Option | Cost Categories to Check | Ways to Reduce Overrun Risk |
| --- | --- | --- |
| VPC Peering | Inter-region traffic and CDT billing rules if applicable | Measure actual traffic, optimize cross-Region synchronization |
| CEN | Attachment/connection fees, traffic processing, inter-region bandwidth/data transfer | Design sensible connection counts, avoid unnecessary cross-Region data broadcast |
| VPN Gateway/IPsec | Gateway/connection, bandwidth, data, and Internet/ISP charges | Restrict traffic, track usage and redundancy models |
| Express Connect | Circuit, port/access, ISP, VBR/ECR/TR, and backup links | Compare monthly total cost, capacity, and SLA needs |

A network budget profile should include: number of VPCs/Regions/IDCs, peak and average traffic, cross-region ratio, HA requirements, pricing model, initial setup cost, recurring cost, and scaling plan.

Monitor tunnel metrics, BGP/route changes, throughput, dropped packets, latency, connection errors, and billing. Periodically audit unused connections, obsolete routes, and over-utilized devices or VPN gateways. Restrict who can modify routes/circuits and retain change logs for incident investigation.

## 13. Deployment and Verification Workflow

### Step 1: Gather Requirements

Document source–destination, accounts, Regions, CIDRs, data volume, latency, bandwidth, encryption, RTO/RPO, data residency rules, and budget. Distinguish whether connectivity is needed to **one VPC** or **multiple VPCs**.

### Step 2: Choose the Topology

If two VPCs are simple, consider peering. If multi-VPC or inter-Region is complex, consider CEN/TR. If coming from an IDC, choose IPsec-VPN, Express Connect, or a combination. Diagram both endpoints and every intermediate hop, marking operational ownership for each component.

### Step 3: Verify Product Prerequisites

Confirm Regions, editions, cross-account support, attachment types, two AZs/vSwitches if dual-tunnel VPN requires them, on-prem device capabilities, Express Connect locations, and ISPs. Check quotas, bandwidth limits, and pricing schedules. For cross-border connectivity, comply with applicable rules for the Region and account type.

### Step 4: Design IP Plan and Route Tables

Compile non-overlapping CIDRs, planned route tables on each VPC/TR/VBR/gateway, and route filters. Maintain separate tables for **allowed** flows and flows that **must be blocked**. Assign approval ownership for prefix and policy changes.

### Step 5: Deploy in a Small Scope

Create the connection in a lab or low-impact network, configure routes and security on each side, then verify TCP/UDP using realistic flows. For IPsec, verify the status of each tunnel and IKE parameters; for Express Connect, verify circuit/VBR/BGP; for CEN, verify association/route learning and propagation.

### Step 6: Test Connectivity and Failover

Collect source/destination IPs, ports, request IDs/logs, and trace/path analysis if available. Verify forward and return paths, DNS, Security Groups, network ACLs, and stateful firewalls. Then drill tunnel/circuit/backend loss within an authorized scope and verify path switchover.

### Step 7: Monitor, Operate, and Rollback

Set up dashboards and alerts for tunnel/BGP drops, route errors, high bandwidth utilization, packet loss, and costs. Version configurations, document backup failover procedures, and prepare route rollback plans before Production changes.

## 14. Hands-On Exercise: Choosing an Option for a Multi-Region Enterprise

**Problem statement:** An enterprise has a main office and an Orders application on Alibaba Cloud:

- IDC/office: `172.16.0.0/16`; has a firewall/router supporting IPsec and an enterprise Internet link.
- Region A: VPC Orders Production `10.10.0.0/16`, VPC Shared Services `10.11.0.0/16`.
- Region B: VPC Analytics `10.20.0.0/16`.
- Developers must not directly access the Production database from the development network.
- Finance requires a cost analysis and Security needs to audit routes/network changes.

**Task 1 – Compare options:** propose solutions for (a) only two VPCs in the same Region, (b) three VPCs across two Regions, (c) IDC to one VPC, (d) IDC to all VPCs with heavy traffic. Explain why you chose peering/CEN/VPN/Express Connect and state the limitations of each option.

**Task 2 – Draw the topology:** draw at least two designs: (1) peering between Orders and Shared Services; (2) CEN with TRs in two Regions and the IDC connected via IPsec or Express Connect. Annotate VPC CIDRs, routes, and security control points.

**Task 3 – Logical route table:** build a table like the following (only fill in the next hop after choosing the topology):

| Source | Destination CIDR | Expected Next Hop | Purpose |
| --- | --- | --- | --- |
| VPC Orders | `10.11.0.0/16` | Peering or TR attachment | Call internal Shared Services |
| VPC Shared | `10.10.0.0/16` | Peering or TR attachment | Return traffic to Orders |
| IDC | `10.10.0.0/16` | IPsec tunnel or private circuit | Access approved Orders services |
| VPC Orders | `172.16.0.0/16` | VPN/TR/VBR per architecture | Return traffic to IDC |
| VPC Analytics | `10.10.0.0/16` | TR inter-region path | Approved aggregated data channel |

**Task 4 – Security:** list two flows to allow, two flows to block, and controls at the route, firewall/SG, and IAM layers. Explain clearly that private connectivity does not automatically grant permission to read OSS/RDS data.

**Task 5 – HA and cost:** propose redundancy for IPsec/Express Connect, failover measurement methods, and a cost comparison table by number of connections, bandwidth, and inter-Region data volume. Do not invent specific prices; populate numbers from the official pricing schedule at lab time.

**Task 6 – Verification plan:** include at least six tests covering valid TCP, prohibited flows, return path, DNS, route propagation, and failover. Use a lab environment—never test by disconnecting live Production systems.

### Test Matrix Template

| Test | Test Case | Pass Criteria |
| --- | --- | --- |
| T01 | VPC Orders calls Shared API on allowed port | Connection succeeds, bidirectional routes correct |
| T02 | VPC Dev attempts to connect to Production DB | Blocked per policy |
| T03 | IDC calls private API in VPC Orders | Succeeds over selected IPsec or circuit |
| T04 | DNS query for private API from IDC | Returns correct private endpoint and connects |
| T05 | Check CEN route propagation | Only approved prefixes appear in target route table |
| T06 | Disable one tunnel/circuit in lab | Essential traffic recovers via backup link within target |
| T07 | Increase traffic beyond expected threshold in lab | Metrics/alerts trigger, limits and root cause identified |

**Expected deliverables:** network diagram, technology decision matrix, IP plan, route tables, traffic flow policy, cost assumption sheet, test/rollback log, and list of operational owners.

## 15. Key Takeaways

- **VPC Peering** suits a small number of VPC pairs, supports same-region or inter-region, is **non-transitive**, and requires bidirectional routes and non-overlapping CIDRs.
- **CEN with Transit Router** is built for multi-VPC/multi-Region and hybrid architectures needing centralized routing and segmentation; attachments and inter-region connections must still be configured properly.
- **IPsec-VPN** builds encrypted tunnels; VPN Gateway binding typically uses active-standby dual-tunnel, while TR binding uses ECMP dual-tunnel per service capabilities.
- **Express Connect** provides a dedicated connection between an IDC and Alibaba Cloud; often combined with VBR/ECR/TR/CEN for multi-VPC topologies. A dedicated link does not replace end-to-end encryption.
- **No single technology guarantees HA or system-wide security on its own**. You need an IP plan, bidirectional routes, network policies, IAM, DNS, observability, failover tests, and a budget.

## 16. Alibaba Cloud References

- [VPC Peering Connection](https://www.alibabacloud.com/help/en/vpc/vpc-peer-to-peer-connection) — same/inter-region, cross-account connectivity, and routing.
- [CEN — What is Cloud Enterprise Network?](https://www.alibabacloud.com/help/en/cen/product-overview/what-is-cen/) — CEN instances, TRs, attachments, and inter-region connections.
- [CEN — How transit routers work](https://www.alibabacloud.com/help/en/cen/product-overview/how-transit-routers-work) — packet forwarding, route tables, and edition features.
- [CEN — Inter-region connections](https://www.alibabacloud.com/help/en/cen/user-guide/manage-inter-region-connections) — creating connections, allocating bandwidth, and route learning/propagation.
- [CEN — Billing overview](https://www.alibabacloud.com/help/en/cen/product-overview/billing-rules) — connection and traffic billing items.
- [IPsec-VPN — Choose a binding mode](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/product-overview/functions-and-features) — VPN Gateway vs. Transit Router, dual-tunnel, and ECMP.
- [VPN Gateway — Manage VPN gateway instances](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/vpn-gateway-instance/) — gateways, vSwitches, and redundancy.
- [Express Connect — What is Express Connect](https://www.alibabacloud.com/help/en/express-connect/product-overview/what-is-express-connect) — dedicated circuits, access points, VBR, and ECR.

**Deployment note:** Pricing, Transit Router types, supported Regions, quotas, billing models, IPsec tunnel modes, and routing features are subject to change. When deploying real systems, cross-check with updated Alibaba Cloud documentation, quotas, and pricing for your Region, edition, and account; always test routes and failover in an authorized scope before moving to Production.
