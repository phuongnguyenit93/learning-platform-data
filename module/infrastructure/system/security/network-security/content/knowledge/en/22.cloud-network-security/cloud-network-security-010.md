# Cloud Firewalls and Managed Network Controls

**Cloud firewalls** are a class of network traffic control mechanisms in cloud infrastructure, typically based on source, destination, protocol, port, network zone, workload identity, and in some cases payload content or application attributes. **Managed network controls** are network controls whose operational infrastructure is partially or wholly managed by the cloud provider—such as distributed workload firewalls, network ACLs, centralized firewall services, DNS filtering, WAFs, DDoS protection, private connectivity controls, and path-analysis tools.

Unlike a physical firewall sitting at a data center's Internet perimeter, cloud networks have many simultaneous connectivity paths: from the Internet into load balancers, between VMs in the same VPC/VNet, across projects/accounts, from workloads to cloud-managed services, or across VPNs, private links, and hybrid connections. A policy governing only **Internet ingress** can miss **east–west traffic** or **egress**. Conversely, a workload inside a private subnet can still send data outbound via NAT, proxies, or endpoints if policies permit it.

Within the **Cloud Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, cloud firewalls serve as one layer in a defense-in-depth architecture combined with **network segmentation, VPNs, TLS, DNS controls, IDS/IPS, IAM, API authorization, monitoring, and configuration governance**. This lesson focuses on pinpointing where each policy actually enforces, selecting appropriate managed controls, and proving via testing that authorized traffic takes the intended path while out-of-policy traffic is blocked.

> **Core principle:** **Having a route does not mean access is permitted; blocking a route does not replace a security policy; having private connectivity does not grant data permissions.** Paths, traffic filters, identities, and permissions at the target system must all be verified together.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **security groups/instance firewalls, subnet network ACLs, cloud network firewalls, NGFWs, WAFs, DNS firewalls**, and DDoS protection by layer and enforcement scope.
2. Explain **shared responsibility** across cloud policy configuration, managed service operations, and workload patching.
3. Analyze **ingress, egress, east–west, north–south**, and hybrid traffic within a VPC/VNet.
4. Distinguish **stateful** vs. **stateless filtering**, connection tracking, return directions, and provider-specific rule ordering.
5. Design **default deny, least privilege**, application/data/management segmentation, egress constraints, and internal cloud-service controls.
6. Explain why **route tables, NAT, Internet gateways, private endpoints, peering, and transit hubs** never replace firewalls or IAM.
7. Determine placement for **managed NGFW/IDS/IPS/TLS inspection** on flows that genuinely traverse it, plus asymmetric-routing risks.
8. Protect **Kubernetes, autoscaling workloads, serverless, and API gateways** with controls matched to their abstraction layer.
9. Establish **IaC/policy-as-code, drift detection, exception lifecycles, and approved change workflows**.
10. Design **flow logs, firewall logs, DNS logs, and alerts**, test both allows and denies, and troubleshoot misconfigured rules without causing wide outages.

## 2. Shared responsibility: what does the provider manage vs. the customer?

Cloud managed services reduce physical appliance upkeep, yet **do not mean the provider writes business-specific security policies automatically**. Responsibility splits also vary by service type and contract.

| Area | Cloud provider typically manages | Cloud customer is typically responsible for |
|---|---|---|
| Physical infrastructure, core fabric | Data centers, hardware, and service delivery layer | Evaluating SLAs and compliance requirements |
| Distributed firewall service | Execution fabric, APIs, and service availability per product | Choosing sources/destinations, protocols, rules, target objects |
| Managed network firewall | Control/data plane per service scope | Policies, route steering, HA, preventing bypass flows |
| VPC/VNet, subnets, routes | Virtual networking primitives | Designing CIDRs, routing, connectivity, and segmentation |
| TLS endpoints/certificates | May offer issuance/management services | Configuring names, trust, renewals, backend validation |
| IAM | Identity/authorization platform | Least privilege, separation of duties, MFA, access keys |
| Logs/monitoring | Collection and storage tools per product | Enabling right sources, retention, log protection, investigation |
| Customer-run workloads | Varies across IaaS/PaaS/SaaS | Patching apps, hosts, containers, secrets, and data rights |

### 2.1. IaaS, PaaS, and SaaS have different control planes

- **IaaS VMs:** the organization usually controls VPC/VNet, security groups/NSGs, route tables, host firewalls, and guest OSes.
- **Managed containers/Kubernetes:** requires evaluating cloud networking, CNIs, NetworkPolicies, ingress, service identities, and control planes together.
- **PaaS databases or object storage:** may use private endpoints, resource policies, service firewalls, IAM, and encryption; customers cannot always manage an OS-level firewall inside the service.
- **SaaS:** mostly forbids editing the provider's network firewalls; controls rely on tenants, conditional access, identity, DLP, and built-in service settings.

**Do not use a single VM checklist for all cloud services.** Where firewalls can be configured and how enforcement is verified change by product.

## 3. Cloud network traffic flow model

A cloud architecture must account for at least four traffic directions:

| Flow | Example | Typical risks | Suggested controls |
|---|---|---|---|
| **North–south ingress** | Internet → public load balancer → API | Exposed backends, scanning, HTTP abuse | DDoS protection, WAF, edge policies, workload firewalls |
| **North–south egress** | VM → NAT/Internet → external service | Data exfiltration, C2 beacons, malicious package pulls | Egress allowlists, DNS controls, firewalls/proxies, telemetry |
| **East–west** | App VM → DB VM; pod → pod | Lateral movement, cross-tenant access | Security groups, microsegmentation, K8s NetworkPolicy, workload auth |
| **Hybrid/cross-network** | On-prem → VPN/leased line → cloud | Overly broad CIDRs, route leaks, blended trust zones | Network firewalls, route policies, segmentation, identity |

### 3.1. Layered architecture example

~~~mermaid
flowchart TB
    INTERNET["Internet / untrusted"] -->|"HTTPS 443"| EDGE["Cloud DDoS protection / WAF / Public LB"]
    EDGE -->|"Only approved backend ports"| APP["Private Application subnet"]
    APP -->|"Only TCP 5432 from app identity"| DB[("Private Data subnet")]
    APP -->|"Egress per policy"| EFW["Managed Egress Firewall / Proxy"]
    EFW --> NAT["NAT / Public Egress"]
    NAT --> INTERNET
    APP -->|"Private endpoint + IAM"| PAA["Managed cloud service"]
    ONPREM["On-prem / branch"] -->|"VPN / private circuit"| HUB["Transit hub / routing controls"]
    HUB -->|"Controlled hybrid flows"| APP
    MGMT["Management / Bastion / PAM"] -->|"Approved admin access"| APP
    EDGE -. "Access and WAF logs" .-> SOC["SOC / SIEM"]
    EFW -. "Flow/alert logs" .-> SOC
    APP -. "Workload/app logs" .-> SOC
~~~

This diagram illustrates **logical roles**, not a mandate that all flows traverse one appliance or route. **Verify exact routing paths** to know whether a centralized firewall actually sees traffic between two resources.

### 3.2. Trust zones based on data, not CIDR alone

One VPC can hold public apps, internal jobs, databases, and management hosts. **Sharing a VPC does not mean sharing a trust level.** Partition zones by function and data sensitivity:

1. **Edge/DMZ:** receives public connections.
2. **Application:** services executing business logic.
3. **Data:** databases, storage, and sensitive backends.
4. **Management:** bastions, admin endpoints, automation.
5. **Security/shared services:** DNS resolvers, PKI, log collectors, egress proxies.
6. **Partner/hybrid:** external organizations or on-prem sites connecting to the cloud.

Build an **authorized flow matrix** across zones, then map it to controls and enforcement points supported by the cloud platform.

## 4. Firewall layers and managed network controls

| Control | Typical layer/attachment point | Strengths | Does not replace |
|---|---|---|---|
| **Security group / workload firewall rule** | Attached to NIC/VM/instance or service object per product | Distributed filtering by source/dest/port and workload | WAF, record-level authZ, off-path egress |
| **Subnet network ACL** | Subnet boundaries or network constructs per platform | Additional guardrail; can support ordered allow/deny | User identity/roles, HTTP inspection |
| **Managed network firewall / NGFW** | Network hop steered by routing | Centralized policies, stateful filtering, IPS, domain/app controls where supported | Flows not routed through it |
| **WAF** | HTTP(S) at CDN/LB/API gateway/proxy | Inspects HTTP attack patterns and app-layer rules | General TCP/UDP filtering, object-level authZ |
| **DNS firewall / resolver policy** | DNS queries from workloads using managed resolvers | Blocks/monitors specific domains or categories | Direct-IP connections, unmanaged DoH, IAM |
| **Cloud DDoS protection** | Edge/network services per product | Absorbs/mitigates volumetric/protocol floods | App vulnerabilities and internal access controls |
| **Kubernetes NetworkPolicy / microsegmentation** | Pods/workloads or CNI overlays | Flexible east–west constraints | Cloud firewalls, TLS identity, API permissions |
| **Private endpoint / service endpoint** | Connections to managed services per product model | Cuts public transit and scopes entry points | IAM/resource policies, data operations control |
| **Route tables, NAT, gateways** | Forwarding paths and address translation | Connects networks and steers traffic to inspection | Application authorization decisions |

