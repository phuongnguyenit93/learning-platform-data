# Security Groups and Stateful Filtering in Cloud Network Security

## Learning objectives

After completing this lesson, you will be able to:

1. Explain **security groups**, **ingress**, **egress**, **stateful filtering**, **connection tracking**, and the boundary between network policy and application authentication.
2. Describe why reply traffic for an already-allowed connection can be accepted **without needing a corresponding reverse port-open rule**, and distinguish that from a new connection initiated in the opposite direction.
3. Design a traffic matrix across **Internet/edge, application, database, management, monitoring, DNS, and cloud services** following least privilege.
4. Distinguish **AWS EC2 security groups**, **Azure Network Security Groups (NSG)**, and **Google Cloud VPC firewall rules** regarding enforcement scope, allow/deny, priority order, and defaults—without treating all products as identical.
5. Compare stateful filtering with **stateless network ACLs**, routing tables, NAT, higher-level cloud firewalls, and application authorization.
6. Assess risks of **outbound allow-all, already-tracked connections, rule changes, IPv6, multi-NIC, load balancers, NAT, peering, VPN, and Kubernetes**, along with bypass paths.
7. Express policies as diagrams, matrices, and Infrastructure as Code (IaC), verify via telemetry/flow logs, investigate incidents, and practice an **offline Python lab generating zero network traffic**.

## 1. Why are security groups needed in the cloud?

An application running on cloud VMs typically handles multiple traffic directions:

- Internet users need to connect to HTTPS at the edge/load balancer.
- The edge needs to connect to the internal application port.
- The application needs to reach the database, DNS, NTP, or secrets management services.
- Monitoring needs to reach dedicated metrics endpoints.
- Admins need access via bastion, VPN, or ZTNA during authorized periods.
- All components may send reply traffic for connections that have been permitted.

If **every port is opened to every source** just to get the service running, a compromised application can easily pivot to databases, other hosts, or administrative channels. A cloud endpoint accidentally assigned a public IP could also be reached unexpectedly.

A **Security Group (SG)** is a traffic filtering mechanism at the resource/interface level or specific cloud scope, typically **stateful**: once an initiating flow is permitted, the system tracks corresponding state to permit legitimate reply traffic.

Within the `SECURITY_NETWORK_SECURITY` module, this lesson belongs to the **Cloud Network Security** chapter and connects with **segmentation, firewalls, VPNs, IDS/IPS, DNS security, network threat modeling, and cloud connectivity management**.

> **Principle:** A security group does not create a "secure network" merely by being attached to an instance. You must know **which new flows rules permit, how return paths are tracked, what policies exist at other layers, and whether actual connections traverse the enforcement point**.

### 1.1. Core terminology

| Term | Meaning in this lesson | Misconception to avoid |
|---|---|---|
| **Security group** | Rule set controlling inbound/outbound flows for resources attached to the policy | "SGs authenticate users automatically" |
| **Ingress / inbound** | Flow entering the resource/interface under evaluation | "Inbound on one server always means inbound for the entire VPC" |
| **Egress / outbound** | Flow leaving the resource/interface under evaluation | "Opening egress is only for responses" |
| **Stateful filtering** | Uses flow/session state information to process packets belonging to an already-allowed flow | "Any packet with the same IP is automatically valid" |
| **Connection tracking (conntrack)** | Mechanism recording flow/reply direction state per implementation rules | "Tracks infinitely with no timeouts" |
| **5-tuple** | Protocol, source IP/port, destination IP/port | "Source IP alone suffices to identify a connection" |
| **Ephemeral port** | Source port typically chosen temporarily by the client | "Servers must open all ephemeral ports inbound for every client" |
| **Stateless ACL** | Evaluates packets independently by direction and rules without session state | "ACLs auto-allow responses just like SGs" |
| **Default deny** | Flows lacking a matching allow rule are denied per policy layer mechanics | "Every cloud denies egress by default" |
| **Least privilege** | Permit only strictly needed sources, destinations, protocols, ports, and durations | "Open the entire subnet for operational ease" |
| **Route table** | Determines next hops/network paths | "Having a route means the firewall permits it" |
| **NAT** | Translates addresses/ports per gateway rules | "NAT itself is an authorization control" |

### 1.2. Security groups do not operate in isolation

```mermaid
flowchart LR
    U["Internet / remote client"] --> L["Public LB / edge"]
    L --> F["Edge policy / security group"]
    F --> A["Application ENI / NIC"]
    A --> G["App security group"]
    G --> D["Database network policy"]
    D --> DB["Private database"]
    A --> O["Monitoring / DNS / secrets"]
    M["Managed admin"] --> Z["VPN / ZTNA + bastion"]
    Z --> G
```

This is a logical diagram; **packets do not always traverse components in the exact order drawn**. A load balancer may be an L7 proxy, an L4 network load balancer, or a managed product with different data-path rules. When deploying, document **routes, NAT, SG/NSG/firewall, subnet ACLs, and specific listeners**.

## 2. What does stateful filtering actually do?

### 2.1. TCP example between app and database

Suppose:

```text
APP  192.0.2.20:49152 -> DB 198.51.100.30:5432 TCP

APP: client initiating connection
DB : server listening on TCP/5432
```

When policy allows **APP → DB TCP/5432**, the stateful mechanism may store flow metadata:

```text
Protocol: TCP
Forward:  192.0.2.20:49152 -> 198.51.100.30:5432
Reverse:  198.51.100.30:5432 -> 192.0.2.20:49152
State:    belongs to an accepted connection
Timer:    as defined by engine/implementation
```

Return packets from the DB to temporary source port **49152** are treated as part of the tracked connection, which is not equivalent to allowing the DB to **initiate arbitrary new connections** to any port on APP.

### 2.2. Initiating flow and reply flow

```mermaid
sequenceDiagram
    participant A as APP 192.0.2.20
    participant SG as Stateful security controls
    participant D as DB 198.51.100.30:5432
    A->>SG: TCP SYN 49152 -> 5432
    Note over SG: Checks APP egress / DB ingress per product
    SG->>D: Permits initiating packet
    D->>SG: TCP SYN-ACK 5432 -> 49152
    Note over SG: Matches state of permitted flow
    SG->>A: Permits valid response
    A->>D: ACK + application data
    D->>A: Response data in same session
```

This diagram illustrates **policy reasoning**, not a single conntrack table spanning every firewall along the path. In reality, **multiple independent stateful devices** may exist, each maintaining its own state tracking or connection matching.

### 2.3. A new connection in the reverse direction still needs a rule

Compare two packets:

```text
A. DB 198.51.100.30:5432 -> APP 192.0.2.20:49152
   Belongs to response of the already-allowed APP -> DB session.

B. DB 198.51.100.30:55000 -> APP 192.0.2.20:7000
   New TCP connection from DB -> APP, not the response in A.
```

**Stateful** does not mean rule `APP → DB:5432` permits B. B must pass policy evaluation for **new flows** and will be blocked without matching permission.

### 2.4. UDP and ICMP also require state-aware thinking

TCP has flags and explicit connection setup/teardown; UDP has no transport handshake, so many stateful filters rely on **5-tuple, reply direction, and idle timeout** to recognize packets belonging to an active exchange.

A DNS UDP/53 query can receive its response without opening all inbound UDP. However, UDP state entries do not live forever; **timeouts and reply matching vary by product**.

ICMP/ICMPv6 includes error/feedback messages tied to other traffic; never assume all ICMP is "new and blocked" or that all ICMP is auto-opened. Check engine documentation for **related traffic** and messages required for Path MTU Discovery/Neighbor Discovery.

## 3. Connection state: 5-tuples, lifetimes, and rule changes

### 3.1. State tables are optimizations with security semantics

An engine may store:

| Field | Example | Meaning |
|---|---|---|
| Protocol | TCP | Distinguishes TCP/UDP/ICMP |
| Source IP/port | `192.0.2.20:49152` | Initiating endpoint |
| Destination IP/port | `198.51.100.30:5432` | Target endpoint |
| Reverse flow key | `198.51.100.30:5432 → 192.0.2.20:49152` | Supports response matching |
| State/phase | Established/tracked | Evaluated by engine |
| Created/last_seen | UTC timestamp | Idle timeout and correlation |
| Policy/context | SG/firewall/zone/ENI ID | Aids debugging and auditing |

This table is **conceptual**, not an AWS/Azure/GCP log schema. Some providers export only **aggregated flow logs** without exposing raw conntrack tables.

### 3.2. Idle timeouts and resource limits

Factors that can drop an active connection:

- The flow stays idle too long and **state times out**.
- A load balancer/NAT gateway/firewall has a shorter timeout than the application.
- The stateful engine hits tracking capacity limits or faults.
- Backend or client closes the connection.
- Routing/HA failover causes forward and return paths to miss the same tracking context.
- Rule edits or network interface/instance changes impact state depending on product behavior.

**There is no single universal timeout** across every SG, protocol, and cloud. Check provider documentation and observed metrics for connection tracking by interface type, platform, and workload.

### 3.3. Changing rules while sessions already exist

A critical question:

> If an allow rule is deleted at 10:00, will a TCP connection permitted since 09:50 drop immediately or keep running?

**You cannot assert one uniform behavior across all cloud firewalls.** Many stateful engines allow packets of already-tracked connections to continue under existing state, at least under certain conditions; however, rule-change behavior, tracked vs. untracked flows, session timeouts, and HA depend on the product.

For **emergency access revocation**:

1. Apply deny/remove allow rules at the right scope.
2. Verify **new connections** cannot open.
3. Evaluate **open existing connections** and provider conntrack behavior.
4. Where needed, terminate sessions at the **application, gateway, target service, or network controls** capable of cutting active sessions.
5. Check logs/flows, ensuring no collateral outage occurs.

**Do not treat rule deletion as sole proof that all existing sessions terminated.**

### 3.4. Connection tracking exceptions

Some products—notably AWS EC2 SGs under certain broad rule configurations—distinguish **tracked and untracked flows** and apply exceptions for managed infrastructure services. Never assume **every flow is tracked identically** simply from the label "stateful."

