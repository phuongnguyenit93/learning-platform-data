# VPC or VNet and Cloud Network Boundaries: Designing Segmentation, Connectivity, and Access Control

An enterprise moves a three-tier application to the cloud. They place the application server in a subnet named `private-app` and the database in `private-db`, and then conclude that the entire backend is isolated from the Internet. Later, an engineer opens a peering link to another network, adds a `0.0.0.0/0` route through a NAT device, or assigns a public endpoint to a managed database service. The subnet name is still `private`, yet **the actual path and attack surface have changed**.

**VPC (Virtual Private Cloud)** and **VNet (Virtual Network)** provide a logical network space for deploying cloud resources, partitioning addresses, controlling routes, and enforcing network flow policies. They are **critical configuration boundaries**, not proof that every resource inside is automatically secure, fully isolated, or allowed to trust one another.

In the **Cloud Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson connects segmentation, firewalls, VPNs, IDS/IPS, DNS, connection authentication, monitoring, and threat modeling with cloud-specific characteristics: network infrastructure is programmed via APIs, resources change rapidly, managed services have distinct connectivity paths, and the **control plane** can alter topology within seconds.

After completing this lesson, you will be able to:

1. Describe VPC/VNet, subnets, route tables, Internet egress, firewall rules, and trust boundaries in the cloud.
2. Distinguish key differences among **AWS VPC**, **Azure VNet**, and **Google Cloud VPC** without assuming services are completely equivalent.
3. Design least-privilege segmentation across ingress, application, data, management, and egress tiers.
4. Analyze public/private paths through Internet gateways, NAT, private endpoints, peering, transit/hub-and-spoke, and hybrid networking.
5. Explain why **IAM/control plane**, DNS, IPv6, managed PaaS, and service identity can alter or bypass subnet-based security assumptions.
6. Build network policy using infrastructure as code (IaC), guardrails, flow logging, and evidence-backed reachability testing.
7. Diagnose scenarios such as "resource in a private subnet is still exposed," "cannot connect even though the security group allows it," route asymmetry, or misconfigured private endpoint DNS.
8. Combine network boundaries with Zero Trust, application self-authentication/authorization, and incident response plans.

> **Example convention:** Ranges `10.20.0.0/16` and `10.30.0.0/16` are simulated internal addresses. Ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are reserved for documentation; hostnames `.example.test` or `.test` are not public Internet services. Cloud feature names and capabilities vary by provider, resource type, region, and version. Verify actual product behavior before deployment.

## 1. Mental model: a cloud network is a policy-driven virtual network, not a "trusted LAN"

In physical infrastructure, enterprises typically use switches, routers, VLANs, VRFs, firewalls, and WANs to partition networks. The cloud provides components serving similar purposes, but most are defined and enforced through **software-defined networking** and cloud APIs.

```mermaid
flowchart LR
    U["Users / Internet"] --> E["Public entry<br/>CDN, WAF, L7/L4 LB"]
    E --> W["Web / ingress tier"]
    W --> A["Application tier"]
    A --> D["Data tier"]
    A --> P["Private service endpoints"]
    M["Admin / VPN / ZTNA"] --> A
    M --> W
    G["Cloud control plane<br/>IAM + APIs + IaC"] -.-> E
    G -.-> W
    G -.-> A
    G -.-> D
```

The path above is purely logical: a CDN may not reside inside the VPC/VNet; a load balancer may be a managed service; a PaaS database may not be a VM residing in a customer subnet. You must determine **which resources belong to your network, which services reside in the provider's network, and which policies are enforced at each hop**.

### 1.1. Four common boundary layers

| Layer | Examples | Security question |
|---|---|---|
| **Administrative boundary** | AWS account, Azure subscription, Google Cloud project, organization/folder | Who has permission to create public IPs, routes, peering, firewall rules, or delete logs? |
| **Logical network boundary** | VPC/VNet, subnet, routing domain, VRF equivalent | Which networks can packets reach and through which next hops? |
| **Traffic policy boundary** | Security group, NSG, VPC firewall, cloud firewall, network policy | Which sources, destinations, protocols, ports, and directions are allowed? |
| **Service/identity boundary** | IAM, mTLS, OAuth/OIDC, workload identity, application authorization | Who or which workload is authorized to perform actions on resources/data? |

**One layer does not replace another.** For instance, a Security Group allowing only TCP/5432 from the application tier does not prove the application authenticates to the database with proper credentials; IAM might allow a principal to enable a public endpoint even without network connectivity to the database at that moment.

### 1.2. Control plane and data plane

- **Control plane:** the APIs/resources that configure VPCs, subnets, routes, firewalls, IP assignments, VPNs, DNS, load balancers, and private endpoints. Permissions here are typically enforced by cloud IAM/RBAC and organizational policies.
- **Data plane:** the actual packet/request flows between workloads and services, governed by routes, firewalls, tunnels, proxies, TLS, DNS, and application policies.

An attacker with permission to **modify the control plane** can create new network paths, alter firewalls, or attach public IPs. Therefore, "the data plane is currently blocked" is insufficient if configuration modification permissions are overly broad.

### 1.3. Shared responsibility in the cloud

Cloud providers typically bear responsibility for the physical infrastructure layers and underlying platform of the services they operate; customers must still control the configurable elements such as **VPC/VNet CIDRs, routes, security groups/NSGs, IAM, DNS, TLS, and data**. The scope of responsibility differs across IaaS, PaaS, and SaaS.

For managed databases or managed Kubernetes, not every NIC, route, or agent falls under the customer's direct administrative control. You must read the specific service model to know **where private connectivity is needed, where service firewalls are needed, and where IAM/database authentication is required**.

## 2. AWS VPC, Azure VNet, and Google Cloud VPC: similar in goal, different in scope

### 2.1. Concept mapping table

| Need | AWS | Microsoft Azure | Google Cloud |
|---|---|---|---|
| Logical network | **VPC** | **VNet** | **VPC network** |
| Network scope | VPC is a **regional** resource; a subnet belongs to one Availability Zone | VNet belongs to a **region**; subnets within a VNet are not uniquely bound to a single AZ under the same AWS model | VPC is **global** within a project/Shared VPC; subnets are **regional** |
| Address partitioning | VPC/subnet CIDRs, IPv4/IPv6 as supported | Address spaces and subnet prefixes | Subnet IP ranges, primary/secondary ranges |
| Routing | VPC route tables, route targets (IGW, NAT gateway, TGW, endpoint...) | System routes and user-defined routes (UDRs) with corresponding next hops | VPC routes, dynamic routes/Cloud Router, and related policies |
| Primary traffic filtering | Security Groups; subnet Network ACLs as supported | NSG, Azure Firewall, and related services | VPC firewall rules/hierarchical policies, network firewall policies |
| Public ingress | Internet Gateway and public addresses, load balancer/CDN | Public IP, LB/Application Gateway/Front Door, and corresponding policies | External IP, Cloud Load Balancing/Cloud Armor, and ingress mechanisms |
| Egress/NAT | NAT Gateway/instance and appropriate routes | NAT Gateway/Azure Firewall/other outbound designs | Cloud NAT, firewall/route policies |
| Private access to services | VPC endpoints: interface/gateway, PrivateLink | Private Endpoint/Private Link, Service Endpoints (distinct) | Private Service Connect; Private Google Access for certain cases |
| Inter-network connectivity | VPC peering, Transit Gateway, Cloud WAN per design | VNet peering, Virtual WAN, hub/spoke, Route Server per scenario | VPC Network Peering, Network Connectivity Center, and suitable services |
| Hybrid | Site-to-Site VPN, Direct Connect, BGP | VPN Gateway, ExpressRoute, BGP | Cloud VPN, Cloud Interconnect, Cloud Router/BGP |

**Do not equate rows solely by name.** For example, an AWS Security Group uses a stateful model at the ENI level, whereas an AWS-style Network ACL is stateless; an Azure NSG has stateful semantics, yet its scope and attachment rules differ. A GCP VPC is global while subnets are regional; the term "global VPC" does not mean a single subnet spans all regions.

### 2.2. Region, zone, and failure domain scope

```text
AWS VPC (region R)
  ├─ Subnet A (AZ-a)
  ├─ Subnet B (AZ-b)
  └─ Subnet C (AZ-c)

Azure VNet (region R)
  ├─ Subnet Web
  ├─ Subnet App
  └─ Subnet Data
     Resources can be deployed across AZs if the service supports it.

Google Cloud VPC (global logical network)
  ├─ Subnet R1 (regional)
  └─ Subnet R2 (regional)
```

Availability zones and subnets **are not synonymous**. To achieve HA across AZs/regions, you must place replicas, load balancers, database replicas, routing, and dependencies appropriately. Merely creating multiple subnets does not make an application resilient to a zone outage.

### 2.3. Shared VPC, shared networks, and multi-account models

Organizations often separate **production, staging, development, security, and shared services** environments using accounts/subscriptions/projects. Controlled network resource sharing models exist, such as AWS VPC sharing or GCP Shared VPC. Azure can also connect/spoke multiple subscriptions through corresponding networking and permission mechanisms.

Key points to note:

- **Network ownership** and **workload ownership** may belong to two different teams.
- A team authorized to deploy VMs/containers does not automatically hold permission to modify all routes/central firewalls.
- Adding an account/project to a shared network model can expand the **blast radius** if network policies use overly broad allowlists.
- Sharing a subnet does not automatically give workloads from different teams the **same trust level**.

## 3. What does a VPC/VNet boundary protect — and what does it not?

### 3.1. What a logical network boundary supports

1. **Address and route organization:** defines which subnets can communicate and the paths to the Internet/on-prem.
2. **Placement of traffic policy enforcement points:** attaches SGs/NSGs/firewalls or service policies for permitted flows.
3. **Public exposure control:** determines which resources have public IPs/public endpoints, load balancers, and inbound paths.
4. **Administrative segmentation:** separates SSH/RDP/admin paths from regular workloads and permits them only via VPN/ZTNA/bastion by role.
5. **Observability and traceability:** enables flow logs, route/firewall change logs, DNS/proxy logs, and alerts.
6. **Incident isolation:** allows blocking traffic or changing routing/policies for a workload/zone without cutting off the entire organization when properly designed.

### 3.2. Misconceptions to avoid

| Claim | Accurate understanding |
|---|---|
| "Inside the same VPC means trusted." | A VPC is a logical network boundary, not a user/service identity; least privilege between workloads is still required. |
| "A private subnet cannot access the Internet." | A private subnet can egress via NAT, firewall, proxy, or VPN and may reach other private networks. |
| "No public IP means no unauthorized access." | It can still be reached via peering, VPN, a compromised workload, SSRF, or an overly broad private endpoint. |
| "Security Group allow means connectivity works." | Routes, NACLs, host firewalls, DNS, listeners, policies, and service authorization can still block it. |
| "The cloud provider encrypts every internal packet the way I expect." | Platform protections vary in scope; when end-to-end or hop-specific authentication is required, use TLS/mTLS or encrypted channels per design. |
| "A NAT Gateway is an inbound firewall." | NAT primarily translates addresses and serves egress/flow state per service; it does not replace network policy or application controls. |
| "A Private Endpoint proves anyone can access the data." | Private transport does not automatically replace IAM, database credentials, OAuth/mTLS, or service authorization. |
| "Two peered VPCs always route transitively through a third network." | Traditional peering typically does not provide automatic transit routing; hub/transit requires explicit design. |

