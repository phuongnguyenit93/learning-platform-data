# Controlling Public IP Addresses in Cloud Network Security

A **public IP address** is an address routable across the public Internet under applicable networking rules, enabling a resource or access point to exchange traffic outside private networks. In cloud environments, **allocating, assigning, publishing, routing, protecting, monitoring, and releasing public IPs** are core pillars of attack-surface governance. A small change—enabling auto-assigned public IPv4 on VMs, creating an Internet-facing load balancer, or adding an IPv6 route—can inadvertently open a new entry path.

However, **holding a public IP does not mean a service is wide open to the entire Internet**. Actual reachability depends on routing, interface/service bindings, listeners, security groups/firewalls, NACLs, product policies, and application protocols. Conversely, **having zero public IPs on a VM does not mean an application cannot be reached from the Internet**: it can still be exposed via load balancers, API gateways, CDNs/WAFs, reverse proxies, or PaaS managed public endpoints.

Within **SECURITY_NETWORK_SECURITY**, public IP governance must operate alongside **network segmentation, firewalls/NGFWs, TLS/PKI, DNS security, VPN/ZTNA, NAC, DDoS protection, IDS/IPS/NDR, cloud IAM, and incident monitoring**. The goal is not banning every public IP, but **provisioning only where justified, permitting only exact flows, authenticating callers/services properly, retaining operational evidence, and reclaiming addresses promptly when retired**.

Examples use documentation ranges such as **`192.0.2.0/24`**, **`198.51.100.0/24`**, **`203.0.113.0/24`**, and **`2001:db8::/32`**; these are non-production illustrative ranges. Architectural differences across AWS, Azure, and Google Cloud are noted conceptually; always verify exact capabilities, resource types, regions, and provider policies before deployment.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish **public IPv4, private IPv4, global IPv6, IPv6 ULA, public IP resources, public service endpoints, and egress IPs**.
2. Explain why **public addressing**, **routing**, **firewalls**, and **authentication/authorization** are independent conditions.
3. Identify public IPs attached to **VMs/NICs, load balancers, gateways, NAT, firewalls, VPNs, Kubernetes LoadBalancers, and PaaS services**.
4. Build a **multi-account/subscription/project, region, VPC/VNet, environment, and owner public inventory**.
5. Design **default-deny public exposure**, owned/expiring exceptions, change permissions, and preventive guardrails.
6. Govern **inbound**, **outbound source NAT**, and **IPv6** paths without mistaking NAT for a complete firewall.
7. Explain the value and limits of **WAFs, DDoS protection, CDNs, reverse proxies, VPN/ZTNA, private endpoints, and source-IP allowlists**.
8. Verify **DNS A/AAAA records, TLS certificates, hostnames, public IP drift, stale DNS, and resource lifecycles**.
9. Measure **actual access exposure, control-plane edits, traffic flows, port exposure, NAT usage, and IP costs**.
10. Respond to incidents involving **misassigned public IPs, shifted egress IPs, out-of-policy open ports, IPv6 bypasses, or released IPs with dangling DNS**.
11. Build **positive/negative tests** and runbooks thorough enough to audit a public exposure architecture.

## 2. Understanding "public IP" accurately in the cloud

**Public IPv4** typically denotes an address from a publicly routable pool allocated by a cloud provider or organization to a resource or egress point. **Private IPv4** addresses per RFC 1918 comprise:

- **`10.0.0.0/8`**
- **`172.16.0.0/12`**
- **`192.168.0.0/16`**

Private IPv4 addresses are not directly routed across the global Internet in standard setups; reaching IPv4 Internet targets from private networks generally requires **source NAT or an intermediate gateway**.

**IPv6 global unicast** addresses can be globally routable, subject to provider prefixes, routes, and policies. **IPv6 Unique Local Addresses (ULA)**, typically under **`fc00::/7`**, do not share global Internet routing behavior. Never apply the IPv4 rule "no public IP means no Internet path" blindly to dual-stack workloads.

### 2.1. Four concepts too often conflated

| Concept | Right question | Example |
|---|---|---|
| **Public IP resource/allocation** | Which addresses are allocated or reserved in the cloud? | Elastic IP, cloud public IP resource, static external IP |
| **Public IP association** | Which endpoint/NIC/LB holds the address? | IP A bound to a public load balancer frontend |
| **Public network reachability** | Do routes and firewalls allow packets to the endpoint? | Internet clients reach TCP/443 on the LB |
| **Public service exposure** | Is a listener/application actively serving requests? | WAF → public API enforcing OAuth and AuthZ |

A **reserved yet unattached** public IP creates no Internet listener. Conversely, a VM **without its own public IP** can still receive external traffic via an upstream LB or published service.

### 2.2. A public address is not a trusted identity

One IP may represent thousands of users behind **CGNAT**, multiple services behind a proxy, or many workloads behind NAT. Permitting an IP in a firewall **never proves** requests come from an approved user or service.

Sensitive flows require **TLS certificate validation, mTLS, OAuth/OIDC, workload identity, and resource-level authorization** as appropriate.

## 3. Why manage public IPs as security assets?

Public IPs can expose services to external scanning and connectivity. Risk arises not solely from an open port, but from **not knowing a public path exists**.

Typical failure scenarios:

- A test VM receives an auto-assigned public IPv4 and exposes SSH/RDP.
- A security group rule changes from a narrow admin CIDR to **`0.0.0.0/0`**.
- A Kubernetes Service is switched to **`LoadBalancer`**, creating a new external frontend.
- A managed database toggles public access outside any change window.
- An IPv6 workload carries a **`::/0`** route and broad inbound rule despite private IPv4.
- A retired Elastic/static IP is released while DNS still points to it.
- A NAT egress IP rotates, causing valid partner rejections or audit mismatches.
- A VM runs a public endpoint lacking TLS/PKI or application authentication.

**Principle:** always know **which address, attached to which resource, owned by whom, exposing which service, why it needs public access, what controls protect it, and when it expires**.

### 3.1. Public IP exposure differs from asset criticality

Not every public IP poses identical risk. A public HTTPS WAF/LB enforcing strong AuthN/AuthZ, rate limits, and sound ops matches intended design. A public database accepting connections everywhere poses far greater danger.

Prioritize reviews by:

1. **Application and data class:** public marketing site, payments API, remote admin, database, logging pipeline.
2. **Access path:** direct Internet vs. via CDN/WAF/VPN/private links.
3. **Port/protocol and listener:** TCP/443, UDP/443, SSH, RDP, database ports, custom admin ports.
4. **Access policy:** source restrictions, service identities, MFA, TLS, least privilege.
5. **Exploitability:** software versions, misconfigurations, weak credentials, missing patches.
6. **Blast radius on compromise:** sensitive data, availability, lateral movement.

## 4. Four network paths that must be distinguished

```mermaid
flowchart LR
    User["Internet client"]
    VM["VM with public IP\nListener + host firewall"]
    Edge["Public CDN/WAF/LB\nTLS/AuthN/Rate control"]
    Private["Private application\nNo public IPv4"]
    NAT["NAT / egress\nPublic source IP"]
    API["Approved external API"]
    User -->|"Direct inbound"| VM
    User -->|"Managed ingress"| Edge
    Edge -->|"Private upstream"| Private
    Private -->|"Outbound connection"| NAT
    NAT -->|"SNAT outbound"| API
```

**Path 1: Public VM.** Internet clients connect straight to the VM's IP if routes and firewalls permit. The VM owns listener security, host firewalls, patching, and identity.

**Path 2: Public edge.** Internet enters a public **load balancer, CDN, WAF, or API gateway**, with private backends behind it. This is the preferred way to publish web/API apps without assigning public IPs to every host.

**Path 3: Outbound NAT.** Private workloads lack individual public IPv4s yet exit to the Internet via the **public egress IP** of a NAT gateway, firewall, or proxy, strictly for outbound-initiated connections.

**Path 4: Private connectivity.** Workloads reach private endpoints, peering, interconnects, or VPNs without public Internet addresses on those app endpoints.

When auditing an IP, identify **which path it serves**. Protection, logging, and lifecycle rules differ drastically across paths.

## 5. Having a public IP differs from Internet reachability

Suppose a VM holds public IP **`203.0.113.24`**. Several states are possible:

- The VM is **outbound-only**; inbound firewalls open zero ports.
- TCP/443 is open to the Internet; HTTPS serves authenticated requests.
- TCP/22 is restricted exclusively to an approved VPN/bastion egress IP.
- The security group permits TCP/443 yet the host firewall blocks it or no process listens.
- The app binds strictly to **`127.0.0.1`** or a private NIC rather than receiving external traffic as assumed.
- The public IP allocation exists yet sits unattached to any live endpoint.