In practice, check the provider's **connection tracking allowances, limits, metrics, timeout configurability, and ENI/NAT/LB exceptions** before tuning critical policies.

## 4. Security groups and stateless network ACLs differ

### 4.1. Stateless rules must account for both directions

With a **stateless network ACL**, every packet is matched against directional rules **without relying on accepted session state**.

For example, APP initiating to DB TCP/5432:

- Outbound APP subnet → DB subnet TCP destination 5432 must be permitted.
- Inbound DB subnet → APP subnet TCP destination **APP's ephemeral port** must be permitted for replies, if an ACL inspects at that boundary.
- The DB subnet side also requires matching inbound/outbound rules.
- Ephemeral ports and NAT mappings depend on OS/client and infrastructure.

**Opening ephemeral ports for responses in a stateless ACL is not equivalent to opening all inbound flows in a stateful SG**, because enforcement points differ.

### 4.2. General comparison

| Characteristic | Stateful SG/NSG/firewall | Stateless ACL |
|---|---|---|
| Replies for an allowed flow | Can be accepted via state | Requires explicit rule matching reply packet direction |
| New flow in reverse direction | Must satisfy separate policy | Must satisfy directional rule |
| Attachment target | Cloud-dependent: ENI/NIC/instance/VM | Typically subnet/boundary or device |
| Order/deny | **Product-dependent**, not uniform | Often ordered/numbered or prioritized explicitly |
| Broad rules | May trigger tracked/untracked nuances | Each packet matches rules at boundary |
| Operations | Easier to express app flows | Requires designing request and return paths |
| Limitations | State table, idle timeout, session behavior | Managing reverse rules and ephemeral ports |
| Defense role | Workload/service-level segmentation | Subnet boundary or defense-in-depth layer |

**Important:** In AWS, **EC2 security groups are stateful and allow-only**, whereas **VPC network ACLs are stateless with allow/deny and rule numbers**. Azure NSGs and Google Cloud firewalls have their **own rule/priority semantics**; do not project AWS NACL properties onto Azure NSGs.

### 4.3. Two layers may both need to accept traffic

Suppose in AWS:

```text
APP ENI SG egress: allow DB SG TCP/5432
DB ENI SG ingress: allow APP SG TCP/5432

Subnet NACL (if customized):
  APP subnet outbound -> DB:5432
  APP subnet inbound  <- DB reply ephemeral port
  DB subnet inbound   <- APP:5432
  DB subnet outbound  -> APP reply ephemeral port
```

This logical model highlights **two independent policy layers**. Actual NACL rules match protocol/port/CIDR and direction on the **subnet boundary**, not SG references. Verify the real path; intra-subnet traffic does not traverse NACL subnet-boundary checks the same way cross-subnet traffic does.

## 5. Enforcement scope: which cloud applies rules where?

### 5.1. Overview across providers

| Platform | Mechanism name | Typical attachment unit | Typical rule model |
|---|---|---|---|
| **AWS** | EC2 Security Group | Elastic Network Interface (ENI), used by instances and supported resources | **Stateful, allow-only**; multiple SGs combine via effective allow |
| **Microsoft Azure** | Network Security Group (NSG) | Subnet and/or VM NIC, depending on design | **Stateful**, allow/deny by priority; includes default rules |
| **Google Cloud** | VPC firewall rules / network firewall policies | VM interfaces/target instances per VPC and policy scope | **Stateful**, allow/deny, priority, and policy tiers |
| **Kubernetes/CNI** | NetworkPolicy or other network controls | Pods/workloads and cluster data plane per CNI | Not identical to cloud SGs; semantics depend on controller/CNI |

This is a **conceptual model**. Providers may offer org-level firewall policies, load balancers, workload/endpoint controls, Kubernetes integrations, or managed services that do not use a single common SG construct. Read documentation for the **exact service and version** before deploying.

### 5.2. A single VM faces multiple policy layers

```text
Client
   |
Cloud edge / DDoS / WAF / Load balancer (if present)
   |
VPC/VNet route / NAT / network firewall
   |
Subnet policy / network ACL / NSG (provider-dependent)
   |
NIC/ENI security group / VPC firewall enforcement
   |
Host firewall + operating system
   |
Application listener + identity authorization
```

This diagram lists **layers to inspect**, without guaranteeing identical packet-processing order across all clouds. Some managed LBs take distinct network paths; some policies exempt special traffic. Verify using flow logs, route analysis, packet/host logs, and service documentation.

## 6. AWS EC2 Security Groups

### 6.1. Core semantics

For standard EC2 SGs:

- SGs attach to **ENIs**; a resource may attach multiple SGs within platform limits.
- Rules are **allow-only**, with no explicit deny in EC2 SGs.
- Rules do not use priority ordering among themselves.
- When multiple SGs attach to one ENI, **the effective allow set is the union of matching rules**; a restrictive SG cannot override a broad allow in another SG.
- Unmatched inbound results in **new flows being blocked**.
- Default outbound state depends on **SG type, creation method, and IaC tooling**, so check **effective egress**; many new SGs start with allow-all outbound.
- Return traffic for permitted connections behaves statefully, subject to AWS connection tracking exceptions and conditions.

**Do not attach an SG to a subnet the way an AWS NACL attaches.** SGs and NACLs have distinct scopes and semantics.

### 6.2. Referencing security groups instead of CIDRs

Example rules:

```text
APP SG inbound:
  TCP/8443 from EDGE SG

DB SG inbound:
  TCP/5432 from APP SG

APP SG outbound:
  TCP/5432 to DB SG
```

SG references identify **related ENI groups** without maintaining shifting app IP lists. Still:

- SG reference support differs across **same VPC, peering, transit gateway, and rule types/conditions**; never assume references work across every network topology.
- An SG reference **is not user/service-account authentication** and cannot stop arbitrary traffic from a compromised instance inside that group.
- Routes to the destination, appropriate gateways/outbound SGs, and Layer 7 protections are still needed.
- Referencing another SG **does not merge the referenced SG's rules** into your policy; it acts purely as a source/destination selector per provider mechanics.

### 6.3. Empty inbound and broad outbound

An SG on a private database might open zero Internet ingress, yet if `0.0.0.0/0` and `::/0` egress remain open, a compromised app can try reaching any destination permitted by routing.

**Never conclude "DB has no public IP so egress is safe."** With a NAT gateway, transit route, VPN, or VPC endpoint, traffic can reach unintended destinations. Define **valid destinations** and apply egress filtering at appropriate layers.

Additionally, **special infrastructure services** (such as VPC DNS resolvers, metadata, or managed infrastructure paths) may have SG exemptions or distinct controls. Never rely on SG rules alone to "block all DNS/metadata" without verifying AWS support.

### 6.4. Attaching multiple SGs does not tighten via deny override

Suppose an ENI has:

```text
SG-PROD: ingress TCP/8443 only from EDGE SG
SG-DEBUG: ingress TCP/8443 from 0.0.0.0/0
```

Effective policy **still allows the broad source** via SG-DEBUG if the rest of the path holds. There is no "SG-PROD deny" to override SG-DEBUG.

Therefore, when investigating exposure:

- List **all attached SGs** on the ENI and their rules.
- Inspect IPv4/IPv6 CIDRs and referenced SGs on every rule.
- Monitor SG attachment changes and IAM permissions allowing SG edits.
- Never inspect only a single SG named "production-hardened."

## 7. Azure Network Security Groups

### 7.1. Stateful yet supports priorities and explicit deny

Azure NSGs typically include:

- **Inbound and outbound security rules**, with source/destination, port/protocol, and `Allow` or `Deny` action.
- **Priorities** per product rules; lower-number/higher-priority rules evaluate in order.
- **Default security rules**, including allows for intra-VNet traffic, Azure Load Balancer, outbound per design, and a trailing deny.
- NSGs can attach to **subnets and NICs**; when both exist, traffic must satisfy applicable controls along the path.
- **Stateful flow records/connection handling** for permitted flows; changing a rule does not necessarily terminate all existing sessions immediately.

Do not transfer AWS's "SG is allow-only" assumption to Azure NSGs; **Azure has explicit deny and priorities**. Furthermore, **default NSG rules can permit broader intra-VNet traffic than expected**, so inspect effective rules rather than custom rules alone.

### 7.2. Effective outcome when subnet + NIC NSGs coexist

Suppose:

```text
Subnet NSG:
  Allow APP subnet -> DB TCP/5432
  Deny other DB ingress

DB NIC NSG:
  Allow APP subnet -> DB TCP/5432
  Deny other DB ingress
```

For a flow to reach the DB, check **routes** and all **applicable NSG rules**. If either layer denies, an allow at the other layer **does not override the deny**.

Conversely, when custom rules do not match, **default rules** remain active. A default `DenyAllInBound` rule does not mean intra-VNet traffic is denied if a higher-priority default allow applies. Inspect **effective security rules** and relevant virtual network/service tags.

### 7.3. Service tags and Application Security Groups

**Service tags** represent platform-managed service/infrastructure IP ranges per specification. **Application Security Groups (ASGs)** group NICs by application role for use in rules.

Cautions:

- A service tag does not mean "every API inside that service is trusted."
- ASG/NSG grouping does not replace user identity and application authorization.
- An `AllowVirtualNetworkInBound` rule can be overly broad if a VNet hosts multiple workloads/tiers.
- Rule priorities, source/destination service tags, IPv6, and subnet/NIC associations must be checked using effective-rule tools.

## 8. Google Cloud VPC firewall rules

### 8.1. Core semantics

In Google Cloud, firewall rules and network firewall policies typically include:

- **Ingress/egress direction**, allow/deny, priority, and target sets.
- **Stateful** behavior: return traffic for a permitted connection is normally handled as related return traffic per provider mechanics.
- **Implied ingress deny** and **implied egress allow** in the basic VPC network model, unless higher-priority rules/policies alter the outcome.
- Rules may target **network tags, service accounts, or policy-supported selectors**, alongside IP ranges/protocols/ports.
- **Hierarchical firewall policies, global/regional network firewall policies**, and evaluation/scope precedence differing from standalone VPC firewall rules may apply.

Do not assume a VPC rule's priority can override **every** organization/folder-level hierarchical policy. Review evaluation order and delegation behavior in documentation for the exact firewall policy type in use.