**Names denote functional categories, not identical provider implementations.** Many products blend layers or bind rules to different resource types.

### 4.1. Conceptual examples across platforms

- On **AWS**, common primitives include **Security Groups**, **Network ACLs**, **AWS Network Firewall**, WAF, and DDoS protection services.
- On **Azure**, common controls include **Network Security Groups**, **Azure Firewall**, edge/Application Gateway WAF, and DDoS protection.
- On **Google Cloud**, common mechanisms include **VPC firewall rules/firewall policies**, **Cloud NGFW** services, edge WAF/DDoS, and workload network policies.

Product names and limits evolve; **never transfer rule evaluation order or statefulness semantics verbatim from one cloud to another**. Read current service documentation, verify endpoint types, and check exact enforcement mechanics.

## 5. Stateful vs. stateless filtering

### 5.1. Stateful firewalls

**Stateful filtering** tracks accepted connection state to handle related packets, typically letting return traffic back without mirrored rules in both directions. However, how state is tracked and defined **depends on protocol, product, and connection-tracking limits**.

For example, a workload allowed to initiate TCP/443 to an API has its return packets matched automatically by a stateful firewall. That **does not permit the API to initiate brand-new connections back to the workload**.

### 5.2. Stateless network ACLs

**Stateless filtering** evaluates packets against rules without stateful connection tracking like a stateful firewall. Allowing client TCP/443 to a server through a stateless checkpoint often requires explicit rules for **both request and return ports**, depending on design.

For instance, in stateless subnet NACLs, outbound rules must account for **ephemeral client ports** on return traffic, not just inbound destination 443. Ephemeral port ranges **differ across OSes, services, and environments**—never assume one universal range for all systems.

### 5.3. Comparison

| Attribute | Stateful | Stateless |
|---|---|---|
| Tracks session state | Yes, within product capabilities | No, or lacks connection-tracking semantics |
| Return traffic | Often matched automatically | Typically requires explicit reverse-direction rules |
| Rule ordering dependency | Varies by engine and policy | Many products evaluate explicit order/priority |
| Ideal placement | Workload security, service firewalls | Certain subnet ACLs, basic packet filters |
| Security considerations | State tables, asymmetric routes, timeouts | Ephemeral ports, both directions, priority/deny logic |

**Never assume "stateful = no egress policy needed".** Even if return traffic is tracked, **initiating outbound connections** still requires policies aligned with egress controls.

### 5.4. Wrong vs. right examples

**Wrong:** permitting inbound TCP/443 to a web server and believing outbound connections initiated from that server to the Internet are auto-permitted simply because the firewall is stateful.

**Right:** distinguish allowed inbound sessions from **new outbound connections initiated by the server**. Separate egress rules still govern updates, external APIs, or blocking unwanted outbound calls.

## 6. Rule evaluation, default behavior, and priority

When designing policies, answer:

- Do rules support explicit **allow and deny**, or allow-only?
- What is the default action when **no rule matches**?
- Does evaluation use **first match**, lowest priority number first, hierarchy, or another model?
- Are **inherited/org-level policies** evaluated before local rules?
- Are there implied rules, state entries, or provider-created exceptions?
- Can rules target **workload groups, tags, service identities, or only IP/CIDRs**?
- Do rules attach to **NICs, VMs, subnets, VPCs, transit attachments, workloads**, or upstream gateways?

### 6.1. Default deny is a goal, not an assumption

**Deny by default** means only approved flows pass. Yet some platforms ship with **default egress allow** or network-level implied rules. Some rule groups implicitly drop unmatched traffic, while others follow hierarchical inheritance.

Verify the **effective policy** in runtime rather than reading IaC files for just one resource group. One VM may simultaneously fall under NIC rules, subnet rules, hierarchical policies, central firewalls, and host firewalls.

### 6.2. "Temporarily allow all" must be bounded

During outages, a **`0.0.0.0/0 → any:any allow`** rule restores connectivity at the cost of breaking segmentation. Any approved emergency exception requires an **owner, justification, ticket, expiration, minimal scope, and tested rollback**. Never leave emergency rules permanent.

### 6.3. Rule shadowing and policy conflicts

**Rule shadowing** occurs when an earlier broad rule matches first, rendering narrower rules below it inert (in ordered engines). Examples include:

- A broad allow rule overriding a lower specific deny rule.
- An organization-level rule blocking traffic permitted by a local security group.
- A subnet ACL dropping return traffic allowed by a workload firewall.
- A tag-based policy failing to match because a workload lost its tag or moved networks.

**Conclusions must rely on effective-rule analysis and live tests**, not rule names.

## 7. Security groups and distributed workload firewalls

Platforms often provide **security groups** or equivalent constructs near workloads, reducing the need to hairpin every east–west flow through a central appliance.

### 7.1. Benefits

- Policies bind to **workload roles**, rather than brittle IPs that churn during autoscaling.
- Restricts **app-tier → db-tier** without opening whole subnets.
- Enforces segmentation close to the VM/NIC or service per product design.
- Easier management via IaC, labels/tags, resource groups, or supported group references.

### 7.2. Caution with source/destination references

A rule like "source = app group" behaves differently per cloud depending on VPC, peering, and network scope. Never assume it checks user identity or TLS certificates. **Firewall group membership identifies assigned network resources**, not application AuthN.

When using IP/CIDRs, account for **autoscaling, ENI swaps, load balancer IPs, NAT, and dynamic IPs**. Reference-based rules adapt better, yet require strict permissions over tag/group assignment so untrusted workloads cannot self-label as `app-tier`.

### 7.3. Traffic matrix example

| Source role | Destination role | Protocol/port | Expected decision |
|---|---|---|---|
| Public load balancer | Web/app instances | TCP 8443 | Allow for intended service |
| App instances | Database | TCP 5432 | Allow from approved app-tier only |
| Internet | Database | TCP 5432 | **Deny** |
| App instances | Management SSH | TCP 22 | **Deny** outside approved admin flows |
| Bastion/PAM | Managed app instances | TCP 22 or approved admin port | Conditional allow |
| App instances | Approved egress gateway | TCP 443 or needed ports | Allow within controlled scope |

Ports above are examples; real systems must derive rules from **service inventories** and actual dependencies. Do not fall back to broad subnets when accurate role references exist.

## 8. Subnet-level Network ACLs

Network ACLs add **broad subnet-level filtering**, though they are poorly suited for expressing fine-grained application rules. On some platforms, these ACLs are stateless and require rules in both directions.

### 8.1. Appropriate roles

- Blocking clearly unauthorized sources, destinations, or protocols at subnet edges.
- Defense in depth if a workload security rule is misconfigured.
- Restricting connection directions across zones of differing trust levels.
- Network-level containment under approved incident procedures.

### 8.2. Limitations

- Hard to manage **ephemeral port ranges** across diverse traffic and OSes.
- Prone to outages from rule ordering, implicit denies, or missing return rules.
- Unaware of user identities or application permissions.
- Must verify true enforcement scope: intra-subnet traffic between two workloads may bypass subnet ACLs depending on product.

**Subnet ACLs alone cannot protect data** if applications or IAM accept unauthorized requests.

## 9. Managed network firewalls and cloud NGFWs

A **managed network firewall** lets organizations enforce centralized policies across specific paths, potentially offering **stateful packet inspection, domain-based rules, intrusion detection/prevention, or threat feeds** depending on product.

### 9.1. Deployment placements

Common patterns:

- **Centralized egress inspection:** private workloads steer outbound traffic through a firewall/proxy before the Internet.
- **Hub-and-spoke inspection:** spoke networks connect via a hub where the firewall inspects hub-routed flows.
- **Ingress inspection:** public or hybrid traffic traverses a firewall at designated entry points.
- **East–west inspection:** sensitive zones communicate across paths steered through firewalls.

~~~mermaid
flowchart LR
    A["App VPC/VNet A"] -->|"Controlled route"| HUB["Transit Hub"]
    B["App VPC/VNet B"] -->|"Controlled route"| HUB
    ONP["On-prem VPN/private circuit"] --> HUB
    HUB -->|"Steered traffic"| FW["Managed Network Firewall"]
    FW --> INTERNET["NAT/Internet egress"]
    FW --> DB["Sensitive shared services"]
    FW -. "Alert/flow logs" .-> SIEM["SIEM / Security Analytics"]
~~~

**The diagram does not guarantee all A → B traffic hits the firewall.** Direct peering, private endpoints, or off-hub routes bypass central inspection.