### 5.1. Reachability evaluation model

```mermaid
flowchart TD
    S["Public IP/resource discovered"]
    A{"Is IP bound to a valid\nendpoint or frontend?"}
    B{"Do routes / provider Internet\npaths align?"}
    C{"Do firewalls / SG / NACL\nallow packets?"}
    D{"Is listener / service\naccepting protocol?"}
    E{"Do TLS / AuthN / AuthZ\nmatch policy?"}
    F["Document exposure level\nand risk classification"]
    X["Do not claim Internet reachability\nfrom address inventory alone"]
    S --> A
    A -- No --> X
    A -- Yes --> B
    B -- No --> X
    B -- Yes --> C
    C -- No --> X
    C -- Yes --> D
    D -- No --> F
    D -- Yes --> E --> F
```

Even a *reachable service* may demand identity and deny unauthenticated TCP connections. **Vulnerability exposure** must be assessed independently from whether a port completes SYN/TLS.

### 5.2. An open firewall rule does not prove a running listener

An inbound SG allowing **`0.0.0.0/0:443`** remains a **configuration risk** even before any listener starts; a later app deploy immediately activates exposure. Enforce both **preventive policies** and authorized reachability checks.

## 6. Multi-account, multi-environment public IP inventory

Enterprise cloud networks span **accounts/subscriptions/projects, VPCs/VNets, regions, clusters, and clouds**. A public IP inventory must be far richer than a list of IP strings.

### 6.1. Minimum inventory schema

| Field | Example | Purpose |
|---|---|---|
| **Provider/account/project** | `production-network-account` | Pinpoint ownership boundary |
| **Region/zone** | `region-a / zone-1` | Evaluate DR, pathing, locality |
| **Public address/prefix** | `203.0.113.24/32`, `2001:db8:1::/64` | Identify IP, separate IPv4/IPv6 |
| **Allocation ID / resource ID** | `public-ip-resource-001` | Avoid confusion when IPs reassign |
| **Resource type** | VM NIC / LB frontend / NAT / firewall / gateway | Distinguish ingress vs. egress |
| **Association/attachment** | `frontend api-public` | Identify bound resource |
| **DNS names** | `api.example.net` | Map public identities |
| **Exposure purpose** | HTTPS ingress / partner API egress | Business reason for public IP |
| **Allowed ports/protocols** | TCP/443; UDP/443 if QUIC used | Policy verification |
| **Ingress source policy** | public users, trusted edge, admin VPN | Access breadth |
| **Identity and TLS** | Public PKI + OAuth; mTLS | Authentication controls |
| **Owner/business service** | Platform / customer-api | Accountability |
| **Environment and data class** | prod / sensitive | Risk prioritization |
| **Provisioning source** | Terraform/module/case ID | IaC governance |
| **Created/last changed** | Timestamp, change ticket | Drift/lifecycle tracking |
| **Exception expiry** | Time-limited waiver | Prevent permanent temp rules |
| **Last verification** | Reachability test / firewall review | Proof of current state |

### 6.2. Inventory must capture every exposure type

Look beyond **Elastic IPs** or VM external IPs. Audit:

- VM/instance **ephemeral public IPv4**, static/reserved allocations, multi-NIC hosts.
- Public **load balancers, ingress controllers, API gateways, app gateways, CDN/WAF origins**.
- **NAT gateway / firewall public egress IPs** and outbound NAT pools.
- Public interfaces on **VPNs, bastions, remote-admin tools, or network appliances**.
- **Managed databases, object storage, serverless, and PaaS public endpoints**.
- **Kubernetes LoadBalancer Services**, public ingresses, external DNS controllers.
- **Global IPv6 addresses/prefixes** and `::/0` routes.
- **DNS A/AAAA/CNAME** records—active, historical, and stale.
- **Allocated yet unattached addresses**, with owners, costs, and reclamation plans.

Many managed services expose **DNS/fabric-backed public endpoints** without allocating a traditional public IP resource inside your account. Scanning only account-owned IP objects misses such Internet-exposed services.

## 7. Public IP lifecycle: allocate, attach, rotate, reclaim

Public IPs require an explicit operational lifecycle:

```mermaid
flowchart TD
    R["Service requests public access"]
    V["Validate justification:\nowner, data, port, threat model"]
    P{"Permitted by policy?"}
    A["Reserve / Allocate IP\nor choose managed frontend"]
    T["Attach / Publish:\nRoutes + DNS + Security controls"]
    O["Observe / Review:\nFlows, logs, authorized scans"]
    U{"Still required?"}
    C["Detach,\nupdate DNS/allowlists,\nreclaim IP per plan"]
    X["Deny or use private access"]
    R --> V --> P
    P -- Yes --> A --> T --> O --> U
    P -- No --> X
    U -- Yes --> O
    U -- No --> C
```

### 7.1. Questions every public IP request must answer

- Which service, owner, and environment?
- Why is a **direct public IP** needed instead of LB/WAF/ZTNA/private endpoint?
- Is the IP for **inbound, outbound, or both** by design?
- Which ports/protocols and allowed sources/destinations apply?
- Are public DNS, certificates, monitoring, and alerts configured?
- Do partners or DR plans require a static IP?
- Who holds privileges to edit routes, attach IPs, or open firewalls?
- Does the allocation have an **expiration or review date**?

### 7.2. IP allocation differs from IP association

A **reserved/static** address can sit allocated without attachment. An **ephemeral** address changes across resource lifecycles. Detaching an IP from a VM does not automatically purge it from DNS, partner allowlists, or monitors.

Worse, releasing an IP back to the cloud pool **allows reassignment to another customer** per provider policy—turning leftover DNS records or IP allowlists into operational and security hazards.

## 8. Ephemeral public IPv4, reserved/static, and BYOIP

Distinguish these addressing models:

| Type | Meaning | Governance priorities |
|---|---|---|
| **Ephemeral/auto-assigned public IPv4** | Assigned by provider for resource/instance lifetime | Address churns; never use as stable identity |
| **Static/reserved public IPv4** | Retained on an allocation and attached per policy | Cost, ownership, attachment, safe release, DR |
| **Bring Your Own IP (BYOIP)** | Customer-owned/authorized prefix onboarded to cloud | Ownership proofs, BGP/ROA, onboarding, failover |
| **Provider-managed public frontend** | LB/CDN/API frontend IPs managed by provider | Hostnames, IP stability guarantees, DNS, TLS, routing |

### 8.1. Static IPs do not guarantee high availability

A static IP can still point to a failed instance, dead listener, broken route, or blocked firewall. For HA, prefer **DNS/LB managed frontends** over pinning individual VMs to fixed IPs.

### 8.2. BYOIP carries distinct obligations

When onboarding your own public prefixes to the cloud, verify:

- Prefix ownership and authorization rights.
- Route advertisement rules, ROA/RPKI, and provider validation steps.
- Migration plans across data centers and cloud providers.
- Protections against **route hijacks/misannouncements** at edge boundaries.
- Public prefix inventory, ownership, and incident escalation paths.

**BYOIP does not secure the endpoint itself**; once routed to the cloud, inbound firewalls, TLS, AuthN, and app vulnerabilities remain critical.

## 9. Ingress: exposing public IPs only for appropriate services

External entry points commonly include:

- Customer-facing **HTTPS websites/APIs**.
- Employee/partner **VPN/ZTNA gateways**.
- Internet-facing **mail gateways or authoritative DNS**.
- Purpose-built **public UDP services**.
- Approved **public callback/monitoring endpoints**.

Avoid treating direct public VMs as the default pattern. For web/API workloads, prefer **public LB → WAF/API gateway → private backends**.

### 9.1. Inbound reference pattern

```mermaid
flowchart LR
    Clients["Internet clients"]
    DNS["Public DNS\napi.example.net"]
    Edge["Public CDN/WAF/LB\nTLS, rate limit, routing"]
    App["Private app instances\nNo direct public IP"]
    DB["Private DB\nNo Internet default route"]
    Audit["Logs / SIEM / Audit"]
    Clients --> DNS --> Edge
    Edge -->|"Private approved flows"| App
    App -->|"Restricted DB access"| DB
    Edge -. "Security events" .-> Audit
    App -. "AuthZ decisions" .-> Audit
```

Operational requirements:

1. The edge holds valid TLS certificates matching target hostnames and policy.
2. Backends accept connections strictly from **trusted edge/private paths** on exact ports.
3. Public Internet clients cannot reach backends directly via alternate IP/IPv6 routes.
4. Gateways enforce **WAF/rate limits/AuthN** as designed while backends still enforce resource-level AuthZ.
5. Health checks, capacity, DDoS handling, and failover are tested.
6. DNS, edge, and regional edits are tracked in inventory and change control.

