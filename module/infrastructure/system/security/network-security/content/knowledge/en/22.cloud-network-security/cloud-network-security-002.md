# Public and Private Subnets: Designing Secure Cloud Network Partitioning

## 1. Why must public and private subnets be distinguished?

In cloud infrastructure, a **subnet** is a range of IP addresses allocated to resources within a virtual network such as a **VPC (Virtual Private Cloud)** or **VNet (Virtual Network)**. How subnets are laid out affects **packet paths, Internet reachability, ability to receive external connections, asset segmentation, and security enforcement points**.

Two common terms are:

- **Public subnet:** a subnet designed so that certain resources can have a direct connectivity path with the Internet via an appropriate gateway/route and publicly routable addresses, depending on platform mechanics.
- **Private subnet:** a subnet without a **direct inbound Internet path** in its intended architecture. Resources inside may reach outbound destinations via **NAT, proxies, firewalls, or intermediate gateways**, or have no Internet access at all.

This is an **architectural classification**, not an automatic security badge. Specifically, **AWS, Azure, and Google Cloud have different routing, public addressing, and network control models**. You cannot apply a single rule of thumb such as "if the subnet name contains `private`, it is secure" or "having a default route means every VM is Internet-accessible."

For example, a web load balancer may reside in a public tier to accept HTTPS, while API services and databases reside in subnets permitting only internal traffic. Yet the system still requires **firewalls/security groups, identity, TLS, DNS security, network telemetry, IAM, and egress controls**. A private subnet connected too broadly via VPN or peering can still be accessed from unwanted networks.

### Learning objectives

After completing this lesson, learners can:

1. Distinguish **CIDRs, subnets, route tables, Internet gateways, NAT gateways, public IPs, private IPs**, and security policies.
2. Explain why **a public subnet does not equal a public workload**, and **a private subnet does not equal absolute isolation**.
3. Read **effective routes and source/destination controls** to determine inbound/outbound paths for IPv4 and IPv6.
4. Design **public, private-with-egress, and isolated/data subnets** for multi-tier architectures.
5. Accurately differentiate the AWS VPC, Azure VNet, and Google Cloud VPC models.
6. Assess risks involving NAT, Internet egress, peering, transit/hybrid VPNs, private endpoints, DNS, and multi-Availability Zone failover.
7. Execute **read-only inspection steps** and build an allow/deny test matrix after deployment.

In the **SECURITY_NETWORK_SECURITY** module, public/private subnets form the foundation for combining **network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, routing security, DNS protection, and cloud security posture** into a verifiable architecture.

> **Practice scope:** examples use RFC 1918 addresses and documentation IP ranges. Commands and configurations are illustrative and do not require live deployment or scanning the Internet. Perform connectivity tests only in authorized labs or environments; changes to routes/ACLs/cloud gateways must follow change control with rollback and cost assessment.

## 2. Core concepts: a subnet does not stand alone

| Component | Function | Security question |
|---|---|---|
| **VPC / VNet** | Logical virtual network domain in the cloud | Which resources and connections share scope? |
| **CIDR** | Network IP address range, e.g., `10.40.0.0/16` | Does it duplicate or overlap other networks? |
| **Subnet** | A sub-range of addresses, e.g., `10.40.10.0/24` | Which tier and region/zone does the workload belong to? |
| **Route table / effective routes** | Selects next hop/target based on route and policy | Where do packets to the Internet or sensitive zones travel? |
| **Internet gateway / Internet next hop** | Cloud mechanism providing an Internet path when conditions are met | Are routes, public addresses, and supporting conditions present? |
| **NAT gateway / outbound proxy** | Enables internal workloads to initiate outbound connections via address translation/forwarding | Are egress destinations restricted and audited? |
| **Public IP / external IP** | Address routable from public networks per platform capability | Is it attached to a resource/listener? |
| **Private/internal IP** | Address not directly public on the Internet | Can it be reached over VPN/peering/transit? |
| **Security group / NSG / firewall** | Enforces allow/deny by state, direction, and rules | Who can connect, over which protocol/port? |
| **Network ACL / policy** | Controls at the subnet or infrastructure layer depending on cloud | Are return-direction rules and priorities correct? |
| **DNS and private endpoint** | Resolves and connects to services over a private path when configured properly | Which IP does DNS return, and does the route bypass firewalls? |

### 2.1. A subnet is an address boundary, not a firewall

Subnets `10.40.20.0/24` and `10.40.30.0/24` differ in addressing. However, if routes and network rules permit `10.40.20.10` to open TCP to `10.40.30.10`, "separating subnets" **does not block traffic on its own**.

Protecting the DATA tier requires **explicitly permitted flows** and enforcement at security groups, firewalls, NACLs/NSGs, workload firewalls, or appropriate microsegmentation, while also checking the **return path** and IPv6 if used.

### 2.2. A private IP does not mean "safe"

Private IPv4 blocks under RFC 1918 are:

- `10.0.0.0/8`
- `172.16.0.0/12`
- `192.168.0.0/16`

These IPs are not routed directly on the public Internet, yet can traverse **site-to-site VPNs, Direct Connect/ExpressRoute/Interconnect, peering, transit hubs, SD-WAN, or configured proxies**. Resources with private IPs still have an attack surface from connected networks.

**For IPv6**, RFC 1918 does not apply as a rule: a subnet containing global IPv6 addresses can have a route to the Internet without IPv4-style NAT. **Inbound reachability** must be evaluated via routes, gateways, firewalls, and active listeners—not merely subnet names.

## 3. Three models to distinguish: public, private with egress, isolated

| Architecture type | Direct Internet inbound | Outbound Internet | Example workloads |
|---|---|---|---|
| **Public subnet** | *Possible* for resources with public/external addresses, matching routes, and firewalls | Possible | Internet-facing load balancers, bastions when truly needed, public reverse proxies |
| **Private subnet with egress** | No direct inbound Internet by design | Possible via NAT/proxy/firewall or dedicated connectivity | Applications, job runners, worker nodes |
| **Isolated subnet** | No | No direct Internet route or NAT egress by design | Databases, key management dependencies, sensitive backends |

**Important:** "isolated" here means **no Internet path within the design scope**; it does not necessarily mean disconnected from every subnet, service endpoint, or internal system. An isolated database still needs to accept connections from approved APIs to serve business logic.

### 3.1. Typical diagram

~~~mermaid
flowchart TD
    U["Internet users"] --> EDGE["CDN/WAF or public HTTPS LB"]
    subgraph VPC["Application VPC/VNet — CIDR 10.40.0.0/16"]
        subgraph PUBLIC["PUBLIC — 10.40.10.0/24"]
            LB["Public load balancer / ingress"]
            NAT["NAT gateway or egress appliance"]
        end
        subgraph APP["PRIVATE APP — 10.40.20.0/24"]
            API["API / application"]
        end
        subgraph DATA["ISOLATED DATA — 10.40.30.0/24"]
            DB["Database"]
        end
        SG["Security controls / route policies"]
    end
    EDGE --> LB
    LB --> API
    API --> DB
    API -. "Controlled egress" .-> NAT
    NAT --> NET["Internet / external APIs"]
    SG -. "Inter-tier allow/deny" .-> API
    SG -. "DATA allow/deny" .-> DB
~~~

This diagram is a **conceptual architecture**, not a route map directly applicable to every cloud. In AWS, a typical public NAT gateway sits in a public subnet and uses an Internet gateway; in Azure/GCP, logical placement and route/NAT mechanisms are managed differently. Always interpret on the target platform.

### 3.2. Why place databases in private or isolated subnets?

- **Shrink the Internet-facing surface:** avoid assigning public IPs/listeners to databases when unneeded.
- **Restrict callers:** only approved app subnets/service identities can connect on the exact port.
- **Limit impact if a web instance is compromised:** authentication, database roles, and segmentation remain necessary.
- **Separate egress:** DATA has no reason to arbitrarily contact arbitrary Internet services.
- **Improve auditability:** cross-tier routes and connections stand out clearly in flow logs.

Do not open `0.0.0.0/0` or `::/0` on a database firewall just because the DB resides in a private subnet. For network security, **permitted sources must be based on security groups/service identities or specific CIDRs** with test evidence.

## 4. Public subnet does not mean "everything is exposed to the Internet"

For an IPv4 workload to receive a **new** connection from the Internet, conditions such as the following normally must all hold:

1. A **public/external address** and appropriate mapping/forwarding mechanism exist.
2. An **inbound network path and return path** exist, including relevant gateways/routes.
3. Firewalls, security groups, NACLs/NSGs, or ingress rules **permit** the traffic.
4. A service is **listening** on the exact address/port.
5. DNS or the client knows that public address (DNS is not strictly required if the client connects directly by IP).

Assigning a public IP without a suitable route may prevent connectivity. Conversely, having a route to an Internet gateway when the VM **lacks a public IP** does not mean the VM receives direct IPv4 connections from the Internet. Even when network conditions are met, the application still requires **TLS and authentication/authorization**.

### 4.1. Public exposure and access permissions differ

| Configuration | Accurate conclusion |
|---|---|
| Instance in a public subnet with no public IP | Does not automatically receive direct IPv4 Internet inbound |
| Instance with public IP but SG/firewall denies inbound | Address may exist publicly, yet flows are blocked by active controls |
| Public load balancer 443 → private API | The API can **be called by Internet users via the LB**, even without a public IP on the API |
| Private instance using NAT outbound | Has intentional egress, not direct inbound from the Internet via NAT |
| Private database called by a public API | The database is not directly public, yet **data can still be processed/returned by the public app** if authz fails |
| Private resource with VPN/peering endpoints | Reachable from connected networks; not absolute isolation |