### 9.2. Routing symmetry and connection tracking

Stateful firewalls typically require **requests and responses to traverse the same state context** to track sessions reliably. Routing outbound packets via Firewall A while return packets take a direct path or hit Firewall B without shared state causes drops or inspection gaps.

Verify:

1. **Forward paths** and **return paths** at every hop.
2. Whether NAT/SNAT rewrites source IPs or ports.
3. Cross-AZ/region routing and the service's stateful inspection behavior.
4. Whether **failover** preserves expected routes, policies, and connection state.
5. Whether IPv6, hybrid, intra-subnet, or private-endpoint flows traverse the same control point.

### 9.3. Managed does not mean "sees all traffic by default"

A managed firewall can run cleanly with hundreds of rules yet **protect nothing that avoids its path**. When auditing, never stop at "is a managed firewall deployed?"—ask **which critical flows actually route through it, which policies take effect, and which logs prove it?**

## 10. NGFW, IDS/IPS, and TLS inspection: capabilities and limits

### 10.1. Stateful filtering and application awareness

Some managed firewalls provide:

- Stateful protocol/port connection analysis.
- Application categorization or domain filtering per product mechanisms.
- IDS/IPS signatures, threat intelligence, or network threat detection.
- Egress filtering by managed source/destination groups.
- TLS inspection when decryption, certificates/trust policies, and deployment approvals align.

**Not every cloud firewall includes full NGFW features**, and "domain allowlists" often rely on DNS, SNI, or protocol metadata—never assume they inspect arbitrary IP connections or opaque end-to-end encrypted flows.

### 10.2. IDS differs from IPS

**IDS** observes and alerts; **IPS** can block or drop per policy when placed inline. A system running in **alert-only** mode provides detection, not equivalent prevention to an **enforcing** IPS.

### 10.3. TLS inspection is not unconditional

When HTTPS is encrypted, standard firewalls cannot read full HTTP payloads from IP/port alone. **TLS decryption/inspection** requires deliberate trust and compliance design, often distributing organizational trust anchors to clients or using authorized proxies.

Risks to evaluate:

- Protecting CA private keys and data privacy.
- **mTLS, certificate pinning, QUIC/HTTP3, or ECH** can break or bypass decryption depending on product.
- Latency, capacity, HA, and fail-mode impacts.
- Sensitive flows prohibited from decryption or incompatible protocols.
- Properly **re-validating upstream server TLS** rather than only decrypting client-side legs.

**Never disable certificate validation or deploy untrusted root CAs** just to make TLS inspection work.

## 11. WAF and DDoS protection in cloud architecture

**WAF** operates at HTTP(S) on CDNs, application gateways, API gateways, or proxies. It filters suspicious HTTP patterns yet does not protect all TCP/UDP flows inside a VPC/VNet.

| Risk | Protection layers to consider |
|---|---|
| Malicious HTTP requests to public APIs | WAF, gateway validation, application controls |
| SYN floods or volumetric floods | Edge/network DDoS protection, capacity, upstream mitigation |
| Database TCP port directly exposed | Security groups/NSGs, subnet/network firewalls, private access |
| Workloads exfiltrating to unapproved domains | Egress firewalls/proxies, DNS/network policies, IAM/data controls |
| Valid user token reading another tenant | Application authorization, data policies |
| Detecting lateral movement | East–west controls, IDS/IPS, EDR, logs |

### 11.1. Protecting the origin

If a CDN/WAF sits in front of a public origin, **prevent direct origin access** whenever required by design. A public IP, alternate LB, IPv6 listener, or side route lets attackers bypass the WAF. Use **network restrictions, private connectivity, and mTLS/origin auth** per platform rather than hiding the origin only in DNS.

### 11.2. Rate limiting and abuse prevention

WAF/API-gateway rate limits throttle requests by IP, identity, token, or route, though they do not fix authorization flaws. Behind CDNs/NAT, confirm **real client IPs come from a trusted proxy chain**; never trust raw client-supplied `X-Forwarded-For` headers.

### 11.3. Availability trade-offs

Overly strict WAF/IPS rules block real users; loose rules raise exposure. Use **observe-only/canary** staging where supported, tracking false positives, change tickets, and rollback paths.

## 12. Route tables, NAT, and Internet gateways are not firewalls

Successful network paths require **valid routes**, **working gateways/links**, and **permissive firewall policies**. Separate two questions:

- **Routing:** which next hop receives the packet?
- **Policy enforcement:** is the packet or session permitted across this boundary?

### 12.1. Internet gateways and NAT

In cloud architectures, an **Internet gateway** connects a VPC/VNet or network tier to the Internet per product rules. **NAT** translates addresses/ports for eligible traffic, typically letting private workloads share public egress IPs for outbound calls.

**NAT does not replace stateful firewalls, DNS filtering, or API authorization.** Having no public IP on a VM does **not stop it from initiating outbound Internet connections**. If its subnet routes `0.0.0.0/0` to a NAT/gateway and outbound rules permit it, malware on that VM can still phone home.

### 12.2. Example table: paths vs. permissions

| Route | Effective firewall/policy | Expected outcome |
|---|---|---|
| Route exists App → DB | Deny TCP 5432 | Cannot reach DB |
| Route exists App → DB | Allow TCP 5432 from right source | TCP succeeds; DB still requires auth |
| No route to DB | Allow on security group | Unreachable despite allow rule |
| App has default route via NAT | Allow-all egress | Can reach arbitrary external targets |
| App routes via managed firewall | Firewall blocks domain/target | Blocked if traffic actually traverses firewall |

**A successful TCP handshake proves only that network paths and policies permitted L4 connectivity**, not that an app or user is authorized to access data.

### 12.3. NAT changes how logs look

Behind NAT, many workloads share a single **public source IP** to external services. Egress logs recording only the public IP cannot identify which instance connected; combine **VPC/workload flow logs, NAT translation logs where available, timestamps, ports, and identities**.

Where NAT resolves overlapping CIDRs, correlation and debugging grow harder. Track **pre- and post-translation addresses** carefully to avoid mis-scoping firewall rules.

## 13. Egress control and preventing data exfiltration

**Egress** is traffic initiated by internal workloads toward targets outside a defined zone. Typical web backends only need specific outbound calls—partner APIs, package updates, managed DNS, and telemetry—not **arbitrary access to all IPs and ports**.

### 13.1. Design principles

1. Inventory **required egress destinations** with service owners.
2. Steer traffic through **appropriate checkpoints**: distributed firewalls, proxies, managed egress firewalls, or endpoint policies.
3. Specify **protocols/ports, destinations, and service identities** per platform capabilities.
4. Restrict direct Internet egress from sensitive workloads.
5. Govern **DNS resolvers**, DNS-failure fallbacks, and prevent direct-IP or unmanaged DoH bypasses.
6. Log allows/denies, enforce change approval for new destinations, and test dependencies.

### 13.2. IP allowlists vs. domain allowlists

- **IP allowlists** work when targets hold stable, managed IPs, whereas CDNs and managed services rotate IPs frequently.
- **Domain/FQDN allowlists** fit modern apps better yet rely on DNS, TLS/SNI, or firewall inspection capabilities—and **do not inherently filter raw IP connections**.
- **Application identities / managed service endpoints** can bind access to specific services, subject to provider features.

Never treat a matching partner domain name as proof the app connected to the **authentic TLS peer**; clients must verify server certificates at the TLS layer.

### 13.3. Common bypass paths

- Instances holding public IPs and Internet routes outside the central firewall.
- Newly created subnets lacking routes to egress inspection.
- Workloads using **IPv6** to reach the Internet while filters check only IPv4.
- DNS firewalls enforcing only on default resolvers while apps use custom resolvers/DoH.
- Private endpoints/service paths bypassing NGFWs, needing dedicated resource policies.
- Autoscaling placing instances into subnets with looser defaults.

Egress security therefore demands a **network coverage matrix**, not one central rule.

### 13.4. Data exfiltration happens beyond the raw Internet

Attackers can abuse **object storage buckets, managed databases, logging sinks, SaaS APIs, or backup targets** that are already network-allowed. L3/L4 firewalls cannot see what data is uploaded inside allowed sessions. Add **IAM/resource policies, service perimeters, DLP, logging, and data access governance**.

## 14. Private endpoints and managed-service access

**Private endpoints**, **private service connectivity**, or equivalent features let workloads reach managed cloud services over provider-managed private networking. Mechanisms, scope, and DNS differ by service.

### 14.1. What private endpoints improve

- Keep eligible app ↔ managed-service traffic off the public Internet.
- Support tailored routing, security groups/firewalls, DNS, and resource policies.
- Restrict which VPCs/VNets or principals can connect per product features.
- Provide consistent routing between app zones and sensitive services.

### 14.2. What private endpoints do not provide automatically

