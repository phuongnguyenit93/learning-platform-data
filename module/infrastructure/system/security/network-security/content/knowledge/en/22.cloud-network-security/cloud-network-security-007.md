# Peering and Risks of Expanding Network Connectivity in the Cloud

**Network peering** is a method of linking two virtual networks so that resources in one network can exchange traffic with the other through routing managed by the cloud provider or network platform. In common environments, we encounter **VPC peering** (Virtual Private Cloud) and **VNet peering** (Virtual Network). Peering can help connect internal applications, different accounts/subscriptions, or two cloud regions without exposing every service to the Internet. However, **private IP addresses are not proof of identity, and peering does not automatically create a single trusted network zone**.

As the number of networks, accounts, regions, service groups, and hybrid connections grows, each new peering link can expand **reachability to resources**, make routing paths more complex, introduce unintended access paths, increase **blast radius** when a workload is compromised, and complicate DNS, monitoring, incident response, and access revocation. A seemingly small change—adding a route to a partner network's CIDR or loosening a firewall rule from an IP range—can create a **lateral movement** path between environments originally designed to be isolated.

This lesson belongs to the **Cloud Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module. The material is situated within a defense-in-depth system: **network segmentation, firewall/security group, VPN, IDS/IPS, DNS security, connection authentication, TLS/mTLS, zero-trust, cloud monitoring, and secure network architecture design**. The content focuses on principles and how to perform security assessments; specific feature details of each provider, region, and service must be verified against the actual platform.

> **Safe scope:** all addresses, network names, routes, and policies in this lesson are simulated examples for authorized environments. Do not probe reachability, scan ports, or modify routing tables of cloud accounts you do not administer. The illustrative YAML, HCL, and command snippets must be verified against actual platform capabilities and syntax before applying; **do not create or open production connections based solely on lesson examples**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain **VPC/VNet peering**, the **routing, security policy, DNS, and identity** planes, and why peering does not equate to access authorization.
2. Distinguish **direct peering, hub-and-spoke, transit gateway/virtual WAN, site-to-site VPN, dedicated private connectivity, and Private Endpoint/PrivateLink-like services** by connectivity boundary.
3. Understand the **non-transitive routing** principle in direct peering across common services; do not assume A↔B and B↔C create A↔C.
4. Evaluate **CIDR overlap, route specificity, route propagation, default routes, asymmetric routing, NAT, MTU, and DNS resolution** when multiple networks are connected.
5. Design **least-privilege access across subnets, workloads, services, and tenants**, without opening broad CIDR ranges or management ports.
6. Analyze risks of **lateral movement, data exfiltration, management-plane abuse, transit/route leaks, hybrid trust expansion, and loss of visibility**.
7. Build a threat model, an allow/deny matrix, tests from proper sources/destinations, and monitoring mechanisms across **flow logs, DNS logs, firewall, routing changes, and audit events**.
8. Establish peering rollout/rollback procedures, change control, incident response, and isolation plans when compromise is suspected.

## 2. What is a cloud network in the context of peering?

### 2.1. Virtual networks and isolation boundaries

A **VPC** or **VNet** is typically a logical network scope containing one or more **subnets**, address ranges, and connectivity policies. VMs, containers, databases, managed endpoints, or private service interfaces can be attached to subnets or network interfaces according to what the provider supports.

Common components:

| Component | Role | Security limitation to remember |
| --- | --- | --- |
| **VPC / VNet** | Administrative boundary for virtual network, addressing, and routing | Does not guarantee all workloads inside share the same trust level |
| **Subnet** | IP range partition / routing unit | A private subnet does not mean all outbound traffic is blocked |
| **Route table / UDR** | Selects next hop by destination prefix | Having a route does not mean firewall or IAM permits the flow |
| **Security group / NSG / distributed firewall** | Controls traffic per interface/subnet/identity depending on product | Policy behavior may vary by direction, statefulness, and placement |
| **Network ACL / firewall appliance** | Controls ingress/egress at network boundaries | Statefulness/statelessness and rule ordering require verification |
| **VPC/VNet peering attachment** | Provides two networks a direct logical connectivity link | Does not by default allow transit through a third network |
| **VPN gateway** | Encrypted tunnel between networks/sites as configured | Does not replace workload authentication/authorization |
| **Transit hub / virtual WAN / routing appliance** | Connects multiple networks and selects routes | Can open transit/routing more broadly than direct peering |
| **Private service endpoint** | Accesses a service over a private address/path per product | Not equivalent to connecting all subnets of two VPCs |
| **DNS resolver/private zone** | Resolves private hostnames | Correct IP resolution does not guarantee network path or access permission |
| **Flow/audit logging** | Observes traffic and configuration changes | Does not capture HTTP payloads or prove user identity |

Do not lump "private subnet", "private IP", and "private peering" into a single concept. **Private address** describes only an addressing range, not workload identity or traffic trustworthiness.

### 2.2. Example of two independent networks

~~~text
VPC-A (Orders production)                 VPC-B (Reporting)
CIDR 10.10.0.0/16                         CIDR 10.20.0.0/16

  app: 10.10.10.0/24                         report: 10.20.20.0/24
  db:  10.10.30.0/24                         tools:  10.20.40.0/24
       |                                             |
       +------ Peering A <----> B -------------------+

Business objective:
  The Reporting service is only permitted to access Orders read-only API over TCP/443.

Non-objectives:
  Reporting tools accessing the database directly on TCP/5432.
  VPC-B administering VPC-A.
  All hosts in VPC-B accessing all ports in VPC-A.
~~~

Peering here provides the condition for **network reachability**. For Reporting to call the Orders API successfully, you still need proper routes, security controls permitting **both ends appropriately**, a listening service, suitable DNS, and **API authentication/authorization**. The production database must have a deny policy even if the route table contains a path to the database subnet.

### 2.3. Which data plane and control plane does peering belong to?

**Control plane** includes APIs/consoles/IaC controlling peering creation, attachment acceptance, route changes, security group updates, DNS sharing, and logging. An account with permission to modify peering/routes can create **new network paths** even without application-level access.

**Data plane** is the actual traffic from a source workload to a destination. The data plane is governed by route tables, packet filters, connection tracking, listening services, TLS, proxies, and link states.

**Management plane** may involve administering network gateways, secret stores, IAM, cloud organizations, and audit logs. Do not grant business-logic service accounts permissions to modify route tables or peering unless necessary.

A strong threat model must evaluate simultaneously:

- Who is permitted to **create/accept/delete peering**?
- Who can **modify route tables** or enable route propagation?
- Who can **modify firewall/security group/NSG rules**?
- Who can **modify DNS private zones/resolver rules**?
- Who can **read/configure flow logs and secrets/mTLS certificates**?
- Once connectivity exists, which service identities are **authorized to call APIs or databases**?

### 2.4. Difference between having a path and having permission

A successful connection session typically requires multiple coordinated conditions:

~~~mermaid
flowchart LR
  A["Source workload\nIP/identity"] --> R["Route source → destination"]
  R --> P["Peering / transit attachment"]
  P --> F["Firewall/SG/NSG/NACL\nappropriate in both directions"]
  F --> L["Destination listener\nand response path"]
  L --> T["TLS/mTLS peer validation"]
  T --> Z["Application authorization"]
  Z --> D["Authorized resource"]
~~~

The diagram shows **conditions to check**, not an assertion that every system executes a pipeline in that exact sequence. In real networks, filters can apply at multiple points and also affect return traffic. **Reachability** does not guarantee authorization, and a network timeout alone is insufficient to conclude that peering has been deleted.

## 3. How does VPC/VNet peering work?

### 3.1. Direct peering

A peering attachment typically has two endpoints, which may reside in two **projects/accounts/subscriptions**, two regions, or the same region depending on the product and granted permissions. Administrators on both sides may need to **request/accept** the peering and configure routes and security policies as required by the platform.

Benefits:

- Uses **private addressing and the cloud internal network path** without publishing a public listener for every backend.
- Reduces management overhead of dedicated VPN tunnels/gateways when only a small number of networks need to be connected.
- Supports cross-account or cross-project service-to-service communication when the topology makes sense.
- Typically avoids some self-managed intermediate components, though costs and availability still depend on region and product.

Limitations:

- **Not transitive by default** across another VPC/VNet.
- **Duplicate or overlapping CIDRs** must be resolved before expecting unambiguous routing.
- A peering attachment alone **does not provide application-level policy**.
- Private DNS names and service discovery may not automatically work across peering.
- Each new connection increases the number of paths requiring audit, including dormant links carrying no current traffic.

### 3.2. Non-transitivity is a key principle to remember

Suppose:

~~~text
     Peering A-B             Peering B-C
 VPC-A  <---------->  VPC-B  <---------->  VPC-C
 10.10.0.0/16        10.20.0.0/16        10.30.0.0/16

Relationship:
  A and B have direct peering.
  B and C have direct peering.
  DO NOT assume A can route to C through B.
~~~

Across common AWS/GCP direct peering services and basic Azure VNet peering, you must treat **peering as not automatically providing transit capability through another peer**. To achieve A↔C, you must design a **separate direct connection/route** or a **transit architecture with supported forwarding capabilities**. Some implementations allow combining route servers, network virtual appliances, gateway transit, or dedicated hub routing; that is **no longer implied by two plain peering links**.

**Do not guarantee non-transitivity from a diagram alone:** placing a firewall/router appliance in VPC-B and enabling forwarded traffic as supported by the platform can open path A→B→C. You must inspect **effective routes and actual transit/gateway settings**.

### 3.3. Peering is not equivalent to full Internet routing

Peering between two VPCs/VNets **does not mean peers automatically use each other's Internet gateway, NAT gateway, or VPN**. Some peering types disallow **edge-to-edge transit** or peer gateways, whereas specific features such as **gateway transit** are explicitly modeled by each platform.

When asked for "VPC-B to access the Internet via security VPC-A", you must verify:

1. Does the platform **support transit/forwarding across the attachment** for that topology?
2. Do route tables and policies in each network specify the next hop as designed?
3. Are source IP/NAT and the **return path** symmetric as required by the firewall?
4. Is the firewall appliance permitted to process routed traffic and configured for HA?
5. Is an alternate path **bypassing egress inspection** inadvertently created?

Do not intuitively point `0.0.0.0/0` at a peering link assuming it substitutes for a managed transit gateway.

### 3.4. Same region vs. cross-region

**Intra-region** and **inter-region** peering can differ in **support, data transfer costs, latency, quotas, internal transport encryption policies, and DNS/firewall capabilities**. Never make blanket claims that "peering is always free", "always end-to-end encrypted with TLS", or "always supported across all regions/accounts" for every cloud.

Traffic traversing a provider's backbone/private network **does not replace workload-layer TLS/mTLS** when sensitive data or service identities must be authenticated. Private peering does not prove the peer at the other end is the exact intended application or identity.

### 3.5. Conceptual connection setup workflow

~~~text
REQUESTER: owner of VPC/VNet A
  1. Select peer B, account/project/subscription scope, and region.
  2. Verify permissions, CIDR space, and connection purpose.
  3. Create/request the attachment.

ACCEPTER: owner of VPC/VNet B
  4. Verify requester, purpose, owner, and trust scope.
  5. Accept or reject per change policy.

BOTH SIDES:
  6. Configure routes to permitted CIDRs/endpoints.
  7. Configure SG/NSG/firewall rules and return routes.
  8. Verify DNS, TLS peer identity, and application authorization.
  9. Enable logs, run negative tests, and confirm results.
 10. Register owner, expiration/review date, and rollback plan.
~~~

**API ordering and syntax** vary by provider; some platforms automatically install system routes for peering while others require explicit route management. The invariant requirement is to **verify effective connectivity and security policy at each endpoint**, not merely an "Active/Connected" status in the console.

## 4. Distinguishing peering, transit hub, VPN, and private service connection

### 4.1. Four architectural groups

~~~mermaid
flowchart TB
  subgraph Direct["A. Direct peering"]
    A1["VPC A"] <-->|"Peering"| B1["VPC B"]
  end
  subgraph Hub["B. Hub-and-spoke / transit"]
    S1["Spoke A"] <--> H["Routing / inspection hub"]
    S2["Spoke B"] <--> H
    S3["Spoke C"] <--> H
  end
  subgraph Hybrid["C. Hybrid connectivity"]
    DC["On-premises"] <-->|"VPN / dedicated private connectivity"| HC["Cloud gateway / hub"]
    HC <--> W["Cloud workloads"]
  end
  subgraph Service["D. Private service access"]
    CS["Consumer VPC"] --> PE["Private service endpoint"]
    PE --> PS["Provider service\nscoped exposure"]
  end
~~~

The diagram compares **logical connectivity scope**. Every topology still requires routes, security policies, peer identity validation, and access limits; having a hub does not automatically guarantee inspection if routes bypass the hub.

### 4.2. Comparison table

| Model | Connected unit | Route/transitivity | Key advantage | Characteristic risks |
| --- | --- | --- | --- | --- |
| **Direct VPC/VNet peering** | Two virtual networks | Typically direct link, non-transitive by default | Simple for a few networks with clear relationships | Mesh peering becomes hard to manage as network count grows; route/SG drift |
| **Hub-and-spoke** | Multiple spokes via hub | Can support transit if hub is designed for forwarding | Centralized policy, straightforward inspection placement | Hub becomes a concentrated risk point; bypass via misconfigured routes |
| **Transit gateway / cloud WAN** | Attachments and routing domains | Routes according to configured tables/transit functions | Scales across many VPCs, accounts, and regions | Route propagation/leaks and broad route-modification privileges |
| **Site-to-site VPN** | Tunnel between network gateways | Per route/tunnel/BGP or static config | Encrypted hybrid connectivity across appropriate networks | PSK/certificate/gateway management, asymmetric paths, split routes |
| **Dedicated private circuit** | Cloud–data center/provider | Requires appropriate routing/BGP/virtual interfaces | More consistent/private link than Internet tunnels | Not end-to-end encrypted by default, route leaks, provider dependency |
| **Private endpoint / service attachment** | Consumer connects to a **specific service** | Not equivalent to full network-to-network peering | Narrows reachable service surface | Endpoint policy errors, DNS confusion, cross-tenant service exposure |
| **Shared VPC/network ownership** | Shared network controlled by owner | Not a peering attachment itself | Centralized policy for teams/projects | Network admin privileges, tenant isolation, ownership boundaries |

**Peering is not the only option for every integration.** When Reporting only needs to call one API, a **private service endpoint or authenticated API exposure** can keep the blast radius much narrower than routing to an entire production network. Conversely, when applications require many services across many VPCs, a hub/transit with inspection and separate route domains may fit better than numerous cross-links.

### 4.3. A large address space is not a reason to open the entire network

Peering may connect two **/16** blocks while the business requirement needs only one service. Do not write a network policy permitting **10.20.0.0/16 → 10.10.0.0/16 ALL PORTS** simply because the attachment sits at the VPC level. You can:

- Create only the necessary routes as supported by the platform.
- Restrict SG/NSG/firewall rules to **narrow source workloads/SGs/identities or subnets**.
- Enforce **mTLS and API authorization** at the destination.
- Choose a private endpoint if the requirement is a single service.
- Use separate route tables for prod/dev environments and untrusted sources.

If the platform automatically installs routes for the entire peer CIDR, you can still maintain **least privilege through filtering and authorization layers**, while documenting which subnets gained reachability.