**Accurate phrasing during reviews:** instead of writing "private so nobody can access it," state "no direct inbound Internet via the inspected routes; accepts only permitted source groups, and VPN/peering paths have been reviewed."

## 5. How do route tables determine paths?

### 5.1. Route types

Cloud networks commonly include:

- **Local/VPC/VNet routes:** guide traffic within the network scope per provider mechanics.
- **Internet next hop:** path to an Internet gateway or the provider's Internet edge.
- **NAT / firewall / virtual appliance next hop:** routes egress through an intermediate device/gateway.
- **Peering / transit / VPN / private interconnect:** routes toward other cloud networks or on-premises.
- **Blackhole / discard or unavailable routes:** drop traffic based on state.
- **More specific routes:** take precedence in lookup based on prefix length, with **tie-breaking across competing routes of equal prefix** depending on the provider.

### 5.2. Examples of public and private routes

~~~text
Illustrative AWS VPC-style interpretation for IPv4:

Route table PUBLIC:
  10.40.0.0/16  -> local
  0.0.0.0/0     -> Internet gateway

Route table PRIVATE APP:
  10.40.0.0/16  -> local
  0.0.0.0/0     -> NAT gateway

Route table ISOLATED DATA:
  10.40.0.0/16  -> local
  (no default route to Internet)
~~~

This is a **conceptual AWS pattern**, not a line-by-line Azure/GCP configuration. Every route must also account for **subnet associations, route precedence, gateway availability, VPN/peering routes, and policies**. A route table explains only **where traffic can go**, not a list of authorized connections.

### 5.3. Longest prefix match still matters

Suppose the private APP subnet has:

~~~text
Destination         Next hop
10.40.0.0/16        local
10.50.0.0/16        transit gateway
10.50.8.0/24        inspection firewall
0.0.0.0/0           NAT/egress gateway
~~~

A packet to `10.50.8.10` matches the `/24` prefix, which is more specific than `/16`, provided that route is selected and valid under the provider's effective route model. Traffic to `203.0.113.20` uses the default route in this architecture.

A misconfigured route can **bypass a firewall** even when the subnet still carries the label "private." Thus, when evaluating paths to DATA/MGMT or external services, read **effective routes**, not just subnet names and default routes.

### 5.4. Forward path and return path

A TCP connection from APP to DATA or over VPN requires a valid return path. In designs using **stateful firewalls/NAT**, asymmetric paths can cause response packets to miss session state. A valid route in the APP subnet is **insufficient** if the destination subnet or on-premises lacks a return route.

**Testing:** source APP → DATA valid service (ALLOW); source GUEST/USER → DATA unauthorized (DENY); after failover, verify both directions rather than only pinging the gateway.

## 6. AWS VPC: public/private by routes and Internet gateway

In AWS, the common classification is:

- **Public subnet:** the route table associated with the subnet has a route to an **Internet gateway (IGW)** for the intended Internet traffic. IPv4 resources still require a public IPv4 or Elastic IP along with network/security conditions for direct Internet connectivity.
- **Private subnet:** lacks a direct route to an IGW for the traffic class under evaluation; may reach the Internet via a **NAT gateway** or egress appliance.
- **Isolated subnet:** has no Internet route by architecture; still has `local` and may have controlled internal/endpoint routes.

### 6.1. Components and responsibilities

| AWS component | Role | What to verify |
|---|---|---|
| **VPC CIDR** | VPC IP space | CIDR overlap with on-prem/other VPCs, IPv6 allocation |
| **Subnet** | Address unit within an Availability Zone | AZ, CIDR, auto-assign public IP |
| **Route table association** | Selects route table for the subnet | Explicit association vs. inheriting main route table |
| **Internet gateway (IGW)** | Connects VPC to the Internet when routes and addresses align | Route to IGW, public IP, IPv4/IPv6 |
| **Public NAT gateway** | Enables multiple private IPv4 workloads to initiate outbound connections using an EIP for Internet egress | Public subnet/AZ, IGW, routes from private subnets, capacity |
| **Security Group (SG)** | Stateful filter at the ENI/supported resource level | Inbound/outbound rules, group references |
| **Network ACL (NACL)** | Stateless subnet-boundary filter | Both inbound/outbound, ephemeral return ports, rule order |
| **VPC endpoint** | Private/provider-backbone path to specific services | Endpoint type, policy, routes, SG, and private DNS |
| **VPC Flow Logs** | Flow telemetry within configured scope | Allow/reject logging, retention, visibility gaps |

### 6.2. Why a route to an IGW is not enough to expose EC2 publicly

Suppose an EC2 instance sits in a subnet associated with route `0.0.0.0/0 → igw-...`. If the EC2 instance **has only a private IPv4**, it does not automatically receive IPv4 connections from the Internet merely due to that route. If it has a public IPv4 yet **SG inbound denies** or no service listens, requests also fail.

Conversely, an **internet-facing Application Load Balancer** can place nodes in public subnets, open HTTPS inbound per policy, and forward to EC2 instances in private subnets. External users access **the application through the ALB** without EC2 instances holding public IPs.

### 6.3. A NAT gateway is not an arbitrary inbound gateway

In the typical outbound IPv4 NAT gateway model, private instances **initiate connections** to the Internet through NAT. An external Internet host **cannot arbitrarily initiate a new connection to a private instance through that NAT** like a public listener. Return traffic for established connections is handled per NAT state.

**Limitation:** NAT is not an application-level egress firewall and does not replace destination controls, DNS security, IDS/IPS, or data loss prevention. Allowing private workloads to reach `0.0.0.0/0` via NAT grants very broad outbound capability without additional policies.

### 6.4. Security groups and NACLs have different semantics

AWS SGs are **stateful**: return traffic for an allowed connection is handled via state tracking without duplicating every ephemeral port like NACLs. NACLs are **stateless**: **both directions** and TCP ephemeral ports must be considered to avoid accidental outages. Do not copy the NACL model directly onto Azure NSGs or GCP firewalls.

Example intent:

~~~text
SG of public ALB:
  Allow inbound TCP/443 from approved Internet sources
  Allow outbound to API target port per design

SG of private API:
  Allow inbound TCP/8443 from ALB SG
  Restrict outbound by dependency policy

SG of isolated DATA:
  Allow inbound TCP/5432 from API SG
  Do not expose database listener to Internet
~~~

This is a **policy sketch**, not executable AWS commands. Verify rule references, routing, certificates/TLS, and exact service ports during implementation.

## 7. Microsoft Azure: subnets, public IPs, and outbound models

In an **Azure Virtual Network (VNet)**, subnets can attach **Network Security Groups (NSGs), route tables/UDRs, NAT Gateways, and service mechanisms**. Calling a subnet "public/private" in Azure **should not be inferred directly from an AWS-style IGW route**. Azure includes a **private subnet** concept tied to disabling **default outbound access** per network choice/configuration; meanwhile, workload privacy also depends on **Public IPs, inbound rules, gateways, load balancers, effective routes, and other VNet connections**.

### 7.1. Components to inspect

| Azure component | Purpose | Common confusion |
|---|---|---|
| **VNet/subnet** | Address range within an Azure region | Naming `private-app` does not create a deny rule |
| **Public IP resource** | Can attach to VM/NIC or LB frontend depending on resource type | Must check inbound security and actual mapping |
| **System routes and UDRs** | Determine effective next hop | Default route can be altered by UDRs or gateways |
| **NAT Gateway** | Outbound SNAT for attached subnets when properly configured | Not a public inbound listener for private VMs |
| **NSG** | Stateful allow/deny by direction, source/destination, port | Rule priority, subnet/NIC association, effective rules |
| **Azure Firewall / NVA** | Inspection, egress, and segmentation per design | Traffic must be routed through the appliance |
| **Private Endpoint / Private Link** | Access service resources via a private IP in the VNet when configured | DNS, permissions, network policies, and data plane |
| **Azure Network Watcher** | Connection troubleshooting/effective routes/NSG diagnostics | Use the exact NIC/resource and region |

### 7.2. Default outbound access is not a privilege to assume by default

Some Azure configurations/subnets may have **default outbound connectivity** depending on resource generation, whereas **private subnet/explicit outbound** designs aim to omit implicit public outbound. Do not conclude from the name "private subnet" that an app **cannot reach the Internet** if it is attached to a NAT Gateway, a UDR pointing to a firewall, or an egress-permitting proxy.

**Architectural recommendation:** choose **explicit outbound connectivity** (NAT Gateway, Azure Firewall, or an appropriate solution), set routes/NSGs, and document which services may egress. When assessing a live environment, inspect **effective routes, Public IP associations, and effective security rules** rather than guessing defaults that vary by configuration and creation time.

### 7.3. Example APP ↔ DATA on Azure

~~~text
VNet: 10.40.0.0/16
APP subnet:  10.40.20.0/24
DATA subnet: 10.40.30.0/24

Desired:
  Internet -> Public Application Gateway/Load Balancer -> APP service
  APP -> DATA only TCP/5432 and approved identity
  DATA -> Internet direct: disallowed by network architecture
  APP -> approved external API: via controlled egress

Enforcement:
  NSG + optional firewall/NVA + UDR + identity/TLS + service policy
~~~

Do not inspect only inbound NSG rules: Azure includes default rules referencing VirtualNetwork and service tags; inspect **effective rules**, priorities, and actual network paths, including peering/VPNs. Adding an NSG to a subnet does not create a firewall covering every off-design route.

## 8. Google Cloud VPC: regional subnets, Internet via routes/VMs/firewalls

