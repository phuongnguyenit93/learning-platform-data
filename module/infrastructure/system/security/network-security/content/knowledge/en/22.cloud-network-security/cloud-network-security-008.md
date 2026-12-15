# Transit Gateway and Hub-and-Spoke Model: Secure Cloud Routing Architecture

**Hub-and-spoke** is a network organization model structured around a central zone (**hub**) connecting multiple satellite networks (**spokes**). In cloud environments, the hub typically centralizes hybrid connectivity, traffic inspection, shared network services, or routing orchestration; the spokes are VPCs/VNets, application groups, accounts, subscriptions, or production/testing environments with separate boundaries. A **transit gateway** is a component providing transit/routing capabilities across multiple connections; depending on the provider, it may be a managed service, virtual network hub, or set of virtual network appliances.

Within the **Cloud Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, hub-and-spoke design must simultaneously address **reachability** (whether packets have a path), **segmentation** (which zones are connected), **security enforcement** (which flows are actually permitted), **resilience** (recovery capability upon failure), and **observability** (proving actual paths and security decisions). A central hub can simplify management, yet also creates a **concentrated point of risk, cost, and blast radius** if every spoke is connected without clear policies.

This lesson presents reference architectures, characteristics of AWS Transit Gateway, corresponding models in Azure and Google Cloud, routing-table design, segmentation and inspection, hybrid connectivity, high availability, testing both allowed and denied flows, and incident response procedures. Example IPs use documentation/private ranges; YAML configs and route tables are **pseudopolicy for study**, not configurations directly applicable to any specific provider. Exact capabilities depend on service version, attachment type, deployment region, and provider policies.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain **hub, spoke, attachment, transit router, route domain, next hop**, and trust boundaries in the cloud.
2. Compare **full mesh, point-to-point peering, hub-and-spoke, and managed transit** models by scale and risk.
3. Describe how **route table association, route propagation, and static routes** affect connectivity in AWS Transit Gateway.
4. Distinguish **successful routing** from **permitted access**, knowing where firewalls, SGs, NACLs, and identity policies belong.
5. Design **prod/dev/management/shared-services isolation** and prevent unintended east–west paths.
6. Understand **centralized inspection** through firewalls/NVAs and the risk of **asymmetric routing** with stateful appliances.
7. Plan **ingress, egress, NAT, DNS, IPv6, private endpoints, and on-premises connectivity**.
8. Evaluate **dynamic routing, BGP advertisement/withdrawal, overlapping CIDRs, and route leaks**.
9. Analyze **multi-AZ, multi-region, HA, failover/failback, and failure domains**.
10. Build inventories, IAM/control-plane controls, logs/metrics, verifiable test matrices, and runbooks.

## 2. What problem does hub-and-spoke solve?

Suppose an enterprise has 20 VPCs: some serve production applications, while others cover development, security, analytics, and shared services. Connecting each pair directly in a full mesh causes the number of links to grow rapidly.

For $N$ networks, the number of links in a **complete full mesh** is:

\[
E = \frac{N(N-1)}{2}
\]

For instance, 20 networks yield up to 190 direct peering pairs; connecting 20 spokes to one hub typically requires roughly 20 spoke–hub logical relationships, though production architectures also need dedicated attachments/route tables, redundant links, NAT, and separate controls.

### 2.1. Three connectivity models

| Model | Characteristics | Advantages | Limitations |
|---|---|---|---|
| **Isolated VPC/VNet** | No direct inter-network links | Small blast radius, clear trust boundaries | Harder to share services |
| **Full mesh / point-to-point peering** | Many links between individual pairs | Explicit paths for small systems | Routes/peerings grow with network count; complex governance |
| **Hub-and-spoke** | Spokes converge through a transit hub | More centralized hybrid, shared services, and policy management | Hub becomes a dependency point; route leaks/inspection bottlenecks |
| **Regional/multi-region managed transit** | Provider supports centralized routing and inter-region networking | Reduces manual router/NVA ops within supported scope | Costs, feature limits, and scope vary by region |

**Full mesh is not automatically "less secure", nor is hub-and-spoke automatically "more secure".** Actual security depends on route permissions, identity policies, visibility, and operational discipline.

### 2.2. Conceptual architecture

~~~mermaid
flowchart TB
    ONP[On-premises / Branch] -->|VPN / Private connection| HUB[Transit Hub]
    PROD[Spoke: Production] --> HUB
    DEV[Spoke: Development] --> HUB
    SHARED[Spoke: Shared services] --> HUB
    MGMT[Spoke: Management] --> HUB
    INS[Centralized Firewall / Inspection] --> HUB
    HUB -.Route domains & attachment policies.-> CTRL[Route governance]
    INS -.Traffic and threat logs.-> SOC[SIEM / SOC]
    HUB -.Flow/route metadata.-> SOC
~~~

This diagram illustrates logical topology only. **A line drawn to the hub does not mean spokes are allowed to connect to each other.** Actual decisions depend on route tables, propagation, firewalls, and destination policies.

## 3. Core vocabulary: separating three types of decisions

A packet from the Production Spoke trying to reach the Database Spoke typically requires:

1. **Source route:** the VPC/subnet/virtual network route table knows the next hop toward transit.
2. **Transit route:** the transit hub receives the packet at the attachment and picks the next hop per the attached route domain/table.
3. **Destination route:** the target spoke has a return path back to the source, via transit or an equivalent policy.
4. **Security control:** firewalls, security groups, network ACLs, workload identities, or application auth enforce permissions.
5. **Operational state:** attachments, tunnels, AZs, appliances, and dependencies are healthy.

With only steps 1–3, the network may be **routable but unauthorized**. With an allow ACL but missing routes, the application still times out.

### 3.1. Key concepts

| Concept | Meaning |
|---|---|
| **Hub** | Central component/trust domain for transit, inspection, or shared services |
| **Spoke** | Satellite network with its own address space, workloads, policies, and owner |
| **Attachment/connection** | Link between a network/spoke/VPN/peering and the transit hub |
| **Route table / route domain** | Rule set determining next hops for traffic belonging to a domain |
| **Association** | Binds an attachment to a route table used to **look up** routes for traffic entering from that attachment, per service semantics |
| **Propagation** | Installs routes learned from an attachment into selected route tables, where supported by the service |
| **Static route** | Administratively configured route that does not change automatically via BGP or attachment propagation |
| **Blackhole/discard** | Route intended to drop matching traffic per policy |
| **Transitive connectivity** | A can traverse an intermediate router/hub to reach C without needing a direct A–C peer |
| **Inspection hop** | Firewall/NVA/WAF/IDS or security service point that traffic must traverse before destination |
| **Return path** | Reverse path from destination back to source, critical for stateful sessions |

**Terms may share the same name yet carry different semantics across AWS, Azure, and GCP.** Do not copy command tables or constraints from one cloud verbatim to another.

## 4. Different types of hubs

One hub may combine several roles, though it helps to distinguish them:

- **Routing hub:** handles L3 routing across VPCs/VNets, VPNs, and other links.
- **Inspection hub:** hosts network firewalls, NVAs, or monitoring appliances authorized to inspect traffic.
- **Shared services hub:** DNS, directory, bastion/jump hosts, proxies, observability, artifact services.
- **Hybrid connectivity hub:** connects cloud to data centers/branches via VPNs, dedicated circuits, and BGP.
- **Internet egress hub:** centralizes NAT/firewalls/proxies for outbound Internet traffic.
- **Remote-access hub:** VPN/ZTNA for employees/devices; must never grant default access to every spoke.

These roles can live in one VPC/VNet or be separated to shrink blast radius. A **shared-services VPC** must not become a place where every workload gains admin reach simply because it is attached to the hub.

### 4.1. Centralization does not mean traffic traverses a firewall

If every spoke attaches to the transit hub while routes allow **Spoke A → Spoke B directly via transit**, traffic may **bypass** the inspection VPC/NVA even though the inspection VPC is also hub-attached. You must explicitly prove the **source route, transit decision, appliance path, and return path**.

## 5. AWS Transit Gateway: components to understand

**AWS Transit Gateway (TGW)** is a managed transit routing service connecting supported networks and attachment types. Common attachment types include **VPC**, **site-to-site VPN**, **Direct Connect connections via the corresponding component**, and **Transit Gateway peering**; exact capabilities and limits must be verified per region and feature set.

### 5.1. TGW route tables

A TGW can have **multiple transit gateway route tables** to separate logical routing domains.

- Traffic **entering TGW from an attachment** is looked up in the **route table associated with that attachment**.
- Routes from an attachment can be **propagated** to selected route tables if the attachment/route type supports it.
- Static routes can be added for required prefixes.
- Certain connections/route types, such as peering links, require explicit static route management depending on features—do not assume automatic propagation exists.
- **Blackhole routes** can drop disallowed prefixes per policy.
- Default association/propagation settings during TGW/attachment creation are **a security decision** and must be reviewed explicitly rather than left at defaults.

An attachment at any given time is typically **associated with a single TGW route table** for ingress lookups; route propagation is a **separate** decision that may target multiple tables where supported. The two concepts are not synonymous.

### 5.2. VPC route tables still matter

A TGW attachment does not automatically steer traffic from every subnet in a VPC into the TGW. Verify:
- Does the **source subnet's** route table have a route to the destination prefix pointing to the TGW?
- Is the attachment configured across the proper Availability Zones/subnets?
- Do security groups/NACLs allow or block the traffic?
- Does the destination address fall under the expected TGW/VPC routes?
- Is the return route in the destination spoke/hub valid?
- Does the firewall appliance have the right interfaces, routes, and connection state?

**Routes inside TGW and routes inside a VPC are two independent configuration layers.** Having routes in one layer without the other commonly causes timeouts even while the attachment dashboard reports available.

### 5.3. Attachment state does not prove application connectivity

A TGW attachment in an available state proves only that certain control-plane/data-plane preconditions are met. It does not prove:
- Source subnet routes exist.
- Transit lookups select the expected next hop.
- Security groups/ACLs permit the required port.
- Firewall inspection checked both directions.
- DNS resolvers/endpoints are functional.
- The database/API accepts credentials and requests.