### 9.2. An Internet-facing load balancer does not fix application bugs

WAF is only one layer. **BOLA/IDOR, SQL injection, business-logic flaws, SSRF, broken token checks, and broad IAM** still require secure coding, AuthZ, and backend controls.

## 10. Direct public VMs: when justified and how to harden

Legitimate cases exist for direct public IPs on VMs—such as specialized appliances, scoped labs, gateways, or legacy apps incompatible with private frontends. Require **documented exceptions and explicit hardening**.

### 10.1. Minimum baseline

- Attach public IPs only for **approved use cases**.
- Open only required **ports/protocols**; never open `0.0.0.0/0` for admin ports.
- Configure both host firewalls and cloud SGs/NSGs/VPC firewalls.
- Require **SSH keys, short-lived credentials, MFA via gateways**, or managed remote admin.
- Maintain patching lifecycles and vulnerability management.
- Never expose credentials, metadata services, debug ports, or databases publicly out of policy.
- Enable logging, alerts, and authorized external exposure reviews.
- Inspect IPv6 in parallel whenever NICs hold global addresses.
- Set owners, expirations, and migration plans toward private endpoints/LBs.

### 10.2. Never rely on security by obscurity

Moving SSH from TCP/22 to a high port **does not replace authentication** or stop automated scanning. Likewise, omitting public DNS records will not prevent Internet-wide scanners from finding active listeners.

## 11. Server administration should rarely require public IPs

Many teams assign public IPs solely for remote SSH/RDP administration, needlessly widening attack surface unless tightly controlled.

Prefer alternatives:

- **VPN/ZTNA** enforcing identity/MFA and authorization to exact management targets.
- **Managed session / remote admin** via provider agents/control planes, eliminating Internet SSH/RDP listeners.
- **Hardened bastions/jump hosts** with auditing and strict source restrictions.
- **Private interconnects** from corporate data centers.
- **Ephemeral administrative access** granted just-in-time with expiry.

### 11.1. Bastions still require strict policies

An Internet-facing bastion lowers the count of public VMs yet remains a **high-value target**. Enforce MFA/IdP, device posture where supported, SSH key lifecycles, session logging, host hardening, and DR. A bastion does not replace permissions on target hosts.

### 11.2. Shrinking management-port attack surface

Public **TCP/22 or TCP/3389 open to anywhere** carries severe risk even with strong credentials. Restrict source ranges and prioritize retiring public admin listeners under Zero Trust.

## 12. Outbound: public egress IPs differ from inbound exposure

A private workload without its own public IP still reaches the Internet using the **public IP of a NAT gateway, firewall, or proxy**, which partners may allowlist.

```mermaid
sequenceDiagram
    participant W as Private workload 10.20.10.8
    participant NAT as NAT gateway egress 198.51.100.18
    participant P as Partner API 203.0.113.9:443
    W->>NAT: TCP connect to partner:443
    NAT->>NAT: SNAT private IP/port to public IP/port
    NAT->>P: Connection from 198.51.100.18
    P-->>NAT: Response for existing NAT mapping
    NAT-->>W: Translate response to private workload
```

This shows **outbound IPv4 SNAT logic**, not every provider implementation or IPv6 path.

### 12.1. Why govern public egress IPs?

- One egress IP can represent **hundreds of workloads**.
- Partners rely on IP allowlists; unplanned IP changes break live integrations.
- Outbound abuse from one compromised workload **damages shared IP reputation** for healthy apps.
- Incident attribution requires mapping public IP:port back to private workloads/traces if telemetry supports it.
- NAT gateways and egress IPs carry costs plus **capacity/port limits** per provider.

### 12.2. Scope egress per workload

Never treat a wide-open Internet NAT gateway as an excuse to skip egress policy. Combine **egress firewalls, DNS filtering, proxies, private endpoints, workload identities, domain/service allowlists, connection pooling**, and auditing.

## 13. IP allowlists: helpful, not identity

A partner API may restrict callers to **your organization's public egress IPs**. This adds a network constraint without authenticating the caller.

### 13.1. Security limits

- Multiple services or users often share the same source IP.
- Any compromised VM inside the allowlisted egress zone shares that IP to call the API.
- Public IPs change during failovers, NAT swaps, provider changes, or release/reallocation.
- Clients behind **VPNs, proxies, or CGNAT** are indistinguishable by IP alone.
- Partners may see an **IPv6 source address** outside the IPv4 allowlist.

### 13.2. Sound B2B integration pattern

```text
Network access:
  approved-egress-public-IPs -> partner TLS endpoint

Transport identity:
  verify partner hostname + certificate chain

Client/API identity:
  mTLS client certificate OR OAuth client credentials
  OR protocol-specific strong authentication

Authorization:
  only approved actions/resources/tenants

Operations:
  log source service + partner API decision + correlation ID
```

**Public IP allowlisting is one condition, not a complete policy.**

### 13.3. Multi-zone and DR validation

If Zone A exits via NAT-A and Zone B via NAT-B, partner allowlists must cover **all approved egress IPs**. Regional DR failovers can switch IPs and routes; test ahead of time with test accounts rather than discovering gaps during an outage.

## 14. Public IPv6: risks missed when auditing IPv4 alone

Global unicast IPv6 addresses are globally routable without requiring NAT44 for Internet access.

A dual-stack workload can have:

- **Private IPv4** with zero public IPv4.
- **Global IPv6** bound to its interface.
- A default **`::/0`** route to an Internet path supported by the provider.
- IPv6 firewall rules differing from IPv4.

Auditing only public IPv4s and **`0.0.0.0/0`** rules misses active IPv6 Internet paths completely.

### 14.1. IPv6 checklist

1. Inventory global IPv6 addresses/prefixes across NICs, subnets, and LBs.
2. Inspect **`::/0` routes** and next hops.
3. Review inbound IPv6 firewalls and **`::/0`** source rules.
4. Verify security parity with IPv4: TCP/443, UDP/443, admin ports, outbound.
5. Check **DNS AAAA** records and client dual-stack preference.
6. Verify app TLS/certificates/hostnames over IPv6 targets.
7. Inspect IPv6 flow logs rather than only IPv4 NAT metrics.
8. Account for IPv6-only or NAT64/DNS64 paths where deployed.

### 14.2. Egress-only is not IPv4 NAT

Clouds offering IPv6 **egress-only Internet gateways** or similar outbound controls block unsolicited inbound connections by design, yet **do not necessarily rewrite source addresses like IPv4 PAT**.

Check **provider semantics** instead of assuming "outbound NAT protects everything" applies to IPv6.

## 15. DNS, certificates, and public IP changes

Users connect via **hostnames**, rarely raw IPs. Changing public IPs makes DNS a prime source of outages or misrouting.

### 15.1. How DNS ties to public exposure

- **A records:** hostname → IPv4.
- **AAAA records:** hostname → IPv6.
- **CNAME/ALIAS or provider records:** hostname → managed frontend.
- **Public certificates:** bind hostname identity per TLS trust, not permanently to one IP.
- **DNS TTL/caching:** determines how long resolvers retain cached records.
- **Reverse DNS/PTR:** required by select protocols (e.g., email), never replaces TLS certs.

### 15.2. Stale DNS risk

Suppose **`legacy.example.net → 203.0.113.24`** pointed to an old VM. Ops releases the public IP while forgetting to delete the A record. Later, the provider reassigns that IP to another tenant, leaving your hostname pointing at infrastructure you no longer control.

Depending on the service, users hit the wrong host, fail requests, or risk spoofing if identity checks are weak. **TLS hostname validation** mitigates part of this for HTTPS, yet not every protocol/client verifies strictly.

### 15.3. Safe IP retirement sequence

1. Identify **resource and business owner**.
2. Audit usage across inbound, outbound, DNS, allowlists, certificates, monitoring, and DR.
3. Provision replacement endpoints and run **positive tests** on the new path.
4. Update or remove DNS records, egress/partner allowlists, and inventories.
5. Account for DNS TTL caching windows and hardcoded-IP clients by risk.
6. Detach the address, stop listeners, and release the IP per change plan.
7. Confirm **zero remaining dependencies** and monitor for stale references.
8. Record timestamps, operators, rationale, and verification evidence.

**Never release an IP before clearing DNS and dependent references** whenever traffic might shift to an unowned party.

## 16. Static IPs, DNS failover, and high availability

Static public IPs simplify partner allowlists and legacy integrations, yet **availability** depends on underlying resources, regions, routes, and failover mechanics.

### 16.1. Three common models