### 8.2. Allow and deny rules do not merely stack additively

Example:

```text
GCP ingress allow TCP/8443 from edge subnet to app targets.
GCP ingress deny TCP/8443 from unapproved zone.
```

The outcome depends on **priority, target matching, source selectors, and policy tier**. Do not apply AWS SG union-of-allows thinking to interpret a prioritized GCP deny rule.

### 8.3. Tags and service accounts are selectors, not app authorization

A VM targeted by network tag `app-prod` can still run malicious code if compromised. A firewall allowing traffic based on a tag/service account **does not replace app checks on users, requests, roles, and authorized data**.

Protect IAM permissions to alter network tags, service account assignments, and firewall rules. **A principal able to swap tags/SAs or policies** can change which VMs receive a rule without ever changing a port.

## 9. Comparison table: do not equate the three clouds

| Aspect | AWS EC2 SG | Azure NSG | Google Cloud VPC firewall |
|---|---|---|---|
| Stateful mechanism | Yes, with connection tracking exceptions | Yes, with NSG flow handling | Yes, with VPC firewall state tracking |
| Allow/deny rules | **Allow-only** | **Allow and deny** | **Allow and deny** |
| Rule priority/order | No deny-override ordering | Has **priority** | Has **priority** and multiple policy tiers |
| Typical attachment | **ENI** | **NIC/subnet** | **VMs/network interfaces/targets** per policy |
| Multiple rules/groups | Union of allows across attached SGs | Effective rules via association/priority | Effective policies/priorities/target matching |
| Default open egress | Many new SGs start allow-all outbound; check tooling | Default rules may allow outbound | Implied egress allow in base VPC model |
| Separate subnet isolation | Independent stateless NACL | NSG can attach to subnet | VPC/firewall policy scope; subnets are not SGs |
| Source/dest grouping | CIDRs, SG references, supported selectors | CIDRs, service tags, ASGs as supported | CIDRs, network tags/SAs, and policy selectors |
| Control IAM | EC2 SG/IAM APIs | Azure RBAC/Policy and NSG APIs | IAM firewall policy/tag/SA permissions |
| Testing | SG effective rules + Flow Logs/Reachability Analyzer | Effective NSG rules + Network Watcher/flow diagnostics | Firewall Rules Logging + Connectivity Tests/flow logs |

**Diagnostic service names and logging features can change over time or by resource type.** In live deployments, verify current provider documentation and enabled tools; this table teaches the models without guaranteeing identical availability across every subscription/region.

## 10. Designing a three-tier access matrix

Suppose an order-management application runs inside a VPC/VNet with:

```text
Internet clients
    |
Public HTTPS Load Balancer
    |
EDGE zone / WAF
    |
APP zone (private application)
    |
DB zone (private database)

Admin -> VPN/ZTNA -> Bastion -> MGMT zone
APP -> DNS / NTP / approved cloud service endpoints
Monitoring -> metrics endpoints per policy
```

### 10.1. Illustrative resources

Using **documentation address blocks**:

| Component | Example address | Port/function |
|---|---|---|
| Public edge | `203.0.113.10` | TCP/443 |
| APP instance | `192.0.2.20` | TCP/8443 |
| DB instance | `198.51.100.30` | TCP/5432 |
| Bastion | `198.51.100.40` | TCP/443 via management gateway |
| App admin interface | `192.0.2.21` | TCP/9443, from bastion only |
| Internal metrics | `192.0.2.22` | TCP/9100, monitoring only |
| DNS resolver | `203.0.113.53` | UDP/TCP 53 if architecture requires |

These **are not IPs usable directly in production**; `203.0.113.0/24`, `192.0.2.0/24`, and `198.51.100.0/24` are documentation ranges. Real systems must use proper IPAM, routing, DNS, provider endpoints, and security zones.

### 10.2. Permitted flow matrix

| Source | Destination | Protocol/port | Initiation direction | Expectation |
|---|---|---|---|---|
| Internet | Public LB | TCP/443 | Client → LB | Allow at public listener + TLS/app security |
| LB/EDGE | APP | TCP/8443 | Edge → APP | Allow scoped to LB identity/source |
| APP | DB | TCP/5432 | APP → DB | Allow exact APP group to DB |
| APP | Approved DNS | UDP/TCP 53 | APP → resolver | Allow per DNS policy |
| APP | Approved cloud API | HTTPS/443 | APP → service endpoint | Allow exact target/service identity |
| Monitoring | Metrics | TCP/9100 | Collector → instance | Allow monitoring source/role |
| Authorized admin | Bastion | HTTPS/443 | Admin → bastion | Allow post-IdP/MFA/ZTNA |
| Bastion | Admin API | TCP/9443 | Bastion → management | Allow JIT/role and TLS validation |
| DB | APP arbitrary port | Any new connection | DB → APP | **Deny** |
| Internet | APP private | Any | Client → APP | **Deny** |
| Guest/contractor | DB/MGMT | Any | Unauthorized | **Deny** |
| APP | Internet any target | Any | APP → Internet | **Deny by default per target policy** |

### 10.3. Return traffic is not a rule for new connections

For APP → DB TCP/5432, the DB → APP reply is permitted by the stateful engine **within that tracked state**, assuming no stateless firewall layer blocks it.

However:

- **APP → DB:** verify both APP egress and DB ingress when resources carry respective SGs/NSGs.
- **DB → APP reply:** stateful mechanics may accept it without a dedicated allow rule targeting the ephemeral port.
- **DB → APP new connection:** must still satisfy DB outbound and APP inbound if policy intends to allow it.
- **Application authorization:** even when TCP passes, the DB must still authenticate account/service credentials and enforce permissions.

## 11. Ingress/egress: direction depends on the interface's perspective

### 11.1. The same flow can be inbound at one point and outbound at another

```text
Client -> LB -> APP -> DB

Client -> LB: inbound at LB
LB -> APP : outbound at LB, inbound at APP
APP -> DB : outbound at APP, inbound at DB
DB -> APP : response of APP -> DB (state-tracked)
APP -> LB : response of LB -> APP (corresponding state)
```

There is no single `ingress` or `egress` label for the entire path; **each resource has its own perspective**. For example, a packet traveling from APP through a transit gateway may be evaluated at the APP ENI, subnet ACL, transit controls, and central firewall depending on architecture.

### 11.2. Load balancers can change source identity

With an L7 reverse proxy, APP typically sees a TCP connection **from the LB/proxy**, rather than a direct TCP socket from the Internet user. An L4 passthrough LB or preserved-client-IP mode behaves differently.

Therefore, never write `APP ingress from Internet` just to "make the LB work" when you can **allow the exact LB security group/health probe source** or provider-supported network identity. Determine actual **source IPs, source SGs, SNAT, and health-check paths**.

### 11.3. Return paths and routing

A stateful filter does not create routes. If the DB response travels a different path lacking matching session state, or routes/ACLs/NAT diverge, traffic can still fail.

Specifically inspect:

- Multi-NIC hosts and distinct routing tables.
- NAT gateways, transit gateways, network virtual appliances (NVAs).
- VPN/Direct Connect/ExpressRoute/Cloud Interconnect.
- Cross-VPC/VNet peering, private links, and route propagation.
- High availability/failover with state synchronization or asymmetric paths.
- Independent IPv4 and IPv6 routes/security rules.

## 12. Egress filtering and controlling data exfiltration

### 12.1. Outbound allow-all is a risky decision

An internal-only application workload rarely needs to connect to **every IP and port on the Internet**. If egress is wide open, an intruder can abuse the workload to:

- Download payloads or connect to command-and-control servers.
- Send data to unapproved endpoints.
- Scan or reach internal systems via existing routes.
- Call cloud APIs when credentials/IAM are also over-privileged.
- Tunnel DNS/HTTPS through channels outside expected monitoring.

**SGs are a network surface-reduction layer**, not a complete Data Loss Prevention system. For FQDN/URL-based policies, add **egress proxies, domain-capable cloud firewalls, DNS security, or application controls** as appropriate.

### 12.2. DNS, HTTPS, and special cloud services

Legitimate egress needs may include:

- Recursive DNS resolvers and private DNS zones.
- NTP/time sync.
- VPC endpoints/private endpoints to secrets, storage, logs, and package registries.
- OCSP/CRL or CA chain distribution when TLS validation requires them.
- Container image registries, artifact repositories, telemetry collectors.
- Service control planes needed for identity/workloads/clusters.

A rule allowing `TCP/443 to 0.0.0.0/0` **does not distinguish specific websites/services**, because millions of endpoints speak HTTPS/443. Conversely, blocking all outbound 443 can break secret, certificate, or telemetry retrieval.

### 12.3. Do not assume SGs control every traffic type

Cloud providers may handle certain paths to **VPC resolvers, metadata, DHCP, time sync, or management infrastructure** through special mechanisms. Such targets require **IMDS hardening, IAM, VPC endpoint policies, DNS firewall/resolver policies, host firewalls, and proxies** per service.

Before claiming "SG egress deny prevents all network egress," check **official provider exceptions** and live traffic.

## 13. IPv6: do not overlook half of the security boundary

### 13.1. IPv6 allows connectivity without NAT44

An instance with a global IPv6 address and a route to the Internet can be reachable over IPv6 if a listener and policy permit it. Tightening or blocking IPv4 rules does not ensure equivalent IPv6 protection.

Example:

```text
IPv4 ingress APP: only 192.0.2.0/26 TCP/8443
IPv6 ingress APP: ::/0 TCP/8443
```

Even with strict IPv4, the IPv6 rule above can expose APP broadly if IPv6 is reachable and other layers allow it. Inspect **IPv6 CIDRs, default routes, egress-only Internet gateways (if used), firewalls/SGs, and host listeners**.

### 13.2. ICMPv6 and network functionality

Do not block all ICMPv6 to "harden" a cloud network. ICMPv6 messages are essential for **Neighbor Discovery, Router Advertisements (per architecture), and Path MTU Discovery**; the cloud fabric may handle portions uniquely.

Build policies by **message type, valid source, function, and provider documentation**, rather than blanket-denying ICMPv6 and causing hard-to-trace connectivity failures.