## 5. CIDR, routing, and risks of unintended paths

### 5.1. CIDR is a design problem before creating peering

RFC 1918 private addresses are widely used across organizations, namely **10.0.0.0/8, 172.16.0.0/12, and 192.168.0.0/16**. When development teams allocate IPs to VPCs independently without central management, conflicts arise easily:

~~~text
VPC-A production: 10.10.0.0/16
VPC-B analytics:  10.10.20.0/24

VPC-B duplicates/overlaps part of VPC-A's CIDR.
~~~

Many direct peering services forbid establishing peering between two VPCs/VNets with overlapping CIDRs per product rules. In architectures using appliances/VPN/transit with NAT, there are sometimes ways to handle overlapping CIDRs, but that is a **separate addressing, translation, and routing problem**, not something peering resolves automatically.

**Risks of poor planning:**

- Unable to create peering or desired routes.
- A single IP address can refer to different hosts in two networks, causing misrouting.
- Private DNS names resolve to unreachable IPs or point to the wrong target.
- NAT hides the real source, complicating firewall rules and forensics.
- Future account/region/tenant migrations require costly renumbering.
- Route specificity / longest-prefix match sends traffic to an unexpected next hop.

Therefore, **IPAM (IP Address Management)**, ownership, lifecycle tracking, and CIDR planning are required before connecting independently managed networks.

### 5.2. Longest-prefix match: which route wins?

IP routing typically selects the route with the **most specific prefix matching the destination**. For example, a workload wants to reach `10.30.20.50`:

| Destination | Next hop | Specificity |
| --- | --- | --- |
| 0.0.0.0/0 | NAT/Internet egress or configured transit | Default |
| 10.30.0.0/16 | Peering/Transit attachment B | More specific than default |
| 10.30.20.0/24 | Firewall/other attachment C | More specific than /16 |

In route tables containing both **10.30.0.0/16** and **10.30.20.0/24**, `10.30.20.50` typically matches `/24` first. However, tie-breaking and precedence among routes with the **same prefix** also depend on route type, propagation source, and platform rules. Never deduce an entire routing policy from longest-prefix match alone when cloud-specific routing behaviors apply.

**Risk scenario:** The security team assumes traffic to `10.30.20.0/24` goes through the firewall inspection hub, but a route table change introduces a different next hop/precedence and traffic stops traversing the firewall. This can be a **security inspection bypass** even though the peering attachment still reports healthy.

### 5.3. Source route, destination route, and return path

Suppose:

~~~text
VPC-A / Subnet-A: 10.10.10.0/24
VPC-B / Subnet-B: 10.20.20.0/24

Application: 10.10.10.15 TCP/443 -> 10.20.20.50 TCP/443

Route from A to B:  10.20.0.0/16 -> peering A-B
Route from B to A:  10.10.0.0/16 -> peering B-A
Destination policy: allow from 10.10.10.15 or verified identity
Return traffic:     must have appropriate route and policy
~~~

Having only route A→B **does not guarantee connection success**, because B must have a return path and matching policy for the traffic. In **stateful** security groups, return packets of an allowed connection may not require a symmetric rule in the same manner; **stateless NACLs** or other firewalls may require explicit rules for ephemeral ports and the return direction.

**Do not apply the same statefulness assumptions uniformly across AWS security groups, Azure NSGs, GCP VPC firewalls, appliance firewalls, and NACLs**: scope, rule ordering, statefulness, and default behavior differ. Verify at every filtering point along the path.

### 5.4. Asymmetric routing and stateful inspection

Example:

~~~text
Request:  VPC-A -> Transit Hub -> Firewall-A -> VPC-B
Response: VPC-B -> Direct Peering --------------> VPC-A
~~~

Firewall-A may see only the request and never the response, causing timeouts or connection resets if the firewall requires tracking state across both flow directions. Even when two-way network reachability exists, an **asymmetric path** can break stateful inspection or leave forensic telemetry incomplete.

When running hub/firewall appliances across multiple availability zones/regions:

1. Identify ingress and egress attachments for each flow.
2. Verify route symmetry across **source, destination, AZ, and failover mode**.
3. Check NAT and stateful session synchronization if traffic can switch firewall nodes.
4. Test failover when an AZ or firewall node goes down.
5. Log at the **actual enforcement points**; never treat missing firewall logs as proof that no traffic occurred.

### 5.5. Default route and unintended transit risk

A configuration that sends "all traffic through the hub" via `0.0.0.0/0` can make sense for egress control, but only when:

- The hub/attachment supports the corresponding forwarding and route propagation.
- No loops or blackholes are created with return routes.
- The gateway/firewall enforces proper egress policy, inspecting DNS/HTTPS where required.
- Availability and capacity match the full concentrated traffic load.
- Internal subnets and private service paths are not routed out to the Internet or to the wrong tenant.

Changing the default route **before enabling inspection or blocking direct outbound alternatives** can leave paths unmonitored or cause service outages. **`0.0.0.0/0` is not equivalent to a security policy**; it is purely a next-hop selection.

### 5.6. Route propagation and independent domains

Transit hubs often provide **route tables, associations, propagations**, or per-attachment routing policies. Attaching a new spoke can cause new routes to appear in tables configured for import/propagation. Risks:

- **Spoke Dev** accidentally learns routes to **Spoke Prod**.
- A broad on-prem prefix advertisement covers cloud management networks.
- A default route advertised by one attachment unexpectedly takes precedence.
- A partner VPC is placed into the same routing domain as customer data.
- Route leaks between two teams/tenants due to misconfigured associations or import/export policies.

Principle: **separate routing domains by trust tier**, use explicit approved attachments and route advertisements, review effective routes after every change, and test deny rules between spokes that must not communicate.

### 5.7. Do not overlook IPv6

Peering and routing may support **IPv6** with separate rules; never inspect only IPv4 `10.0.0.0/8` and declare the network isolated. A dual-stack application can connect over IPv6 while IPv4 is blocked. Check:

- VPC/VNet IPv6 CIDRs, route prefixes, and egress paths.
- IPv6 firewall/NSG/security group rules aligned in security intent with IPv4.
- DNS **AAAA records** and client path selection (Happy Eyeballs / dual-stack behavior).
- IPv6 inbound/outbound reachability after peering or transit changes.
- Flow logs and detections supporting IPv6 addresses, avoiding regexes or parsers that only understand IPv4.

**An IPv4 deny does not automatically deny IPv6**, and a successful IPv4 peering test does not prove the IPv6 topology is properly designed.

### 5.8. MTU, MSS, and fragmentation

Hybrid paths involving VPN/tunnel encapsulation, inspection firewalls, or certain private network devices can reduce the **effective MTU**, causing TCP handshakes to succeed while large HTTPS/gRPC responses hang. Common issues:

- Path MTU Discovery fails because required ICMP/ICMPv6 messages are blocked.
- MSS is not adjusted for tunnel overhead.
- UDP/QUIC has different packetization requirements and behavior than TCP.
- Some paths support jumbo frames while others do not.

When investigating, inspect **packet sizes, retransmissions, ICMP PTB, and TCP MSS/QUIC stats**, and permit required ICMP appropriately rather than blocking all ICMP. Do not use a "small ping succeeds" test to prove application MTU is healthy.

## 6. Firewalls, security groups, and least-privilege access

### 6.1. Peering only opens a path; it does not grant full permission

Suppose the requirement is:

> Reporting workloads in VPC-B are permitted to call the Orders API over HTTPS in VPC-A, but must not access the database, SSH/RDP, or Kubernetes API management.

A policy matrix:

| Source | Destination | Protocol/port | Decision | Rationale |
| --- | --- | --- | --- | --- |
| Reporting service identity/subnet 10.20.20.0/24 | Orders API 10.10.10.10 | TCP/443 | **Allow** with mTLS/API authorization | Reporting business use case |
| Reporting service | Orders DB 10.10.30.20 | TCP/5432 | **Deny** | No direct DB access |
| Reporting tools subnet 10.20.40.0/24 | Orders API | TCP/443 | **Deny** by default | Not an approved workload |
| Reporting service | VPC-A management 10.10.50.0/24 | TCP/22,3389,6443 | **Deny** | Management exposure risk |
| Orders API | Reporting service callback | Per specific design | **Deny unless an approved use case exists** | Do not open bidirectionally by default |
| Any unapproved peer | Secrets/KMS/metadata service | Sensitive APIs | **Deny** via identity/service policies | Prevent privilege abuse |

This represents security intent, not vendor-specific rule syntax. Some services support referencing **source security groups/identities across peering** under specific conditions, while others only support CIDRs/IPs; use selectors that actually take effect and have been tested.

### 6.2. Layered controls

~~~mermaid
flowchart LR
    S["Reporting workload\nVPC-B"] --> SG1["Egress SG/NSG\nleast privilege"]
    SG1 --> RT["Effective routes + peering"]
    RT --> FW["Network Firewall\nif architecture routes through it"]
    FW --> SG2["Ingress SG/NSG\nOrders API"]
    SG2 --> TLS["TLS/mTLS\npeer identity"]
    TLS --> AUTH["API authorization\nprincipal, action, tenant"]
    AUTH --> D["Orders API"]
    SG2 -. "Block TCP/5432" .-> DB[("Orders DB")]
~~~

**Do not assume a firewall appliance sits on every peering path.** If traffic travels directly A↔B and the firewall appliance sits in a separate hub not on the route, it does not inspect the flow. Control placement must align with the **effective path**, not just a logical diagram.

### 6.3. Difference between inbound and outbound

Many teams configure only an **inbound allowlist** in the destination VPC while forgetting egress. In a compromise scenario, a host in VPC-B could use any permitted egress path to move laterally into other VPCs, call external APIs, or exfiltrate data.

Layers to evaluate:

- **Egress at source workload:** permit only required destinations/protocols where the platform supports it.
- **Ingress at destination workload:** accept only approved sources/identities.
- **Firewall/inspection between two networks:** when topology ensures traffic traverses it and central enforcement is required.
- **mTLS/HTTP authorization:** constrain resource actions even after a network connection succeeds.
- **DNS egress policy and service endpoints:** reduce unintended reachability paths.

Egress deny rules must account for **DNS, time sync, certificate validation, secret retrieval, control plane, and monitoring** and essential dependencies to avoid breaking operational infrastructure itself.

### 6.4. Statefulness/statelessness differs by product

One group of cloud security controls is **stateful**: once an outbound connection is permitted, return traffic is generally allowed according to connection state; another group consists of **stateless ACLs**: inbound/outbound rules and ephemeral port ranges must be accounted for explicitly.

Do not apply the exact same rule set mechanically across:

- Security groups (interface-associated stateful filtering per product).
- NSGs or VPC firewall rules (placement, priority order, tags/selectors, and semantics per provider).
- Subnet ACLs or route-based virtual firewall appliances.
- Kubernetes NetworkPolicy/CNI rules (ingress/egress, namespace/pod identity).
- Host firewalls on VMs and WAF/HTTP gateways.

Evaluate **rule ordering, implied allow/deny, connection tracking, and default behavior** on the actual platform. To prove a deny works, attempt connections **from an unauthorized source** over both IPv4 and IPv6 where applicable, rather than only reading a rule description.

### 6.5. Do not open management networks across peering unless needed

High-risk pattern: opening **SSH/22, RDP/3389, Kubernetes API/6443, database admin ports, or secret-management endpoints** from a peer network just because it belongs to "the same organization".

Mitigations:

- Use **identity-aware access / centrally managed bastion / just-in-time access** when administration is required.
- Allow only tight source identities/CIDRs with MFA/RBAC and auditing.
- Separate network management from application peering.
- Do not expose cloud instance metadata endpoints or workload IAM credentials through unintended service proxies.
- Maintain application/admin controls: a successful TCP connection does not grant admin privilege.

### 6.6. VPC sharing, multi-account, and cross-tenant boundaries

Peering between two accounts in the same organization **does not mean the other account can be trusted at production level**. Sandbox, partner, contractor, or acquired business accounts may have different patching, IAM, and logging standards.

Verify:

1. **Owner and accountability** for each peer.
2. Who can modify **attachments, routes, firewall rules, and DNS private zones**.
3. Workload identity and service authorization across the two accounts/subscriptions/projects.
4. Whether the peer's network egress can lead to other regions or the Internet.
5. Whether there is **direct network access to the management plane** or databases.
6. When a contract or project ends, whether an **offboarding procedure** removes and verifies deletion of routes/peering/permissions.

**Never build trust solely on another account's CIDR**: IPs can be reallocated, workloads can change owners, or a peer can add subnets, expanding scope unintentionally.

## 7. DNS, private zones, and identity confusion across peering

### 7.1. Correct routes do not mean hostnames resolve properly

When two networks are peered, a VM in VPC-A might connect to a workload IP in VPC-B yet still fail to resolve **service-b.internal.example.test**. Causes include:

- The private DNS zone is associated with only one specific VPC/VNet.
- DNS resolver forwarding between networks is unconfigured or lacks a route to the resolver.
- DNS firewall/resolver policy blocks the query or required UDP/TCP/53 connectivity.
- Split-horizon DNS returns different answers depending on query source.
- Cloud-managed internal hostnames are not automatically shared across peering.
- DNS records point to a recently changed IP or an unreachable CIDR.
- Peering DNS options, route import, or private zone sharing are disabled or unsupported by the platform.

**IP routing and DNS resolution are two separate layers.** A successful **IP ping** test does not prove DNS works; a successful **nslookup/dig** does not prove the destination TLS/API is reachable.

### 7.2. Split-horizon / split-brain DNS

Example:

~~~text
Client in VPC-A:
  orders.internal.example.test -> 10.10.10.20

Client in VPC-B:
  orders.internal.example.test -> 10.20.10.20

Client from on-prem:
  orders.internal.example.test -> NXDOMAIN / third IP
~~~

This **may be intentional by design**, or it may result from inconsistent DNS configuration. Risks:

- Traffic reaches a **different service** sharing the same hostname but at a different trust level.
- The TLS certificate SAN does not match the returned IP/hostname, causing handshake failures.
- Workloads fall back to public DNS answers and accidentally reach the Internet instead of a private endpoint.
- Dev hosts reach production because a private DNS zone was mistakenly shared.
- Logging on one DNS resolver misses queries handled by a different resolver.

To mitigate, establish **private zone ownership**, separate dev/staging/prod namespaces, forwarding policies, DNSSEC/validation where appropriate, and **negative tests** for unauthorized sources.

### 7.3. DNS is not access control

Merely "hiding" a hostname in a private DNS zone while a security group opens TCP/5432 to the entire peer CIDR allows a workload knowing the IP to connect directly without DNS. **Omitting a DNS record** is not equivalent to **denying network access**.

Conversely, a private hostname may resolve properly, yet the backend must still **verify workload identity/mTLS/authorization**. DNS returning a name is not proof that the application client is legitimate.

### 7.4. Private endpoints and DNS override

When using a private service endpoint, a client can connect to a **familiar service name** while internal DNS returns the **private endpoint** address. This is a common pattern to keep service traffic on an approved path rather than using full VPC peering.

Points to review:

1. The private DNS zone is **associated/attached** to the exact intended networks.
2. The endpoint IP sits in a controlled address range allowed by routes and firewalls.
3. Endpoint policy, service consumer/provider identities, and resource permissions actually restrict actions.
4. No unintended alternate public service endpoint/route remains open.
5. Endpoint/DNS updates cannot redirect a service name to a different tenant or service.
6. Resolver TTL/caching affects failover timing; monitor discrepancies across clients.