In **Google Cloud**, a VPC network is **global** in product scope, whereas subnets are **regional**. This is a major difference from AWS subnets tied to an Availability Zone. To determine whether a VM can reach or receive Internet traffic, inspect:

- External IPs attached to the VM or to a public load balancer frontend;
- Routes, **default internet gateway**, and applicable route choices;
- VPC firewall rules and hierarchical firewall policies if present;
- Cloud NAT or proxies for outbound traffic;
- Subnets/zones/regions, service account tags, network interfaces, and Hybrid Connectivity designs.

### 8.1. Cloud NAT is for connections initiated by internal workloads

**Cloud NAT** can provide SNAT for eligible VMs/workloads without external IPs, enabling them to initiate connections to permitted destinations. It **does not open new inbound connections from the Internet to VMs**. Distinguish Cloud NAT (the NAT service) from **Cloud Router** (dynamic route exchange/control-plane support for certain connectivity models); do not call Cloud Router a NAT gateway.

### 8.2. Firewalls can differ by VPC type

VPC firewall rules/policies govern traffic; default configurations depend on network type and existing policies. A **default VPC** may contain pre-created rules that differ from a **custom VPC**. Do not assume every GCP network shares identical allow lists for SSH/RDP/ICMP or default egress.

When designing private backends, inspect **effective firewall enforcement**, routes, external IP assignments, public LB backend paths, and service accounts. A VM without an external IP can still receive requests through a **public load balancer** if configured as a backend—the same pattern of separating public ingress from private workloads.

### 8.3. Same requirement, different implementation

| Goal | AWS | Azure | Google Cloud |
|---|---|---|---|
| Public web endpoint | Internet-facing ALB/NLB or public resource with IGW route | Application Gateway/Load Balancer/Public IP by type | External Application/Network Load Balancer |
| APP receives no direct Internet inbound | Private subnet, private IP, matching SG/ACL and routes | No public exposure assigned, NSG/UDR, and subnet policies | VM without external IP, VPC firewall, routes, and LB design |
| Controlled APP IPv4 outbound | NAT gateway, NAT instance, or egress firewall/proxy | NAT Gateway, Azure Firewall/NVA/proxy | Cloud NAT, proxy, or firewall path |
| Private path to cloud services | VPC endpoints by service type | Private Link / Private Endpoint and DNS | Private Google Access / Private Service Connect by service type |
| Inspecting actual paths | Route tables, SG/NACL, Reachability Analyzer, Flow Logs | Effective routes/NSG, Network Watcher, flow telemetry | Routes, firewall insights/connectivity tests, VPC Flow Logs |

**This is a table of equivalent goals, not one-to-one API or feature parity.** Always verify availability and limits by region, account/project, service type, and version.

## 9. Outbound Internet from private subnets: NAT does not replace a firewall

### 9.1. Egress path and return connection

~~~mermaid
flowchart LR
    APP["Private APP<br/>10.40.20.10"] --> NAT["Egress NAT<br/>source translation"]
    NAT --> WEB["External API / update endpoint"]
    WEB -. "Response for initiated flow" .-> NAT
    NAT -. "State/translation returns to APP" .-> APP
    EXT["Unauthorized Internet client"] -. "No direct new inbound via NAT" .-> APP
~~~

NAT translates sources/addresses under designed conditions so traffic can leave and receive replies. **NAT does not validate that the destination is safe**; a compromised workload inside a private subnet can attempt to exfiltrate data to an external endpoint if egress is overly broad.

### 9.2. Controlling destination, identity, and protocol

For a private APP needing only package updates or a third-party API call, consider:

- An egress proxy or firewall supporting domain/application controls where needed.
- DNS security, FQDN allowlists within their capabilities and limits (DNS is not identical to destination IPs).
- TLS/HTTPS validation and certificate trust to prevent sending secrets to spoofed servers.
- Outbound SG/NSG/firewall rules, network ACLs, and routes to inspection gateways.
- Logging: source workload, public egress address, destination, bytes, and request/identity where available.
- NAT capacity, port exhaustion, HA/AZ placement, connection timeouts, and cost.

**Do not set a rule "APP can reach Internet all ports, all destinations" simply because APP sits in a private subnet.** That reduces inbound exposure yet still leaves an exfiltration path open.

### 9.3. Egress dependency and availability

A centralized NAT or firewall can become a **single point of failure** for software updates, identity APIs, container registries, and outbound service calls. When NAT is unavailable, APP may still serve inbound LB requests yet fail external dependencies. Design appropriate HA, controlled fallback, and post-failover tests; do not fix outages by giving every APP instance a public IP without review.

## 10. IPv6: private/public requires separate analysis

### 10.1. Do not use the absence of IPv4 NAT as proof of IPv6 safety

A resource with a **global IPv6 address** and a `::/0` route to an Internet gateway can send/receive traffic directly under platform conditions, even when IPv4 traverses NAT. IPv6 does not require IPv4-style NAT for Internet connectivity.

AWS-style example:

~~~text
IPv4 APP route:
  0.0.0.0/0 -> NAT gateway

IPv6 APP route:
  ::/0 -> egress-only internet gateway   (if IPv6 egress-only is desired)

DATA:
  No IPv4/IPv6 Internet route by architecture
~~~

In AWS, an **egress-only Internet gateway** supports outbound IPv6 while preventing external IPv6 hosts from initiating inbound connections as with a public IGW. Do not treat it as a one-to-one clone of IPv4 NAT: **the source IPv6 address is not necessarily translated** like IPv4 SNAT.

### 10.2. Mandatory tests for dual-stack

- Does the workload have both A/AAAA/DNS records and IPv4/IPv6 listeners?
- Do firewalls/SGs/NSGs apply appropriate **`::/0`** rules?
- Where does the subnet IPv6 `::/0` route point? Does any route bypass inspection?
- Does the workload have an IPv6 outbound path outside IPv4 policy?
- Is public IPv6 inbound blocked identically to IPv4?
- Do DNS and load balancers direct clients to IPv6 endpoints with equivalent TLS/authorization?

**Common oversight:** blocking Internet inbound on IPv4 while forgetting IPv6 can leave an unprotected path, especially when applications bind `::` and IPv6 security policies diverge from IPv4.

## 11. Routing and firewalls: two independent yet related questions

**Routing** answers "which path does a packet take?", whereas **network controls** answer "is that packet allowed to cross/reach the destination?" Both must be right. A firewall only enforces rules on traffic **that actually passes through it**; if routes change, traffic can bypass the firewall and render a seemingly enabled policy ineffective.

### 11.1. Application and data matrix example

Suppose a system has:

| Zone | IPv4 subnet | Role |
|---|---|---|
| PUBLIC INGRESS | `10.40.10.0/24` | HTTPS-receiving LB |
| PRIVATE APP | `10.40.20.0/24` | API |
| ISOLATED DATA | `10.40.30.0/24` | PostgreSQL |
| MGMT | `10.40.40.0/24` | Bastion or management systems |
| ON-PREM | `10.70.0.0/16` | Network connected via VPN/private circuit |

Define flow policies:

| Source → Destination | Protocol/port | Policy | Purpose |
|---|---|---|---|
| Internet → Public LB | HTTPS TCP/443 | ALLOW per exposure policy/WAF | Receive application requests |
| Internet → Private APP IP | Any direct connection | DENY | Prevent ingress bypass |
| LB → APP | HTTPS TCP/8443 | ALLOW | Forward inspected requests |
| APP → DATA | PostgreSQL TCP/5432 | ALLOW from approved services | Query data |
| PUBLIC LB → DATA | TCP/5432 | DENY | Prevent LB from touching DB directly |
| APP → MGMT | SSH TCP/22 | DENY by default | Prevent admin lateral movement |
| MGMT bastion → managed hosts | Approved admin ports | ALLOW by identity | Controlled operations |
| DATA → Internet | Any direct egress | DENY by design | Reduce exfiltration |
| APP → DNS/NTP/identity | Approved infrastructure services | ALLOW scoped | Serve dependencies |
| ON-PREM → DATA | Per application policy; typically DENY default | DENY unless approved | Control hybrid trust boundary |

This is a **desired matrix**, not an assertion that enforcement already exists. Actual ports depend on workloads, and database/application-layer permissions must be verified separately. Allowing APP → DATA in network policy does not mean every application account may read every table.

### 11.2. Stateful vs. stateless differences

- **Stateful controls** track connections and permit reply traffic for valid sessions per respective rules, such as AWS Security Groups and Azure NSGs.
- **Stateless controls** such as AWS Network ACLs evaluate each direction independently; ephemeral ports and rule priorities require attention.
- **Firewall appliances** may maintain their own state, NAT, and application inspection; asymmetric routes can break expected state tracking.
- **Kubernetes NetworkPolicy / service mesh** enforce controls at their own layers; they do not replace route tables or all cloud firewalls.

**Do not copy a rule "open ephemeral range" from a NACL into an SG merely because the names sound similar.** Understand enforcement points, state tracking methods, and directionality for each control.

### 11.3. Deny by default at every layer

To achieve segmentation:

1. Specify which **source zones/service identities** are permitted to each destination.
2. Narrow **protocols/ports**; avoid `Any` unless required.
3. Separate **inbound** and **egress**; some defaults allow broad egress.
4. Run **negative tests** from unauthorized sources, especially Internet, Guest/VPN, and other application subnets.
5. Repeat for **IPv6, failover, peering, transitive paths, and DR regions**.

At the live system level, you cannot conclude "deny by default" from a single SG table alone: inspect all enforcement points and the routes traversing them.