**Never mark a test PASS merely because an attachment is active or BGP is Established.**

## 6. Route table association and propagation

This is the most frequently misunderstood part of TGW design.

Assume three spokes:
- **Prod**: `10.70.0.0/16`.
- **Dev**: `10.71.0.0/16`.
- **Shared**: `10.80.0.0/16`.

If every attachment associates with the same route table and propagates all prefixes into it, spokes **may gain routing paths** to each other (assuming VPC routes and remaining controls allow it). This forms a **broad route domain** that can violate Prod–Dev isolation goals.

### 6.1. Logical example prior to security inspection

| Source attachment | TGW association | Table contains routes to | Intent |
|---|---|---|---|
| Prod | `RT_PROD` | Shared DNS/approved services, needed on-prem | Only approved destinations |
| Dev | `RT_DEV` | Shared dev tooling, excluding Prod CIDRs | Block Dev→Prod at routing layer |
| Shared | `RT_SHARED` | Prod/Dev per actual authorization | Avoid blindly opening all directions |
| Management | `RT_MGMT` | Bastion/management endpoints | Authorized admin groups only |
| Inspection | `RT_INSPECT` | Spokes requiring post-firewall routing | Prevent inspection loops |

The description above expresses **topology intent** and is not yet deployable without analyzing per-VPC routes, firewall/appliance next hops, prefix specificity, hybrid links, and default routes.

### 6.2. Association determines the ingress table; propagation determines learned routes

~~~mermaid
flowchart LR
    A[Spoke Prod attachment] -->|Associate| T1[RT_PROD]
    B[Spoke Dev attachment] -->|Associate| T2[RT_DEV]
    S[Shared attachment] -->|Propagate per policy| T1
    S -->|Propagate per policy| T2
    T1 -->|Only valid destinations| X[Next hop]
    T2 -.No Prod route.-> DENY[No route / blackhole]
~~~

Never assume **"Prod propagates into RT_SHARED"** means Prod uses `RT_SHARED` when sending packets. Source attachments always consult their **associated table**, never switching tables based on the destination's route. Likewise, a prefix appearing in multiple tables does not mean every attachment can use that prefix.

### 6.3. Static routes and prefix priority

When multiple routes match a destination, routers generally apply **longest-prefix match** alongside service-specific precedence rules. Consequently, a summary route `10.0.0.0/8` can be overridden by a more specific `10.70.0.0/16` or `10.70.10.0/24` route.

**Do not inspect only default routes or summary CIDRs.** When investigating a flow, always inspect the **most specific active prefix** and effective next hop after all provider priority rules.

### 6.4. Route propagation is not a firewall rule

A propagated route tells the transit route table how to reach a prefix, not whether access is authorized. Conversely, omitting a route offers L3 isolation yet cannot replace firewalls/identity, because **alternate paths** may exist such as VPC peering, PrivateLink, service endpoints, endpoint proxies, or off-transit connections.

## 7. Tracing the path of a flow

Suppose Prod App at **`10.70.12.10`** needs to query Shared DNS at **`10.80.1.53`**.

~~~mermaid
sequenceDiagram
    participant A as Prod 10.70.12.10
    participant V as Prod VPC router
    participant T as Transit Hub
    participant S as Shared VPC router
    participant D as DNS 10.80.1.53
    A->>V: DNS request per policy
    V->>T: Next hop to 10.80.0.0/16
    T->>S: RT_PROD lookup and forwarding
    S->>D: NACL/SG/host policy permits
    D-->>S: DNS response
    S-->>T: Return route to 10.70.0.0/16
    T-->>V: RT_SHARED lookup and forwarding
    V-->>A: Response via return path
~~~

For the test to succeed, **both directions** must align:
- Source subnet route sends `10.80.0.0/16` toward the hub.
- `RT_PROD` has a route to the Shared attachment.
- Destination subnet/host accepts the traffic.
- Shared subnet has a return route for `10.70.0.0/16` via the hub.
- `RT_SHARED` has a route back to the Prod attachment.
- SGs/NACLs/host ACLs, firewalls, identity checks, and DNS server policies allow it.
- If centralized inspection is used, **both directions must traverse the inspection point per policy**.

### 7.1. Reachability, authentication, authorization

For an API or DB rather than DNS:
- **Reachability:** packets reach the intended endpoint.
- **Transport authentication:** TLS/mTLS verifies server/service identity.
- **Application authorization:** the user or workload is permitted to perform the operation.
- **Data authorization:** reads/writes stay within allowed data scope.

**Private connectivity does not replace TLS/identity.** An internal cloud workload can still spoof requests if an API checks only private source IPs.

## 8. Transitive routing and blast radius

Network A peering with B does not inherently let A traverse B to reach C; many **VPC/VNet peering models do not provide transitive routing by default**. A transit hub or virtual appliance is engineered to support transit patterns, yet **transitivity must remain policy-controlled**.

### 8.1. Risks of overly broad east–west connectivity

If Dev, Prod, Security Tools, and Data Spokes all route to each other:
- A compromised Dev workload gains a network path to probe Prod.
- Lateral movement risk grows if security groups or host firewalls have broad rules.
- Internal APIs may trust network location and omit identity checks.
- Shared services can become pivot points across trust domains.
- A route-table or prefix-advertisement mistake carries multi-account blast radius.

### 8.2. Risk-based partitioning

One strategy uses:
- **`RT_PROD`**: production apps and approved shared services.
- **`RT_DEV`**: development and test environments, with no Prod routes.
- **`RT_MGMT`**: paths to bastion/management endpoints.
- **`RT_PARTNER`**: partner connections, limited to required service endpoints.
- **`RT_INSPECTION`**: post-firewall routing domain.
- **`RT_HYBRID`**: only necessary prefixes toward data centers, without advertising every subnet automatically.

Exact counts vary. Each route table adds operational overhead; **fewer well-governed tables** are often better than proliferating unowned tables.

### 8.3. Reject the "allow all internal" model

Routing `10.0.0.0/8` or `0.0.0.0/0` to transit can unintentionally open paths to many spokes or Internet egress. Advertising the whole private space without segmented security policies turns the "internal network" into an oversized trust domain.

**Default behavior should deny unless required by business use cases**, opening only specific prefixes, ports, and identities with clear owners and audits.

## 9. Designing route domains for Prod, Dev, and Shared

Assume:

| Spoke/Zone | CIDR | Purpose |
|---|---|---|
| Production App | `10.70.0.0/16` | Production applications |
| Development | `10.71.0.0/16` | Test/dev |
| Shared Services | `10.80.0.0/16` | DNS, directory, artifact mirror |
| Management | `10.90.0.0/16` | Bastion, admin agents |
| Inspection | `10.95.0.0/16` | Firewalls and security services |
| On-premises | `172.20.0.0/16` | Enterprise data center |

### 9.1. Target reachability matrix

| Source → Destination | Prod | Dev | Shared | Mgmt | On-prem |
|---|---|---|---|---|---|
| Prod | Per app segmentation | **Deny** | DNS/needed services only | Approved agents/mgmt only | Approved prefixes |
| Dev | **Deny** | Per dev policy | Dev tooling only | Restricted | Needed lab services only |
| Shared | No automatic all-access | No automatic all-access | Per owner | Operations only | Restricted |
| Mgmt | Via bastion/RBAC only | Per admin role | Required administration | Per admin policy | Via admin channel |
| On-prem | Published services only | Usually deny or narrow | Hybrid services only | Admin path only | Per internal network |

This table states **policy intent**. Achieving it requires combining:
- Route table associations/propagations or route-domain isolation.
- Firewall policies by source, destination, and port.
- Security groups and host authorization.
- Workload identity, mTLS, or application authentication.
- Eliminating side paths bypassing transit.
- Positive and **negative connectivity tests**.

### 9.2. Route-based isolation vs. firewall-based isolation

Having **no route** to Prod in `RT_DEV` provides strong L3 isolation, though alternate paths must still be checked. A **firewall deny** between two CIDRs adds another defense layer if routing accidentally shifts. Combining both guards against configuration errors.

Understand the limit: a **route table lacking Prod prefixes** does not stop a dev service from reaching Prod through a **shared proxy, private endpoint, or API gateway**; those paths need dedicated identity and authorization controls.

## 10. Centralized inspection: why is it harder than "putting a firewall in the hub"?

An **inspection VPC/VNet** typically hosts firewalls or **Network Virtual Appliances (NVAs)** inspecting east–west, north–south, or hybrid traffic. Target architecture:

~~~mermaid
flowchart LR
    A[Prod Spoke] -->|Transit hop| F[Inspection Firewall]
    F -->|After policy| B[Shared/On-prem Spoke]
    B -->|Return path| F
    F -->|Return path| A
    F -.Rule, session & threat logs.-> SOC[SIEM]
~~~

This depicts the **intended logical path**, not routing generated automatically when creating a new attachment.

### 10.1. Why routing symmetry matters

A **stateful firewall** tracks connection state. If requests go **A → Firewall X → B** while responses return **B → Firewall Y → A** and X/Y do not share state, return packets can be dropped. Even behind a single firewall fleet, load balancing, AZ placement, NAT, and session affinity all affect stateful inspection.

~~~text
Forward path:
Prod -> TGW -> Firewall A -> TGW -> Shared

Broken return path:
Shared -> TGW -> Firewall B -> TGW -> Prod

Possible consequences:
- Response dropped by stateful firewall.
- Unstable sessions, unexpected resets/timeouts.
- Firewall logs fail to capture both directions.
~~~

### 10.2. AWS TGW appliance mode

In certain **centralized inspection designs using stateful appliances**, AWS Transit Gateway offers an **appliance mode** option on **appropriate VPC attachments** to help keep bidirectional flow packets routed consistently with the designed AZ/appliance path. **Do not interpret appliance mode as enabling a firewall automatically, inspecting packets itself, or solving all asymmetry**: VPC route tables, appliance routing, attachment AZs, firewall scaling, NAT, and return paths still matter.

Verify:
- Which attachments actually have appliance mode enabled.
- Multi-AZ firewall deployment and state synchronization/HA.
- Routes from spokes to the inspection attachment.
- Post-inspection routes to destinations and back.
- Impact of cross-AZ traffic and failover events.
- Vendor-specific guidance for stateful appliances with TGW.

