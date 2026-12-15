# Network Segmentation Within a Cloud Account or Project: Design, Enforcement, and Verification

## 1. What is network segmentation in the cloud, and why is it needed?

**Network segmentation** is dividing a system into **connectivity zones with distinct policies** and allowing only necessary flows across zone boundaries. In the cloud, segmentation means more than creating multiple subnets: it spans **virtual networks, route tables, firewalls/security groups, workload identities, private endpoints, API gateways, Kubernetes NetworkPolicy, DNS, and cloud administrative permissions**.

Suppose an enterprise runs **one AWS account**, **one Google Cloud project**, or **one Azure subscription** containing:

- Public frontends handling user requests.
- APIs executing business logic and calling databases.
- Batch jobs processing sensitive data.
- Bastions or administrative access gateways.
- Shared monitoring, DNS, secrets managers, and platform services.

If every workload can reach every other workload on every port, a compromised frontend becomes a stepping stone to databases, admin hosts, and internal services. **The goal of segmentation** is reducing **blast radius**: even if one workload is compromised, attackers hit additional enforcement points when attempting lateral movement.

### 1.1. Questions segmentation must answer

1. **Who/which endpoint** may initiate a connection?
2. **To which target resource**, over which protocol/port?
3. **Under what context**: dev/prod environment, tenant, role, device posture?
4. **Over which path**: Internet, VPN, peering, private endpoint, service mesh?
5. **Who holds permission to edit the policy**, and through what workflow?
6. How do we prove a flow is **actually allowed or denied in practice**?

**Key point:** a security group blocking connections never replaces **application authentication/authorization**. Similarly, IAM permitting cloud API calls never automatically blocks TCP connections between two VMs.

### 1.2. Learning objectives

After this lesson, learners will be able to:

- Distinguish **account/project/subscription, VPC/VNet, subnet, workload, and application** boundaries.
- Design **north–south** and **east–west** segmentation within a single cloud administrative scope.
- Compare **AWS Security Groups/NACLs**, **Google Cloud VPC firewalls**, **Azure NSGs/ASGs**, and the role of routing.
- Enforce least privilege across **web → API → database**, **management**, **PaaS private endpoints**, and **Kubernetes** flows.
- Read telemetry, test reachability, and uncover **bypass paths and rule drift**.
- Plan a migration from flat networks to policy-enforced, observable zones.

## 2. Scope: an account or project is not an automatic network boundary

Providers use distinct administrative boundaries:

| Platform | Common admin unit | Common network unit | Misconception to avoid |
|---|---|---|---|
| **AWS** | Account (within an Organization if used) | VPC, subnet, security group, route table | One account can host **multiple VPCs**; resources **in the same VPC** are not isolated automatically |
| **Google Cloud** | Project (under organization/folder if used) | Global VPC network, regional subnets, VPC firewalls/policies | **Shared VPC** can place workloads in service projects sharing a host VPC; project != traffic boundary |
| **Azure** | Subscription / resource group (under tenant/management group) | VNet, subnet, NSG, route table, firewall | Subscriptions and resource groups are **admin boundaries**; network reachability depends on VNets, peering, routes, policies |

Therefore, **"within an account or project"** focuses on **segmenting workloads sharing one cloud admin domain**, while still tracking external reachability via **VPC peering, hubs/transit, VPN/ExpressRoute/Interconnect, PrivateLink, and public endpoints**.

### 2.1. Boundaries never to conflate

- **Account/project/subscription:** administrative permissions, billing, quotas, policies, and ownership.
- **VPC/VNet:** virtual network and routing config scope, not user identity proof.
- **Subnet:** addressing/attachment/route/ACL unit per cloud; **never creates deny-all automatically** between subnets.
- **Security group/NSG/firewall rule:** filters network flows by source, destination, and supported attributes.
- **Workload identity:** service account, IAM role, or process mTLS identity.
- **Application authorization:** which user, tenant, object, or action is allowed even after network connectivity succeeds.

Systems require **defense in depth** because each layer addresses a distinct risk.

## 3. North–south and east–west traffic

**North–south** typically denotes traffic entering or leaving the network perimeter of interest: Internet → public load balancer, corporate → cloud via VPN, or workload → SaaS. **East–west** denotes traffic between internal workloads and services, either inside the same VPC/VNet or across connected internal domains.

```mermaid
flowchart TB
    INTERNET["Internet / external clients"]
    EDGE["Public LB + WAF + API gateway"]
    WEB["Web tier"]
    API["API tier"]
    DB[("Database tier")]
    MGMT["Management / bastion"]
    EGRESS["Controlled egress"]
    EXT["Approved cloud / external services"]
    INTERNET -->|"North-south: HTTPS"| EDGE
    EDGE -->|"Approved ingress"| WEB
    WEB -->|"East-west: API HTTPS"| API
    API -->|"East-west: DB port"| DB
    API -->|"Egress policy"| EGRESS
    EGRESS --> EXT
    MGMT -. "Approved admin sessions" .-> API
    MGMT -. "Approved admin sessions" .-> DB
```

In the cloud, traffic **within the same VPC** rarely passes through a central firewall appliance. Security policies execute **distributed across NICs/VMs, subnets, workloads, or data planes**. Filtering only Internet ingress leaves **east–west traffic** overly exposed.

### 3.1. Two simultaneous requirements

- **Block unneeded paths:** web must not connect straight to DB; dev must not touch Production; user workloads must not reach management planes.
- **Never break essential infrastructure flows:** DNS, time sync, identity/token services, telemetry, update repos, secrets managers, health probes, and backups within verified scope.

A "deny all" rule only works once teams map **what traffic services genuinely require** and establish safe testing and rollback.

## 4. How segmentation differs from microsegmentation

| Level | Division unit | Example | Advantage | Limitation |
|---|---|---|---|---|
| **Network-level** | VPC/VNet and interconnects | Production VPC separate from lab VPC | Eliminates broad cross-network links | Many workloads still share one network |
| **Subnet/zone-level** | Web/app/data subnets, route tables/ACLs | DB subnet receives no Internet ingress | Clear logical topology | Separate subnets do not stop east–west automatically |
| **Workload-level** | Security groups, NSGs, tags, pod policies | Only API allowed on TCP/5432 to DB | Tight role-scoped filtering | Requires governing labels/tags/identities and drift |
| **Application-level** | mTLS peer identity, API AuthZ, DB roles | Only payments service can call charge endpoint | Protects closely at business level | Does not replace network DDoS or routing controls |
| **Data-level** | Tenant isolation, DB AuthZ, encryption | Per-tenant data row/object scoping | Limits damage even post-network entry | Demands rigorous app implementation and audits |

**Microsegmentation** focuses on **fine-grained workload/service policies** rather than coarse subnets alone. It requires no single proprietary appliance: cloud security groups, Kubernetes NetworkPolicy, service mesh authZ, and host firewalls work together.

### 4.1. Do not over-fragment subnets until unmanageable

Too many subnets, VPCs, or ownerless rules complicate routing, DNS, private endpoints, service discovery, and troubleshooting. Start from **business flows and trust zones**, then pick the **smallest practical enforcement point**.

## 5. Zone-based design and permitted flows

Reference model inside one cloud account/project:

| Zone | Typical workloads | Valid ingress | Valid egress | Blocked paths |
|---|---|---|---|---|
| **Public edge** | Public LB, WAF | Internet HTTPS per product | API/web tiers on defined ports | Direct DB and admin plane access |
| **Application** | Web/API, background jobs | Edge or authorized callers only | DB, cache, DNS, secrets, needed APIs | Direct public inbound, arbitrary admin |
| **Data** | DBs, caches, sensitive queues | Specific app/workload roles only | Approved replication/backups/telemetry | Direct Internet, direct web tier unless needed |
| **Management** | Bastions, PAM, admin tools | Authenticated VPN/bastion/identity-aware proxy | Admin ports to exact targets | Access from arbitrary client subnets |
| **Shared services** | DNS, registries, secrets, observability | Approved consumers | Necessary targets and upstreams | Acting as an unchecked bridge between zones |
| **Build/CI** | Runners, artifact services | Approved CI control plane | Approved artifacts and deploy APIs | Broad Production data-plane access |
| **Quarantine** | Suspected compromised hosts | Scoped SOC/forensic tools only | Minimal investigation targets | All routine lateral movement |

**This is an illustrative baseline**, not literal deployable firewall syntax. Verify flows needed for **health checks, LB source ranges, control-plane probes, monitoring, and replication** against live services.

### 5.1. Function-based connectivity matrix, beyond raw IPs

```text
SOURCE ROLE          DESTINATION ROLE      PROTOCOL     ACTION
public-edge          customer-api          TCP/8443     ALLOW
customer-api         order-database        TCP/5432     ALLOW
customer-api         internal-dns          UDP/TCP/53   ALLOW as required
approved-admin       admin-bastion         TCP/443      ALLOW
admin-bastion        approved-servers      admin port   ALLOW scoped
public-edge          order-database        ANY          DENY
developer-workload   prod-database         ANY          DENY
other-service        order-database        TCP/5432     DENY
```