## 12. Private connectivity to cloud services

A private application may need object storage, a container registry, secrets manager, managed database, or cloud provider APIs. Routing every request through NAT and the Internet path adds **egress policy overhead, cost, dependencies, and exposure**.

Many clouds offer connectivity to certain services via **private endpoints or access paths on the provider's network**, though implementations vary.

### 12.1. Distinguishing private access types

| Platform | Example mechanism | What does it protect? | What else must be configured? |
|---|---|---|---|
| AWS | **Gateway VPC endpoint** for certain services like S3/DynamoDB as supported | Routes to the service via endpoint rather than NAT/IGW under supported model | Endpoint routes, policies, resource policies, DNS/app access |
| AWS | **Interface VPC endpoint / PrivateLink** | Private ENI IP inside VPC for supported services | Subnet/AZ, endpoint SG, DNS, endpoint policy where available |
| Azure | **Private Endpoint / Private Link** | Private IP inside VNet to supported service resources | Private DNS zone, appropriate NSG/UDR policies, resource access |
| Google Cloud | **Private Google Access** | Eligible resources without external IPs reach supported Google APIs/services | Routes, DNS, firewalls, and service scopes/permissions |
| Google Cloud | **Private Service Connect** | Private connectivity to services/producers under supported models | Endpoint/forwarding rule, DNS, policies, routes/firewalls |

**The name "private" does not mean all packets stay inside a single VPC/VNet**, nor does it guarantee application data is encrypted. Inspect **service endpoint status, TLS hostname validation, network policies, IAM/resource policies, and DNS resolution**.

### 12.2. DNS is the most frequent failure point

A private endpoint may receive a **private IP**, yet the client still queries the **public DNS name** if private DNS is misconfigured. The returned address may send the connection via NAT or another path, defeating private connectivity/egress goals.

Example:

~~~text
APP in 10.40.20.0/24 calls:
    storage.service.example.test

Expected with private DNS:
    storage.service.example.test -> private endpoint IP 10.40.50.12
    Route: private/local/endpoint path
    TLS: verifies certificate matching valid service name

Unexpected if DNS/route misconfigured:
    storage.service.example.test -> public service address
    Route: default NAT/firewall or fail
~~~

This is an **illustrative domain**, not an actual public endpoint. Public DNS/alias names, private DNS zones, split-horizon setups, CNAMEs, and TLS SNI/hostnames must be designed compatibly with the provider.

### 12.3. Private endpoints do not replace IAM and database permissions

A client permitted by the network to reach a private object-storage endpoint **does not necessarily** hold permission to read buckets/objects. IAM, endpoint policies, and resource-based policies can still deny access. Conversely, an overly broad identity combined with unrestricted network egress increases data exfiltration risk.

For managed databases, distinguish:

- **Network reachability:** does the endpoint have private addressing/routing?
- **Database firewall/SG:** is the APP source allowed?
- **TLS:** are the channel and server identity verified?
- **Authentication:** account, token, certificate, or IAM auth if supported by the service?
- **Authorization:** which SQL/data privileges does the account hold?

Do not use the phrase "private endpoint" as shorthand for all five layers.

## 13. Multi-AZ, multi-region, and availability of public/private subnets

### 13.1. High availability is more than having two subnets

A production architecture can distribute public LBs, private APPs, and DATA across multiple Availability Zones. However, **a subnet in a second AZ does not automatically make a system HA** if the backend, database, NAT, routes, firewall, or DNS remain a single point of failure.

~~~mermaid
flowchart TD
    U["Internet users"] --> LB["Public load balancer / WAF"]
    LB --> A1["APP private / Zone A"]
    LB --> A2["APP private / Zone B"]
    A1 --> DB["Managed database HA"]
    A2 --> DB
    A1 -. "External API egress" .-> N1["Egress gateway A"]
    A2 -. "External API egress" .-> N2["Egress gateway B"]
    N1 --> OUT["Approved Internet destinations"]
    N2 --> OUT
~~~

### 13.2. Per-zone NAT and route failover

In AWS, designs often consider **per-AZ NAT gateways** to reduce cross-AZ dependencies and increase availability, depending on topology, cost, and specific NAT capabilities. Private subnets in each AZ require egress routes matching that HA architecture. A NAT in AZ A does not protect APP in AZ B from impact if AZ A suffers an outage.

In Azure/GCP, how providers manage NAT/zones/regions differs from AWS; rely on **current service availability documentation and active configuration**. Do not blindly copy AWS's "one NAT per subnet/AZ" recipe onto every cloud.

### 13.3. Failover must preserve security posture

When APP fails over to another AZ/region, check:

- Do the new subnet/route tables steer traffic through the same **security enforcement**?
- Are LB/backend target groups and private IP mappings accurate?
- Were new security group/NSG/firewall rules widened "temporarily"?
- Does a changing NAT/egress public IP break partner allowlists?
- Are private endpoints, DNS zones, certificates/TLS, and identity services available in the backup zone?
- Are database replication and **application RPO/RTO** met?
- Are forward/return paths through VPNs and stateful firewalls valid?

An HTTP 200 response from a backup zone **does not prove GUEST → DATA remains blocked**. Both **positive and negative flows** must be tested.

## 14. Hybrid networking: private subnets can still be exposed via VPN/peering

An organization may connect its VPC/VNet to on-premises or other cloud networks via **VPNs, dedicated private circuits, peering, hub/spoke, or transit gateways**. Once connected, "private" no longer means "internal to a single VPC only."

~~~mermaid
flowchart LR
    ON["On-prem / 10.70.0.0/16"] <-->|"VPN / private interconnect"| HUB["Transit / cloud hub"]
    HUB --> APP["Private APP 10.40.20.0/24"]
    HUB -. "Allowlist only" .-> DATA["Isolated DATA 10.40.30.0/24"]
    FW["Transit firewall / policy"] -. "Inspects routed paths" .-> HUB
~~~

### 14.1. Common risks

- **CIDR overlap:** `10.40.0.0/16` collides with another network, causing wrong route lookups or broken connectivity.
- **Overly broad route propagation/import/export:** a VPN peer advertises unexpected prefixes.
- **Peering does not define permissions:** having a route to another VPC does not ensure appropriate SGs/NSGs exist, nor should everything be allowed.
- **Transit bypass:** a more-specific route carries DATA traffic around the firewall.
- **Asymmetric return paths:** request packets traverse firewall A while responses return via path B, breaking stateful inspection.
- **DNS split-view:** hybrid applications resolve public endpoints instead of private ones, altering the egress path.

### 14.2. Partner trust boundaries

When connecting to a partner network, do not assume **every partner private address** is allowed to access internal DATA or MGMT. Apply destination allowlists, source identity, firewall logs, TLS/mTLS where needed, and route-change monitoring. Enforce least privilege on both **network paths and IAM**.

## 15. Threat modeling for public/private subnets

| Asset / threat | Possible path | Recommended controls | Verification method |
|---|---|---|---|
| Web frontend attacked from Internet | Public LB/API vulnerability | WAF, TLS, patching, app auth, rate limits | Authorized security tests and app/WAF logs |
| Direct-to-instance exposure | Private VM unintentionally gets public IP/route | Deny public assignment, policy-as-code, SG/NSG | IP inventory and effective routes |
| Lateral movement from APP to DATA | Compromised APP abuses valid private route | Segmentation, DB auth, IAM, workload identity | APP→DATA valid allow, APP→MGMT deny |
| Egress exfiltration | Private APP sends data via NAT/proxy | Egress firewall, destination policy, DNS security, DLP | Flow logs, proxy logs, and deny tests |
| Public/private route drift | Default route or association altered | IaC, reviews, drift detection, cloud policies | Diff/effective route audit |
| VPN route leak / hybrid access | Peering/transit advertises wrong prefix | Route filtering, firewalls, network zoning | Received/advertised routes, connectivity tests |
| IPv6 path bypass | `::/0` and IPv6 firewall diverge from IPv4 | IPv6 route/SG/NSG parity | IPv4/IPv6 allow/deny tests |
| Private endpoint hits wrong DNS | Client uses public IP via NAT | Private DNS, endpoint policies, split-horizon validation | DNS answer + effective route + TLS |
| NAT outage | APP cannot reach external dependencies | Egress HA, dependency design, monitoring | Failover exercise and app SLO |
| Metadata/service credential theft | Workload/SSRF touches metadata API | Instance identity policy, metadata protections, SSRF defense | IAM/EDR/app controls |
| Missing logs as traffic bypasses inspection | New route skips firewall/IDS | Centralized routing and flow telemetry | Flow path verification |
| Misconfigured data-tier inbound | SG/NSG opens TCP/5432 too broadly | Source group/identity allowlists | Negative tests from Internet and other zones |

**Core insight:** cloud attacks do not need to "enter" a private subnet directly from the Internet if an attacker already controls a workload **permitted to connect** to that subnet. Therefore, network zoning must pair with **identity, application hardening, least-privilege IAM, and auditing**.

## 16. Observing cloud network state: do not rely on subnet names

To determine **from where a workload can receive connections** and **where it can initiate connections**, gather multi-layer evidence—not merely a console screenshot labeled "Public/Private."

### 16.1. Ordered observation checklist