### 10.3. Why an inspection VPC can be bypassed

A network might contain:
- A direct route from `RT_PROD` to the Shared attachment alongside the inspection route.
- Parallel VPC peering or private endpoints outside the hub.
- Legacy VPN/direct links to destinations.
- More specific CIDRs routing differently from summary routes.
- Security groups permitting flows unmonitored by the firewall.

**Reading firewall configs is not enough**; you must prove packets traverse the intended **ingress, inspection, and egress path** across every protected scenario.

### 10.4. Fail-open vs. fail-closed

- **Fail-closed:** when inspection is unavailable, protected traffic is blocked; preserves security boundaries at the cost of availability.
- **Fail-open:** traffic falls back to an alternate path when inspection fails; preserves availability by accepting reduced control.

This choice must be **approved per data/application criticality**, never triggered accidentally via an overly broad fallback route. A payment system and a public cache service carry different requirements.

## 11. Centralized egress and NAT

Many organizations steer outbound Internet traffic from workloads through an **egress VPC/VNet** housing firewalls, NAT, proxies, DNS filtering, and logging.

### 11.1. Conceptual path

~~~mermaid
flowchart LR
    APP[Private App Spoke] --> TGW[Transit Hub]
    TGW --> FW[Egress Firewall / Proxy]
    FW --> NAT[NAT Gateway / Egress Service]
    NAT --> NET[Internet]
    NET --> NAT
    NAT --> FW
    FW --> TGW
    TGW --> APP
~~~

Actual packet hops pass through subnets, IGWs, and provider-specific constructs; always follow exact cloud provider routing requirements.

### 11.2. What must be verified

- Does the source spoke send a **`0.0.0.0/0` default route** or only specific prefixes toward egress?
- Does the source's TGW route table point `0.0.0.0/0` to the intended inspection/egress attachment?
- Do firewall/egress subnets have proper Internet routes and return paths?
- How does NAT handle source addressing, port exhaustion, and logging?
- Are HTTP CONNECT, TLS inspection, or egress proxies enforced per policy?
- Does DNS resolution use approved resolvers and DNS egress controls?
- Does IPv6 have a separate path bypassing IPv4 inspection/NAT?
- Can cloud endpoints use **private endpoints/service endpoints** instead of Internet egress?
- Are dedicated egress policies defined for OS updates, artifact repos, identity, and telemetry?

**NAT is not a complete firewall.** NAT translates addresses/ports mechanically; it does not enforce application authorization or block SSRF against private/metadata endpoints.

### 11.3. Cost and latency

Centralized egress can introduce:
- Cross-AZ/cross-region data processing and transfer charges.
- Added latency and hairpin routing.
- Bottlenecks at firewalls, NAT, proxies, or tunnels.
- A single failure domain if deployed in only one AZ.
- Slower artifact downloads and OS patching.

Not all traffic must traverse the hub. **Controlled local egress** may suit certain spokes when supported by the threat model and monitoring capabilities.

## 12. Hybrid networking: VPNs, dedicated circuits, and BGP

Hubs commonly bridge cloud environments to data centers or branch offices via **site-to-site IPsec VPNs**, dedicated circuits, and SD-WAN solutions. Several platforms support BGP for dynamic prefix advertisement and withdrawal.

### 12.1. BGP benefits and risks

| Objective | Benefit | Risk without policy |
|---|---|---|
| Dynamic prefix learning | Fewer manual static-route updates | Learning unauthorized networks |
| Link failover | Withdraws routes when link/BGP fails | Route churn, reconvergence delays, flapping |
| Multi-path | Distributes traffic per design | Asymmetry across stateful firewalls |
| Branch expansion | Scales across many prefixes | Prefix overlap, route table bloat |
| Prod/dev separation | Enables domain/route filtering | Route leaks across trust boundaries |
| Default path | Steers Internet/hybrid via hub | Accidentally advertising default route to wrong spokes |

**A BGP session in Established state does not prove policy is secure.** Inspect **actual received/advertised prefixes, next hops, and the route tables receiving those prefixes**.

### 12.2. Route leaks and prefix advertisements

A route leak can cause:
- Dev to learn routes to Prod via on-prem.
- On-prem to learn an unintended default route toward the cloud.
- Spokes to learn unapproved partner prefixes.
- Return traffic to choose a different gateway, bypassing inspection or causing asymmetry.
- A shorter/summary route to attract traffic from multiple VPCs.

Defenses include **prefix allowlists/filters**, maximum-prefix limits where supported, strict route propagation controls, route-table segmentation, and alerts on anomalous prefix advertisements.

### 12.3. Never use IPsec/VPN to skip authorization

IPsec between cloud and data center encrypts tunnel traffic per crypto profile, yet does not restrict which apps may call a database. Enforce firewalls/SGs and identity policies behind the VPN. Even private links require evaluating **data sensitivity, trust boundaries, and privileges across operations teams**.

## 13. CIDR planning and handling overlapping addresses

Hub-and-spoke architectures struggle when spokes or on-premises networks share overlapping CIDRs.

### 13.1. Overlap example

- Spoke A: `10.70.0.0/16`.
- Spoke B: `10.70.0.0/16`.
- On-prem: `10.70.20.0/24`.

A route for `10.70.0.0/16` cannot disambiguate A vs. B solely from destination IP. Adding NAT or identity/segmentation overlays solves some cases at the expense of higher complexity and risk.

### 13.2. How to mitigate

1. Maintain centralized **IPAM** across organization, accounts, regions, and environments.
2. Assign non-overlapping CIDRs to each spoke with room for growth.
3. Check overlaps **before creating attachments** or BGP advertisements.
4. For partners unable to renumber, consider **NAT/translation gateways, proxies, private service access, or app-level integration**.
5. Document mappings between original and translated addresses, keeping DNS, logs, and return paths aligned.
6. Plan **IPv6** thoughtfully rather than treating it as an automatic patch for IPv4 overlap.
7. Test route specificity and prefix conflicts after mergers or cloud migrations.

**Multi-layered NAT complicates attribution and troubleshooting**; ensure flow logs include NAT mappings or matching session metadata.

### 13.3. Prefix summarization

Summary routes shrink route tables yet can **expand reachability** if summaries cover unauthorized or unallocated space. Every summary route needs an owner, clear policy intent, and negative-path tests.

## 14. Firewalls, security groups, NACLs, and Zero Trust

A transit hub primarily decides **where packets go**. It does not replace firewalls, IDS/IPS, or authorization.

### 14.1. Enforcement layers

| Layer | Capability | Limitation |
|---|---|---|
| TGW/transit route table | Selects destination/next hop, route segmentation, discard | Unaware of user/REST API permissions |
| VPC/VNet subnet routes | Steers traffic to hub/NVA/gateway | Does not guarantee caller authorization |
| Security group / NSG | Filters connections by IP/port/identity constructs per cloud | Does not replace object authorization |
| Network ACL / subnet firewall | Filters by rules/network path | Can be stateless; must evaluate both directions |
| Stateful network firewall/NVA | Connection tracking and L3–L7 policy per capability | Requires symmetric paths and sizing |
| WAF/API gateway | Inspects HTTP routes, headers, tokens, abuse per capability | Does not catch all business-logic flaws |
| IDS/IPS/NDR | Detects/blocks network signatures per sensor placement | TLS hides payloads unless inspected |
| mTLS/service identity | Authenticates workload/peer | Does not automatically authorize all API actions |
| Application RBAC/ABAC | Enforces user, tenant, operation, and object permissions | Requires correct code/policies and audits |

Names like **security group, NACL, and NSG** carry different semantics across providers. For example, AWS security groups are generally stateful while AWS NACLs are generally stateless; never generalize those exact rules across every cloud firewall.

### 14.2. Private source IPs can be over-trusted

If a database permits `10.0.0.0/8` on TCP/5432, it becomes reachable across many spokes once the transit hub supplies routes. **Private source IP is a network attribute, not strong identity.** For sensitive data, pair scoped IPs with service identity, DB auth, TLS, and firewalls.

### 14.3. Microsegmentation inside spokes

Hub segmentation should complement **microsegmentation**:
- Prod API calls Prod DB only on required ports.
- Dev workloads never reach Production management.
- Bastions admit only approved operators/accounts with auditing.
- Egress permits only approved partners, updates, and telemetry.
- Kubernetes namespaces/pods enforce NetworkPolicy/mTLS where appropriate.

**Isolation in TGW route tables does not replace intra-VPC microsegmentation**: traffic between subnets inside the same spoke may never touch the TGW.

## 15. DNS, resolvers, and service discovery across the hub

In hub-and-spoke topologies, **DNS is a critical dependency**. Workloads may have routes to destination IPs yet fail to resolve hostnames, or resolve names to IPs blocked by policy.

### 15.1. Common options

- Shared internal DNS resolvers/forwarders in hub/shared services.
- Private DNS zones associated only with authorized networks.
- Domain/suffix-based DNS forwarding between cloud and on-prem.
- DNS Firewall/filtering at resolvers or egress boundaries.
- Private endpoint DNS resolving cloud services to private IPs.
- Split-horizon DNS across environments.

### 15.2. Common risks

| Issue | Symptom | Verify |
|---|---|---|
| No route to resolver | DNS timeout | Source route, TGW, SG, UDP/TCP 53 or used protocol |
| Forwarder loop | Looping queries / timeouts | Forwarding rules and suffix ownership |
| Private zone linked to wrong VPC | NXDOMAIN or unexpected IP | Zone associations, namespace/tenant scope |
| Public resolver used out of policy | DNS leaks or wrong answers | OS/app resolver settings and egress rules |
| Stale TTL/caching during failover | App hits old endpoint | DNS TTL, caches, app retries, cutover |
| Unmanaged DoH used | Bypasses intended DNS policies | Enterprise egress and endpoint policies |
| CNAME to public endpoint | Traffic exits to Internet unintentionally | Full resolution chain and route/security policies |

**Never equate DNS resolution with authorization.** An internal hostname can be called by unauthorized workloads if routes, firewalls, or app policies are too broad.