### 3.3. A single request must cross multiple boundaries

For example, an Internet client calling `https://api.example.test/orders`:

```text
Internet client
   |
   v
DNS → Public HTTPS LB + WAF
   |
   v
LB listener/TLS/routing policy
   |
   v
Application subnet + security group/NSG
   |
   v
App service authorization
   |
   v
Private DB endpoint + network policy + DB authentication
```

**Network boundaries** determine where packets can travel; **identity and application boundaries** decide whether a request is valid and which data may be accessed. If checks stop at the network layer, an overly privileged application account can still cause data exposure.

## 4. Designing IP addressing, CIDRs, and subnets to avoid unintended paths

### 4.1. Choosing scalable CIDRs

Suppose an organization designs:

```text
Production VPC/VNet: 10.20.0.0/16
  Web/ingress:          10.20.10.0/24
  App:                  10.20.20.0/24
  Data:                 10.20.30.0/24
  Management:           10.20.40.0/24
  Private endpoints:    10.20.50.0/24

Staging VPC/VNet:    10.30.0.0/16
On-prem example:     10.100.0.0/16
```

These prefixes are illustrative; each cloud has different limits and reserved address counts per subnet. Do not treat `/24` as mandatory for every subnet, pod IP range, Azure delegated subnet, or specialized service.

When planning peering, VPN, or transit:

- **Avoid CIDR overlaps** between networks that need to communicate, unless a specific NAT/translation/routing design exists.
- Reserve space for cluster pods, container networks, managed databases, endpoints, and autoscaling.
- Distinguish **primary and secondary IP ranges** if the platform/service uses multiple address ranges.
- Maintain an inventory of prefixes, owners, regions, environments, route domains, and change history.
- Do not assign overly broad networks "just in case" if doing so causes source/destination policies to cover undeployed subnets.

### 4.2. Subnets do not automatically provide microsegmentation

Creating three subnets `web`, `app`, and `data` organizes resources, but does not automatically place a deny on all flows between them. Some clouds have default routes for internal traffic and different default allow rules depending on the network or security model. You must **inspect the effective policy**.

Example requirements:

| Flow | Expected policy |
|---|---|
| Internet → LB TCP/443 | Allow via public edge, applying WAF/rate limits per design |
| LB → App TCP/8443 | Allow only the LB's identity/subnet/SG |
| App → DB TCP/5432 | Allow only the required applications |
| Web → DB TCP/5432 | Deny |
| User VPN → bastion/management | Allow by role and ticket/conditions |
| Internet → DB or SSH/RDP | Deny |
| App → Internet | Only required destinations/protocols, via egress policy |

A design requires at least two layers: **route reachability** and **filtering at the right enforcement points**. An existing route does not mean packets are allowed, and an `allow` rule does not automatically create a route.

### 4.3. Private IPv4 does not mean no public reachability

Ranges `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16` are private IPv4 under RFC1918. A workload using private IPv4 can still act as a backend for a **public load balancer** or be reached via **NAT/port forwarding, proxies, VPN, or peering**. Assessing exposure requires inspecting the **data path to the service**, not merely the NIC address.

### 4.4. IPv6 changes NAT assumptions

Many IPv6 models assign workloads global unicast addresses while still restricting connectivity via routes/firewalls. Do not assume that "having global IPv6 means inbound is open" or that "no public IPv4 means no Internet path."

You must inspect:

- IPv6 CIDRs and subnet assignments.
- The `::/0` route, IPv6 Internet egress, or egress-only gateway depending on the service.
- IPv6 firewall/NSG/SG rules independent of IPv4.
- DNS `AAAA` records, dual-stack load balancers, and whether the application listens on IPv6.
- ICMPv6 required for Neighbor Discovery/Path MTU Discovery; do not blanket-block all ICMPv6.

**An IPv4 allowlist does not automatically protect IPv6.**

## 5. Route tables, next hops, and actual paths

Routing determines where packets can be forwarded; **routing does not determine application access permissions**. A security rule allowing TCP/443 cannot establish a connection if the source has no path to the destination.

### 5.1. Local routes, default routes, and specific routes

Example route options in a simulated AWS environment:

```text
Destination        Target                       Purpose
10.20.0.0/16       local                        Subnets within the VPC
0.0.0.0/0          IGW                          Public subnet
0.0.0.0/0          NAT gateway                  Private subnet outbound
10.30.0.0/16       Peering / Transit gateway    Connected network
10.100.0.0/16      VPN / Transit gateway        On-premises
```

These represent **multiple routing options across different tables**, not a single table that should contain both default routes via IGW and NAT in the same context. You must inspect the **route table associated with each subnet** and the path toward the actual destination address.

### 5.2. Public/private subnets differ by cloud

**AWS:** In the standard IPv4 model, a public subnet has an appropriate route to an Internet Gateway (IGW). A workload needing direct Internet communication also requires a public IPv4/EIP and matching SG/NACL rules. A private subnet typically lacks a direct default route to an IGW, yet can **initiate outbound connections** through a NAT Gateway. An isolated subnet has no Internet default route by design.

**Azure:** A VNet has system routes, user-defined routes (UDRs), and BGP-learned routes where applicable. Public exposure is typically determined by Public IPs, load balancers, Application Gateways, or managed service public endpoints; there is no IGW attachment concept identical to AWS. NAT Gateway can be configured for subnet outbound traffic.

**Google Cloud:** A VPC network has routes and firewall policies; VMs with external IPs and appropriate routes/firewalls can communicate with the Internet. Workloads without external IPs can use Cloud NAT for outbound connections as supported. Cloud NAT is not a public inbound listener for arbitrary traffic.

**A subnet named `private` carries no enforcement value.** Inspect actual route associations, external addresses, load balancers, proxies, service endpoints, and firewalls.

### 5.3. Longest prefix match, route precedence, and bypass

```text
0.0.0.0/0       → egress firewall
10.30.20.0/24  → network peering
```

Traffic destined for `10.30.20.10` may follow the more specific route instead of the default egress firewall, if accepted by the platform. A design that forces only default traffic through an inspection appliance may **fail to inspect traffic matching more specific routes**.

Do not apply a mechanical route-precedence formula across all clouds: system routes, UDRs, dynamic/BGP routes, service routes, and policies have provider-specific ordering. You must inspect the **effective route** from the source workload/NIC.

### 5.4. Asymmetric routing through a firewall/NVA

```text
Request:  App A → NVA firewall → App B
Response: App B ─────────────────→ App A
```

For stateful appliances, a response taking a different path may miss the same state table and get dropped. In hub-and-spoke/multi-zone designs, you must engineer return paths and connection state synchronization if required by the product. Do not blame every timeout on a missing allow rule when the route itself is asymmetric.

## 6. Security Groups, NSGs, NACLs, and cloud firewalls

### 6.1. AWS Security Group (SG)

An **AWS Security Group** attaches to an ENI/eligible resource, contains inbound/outbound allow rules, and tracks **connection state**. Return traffic for an allowed connection generally does not require a manual symmetric allow rule.

```text
SG-LB:
    ingress TCP/443 from permitted client sources
SG-APP:
    ingress TCP/8443 from SG-LB
    egress TCP/5432 to SG-DB when the app requires DB
SG-DB:
    ingress TCP/5432 from SG-APP
```

This illustrative policy must be deployed accurately **on the corresponding ENIs**. SG referencing across VPCs/peering/transit depends on feature support and limits and does not apply by default in every scenario. An **allow-all default egress SG** may exist on new configurations; you must verify effective egress policies and restrict permissions as needed.

### 6.2. AWS Network ACL (NACL)

A NACL attaches to a subnet, uses a **stateless** model, and has rule numbers with permit/deny actions. Because it does not maintain connection state like an SG, **both request and response paths** must be accounted for, including TCP ephemeral ports.

```text
Client TCP/55000 → Server TCP/443
Server TCP/443   → Client TCP/55000
```

If inbound TCP/443 is allowed but outbound return traffic to the client's ephemeral port is denied, the connection can fail. Ephemeral port ranges vary by OS and workload; do not assume a single range for the entire system.

### 6.3. Azure NSG

An **Azure Network Security Group** is a stateful mechanism with prioritized inbound/outbound rules that can be applied at the subnet and/or NIC level as supported. A packet can be evaluated by **both a subnet NSG and a NIC NSG**.

- NSGs have **default rules**, including directional rules involving `VirtualNetwork`, Internet, and AzureLoadBalancer.
- The `VirtualNetwork` service tag **does not necessarily cover only the current subnet**; its scope can be affected by connected networks/routing.
- Priority, source/destination/port, and effective security rules determine the outcome.
- Azure Firewall, private endpoints, managed service firewalls, and IAM remain independent layers.

Do not treat the default `DenyAllInbound` as proof that traffic between all VNet resources is blocked: a higher-priority default allow rule may already apply.

### 6.4. Google Cloud VPC firewall

Google Cloud provides VPC firewall rules, hierarchical firewall policies, and network firewall policies as supported. Rules include direction, priority, targets, and source/destination constraints.

- **Implied rules** typically include deny ingress and allow egress unless overridden by higher-priority rules/policies; however, the default VPC network and organization policies may contain their own allow rules.
- VPC firewalls track connection state for applicable flows.
- Priority and higher-level policies can affect how project-level rules apply.
- Shared VPC/network tags/service-account targets must be understood in terms of ownership permissions.

### 6.5. Quick comparison

| Criterion | AWS SG | AWS NACL | Azure NSG | GCP VPC firewall |
|---|---|---|---|---|
| Stateful | Yes | **No** | Yes | Yes |
| Scope | ENI/supported resources | Subnet | NIC/subnet | VPC and targets per policy |
| Inbound + outbound | Yes | Yes | Yes | Yes |
| Explicit deny | Traditional SGs are primarily allow-only | Yes | Yes | Yes |
| Rule priority/order | Not like numbered ACLs | Rule number | Priority | Priority/hierarchy |
| Return ephemeral ports | State handles it | Must evaluate both directions | State handles it | State handles it |
| Common pitfalls | Allow-all egress or wrong attachment | Return path/port blocked | Internal default allow, priority | Implied egress allow, org-level rules |

**Stateful filtering does not encrypt traffic or authenticate users.** TLS/mTLS, IAM, and the application must still enforce authentication/authorization as required.