**A private endpoint is not the same as VPC peering:** it typically exposes a **specific service/attachment** rather than creating full network-to-network routing between two VPCs, though privacy and control still depend on endpoint policy and network paths.

### 7.5. DNS forwarding in hybrid networks

With site-to-site VPN or a private circuit:

~~~mermaid
flowchart LR
    APP["Cloud workload\n10.10.10.15"] --> RES["Cloud resolver"]
    RES -->|"Forward zone corp.example.test"| DNS["On-prem DNS\nvia hybrid link"]
    DNS -->|"Response private IP"| RES
    RES --> APP
    APP --> ROUTE["Hybrid route/firewall"]
    ROUTE --> DB["On-prem database"]
~~~

**A successful DNS query does not guarantee a network path to the returned IP.** If the cloud resolver forwards to on-prem over one VPN link while application traffic traverses a separate transit firewall, you must verify routes, SGs, VPN/firewall rules, and TLS along the actual data path.

**Bidirectional DNS forwarding** must be designed to prevent loops, ambiguous authoritative zones, and query leaks. Do not forward all internal domains to another network without clear ownership, trust boundaries, and logging policies.

### 7.6. Monitoring DNS to detect anomalous connectivity

DNS logs can help:

- Detect unexpected service names queried in a newly peered VPC.
- Compare DNS resolution across prod/dev/on-prem sources.
- Spot spikes in queries for unauthorized internal hostnames.
- Identify private endpoint failovers or misconfigured resolver forwarding.
- Correlate queries with flow logs and application traffic.

However, **a DNS query does not prove a request to the service succeeded**; it could just be a health check, library prefetch, or client retry. With **DNS over HTTPS/TLS from endpoints bypassing managed resolvers**, centralized DNS logs may miss queries, requiring egress policies and endpoint governance if monitoring coverage is a goal.

## 8. Hybrid connectivity: VPN, private circuit, BGP, and route advertisement

### 8.1. Cloud–on-premises links add another trust boundary

An organization can connect cloud VPCs/VNets to data centers via:

- **Site-to-site IPsec VPN** over gateways designed for peer authentication and encryption.
- **Dedicated private connectivity** such as cloud provider private circuit/express connectivity services, depending on network/partner ports.
- **Transit hub/cloud WAN** connecting multiple VPCs/VNets and multiple sites.
- **SD-WAN/virtual network appliances** providing routing and traffic control.

A dedicated private circuit **does not provide TLS/mTLS or application end-to-end encryption by default**; where encryption and peer identity are required, apply TLS/mTLS at the workload layer or IPsec/tunnels as required.

### 8.2. Dynamically learned routes via BGP

**BGP (Border Gateway Protocol)** can exchange prefixes between cloud gateways, data center routers, and dedicated circuits/VPNs. The risk does not lie solely in the BGP protocol, but in **which prefixes are permitted to be advertised and accepted**:

~~~text
Cloud VPC:
  10.10.0.0/16

On-prem:
  172.20.0.0/16

Approved advertisements:
  Cloud -> on-prem: 10.10.0.0/16
  On-prem -> cloud: 172.20.0.0/16

Unintended advertisement:
  0.0.0.0/0 or 10.0.0.0/8
  can alter default routing or overlap multiple other VPCs.
~~~

Implement **route filtering/prefix lists, prefix limits, import/export policies, route-table isolation, and change review** appropriate to the product. An overly broad prefix must never be accepted merely because it originates from an "internal" router.

### 8.3. BGP route leaks and expanding paths to sensitive networks

For example, a new branch office is only authorized to reach the **Report API** in the cloud. However, the on-prem gateway advertises **10.0.0.0/8**, and the transit hub imports it into all route domains. As a result, some cloud spokes may **prefer routes toward on-prem management networks** or hit the wrong next hop. This can be a reachability vulnerability, an availability failure, or both, depending on firewalls and applications.

Controls:

1. **Import/export only approved prefixes** per domain.
2. Set max prefix/route limits where supported.
3. Never propagate a default route into all VPCs without an explicit architectural decision.
4. Separate prod/dev spokes and partner/on-prem trust zones using route tables and policies.
5. Verify **effective routes** from representative workloads, not just advertisement lists.
6. Retain logs of BGP session changes, learned routes, propagation, and liveness.

### 8.4. Dynamic failover and rarely tested "backup" paths

Two hybrid paths may be configured:

~~~text
Primary:   Cloud -> Private circuit -> Data center
Secondary: Cloud -> IPsec VPN -------> Data center
~~~

On normal days traffic uses the primary link, where firewalls and DNS work properly. When primary fails, traffic shifts to the backup VPN, but:

- The backup route might bypass a firewall/inspection point.
- Lower MTU can break gRPC or large HTTPS responses.
- NAT might alter the source IP, breaking allowlists or audit mappings.
- VPN cipher/identity policies might not match the baseline.
- On-prem DNS resolvers might be reachable via a different path than application flows.
- Different BGP learned prefixes might expose unintended networks.

**Never assume a backup path is secure if it has not been tested within an authorized scope.** Both **availability and policy parity** must be verified on the failover path.

### 8.5. IPsec VPN does not replace identity/authorization

A VPN tunnel may encrypt traffic between gateways, yet a workload traversing the tunnel can still be untrusted. Points to protect:

- VPN peer identity, certificates/pre-shared keys, and key rotation.
- Allowed negotiation/phase policies and cryptographic algorithms.
- Source/destination subnet selectors or route-based network policies.
- Firewall/ACL enforcement where traffic exits the tunnel.
- Logging, liveness, HA, and route convergence.
- **mTLS/API authorization** for sensitive data behind the tunnel.

Do not grant all of **on-prem 172.16.0.0/12** access to cloud production just because the organization owns the VPN gateway.

### 8.6. Partner/contractor connectivity differs from internal connectivity

A partner may request private connectivity to reach a business API. Treating this with **full-CIDR network-to-network peering** is often far too broad for an integration needing a few endpoints.

Prefer where appropriate:

- A private service endpoint or API gateway exposing only the required service.
- Ensuring the partner network **learns no routes** to management or database prefixes.
- TLS/mTLS, client identities, and token scopes separated per partner.
- Egress/inbound firewall rules tied to tickets, expiration dates, and owners.
- Monitoring **subnet/CIDR/peer ownership changes** on the partner side.
- Offboarding upon contract termination: revoking routes, peering attachments, endpoint permissions, certificates, API tokens, and DNS records.

### 8.7. NAT for CIDR overlap: a solution with limits

If companies merge and two networks use the same CIDR, teams sometimes design **translation** via firewall/NAT gateways or service proxies to distinguish sources and destinations. However:

- NAT does not make peer identity trustworthy.
- Flow logs see only translated IPs, requiring **mapping logs** for investigation.
- DNS must return corresponding translated addresses so two hosts never share an IP.
- Applications using IP literals, TLS SANs, or callbacks may malfunction.
- Troubleshooting and failover policies become harder; NAT state can be lost.
- Not all traffic or protocols tolerate translation well.

**Never resolve overlapping peering CIDRs by adding an ambiguous route and hoping longest-prefix match picks right.** Renumbering, private service access, or architectural mediation may be easier to maintain depending on context.

## 9. Security risks when network connectivity scope expands

### 9.1. Lateral movement across peered networks

A compromised workload in a dev environment does not automatically hold privileges in production. However, if dev↔prod peering and firewall rules are broad, an attacker gains **reachability** to ports and services never exposed to the Internet:

~~~text
Dev workload compromised
   |
   | Route via peering/transit
   v
Production private API / database / management endpoint
   |
   | If lacking auth/patching/segmentation
   v
Risk of unauthorized access or incident propagation
~~~

**Peering creates reachability, not automatic compromise.** Exploitation still depends on credentials, service vulnerabilities, authorization, and host controls. Reducing reachability therefore serves as a **defense layer limiting attack scope** even when endpoint security fails.

### 9.2. Data exfiltration over private paths

Some monitoring systems focus on Internet egress, yet sensitive data can be transferred **from a production VPC over peering into a less-controlled VPC**, then sent outside via another NAT/Internet gateway.

Example:

~~~mermaid
flowchart LR
  PROD["Prod VPC\ncustomer database"] -->|"Overly broad route/SG"| PEER["Dev/partner VPC"]
  PEER -->|"Alternate egress path"| OUT["Internet / external endpoint"]
  FW["Central egress inspection"] -. "Not on this route" .-> PEER
~~~

Defenses:

- Permit only **specific API/data flows** instead of direct database access.
- Restrict egress from prod to peers and from peers to approved destinations.
- Capture flow/audit logs in both VPCs; know which VPC holds sensitive data.
- Enforce IAM/database authorization, encryption, and appropriate DLP/classification.
- Review **transit/return/bypass paths** against the inspection architecture.

A private connection does not mean "approved data sharing". **Data classification and processing purpose** still govern whether data may be transferred.

### 9.3. Management-plane abuse

If an IAM principal holds permissions to **create peering + accept attachments + modify route tables + update security groups**, it can make an otherwise isolated system reachable. Commands can originate from the cloud control plane rather than any host inside a VPC.

Controls:

1. **Least-privilege IAM** for peering, route tables, SGs/NSGs, and DNS sharing.
2. Separate the **requester** and **approver** for cross-account peering where workflows allow.
3. **Organization policies/guardrails** restricting permitted peer accounts, projects, and regions.
4. Infrastructure as Code (IaC) with peer review and policy-as-code checks before deployment.
5. Audit all Create/Accept/Delete peering actions, route additions/replacements, firewall rule changes, and DNS zone attachments.
6. Alert when configurations change **outside the pipeline** or outside change windows.

**Cloud API audit logs** must be protected from tampering/deletion and aggregated into a security-managed location with separate access controls.

### 9.4. Cross-tenant trust and acquired networks

A sandbox project, newly acquired subsidiary, or partner network may contain endpoints not managed to production standards. Connecting them can bring existing weaknesses close to critical assets:

| Peered source | Key question | Controls |
| --- | --- | --- |
| Dev → Prod | Which prod resources does dev genuinely need? | Narrow API/endpoints, deny DB/admin, identity controls |
| Partner → Corp | Can CIDR or owner change? | Contract/owner, endpoint access, mTLS, expiry |
| Acquired company → Corp | IP overlap, IAM/EDR/patching baseline? | Quarantine zone, inspection, staged onboarding |
| Region DR → Primary | Does failover introduce bypass paths? | Symmetric policies, DR exercises, audit |
| Shared services → Many spokes | How much does one compromised service affect? | Segmented route tables, per-service roles |
| Security tooling VPC → Production | Do tooling agents hold broad admin rights? | JIT access, RBAC, audit, no default full network trust |

### 9.5. Shadow peering and uninventoried configurations

A peering attachment created temporarily for a ticket can linger for years. Even with zero traffic on audit day, it remains a **latent path** if routes or security policies change later.

Track:

- Whether all attachments have an **owner, purpose, ticket, review date, and `expires_when`** where applicable.
- Which route tables **reference the attachment**.
- Which SG/NSG/firewall rules **permit peer sources/destinations**.
- Which private DNS zones/resolvers are shared.
- Historical traffic and related vulnerabilities/identities.
- Whether dormant peering no longer needed has been **decommissioned properly**.

**Do not automatically delete peering merely because flow logs show no traffic**: logging coverage may be incomplete, it may be a rarely used DR path, or it may be a backup link. Verify owners and dependencies before removal.

### 9.6. Outage risk and blast radius

Not every peering mistake is a security breach; major incidents are frequently availability outages:

- Injecting `10.0.0.0/8` causes traffic for multiple spokes to misroute.
- A false transitivity assumption leaves services depending on A→C unreachable.
- DNS forwarding loops or private zone overrides cause widespread failures.
- BGP failover produces asymmetric return paths.
- Security group references / identity policies do not work cross-account for the actual peering type.
- A central firewall/router saturates or an attachment is accidentally deleted.
- A shared network owner changes policy, cutting off hundreds of workloads.

**Blast radius** is the scope of workloads, data, or traffic impacted by a change or compromise. In full-mesh peering, link counts and policy dependencies grow rapidly; a hub reduces operational links but creates a **concentrated dependency point**. The right design balances **isolation, availability, cost, ownership, and observability**.

### 9.7. Insecure protocols over private peering

A common misconception: "Because traffic traverses peering/private backbone, HTTP, plaintext databases, or credentials don't need TLS." In multi-tenant, cross-account, hybrid environments, or when a host is compromised, never rely solely on the "private" label.

Priorities:

- Baseline TLS 1.2/1.3, plus mTLS where service identity is needed.
- Proper backend certificate/hostname verification on every hop, including intermediate proxies.
- Credentials/secret management without embedding keys in URLs or logs.
- Least-privilege IAM/API authorization and database roles.
- Distinguish hop-by-hop transport encryption; do not call TLS bridging true end-to-end TLS without decryption points.

**Private peering does not prove who is on the other end of a socket**, and source IPs may be altered by NAT or proxies.

## 10. Zero Trust, workload identity, and inter-service connection controls

### 10.1. Distinguishing four permission layers

When a microservice in VPC-B calls an API in VPC-A, never collapse the whole chain into "peered so trusted". Four layers must be evaluated:

| Layer | Question | Example controls |
| --- | --- | --- |
| **Network reachability** | Do routes and filters allow reaching the target IP/port? | Route tables, SG/NSG, ACL, NetworkPolicy |
| **Transport peer authentication** | Is the TLS peer the expected trusted service/host/tenant? | TLS certificate hostname validation, mTLS identities |
| **Principal authentication** | Which workload, service account, or user is making the request? | Workload IAM, signed tokens, workload identity, OAuth/OIDC |
| **Authorization** | What actions is that principal permitted on this resource? | API scopes, RBAC/ABAC, database permissions |

**Peering directly affects only the reachability layer** and does not replace the other three. Even when VPC-A and VPC-B belong to the same organization, relying primarily on CIDR allowlists without service identity lets a compromised workload in a peer hit APIs never meant for it.

### 10.2. Properly authorized service-to-service access

Example **Reporting→Orders read-only API**:

~~~text
Network:
  Source: reporting-service in VPC-B
  Destination: orders-api endpoint in VPC-A
  Protocol: TCP/443
  Deny: other destinations and management ports

TLS:
  Client verifies orders-api server certificate/SAN.
  Orders API verifies reporting-service workload identity via mTLS
  or an approved service authentication mechanism.

Application:
  Authorized scope: orders:read-summary
  Forbidden scope: orders:modify, payments:write, user:admin

Audit:
  Log source identity, destination service, action, decision, time.
  Do not store private keys, access tokens, or raw customer data in flow logs.
~~~

If a gateway terminates TLS and opens a new TLS session to Orders API, the backend must recognize that the **downstream TLS certificate belongs to the gateway**, not inherently to reporting-service. Propagating original caller identity requires a **protected, verified mechanism**; never blindly trust a client-supplied HTTP header.

### 10.3. Service-identity access outperforms broad IP rules

IP/CIDR allowlists help constrain reachability, but in autoscaling, ephemeral-instance, and multi-account environments, IPs are neither stable nor tied to application identity. Where platform capabilities allow, combine:

- **Security group references/identity-based selectors** within supported scopes.
- Kubernetes NetworkPolicy based on namespace/pod labels and appropriate CNI policies.
- Service mesh mTLS identity / SPIFFE-like service identity per implementation.
- API gateway IAM/OIDC/token validation checking audience, issuer, and expiry.
- Cloud IAM/resource policies for managed services.

**Do not replace routes/firewalls with IAM alone:** a misconfigured service, legacy TCP listener, or proxy bug may fail to enforce expected authorization. Defense in depth requires **network controls + service identity + API permissions**.

### 10.4. East–west inspection is not always at the hub

**East–west traffic** is communication between workloads/services within or across internal networks. An organization may deploy a centralized hub firewall to inspect inter-spoke traffic; however, if a pair of VPCs has direct peering bypassing the hub, or workloads in the same subnet talk directly, traffic may **never traverse the hub firewall**.

Distinguish accordingly:

- **Central network firewall** inspects only routes steered through it.
- **Distributed SG/NSG/firewall policies** enforce closer to the workload.
- **Service mesh/gateway** controls and observes requests actually passing through mesh proxies.
- **Host EDR** observes processes and network activity on hosts running the agent.
- **Application audit logs** record actions, users, and tokens invisible to flow logs.

**A Firewall Allow/Deny dashboard does not represent 100% of cloud traffic** when bypasses, un-onboarded regions, or alternate private endpoints exist. Measure coverage explicitly.

### 10.5. Zero Trust when using private endpoints

A private endpoint limits broad network exposure to one service, yet still requires:

1. Checking **consumer principal and endpoint/service policies**.
2. Enabling TLS and verifying peer certificates/hostnames per design.
3. Blocking unapproved public routes/alternate endpoints when private-only is mandatory.
4. Permitting only necessary API actions via IAM/tokens.
5. Ensuring endpoint DNS never points accidentally to a cross-tenant resource.
6. Auditing endpoint creation/deletion and acceptance-permission changes.

A **private route** does not make sensitive data "safe to share" with every consumer able to connect.

### 10.6. Segmentation principles by trust tier

A practical model:

| Trust tier | Network examples | Permitted connectivity | Default |
| --- | --- | --- | --- |
| Tier 0 — Security management | Key management, IAM connector, security tooling | Approved admin/service identities only | Deny from dev/partner/guest |
| Tier 1 — Production data | Databases, secrets, and PII services | Specific authenticated/authorized service-to-service | Deny direct cross-peer DB access |
| Tier 2 — Production apps | APIs/frontends/internal services | Use-case API endpoints | Deny management and DB unless required |
| Tier 3 — Development/test | Test workloads, CI agents | Artifact mirror/synthetic data, approved APIs | Deny prod network access |
| Tier 4 — Partner/acquired | External tenant or newly onboarded network | Private endpoints, gateway-limited routes | Deny all other reachable prefixes |
| Tier 5 — Guest/IoT | Guest Wi-Fi, IoT, test devices | Broker/Internet per policy | Deny internal admin/data |

Tier names serve as an **illustrative classification framework**, not a mandatory standard. Separating route domains and identity policies by trust tier helps curb trust expansion whenever a new peering is added.

## 11. Architectural patterns and connectivity scaling decisions

### 11.1. Direct peering for a few networks with clear use cases

~~~mermaid
flowchart LR
  A["VPC A — Orders Prod\n10.10.0.0/16"] <-->|"Peering A–B"| B["VPC B — Reporting\n10.20.0.0/16"]
  B -->|"HTTPS/mTLS only"| API["Orders read-only API"]
  A --> API
  API -. "No direct DB access" .-> DB[("Orders DB")]
~~~

With one consumer and one service, direct peering can remain simple if:

- CIDRs do not overlap and route support is confirmed.
- SGs/NSGs tightly constrain source/destination/port and matching egress.
- The consumer calls only an authenticated API, with no direct DB access.
- No A→C transit through VPC-B is required.
- Owners, rollback, and monitoring are defined from the start.

**Do not create dev-to-prod peering merely for SSH convenience**, as over time it can turn into a cross-tier escalation path.

### 11.2. Full-mesh peering and operational overhead

In a model where **every pair of VPCs connects directly**, the potential number of pairs is:

\[
\frac{n(n-1)}{2}
\]

For example, 5 networks have up to 10 direct pairs; 20 networks have up to 190 pairs. Not all pairs must be provisioned, yet operational paths multiply quickly under a full-mesh approach.

**The problem is not just attachment counts:** each pair brings route tables, SG/NSG rules, DNS forwarding, owners, certificate trust, log coverage, failover tests, data transfer costs, and access assumptions. A mesh may work at small scale but becomes unwieldy across hundreds of workloads and multiple tenants.

### 11.3. Hub-and-spoke with isolated routing domains

~~~mermaid
flowchart TB
  PROD["Spoke Production"] <--> H["Transit hub / route tables"]
  DEV["Spoke Development"] <--> H
  PARTNER["Spoke Partner"] <--> H
  SHARED["Shared Services"] <--> H
  H <--> FW["Firewall / Inspection\nif paths are forced here"]
  H <--> ONP["On-prem VPN/private circuit"]
~~~

A hub can simplify connectivity and add control points, provided you:

- **Separate route tables/associations/propagations** across prod/dev/partner.
- Maintain **symmetric inspection routing** for stateful firewalls.
- Protect the **hub control plane**, as a single misconfiguration can expose multiple spokes.
- Expose **shared services** strictly by policy rather than treating the shared VPC as universally trusted.
- Test hub/firewall failover across routes, NAT, DNS, and logging.
- Eliminate unapproved **direct spoke-peering bypasses**.

**A hub is an architectural tool, not automatic isolation.** If all spokes attach to a shared route domain exchanging routes freely with broad SG rules, the hub becomes a **lateral movement amplifier**.

### 11.4. Security VPC and inspection hub

One design places **virtual firewall appliances, central egress NAT, DNS security resolvers, and logging** inside a shared security VPC. Spoke traffic routes through the hub when required by policy.

Conditions for effectiveness:

1. **Spoke and hub** route tables force inspected traffic through the firewall.
2. No arbitrary direct peering/transit routes or direct Internet egress bypasses exist.
3. Firewalls have adequate throughput, session state capacity, and cross-zone failover.
4. Return paths never bypass the firewall and NAT mappings remain consistent.
5. Proxy/WAF/TLS decryption policies are evaluated separately; an L3/L4 firewall does not automatically inspect plaintext HTTP.
6. Logs across firewall, DNS, VPC flows, and cloud audit are correlated.

**Do not assume all private endpoints traverse the central firewall.** Certain service-to-service paths or private service endpoints may take distinct routing; map and test the **effective data path** for each type.

### 11.5. Using private service endpoints instead of broad network peering

If the Analytics team only needs to read the **Orders summary API**, two options exist:

| Option | Network exposure | Advantages | Limitations |
| --- | --- | --- | --- |
| Analytics↔Orders peering | Potential reachability across network prefixes per policy | Flexible for multiple services | Reachability can be broad; requires tight SG/NSG and service auth |
| Private service endpoint/attachment | Only the published endpoint/service per capability | Narrows network surface, easier tenant isolation | Requires endpoint support, DNS/endpoint policies |
| API gateway over private link | Publishes API per route and auth policy | L7 validation, quotas, JWT/mTLS | Gateway becomes a trust boundary; added cost/ops |

**Do not claim private endpoints are always "safest"** if endpoint policies are overly permissive or backend auth is weak; they narrow network reachability but do not replace business authorization.

### 11.6. Multi-region design and disaster recovery

DR requirements can introduce routes from primary to standby and on-prem:

~~~text
Primary Region:
  Orders API + active database

DR Region:
  Orders standby + replicated data

Cloud WAN/Transit + region peering:
  Private API health and replication paths

Required controls:
  TLS/mTLS, DB replication identity, CIDR/IPAM, route and DNS failover
  Deny unapproved client traffic into standby databases
~~~

Risks: overly broad replication ports, unpatched or unmonitored standby environments, DNS failover pointing to unprotected subnets, out-of-sync secret/cert rotation, differing default routes. **DR must be tested as an active, existing trust boundary**, not merely a diagram activated during an outage.

### 11.7. Multi-cloud network extension

Connecting AWS, Azure, GCP, private cloud, or data centers usually involves more than **direct peering** under one API. It may require VPNs, dedicated circuits, managed routers, or WAN/interconnect services.

Differences to address:

- **CIDR/IPAM** and IPv6 allocation.
- **Control-plane ownership** across each cloud account/subscription/project.
- Differing **route propagation/BGP** and firewall semantics.
- Cross-provider **DNS private zone/resolver forwarding**.
- **Workload/service identities** not unified under a single IAM system.
- **Flow logs** with differing schemas, retention, and sampling.
- **TLS trust roots and certificate rotation** per cluster/service mesh.
- **Cost/latency/egress charges** and operational ownership during incidents.

Do not lump these architectures together as "cloud A peering cloud B" when traffic actually crosses WANs/routers/VPNs with independent policies.

### 11.8. Hub route-table separation pattern

~~~yaml
# PSEUDO-YAML: describes route domains, not a vendor-specific cloud manifest.
hub:
  name: security-transit-hub
  route_domains:
    production:
      attachments: [orders-prod, payments-prod]
      allowed_imports: [shared-auth-api, central-dns]
      denied_imports: [dev, partner, guest]
    development:
      attachments: [development]
      allowed_imports: [shared-artifact-mirror, central-dns]
      denied_imports: [production-data, production-management]
    partner:
      attachments: [partner-a]
      allowed_imports: [partner-facing-api]
      denied_imports: [production-subnets, shared-admin, development]
  inspection:
    route_sensitive_flows_via_firewall: true
    require_symmetric_return_path: true
  governance:
    config_review_required: true
    log_effective_routes: true
    deny_unapproved_attachment: true
~~~

Fields such as **allowed_imports/denied_imports** express **policy intent** here. Real deployment platforms may lack a matching deny expression: operators must prove isolation using **effective route tables, firewall policies, and negative connectivity tests**.

## 12. Observability: knowing which networks are actually connected

### 12.1. Data sources and what they can prove

| Source | Observable information | Cannot prove on its own |
| --- | --- | --- |
| Cloud network inventory | VPC/VNet, subnet, CIDR, peering, transit attachments, owner | Whether an application can actually connect |
| Effective route tables | Destination prefix, next hop, route source/propagation | Whether firewall or identity allows traffic or API auth succeeds |
| VPC/VNet flow logs | IP/port/protocol, bytes, action/status per platform | HTTP payload, user identity, or what data was read |
| Firewall/IDS/IPS logs | Allow/deny, session, signature, network path | All traffic if bypasses or coverage gaps exist |
| Cloud control-plane audit logs | Creating/editing peering, routes, SG/NSG, DNS, IAM | Whether an application actually used the new route |
| DNS resolver logs | Query name, response IP/time per capability | Whether the client accessed the IP or was authorized |
| VPN/BGP gateway telemetry | Tunnel health, peer state, advertised/learned prefixes | Traffic across prefixes blocked at endpoints |
| NAT/Proxy logs | Source–destination mappings and timestamps | Specific user if workload/session identity is missing |
| TLS/mTLS/API gateway logs | Peer auth, request ID, app action, decision | Underlying network origin route without flow correlation |
| IAM/resource policy audit | Principal permissions on cloud APIs/data services | Whether the workload actually exercised the permission |
| EDR/runtime monitoring | Processes, network sessions, host behavior | Traffic on hosts without agents |

**Document coverage limits** by region, service type, and time. An alert stating "no traffic seen at hub firewall" does not prove A↔B is silent if direct peering or private endpoints exist outside the monitored path.

### 12.2. Correlation must rely on event time and source

Example event sequence:

~~~text
10:00:00Z  IAM audit: principal X created peering A-B
10:00:04Z  Network audit: peer accepted
10:00:20Z  Route change: 10.20.0.0/16 via peering
10:00:30Z  SG changed: allow TCP/443 from 10.20.0.0/16
10:01:05Z  Flow log: 10.20.20.25 -> 10.10.10.10 TCP/443 allowed
10:01:08Z  API: principal reporting-service requested /summary, 200
~~~

Only with multiple reliable sources can we establish that **peering was created, routes and security policies changed, the flow occurred, and the API processed the call**. Each step does not automatically imply the next. When audit logs are missing, never fabricate a timeline; mark it **unknown / missing evidence**.

### 12.3. Suggested event schema

~~~json
{
  "event_id": "cloud-net-lab-0007",
  "event_time": "2026-11-28T10:01:05Z",
  "source": "synthetic-flow-log",
  "environment": "lab",
  "network": {
    "source_vpc": "reporting-b",
    "destination_vpc": "orders-prod-a",
    "connectivity_type": "direct-peering",
    "attachment_id": "peer-lab-007",
    "route_policy_version": "routes-17"
  },
  "flow": {
    "src_ip": "10.20.20.25",
    "src_port": 51514,
    "dst_ip": "10.10.10.10",
    "dst_port": 443,
    "protocol": "tcp",
    "decision": "allow",
    "bytes": 12034
  },
  "validation": {
    "app_authn_observed": false,
    "app_authorization_observed": false,
    "identity_source": "network_flow_only"
  },
  "synthetic": true
}
~~~

This schema is **custom-designed for illustration**, not an official AWS/Azure/GCP flow log format. **Flow log allowed** does not mean the application returned HTTP 200 or customer data was read; application logs with request IDs and verified identities are needed.

### 12.4. High-value alerts

| Use case | Observed condition | Investigation action |
| --- | --- | --- |
| **Unexpected peering created** | Attachment created/accepted outside IaC/change ticket | Inspect principal, owner, and route scope |
| **Route table expanded** | Broad prefix or `0.0.0.0/0` / new default route added | Diff effective routes, next hops, blast radius |
| **Prod–Dev path opened** | Route + SG/NSG allows bridging two trust tiers | Run negative tests and verify owner/exception |
| **Transit propagation anomaly** | Hub imports unexpected prefixes or attachments outside baseline | Inspect import/export/association route domains |
| **Hybrid BGP leak** | Unfamiliar learned prefixes or sudden spike in prefix count | Review BGP policies, gateway peers, fallback routes |
| **Sensitive port reached** | Flow from peer targeting DB/admin ports | Check whether misconfigured allow or merely denied attempt |
| **Egress via peer** | High byte volume from prod to network with Internet egress | Review with data owner, firewall/NAT, and app audit |
| **DNS namespace conflict** | Private host resolves differently across regions/VPCs | Inspect resolver policy, shared zones, change timeline |
| **Direct path bypass inspection** | Flow A↔B lacks records at expected firewall | Check logging gaps and actual routing path |
| **IPv6 policy mismatch** | IPv6 flow permitted outside IPv4 policy | Review AAAA records and IPv6 routes/firewall rules |
| **Peering owner removed** | Active peering with no valid owner/ticket | Inventory review, dependency confirmation |
| **Log/flow coverage lost** | Collector disabled, lagged, or sampling changed | Raise visibility-gap alert; do not infer traffic dropped |

**Monitoring is only as strong as verified route coverage and log correctness.** Adding more SIEM rules without fixing VPCs that lack flow export leaves blind spots.

### 12.5. Flow volume and data classification

Flow logs may use sampling or aggregation; one record can represent multiple packets as defined by the provider. Never treat **record counts** as exact connection counts without reading platform semantics.

Data governance:

- Restrict **IP/hostname/user/account ID** access via retention limits and access controls.
- Never log plaintext secrets, tokens, or raw customer payloads in network telemetry.
- Protect permissions to modify **flow log exports, buckets/KMS keys, and SIEM indexing** from routine application-ops principals.
- For forensics, preserve **raw event references, source, timestamp, ingestion delay, and chain of evidence**.
- Avoid attributing traffic from a **NAT IP** to one user/host without translation and session mapping.

### 12.6. Measuring defensive capability

Useful metrics:

- **Number of peering/transit attachments** with valid owner, ticket, and review date.
- **Number of reachable prod↔dev/partner paths** in the network graph, not just active connections.
- **Number of route/SG/NSG/DNS changes** outside IaC or approved windows.
- **Number of sensitive-port allow flows** between trust tiers; deny ratio per use case.
- **Number of VPCs/VNets with complete flow/audit/DNS logs** and active collector heartbeats.
- **Time to detect and remediate a route leak or unauthorized attachment**.
- **Hybrid failover duration**, plus latency/availability after path switch.
- **Number of stale/expired peer permissions** reviewed and revoked through process.

Do not rely on **firewall deny counts** as a standalone metric: denies can spike due to legitimate tests, internal scanning, or newly applied policies; evaluate **risk evidence, coverage, and business outcomes**.

## 13. Threat modeling with STRIDE, blast radius, and trust graphs

### 13.1. Assets to protect

Before creating an attachment, inventory:

- **Data assets:** production databases, customer data, backups, analytics warehouses, secrets.
- **Critical APIs:** identity providers, payments, administrative APIs, cloud metadata-related services.
- **Control-plane privileges:** IAM principals, route/peering/firewall update rights, DNS zone management.
- **Connectivity infrastructure:** VPN gateways, transit hubs, firewall appliances, NAT, and DNS resolvers.
- **Workload identities:** service accounts, mTLS certificates, API tokens, private endpoint policies.
- **Observability:** flow/audit/DNS logs, SIEM, IDS/IPS, EDR, and policy-as-code pipelines.
- **Availability dependencies:** shared DNS, route tables, hubs, firewall HA, VPN/private circuits.

**Assets and privileges matter more than CIDR size**: a small peering to a service holding production secrets can carry more risk than a large network containing only synthetic data.

### 13.2. Threat scenario matrix

| ID | Risk scenario | Preconditions | Potential impact | Control/test |
| --- | --- | --- | --- | --- |
| CNP-01 | Dev workload moves laterally to Prod | Broad routes and firewalls, weak service/identity checks | Unauthorized access or ransomware spread | Prod–Dev deny matrix, network policy, API auth |
| CNP-02 | Data egress via VPC peer | Prod transfers data to less-monitored network | Exfiltration outside inspected Internet egress | DLP, egress control, peer flow/NAT logs, service auth |
| CNP-03 | Out-of-process peering created | IAM allows unauthorized create/accept peering | Unreviewed network paths opened | Org guardrails, approvals, cloud audit alerts |
| CNP-04 | Route propagation leak | Transit hub imports/exports overly broad prefixes | Dev/partner sees production/admin prefixes | Route table isolation, route policy tests |
| CNP-05 | CIDR overlap with acquired network | Two sites share private address space | Misrouted destinations/blackholes, complex NAT | IPAM, renumbering, or mediated service access |
| CNP-06 | Default route shifted via peer | Misconfigured `0.0.0.0/0` or unintended transit | Egress inspection bypass or outage | Effective-route review, staged rollout |
| CNP-07 | Stateful firewall bypassed by asymmetric routing | Request and response traverse different paths | Timeouts, session drops, inspection gaps | Symmetric path tests, firewall session telemetry |
| CNP-08 | Private DNS zone shared by mistake | Wrong resolver/zone association | Service confusion, cross-tenant requests | Private DNS ownership, SAN/mTLS checks, negative DNS tests |
| CNP-09 | IPv6 more permissive than IPv4 | Dual-stack routes/ACLs lack security parity | Bypass of IPv4-only policies | IPv4/IPv6 access tests, AAAA record audit |
| CNP-10 | On-prem VPN/tunnel keys compromised | Weak credentials/gateway IAM | Unauthorized access over hybrid link | Key rotation, peer authentication, firewalling |
| CNP-11 | Dedicated circuit treated as encrypted | Missing required TLS/IPsec | Data exposed on link below baseline | TLS/mTLS/IPsec per threat model |
| CNP-12 | BGP advertises overly broad prefix | Missing prefix filtering/import limits | Internal route hijack/leak, outage | Explicit allowlists, max prefixes, alerts |
| CNP-13 | Private endpoint targets wrong service/tenant | Misconfigured endpoint policy/service identity | Data sent to unintended resource | Endpoint acceptance, DNS, TLS/authn/authz |
| CNP-14 | Shared hub compromised | Broad hub IAM/firewall policies | Multiple VPCs and accounts impacted | Segmented route domains, RBAC, HA, audit |
| CNP-15 | Logging misses direct peering path | Sensors placed only at central hub | East–west activity goes undetected | Per-VPC flow logs, traffic path validation |
| CNP-16 | Shadow peering persists post-project | Missing owner/review/offboarding | Accumulation of unnecessary access paths | Inventory expiry/review and dependency-based removal |
| CNP-17 | SG opens database/admin ports | "Temporary `/16` all ports" left open | Out-of-policy DB/admin access | Port/identity allowlists, policy-as-code |
| CNP-18 | Cloud API principal modifies route/DNS | Excessive control-plane privileges | Traffic rerouting, target swap, outage | Least privilege, separation of duties, audit |
| CNP-19 | Hybrid failover takes uninspected path | Backup VPN differs from primary policy | Bypass or outage during DR | Failover game days, parity tests |
| CNP-20 | Route/attachment deleted accidentally | Unmanaged dependencies | Cross-account/region outage | Change review, dependency graph, rollback |

These are **potential risks**, not proof that a cloud account has been compromised. Discovering an expanded route must be correlated with firewall, identity, and traffic data before concluding actual impact.

### 13.3. STRIDE across trust boundaries

| STRIDE category | Example in peering | Key controls |
| --- | --- | --- |
| **Spoofing** | Trusting peer source IP as user identity; invalid mTLS peer identity | Workload identity, TLS SAN verification, IAM |
| **Tampering** | Unauthorized edits to route tables, SGs, NSGs, or DNS | IAM, approvals, IaC drift detection, audit |
| **Repudiation** | Unknown who created peering or opened TCP/5432 | Control-plane logs, versioned change records |
| **Information Disclosure** | Prod data sent over peer to unmonitored environment | Egress controls, DLP, mTLS, data classification |
| **Denial of Service** | Hub/firewall/VPN saturation or blackhole route | HA, capacity planning, fallback, route tests |
| **Elevation of Privilege** | Dev network reaching admin endpoint; CIDR-based trust | Segmentation, per-request authorization, JIT admin |

### 13.4. Defensive attack tree

~~~mermaid
flowchart TD
    ROOT["Risk objective: unintended access expansion\nvia cloud network peering"] --> PATH{"Emergence path"}
    PATH --> CTRL["Control-plane change"]
    PATH --> NET["Network route/firewall"]
    PATH --> NAME["DNS / service identity"]
    PATH --> DATA["Data movement/egress"]
    CTRL --> CT["IAM, approvals, audit,\npolicy-as-code"]
    NET --> NT["Route isolation, CIDR/IPAM,\nSG/NSG, effective path tests"]
    NAME --> DT["Private zone ownership,\nTLS/mTLS and authorization"]
    DATA --> ET["Egress restrictions,\nflow/DLP/application logs"]
    CT --> RESP["SOC/NOC detection,\ncontainment and verification"]
    NT --> RESP
    DT --> RESP
    ET --> RESP
~~~

This diagram does not provide attack instructions; it identifies where controls and verification evidence belong. **The mere existence of a route is insufficient to conclude an attacker is exploiting it**, yet it can widen the blast radius and should be addressed based on asset sensitivity.

### 13.5. Graph model for network exposure

Model the following:

- **Nodes:** VPC/VNet, subnet, transit route domain, VPN gateway, private endpoint, workload/service.
- **Edges:** peering attachment, route, policy-allowed flow, identity-authorized API, DNS resolution.
- **Node attributes:** owner, environment, data classification, trust tier, IP prefixes, logging coverage.
- **Edge attributes:** source/destination, protocol/port, route next hop, SG/NSG/firewall, approval/expiry.

Crucial distinction: **a peering edge differs from an allowed-flow edge**. Two VPCs with an attachment but lacking routes or blocked by firewalls may have no workload reachability. Conversely, a service API over a private endpoint can be reachable without full peering.

### 13.6. Evidence-based risk scoring

One prioritization approach:

| Finding | Network evidence | Verified impact | Suggested priority |
| --- | --- | --- | --- |
| New peering without routes | Attachment change | No proof of reachability yet | Governance review |
| Dev route to Prod management | Route + SG/NSG allow | Administrative reachability | High |
| Dev→Prod DB flow denied | Denied flow from peer | Does not prove compromise | Investigate source, preserve deny |
| Prod→Partner API bytes spike | Flow/network telemetry | Possible transfer; payload unknown | Context and data classification dependent |
| Route propagation changes `0.0.0.0/0` next hop | Effective route diff | Potential outage or inspection bypass | High if widespread workload impact |
| New DNS zone attached to production | Control-plane log | Potential name-resolution shift | Investigate identity/service impact |
| Flow logs missing after gateway change | Health/collector telemetry | Loss of visibility | Prioritize monitoring recovery |

Never substitute an **unexplainable "risk score"** for concrete evidence: document exact routes, sources/destinations, SGs, timestamps, owners, and missing evidence.

## 14. Controlled peering deployment: from approval to rollback

### 14.1. W1 — Define use case and trust boundaries

Before creating a peering or transit attachment:

1. Record the **business purpose**: which specific service needs to call what?
2. Identify the **requester/owner** of both VPCs/VNets, accounts/projects/subscriptions, and regions.
3. Inventory **IPv4/IPv6 CIDRs**, subnets, route tables, DNS zones, and existing links.
4. Identify **sensitive data and network tiers** reachable through the link.
5. Choose **peering, private endpoint, transit hub, or VPN** based on requirements and product constraints.
6. Define the **allow/deny matrix** specifying exact source, destination, protocol, port, and workload identity.
7. Define **log/metric paths** and post-rollout monitoring ownership.
8. Prepare a rollback plan and list of impacted dependencies.

If the owner or connectivity purpose is unclear, never open full-CIDR peering to "figure it out later".

### 14.2. W2 — Configuration review via IaC and policy-as-code

Maintain routing and security policies in version-controlled, approval-gated infrastructure. Illustrative policy spec:

~~~yaml
# PSEUDO-POLICY: not a native file for AWS/Azure/GCP.
connection_request:
  id: PEER-ORDERS-REPORTING-2026
  requester: orders-platform
  peer_owner: reporting-platform
  source_network: reporting-b
  destination_network: orders-prod-a
  source_cidr: 10.20.0.0/16
  destination_cidr: 10.10.0.0/16
  authorized_flow:
    source_workload: reporting-service
    destination_service: orders-summary-api
    protocol: tcp
    port: 443
    transport_authentication: mTLS
    application_scope: orders:read-summary
  forbidden_flows:
    - reporting-to-orders-database
    - reporting-to-management
    - dev-to-prod-via-reporting
  routing:
    transit_allowed: false
    ipv6_reviewed: true
    dns_private_zone_scope: reviewed
  change_control:
    owner: network-security
    approval_required: true
    review_by: 2027-02-28
  logging:
    flow_logs_both_sides: true
    audit_route_changes: true
    sensitive_flows_alert: true
~~~

**`transit_allowed: false`** expresses logical intent only; it does not stop a transit hub or gateway from forwarding. Enforce it through **route tables, attachment associations, SGs/NSGs, firewalls, and verification tests**.

### 14.3. W3 — Pre-change snapshot and inventory

Before making changes:

- Export **effective route tables** of affected subnets/workloads.
- Record peering/transit status, owners, and account/region identifiers.
- Snapshot **SG/NSG/firewall rules, DNS forwarding, and private zone attachments**.
- Inspect IPv6, Internet egress paths, NAT mappings, and VPN/BGP status.
- Document **expected traffic flows** and assets relying on existing routes.
- Baseline TCP/TLS latency, errors, application metrics, and firewall/flow logs.

Snapshots contain sensitive operational data; do not publish credentials, internal route inventories with private tenant details, or kubeconfigs inside uncontrolled tickets.

### 14.4. W4 — Scoped rollout

A suggested sequence (adapt to product semantics):

1. Ensure **non-overlapping CIDRs** or an approved translation architecture.
2. Create the peering/attachment with the **verified peer and approvals**.
3. Configure routes for only the necessary subnets as supported.
4. Apply **deny-by-default SG/NSG/firewall policies with narrow exceptions**.
5. Configure DNS/private zones or resolver forwarding within approved scope.
6. Configure mTLS, client identities, service authorization, and secrets/certs as required.
7. Enable flow/audit/DNS/TLS logs and verify collector heartbeats.
8. Run **positive and negative tests** from proper sources, verifying return paths and IPv6 where applicable.
9. Obtain sign-off from both owners and record results in the change ticket.
10. Monitor SLO and risk telemetry before expanding to additional networks.

**Do not test connectivity solely by pinging an IP on a wide-open host**: test the exact service, port, and identity, and prove forbidden flows stay blocked.

### 14.5. W5 — Acceptance criteria

| Criterion | PASS when | FAIL / remediate when |
| --- | --- | --- |
| Attachment | Correct peer, owner, region, and state | Connected to unapproved account/tenant |
| CIDR/IPAM | No unintended ambiguity or overlap outside design | Overlap causes misrouting or DNS confusion |
| Routing | Effective routes match source/destination and return path | `0.0.0.0/0` or production prefixes exposed out of policy |
| Firewall | Only authorized workloads/ports pass | Dev/partner reaches DB/admin ports |
| DNS | Private names return expected IP/service | Wrong split zone or queries leak to wrong resolver |
| TLS/mTLS | Peer cert/identity verified, API auth enforced | Connection succeeds without verification or accepts wrong principal |
| Hybrid | VPN/BGP import/export prefixes match policy | Route leak or unintended gateway transit |
| Logging | Both sides emit telemetry and audit trails | Missing logs or missing alerts on route edits |
| Resilience | Failover/drain works without bypassing controls | Backup path holds different permissions than primary |
| Ownership | Clear ticket, rollback plan, and re-review date | Unowned shadow peering |

### 14.6. W6 — Scoped and dependency-aware rollback

When a route leak or overly broad policy is detected:

1. Identify affected **attachments, route tables, security rules, and workloads**.
2. Choose the least disruptive narrowing action: **revert route, remove unexpected propagation, tighten SG/NSG, or block service ports** under approval.
3. If peering removal is mandatory, verify **DR, DNS, service discovery, and legitimate dependencies** first.
4. Confirm **return paths, NAT state, and firewall sessions** will not cause wider breakage after the change.
5. Verify forbidden traffic is denied while legitimate traffic continues working.
6. Collect logs and timeline, trace change origin, and fix IAM/change-control gaps.

**Do not reflexively delete all routes/attachments on an alert**, because a peering link may carry business-critical APIs or DR paths. Balance **containment and availability** based on severity, permissions, and response plans.