### 15.3. DNS over transit does not always traverse a single server IP

Some cloud DNS services use VPC/VNet-specific resolvers or managed endpoints. Never assume every cloud-provided resolver answers queries across a TGW merely because IP routing exists; check **DNS endpoint services, associations, forwarding rules, and support boundaries**.

## 16. IPv6, NAT, and dual-stack in hub-and-spoke

Adding IPv6 creates **two routing and filtering planes**: IPv4 and IPv6. A system can strictly secure IPv4 while letting IPv6 escape along another path.

### 16.1. Questions to answer

- What IPv6 CIDR does each spoke hold, and are there conflicts or policy gaps?
- Do transit attachments and route tables support IPv6 for the connection type used?
- Where does the default IPv6 route **`::/0`** point?
- Do firewalls/IDS/egress inspect IPv6 identically to IPv4?
- Which private/public IPv6 addresses do DNS AAAA records return?
- Do VPN/on-prem links actually carry dual-stack or only IPv4?
- Does local IPv6 egress bypass centralized inspection?
- Do IPv6 security groups/ACLs mirror intended policies?

### 16.2. IPv4 NAT does not automatically protect IPv6

An **IPv4 NAT gateway** does not automatically handle IPv6 traffic. Many IPv6 architectures rely on direct routing, egress-only gateways, or provider-specific translation models. Never copy a `0.0.0.0/0` design assuming `::/0` traffic automatically goes through inspection.

### 16.3. Dual-stack test matrix

When an API publishes both A and AAAA records, test:
1. IPv4 connectivity along the intended path.
2. IPv6 connectivity along the intended path.
3. Return paths for each address family.
4. Consistent TLS/hostname verification.
5. Firewall denies for unauthorized sources on both IPv4 and IPv6.
6. Correct paths in DNS/resolver and egress logs.
7. Failover behavior when one address family fails.

**"IPv4 PASS" does not prove "dual-stack PASS".**

## 17. Comparing implementations on AWS, Azure, and Google Cloud

Cloud platforms differ in terminology, default behaviors, routing domains, and service limits. Route table configs cannot be ported verbatim across providers.

| Goal | AWS (conceptual) | Azure (conceptual) | Google Cloud (conceptual) |
|---|---|---|---|
| Spoke network | VPC | VNet | VPC network |
| Managed transit/hub | Transit Gateway | Hub VNet with gateway/NVA; Azure Virtual WAN virtual hub | Network Connectivity Center (NCC) and supported spokes |
| Route isolation | TGW route table association/propagation | VNet routes, UDRs, hub route tables/routing intent per model | NCC connectivity/routing topology, VPC routes, router policies per service |
| Hybrid | Site-to-site VPN / Direct Connect integrations | VPN Gateway / ExpressRoute / vWAN | Cloud VPN / Cloud Interconnect / Cloud Router |
| Inspection | Inspection VPC, managed firewalls/NVAs | Azure Firewall/NVA, secured virtual hub | Cloud firewall/NVA/inspection patterns per product |
| Private service access | PrivateLink/endpoints and related options | Private Link / Private Endpoints | Private Service Connect and related options |
| Observability | VPC/TGW flow logs, CloudTrail, firewall logs per config | VNet flow/network/security logs and Azure Activity logs per product | VPC Flow Logs, Cloud Audit Logs, firewall logs per config |

Table entries are **not strictly equivalent**. Having a "managed hub" does not guarantee identical peering semantics, route propagation, stateful inspection, or HA across providers. Verify **current documentation and limits by date, region, attachment type, account/subscription/project, and version** during real deployments.

### 17.1. AWS TGW is not Azure VNet Peering

- AWS TGW is a managed transit service with its own TGW route tables and attachment semantics.
- Azure **VNet Peering** does not provide general transitivity by default. A **hub VNet** design commonly requires an NVA/gateway and UDRs/gateway transit per supported features.
- Azure **Virtual WAN** offers a managed virtual hub with routing intent/policies differing from self-built VNet hubs.

### 17.2. GCP NCC is not just "Cloud Router"

- **Network Connectivity Center (NCC)** is a managed hub/spoke connectivity orchestration construct for supported spokes.
- **Cloud Router** handles dynamic routing/BGP control in supported scenarios and **is not a general data-plane packet transit hub**.
- VPC route exchanges, NCC spoke types, firewalls, private connectivity, and policies must be verified against the actual topology.

**Never assume joining NCC automatically lets a VPC talk to every other VPC**; route/topology policies and network controls still govern traffic.

## 18. High availability: multi-AZ and failure domains

A managed transit hub may provide service-level fault tolerance, yet **your applications can still suffer outages** if surrounding components sit in a single AZ, single WAN circuit, or single firewall instance.

### 18.1. Failure domains must be defined explicitly

| Layer | Failure example | Defense and verification |
|---|---|---|
| Workload subnet | One AZ loses capacity | Multi-AZ workloads, proper routes, LB targets |
| Transit attachment | Attachment/subnet/AZ unavailable | Adequate attachment coverage and route fallbacks per provider |
| Inspection appliance | One NVA or firewall node fails | HA/scale-out, health checks, session handling |
| NAT/egress | NAT instance/gateway or proxy saturates | Egress HA, sizing, AZ-local design where fitting |
| VPN tunnel | One tunnel/IPsec endpoint drops | Multiple tunnels/peers, BGP/health and route policies |
| Dedicated connection | Provider link/circuit goes down | Circuit diversity and backups per SLA |
| DNS/resolver | Resolver/forwarder unreachable | Redundant resolvers, correct forwarding, synthetic checks |
| Identity/control plane | IAM/API/certificate issues | Controlled break-glass, appropriate cached auth, runbooks |
| Monitoring | Flow logs/SIEM lose ingest | Telemetry-loss alerts and independent verification |

**A TGW reporting "Available" does not guarantee all spokes can communicate.** Measure real source-to-destination flows across actual route tables, SGs/firewalls, and dependencies.

### 18.2. Multi-AZ architecture

~~~mermaid
flowchart TB
    A1[Spoke A - AZ 1] --> TGW[Transit Hub]
    A2[Spoke A - AZ 2] --> TGW
    TGW --> F1[Firewall - AZ 1]
    TGW --> F2[Firewall - AZ 2]
    F1 --> S1[Shared Service - AZ 1]
    F2 --> S2[Shared Service - AZ 2]
    F1 -.Health/Flow logs.-> SOC[Monitoring]
    F2 -.Health/Flow logs.-> SOC
~~~

This is a logical diagram. Forwarding to firewalls in specific AZs depends on **provider and appliance routing behavior**; never assume TGW distributes flows exactly as desired without verification.

### 18.3. Failover and failback

Tests should measure:
- **Route withdrawal/convergence** time.
- Request success rates during and after failover.
- Dropped connection states when switching firewalls.
- Latency and cross-AZ data-transfer cost shifts.
- Configuration drift across standby firewalls/SGs/routes.
- Whether failback triggers route flapping or session resets.
- Whether flows denied before the outage **remain denied** after failover.

**Do not mark "HA passed" just because ping returns** while database/TLS sessions and identity policies break.

## 19. Multi-region, peering, and disaster recovery

When workloads span multiple regions, a hub in region A does not automatically reach region B. Many providers support **inter-region peering or managed backbone links**, subject to routing policies, attachment limits, and cost.

### 19.1. Architectural decisions

- **One hub per region** or a global/multi-region hub?
- Should Prod and Dev cross regions or stay isolated?
- Does inter-region traffic need inspection on one or both ends?
- Does on-prem connect to the primary region only or via two independent links?
- When DNS fails over to backup endpoints, are routes and policies synchronized?
- If the primary region fails, does backup have matching trust stores, IAM, keys, and BGP prefixes?
- Do data **residency** rules restrict transport paths and log storage locations?
- Are egress costs or cross-region latency/SLOs constrained?

### 19.2. Peering does not create global route propagation automatically

In several TGW peering designs, **static routes** are needed for remote prefixes, and multi-TGW transitive peering chains are not automatically routed. Providers vary greatly. Always verify:
1. Peering/connection state.
2. Source VPC routes.
3. Local transit table routes.
4. Remote transit table routes.
5. Destination subnet routes.
6. Return paths and firewalls/SGs.
7. Security policies across jurisdictions/regions.

### 19.3. Multi-region failover can widen blast radius

A blanket rule saying "when region A fails, route all `10.0.0.0/8` to region B" can pull in non-DR environments. Use **approved prefixes and application groups**, gate automated shifts with conditions/owners, and test rollback.

## 20. Hub-and-spoke with Kubernetes and service meshes

Kubernetes introduces its own networking: **Pod CIDRs, Service CIDRs, CNIs, Gateways/Ingress, NetworkPolicy, and service discovery**. Attaching a cluster VPC to a transit hub does not automatically route to every Pod CIDR.

### 20.1. Layers to distinguish

| Layer | Example | What to inspect |
|---|---|---|
| VPC/subnet | Node and load balancer addresses | Routes to transit, SGs/NACLs |
| CNI/Pod network | Pod IPs, overlay or native routing | Pod CIDRs, SNAT, policies, data plane |
| Service network | ClusterIP, NodePort, LoadBalancer | External cluster routability |
| Ingress/Gateway | HTTP/API entry | Identity, TLS, authZ, WAF |
| Egress gateway | Pods calling external services | SNAT, egress ACLs, DNS, SSRF policies |
| Service mesh | mTLS/service identity | Trust domain, authorization, bypass paths |
| Control plane | Kubernetes API and cluster management | Private endpoints, RBAC/IAM, admin VPN |

### 20.2. Do not assume all Pod subnets route across the hub

Some CNIs use overlays or SNAT when Pods exit the cluster. TGW flow logs may show only the **node/subnet source IP**, hiding the Pod IP. During investigations, correlate:
- Cloud network flow logs.
- CNI/egress gateway logs and NAT mappings.
- Kubernetes namespace/pod/workload identities.
- Application traces and service mesh telemetry.
- NetworkPolicy allow/deny evidence.

### 20.3. Not all east–west traffic traverses the hub

