# Internet Gateway and NAT Gateway in Cloud Network Security

An **Internet gateway** and a **NAT gateway** are two core components when designing connectivity between an organization's private cloud network and the Internet or other network domains. Although both can appear along the path of Internet-bound traffic, they **do not perform the same job**. An Internet gateway provides or attaches an Internet connectivity path for a virtual network under the provider's model; a NAT gateway performs **network address and port translation** so multiple resources can share external source addresses per policy, typically serving **outbound** connections from workloads not directly assigned public IPv4 addresses.

In the **SECURITY_NETWORK_SECURITY** module, learners should examine these two gateways alongside **route tables, subnets, security groups, network ACLs, firewalls/NGFWs, DNS, proxies, VPNs, IDS/IPS, IAM, and cloud monitoring**. A network connection is considered secure only when **its path, permitted connection initiation direction, resource identity, access rules, and observability** are clear; simply placing hosts behind a NAT gateway is not complete protection.

This lesson uses **general architecture** alongside examples modeled on AWS, Azure, and Google Cloud. Platforms differ meaningfully in how routes are created, how gateways attach, NAT types, availability, and pricing. Therefore, the examples and pseudo-policies below express **design principles**, not copy-paste configuration recipes across all clouds.

## 1. Learning objectives

After completing this lesson, learners can:

1. Distinguish **Internet gateways, NAT gateways, NAT instances, egress firewalls, forward proxies, and load balancers**.
2. Explain **public/private IPv4**, subnet route tables, default routes, next hops, local routes, and the conditions required for a host to genuinely reach the Internet.
3. Trace the path of a **private workload → NAT gateway → Internet → response** session, including source NAT/port translation.
4. Distinguish **outbound connections initiated by private hosts** from **unsolicited inbound connections**.
5. Design routes and policies for **public subnets, private application subnets, and isolated data subnets** without equating subnet names to absolute security levels.
6. Compare product and NAT/Internet attachment differences across **AWS, Azure, and Google Cloud**.
7. Understand **IPv6, egress-only Internet gateways, NAT64/DNS64, dual-stack**, and the risk of IPv6 paths bypassing IPv4 policies.
8. Identify **SNAT port exhaustion, connection tracking, timeouts, IP allowlists, and NAT log correlation** issues.
9. Evaluate **multi-AZ/zone, failover, blast radius, capacity, cost**, and DNS/identity dependencies when building Internet egress paths.
10. Maintain a runbook and **positive/negative test suite** proving intended traffic passes, forbidden traffic is denied, and services survive failure scenarios.

## 2. Mental model: who connects to whom, who translates addresses?

A simple diagram:

```mermaid
flowchart LR
    Public["Public workload / edge"]
    IGW["Internet connectivity\nInternet Gateway"]
    INET["Internet"]
    Private["Private workload\nNo public IPv4"]
    NAT["NAT Gateway\nSource address/port translation"]
    Public <--> IGW
    IGW <--> INET
    Private --> NAT
    NAT --> IGW
```

This diagram illustrates a **typical outbound IPv4 path model**, not an identical deployment structure across every provider. In AWS, a **public NAT gateway** typically resides in a public subnet and uses a path through an Internet gateway to reach the Internet; in Azure or Google Cloud, NAT services do not attach to public subnets/routes in the exact same way.

**Two separate questions:**

- **Internet gateway / Internet access:** Does the virtual network have a routing path and capability to reach the Internet?
- **NAT gateway:** When a packet leaves the private network, **what are its source address/port translated into**, and how are replies mapped back to the session?

A **router with a default route to the Internet** does not guarantee a host holds a public address or can receive external connections. Nor does a **NAT gateway** automatically decide which users or applications may access specific services.

### 2.1. Functional comparison

| Component | Primary function | Do not infer |
|---|---|---|
| **Internet gateway (IGW)** | Provides the connectivity point/capability between a virtual network and the Internet per cloud model | Automatically controls applications or lets every VM receive inbound |
| **NAT gateway** | Translates addresses/ports for connections per policy, commonly outbound IPv4 | Acts as a full firewall, IDS/IPS, or DLP |
| **Route table** | Selects next hop/target by destination prefix and route priority | Having a route means the app is authorized |
| **Security group** | Logical firewall at resource/interface level per platform | Replaces certificates/mTLS or user identity checks |
| **Network ACL / firewall rule** | Controls traffic at subnet/network/host per product | Understands HTTPS content or API permissions |
| **Network firewall/NGFW** | Deep rule, destination, and threat-signature inspection where supported | Fixes application vulnerabilities automatically |
| **Forward proxy** | Acts on client's behalf; can enforce HTTP CONNECT/URL/identity | Automatically stops direct egress if network permits bypass |
| **Load balancer/reverse proxy** | Accepts inbound connections and distributes to backends | NAT gateway replaces ingress publishing |
| **Private service endpoint** | Private connectivity to supported cloud services | Guarantees every service has a private endpoint |

## 3. Foundational concepts: VPC/VNet, subnets, and routes

Cloud providers let organizations create **virtual networks** such as VPCs or VNets, divide IP spaces into subnets, and manage routes, firewall rules, and inter-network connectivity.

### 3.1. Three layers to separate

1. **Addressing:** Does the VM/pod/interface have a private IP, public IP, IPv6, or multiple addresses?
2. **Routing:** Is the path to the destination local, an Internet gateway, NAT, firewall, VPN, transit hub, or another endpoint?
3. **Security policy:** Is traffic blocked by a security group, network ACL, OS firewall, network firewall, identity, or application authorization?

Having a public address yet **lacking a route or being blocked by a firewall** still leaves an app unreachable. Having a default route while a private IPv4 host **lacks an appropriate source address translation mechanism** may prevent Internet communication in standard models.

### 3.2. Longest-prefix match and default routes

Illustrative route table:

```text
10.20.0.0/16      -> local virtual-network route
10.30.0.0/16      -> private VPN / transit attachment
0.0.0.0/0         -> NAT path for selected private subnet
```

Packets to **10.30.20.10** typically match **10.30.0.0/16**, bypassing the default route. Only packets to an Internet address lacking a more specific route traverse **0.0.0.0/0**. In IPv6, the default route is **::/0**, independent of 0.0.0.0/0 policies.

**Do not treat a default route as an access policy.** A `0.0.0.0/0` route sends traffic to a next hop, yet firewalls, application policies, and destination availability still govern the outcome.

## 4. What are public and private subnets really?

Many architecture guides state:

- **Public subnet:** has a path to an Internet gateway or equivalent public Internet access mechanism.
- **Private subnet:** workloads receive no direct public inbound; outbound connections may traverse NAT, egress firewalls, or private endpoints.
- **Isolated subnet:** has no default route to the Internet; connects only to internal/approved services.

However, **subnet names are not self-enforcing security controls**. What matters are the configured routes, IP assignments, and firewall policies.

### 4.1. Public route differs from public reachability

In familiar AWS IPv4 architectures, a subnet with **0.0.0.0/0 → Internet gateway** is often called a public subnet. Yet an EC2 instance holding only a private IPv4 cannot automatically communicate directly with the Internet over IPv4 via the IGW if it lacks a public IPv4/Elastic IP or another suitable mechanism.

Conversely, an EC2 instance with a public IPv4 in a subnet with an IGW route can still have **inbound traffic blocked by security groups, NACLs, or host firewalls**.

### 4.2. Private does not mean incapable of outbound connections

A private application server may need to:

- Download OS patches.
- Send telemetry to an approved SaaS.
- Call a partner API.
- Access a package registry.
- Connect to a cloud service lacking a private endpoint.

Designs should provide **controlled egress** rather than turning every private VM into a public server just to pull updates. A NAT gateway is one option for this requirement.

## 5. Internet gateway: function and boundaries

In cloud models featuring an **Internet gateway** component, the gateway typically acts as the connection point between the virtual network and the Internet. With an **AWS VPC Internet Gateway**, this component attaches to the VPC and is targeted by route tables for Internet destinations as needed.

Distinguish:

- **Route through IGW:** determines where traffic is forwarded.
- **Public IPv4/Elastic IP or global IPv6:** addressability routable from the Internet per provider model.
- **Security group/NACL/host firewall:** controls inbound/outbound traffic.
- **Listening service:** which address/port the application actually binds to and how it authenticates requests.

### 5.1. An IGW is not a reverse proxy

An IGW does not perform HTTPS termination, WAF enforcement, user authentication, or HTTP load balancing. To publish a public API while keeping application servers private, architectures typically place a **public load balancer/reverse proxy/WAF in front of private backends** instead of assigning public IPs to backends.

### 5.2. An IGW is not a complete security boundary

Having an Internet route does not mean all traffic is allowed, yet neither can "a network behind an IGW" be assumed secure. You need to:

1. Assign public addresses only to **components with a direct need**.
2. Design ingress through load balancers, WAFs/API gateways, or hardened endpoints.
3. Enforce **deny-by-default** scoping on security groups, network ACLs, and host firewalls.
4. Never expose databases/management interfaces to the Internet merely because a subnet has an IGW route.
5. Maintain an inventory of public IPs, DNS records, certificates, exposed ports, and owners.
6. Monitor route changes, public IP attachments, and firewall rule drift.

## 6. NAT gateway: solving IPv4 egress

**Network Address Translation (NAT)** rewrites source/destination address details per model; for outbound connections this is typically **SNAT (source NAT)**, often paired with port translation (*PAT/NAPT*).

Example:

- Workload A has private IP **10.20.10.15**.
- Workload B has private IP **10.20.10.16**.
- Both connect to an external API on TCP/443.
- The NAT gateway holds public egress IP **198.51.100.20** in this illustration.
- The external destination sees connections arriving from **198.51.100.20** with NAT-mapped source ports.

**198.51.100.0/24** is a documentation range, not an egress IP usable on the real Internet.

```mermaid
flowchart LR
    A["Private A\n10.20.10.15:51000"]
    B["Private B\n10.20.10.16:51000"]
    NAT["SNAT / PAT Gateway\n198.51.100.20"]
    Internet["External API\n203.0.113.10:443"]
    A --> NAT
    B --> NAT
    NAT -->|"198.51.100.20:40001"| Internet
    NAT -->|"198.51.100.20:40002"| Internet
```

Identical source ports on two private hosts can be mapped to **two different external ports** to distinguish flows by connection context. Specific NAT implementations may use different port allocation algorithms; the diagram does not mandate that every NAT gateway assigns ports 40001/40002.

### 6.1. NAT does not hide "who is who" from the organization

The external target typically sees only the public egress IP behind NAT. However, the operating organization must still be able to correlate **workload → private IP/source port → NAT mapping → public IP/translated port → destination** during investigations.

Without matching mapping logs or telemetry, sharing one public IP across many workloads makes attributing a connection to the right asset difficult.

## 7. Outbound packet flow and return path

Consider a private VM making an HTTPS call to an API on the Internet.

```mermaid
sequenceDiagram
    participant VM as Private VM 10.20.10.15
    participant RT as Private route table
    participant NAT as NAT Gateway
    participant IGW as Internet connectivity / IGW
    participant API as External API
    VM->>RT: TCP SYN to 203.0.113.10:443
    RT->>NAT: Route 0.0.0.0/0 via NAT target
    NAT->>NAT: Allocate SNAT mapping / port
    NAT->>IGW: Packet with translated source
    IGW->>API: Deliver packet to Internet
    API-->>IGW: TCP SYN-ACK to translated address/port
    IGW-->>NAT: Return traffic
    NAT->>NAT: Match existing translation state
    NAT-->>VM: Translate back to private VM
    Note over VM,API: HTTPS handshake and application request after TCP connectivity
```

The diagram reflects a typical IPv4 design path. In Google Cloud or Azure, the steps delivering Internet connectivity and source translation may be implemented differently and may not expose an IGW/route target under the exact same name.

### 7.1. Why an outbound NAT gateway normally does not expose an inbound public service

An outbound NAT gateway establishes mappings when an **internal workload initiates** a valid session. An Internet client sending a new connection to the public egress IP **without an existing mapping or corresponding inbound rule** is normally not forwarded to an arbitrary private workload.

This is a property of the outbound NAT model, **not proof that a NAT gateway is a complete firewall**. Check the provider's exact NAT service, as other NAT/port-mapping variants serve different purposes.

### 7.2. Return traffic still needs security policy alignment

NAT maps responses back to the originating host, yet packets can still fail due to:

- Stateless network ACLs blocking the applicable source/destination ports.
- Host firewalls or security controls rejecting traffic.
- State timeout or released SNAT ports.
- Route, tunnel, or upstream link errors.
- Application/TLS rejection due to certificates or AuthZ.

A "NAT gateway available" status does not prove every request will succeed.

## 8. SNAT, DNAT, PAT/NAPT: three concepts to separate

| Technique | What changes | Example / use case |
|---|---|---|
| **SNAT** | Changes source IP, sometimes source port | Private VM calls Internet via an egress address |
| **DNAT** | Changes destination IP, sometimes destination port | Inbound publishing or redirecting to a server in a specific design |
| **PAT/NAPT** | Statefully translates both address and port | Multiple flows share a public IPv4 |
| **NAT64** | Translates between IPv6 and IPv4 per design | IPv6-only workload accesses certain IPv4 destinations |
| **No NAT / routed connection** | Preserves IP addresses per routing policy | Private interconnect, VPN, peering, certain IPv6 paths |

### 8.1. What is NOT NAT?

- A **reverse proxy** terminates the HTTP connection and opens a new upstream request; it is not merely rewriting IP headers.
- A **public load balancer** may use various network and proxy mechanisms; do not label all of them NAT gateways.
- **Firewalls** enforce connection permissions; NAT performs only address translation, even when running on the same firewall appliance.
- **DNS** maps hostnames to addresses; it does not perform packet NAT.
- **Encryption/VPN** protects traffic in transit; it does not automatically imply SNAT.

In real deployments, one appliance can perform multiple roles. Verify behavior using the **actual data path and policies** rather than marketing names.

## 9. Public/private application architecture

A familiar pattern: the Internet can reach only the load balancer/WAF, application servers have no public IPv4, and the database has no Internet path.

```mermaid
flowchart TD
    Net["Internet"]
    IGW["Internet Connectivity\nIGW / Provider Edge"]
    LB["Public LB / WAF\nIngress HTTPS"]
    APP["Private application subnet\nApp A / App B"]
    DB["Isolated data subnet\nDatabase"]
    NAT["Managed NAT / Egress path"]
    E["Approved external APIs"]
    SG["Security groups / firewall\napp-specific rules"]
    Net --> IGW --> LB
    LB --> SG --> APP
    APP -->|"Only required DB flows"| DB
    APP -->|"Approved egress"| NAT
    NAT --> IGW
    IGW --> E
```

The **APP → DB** connection must traverse an authorized boundary rather than taking a default route to NAT. The **database subnet** needs no Internet default route if all dependencies can stay private; this commonly shrinks the attack surface, though controlled updates, backups, and administration remain necessary.

### 9.1. Responsibilities by layer

| Layer | Decision | Example policy |
|---|---|---|
| Public DNS | Which edge serves the public hostname | `api.example.net` → LB |
| Public ingress | Who may connect and how TLS/WAF apply | Internet → LB TCP/443 |
| LB → application | Which backends and identities are trusted | LB SG → APP SG TCP/8443 |
| APP → DB | Which service may read/write data | APP role → DB TCP/5432 per network and database AuthZ |
| APP → NAT | Which workloads have Internet egress | APP subnet route + egress firewall |
| NAT → external | Which public egress source and mapping apply | Approved SaaS destinations; flow observation |
| Operations | Who may edit routes/SGs/NAT? | Least-privilege IAM + change review |

**Risk of "private subnet = trusted":** if App A is compromised, it can still abuse egress or the path to the DB. Hence **service identity, firewall policies, WAF/API authorization, workload security, and monitoring** are all required.

## 10. Routing example: controlled AWS-style design

This is a **conceptual AWS VPC IPv4 reference pattern** with subnets and a public NAT gateway. Do not apply it verbatim to other environments; even within AWS, check VPC CIDR, AZs, route-table associations, attachments, and endpoints.

### 10.1. Addressing example

- VPC CIDR: **10.20.0.0/16**.
- Public subnet-A: **10.20.0.0/24**.
- Private app subnet-A: **10.20.10.0/24**.
- Isolated DB subnet-A: **10.20.20.0/24**.
- Public NAT gateway-A resides in public subnet-A with an appropriate public egress IPv4.
- Internet gateway is attached to the VPC.

### 10.2. Illustrative route tables

```text
PUBLIC-RT-A
Destination           Target
10.20.0.0/16          local
0.0.0.0/0             Internet Gateway

PRIVATE-APP-RT-A
Destination           Target
10.20.0.0/16          local
0.0.0.0/0             NAT Gateway A

ISOLATED-DB-RT-A
Destination           Target
10.20.0.0/16          local
(no Internet default route)
```

**Note:** these routes illustrate logic, not cloud CLI output. In AWS, a public NAT gateway design involves a public subnet/Elastic IP and an Internet gateway path for Internet egress. By contrast, a **private NAT gateway** is a separate type serving private connectivity goals; do not treat the two NAT gateway types as equivalent.

### 10.3. Why a NAT gateway needs the right placement and routes