## 7. Public ingress: from the Internet to a private backend

A workload does not need a public IP to serve Internet users; a public HTTPS load balancer can terminate TLS and forward requests to an application holding a private IP.

```mermaid
flowchart LR
    U["Internet clients"] --> W["Public HTTPS LB / WAF"]
    W -->|"TCP/8443 per policy"| A["App private subnet"]
    A -->|"TCP/5432 per policy"| D["DB private network"]
    X["Untrusted Internet host"] -. "Deny direct" .-> A
    X -. "Deny direct" .-> D
```

### 7.1. Inspecting the entire ingress path

1. Public DNS points to the correct CDN/LB/gateway; no DNS aliases/legacy origins bypass the WAF.
2. Public listeners open only necessary protocols/ports, with proper TLS hostname verification and cipher policies.
3. WAF, DDoS protection, and rate limiting are placed at the right points, yet **do not replace app authentication**.
4. Backend security groups/NSGs/firewalls permit only the exact LB/proxy source identity or appropriate subnet.
5. Backends have no unintended public IPs, admin/debug ports, or alternate listeners.
6. The app continues to authenticate users/workloads and enforce resource authorization.
7. Check IPv6, alternate hostnames, DNS zones, service endpoints, and cloud-managed API gateways.

### 7.2. Frequently overlooked public exposure paths

| Access path | Why it is easily forgotten |
|---|---|
| VM with public IPv4 or global IPv6 | Inventory filters only one address family |
| Managed database public endpoint | Not a public IP directly attached to an app VM |
| API Gateway/Function public URL | Runs serverless yet can serve public traffic |
| Public LB in front of a private backend | A private backend does not mean a private **service** |
| Object storage public policy/website endpoint | Data can be public even with tight VPC SGs |
| Stale DNS alias or debug port | Bypasses the main WAF/rate limit/SSO gateway |
| Cross-account private peering | Not public Internet, yet opens an additional trust path |

**Public exposure is a property of the endpoint and the entire traffic path**, not just a property of the subnet or VM network interface.

### 7.3. Origin bypass and forwarded identity

If customers reach `api.example.test` through a CDN/WAF, yet another public IP reaches the backend directly, callers can evade edge policies if the backend fails to enforce controls itself.

Risk mitigation:

- Allow only trusted proxies/LBs to reach the backend; restrict public addresses.
- Protect proxy → app traffic with TLS/mTLS where appropriate.
- Normalize `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, and identity headers; the app **must not trust client-asserted values**.
- Maintain app authorization, IAM/database credentials, and session validation.
- Test **negative paths** directly toward the backend in staging or an authorized test environment.

## 8. Egress, NAT, and data exfiltration paths

An attacker may not need an inbound Internet connection if they have already compromised a workload or exploited SSRF. A workload can **actively** call outbound and exfiltrate data if egress routes/policies allow it.

### 8.1. NAT is not an application egress firewall

```text
Private app (10.20.20.10)
     |
     v
Route 0.0.0.0/0 → NAT / central egress
     |
     v
External API / Internet
```

Standard managed NAT supports address translation for outbound flows within service limits; **it does not decide** which hostnames are permitted, user identity, payload types, or SaaS access permissions. Lacking a public IPv4 on a VM does not guarantee the VM cannot send data to the Internet.

### 8.2. Designing egress by need

| Source | Flows to consider | Measures |
|---|---|---|
| App workloads | DNS, time sync, approved partner APIs, artifact retrieval | Egress proxy/firewall, only required ports/destinations |
| Database | Backup, monitoring, service dependencies | Private endpoints and restricted egress |
| CI/CD | Registry, source control, package mirror | Separate runner boundary, short-lived IAM, audited egress |
| Kubernetes Pods | DNS, registry, cloud APIs | VPC firewall/NetworkPolicy, workload identity, egress controls |
| Admin access | Bastion, management APIs | VPN/ZTNA, PAM/JIT, and audit |

A **DNS name allowlist** is only effective if resolver/proxy enforcement is sound. If a workload can call IPs directly, use a separate DoH resolver, or route IPv6 outside policy, a domain list on a single proxy will not cover all traffic.

### 8.3. IPv6 does not require IPv4-style NAT

A workload with global IPv6 can egress through IPv6 routes/policies. Some platforms offer an egress-only gateway or equivalent outbound capability, which must be verified against actual provider/feature behavior.

Inspect `::/0`, IPv6 SG/NSG/firewall rules, DNS `AAAA` records, ICMPv6, and different interfaces. An IPv4 egress rule evaluating only `0.0.0.0/0` does not automatically apply to IPv6.

### 8.4. Centralized inspection can be bypassed by more specific routes

A hub NVA/Azure Firewall/cloud firewall can inspect traffic traversing it. However:

- More specific peering routes may bypass a default-route firewall.
- Private service endpoints can establish service-specific reachability.
- Managed PaaS has a different data plane than VM routes.
- Multi-zone NVAs require return paths, HA, and connection-state handling.
- If the inspection appliance fails, an intentional fail-open/fail-closed policy is required.

Therefore, **verify effective routes and traffic flows** rather than inferring security from a diagram featuring a firewall icon.

## 9. DNS is part of the cloud network boundary

DNS translates service names into destination IPs. A VPC/VNet may have **private DNS zones**, conditional forwarding, managed resolvers, or service discovery. Misconfigured DNS can cause an application to exit via a public endpoint even when private connectivity was intended.

### 9.1. Public DNS and private DNS

```text
Public DNS:
  api.example.test          → public LB

Private DNS inside workload network:
  db.internal.example.test  → private DB IP
  storage.example.test      → private endpoint mapping, if configured
```

Two clients in different networks may receive different DNS answers via **split-horizon DNS**. This can be intentional by design; you must govern zone linkage, forwarding rules, resolver routes, and DNS modification permissions.

### 9.2. DNS creates neither routes nor authorization

`db.internal.example.test` resolving to `10.20.30.5` **does not guarantee** the source has a route to that IP; a valid route **does not guarantee** the firewall allows it; and a firewall allow does not prove the app holds valid DB credentials.

Verification chain:

```text
DNS resolution
   → effective route
   → network policy
   → service listener / TLS identity
   → IAM / database credentials / authorization
```

### 9.3. DNS in hybrid and private endpoint environments

When on-prem clients use private endpoints in the cloud, conditional DNS forwarding or a private resolver is typically needed to resolve the right address. If the on-prem resolver queries only public DNS, it may return a **public service address** or fail to find the private hostname.

Common issues:

- The private DNS zone is not linked to the workload's VPC/VNet.
- The DNS forwarder lacks a route to the cloud-side resolver.
- Peered VPCs/VNets are not configured to share DNS resolution per provider rules.
- Public service CNAMEs do not map to the private endpoint as expected.
- DNS caches retain stale IPs after service migration.
- An application uses DoH or a custom resolver bypassing the corporate DNS path.

**Do not fix every private endpoint error by enabling public access on the service.** Check DNS and effective routes first.

### 9.4. DNS and security

DNS logs can help detect unfamiliar domains, beaconing, or domain generation behavior, yet they contain sensitive information about workloads. Private DNS zones, resolver policies, and DNS firewalls/filtering help protect certain resolution paths.

**DNS filtering does not replace a network egress firewall** or TLS certificate validation. A workload that already knows a destination IP can connect without querying DNS if network policy allows it.

## 10. Private connectivity to PaaS and cloud services

A managed database or storage service may sit outside the customer's direct address space/VM network, yet clouds provide ways to access them **without traversing a standard public Internet endpoint**.

### 10.1. Solution families to distinguish

| Platform | Concept | Key points to understand |
|---|---|---|
| AWS | **Interface VPC Endpoint / PrivateLink** | Establishes private connectivity to supported services via endpoint network interfaces/private platform paths |
| AWS | **Gateway endpoint** | Used for supported services such as S3/DynamoDB, involving route tables and endpoint policies |
| Azure | **Private Endpoint / Private Link** | Network interface/private address in a VNet to reach a supported service endpoint; requires proper DNS |
| Azure | **Service Endpoint** | Mechanism extending VNet source identity/controls to certain Azure services, **distinct from Private Endpoint** |
| Google Cloud | **Private Service Connect** | Private connectivity between producer/consumer services across supported models |
| Google Cloud | **Private Google Access** | Allows eligible VMs/workloads to use private access to supported Google APIs/services in a specific manner |

**Private connectivity is a path property**; it does not automatically enable least-privilege authorization or guarantee every request uses the private path. DNS, service firewalls, endpoint policies, IAM, and public access settings still require verification.

### 10.2. Private DB example

```mermaid
flowchart LR
    A["App in VPC/VNet"] -->|"Private network path"| E["Private Endpoint / Service Connection"]
    E --> D["Managed Database Service"]
    I["Workload identity / DB auth"] -.-> D
    N["Private DNS zone"] -.-> E
    F["Subnet SG/NSG / service firewall"] -.-> A
```

For an approved design:

1. The workload resolves the service hostname to the appropriate private destination.
2. Routes/firewalls allow the exact source and port to reach the endpoint.
3. The endpoint/service association matches the right project/subscription/account and resource ID.
4. Public exposure on the service is disabled or restricted **if product capabilities permit**.
5. The client verifies the **TLS server certificate/hostname** and uses valid IAM/DB credentials.
6. Service and network logs correlate requests back to the source principal/workload.

### 10.3. PrivateLink is not VPC peering

Peering typically opens **network-to-network** connectivity within route/policy scope, which can increase reachability across many hosts. Private endpoint/PrivateLink typically provides **connectivity to a specific service/endpoint** rather than automatically giving two VPCs full routing to each other.

If a consumer only needs to call a single partner API service, **service-specific private connectivity** can shrink the trust scope compared to peering an entire CIDR. Service authorization and endpoint policies are still required.

## 11. VPC/VNet peering: private connectivity does not mean one trust domain

**Peering** is a way to link two logical networks without using the public Internet as the default transport path. However, it can establish reachability between workloads managed by different teams or accounts.

### 11.1. Peering opens connectivity at the network layer

```mermaid
flowchart LR
    A["Production VPC<br/>10.20.0.0/16"] <-->|"Peering + routes"| B["Shared Services<br/>10.50.0.0/16"]
    C["Dev VPC<br/>10.30.0.0/16"] -. "Does not auto-transit" .-> B
    C -. "Does not auto-transit via B to A" .-> A