Traffic between Pods in the same VPC/cluster or subnet can stay inside the local CNI/data plane and **never touch the TGW or hub firewall**. Centralized transit inspection therefore cannot replace **NetworkPolicy, SG for Pods, service mesh authorization, or egress controls**.

To monitor intra-cluster east–west traffic, place telemetry sensors along actual data paths rather than only at an Internet gateway.

## 21. IAM and protecting the network control plane

A routing mistake at transit-hub scale can alter paths across dozens of networks in seconds. Permissions to modify route tables, attachments, and propagation are therefore **high-privilege security permissions**.

### 21.1. Actions to control

- Who can create or delete **transit gateways** and attachments?
- Who can change **associations** or enable **propagation**?
- Who can add **static routes or blackhole routes**?
- Who can steer **VPC/VNet routes** through transit?
- Who can modify **BGP advertisements** on VPN/on-prem routers?
- Who can edit firewall policies, appliance mode, or HA settings?
- Who can alter IPAM CIDR allocations and DNS forwarding?
- Who can create **VPC peering or private endpoints** introducing bypasses?
- Who can disable flow logs or change SIEM retention/policies?

### 21.2. Principle of least privilege

Separate roles:
- **Network reader/auditor:** reads routes, attachments, and logs.
- **Network operator:** applies scoped changes with peer review and rollback.
- **Security policy owner:** governs firewall rules and verification tests.
- **Hybrid network owner:** manages BGP/edge circuits with on-prem teams.
- **Break-glass admin:** controlled emergency privileges with session recording/audit where applicable.

Require **MFA/SSO**, org/project/account-scoped permissions, **just-in-time elevation** where appropriate, and guardrails against wide changes. Never share one permanent admin credential across environments.

### 21.3. Infrastructure as Code and review

Route table changes should include:
1. Requirement/ticket and owner.
2. Before/after diff of CIDRs, next hops, associations, and propagations.
3. Reachability impact analysis, especially **Dev→Prod** and **Internet→Management**.
4. Security review for transit sharing or broad egress routes.
5. Canary/staged rollout where supported.
6. Testing and monitoring checks.
7. Explicit rollback path and approvals.
8. Audit trails for out-of-band/non-IaC changes.

**Policy-as-code is not inherently safe** if rule templates permit `0.0.0.0/0` or auto-propagate all attachments. Review policy logic and test negative paths.

## 22. Threat model: how hub-and-spoke can be abused

A threat model identifies assets, trust boundaries, actor capabilities, and data paths—for example, an enterprise operating Prod/Dev/Mgmt/Shared spokes plus on-premises connectivity.

### 22.1. Assets

- Production APIs and databases containing user data.
- TGW/VPC route tables, firewall policies, and routing control planes.
- Network automation, VPN/BGP, and certificate secrets.
- Private endpoints, DNS, PKI, directories, and bastions.
- Flow logs, SIEM, telemetry, and change audit records.
- Availability/SLOs of critical applications.

### 22.2. Threat sources

| Source | Capability | Potential impact |
|---|---|---|
| Compromised Dev workload | Has Dev VPC routes, limited app rights | Probes lateral movement via hub/shared services |
| Exposed cloud IAM credentials | Modifies TGW/VPC routes if policies are weak | Creates route leaks, blackholes, or firewall bypasses |
| Misconfigured on-prem routing | Advertises invalid prefixes or default route | Attracting traffic, route asymmetry, outage |
| Inspection NVA failure | Drops flows or loses session state | Loss of availability or visibility |
| Faulty automation pipeline | Edits all route tables simultaneously | Organization-wide blast radius |
| Misexposed staging/private endpoint | Introduces alternate network path | Bypasses central inspection |
| Misconfigured Source NAT | Alters source IP attribution | Breaks firewall mappings and forensic logs |
| Lost monitoring logs | Blind to route drift or flow anomalies | Delayed detection and investigation |
| ISP/circuit failure | BGP fails over to alternate path | Traffic deviates from target policy or latency |

### 22.3. Conceptual attack path

~~~text
Compromised Dev workload
  -> discovers reachable shared service
  -> shared service holds broad privileges or uses network-only trust
  -> path from shared service to Prod over transit
  -> data access if identity/authorization is weak
~~~

Defenses combine **least-privilege routing + firewalls + identity/least privilege** at every hop. Blocking Dev→Prod at the TGW is only one layer; shared services still need caller authorization and egress policies.

### 22.4. Modeling risk from route changes

The key question is not merely "is this route valid?" but **"what additional reachability does this route create compared to baseline?"** A new route from `RT_DEV` to `10.70.0.0/16` or an unintended default route can alter trust boundaries without any software vulnerability.

## 23. Logging and observability: proving actual paths

Cloud routing requires combining **control-plane evidence** and **data-plane evidence**.

### 23.1. Telemetry sources

| Source | Reveals | Cannot prove on its own |
|---|---|---|
| Transit attachment inventory | Attachment type, state, account/region, CIDR metadata | Application connectivity succeeded |
| Transit route table inspection | Routes, associations, and propagations | Traffic actually traversed the firewall |
| VPC/VNet flow logs | Source/destination IP, ports, action, metadata per product | Full HTTP payloads or user auth |
| TGW flow logs (if supported) | Transit flows and routing behavior within logged scope | Internal paths outside TGW |
| Firewall/NVA logs | Allow/deny, sessions, threat events | App successfully authenticated user |
| Cloud audit/control-plane logs | Who edited routes/SGs/attachments and when | Packets actually took that route |
| VPN/BGP logs | Peer state, prefix changes, tunnel health | Per-app authorization |
| DNS logs | Resolver, queried names, answers per policy | Which IP the client eventually used |
| Application/DB logs | User/service identity and business action | That all network hops are secure |
| Monitoring/SLIs | Availability, latency, packet loss, resets | Exact root cause without correlation |

### 23.2. Connecting the pieces with a case

Suppose a Dev workload attempts to reach Prod DB:
- TGW `RT_DEV` lacks a route to Prod → VPC/TGW may record drop/routing behavior per platform features.
- If packets reach a firewall, the firewall logs **deny** by source/destination/port.
- If the DB receives traffic and rejects authentication, app/DB logs confirm it.
- If an intermediate egress proxy rewrites the source IP, NAT/proxy mappings trace back to the workload.
- Cloud audit reveals whether someone edited routing or SGs around that time.

**A log entry showing source `10.71.10.5` does not necessarily identify a user**, because workload IPs churn and NAT/overlays obscure identity. Time-bounded mappings and service identity are needed.

### 23.3. Illustrative log example

~~~json
{
  "timestamp_utc": "2026-11-28T06:00:00Z",
  "environment": "production",
  "region": "example-region",
  "transit_hub_id": "tgw-example",
  "source_attachment": "spoke-dev-example",
  "destination_prefix": "10.70.0.0/16",
  "route_policy_version": "network-policy-v12",
  "decision": "denied_no_route",
  "evidence_type": "policy_evaluation_example",
  "request_id": "lab-correlation-id-42"
}
~~~

**This is an illustrative schema for recording policy tests, not native AWS/Azure/GCP JSON.** Real logs vary by service; never assume every route lookup denial emits an event with these fields.

### 23.4. Key metrics

- Attachment/tunnel health by account, AZ, and region.
- BGP neighbor state, prefix counts, unexpected route advertisements.
- Route/association/propagation drift and non-IaC edits.
- Firewall allow/deny counts, session drops, out-of-state packets.
- NVA/NAT/proxy throughput, packets-per-second, and connection counts.
- Packet loss, p95/p99 latency, and retransmissions per application.
- Cross-AZ/region traffic volume and cost anomalies.
- DNS lookup failures, resolver latency, and private-zone inconsistencies.
- Flow log coverage, ingestion lag, and dropped ingest.
- Count/ratio of **denied-flow tests** drifting from baseline.

**Never infer "the system is secure" from falling alert counts**, as traffic may have shifted onto paths outside sensor coverage.

## 24. Network governance and configuration as code

Across multi-account/multi-project environments, governance should combine **IPAM, account/subscription boundaries, tagging, IaC, IAM controls, and policy testing**.

### 24.1. Profile per spoke/attachment

~~~yaml
# Illustrative governance policy schema, NOT deployable AWS/Azure/GCP YAML.
spoke_id: "orders-prod"
owner: "platform-team"
environment: "production"
region: "region-a"
cidrs:
  ipv4: ["10.70.0.0/16"]
transit:
  hub_id: "regional-transit-hub"
  attachment_id: "spoke-orders-attachment"
  ingress_route_domain: "RT_PROD_IN"
allowed_destinations:
  - prefix: "10.80.1.53/32"
    service: "corporate-dns"
    ports: ["udp/53", "tcp/53"]
  - prefix: "172.20.10.0/24"
    service: "approved-hybrid-api"
    ports: ["tcp/443"]
inspection_required: true
internet_egress: "managed-egress"
deny_destinations:
  - "10.71.0.0/16"
change_owner: "network-security"
review_status: "approved-example"
~~~

This policy expresses **business intent** and does not replace route tables, firewall rules, or native IaC. Specifically, port restrictions must be enforced by firewalls/SGs rather than transit route tables alone.

### 24.2. Policy-as-code checks

A pipeline can detect:
- CIDR overlaps.
- Adding `0.0.0.0/0` or `::/0` to sensitive route domains outside allowlists.
- Routes to Prod inside `RT_DEV`.
- New attachments associating with overly broad default transit tables.
- Propagation enabled for unapproved domains.
- Ingress/egress security groups opening sensitive ports too widely.
- Detectable bypasses or routing loops around inspection routes.
- Trust/certificate/IAM policy drift across AZs/regions.
- Configuration changes lacking an owner or change ticket.

**Static analysis does not replace data-plane validation.** Live testing in staging/labs remains necessary to catch provider nuances, return paths, and session handling.

## 25. Cost, capacity, and operational trade-offs

A transit hub lowers direct link counts while potentially adding data-processing/transfer charges and latency.

### 25.1. Cost drivers