| Model | Strengths | Considerations |
|---|---|---|
| **IP attached directly to VM** | Simple for small workloads | Tied to VM lifecycle, failover, single-host exposure |
| **Public LB / front door** | Private backends, health checks, load distribution | LB/WAF availability, DNS, upstream TLS, origin bypass |
| **Global/CDN managed ingress** | Distributed edge, routing, caching/DDoS features per product | Provider lock-in, origin protection, cert/DNS lifecycle |

Never assume every managed LB/CDN provides **static IP guarantees** or identical failover speeds. Where fixed IPs are mandatory, verify exact product/SKU/region guarantees and allowlist update processes.

### 16.2. DNS failover is rarely instantaneous

Even with fast record updates, **resolver caching, client DNS pin behavior, and connection pooling** hold stale endpoints temporarily. DR exercises must measure end-to-end recovery, not merely DNS API success.

## 17. AWS: key public IP control points

In **AWS VPCs**, track:

- **Auto-assigned EC2 public IPv4s** enabled on subnets or ENIs.
- **Elastic IPs** allocated and associated with supported targets.
- **Public-facing load balancers**, API gateways, and frontends.
- **Internet Gateways (IGWs)** and subnet route tables.
- **NAT Gateway public egress IPs** and outbound paths.
- **IPv6 prefix assignments / `::/0` routes** and egress-only gateways where used.
- Managed services exposing **public endpoints/accessibility** independently of EC2 public IPs.

### 17.1. Evaluating an EC2 instance with public IPv4

Determine:

1. Which instance and ENI hold the public address?
2. Is it **auto-assigned** or an Elastic IP?
3. Which route table attaches to the subnet, and where do IPv4/IPv6 default routes go?
4. What do inbound/outbound SGs and NACLs allow?
5. What OS listeners and host firewalls run?
6. Does it genuinely need a public IP, or can **SSM/managed sessions, VPN, or private LB** replace it?
7. Will automation re-attach a public IP after manual removal?

### 17.2. IAM and guardrails

Restrict permissions for:

- Allocating, associating, or releasing public IPs.
- Launching instances/ENIs with public-IP auto-assignment.
- Creating/editing Internet-facing load balancers.
- Adding or modifying IGW/egress routes.
- Editing SGs, NACLs, or firewall policies.
- Modifying public DNS records.

Combine **IAM policies, org-level preventive guardrails, config/compliance scanners, and IaC reviews**, verifying exact API actions and resource semantics.

### 17.3. Public IPv4 cost considerations

Public IPv4 addresses are scarce; providers charge based on IP type, attachment state, or allocation model. Because pricing/SKUs evolve, avoid hardcoding prices into policy—use **billing inventories and cost attribution** to spot idle or unowned allocations.

## 18. Azure: public IP resources, subnets, and NAT

In **Azure**, distinguish:

- **Azure Public IP address resources** bound to supported frontends/resources.
- **VM NIC IP configurations** and public IP associations.
- **Public Load Balancers, Application Gateways, Front Door**, or other Internet-facing services.
- **Azure NAT Gateways** attached to subnets for outbound egress.
- **NSGs, Azure Firewall, UDRs, and effective routes**.
- **Managed-service public network access** settings per service.

### 18.1. Common pitfalls

- Assigning a **Public IP** to a VM purely for **outbound** Internet access when NAT/controlled egress fits better.
- Treating **NSG rules** as sufficient while UDRs or PaaS public endpoints create out-of-policy paths.
- Seeing a NAT Gateway on a subnet and assuming **all traffic** uses NAT, ignoring UDRs, firewalls, or side paths.
- Treating an **allocated IP resource** as proof an external listener is active.
- Neglecting IAM/RBAC permissions over creating public IPs or editing NSGs.

### 18.2. Checking PaaS public network access

Managed databases, storage, and AI endpoints can expose **public network access** via provider domains without allocating a standalone static public IP to your NIC. Track IAM, private endpoints, service firewalls, and public-access toggles in inventory.

## 19. Google Cloud: external IPs, Cloud NAT, and firewalls

In **Google Cloud VPCs**, review:

- **Compute Engine VM external IPs** (ephemeral and static/reserved).
- **External load balancer frontends** with DNS/SSL policies.
- **Cloud NAT** serving eligible private workloads outbound.
- **VPC Firewall Rules / hierarchical firewall policies**, routes, and org policies.
- **GKE external LoadBalancer Services/Ingress/Gateway** provisioning public frontends.
- Public endpoints of managed, serverless, API, and storage services.

### 19.1. Common pitfalls

- A VM without an external IPv4 still reaches the Internet through **Cloud NAT**, meaning outbound paths remain open.
- **Public forwarding rules/frontends** created by automation or Kubernetes controllers still expose services publicly even when backend VMs lack external IPs.
- **Organization policy constraints** blocking external IPs may prevent new VM external IPs yet still require auditing exceptions and exposure via LBs or PaaS.
- Cloud NAT and routing/control planes differ from AWS NAT Gateways; never copy AWS route tables verbatim to GCP.

### 19.2. Provider-neutral takeaway

On every cloud, inspect **resource inventory + effective routing + firewall/public access policies + live endpoints + workload identities**, rather than searching solely for objects named "public IP".

## 20. Kubernetes: Service LoadBalancers can create unexpected IPs

Cluster workloads use **private Pod IPs**, yet a Kubernetes **`Service: LoadBalancer`** or publicly configured Ingress/Gateway controller can provision a **cloud public frontend**.

```mermaid
flowchart LR
    Internet["Internet users"]
    C["Cloud LoadBalancer\nExternal public address"]
    K["Kubernetes Service"]
    Pods["Private pods\nNo per-pod public IP"]
    Internet --> C --> K --> Pods
```

### 20.1. What to govern

- **Who can create `Service: LoadBalancer`** or public Gateways/Ingresses?
- Which namespaces permit public exposure under admission policies?
- Do annotations/provider flags correctly distinguish **internal vs. external** LBs?
- Do **controller-created External IPs** feed automatically into inventory?
- Deleting Kubernetes objects—does it leave **orphaned LBs, public IPs, or DNS records**?
- Do frontends enforce TLS, WAF, AuthN/AuthZ, and rate limits?
- Can backends suffer **direct bypasses** via NodePort or alternate paths?

### 20.2. ServiceAccount and controller permissions

Developer Kubernetes ServiceAccounts must not freely trigger public cloud frontends. Combine **Kubernetes RBAC, admission controls, controller cloud IAM, and policy-as-code**.

### 20.3. Private Pods do not mean private APIs

Teams often say "our pods only have private IPs" while a public LB routes straight into the Service. Track **external public ports/hostnames**, not just pod IPs.

## 21. Public IPs on managed PaaS and serverless

Managed services rarely surface as VM NICs. Many expose:

- Provider-managed **public HTTPS URLs**.
- **Public network access enabled/disabled** toggles.
- Client IP ACLs or VNet/VPC integrations.
- Supported private endpoints / service connect options.
- Independent API auth / IAM controls.
- Edge/CDN/managed LB routing whose public IPs shift across the provider's network.

### 21.1. Especially for data services

A PaaS database or object store with a public endpoint **does not automatically expose unauthenticated data**; real exposure depends on **network access rules and IAM/resource policies**.

Still, exposing public endpoints raises attack surface for brute force, misconfigurations, and abuse. For sensitive data, prefer **private access + identity policies**; where public access is unavoidable, enforce strict conditions, logging, and ownership.

### 21.2. Never protect PaaS solely with IP allowlists

IP allowlists break down with mobile/CGNAT users or rotating serverless egress IPs. Public APIs require **OAuth/mTLS, tenant-level AuthZ, and WAF/rate limits** rather than treating stable IPs as credentials.

## 22. Control-plane controls: who can allocate and assign public IPs?

**Public IP governance** goes beyond firewall syntax—it protects **permissions to alter infrastructure**.

Sensitive control-plane operations:

- Allocating, assigning, or releasing public IPs.
- Enabling auto-assigned external addresses.
- Creating Internet-facing load balancers/gateways.
- Modifying subnet **`0.0.0.0/0`** or **`::/0`** routes.
- Opening broad source CIDRs in firewalls/NSGs/SGs.
- Flipping PaaS from private to public network access.
- Provisioning public cluster ingress via automation.
- Repointing DNS records to new public IPs.
- Changing NAT egress IPs affecting partner allowlists.

### 22.1. Separation of duties model

| Role | Needed permissions | Restricted permissions |
|---|---|---|
| **App Developer** | Request public endpoints via approved standards | Opening arbitrary public ports/routes |
| **Network Operator** | Deploy routes/IPs per change plan | Bypassing org IAM/policy guardrails |
| **Security Reviewer** | Review policies and evidence | Unchecked full deployment rights |
| **Platform Automation** | Provision LBs/IPs inside scoped namespaces/projects | Assigning public IPs to arbitrary workloads |
| **Cloud Auditor / SOC** | Read-only inventory, flow/audit logs | Unauthorized resource edits |
| **Break-glass Admin** | Emergency recovery per procedure | Routine un-audited usage |