- Do not automatically **authenticate end users** or prevent reading every bucket/database.
- Do not remove the need for **TLS server identity validation**.
- Do not prevent workloads from sending data to **unintended resources** of the same service type if resource policies are loose.
- Do not ensure every hostname resolves privately if private DNS is misconfigured.
- Do not replace cloud IAM, database, or storage audit logs.

### 14.3. Three-layer model

An application writing to object storage should enforce at least:

| Layer | Question |
|---|---|
| **Network path** | Does the workload traverse an approved endpoint/route? |
| **Network policy** | Who can connect to the endpoint/service by source and protocol? |
| **Resource authorization** | Does the service principal hold **`PutObject`** on that exact bucket/prefix? |

Add **encryption policies, object ownership, key policies, and DLP** as needed. A private path never neutralizes **overprivileged IAM**.

### 14.4. Checking DNS on private endpoints

When APIs have public hostnames while internal workloads must use private endpoints, inconsistent DNS causes clients to:

- Route over public endpoints instead of private endpoints.
- Fail to connect despite provisioned endpoints.
- Resolve differently across on-prem, branches, VPNs, and cloud subnets.
- Hit hostname/SNI mismatches when reaching the wrong name or IP.

**DNS handles naming; IAM governs resource permissions; firewalls constrain network paths.** Test all three from real client sources.

## 15. Hybrid networks, peering, and transit connectivity

Cloud networks often link to data centers via **site-to-site VPN** or dedicated circuits, and connect VPCs/VNets via **peering or transit hubs**. Interconnecting networks expands lateral movement exposure if trust zones are broadened blindly.

### 15.1. Peering is not a firewall

A **VPC/VNet peering** connection or similar link provides connectivity per product rules. Routes, firewalls, DNS, and IAM still decide which apps access which resources.

**Never assume peering is transitive or permits all flows**; behavior depends on platform, transit design, and routing configuration.

### 15.2. Hub-and-spoke

A **transit hub** centralizes route governance, on-prem links, and firewall checkpoints. To enforce segmentation:

- Define clear **route domain/attachment policies** per spoke.
- Prevent spokes from automatically learning unnecessary routes.
- Steer traffic through firewalls strictly at designed checkpoints.
- Verify **return route symmetry** and failover behavior.
- Pair with distributed security groups/NSGs for flows staying off the hub.

### 15.3. CIDR overlap and routing limits

Two networks sharing **`10.10.0.0/16`** create routing ambiguity. Organizations address this via renumbering, NAT, or alternate designs per product capability. That solves reachability—**not authorization**.

Where NAT is used, logs must map pre- and post-NAT IPs, and CIDR-based firewall rules must sit where they observe the **translated addresses properly**.

### 15.4. Risks from partner networks

Partners arriving over VPN/private links do not belong in the employee trust zone. Constrain exact **subnets/services/ports**, authenticate services, and scope data rights. **Never open all-to-all** between cloud VPCs and partner CIDRs simply because the VPN tunnel is encrypted.

## 16. IPv6 and dual-stack cloud firewalls

**IPv4 and IPv6 must be designed as two distinct network planes needing protection**, never assumed to inherit policies from each other.

### 16.1. Areas to review

1. Do workloads, subnets, or VPCs hold IPv6 addresses or public IPv6 reachability?
2. Do **`::/0` routes**, Internet gateways, or egress-only gateways exist per cloud capabilities?
3. Do firewalls/security groups/NSGs enforce **IPv6 rules matching IPv4 intent**?
4. Do DNS AAAA records steer dual-stack clients to IPv6 instead of IPv4?
5. Do managed network firewalls/IPS genuinely inspect IPv6 at enforcement hops?
6. Do VPN/hybrid links and private endpoints support IPv6 in this topology?
7. Do flow logs and SIEM correlate IPv6 completely?

### 16.2. Misconfiguration example

A web service restricts inbound IPv4 strictly to a public LB, yet its NIC holds a global IPv6 address with a broad IPv6 inbound rule. With valid Internet routing, clients connect directly over IPv6, **bypassing the WAF/LB**.

**Closing public IPv4 does not close IPv6.** Inspect effective routing, policies, and listeners across both address families.

### 16.3. Egress-only gateways are not full egress firewalls

Some clouds provide **egress-only Internet gateways** for IPv6 to permit outbound-initiated sessions while blocking unsolicited inbound traffic per service design. **Do not mistake this for destination allowlists, DNS filtering, or app controls.** Workloads still need supported egress policies.

## 17. East–west microsegmentation and Kubernetes

In cloud networks, many workloads share a subnet, cluster, or overlay. **Subnet-level segmentation alone** is often too coarse to govern traffic between Pods, services, or co-located apps.

### 17.1. Microsegmentation

Microsegmentation restricts connectivity by **workload role, service, label, identity, or resource group**. Goals include:

- Only frontend calls backend APIs.
- Only backend services reach databases on required ports.
- Batch jobs cannot hit admin APIs needlessly.
- **Dev** workloads cannot touch **production data**.
- A compromised Pod cannot reach every peer Pod in the cluster.

### 17.2. Kubernetes NetworkPolicy

**Kubernetes NetworkPolicy** expresses pod/CIDR ingress and egress rules supported by the CNI plugin. Key considerations:

1. **The CNI must enforce NetworkPolicy**; having YAML manifests alone proves nothing.
2. Rules select targets via **`podSelector`, `namespaceSelector`**, and Kubernetes-supported fields.
3. Explicitly design **both ingress and egress isolation** per Kubernetes semantics.
4. Permit valid DNS, metrics, health probes, service discovery, and API dependencies.
5. **Service mesh authZ and mTLS** add service authentication—not replaced by NetworkPolicy.
6. Check how the plugin handles **`hostNetwork`**, node exposure, or special networking modes.

### 17.3. Logical policy example

| Workload | Permitted sources | Permitted destinations | Additional conditions |
|---|---|---|---|
| frontend | Public ingress controller | `backend-api:8443` | API authentication at backend |
| backend-api | frontend or approved jobs | `database:5432`, identity provider, telemetry | Workload identity and app auth |
| database | Only `backend-api` | Minimal egress for backups/monitoring | DB authentication and encryption |
| admin-tool | Bastion/PAM | Service management endpoints | MFA/JIT and auditing |

Never assume **all Pods in one namespace** share one trust tier. Restrict who can edit labels and namespaces, because selector-based policies weaken if untrusted workloads can label themselves `admin`.

### 17.4. Cloud firewalls and Kubernetes policies complement each other

Cloud firewalls protect VPC/subnet/node/LB boundaries, while NetworkPolicy protects **pod-to-pod** traffic when enforced by the CNI. Packets traverse layers differently depending on NAT, overlays, eBPF, and implementations—**never assume cloud firewalls see raw Pod IPs or Pod identities**.

## 18. Serverless and PaaS network controls

Not every workload runs on customer-managed VMs/NICs. **Serverless functions, managed container platforms, and managed databases** expose distinct access controls.

### 18.1. Questions to answer

- Does the service have a **public endpoint** or private-only ingress?
- Can callers be constrained via network policies, VPC connectors, or private endpoints?
- Does egress route via **VPC/VNet connectors, NAT, managed egress**, or provider-managed networks?
- Are identity-based access, service-to-service auth, and IAM supported?
- Where are DNS and TLS controlled for managed-service connections?
- Can firewall/flow logs be enabled at true enforcement points?

### 18.2. Functions without public IPs can still reach external services

A function in a managed runtime may retain default Internet egress or use VPC connectors depending on platform. **Never conclude egress is locked down merely because you do not manage a VM/NIC.** Read product docs and test outbound behavior directly.

### 18.3. Managed databases can run their own firewalls

A PaaS database may support **allowed networks, private endpoints, or service firewalls**, yet connecting still requires **database credentials/workload identity and data grants**. Conversely, valid DB accounts must be blocked from unauthorized networks when private-only access is mandated.

## 19. Identity, IAM, and firewall policies are distinct layers

In the cloud, **IAM** governs who calls management APIs or accesses cloud resources per policy; **network firewalls** filter traffic where attached; **apps/databases** enforce business permissions.

### 19.1. Two commonly confused privileges

1. **Permission to edit firewalls:** cloud IAM letting an operator or pipeline modify SGs, route tables, or managed firewall policies.
2. **Permission for traffic to pass:** effective network rules allowing a source to reach a destination.

An IAM principal able to edit SGs can **widen network reachability** even without database read rights. Conversely, opening TCP/5432 to a database grants neither login credentials nor `SELECT` rights.

### 19.2. Constraining rights to edit network controls

- Allow only approved roles/automation to edit firewalls, routes, peerings, and endpoints.
- Enforce MFA/JIT, workload identities, and risk-based change approvals.
- Audit **who changed which rule, when, and exact before/after values**.
- Restrict who can **apply tags, reassign security groups, or move workloads across subnets**.
- Detect configuration drift and remediate/roll back **under approved policies**, avoiding silent edits without impact assessment.

### 19.3. Tag-based policy risks