1. **Inventory:** account/subscription/project, VPC/VNet, subnet CIDR, region/AZ, workloads, NICs, IPv4/IPv6.
2. **Exposure:** public/external IPs, public LBs/listeners, DNS, and public/private endpoint associations.
3. **Routing:** subnet associations, effective routes, IPv4/IPv6 default routes, peering/transit/VPN, and UDRs if present.
4. **Security controls:** SGs, NSGs, NACLs, VPC firewall policies, firewall appliances, workload firewalls.
5. **Application:** listening processes, TLS certificates/hostnames, API authentication, IAM, database authorization.
6. **Telemetry:** network flow logs, firewall decisions, DNS logs, proxy logs, and application traces.
7. **Proof:** positive/negative connectivity tests from exact sources, targets, ports, and paths.

When suspecting a resource is public, do not check only the `public-ip` field: a **public load balancer** may publish an application whose backend remains private. Conversely, a host without a public IPv4 yet having direct IPv6 reachability or a VPN link to an external network may lie outside the initial threat model.

### 16.2. Helpful log sources

| Telemetry source | Purpose | Limitations |
|---|---|---|
| Cloud flow logs / VPC flow logs | Observe network flows via supported metadata | May be sampled/aggregated; does not replace full packet capture |
| Firewall/NSG/SG policy telemetry | Identify allows/denies and effective rules | Sees only enforcement points with logging enabled |
| NAT gateway / egress proxy logs | Track destinations, SNAT/port errors, and egress | NAT logs do not explain user API permissions |
| DNS resolver query logs | Identify resolved hostnames and record types | Does not prove the app used that IP for every session |
| LB/WAF access logs | Public traffic path to backends, TLS/client signals | XFF/raw headers can be spoofed unless normalized |
| Application logs/tracing | HTTP status, dependency latency, identity | TLS/HTTP success does not prove all routes are secure |
| Cloud audit logs | Who modified routes, SGs, NSGs, public IPs, endpoints | Requires sync time and least-privilege access |

**Absence of logs** is insufficient to conclude a flow never happened: logging might be disabled, sampled, mis-scoped, or bypassed by traffic taking an unmonitored path. Combine **route evidence + enforcement state + controlled tests**.

### 16.3. Defining explicit exposure labels

A useful inventory record should separate fields:

~~~yaml
asset: api-lab-01
environment: authorized-lab
network: vpc-app-lab
subnet: snet-app-private-a
private_ipv4: 10.40.20.10
public_ipv4: null
ipv6_address: null
ipv4_default_next_hop: egress-nat-a
ipv6_default_next_hop: none
public_load_balancer_backend: true
allowed_inbound:
  - source: public-lb-security-identity
    protocol: tcp
    port: 8443
approved_egress:
  - package-mirror-via-egress-policy
verified_internet_direct_inbound: false
last_validation: pending
owner: cloud-platform-team
~~~

These values **only simulate inventory**, not actual scan results. Separate **host public IP** from **application accessibility via LB** to prevent inaccurate exposure reporting.

## 17. Read-only inspection commands on AWS, Azure, and Google Cloud

Execute only on **authorized accounts/subscriptions/projects**. Uppercase names/IDs below are placeholders; replace them with real IDs from your managed lab. Commands like `describe`, `show`, and `list` only read metadata and **do not modify routes**, yet their output may reveal internal addresses, IAM configurations, or resource names; never publish outputs openly.

### 17.1. AWS CLI: subnets, routes, security groups, and workload addresses

~~~bash
# AWS — placeholders are meaningful only when replaced with valid lab IDs.
aws ec2 describe-subnets \
  --filters "Name=vpc-id,Values=VPC_ID"

# Inspect ALL route tables in the VPC so the main route table is not missed.
aws ec2 describe-route-tables \
  --filters "Name=vpc-id,Values=VPC_ID"

# Read existing Internet gateways and NAT gateways.
aws ec2 describe-internet-gateways \
  --filters "Name=attachment.vpc-id,Values=VPC_ID"
aws ec2 describe-nat-gateways \
  --filter "Name=vpc-id,Values=VPC_ID"

# Read SGs and NACLs in the environment.
aws ec2 describe-security-groups \
  --filters "Name=vpc-id,Values=VPC_ID"
aws ec2 describe-network-acls \
  --filters "Name=vpc-id,Values=VPC_ID"

# Inventory instance network interfaces and public/external addresses.
aws ec2 describe-instances \
  --filters "Name=vpc-id,Values=VPC_ID"
~~~

**AWS note:** if a subnet lacks an explicit route-table association, it uses the VPC's **main route table**. Querying only explicitly associated tables can miss effective routes. Read both **main associations and subnet associations**, along with more-specific routes, target states, and endpoint routes.

When checking instances, public IPs may be attached via network interfaces or separate mechanisms; never infer from subnet names. For SGs/NACLs, inspect both inbound and outbound; for IPv6, inspect `::/0` and IPv6 network rules.

### 17.2. Azure CLI: subnets, NIC effective routes, and NSGs

~~~bash
# Azure — replace example names with your lab resource group/VNet/NIC.
az network vnet subnet show \
  --resource-group RG_LAB \
  --vnet-name VNET_LAB \
  --name SNET_APP

# NIC effective route table if supported by resource/permissions.
az network nic show-effective-route-table \
  --resource-group RG_LAB \
  --name NIC_APP

# NIC effective NSG rules if supported and permitted.
az network nic list-effective-nsg \
  --resource-group RG_LAB \
  --name NIC_APP

# List Public IP resources allocated in the resource group.
az network public-ip list \
  --resource-group RG_LAB
~~~

**Azure note:** effective routes/rules depend on NICs, VM state, resources, and Network Watcher/API support. You cannot evaluate a VNet solely from subnet JSON: inspect UDRs, NAT Gateway/Firewall, NIC/subnet NSGs, load balancers, private endpoints, and the active outbound model.

### 17.3. Google Cloud CLI: subnets, routes, firewalls, and VMs

~~~bash
# Google Cloud — replace PROJECT_ID, SUBNET_NAME, REGION, VM_NAME, ZONE.
gcloud compute networks subnets describe SUBNET_NAME \
  --region=REGION \
  --project=PROJECT_ID

gcloud compute routes list \
  --project=PROJECT_ID

gcloud compute firewall-rules list \
  --project=PROJECT_ID

gcloud compute instances describe VM_NAME \
  --zone=ZONE \
  --project=PROJECT_ID
~~~

**GCP note:** hierarchical firewall policies, network tags, service accounts, route priorities, and effective network behavior must be examined beyond the output of these few commands. A VM without an external IP that serves as backend to an external load balancer can still serve Internet requests via the LB.

### 17.4. Testing DNS/HTTPS from the actual workload

~~~bash
# Test only against approved test endpoints.
# Run inside the authorized private APP instance/container itself.
nslookup storage.service.example.test

# Verify authenticated HTTPS connectivity without skipping certificate validation.
curl --head --verbose \
  --connect-timeout 3 --max-time 10 \
  https://storage.service.example.test/health
~~~

`storage.service.example.test` is a simulated hostname, so it will fail unless your lab provides that DNS entry and endpoint. **DNS returning a private IP does not prove TLS is valid**, and a successful `curl` does not prove traffic traversed a private endpoint: inspect DNS, routes, and provider telemetry.

### 17.5. Do not use production edits as a "quick test"

Never create public IPs, `0.0.0.0/0` routes, NAT gateways, or open inbound SGs just to prove a subnet "can become public." Such edits can **expose resources, alter billing, and break valid connections**. When testing is needed, use an isolated lab with reviewed configurations and rollback.

## 18. Configuration as code: expressing intent and controlling drift

Instead of relying on subnet names or manual console edits, organizations should manage **CIDRs, route tables, security groups, endpoint policies, and ownership** using reviewed Infrastructure as Code (IaC).

### 18.1. Policy-as-data example

~~~yaml
network_design:
  vpc_cidr: 10.40.0.0/16
  zones:
    - name: public-ingress
      cidr: 10.40.10.0/24
      allowed_public_entry:
        - tcp/443 via approved-lb
      direct_app_public_ip: forbidden
    - name: private-app
      cidr: 10.40.20.0/24
      internet_ipv4_egress: via-approved-nat-firewall
      direct_public_inbound: forbidden
      incoming_sources:
        - approved-lb-to-tcp-8443
    - name: isolated-data
      cidr: 10.40.30.0/24
      internet_egress: forbidden
      incoming_sources:
        - approved-app-to-tcp-5432
  controls:
    default_public_ip_assignment: denied-except-approved-ingress
    require_ipv6_policy_review: true
    audit_effective_routes: true
    audit_firewall_rules: true
    require_positive_negative_connectivity_tests: true
~~~

This is **not a directly deployable schema** for Terraform/CloudFormation/Bicep/Deployment Manager. It merely expresses **control intent** for platform teams to translate into real configurations and tests.

### 18.2. What to check in IaC pull requests

- Could a new subnet accidentally attach to a **main route table with an IGW**?
- Is **public IP auto-assignment** or external IP enabled on sensitive resources?
- Do SGs/NSGs/firewalls open `0.0.0.0/0` or `::/0` inbound to database/admin ports?
- Do NAT/egress routes traverse inspection per design with HA?
- Do routes to DATA/MGMT bypass firewalls via more-specific routes?
- Are private DNS/endpoint policies, VPC peering, and VPN propagation appropriate?
- Does IPv6 mirror IPv4 allow/deny posture?
- Are secrets/certificates/IAM permissions hardcoded or overly broad?
- Are **owners, approvals, automated policy checks, drift alerts, and rollback plans** present?

### 18.3. Drift detection differs from template unit tests

IaC defines desired state, yet **does not guarantee the live cloud state stays compliant** if manual edits, service-managed resources, failovers, or out-of-band policies occur. Compare **desired state** against **effective state**, execute connectivity tests, inspect logs, and alert on out-of-process routes/public IPs.