### 14.7. W7 — Periodic review

Review periodically whenever:

- Adding an account/project/subscription, region, CIDR, or IPv6 range.
- A team transitions from dev to prod or changes ownership.
- Onboarding a partner, acquired business, on-prem site, or new VPN/private circuit.
- Enabling route propagation, default routes, or an inspection hub.
- Attaching new private DNS zones or private endpoints.
- Changing cloud provider products/regions or service mesh/mTLS CAs.
- Following an incident, audit finding, data-classification update, or regulatory shift.

Any change can turn an existing peering from **"safe yesterday" into "overly broad today"**. Maintain ownership and regression testing throughout the lifecycle.

## 15. Defensive lab: analyzing peering, routing, and allow/deny with synthetic data

This lab uses **synthetic topologies, route tables, firewall decisions, and audit events** to test analytical reasoning without needing a live cloud account or modifying real network configs. If you have an authorized sandbox, you may run **read-only** checks under environment policy; never probe networks outside your authorization.

### 15.1. Lab topology

~~~mermaid
flowchart TB
  R["VPC-B Reporting\n10.20.0.0/16"] <-->|"Direct peering P-AB"| O["VPC-A Orders Prod\n10.10.0.0/16"]
  O --> API["Orders API\n10.10.10.10:443"]
  O --> DB[("Orders DB\n10.10.30.20:5432")]
  R --> RS["Reporting Service\n10.20.20.25"]
  R --> RT["Reporting Tools\n10.20.40.10"]
  O -. "No automatic transit" .-> H["Hub VPC-C / Shared Services\n10.30.0.0/16"]
  H <-->|"VPN / hybrid link"| ON["On-premises\n172.20.0.0/16"]
~~~

**Business requirement:** only Reporting Service `10.20.20.25` is allowed to call Orders API over TCP/443 using mTLS and API scope **`orders:read-summary`**. It must not access Orders DB TCP/5432 or management networks. Reporting Tools also has no permission to call Orders API. VPC-A having a separate link to the hub/on-prem **does not give VPC-B automatic transit to on-prem**.

### 15.2. Synthetic route dataset

~~~text
# VPC-A — Orders production application
route_table_A:
  10.10.0.0/16    -> local
  10.20.0.0/16    -> peering P-AB
  10.30.0.0/16    -> hub attachment P-AC
  0.0.0.0/0       -> controlled egress (if designed)

# VPC-B — Reporting
route_table_B:
  10.20.0.0/16    -> local
  10.10.0.0/16    -> peering P-AB
  0.0.0.0/0       -> approved egress

# VPC-C — Shared Services / Hub
route_table_C:
  10.30.0.0/16    -> local
  10.10.0.0/16    -> attachment P-AC
  172.20.0.0/16   -> VPN attachment

Important:
  No authorized route exists for B -> C or B -> on-prem.
  This is a data model, not cloud vendor route syntax.
~~~

### 15.3. Synthetic firewall/identity dataset

~~~yaml
# PSEUDO-POLICY; do not apply verbatim to a cloud firewall.
policies:
  - id: ALLOW-REPORT-API
    source: 10.20.20.25/32
    destination: 10.10.10.10/32
    protocol: tcp
    destination_port: 443
    require_mtls_identity: reporting-service
    require_api_scope: orders:read-summary
    decision: allow
  - id: DENY-REPORT-DB
    source: 10.20.0.0/16
    destination: 10.10.30.0/24
    protocol: any
    decision: deny
  - id: DENY-REPORT-MGMT
    source: 10.20.0.0/16
    destination: 10.10.50.0/24
    protocol: any
    decision: deny
  - id: DENY-REPORT-TOOLS
    source: 10.20.40.0/24
    destination: 10.10.10.10/32
    protocol: tcp
    destination_port: 443
    decision: deny
  - id: DEFAULT-DENY-CROSS-PEER
    source: 10.20.0.0/16
    destination: 10.10.0.0/16
    decision: deny
~~~

**Semantics note:** in this illustrative policy, rule order and default deny are stated explicitly for discussion and **do not represent evaluation order across every SG/NSG/cloud firewall**. A stateful SG typically lacks explicit deny rules like a general rule engine. Real deployments must map intent into product semantics and verify via tests.

### 15.4. Simulated audit event sequence

~~~json
[
  {
    "id": "E01",
    "event_time": "2026-11-28T09:00:00Z",
    "source": "cloud-audit",
    "action": "CreatePeering",
    "attachment": "P-AB",
    "requester": "network-admin-lab",
    "approved_change": "CHG-007"
  },
  {
    "id": "E02",
    "event_time": "2026-11-28T09:02:00Z",
    "source": "cloud-network",
    "action": "UpdateRoute",
    "network": "VPC-B",
    "destination": "10.10.0.0/16",
    "next_hop": "P-AB",
    "approved_change": "CHG-007"
  },
  {
    "id": "E03",
    "event_time": "2026-11-28T09:03:00Z",
    "source": "cloud-network",
    "action": "UpdateFirewall",
    "network": "VPC-A",
    "rule": "ALLOW-REPORT-API",
    "approved_change": "CHG-007"
  },
  {
    "id": "E04",
    "event_time": "2026-11-28T09:04:00Z",
    "source": "flow-log",
    "src_ip": "10.20.20.25",
    "dst_ip": "10.10.10.10",
    "dst_port": 443,
    "decision": "allow",
    "bytes": 7600
  },
  {
    "id": "E05",
    "event_time": "2026-11-28T09:04:01Z",
    "source": "app-audit",
    "principal": "reporting-service",
    "resource": "orders-summary",
    "action": "read-summary",
    "decision": "allow",
    "http_status": 200
  },
  {
    "id": "E06",
    "event_time": "2026-11-28T09:04:10Z",
    "source": "flow-log",
    "src_ip": "10.20.40.10",
    "dst_ip": "10.10.10.10",
    "dst_port": 443,
    "decision": "deny"
  },
  {
    "id": "E07",
    "event_time": "2026-11-28T09:05:00Z",
    "source": "flow-log",
    "src_ip": "10.20.20.25",
    "dst_ip": "10.10.30.20",
    "dst_port": 5432,
    "decision": "deny"
  },
  {
    "id": "E08",
    "event_time": "2026-11-28T09:10:00Z",
    "source": "cloud-network",
    "action": "UpdateRoute",
    "network": "VPC-B",
    "destination": "10.30.0.0/16",
    "next_hop": "P-AB",
    "approved_change": null
  },
  {
    "id": "E09",
    "event_time": "2026-11-28T09:10:10Z",
    "source": "siem",
    "action": "RouteDriftAlert",
    "route": "VPC-B 10.30.0.0/16 via P-AB",
    "evidence": "E08"
  },
  {
    "id": "E10",
    "event_time": "2026-11-28T09:11:00Z",
    "source": "dns-log",
    "client_network": "VPC-B",
    "query": "shared.internal.example.test",
    "response": "10.30.10.10"
  },
  {
    "id": "E11",
    "event_time": "2026-11-28T09:12:00Z",
    "source": "flow-log-exporter",
    "network": "VPC-B",
    "event": "missing-heartbeat"
  }
]
~~~

**Key points:**

- E01–E03 prove control-plane setup was recorded, **not that the application called anything**.
- E04 proves only that the flow was permitted per the log source; E05 adds evidence of the application principal/action.
- E06/E07 are network-layer **denies**, not compromises.
- E08 is **unauthorized route drift**, yet **A-B direct peering does not automatically forward transit from B to C**. Route `10.30.0.0/16` via P-AB may be unusable or rejected by the platform; **never conclude B reached C** without effective path and flow proof.
- E10 proves DNS returned an IP, **not that the client can reach that IP**.
- E11 reports **loss of visibility**; after this timestamp you cannot claim "VPC-B had no other traffic" from flow logs alone.

### 15.5. Expected decision analysis

| Case | Source → destination | Expected outcome | Why |
| --- | --- | --- | --- |
| C01 | Reporting Service → Orders API TCP/443 | **Allow** with valid mTLS/API scope | Approved use case |
| C02 | Reporting Service → Orders API without mTLS identity | **Deny at TLS/app** | Route/SG allow is insufficient |
| C03 | Reporting Service → Orders API with wrong scope | **Deny authorization** | Right workload, unauthorized action |
| C04 | Reporting Tools → Orders API TCP/443 | **Deny** | Unapproved source workload |
| C05 | Reporting Service → Orders DB TCP/5432 | **Deny** | No direct DB access |
| C06 | Reporting Service → Prod management TCP/22 | **Deny** | No prod admin access |
| C07 | Reporting → Shared VPC-C via VPC-A | **Not automatically routed** | Direct peering non-transitivity |
| C08 | Reporting → On-prem via VPC-A | **Not automatically routed** | No authorized transit |
| C09 | Dev→Prod via hub route without policy | **Deny** | Trust-tier isolation |
| C10 | Peer source → IPv6 sensitive endpoint | **Deny if unauthorized** | Never ignore IPv6 |
| C11 | Peer client to private endpoint without policy grant | **Deny** | Endpoint/service permissions |
| C12 | Reporting API → permitted destination with mispointed DNS | **Fail or alert**, never hit wrong service | DNS/SAN/route mismatch |
| C13 | BGP advertises `0.0.0.0/0` from partner | **Reject/import deny** per policy | Prevent default route leak |
| C14 | Route drift without change ticket | **Alert** and review | Control-plane integrity |
| C15 | Flow exporter heartbeat lost | **Health alert** | Missing telemetry does not mean zero traffic |
| C16 | Peering removed while app retains alternate public path | **Do not declare exposure closed** | Check alternate routes |
| C17 | Partner subnet changes CIDR, SG still allows old range | **Review/quarantine**, do not widen CIDR blindly | Ownership/renumbering |
| C18 | Primary hybrid VPN fails, traffic shifts to backup | **Allow only approved flows** and meet SLO | Policy parity during failover |
| C19 | API logs HTTP 403 after successful TLS/mTLS | **Application deny is normal behavior** | Network success differs from app authorization |
| C20 | Direct DB IP reachable via peer but authn fails | **Network policy should block earlier**, DB auth still denies | Defense in depth |

**Do not attempt to test C07/C08 by configuring router B as an unauthorized transit.** In a theoretical lab, analyzing effective routes and capabilities suffices to prove the assumption "A↔B↔C automatically enables A↔C" is false.

### 15.6. Read-only inspection commands in an authorized sandbox

If a Linux VM in an authorized lab network is available for inspection, you can view:

~~~bash
# View interfaces, IPs, and routes of this lab host itself.
ip -brief address
ip route
ip -6 route

# Check the route selected for a specific lab address.
ip route get 10.10.10.10

# Check DNS resolution for a lab hostname.
getent ahosts orders.internal.example.test

# If allowed by lab tools and policy:
# curl executes a TLS/HTTP request against your own sandbox endpoint.
curl --verbose --max-time 10 \
  https://orders.internal.example.test/health
~~~

These commands **do not replace cloud effective route tables**, because guest-VM routes show only part of the cloud virtual network routing decision. Without assigned lab hostnames/IPs, do not run connection commands; example DNS names may not exist. On Windows, equivalent network administration tools such as **Get-NetRoute, Resolve-DnsName, and Test-NetConnection** may be used within lab permissions.

**Never disable certificate verification** just to make a TLS check "pass". If the lab uses an internal CA, configure the trust store with the authorized CA.

### 15.7. Distinguishing failure types from the lab

| Symptom | Question to check | Do not conclude |
| --- | --- | --- |
| DNS NXDOMAIN | Are zone/resolver/link associations correct? | Peering itself is broken |
| DNS returns `10.10.10.10`, TCP timeout | How are routes, firewalls, return path, listener? | Auth token is wrong |
| TCP connects but TLS verification fails | Are CA, SAN/SNI/hostname correct? | Network peering does not exist |
| TLS/mTLS valid but HTTP 403 | Principal/scope/authorization? | Must widen SG/NSG |
| One-way flow allowed, response times out | Return route, stateless filter, firewall state? | Simply increase app timeout |
| BGP route imports `0.0.0.0/0` | Import/export policy and effective next hop? | Internet egress is protected |
| E08 shows route B→C via A | Does cloud peering support transit? | Traffic bypassed into C |
| No flow logs after E11 | Did collector/exporter heartbeat recover? | All traffic was blocked |

### 15.8. Deliverable lab exercise

Write a 1–2 page analysis covering:

1. Identify the **peering attachment**, source/destination CIDRs, and route tables.
2. List the **3 most critical allowed/forbidden flows** and their controls.
3. Analyze E01–E11 across **control-plane events, flow evidence, application evidence, and telemetry health**.
4. Explain why E08 does not automatically create a transitive route.
5. Design negative tests for **DB, management, IPv6, private endpoints, and on-prem**.
6. Propose remediation when E08 occurs outside IaC **without disrupting Orders API**.
7. Specify **TLS/mTLS and application authorization layers** for C01/C02/C03.
8. Identify at least **3 missing data points** before data exfiltration could be asserted.

**Guidance answer:** peering opens network reachability without validating identity/authorization; unauthorized route drift requires investigation and scoped rollback; an allowed flow does not prove business action or exfil; **missing logs reduce conclusion confidence**.

## 16. Troubleshooting peering and expanded cloud connectivity

### 16.1. Layered diagnostic workflow

~~~mermaid
flowchart TD
    A["App fails to connect across expanded cloud network"] --> B{"Does DNS return expected service IP?"}
    B -- "No" --> BD["Private zones, resolver forwarding,\nrecords/TTL, and split horizon"]
    B -- "Yes" --> C{"Are CIDR overlap / effective routes right?"}
    C -- "No" --> CR["IPAM, longest-prefix match,\nattachments, route propagation"]
    C -- "Yes" --> D{"Is peering/hub/VPN gateway active\nwith a supported path?"}
    D -- "No" --> DR["Attachment status, non-transitivity,\nBGP/VPN tunnel"]
    D -- "Yes" --> E{"Are network policies/return paths right?"}
    E -- "No" --> ER["SG/NSG/ACL, firewall, NAT,\nasymmetry, IPv4/IPv6"]
    E -- "Yes" --> F{"Are TCP/UDP + TLS/mTLS valid?"}
    F -- "No" --> FR["Port/listener, MTU, CA/SAN,\nSNI, workload identity"]
    F -- "Yes" --> G{"Is the application authorized?"}
    G -- "No" --> GR["User/service role, API scopes,\ndatabase permissions"]
    G -- "Yes" --> H["Measure latency/SLO,\nlogs, and test failover"]
~~~

**Do not immediately run route-changing commands in production** upon seeing a timeout. Determine whether the fault lies in **DNS, routing, attachment, firewall, transport, TLS, or authorization** before changing the corresponding layer.

### 16.2. Symptom matrix