```

For peering to work, you typically need:

1. The peering connection/resource accepted by both sides per process.
2. Non-conflicting CIDRs/address spaces as required by the product.
3. Appropriate routes or forwarding configurations on both sides.
4. Firewalls/SGs/NSGs/host policies allowing the exact source and destination.
5. DNS resolution if the application uses hostnames, per provider capabilities.
6. IAM/governance and logging to know who is permitted to create new connections.

### 11.2. Peering typically lacks automatic transitivity

In standard peering models:

```text
VPC A ↔ VPC B ↔ VPC C
```

**Do not assume A automatically traverses B to reach C.** AWS VPC peering and Google Cloud VPC Network Peering do not provide automatic transitive routing in this manner; Azure VNet peering also does not automatically turn B into a transit router in all cases. Transiting requires a supported architecture—such as a hub/transit gateway/NVA/Virtual WAN or another mechanism—with explicit route and policy configuration.

This helps avoid unintended reachability expansion, yet **does not replace a firewall**: A and B with valid routes still need least-privilege per-flow controls.

### 11.3. CIDR overlap and route conflicts

If Production and Dev both use `10.20.0.0/16`, traditional peering typically cannot provide direct connectivity as expected or faces severe limitations. Solutions involving translation, proxies, NAT, service-private connectivity, or renumbering require separate evaluation.

**CIDR planning is a long-term security requirement**, not just address allocation. Overlapping ranges easily push teams toward workarounds like public endpoints or broad NAT, increasing complexity and attack surface.

### 11.4. When peering is too broad

If Dev only needs to call one internal artifact API in Prod, direct peering may expose routes to far more Prod addresses than necessary. Consider a **service-specific private endpoint/PrivateLink**, API gateway, identity proxy, or dedicated mirror/repository, depending on the service.

The choice must rest on **scope**, authorization capability, and operability—not just cost or hop count.

## 12. Hub-and-spoke, transit networks, and centralized inspection

At multi-account/project/subscription scale, organizations often need a hub network to provide DNS, VPN, security services, egress, routing, and shared services to spokes.

```mermaid
flowchart TB
    O["On-premises"] -->|"VPN / dedicated connection"| H["Network Hub / Transit"]
    H --> F["Central Firewall / IDS/IPS"]
    H --> D["Shared DNS / Private services"]
    H --> P["Production Spoke"]
    H --> S["Staging Spoke"]
    H --> X["Partner Spoke, if authorized"]
    F --> E["Controlled Internet Egress"]
```

### 12.1. A hub does not automatically isolate spokes

If every spoke advertises its CIDR into the hub and the hub permits transit routing between them, Production and Staging can communicate even though they sit in two separate VPCs/VNets.

The design must specify:

- **Route propagation** and hub/transit route tables/associations.
- Which spokes are permitted to send traffic to shared services, on-prem, or other spokes.
- Which traffic must traverse an inspection appliance and which may go directly.
- East–west/egress policies and return paths, not just inbound Internet.
- Blast radius if the firewall/transit hub/control plane fails.
- Who holds IAM roles to attach new spokes, create routes, or modify policies.

### 12.2. Distinguishing reachability and authorization between spokes

Example:

| Source | Destination | Directional rule |
|---|---|---|
| Production App | Shared DNS/NTP | Specific allow |
| Production App | Shared artifact registry | Allow by service identity, TLS |
| Dev App | Production DB | Deny |
| Staging | Production management endpoints | Deny |
| SecOps bastion | Production management | Allow with MFA/JIT/PAM and audit |
| Any Spoke | Internet | Only via approved egress policy |

Test **deny cases** from the exact source subnet/VM/pod. An allowed route table entry does not mean a firewall allow; nor should a firewall allow be used as proof that IAM/app authorization is correct.

### 12.3. Common architectural patterns

| Pattern | Strengths | Trade-offs |
|---|---|---|
| Direct peering | Simple path for a small number of networks | No automatic transit; hard to scale management across many links |
| Transit/hub networking | Centralizes routing and certain shared services | Requires route domains, inspection, HA, and propagation controls |
| Service-level private connectivity | Restricts connectivity to a single service | Requires service endpoint policies, DNS, and service authentication |
| Zero Trust/application proxy | Permissions by user/workload/application | Differs from L3 model; requires identity, session, and observability integration |
| Overlay/service mesh | mTLS/workload identity between services | Does not automatically fix cloud routing, public endpoints, or control-plane IAM |

### 12.4. Central firewalls do not replace workload firewalls

A hub firewall typically inspects only flows routed through it. Traffic between two workloads **within the same VPC/subnet** or across another private link may never traverse the hub. Therefore, **workload-level SG/NSG/firewalls, Kubernetes NetworkPolicy, and application authorization** are needed for effective east–west control.

## 13. Hybrid networking: VPN, leased connections, and BGP

When connecting the cloud to a datacenter or office, a private circuit or VPN does not automatically give both networks the same trust level. It merely opens reachability within the configured scope.

### 13.1. Common models

| Need | Typical options | Controls required |
|---|---|---|
| Encrypted site-to-site | AWS Site-to-Site VPN, Azure VPN Gateway, Google Cloud VPN | IKE/IPsec policy, endpoints, tunnels, routing, BGP/static routes |
| Dedicated/private connectivity | AWS Direct Connect, Azure ExpressRoute, Cloud Interconnect | Physical/logical link, BGP, segmentation, contracts, HA; **not IPsec by default** |
| Remote user access | VPN/ZTNA/app proxy | User/device identity, MFA, posture, least privilege |
| Partner integration | VPN/private service endpoint/API | Ownership, CIDR overlap, egress, audit, time-bound access |

**A private circuit does not mean traffic is encrypted end-to-end.** When confidentiality/integrity is required at the network layer, use IPsec/MACsec or TLS/mTLS where supported by the environment and provider per architecture.

### 13.2. BGP and scope of learned/advertised routes

A VPN or dedicated connection may use **BGP** to advertise prefixes between cloud and on-prem. You must restrict:

- Which on-prem prefixes may be imported into the cloud.
- Which cloud prefixes may be exported to on-prem.
- Whether the default route `0.0.0.0/0` or `::/0` is advertised/accepted.
- Prefix length policies to prevent route leaks and overlapping CIDRs.
- AS path/community policies and route validation as supported.
- Failover preferences and return-path asymmetry.

**Do not trust every route simply because a BGP session is Established.** Prefix filtering and role-based routing policies are critical layers of routing security; VPN encryption does not authenticate the legitimacy of every advertised route.

### 13.3. Two redundant links are not necessarily independent

An organization might have two VPN tunnels, yet both traverse the same ISP/router/on-prem power or the same cloud endpoint group. When designing HA, analyze actual **failure domains**:

- Two independent paths/regions/zones matching the required SLA.
- BGP preferences, route withdrawal, and health/circuit testing.
- DNS/identity/PKI dependencies along the hybrid path.
- MTU/MSS, fragmentation, and asymmetric routing.
- Whether the application can recover connections after failover.

**Two green tunnels on a dashboard do not guarantee application SLO** if the database, DNS, or management path still contains a single point of failure.

## 14. Governance: IAM and the control plane can break network boundaries

Network controls are configured via cloud APIs. A highly privileged principal can:

- Open an SG/NSG firewall inbound to `0.0.0.0/0`/`::/0`.
- Add a public IP or a public LB listener.
- Reroute traffic from an egress firewall to a different Internet path.
- Create VPC peering, a transit attachment, or a private endpoint to an uncontrolled zone.
- Disable flow logs, delete audit alerts, or modify DNS zones.
- Change a managed database policy to allow public access.

Hence **VPC/VNet security resides not only in running rules**, but also in the permissions to modify them.

### 14.1. Separation of duties

One model can split responsibilities as follows:

| Role | Required permissions | Permissions to restrict |
|---|---|---|
| Network platform team | VPC/VNet, subnets, routing, transit, central firewall | Unrestricted access to read all application data |
| Workload team | Deploy apps into approved subnets, manage delegated workload-level policies | Creating public routes/peering outside workflow |
| Security team | Define guardrails, policy audits, security logging, and review exceptions | Direct unaudited edits in production |
| Identity team | IAM/RBAC, privileged access, and approvals | Granting broad admin by default to workloads |
| SRE/operations | Health, logs, incident response, and runbook-driven changes | Bypassing change controls/policies for "quick fixes" |

Real operations may require emergency privileges, which demand **break-glass access with MFA, time bounds, logging, and post-event review**, rather than unaccountable shared root/admin credentials.

### 14.2. Organization-level guardrails

Appropriate cloud controls include:

- Organization/account policies or service control policies where supported by the platform to restrict high-risk actions.
- Azure RBAC/Policy/management groups or equivalents on other clouds.
- GCP organization policies/hierarchical firewall policies with project/folder-scoped permissions.
- IaC policy-as-code/plan checks, mandatory reviewers, and drift detection.
- Restrictions on creating public IPs, allow-all firewalls, route modifications, and disabling audit logs.
- CI/CD identities using short-lived credentials, least privilege, and approvals.

**Guardrails do not replace data-plane testing.** A policy preventing new open SGs is helpful, yet an older broad SG, an unscanned resource, or a service-specific bypass path still needs detection.

### 14.3. Tags and network identity

Tags/labels aid inventory, billing, owner assignment, and policy resource selection. Some firewalls support tag/service-account targets. However:

- Tags can be altered if IAM permits; do not treat a self-asserted `env=prod` string as strong security proof.
- A resource missing a tag may fail to receive the intended policy.
- Generating rules dynamically from tags requires auditing and protecting tag-mutation permissions.
- Production requires binding to cloud-attested resource identities and proper guardrails, not just voluntary metadata.

## 15. Kubernetes, serverless, and managed services do not automatically sit inside a VM-style boundary

A modern cloud architecture includes VMs, containers, Kubernetes, serverless Functions, API Gateways, object storage, and managed databases. **You cannot audit the entire network merely by listing VM subnets.**

### 15.1. Kubernetes running inside a VPC/VNet

```text
Internet
   → Public ingress / Gateway / LB
   → Kubernetes Service
   → Pod network
   → Database private endpoint