`ANY DENY` states **final policy intent**; some cloud firewalls only offer allow rules with **implicit deny**, or enforce denies at another layer. Never copy this table verbatim across cloud syntaxes.

## 6. Reachability: same subnet differs from permission to connect

Connections succeed only when **every required condition** holds:

```text
Correct DNS / service discovery
    AND valid route / network path
    AND source-side policy permits egress
    AND destination-side policy permits ingress
    AND intermediate firewalls / LBs / policies permit
    AND workload / service is listening
    AND TLS / mTLS / API authentication succeeds
    AND application authorization permits the operation
```

This is a **general model**; not every cloud enforces every step separately. On stateful firewalls, return packets for an **accepted flow** usually require no reverse rule; on stateless filters, **both directions** must be permitted.

### 6.1. Why separate subnets alone fall short

- In AWS VPCs, **local routing** covers VPC prefixes automatically; two routed subnets communicate whenever filters permit.
- In Google Cloud VPCs, subnets within the same VPC route by default; **firewall policies** decide allowed flows.
- In Azure VNets, subnets connect over the fabric by default; without blocking NSGs, UDRs, or firewall rules, separating IPs **creates zero isolation**.

**IP addressing and routing establish topology; filtering and identity enforce authorization boundaries.**

### 6.2. A public IP does not prove a public service

A VM holding a public IP can still block all inbound traffic via SGs/NSGs/firewalls. Conversely, a VM **lacking a public IP** can still be reached over VPNs, peering, transit, compromised peers, or private proxies if policies are broad.

Never assess risk solely via a "public IP: yes/no" check.

## 7. AWS: VPCs, subnets, Security Groups, and NACLs

### 7.1. VPCs and subnets

An **Amazon VPC** is a regional virtual network. Subnets belong to a VPC and map to **one Availability Zone**, while route tables direct traffic. **Internet Gateways**, **NAT Gateways**, VPC endpoints, and Transit Gateway/peering links govern external reachability.

Within **one account**, you can share a single VPC across zones or split into multiple VPCs by environment/sensitivity—balancing **blast radius, IAM governance, quotas, routing, DNS, and shared services**.

### 7.2. Security Groups (SGs)

SGs provide **stateful** filtering attached to ENIs or supported resources:

- Support **allow rules only**—no explicit deny inside an SG itself.
- Can reference **another security group as source/destination** where supported by AWS, decoupling from churning instance IPs.
- Unmatched inbound traffic is dropped; outbound rules also need deliberate scoping.
- Return traffic for accepted flows benefits from **stateful tracking** rather than needing manual ephemeral rules like NACLs.
- Resources with multiple SGs receive the **union of allow rules**; one tight SG never overrides another permissive SG.

Illustrative intent:

```text
SG: api-service
  inbound:
    from sg:edge-tier tcp/8443
  outbound:
    to sg:database tcp/5432
    to approved internal services as required

SG: database
  inbound:
    from sg:api-service tcp/5432
  outbound:
    only documented required outbound flows
```

This is **illustrative policy**, not AWS CLI syntax. Always verify **cross-VPC/peering/transit SG reference support**, and never assume every managed endpoint supports SG references identically.

### 7.3. Network ACLs (NACLs)

**NACLs** enforce **stateless subnet-boundary filtering** in AWS:

- Support ordered numbered **allow and deny rules**.
- Separate inbound and outbound rules; being **stateless**, return traffic and **ephemeral ports** must be accounted for explicitly.
- Cannot replace workload-level SGs for service-identity grouping.
- Default NACLs and custom NACLs ship with **different defaults**; never blindly copy policies across subnets.

**Never add a NACL rule blocking all outbound traffic expecting HTTPS responses to keep working.** Account for statelessness and real OS ephemeral port ranges.

### 7.4. AWS Network Firewall, Gateway Load Balancer, and advanced controls

For **centralized L3–L7 inspection, FQDN filtering, or threat detection**, teams deploy **AWS Network Firewall** or middleboxes behind **Gateway Load Balancer**. The challenge is ensuring **traffic actually hits the checkpoint**: local intra-VPC or side paths easily bypass appliances.

To enforce inspection, engineer **routes, bidirectional symmetry, HA, scaling, and fail modes**. Dropping a firewall appliance into a VPC **does not mean east–west traffic crosses it automatically**.

## 8. Google Cloud: VPCs, firewall rules, tags, and service accounts

### 8.1. VPCs and projects

Google Cloud VPC networks span globally within a project while subnets are regional. A project can hold multiple VPCs. **Shared VPC** lets a host project share networks across service projects—so **project ownership never equals network isolation**.

### 8.2. VPC firewall rules and policies

Google Cloud provides **VPC firewall rules** and **network firewall policies** across supported scopes evaluating:

- **Ingress/egress** direction.
- **Source/destination ranges** and protocols/ports.
- **Target VMs** via supported selectors like network tags or service accounts depending on policy type.
- **Allow/deny**, priority, and organization/folder/network hierarchy.

Using **service account selectors** binds network rules to managed workload identities—though **not every GCP firewall policy type supports identical selectors**. Distinguish **network tags**, managed **secure tags**, and **IAM service accounts**; sharing the word "tag" does not give them equivalent authorization strength.

### 8.3. Default network vs. custom VPCs

Never assume GCP VPCs block east–west by default. The **`default` network** ships with sample internal/SSH/RDP/ICMP allow rules, while **custom VPCs** vary by baseline and org policies. Inspect active **firewall rules, effective policies, and Connectivity Tests** rather than relying on network names.

### 8.4. Service-identity policy example

```text
TARGET: instances running application workload
  ingress allow:
    from approved ingress targets, tcp/8443
  egress allow:
    to database subnet/service endpoint, tcp/5432

TARGET: database workloads
  ingress allow:
    from approved application identities/network source, tcp/5432
  default:
    deny other unapproved paths by effective policies
```

In GCP, inspect **policy evaluation order/priorities, implied rules, and org-level rules** carefully rather than drawing one deny-all rule assuming it beats everything else. When relying on service account selectors, lock down **permissions to attach/swap service accounts on VMs**—otherwise attackers attaching privileged identities bypass segmentation.

## 9. Azure: VNets, NSGs, ASGs, UDRs, and Azure Firewall

### 9.1. Virtual Networks and subnets

An **Azure Virtual Network (VNet)** structures address spaces and cloud links across multiple subnets; **VNet peering**, VPN/ExpressRoute, hub-spoke, and private endpoints expand reachability.

**Subscriptions and resource groups** organize administration, yet true reachability depends on **effective routes, NSG rules, Azure Firewall policies, and inter-VNet links**.

### 9.2. Network Security Groups (NSGs)

NSGs perform **stateful packet filtering** on subnets and/or NICs as supported:

- Rules specify **priority**, direction, source/destination, protocol/port, and allow/deny.
- Check **default security rules** alongside custom rules; broad rules using the `VirtualNetwork` service tag can unintentionally widen internal paths across connected topologies.
- When NSGs sit on both subnet and NIC, verify the **effective combined policy**, not each NSG alone.
- NSGs operate at the network layer and never prove API authentication.

### 9.3. Application Security Groups (ASGs)

**ASGs** group NICs by app role under supported scopes, keeping NSG rules cleaner than hardcoded IP lists. **ASGs are not IAM roles** and do not enforce business authorization.

### 9.4. User-Defined Routes and Azure Firewall

**User-Defined Routes (UDRs)** steer eligible traffic through an **NVA/Azure Firewall** or supported next hops. Always verify:

- **Effective routes** on affected NICs/subnets.
- Private endpoint, peering, or platform-network routing nuances.
- **Symmetric paths** when stateful inspection requires them.
- Azure Firewall policy/RBAC, SNAT/DNAT, DNS proxy, logging, and HA.

Placing Azure Firewall in a hub **never forces every VNet/subnet through it** unless routes match properly.

### 9.5. Quick comparison

| Goal | AWS | Google Cloud | Azure |
|---|---|---|---|
| Workload/VM filtering | SG | VPC firewall / target rules / policies | NSG / ASG |
| Platform subnet filtering | NACL | Policies targeting VMs/VPC traffic (no direct NACL equivalent) | Subnet-attached NSG |
| Explicit deny | NACL or firewall layer (not SG) | Deny rules in supported policies | NSG deny rules / Azure Firewall |
| Stateful vs. stateless | SG stateful; NACL stateless | Connection-tracked VPC firewalls per service | NSG stateful |
| Hub / inspection | Transit Gateway + Network Firewall/GWLB | Network Connectivity Center / hubs + firewalls/policies | Hub/spoke + UDR + Azure Firewall |
| Private service access | VPC endpoints / PrivateLink | Private Service Connect or service private options | Private Endpoint / Private Link |

This is an **educational orientation matrix**. Never assume **1:1 equivalence** in enforcement, selectors, flow state, AZ scope, or pricing across the three clouds. Design for exact target features and verify on real deployments.

## 10. Stateful, stateless, and return traffic

"Allow inbound API port" behaves very differently in stateful security groups vs. stateless NACLs. Understanding state tracking avoids over-permissive workarounds or accidental blocks.