If rules target **`role=database`** and any developer can attach that tag to an arbitrary VM, that VM inherits the wrong network exposure. **Protecting rule-selector attributes** matters as much as protecting the rules themselves.

### 19.4. Network policies do not replace OAuth/PKI

An API inside a private subnet must still verify **TLS server identity, access-token audience/scopes, and object authorization**. Network policies narrow who reaches the socket; they do not authorize HTTP payloads.

## 20. Vendor-neutral policy example

The YAML below expresses **security intent**. It is **not** valid syntax for AWS Security Groups, Azure NSGs, Google Cloud Firewall Policies, Kubernetes NetworkPolicy, or any specific managed NGFW.

~~~yaml
cloudNetworkSecurityPolicy:
  name: three-tier-cloud-defense
  environment: isolated-training
  ownership:
    networkTeam: cloud-platform
    securityTeam: security-operations
    applicationOwner: order-service
    defaultDecision: deny-unless-explicitly-approved
  zones:
    publicEdge:
      cidr: 10.50.10.0/24
      exposure: public-load-balancer-only
    application:
      cidr: 10.50.20.0/24
      exposure: private
    data:
      cidr: 10.50.30.0/24
      exposure: private
    management:
      cidr: 10.50.90.0/24
      exposure: approved-admin-path-only
  ingress:
    - name: internet-to-public-lb
      from: internet
      to: public-load-balancer
      protocol: tcp
      destinationPort: 443
      enforcement: cloud-edge-and-waf
    - name: lb-to-app
      from: approved-load-balancer-role
      to: app-tier
      protocol: tcp
      destinationPort: 8443
      enforcement: workload-firewall
    - name: app-to-db
      from: approved-app-role
      to: database-tier
      protocol: tcp
      destinationPort: 5432
      enforcement: workload-firewall-and-database-policy
    - name: bastion-to-admin
      from: approved-bastion-role
      to: approved-management-targets
      protocol: tcp
      destinationPort: 22
      conditions:
        - privileged-identity
        - mfa
        - jit-approval
  egress:
    mode: reviewed-service-specific-allowlist
    directInternetFromDataZone: deny
    approvedProxyOrFirewallRoute: required-when-internet-needed
    dnsResolver: organization-managed
    privateManagedServices: require-endpoint-and-resource-policies
    inspectIpv4AndIpv6: true
    reviewDoHAndDirectIpBypass: true
  eastWest:
    default: deny
    restrictCrossEnvironment: true
    requireWorkloadServiceIdentity: for-sensitive-applications
    podNetworkPolicy: enabled-when-cni-enforces
  managedFirewall:
    requiredTrafficClasses:
      - reviewed-internet-egress
      - selected-hybrid-to-data-access
    routeSymmetryRequired: according-to-firewall-state-model
    detectBypassRoutes: true
    failoverTested: true
    ipsMode: stage-and-approve
  managedServiceAccess:
    privateEndpointsPreferred: for-sensitive-managed-services
    restrictEndpointPolicies: when-supported
    requireCloudIamAndResourcePolicy: true
  logging:
    flowLogs: enabled-at-relevant-layers
    firewallDecisionLogs: enabled
    dnsLogs: enabled-for-managed-resolver
    networkConfigurationAudit: enabled
    recordPolicyVersion: true
    redactSecrets: true
  governance:
    changesViaReviewedIac: true
    temporaryRulesRequireExpiry: true
    blockUnapprovedPublicExposure: true
    scanEffectiveRulesAndRoutes: true
    positiveAndNegativeTests: required
    incidentRollbackPlan: required
~~~

**Important:** keys like **`enforcement`**, **`requiredTrafficClasses`**, and **`blockUnapprovedPublicExposure`** express design goals. They matter only once mapped onto real cloud products and verified via configuration/flow testing. **Never cite `default: deny` in a YAML spec as proof a provider enforces default deny.**

### 20.1. Policy matrix derived from the YAML

| Source | Destination | Port/protocol | Enforcement layer | Expected |
|---|---|---|---|---|
| Internet | Public LB | TCP 443 | Edge/WAF and LB settings | Allow |
| Internet | Private App VM | TCP 8443 | Routing + workload firewall | Deny |
| Internet | Private DB | TCP 5432 | Routing + network/workload controls | Deny |
| Public LB | App tier | TCP 8443 | Workload firewall | Allow |
| App tier | DB tier | TCP 5432 | Workload + DB auth | Conditional allow |
| App tier | DB management port | Privileged port only | Security policy | Deny unless approved |
| Data tier | Internet | Any | Egress routes/firewalls | Deny per design |
| Admin bastion | Approved target | TCP 22 | PAM, workload policy, audit | Allow within approved scope |
| Dev environment | Production DB | TCP 5432 | Network segmentation | Deny |

### 20.2. Note on IPs in examples

The **`10.50.0.0/16`** ranges here are private modeling addresses, **not live production networks**. Ports **8443, 5432, and 22** are illustrative; real organizations must rely on accurate asset inventories and least-privilege ports.

## 21. Infrastructure as Code and policy-as-code

In cloud networks, firewall rules evolve continuously with autoscaling, clusters, routes, and endpoints. **Infrastructure as Code (IaC)** and **policy-as-code** keep changes auditable.

### 21.1. Change governance workflow

1. **Define requirement:** service owner specifies source, destination, port, duration, and rationale.
2. **Design rule:** prefer workload/service targets over wide CIDRs where supported.
3. **Code review:** network and security reviewers verify least privilege, IPv6, and bypasses.
4. **Static analysis / policy checks:** block public DB ports, allow-all egress, or ownerless rules.
5. **Plan/diff:** verify exact affected resources and regions.
6. **Canary/staged apply:** execute within change windows with rollback ready.
7. **Runtime validation:** check effective policies, routes, and allow/deny behavior.
8. **Continuous drift detection:** spot out-of-band edits or unexpected privilege additions.

### 21.2. High-value guardrails

- Block security groups opening **database ports to the Internet** outside approved exceptions.
- Alert on **`0.0.0.0/0` or `::/0`** for administrative ports.
- Require **owner, environment, business justification, ticket, and expiry** tags on temporary rules.
- Prevent public IPs or public LBs on sensitive backends outside approved architectures.
- Detect new routes that **bypass managed firewall inspection**.
- Restrict who can alter **flow logs, DNS rules, security alerts, and cloud audit policies**.

### 21.3. Desired state vs. effective state

An IaC repo defines desired policies, yet live resources can suffer manual edits, higher-level overrides, or off-IaC attachments. Reconcile **desired state ↔ deployed state ↔ effective policy ↔ observed traffic outcomes**.

Never equate **`plan success`** or **`terraform apply success`** with verified security boundaries; negative testing is still mandatory.

### 21.4. Exception lifecycle

Temporary vendor/incident rules require a **ticket, approver, owner, expiration timestamp, monitoring, and revocation procedure**. Periodically review rules showing zero legitimate traffic or missing owners; never auto-delete live production rules without impact analysis.

## 22. Flow logs, firewall logs, and observability limits

Cloud environments offer multiple telemetry streams: **VPC/VNet flow logs, managed firewall logs, WAF logs, DNS resolver logs, load balancer access logs, VPN/tunnel logs, cloud audit logs, and workload logs**. Each captures a partial view; no single log proves an entire end-to-end path.

### 22.1. What do flow logs typically show?

Depending on platform and log type, flow records may contain:

| Field | Meaning |
|---|---|
| Timestamp / time window | When logged or aggregation interval |
| Source/destination IP | Observed addresses, potentially pre- or post-NAT per source |
| Source/destination port | Transport ports where supported |
| Protocol | TCP, UDP, ICMP, or protocol metadata |
| Action / disposition | Accepted/rejected or platform-equivalent status if available |
| Bytes/packets | Aggregated volume per log design |
| Interface/workload/subnet ID | Observed network attachment point |
| Traffic direction | Ingress/egress or platform definition |
| Network/account/project ID | Cloud context of record |
| Flow/policy context | Optional rule ID, policy version, or security context |

**Flow logs are not full packet captures** and typically **omit HTTP URLs, SQL queries, payloads, user identities, and business authorization decisions**. Some logs are aggregated, sampled, delayed, or exclude certain traffic classes by product design.

### 22.2. Why multiple logs are needed

- **Flow logs:** show TCP/UDP flows at monitored network points.
- **Managed firewall decision logs:** report exact rule/action/IPS signatures depending on mode.
- **DNS logs:** correlate resolved hostnames, though not every flow uses managed DNS.
- **WAF/API gateway logs:** show HTTP host/path/status when traffic hits that layer and logging is enabled.
- **Cloud control-plane audits:** reveal who altered SGs, route tables, endpoint policies, and IAM.
- **Host/EDR logs:** show which process initiated the connection and endpoint context.
- **Application/database logs:** show which user accessed which data object and the business outcome.