If a public NAT gateway is placed in a subnet lacking an **Internet reachability path under the provider's model**, workloads will fail to reach the Internet as expected even if the private subnet's route points to NAT. Similarly, if a private subnet points default traffic to an IGW while workloads lack public IPv4s, that does not substitute for NAT.

### 10.4. Do not send VPC-local traffic through NAT

Local routes within the same VPC CIDR typically take precedence via a more specific prefix. Traffic from APP → DB within the same virtual network should not hairpin out through a NAT gateway and back. To filter east-west traffic, use **subnet/host firewalls, network firewalls, service identity, and segmentation** rather than distorting routes just to "force every packet through NAT."

## 11. How do providers differ?

**Not every cloud has an Internet gateway resource operating identically to an AWS IGW** or requires placing a NAT gateway inside a public subnet.

| Topic | AWS VPC — common model | Azure VNet — common model | Google Cloud VPC — common model |
|---|---|---|---|
| Internet access for VMs/public services | Routes/IGW, public addressing, and security controls | Internet routing fabric + Public IP/LB and appropriate NSG/policy | Routes/Internet path, external IP/LB, and VPC firewall |
| Managed outbound NAT | **NAT Gateway** per subnet and route target; public/private types | **Azure NAT Gateway** associated with subnet, using public IPs/prefixes for outbound | **Cloud NAT** configured regionally via Cloud Router; translates outbound within scope |
| Route management point | VPC route tables attached to subnets | System routes, user-defined routes, and subnet associations per product | VPC routes, dynamic routing/policies, and NAT configuration per model |
| Public IPv4 for private workloads | No per-VM public IPv4 needed when using public NAT gateway | NAT gateway can provide shared outbound IPs for the subnet | Cloud NAT lets eligible instances without external IPv4 reach the Internet |
| Inbound to backends | Public LB, public IP, and ingress products | Public LB/Application Gateway/Front Door or equivalents | External LB/other ingress products |
| Firewall controls | Security Groups/NACLs, firewall products | NSGs/Azure Firewall and other controls | VPC Firewall Rules/policies and security products |

**Do not use this table as an exhaustive feature list or CLI guide.** Resource types, route attachment, route precedence, subnet constraints, NAT behavior, IP quotas, HA, and cost must be checked against the **provider's current service/region/architecture documentation**.

### 11.1. Common pitfalls moving from AWS to Azure

In many Azure designs, a NAT Gateway is **associated with a subnet** as the default outbound source NAT path per platform precedence and routing rules, rather than configured via an Internet gateway route target like the AWS VPC pattern above. If a **user-defined route forces traffic through a firewall/NVA**, the actual path may differ. Therefore, inspect **effective routes** and actual source IPs rather than just checking whether a NAT resource exists.

### 11.2. Common pitfalls moving to Google Cloud

Google Cloud **Cloud NAT** is a managed NAT service configured for eligible resources and regions, typically coordinated with Cloud Router on the **control plane**. This does not mean each outbound packet passes through a user-managed router VM, nor that you must place a NAT instance in a public subnet.

A Cloud NAT configuration **does not automatically provide an Internet policy/app firewall**; routes, VPC firewalls, resource eligibility, and routing topology still must be right.

### 11.3. One subnet can have multiple egress possibilities

In hybrid clouds, traffic may leave via:

- A NAT gateway for standard IPv4 Internet.
- A network firewall/NVA before reaching the Internet.
- A VPN/private interconnect to egress at the data center.
- Private endpoints to reach specific cloud services.
- A proxy/TLS inspection tier for certain web applications.
- IPv6 egress over a separate path.

Build a **route + policy table by destination/source**, rather than assuming "subnet has NAT attached" means every packet uses NAT.

## 12. Public IP, public ingress, and the practical meaning of "no public IP"

A private workload **without an external IPv4** normally cannot accept a direct IPv4 Internet connection solely by an outsider knowing its private IP. However, it can still **receive external traffic through an intermediary component**:

- A public load balancer forwarding requests to private backends.
- An API gateway integrating internally or privately.
- A reverse proxy/CDN reaching the origin via private link or controlled ingress.
- VPN, peering, or a transit hub allowing another network access.
- Serverless/function integration or event bus triggering processing.

**"No public IP" does not mean "no exposed attack surface."** Inspect all entry points, IAM, application APIs, network paths, and data flows.

### 12.1. NAT gateway does not replace an inbound load balancer

If an organization wants to expose **api.example.net** to Internet users, the design should consider a public LB/reverse proxy/WAF or equivalent API ingress service. Outbound NAT **does not** create an HTTPS listener, certificate, or inbound policy to backends.

A self-managed NAT instance can perform DNAT/port forwarding if configured, yet it then diverges from the standard **managed outbound NAT gateway** use case.

## 13. A NAT gateway is not a firewall

A common conceptual mistake is: **"A private VM behind NAT is secure because the Internet cannot open inbound."**

That statement covers only part of **unsolicited inbound connection initiation**. If a private VM is permitted to send requests to any destination, malware on the VM can still call command-and-control servers, exfiltrate data, or use HTTPS to unapproved destinations.

### 13.1. Comparing NAT and firewalls

| Question | NAT gateway | Firewall/NGFW |
|---|---|---|
| Modifies source/destination IP/port? | Yes, per NAT policy | Can include NAT if supported by product |
| Authenticates app or user identity? | Typically no | Can integrate identity-aware policies depending on product |
| Blocks malicious domains/URLs? | Not by default | Possible via DNS/SWG/NGFW/app inspection |
| Detects malware/IPS signatures? | Not by default | Possible with IPS/NGFW if configured |
| Blocks new unmapped inbound connections? | Property of outbound stateful NAT | Explicit firewall policy |
| Logs private/public flow mappings? | May provide matching telemetry/logs | Firewalls typically log allow/deny decisions |
| Decides whether an API request may DELETE? | No | Typically requires API/application AuthZ |

### 13.2. Designing egress defense in depth

1. Firewalls/security groups **open only required ports/destinations** within manageable scope.
2. Use **DNS policies/allowlists/secure web gateways** when domain or URL control is needed.
3. Use **network firewalls/NGFWs** for deep filtering or threat detection requirements.
4. **Endpoint/workload EDR** or runtime controls detect anomalous processes.
5. External APIs enforce **TLS certificate validation and mTLS/OAuth** as needed.
6. NAT logs/flow logs aid investigation, yet do not replace application event logs.
7. IAM grants workloads only minimal permissions for cloud services, even when network egress is permitted.

## 14. Security groups, network ACLs, and host firewalls

In an AWS-style architecture, you may encounter:

- **Security Group (SG):** stateful firewall mechanism attached to supported network interfaces/resources.
- **Network ACL (NACL):** subnet-level filter—typically stateless in the AWS model—with inbound and outbound rules.
- **Host firewall:** iptables/nftables, Windows Firewall, or agent policies inside the VM.
- **Network Firewall/NVA:** centralized enforcement in another network zone.

### 14.1. Stateful vs. stateless

A **stateful firewall** can allow reply packets for a permitted connection using connection state without necessarily needing symmetric rules for every ephemeral return port. A **stateless ACL** requires matching rules in both directions based on packet headers.

For example, when a private VM connects on TCP/443 to an external API, its source port may be an ephemeral port. If a stateless NACL blocks return traffic to that ephemeral port, **NAT holds a valid translation yet the application still times out**.

**Do not assume AWS SG/NACL stateful/stateless properties apply identically to Azure/GCP products.** Always read the exact service semantics of the active provider.

### 14.2. NAT gateways and security groups

For an **AWS managed NAT Gateway**, do not assume you can attach a security group directly to the NAT gateway as you would to an EC2 instance. Protective policies are typically placed at the **workload source, subnet NACL, egress firewall, and other layers**. A self-managed NAT instance has a host firewall/security group like any VM, yet the organization assumes responsibility for patching, HA, and throughput.

### 14.3. Network ACLs do not replace application permissions

A NACL permitting traffic from an address does not mean the caller is authenticated to the API. Even when a response succeeds through NAT, the resource server must still verify **tokens, scopes, user/service identity, and object-level authorization**.

## 15. IPv6: Internet access does not mirror IPv4 NAT

IPv6 offers a far larger address space. In many cloud models, workloads can use **global IPv6 addresses** and route to the Internet **without NAT44**. Thus, controlling only IPv4 `0.0.0.0/0` through NAT leaves **::/0** as another Internet path if IPv6 is enabled.

### 15.1. Three separate questions to ask

1. Does the workload have an **IPv6 address**, and of what type?
2. Where does the **::/0** route point: Internet gateway, egress-only gateway, firewall, or no route?
3. Do IPv6 security policies block **out-of-scope inbound and outbound** flows?

The absence of a public IPv4 does not prove a workload **cannot access the Internet** if an IPv6 path exists.