### 13.3. Dual-stack acceptance tests

- Authorized access succeeds over both IPv4 and IPv6 as intended.
- Unauthorized Internet sources cannot reach private APP/DB over either IP family.
- No unapproved `::/0` rules exist.
- Is software listening on `0.0.0.0` or `::`? Dual-stack socket behavior varies by OS.
- Which endpoints do DNS A and AAAA records point to; were any edges/regions missed?
- Monitoring and flow logs cover IPv6 rather than inspecting IPv4 rejected flows alone.

## 14. Rule scope: CIDRs, source groups, and service identities

### 14.1. Define sources as narrowly as possible

Instead of:

```text
DB ingress TCP/5432: 0.0.0.0/0
```

Define:

```text
DB ingress TCP/5432: only approved APP workloads
APP ingress TCP/8443: only identified EDGE/LB
MGMT ingress TCP/9443: only bastion or admin access gateway
```

Implement via **SG references, ASGs, network tags, service-account selectors, or specific IP ranges** per cloud; do not force one selector type across all products.

### 14.2. Dynamic groups help operations yet are not Zero Trust

If 500 app instances rotate IPs via autoscaling, a rule using a **workload group** avoids stale static IP lists. However:

- IAM permissions to **assign tags/SGs/ASGs/service accounts** must be protected.
- If a workload is misassigned to a trusted group, network access expands.
- A compromised app instance still belongs to the permitted group.
- The application layer must still verify **mTLS/workload identity, user authorization, and data access**.

### 14.3. Never select groups by the label "internal"

A security group named `trusted-internal` carries no automatic security semantics. Record **owner, resource scope, purpose, allowed ports, policy version, and review date**. Never infer safety from a label.

## 15. Multi-tenant, multi-account, multi-VPC, and hybrid cloud

### 15.1. SGs do not span every type of link

An application may rely on:

- VPC peering or shared VPCs.
- Transit gateways/hub-and-spoke VNets.
- Site-to-site VPNs, leased lines, or dedicated cloud interconnects.
- PrivateLink/private endpoints.
- Managed service endpoints or proxy meshes.

Each link carries **specific limits on SG references/identity, routing, NAT, and firewalls**. A source rule in one SG does not automatically work across accounts, regions, peered networks, or arbitrary gateways.

### 15.2. Policy layers protecting multi-account environments

```mermaid
flowchart TB
    ORG["Organization / tenant policies"] --> H["Hub / transit security"]
    H --> V1["Application VPC/VNet"]
    H --> V2["Shared services network"]
    H --> V3["Management network"]
    V1 --> SG["Workload SG/NSG/firewall"]
    SG --> APP["Application service"]
    SG --> DB["Database service"]
    V3 --> BA["Bastion/PAM"]
```

Do not let VPC peering/route propagation inadvertently create a path to DB or management while application-tier SGs remain overly broad. Enforce **per-resource scoping** based on **real post-NAT/proxy sources**.

### 15.3. Cross-account or shared services

Every shared service should maintain:

- An inventory of approved **consumer identities/network sources**.
- Allowed ports/protocols and application authentication methods.
- Account ownership, IAM controls, and revocation procedures.
- Flow logs/network telemetry capable of cross-account correlation.
- Exception expirations and review policies.
- Incident playbooks if a consumer account is compromised.

**Placing an app in a private subnet is insufficient** if VPNs/transit/shared services let numerous sources reach it and SGs are permissive.

## 16. Load balancers, health checks, and managed services

### 16.1. LB security groups are not backend SGs

A cloud load balancer typically involves:

- A public TCP/443 listener, TLS termination, and WAF.
- Separate security controls for **frontend** and **backend**.
- Health checks targeting backends on ports/paths potentially distinct from user traffic.
- Provider-managed source addresses or service-referencable security groups.
- SNAT or preserved client IP behavior depending on LB type and target mode.

Example:

```text
Internet → public LB TCP/443
LB      → APP TCP/8443
LB      → APP health TCP/8443 or /health
APP     → LB response (tracked)
```

When APP should accept requests only from the LB, `APP ingress 8443 from 0.0.0.0/0` is far too broad. Neither should you **guess** health-checker IP ranges. Depending on provider/product, allow the LB SG, designated subnets/source ranges, or supported mechanisms. Check documentation for the **exact LB type, target type, and preserve-client-IP mode**.

### 16.2. Proxy responses differ from original Internet connection responses

With an L7 proxy, there are **two independent connections**:

```text
Connection #1: Client :random -> LB :443
Connection #2: LB :random     -> APP :8443
```

Stateful filtering evaluates each connection at its respective boundary. The reply `APP → LB` is the **response for #2**, not directly the response for #1.

Do not assume the source IP APP sees is the end user's IP. Headers like `X-Forwarded-For`/`Forwarded` may be added by LBs/proxies for logging/app logic, yet **are not IP-header source addresses** and are unsafe if clients can spoof them. Trust headers only from authenticated, controlled proxy hops.

### 16.3. Managed databases, storage, and private endpoints

RDS/managed SQL/private databases may use dedicated network controls and resource-level access policies. For APP to reach the DB, verify:

1. Does APP have a route to the private endpoint?
2. Does APP egress allow the exact service/port?
3. Does DB ingress allow APP's network source/identity?
4. Does the database have the right listener and TLS?
5. Do database **user/application credentials** hold proper permissions?
6. Does the private DNS zone return the intended endpoint?
7. Do endpoint services/cloud IAM require extra authentication?

A successful TCP/5432 handshake **does not prove** the app account can read every table. Conversely, an expired DB certificate failure must never be "fixed" by widening an SG.

## 17. Kubernetes, containers, and security groups

### 17.1. Cloud SGs and Kubernetes NetworkPolicy are not the same

A Kubernetes workload may be governed by:

- **VM/node/ENI** SGs/NSGs/firewalls.
- **Pod-level** security controls where supported by the provider/CNI.
- Kubernetes **NetworkPolicy** (if actually enforced by the CNI).
- Service mesh mTLS/authorization policies.
- Ingress/Gateway API or LoadBalancer Services.
- Host firewalls and application authorization.

A node rule opening `TCP/30000-32767` for NodePort can expose an unintended path depending on Service config, cloud integration, and routing. Never treat default NodePort ranges as immutable assumptions; ranges are configurable.

### 17.2. Tricky case: a pod with two ingress paths

```text
External LB -> Service -> Pod:8080
Internal Pod -> PodIP:8080
```

If you harden only the **public load balancer's SG**, other pods inside the cluster can still hit the service/pod directly depending on network policy. If you configure only NetworkPolicy, traffic from nodes/`hostNetwork` or CNI edge cases may bypass pod-to-pod rules.

Determine:

- Does the **CNI** enforce ingress/egress NetworkPolicy?
- Which pods does the policy select via label selectors?
- Is **DNS egress** to cluster DNS permitted?
- Do Node IPs/Pod IPs and SNAT alter the source IP seen by SGs?
- Can LB health probes/ingress controllers still reach targets?
- Which interfaces actually attach pod SGs (if supported)?
- Are there cross-namespace, cross-cluster, or multi-region paths?

### 17.3. Illustrative NetworkPolicy does not replace cloud SGs

```yaml
# LAB EXAMPLE: requires a CNI that enforces NetworkPolicy.
# Illustrates pod selection and application ingress port only.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: app-restricted-ingress
  namespace: lab
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: ingress-gateway
      ports:
        - protocol: TCP
          port: 8443
```

**Limitation:** `podSelector` under `from` here matches pods **in the same namespace** under Kubernetes semantics. If the ingress gateway sits in another namespace, a combined namespace selector is required; never copy the example and assume a cross-namespace gateway is allowed. Add egress policies, DNS allowances, cloud SGs, and network paths per actual architecture.

### 17.4. Service meshes do not eliminate network filtering

Properly deployed mTLS verifies workload/service identity, yet does not prevent a pod from making TCP contact with arbitrary addresses. Network segmentation **reduces attack surface ahead of the app layer**, while service mesh/app policies enforce **identity/request-level authorization**.

**Defense in depth** ensures that if one layer fails or a certificate leaks, the entire production network does not lie open.

## 18. IaC for AWS SGs: expressing policy via controlled changes

### 18.1. Role-based Terraform example

The following resources are **illustrative snippets** requiring existing VPC and referenced SGs, aligned with Terraform AWS provider/version, ownership, and review pipelines.

```hcl
# LAB ILLUSTRATION: aws_vpc.lab, aws_security_group.edge
# and aws_security_group.db are assumed pre-managed dependencies.

resource "aws_security_group" "app" {
  name        = "app-sg-lab"
  description = "Network policy for application layer"
  vpc_id      = aws_vpc.lab.id

  tags = {
    Service = "order-api"
    Owner   = "network-security"
  }
}

# EDGE -> APP, TCP/8443 only
resource "aws_vpc_security_group_ingress_rule" "app_from_edge" {
  security_group_id            = aws_security_group.app.id
  referenced_security_group_id = aws_security_group.edge.id
  ip_protocol                  = "tcp"
  from_port                    = 8443
  to_port                      = 8443
  description                  = "Only approved edge to app"
}

# APP -> DB, TCP/5432 only
resource "aws_vpc_security_group_egress_rule" "app_to_db" {
  security_group_id            = aws_security_group.app.id
  referenced_security_group_id = aws_security_group.db.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "Application to database"
}

# DB ingress from APP only.
resource "aws_vpc_security_group_ingress_rule" "db_from_app" {
  security_group_id            = aws_security_group.db.id
  referenced_security_group_id = aws_security_group.app.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "Database only from app"
}
```

**Watch out for default egress:** Terraform/providers and new SGs may create or manage **default allow-all outbound** differently depending on resource syntax and lifecycle. Do not assume that having one egress rule here proves effective egress is restricted. Inspect the **Terraform plan, AWS effective SG rules, and any other SGs attached to the same ENI**, and manage rules consistently per provider version.

Production also requires minimal rules for DNS, telemetry, secrets, and runtime dependencies if applicable. Avoid implicitly opening all 443 destinations as a quick fix.

### 18.2. Why reading Terraform files alone is insufficient