## 19. Test matrix for public, private, and isolated subnets

A sound test specifies **source, destination, protocol/port, timestamp, route path, policy enforcement point, and application outcome**. Checking only for `timeout` or `200` status cannot prove an architecture is secure.

| Test ID | What to prove | Authorized lab verification method | PASS condition |
|---|---|---|---|
| **PUB-01** | Internet → public HTTPS LB works | HTTPS request from public test client | Valid TLS/HTTP, WAF/LB logs, and healthy targets |
| **PUB-02** | Internet → private APP direct fails | Connectivity test from external network to designated endpoint | No direct path, private service unexposed |
| **PUB-03** | Internet → DATA direct blocked | Inspect public IPs/routes/SGs and run scoped test when authorized | No direct exposure; flow blocked per policy |
| **PUB-04** | APP does not auto-attach unintended public IP | Inspect instance/NIC/public IP inventory | No public/external addresses on APP/DATA |
| **ROUTE-01** | Public subnet routes through expected next hop | Read effective route table of ingress subnet | Correct route/gateway, no bypass routes |
| **ROUTE-02** | APP IPv4 egress traverses approved NAT/firewall | Read routes and observe egress telemetry | Accurate next hop, egress source, and policy |
| **ROUTE-03** | DATA lacks Internet default egress | Read effective routes + run benign authorized request | No direct/default Internet path outside policy |
| **ROUTE-04** | Return path valid with VPN/NVA | Inspect bidirectional routes and test session in lab | Stateful firewall/NAT does not break valid flows |
| **ALLOW-01** | LB → APP TCP/8443 permitted | Request through LB and inspect backend flow | Service works, valid peer/policy |
| **ALLOW-02** | APP → DATA TCP/5432 permitted | Check connection from APP test identity | Reaches right DB, TLS/auth per policy |
| **DENY-01** | PUBLIC ingress → DATA forbidden | Negative test from LB/ingress test workload | Blocked by firewall/SG/NSG per policy |
| **DENY-02** | APP → MGMT SSH blocked | Negative connectivity test from exact source zone | No permitted path to admin port |
| **DENY-03** | GUEST/ON-PREM cannot arbitrarily reach DATA | Test from authorized guest VPC/VPN | Denied unless covered by approved allowlist |
| **IPV6-01** | Internet IPv6 inbound does not bypass | Check `::/0`, IPv6 listeners, IPv6 firewalls | Exposure parity with IPv4 |
| **IPV6-02** | DATA IPv6 has no unintended egress | Read IPv6 routes, run scoped connection test | No unintended route or allow policy |
| **ENDPOINT-01** | APP uses private service endpoint | Check private DNS, endpoint routes, and service access | Traffic uses intended private path; identity/TLS valid |
| **ENDPOINT-02** | Endpoint denies wrong identity | Test resource policy/IAM with restricted lab principal | Access denied properly at data plane |
| **EGRESS-01** | APP cannot reach off-allowlist destinations | Test an unapproved lab destination | Egress policy denies and logs |
| **NAT-01** | NAT/failover causes no out-of-SLO outage | Fault drill in authorized environment | APP meets requirement or rolls back cleanly |
| **FAILOVER-01** | Backup AZ/region preserves security boundary | Repeat allow/deny tests post-failover | No expanded permissions; meets SLO/return path |
| **HYBRID-01** | VPN/peering does not leak DATA/MGMT | Inspect routes/filters + negative test from peer lab | No off-policy reachability |
| **AUDIT-01** | Public IP, route, and SG changes are traceable | Inspect cloud audit records and IaC change references | Clear owner, actor, time, and diff |

### 19.1. How to conclude a test

- **PASS:** sufficient evidence across **network path + enforcement + outcome**. E.g., APP→DATA reaches the DB via the exact private path, while Internet→DATA is blocked with no external exposure.
- **FAIL:** evidence contradicts objective. E.g., DATA has a public IPv6 and firewall accepting Internet traffic, or APP egresses on a route bypassing mandatory inspection.
- **INCONCLUSIVE:** test cannot distinguish a network block from a service error. E.g., `curl` timed out because the endpoint was stopped, DNS was unverified, tester ran from the wrong subnet, or flow logs were disabled/insufficiently granular.

**Negative tests require positive controls.** If a connection to DATA fails, verify the database is running and an authorized APP test succeeds; otherwise, a DB outage could be mistaken for "the firewall blocked properly."

### 19.2. Minimum data to record per test

~~~yaml
test_id: DENY-INTERNET-TO-DATA-LAB-01
environment: authorized-isolated-lab
time_utc: "2026-11-28T09:00:00Z"
source_zone: internet-test-client
destination_zone: isolated-data
destination_ip: 10.40.30.10
protocol: tcp
destination_port: 5432
network_expectation: deny-direct-inbound
route_expectation: no-public-route-to-data
positive_control: app-to-data-tcp-5432-succeeds
evidence_required:
  - workload-public-address-inventory
  - effective-route-table
  - firewall-or-security-rule-decision
  - source-connectivity-result
  - application-positive-control-result
result: pending
~~~

This sample is **not yet executed**, and addresses are simulated. If a service genuinely has no public destination, use **cloud reachability analysis** and inventory/rule evidence rather than attempting unauthorized scans against public IPs.

## 20. Runbook for designing or modifying subnets safely

### Step 1 — Identify business needs and trust boundaries

Classify each workload:

- Does **Internet-facing ingress** accept public connections directly or only via a CDN?
- Which backends does **APP** serve, and does it require outbound Internet?
- Which sources may **DATA** accept, and does it need private endpoints to cloud services?
- Does **MGMT** go via SSO/bastion/VPN or an independent administrative path?
- Which on-prem/partner networks require **hybrid** routes and access?

Do not select `public subnet` merely because "the VM needs to download packages"; a private subnet with controlled egress satisfies that need without assigning public IPs to workloads.

### Step 2 — Plan addressing

Choose CIDRs based on capacity, IPv4/IPv6, expected growth, regions/AZs, other environments, and hybrid connectivity. Check for **overlaps**, reserved ranges, provider subnet sizing limits, and IP requirements for load balancers/endpoints. Do not reuse identical CIDRs across VPCs that must route directly without an explicit translation plan.

### Step 3 — Design routes and security controls

Diagram paths for **public inbound, egress, east–west, VPN/peering, and management**. Specify:

1. IPv4/IPv6 default routes and next hops.
2. More-specific routes to private endpoints/transit/firewalls.
3. Source/destination SG/NSG/NACL/firewall rules.
4. NAT, source-IP translation, and return routes.
5. TLS termination, service identity, and DNS.

**Account for backup paths as well.** A failover path that bypasses the firewall is an architectural flaw, even if it improves availability.

### Step 4 — Apply guardrails

Use IaC, two-person reviews as required, deny public IP assignment on sensitive assets, policy checks for broad inbound rules, and permissions scoping `CreateRoute`, `AssociateRouteTable`, SG/NSG edits, and public endpoint creation. Enforce least privilege on cloud roles and audit change events.

### Step 5 — Pilot and test

Deploy to a lab or canary:

- Verify actual public/private/isolated routes.
- Test **ALLOW** for LB→APP and APP→DATA, and **DENY** for Internet→APP/DATA and GUEST→DATA.
- Test private DNS/endpoints, NAT egress, IPv6, TLS, and external dependencies.
- Observe cloud logs and application health before and after changes.

### Step 6 — Roll out under a rollback plan

Changing route table associations or security controls can sever connectivity immediately. Prepare **fallback administrative access**, previous IaC versions, change ordering, and recovery procedures. For NAT/firewalls/peering, account for active flows and stateful appliance tables.

### Step 7 — Continuous post-change verification

Attach evidence, owner, review date, and exception decisions. Monitor route/public IP drift, new SG rules, VPN prefixes, egress spikes, certificate expiry, endpoint DNS, and connectivity SLOs. Re-run the test matrix after migrations, failovers, and cloud provider service changes.

~~~mermaid
flowchart TD
    A["Business needs + sensitive data"] --> B["CIDR / subnet / AZ + IPv6"]
    B --> C["Routes, gateways, endpoints, DNS, IAM"]
    C --> D["SG/NSG/firewall policies + IaC review"]
    D --> E["Lab/canary: allow and deny tests"]
    E --> F{"Valid security path and SLO?"}
    F -- "No" --> G["Fix design / rollback"]
    G --> C
    F -- "Yes" --> H["Planned rollout"]
    H --> I["Monitor routes / logs / application"]
    I --> J{"Drift or regression?"}
    J -- "Yes" --> G
    J -- "No" --> K["Archive evidence + periodic review"]
~~~

## 21. Case study: a database thought private is unintentionally exposed publicly

### 21.1. Simulated scenario

An application team runs an order-management service in the cloud. The approved design is:

~~~text
Internet -> HTTPS public LB -> private APP -> isolated DATA

APP:
  - No public IP
  - Accepts only from LB
  - External egress via NAT / firewall

DATA:
  - No public IP
  - Accepts only PostgreSQL/5432 from APP
  - No Internet default route
~~~

During a migration, the deployment team creates a new subnet named `data-private-migration`, yet **mistakenly associates a public route table** and enables automatic public IPv4 assignment for resources created in that subnet. Simultaneously, an experimental firewall/SG rule opens TCP/5432 from an unapproved Internet range.

**Condition distinction:** the subnet name `data-private-migration` provides zero protection. For a specific workload, Internet-facing risk rises when **a public address/Internet path and a permissive inbound policy** coexist. A public route alone does not prove the DB was exposed; all network/service conditions must be verified.