```mermaid
sequenceDiagram
    participant API as Application VM
    participant FW as Stateful filter at DB
    participant DB as Database
    API->>FW: TCP SYN to DB:5432
    FW->>FW: Check ingress source/port
    FW->>DB: Forward permitted flow
    DB-->>FW: TCP response for existing flow
    FW-->>API: Stateful return traffic
```

**Stateful rules** permit return packets tied to approved sessions via connection tracking. **Stateless NACLs** require rules covering **both directions**, including **ephemeral source/destination ports** along the real path.

### 10.1. "Stateful" never means authenticated user

A stateful firewall tracks L4 flow state without checking **API logins, tenant IDs, or DB `SELECT` permissions**. Permitted TCP/5432 flows still require DB authentication, TLS cert validation, and authorization.

### 10.2. Overly broad workaround trap

Never replace a targeted egress rule with `0.0.0.0/0:ALL` "just to ensure replies work" when the layer is already stateful. Verify **state tracking and return-path rules** before opening ports.

## 11. Subnets, route tables, NAT, and bypass paths

**Routing** governs where packets can travel; **filtering** governs whether arriving traffic is processed. Segmentation audits must examine both.

### 11.1. "Public subnet" and "private subnet" are not absolute security labels

- A "public subnet" routes toward an Internet Gateway or equivalent, yet a VM inside with zero public IP/allow rules still accepts no direct public inbound traffic.
- A "private subnet" often keeps outbound routes via NAT, private endpoints, or VPNs—and accepts **east–west connections** across the network.
- NAT handles address translation/connectivity, **not application firewalling** or target authorization.
- Direct peering/transit links can bypass inspection appliances unless routes explicitly steer flows through checkpoints.

### 11.2. Controlling actual data paths

For every sensitive flow:

1. Inspect **source subnet/NIC routes**.
2. Inspect next hops, appliances, peering, endpoints, and destination routes.
3. Inspect firewalls **at every hop** plus return paths.
4. Check whether DNS resolves to a public endpoint contrary to policy.
5. Verify IPv6 paths enforce parity with IPv4 policies.
6. Test reachability using **real workload identities and networks**.

**Never stop at cloud console diagrams**: prove policies via **effective configurations and authorized live tests**.

## 12. Identity-aware segmentation and Zero Trust in the cloud

IP/subnet filtering trims reachability, yet cloud workloads churn constantly: autoscaling VMs, rescheduled Pods, serverless workers, managed services, and private endpoints rotate IPs dynamically.

Combine with identity controls:

- **AWS IAM roles/instance profiles and service-linked roles** for cloud APIs, paired with SG references/policies for network reachability.
- **Google Cloud service accounts**, firewall target selectors where supported, and IAM/OIDC for managed APIs.
- **Azure managed identities** for cloud assets, NSGs/ASGs/Firewall for network flows, and app IAM/Entra ID for auth.
- **mTLS workload identities** (e.g., SPIFFE IDs) inside service meshes/gateways where appropriate.
- **Application RBAC/ABAC** governing users, services, tenants, and operations.

### 12.1. Identity across layers

| Identity | What it proves | What it does not prove alone |
|---|---|---|
| IP or subnet | Network location at a time/scope | User or service principal |
| SG/NSG/tag/ASG membership | Resource belongs to a network policy group | User identity on individual requests |
| Cloud IAM role / service account | Authority to call cloud APIs with valid creds | Whether TCP flows to DB are blocked |
| mTLS certificate / workload ID | Peer holds verified cryptographic credential | Arbitrary business action rights |
| User SSO/MFA | User authenticated per assurance policy | Unlimited resource access in app |
| Application authorization | Principal holds rights on object/action | Network DDoS or L3/L4 packet filtering |

**Zero Trust** in the cloud refuses to grant trust merely for "being inside the VPC". Network segmentation **shrinks blast radius**, while identity and app authorization control **who and what may act**.

### 12.2. Permissions to edit identities are also boundaries

If developers can freely swap **instance roles, service accounts, tags, SG attachments, Kubernetes labels, or NSGs/routes** without approvals, they can bypass tight initial rules.

Govern **control-plane RBAC/IAM, IaC pipelines, approvals, audit logs, and drift detection** alongside data-plane filtering.

## 13. Verifiable three-tier web → app → data design

Single VPC/VNet reference pattern:

```mermaid
flowchart LR
    I["Internet"] --> WAF["WAF + HTTPS LB"]
    WAF -->|"HTTPS 443/8443"| API["Application tier"]
    API -->|"TCP 5432 + TLS"| DB[("Managed database")]
    API -->|"Approved endpoint"| SEC["Secrets manager / KMS"]
    OBS["Observability"] -. "Read-only telemetry paths" .-> API
    OBS -. "Approved telemetry" .-> DB
    I -. "DENY direct" .-> DB
    WAF -. "DENY DB" .-> DB
```

**Recommended rules:**

1. Databases have **no public inbound path** per architecture.
2. Database ingress accepts **only the application workload group** on exact ports—not the whole VPC CIDR.
3. Web/API ingress accepts only trusted LBs/gateways with TLS identity checks.
4. App egress allows only DB, secrets, identity, DNS/telemetry, and documented targets.
5. Admin access uses **controlled bastions/PAM/identity-aware proxies**, never subnet-wide SSH/RDP.
6. DB accounts/roles enforce least-privilege schemas and actions per workload.
7. Telemetry captures **accepted/rejected flows and app audits**, beyond ALB access logs alone.

### 13.1. Conceptual YAML policy example

```yaml
# Policy specification model, NOT native cloud provider syntax.
environment: production
default_cross_zone: deny
zones:
  edge: [public-load-balancer, waf]
  application: [customer-api, order-worker]
  data: [orders-db]
  management: [admin-bastion]
allowed_flows:
  - source: public-load-balancer
    destination: customer-api
    protocol: tcp
    port: 8443
    tls_required: true
  - source: customer-api
    destination: orders-db
    protocol: tcp
    port: 5432
    tls_required: true
  - source: admin-bastion
    destination: approved-management-targets
    protocol: tcp
    port: policy-defined
    requires_approval: true
exceptions:
  owner_required: true
  expires_at_required: true
  audit_required: true
```

This specification matters only when paired with a **translator into native rules** and verified across **routes + SGs/NSGs/firewalls + identity + managed-service settings**.

## 14. Segmenting dev, staging, and production in one account/project

Budgets or legacy history sometimes keep multiple environments in one account/project. Reduce risk by:

- Deploying **separate VPCs/VNets**, or strictly bounded groups/subnets/rules.
- Never sharing one broad **default security group/NSG** across environments.
- Isolating **IAM roles/service accounts, secrets, artifact registries, and credentials**.
- Blocking **dev → production database** paths at both network and app layers.
- Separating peering, shared services, DNS, and CI/CD deploy credentials.
- Requiring owners/expirations on exceptions and using policy-as-code against drift.

### 14.1. Crucial limitation

When dev and Production share **one account/project**, anyone with **broad control-plane admin** can edit routes, SGs, or role attachments to defeat segmentation. High-sensitivity workloads should consider **separate AWS accounts, GCP projects, or Azure subscriptions/management scopes** rather than expecting intra-account microsegmentation to contain admin privilege risks.

**Intra-account network segmentation helps significantly yet never replaces account/governance isolation when required by the threat model.**

## 15. Multi-tenant workloads: isolating tenants across layers

SaaS platforms often co-locate multiple tenants inside one VPC or Kubernetes cluster. Network segmentation can separate:

- Shared ingresses/frontends.
- Per-tenant or per-tier compute pools.
- Sensitive datastores, caches, queues.
- Management planes and telemetry.

Yet **tenant isolation never stops at IP/network checks**. When tenants share one API service, firewalls cannot distinguish Tenant A from Tenant B inside SQL queries.

### 15.1. Models

| Model | Network segmentation | App/data isolation | Ops cost |
|---|---|---|---|
| Shared service | Shared API tier, split data permissions | Strict tenant-aware AuthZ mandatory | Lower; demands strict object-access testing |
| Per-tenant namespace | Kubernetes policies isolate Pods | Namespaces aren't absolute boundaries; RBAC/AuthZ still required | Medium |
| Per-tenant VPC/VNet | Stronger network perimeter | Still needs per-tenant identity and DB rights | Higher |
| Per-tenant account/project/subscription | Strongest control-plane separation | Still needs sound app/security controls | Highest depending on automation |

**No single model fits every SaaS.** Decide based on data sensitivity, compliance, tenant counts, automation maturity, ops complexity, and incident containment needs.

### 15.2. Preventing cross-tenant access

Every request must validate **principal → tenant → object/action**, with workloads holding scoped roles and secrets. Network rules constrain **service-to-service** calls without fixing BOLA/IDOR or missing SQL `WHERE tenant_id` checks.

## 16. Shared services and the risk of becoming a bridge between zones

DNS resolvers, bastions, patch repos, log collectors, CI/CD agents, secrets managers, container registries, and monitoring serve multiple zones. They are **essential** yet easily turn into **lateral-movement bridges**.

### 16.1. Example

```text
dev-workload ───> shared-service ───> prod-database
      direct path blocked         indirect path exists
```