- An admin could add an SG rule manually via console/API.
- Another SG outside the inspected module could be attached to the ENI.
- Another account/shared service may own related rules/routes.
- IaC state can drift or be imported inaccurately.
- CIDR-based rules widen whenever VPCs/subnets change.
- Cloud services may manage **ENIs/security controls** outside this IaC module.

Always compare **desired vs. actual state**, IAM permissions, change logs, and data paths.

## 19. Policy examples for Azure and Google Cloud

### 19.1. Azure NSG: prioritizing specific allows and intentional broad denies

A design can express logical policy as:

```yaml
# PSEUDOCODE: not deployable Azure ARM/Bicep/CLI.
nsg: app-subnet-policy
inbound:
  - priority: 200
    action: Allow
    source: edge-subnet
    destination: app-subnet
    protocol: TCP
    port: 8443
  - priority: 300
    action: Deny
    source: VirtualNetwork
    destination: app-subnet
    protocol: Any
    port: Any
outbound:
  - priority: 200
    action: Allow
    source: app-subnet
    destination: db-subnet
    protocol: TCP
    port: 5432
  - priority: 300
    action: Deny
    source: app-subnet
    destination: VirtualNetwork
    protocol: Any
    port: Any
```

The intent is for **specific rules to evaluate before broad deny rules**, preventing default `AllowVnetInBound` from opening cross-tier access unintentionally. In real deployments, verify complete **source/destination prefixes/ASGs, subnet/NIC NSGs, priorities, service tags, Internet egress, and default rules**.

**Do not copy this YAML into Azure.** It lacks valid syntax and would block DNS, telemetry, or health checks if applied blindly without dependency analysis.

### 19.2. Google Cloud: targets and priorities

Example intent:

```text
Network: production-vpc
Targets: controlled APP workload VMs
Ingress:
  allow TCP/8443 from edge CIDR or supported source
  deny other sources per policy and appropriate precedence

Targets: DB workload VMs
Ingress:
  allow TCP/5432 from approved APP sources
  deny invalid new connections

Egress:
  restrict APP to required DB/DNS/cloud endpoints
  block other destinations at appropriate policy layer
```

Verify **rule targets, service accounts/tags, priorities, policy hierarchy, implied rules, and effective evaluation on VM interfaces**. A deny rule with lower precedence than a broad allow will not take effect as intended.

### 19.3. Place policies at the right layer instead of duplicating rules everywhere

Avoid mirroring the exact same rule set blindly across **SGs, NACLs, cloud firewalls, host firewalls, and service meshes**. Duplication makes operational debugging error-prone.

Define clearly:

- **Boundary:** which assets and traffic direction does each layer protect?
- **Owner:** who can modify it?
- **Source of truth:** where is the versioned IaC/config?
- **Observed state:** which tool verifies runtime truth?
- **Failure mode:** if one layer fails or is unavailable, what still protects?
- **Exception path:** how are new app needs approved and tested?

## 20. Least privilege for ingress and egress

### 20.1. Separate rules by purpose instead of "one rule for everything"

A security group may legitimately carry several ports, yet each flow needs an **owner and description**:

| Flow ID | Source | Destination | Protocol/port | Owner | Documented rationale |
|---|---|---|---|---|---|
| APP-001 | EDGE | APP | TCP/8443 | Application team | Public traffic via proxy |
| APP-002 | APP | DB | TCP/5432 | Data team | Database queries |
| APP-003 | APP | DNS | UDP/TCP 53 | Platform team | Resolver per DNS policy |
| OPS-001 | Monitoring | Metrics | TCP/9100 | SRE | Metrics scraping |
| SEC-001 | Bastion | Mgmt | TCP/9443 | Security ops | JIT management |
| APP-004 | APP | Approved secrets endpoint | TCP/443 | Platform | Credential rotation |

Reviews should inspect both **source owner** and **destination owner**, not merely port numbers.

### 20.2. Risk-based defaults

- **Production ingress:** deny by default, allow only required sources.
- **Sensitive production egress:** restrict by target/service; account for verified provider exceptions with compensating controls.
- **Management zone:** dedicated path via bastion/ZTNA/PAM; never open SSH/RDP/HTTPS admin simply because a host holds a private IP.
- **DB/data tier:** non-public, ingress restricted to valid app/service callers, minimal outbound.
- **Monitoring:** exact metrics endpoints only; no implicit access to admin APIs.
- **Guest/BYOD/contractor:** never route directly to production data tier solely because traffic enters over VPN.

### 20.3. Network access differs from service usage privileges

Suppose:

```text
SG allows APP -> DB TCP/5432
DB user "order_api" holds only SELECT/INSERT on business tables.
```

If APP is compromised, the SG limits which other resources APP can reach. Yet **the DB must still enforce authentication and authorization**, scope secrets, and audit queries. Never use an SG as a substitute for Row Level Security, IAM, mTLS, or application logic.

## 21. Security posture and change control

### 21.1. Common operational hazards

| Hazard | Consequence | Mitigation |
|---|---|---|
| SG ingress `0.0.0.0/0` to DB/admin | Unintended service exposure | Policy-as-code, restricted source rules |
| Adding `::/0` without IPv6 review | Broad public IPv6 path | Dual-stack checks |
| Unintended allow-all egress | Workload has broad outbound reach | Egress policies + effective-rule audits |
| Extra SG attached to ENI | Expands AWS union-of-allows | Inventory all attached SGs |
| Unexamined Azure NSG default VNet allow | Intra-VNet lateral traffic | Effective NSG rules and explicit tier boundaries |
| GCP allow rule priority beats expected deny | Deny fails to match | Policy hierarchy/priority review |
| Tag/ASG/service account changed | VM lands in wrong permission group | IAM protections and change audits |
| Egress blocks DNS/NTP/secrets | Application fails to start | Dependency discovery, staged rollout |
| Multi-NIC asymmetric routing | Abnormal connection tracking/routing | Data-path and route analysis |
| Revocation only deletes allow rule | Existing sessions may persist | Session containment at proper layer |
| Using IPv4 ping instead of app testing | False allow/deny conclusions | TCP/UDP/app probes and logs |
| Cloud firewall logging disabled | No evidence of blocks | Telemetry coverage and proper sampling |
| Checking primary region only | Standby/DR carries broader policy | HA/DR parity tests |

### 21.2. Standard rule-change workflow

1. **Document requirement:** which app needs which flow, owner, and data sensitivity.
2. **Trace path:** actual source/destination, LB/NAT/routes, SG/NSG/NACL, IPv4/IPv6.
3. **Craft narrowest rule:** group/CIDR scope, protocol/port, direction, expiry for temporary rules.
4. **Security and operational review:** IAM, segmentation, compliance, SLO, rollback.
5. **Inspect IaC** and effective-policy plan; never run apply from an unreviewed local laptop.
6. **Staging/canary** on a small approved workload set or environment.
7. **Test allow and deny:** required app works, forbidden paths remain blocked.
8. **Gradual rollout** with health/flow monitoring and rollback.
9. **Reconcile observed rules**, attached SGs, routes, and workload ownership.
10. **Close ticket** with evidence, retire expired exceptions, and update runbooks.

**A new rule opening port 5432 might "fix timeouts," yet is wrong** if its source is `0.0.0.0/0`.

## 22. Telemetry: what shows whether traffic was allowed or denied?

### 22.1. Useful observation sources

| Source | What can it prove? | Limitations |
|---|---|---|
| **VPC/VNet flow logs** | Flow summaries, 5-tuple, timestamps, some accept/reject actions | May aggregate/sample; not full packet capture |
| **SG/NSG/firewall rule inventory** | Desired/observed policies and associations | Does not prove runtime path or app health |
| **Route analysis / connectivity diagnostics** | Reachability and evaluated layers per tool | Does not replace application authentication |
| **Host firewall logs** | Local drops/allows, process/listener context if enabled | Lacks cloud control-plane context |
| **Application/DB logs** | Logins, authorization, transaction outcomes | App errors can happen after network allow |
| **Load balancer logs** | Upstream status, health, source/proxy context | L7 proxies open separate connections, not direct client TCP |
| **DNS resolver logs** | Queries, answers, scopes, timestamps | Query does not prove a TCP connection was formed |
| **Cloud activity/audit logs** | Who edited SGs/NSGs/firewalls, when, which API | Rule update event does not prove client sessions stopped |
| **NAT/Firewall appliance logs** | Translations and state; reveals egress paths | Not necessarily present on native SGs |

Never rely on **one** source alone. For example, a flow `ACCEPT` means one policy layer accepted the packet/flow in log scope—**not that the user authenticated to the DB**.

### 22.2. Sample analyst event

```json
{
  "event_type": "cloud.network_flow_denied",
  "observed_at": "2026-11-28T11:20:00Z",
  "environment": "lab",
  "workload_id": "db-lab-01",
  "source_zone": "GUEST",
  "destination_zone": "DB",
  "protocol": "TCP",
  "source_ip": "192.0.2.44",
  "source_port": 51520,
  "destination_ip": "198.51.100.30",
  "destination_port": 5432,
  "decision": "DENY",
  "decision_scope": "db-ingress-policy",
  "rule_id": "default-deny-db",
  "connection_state": "new",
  "provider": "synthetic",
  "verification": "lab-policy-and-flow-evidence"
}
```

This is a **simulated event**, not a default AWS, Azure, or GCP schema. `rule_id` and `connection_state` appear only if actual telemetry exports those fields; never assume provider flow logs always contain them.

### 22.3. Key metrics

- **Unapproved public ingress rules:** sensitive inbound rules permitting Internet sources.
- **Overly broad egress:** workloads holding outbound allow-all outside approved exceptions.
- **App-to-DB path coverage:** ratio of valid paths with narrow rules and passing tests.
- **SG/NSG/firewall policy drift:** observed state diverging from IaC/source of truth.
- **Temporary rule age:** temporary rules lacking expiry or past expiration.
- **Dual-stack parity:** IPv4 and IPv6 flows sharing equivalent protection goals.
- **Stale attachments:** instances/ENIs/pods attached to unowned groups.
- **Conntrack pressure/idle timeout events:** where provider metrics support them.
- **Flow-log coverage:** subnets/VPCs/regions/instances with reliable telemetry.
- **Denial false positives:** valid traffic blocked post-rollout.
- **New lateral movement paths:** unauthorized sources able to reach sensitive tiers.
- **Change-to-observation latency:** time from rule update to verified test results.