To determine **which exact rule blocked a flow**, consult logs at the **responsible enforcement point**, rather than guessing from client timeouts.

### 22.3. Simulated log: denied egress

~~~json
{
  "timestamp": "2026-11-28T19:05:00+07:00",
  "dataset": "synthetic-training-event",
  "event_type": "cloud_network_policy_decision",
  "environment": "lab",
  "network_zone": "app-private",
  "workload_ref": "app-tier-lab-03",
  "source_ip": "10.50.20.23",
  "source_port": 53324,
  "destination_ip": "198.51.100.80",
  "destination_port": 443,
  "protocol": "tcp",
  "traffic_direction": "egress",
  "enforcement_point": "approved-managed-egress-firewall",
  "rule_id": "deny-unapproved-internet-egress",
  "decision": "deny",
  "policy_version": "lab-policy-12",
  "bytes_forwarded": 0,
  "note": "Addresses and resources are synthetic data"
}
~~~

`198.51.100.0/24` is a documentation prefix. This synthetic event depicts a firewall recording a **deny**—not raw output from a specific cloud provider. Live products use differing field names, statuses, and byte counters.

### 22.4. Simulated log: control plane widens ingress

~~~json
{
  "timestamp": "2026-11-28T19:10:00+07:00",
  "dataset": "synthetic-training-event",
  "event_type": "network_rule_changed",
  "environment": "lab",
  "resource": "db-tier-firewall-group",
  "actor": "lab-automation-identity",
  "operation": "update-ingress-rule",
  "before": {
    "source": "approved-app-tier",
    "destination_port": 5432
  },
  "after": {
    "source": "0.0.0.0/0",
    "destination_port": 5432
  },
  "approval_ticket": null,
  "policy_compliance": "violation",
  "response": "require-review-and-containment"
}
~~~

Control-plane logs show a rule was widened, yet **do not prove the database received Internet traffic**. Verify **public reachability, route tables, effective rules, listeners, and flows** before declaring impact.

## 23. Anomaly detection and operational metrics

### 23.1. Monitoring exposure

Periodically answer:

1. Are any VMs, LBs, databases, Kubernetes ingresses, or APIs **publicly exposed outside inventory**?
2. Do any inbound rules allow **`0.0.0.0/0`** or **`::/0`** to database or management ports?
3. Do any **allow-any egress** rules apply to data tiers, secret handlers, or privileged workloads?
4. Do new routes send traffic outbound **bypassing egress inspection**?
5. Have new security groups, tags, or attachments appeared outside IaC?
6. Have private endpoint/service policies widened access to unintended data resources?
7. Have new hybrid/peering links bridged previously isolated trust zones?

### 23.2. Metrics to collect

| Metric / signal | Defensive value |
|---|---|
| Public resources per environment | Tracks attack-surface expansion/reduction |
| High-risk firewall rules count | Flags open admin ports or broad sources |
| Firewall allow/deny by zone | Separates valid traffic from policy violations |
| Egress volume & destination categories | Detects unusual destinations or data surges |
| Route drift / unexpected next hops | Catches inspection-bypass paths |
| IPS alert rate & mode | Confirms alert-only vs. enforcing and tunes false positives |
| TLS inspection errors | Identifies broken cert/trust configs |
| DNS resolver anomalies | Spots unusual queries from managed networks |
| Firewall throughput / dropped packets | Tracks sizing, outages, queuing, and fail modes |
| IaC/policy compliance | Tracks unapproved edits |
| Mean time to remove risky rules | Measures exposure-remediation velocity |
| Approved-flow success rate | Detects overly tight rules breaking apps |

### 23.3. Never confuse blocked attempts with compromises

Logs full of Internet denies typically show **routine scanners or connection probes**, not server compromise. Conversely, low deny counts never prove safety if firewalls miss traffic paths, logging is off, or workloads hold overly broad allowances.

**Measure logging coverage before interpreting alert volumes.**

### 23.4. Protecting logs

Firewall/DNS logs contain internal IPs, hostnames, and operational patterns. Apply **dedicated IAM for log read/delete, retention, encryption, audit, and redaction**. Never capture private keys, bearer tokens, or sensitive payloads merely to verify firewall rules.

## 24. Troubleshooting workflow when cloud traffic is blocked or misrouted

In cloud networks, "cannot reach service" can stem from DNS, routing, firewalls, TLS, IAM, DB policies, or the app. Investigate **source-to-destination hop by hop**.

### Step 1 – Describe the affected flow

Record at minimum:

~~~text
Source workload: app-tier-03 / 10.50.20.23
Destination:    database-tier / 10.50.30.15
Protocol:       TCP
Destination:    5432
Expected:       Allow only from approved app-tier
Observed:       Connection timeout / refusal / application error
Scope:          Authorized lab or approved production diagnostic
~~~

Never treat a **timeout** as automatic proof of firewall deny. The target service may be down, routes may be missing, or a host firewall may drop packets.

### Step 2 – Inspect name resolution and addressing

- What IP does DNS resolve to **at the source**?
- Do **A and AAAA** answers differ?
- Do private endpoints / split-horizon DNS work cleanly from that VPC/VNet/VPN?
- Does NAT shift source IPs away from expected logs/rules?

### Step 3 – Inspect routes and next hops

- Does the source have a forward route, and does the target have a return route?
- Does the flow hit **transit hubs, NAT, peering, and managed firewalls** as designed?
- Are there bypasses, asymmetry, or blackhole routes?
- Did policy routing or BGP propagation change unexpectedly?

### Step 4 – Inspect effective firewall policies on both ends

- Are SGs/NSGs attached to the exact right NICs/workloads?
- Do subnet ACLs permit both requests **and return traffic** per statefulness semantics?
- Do rule priorities, hierarchies, or implicit rules alter the outcome?
- Does **actual traffic traverse** the managed firewall?
- Do host firewalls or Kubernetes NetworkPolicies block further downstream?

### Step 5 – Inspect TLS and application authorization

If TCP connects yet TLS throws certificate errors, that is an **endpoint authentication issue**—never widen firewalls for it. If TLS succeeds yet the API returns 401/403, inspect **tokens, audiences, scopes, and data rights** rather than opening ports.

### Step 6 – Verify with logs and controlled tests

Correlate flow logs, rule decision logs, LB/access logs, and app logs using **timestamp + source + destination + protocol + request ID** where available. Use cloud connectivity analyzers or scoped probes in authorized environments, pinpointing the **exact denying hop**.

### Step 7 – Remediate narrowly

If **`app-tier → db-tier TCP 5432`** is genuinely missing, add only that scoped rule. **Never open `0.0.0.0/0:any` "just to get it working".** Afterwards, run negative tests confirming Internet and unauthorized workloads **stay blocked from the DB**.

### 24.1. Symptom triage table

| Symptom | Check next | Best evidence |
|---|---|---|
| TCP timeout | Routes, firewall drops, unresponsive host | Effective rules/routes and per-hop logs |
| TCP connection refused | Process not listening or active reject | Listener/host logs and authorized packet checks |
| TLS hostname mismatch | Wrong endpoint/certificate/SNI | TLS validation errors, SANs, upstream configs |
| HTTP 401/403 | AuthN/AuthZ, tokens, roles | API gateway/app decision logs |
| Single Availability Zone failing | Routes, firewall endpoints, health, backend targets | AZ-level configs and path checks |
| Only IPv6 failing or bypassing | AAAA records, `::/0` routes, IPv6 rules | IPv6 route and flow logs |
| DNS resolves yet IP won't connect | Routes or network rules | DNS answers + actual packet path |
| Cloud service private endpoint failing | Private DNS, endpoint approval/policy, IAM | Endpoint logs, service policies, resolution |
| Stateful firewall drops intermittently | Asymmetric routing, state table/capacity | Bidirectional paths and session telemetry |
| Only newly scaled instances fail | Auto-attach groups, subnets, tags, IaC drift | Workload metadata and effective rules |

## 25. Safe cloud firewall testing in the lab

Run tests strictly on **authorized accounts/projects, VPCs/VNets, VMs, or test services**. Never run broad port scans against third-party assets or generate heavy load on managed firewalls, WAFs, or external DNS. The objective is **verifying least privilege**, not staging an attack.