If `shared-service` holds broad credentials or wide network access, blocking direct dev→prod **is insufficient**. Enforce:

- Separate **service accounts/roles** per environment.
- Restrict shared-service outbound access strictly to needed targets.
- Use proxies/gateways enforcing **application authorization and auditing**, not raw TCP tunnels.
- Lock down operator rights on shared services so they cannot act as universal SSH jump boxes.
- Ensure logs correlate **source principals, service identities, and destinations**.

### 16.2. A bastion is not an unrestricted admin tunnel

Bastions/PAM centralize identity-aware access, yet must constrain **who logs in, which targets, which ports, session length, MFA, session recording/audits, and break-glass workflows**. Never treat "came through the bastion" as reason to open every DB port.

## 17. Managed services and private endpoints: PaaS belongs inside segmentation

Managed databases, object storage, queues, and secrets managers expose **public endpoints, private endpoints, or custom integration modes** differing by service and cloud.

| Platform | Relevant mechanisms | Verify |
|---|---|---|
| AWS | Interface VPC endpoints/PrivateLink, gateway endpoints for supported services, endpoint policies | Endpoint routes/SGs, endpoint policies, resource/IAM policies (varies by service) |
| Google Cloud | Private Service Connect, Private Services Access/private IP, service-specific controls | Producer/consumer bindings, DNS, firewalls/VPC-SC/IAM per service |
| Azure | Private Endpoint/Private Link, service endpoints where fitting | Private DNS, NSG/UDR policies, service firewalls, public network access settings |

**Private connectivity does not mean public access is disabled.** Inspect **service-level public exposure**, authorized networks, identity policies, and live routing.

### 17.1. DNS is part of segmentation

Clients use the same hostname yet receive a **private IP via private DNS zones/endpoints**. When DNS breaks:

- Apps fall back to **public endpoints** instead of private endpoints.
- Firewalls block private paths while public egress stays open.
- TLS hostname/SNI mismatches trigger if callers fall back to raw IPs or stale CNAMEs.
- Clusters running multiple DNS resolvers observe inconsistent answers.

Test **hostnames, DNS responses, routes, and TLS certificate validation** straight from consumer workloads.

### 17.2. Data exfiltration through allowed services

Allowing egress to a cloud storage provider does not mean every bucket/container in that cloud is trustworthy. Curb exfiltration using **endpoint/resource policies, IAM, org constraints, target restrictions, data classification, and alerts** per provider capabilities.

"Destination is the cloud storage API" is merely a network observation; **validating exact corporate buckets and authorized principals** happens at identity and resource layers.

## 18. Service perimeters, identity, and management API paths

Never conflate **cloud control-plane APIs** with VM-to-VM network flows:

- IAM lets a principal **create security groups, edit firewalls, bind public IPs, or alter routes** per permissions.
- Network firewalls filter **workload data-plane flows**, not all management API calls.
- Service perimeters (restricting access to select managed APIs) have specific scopes and **do not automatically stop packet flows between arbitrary VMs**.

### 18.1. Data plane vs. control plane

```mermaid
flowchart TB
    OP["Operator / CI pipeline"]
    CP["Cloud IAM + network control plane"]
    NET["VPC/VNet routes + security policies"]
    W1["Web workload"]
    W2["Database workload"]
    OP -->|"Authorized changes, audit"| CP
    CP -->|"Deploy policy"| NET
    W1 -->|"Data-plane flow"| NET
    NET -->|"Allow/deny actual connection"| W2
```

An attacker with policy-edit rights can **loosen rules right before connecting**. Protect both planes via:

1. Phishing-resistant MFA/SSO for administrators.
2. Least-privilege IAM and separation of duties.
3. Approvals and policy-as-code for network edits.
4. Organization-level guardrails where supported.
5. Audit logs for **all route, firewall, identity-assignment, and public-access edits**.
6. Automated alerts and **drift detection** against baseline.

## 19. Kubernetes: `NetworkPolicy` inside cloud clusters

Even when worker VMs sit behind cloud SGs/firewalls, **Pods** inside a cluster communicate over the cluster network. Without **enforced `NetworkPolicy`** or compensating layers, pod-to-pod reachability can be far wider than operators realize.

**Kubernetes `NetworkPolicy`** defines permitted **ingress/egress** for **selected Pods**. It never replaces VPC/VNet firewalls, Kubernetes RBAC, service-account authorization, or mTLS.

### 19.1. Conditions that must hold

- The cluster runs a **CNI/dataplane enforcing `NetworkPolicy`**; the API server accepts YAML even when the network plugin ignores enforcement.
- Policies select Pods via **namespaces, labels, and selectors**—govern **who can edit labels, Pods, and `NetworkPolicy` objects**.
- **`NetworkPolicy` allowances are additive.** A restrictive policy **never overrides** traffic already allowed by another policy for the same Pod and direction.
- Pods become isolated per **`policyTypes`**; default-deny requires explicit isolation rules.
- Special paths—**`hostNetwork`, host services, node-local DNS, service meshes/sidecars, or cloud-specific modes**—require CNI- and cloud-specific verification.

### 19.2. Example: default deny in Production namespace

```yaml
# Validate in lab/staging before applying to Production.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy **matches every Pod in `prod`**, permitting zero ingress/egress **absent additional allow policies**. Any other `NetworkPolicy` permitting flows **still adds onto it**.

**Never apply blindly to production without an inventory**: blocking egress can break DNS, DB connections, IdP/secrets calls, telemetry, and readiness probes.

### 19.3. Example: allow API only from gateway and egress only to DB/DNS

```yaml
# Assumes gateway and DB Pods reside in namespace prod,
# with matching real labels on live objects.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-api-policy
  namespace: prod
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8443
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: payments-db
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Behavior:

1. Pods with `app=payments-api` accept TCP/8443 strictly from Pods with `app=ingress-gateway` **in the same namespace**.
2. The API can egress to Pods with `app=payments-db` in the same namespace on TCP/5432.
3. The API can send DNS to Pods in `kube-system` labeled `k8s-app=kube-dns` (assuming those labels match reality).
4. Combining **`namespaceSelector` + `podSelector` in a single list item** acts as logical **AND**; splitting them into two separate `- to:` list items turns them into **OR** and dangerously widens scope.
5. Gateway, DB, and DNS Pods need **their own ingress/egress policies** once namespace isolation is active.

**Warning:** not every cluster labels CoreDNS `k8s-app=kube-dns`, nor does all DNS travel directly to CoreDNS Pods—Service IP translation, node-local DNS, and private DNS resolvers may require adjusted rules. Match your **real topology and test from Pods**.

### 19.4. Risk of self-asserted labels

If an actor can launch a Pod labeled `app=ingress-gateway` inside `prod`, label-only policies trust that Pod automatically. Lock down **Kubernetes RBAC, admission controls, namespace ownership, workload identities, and GitOps reviews**.

**Label-based `NetworkPolicy` is a network control**, not cryptographic proof that a Pod runs signed, approved software.

### 19.5. Things never to assume

- Standard `NetworkPolicy` lacks native **FQDN egress allowlists**; FQDN enforcement depends on specific CNIs or extensions.
- IP-based `ipBlock` rules behave unpredictably across **Service NAT/dataplane translation hops**.
- `NetworkPolicy` never governs **cloud IAM rights**, Kubernetes API permissions, or app-level user authZ.
- A namespace alone **is not a complete security boundary** across shared nodes, host privileges, or permissive policies.
- Locking down Pod-to-Pod paths must account for **DNS, logging, admission webhooks, mesh gateways, and operator controllers**.

## 20. Containers, serverless, and autoscaling: IPs churn while roles stay stable

In cloud estates, VMs/Pods scale dynamically, serverless runs on managed infra, and service endpoints rotate.

### 20.1. Bind policies to workload groups instead of static IP lists where supported

- EC2: SGs scoped to workload roles/attachments.
- GCE: firewall policies targeting tags/service accounts where supported.
- Azure VM/NIC: NSGs/ASGs or equivalent policy groups.
- Kubernetes: `NetworkPolicy` via namespace/pod labels backed by admission/RBAC.
- Service mesh: mTLS identities and workload authorization.

Remember **group membership also requires governance**. Editing a label, tag, or role alters reachability if permissions are too loose.

### 20.2. Serverless and managed compute

For cloud functions, managed containers, and serverless services, distinguish:

- **Ingress control:** invoked publicly, behind an LB, or via private/identity-aware endpoints?
- **Outbound integration:** connected to VPC/VNet via connectors, direct VPC routing, or provider-managed paths?
- **Egress source:** which source IP reaches DBs/firewalls—is NAT applied?
- **Identity:** which service account/managed identity/IAM role accesses cloud services?
- **Network isolation limits:** does the platform match VM firewall semantics?

Never assume a serverless function **inside a project** traverses your private VPC automatically, or that enabling VPC integration steers all Internet calls through internal inspection.

### 20.3. Health checks and managed load balancers

LBs and managed services probe from **dedicated platform ranges or control-plane sources**. When tightening ingress, verify exact documented probe requirements per provider/product/region—never open `any` just because health checks initially fail.

## 21. IPv4, IPv6, and cloud metadata endpoints