### 15.2. Egress-only Internet gateway

In **AWS VPC IPv6**, an **egress-only Internet Gateway** supports outbound IPv6 traffic and replies to established connections, while preventing the Internet from initiating arbitrary inbound connections under that model. It is **not identical** to IPv4 NAT and does not require NAT44-style source address translation for IPv6.

**IPv6 security groups/NACLs, routing, DNS AAAA, and IAM/app policies** remain necessary. Designs must be tested against both **0.0.0.0/0** and **::/0**.

### 15.3. NAT64 and DNS64

Some **IPv6-only** environments must reach IPv4-only services. **NAT64** translates between IPv6 and IPv4, often paired with **DNS64** so DNS-using apps can reach IPv4 destinations.

Key points:

- NAT64 **differs from NAT44**; it does more than translate a private IPv4 source into a public IPv4.
- DNS64 can synthesize AAAA records from A records per policy, yet not all DNS-aware applications behave identically.
- DNSSEC validation, IPv4 literals, embedded IPv4, and protocol specifics can cause compatibility issues.
- Managed cloud NAT64/DNS64 capabilities **vary by provider and service**.
- Egress controls, log sources, and mappings must cover both address families.

**Do not unconditionally disable IPv6 just to avoid configuring it.** Properly define IPv6 paths and test policies, or formally decide not to deploy IPv6 under an approved architectural plan.

## 16. Fixed egress addresses and partner IP allowlists

Many B2B services rely on **source IP allowlists**. Partners require all API requests from your organization to arrive from a declared set of public IPv4 addresses.

A NAT gateway can aggregate traffic from multiple private workloads behind one or more **public egress IPs** per configuration. Consider:

- Does the NAT gateway have **one or multiple public IPs**?
- Do different zones/regions use different egress IPs?
- During failover, does the outbound IP remain unchanged?
- Could another Internet path allow traffic to bypass NAT?
- Is IPv6 used directly toward the partner?
- Does outbound traffic over a **proxy, VPN, or interconnect** carry a different source IP?
- Does the provider change/rotate IPs during upgrades or recovery?

### 16.1. An IP allowlist is not complete authentication

A single public egress IP can represent **many workloads**. The partner knows a request arrived from a permitted IP, yet **cannot verify which service sent it**.

B2B channels require **mTLS, OAuth 2.0 client credentials, signed requests, or API authentication** commensurate with risk; source-IP allowlisting is only an additional network layer.

### 16.2. Two zones, two egress IPs

Suppose APP-A in Zone A uses NAT-A and APP-B in Zone B uses NAT-B. If the partner allowlists only NAT-A's public IP, requests from Zone B may hit **403/connection drops**, even with identical DNS/TLS and application credentials.

Register the complete **approved egress IP set**, plan failover, and verify via telemetry at the authorized target/test endpoint rather than guessing from VM IPs.

## 17. High availability: zones, regions, and shared NAT risks

A NAT gateway is a traffic aggregation point. When designing **multi-AZ/multi-zone**, examine **failure domains, dependencies, route associations, and egress IPs**—not just VM counts.

### 17.1. Per-zone model

```mermaid
flowchart TD
    A["Private APP-A\nZone A"]
    B["Private APP-B\nZone B"]
    NA["Managed NAT-A\nZone A egress"]
    NB["Managed NAT-B\nZone B egress"]
    Net["Internet"]
    A --> NA --> Net
    B --> NB --> Net
```

In AWS, **per-Availability-Zone NAT gateways** are commonly used to avoid unnecessary cross-AZ dependencies on a NAT gateway in another zone. This is an availability/cost design trade-off, not a rule assuming every provider has identical zonal resources.

### 17.2. One NAT shared across multiple zones

Sharing one NAT concentrates traffic and reduces NAT resource count in certain designs, yet you must evaluate:

- If the NAT zone fails, do workloads in other zones lose outbound connectivity?
- Does cross-zone traffic incur added fees or latency?
- Do route tables have **automated, controlled, and tested failover**?
- Does the egress IP change upon switching NAT?
- Do existing flow mappings/sessions recover automatically?
- Do proxies, firewalls, DNS, and external allowlists depend on the same path?

**Do not assume managed NAT automatically fails over cross-zone or cross-region the way your application expects.** Managed service availability and actual route topology are separate concerns.

### 17.3. Region-level disaster recovery

If an entire region becomes unavailable, egress may shift to a standby region with **different public IPs**, VPC/VNet routes, DNS, and credentials. Synchronize allowlist inventories, application dependencies, and secrets under the DR plan, while accepting that active connections will drop during rerouting.

## 18. SNAT port exhaustion and scalability

A NAT gateway has a **finite number of ports and state mappings**. If high concurrency originates from private hosts toward the same destination IP:port or a narrow set of targets/ports, **SNAT port exhaustion** or mapping allocation errors can occur depending on provider algorithms and quotas.

### 18.1. Understanding by example

Multiple workers call:

```text
Destination: 203.0.113.10:443

Workers:
  worker-001 -> thousands of short TCP connections
  worker-002 -> thousands of short TCP connections
  ...
  worker-500 -> thousands of short TCP connections

NAT:
  finite source-port mappings per public egress address / destination tuple
```

The real limit **is not simply a flat 65,535 connections for the entire gateway**. It depends on the provider, public IP count, protocol, destination tuple, port allocation, timeouts, scaling, and mapping algorithm.

### 18.2. Symptoms

- Some workloads time out under load spikes while others keep working.
- TCP connection attempts surge, yet the external API sees few requests.
- NAT telemetry reports **port allocation errors/drops** where the provider exposes such metrics.
- Heavy short-lived connection churn instead of keep-alive/HTTP/2 reuse.
- One specific SaaS destination fails while others work normally.
- Concurrency spikes after a deployment, queue retry storm, or service error.

### 18.3. Mitigation strategies

1. Use **HTTP connection pooling/keep-alive** suited to the application and proxies.
2. Curb **unbounded retries**; apply exponential backoff/jitter and retry budgets.
3. Expand **egress public IP capacity** or split NAT paths per provider capabilities.
4. Distribute workloads/destinations across NAT resources when architecture allows.
5. Use **private endpoints** for supported cloud APIs to reduce NAT dependency.
6. Measure active connections, new connections/s, port allocation errors, and end-to-end latency.
7. Check **idle timeouts** and protocol behavior; avoid ultra-short timeouts that break legitimate connections.
8. Run **approved load tests** under bounded load without saturating shared production Internet egress.

### 18.4. Do not confuse with CPU or application timeouts

Not every connection reset or timeout is SNAT exhaustion. Correlate **NAT metrics + application retry/connection counts + packet drops + destination health + firewall logs** before concluding. HTTP 429 or 503 responses indicate rate limiting or backend overload, not automatically NAT port exhaustion.

## 19. Connection tracking, idle timeouts, and non-TCP protocols

NAT must distinguish flows. For TCP/UDP, state typically keys on the **5-tuple**:

```text
(src IP, src port, dst IP, dst port, transport protocol)
```

After translation, NAT uses the corresponding mapping and state to handle return packets. Mapping lifetimes differ by **protocol, connection state, and provider**.

### 19.1. TCP keep-alive and reuse

An app opening thousands of fresh TCP connections to the same API consumes more ports than one reusing connections properly. HTTP/2 can multiplex multiple requests over one connection, though server/client support and load balancing must be verified.

Do not set infinite keep-alive: idle connections still consume state resources and remain subject to NAT, firewall, proxy, and server timeouts.

### 19.2. UDP, QUIC, and timeouts

QUIC/HTTP/3 uses UDP. UDP NAT mappings can expire when idle, disrupting network migration or failing to preserve paths as clients expect. Testing must check **UDP/443, packet loss, NAT idle timeouts, path migration, and firewall policies**—never assume passing TCP HTTPS guarantees HTTP/3 works.

### 19.3. ICMP and path MTU

Certain ICMP/ICMPv6 messages are essential for diagnostics and **Path MTU Discovery**. Blocking all ICMP can trigger "small pings work yet large uploads fail" issues. How NAT handles ICMP and packet fragments varies by provider; rely on telemetry and actual service capabilities.

## 20. NAT gateways, private endpoints, and minimizing Internet egress

Not every destination outside a subnet requires the Internet. Many clouds offer **private endpoints/service endpoints/PrivateLink/VPC endpoints** or private access mechanisms to respective services.

For instance, a private workload might need to:

- Read object storage.
- Push logs/metrics to a cloud monitoring service.
- Pull container images.
- Access a secrets manager or key management.
- Call a managed database API.

Several services can traverse a **private endpoint** instead of the NAT–Internet path, depending on provider, region, and configuration.

### 20.1. Benefits