| Component | Potential cost / operational risk |
|---|---|
| Transit attachments | Hourly and attachment-count charges per provider |
| Data processing | Per-GB fees through transit, inspection, or gateways |
| Cross-AZ / cross-region | Inter-zone and inter-region transfer charges |
| VPN / private connectivity | Tunnels, dedicated links, bandwidth, circuits |
| Firewall / NVA | Licensing, compute, throughput/pps, scaling |
| NAT / proxy / egress | Runtime hours, traffic volume, log processing |
| Observability | Flow logs, SIEM ingestion/retention, metric cardinality |
| Automation / operations | Policy maintenance, testing, on-call, change management |

**No fixed USD pricing is quoted here** because prices and features depend on region, provider, and date. Use up-to-date provider calculators and billing data when budgeting.

### 25.2. Selecting architecture by traffic pattern

Very high-volume traffic between two spokes can incur extra latency and cost if every byte is hairpinned through centralized inspection. Evaluate:
- Which data must traverse the firewall?
- Which traffic can use private service endpoints with strong auth?
- Can narrow routes/identities replace hairpinning?
- Can bulk flows use regional inspection or local policies safely?
- Is connection tracking required at the transit hop, or are L7 controls at the service sufficient?
- What blind spots arise if inspection is reduced?

Base decisions on **threat models, security requirements, and measured traffic**, rather than saving money by turning off all logging or inspection.

## 26. Example route design through centralized inspection

Consider these spokes:
- Prod: **`10.70.0.0/16`**.
- Shared: **`10.80.0.0/16`**.
- Inspection: **`10.95.0.0/16`**, hosting stateful firewalls.
- Dev: **`10.71.0.0/16`**, isolated from Prod.

Goal: **Prod → Shared DNS `10.80.1.53:53`** is permitted **through the firewall**, with return traffic also traversing the firewall; **Dev → Prod** is blocked.

### 26.1. TGW route intent

| Attachment where traffic **enters from** | Associated TGW table | Destination | Policy next hop |
|---|---|---|---|
| Prod | `RT_PROD_IN` | `10.80.0.0/16` | Inspection attachment |
| Shared | `RT_SHARED_IN` | `10.70.0.0/16` | Inspection attachment |
| Inspection | `RT_POST_INSPECTION` | `10.70.0.0/16` | Prod attachment |
| Inspection | `RT_POST_INSPECTION` | `10.80.0.0/16` | Shared attachment |
| Dev | `RT_DEV_IN` | `10.70.0.0/16` | **No route / blackhole** |

**Key idea:** pre-firewall packets **enter transit from Prod/Shared** and look up their ingress tables; post-firewall packets **re-enter transit from the Inspection attachment** and consult `RT_POST_INSPECTION`. This steers traffic through the firewall rather than directly between spokes, provided VPC/inspection paths and return routes are properly configured.

### 26.2. VPC routes

~~~text
Prod App subnet route table:
  10.70.0.0/16  -> local
  10.80.0.0/16  -> Transit Hub

Shared subnet route table:
  10.80.0.0/16  -> local
  10.70.0.0/16  -> Transit Hub

Inspection routing (logical):
  traffic from TGW -> Firewall inspection -> TGW
  choose proper subnets/ENIs/NVA paths and avoid routing loops
~~~

This example is **incomplete for direct production deployment**. On AWS, a VPC uses specific route tables/subnets tied to TGW attachments and firewall endpoints/ENIs; depending on the product, forcing inspection routing can be intricate. Verify exact TGW, AZ, appliance-mode, and firewall behaviors instead of pointing every direction via a single default route.

### 26.3. Firewall policy and return path

~~~yaml
# Pseudopolicy, not vendor-specific firewall syntax.
flow:
  source: "10.70.0.0/16"
  destination: "10.80.1.53/32"
  protocols: ["udp/53", "tcp/53"]
  action: "allow"
  inspection: "stateful"
  logging: "enabled"

default_between_prod_and_shared: "deny"
dev_to_prod: "deny"
return_flow: "same-inspection-path"
~~~

Verify:
- Does the firewall track state cleanly without unexpected NAT rewriting source IPs?
- Do both request and response traverse the same security enforcement context?
- Do DNS replies reach the source subnet along the right path?
- Do SGs/NACLs on both spokes permit the required traffic?
- Does the firewall deny unapproved ports like 22/5432?
- Do any peering/PrivateLink/alternate VPN paths bypass policy?

**A route table cannot permit `UDP/53` while blocking `TCP/22` within the same IP prefix.** Port filtering must reside in firewalls, SGs, NACLs, or service ACLs.

### 26.4. Path verification tests

- **Positive:** authorized Prod instance → DNS `10.80.1.53` UDP/TCP 53 succeeds.
- **Negative:** Prod → Shared DB TCP/5432 is denied per policy.
- **Negative:** Dev → Prod TCP/443 fails with no route or firewall deny.
- **Symmetry:** firewall logs show matched bidirectional flow/session records.
- **Failover:** one inspection appliance/AZ fails; authorized traffic recovers within target RTO while denied flows stay blocked.
- **Observability:** flow logs and config snapshots prove the intended attachments, tables, and next hops were used.

## 27. Why a correct route table is still not enough

At least seven failure points can break connectivity:

1. **Missing local subnet route** or misassociated subnet route table.
2. **Wrong TGW associated route table**, e.g., Prod accidentally using `RT_DEV`.
3. **Route propagation disabled** or missing prefix.
4. **Security group/NACL** blocking source, destination, port, or return traffic.
5. **Inspection appliance** missing routes, session state, policy, or capacity.
6. **DNS/app configuration** pointing to an unintended IP or port.
7. **Return route** back to source taking another path, altered by NAT or BGP preference.

Conversely, **unauthorized connections can succeed** when:
- Alternate VPC peering or public endpoints exist.
- Dev learns Prod routes via default propagation.
- Firewall rules are overly broad.
- Shared services act as proxies with weak identity checks.
- IPv6 routes remain unprotected.

Testing must therefore cover **connectivity + route paths + authorization + negative cases**.

## 28. Security test matrix for a transit hub

Every test requires an owner, environment, account/project, region/AZ, route table snapshot, timestamp, evidence, and status (**PASSED/FAILED/NOT_RUN/BLOCKED/INCONCLUSIVE**).

| ID | Scenario | Expected outcome | Evidence |
|---|---|---|---|
| T01 | Prod spoke attachment to proper hub/table | Association matches policy | Attachment inventory + RT association |
| T02 | Dev attachment does not propagate to `RT_PROD` | Prod does not learn Dev unintentionally | Propagation snapshot |
| T03 | Approved Prod → Shared DNS | Succeeds through firewall | Route + firewall + DNS logs |
| T04 | Unauthorized Dev → Prod | No route / denied | Route tables + connectivity test |
| T05 | Prod → DB port outside allowlist | Denied despite valid route | SG/firewall logs |
| T06 | Return path from Shared to Prod | Traverses inspection | Bidirectional flow/session logs |
| T07 | Stateful firewall single-AZ failure in lab | Fails over matching policy/SLO | NVA + route + app telemetry |
| T08 | Primary VPN tunnel down | BGP/routes switch to approved backup | Tunnel/BGP events |
| T09 | BGP advertises unapproved prefix in lab | Rejected / not propagated to sensitive domains | Route filters + RT diff |
| T10 | New CIDR overlaps existing spoke | Provisioning blocked/flagged | IPAM/IaC validation |
| T11 | AWS/Azure/GCP route policy drift | Detected with clear owner | IaC diff + cloud audit |
| T12 | Public Internet to management private IP | Unreachable | SG/firewall/route evidence |
| T13 | IPv6 source to restricted Prod endpoint | Matches IPv4 deny policy | IPv6 routes + logs |
| T14 | Shared service DNS failure | Alerts fire and recovery works | DNS/forwarder logs |
| T15 | Authorized Prod → on-prem API | Only approved prefixes and ports pass | VPN/BGP + app logs |
| T16 | Forbidden On-prem → Dev | No route / denied | Hybrid transit RT + firewall |
| T17 | Inter-region peering missing return route | Failure accurately diagnosed | Local/remote RT snapshots |
| T18 | Invalid service mesh mTLS identity | L7/app denies despite L3 route | Mesh + app authorization logs |
| T19 | Kubernetes Pod traffic traverses SNAT | Real workload still traceable | CNI/NAT + flow logs |
| T20 | Egress to private cloud endpoint | Uses intended private path | DNS resolution + flow logs |
| T21 | Workload attempts out-of-policy egress | Blocked | Egress ACL/proxy/firewall logs |
| T22 | Origin ingress outside edge allowlist | Cannot bypass WAF/API gateway | Edge + SG + origin logs |
| T23 | Newly created TGW default table | Does not auto-open broad connectivity | Default settings + guardrails |
| T24 | More specific route beats summary route | Traffic takes approved next hop | Longest-prefix route inspection |
| T25 | Flow logs/SIEM lose ingest | Telemetry-loss alert triggers | Pipeline health checks |
| T26 | Region failover | Security parity in standby region | Positive + negative tests |
| T27 | Network admin alters propagation | Change approval and audit recorded | IAM/cloud audit logs |
| T28 | Heavy egress/NAT load in authorized POC | Within capacity/SLO; no firewall bypass | NAT/NVA metrics |
| T29 | Hybrid client resolves private DNS name | Resolver and routing match policy | DNS queries + flow logs |
| T30 | Firewall policy fail-closed as required | Traffic blocked when inspection unavailable | Change-window test |
| T31 | No TGW route yet alternate PrivateLink exists | Alternate path discovered; app authZ holds | Service endpoint inventory + logs |
| T32 | Post-disaster restore | Routes, keys/certs, monitoring, and denies intact | DR report + logs |

**Do not generate disruptive load or test failures against live production.** Firewall/AZ/BGP failover tests must run in a lab or approved change window with rollback ready.

## 29. Read-only inspection tools and methods

Begin with **inventories and read-only commands**. The examples below do not create, alter, or delete routes. Output includes sensitive identifiers/private IPs; share only within authorized administrative systems.

### 29.1. AWS CLI: inspecting TGW and route tables

~~~bash
# Read-only; verified authorized profile/region
aws ec2 describe-transit-gateways \
  --region ap-southeast-1

aws ec2 describe-transit-gateway-attachments \
  --region ap-southeast-1