### 21.2. Signals requiring investigation

A posture management system raises a simulated alert:

~~~text
Finding: UNEXPECTED_PUBLIC_DB_EXPOSURE
Asset: db-lab-01
Subnet label: data-private-migration
Observed route: 0.0.0.0/0 -> public Internet gateway (platform-specific)
Observed instance interface: public IPv4 assigned
Observed inbound rule: TCP/5432 from 0.0.0.0/0
Application listener: PostgreSQL on configured interface
Status: REQUIRES AUTHORIZED VALIDATION
~~~

This is a **simulated scenario**, not a live system finding. To evaluate exposure, verify **public address mapping, effective routes, all network policies, listeners, source paths, and enforcement state**. Do not assume "having `0.0.0.0/0` in an SG" means outsiders successfully connected if the other conditions are unclear.

### 21.3. Root cause analysis

| Layer | Intended design | Simulated deviation | Impact |
|---|---|---|---|
| Subnet association | DATA uses isolated route table | DATA attached to public route table | Can create unintended Internet path |
| IP assignment | DB has no public IP | DB receives public IPv4 | Increases likelihood of becoming a public endpoint |
| Security control | Only APP SG → DATA TCP/5432 | Inbound TCP/5432 from Internet | Loss of least-privilege network policy |
| Workload listener | DB accepts only authorized sources | Listener accepts on applicable interface/port | Reachable if network conditions align |
| IaC review | Policy checks route/SG/public IP | Guardrails failed to block change | Misconfiguration reaches deployment |
| Monitoring | Alerts on exposure and config drift | Missing or ignored alert | Prolongs time to detection |

The flaw was not "putting a database in a subnet named public," but **the combination of routing, public addressing, firewall rules, and live listener**. Even when database passwords and TLS remain enabled, unapproved public exposure is a serious deviation requiring remediation.

### 21.4. Ordered remediation procedure

1. **Scope and triage:** identify the endpoint, owner, change ticket, timestamp when the public IP/rule appeared, flow logs, and workload dependencies.
2. **Restore network boundaries:** per approved plan, block off-allowlist Internet inbound and move the DB back to the proper route/subnet, ensuring operations/recovery paths are not accidentally broken.
3. **Remove public IP where appropriate:** verify impact on DNS, clients, and connections before revoking/changing addresses.
4. **Confirm APP→DATA still works:** run positive tests from legitimate APP using the right port/TLS/database credentials.
5. **Negative tests:** verify Internet/Guest/unapproved source zones cannot reach DATA across both IPv4/IPv6 within authorized scope.
6. **Review exposure history:** inspect firewall logs, database authentication events, audit trails, and anomalous access signs; do not assume "no breach" solely from missing logs.
7. **Fix IaC and policies:** deny public IPs/Internet inbound for DATA, verify route table associations, bind rules to service identities, and add regression tests.
8. **Report and monitor:** notify incident response if unauthorized access evidence appears; record changes, owner, outcomes, and closure criteria.

### 21.5. Before/after diagram

~~~mermaid
flowchart TD
    NET["Internet"]
    subgraph BEFORE["Before: misconfigured migration"]
        BDB["DB with public IP + Internet route + overly broad inbound"]
    end
    subgraph AFTER["After: proper model"]
        LB["Public HTTPS LB"]
        APP["Private APP"]
        DB["Isolated DATA"]
    end
    NET -. "May open misconfigured path" .-> BDB
    NET --> LB
    LB --> APP
    APP --> DB
    NET -. "No direct path to DATA" .-> DB
~~~

### 21.6. Incident closure evidence

~~~text
Case: PUBLIC-DATA-EXPOSURE-LAB

Expected after remediation:
  DATA public/external IPv4: NONE
  DATA direct Internet inbound: DENY
  DATA IPv6 Internet route/exposure: NONE by policy
  APP -> DATA TCP/5432: ALLOW + application authentication
  INTERNET -> PUBLIC LB HTTPS/443: ALLOW as designed
  INTERNET -> DATA TCP/5432: DENY
  Route association: verified isolated DATA table
  Firewall SG/NSG: scoped sources only
  Change approval and IaC diff: recorded

Outcome: PENDING authorized validation
~~~

**Lesson:** protecting cloud subnets must rely on **effective network state**, not names, descriptions, icons, or the feeling that "it uses a private IP." Guardrails must check multiple coordinated factors and ensure security posture does not degrade during migrations or failovers.

## 22. Troubleshooting: when public/private paths misbehave

| Symptom | Hypothesis | Evidence to collect |
|---|---|---|
| Public VM cannot reach Internet | Missing external IP, IGW/default route, outbound policy, DNS | NIC addresses, route table, SG/NSG, DNS |
| Public LB open yet backend returns 502/504 | Private backend unreachable, wrong port, TLS mismatch | LB target health, app logs, inbound rules |
| Private APP cannot call external API | NAT/firewall route, DNS, allowlist, or port exhaustion | Effective route, NAT logs, proxy/firewall logs |
| APP works in one AZ yet fails in another | Single-AZ egress gateway, different route association, SG mismatch | Per-AZ routes/targets, health and NAT status |
| Private subnet still receives Internet requests via app | Public LB/proxy forwards requests properly | LB and app logs; do not confuse with direct VM exposure |
| DATA unexpectedly has a public IP | Auto-assign/public NIC/LB association/config drift | Instance NIC, address inventory, and audit events |
| DATA rejects APP despite ALLOW rule | Missing return route, SG/NACL/NSG, DB listener/TLS | Flow logs, return route, DB health |
| GUEST/VPN unexpectedly reaches DATA | Peering/route propagation, overly broad firewall policy | Effective routes, source zone, policy |
| SG denies yet one path still works | Testing wrong resource, LB proxy, IPv6, or another policy | Exact destination ENI/resource, flow path |
| NACL blocks return traffic | Missing stateless ephemeral port rule | NACL direction, TCP handshake state |
| Azure VM outbound fails | Missing explicit outbound path or wrong UDR/firewall | NIC effective route, NAT Gateway association |
| GCP VM without external IP fails Internet | Missing Cloud NAT/PGA or firewall/route | VM NIC, Cloud NAT, route/firewall |
| Private endpoint resolves public IP | Misconfigured private DNS zone/link/records or split-view resolver | DNS from actual workload and endpoint metadata |
| Private endpoint IP right yet 403 | IAM/resource policy/service permission denies | Service logs, principal identity, endpoint policy |
| Private endpoint IP right yet timeout | NSG/SG/route, endpoint status, or stale DNS | Endpoint health, effective route, flow logs |
| IPv4 blocked yet IPv6 works off-policy | IPv6 `::/0`, public v6, or divergent rules | IPv6 routes, addresses, listeners, allow/deny |
| VPN app fails after route change | CIDR overlap, asymmetric path, or NAT collision | Route tables at both ends, VPN logs, flow path |
| Internet-facing service works yet IDS sees no traffic | Traffic bypasses inspection path or TLS un-decrypted | Effective route, WAF/flow logs, and TLS endpoint |
| Route table looks right yet test fails | Subnet uses different main association or wrong resource/namespace | Effective association, workload NIC, source/destination |
| Route failover completes yet app fails | DNS, certificate, database, firewall, or NAT egress IP changed | App SLO, dependency logs, LB and PKI state |

### 22.1. Layer-by-layer investigation workflow

1. **Identify the flow:** source/destination IPs, IPv4 vs. IPv6, protocol/port, subnet, VPC/VNet, region/AZ, and timestamp.
2. **Check endpoints:** does the VM/NIC have a public/external IP or private IP? Are service listeners and DNS accurate?
3. **Check effective routing:** actual route table attached to subnet/NIC, more-specific routes, default gateway, peering/transit.
4. **Check security controls:** SG, NACL, NSG, cloud firewall, proxy, workload firewall, and IAM/resource policies.
5. **Check return path and NAT:** stateful sessions, SNAT address, asymmetric routing, ephemeral ports.
6. **Check TLS/DNS and application:** certificates, authn/authz, HTTP/DB responses, endpoint dependencies.
7. **Compare positive/negative controls:** is the target service actually running, and is the test source in the right zone?
8. **Cross-check cloud telemetry:** flow logs, audit events, and config diffs over time.
9. **Remediate under change process:** review impact, canary, rollback; never open `0.0.0.0/0` as a "quick test."

### 22.2. One request timeout does not prove "private"

If a tester tries to reach a database and times out, that **only proves the specific attempt failed**. It could result from DNS, routing, firewalling, TLS, a stopped database, the wrong port, or testing from the wrong source. Confirming "Internet cannot reach DATA directly" requires proving **no unintended exposure path exists** via inventory, effective routes, security controls, and appropriate tests.

Conversely, if an Internet client gets HTTP 200 from a public API while the backend is private, that **may be completely correct** because the LB is designed to forward requests to the backend. The goal of a private subnet is to restrict **direct reachability and per-flow permissions**, not to render private applications unusable by external users.

## 23. Practice exercises

### Exercise 1 — Does an Internet gateway route mean completely public?

An EC2 instance sits in a subnet with route `0.0.0.0/0 → IGW`, yet the EC2 has only a private IPv4 and inbound SG has no open rules. Can we assert the EC2 receives direct IPv4 connections from the Internet?

*Suggested answer:* **No.** A route is one condition of the public-subnet pattern; it does not assign a public IPv4 or open security rules. You must check public IP mapping, return path, SG/NACL, listeners, and all connectivity paths.

### Exercise 2 — Does NAT permit inbound connections?