| Symptom | Common causes | High-value checks |
| --- | --- | --- |
| Peering shows connected but TCP times out | Missing effective route, return path, SG/NSG deny | Routes on both sides, firewall/flow logs |
| Cannot create peering | CIDR overlap, insufficient permissions/region/quota/request mismatch | CIDR/IPAM, control-plane error/audit |
| A↔B and B↔C work, A↔C times out | False transitivity assumption | Direct peering vs. transit architecture |
| Only one subnet cannot connect | Different subnet route table or NSG/ACL | Effective routes and policies on that subnet |
| Intermittent connectivity | Differing multi-AZ routes/policies, LB/backend health | Per-node/AZ flows, config diff |
| SSH/DB from peer is denied | May be working as designed | Confirm use case before opening ports |
| DNS returns public IP instead of private | Private zone unlinked or split DNS/fallback | Resolver query from specific source |
| DNS correct but TLS SAN mismatch | Wrong hostname/CA/SNI or different service identity | TLS handshake validation |
| IPv4 denied but IPv6 connects | Uncontrolled IPv6 routes/ACLs/AAAA records | IPv6 effective routes & policies |
| Large application responses hang | MTU/MSS, Path MTU Discovery across VPN | Packet sizes, ICMP/PTB, TCP/QUIC stats |
| VPN tunnel up but no access | BGP import/filter routes, SG, DNS, or NAT | Tunnel routes, flow logs, identity |
| Hybrid failover causes outage | Asymmetric return route, BGP convergence, different backup policy | Primary/secondary effective paths |
| Prod data bytes spike toward peer | Legitimate or illegitimate transfer, backup, batch | Application audit, flows, data owner, DLP |
| Hub firewall logs show no flows | Traffic bypasses hub, log coverage gap, capture error | Effective paths and collector health |
| Peer IP owner unidentified | NAT, ephemeral IP, shared service, dynamic workloads | NAT mappings, instance/ENI inventory, timestamps |
| SG rule references peer SG with no effect | Cross-account reference unsupported for topology | Product constraints, effective rules/tests |
| Gateway errors after peering | TLS/mTLS, Host/authority, API authorization | Per-hop proxy/gateway logs |
| Costs rise after new peering | Inter-region egress, transit/firewall data processing | Billing/flow by path, architecture review |
| Deleting one peering breaks services | Hidden dependencies, DR backup usage | Service inventory, logs, route dependency graph |

### 16.3. When the application returns 403/401

HTTP 401/403 may indicate **authorization is working properly**. If the service returned an HTTP response, network and TLS generally completed far enough for the application to respond. Never modify peering routes or widen SGs just to turn 403 into 200.

Analyze:

- Is the OAuth/IAM/mTLS principal correct?
- Are resource/tenant/API scopes granted?
- Is the token/certificate unexpired, with valid audience/issuer?
- Does the gateway/mesh propagate identity from a trusted source?
- Did backend policy change independently of network changes?

If the HTTP response came from a **proxy/gateway rather than the backend**, pinpoint the exact component issuing 403; a WAF rule may be blocking before the app.

### 16.4. When VPN/BGP has routes yet TCP still times out

A VPN tunnel can be up and BGP can exchange routes while a firewall blocks the destination. Conversely, a route may be learned while another next hop wins due to policies or priorities.

Order of checks:

1. Inspect advertised/imported prefixes and effective routes from the source workload.
2. Inspect return routes and NAT mappings on both on-prem and cloud sides.
3. Check firewalls/SGs/NSGs, considering both stateless and stateful semantics.
4. Check MTU/MSS if failures correlate with packet size.
5. Verify TLS server certificates/hostnames and workload identities.
6. Check application listener state and readiness.

Never treat an IPsec tunnel showing "UP" as proof that **all subnet selectors and services are reachable**.

### 16.5. When the same service works in one region but fails in another

Check:

- Differing CIDR/IPv6 route tables across AZs/regions.
- Differing transit attachment associations/propagations.
- Private DNS zone attached in region A but missing in region B.
- Firewall/SG/NSG or network policies not deployed consistently.
- Differing mTLS trust stores/CAs or certificate SANs on the DR service.
- Cloud egress/NAT source IP changing on failover and getting denied by the target app.
- Flow log exporter enabled in only one region, skewing visibility.

Compare **effective per-region configuration** rather than assuming two supposedly identical IaC files behave the same.

### 16.6. Suspected route leak or unauthorized peering

This affects both security and availability:

1. Confirm the **control-plane audit event**, actor, timestamp, and target attachment/route/SG.
2. Determine whether **effective reachability** actually changed or it was unapplied config drift.
3. Classify exposed assets: production DB/admin, identity, secrets, regulated data.
4. Correlate flow/firewall/DNS/app logs around the event window to look for actual access.
5. Select risk-appropriate containment: **revert routes, block SG/NSG, remove unexpected propagation**, or isolate the attachment with approval.
6. Check for **alternate paths** via private endpoints, VPNs, Internet egress, or direct peering.
7. Verify legitimate flows remain operational; preserve evidence and remediate IAM/IaC root causes.

**Do not treat deleting one route as proof the incident is over** if another peering link, NAT, private endpoint, or cached DNS still carries traffic along another path.

## 17. Real-world operational scenarios

### Scenario A — Dev peers with Prod to test an API and accidentally widens database exposure

A development team needs to call the Orders read-only API in production. For testing convenience, they request peering between VPC Dev and VPC Prod, then open the database security group on **TCP/5432 from `10.20.0.0/16`** because connections "timed out".

**Analysis:** the requirement is API access only; there is no reason to grant direct database access. The TCP timeout was likely the deny policy **working by design**, not a bug. Remediation:

1. Verify the exact target service URL/mTLS/API identity needed.
2. Allow **only the approved dev workload source → API TCP/443**, or use an appropriate private service endpoint.
3. Keep Dev→Prod DB/admin denied; run negative tests.
4. Audit SG changes and ownership; revoke the broad database rule immediately.
5. Once testing finishes, review and remove time-bound temporary permissions.

**Lesson:** a route to an entire VPC does not grant access to all subnets, and "private network" does not waive authorization.

### Scenario B — Peering A–B and B–C exists, yet Reporting cannot reach Shared Services

Orders VPC-A peers with Reporting VPC-B. Reporting VPC-B peers with Shared VPC-C. Team A assumes an app in A can reach C through B; connections time out.

**Analysis:** **non-transitive peering** is the likely cause. To enable A↔C, design direct peering A–C or route through a policy-supported transit gateway/hub with forwarding. Do not try to fix it with "allow all" rules in B if the platform forbids transit; firewall rules alone do not create valid forwarding routes.

### Scenario C — Acquired company shares CIDR `10.0.0.0/16`

Both networks use `10.0.0.0/16`, and multiple apps hardcode IP literals. Engineering wants direct peering to integrate HR and ERP.

**Analysis:** CIDR overlap makes destinations ambiguous within a single routing domain, and many peering products disallow it outright. Options:

- Planned **renumbering** under IPAM.
- Expose narrow APIs via **private service endpoints/gateways** instead of full-network peering.
- Use dedicated NAT/translation where use cases and products support it, with controlled DNS/flow mappings.
- Segment trust tiers and audit account ownership before merging networks.

**Do not add ambiguous routes assuming the routing engine will guess which company owns `10.0.0.10`.**

### Scenario D — Hub-and-spoke suffers a route propagation leak

A transit hub connects Prod, Dev, and a partner network. After a policy change, Dev's route table learns prefix **`10.10.30.0/24`**, belonging to the production database subnet.

**Analysis:** this expands reachability and requires review even if the database firewall still denies traffic. NOC/SOC must:

1. Identify which attachment advertised/imported the prefix.
2. Inspect route domain associations and policy changes.
3. Cross-check SGs/NSGs, database listeners, and flow logs.
4. Revoke mis-scoped propagation and test Dev→DB deny.
5. Audit the actor, pipeline, and policy-as-code regressions.

**Lesson:** look beyond attachment counts; the **effective route graph** shows which networks can actually reach which.

### Scenario E — Staging private DNS zone overrides production name

A private zone hosting **`orders.internal.example.test`** is attached to the Production VPC, causing resolvers to return staging IPs. Some clients report TLS certificate errors while others receive synthetic data.

**Analysis:** this is a **DNS namespace/control-plane incident**; involving peering does not mean peering broke. Check zone associations, forwarding rules, authoritative records, and TLS SAN/mTLS checks. **Never disable TLS hostname verification** so clients connect to staging. After fixing, test across subnets/regions accounting for TTL/caching.

### Scenario F — Primary private circuit fails; backup VPN routes traffic through a less-monitored path

Cloud–data center traffic normally traverses a private circuit + central firewall. When primary drops, BGP fails over to a backup VPN, but part of the traffic routes directly to production apps, bypassing inspection.

**Analysis:** the DR architecture lacks **policy parity**. Compare effective routes and firewall paths in both modes and verify stateful return paths rather than just testing "VPN tunnel up". Run authorized game days monitoring route changes, MTU, and session continuity. If the backup link cannot meet mandatory controls, record an explicit security/availability decision instead of opening traffic blindly.

### Scenario G — Flow logs show high byte volume Prod→Partner VPC

Security observes Prod VPC sending large byte volumes to Partner VPC at midnight. It could be an authorized backup/ETL job or data exfiltration.

**Analysis:** flow byte counts alone cannot prove what data left. You must:

- Cross-check batch schedules and business owners.
- Inspect source workload/process, target service identity, and TLS/API/database logs.
- Review data classification and available DLP/audit logs.
- Compare against baselines by site, time window, protocol, and port.
- Evaluate outbound network egress from Partner VPC to the Internet.

If out-of-policy flows are found, **narrow routes/SGs or service authorization** through process without breaking unrelated valid jobs.

### Scenario H — A peer source IP hits management ports, but owner is unknown

Prod flow logs show `10.20.40.55 → 10.10.50.10 TCP/22`. VPC-B runs autoscaling containers/VMs, and `10.20.40.55` was recently recycled.

**Analysis:** a standalone IP cannot always identify a human or workload across time. Check network interface/instance allocation logs, Kubernetes pod/IP lifecycle, NAT/ENI mappings, clock sync, and IAM/EDR records for that timestamp. Verify **allow/deny flow decision** before assuming an SSH session succeeded. **Restrict management access in policy upfront** rather than counting on always attributing IPs after the fact.

### Scenario I — VPC flow logs go silent post-migration while apps still work

A team migrates networking resources into a new VPC; dashboards show zero peer traffic, leading them to assume old links are unused and propose deleting the attachment.

**Analysis:** log collectors/exporters may not be enabled or lack permissions in the new network. Check collector health, effective routing, application requests, and owner dependencies. Never treat **absence of logs** as proof of zero traffic; deleting peering could sever a DR path or critical API.

### Scenario J — IPv6 creates a path outside IPv4 policy

A dual-stack app has an AAAA record pointing to an IPv6 endpoint. SG/NSG reviews covered only IPv4 CIDRs, allowing peer IPv6 traffic through unexpectedly.

**Analysis:** review IPv6 peering/routing, firewalls, DNS AAAA records, EDR/app logs, and exposure. Run negative tests with IPv6 from unauthorized sources; align **security intent** between IPv4 and IPv6 rather than copying rules blindly.

### Scenario K — Peering persists two years after contractor departure

A contractor received peering and DNS forwarding to an integration VPC. The project ended, yet attachments, SG allowlists, and API tokens remain active.

**Analysis:** this is an **offboarding/lifecycle failure**. Investigate owners, dependencies, logs, credential validity, and alternate paths; then:

1. Revoke contractor tokens, certificates, and service principals.
2. Remove/narrow routes, SGs/NSGs, and endpoint permissions under change control.
3. Decommission unneeded peering, DNS forwarding, and private zone associations.
4. Run regression/deny tests confirming no disruption to other services.
5. Add expiry/review dates and automated drift alerts.

### Scenario L — Peering is healthy, but HTTPS to backend returns 502

An API gateway in VPC-A calls a service in VPC-B across peering. L4 connectivity and routing work, yet the proxy returns HTTP 502 after the backend certificate switched CAs.

**Analysis:** the fault likely lies in **backend TLS verification**, not peering. Inspect CA/trust stores, SAN/SNI, and TLS on side B, updating certificates properly. **Never loosen peering/firewalls or disable TLS verification** to work around a PKI issue.

### Scenario M — A broad CIDR advertisement alters egress routing

A data center router injects BGP prefix `10.0.0.0/8` or `0.0.0.0/0` without adequate cloud transit filtering. Several services shift paths; IDS/IPS at the expected hub stops seeing logs, and SLA degrades.

**Analysis:** determine **effective longest-prefix/route priority**, BGP import/export rules, route-table associations, and actual next hops. Roll back the advertisement/import within approved scope and test requests/responses, IPv6, and inspection policies. Do not blame firewalls alone when route drift occurred.

### Scenario N — Private endpoint avoids broad peering but over-privileges service permissions

Analytics replaces full VPC peering with a private endpoint to object storage, yet the endpoint/resource policy grants the Analytics service account read access across all production buckets.

**Analysis:** the network surface narrowed, yet **resource permissions remain too broad**. Fix IAM/resource policies, scope buckets/objects/prefixes, and enforce data classification. This illustrates that **private networking does not replace authorization**.

## 18. Peering and network extension checklist

### 18.1. Governance and planning

- [ ] Every peering/transit/VPN/private endpoint has an **owner, purpose, peer identity, region, account/project/subscription, and ticket**.
- [ ] IPv4/IPv6 CIDRs are managed via **IPAM**, avoiding overlaps and ambiguous routes.
- [ ] Direct peering, hub/transit, VPN, private circuit, or private endpoint is chosen for the **right use case**.
- [ ] **Trust tiers** exist separating prod, dev, partner, on-prem, and management.
- [ ] Approvals, IaC, and policy-as-code govern create/accept peering, route, firewall, and DNS changes.
- [ ] App service accounts cannot modify routes/attachments/SGs/NSGs unnecessarily.
- [ ] Control-plane audit logs exist with alerts for out-of-ticket or out-of-window edits.
- [ ] Expiration/review cycles cover temporary, contractor/partner, and acquired-environment peerings.

### 18.2. Routes and connectivity

- [ ] **Non-transitivity** or transit forwarding behavior is confirmed per actual product/topology.
- [ ] Route tables on both sides, return paths, prefix specificity, and effective next hops are verified.
- [ ] Transit attachment associations/propagations isolate sensitive routing domains.
- [ ] No unintended **`0.0.0.0/0`, `::/0`, or broad prefixes** are accepted.
- [ ] Primary and secondary VPN/circuit paths maintain **routing and security policy parity**.
- [ ] IP overlap and NAT/translation mappings are verified where needed.
- [ ] Stateful firewall symmetry, NAT/conntrack, and tunnel MTU/MSS are tested.
- [ ] **IPv6 routes, SGs/NSGs, and DNS AAAA records** are included.
- [ ] Bypasses around central inspection via direct peering, Internet, or private endpoints are checked.

### 18.3. Security policy and identity

- [ ] Only **specific source workloads/subnets → destination services/ports** are permitted.
- [ ] Dev/partner/guest/IoT **cannot reach production DB/admin** outside controlled exceptions.
- [ ] Source egress and destination ingress policies align with intended access.
- [ ] SG/NSG/NACL/firewall rules are evaluated per **product-specific semantics**.
- [ ] APIs enforce TLS/mTLS peer validation and application authorization independent of IP routes.
- [ ] Database and management ports are never opened to an entire peer CIDR.
- [ ] Private endpoint/service policies constrain principals, actions, and resources.
- [ ] Origins/private services have no alternate public path causing bypass.
- [ ] Partner/dev IAM, secrets, and certificates are never trusted equivalently to prod by default.

### 18.4. DNS and hybrid connectivity