### 21.1. Dual-stack segmentation

Blocking `0.0.0.0/0` in IPv4 **never blocks `::/0` in IPv6**. Across clouds, IPv6 uses independent routes, gateways, and translation defaults.

Checklist:

1. Inventory IPv4/IPv6 addresses, subnet prefixes, and DNS A/AAAA records.
2. Verify **inbound and outbound rules** across both address families.
3. Inspect effective routes and Internet/egress gateway support.
4. Check dual-stack configuration on load balancers and managed endpoints.
5. Test connectivity from IPv6-only/dual-stack clients where in scope.
6. Monitor flow logs across both IPv4 and IPv6.

**Never declare a workload private just because IPv4 ingress is locked** while an open IPv6 path exists.

### 21.2. Metadata services and SSRF

Most clouds expose an **instance/platform metadata service**, often via link-local addresses and custom hardening protocols. Through an **SSRF** flaw, hitting the metadata endpoint can expose **workload credentials or metadata** depending on hardening.

Mitigate:

- Grant workloads **minimal IAM roles/managed identities**.
- Enforce provider metadata hardening (e.g., session-token / hop-limit protections like IMDSv2).
- Apply host/sidecar/egress controls **where supported effectively along the metadata path**.
- Stop SSRF in application code: validate URLs, block redirects, resolve DNS safely, and verify destination IPs.
- Never assume a generic VPC firewall filters **link-local metadata calls**; verify host-local paths specifically.

### 21.3. Link-local and private addresses do not mean safe

**Link-local** ranges serve metadata, DNS, and platform control functions; RFC 1918 private ranges may come from peered/transit networks. Express policies by **exact service identity and needed destinations**, never blanket-allowing all RFC 1918 or link-local ranges simply because they aren't public Internet.

## 22. Shared VPC/VNet, hub-and-spoke, and inter-project links

Even when scoping **within one account or project**, enterprises commonly attach:

- **AWS Transit Gateway, VPC peering, PrivateLink**, or VPNs.
- **Google Cloud Shared VPC, VPC Peering, Network Connectivity Center, Cloud VPN/Interconnect**.
- **Azure VNet peering, Virtual WAN, VPN Gateway, ExpressRoute, Private Link**.

Any of these introduces routes from external networks. Audit matching **SGs/NSGs/firewalls and IAM trust relationships**.

### 22.1. Hub-and-spoke

```mermaid
flowchart TB
    CORP["On-prem / remote users"]
    HUB["Hub: firewall, inspection, shared DNS"]
    DEV["Spoke: Development"]
    APP["Spoke: Production App"]
    DATA["Spoke: Sensitive Data"]
    CORP --> HUB
    HUB -->|"Approved dev flows"| DEV
    HUB -->|"Approved app flows"| APP
    HUB -->|"Scoped access"| DATA
    DEV -. "No direct dev-to-data path" .-> DATA
    APP -->|"Only required DB ports"| DATA
```

**Never assume** all dev→data traffic passes through the hub just because the architecture shows hub-and-spoke. Direct peering, shared endpoints, or misconfigured route propagation can **bypass inspection**.

### 22.2. Transit routing does not replace authorization

A hub firewall permitting TCP/443 from an app spoke to a secrets service still requires:

- Validating TLS server certificates / mTLS as required.
- IAM/role/resource policies scoped to exact secrets.
- Endpoint/service access audits.
- Preventing dev callers from fetching Production secrets across a shared NAT IP.

### 22.3. Shared administrative domains

When multiple projects share a network, define **who owns firewall rules**, who creates subnets/endpoints, who manages labels, and who views logs. Ambiguous ownership lets **an edit in one project open paths into another**.

## 23. Egress segmentation: protect outbound paths too

Blocking inbound DB traffic while letting workloads use **unrestricted egress `0.0.0.0/0:ALL` / `::/0:ALL`** leaves exfiltration and C2 channels wide open post-compromise.

### 23.1. Egress categories

| Egress class | Examples | Applicable controls |
|---|---|---|
| **Internet web/SaaS** | OS packages, external APIs | Egress proxies/SWGs, FQDN/IP rules, TLS/domain checks, rate limits |
| **Managed cloud APIs** | Object storage, KMS, secrets | Private endpoints where fitting, IAM/resource/endpoint policies |
| **Internal services** | API → DB/cache/queue | Workload SGs/firewalls, mTLS, per-service AuthZ |
| **DNS** | Workloads → approved resolvers | Resolver locks, query logging, DNS filtering |
| **Telemetry** | Workloads → log/metric collectors | Dedicated sinks, scoped roles, block reverse admin paths |
| **Administration** | Bastion → instance | PAM/MFA, just-in-time policies, session audits |

### 23.2. FQDN allowlists are not immutable targets

Domains rotate IPs, sit behind CDNs, CNAME/redirect, and evolve. IP-only firewalls cannot always enforce **true FQDN or URL-path policies**; solutions must account for protocols, DNS sync, TLS SNI/ECH, proxies, and real target IPs.

**Never treat a client-supplied DNS suffix or SNI** as permission to access every resource on a service. Protect sensitive data by pairing destination rules with **application-level identity and resource policies**.

### 23.3. Minimal egress rollout plan

1. Measure valid outbound traffic over a representative baseline window.
2. Group dependencies by service owner and business function.
3. Shift managed cloud APIs to private endpoints where supported and appropriate.
4. Restrict egress strictly to approved destinations, DNS/resolvers, and monitoring.
5. Verify package updates, CA CRL/OCSP, and token refreshes without direct Internet access.
6. Maintain change workflows for provider IP shifts or new approved domains.

**Egress locking means more than "Internet blocked"**; verify no leaks exist via NAT, VPNs, peering, secondary NICs, proxies, or cloud API credentials.

## 24. Infrastructure as Code and policy-as-code

Cloud segmentation often spans hundreds or thousands of rules. Console edits without review breed **shadow rules, orphaned SGs, forgotten exceptions, and policy drift**.

### 24.1. Change governance model

- Every rule needs an **owner, business reason, source/destination, protocol/port, environment, and expiration** if temporary.
- Manage infrastructure via **Terraform/CloudFormation/Bicep/Deployment Manager or equivalent IaC**.
- Enforce deploy RBAC and **plan/diff reviews** pre-apply.
- Run **policy-as-code** flagging Internet-open admin ports, public DBs, wide-open egress, and ownerless rules.
- Gate Production changes on **approvals** and immutable audit logs.
- Maintain tested **rollback procedures**, not blind text reverts.

### 24.2. AWS Terraform example: permitting only API SG to reach DB SG

```hcl
# Illustrative snippet assuming both SGs already exist
# in a topology supporting AWS SG references.
# Not a complete Terraform module.

resource "aws_vpc_security_group_ingress_rule" "db_from_api" {
  security_group_id            = aws_security_group.db.id
  referenced_security_group_id = aws_security_group.api.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "DB access from approved API workload SG"
}

resource "aws_vpc_security_group_egress_rule" "api_to_db" {
  security_group_id            = aws_security_group.api.id
  referenced_security_group_id = aws_security_group.db.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "API egress to DB only on required port"
}
```

**Limitations of this snippet:**

- Adds **only two allow rules**, saying nothing about other rules, SG memberships, routes, or wide default egress. Always inspect **complete effective SG rules** and attachments.
- SG reference behavior varies across accounts/VPCs/regions; verify exact provider support.
- Omits SG definitions, providers, subnets, inputs, policy checks, and telemetry.
- Never `terraform apply` to Production blindly; require **plan review and owner approval**.
- TLS and database authentication remain mandatory once TCP/5432 opens.

### 24.3. Policy drift

An admin adds a "temporary allow all" in the console during an outage and forgets it. IaC pipelines miss drift unless **continuous drift detection** and strict governance run.

Audit regularly:

- Firewall rules created outside IaC.
- Console/API rule-editing privileges.
- Unreviewed public IPs, load balancers, and endpoints.
- Altered SG/NSG attachments.
- Newly added routes and peerings.
- Deleted or widened Kubernetes `NetworkPolicy` objects.
- Expired exceptions still active.

## 25. Verifying reachability via graphs and path modeling

Pretty diagrams aren't enough. Model topology as a **directed graph**:

```text
Nodes: edge, app, db, bastion, telemetry, cloud-endpoint
Edges: feasible flows after routing + firewall evaluation
Edge metadata: protocol, destination port, policy owner, identity

Expected:
  edge -> app       allow tcp/8443
  app  -> db        allow tcp/5432
  app  -> telemetry allow approved-port
  bastion -> db     allow approved-admin workflow

Forbidden:
  edge -> db        deny any
  dev  -> db        deny any
  Internet -> db    deny any
```

### 25.1. Direct reachability vs. transitive mediation

If `dev → shared-proxy` and `shared-proxy → prod-db` both exist, graphs cannot claim **dev has zero paths to DB**. Evaluate whether `shared-proxy` permits forwarding/tunneling and enforces proper **AuthZ**.

**Direct L3 routes** differ from **indirect actions via an intermediary service**. Threat models must evaluate:

- Direct TCP/UDP reachability.
- HTTP/gRPC proxying, `CONNECT`, tunnels.
- Cloud API credentials and managed-service rights.
- Kubernetes API permissions and `port-forward` where in scope.
- SSRF/open proxies and service-account impersonation.

### 25.2. Reachability analyzers do not replace live tests

Cloud path analyzers trace routes and rules accurately on static configs, yet miss **app state, service identities, live listeners, managed-service AuthZ, and runtime TLS**. Combine **static/effective-policy analysis + live authorized tests + telemetry** for high confidence.

## 26. Read-only configuration inspection

Commands below perform **read-only inventory** across authorized accounts/projects/subscriptions. Never leak private keys, tokens, secrets, or corporate network topologies into public channels.

### 26.1. AWS CLI

```bash
# Use authorized region and profile per internal policy.
aws ec2 describe-vpcs --region us-east-1
aws ec2 describe-subnets --region us-east-1
aws ec2 describe-route-tables --region us-east-1
aws ec2 describe-security-groups --region us-east-1
aws ec2 describe-network-acls --region us-east-1
aws ec2 describe-vpc-endpoints --region us-east-1
```

None of these alter resources. Filter lengthy outputs via `--query` and `--filters` for your CLI version. **Listing SGs never reveals which SGs protect which NICs** without cross-checking active attachments and effective topology.

### 26.2. Google Cloud CLI

```bash
# Substitute your authorized PROJECT_ID; never target unauthorized projects.
gcloud compute networks list --project PROJECT_ID
gcloud compute networks subnets list --project PROJECT_ID
gcloud compute firewall-rules list --project PROJECT_ID
gcloud compute instances list --project PROJECT_ID
```

On GCP, also inspect **hierarchical/global/regional/network firewall policies** if used, not merely project-level VPC firewall rules. Policies at org/folder tiers require specific read rights and commands.

### 26.3. Azure CLI

```bash
# Run strictly inside approved resource groups and subscriptions.
az network vnet list --resource-group example-rg --output table
az network nsg list --resource-group example-rg --output table
az network route-table list --resource-group example-rg --output table
az network private-endpoint list --resource-group example-rg --output table
```

Cross-check **effective security rules and routes** on real NICs/subnets, default rules, and Azure Firewall / Virtual Network Manager policies if deployed.

### 26.4. Kubernetes read-only

```bash
# Run strictly against authorized clusters/contexts.
kubectl get networkpolicy --all-namespaces
kubectl describe networkpolicy -n prod
kubectl get pods -n prod --show-labels
kubectl get namespaces --show-labels
```

**Absence of `NetworkPolicy` objects does not prove a network is secure or insecure**—VPC firewalls, CNI rules, and meshes also participate. Conversely, listing `NetworkPolicy` objects **never proves the dataplane enforces them** on live flows.

### 26.5. Read-only does not mean non-sensitive

Network topologies, SGs, internal DNS, and Pod labels are sensitive data. Store outputs inside **access-controlled SIEMs/CMDBs/tickets**, redacting project IDs, IPs, names, and keys when sharing externally.

## 27. Telemetry: flow logs, firewall logs, and application traces

**Flow logs** provide traffic metadata where supported: endpoints, ports, protocols, directions, byte/packet counts, and accept/reject statuses per log type.

| Source | Helps answer | Limitations |
|---|---|---|
| **AWS VPC Flow Logs** | Flows at VPC/subnet/ENI scopes per collection config | No HTTP bodies; aggregation and capture limits apply |
| **Google Cloud VPC Flow Logs** | VM/network flow metadata per sampling/aggregation config | Never guarantees every packet; sampling and permissions affect counts |
| **Google Cloud Firewall Rules Logging** | Events hitting enabled rule logging per product | Must explicitly enable per rule; not all denies logged automatically |
| **Azure VNet flow logs / Firewall diagnostics** | Connectivity and policy decisions per service/tier | Verify availability, log lifecycle, and capture points |
| **Cloud LB / WAF logs** | HTTP requests, hosts/paths, statuses, WAF verdicts | Covers only traffic traversing that LB/WAF, missing direct bypasses |
| **Kubernetes CNI / mesh telemetry** | Pod/namespace/service identities and verdicts where supported | Depends on CNI plugin, labels, and sampling |
| **Application / DB audits** | Principal/action/tenant/object and outcome | Does not replace network reachability logs |
| **Cloud audit / control-plane logs** | Who edited routes, firewalls, SGs, endpoints, IAM | Not packet/flow logs |

### 27.1. Correlation requires more than an IP

An enriched correlation record may resemble:

```json
{
  "timestamp_utc": "2026-11-28T08:30:00Z",
  "cloud": "illustrative",
  "account_or_project": "example-scope",
  "source_workload": "customer-api",
  "source_private_ip": "10.20.1.14",
  "destination_workload": "orders-db",
  "destination_private_ip": "10.30.2.9",
  "protocol": "tcp",
  "destination_port": 5432,
  "network_policy_id": "prod-app-to-db",
  "policy_verdict": "allow",
  "flow_id": "flow-demo-001",
  "application_principal": "workload-payments-api",
  "source": "illustrative-correlation-event"
}
```

This is an **illustrative merged schema**, not raw output from one cloud vendor. Application-layer principals **do not appear automatically** in raw flow logs; join via **timestamps, VM/NIC/Pod identities, session/request IDs, and app audits** where available.

### 27.2. Missing logs do not prove traffic was blocked

A flow can be absent because:

- Logging isn't enabled on that ENI, subnet, or firewall.
- Sampling/aggregation dropped or merged it.
- Traffic traversed an alternate path.
- Retention or ingestion pipelines failed.
- Packets dropped **upstream of the sensor**.

Proving a deny requires **authorized negative tests**, policy verdicts/effective rules, and confirming targets **received no connections** at that timestamp—not screenshotting an empty dashboard.

## 28. Test matrix: verifying both permitted and denied paths

| Test case | Expected | Evidence |
|---|---|---|
| Internet → public LB HTTPS | Allow per WAF/TLS policy | LB/WAF access logs + TLS checks |
| Internet → private DB port | Deny | Firewall/route verdict + zero DB sessions |
| Edge → API on allowed port | Allow | SG/NSG/firewall + app health |
| Edge → DB | Deny | Source-scoped test + DB flow logs |
| API → DB on 5432 | Allow with valid TLS/auth | Network + DB auth logs |
| API → DB on unused port | Deny | Policy verdict; zero listener/flow |
| Dev workload → Prod DB | Deny | Effective policy + controlled connectivity probe |
| Unauthorized app group → DB | Deny | SG/target/NSG rule match |
| Valid bastion → exact admin target | Allow post-MFA/approval | PAM/session + network logs |
| Bastion → out-of-scope target | Deny | Admin policy + firewall deny |
| Workload → approved private endpoint | Allow | Private DNS answer + service audit |
| Workload → matching public endpoint when banned | Deny | Egress policy + route check |
| Same subnet, differing workload roles | Only approved flows pass | Workload-level policy tests |
| IPv6 source → sensitive endpoint | Same denial rigor as IPv4 | IPv6 route + firewall logs |
| K8s API Pod → DB Pod | Allow on exact port | CNI policy + network/app logs |
| Unselected K8s Pod → DB Pod | Deny per policy | Pod-label mapping + policy verdict |
| K8s API Pod → DNS | Allow if policy/labels align | DNS resolution test |
| Serverless → private service | Uses approved VPC/connector | Endpoint and network traces |
| Workload lacks rights to edit SG/NSG | Control-plane deny | Cloud audit/IAM denial |
| Region/gateway failover | Rules stay tight | DR config diff + live probes |
| New VPC peering/transit link | Only approved routes/rules open | Reachability analysis |
| Direct-origin path skirting WAF | Denied or handled per policy | ACL/mTLS + negative tests |
| Unauthorized SG/NSG/tag edit | Caught/blocked per governance | Audit events + policy-as-code |
| DNS A/AAAA change | Allow/deny posture holds | DNS + route + TLS validation |

**Test strictly on authorized assets and identities.** "Connection failed" alone never proves segmentation works—DNS, listeners, TLS, or network faults look identical without inspecting policy verdicts.

### 28.1. Record expected/actual/result explicitly

```yaml
# Test evidence template, not provider configuration.
test_id: CLOUD-SEG-014-DB-ISOLATION
environment: authorized-staging
source_workload: web-tier
destination_workload: database-tier
protocol: tcp
port: 5432
expected:
  reachable: false
  business_action_executed: false
  documented_reason: explicit-policy-or-implicit-deny
evidence:
  - effective_network_policy_snapshot
  - connectivity_test_result
  - flow_or_firewall_verdict_if_available
  - db_connection_audit_if_available
result: pending_validation
review_owner: cloud-security
```

### 28.2. Do not mistake DNS errors for deny rules

Failing to resolve a hostname **does not verify network segmentation**. Verify exact endpoints and DNS first, then test network paths under valid authorization while preserving strict TLS hostname verification—never skip certificate checks "to speed up tests".

## 29. Migrating from flat networks to least-privilege segmentation

### Phase A — Inventory and dependency discovery