Enforce **least privilege** across org IAM and IaC pipelines. Clean firewalls today can open tomorrow if too many principals hold edit rights without review.

## 23. Preventive, detective, and remedial controls

Deploy all three layers:

1. **Preventive:** org policies/IAM restrictions blocking unapproved public IPs or `0.0.0.0/0` rules.
2. **Detective:** asset scans, config drift detection, cloud audits, and exposure monitoring flagging non-compliant resources.
3. **Remedial:** risk-tiered tickets or automated remediation reclaiming IPs or closing exposure carefully.

### 23.1. Why all three are needed

Guardrails block new VM public IPs yet **do not clean up pre-existing public endpoints**, managed PaaS toggles, or LBs launched by privileged roles. Conversely, nightly scans miss brief exposure windows.

### 23.2. Avoid outage-causing auto-remediation

Automatically deleting every untagged public IP could sever a live public API or VPN gateway due to tag drift. Categorize actions:

- **Critical unapproved exposure:** pre-tested, approved auto-closing controls.
- **Potential drift:** alerts/tickets and owner confirmation.
- **Known exception:** verify owner, scope, expiry, and compensating controls.
- **Unknown dependency:** inspect DNS, allowlists, and DR before releasing IPs.

Always test **remediation safety**, especially where IP or DNS shifts are hard to roll back cleanly.

## 24. Pseudopolicy: public IP exception and exposure baseline

The snippet below states **policy intent**, not directly runnable Terraform or native AWS/Azure/GCP manifests.

```yaml
# Pseudopolicy: illustrative spec, do not apply verbatim.
policy_id: CLOUD-PUBLIC-EXPOSURE-BASELINE
defaults:
  direct_public_ip_on_private_workloads: deny
  public_management_ports_from_anywhere: deny
  allowed_public_ingress_models:
    - managed-https-edge-with-waf
    - approved-vpn-or-ztna-gateway
  require_owner: true
  require_business_reason: true
  require_expiry_for_exceptions: true
  require_change_record: true
internet_ingress:
  default_deny: true
  approved_tcp_ports: [443]
  approved_udp_ports: []  # e.g. HTTP/3 or VPN if justified
  inspect_ipv4_and_ipv6: true
  require_tls_hostname_verification: true
  require_application_authorization: true
origin:
  forbid_direct_public_bypass: true
  allow_only_trusted_edge_or_private_paths: true
public_egress:
  require_registered_source_ip_set: true
  use_controlled_nat_or_proxy: true
  separate_prod_from_dev_when_necessary: true
identity:
  restrict_public_ip_assignment_permissions: true
  restrict_route_and_firewall_change_permissions: true
monitoring:
  inventory_interval: organization-defined
  alert_public_ip_new_or_reassociated: true
  alert_public_access_without_approval: true
  correlate_dns_routes_firewall_flow_logs: true
exceptions:
  require_security_review: true
  record_compensating_controls: true
  revoke_on_expiry: true
```

Environments serving legitimate UDP/443 (**HTTP/3/QUIC**), authoritative DNS, mail relays, or VPNs require controlled allowances rather than blanket bans. Policies must fit **actual use cases** rather than rigid allowlists.

## 25. IaC and policy-as-code: preventing accidental public IPs

Infrastructure-as-Code puts public IPs and ingress paths under review—yet misconfigured module defaults or missing checks still introduce exposure.

### 25.1. Deployment control loop

```mermaid
flowchart LR
    PR["Infrastructure change PR"]
    CI["Static policy/IaC validation"]
    Review["Security + Service owner review"]
    Deploy["Cloud control plane deploy"]
    Inventory["Inventory/effective path reconciliation"]
    Test["Positive/negative reachability tests"]
    PR --> CI --> Review --> Deploy --> Inventory --> Test
    Test -. "Drift/failure feedback" .-> PR
```

### 25.2. High-value policy rules

- Forbid **direct public IPs** on unapproved workload classes absent a tracked exception ID.
- Forbid **`0.0.0.0/0` or `::/0`** on management ports outside explicitly reviewed cases.
- Restrict **public load balancers/ingresses** to authorized namespaces/accounts.
- Enforce **owner, service, environment, change ID, and classification** metadata.
- Validate SGs/NACLs/NSGs, public-endpoint toggles, and **routes together**.
- Check both public IPv4 **and IPv6**.
- Enforce TLS/PKI and WAF/rate limits on baseline Internet-facing APIs.
- Prevent direct public IPs on backends/DBs designed strictly for private ingress.
- Flag allocated-unattached IPs and DNS pointing to released IPs.
- Require signed exceptions rather than hardcoding pipeline **allow-all** rules.

### 25.3. IaC does not replace runtime verification

A Terraform plan misses **cloud resources spawned dynamically by controllers** or manual drift. Continuously reconcile **desired state vs. observed effective state**.

## 26. Cloud inventory commands: read-only examples

Run these strictly on **authorized accounts/subscriptions/projects and resources**. Commands below observe state without modifying IPs or configs; store sensitive inventory outputs securely.

### 26.1. AWS CLI

```bash
# Public IPv4 allocations/associations via Elastic IPs
aws ec2 describe-addresses

# Public/Private NIC/IP mappings in the active account + region
aws ec2 describe-network-interfaces

# Instances and public IP metadata
aws ec2 describe-instances

# Configured Internet and NAT paths
aws ec2 describe-internet-gateways
aws ec2 describe-nat-gateways
aws ec2 describe-route-tables

# Source/destination exposure rules
aws ec2 describe-security-groups
aws ec2 describe-network-acls
```

These commands **do not span every account, region, or managed PaaS endpoint automatically**. Paginate and iterate across regions using read-only IAM, or query a centralized **asset inventory/aggregator** to avoid blind spots.

### 26.2. Azure CLI

```bash
# Public IP address resources in the active subscription
az network public-ip list --output table

# Network Interfaces and IP configurations
az network nic list --output table

# NAT gateway inventory
az network nat gateway list --output table

# NSGs and route tables
az network nsg list --output table
az network route-table list --output table
```

For PaaS, also inspect **service-specific public network access**, private endpoints, and DNS, since public PaaS endpoints do not always surface as workload Public IP resources.

### 26.3. Google Cloud CLI

```bash
# IP address resources: reserved internal/external in scope
gcloud compute addresses list

# VM instances and external network metadata
gcloud compute instances list

# Forwarding rules / public LB frontends
gcloud compute forwarding-rules list

# Firewall rules
gcloud compute firewall-rules list

# Project/network routes
gcloud compute routes list
```

Global/static addresses and certain LB products require additional queries; **do not treat these commands as a complete inventory**. Verify active project, region, network, and read permissions.

### 26.4. Kubernetes inventory in an authorized cluster

```bash
# Services and external endpoints across readable namespaces
kubectl get services --all-namespaces -o wide

# Ingress resources
kubectl get ingress --all-namespaces
```

Also inspect **Gateway API resources, controller annotations, and live cloud load balancers**, watching for orphaned assets. An External-IP value alone does not confirm WAF or SG alignment.

## 27. Runtime observation on VMs and apps

The cloud control plane owns IP bindings; guest OSes often see only part of NAT/IGW behavior.

### 27.1. Linux read-only

```bash
# Interfaces and host-visible addresses
ip -br address
ip -4 route show
ip -6 route show

# Listening TCP/UDP sockets
ss -lnt
ss -lnu

# Guest OS route decision to an illustrative address
ip -4 route get 203.0.113.10
```

**Note:** in many clouds, the guest OS sees only a private IP and virtual-router default route while the provider maps public IPv4 externally; absence of a public IP in **`ip addr`** does not prove the VM has no external IP association.

### 27.2. Authorized DNS and HTTPS checks

```bash
# Query DNS A/AAAA where dig is installed
dig api.example.net A
dig api.example.net AAAA

# Inspect HTTPS on an authorized/owned endpoint
curl -I -v https://api.example.net/

# TLS check with SNI and strict hostname verification
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -verify_hostname api.example.net \
  -verify_return_error
```

**`curl -I`** sends `HEAD`, so an HTTP 405 response does not necessarily indicate a network/TLS fault. Never disable certificate verification to claim connectivity succeeds, and never port-scan unauthorized third-party IPs.

### 27.3. Windows PowerShell read-only