### 25.1. Positive and negative test matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| T-01 | Internet connects over HTTPS to approved public LB | Allow on expected endpoint with valid TLS |
| T-02 | Internet attempts direct access to private app VM | Deny or unreachable per design |
| T-03 | Internet attempts direct access to DB TCP 5432 | Deny; DB unreachable from public |
| T-04 | Public LB calls app-tier on TCP 8443 | Allow from approved LB |
| T-05 | Non-LB workload calls app-tier TCP 8443 | Deny |
| T-06 | App-tier calls DB TCP 5432 | Allow per policy; DB auth still enforced |
| T-07 | Dev job calls production DB TCP 5432 | Deny per segmentation |
| T-08 | Data-tier initiates unapproved Internet connection | Deny per egress policy |
| T-09 | App-tier calls approved external API via egress inspection | Allow and logged at checkpoint |
| T-10 | App-tier calls unapproved test IP/domain | Deny or handled per policy |
| T-11 | NAT public egress rewrites source IP | Log correlation identifies real source workload |
| T-12 | Return rule omitted in **isolated lab** stateless subnet ACL | Return traffic blocked as expected |
| T-13 | Valid stateful session receives return traffic | Return matched by state; new unsolicited flows blocked |
| T-14 | Hub→firewall→spoke and return path | Symmetric paths; stable stateful sessions |
| T-15 | Fallback route capable of bypassing firewall | Detected and rejected out of policy |
| T-16 | Private endpoint to managed storage | Private path via DNS/routes; IAM/resource policies hold |
| T-17 | Workload lacking IAM calls storage via private endpoint | Network connects yet operation denied |
| T-18 | IPv6 enabled on app/public endpoint in lab | IPv6 matches security parity without exposing origin |
| T-19 | On-prem VPN gateway calls approved API | Specific service/port allowed; other subnets denied |
| T-20 | NetworkPolicy blocks wrong-role Pod from DB | Deny when CNI enforces policy |
| T-21 | Autoscaling launches new VM/Pod | Inherits expected groups/labels/policies and logging |
| T-22 | Temporary rule opened under expiring ticket | Approved, audited, and revoked on schedule |
| T-23 | Managed firewall IPS switched alert-only → enforced in lab | Action/telemetry match profile; valid traffic unharmed |
| T-24 | IaC proposes public DB security rule | Pre-deploy guardrail catches violation |
| T-25 | Out-of-IaC edit occurs in lab | Drift detection triggers alert and workflow |
| T-26 | Client connects over TLS with under-privileged token | Network allows; application authorization denies |
| T-27 | Workload uses unmanaged DNS resolver in lab | Caught/blocked by source policies; never assume automatic filtering |
| T-28 | Controlled firewall or route failover | Policies and logging persist without accidental fail-open |

### 25.2. Collecting evidence

1. Record **test account/project, network zone, source/destination, protocol, port, expected outcome**.
2. Capture **effective routes/rules** via native config or reachability analyzers.
3. Run scoped probes, recording connectivity results and **flow/firewall logs**.
4. Cross-check **backend/app logs** confirming whether requests reached the service.
5. For IPv6 tests, log IPv6 addresses, routes, rules, and listeners separately.
6. For managed firewalls, verify **policy version, enforcement mode, and forward/return paths**.
7. Confirm **legitimate flows still pass** after tightening policies.
8. Log tickets and rollbacks for all test modifications.

### 25.3. Simple connectivity checks

From an authorized lab host, test TCP reachability to an **authorized test target**:

~~~powershell
# Windows: lab illustration; substitute authorized lab network IPs.
Test-NetConnection -ComputerName 10.50.30.15 -Port 5432
Test-NetConnection -ComputerName 10.50.20.20 -Port 8443
~~~

~~~bash
# Linux: when nc is available.
nc -vz -w 3 10.50.30.15 5432
nc -vz -w 3 10.50.20.20 8443
~~~

**TCP success does not prove user authentication or data access**, and **TCP failure does not prove a firewall deny**: the host/service may be down or DNS/routing broken. Correlate enforcement-point logs and real service state.

### 25.4. Never run disruptive stress tests to measure security

DDoS, SYN floods, malformed fragmentation, IPS stress, or connection-table exhaustion **must never run against production or third-party infrastructure**. In training, use minimal probe traffic, synthetic logs, and bounded simulations inside isolated labs.

## 26. Runbook: unexpected cloud firewall rule widening

**Scenario:** SOC detects a database security rule modified from **`source=app-tier`** to **`source=0.0.0.0/0`** on TCP/5432. This is an **urgent configuration violation**, yet you must confirm real public reachability before concluding data was accessed.

### Phase 1 – Verify effectiveness and scope

1. Identify **cloud account/project, region, VPC/VNet, subnet, NIC/instance, firewall group, rule ID**, and change timestamp.
2. Inspect **control-plane audit logs**: which principal edited it, via which API, and whether a change ticket was attached.
3. Verify whether the rule is **bound to a live database** or orphaned.
4. Check public IPs/IPv6, Internet gateways, route tables, public LBs, NAT, and NACLs to determine **whether an Internet path actually reaches the DB**.
5. Check **host firewalls, database listeners, and DB auth**, since open network paths do not mean DBs serve unauthenticated data.
6. Inspect flow logs and DB audit logs across the exposure window. Record missing logs as **evidence gaps**, never assuming safety.
7. Search for other assets sharing the rule or generated by the same automation.

### Phase 2 – Safe containment

- Once confirmed out-of-policy, narrow the source back to **approved `app-tier`** or apply scoped denies per change/incident procedures.
- If compromise is suspected, preserve logs and forensic artifacts before taking destructive actions per org policy.
- Close unneeded DB paths without deleting valid routes serving live applications.
- Inspect and revoke credentials of the actor principal if unauthorized use is indicated.
- If credential exposure is possible, engage DB/IAM teams on keys and accounts rather than relying on network rules alone.

### Phase 3 – Verify remediation

1. App-tier reaches database on allowed port: **allow**.
2. Non-app-tier workloads calling database: **deny**.
3. Internet to DB over IPv4 and IPv6: **deny / unreachable** per design.
4. Managed firewalls or NACLs apply properly at expected boundaries.
5. Control-plane alerts detect repeated rule edits in lab validation.
6. Application logs confirm legitimate connections run cleanly without unrelated outages.

### Phase 4 – Root cause and recurrence prevention

- Trace the origin: manual edit, CI/CD, IaC misconfiguration, excessive IAM, or buggy automation.
- Add guardrails blocking or alerting on **database ports exposed to all addresses**.
- Restrict who can alter ingress rules, routes, tags, and SG assignments.
- Add automated negative tests, drift detection, and expiring exception approvals.
- Scope potential data access strictly from verified evidence, not speculative diagrams.

**Incident reports must separate three facts:** **the rule widened**, **an actual access path existed**, and **data was accessed**. Each requires distinct evidence.

## 27. Comprehensive scenario: managed egress firewall deployed yet traffic still escapes

A company deploys a managed cloud firewall governing Internet egress for **production** and **development**. Security requires production workloads to call only approved partner APIs. Firewall rules block unlisted domains and stream logs to SIEM.

After a network update, ops adds subnet **`prod-batch-new`** for autoscaling. That subnet receives a default route straight to a public NAT gateway **bypassing the managed firewall**, while older subnets route via the firewall. A newly launched job in that subnet then reaches unapproved external destinations.

### 27.1. Analysis

1. **Firewall policy itself may not be broken:** deny rules work on subnets actually routed through the firewall.
2. **Coverage gap:** the new subnet lacks routes through the enforcement point.
3. **Weak IaC governance:** route table associations or guardrails fail to enforce inspection routing on new subnets.
4. **Misleading telemetry:** firewall logs show zero traffic from the new subnet because flows skip it, not because traffic stopped.
5. **Shifted public egress IP:** the direct NAT path exposes a different public IP, confusing partner allowlists.

### 27.2. Root-cause diagram

~~~mermaid
flowchart TD
    OLD["Legacy production subnet"] -->|"Steered route"| FW["Managed Egress Firewall"]
    FW --> NAT1["Approved NAT/egress"]
    NAT1 --> EXT["External endpoints"]
    NEW["New production batch subnet"] -->|"Different default route"| NAT2["Direct NAT egress"]
    NAT2 --> EXT
    FW -. "Blind to new-subnet traffic" .-> ALERT["Coverage gap"]
    IAC["IaC / Route guardrails"] -. "Missing constraint on new subnet" .-> NEW
~~~

### 27.3. Remediation steps

- Attach the new subnet to the **approved route policy/attachment** steering egress through inspection, if mandated by design.
- Verify **return paths and stateful behavior** once traffic shifts.
- Enable flow logs on the new subnet and cross-check against firewall logs to prove **traffic coverage**.
- Enforce distributed workload egress controls where supported, avoiding total reliance on one central hop.
- Add an IaC/policy-as-code guardrail: **"every production subnet must use an approved inspection route"**.
- Test egress toward both allowed and blocked targets across IPv6, failover, and newly scaled subnets.

### 27.4. Avoid breaking fixes via blind blocks

Blocking the new NAT public IP inside the central firewall has zero effect if traffic **never traverses that firewall**. Removing the default route without checking dependencies can break OS updates or critical APIs.

Fix the **actual path**, verify at the **true enforcement hop**, and keep **valid traffic** running.

### 27.5. Lesson learned

**Having a managed firewall proves nothing unless egress coverage is total.** True security requires **routing coverage + effective firewall policies + egress identity + telemetry + post-change validation**.

## 28. Common mistakes