## 23. Troubleshooting when legitimate flows are blocked

### 23.1. Layer-by-layer procedure

Suppose APP cannot reach DB TCP/5432.

1. **Identify source:** instance/ENI/NIC/pod, real address, routes, DNS, user/app.
2. **Identify destination:** hostname, A/AAAA, private endpoint, TCP/5432 listener, service health.
3. **Check source policy:** does APP egress allow DB TCP/5432?
4. **Check destination policy:** does DB ingress allow APP's source under provider semantics?
5. **Check intermediate layers:** stateless NACLs, subnet/NIC NSGs, cloud firewalls, NVAs, routing/NAT.
6. **Read flow logs** at source/destination and route diagnostics per permissions.
7. **Check host firewall** on DB, process listeners, TLS/authentication errors.
8. **Check return path** and conntrack state/timeouts where applicable.
9. **Check IPv4 vs. IPv6 differences** if DNS returns both A and AAAA.
10. Apply only the **minimal evidence-backed fix**; verify allow/deny and record the change.

### 23.2. Distinguishing failure types

| Symptom | Do not jump to conclusions | Areas to inspect |
|---|---|---|
| TCP timeout | Not necessarily SG | Routes, NACLs, NSGs, LBs, host firewalls, listeners |
| TCP connection refused | Not necessarily SG deny | RST from host/proxy, service not listening |
| TCP established, TLS handshake fails | Not necessarily wrong network rule | Certificates, SNI, ciphers, mTLS, app proxies |
| HTTP 401/403 | Typically reached the application layer | User/session authorization, WAF/gateway |
| DB authentication failed | Network may already be open | DB credentials/roles, TLS |
| Connection reset after idle | Not necessarily SG changed | NAT/LB/conntrack timeouts, keepalive |
| UDP request gets no response | Multiple possible causes | DNS/NTP services, timeouts, ACL return paths |
| IPv4 OK, IPv6 FAIL | Not solely DNS | IPv6 SG/route/listener/ICMPv6 policies |
| One node OK, another FAIL | Not necessarily an app bug | SG attachment, zone/region, routes, IAM |
| Flow accepted yet app fails | ACCEPT does not prove app health | Host, TLS, DB auth, session tokens |

**Never fix by opening inbound to the entire VPC or egress `0.0.0.0/0` just because the root cause is unknown.** Inspect the exact layers.

### 23.3. Stateless NACLs and ephemeral ports

When traffic crosses a stateless NACL, DB/5432 ingress may be open while **reply packets returning to APP's temporary source port** are blocked by the NACL. Never open SSH/database ports across all ports; analyze **request/response direction, ephemeral ranges, OS/client NAT, and each subnet ACL**.

## 24. Runbook when an overly broad security group is detected

### Phase A — Confirm and assess impact

1. Identify the exact rule (provider, account/project/subscription, network, SG/NSG ID, direction, CIDR/selector, port).
2. List affected **resources/ENIs/NICs/VMs/pods**, including primary/standby and DR regions.
3. Inspect **public IPs/IPv6, routes, NAT, LBs, VPNs, peering** to determine real exposure.
4. Check when the rule appeared, who edited it, and whether a change ticket/IaC commit exists.
5. Correlate flow logs, app auth logs, and threat signals; do not assume **broad rule = compromised**.
6. Classify as **potential exposure**, **unauthorized connectivity confirmed**, or **compromise suspected/confirmed**.

### Phase B — Controlled containment

7. For overly broad rules, narrow scope by **source/destination/port** on the exact resource.
8. Ensure health checks, DNS, telemetry, and legitimate SLA flows stay intact.
9. If a resource is compromised, combine **host/app containment and credential/token revocation**, rather than updating SGs alone.
10. Verify rule edits handle both **new connections** and **tracked existing sessions** as intended.
11. In AWS with multiple attached SGs, check **union-of-allows**; removing one SG is insufficient if another remains open.
12. In Azure/GCP, check **priority, deny/allow, and hierarchical policies**, rather than reading rule text in isolation.
13. For egress exfiltration, apply network firewall/DNS/proxy/endpoint controls appropriate to the path and provider exceptions.
14. Log audits and preserve evidence; avoid overly broad edits that trigger system-wide outages.

### Phase C — Verify and prevent recurrence

15. Positive test from the exact permitted source to a healthy listener.
16. Negative test from forbidden sources across both IPv4/IPv6.
17. Reconcile flow/firewall logs, host/app outcomes, and **effective rules**.
18. Verify policies after failover, autoscaling, pod replacement, or IaC reconciliation.
19. Fix templates/policy-as-code, revoke overly broad IAM permissions, and enforce guardrails.
20. Bind any exceptions to owners/TTLs, update inventory, and perform post-change audits.

**Never rely on "TCP timeout" alone to declare containment successful** unless you know the destination listener is still up.

## 25. Offline lab: simulating stateful return flows

This exercise **opens no sockets, sends no packets, performs no cloud scans, and changes no firewalls**. It computes outcomes purely over simulated in-memory data.

### 25.1. Model assumptions

- Every new flow must be **allowed on both source egress and destination ingress**.
- Once a flow is accepted, a matching reverse 5-tuple that has not expired may be accepted as a **tracked response**.
- Routes/NAT, TCP handshake state machines, ICMP related traffic, and multi-provider policies are omitted.
- Simulated TTLs of **300 seconds for TCP** and **30 seconds for UDP** are **lab values**, not default timeouts for any real cloud.
- Zones are purely code labels; production must verify identity/SG attachments at PEPs.

```text
EDGE -> APP TCP/8443     ALLOW_NEW
APP  -> DB  TCP/5432     ALLOW_NEW
APP  -> DNS UDP/53       ALLOW_NEW
DB   -> APP TCP response ALLOW_TRACKED_RESPONSE if reverse matches
DB   -> APP TCP new      DENY_NEW
GUEST-> DB  TCP/5432     DENY_NEW
APP  -> DNS late reply   DENY_NEW after timeout
```

### 25.2. Standalone offline Python code

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Packet:
    src_zone: str
    dst_zone: str
    src_ip: str
    dst_ip: str
    src_port: int
    dst_port: int
    protocol: str

# Each rule: (source zone, destination zone, protocol, dest port).
INGRESS_ALLOW = {
    ("EDGE", "APP", "TCP", 8443),
    ("APP", "DB", "TCP", 5432),
    ("APP", "DNS", "UDP", 53),
}
EGRESS_ALLOW = {
    ("EDGE", "APP", "TCP", 8443),
    ("APP", "DB", "TCP", 5432),
    ("APP", "DNS", "UDP", 53),
}

tracked_reverse = {}  # reverse 5-tuple -> expiry in lab seconds

def flow_key(packet):
    return (
        packet.protocol, packet.src_ip, packet.src_port,
        packet.dst_ip, packet.dst_port,
    )

def reverse_key(packet):
    return (
        packet.protocol, packet.dst_ip, packet.dst_port,
        packet.src_ip, packet.src_port,
    )

def inspect(packet, now_seconds):
    key = flow_key(packet)
    expires_at = tracked_reverse.get(key)

    if expires_at is not None:
        if now_seconds < expires_at:
            return "ALLOW_TRACKED_RESPONSE"
        # Expired state cannot be used to permit this packet.
        del tracked_reverse[key]

    rule = (
        packet.src_zone, packet.dst_zone,
        packet.protocol, packet.dst_port,
    )
    if rule not in INGRESS_ALLOW or rule not in EGRESS_ALLOW:
        return "DENY_NEW"

    ttl = 30 if packet.protocol == "UDP" else 300
    tracked_reverse[reverse_key(packet)] = now_seconds + ttl
    return "ALLOW_NEW"

app_to_db = Packet(
    "APP", "DB", "192.0.2.20", "198.51.100.30",
    49152, 5432, "TCP",
)
db_reply = Packet(
    "DB", "APP", "198.51.100.30", "192.0.2.20",
    5432, 49152, "TCP",
)
db_new = Packet(
    "DB", "APP", "198.51.100.30", "192.0.2.20",
    5432, 7000, "TCP",
)
guest_to_db = Packet(
    "GUEST", "DB", "192.0.2.55", "198.51.100.30",
    52000, 5432, "TCP",
)
app_to_dns = Packet(
    "APP", "DNS", "192.0.2.20", "203.0.113.53",
    51000, 53, "UDP",
)
dns_reply = Packet(
    "DNS", "APP", "203.0.113.53", "192.0.2.20",
    53, 51000, "UDP",
)

cases = [
    (app_to_db, 0, "ALLOW_NEW"),
    (db_reply, 2, "ALLOW_TRACKED_RESPONSE"),
    (db_new, 3, "DENY_NEW"),
    (guest_to_db, 4, "DENY_NEW"),
    (app_to_dns, 10, "ALLOW_NEW"),
    (dns_reply, 15, "ALLOW_TRACKED_RESPONSE"),
    (dns_reply, 45, "DENY_NEW"),  # UDP state from t=10 expired at t=40
]

for packet, timestamp, expected in cases:
    observed = inspect(packet, timestamp)
    assert observed == expected, (packet, observed, expected)
    print(timestamp, packet.src_zone, "->",
          packet.dst_zone, observed)