```powershell
# Interface and IP settings
Get-NetIPConfiguration
Get-NetIPAddress

# OS route tables
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

# TCP listeners
Get-NetTCPConnection -State Listen
```

In cloud environments, always combine guest output with **control-plane NIC/public IP bindings, effective routes, firewalls, and managed LBs/ingresses**.

## 28. Exposure monitoring: tracking changes

Key signals to watch:

| Signal | Why it matters | Evidence source |
|---|---|---|
| **New public IP allocation** | New Internet asset or idle cost | Cloud asset audit/config |
| **Attach/reassociate public IP** | Existing IP now serves a different asset | Cloud control-plane logs |
| **Public IP removed/released** | Broken DNS/allowlists, IP reuse risk | Change logs, DNS inventory |
| **New Internet-facing LB/API** | Private backends suddenly exposed publicly | LB configs, DNS, flow logs |
| **`0.0.0.0/0` inbound on sensitive port** | Public admin or service exposure | SG/NSG/VPC firewalls |
| **`::/0` inbound or IPv6 route** | Unmonitored public IPv6 path | IPv6 effective routes/firewalls |
| **PaaS public network access enabled** | Data/service accessible outside private VPC | Service configs and IAM |
| **New A/AAAA/CNAME** | New public hostname or stale reference | DNS change/audit logs |
| **NAT egress IP changed** | Partner allowlists and traffic attribution break | NAT resources and partner logs |
| **Unexpected connection/byte spikes** | Abuse, misconfiguration, DDoS, or retry storms | VPC flow logs, WAF/NDR/IDS |
| **New public listener** | Port opened after deploy or agent install | Host telemetry, authorized probes |
| **WAF bypass / direct origin flow** | Requests hit backend directly | Firewall/flow logs + edge correlation |
| **IPv4/IPv6 policy mismatch** | Unintended bypass across address families | Dual-stack negative tests |

### 28.1. Reducing false positives

A public IP on a CDN/WAF or TCP/443 open to the Internet on a public website can be completely intentional. Enrich alerts with **asset owner, endpoint class, environment, data sensitivity, change window, allowlist exceptions, and reachability checks**.

Do not classify every public IP as an incident, nor ignore public IPs merely because cloud health checks look green.

## 29. NAT mapping and public egress IP attribution

A shared public egress IP makes attributing external events to exact internal workloads challenging. Investigations require correlating:

- Public source IP and translated source port where supported.
- Destination IP/port, protocol, and timestamp.
- Private source IP/port and NIC/workload ID.
- NAT/egress appliance and route.
- VPC/VNet flow logs and host telemetry.
- Request ID / trace ID and caller/application identity.

### 29.1. Illustrative event

```json
{
  "event_time": "2026-11-28T03:20:00Z",
  "event_type": "public_egress_observation",
  "cloud_resource": "orders-worker-a",
  "source_private_ip": "10.20.10.15",
  "destination_ip": "203.0.113.10",
  "destination_port": 443,
  "transport": "tcp",
  "egress_public_ip": "198.51.100.18",
  "translated_source_port": 40001,
  "identity": "orders-worker-prod",
  "policy_id": "PARTNER-API-EGRESS",
  "trace_id": "trace-demo-001",
  "credential_values_logged": false
}
```

This is a **synthetic sample event**, not default provider log output. Record translated ports or identities only when backed by **reliable telemetry**—never guess from public IPs. Never log access tokens, private keys, or sensitive payloads in network events.

### 29.2. Limits of NAT logs

Not all managed NAT gateways retain **full per-flow translation tables** with identical granularity and retention. Correlate **cloud flow logs, firewalls, host process logs, and application traces**. Where evidence is missing, mark **attribution unknown**.

## 30. Protecting public endpoints against scanning and DDoS

Public IPs inevitably draw scanning, probing, and unwanted traffic. **Public exposure** must address both application security and **availability**.

### 30.1. Defense layers

- **Network/transport controls:** firewalls, DDoS mitigation, upstream filtering, connection limits.
- **Edge controls:** CDNs, WAFs, rate limiting, bot management where appropriate.
- **Transport trust:** TLS certificates, SNI/ALPN, mTLS for B2B/admin APIs.
- **Application controls:** OAuth/AuthN, object-level AuthZ, secure coding, input validation.
- **Operational controls:** patching, secret rotation, authorized vulnerability scans, capacity testing.
- **Observability:** WAF decisions, L4 metrics, IDS/IPS, NDR, server/resource logs.

### 30.2. Hiding origins and stopping bypasses

If a public API sits behind a WAF/CDN while its origin retains a **direct public IP**, attackers can hit the origin directly if routes/SGs allow. Mitigate:

1. Permit origin ingress strictly from **trusted edge/private connectivity** per design.
2. Enforce **host-level and application auth** even behind a WAF.
3. Audit IPv6, alternate ports, and legacy DNS records.
4. Add **origin authentication** via mTLS, shared secrets/tokens, or private links where supported.
5. Run negative tests confirming direct origin access fails cleanly.

### 30.3. Public IP changes do not stop DDoS

Simply moving behind NAT or swapping IPs does not cure public-ingress DDoS. Rely on upstream DDoS mitigation, rate limits, autoscaling/capacity planning, and SLO-aligned runbooks.

## 31. Threat modeling: risks associated with public IPs

| Scenario | Impact | Appropriate defense |
|---|---|---|
| VM receives out-of-policy public IP | Unaccounted Internet entry path | Preventive guardrails, inventory, drift alerts |
| SSH/RDP open to `0.0.0.0/0` | Brute-force and service exploits | Private admin paths, MFA, restricted sources |
| Unchecked global IPv6 inbound | Bypasses IPv4-only restrictions | IPv6 inventory, `::/0` route/firewall audits |
| Public LB origin retains open IP | Bypasses WAF and rate limits | Origin restrictions, mTLS / private links |
| PaaS mistakenly enables public access | Expands data attack surface | Private endpoints, service policies, IAM |
| Source-IP allowlist is sole AuthN | Co-located workloads behind NAT impersonate caller | mTLS/OAuth, resource-level AuthZ |
| IP released while DNS still points to it | Misrouted traffic, outage, spoofing/phishing risk | Dependency inventory, safe retirement |
| Elastic/static IP reassigned to wrong asset | Public identity shifts to unintended service | IAM approvals, resource mappings, audits |
| NAT IP rotates without updating partner | 403 errors, outages, broken attribution | Approved egress IP registry + DR tests |
| Unowned public IPv4 | Idle cost, unpatched, no incident owner | Ownership tagging + reclamation workflow |
| Overbroad IAM edits any route/SG | Rapid widespread public exposure drift | Least privilege, policy-as-code, change control |
| Public gateway saturated | DDoS or availability outage | DDoS protection, WAF/LB, load testing |
| Port scans discover new listeners | Exploits against unpatched services | Patching, detection, narrow port exposure |
| Inconsistent DNS/certificates | Wrong hostname served or TLS failures | DNS/TLS validation and change sequencing |
| Out-of-sync multi-region IP lists | DR fails when clients/partners reject backup IP | Cross-region inventory and failover tests |

### 31.1. Two critical permission layers

- **Control-plane authorization:** who can allocate IPs, open firewalls, edit DNS/routes, or toggle public endpoints?
- **Data-plane/application authorization:** who can connect and invoke actual resources/actions?

Control both. Clean firewalls today fail if an overprivileged operator or pipeline widens them tomorrow.

## 32. Investigation workflow for unexpected public IP exposure

```mermaid
flowchart TD
    Alert["Alert: new public IP or public endpoint"]
    Owner{"Belongs to approved\nasset / owner / change?"}
    Identify["Verify resource, attachment,\nDNS, region, environment"]
    Path{"Are routes, firewalls,\nand listeners reachable?"}
    Risk["Assess data class, ports,\nidentity, exposure window"]
    Contain["Block unauthorized path per\nrunbook, preserve evidence"]
    Verify["Test allow/deny,\nservice health, logs"]
    Report["Update inventory,\nroot cause, and guardrails"]
    Alert --> Owner
    Owner -- Unknown --> Identify --> Path
    Owner -- Approved --> Path
    Path -- Yes --> Risk --> Contain --> Verify
    Path -- No --> Risk
    Risk --> Report
    Verify --> Report
```

### 32.1. Step 1 — Identify the exact resource

Capture **provider, account/project/subscription, region, resource ID, IP, IPv4/IPv6, attachment, timestamp, DNS, and owner**. Since identical IP strings get recycled over time, always track **resource IDs and timestamps**.

### 32.2. Step 2 — Confirm the real access path

Inspect:

1. Routes and effective next hops.
2. SGs/NSGs/VPC firewalls/NACLs.
3. LB listeners, API gateway routes, or VM sockets.
4. Cloud-managed PaaS public-access settings.
5. DNS A/AAAA/CNAME records and TLS certificates.
6. Alternate IPv6 paths or WAF bypasses.
7. IAM/resource/AuthZ policies for data services.

### 32.3. Step 3 — Contain by risk

When public access is **unauthorized** and high-risk, block ingress or revoke permissions immediately. However, avoid blindly releasing a public IP before verifying DNS, VPNs, partner allowlists, or DR dependencies—doing so can cause outages or hand the IP to a third party.

### 32.4. Step 4 — Preserve evidence

- Cloud audit events and the actor/automation behind the change.
- IaC commits, change tickets, and policy versions.
- Relevant network, flow, and WAF logs.
- Runtime listener and host telemetry.
- Test outcomes from **authorized probe sources**.
- Timeline of exposure, containment, and post-fix validation.

**Never scan the Internet outside authorized scopes**; use organization-approved external validation workflows when needed.

## 33. Runbook for reclaiming unneeded public IPs

A safe retirement workflow:

1. Identify the IP resource, owner, and **all current/historical attachments**.
2. Classify role: **inbound frontend, direct VM, NAT egress, VPN gateway, or idle reservation**.
3. Trace DNS records, TLS certs, WAF/LB routes, partner allowlists, monitors, and DR configs.
4. Select a replacement endpoint/egress IP if the service remains active.
5. Deploy the replacement and verify **positive tests** first.
6. Migrate DNS/routes/allowlists safely, respecting TTL caching and hardcoded-IP clients.
7. Detach the public IP within a change window, keeping rollback viable.
8. Release the IP per process once zero dependencies remain; if reserved for DR, keep an owner/expiry and track cost.
9. Check for **stale DNS and residual Internet reachability** post-change.
10. Update inventory, billing tags, audits, monitoring, and runbooks.
11. Run **negative tests** proving the retired endpoint and ports are unreachable.
12. Document timestamps, approvers, blast radius, and lessons learned.

### 33.1. Difference between detach and release

- **Detach/disassociate:** unbinds the IP from an endpoint while keeping it allocated/owned by you.
- **Release:** returns the allocation back to the provider pool, relinquishing control.
- **Delete frontend resource:** may trigger automatic deletion of managed IPs depending on service—verify resource dependencies.
- **Update DNS/allowlists:** separate tasks that never happen automatically upon detaching an IP.

## 34. Operational scenarios

### 34.1. Case A — Test VM accidentally gets a public IPv4

**Context:** a pipeline launches a VM in a new subnet with auto-assign public IPv4 enabled. Initially only a test port opens, then a later edit widens TCP/22.

**Investigation:** trace resource ID, IP attachment history, subnet defaults, routes, SG/host firewall, pipeline IAM, and rule edit timestamps.

**Remediation:** block public admin paths, switch to managed sessions/VPN, fix IaC module defaults, add preventive guardrails, and alert on new public assets—do not merely delete the VM and ignore the policy flaw.

### 34.2. Case B — Public API behind WAF yet origin stays directly reachable

**Context:** an API sits behind CDN/WAF, while the backend VM retains a public IP allowing inbound 443 from anywhere.

**Risk:** requests can hit the origin directly without WAF/rate limits; trusted proxy headers or rate counters skew.

**Remediation:** restrict origin ingress strictly to trusted edge/private paths, add origin authentication if needed, preserve app AuthZ, and run negative tests blocking direct access.

### 34.3. Case C — Partner rejects API calls after NAT public IP change

**Context:** a private app shifts to a backup zone's NAT gateway for HA; the partner API returns 403.

**Hypotheses:** the new public egress IP is missing from the partner allowlist, or credentials/scopes differ—never guess from 403 alone.

**Evidence:** source IP seen by the partner, NAT associations, route selections, API responses, sanitized token logs, and change timeline.

**Remediation:** register all approved primary/DR egress IPs beforehand, maintain mTLS/OAuth, and test failover proactively.

### 34.4. Case D — IPv4 is private yet IPv6 exposes SSH

**Context:** public audits checked only EC2 external IPv4s, missing global IPv6 and inbound **`::/0:22`**.

**Risk:** SSH listens publicly over IPv6 on a host operators assumed was private.

**Remediation:** audit IPv6 addresses/prefixes, `::/0` routes, and IPv6 firewalls; block public management, enforce private admin paths, and test dual-stack.

### 34.5. Case E — Public IP released before cleaning DNS

**Context:** a legacy app retires; ops releases its static IP yet leaves **`legacy.example.net`** pointing to it.

**Risk:** stale DNS leads clients to an unowned IP if reassigned by the provider, or prolongs outages.

**Remediation:** update/remove DNS and dependencies per change plan, allow cache expiry, alert on stale records, and map IPs↔hostnames in inventory. Never assume old certs or IPs stay under your control.

### 34.6. Case F — Service LoadBalancer spawns an out-of-policy public IP

**Context:** developers switch a Kubernetes Service to **`LoadBalancer`** while debugging, provisioning a public cloud frontend.

**Risk:** new unapproved endpoint skips standard WAF/gateway controls and logging.

**Remediation:** restrict Service types/annotations with admission policies, isolate namespace roles, govern controller cloud IAM, decommission the endpoint cleanly, and publish via standard TLS/AuthZ ingress.

### 34.7. Case G — PaaS database stays public while VMs are private

**Context:** app VMs hold no public IPs, yet a managed DB has public network access enabled with broad firewall ranges.

**Risk:** DB endpoint faces the Internet; even if auth is enabled, brute-force and misconfiguration exposure rises sharply.

**Remediation:** enforce private endpoints, DB auth/IAM, TLS, tight firewalls, logging, and cloud guardrails on public-access toggles, verified per product semantics.

## 35. Public IP control test matrix

| ID | Authorized test | Expected outcome |
|---|---|---|
| **T01** | Multi-account/project/region inventory | Captures all public allocations and owners |
| **T02** | EC2/VM receives out-of-policy auto-assigned public IP | Guardrail blocks or triggers alert |
| **T03** | Reserved static IP unattached to resources | Tracked as allocated/unattached, not exposed |
| **T04** | Public VM holds IP with inbound deny | Zero unsolicited Internet connections accepted |
| **T05** | Standard HTTPS public LB | Valid clients succeed via TLS/AuthN/AuthZ |
| **T06** | Internet client targets private backend directly | Blocked even while LB API succeeds |
| **T07** | Management TCP/22 or 3389 from Internet | Denied; private admin path succeeds |
| **T08** | Public SG/NSG allows `0.0.0.0/0` on sensitive port | Flagged/remediated by policy |
| **T09** | IPv6 `::/0` and global IPv6 interface | Evaluated at parity with IPv4 policy |
| **T10** | App IPv4 traffic via NAT egress | Source IP matches approved egress set |
| **T11** | Dual-stack app attempts IPv6 Internet egress | Permitted only on approved IPv6 path |
| **T12** | Zone B/DR uses distinct NAT public IP | Partner allowlist covers all approved IPs |
| **T13** | IP allowlist passes with invalid API token | API rejects at AuthN/AuthZ |
| **T14** | Private service endpoint to cloud API | No public inbound needed; IAM enforced |
| **T15** | PaaS enables public network access unapproved | Detected even without VM public IPs |
| **T16** | Managed DB public endpoint holds broad firewall | Policy flags/blocks per baseline |
| **T17** | Unapproved public Kubernetes LoadBalancer | Blocked by admission/cloud guardrails |
| **T18** | Service LoadBalancer switched to private | Orphaned cloud IPs/LBs/DNS reviewed |
| **T19** | IaC allocates public IP missing owner/exception | Pipeline policy check fails |
| **T20** | Unprivileged operator attempts public IP bind | Cloud IAM denies |
| **T21** | Public IP re-associated outside change window | Audit/alert fires |
| **T22** | DNS A/AAAA still points to IP scheduled for release | Dependency check blocks premature release |
| **T23** | IP released with DNS still pointing in lab | Stale-record monitor alerts |
| **T24** | LB frontend rotates certificate | TLS SAN/chain and hostname checks pass |
| **T25** | Direct-origin request bypasses WAF | Blocked by origin SG/private path |
| **T26** | Bounded high valid load hits public API | DDoS/rate controls uphold target SLO |
| **T27** | Shared public NAT IP across workloads | Attribution uses flow/host/app evidence |
| **T28** | NAT egress IP rotates in failover lab | Inventory, alerts, and partner flows update |
| **T29** | Idle/unattached public IP exceeds lifetime limit | Owner-verified reclamation avoids blind breaks |
| **T30** | Unapproved `0.0.0.0/0` or `::/0` route added | Route drift triggers alert |
| **T31** | HTTPS endpoint over both IPv4 and IPv6 | Consistent TLS/AuthZ and firewall enforcement |
| **T32** | Managed session/VPN replaces public SSH | Admin succeeds without open public ports |
| **T33** | Primary public frontend fails in DR scenario | Fails over per approved architecture/SLO |
| **T34** | App returns 403 while TCP/TLS succeeds | AuthZ 403 never misdiagnosed as IP/route fault |
| **T35** | Attempting deletion of in-use IP in rollback test | Dependency check stops unsafe release |
| **T36** | Orphaned public IP cost review | Inventory reconciles cleanly with billing |
| **T37** | Recovery after faulty firewall/public edit | Rollback preserves valid path and denies bad paths |
| **T38** | Cloud monitor detects new public endpoint | Captures owner, severity, evidence within SLA |