- Reduces dependency on NAT gateways/public Internet egress.
- Shrinks Internet exposure for a subset of services.
- Supports dedicated data paths and endpoint/resource-scoped policies.
- Reduces NAT connection volume/cost in certain scenarios.
- Improves flow classification and observability between workloads and cloud services.

### 20.2. Do not treat a private endpoint as authorization

Private endpoints still require **IAM/resource policies, proper DNS, firewalls/security groups, and data controls**. A private IP to object storage does not prove a service may read every bucket.

**Not every service offers a private endpoint**, and even the same service can differ by DNS, region, quota, and cost. When migrating from a public endpoint to a private endpoint, verify **private DNS, TLS hostnames, SDK behavior, and routing**.

## 21. DNS and Internet egress: packets do not route by domain name

An application typically connects to a **hostname**, yet route tables evaluate **destination IPs**. Name resolution may use cloud resolvers, DNS forwarders, private zones, or in-app DoH.

### 21.1. Typical flow

```mermaid
flowchart TD
    App["Application calls\napi.partner.example"]
    DNS["Resolver / private DNS\nA + AAAA lookup"]
    Policy["Egress policy\nDNS, firewall, proxy"]
    Route["Route table\nIPv4/IPv6"]
    NAT["NAT if IPv4 path\nneeds source translation"]
    Dest["Partner API"]
    App --> DNS --> Policy --> Route --> NAT --> Dest
```

This diagram is simplified; in practice, DNS checks and network policies may reside in multiple locations, and IPv6 paths may **bypass NAT44**.

### 21.2. Common issues

- DNS returns **AAAA** and the client picks an off-policy IPv6 path.
- DNS records change IPs via CDN/geo-DNS while a firewall allowlist holds a stale IP.
- A private DNS zone resolves a hostname to a private endpoint different from the expected path.
- The resolver resolves the name, yet NAT routes/ACLs block TCP to the destination.
- A proxy performs DNS resolution rather than the application host.
- DNS queries traverse a permitted path while actual requests take a different route.
- Cloud-specific metadata hostnames/IPs require special controls against SSRF.

**DNS filtering does not replace egress filtering**, and a fixed egress IP does not prove requests reached the right hostname; TLS hostname validation and application-level authorization remain mandatory.

## 22. SSRF, cloud metadata, and sensitive destinations

**Server-Side Request Forgery (SSRF)** can trick a backend into sending requests to attacker-controlled targets or unauthorized internal destinations.

If an application has broad Internet egress, it may be abused to send requests to:

- **Cloud instance metadata endpoints** or credential-issuing services if protections are weak.
- Loopback or local services.
- Private IP management APIs.
- Internal control-plane endpoints.
- Internet targets for exfiltration or callbacks.

### 22.1. Why NAT does not solve SSRF

A NAT gateway mainly translates addresses for outbound traffic; it does not check whether the application **should call that URL** or whether the request stemmed from unsafe user input.

Several metadata endpoints use specialized **link-local/local** paths and never traverse normal Internet NAT. Hence a policy "all Internet egress goes through NAT" **does not guarantee** requests to metadata are blocked.

### 22.2. Multi-layer defense

- Applications enforce **URL/destination allowlists**, redirect guards, and context-aware input validation.
- Runtime/host firewalls and cloud network policies restrict loopback/link-local/metadata access where supported.
- Enable provider metadata hardening mechanisms and **workload least-privilege IAM**.
- Use egress proxies/NGFWs with specific destination policies where suitable.
- Never forward **Authorization headers/tokens** to unauthorized hostnames.
- Test **IPv4, IPv6, DNS rebinding, and redirects** at trusted application boundaries.
- Monitor metadata access and anomalous credential usage.

## 23. Centralized egress, firewalls, and hub-and-spoke

A large organization may avoid letting every VPC/VNet open its own Internet egress. Instead, it builds a **hub-and-spoke** with centralized egress firewalls/proxies/NAT.

```mermaid
flowchart LR
    A["Spoke A\nApp workloads"]
    B["Spoke B\nBatch workloads"]
    Hub["Transit Hub / Routing Fabric"]
    FW["Central Egress Firewall\nApp/DNS/IP policies"]
    NAT["NAT / Public egress IPs"]
    Net["Internet"]
    A --> Hub
    B --> Hub
    Hub --> FW --> NAT --> Net
```

### 23.1. Advantages

- Centralized egress policy by zone/workload.
- Consolidated outbound IP set/telemetry for managing partner connections.
- Easier enforcement of DNS/SWG/NGFW/DLP when required by architecture.
- Standardized logs, policy-as-code, and route validation.

### 23.2. Risks

- Creates a **single point of failure** if hub/firewalls/NAT lack proper HA.
- Cross-zone/region data transfer costs and latency.
- Harder handling of **asymmetric routing** with stateful firewalls.
- Route leaks between spokes and tenants, or traffic bypassing inspection.
- When policies are overly broad, a compromised spoke can reach other zones.
- Hard to attribute source workloads after multi-layer NAT if flow correlation is missing.

### 23.3. Do not force every flow to hairpin through the hub by default

Some workloads need local private endpoints or direct regional service connectivity to reduce latency/cost. What matters is **explicit policy per destination**, not assuming centralized always beats distributed.

## 24. Access control: IAM, route changes, and gateway configuration

A system can have tight SG/NACL rules yet still be altered if someone with cloud IAM permissions inadvertently:

- Creates a public IP and attaches it to a sensitive VM.
- Adds a **0.0.0.0/0 → IGW** route to an unapproved subnet.
- Switches a private route to an unintended NAT or firewall.
- Deletes critical security group rules.
- Enables auto-assign public addressing for workloads.
- Creates a bypass via a new Internet-facing load balancer.
- Alters NAT public IP or network attachment settings, breaking partner requests.

### 24.1. Least privilege for the control plane

- Separate **network architect, operator, security reviewer, and workload deployer** roles.
- Restrict permissions to edit **route tables, gateways, public IPs, subnets, and firewall policies**.
- Require approvals, pull requests, infrastructure-as-code (IaC), and audit logs.
- Enforce policy guardrails blocking public IP assignment on unauthorized resources.
- Detect drift from baseline routes/security groups.
- Monitor public endpoint exposure and changes to egress IP inventories.
- Test rollbacks before applying broad rules.

**Cloud control-plane security and data-plane security are two distinct boundaries.** Traffic protection will not endure if any workload role can rewrite external routes/firewalls.

## 25. Network observability: which tables and logs to inspect?

When investigating a private VM lacking Internet access, do not look only at NAT gateway status. Gather multi-layer evidence:

| Source | What to check | Question answered |
|---|---|---|
| **Cloud route tables/effective routes** | Prefix, next hop, subnet association, priority | Where is traffic intended to go? |
| **Instance NIC/IP inventory** | Private/public IPv4, IPv6, subnet, zone | Which addresses does the VM have? |
| **NAT gateway metrics** | Active/new connections, data processed, port errors, drops | Is NAT processing traffic with sufficient capacity? |
| **NAT mappings/flow logs if available** | Source private IP:port ↔ translated IP:port, destination | Who actually initiated the connection? |
| **VPC/VNet flow logs** | Source/destination, ports, protocol, allow/deny, bytes | Did network policy block it? |
| **Firewall/NGFW/SWG** | Rule ID, action, DNS/domain policy, TLS metadata | Why was traffic denied? |
| **DNS queries/answers** | Resolver, A/AAAA, private/public zones | Which destination did the app pick? |
| **VM/OS network state** | Interfaces, routes, DNS, connection states | Is the fault on the host or cloud fabric? |
| **TLS/application logs** | Certificates, HTTP status, AuthN/AuthZ, retries | Did connection succeed while app failed? |
| **Provider audit/IaC history** | Who modified route/NAT/SG, timestamp, policy version | Is the incident tied to a change? |
| **External partner logs** | Egress IP, HTTP status/rate limits, TLS | Which address/credential did the receiver see? |

### 25.1. NAT logs do not always expose every mapping

Some managed NAT products offer **flow logs/metrics at varying levels**, yet not every service exports a **per-flow translation table** in the same format or retains it long-term. Investigations may require combining **VPC flow logs, host connection telemetry, proxy logs, and application trace IDs**.

When multiple private workloads share a public IP, an external log showing only the source public IP is **insufficient** to identify which workload sent the request.

## 26. Sample event and traffic observation

Example of a flow analysis record assembled by an operations team from authorized sources (not a default output of any single provider):

```json
{
  "event_time": "2026-11-28T02:30:00Z",
  "event_id": "egress-demo-001",
  "environment": "production",
  "workload_id": "orders-worker-a",
  "zone": "zone-a",
  "source_private_ip": "10.20.10.15",
  "source_private_port": 51000,
  "egress_public_ip": "198.51.100.20",
  "egress_public_port": 40001,
  "destination_ip": "203.0.113.10",
  "destination_port": 443,
  "protocol": "tcp",
  "egress_path": "nat-a",
  "network_policy": "allow-approved-partner-api",
  "application_result": "tls-and-api-success",
  "trace_id": "trace-demo-001",
  "raw_credentials_logged": false
}
```