```

Expected output: **seven assertions pass**. The valid reverse 5-tuple response for APP→DB is allowed, whereas a new DB→APP connection is blocked. A DNS reply arriving after the simulated TTL is no longer accepted as a tracked response.

### 25.3. Limitations to understand

The lab code intentionally simplifies:

- Does not validate **TCP SYN/ACK/FIN/RST**; any packet matching the reverse 5-tuple counts as a reply.
- Does not handle **state refresh under active traffic**, varying flow aging, or NAT mappings.
- Omits CIDR matching, SG union, NSG priorities, GCP hierarchical policies, NACLs, and cloud-specific exceptions.
- Omits routing, load balancers, DNS resolution, TLS, and application authentication.
- Omits concurrent sessions/connection tracking pressure/HA failover.
- Does not model **ICMPv6/related errors**.

Hence **this lab teaches mental models**, not real filter behavior or production safety guarantees.

### 25.4. Extension exercises

1. Add another AWS SG attached to APP with a broad allow; how does union-of-allows change the outcome?
2. Model an Azure NSG with deny priority 100 and allow priority 200 for the same flow.
3. Simulate a GCP VPC firewall where an org-level policy blocks ahead of a VPC allow.
4. Add IPv6 addresses to flow keys and verify denial without IPv6 ingress.
5. Add a stateless NACL to the APP subnet and explicitly block return port 49152.
6. Add an APP→DB egress rule while omitting DB ingress; verify `DENY_NEW`.
7. Add temporary rule expiry tied to a change ticket.
8. Simulate deleting a rule while a reverse flow is already tracked; distinguish **new vs. existing**.
9. Add a NAT translation map and observe differing pre/post-NAT 5-tuples.
10. Add policy for APP→secret endpoint HTTPS without allowing all Internet HTTPS.
11. Compute telemetry coverage: which flows have decision logs and which lack data.
12. Write a test suite verifying "deny DB→APP new" without breaking "allow DB→APP response."

## 26. Read-only checks in authorized environments

These examples only **inspect metadata and policies** without creating/editing/deleting rules or scanning networks. Use only accounts/subscriptions/projects you are **authorized to access**.

### 26.1. AWS CLI

```bash
# Replace SG_ID with a real ID in an account you manage.
aws ec2 describe-security-groups --group-ids SG_ID

# List rules by group ID to check ingress and egress.
aws ec2 describe-security-group-rules \
  --filters Name=group-id,Values=SG_ID
```

Check:

- Which SGs **are actually attached to the ENI**; inspecting one SG ignores union across other attached SGs.
- IPv4/IPv6 source/destination CIDRs, referenced SGs, protocols, and ports.
- Actual effective egress, not just rules inside one Terraform module.
- Recent changes in cloud audit logs.

### 26.2. Azure CLI

```bash
# Read-only inspection of an authorized NSG configuration.
az network nsg show \
  --resource-group RESOURCE_GROUP \
  --name NSG_NAME

# Effective NSG rules on a specific NIC (if feature is supported).
az network nic list-effective-nsg \
  --resource-group RESOURCE_GROUP \
  --name NIC_NAME
```

Evaluate **priorities, default rules, service tags, ASGs, and subnet/NIC associations**. Rules visible inside a single NSG are only part of the path.

### 26.3. Google Cloud CLI

```bash
# Read-only firewall rule inventory in an authorized project.
gcloud compute firewall-rules list \
  --project=PROJECT_ID

# Also inspect hierarchical/network firewall policies
# depending on organizational configuration and permissions.
```

**Commands may require project/region selection and specific permissions, and vary across CLI/provider versions.** Do not use VPC rule listing output to conclude hierarchical or target-specific policies have all been audited.

### 26.4. Client-side testing in a lab

You may use `curl` or `nc` **strictly against a specific lab endpoint with a verified listener**, never scanning whole subnets.

```bash
# Read-only checks from a lab app instance:
ip route
ip -6 route

# Test one specific lab service only, never multi-port scan:
nc -vz -w 3 198.51.100.30 5432

# Lab app HTTP health endpoint when present:
curl --connect-timeout 3 --max-time 6 \
  https://app.lab.example.test/health