aws ec2 describe-transit-gateway-route-tables \
  --region ap-southeast-1
~~~

Outputs can be lengthy. To inspect a specific table in a lab account, common read-only API/CLI calls include:

~~~bash
# Replace tgw-rtb-PLACEHOLDER with your administered resource ID
aws ec2 get-transit-gateway-route-table-associations \
  --region ap-southeast-1 \
  --transit-gateway-route-table-id tgw-rtb-PLACEHOLDER

aws ec2 get-transit-gateway-route-table-propagations \
  --region ap-southeast-1 \
  --transit-gateway-route-table-id tgw-rtb-PLACEHOLDER
~~~

**These are illustrative syntax examples**; exact commands depend on AWS CLI permissions and features in use. Never post real IDs, ARNs, or private topologies publicly. If an account lacks permission to inspect route tables, **do not escalate privileges or borrow unauthorized credentials**.

### 29.2. Inspecting VPC subnet route tables

~~~bash
# Read-only, filterable by your lab VPC ID
aws ec2 describe-route-tables \
  --region ap-southeast-1 \
  --filters Name=vpc-id,Values=vpc-PLACEHOLDER
~~~

Cross-check the **route table associated with the source subnet**, rather than looking at a VPC-wide route list alone. Systems often have multiple route tables and subnet associations.

### 29.3. Inspecting from an authorized Linux workload

~~~bash
# Local OS routes, read-only
ip -4 route show
ip -6 route show
ip rule show

# Check host route selection for an approved internal IP
ip route get 10.80.1.53
~~~

**Host routes reflect only the OS/VM/Pod decision**, not decisions inside the TGW, VPC virtual router, or firewalls. Combine with cloud route tables and flow logs.

### 29.4. Traces and application checks

Send a small request to an authorized lab endpoint, e.g.:

~~~bash
# Lab-only: DNS or HTTPS to an authorized internal resource
getent hosts dns.corp.example
curl --silent --show-error --max-time 5 \
  -I https://api.corp.example/
~~~

Hostnames are placeholders. For TLS, keep **strict certificate validation** rather than disabling checks to force success. Receiving HTTP 403 proves network/TLS reached the app while application authorization denied it—**distinct** from a routing timeout.

### 29.5. Note on traceroute/ping

Firewalls may block ICMP even when TCP/443 works, and managed transit fabrics **may hide intermediate hops in traceroute**. Never treat a missing hop in traceroute as proof a firewall was bypassed; rely on route policies, firewall logs, and flow metadata.

## 30. Symptom-based troubleshooting

### 30.1. Attachment available, yet source cannot reach destination

Check in order:
1. Source VPC subnet route table.
2. Attachment and its associated TGW route table.
3. Which TGW tables contain the destination prefix.
4. Next hops, longest-prefix match, and blackhole routes.
5. Target attachment/AZ and destination VPC routes.
6. SGs/NACLs/firewalls, connection state, and return paths.
7. App listener, TLS, auth, and DNS.

Do not edit SGs/firewalls wholesale before determining whether the fault is **routing** or **authorization**.

### 30.2. Unidirectional traffic only

Likely causes:
- Missing return route or mismatched return route table.
- Undocumented source-IP NAT rewriting.
- Stateless NACL blocking return ephemeral ports.
- Stateful firewall directions hitting different appliances.
- Hybrid BGP picking a different return path.

Compare flow logs across source, destination, TGW, and firewalls for the **same time window**. Never judge return-path health from outbound packet logs alone.

### 30.3. Prod reaches Shared, yet Dev also reaches Prod

Check:
- Does `RT_DEV` contain a direct, summary, or default route to Prod?
- Does the Dev VPC have VPC peering, a private endpoint, or an alternate VPN bypass?
- Does `RT_SHARED` have an overly broad path from shared services back to Prod?
- Are firewalls/SGs missing deny-by-default or mis-scoping identity policies?
- Was a cross-account attachment shared/associated with the wrong route table?
- Is IPv6 bypassing an IPv4 deny?

**This is a segmentation failure**, not proof the TGW is working well.

### 30.4. Failover to region B: app succeeds, inspection logs vanish

Possible causes:
- Region B routes bypass inspection.
- Log collector or firewall B is unconfigured.
- Sensor placement misses traffic after route shift.
- Traffic traverses PrivateLink or direct peering outside the hub.
- SIEM pipeline or endpoint certificates expired.

Verify **data-plane paths and telemetry**, not just HTTP 200 health checks.

### 30.5. Latency increases after centralized egress

Inspect:
- Hairpinning through hubs and cross-AZ/cross-region hops.
- Firewall deep inspection, TLS proxying, and CPU/pps load.
- NAT port exhaustion or connection-reuse issues.
- DNS resolver latency or forwarding loops.
- BGP routing traffic over longer links.
- Packet MTU/fragmentation or packet loss.

Optimize using measurements and security requirements. **Never disable inspection to fix latency** without risk review, approval, and compensating controls.

### 30.6. BGP Established yet on-prem routes still time out

A BGP session being up does not prove the prefix was:
- Advertised by the expected peer.
- Accepted by route filters.
- Propagated to the right transit route tables.
- Added to VPC subnet routes.
- Allowed through firewalls/SGs.
- Given a valid return path from on-prem.

Also check on-prem VRFs, route summarization, IPsec tunnel selectors/transport, and application state.

## 31. Incident runbook: transit routing or route leak

### Phase A — Detection

1. Record **incident time**, region, accounts/projects, attachments, and affected apps.
2. Classify: outage, latency, asymmetry, inspection bypass, route leak, or data exposure.
3. Capture **before/after** configurations for routes, associations, propagations, firewalls, and BGP.
4. Check cloud audit logs for the actor or automation behind the change.
5. Analyze flow logs, firewalls, DNS, app SLOs, and recent tickets/deployments.
6. Estimate impact across Dev/Prod/Mgmt/on-prem and sensitive reachable data.

### Phase B — Containment and impact reduction

- If **route leak**: identify the leaking prefix and attachment, apply scoped narrowing with owner/approval rather than wiping all hub routes.
- If **inspection bypass**: restore the approved control path, block unauthorized alternate paths, and re-verify traffic flows.
- If **firewall/NVA outage**: trigger designed HA/failover; follow approved fail-open/fail-closed policy.
- If **BGP route churn**: coordinate with hybrid network owners, fix source advertisements/filters, and retain logs.
- If **IAM credentials compromised**: revoke/rotate keys, inspect cloud audit logs, and block unauthorized control-plane edits.
- If **production impacted**: restore authorized connectivity without opening Dev→Prod or public Mgmt out of policy.

### Phase C — Recovery

1. Restore baseline route tables, attachment associations, and propagations.
2. Verify VPC subnet routes, SGs/NACLs, inspection, and return paths.
3. Verify DNS, TLS, IAM, and application transactions.
4. Run **positive and negative tests** across all affected route domains.
5. Monitor latency, session drops, route convergence, and cost spikes.
6. Verify multi-AZ/multi-region failback and policy parity.
7. Close the incident only with evidence confirming **availability + segmentation + logging**.

### Phase D — Post-incident review

Assess root causes:
- Which guardrails were missing or ineffective?
- Who held permissions to create overly broad routes?
- Why did a new attachment propagate into the wrong table?
- Were any alternate paths missing from inventory?
- Did monitoring/flow logs detect the issue promptly?
- Did the change include negative tests, rollback plans, and an owner?

Update IaC, IPAM, architecture decision records, audits, and runbooks. Avoid fixing routes manually without eliminating recurring causes.

## 32. Practice scenarios and suggested answers

### Scenario A — Dev and Prod share one route table

An organization attaches all VPCs to one TGW route table with default propagation enabled. Dev instances can establish TCP connections to Prod subnets.

**Answer:** the topology creates broad reachability. Separate route domains/associations and propagations per policy, then reinforce with firewalls/SGs and backend auth. Afterwards, verify **Dev→Prod deny** and **Prod→Shared allow**.

### Scenario B — Route propagated yet App still times out

Prod's attachment propagates `10.70.0.0/16` into `RT_SHARED`, yet Prod→Shared requests time out.

**Answer:** propagating Prod into `RT_SHARED` helps **attachments associated with `RT_SHARED` route back to Prod**; it does not give Prod a route to Shared. Inspect **`RT_PROD` associations**, source VPC routes, SGs, and return paths.

### Scenario C — Firewall inspection sees no traffic

Dev, Shared, and the firewall all have TGW attachments, yet Dev–Shared traffic never appears in firewall logs.

**Answer:** merely adding an inspection attachment does not service-chain flows. Configure route tables to force traffic through the firewall in both directions and remove alternate route/peering bypasses.

### Scenario D — Stateful firewall drops responses

Requests traverse Firewall AZ 1 while responses return via Firewall AZ 2 without session-state synchronization.

**Answer:** asymmetric path. Inspect AZ routing, attachment appliance mode where supported, firewall vendor deployment, NAT, and bidirectional routes. Never fix by adding an "allow-all response" bypass.

### Scenario E — Cloud NAT works while IPv6 bypasses

IPv4 egress traverses TGW/firewall/NAT, yet apps receive AAAA records and connect directly over IPv6 outside inspection.

**Answer:** incomplete dual-stack design. Inspect `::/0`, IPv6 firewalls, DNS AAAA records, egress-only gateways where used, and endpoint policies. Test IPv4 and IPv6 separately.

### Scenario F — BGP accidentally advertises `0.0.0.0/0`

An on-prem router advertises a default route unexpectedly; cloud workloads switch next hops and lose Internet connectivity.

**Answer:** route leak/traffic hijack from weak routing filters. Implement prefix filters, default-route governance, BGP auditing, rollback, and outbound-path acceptance testing instead of merely restarting the VPN.

### Scenario G — Partner CIDR overlaps Production

A partner uses `10.70.0.0/16`, clashing with Prod VPC. TGW cannot distinguish targets by destination IP alone.

**Answer:** implement IPAM/renumbering or design translation/proxies/private APIs with explicit identity. Never configure two next hops for identical CIDRs expecting the router to infer the tenant.

### Scenario H — VPC attachment spans only one AZ