**Illustrative data:** public IPs belong to documentation ranges. In real systems, populate translated ports only from **reliable telemetry evidence** in NAT logs/correlation, never by guessing. Never log access tokens, secrets, or sensitive payloads in network events.

### 26.1. Alerts to maintain

- NAT state unavailable or route path turns anomalous.
- **Port allocation failures**, drops, or unexpected spikes in connection attempts.
- Egress public IP changes outside a change window.
- Public IP assigned to a private workload outside policy.
- IPv6 default route appears in a zone not intended for Internet access.
- Traffic surges to unfamiliar destinations/metadata services.
- Cloud audit logs record route/IGW/NAT/security group edits without a ticket.
- External partners start returning **403/429** by source IP.
- Data transfer/NAT cost spike paired with retry storms or rising connection counts.

**Alerts need enough context to distinguish misconfigurations from compromises**, rather than assuming every traffic surge is malicious.

## 27. Diagnostic workflow: private workload cannot reach the Internet

```mermaid
flowchart TD
    A["Private VM reports external API call failure"]
    B{"Does DNS return right\nA/AAAA target?"}
    C["Check resolver/private zones\nDNS failures"]
    D{"Valid route for\nIPv4/IPv6 destination?"}
    E["Check effective route,\nsubnet association, next hop"]
    F{"Does security policy\nallow the flow?"}
    G["Check SG/NACL/host firewall\nnetwork firewall rules"]
    H{"Is NAT/egress path\nhealthy with enough ports?"}
    I["Check NAT metrics,\nport allocation, egress IP"]
    J{"Do TLS and app\nauth succeed?"}
    K["Check certs, HTTP status,\nAPI auth, rate limits"]
    L["Verify right path\nand negative tests"]
    A --> B
    B -- No --> C --> L
    B -- Yes --> D
    D -- No --> E --> L
    D -- Yes --> F
    F -- No --> G --> L
    F -- Yes --> H
    H -- No --> I --> L
    H -- Yes --> J
    J -- No --> K --> L
    J -- Yes --> L
```

### 27.1. Standard verification steps

1. Identify source **VM/pod, private IP, subnet, route table, zone, destination IP:port**.
2. Verify **DNS A/AAAA**, timestamp, and resolver.
3. Read the **effective route** for the destination; do not inspect an arbitrary route table.
4. Check source interface security group, network ACL, host firewall, and network firewall.
5. Verify the **NAT/egress resource** is healthy under the provider's route model.
6. Check SNAT allocation errors, connection limits, and NAT idle timeouts.
7. Cross-check the egress public IP against the partner's allowlist.
8. Inspect TLS/application status to avoid editing network settings for an HTTP 401/403.
9. Check return path/stateful firewalls and connection drops.
10. Verify intended allow/deny behavior via **positive/negative tests**, then record change evidence.

### 27.2. Signals strong enough to differentiate causes

| Symptom | Possibilities to check | Premature conclusion to avoid |
|---|---|---|
| DNS NXDOMAIN | DNS zone/resolver/name | NAT gateway broken |
| TCP timeout | Route, NACL/SG, NAT, network firewall, destination | Definitely an application token error |
| TCP reset | Host/firewall/proxy/destination behavior | Definitely port exhaustion |
| TLS certificate error | CA trust, hostname, clock, proxy | Must open SG completely |
| HTTP 401 | API authentication credential | NAT failed to translate IP |
| HTTP 403 from partner | Source IP allowlist or authorization | Only one possible cause |
| HTTP 429 | Quota/rate limit at app/partner | NAT ran out of ports |
| NAT port allocation errors | Connection surge, pool/port capacity | App server logic bug |
| Only Zone B fails | NAT-B, route association, zone policy, allowlist | Total Internet outage |
| IPv4 fine, IPv6 fails | `::/0`, IPv6 SG, DNS AAAA, dual-stack | NAT44 handles IPv6 too |
| Ping works, HTTPS fails | TLS, L7 firewall, proxy, certificate, MTU | Network is completely healthy |
| Fails only after idle | NAT timeout, keepalive, TCP/UDP state, server idle | Certificate definitely expired |

## 28. Read-only inspection commands on a Linux workload

Execute only on **hosts and administrative accounts you are authorized to access**. The following commands do not modify routes/firewalls and generate negligible load when used properly.

```bash
# Current addresses and interfaces
ip -br addr
ip -4 route show
ip -6 route show
ip rule show

# Route decision for an illustrative destination
ip -4 route get 203.0.113.10

# Check endpoint DNS with available system tools
getent ahosts api.partner.example

# Observe TCP connections and socket states
ss -tn
```

**Important:** in managed clouds, the guest OS often sees only a **default route to the subnet's virtual router**, hiding whether the cloud route table target is an IGW or NAT. To determine the true NAT route, inspect **cloud control plane/effective routes** for the subnet/attachment.

### 28.1. Authorized HTTPS tests

```bash
# Test only approved endpoints; do not pass secrets
curl -I -v https://api.partner.example/

# If policy and tools require separating IPv4/IPv6
curl -4 -I -v https://api.partner.example/
curl -6 -I -v https://api.partner.example/
```

- **curl -I** issues an HTTP HEAD; an endpoint disallowing HEAD may return 405 even when TLS/networking succeed.
- **-4/-6** isolate address families, yet work only if DNS/routes/protocols genuinely support them.
- Never pass flags disabling TLS certificate verification to "prove" egress works safely.
- Never hit unapproved public IP-echo websites; to confirm source IP, use an **approved internal/partner diagnostic endpoint** paired with flow logs.

### 28.2. Do not edit routes to diagnose without evidence

Commands such as **ip route add/del, editing SGs, switching NAT routes, or changing public IPs** impact live services. During investigation, observe, form hypotheses, and then execute changes via **change review with rollback**.

## 29. Safe observation of the cloud control plane

On an AWS account with read-only permissions, helpful APIs include:

```bash
# Read-only AWS CLI examples; require valid account/region/permissions
aws ec2 describe-vpcs
aws ec2 describe-subnets
aws ec2 describe-route-tables
aws ec2 describe-internet-gateways
aws ec2 describe-nat-gateways
aws ec2 describe-network-interfaces
aws ec2 describe-security-groups
aws ec2 describe-network-acls
```

These commands illustrate **AWS**, not Azure/GCP syntax. Outputs can be huge; in production, **scope by approved region/account/VPC/subnet** IDs and avoid exposing sensitive inventory. Do not assume an account can read every region.

On **Azure**, inspect NAT Gateway associations, subnet effective routes/NSGs, and Azure Firewall if present. On **Google Cloud**, inspect Cloud NAT configuration/metrics, related Cloud Routers, subnet/source eligibility, and VPC routes/firewall rules. CLI syntax and capabilities vary by tool version; do not transfer AWS commands onto those platforms.

### 29.1. Do not infer security state from one screen

A NAT gateway showing "Available" may still:

- Not be referenced by the workload's route table/virtual network.
- Hold a public IP missing from the partner allowlist.
- Be saturated on connections/ports toward a destination.
- Have flows blocked by an SG/NACL/firewall before or after NAT.
- Have IPv6 egress taking an alternate route.
- Not be the resource serving the failing workload.

Verify along **source workload → effective route → egress target → flows/metrics → destination response**.

## 30. Operational scenarios

### 30.1. Case A — Public subnet has an IGW yet EC2 lacks Internet access

**Context:** an EC2 instance holding only a private IPv4 sits in a public subnet with `0.0.0.0/0` routed to an IGW. The operator expects it to pull package updates.

**Possible causes:** missing public IPv4 or an alternative egress mechanism, plus potential SG/NACL/DNS errors.

**Investigation:** inspect NIC public IPv4 association, subnet/route table, security policies, DNS, and destination addresses.

**Remediation:** if the workload should remain private, move it to a **private subnet + NAT/controlled egress** instead of assigning a public IP by default. If it is genuinely a public server, assign/govern public addressing per design while keeping inbound SGs minimal.

### 30.2. Case B — Private app reaches the Internet yet fails partner API

**Context:** APP-A and APP-B can reach general destinations, yet APP-B receives **403 from the partner API**.

**Possibilities:** APP-B in Zone B traverses NAT-B with a different public IP than NAT-A; the partner allowlisted only NAT-A. Or APP-B's token/scope is invalid.

**Investigation:** confirm which source public IP the partner saw and where the HTTP 403 originated; check NAT paths, route tables, and app credentials.