```

Evaluate simultaneously:

- VPC/VNet routes, node/pod address spaces, and security controls.
- Public/private Ingress/LB config, TLS/WAF.
- Kubernetes NetworkPolicy/CNI behavior; is the policy actually enforced by the CNI?
- Pod/service account identity, RBAC, and secrets access.
- Pod egress paths to DNS, cloud APIs, registries, and the Internet.
- Node metadata service/instance identity and credential exposure risks.
- Workload-to-workload mTLS/service mesh if deployed.

**A Kubernetes namespace is not an independent network boundary on its own.** NetworkPolicy and the CNI must enforce it, while app identities/authorization require separate verification.

### 15.2. Serverless and API gateways

A Function configured with VPC/VNet integration may use a private network path for certain **outbound** resources, while its public HTTP trigger or gateway may still exist as defined by the service.

Do not assume "a Function has a VPC connector" means **it has no public ingress**. Inspect:

1. Trigger/endpoint authentication, public accessibility, and ingress mode.
2. Outbound connector/subnet/NAT and DNS resolution.
3. IAM/service account/managed identity and secrets.
4. Per-function firewalls/private endpoints per provider features.
5. Logs for requests hitting the public endpoint and outbound flows.

### 15.3. Object storage and managed databases

VPC isolation does not automatically apply to an object storage bucket or a PaaS database public API. These resources require:

- IAM/bucket policies/database users and least privilege.
- Public access blocks or service firewalls per product features.
- Private endpoints/service endpoints when needed.
- Encryption, key management, and data access auditing.
- Preventing overly broad permissions on application credentials.

A misconfigured public bucket can leak data **even when every VM sits inside a private subnet**.

### 15.4. Metadata service and SSRF

Cloud VMs typically expose a metadata service providing instance details or issuing temporary credentials per cloud mechanics. When an app contains a **Server-Side Request Forgery (SSRF)** flaw, an attacker may trick the app into sending requests to internal addresses or the metadata service.

Mitigation layers:

- Prevent SSRF in the app: URL parsing/allowlists, redirect/DNS-rebinding checks, blocking unnecessary access to internal hosts.
- Use cloud- and workload-supported metadata access protections, such as AWS IMDSv2 where applicable.
- Least-privilege instance roles/service accounts and short-lived credentials.
- Restrict containers/processes from using the host metadata identity when unneeded.
- Apply egress restrictions and telemetry to detect anomalous connections to metadata/internal endpoints.

**Simply "placing the app in a private subnet" does not stop SSRF.** An attacker can leverage the app already inside the boundary to reach internally accessible resources.

## 16. Zero Trust: network boundaries are useful, not identity

Zero Trust aims for **explicitly verifying identity and access state, granting least privilege, and assuming no network is inherently trusted**.

### 16.1. Network location and identity differ

```text
Old assumption:
  Source IP in VPC A → trusted service → broad allow

Stronger approach:
  Workload identity + purpose + authorization
  AND trusted network path / policy
  AND TLS/mTLS peer validation
  AND monitoring / re-evaluation
```

A source IP in `10.20.0.0/16` merely indicates the address of a node/flow; it **does not prove the request originates from an authorized service**. IPs can also change due to autoscaling, NAT, proxies, or compromise.

### 16.2. Workload identity, mTLS, and service authorization

When App A calls App B:

1. Network policy permits A only to B's exact host/port.
2. TLS/mTLS verifies peer/service identity under managed PKI.
3. App B checks authorization: which caller service is permitted to invoke which operation?
4. Cloud IAM grants least privilege to APIs/managed services, decoupled from network permissions.
5. Logs sufficiently link caller identity with request ID and resource.

**Successful mTLS does not grant all API permissions.** A valid certificate proves peer identity within the PKI scope, while application/identity policies govern actions.

### 16.3. Zero Trust does not mean abandoning network segmentation

Network segmentation still shrinks the **blast radius**, reduces reachable targets, and creates choke/observation points. Zero Trust adds identity/app policy verification to prevent a compromised workload from moving laterally to every resource in the same subnet/VPC.

## 17. VPC/VNet observability: flow logs, audit logs, and traceability

A secure design must answer **who changed network policy**, **which boundaries traffic crossed**, **where it was blocked**, and **what the application processed**. Not every log type provides the same level of detail.

### 17.1. Network flow logs

Cloud platforms provide network/flow telemetry mechanisms such as AWS VPC Flow Logs, Azure virtual network flow logging per current capabilities and policies, or Google Cloud VPC Flow Logs.

Flow logs generally capture **metadata**, not full packet payloads:

- Source/destination addresses and ports, protocol.
- Interface/resource/flow identifiers depending on the platform.
- Byte/packet counts per measurement window.
- Certain accept/reject action info, route/zone/direction, or additional metadata.
- Timestamps and sampling/aggregation fields per service features.

**Do not claim all cloud flow logs record every packet or every firewall deny.** Support scope, sampling, latency, retention, fields, and counting differ. The absence of a record does not prove traffic never occurred.

### 17.2. Control-plane audit logs

| What to detect | Example events |
|---|---|
| Opening public ingress | Broader SG/NSG/firewall rule, new public IP |
| Altering egress paths | Route table association, UDR, NAT/Internet path change |
| Opening new trust boundaries | VPC/VNet peering, transit/hub attachment, private endpoint |
| Changing service exposure | LB listener, API Gateway, managed DB public network access |
| Losing visibility | Flow logs disabled, log sinks/retention changed |
| Altering private DNS | Zone records, forwarding/resolver rules |
| Escalating privileges | IAM policy bindings/roles capable of modifying network resources |

Audit logs explain **why a configuration changed**. Flow logs observe **traffic within recorded scope**. Application logs identify **API calls/user authorization**. All three sources must be correlated.

### 17.3. An observability diagram

```mermaid
flowchart TD
    W["Workload and route traffic"] --> F["VPC/VNet flow logs"]
    C["Cloud control plane changes"] --> A["API audit logs"]
    D["DNS queries"] --> N["Resolver / DNS logs"]
    P["Proxy / WAF / LB"] --> L["HTTP request & security logs"]
    I["Workload identity / Application"] --> U["AuthN/AuthZ and app logs"]
    F --> S["Central security analytics / SIEM"]
    A --> S
    N --> S
    L --> S
    U --> S
    S --> R["Investigation / incident response"]
```

### 17.4. Correlation must account for NAT and dynamic addresses

Example:

```text
App pod IP:           10.20.20.18
Node VM IP:           10.20.20.10
NAT egress address:   203.0.113.10 (documentation)
Cloud service log:    service principal / workload identity
```

An external service may see the **NAT public IP** rather than the app Pod IP. Investigation requires mapping connections, IP/port/time with pod/node/instance identity, NAT logs if available, and application request IDs. A shared IP alone cannot prove a specific user or workload.

### 17.5. Operational metrics to track

| Metric | Objective |
|---|---|
| Number of public-facing endpoints | Detect new or unowned exposure |
| Broad ingress/egress rules | Reduce allow-all and overly broad permissions |
| Effective routes deviating from baseline | Detect bypass paths via peering/NAT |
| Flows rejected by policy | Identify misconfigurations and anomalous traffic |
| Unexpected east-west connections | Detect lateral movement |
| New peering/transit attachments | Govern trust boundary expansion |
| Private endpoint DNS failures | Detect improper fallback/public access |
| VPN/BGP route changes | Detect route leaks and hybrid outages |
| WAF/LB/app error and latency | Measure user impact, not just network state |
| Flow log/audit pipeline health | Do not equate missing alerts with safety if logs are lost |

Logs should not contain secrets/bearer tokens and must be protected with RBAC, retention, encryption, and export controls. Integrating multiple sources does not automatically detect every attack; the SOC needs investigation and response procedures.

## 18. Threat modeling: how cloud network boundaries are bypassed

### 18.1. Assets and permissions to protect

| Asset | Risk condition |
|---|---|
| Network topology, routes, and firewalls | IAM roles modifying configs unintentionally |
| App service ports | Public exposure, lateral movement, or bypass |
| Databases and secrets | Broad connection policies, leaked credentials, SSRF |
| DNS/private endpoint mappings | Traffic redirection, public fallback, or DNS poisoning |
| Egress paths | Exfiltration, C2 traffic, inspection bypass |
| Kubernetes/VM metadata identity | Misuse of instance credentials |
| Hybrid VPN/BGP | Route leaks, unexpected on-prem reachability |
| Logs and policy evidence | Disabled, short retention, or tampered with |

### 18.2. Threats by boundary

| Threat | Behavior/risk | Defense |
|---|---|---|
| **Accidental public exposure** | Public IP/LB/DB endpoint opened with allow-all | Public exposure inventory, deny-by-default, guardrails |
| **Overly broad east–west** | Web workload can reach management/database | Tiered SG/NSG/firewalls, least privilege, service identity |
| **Compromised workload** | Attacker pivots via peering/transit to other networks | Segmentation, workload EDR/NDR, app authorization |
| **SSRF/metadata theft** | App server calls metadata or internal endpoints | SSRF prevention, IMDS protections, least-privilege IAM |
| **Uncontrolled egress** | Workload sends data to arbitrary Internet hosts | Egress firewall/proxy, DNS controls, DLP/telemetry |
| **Control-plane privilege abuse** | Adding routes, opening SGs, or disabling logs | Least-privilege IAM/RBAC, org guardrails, audit alerts |
| **Peering trust expansion** | Dev/partner gets a path to Prod subnets | Routing domains, ACLs/SGs, peering reviews |
| **Private endpoint misconfiguration** | DNS resolves public or endpoint targets wrong resource | Private DNS/endpoint ID review, public access disabled where appropriate |
| **IPv6 shadow exposure** | IPv4 blocked, IPv6 left open | Dual-stack asset inventory, IPv6 policy/route tests |
| **Routing asymmetry** | Responses bypass stateful NVA | Effective route reviews and return-path design |
| **Shared firewall failure** | All spokes lose connectivity when hub fails | HA/capacity, failover, and SLO tests |
| **DNS/PKI compromise** | Traffic steered to wrong endpoint or trusts wrong TLS identity | DNS permissions, TLS/mTLS, CA/key lifecycle |
| **Uncontrolled IaC drift** | Console edits unreflected in repository | Drift detection, restricted console edits, approvals |
| **Log blind spots** | Incident occurs while flow logs are off/no retention | Protected centralized logs and health alerts |

### 18.3. Reviewing risk via "who, which path, what permission?"

For every connectivity path, document:

```text
Source identity / asset:
Destination service / data:
Protocol and port:
Effective route / next hop:
Ingress + egress firewall controls:
Transport authentication / encryption:
IAM or application authorization:
Owner / approved reason / expiration:
Logs / monitoring:
Expected DENY paths:
```

Do not mark a path as "secure" merely because it uses a private route or VPN tunnel. If the app source is compromised, **which resources remain reachable and which accounts hold permissions** determines the blast radius.

### 18.4. Thinking from an assumed compromise mindset

Suppose a web Pod suffers remote code execution. Ask:

1. Can the Pod reach private IPs within the same subnet/VPC?
2. Can it connect to RDS/Azure SQL/Cloud SQL via a private endpoint?
3. What cloud API permissions does its service account/instance profile hold?
4. Does the DNS resolver allow querying internal zones and leaking topology info?
5. Does it have Internet egress via NAT/proxy, and which protocols can it use?
6. Which VPCs/on-prem networks do peering/transit/hybrid routes lead to?
7. Do logs/alerts identify the workload, user or service identity, and accessed destinations?
8. Can the workload be isolated without breaking management and recovery paths?

These questions prevent designs focused solely on blocking Internet ingress while ignoring **lateral movement and control-plane permissions**.

## 19. Policy and configuration examples across platforms

These are **educational samples**, not complete production infrastructure templates. They assume route tables, DNS, service endpoints, and other policies are already aligned with objectives; **do not run `terraform apply` or cloud CLI directly on production** without review and rollout controls.

### 19.1. AWS: SG-to-SG for the application tier

Goal: the application may only receive TCP/8443 from the load balancer SG, and only send TCP/5432 to the DB SG in this scoped example.

```hcl
# Illustrative Terraform using the AWS provider.
# Variables vpc_id, lb_sg_id, and db_sg_id must reference
# resources verified in the target environment.