```

No real endpoint exists at these example addresses/names unless you built the lab. TCP success proves only **network connectivity**, not DB/app authorization; timeouts are not automatically SG blocks.

## 27. Technical acceptance matrix

| Case | Condition / test path | Expectation |
|---|---|---|
| Internet → public LB | HTTPS/443 on exact listener | Allow; valid TLS/app policies |
| Internet → APP private | Direct to APP IP/port | Deny |
| EDGE → APP | TCP/8443 via real LB path | Allow |
| APP → DB | TCP/5432 using valid workload identity | Network allow; DB auth evaluated separately |
| DB → APP tracked response | Valid reverse 5-tuple | Allow by state |
| DB → APP new connection | Reverse direction with new 5-tuple | Deny if no rule exists |
| APP → DNS | Valid resolver/port | Allow without opening all egress |
| APP → unknown Internet | No business requirement | Deny at appropriate policy layer |
| Guest/BYOD → DB | No role | Deny |
| Authorized bastion → admin | MFA/JIT and valid route | Conditional allow |
| Direct admin from Internet | Bypassing bastion/ZTNA | Deny |
| Monitoring → metrics | Approved collector | Read-only allow |
| Monitoring → admin mutation | Lacks privilege | Deny at management/app PEP |
| AWS multiple SGs | Narrow SG and broad SG on same ENI | Broad union-of-allows detected |
| AWS stateless NACL | Missing return ephemeral port rule | Exact flaw identified rather than mis-opening SG |
| Azure priority | Deny higher priority than allow | Deny per effective rules |
| Azure subnet + NIC | One NSG denies | Cannot bypass via allow in the other NSG |
| Azure default VNet | Missing explicit segmentation | Overly broad internal allow detected |
| GCP VPC priority | Overlapping allow/deny | Outcome matches real precedence |
| GCP hierarchical policy | Org/folder policy applied | Cannot be bypassed by VPC rules against intent |
| IPv4 ingress | Rule allows EDGE only | Deny other sources |
| IPv6 ingress | APP reachable via IPv6 | Equivalent dual-stack protection |
| ICMPv6/PMTUD | Valid IPv6 path | Does not break required network functions |
| LB health check | Approved probe | Backends healthy without opening too broadly |
| L7 proxy source | APP sees LB IP | Ingress uses supported LB source/SG |
| NAT/private endpoint | APP calls internal services | Routes/SGs/endpoint policies accurate |
| VPN/transit | Unauthorized remote → DB | Does not bypass segmentation |
| Multi-NIC | Instance with 2 ENIs and multiple routes | Effective SG/routes accurate per interface |
| Conntrack timeout | Idle UDP/TCP in lab | Behavior matches model/provider |
| Rule revoke | Delete allow while session open | New denied; existing handled separately |
| HA/failover | Alternate node/firewall takes over | Policy and reachability do not widen |
| Auto-scaling | New instance attaches right SG | Does not open all-IP unintentionally |
| Kubernetes pod | Unauthorized pod-to-pod | Denied by active enforcement policy |
| Logging coverage | Rejected or accepted flow | Telemetry exists or gaps documented |
| IaC drift | Manual SG edit outside pipeline | Detected and remediated |
| Rollback | New rule breaks valid app | Restores exact scope without wide-open rules |

**PASS for deny cases requires evidence** at the PEP, flow/route layer, or authorization result while positive paths stay healthy. If the target is down, a timeout does not prove a deny rule works.

## 28. Common misunderstandings

| Misunderstanding | Reality | Correct approach |
|---|---|---|
| "Stateful means every reply passes" | Only traffic matching tracked state/conditions | Understand 5-tuples, timeouts, and exceptions |
| "Ingress allow means the app will work" | Source egress, routes, NACLs/NSGs, and services still matter | Verify end-to-end |
| "Must open inbound ephemeral ports on stateful SGs" | Stateful SGs typically handle replies automatically | Distinguish from stateless ACLs |
| "One SG can deny another SG's rule in AWS" | AWS EC2 SGs are allow-only, unioned per ENI | Inspect all attached SGs |
| "Azure NSG is identical to AWS SG" | Azure NSGs have deny, priorities, and default rules | Read effective NSGs |
| "GCP deny always overrides any allow" | Priorities, targets, and policy hierarchy matter | Check precedence |
| "Private subnets are automatically secure" | VPN/peering/transit/NAT/endpoints still offer paths | Segment by asset |
| "No public IPv4 means unreachable" | IPv6, VPNs, private paths, proxy exposure | Check every path |
| "Outbound allow-all is harmless" | Compromised hosts can egress along routes | Least-privilege egress |
| "SGs block all metadata/DNS" | Provider special cases exist | Add IAM/DNS/host controls |
| "Tags/service accounts fully authenticate workloads" | Selectors can be reassigned and workloads compromised | Protect selectors via IAM + app identity |
| "Flow logs ACCEPT = DB auth OK" | Network allow differs from app authorization | Correlate DB/app logs |
| "Deleting a rule drops all sessions instantly" | Existing state behavior varies | Check conntrack/PEP/app termination |
| "LB inbound equals APP inbound" | Proxies create separate connections or alter sources | Inspect actual LB path |
| "Need to test IPv4 only" | IPv6 SGs/routes may be broad | Dual-stack policy tests |
| "Health probes come from arbitrary Internet IPs" | Probe sources/service IDs depend on product | Restrict to exact probe sources |
| "NetworkPolicy equals cloud SG" | Scopes, CNIs, and enforcement differ | Check both cloud and cluster |
| "Opening SGs fixes every TLS timeout" | TLS, DNS, host firewalls, and app health are separate | Troubleshoot layer by layer |
| "One IaC file shows all effective rules" | Attachments/drift/cloud policies may differ | Observed-state audit |
| "Default egress is identical across clouds" | Defaults and tooling lifecycles differ | Inspect actual rules |

## 29. Review questions and answers

**Question 1 — Response or new connection?** APP connects to DB TCP/5432 from source port 49152. DB replies from TCP/5432 to APP/49152. Do you need a separate inbound TCP/49152 rule on APP's stateful SG?

**Answer:** Usually not, provided the filter recognizes the response as part of the allowed connection and no stateless layer blocks it. This **does not** mean all DB→APP TCP/49152 traffic is open.

**Question 2 — New flow from DB.** DB initiates a new TCP connection to APP/7000; only `APP→DB/5432` exists. Is it allowed?

**Answer:** Not under least privilege. This is not the reverse flow of the prior session; a dedicated rule is required for new connections if truly needed.

**Question 3 — Multiple AWS SGs.** An ENI has SG-A allowing edge/8443 and SG-B allowing `0.0.0.0/0` to 8443. What is the effective policy?

**Answer:** AWS EC2 SGs use **union-of-allows**; SG-B widens ingress. SG-A cannot deny-override SG-B.

**Question 4 — Azure NSG.** A deny rule has higher priority than an allow for the same target/port. What is the NSG outcome?

**Answer:** The higher-priority matching rule wins, assuming rule scopes/defaults and both subnet/NIC layers are evaluated properly.

**Question 5 — GCP.** A VPC firewall allow rule exists, yet an org-level hierarchical policy denies it. Can you fix that by raising the VPC rule's priority?

**Answer:** Not by default. Understand **policy hierarchy and delegation**; a VPC rule cannot arbitrarily override higher-tier policies.

**Question 6 — Allow-all egress.** A DB sits in a private subnet with no public IP, yet has allow-all outbound. Does that mean it cannot send data out?

**Answer:** No. NAT/transit/VPN/private endpoints can provide paths to destinations. Run route analysis, egress policies, IAM, DNS, and audits.

**Question 7 — SG vs. NACL.** Why must stateless NACLs account for ephemeral ports while stateful SGs usually do not need separate inbound response rules?

**Answer:** NACLs evaluate packets per direction without session memory; SGs track state. Both layers may evaluate the same flow, so a NACL can still block replies.

**Question 8 — TLS.** APP→DB TCP is allowed by SG, yet the app reports a certificate mismatch. Should you open all TCP to fix it?

**Answer:** No. The error involves TLS/hostname/CA verification; fix PKI or service identity instead of widening the SG.

**Question 9 — IPv6.** APP IPv4 ingress allows only EDGE, yet IPv6 `::/0` allows 8443. Conclusion?

**Answer:** Exposure risk exists if APP IPv6 is reachable. Enforce dual-stack parity and inspect listeners, routes, and IPv6 policies.

**Question 10 — Load balancer.** APP receives TCP connections from the LB's IP, not the client's IP. Which IP should SG source rules allow?

**Answer:** Follow the real data path and provider capabilities: reference the LB SG or appropriate probe/source ranges. Never rely on `X-Forwarded-For` headers for L3/L4 SGs.

**Question 11 — Rule revocation.** You delete an inbound allow, yet a client with an established TCP session keeps sending data. Could the cloud still allow it?

**Answer:** Possibly. Stateful tracking can preserve existing flows depending on product mechanics. Verify new connections, conntrack behavior, and session termination during containment.

**Question 12 — Tags.** A workload carries tag `trusted-app`, so a GCP rule permits it. Does the tag prove the app isn't compromised?

**Answer:** No. Tags are administrative selectors; protect tag-assignment permissions, enforce workload identity, and enforce application authorization.

**Question 13 — Monitoring.** Flow logs record ACCEPT on TCP/443 to a database proxy, yet the DB returns HTTP/403 or a TLS error. Did the network policy fail?

**Answer:** Inconclusive as a failure. Network reachability may succeed while app authorization/TLS denies. Distinguish layers and check app logs.

**Question 14 — Multi-NIC.** An EC2 instance has two ENIs. Is checking the first ENI's SG enough to know all inbound paths?

**Answer:** No. Attached SGs and routes on **each ENI** must be inspected, along with secondary/private/IPv6 paths.

**Question 15 — DNS.** APP cannot resolve the DB after tightening egress. Is opening TCP/5432 alone enough?

**Answer:** Not if the app relies on DNS. Check the resolver, DNS path, and provider special cases; open only needed services rather than the entire Internet.

**Question 16 — Incident.** You discover a public SG allowing SSH from the Internet. Should the first step be shutting down all instances in the VPC?

**Answer:** Not by default. Identify attached resources, routes, public reachability, and access signs, then perform scoped containment per runbook; mass shutdowns cause unnecessary outages.

**Question 17 — NodePort.** Does locking down the LB SG guarantee backend pods cannot be reached from elsewhere?

**Answer:** No. Node SGs, NodePorts, pod routing, CNI, NetworkPolicy, private/VPN paths, and workload-to-workload traffic still matter.

**Question 18 — Egress proxy.** Why is an SG allowing TCP/443 to the Internet insufficient to block a malicious domain inside HTTPS?

**Answer:** L3/L4 rules do not validate URLs/domains or HTTP payloads by default. Appropriate DNS/egress proxy/L7 firewall/app controls are required.

**Question 19 — Session timeout.** Is a UDP reply arriving after the idle timeout treated as tracked traffic?

**Answer:** Not once state expires without another permitting mechanism; exact behavior depends on the engine/timeout. The lab model denies late replies.

**Question 20 — Policy rollout.** A very narrow app→DB allow rule succeeds, yet deployment breaks monitoring connectivity. Should you mark it done because the database works?

**Answer:** Not yet. Acceptance covers dependencies like metrics, logs, DNS, and health checks. Add scoped paths for needed services and retest allow/deny.

## 30. Design and acceptance checklist

- [ ] Maintain diagrams of **source→destination**, data paths, routes, LB/NAT, SG/NSG/firewall, host, and app PEPs.
- [ ] Inventory resources/ENIs/NICs/VMs/pods, owners, SG attachments, CIDRs, IPv4/IPv6, and environments.
- [ ] Evaluate **ingress/egress per resource**, never merging directions across the whole architecture.
- [ ] Distinguish stateful return traffic from **new connections** in the reverse direction.
- [ ] Identify conntrack idle timeouts, capacity, exceptions, and existing-session behavior per provider.
- [ ] AWS: inspect the **union** of all EC2 SGs, allow-only rules, stateless NACLs, and default egress.
- [ ] Azure: inspect **NSG priorities, allow/deny, default VNet rules, and subnet + NIC effective rules**.
- [ ] GCP: inspect **VPC firewall priorities, targets, implied rules, and hierarchical policies**.
- [ ] Production ingress avoids allow-all without clear business justification and compensating controls.
- [ ] Egress is restricted by service target/role rather than defaulting to broad Internet allow.
- [ ] App→DB rules match exact source, target, and port, covering both source egress and target ingress as needed.
- [ ] DB/admin tiers are non-public, with dedicated management via bastion/PAM/ZTNA.
- [ ] DNS, NTP, cloud APIs, secrets, certificate checks, and telemetry are appropriately scoped.
- [ ] SG references/ASGs/tags/service accounts have IAM protecting selector modifications.
- [ ] Never use SGs to replace authentication, authorization, WAF, EDR, or app security.
- [ ] Never confuse stateless NACLs with stateful SGs; verify ephemeral return traffic properly.
- [ ] Both IPv4 and IPv6 have negative/positive tests and logging.
- [ ] Load balancer source identity, health checks, proxy/SNAT, and backend routes are verified.
- [ ] NAT, peering, transit, VPNs, and private endpoints create no unintended bypasses.
- [ ] Kubernetes NodePorts/Services/CNI/NetworkPolicy are tested alongside cloud SGs.
- [ ] IaC reviews/guardrails catch wildcard ingress, allow-all outbound, and drift.
- [ ] Every exception carries an owner, port/protocol, purpose, change ticket, review date, and expiry.
- [ ] Telemetry/flow logs have proper coverage, retention, and restricted access.
- [ ] Positive tests confirm valid flows and application health remain intact.
- [ ] Negative tests confirm forbidden sources/ports are blocked by PEPs rather than inferred from isolated timeouts.
- [ ] **Rule revocation** scenarios test both new and existing connections.
- [ ] Multi-NIC, HA/DR, autoscaling, and multi-region preserve security boundaries.
- [ ] Cloud network incident runbooks and scoped rollback plans exist.
- [ ] Log data omits credentials/tokens, uses UTC sync, and includes correlation IDs.
- [ ] Dedicated specialist content QA is performed at the publishing stage.

## 31. References

- [AWS — Security groups for your VPC](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html): EC2 SG model, inbound/outbound, and enforcement scope.
- [AWS — Security group connection tracking](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html): stateful tracking, tracked/untracked flows, allowances, and timeouts.
- [AWS — Network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html): distinguishing stateless subnet ACLs from SGs.
- [Microsoft Learn — Network security groups](https://learn.microsoft.com/en-us/azure/virtual-network/network-security-groups-overview): Azure NSGs, priorities, stateful flows, default rules, and subnet/NIC associations.
- [Microsoft Learn — Azure Network Watcher](https://learn.microsoft.com/en-us/azure/network-watcher/network-watcher-overview): path diagnostics and network telemetry.
- [Google Cloud — VPC firewall rules](https://cloud.google.com/firewall/docs/firewalls): rule targets, priorities, allow/deny, implied rules, and state.
- [Google Cloud — Firewall policies](https://cloud.google.com/firewall/docs/firewall-policies): policy hierarchy and administrative scope.
- [Google Cloud — Connectivity Tests](https://cloud.google.com/network-intelligence-center/docs/connectivity-tests/concepts/overview): simulating/verifying reachability along network paths.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall policy principles and zoning.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): no implicit trust in internal networks, resource-specific authorization.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, boundary protection, logging, and configuration management.
- [RFC 9293 — Transmission Control Protocol](https://www.rfc-editor.org/rfc/rfc9293): TCP behavior and session/flag concepts.
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): UDP lacks a TCP-style handshake.
- [RFC 8200 — Internet Protocol, Version 6 (IPv6)](https://www.rfc-editor.org/rfc/rfc8200): IPv6 packet format and traffic handling.
- [RFC 4890 — Recommendations for Filtering ICMPv6 Messages in Firewalls](https://www.rfc-editor.org/rfc/rfc4890): selective ICMPv6 filtering.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): scope and CNI dependencies of pod-level network filtering.
- **Documentation for active CNI, cloud load balancers, managed databases, IaC providers, and network firewalls:** verify exact versions and features prior to deployment.

**Key takeaway:** **Stateful security groups govern initiating flows and can permit replies belonging to accepted connections without requiring reverse rules for new connections.** Yet that feature **is not an identity authentication layer**, does not create routes, does not replace stateless ACLs, does not automatically lock down all egress, and does not share identical semantics across clouds. Effective cloud network security requires combining **ingress/egress least privilege, exact SG/NSG/firewall scoping, conntrack awareness, IPv4/IPv6 testing, routing/LB/NAT verification, IAM, and application authorization**.