1. Catalog workloads, owners, environments, sensitivity, VPCs/VNets, subnets, routes, IAM roles, and public endpoints.
2. Gather **flow logs, app traces, DB audits, LB logs, and DNS queries** over a representative period.
3. Categorize flows: client ingress, app-to-app, DB, auth, telemetry, backups, maintenance.
4. Pay close attention to **cross-account/shared VPCs, peering/transit, dual-stack, and serverless**.
5. Map **direct and mediated** paths.

### Phase B — Policy design

Build a **connectivity matrix** specifying source role, destination role, protocol/port, identity, purpose, owner, and exception expiry. Separate:

- Mandatory rules.
- Temporary accepted rules with owners and deadlines.
- Unknown sources needing investigation.
- Unused rules slated for removal.

Never assume "zero traffic in 24 hours means unused": backups, DR drills, month-end batches, and incident jobs run infrequently.

### Phase C — Shadow/observe and canary

Where platforms support **observe-only modes** or reachability analyzers, gauge impact pre-enforcement. Test on **staging or canary subsets**, checking DNS, IdPs, secrets, telemetry, and health probes.

### Phase D — Enforce from lowest risk toward sensitive tiers

Practical sequence:

1. Close unnecessary public inbound exposure.
2. Narrow DB access from whole-VPC CIDRs to application roles.
3. Funnel admin paths through identity-aware bastions/PAM.
4. Tighten cross-environment paths.
5. Enforce egress restrictions around measured dependencies.
6. Layer container/mesh policies and managed-service endpoint constraints.

This sequence is **merely guidance**; adapt to your threat model and rollback readiness. Systems facing active exfiltration risk may prioritize egress first.

### Phase E — Operate and review

- Verify **effective policies and live connectivity** after every canary wave.
- Watch valid-traffic error rates and SLO budgets.
- Prepare **rule-scoped rollbacks** rather than reverting whole SGs to allow-all.
- Periodically review exceptions, tags, expired rules, and policy drift.
- Embed segmentation tests in CI/CD continuous verification where supported.

## 30. STRIDE threat modeling for intra-account/project segmentation

| STRIDE | Scenario | Precondition | Controls |
|---|---|---|---|
| **Spoofing** | Workload assumes unauthorized role/tag to enter sensitive zone | Broad tag-edit / identity-attach permissions | IAM/admission guardrails, workload attestation, audits |
| **Spoofing** | Attacker leverages trusted NAT/proxy source IP to beat allowlists | IP treated as user identity | mTLS/user AuthN, IAM/resource AuthZ, session logs |
| **Tampering** | SG/NSG/firewall widened manually | Weak change controls | IaC reviews, separation of duties, drift detection |
| **Tampering** | New route bypasses central east–west firewall | Path checks ignore topology | Effective route audits, route guardrails, tests |
| **Repudiation** | Cannot tie DB connection to creating workload | Flow logs lack identity/time precision | ENI/Pod/session correlation and DB audits |
| **Information Disclosure** | Compromised app reads another service's DB | Whole-VPC ingress or shared creds | Per-role SGs/NSGs, DB IAM, mTLS, object AuthZ |
| **Information Disclosure** | Workload abuses allowed storage endpoint to exfiltrate | Missing resource destination policy | Endpoint policies, IAM, org limits, DLP |
| **Denial of Service** | Default deny breaks DNS, health checks, or backups | Missing dependency inventory | Staging, canaries, test matrix, rollbacks |
| **Denial of Service** | Central firewall saturates | Single non-HA chokepoint forced for all flows | HA/capacity/SLO planning and flow monitoring |
| **Elevation of Privilege** | Dev edits Production SG or route | Broad control-plane RBAC | Project/account splits, least-privilege IAM, approvals |
| **Elevation of Privilege** | K8s Pod spoofs gateway label | Unprotected Pod labels | RBAC/admission, workload identities, mesh AuthZ |

### 30.1. Assets and trust boundaries

**Assets:** Production data, secrets, network policies, IAM roles, private endpoints, workload credentials, DNS, managed service accounts, audit logs, and service availability.

**Trust boundaries:** Internet → edge; edge → app; app → data; workload → cloud APIs; namespace → namespace; dev → prod; shared services → sensitive zones; operator/CI → control plane.

**Core assumption:** an attacker may already control one legitimate workload; segmentation must **curb every extra connection that host can abuse**, not just block Internet ingress.

## 31. Case study: compromised frontend inside a single cloud project

### 31.1. Hypothetical context

A dev team runs **one cloud project** containing frontend VMs, backend API, database, monitoring, and staging jobs:

- Single VPC with CIDR-split subnets.
- Firewall rules open **TCP/5432 from the entire VPC** to the DB.
- Backend holds secret-read access for both staging and production.
- CI runners hold broad egress and wide internal reach.
- Logs record source IPs without workload identity or policy versions.

### 31.2. The incident

The frontend is breached via an app bug. Business logic never requires the frontend to touch the DB directly, yet the **entire-VPC allow rule** exposes the DB port. If the attacker finds or steals creds, data exposure risk escalates sharply.

**Never equate TCP reachability with confirmed DB exfiltration.** The DB still enforces auth and roles; however, broad reachability lets attackers test creds, exploit DB CVEs, or abuse leaked tokens.

### 31.3. Root cause analysis

1. **Coarse subnet/IP rules** instead of application-role segmentation.
2. **Staging and Production sharing administrative trust** without isolation.
3. **Over-privileged service accounts** across cloud APIs and secrets.
4. **Missing flow correlation** forcing time-consuming IP-history lookups.
5. **No deploy-time test** checking "frontend → database must deny".

### 31.4. Remediation

- Narrow DB ingress strictly to **approved API workload groups** on exact ports.
- Block frontend and CI runners from DB; audit routes, peering, and private endpoints.
- Separate roles, credentials, secrets, and IAM bindings by environment.
- Enforce app AuthN/AuthZ and least-privilege DB roles.
- Log **workload ID ↔ source IP/NIC ↔ firewall verdict ↔ DB authentication**.
- Run negative tests from frontend/staging alongside control-plane change tests.
- Alert on SG/firewall widening, DB public access, and anomalous credential use.

### 31.5. Lesson

**A single cloud project with unified billing/admin never means workloads should share flat network trust.** Proper segmentation shrinks impact when one tier falls, while identity and data authZ stop network-reachable attackers from gaining business rights.

## 32. Playbook when segmentation bypass is suspected

### A — Triage

1. Identify asset, principal, source/dest workloads, VPC/VNet, subnet, routes, SG/NSG/firewall rules, and timestamps.
2. Confirm whether connections actually succeeded or only attempted/scanned.
3. Correlate **flow logs, gateway, DNS, cloud audit, EDR, Kubernetes events, and app/DB audits**.
4. Spot recent edits to **SG memberships, tags, routes, peering, private endpoints, IAM policies, or CI pipelines**.
5. Check IPv6, serverless, cross-project shared nets, or direct public paths.
6. Distinguish **policy misconfiguration** from **credential/workload compromise**—both can occur together.

### B — Containment

- Isolate confirmed compromised workloads carefully **without needlessly wiping forensic artifacts**.
- Tighten overly broad rules or bypass routes under incident/change authority.
- Revoke/scope suspected cloud credentials, Kubernetes RBAC, and service identities.
- Block active exfiltration paths with evidence while weighing prod impact.
- Preserve audit logs, effective policy snapshots, and timelines.
- If a shared service could act as a bridge, check **downstream impact** beyond the initial host.

### C — Recovery

1. Patch initial vulnerabilities and rotate exposed credentials.
2. Update IaC and policy-as-code so future deploys never reopen the gap.
3. Run **reachability/negative tests** across fixed paths, DR, and IPv6.
4. Audit application/business authZ, DB logs, and impacted data.
5. Enforce monitoring, owners, and expirations on any exceptions.
6. Document timeline, root cause, residual risk, and regression checks.

**Never fix only a firewall rule while ignoring how the attacker edited the policy or stole IAM keys.** Once the control plane is compromised, data-plane fixes get undone unless admin access is locked down.

## 33. Effectiveness metrics: measure coverage, not rule counts

| KPI | Meaning | Trap to avoid |
|---|---|---|
| **Critical-flow allow coverage** | Share of required flows proven working | Reading IaC without live runtime tests |
| **Forbidden-path deny coverage** | Share of blocked paths proven denied by test | Recording DNS errors as network denies |
| **Sensitive-workload exposure** | Count of DBs/services open broadly or publicly | Ignoring peering, IPv6, or private APIs |
| **Unowned/expired exceptions** | Rules missing owners or past expiration | "Temporary" waivers with no expiry |
| **Flat-network allow rules** | Whole-VPC / any-any rules targeting sensitive assets | Internal CIDRs still overly broad |
| **IaC coverage / drift** | Share of pipeline-managed rules vs. live drift | Policy engines ignoring console edits |
| **Workload identity coverage** | Services using strong identity/roles/mTLS | Treating network tags as user identity |
| **Private endpoint adoption** | Managed services verified private-only | Endpoint created while public access stays on |
| **Time-to-containment** | Speed to cut reachability and revoke creds in incidents | Edits shown in UI before dataplane enforces |
| **Segmentation incidents** | Outages or bypasses tied to network changes | Conflating availability errors with security breaches |
| **Flow log visibility** | Share of assets/checkpoints emitting needed logs | Ignoring sampling/coverage nuances |
| **Admin-plane alerting** | High-risk changes paired with owners and reviews | Noisy un-triaged alerts everywhere |