A VPC runs workloads across two AZs, yet attachment/subnet routing only handles paths from one AZ as designed; traffic fails selectively in the other zone.

**Answer:** verify attachment AZ coverage, source route tables, cloud provider semantics, and inspection topology. "TGW available" does not guarantee multi-AZ completeness.

### Scenario I — Kubernetes Pod logged as Node IP

A Pod calls on-prem through transit; TGW logs record the node IP instead of the Pod IP.

**Answer:** CNI/SNAT can translate source addresses. Correlate node/Pod/namespace metadata, egress gateway/NAT mappings, and service identity rather than mapping an IP directly to a user.

### Scenario J — On-prem reaches Shared DNS, yet API calls fail

Hybrid VPN and BGP are up, and private DNS returns the right IP. HTTPS calls to the API time out or return 403.

**Answer:** separate **routes/SGs/firewalls/TLS** from application authorization. Valid DNS does not guarantee reachability. A 403 may be legitimate authorization denial—never open firewalls blindly.

### Scenario K — Centralized firewall saturates

Routing bulk backups and artifact downloads through one NVA saturates CPU/pps, raising Prod API latency.

**Answer:** perform capacity planning, scaling/HA, traffic classification by trust/policy, and egress controls. Offload bulk flows through approved architecture rather than bypassing all inspection.

### Scenario L — Region B route table opens Dev→Prod

DR failover returns API 200s, yet the standby TGW still holds wide default associations and propagations.

**Answer:** security parity failed. Apply IaC/policy checks and negative tests in DR, fixing associations/propagations before declaring failover ready.

### Scenario M — Shared service becomes a pivot

Dev has no route to Prod, yet reaches a shared proxy that holds Prod access and performs no caller identity check.

**Answer:** route isolation was bypassed **via an application-layer proxy**. Enforce authorization on the shared service, service identities, resource scopes, and proxy egress policies.

### Scenario N — Route deleted yet traffic still flows

An admin deletes the Dev→Prod TGW route, yet an API remains reachable through a private endpoint or separate peering link.

**Answer:** an alternate network path exists. Inventory service endpoints, peerings, public LBs, VPNs, and application proxies; routing controls govern only paths in their own domain.

### Scenario O — NIDS misses intra-cluster east–west traffic

An NIDS at the TGW sees zero traffic between Pods inside the same VPC/cluster.

**Answer:** intra-cluster traffic flows through the local CNI without crossing the transit hub. Use CNI/mesh flow telemetry, endpoint sensors, and in-cluster policies.

### Scenario P — Ping fails while HTTPS succeeds

An instance cannot ping an API across the hub, yet HTTPS/TLS succeeds with HTTP 200.

**Answer:** firewalls/SGs may block ICMP independently of TCP/443 while routing works cleanly. Test the exact target protocol, service, and policy instead of relying solely on ping.

## 33. Common mistakes

1. **Attaching all VPCs to a hub and calling it segmented.** Transit connectivity and segmentation are distinct decisions.
2. **Enabling default association/propagation for every attachment.** Expands routes beyond business needs.
3. **Confusing association with propagation.** Ingress attachment traffic always consults its associated table.
4. **Checking TGW routes while forgetting VPC subnet routes.** Sources never send packets to TGW.
5. **Configuring forward routes while forgetting return routes.** TCP/DB/app flows still time out.
6. **Assuming a central firewall inspects all traffic.** Direct routes or alternate paths may bypass it.
7. **Skipping stateful symmetry checks.** Return packets hitting a different firewall drop.
8. **Assuming appliance mode turns TGW into a firewall.** Appliance paths, HA, and policies still apply.
9. **Separating Dev/Prod via routes while leaving an unauthenticated shared proxy.** Proxies become pivots.
10. **Opening `10.0.0.0/8` to all private workloads.** Overly broad trust domain.
11. **Treating NAT as a substitute for firewalls and authorization.** NAT is only an address-translation function.
12. **Failing to manage CIDR overlap.** BGP and route tables break or misroute.
13. **Carelessly advertising default routes over BGP.** Causes traffic hijacks or outages.
14. **Deploying unmanaged full-mesh peering.** Links and policies grow rapidly and defy audits.
15. **Assuming VPC peering is automatically transitive.** Providers limit it; design appropriate transit.
16. **Treating GCP Cloud Router as a data-plane TGW.** Its BGP/control-plane role differs.
17. **Treating Azure Virtual WAN like basic VNet peering.** Hub/routing intent has distinct semantics.
18. **Building a single-AZ inspection tier.** An AZ failure causes a total outage.
19. **Ignoring cross-AZ/cross-region charges.** Data processing costs spike unexpectedly.
20. **Overlooking IPv6.** `::/0` can bypass IPv4 egress controls.
21. **Concluding routes work just because DNS resolves.** Reachability to the resolved IP may still fail.
22. **Assuming routing to a private endpoint authorizes the API.** Service identity/authZ is still needed.
23. **Trusting workloads solely by private IP.** Internal compromises remain dangerous.
24. **Misplacing firewall enforcement hops.** Traffic skirts sensors.
25. **Assuming SGs and NACLs behave identically across clouds.** Statefulness differs.
26. **Skipping intra-spoke microsegmentation.** TGW does not govern intra-VPC traffic.
27. **Ignoring Pod SNAT/CNI overlays.** Attribution and policies break.
28. **Omitting IAM guardrails on route edits.** One leaked key carries massive blast radius.
29. **Allowing route drift outside IaC.** Regions and DR diverge silently.
30. **Checking only attachment Available or BGP Established.** Never proves end-to-end app health.
31. **Testing only positive flows.** Dev→Prod leaks go unnoticed.
32. **Relying solely on ping/traceroute.** ICMP or managed fabrics hide full behavior.
33. **Failing to monitor log drops.** Shifted traffic blinds SOC.
34. **Skipping failback testing.** Route flapping or broken sessions strike during recovery.
35. **Treating backups/artifacts identically to sensitive APIs.** Misaligns threats, cost, and SLOs.
36. **Leaving attachments/prefixes unowned.** Nobody knows if legacy routes are still required.
37. **Lacking trust-revocation plans in multi-account shared hubs.** Former tenants retain routes.
38. **Applying broad route edits without rollback plans.** Outages and security regressions drag on.

## 34. Transit gateway hub-and-spoke design and operations checklist

- [ ] Architecture diagram covers **hub, spokes, attachments, route tables, inspection, egress, and hybrid paths**.
- [ ] Every spoke has an owner, environment, CIDR/IPAM entry, and data classification.
- [ ] Explicit **trust boundaries** separate Prod, Dev, Mgmt, Shared, Partner, and On-prem.
- [ ] Policy intent specifies **source→destination→port→identity**, never just "allow internal".
- [ ] Transit route table associations match each attachment.
- [ ] Route propagation targets only approved tables.
- [ ] Default association/propagation settings are reviewed and guarded.
- [ ] Static, blackhole, and summary routes are checked for longest-prefix behavior.
- [ ] Source/destination VPC subnet routes and return paths are complete.
- [ ] **Dev→Prod** is blocked at L3 plus matching firewalls and identity controls.
- [ ] Alternate paths are inventoried: peering, PrivateLink/private endpoints, VPNs, proxies, public LBs.
- [ ] Centralized inspection actually sits on both forward and return paths.
- [ ] Stateful firewalls ensure symmetry, multi-AZ placement, capacity, and HA.
- [ ] TGW appliance mode and vendor routing behaviors are verified where needed.
- [ ] Fail-open vs. fail-closed behavior is explicitly approved per asset tier.
- [ ] Internet egress enforces NAT, firewall/proxy, DNS, and logging policies.
- [ ] IPv4/IPv6 policies, `0.0.0.0/0`, `::/0`, and DNS AAAA records are tested.
- [ ] Private DNS zones, forwarding, resolver endpoints, and TTL/failover settings are aligned.
- [ ] On-prem VPN/private links enforce BGP prefix filtering and tested backups.
- [ ] Zero overlapping CIDRs exist outside approved NAT/proxy designs.
- [ ] Multi-AZ/multi-region topology and security parity are verified.
- [ ] Kubernetes/Pod/service traffic is controlled at CNI/mesh/egress layers when bypassing the hub.
- [ ] Least-privilege IAM protects network routing, attachments, firewalls, and DNS control planes.
- [ ] Change approvals, IaC diffs, route policy checks, and rollback plans are in place.
- [ ] Flow logs, firewall logs, cloud audit, DNS, and app-level correlation are operational.
- [ ] Alerts trigger on route drift, BGP prefix changes, unexpected propagation, and log loss.
- [ ] Capacity/cost tracking monitors TGW, NVA, VPN, NAT, and cross-zone transfers.
- [ ] Positive tests verify Prod→Approved Shared/On-prem services.
- [ ] Negative tests verify Dev→Prod, Internet→Mgmt, and unauthorized egress blocks.
- [ ] Route symmetry is verified across real TCP, UDP, TLS, and service-identity flows.
- [ ] Failure/failback tests cover AZs, firewalls, VPN links, DNS, and regions within approved scope.
- [ ] Incident runbooks exist for route leaks, inspection bypasses, and availability outages.
- [ ] Route tables and policy exceptions undergo periodic review as apps evolve.
- [ ] TGW active status, successful ping, or HTTP 200 alone is never treated as complete security proof.

## 35. Summary

**Transit gateways and hub-and-spoke architectures** organize cloud networking into explicit connectivity domains, centralize hybrid routing, share services, and steer traffic for inspection. Yet **a hub is a routing tool, not a firewall or Zero Trust control**. Effective security depends on route table associations/propagations, VPC subnet routes, return paths, inspection paths, security groups, identities, and application authorization.

Within **SECURITY_NETWORK_SECURITY**, secure design must **isolate Prod/Dev/Mgmt/Shared, enforce least privilege, prevent route leaks and unmonitored alternate paths, keep stateful inspection symmetric, govern DNS/IPv6/egress/hybrid links, lock down IAM control planes, and verify multi-AZ/multi-region failover**. A hub-and-spoke architecture proves its value only through **real network telemetry and comprehensive testing of both allowed and denied flows**, never through topology diagrams or active attachment counts alone.