**Remediation:** register the complete **approved egress IP set** with the partner while keeping API AuthN/AuthZ intact, or fix the token if that is the cause. Never open all SGs/NACLs merely because of a 403.

### 30.3. Case C — Post-deploy surge of outbound HTTPS timeouts

**Context:** batch workers ramp up requests/second and continuously open new TCP connections to an external service.

**Hypothesis:** SNAT port allocation errors; alternatively destination rate limiting or firewall/CPU constraints.

**Investigation:** NAT metrics, active/new connection counts, application retry behavior, destination-specific failures, and transport timestamps.

**Remediation:** connection reuse, retry budgets, evaluating increased NAT/public IP capacity, and architectural egress splitting. Test under bounded load before production scaling.

### 30.4. Case D — IPv4 through NAT is controlled, yet IPv6 bypasses

**Context:** the company monitors IPv4 egress on NAT/NGFW, yet a dual-stack workload has `::/0` to another Internet path and connects off-policy over IPv6.

**Investigation:** IPv6 assignments, `::/0` effective routes, IPv6 SGs/NACLs, DNS AAAA, app protocol choice, and path metrics.

**Remediation:** enforce equivalent IPv6 policies or isolate IPv6 paths as required, rather than only adding NAT44 rules. Verify prohibited destinations are blocked on both IPv4 and IPv6.

### 30.5. Case E — Zone A NAT gateway fails; Zone B is healthy yet app loses outbound

**Context:** the application spans multiple zones, yet both APP-A and APP-B use NAT-A.

**Cause:** cross-zone route dependency; NAT-A or Zone A network path failure impacts multiple workloads.

**Remediation:** based on risk/cost, deploy per-zone egress or monitored failover automation, verifying egress IPs and firewall/partner allowlists for backup paths. Document provider support and conditions.

### 30.6. Case F — Private database can exfiltrate data directly outbound

**Context:** the data subnet is labeled "isolated," yet its route table contains a default path to NAT and an overly broad SG/egress policy.

**Risk:** a compromised workload or process can exfiltrate data despite the DB lacking a public IPv4.

**Investigation:** effective routes, egress SGs/firewalls, DNS, VPC flow logs, host processes, and data access logs.

**Remediation:** remove the Internet route if unneeded, provide only private endpoints/approved update services, enforce IAM/DB AuthZ, and monitor. **A subnet named "isolated" does not replace configuration evidence.**

## 31. Threat modeling: what can be abused?

| Asset/boundary | Threat | Risk mitigation |
|---|---|---|
| **Public route/IGW** | Private workload gets public address/becomes exposed | Guardrails, route/public IP inventory, least-privilege IAM |
| **Public-facing LB** | API hit by DDoS, scanning, or WAF bypass | WAF, DDoS controls, TLS/PKI, app AuthZ |
| **NAT egress** | Malware reaches Internet outbound | Firewall/NGFW, DNS policy, workload protection |
| **Shared egress IP** | Poor attribution, overly broad partner allowlists | Logs, workload identity, per-zone/IP segmentation |
| **SNAT ports** | Resource exhaustion or retry storms | Capacity, connection reuse, alerts, rate limits |
| **Route tables** | Direct path bypasses firewall or NAT | IaC guardrails, route drift detection, negative tests |
| **IPv6** | `::/0` bypasses IPv4 egress controls | IPv6 route/security parity, telemetry |
| **Cloud metadata** | SSRF steals temporary credentials | Metadata hardening, least-privilege IAM, egress controls |
| **Cloud IAM** | Unauthorized changes to NAT, routes, SGs, public IPs | RBAC/IAM, MFA, audit, approvals |
| **Single-zone NAT** | Single-zone failure breaks multiple workloads | Multi-zone design, failover tests |
| **Private endpoint** | Endpoint becomes off-policy data access path | IAM, resource policies, private DNS, network controls |
| **Network logging** | Unable to identify which workload initiated connection | NAT/flow/host/app correlation |
| **TLS/CA trust** | Outbound connects to spoofed server via DNS/route error | Certificate/hostname validation, identity-aware APIs |

### 31.1. Three layers that must be controlled independently

- **Control plane:** who may modify gateways, routes, SGs, public IPs, and private endpoints.
- **Data plane:** where traffic travels, which NAT/firewall it traverses, and whether unauthorized flows are blocked.
- **Application/identity:** which workload originates traffic, and whether TLS/credentials match the peer and permissions.

Defending only one layer leaves blind spots. For instance, an egress SG allowing TCP/443 to all IPs lets the app run, yet **neither validates trusted domains/hostnames nor prevents API key abuse**.

## 32. Incident response runbook: anomalous egress or lost connectivity

### Step 1 — Establish context

Record **account/subscription/project, region/zone, VPC/VNet, subnet, workload, private IP, destination, timestamp, and recent changes**. Classify:

- **Availability:** valid traffic cannot get through?
- **Security:** off-policy traffic is getting out?
- **Identity/partner:** new egress IP, mTLS/token rejected?
- **Capacity/cost:** NAT port exhaustion, bytes/requests, or billing spike?

### Step 2 — Preserve evidence

Collect under access control:

- Effective routes, gateway/NAT state, public IP allocations.
- SG/NACL/firewall rules and cloud audit events.
- NAT metrics, VPC flow logs, host connection logs.
- DNS query answers, IPv4/IPv6 paths.
- HTTPS/TLS/application outcomes and external partner feedback.
- Policy/IaC versions before and after changes.

Never copy secrets, tokens, or private keys into tickets or logs; enforce data retention limits on network telemetry per security requirements.

### Step 3 — Isolate the exact failure point

- **Route drift:** restore the right route selectively without broad VPC edits.
- **Firewall/NACL reject:** verify rules and return paths; open only required flows.
- **NAT exhaustion:** curb retry storms; tune pooling/capacity safely.
- **Egress IP changed:** reconcile registered IP set and HA strategy.
- **IPv6 bypass:** apply corresponding IPv6 controls.
- **Suspected SSRF/exfiltration:** isolate workload, restrict egress, preserve evidence, and engage incident response.
- **Partner API 401/403:** check AuthN/AuthZ and allowlists rather than assuming NAT broke.

### Step 4 — Verify recovery and safety

1. Authorized workloads call permitted APIs with valid TLS/credentials.
2. Forbidden workloads **cannot** reach sensitive targets over either IPv4 or IPv6.
3. No bypass route emerged via public IPs or alternate subnet paths.
4. NAT mapping/connection metrics and application success rates stabilize.
5. Partners observe **public egress IPs belonging to the approved list**.
6. Public ingress opens no unintended endpoints.
7. Runbooks, IaC, and alerts are updated post-incident.

## 33. Internet gateway / NAT gateway test matrix

| ID | Test condition in authorized lab/scope | Expected result |
|---|---|---|
| **T01** | Public VM has valid Internet IP + IGW route + allow rules | Legitimate outbound connections succeed |
| **T02** | Public subnet has IGW route yet VM has only private IPv4 | Do not assume direct IPv4 Internet works |
| **T03** | Private VM has default route to valid public NAT gateway | Outbound HTTPS is source-translated and succeeds |
| **T04** | Internet host attempts direct inbound to private VM behind outbound NAT | No automatic inbound listener/mapping |
| **T05** | Private VM lacks default route and private endpoint | No Internet egress outside policy |
| **T06** | Security group egress denies destination/port | Flow blocked even though NAT is available |
| **T07** | Stateless NACL blocks ephemeral return port in lab | Return flow fails with evidence |
| **T08** | Isolated DB subnet has no Internet route | Cannot reach external APIs absent approved exception |
| **T09** | APP → DB in same VPC via local route | Does not hairpin through NAT; DB AuthZ still applies |
| **T10** | Zone A uses NAT-A, Zone B uses NAT-B | Both egress IPs and routes confirmed |
| **T11** | Partner allowlist contains only NAT-A | Zone B rejected as policy predicts |
| **T12** | Partner allowlist includes IPs from both zones | Connections succeed across both approved paths |
| **T13** | Controlled connection concurrency ramp in lab | Port allocation/capacity and matching alerts observed |
| **T14** | Client maintains connection reuse/keep-alive | Port churn drops as expected for workload |
| **T15** | NAT zone/path failure in approved DR test | Failover/route recovery meets SLO |
| **T16** | Dual-stack IPv6 has `::/0` | Uses only approved egress path/policy |
| **T17** | IPv4 blocked by policy, app tries IPv6 | No off-design bypass |
| **T18** | IPv6-only workload needs IPv4 target where NAT64 supported | NAT64/DNS64 works within intended scope |
| **T19** | Cloud service has private endpoint | Traffic traverses private path while IAM still enforces |
| **T20** | VM calls cloud metadata without permission per lab policy | Restricted by metadata/IAM/runtime controls |
| **T21** | Workload receives SSRF payload with sensitive URL in lab | App/network egress policy denies |
| **T22** | Unapproved route table edit simulated in test | Drift/alert/guardrail detects |
| **T23** | Planned NAT public IP change | Inventory/partner allowlist/monitoring updated |
| **T24** | API returns HTTP 401/403 despite working NAT | Do not blame NAT; distinguish AuthN/AuthZ |
| **T25** | Legitimate DNS A/AAAA change | Route/firewall/proxy policies handle properly |
| **T26** | API handles large payloads/UDP traffic | MTU/idle timeouts/protocol policies cause no unexpected failures |
| **T27** | Generate simulated traffic from two workloads sharing NAT | Correctly attribute each workload via flow/host/app evidence |
| **T28** | Roll back approved route/SG/NAT change | Valid traffic recovers and negative tests remain passing |
| **T29** | Public LB → private backend | Only LB/trusted ingress reaches backend |
| **T30** | Public IP unexpectedly appears in private subnet in lab | Security guardrail/alert triggers per policy |
| **T31** | Centralized firewall/NAT hub with two spokes | Segmentation prevents unauthorized transit |
| **T32** | Egress switched to DR region in test | IPs/routes/IAM/DNS verified in standby region |