- [ ] Private DNS zones/resolver rules have accurate owners, TTLs/records, and associations.
- [ ] Split-horizon DNS is tested from every relevant source/VPC/on-prem/region.
- [ ] DNS forwarding cannot loop or leak private queries improperly.
- [ ] Private service hostnames resolve to intended private endpoints; TLS SAN/peer identities match.
- [ ] VPN peer identity/crypto policies and key rotations are managed.
- [ ] Dedicated circuits **are not assumed to encrypt application sessions by default**.
- [ ] BGP prefix import/export/route filters use allowlists and alerting.
- [ ] Hybrid failover paths are tested for DNS, routing, firewalls, MTU, mTLS, and logging.

### 18.5. Observability and response

- [ ] Flow logs in both involved VPCs/VNets/route domains are enabled per policy with active heartbeats.
- [ ] Cloud audit logs cover peering, route, SG/NSG, DNS, IAM, and endpoint policy changes.
- [ ] Firewall/IDS/IPS logs match **actual traffic paths**, without assuming all flows hit the hub.
- [ ] Application logs include identity/request IDs distinguishing network flow allow from API success.
- [ ] Alerts detect new prod↔dev/partner reachability or sensitive-port access.
- [ ] Alerts trigger on unexpected BGP prefix counts, route propagation, or default route shifts.
- [ ] **IPv6 flows and direct-path bypasses** are monitored.
- [ ] SIEM excludes passwords, raw tokens, secret keys, or unnecessary sensitive payloads.
- [ ] Runbooks exist for suspected data exfil, route leaks, unauthorized peering, DNS conflicts, and lost visibility.
- [ ] Containment rollback procedures verify dependencies/DR before detaching links.

### 18.6. Minimum acceptance table

| Item | Required evidence | Passes when |
| --- | --- | --- |
| Peering owner | Asset registry, peer IDs, ticket, approver | Both sides confirm target and scope |
| Routing | Effective routes on both ends, IPv4/IPv6 | No unwanted transit or default routes |
| Firewall | SG/NSG/ACL/NetworkPolicy + allow/deny tests | Sensitive ports and unauthorized sources denied |
| Identity | TLS/mTLS/API auth logs | Only authorized principals/scopes succeed |
| DNS | Query logs from each relevant source | Correct private names/IPs/CA, no leaks |
| Hybrid | BGP/tunnel sessions, import/export lists | Learned/propagated routes match policy |
| HA | Failover test, return path, MTU, app SLO | Backup does not bypass security; valid traffic recovers |
| Logging | Flow/audit/DNS/health timestamps | No undocumented coverage gaps |
| Lifecycle | Change record, review date, rollback | Clear owner and revocation conditions |

**Never accept a connection based solely on "Peering status = Active".** At minimum, prove one valid flow works, forbidden flows are denied, routes create no unintended transit, and logging captures changes.

## 19. Design exercise and review questions

### 19.1. Architecture exercise: expanding cloud connectivity while preserving Prod boundaries

A company operates:

~~~text
Production Cloud Account:
  VPC-P Orders: 10.10.0.0/16
  VPC-Q Payments: 10.11.0.0/16

Development Cloud Account:
  VPC-D Dev: 10.20.0.0/16

Analytics Account:
  VPC-A Analytics: 10.30.0.0/16

Shared Services:
  VPC-S: 10.40.0.0/16 (DNS, audit, artifact mirror)

Data Center:
  172.20.0.0/16 (legacy ERP via VPN/private circuit)

Partner:
  10.50.0.0/16 (may add new subnets)
~~~

Requirements:

- Analytics only needs the **Orders summary API** on TCP/443 via service identity.
- Dev needs the **artifact mirror** and synthetic test data, with zero access to production DBs.
- Orders API must call an on-prem ERP service.
- Payments API holds sensitive data and must not be exposed directly into Dev/Partner routes.
- Central Network Security wants centralized **egress/inspection**, without turning the hub into an all-to-all routing zone.
- A partner only needs access to an approved **Partner API**; the partner network follows different governance standards.
- Production and DR require multi-region failover and IPv6 controls.

**Deliverables:**

1. Draw the **network topology** labeling each peering, transit, VPN, and private endpoint along with owners.
2. Choose **direct peering vs. private service endpoint** for Analytics→Orders; explain blast radius impact.
3. Design **hub route domains** separating Production, Development, and Partner to prevent route leaks.
4. Create a **CIDR/IPAM and IPv6 review**, accounting for potential Partner subnet additions.
5. Build a matrix of **10 allow/deny flows** covering Orders→ERP, Analytics→Orders API, Dev→Artifact, Partner→API, and forbidden DB/admin paths.
6. Describe **BGP/VPN route advertisements** between on-prem and cloud with prefix filters and DR paths.
7. Design **DNS private zones/resolver forwarding**, proving names resolve to proper IPs during failover.
8. Attach **mTLS/service identity and API authorization** for Analytics/Partner without relying on CIDR as final authorization.
9. Identify **firewall/IDS/IPS placement** and any direct paths that could bypass the hub.
10. Design **SIEM alerts** when a route table adds `0.0.0.0/0` or Dev learns a Production database prefix.
11. Write a **rollout/canary/rollback** plan for onboarding the partner connection, including offboarding.
12. Prepare a **DR game day** proving backup routes grant no broader permissions than primary.

**Passing criteria:** no default "every VPC sees every VPC"; routes/SGs/NSGs and identities follow least privilege; DNS and IPv6 are addressed; hybrid route advertisements are constrained; logs suffice to prove allows/denies; rollback avoids unnecessary production outages.

### 19.2. Self-check questions

**Q1.** Does a peering link in Active status mean two applications can definitely communicate?

*Hint:* No. Effective routes, firewalls/SGs/NSGs, return paths, service listeners, DNS, and TLS/authorization are also required.

**Q2.** Why don't A peering B and B peering C automatically yield A→C?

*Hint:* Common direct peering is non-transitive; transit requires supported and authorized topology/gateways/forwarding.

**Q3.** How do peering and a private endpoint differ?

*Hint:* Peering establishes route relationships between networks; a private endpoint typically exposes a specific service/attachment with dedicated access scoping.

**Q4.** If two VPCs have overlapping CIDRs, should you add duplicate routes hoping the system picks the right one?

*Hint:* No. You need IPAM, renumbering, NAT/translation, or a designed service-level architecture.

**Q5.** Why can longest-prefix match cause traffic to bypass a firewall?

*Hint:* A more specific route prefix can beat a broader route pointing to the inspection hub; review effective routing and product priorities.

**Q6.** Is a route from VPC-A to VPC-B sufficient for a TCP connection to complete?

*Hint:* No. Return routes, firewalls/state, listeners, NAT/MTU, and authorization are still required.

**Q7.** How does a stateful security group differ from a stateless network ACL?

*Hint:* Stateful controls can permit return traffic via connection tracking; stateless ACLs require explicit rules for return traffic and ephemeral ports.

**Q8.** Does an IPv4 deny policy automatically block IPv6 connections?

*Hint:* No. Check IPv6 routes, AAAA DNS records, and IPv6 firewall/SG/NSG rules.

**Q9.** VPC-A has a private DNS record returning VPC-B IP `10.20.20.20`; is that proof peering permits access?

*Hint:* No. DNS name resolution and network reachability are separate layers.

**Q10.** How do you detect a private DNS zone mistakenly shared into production?

*Hint:* Review zone associations/forwarding rules, cloud audit logs, per-VPC queries, hostnames/TLS SANs, and test exact namespaces.

**Q11.** Does an active VPN tunnel prove every on-prem subnet is reachable?

*Hint:* No. Route selectors/BGP advertisements, firewalls/return paths, DNS, and service policies are still required.

**Q12.** Does a dedicated private circuit protect application data with TLS/mTLS by default?

*Hint:* No. It is a link type; application encryption/peer identity or IPsec must be designed explicitly where needed.

**Q13.** What problems can a `0.0.0.0/0` route leak from a data center cause?

*Hint:* Alters default next hop, bypasses egress inspection, or blackholes traffic; requires prefix filters and route policies.

**Q14.** If a central hub has a firewall, does all direct VPC peering traffic definitely pass through it?

*Hint:* No. Check effective routes, alternate paths, DNS/private endpoints, and log coverage.

**Q15.** Why is opening TCP/443 across peering insufficient to authorize Reporting to read Orders?

*Hint:* TLS peer identity, API authentication, and application scopes still require verification.

**Q16.** Flow logs show TCP/443 allowed with 2 MB transferred; can you state customer data was stolen?

*Hint:* Insufficient. Workload context, API/database access, data classification, session identity, and owner confirmation are needed.

**Q17.** Why shouldn't a private Dev VPC be trusted equally to Prod by default?

*Hint:* Owners, credentials, patching, workload trust, secrets, and policies differ; private addresses do not represent security level.

**Q18.** When can hub-and-spoke increase blast radius?

*Hint:* When all spokes learn each other's routes, firewall/route domain configs are overly broad, or the hub control plane is compromised.

**Q19.** Why does a route to the DB subnet not equate to DB read access?

*Hint:* Routing gives reachability, while firewalls, TLS, DB auth, RBAC, and app authorization still govern access. However, overly broad routes widen surface area.

**Q20.** An engineer adds `10.0.0.0/8` across partner peering to "make sure no subnet is missed." What must be evaluated?

*Hint:* Overly broad scope risking overlap, route hijacking, and wider blast radius; require explicit prefixes and change approval.

**Q21.** Why does security need separate testing when primary hybrid fails over to backup VPN?

*Hint:* Routes, firewalls, NAT, DNS, MTU, and VPN crypto policies may differ, creating bypasses or availability outages.

**Q22.** Why doesn't PrivateLink / a private service endpoint guarantee prevention of data exfiltration?

*Hint:* Endpoint/IAM/resource policies and egress/data permissions may still be overly permissive.

**Q23.** If flow logs drop due to a collector failure, can you assume zero connections occurred during that window?

*Hint:* No. Document the coverage gap, restore telemetry, and correlate other log sources.

**Q24.** Which control-plane actions require auditing when managing peering?

*Hint:* Create/Accept/Delete attachment, route table changes, SG/NSG/firewall updates, DNS associations, IAM permissions, and transit propagation.

**Q25.** When project peering ends, what besides the attachment must be revoked?

*Hint:* Routes, SGs/NSGs, DNS forwarding/zone associations, private endpoints, IAM, mTLS certs/tokens, and monitoring exceptions.

**Q26.** Why does sharing the same IP across two overlapping VPCs complicate source-identity investigation?

*Hint:* The IP may refer to two different assets; NAT mappings, owners, route domains, and timestamps must be verified.

**Q27.** If HTTP 403 appears after peering, should you widen the firewall?

*Hint:* Not hastily. Determine whether 403 stems from gateway/app principal/scope/authorization; network transport may already succeed.

**Q28.** How do you prove a Dev→Prod DB deny policy truly works?

*Hint:* Run negative connectivity tests from the real Dev workload over both IPv4/IPv6, checking firewall/flow logs rather than only reading IaC.

**Q29.** How should network exposure be controlled when opening a transit route domain for a partner?

*Hint:* Separate route tables and import/export policies, restrict prefixes/service endpoints, enforce firewall/identity and audits, and test from unapproved sources.

**Q30.** Why doesn't an increase in routes or peering attachments mean security improves or degrades in exact proportion?

*Hint:* Risk depends on assets, privileges, reachable paths, policies, ownership, monitoring, and resilience; attachment count is merely an inventory metric.

### 19.3. Post-change log analysis exercise

A simulated state table:

~~~text
Before change:
  Peering Prod–Reporting: active
  Allowed flow: Reporting→Orders API TCP/443
  Denied flows: Reporting→DB, Reporting→Management
  Flow logs healthy: both VPCs

After change:
  Event A: Dev subnet 10.20.40.0/24 is permitted to Orders DB TCP/5432.
  Event B: Transit route table receives 10.10.0.0/16 from an attachment with unknown owner.
  Event C: VPC flow exporter in Reporting reports missing heartbeat for 15 minutes.
  Event D: Orders API succeeds HTTP 200 for Reporting service identity.
  Event E: DNS resolver in Dev returns private endpoint IP of prod-admin.
~~~

**Questions:**

1. Which events represent **control-plane changes**, which represents **loss of visibility**, and which proves application success?
2. Is there sufficient evidence to conclude Dev accessed the DB or `prod-admin`?
3. Rank **A–E** by investigation priority based on impact and evidence confidence, with justification.
4. Propose **low-disruption containment** if A was unauthorized while D is a critical production flow.
5. Which additional logs are needed to determine whether data exfiltration occurred?
6. Propose a policy-as-code rule preventing A/B from recurring, plus DNS/IPv6 checks for E.

**Guidance answer:**

- **A/B/E** indicate policy, route, or DNS changes that may expand exposure; verify effective configs and permissions. **C** is a telemetry health issue; **D** confirms application success for a valid workload.
- You cannot conclude Dev read the DB solely from a new allow rule; you need **TCP/5432 flows, DB audits, principals/queries/data access**. A DNS answer for `prod-admin` likewise does not prove successful network access.
- Prioritize **tightening rule A, route policy B, and inspecting DNS E**, while restoring C so evidence isn't missed; keep Reporting→Orders API allowed per policy to avoid breaking D.
- Additional evidence includes **cloud audit actor/change tickets, effective routes, firewall/flow logs, DB/API logs, NAT/session mappings, data owners, DLP, and outbound network flows** aligned by event time.

## 20. Summary

- **VPC/VNet peering** gives two cloud networks a logical connectivity relationship without **granting application, database, or management access**. Private addresses do not replace identity and authorization.
- **Common direct peering is non-transitive**: A↔B and B↔C **do not automatically yield A↔C**. Transit must be explicitly designed using product-supported and controlled topologies/gateways/forwarding.
- **CIDR overlap, longest-prefix routes, route propagation, default routes, NAT, asymmetric routing, and IPv6** are frequent sources of connectivity failures and unintended reachability expansion.
- **SGs/NSGs/firewalls, egress controls, segmentation, and workload/API identities** must constrain exact **source–destination–port–action**, rather than opening entire peer CIDRs just because two networks belong to the same enterprise.
- **DNS/private zones and private endpoints** have distinct boundaries: resolving a hostname does not prove valid connectivity or service identity, and private service access is not full network peering.
- **Hub-and-spoke, transit gateways/cloud WANs, VPNs, and dedicated private links** scale connectivity across networks and hybrid environments, yet require limiting routing domains, BGP prefixes, inspection paths, and failover policies. Private links do not encrypt application payloads by default.
- **Primary risks** include lateral movement, data exfiltration over peers, control-plane/IAM misuse, route leaks, shadow peering, trust expansion via partner/acquired networks, and loss of monitoring visibility.
- **Flow logs, cloud audits, DNS, firewalls/IDS/IPS, TLS/mTLS, and application logs** complement one another; an allowed flow does not prove API authorization, and silent logs do not prove zero traffic.
- **Zero Trust design** enforces API/mTLS authorization at the service boundary, isolates trust tiers, and never treats a CIDR or VPN gateway as user identity.
- **Safe rollout** begins with the use case, IPAM, route/SG/NSG/DNS/identity policies, IaC approvals, and negative tests. Every peering link requires an owner, expiry/review date, telemetry, rollback plan, and offboarding process.
- **The ultimate goal is not maximizing the number of connected VPCs**, but opening only necessary paths, blocking unauthorized ones, and minimizing **blast radius** during incidents in an expanded cloud network.