| Mistake | Consequence | Proper control |
|---|---|---|
| "Private subnets cannot reach the Internet" | Workloads still exit via NAT/egress gateways | Inspect effective routes and egress policies |
| "Having a route means the firewall allows it" | Confuses reachability with authorization | Verify routing and filtering separately |
| "Managed firewall deployed means all traffic inspected" | Bypass flows go unchecked | Coverage matrices, route enforcement, flow tests |
| "Stateful security group means no egress policy needed" | Workloads initiate unwanted outbound flows | Explicit outbound review and allow/deny models |
| "Stateless ACL inbound 443 suffices" | Return traffic blocked or ephemeral ports opened too wide | Verify both directions and exact port ranges |
| "Local allow rule always wins" | Org policies or ACLs may still deny | Effective-rule analysis and priority semantics |
| "One cloud firewall design ports straight to every cloud" | Wrong statefulness, scope, order, or attachments | Adapt to provider-specific behavior |
| "Closing public IPv4 suffices" | Exposed via IPv6, alternate LBs, or endpoints | Dual-stack and multi-path exposure reviews |
| "Private endpoint grants data read permissions" | Overprivileged IAM/resource access | Endpoint + IAM + resource authorization |
| "DNS filtering blocks all Internet targets" | Bypassed via direct IP, DoH, or alternate resolvers | Network egress controls and DNS governance |
| "WAF blocks all VPC traffic" | WAF misses L3/L4 and east–west flows | Workload firewalls, network firewalls, app checks |
| "Alert-only IPS stops attacks" | Alerts without enforcement | Verify mode, placement, and blocking action |
| "TLS inspection sees every HTTPS payload" | Encryption, mTLS/ECH/QUIC, or policy gaps hide payloads | Distinguish true decryption points and exceptions |
| "Peering/VPN means shared trust zone" | Lateral movement across partners/on-prem/cloud | Segmentation, firewalls, and identity |
| "Having NetworkPolicy YAML means enforcement works" | CNI ignores policies or special modes bypass | Verify CNI/cluster policy via negative tests |
| "Service group references equal user identity" | Confuses workload selection with user auth | Independent IAM and app AuthN/AuthZ |
| "NAT IP identifies the exact VM causing traffic" | Many workloads share one public IP | Correlate source flow and translation logs |
| "Flow logs reveal full HTTP payloads" | Lacks payloads and app context | Pair with proxy/WAF/app/DB logs |
| "Leave temporary `0.0.0.0/0` rules around" | Long-lived public exposure | Tickets, owners, expirations, guardrails |
| "IaC apply success means compliance" | Deployed/effective state drifts from desired state | Reconcile drift, effective state, runtime tests |
| "HTTP 403 proves firewall blocked it" | App/gateway may deny after network succeeds | Check logs at exact enforcement point |
| "Skip failover route tests since primary works" | Backup paths often hold weaker policies | Test AZ/region/DR failovers and IPv6 |
| "Cloud IAM automatically secures every TCP port" | Control-plane/API IAM doesn't replace L3/L4 controls | Separate network firewalls and service auth |
| "Dropping deny counts mean lower risk" | Logging or inspection coverage may be broken | Measure both coverage and outcomes |

## 29. Self-check questions and design exercise

### Question 1

Do **cloud firewalls** and **managed network controls** differ in scope of responsibility?

**Hint:** firewalls filter traffic, while managed network controls span managed routing, steering, inspection, and protective services—yet customers still own accurate policy configuration.

### Question 2

A VM sits in a private subnet without a public IP. Can you conclude it cannot exfiltrate data to the Internet?

**Hint:** No. Check default routes, NAT/egress gateways, outbound firewall rules, and cloud service endpoints.

### Question 3

How do stateful and stateless firewalls differ when handling TCP return traffic?

**Hint:** stateful firewalls track session state; stateless firewalls typically require rules in each direction including appropriate ephemeral ports.

### Question 4

Why does allowing TCP/5432 from `app-tier` not mean an app user can query all database records?

**Hint:** network connectivity and DB authentication/authorization operate at separate layers.

### Question 5

A managed firewall reports zero deny events from a new subnet. Can you declare that subnet compliant with egress policy?

**Hint:** No. Verify whether routes send its traffic through the firewall and whether logging covers that subnet.

### Question 6

Why don't private endpoints eliminate data exfiltration risk to managed object storage?

**Hint:** IAM/resource policies, target buckets/accounts, and write capabilities still require strict controls.

### Question 7

Why inspect IPv6 even after locking down public IPv4 on an origin?

**Hint:** IPv6 routes, listeners, or firewall rules can expose a separate bypass path to the origin.

### Question 8

How should security groups and Kubernetes NetworkPolicy work together?

**Hint:** cloud firewalls protect node/VPC/LB boundaries as supported, while CNI NetworkPolicies protect pod-level flows; verify actual enforcement and special paths like `hostNetwork`.

### Question 9

VPC peering enables routing between two environments. Should that be treated as granting data access across all workloads?

**Hint:** No. Routes and filtering must still constrain traffic, and target services need independent AuthN/AuthZ.

### Question 10

Why aren't flow logs enough to prove who accessed database record 42?

**Hint:** flow logs record connections and bytes without user identities or business objects; app/DB audit logs are required.

### Question 11

If an NGFW sits in a hub while return traffic uses direct peering, what can go wrong?

**Hint:** stateful sessions break, packets drop, or inspection misses half the flow; symmetric routing is required.

### Question 12

An IaC policy states "default deny", yet Internet tests still reach the DB. In what order should you investigate?

**Hint:** effective rules/attachments, public routes/IPv6, alternate endpoints, firewall placement, host/service state, and target logs.

### Architecture design exercise

An enterprise runs a **public API**, **application tier**, **managed PostgreSQL**, **object storage**, **Kubernetes cluster**, **on-prem VPN**, and **batch jobs** in the cloud, plus a managed egress firewall and WAF on the public LB.

Complete the following:

1. Diagram **Internet, edge, application, data, management, hybrid, and egress zones** with intended routes.
2. Mark **TLS termination**, firewall attachments, and service/workload verification at every hop.
3. Build a matrix of **source → destination → port → allow/deny → enforcement point**.
4. Explain proper placement of security groups, subnet ACLs, managed network firewalls, WAF, and DDoS protection.
5. Design network policies for **frontend → backend → database**, plus workload/tenant binding at the API.
6. Identify flows steered through the central firewall and prevent **bypasses via new subnets, NAT, or IPv6**.
7. Design **private endpoint + IAM/resource policies** for object storage, separating endpoint connectivity from object writes.
8. Address **hybrid VPN/transit routing**, source CIDR overlap, and return-path symmetry.
9. Define IaC guardrails for public DB ports, `0.0.0.0/0`, `::/0`, expired temp rules, and missing flow logs.
10. Write at least **ten positive/negative tests**, covering Internet-to-DB denied, app-to-DB allowed, dev-to-prod denied, egress allowlists, IPv6, Kubernetes, endpoint IAM, and firewall failover.
11. Design SIEM correlation across flow logs, firewall decision logs, cloud audit logs, and app/database audits.
12. Write runbooks for a DB rule turning public inbound and a new subnet bypassing the egress firewall.

**Passing criteria:** the design proves **valid flows reach intended services, unauthorized flows stop at the right checkpoint, managed controls have verified coverage, logs support investigation, and change governance enforces control**.

## 30. Key takeaways

- **Cloud firewalls are one part of defense in depth**, never replacing IAM, application authorization, DNS, TLS, or IDS/IPS.
- **Security groups/workload firewalls, subnet ACLs, managed network firewalls, WAFs, and DDoS controls cover distinct scopes.** Choose by actual flow and enforcement point.
- **Stateful differs from stateless**, especially regarding return traffic and ephemeral ports; rule order, defaults, and priorities depend on the provider.
- **Route tables, NAT, peering, and Internet gateways shape paths without granting data permissions.** Private subnets still have egress via NAT or private endpoints.
- **Managed firewalls inspect only traffic routed through them**; verify routing coverage, symmetry, failover, IPv4/IPv6 parity, and newly added subnets/workloads.
- **Private endpoints cut public exposure without granting access to managed services**; pair them with endpoint policies, IAM/resource authorization, and TLS identity.
- **Egress filtering and east–west microsegmentation curb lateral movement and exfiltration**, yet cannot replace app authorization or govern content sent to permitted PaaS APIs.
- **Kubernetes, serverless, and managed PaaS need network controls at their own abstraction layers**, verified in runtime rather than trusted by feature name.
- **IaC, policy-as-code, audits, drift detection, and expiring exceptions** keep cloud network changes reviewable and revocable.
- **Flow logs are neither packet captures nor business audits**; correlate firewall, DNS, API/DB, IAM, and control-plane logs for accurate root cause.
- **Positive and negative testing in authorized labs** provides the strongest proof that deployed policies genuinely protect trust boundaries.