resource "aws_security_group" "app" {
  name        = "demo-app-sg"
  description = "App tier security group in example VPC"
  vpc_id      = var.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "app_from_lb" {
  security_group_id            = aws_security_group.app.id
  referenced_security_group_id = var.lb_sg_id
  ip_protocol                  = "tcp"
  from_port                    = 8443
  to_port                      = 8443
  description                  = "Only application LB may connect"
}

resource "aws_vpc_security_group_egress_rule" "app_to_db" {
  security_group_id            = aws_security_group.app.id
  referenced_security_group_id = var.db_sg_id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "Only DB traffic illustrated"
}
```

**What must NOT be inferred from the snippet:**

- It does not create the VPC/subnets/routes/LB/DB, nor configure DB SG inbound, so end-to-end connectivity does not exist yet.
- Resources created by Terraform may have default SG egress/provider drift behavior that must be verified **via plan and effective SG rules**. Do not assume this snippet is the full policy if the SG has rules from elsewhere.
- The application may require DNS, identity providers, secrets, TLS certificate renewal, and observability; allowing only DB outbound may break them.
- If a backend is not an SG-compatible resource or resides in a different VPC, SG referencing must be evaluated against service limits.
- A stateful SG does not replace backend TLS verification or DB credentials.

### 19.2. Azure: network security rule template for the app tier

A logical Azure NSG pattern:

```text
Resource: app-tier NSG on subnet or NIC per design

Inbound:
  Priority 200
  Source: AppGateway subnet 10.20.10.0/24
  Destination: App subnet 10.20.20.0/24
  Protocol: TCP
  Destination port: 8443
  Action: Allow

Outbound:
  Only genuinely required flows, e.g., app → database TCP/5432
  And approved DNS/monitoring/identity/updates

Additional rules:
  Inspect default NSG rules and service tags
  Order deny/allow priorities appropriately
```

This sample expresses **policy intention**; it does not create an NSG nor guarantee that Azure Application Gateway uses that exact source CIDR in every setup. Verify actual source IPs, health probes, backend pools, service tags, routing, and subnet delegation.

### 19.3. Google Cloud: workload target-based policy

A rule pattern in a simulated VPC:

```text
Name: allow-internal-proxy-to-app
Network: prod-vpc
Direction: INGRESS
Action: ALLOW
Priority: 1000
Source CIDR: 10.20.10.0/24
Target: app backend instances, selected via an approved mechanism
Protocol/port: tcp:8443

All other ingress:
  evaluated against hierarchical/network policies, project firewall rules,
  and effective implied rules
```

**Important:** With Google Cloud external/global managed load balancers, traffic reaching backends may originate from a **proxy-only subnet** or provider health-checker IP ranges depending on LB type; do not blindly use the frontend CIDR or an arbitrary CIDR as a source allowlist. Check the LB type, backend connectivity model, health checker sources, and actual product documentation.

### 19.4. Flow-based policy pseudocode instead of provider-specific syntax

```yaml
service: production-orders
environment: prod
ingress:
  - from: approved-public-edge
    to: app
    protocol: tcp
    port: 8443
    tls_backend_peer_verified: true
  - from: app-identity
    to: database
    protocol: tcp
    port: 5432
    authorization: required
deny:
  - from: internet
    to: application-direct
  - from: development
    to: production-database
  - from: any-untrusted
    to: management
egress:
  - from: app
    to: approved-services-only
logging:
  network_flows: enabled
  control_plane_audit: enabled
```

This is **self-defined illustrative YAML**, not an official schema for Terraform, AWS, Azure, GCP, or any policy engine. It serves as a specification for cloud, security, and application teams to review together before translating into real IaC.

## 20. Troubleshooting cloud networks: finding the first point of failure

An incident is often reported as "the security group is blocking the connection," yet the root cause may lie in DNS, routes, attachments, certificates, identity, application listeners, or the service endpoint itself.

### 20.1. Investigation flow

```mermaid
flowchart TD
    A["Cannot connect to cloud service"] --> B{"Does DNS return the right endpoint?"}
    B -- No --> C["Private DNS zone, resolver, records, forwarding"]
    B -- Yes --> D{"Does source have an effective route to destination?"}
    D -- No --> E["Subnet route table, peering, VPN/BGP, UDR, IPv4/IPv6"]
    D -- Yes --> F{"Does network policy allow the flow?"}
    F -- No --> G["SG, NACL, NSG, firewall, hierarchy, ingress + egress"]
    F -- Yes --> H{"Are TCP/UDP/TLS and service listener working?"}
    H -- No --> I["Port, health check, TLS SAN/SNI, mTLS, NVA/NAT"]
    H -- Yes --> J{"Are service identity and app authorization valid?"}
    J -- No --> K["IAM, token, DB auth, resource firewall/policy"]
    J -- Yes --> L["Check responses, SLO, logs, and actual path"]
```

### 20.2. Symptom classification

| Symptom | Priority hypothesis | Premature conclusion to avoid |
|---|---|---|
| Private VM has no Internet access | Missing NAT/default route, egress deny, DNS error | "Private subnets are not allowed outbound access" |
| Public API works, yet backend is directly reachable too | Origin bypass, public IP/secondary listener | "WAF protects every path" |
| App to DB timeouts | Route/NACL/SG/NSG, DB listener, TLS, or DNS | "Just open TCP/5432" |
| Peered VPCs cannot ping | Routes, firewall/ICMP, peering state, overlapping CIDRs | "Peering is broken" just because ICMP is blocked |
| A↔B peering and B↔C peering exist, yet A cannot reach C | Non-transitive routing | "The cloud router is broken" |
| Private Endpoint resolves to a public IP | Missing private DNS zones/links/forwarding | "Must enable public access" |
| HTTP/TLS reports wrong hostname | Private DNS uses wrong alias or TLS SAN mismatch | "Disabling verify will fix it safely" |
| Only IPv6 is exposed | Global IPv6 route/listener and firewall rules differ from IPv4 | "No public IPv4 means private" |
| VPN up yet subnet unreachable | BGP prefix/filter, route propagation, return path, firewall | "Tunnel Established means the app can connect" |
| One zone succeeds, another times out | Route/AZ/NVA path, LB health source, capacity | "One VM in the VPC succeeding means all VMs succeed" |
| SG allows it, yet traffic drops | Stateless NACL, host firewall, asymmetric path, NSG hierarchy | "One allow rule beats every policy" |
| Cloud flow log missing request | Logging scope/sampling/metadata gap or traffic skipped expected ENI | "No traffic occurred" |
| `403` response from cloud service | IAM/resource policy/app authorization | "Network firewall blocked it" |

### 20.3. Linux: read-only observation from an authorized workload

```bash
# Interface status, addresses, and routes.
ip -br address
ip route
ip -6 route
ip rule show

# DNS in the active environment; tools may vary by distro.
cat /etc/resolv.conf
getent ahosts db.internal.example.test

# Check route lookup to a lab address.
ip route get 10.20.30.5

# Test HTTPS keeping certificate validation when a real endpoint exists.
curl -Iv --max-time 8 https://api.example.test/
```

**These commands are read-only observations** and do not modify network policies. `ip route get` inside a namespace/container/VM does not represent cloud fabric routes at every hop; combine it with **effective routes/flow logs** in the console/API per granted permissions.

### 20.4. Windows: DNS and routes

```powershell
# Addresses and IP configuration.
Get-NetIPConfiguration

# IPv4/IPv6 routing tables.
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

# DNS resolution and TCP connectivity (substitute lab hostname).
Resolve-DnsName db.internal.example.test
Test-NetConnection db.internal.example.test -Port 5432
```

A successful `Test-NetConnection` only indicates TCP reachability under test conditions; it **does not prove TLS/DB login/IAM** succeeds.

### 20.5. Cloud-native evidence to inspect

In the cloud control plane, use the provided tools for:

- **Effective routes** of the NIC/subnet/workload and route associations.
- **Effective security rules** or firewall policy evaluation by source/destination.
- Peering/transit attachments, route propagation, and BGP received/advertised routes.
- Private DNS zone links, service endpoint/Private Endpoint approval, and resource IDs.
- VM/Pod target IPs, ENI/NICs, and interface SG/NSG attachments.
- Flow logs, API audit logs, LB target health, and service access logs.
- Cloud network reachability analyzers/connectivity tests per provider capabilities and permissions.

A network reachability analysis result models control-plane policies/paths within the tool's scope; it **does not replace end-to-end application and TLS/identity testing**.

### 20.6. Packet capture at the right hop

When authorized and no other verification method suffices:

```bash
# Short capture example on an inspected interface, lab-only.
sudo tcpdump -ni eth0 'host 10.20.30.5 and tcp port 5432'
```

If you see SYN without SYN/ACK, the issue may be the listener, return path, SG/NACL, or host firewall. If TCP establishes yet database authentication rejects, the issue lies at a higher layer. Note that a packet capture on a VM will not see packets already dropped by the cloud fabric **before reaching the NIC**.

Do not treat packet ciphertext as decrypted application content, and do not place PCAPs containing sensitive data into unauthorized shared locations.

## 21. Common architectural and operational scenarios

### Scenario A — Private database accessed from staging

**Context:** DB has a private IP, no public IP, yet a staging workload connects via the transit network.

**Likely causes:** Hub route propagation and a DB firewall allowing the entire corporate CIDR; overly broad IP-based segmentation.

**Investigation:** Effective routes on staging, hub attachments, DB SG/NSG rules, app/db logs. **Remediation:** restrict reachability and DB permissions strictly to production workloads, enforce service-identity policies where possible; never treat a private IP as sufficient.

### Scenario B — Legacy management endpoint remains public

**Context:** An application has a WAF in front of a new LB, yet an old VM still holds a public IP on TCP/443.

**Risk:** Clients hit the origin directly, bypassing WAF authentication/rate limits.

**Investigation:** Inventory public IPs/DNS/listeners on IPv4/IPv6, test paths in staging, SGs/NACLs, and app logs. **Remediation:** close unnecessary public exposure, accept only authorized LBs/sources, and enforce app authorization.

### Scenario C — Private endpoint resolves to public DNS

**Context:** App intends to call managed storage via a private endpoint, yet DNS queries return a public IP.

**Hypothesis:** Private DNS zone is unlinked, resolver/forwarding is misconfigured, or the app uses a custom resolver.

**Investigation:** Run DNS queries from the actual workload, check zone associations, endpoint status, and routes. **Remediation:** fix DNS/private routing and service policy; do not enable public endpoints just to avoid configuring resolvers.

### Scenario D — Hybrid VPN shows BGP Established yet app still times out

**Context:** Tunnel is up, remote routes are advertised, yet on-prem cannot reach the app subnet.

**Hypothesis:** Cloud route table has not propagated the prefix, inbound SG/NSG denies, wrong return path, overlapping CIDRs, or NAT.

**Investigation:** Check BGP route lists, **bidirectional** effective routes, tunnel selectors, flow logs, and run targeted TCP tests from the exact source. Do not conclude the VPN is broken merely because the app is unreachable.

### Scenario E — AWS SG allows traffic yet NACL blocks response

**Context:** App receives TCP/443, yet clients time out during handshake.

**Hypothesis:** Stateless NACL does not permit outbound to ephemeral destination ports or return route is wrong.

**Investigation:** Check bidirectional NACL numbered rules, accept/reject flow logs where supported, and packet captures from authorized points. **Remediation:** apply exact NACL/route policies; do not open all inbound/outbound unnecessarily.

### Scenario F — GCP ingress rule has no effect

**Context:** A project-level allow rule was added for a workload, yet connections remain blocked.

**Hypothesis:** Higher-level firewall policy deny, wrong target tag/service account, wrong VPC, or actual managed load balancer source IP differs from expectations.

**Investigation:** Evaluate firewall policies in order, check target identity, project/network, proxy-only subnet/health-checker sources as applicable to the LB type.

### Scenario G — Public IPv4 closed, IPv6 left open

**Context:** VM no longer has public IPv4, yet holds a global IPv6 and `::/0` route; a listener binds IPv6 and rules permit broad inbound.

**Cause:** Security review checked IPv4 only.

**Investigation:** Inspect AAAA records, IPv6 addresses, rules, routes, listeners, and dual-stack LB config. **Remediation:** enforce IPv6 policy parity without disabling required ICMPv6.

### Scenario H — Compromised workload uses IAM to open a firewall

**Context:** EDR/NDR flags an anomalous workload; immediately afterward, cloud audit logs record a new `0.0.0.0/0` rule on a management port.

**Likely causes:** Instance role/service account holds broad network admin permissions, or credentials were leaked.

**Response:** investigate principal and session, restrict network exposure, isolate identity/host under control, preserve audit logs, revoke secrets/tokens, and review IAM scope and guardrails. Do not merely delete the rule while ignoring the permission source that created it.

### Scenario I — Shared firewall causes system-wide outage

**Context:** Production and staging both route egress/on-prem through a single NVA instance; the NVA fails, and spokes lose networking.

**Cause:** Single point of failure in centralized inspection.

**Investigation:** Check NVA/firewall health, route tables, HA pair, AZ placement, state sync, and capacity. **Remediation:** multi-AZ HA, tested route failover, defined SLOs, and intentional fail-open/fail-closed controls; do not leave a permanent bypass as a quick fix.

### Scenario J — Cloud Function has VPC integration yet remains public

**Context:** An HTTP-triggered serverless function is configured with a VPC connector, and the project team assumes it is private.

**Cause:** Integration adjusts only part of outbound/private service access; public triggers/ingress still carry separate policies.

**Investigation:** Check ingress mode, authentication requirements, URL/gateway, IAM, and network connector. **Remediation:** apply service-specific private ingress/authentication or product-appropriate policies rather than inferring privacy from VPC attachment.

## 22. Lab: designing and proving cloud network boundaries

### 22.1. Lab topology

The lab includes a production network, a development network, and a simulated management network:

```text
                       Internet client
                              |
                              v
                        HTTPS LB / WAF
                              |
Production network 10.20.0.0/16
  Web subnet:    10.20.10.0/24
  App subnet:    10.20.20.0/24
  Data subnet:   10.20.30.0/24
  Mgmt subnet:   10.20.40.0/24
                              |
                    Private DB endpoint

Development network 10.30.0.0/16
  Dev app: 10.30.20.10

Management network 10.100.0.0/16
  VPN/bastion: approved administration only
```

**Real public Internet exposure is not required for this exercise.** You can build the lab using an authorized cloud sandbox/test resources or a suitable network simulator. If using real cloud accounts, control costs, resource ownership, service quotas, and cleanup.

### 22.2. Expected access rules

| Source | Destination | Expectation |
|---|---|---|
| Internet | Public HTTPS LB TCP/443 | Allow |
| Internet | App private instance TCP/8443 | Deny direct |
| Internet | Database TCP/5432 | Deny |
| Public LB | App TCP/8443 | Allow with verified TLS backend identity |
| Production App | Production DB TCP/5432 | Allow, still requires DB auth |
| Production Web | Production DB TCP/5432 | Deny |
| Development App | Production DB TCP/5432 | Deny |
| Management Bastion | Approved App admin port | Allow by identity and time window |
| Any non-admin workload | Management subnet | Deny |
| Production App | Approved external API | Only via approved egress path |
| Production App | Unapproved Internet destination | Deny per egress policy |
| Production App | Private managed storage | Allow via private endpoint and appropriate IAM |

### 22.3. Positive and negative test matrix

| ID | Action | Required evidence |
|---|---|---|
| **CN-01** | Test HTTPS from client to public LB | DNS, TLS hostname verification, response/request ID |
| **CN-02** | Test direct Internet → App | No unintended route/reachability; deny log if supported |
| **CN-03** | Test direct Internet → DB | Public exposure inventory and connection denied |
| **CN-04** | Test LB → App TCP/8443 | Exact SG/NSG allow, route, and backend TLS identity |
| **CN-05** | Test Web → DB TCP/5432 | Deny per policy |
| **CN-06** | Test App → DB | Network allow, followed by valid DB auth and authorization |
| **CN-07** | Test Dev → Prod DB | Deny even if a peering/transit route exists |
| **CN-08** | Test Management → Bastion/App | Only approved identity/path/port |
| **CN-09** | Test App → approved external API | Through egress firewall/proxy with logging |
| **CN-10** | Test App → unapproved Internet destination | Deny; no bypass via IPv6 or direct IP |
| **CN-11** | Test private endpoint | DNS resolves to exact private target, service auth succeeds |
| **CN-12** | Test broken private DNS | Does not silently fall back to public service against policy |
| **CN-13** | Test allow-all firewall change in IaC plan | Policy-as-code or reviewer catches and blocks it |
| **CN-14** | Test unauthorized route/peering change | IAM/org guardrail denies or alerts as intended |
| **CN-15** | Test network isolation of a simulated compromised workload | Blocks lateral paths while preserving IR/management channel |
| **CN-16** | Test hybrid VPN/BGP in lab if applicable | Route filtering, return path, and least-privilege network policies |
| **CN-17** | Test IPv6 ingress/egress | No shadow path violating policy |
| **CN-18** | Test flow and audit correlation | Links source workload, destination, rule/route, timestamp, and change identity |

### 22.4. Execution sequence

1. Sketch the VPC/VNet and subnets; declare non-overlapping CIDRs matching the topology.
2. Create network policies from the **allow/deny matrix**, without creating allow-all rules "just to make it work first."
3. Set up the public entry point while keeping App and DB unexposed directly.
4. Create routes/peering/transit/private endpoints only if required by the test, recording creator and route propagation.
5. Enable flow logs and audit logs per permissions; verify timestamps/time zones.
6. Run positive tests, capturing evidence of network connectivity and application authorization.
7. Run negative tests **on authorized test resources**, verifying deny paths match design intent.
8. Perform one controlled change (DNS/route/security rule) and observe drift/alerts.
9. Check IPv4/IPv6, direct IPs, DNS aliases, and private endpoints.
10. Verify IAM permissions do not allow workload/application accounts to modify the network control plane outside their scope.
11. Restore the lab, delete test public exposures/temporary identities, and shut down unneeded resources.
12. Record PASS/FAIL/INCONCLUSIVE, reviewer, and remediation items.

### 22.5. Sample test report

```text
Test: CN-07 Deny Development to Production Database
Environment: approved cloud sandbox
Source: Dev workload 10.30.20.10
Destination: Prod DB 10.20.30.5:5432

Expected:
  Connection denied according to network segmentation policy.
  DB IAM/credentials remain separate protection.
  No alternative IPv6, public, peering or hybrid path permits bypass.

Evidence:
  [ ] Source route and interface identity
  [ ] Effective peering/transit routes
  [ ] SG/NSG/firewall rules and evaluation
  [ ] Connection test/flow log event
  [ ] DB application/auth log if relevant

Result: PASS / FAIL / INCONCLUSIVE
Reviewer: ...
Rollback: remove only temporary lab rules/resources.
```

**A connection timeout is not always proof of proper segmentation**: DNS or routing errors also cause timeouts. You must identify the **exact enforcement point** and test any alternate paths that may exist.

## 23. Operations and incident response for cloud network boundaries

### 23.1. Controlled configuration changes

A change request should state:

1. **Business objective:** which service needs to connect to which service, and why?
2. **Source/destination identity:** account/project/subscription, VPC/VNet, subnet, resource identity, ports, and IPv4/IPv6 AFI.
3. **Expected path:** effective routes, transit, NAT, LB, private endpoints, DNS.
4. **Enforcement:** SG/NSG/NACL/firewall/service policy, IAM/app authorization.
5. **Impact:** which resources gain new reachability, blast radius, and exceptions.
6. **Observability:** logs, SLOs, alerts, and accountable owner.
7. **Deployment:** IaC plan, peer review, canary/staging, maintenance/rollback.
8. **Verification:** positive/negative tests and post-change evidence.

Do not blindly run `apply` simply because an IaC diff is syntactically valid. A rule adding `0.0.0.0/0` to a network policy may be syntactically valid yet severely insecure.

### 23.2. Detecting drift and unauthorized changes

Many cloud consoles allow direct edits to firewalls/routes after IaC deployment. Such changes can cause **the repository to no longer reflect actual state**.

Measures:

- Prefer a reviewed Git/IaC workflow.
- Enable change auditing and resource configuration inventory.
- Compare desired state against deployed state; alert on drift.
- Restrict console edit permissions, especially for networking, IAM, and public service settings.
- Record emergency exceptions with owner, expiration, and a requirement to reconcile back into the source of truth.

### 23.3. Playbook A — An unexpected public endpoint appears

1. Identify the resource, public IP/hostname, listener, protocol, and **actual access path**.
2. Pull audit logs: which principal/ticket/time created the public exposure.
3. Assess which data/resources behind the endpoint could be reached; inspect access logs.
4. Restrict public exposure using the least-disruptive verified approach.
5. If a compromised principal is suspected, lock/revoke affected sessions/credentials and review IAM and related changes.
6. Inspect IPv6, alternate endpoints, DNS/caching, and managed service public access.
7. Update IaC/guardrails and conduct a post-incident review, preserving evidence.

### 23.4. Playbook B — Network segmentation bypass

If Dev can connect to Prod DB:

1. Determine the actual path: peering, hub, public endpoint, VPN, or service-private path?
2. Inspect effective routes and firewall/SG/NSG policies from the exact source.
3. Determine whether IAM/app identity could actually access data or if it was only network-reachable.
4. Block the unauthorized path at the appropriate enforcement point without disrupting valid flows.
5. Inspect logs for unauthorized data access, not just whether a port was open.
6. Review route propagation, default intra-network rules, and policy-as-code.
7. Retest the negative path, record results, and restore valid services if impacted.

### 23.5. Playbook C — Region-wide outage after a route change

1. Confirm scope (a subnet, spoke, zone, VNet/VPC, or hybrid).
2. Identify the latest changes to routes, NAT, NVA, peering, or BGP.
3. Compare desired/effective routes and the health of next-hop appliances.
4. Verify return paths, stateful firewalls, and MTU/DNS if relevant.
5. Restore a known-good configuration via rollback; **do not** open public access as a temporary rescue.
6. Monitor user-facing SLIs, logs, and traffic distribution—not just green tunnel status.
7. Conduct a post-mortem on HA capacity and control-plane safeguards.

### 23.6. Separating network isolation and identity isolation

During an incident, updating an SG/NSG to drop traffic can curb lateral movement, yet if the attacker still holds IAM credentials, they can revert the rule or call cloud APIs/managed services outside the blocked path.

Therefore, act simultaneously to:

- Revoke/restrict at-risk **IAM principals, sessions, and keys**.
- Limit **network reachability** while preserving IR/forensic management paths.
- Audit **data-plane access** to storage, databases, and APIs.
- Preserve **audit logs/flow logs** before taking actions that could destroy evidence.
- Rebuild workloads from trusted sources, review permissions, and retest negative paths.

**A "closed" security group does not end an incident** if control-plane permissions remain abused.

## 24. Review questions and architectural reasoning

### Question 1. Are VPCs and subnets sufficient security boundaries to trust all workloads inside?

**Guidance:** No. They organize logical networks/addresses/routes; you must enforce SGs/NSGs/firewalls, workload identity, application authorization, auditing, and internal segmentation.

### Question 2. Why can a VM without a public IPv4 still send data to the Internet?

**Guidance:** It may egress through a NAT gateway, proxy, NVA, or cloud-managed service path. It may also have a separate global IPv6 address/route.

### Question 3. Is an AWS public subnet determined by its name or its routes?

**Guidance:** Route association and a path to an IGW are the decisive elements in the IPv4 model. An instance still requires a public IP, network permissions, and a listening endpoint to communicate directly with the Internet.

### Question 4. Do VPC peerings A↔B and B↔C establish A↔C?

**Guidance:** Traditional peering models do not automatically provide transitive routing. That requires an appropriate hub/transit design and separate routes/security policies.

### Question 5. What is the key difference between AWS SG and NACL for TCP?

**Guidance:** SGs are stateful, whereas NACLs are stateless with numbered rules; NACLs must account for both request and response paths, including return ephemeral ports.

### Question 6. Azure NSG has a default `DenyAllInbound`. Does that mean every subnet in the same VNet is blocked?

**Guidance:** No. There are default rules for traffic classes like `VirtualNetwork`, depending on direction/priority, as well as subnet/NIC NSG attachments. Effective rules must be checked.

### Question 7. GCP VPC is global; does that mean a single subnet is also global?

**Guidance:** No. A GCP VPC network has global scope, but subnets are regional. Place workloads by region/zone and manage firewalls/routes appropriately.

### Question 8. When an app has a DNS record pointing to a private DB IP, why might connections still time out?

**Guidance:** There may be no effective route, a firewall block, target not listening, TLS failure, or an incorrect NVA return path. DNS resolution is only the first step.

### Question 9. Can a Private Endpoint replace IAM or DB authentication?

**Guidance:** No. It designs private connectivity; the service must still verify principals, credentials, and resource authorization.

### Question 10. Why should you not enable public access on PaaS when private DNS breaks?

**Guidance:** Doing so expands the trust boundary and can bypass private service policies. Fix DNS zone links, forwarding, and route/endpoint associations first.

### Question 11. Does an egress NVA on the default route inspect all VPC traffic?

**Guidance:** Not necessarily. Specific routes, peering, private endpoints, and service-specific paths can bypass the default path; run effective route/flow tests.

### Question 12. A site-to-site VPN is encrypted. Can you trust every BGP prefix received from the peer?

**Guidance:** No. An encrypted tunnel does not authorize arbitrary route advertisements; prefix filtering, BGP policies, and route propagation reviews are required.

### Question 13. A managed database has no customer-managed VM network interface. How do you protect it?

**Guidance:** Service-specific firewalls/public access controls, private endpoints, IAM/DB authentication, TLS, encryption/logs, and vendor-specific policies.

### Question 14. An app resides in a private subnet, yet a public API Gateway calls it. Is the service private?

**Guidance:** No, if the API Gateway allows public clients. The backend lacks a public IP, yet the **overall service** still exposes public ingress.

### Question 15. A service account has permission to edit SGs and add public IPs; why is this risky even if current rules are tight?

**Guidance:** Control-plane privileges can turn the topology into an exposed one. Least-privilege IAM, org guardrails, drift monitoring, and auditing are required.

### Question 16. Why are network flow logs insufficient to prove unauthorized user data access?

**Guidance:** Flow logs are primarily network metadata; IAM/database/app access logs, identity mapping, timestamps, and authorization results are needed.

### Question 17. Can you filter only `0.0.0.0/0` and consider dual-stack secure?

**Guidance:** No. You must inspect IPv6 `::/0`, global IPv6 addresses, DNS `AAAA`, listeners, and separate IPv6 policies.

### Question 18. When Dev has a route to Prod DB yet TCP connect is refused, is segmentation proven correct?

**Guidance:** Insufficient evidence. You must verify denial at the intended enforcement point—not merely an accidental DNS or route failure—and check alternate paths.

### Question 19. Why might opening VPC peering just to call one partner API be inappropriate?

**Guidance:** Peering can broaden network reachability beyond what is needed; service-level private connectivity or an app proxy with identity controls narrows the trust scope.

### Question 20. How do you handle a compromised instance role already used to open a firewall?

**Guidance:** Restrict IAM sessions/keys, inspect audit changes, close public exposure, isolate the workload safely, preserve evidence, and review all related permissions/data access. Simply deleting the rule is insufficient.

## 25. VPC/VNet and cloud network boundary checklist

- [ ] Scope of each AWS VPC, Azure VNet, GCP VPC, and resource region/zone is clearly identified.
- [ ] Every network/account/project/subscription has an owner and classification (production, staging, dev, shared, partner).
- [ ] CIDRs/subnets/secondary ranges follow IPAM with no uncontrolled overlap against on-prem, peering, or hybrid networks.
- [ ] Trust boundaries are mapped: public ingress, application, data, management, egress, and managed services.
- [ ] **Control plane** and **data plane** are separated, with least-privilege IAM/RBAC for modifying network resources.
- [ ] Effective routes are reviewed per source subnet/NIC/workload, covering local, Internet, NAT, peering, transit, and hybrid paths.
- [ ] Inventory exists for public IPs, public LBs, CDNs, API gateways, Functions, storage/database public endpoints, and alternate hosts.
- [ ] Backends cannot be reached around the WAF/LB, including via IPv6, debug ports, or legacy endpoints.
- [ ] SGs/NSGs/firewalls/NACLs are applied to the right attachments/targets; both inbound and outbound rules are inspected.
- [ ] Stateless AWS NACLs are verified for return paths/ephemeral ports; stateful SGs are not mistaken for application authentication.
- [ ] Azure NSG default rules, service tags, priorities, and subnet/NIC effective rules are reviewed.
- [ ] GCP implied rules, hierarchical firewall policies, target identities/tags, and LB health source ranges are verified.
- [ ] Allow matrix by source/destination/protocol/port and deny matrix for non-communicating zones are defined.
- [ ] Allow-all `0.0.0.0/0` or `::/0` is avoided on sensitive ports unless backed by approved risk acceptance and compensating controls.
- [ ] Workload EGRESS via NAT/firewall/proxy is restricted to required destinations/protocols with logging.
- [ ] IPv4 and IPv6 are evaluated independently: routes, listeners, SGs/NSGs/firewalls, DNS `A/AAAA`, egress, and return paths.
- [ ] Private DNS zones/links, resolver forwarding, peered/hybrid resolution, and split-horizon behavior are verified.
- [ ] Private Endpoint/PrivateLink/PSC or service endpoints fit the requirement and **do not replace** IAM/service authorization.
- [ ] Public access on managed services is disabled or restricted per features and policy; private subnets are not assumed to protect buckets/PaaS.
- [ ] Peering, transit/hub, route propagation, and non-transitive behavior are reviewed so Dev → Prod is not opened unintentionally.
- [ ] Hub firewalls/NVAs have return-path symmetry, HA, capacity, and explicit fail-open/fail-closed policies.
- [ ] Hybrid VPN/dedicated links have BGP prefix filtering, scoped routes, redundancy, and appropriate encryption.
- [ ] Kubernetes Pods/Nodes/Ingress, NetworkPolicy/CNI, workload identity, and service mesh mTLS are verified at actual enforcement points.
- [ ] Serverless VPC integration is not confused with private inbound; HTTP trigger/gateway authentication is evaluated separately.
- [ ] Metadata services/SSRF, instance profiles, and service accounts are hardened to reduce cloud credential theft risk.
- [ ] IAM/RBAC, org-level guardrails, and approvals restrict creating public IPs, broad firewalls, peering, routes, or disabling logs.
- [ ] IaC is reviewed via policy-as-code, with drift detection and effective configuration version inventory.
- [ ] Flow logs, control-plane audit, DNS, WAF/LB, IAM/app logs, and time correlation have appropriate access controls and retention.
- [ ] East–west traffic, unexpected egress, and public exposure are monitored—not just VM CPU/health.
- [ ] Positive and negative tests exist for flows that must be allowed and flows that **must be denied**.
- [ ] TLS/mTLS, application authentication/authorization, and resource IAM are enforced even on private networks.
- [ ] Playbooks exist for public exposure, route/peering bypass, network isolation, IAM compromise, and hybrid outages.
- [ ] Production changes follow staged rollout/rollback, SLO/availability monitoring, and test evidence.
- [ ] Periodic reviews check administrative privileges, unowned resources, and new cloud policies that could alter traffic paths.

**Key takeaway:** **A VPC/VNet is a vital construct for organizing and controlling cloud networks, yet the true security boundary lies in the combination of routes, firewalls, public/private endpoints, DNS, IAM, and service authorization.** Do not ask only "is the server in a private subnet?"—ask **who can create a path to it, who can alter that path, which enforcement points traffic crosses, how the service verifies identity, and what evidence proves forbidden paths are denied**. Only when these questions are verified through IaC, effective-route analysis, flow/audit logs, and properly scoped tests does cloud architecture truly shrink the blast radius of misconfigurations and compromises.