Negative tests must execute solely against **authorized resources, addresses, accounts, and links**; avoid scanning or overloading providers/partners. Route/NAT tests in production require maintenance approval and explicit rollback.

## 34. Common mistakes

| Misconception | Why it is wrong | Proper practice |
|---|---|---|
| "Having an IGW means every VM in the VPC reaches the Internet" | Routes, addresses, and firewalls differ | Inspect each subnet/VM/effective route |
| "Public subnet means VMs automatically get public IPv4" | Routing and public address assignment are separate | Inventory NICs, EIPs/public IPs, and policies |
| "Private subnet means zero Internet access" | NAT or IPv6 can provide outbound paths | Check both IPv4 and IPv6 routes |
| "NAT gateway is a firewall" | NAT translates addresses; it does not enforce app/destination auth | Combine SG/NACL/NGFW/DNS/identity |
| "No public IP means API cannot be attacked" | LBs, peering, VPNs, endpoints still offer entry paths | Threat model all ingress paths |
| "NAT gateway publishes an HTTPS server" | Managed outbound NAT does not replace an ingress LB | Public LB/WAF/API gateway |
| "NAT provides encryption" | Changing addresses does not protect data | Use TLS/mTLS/VPN as appropriate |
| "VM showing `0.0.0.0/0` in guest OS means it goes via NAT" | Guest default route may just point to the virtual router | Inspect cloud effective routes |
| "SG and NACL are identical" | Stateful and stateless semantics can differ | Understand each layer separately |
| "One NAT gateway is automatically cross-region HA" | Failure domains/routes vary by provider | Design and test DR and multi-zone |
| "One public egress IP identifies a single service" | Multiple workloads share IPs | Workload identity + NAT/flow correlation |
| "Partner allowlisting one IP covers all AZs" | Each zone/region may have different egress IPs | Inventory all egress paths |
| "65,535 is a simple universal limit for every NAT" | Port allocation depends on provider and destination tuple | Measure actual quotas/metrics |
| "Every timeout is SNAT exhaustion" | DNS, SGs, TLS, APIs, and load also cause timeouts | Investigate layer by layer |
| "Having a private endpoint removes the need for IAM" | Endpoints provide network paths, not data permissions | Resource IAM/AuthZ/endpoint policies |
| "Blocking IPv4 blocks the Internet" | IPv6 `::/0` can form another path | Dual-stack security parity |
| "Metadata must go through Internet NAT" | Metadata typically uses local/link-local paths | Metadata hardening + IAM + SSRF defenses |
| "Cloud NAT on all providers configures routes like AWS" | Product models differ substantially | Rely on provider routes/effective configs |
| "NAT logs always capture every flow mapping" | Telemetry/granularity differ | Correlate NAT metrics, VPC flows, app/host logs |
| "Seeing NAT Available means the app is healthy" | TLS, AuthZ, or partner allowlists can fail | Test applications end-to-end |

## 35. Safe deployment checklist

- [ ] Maintain diagrams of VPCs/VNets, subnets, CIDRs, regions/zones, IPv4/IPv6, and owners.
- [ ] Properly classify public ingress, private app, isolated data, and egress services.
- [ ] Subnets carry only **necessary routes**, without arbitrary `0.0.0.0/0` and `::/0`.
- [ ] Public addresses are granted only to resources with genuine need, under inventory/audit.
- [ ] Public LBs/WAFs/API gateways serve inbound requirements rather than outbound NAT.
- [ ] Private workloads lacking public IPv4 have controlled egress paths if business logic requires.
- [ ] Internet gateway/NAT routes are verified **against the exact provider model**.
- [ ] Do not blindly reuse an AWS route table template to configure NAT in Azure/GCP.
- [ ] APP → DB or private service paths are not forced out to NAT against architecture.
- [ ] Firewall/SG/NACL/host rules are scoped by source, destination, port, and state.
- [ ] Stateful/stateless SG/NACL behavior is tested with return traffic and ephemeral ports.
- [ ] NAT is never treated as a substitute for NGFW, DNS security, or application AuthZ.
- [ ] Egress policies target specific hostnames/IPs/services where needed.
- [ ] No direct egress bypass exists via alternate routes, public IPs, IPv6, or proxies.
- [ ] Dual-stack/IPv6 `::/0`, IPv6 SGs, and DNS AAAA have equivalent policies.
- [ ] Egress-only IPv6 gateways or NAT64/DNS64 are used only when properly designed and tested.
- [ ] Partner source-IP allowlists cover **all real egress IPs**, including failover/DR.
- [ ] External APIs still authenticate via TLS/mTLS/OAuth rather than source IP alone.
- [ ] NAT port/connection capacity, SNAT allocation failures, and throughput are monitored.
- [ ] Apps use connection pooling/retry budgets to avoid connection storms.
- [ ] Multi-zone/region NAT and shared failure domains undergo risk/cost evaluation.
- [ ] Route failover, egress IPs, and return paths are tested with recovery plans.
- [ ] Cloud private endpoints are preferred for eligible services based on security and cost needs.
- [ ] Private endpoints still enforce proper IAM, DNS, firewalls, and resource policies.
- [ ] Workloads enforce SSRF defenses, metadata access controls, and least-privilege IAM.
- [ ] Cloud network control-plane IAM restricts edits to gateways/routes/public IPs/firewalls.
- [ ] IaC reviews, drift detection, and cloud audits capture out-of-process changes.
- [ ] Monitor NAT metrics, VPC/VNet flow logs, DNS, firewalls, hosts, and applications.
- [ ] NAT translation/public IP mappings correlate to workload/trace IDs as needed.
- [ ] Never store raw credentials/tokens/sensitive payloads in flow/event logs.
- [ ] Positive and negative tests pass across IPv4/IPv6, routes, firewalls, DNS, TLS/AuthZ.
- [ ] At least one NAT/zone/partner allowlist failure scenario has been tested with rollback.
- [ ] Runbooks exist for lost outbound, SNAT exhaustion, egress IP drift, IPv6 bypass, and SSRF.
- [ ] Cost telemetry covers NAT processing, public IPs, data transfer, logging, and cross-zone paths.
- [ ] Exceptions carry owners, expiry, approvals, and revocation evidence.
- [ ] All tests run strictly against authorized assets/partners.

## 36. Summary

**Internet gateways** and **NAT gateways** both relate to cloud network connectivity, yet serve distinct functions. An **Internet gateway** provides an Internet connectivity path per provider model, working alongside addressing, routes, and firewalls. A **NAT gateway** primarily handles **source translation and connection state for outbound flows**, allowing many private IPv4 workloads to share one or more public egress addresses without assigning separate public IPv4s to every host.

Secure operations do not stop at adding a **0.0.0.0/0** route. You must understand **subnet associations, public/private addressing, stateful/stateless controls, source translation, ephemeral ports, IPv6 routes, DNS, partner allowlists, multi-zone availability, and actual AWS/Azure/GCP behavior**. Crucially, **NAT is not a firewall, does not authenticate services, and does not prevent data leaks if egress/application policies are overly broad**.

Within **SECURITY_NETWORK_SECURITY**, Internet/NAT gateways must be engineered alongside **network segmentation, SG/NACL/NGFW, TLS/PKI, DNS security, VPNs, IAM, Zero Trust, private endpoints, IDS/IPS/NDR, and multi-layer monitoring**. Success means **the right workloads have the exact outbound paths needed; unauthorized inbound never appears; operations endure failures/failovers; and every flow, change, and allow/deny decision is backed by verifiable evidence**.