A private-subnet APP accesses an external API through a NAT gateway. Can an Internet client initiate a new TCP connection inward to APP through NAT like a public load balancer?

*Suggested answer:* **No**, under the standard outbound NAT gateway model. NAT allows APP-initiated connections and their return traffic; it does not provide a direct inbound listener. However, APP can still suffer **egress abuse** if allowed to call off-policy destinations.

### Exercise 3 — Private database yet public API

Browsers access a public API, which reads a private database and returns data. Has the DB become a direct Internet-facing endpoint?

*Suggested answer:* Not necessarily. Browsers traverse LB/API to DB. The DB needs no public IP; **API authorization, database permissions, and data protections** govern what data is returned. Do not conflate "data served via API" with "DB has direct inbound reachability."

### Exercise 4 — Isolated does not mean disconnected

A DATA subnet has no `0.0.0.0/0` route, yet APP can still connect on TCP/5432. Is the design contradictory?

*Suggested answer:* No. DATA can accept authorized internal traffic over local/private routes while lacking an Internet egress route. Verify that only approved APP sources are permitted and the database enforces proper authentication.

### Exercise 5 — Two clouds, same terminology

Why can you not directly apply the AWS rule "a public subnet has a default route to an IGW" to classify an Azure subnet?

*Suggested answer:* Azure uses VNets, system routes/UDRs, Public IPs, NSGs, NAT Gateways, and a default/explicit outbound model that differs from AWS. Inspect the resource's **effective routes/exposure** rather than treating AWS IGW semantics as the benchmark for Azure.

### Exercise 6 — IPv6 bypass

APP uses only IPv4 NAT and denies inbound IPv4 in its SG. Yet the subnet has global IPv6 addresses and `::/0` to an Internet gateway. Is there sufficient basis to claim APP has no direct Internet inbound?

*Suggested answer:* Not yet. Inspect IPv6 routes, addresses, SG/NSG/firewall rules, and listeners, including AAAA/DNS. In AWS, if only IPv6 outbound is desired, consider an **egress-only Internet gateway** where appropriate.

### Exercise 7 — Private endpoint and DNS

An application created a Private Endpoint to storage, yet workload DNS still returns a public IP. What might be wrong?

*Hint:* private DNS zone/link/records, split-horizon resolver, service name, or endpoint policy. Check **the actual IP the client connects to, effective routes, endpoint state, and TLS validation**; the existence of the resource does not guarantee traffic uses the private path.

### Exercise 8 — SG and NACL

An SG rule allows APP→DATA TCP/5432, yet DATA responses cannot return. Why check the NACL?

*Suggested answer:* in AWS, SGs are stateful whereas NACLs are stateless; a NACL may block return traffic or ephemeral ports. Also inspect return routes, firewall/NAT state, and the application.

### Exercise 9 — Hybrid VPN

ON-PREM `10.70.0.0/16` connects to a VPC housing APP/DATA. Can we assume every on-prem machine can call the private DB?

*Suggested answer:* No. Routes/VPN provide reachability potential only; firewall allowlists, DB auth, TLS, and trust/identity policies are still required. Check route propagation and DATA policies regarding partner subnets.

### Exercise 10 — Multi-AZ failover

APP runs in Zones A and B, yet all APP instances egress to the Internet through a NAT gateway in Zone A. What operational risks arise?

*Hint:* single-AZ dependency, cross-zone path/cost, and full outbound outage if NAT/AZ A fails. Evaluate platform-appropriate HA egress designs and test recovery at the application tier.

### Exercise 11 — More-specific route

An APP has `0.0.0.0/0 → NAT` and `10.50.8.0/24 → transit firewall`. Which route will packets destined for `10.50.8.20` take if both routes are valid in the same effective table?

*Suggested answer:* the more-specific `/24` route. Verify the **firewall path and return route**. A default NAT route does not override a more-specific route merely because it is "default."

### Exercise 12 — Public DB case

A DB has an SG opening TCP/5432 from the Internet, yet **has no public address or public LB path** and resides in an isolated subnet. Can we conclude the DB is actively exposed to the Internet?

*Suggested answer:* Insufficient evidence for direct Internet reachability because addressing/routing/exposure conditions are absent. However, the overly broad SG rule remains a **misconfiguration to fix**, especially if topology changes or VPN/peering exists. Verify all source zones and effective controls.

### Exercise 13 — Compromised private subnet

Suppose a private APP instance is compromised via a public API vulnerability. Why does the private DB still require network allowlists, IAM/DB permissions, TLS, and monitoring?

*Hint:* an attacker can leverage the **legitimate network permissions of APP** to move laterally. A private subnet limits direct public exposure yet cannot block malicious actions originating from an authorized workload.

### Exercise 14 — Evaluating a cloud design

Design a VPC/VNet with public WEB ingress, private APP, isolated DATA, a private endpoint to a secret store, and a VPN link to on-prem. Describe **one ALLOW flow and two DENY flows**, egress paths, IPv6 policy, and verification methods.

*Hint:* WEB LB→APP on the exact port; APP→DATA on the exact port; Internet→DATA DENY; ON-PREM→MGMT/DATA DENY by default; APP egress through firewall/NAT as needed; secret store via private endpoint + private DNS; measure routes, controls, logs, and test from exact zones.

## 24. Public/private subnet security checklist

- [ ] Maintain an **inventory of VPCs/VNets, subnet CIDRs, regions/AZs, IPv4/IPv6, and owners** per workload.
- [ ] Separate **public ingress, private application, isolated DATA, and management planes** by real trust boundaries.
- [ ] Inspect **public/external IP assignments** and public load balancer associations; never rely solely on subnet names.
- [ ] Read **effective route tables**, including main/implicit associations and more-specific routes.
- [ ] Direct Internet inbound is designed only for **approved entry points**.
- [ ] Private APP lacks public IPs when unneeded, yet has **controlled egress** for legitimate dependencies.
- [ ] DATA has no direct Internet path by policy; only approved sources/ports may reach the DB.
- [ ] Verify SGs/NSGs/firewalls/NACLs match the **stateful/stateless semantics** of each platform.
- [ ] Run **negative tests** for Internet→APP/DATA, PUBLIC→DATA, GUEST/VPN→DATA, and APP→MGMT unless approved.
- [ ] Run **positive tests** for LB→APP, APP→DATA, DNS/NTP/identity, and required service endpoints.
- [ ] Inspect IPv6 `::/0`, IPv6 SG/NSG/firewall rules, and AAAA DNS **independently of IPv4**.
- [ ] NAT/egress proxies enforce **destination policies, telemetry, capacity, and HA**, rather than defaulting to open Internet.
- [ ] Private endpoints enforce proper **private DNS, endpoint policies, IAM, and TLS validation**.
- [ ] VPN/peering/transit routes are reviewed; never blindly trust every network connected over private IPs.
- [ ] Route failover/multi-AZ/multi-region preserves **equivalent security enforcement** and valid return paths.
- [ ] TLS/PKI, authentication/authorization, secrets, and IAM are enforced on workloads, never delegated solely to subnets.
- [ ] Infrastructure as Code includes **reviews, change controls, drift detection, audit logs, and rollback**.
- [ ] Flow, firewall, NAT, DNS, LB, and application logs are collected per policy without leaking secrets.
- [ ] Assessment findings distinguish **direct public reachability**, **public API accessibility**, and **egress capability**.
- [ ] Never accept "timeout," "private IP," or "subnet named private" as sole proof of security.

**Conclusion:** public and private subnets are a way to **organize network paths and reduce access surface**, not a security certification badge. A sound architecture specifies **which resources have public ingress, which receive only from approved services, where outbound traffic is permitted, which routes and firewalls each packet traverses, and how every restriction is tested**. When subnet design is combined with segmentation, identity, TLS, DNS security, egress control, and monitoring, cloud defensive layers achieve true effectiveness.

### References

- [RFC 1918 — Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918): private IPv4 addresses and usage scope.
- [RFC 4632 — Classless Inter-domain Routing (CIDR)](https://www.rfc-editor.org/rfc/rfc4632): address prefixes and routing model.
- [RFC 4291 — IP Version 6 Addressing Architecture](https://www.rfc-editor.org/rfc/rfc4291): IPv6 address types and addressing.
- [AWS — VPC Subnets](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Subnets.html): subnets and VPC properties.
- [AWS — Internet Gateways](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html): Internet access and routes to IGWs.
- [AWS — NAT Gateways](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html): outbound connectivity for private workloads.
- [AWS — Security Groups](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html): stateful network controls.
- [AWS — Network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html): subnet-level stateless controls.
- [Microsoft Learn — Azure Virtual Network traffic routing](https://learn.microsoft.com/en-us/azure/virtual-network/virtual-networks-udr-overview): system routes, UDRs, and next hops.
- [Microsoft Learn — Azure NAT Gateway](https://learn.microsoft.com/en-us/azure/nat-gateway/nat-overview): explicit outbound connectivity.
- [Microsoft Learn — Azure Private Endpoints](https://learn.microsoft.com/en-us/azure/private-link/private-endpoint-overview): private IP connections and policies.
- [Google Cloud — VPC networks](https://cloud.google.com/vpc/docs/vpc): global VPCs and regional subnets.
- [Google Cloud — Cloud NAT overview](https://cloud.google.com/nat/docs/overview): egress NAT and usage scope.
- [Google Cloud — Private Google Access](https://cloud.google.com/vpc/docs/private-google-access): private access to supported Google APIs/services.
- [Google Cloud — VPC Firewall Rules](https://cloud.google.com/vpc/docs/firewalls): traffic controls and policies.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): segmentation and governance of network control points.