### 33.1. Counting rules never measures security

1,000 rules are often **messier and more contradictory** than 50 clean, purpose-built rules. Optimize for **accuracy of allowed flows, coverage of denied paths, policy explainability, and change-permission governance**.

## 34. Common misconceptions

1. **"Same account/project means same network."** Multiple VPCs/VNets exist and admin boundaries rarely match network topology.
2. **"Splitting subnets blocks east–west."** Subnets and local routes do not automatically isolate workloads.
3. **"No public IP means unreachable."** VPNs, peering, transit, proxies, and compromised internal peers still reach it.
4. **"NAT Gateway is an egress firewall."** NAT handles address translation; filtering and identity remain separate.
5. **"AWS SGs support deny rules like NACLs."** SGs are stateful allow-only; NACLs are stateless allow/deny.
6. **"A tight SG overrides a wide SG on the same NIC."** Multiple SGs union their allow rules, so wide rules persist.
7. **"Stateless NACLs need no return-port rules."** Must allow both directions including ephemeral ports.
8. **"Checking custom NSG rules in Azure suffices."** Default rules, attachments, and effective combined policies matter.
9. **"GCP default networks isolate internal traffic."** Inspect active VPC rules and policy hierarchies directly.
10. **"Private IPs equal user/service identity."** IPs rotate, sit behind NAT, and carry zero AuthN.
11. **"Enabling mTLS removes need for segmentation."** mTLS proves peer identity; network rules shrink reachability and blast radius.
12. **"Firewall permitting DB port grants data reads."** DB AuthN/AuthZ sit separately.
13. **"Putting a firewall in the hub steers everything through it."** Verify effective routes and inspection paths.
14. **"Private Endpoints shut off public endpoints automatically."** Check service public-access settings and IAM explicitly.
15. **"Allowing the cloud storage API keeps data safe."** Scope resource/bucket/account policies strictly.
16. **"Kubernetes namespaces isolate networks by themselves."** `NetworkPolicy`, CNIs, and policies enforce traffic isolation.
17. **"Default-deny `NetworkPolicy` overrides all allow rules."** Kubernetes `NetworkPolicy` rules are additive with no standard deny priority.
18. **"Applied `NetworkPolicy` YAML guarantees enforcement."** Verify CNI support and test live Pod traffic.
19. **"Pod labels are unforgeable workload proof."** Admission, RBAC, and identity controls must lock down labels.
20. **"Serverless inside a project lives inside the VPC automatically."** Ingress/egress VPC integration depends on config.
21. **"Blocking IPv4 is enough."** IPv6 maintains separate paths.
22. **"Blocking all outbound is risk-free."** Breaks DNS, identity, secrets, backups, and health probes.
23. **"Zero traffic in flow logs proves a deny."** Check sampling, scope, and capture checkpoints.
24. **"Blocking direct dev→DB eliminates indirect access."** Shared proxies/tunnels/APIs can bridge across zones.
25. **"Clean rules in IaC mean production matches."** Console drift, attachments, and routes may diverge.
26. **"Control-plane admins don't affect data-plane segmentation."** Admins can alter rules and identities anytime.
27. **"More rules make a network safer."** Prefer minimal, clear, proven rules.
28. **"One failed TCP test proves a policy deny."** Could be DNS, dead service, TLS mismatch, or broken routing; verify verdicts.

## 35. Self-check questions and exercises

**Q1.** Distinguish AWS account, GCP project, and Azure subscription from VPC/VNet and subnet. Why doesn't an account boundary decide east–west reachability?

**Q2.** Why can a database in a private subnet still be reached from a breached frontend?

**Q3.** Compare AWS Security Groups (stateful, allow-only) and Network ACLs (stateless, allow/deny). How is return traffic handled differently?

**Q4.** In Google Cloud, why inspect Shared VPC, target selectors, rule priorities, and org firewall policies before declaring a project isolated?

**Q5.** In Azure, why do NSG default rules and effective routes matter for cross-subnet or peered traffic?

**Q6.** Design web → API → DB flows and explain why the frontend never needs direct DB connectivity.

**Q7.** Name shared services that can accidentally bridge dev and Production, and how to govern them.

**Q8.** A VPC Endpoint / Private Endpoint exists. What else must be verified before claiming data flows strictly privately inside your account boundaries?

**Q9.** Why don't IAM roles or workload certs replace network allowlists—and why don't network allowlists replace app AuthZ?

**Q10.** Kubernetes `default-deny-all` `NetworkPolicy` is applied yet a Pod still connects: what causes could explain it (other policies, CNI, namespace scope, `hostNetwork`, Service path)?

**Q11.** Distinguish a single peer combining `namespaceSelector` + `podSelector` vs. two separate list entries. Why can splitting widen access dangerously?

**Q12.** What risks arise when running dual-stack networks with IPv4-only firewall rules?

**Q13.** Why include the cloud metadata endpoint in SSRF threat models even for VMs lacking public IPs?

**Q14.** When a DB connection fails, how do you distinguish **DNS failure, route failure, firewall deny, TLS failure, and auth failure**?

**Q15.** A developer holds rights to edit SGs or swap a GCP VM's service account: what escalation risks arise and where must governance block them?

**Q16.** Seeing zero Internet egress in flow logs—why can't you assume default-deny egress is active?

**Exercise A — Architecture drawing:** inside one cloud account/project, design **public edge, application, database, management, and shared services** zones. Map north–south and east–west paths with identity, ingress/egress, TLS, and admin boundaries.

**Exercise B — Policy matrix:** list at least 15 flows detailing **source role, destination role, protocol/port, purpose, owner, expiry, and expected allow/deny**—covering DNS, monitoring, backups, secrets, health checks, and blocking dev→prod DB.

**Exercise C — Cloud comparison:** translate "only API tier may call DB on TCP/5432" into designs for AWS SG/NACL, GCP VPC firewalls, and Azure NSG/ASG, explaining statefulness, implicit rules, and attachment points.

**Exercise D — Kubernetes:** in a lab namespace, apply a default-deny `NetworkPolicy` plus explicit gateway→API→DB + DNS allows. Test authorized vs. unauthorized Pods—**never deploy to Production** without checking CNI, labels, and dependencies first.

**Exercise E — Private endpoints:** for a managed DB/object store, define public-access toggles, private DNS, routing, resource/IAM policies, egress constraints, and negative tests proving public paths cannot bypass.

**Exercise F — IaC/CI:** write Terraform/Bicep and policy-as-code checks catching **`0.0.0.0/0`** on DB/admin ports, rules lacking owner/expiry, and out-of-pipeline control-plane edits.

**Exercise G — Threat modeling:** apply STRIDE to a breached app-tier service probing lateral movement toward secrets, DBs, monitoring, shared proxies, Kubernetes API, and cloud control plane.

**Exercise H — Incident response:** using synthetic flow logs, cloud audits, and DB audits, build a timeline for an overly wide SG edit, then write containment, rollback, regression tests, and post-mortem steps.

## 36. Summary

**Network segmentation within a cloud account or project** builds genuine access boundaries between workloads **even inside a single AWS account, Google Cloud project, or Azure subscription**. **VPCs/VNets/subnets define topology**, while **security groups, VPC firewalls, NSGs/ASGs, routes, network firewalls, Kubernetes `NetworkPolicy`, private endpoint policies, and workload identities** jointly govern which connections succeed.

Effective architectures block more than Internet ingress: they restrain **east–west lateral movement**, isolate **dev/staging/prod, web/app/data, management, and shared services**, and audit **egress, IPv6, serverless, PaaS, hub/spoke, VPNs, and bypasses**. IAM/mTLS and application authorization then protect identities and data **after network reachability is granted**.

Segmentation must be governed as **verifiable policy**: owned and justified per flow, enforced via IaC/policy-as-code, monitored for drift, validated with **effective policies + authorized live tests + telemetry**, and rolled out via canary with rollback. **Fewer well-understood, measured paths** beat thousands of unowned rules every time.

**References for deeper study:** NIST SP 800-207 (*Zero Trust Architecture*); NIST SP 800-41 (*Guidelines on Firewalls and Firewall Policy*); NIST SP 800-125 (*Guide to Security for Full Virtualization Technologies*) and related cloud security publications; current platform CIS Controls and CIS Foundations Benchmarks; official docs for **AWS VPC Security Groups, Network ACLs, VPC endpoints, Network Firewall, Reachability Analyzer, VPC Flow Logs, IAM**; **Google Cloud VPC firewall rules/network firewall policies, Shared VPC, Private Service Connect, Connectivity Tests, VPC Flow Logs**; **Azure Network Security Groups, Application Security Groups, Azure Firewall, UDR, Private Link, Network Watcher/Virtual Network flow logs**; **Kubernetes `NetworkPolicy` specification, CNI plugin docs, admission/RBAC guidance**, SPIFFE/SPIRE, and platform workload-identity documentation.