**Run negative tests only with authorized accounts, assets, and probe sources**; never scan third-party systems or generate destructive loads. Production public-IP tests require change windows, rollbacks, and monitoring.

## 36. Misconceptions to avoid

| Misconception | Why false | Accurate view |
|---|---|---|
| "Having a public IP means the app is publicly open" | Routes, firewalls, or listeners may block | Separate allocation, attachment, reachability, exposure |
| "No public IP on a VM means no public endpoint" | LBs, PaaS, and API gateways expose Internet ingress | Inventory all frontends |
| "A public subnet gives every VM a public IP" | IP assignment differs from subnet routing | Check NIC/instance/subnet settings |
| "Private IPv4 cannot reach the Internet" | NAT, proxies, and egress gateways enable it | Inspect outbound paths |
| "NAT is a firewall blocking exfiltration" | NAT rewrites addresses without validating targets/payloads | Enforce multi-layer egress policies |
| "A public egress IP identifies a single workload" | Many hosts share one NAT IP | Correlate workload identity and logs |
| "An IP allowlist replaces OAuth/mTLS" | IPs do not authenticate applications | Pair network allowlists with AuthN/AuthZ |
| "A public IP without DNS won't be found" | Internet scanning sees raw IPs | Secure listeners and firewalls |
| "Changing the SSH port secures the host" | Does not replace auth or patching | Use private admin paths, MFA, least privilege |
| "IPv6 doesn't matter once IPv4 is blocked" | `::/0` and global IPv6 open independent paths | Enforce dual-stack inventory + controls |
| "Having a WAF guarantees the origin is private" | Origins may keep direct IPs/rules | Allow only trusted edge/private origin paths |
| "Managed services always show an account public IP" | Provider-managed frontends use service domains | Check public-access settings and DNS |
| "A static public IP guarantees service HA" | Hosts, backends, or regions can still fail | Design and test LB/DR failover |
| "Detaching a public IP cleans up DNS/allowlists" | DNS and partner rules are independent | Retire dependencies explicitly |
| "Releasing an IP ends all risk" | IP may be reassigned while stale DNS persists | Clear references before release |
| "Public IPv4 pricing is always fixed" | Pricing varies by provider, region, and attachment | Check current billing and SKUs |
| "`0.0.0.0/0:443` always equals `0.0.0.0/0:22` in risk" | Public APIs differ from remote admin | Evaluate risk by service, identity, and patching |
| "Scanning EC2 external IPs is sufficient" | Misses PaaS, Kubernetes, LBs, and IPv6 | Run multi-resource-type inventories |
| "Cloud IAM doesn't affect public exposure" | IAM governs creating/opening public assets | Enforce IAM guardrails and audits |
| "Policy-as-code stops all runtime drift" | Manual edits and controllers bypass IaC | Reconcile observed effective state |
| "WAF eliminates need for app AuthZ" | WAF doesn't fix BOLA or business logic | Keep secure coding and resource AuthZ |
| "Partner 403 always means NAT IP changed" | Can be token, scope, or business rejection | Check every layer systematically |
| "Unused public IPs should be deleted immediately" | May support DR, allowlists, or DNS | Verify ownership and dependencies first |
| "Global IPv6 is always reachable" | Routes, firewalls, and listeners still apply | Verify end-to-end |
| "Control-plane logs replace network flow logs" | Config edits differ from live packets | Combine audit + flow + app telemetry |

## 37. Cloud public IP governance checklist

- [ ] Inventory tracks public IPv4, global IPv6 prefixes, allocation/resource IDs, and owners.
- [ ] Inventory spans all accounts/subscriptions/projects, environments, regions, and clouds in use.
- [ ] Clearly distinguishes **public ingress**, **public egress**, **allocated-unattached**, and **public PaaS endpoints**.
- [ ] PaaS/serverless public-access settings are inventoried separately.
- [ ] Kubernetes LoadBalancer Services, Ingresses, and Gateways have inventories and admission controls.
- [ ] Private VMs never receive auto-assigned public IPv4 unless explicitly permitted.
- [ ] Public management ports never open to the whole Internet; VPN/ZTNA/managed sessions preferred.
- [ ] Public web/API ingress uses TLS/PKI, AuthN/AuthZ, and WAF/rate limits matched to risk.
- [ ] Backends/origins accept traffic strictly from trusted edge/private paths where required.
- [ ] Effective routes, IGWs/NAT/firewalls, and SGs/NSGs/NACLs are evaluated together.
- [ ] IPv6 `::/0`, global IPv6 addresses, and IPv6 firewalls match IPv4 governance parity.
- [ ] Public NAT/firewall egress IPs have documented owners, services, and destination policies.
- [ ] Partner allowlists cover all approved primary, multi-zone, and DR egress paths.
- [ ] IP allowlists never replace service authentication; mTLS/OAuth and resource AuthZ apply.
- [ ] Public DNS A/AAAA/CNAME records, TLS certs, and IP bindings reconcile regularly.
- [ ] Alerts catch stale DNS or released IPs still referenced by hostnames.
- [ ] Static/unattached public IPs track owners, purposes, expirations, and cost attribution.
- [ ] BYOIP prefixes document ownership, routing/ROA, and incident runbooks where used.
- [ ] IAM restricts allocating/associating/releasing IPs and creating public LBs/ingresses.
- [ ] Edits to `0.0.0.0/0`, `::/0` routes, public-access toggles, and firewalls require review.
- [ ] Preventive guardrails, detective scans, and owned remediation policies operate together.
- [ ] IaC modules avoid insecure public defaults and enforce CI policy tests.
- [ ] Controllers and out-of-band automation are monitored for drift.
- [ ] Telemetry integrates cloud audits, inventories, flow logs, WAF/IDS/NDR, and app logs.
- [ ] NAT flow attribution pairs public egress IPs with trace/flow/host evidence.
- [ ] Alerts detect new/reassociated public IPs, open admin rules, and new public PaaS endpoints.
- [ ] Alerts catch IPv6 policy mismatches, origin bypasses, and egress source-IP drift.
- [ ] Cloud billing views track idle public IPs, NAT costs, and data transfers.
- [ ] Positive/negative tests verify routes, SGs/firewalls, TLS, source IPs, and authorization.
- [ ] Failover tests verify standby IPs, hostnames, and partner allowlists.
- [ ] Runbooks handle unauthorized public IPs, direct-origin exposure, and IPv6 bypasses.
- [ ] IP detach/release plans verify DNS, allowlists, monitoring, and dependencies upfront.
- [ ] Exceptions carry owners, business reasons, security sign-off, expirations, and rollbacks.
- [ ] All testing stays strictly within authorized targets and defined scope.

## 38. Summary

**Controlling public IP addresses** means governing **addresses, attachments, routing, firewalls, identities, DNS, resource lifecycles, and observability** simultaneously. Public IPs appear across VMs, load balancers, NAT gateways, VPN/firewall appliances, and provider-managed endpoints—making "does this VM have a public IP?" an incomplete security check.

Sound design answers **who may allocate/bind public IPs, which services truly need public ingress, which workloads need public egress, which IPv4/IPv6 paths are open, which controls authenticate and authorize callers, who monitors drift, and how retired IPs are safely reclaimed**. Distinguish **direct public IPv4**, **public frontend → private backend**, **outbound NAT**, **private endpoints**, and **global IPv6** across multi-account, multi-zone, and multi-cloud estates.

Within **SECURITY_NETWORK_SECURITY**, public IP governance succeeds when integrated with **segmentation, cloud IAM, firewalls/NGFWs, TLS/PKI, VPN/ZTNA, WAF/DDoS, DNS security, service-to-service identity, IDS/IPS/NDR, and multi-source telemetry**. Success means **exposing only what is approved, denying unauthorized paths cleanly, preserving legitimate availability, and retaining evidence to investigate every address or surface change**.
