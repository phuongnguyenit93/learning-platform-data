# Security Zones

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Segmentation  
> **Topic:** Security zones — designing and protecting network zones by exposure level, function, asset sensitivity, and access-control boundaries.

A secure network must distinguish areas with different roles: the Internet, guest networks, workstations, public-facing services, backends, data stores, management infrastructure, VPNs, monitoring networks, and cloud resources. A **security zone** is a way to organize assets and access flows into regions with consistent protection policies so that an incident in one zone cannot easily spread to another.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain security zones, trust boundaries, and the differences between **logical zoning**, **subnets/VLANs**, and **enforced segmentation policies**.
2. Classify zones by function, exposure, and risk—from DMZ, users, guest Wi-Fi, applications, and data to management, VPN, and cloud.
3. Diagram inter-zone traffic flows and identify firewall/ACL enforcement points, microsegmentation, identity-aware access, and monitoring.
4. Build a **zone-to-zone** matrix, least-privilege rules, default deny, return-path controls, and exception governance.
5. Design secure access paths for public services, internal apps, databases, and the control plane; recognize lateral movement risks.
6. Test actual paths and analyze logs, routes, NAT, DNS, and IDS/IPS to determine which policy permits or blocks traffic.

## 1. What Is a Security Zone?

A **security zone** is a group of assets or connection points governed by similar network protection policies based on business characteristics, security requirements, and risk. A zone may contain one or more subnets, VLANs, workloads, network interfaces, or managed resource sets; it can also consist of a small workload group when using microsegmentation.

Examples:

- **Internet/Untrusted:** access sources outside direct administrative control.
- **DMZ/Public services:** reverse proxies or service gateways receiving Internet connections.
- **User:** managed employee laptops and endpoints.
- **Application:** business-processing APIs and backends.
- **Data:** databases and sensitive data repositories.
- **Management:** bastions, system/network administration devices, and control plane interfaces.
- **Guest:** visitor devices or unverified endpoints.
- **Monitoring:** collectors, logging, IDS/IPS, SIEM.

The boundary between two zones is where access rules must be defined and enforced. Rules can evaluate addresses, ports, protocols, identity, device context, or application criteria depending on the capabilities of the control point.

**Concepts to distinguish:**

| Concept | Question Answered | Notes |
|---|---|---|
| **Security zone** | Which assets share a role/risk profile and policy? | A policy and governance model |
| **Subnet / VLAN / VPC subnet** | How are addressing or L2/L3 flows structured? | Network structure; can implement a zone but does not guarantee segmentation by itself |
| **Trust boundary** | Where must data/identity/permissions be re-verified? | Can cross zones or exist within the same zone |
| **Segmentation control** | Which mechanism actually blocks/permits access paths? | Firewalls, ACLs, security groups, network policies, identity-aware gateways... |

**Merely placing servers in different VLANs does not prove the zone is protected.** If inter-VLAN routing is open without restrictive rules, servers can still connect to each other. Conversely, microsegmentation can separate workloads in the same subnet when an appropriate policy enforcement point exists.

### Security Objectives

- **Reduce attack surface:** A client does not need direct connections to databases, management engines, or network gear.
- **Limit lateral movement:** When an endpoint is compromised, its access to other zones remains constrained.
- **Isolate public services:** Internet traffic reaches only required entry points and cannot go directly to data or management zones.
- **Centralize visibility:** Zone transitions are practical places to deploy logging, firewalls, IDS/IPS, and flow measurement.
- **Enforce consistent policy:** Reduces hard-to-manage one-off rules and ties network paths to assets, purposes, and owners.

No zone is inherently "completely safe." A server inside a protected zone can still be abused; authentication, authorization, and monitoring remain necessary even between closely placed systems.

## 2. Zone Design Principles

### 2.1 Group by Function and Risk

Start with an inventory of **assets and data flows**: systems accepting public traffic, backends, databases, identity systems, DNS, cloud services, management appliances, Wi-Fi, and partners. Determine whom each asset serves, how critical its data is, who administers it, and what happens if it is compromised.

Do not place systems with the same sensitivity level in one zone if they have **very different roles and connectivity permissions**. For example, an application server needs to receive requests from a gateway and call a database, whereas the database should only accept flows from approved applications. They need separate zones even though both are critical.

### 2.2 Least Privilege and Bidirectional Control

**Least privilege** at the network level means permitting only the exact required flows: which source, which destination, which port/protocol, in which direction, and for what purpose. Application and IAM policies further restrict permitted actions.

For sensitive zones, a common pattern is **default deny** for new cross-boundary connections, then opening each approved flow. However, account for underlying infrastructure such as DNS, NTP, authentication, monitoring, backups, health checks, and incident response. Default deny is a **decision within a specific policy scope**, not a command that blindly drops every packet across the entire network.

### 2.3 Place Enforcement Points on the Actual Path

A rule only works if flows traverse the **policy enforcement point (PEP)**. Alternative paths such as internal routes, Layer 2 adjacency, private links, VPNs, peering, overlays, or cloud transit can bypass an intended firewall if the architecture is not carefully audited.

Within a single zone, **east–west traffic** can occur without touching a perimeter firewall. Consider distributed firewalls, host firewalls, security groups, or network policies to restrict workload-to-workload communication.

### 2.4 Identity and Context Still Matter

A zone partially describes **network location**, not proof that a user or workload is authorized for an operation. Someone on VPN inside the user zone does not automatically have rights in the admin zone; a service permitted by a firewall to reach a database must still authenticate and be authorized within the database. Zero Trust emphasizes verifying identity, permissions, and context for each resource.

## 3. Common Security Zone Classifications

| Zone | Example Assets | Primary Access Subjects | Key Risks |
|---|---|---|---|
| **External / Internet** | Public clients, external systems | Not treated as internal identities | Hostile traffic, spoofing, scanning, DDoS |
| **DMZ / Public ingress** | Reverse proxy, WAF, public load balancer | Internet → needed public services | Exposed components compromised as pivot points |
| **User / Corporate** | Laptops, desktops, employee apps | Authenticated users and managed devices | Phishing, malware, endpoint compromise |
| **Guest / BYOD** | Guest Wi-Fi, unmanaged devices | Restricted Internet; normally barred from internal assets | Untrusted devices, hard-to-verify posture |
| **Application** | APIs, backends, workers, message processors | Authorized gateways and services | Lateral movement, overly broad service permissions |
| **Data** | Databases, data warehouses, secret stores | Authorized applications/processing tiers | Data exfiltration, tampering/deletion, ransomware |
| **Management** | Bastions, hypervisors, network gear, cloud control plane | Strongly authenticated administrators | Broad control takeover |
| **Identity / Shared services** | DNS, NTP, IdP, PKI, directory | Multiple zones depend on baseline services | Redirection, spoofing, auth disruption |
| **Security monitoring** | SIEM, log collectors, sensors, NDR/IDS | Agents/sensors sending telemetry, SOC analysts | Topology exposure, log tampering, blind spots |
| **Partner / Third party** | Vendor/partner interconnects | Specific contracted services only | Partner access expanding into internal network |
| **OT / IoT** | Factory equipment, sensors, cameras, printers | Required gateways and control systems | Legacy software, hard to patch, high availability needs |
| **Cloud workloads** | VPC/VNet, subnets, pods, managed services | Permitted workloads and private endpoints | Over-scoped peering/transit, IAM, and egress |

These are **reference groups**, not a mandatory catalog or fixed trust hierarchy. Subzones can be created—for example, production vs. staging, payment networks, personal data, backup systems, network admin, and application admin. Zone names must come with clear definitions, owners, and rules.

### Trust Should Not Be a Linear "Tier Number"

While a DMZ is more exposed than a backend, never assume all connections from an "inner zone" to an "outer zone" are safe or that systems inside the data zone inherently trust each other. For example, a backend processing user-uploaded files may need separate isolation even while sitting in the application tier.

Instead of a simple numerical rank, document **specific connectivity policies per zone pair** and verify **identity/resources** at request-handling points.

## 4. Reference Architecture Diagram: Zones and Trust Boundaries

Consider an internal web application with a public endpoint and a dedicated management system:

```mermaid
flowchart TD
    EXT["Internet / Untrusted"]
    GUEST["Guest Wi-Fi"]
    USERS["Employees / Managed Devices"]
    VPN["VPN / ZTNA"]
    subgraph DMZ["DMZ / Public Ingress Zone"]
        WAF["WAF / Reverse Proxy / Load Balancer"]
    end
    subgraph APP["Application Zone"]
        API["Application API"]
        JOB["Background Worker"]
    end
    subgraph DATA["Data Zone"]
        DB[("Database")]
    end
    subgraph MGMT["Management Zone"]
        BASTION["Bastion + MFA"]
        CTRL["Management / Control Plane"]
    end
    subgraph SHARED["Shared Services Zone"]
        DNS["Internal DNS / IdP / NTP"]
    end
    subgraph SEC["Monitoring Zone"]
        MON["Collector / SIEM / IDS"]
    end

    EXT -->|"HTTPS 443 via firewall"| WAF
    WAF -->|"HTTPS to approved endpoints"| API
    API -->|"Required DB port"| DB
    API -->|"Business flow"| JOB
    USERS -->|"Auth + access policy"| VPN
    VPN -->|"Only granted resources"| API
    GUEST -->|"Controlled Internet"| EXT
    BASTION -->|"Authenticated Admin"| CTRL
    CTRL -->|"Restricted admin"| API
    CTRL -->|"Restricted admin"| DB
    API -.->|"DNS / Identity / Time"| DNS
    WAF -.->|"Audit / Telemetry"| MON
    API -.->|"Audit / Telemetry"| MON
    DB -.->|"Audit / Telemetry"| MON
```

The diagram shows **functionally permitted flows**, not every physical flow. Implementation requires adding routes, gateways, interfaces, CIDRs, enforcement appliances, cloud/overlay regions, and return-path policies. The link from Guest Wi-Fi to the Internet **does not imply** guests can pivot back into the DMZ, applications, or employee network.

### Mapping Enforcement Points and Control Questions

| Boundary | Common Enforcement Points | Questions to Answer |
|---|---|---|
| Internet → DMZ | Edge firewall, WAF, DDoS protection | Which exact public services/ports may receive new connections? |
| DMZ → App | Internal firewall, service mesh / host firewall | Can the reverse proxy call only the exact needed backend, endpoint, and port? |
| App → Data | Segmentation firewall, security group, NetworkPolicy | Can only workloads with the right identity/role reach the DB? |
| User/VPN → App | NAC, VPN/ZTNA, identity-aware gateway | How are user identity, device posture, and allowed resources enforced? |
| Management → Workloads | Bastion, PAM, IAM/RBAC, audit | Who has admin rights, for which operations, in which sessions? |
| Zones → Shared services | Firewall, DNS policy, IdP access policy | Which baseline services are needed without opening unneeded two-way access? |
| Zones → Monitoring | Egress policy, auth collector, audit | Can sensors send only needed telemetry; who can read/delete logs? |

## 5. Zone-to-Zone Matrix: From Architecture to Rules

A **zone matrix** expresses policy by source–destination zone pairs before translating into ACLs, firewall rules, or cloud policies. Never write rules before knowing what flows the application actually requires.

Suppose the lab has these networks (illustrative internal organizational addresses):

| Zone | Hypothetical Subnet | Key Assets |
|---|---|---|
| Guest | `10.10.10.0/24` | Guest Wi-Fi |
| User | `10.10.20.0/24` | Employee laptops |
| DMZ | `10.10.30.0/24` | Reverse proxy `10.10.30.10` |
| App | `10.10.40.0/24` | API `10.10.40.20` |
| Data | `10.10.50.0/24` | DB `10.10.50.30` |
| Management | `10.10.60.0/24` | Bastion `10.10.60.10` |
| Shared DNS | `10.10.70.0/24` | Resolver `10.10.70.53` |

**Business requirements:** External Internet users access the website via DMZ; the reverse proxy forwards requests to the API; the API calls the DB on TCP 5432; administrators enter the bastion via an MFA-protected management channel; zones resolve DNS from the managed resolver.

| Source | Destination | Service / Conditions | Policy Decision |
|---|---|---|---|
| Internet | Reverse proxy in DMZ | TCP 443, exact public endpoint | **ALLOW** connection; WAF/TLS inspect further |
| Internet | App, Data, Management | Any direct connection | **DENY** |
| Guest | User, App, Data, Management | Any new connection | **DENY** |
| Guest | Internet | Via approved egress | **Controlled ALLOW** |
| DMZ reverse proxy | App API | TCP 443 to exact endpoint | **ALLOW** |
| DMZ | Data | Any new connection | **DENY** |
| App API | Database | TCP 5432, exact source/destination | **ALLOW**; DB still authenticates |
| Other Apps | Database | No granted need | **DENY** |
| User/VPN | App API | Via identity access gateway | **Policy ALLOW**; API verifies roles |
| User/VPN | Management | Except authorized admin channel | **DENY** |
| Admin via bastion | API/device management | Exact source, protocol, role, and MFA | **Audited ALLOW** |
| Permitted zones | Shared DNS | UDP/TCP 53 to managed resolver | **ALLOW** |
| Any zone | Unapproved paths to Data/Management | No rule | **DEFAULT DENY** |

**How to read the matrix:** `ALLOW` rows mean connections are permitted to cross that boundary; the target service still enforces authentication, authorization, and TLS. `DENY` rows express unnecessary connections. Rules should specify **source identity/asset** where supported by the enforcement point, avoiding entire CIDRs when only one host needs access.

### Vendor-Neutral Policy Expression

```yaml
policyId: zone-app-to-reporting-db
owner: reporting-team
environment: production
fromZone: application
fromWorkload: reporting-api
toZone: data
toAsset: reporting-db
protocol: tcp
destinationPort: 5432
decision: allow
reason: "Reporting API needs data access"
approval: "CHG-EXAMPLE-204"
reviewBy: "2027-02-28"
logging:
  connectionDecision: true
```

This is a **documentation template**, not valid YAML to run directly on every appliance. Enforcement platforms may support only CIDR/port; conditions such as `fromWorkload`, `reviewBy`, or `approval` require supplementary policy management and identity integration tools.

## 6. Technologies Implementing Security Zones

| Technology | Role | What Not to Assume |
|---|---|---|
| **VLAN / subnet** | Organizes broadcast domains and addressing; convenient boundary anchor | Separate VLANs do not block L3 flows if inter-VLAN routing is open |
| **VRF / routing domain** | Separates routing tables, controls routing across domains | Route isolation does not replace endpoint permission checks |
| **Router ACL** | Filters by IP, protocol, port per device capability | Stateless ACLs may require return rules; unaware of app permissions |
| **Stateful firewall** | Controls sessions, zone pairs, NAT, inspection, logging | ALLOW rules do not grant admin rights or replace TLS |
| **NGFW / IDS / IPS** | Classifies applications and detects/blocks attack patterns | Encryption, QUIC/ECH, throughput, and placement affect visibility |
| **Host firewall / distributed firewall** | Restricts traffic between hosts/workloads even in the same subnet | Requires consistent policy management and agent/host protection |
| **802.1X / NAC / RADIUS** | Authenticates wired/Wi-Fi access points, assigns roles/VLANs/dACLs | MAC allowlisting is not strong device authentication |
| **VPN / ZTNA / identity-aware proxy** | Grants access paths by user, device, app, context | Entering the VPN does not equal whole-network access |
| **Cloud security group / NACL** | Filters flows at NIC or subnet depending on platform | SGs and NACLs have differing stateful/stateless semantics |
| **Kubernetes NetworkPolicy** | Restricts pod ingress/egress when supported by CNI | Does not replace Kubernetes RBAC, service auth, or cloud IAM |
| **Service mesh / mTLS / API gateway** | Authenticates workloads and enforces service-layer policies | mTLS authenticates the service, not necessarily end-user permissions |
| **DNS policy** | Resolves internal names, blocks risky names per policy | DNS returning an IP does not grant connection rights; consider DoH and caches |

**Choose technology based on actual traffic paths and governance needs.** For example, two pods on the same node might bypass a perimeter firewall; two VPCs might have separate peering; workstations might join other networks while roaming; UDP and IPv6 might hit different rules than TCP/IPv4. Every path must be inventoried and tested.

### North–South and East–West Traffic

- **North–south:** entering/leaving the environment, e.g., Internet → DMZ or data center → Internet. Perimeter firewalls have clear impact here.
- **East–west:** between internal applications, servers, workloads, and zones. If overly permissive, attackers can move laterally after compromising one host.

**Microsegmentation** shrinks trust domains down to individual workloads or application groups, helping constrain east–west traffic. It still requires asset classification, rule ownership, and observability; labeling something "zero trust" without enforcement and testing creates no real boundary.

## 7. DMZ: Isolating Internet-Facing Services

A **DMZ (demilitarized zone)** hosts components that receive or process traffic from less-trusted networks, such as public reverse proxies, WAFs, or mail gateways. The goal is to prevent a compromise of a public service from yielding direct access to critical zones.

### Standard Web Application Model

```text
Internet
   |
   | HTTPS 443 to public address
   v
[Edge Firewall / DDoS Protection]
   |
   v
[DMZ: WAF + Reverse Proxy]
   |
   | HTTPS / mTLS to exact backend
   v
[Application Zone: API]
   |
   | Approved DB port
   v
[Data Zone: Database]

Directly blocked:
  Internet  -X-> Data / Management
  DMZ       -X-> Database
  Guest     -X-> Application / Management
```

The architecture can use managed load balancers and cloud-native WAFs rather than requiring physical DMZ hardware. The core requirement is **mandatory traversal through properly scoped enforcement points**, with no shortcuts from public endpoints to DBs or the control plane.

### Common DMZ Mistakes

1. Placing a reverse proxy in the DMZ while permitting `DMZ → Internal Any/Any`.
2. Attaching broad cloud IAM permissions or admin secrets to a public-facing service.
3. Skipping authentication between the reverse proxy and backend because "both are internal."
4. Allowing DMZ servers to open administrative sessions directly to all servers.
5. Controlling only inbound traffic while leaving DMZ outbound wide open to the Internet and other subnets.
6. Exposing a public IP with direct NAT to a backend or control plane, bypassing intended policies.

Place controls on **inbound, outbound, and east–west** flows appropriate to function—alongside patching, hardening, authn/authz, TLS, and contextual logging.

## 8. User, Guest, Wi-Fi, VPN, and Management Zones

### Users and Guests Have Different Trust Levels

Managed employee devices can access internal applications by role. Unverified guest/BYOD devices should typically connect only to the Internet via a restricted channel. Tools include:

- **802.1X/EAP/RADIUS** to authenticate users/devices before assigning VLANs or roles.
- **NAC posture** to check device health where supported by the platform.
- **Guest isolation**, limiting client-to-client talk and blocking internal infrastructure.
- **Zone-based ACLs/firewalls** to enforce boundaries even after SSID or VLAN separation.

**MAC addresses** can be spoofed or randomized; MAC allowlists are only a supplementary control, never sole grounds to admit a device into the management zone.

### VPN Is an Access Path, Not Administrative Authority

A valid VPN account may need access to a reporting app but should never implicitly reach database servers or network gear. With **split tunneling**, know which routes traverse the VPN and where DNS resolves; with **full tunnel**, still restrict access by application/role. Check internal DNS, DoH, routes, and VPN policies to avoid leaking internal names or creating unintended access paths.

### Management Zones Need Special Protection

The management zone can contain hypervisor UIs, switches/routers, firewalls, the Kubernetes API, bastions, authorization systems, and the cloud control plane. One account here often impacts many systems.

Common design: allow connections only from a **bastion/identity-aware gateway**, require strong authentication, authorize per operation, record session audits, and restrict time/source access. Separate the **management plane** from the **data plane**; do not reuse shared admin accounts/SSH keys across all hosts when role scoping is possible.

## 9. Zones in Cloud and Hybrid Networks

Clouds offer many ways to build and protect zones: **VPCs/VNets, subnets, route tables, security groups, network ACLs, private endpoints, workload identities, cloud firewalls**, and policy management platforms. These primitives do not create secure zones automatically if routes/peering/transit are open and IAM is overly broad.

| Scenario | Design Risk | Controls to Inspect |
|---|---|---|
| VPC A peering VPC B | New path letting workloads reach unintended subnets | Routes, SG/NACL, firewalls, identity, and approved flows |
| Transit gateway / hub-spoke | A hub can interconnect seemingly independent networks | Route segmentation, inter-spoke policies, logs |
| Public load balancer to private backend | Overly broad backend policy or public endpoint bypass | Listeners, target groups, SGs/firewalls, WAF, TLS |
| Private endpoint to managed service | "Private" path mistaken for automatic authorization | IAM, endpoint policies, resource policies, DNS/routes |
| Multi-namespace Kubernetes | Treating namespaces as default network isolation | CNI supporting NetworkPolicy, default deny, pod-to-pod policies |
| Hybrid VPN / dedicated link | VPC has broad routes into management or data center | Prefix/route advertisements, firewall zones, DNS forwarding |
| Multi-account/subscription | IAM/roles and resource sharing crossing environments | Guardrails, identity boundaries, control-plane logs, policy ownership |

In Kubernetes, a NetworkPolicy only takes effect when the network plugin enforces the required fields. Absence of policy does not mean pod-to-pod traffic is blocked. Additionally, ingress and egress rules are evaluated independently; a flow may need permission on **both the sending and receiving sides** depending on active policies.

### Cloud Does Not Replace Threat Modeling

When threat modeling, map both the **cloud control plane** and management API services. Many weaknesses do not originate from L3/L4 paths: a workload with IAM permission to create roles or read broad secrets still poses major risk even inside a private subnet. Combine security zones with RBAC/IAM, workload identity management, and auditing.

## 10. Baseline Services and Frequently Overlooked Flows

A default-deny design can break systems if baseline services are forgotten:

| Dependency | Why Needed | Control Approach |
|---|---|---|
| **DNS** | Resolve internal/public service names | Only to approved resolvers; consider UDP/TCP 53, split DNS, DoH/DoT |
| **Time sync / NTP** | Clocks for TLS, tokens, logs, and apps | Only to managed time sources |
| **IdP / Directory / PKI** | Sign-in, certificate verification, token issuance/checks | Minimal auth flows, identity policies |
| **Monitoring / Log collector** | Investigation and IDS/IPS detection | One-way push where appropriate; collector access controls |
| **Backup / Restore** | Incident and data recovery | Least privilege, separate restore path, limit propagation risk |
| **Update / Artifact registry** | Software/container image updates | Managed proxy or egress allowlist |
| **Health check / Load balancer** | Verify backend readiness | Open only from official probes to health endpoints |
| **Service discovery / message broker** | Applications communicating with dependent services | Restrict to exact workloads, ports, and identities |

For instance, DNS over UDP 53 may work while certain valid queries require TCP 53; blocking TCP creates unpredictable failures. Likewise, filtering only IPv4 leaves IPv6 flows open. Zone designs must examine IPv4, IPv6, overlays, NAT, and service discovery mechanisms.

## 11. Common Threats and Mistakes

Security zones aim to reduce the likelihood and impact of attack chains. Use STRIDE and attack-path analysis at each boundary.

| Risk | Assumption or Mistake | Potential Consequence | Mitigation |
|---|---|---|---|
| **Lateral movement** | User zone allowed to reach the entire server zone | One compromised endpoint widens attack paths | Least privilege, east–west controls, endpoint protection |
| **Zone bypass via route/peering** | Believing separate subnets/VPCs isolate automatically | Flows bypass the intended PEP | Audit routes, peering, tunnels, overlays, path logs |
| **DMZ used as pivot** | DMZ broadly allowed into Data/Management | Compromised public service spreads deeper | Block DMZ → DB/Admin by default, open only needed backends |
| **IP/device spoofing** | Treating IP/MAC as strong identity | Erroneous access granted into zones | 802.1X, service identity, destination authentication |
| **VPN account abuse** | Treating VPN membership as admin privilege | Access to management/control plane | Per-user/device/resource access, MFA, PAM |
| **Unauthorized policy edits** | Overly broad firewall/cloud admin permissions | Disabling boundaries or opening backdoors | IAM/RBAC, separation of duties, audits, change control |
| **Compromised DNS/baseline systems** | Resolvers, IdPs left unprotected | Traffic redirection, outages, identity theft | Dedicated shared-services zone, TLS, DNS security, least privilege |
| **IDS/IPS blind spots** | Monitoring only at Internet perimeter | Misses anomalous east–west traffic | Boundary sensors/flow logs, service/identity audits |
| **Rule creep** | No owners, expirations, or testing | Policies silently expand over time | Rule lifecycle, automated reviews, recertification |
| **Overly coarse zoning** | All apps placed in one huge server zone | Systems inside the zone over-trust each other | Sub-zones or microsegmentation |

**Do not equate reaching a port with privilege escalation.** A new network path increases risk, but concluding Elevation of Privilege requires evidence that the actor can perform unauthorized actions. Therefore, threat models should document both network paths and authorization controls.

### STRIDE Viewed from Zone Boundaries

- **Spoofing:** forging host/service identities or source addresses to slip past IP-reliant policies.
- **Tampering:** altering routes/firewall rules, DNS, or proxy configs to divert paths.
- **Repudiation:** lacking allow/deny decision logs or failing to track who modified rules.
- **Information Disclosure:** user/guest zones reading internal data or telemetry.
- **Denial of Service:** accidentally blocking baseline services or flooding gateways.
- **Elevation of Privilege:** combining an over-permissive network path with authorization flaws to control admin APIs/DBs/control planes.

## 12. Monitoring and Intrusion Detection Across Zones

Segmentation is effective when you can verify **which paths traffic actually takes** and **which rule made the decision**. Collect relevant telemetry from firewalls, ACLs, DNS, VPN/ZTNA, NAC/RADIUS, cloud flow logs, IDS/IPS, service meshes, and application audits.

### Important Telemetry Fields

| Field | Purpose |
|---|---|
| Timestamp, device, interface/zone | Know where and when traffic was observed |
| Source/destination IP, port, protocol, direction | Map flows to zones and services |
| NAT translation, routing context, IPv4/IPv6 | Identify true names/addresses at the enforcement point |
| Source/destination zone, rule ID, action, policy version | Trace allow/deny decisions |
| User/device/workload identity where available | Avoid conflating multiple principals behind one IP |
| Session ID, bytes, duration, connection state | Distinguish new flows, existing flows, and anomalies |
| Correlation ID with proxy/app/IAM | Verify whether network access led to business operations |

Never log raw tokens, passwords, or secrets. Protect telemetry itself, as it reveals network topology, server addresses, and user behavior.

### Detections Should Align with the Zone Matrix

Suggested alerts:

- Guest zone achieves **accepted** connections to App/Data/Management, violating the matrix.
- Non-DB-authorized workloads repeatedly probing TCP 5432 in the Data zone.
- Employee machines initiating many new connections to admin ports in unauthorized zones.
- DMZ communicating with the control plane or unlisted internal subnets.
- A firewall rule or cloud security group expanding from a narrow source to `0.0.0.0/0` or `::/0` on a sensitive service.
- Sudden `DENY` spikes right after deployment: could be scanning or a **legitimate app missing a rule**.
- A boundary stops sending logs or flow records; "no alerts" may mean a broken sensor/collector.

Anomalies are investigation leads, not proof of malware. Correlate with deployment schedules, change tickets, legitimate traffic, workload identities, applications, and asset permissions.

## 13. Security Zone Design and Deployment Process

### Step 1 — Inventory Assets and Owners

List hosts, applications, containers, subnets, VLANs, VPCs/VNets, data classifications, IAM principals, Wi-Fi gear, VPNs, DNS, and entry points. Assign owners, production/staging environments, criticality, and uptime needs. Do not mix test and production merely because they share addresses or operations teams.

### Step 2 — Diagram Required Flows

Use data flow diagrams: `source → PEP → destination`, recording **business purpose**, protocol/port, TLS/mTLS, identity, DNS, timing, management channels, and dependencies. Existing traffic does not prove approval.

### Step 3 — Group into Suitable Zones

Assign assets to zones by role, risk, and protection needs. Identify areas needing extra separation (sensitive DBs, management, payment services, backups) and prohibited paths. Choose manageable granularity—avoid creating dozens of zones lacking owners and policies.

### Step 4 — Build the Zone-to-Zone Matrix

For each zone pair, decide **specific ALLOW** or **DENY** for new connections. Specify source, destination, port/protocol, and identity/context if supported. State default actions, rule precedence, and how stateful/stateless handling affects return traffic.

### Step 5 — Design PEPs and Paths

Inspect routing/VRFs, L2 paths, NAT, peering, transit, private endpoints, VPNs, host firewalls, and cloud network policies. Ensure no paths bypass PEPs; define who manages rules and logs.

### Step 6 — Test and Roll Out in Phases

Test in lab/staging, use observation modes before broad deny where suitable, and deploy canary rollouts with full logging and rollback plans. Check permitted flows, blocked flows, DNS/NTP/identity impacts, IPv6, backup services, timeouts, and stale sessions.

### Step 7 — Monitor and Review

Compare flow logs against the matrix, track time-bound exceptions, remove unused rules, and re-verify when apps change endpoints, add cloud peers, shift VPNs, or launch services. Maintain **version, ticket, owner, rationale, and review date** for rules.

### Policy Log Template

```yaml
ruleId: SEG-APP-DATA-015
fromZone: APP
fromAsset: reporting-api
toZone: DATA
toAsset: reporting-db
service: tcp/5432
decision: allow
owner: platform-team
businessReason: "Reporting API requires data access"
ticket: "CHG-DEMO-015"
expiresOrReviewAt: "2027-02-28"
logDecision: true
rollbackPlan: "Restore previously verified policy version"
```

This template is for operational documentation, not a standard config file for any specific firewall or cloud provider.

## 14. Practice: Testing Three Critical Boundaries

### Lab Context

Suppose an organization has the zones and subnets from Section 5. Add an employee host `10.10.20.25`, a guest device `10.10.10.25`, a reverse proxy `10.10.30.10`, an API `10.10.40.20`, and a database `10.10.50.30`. All are **illustrative data for an authorized test environment**.

**Task 1:** Allow Internet to reverse proxy TCP 443; block direct Internet access to API and DB.

**Task 2:** Allow reverse proxy to call API TCP 443 and only API to call DB TCP 5432; block User/Guest machines from calling DB directly.

**Task 3:** Ensure users do not gain admin privileges merely by having a network/VPN path; check authorization in the application and at the management plane.

### Security Invariants to Preserve

```gherkin
Feature: Security zone boundaries are enforced

  Scenario: Public client can reach only approved ingress
    Given an Internet client without internal network access
    When it opens a new connection to the public reverse proxy on TCP 443
    Then the approved ingress path is allowed
    And direct connections to the private database are denied

  Scenario: Guest Wi-Fi cannot enter internal security zones
    Given a guest device in the guest zone
    When it attempts a new connection to the database or bastion
    Then segmentation policy denies the connection
    And the correct deny rule is logged

  Scenario: Reporting API can reach its own database
    Given the authorized reporting API workload in APP zone
    When it connects to reporting DB on TCP 5432
    Then the network path is allowed
    And database credentials and permissions are still required

  Scenario: Another workload cannot access reporting DB
    Given a different workload without an approved database dependency
    When it opens a new connection to reporting DB on TCP 5432
    Then the new connection is denied
    And no database session is created

  Scenario: Network access does not authorize admin operations
    Given a viewer with a valid VPN session
    When the viewer requests an administrator-only action
    Then the application denies the operation
    And protected state remains unchanged
```

### Recording Test Evidence

| Test Case | Expected Network Result | Evidence to Collect |
|---|---|---|
| Internet → reverse proxy 443 | ALLOW | TLS handshake, rule ID, reverse proxy log |
| Internet → DB 5432 | DENY | Firewall deny or no route, no DB session |
| DMZ → API 443 | Source-restricted ALLOW | Rule match, TLS/mTLS, API log |
| Guest → Management | DENY | Zone/ACL decision, no session created |
| Unapproved App → Data | DENY | Policy log, DB rejects/receives no connection |
| Viewer → admin API | DENY at authorization | `403` or equivalent code, audit, unchanged state |

Do not rely solely on a connectivity probe timing out: timeouts can also stem from missing routes, powered-off hosts, or firewall drops. **Pinpoint the actual rejection point** via routes, policy hits, and destination logs. In a `403` case, traffic successfully traversed the network and was properly rejected by application permissions.

### Inspecting Paths in the Lab

The commands below are strictly for observation on authorized hosts:

```bash
# Check addresses and routes on Linux
ip address
ip route

# Check whether internal DNS returns the expected assigned endpoint
getent hosts reporting-db.internal.example

# Test an HTTPS endpoint in the lab (substitute an authorized name)
curl -v https://reporting.internal.example/
```

Successful DNS resolution does not prove the APP-to-DATA policy is correct. `curl -v` cannot verify the entire zone matrix; combine it with enforcement-point logs and tests from separate identities/network zones.

## 15. Diagnosing Broken or Bypassed Security Zones

| Symptom | Hypothesis | Check Direction |
|---|---|---|
| Client resolves DNS but cannot connect to API | Wrong route, firewall/ACL, or source/zone policy | Inspect routes, rules, interfaces, NAT, and session logs |
| App connects to API but not DB | APP → DATA flow unpermitted or DB auth failure | Distinguish TCP timeout/refused from DB auth error |
| Only some VPN users fail | Different role, posture, route, split DNS, or group policy | Compare identity, VPN profile, DNS resolver, and routes |
| Guest reaches internal host | Guest isolation unenforced or bypass path exists | Check VLANs, routing, ACLs, VPN/overlays, and host firewalls |
| Existing connections persist right after rule deploy | Stateful sessions retained from earlier | Check session table, re-evaluation policy, and timeouts |
| Cloud app bypasses central firewall | Peering/private endpoint/route outside PEP | Check route tables, SGs/NACLs, and flow logs |
| Only IPv6 passes while IPv4 is blocked | Missing IPv6 policy or different route | Check AAAA records, IPv6 ACLs/firewalls, dual-stack parity |
| IDS misses east–west traffic | Sensor only at perimeter, TLS/overlay, or bad SPAN | Check flow collection, service mesh, cloud logs, and agents |
| Firewall logs ALLOW, yet API returns `403` | Network policy passed; app denied permission | Check authentication/authorization; do not widen firewall |
| DNS TTL expires and IP change breaks FQDN rules | Vendor-specific IP/FQDN sync mechanisms | Check resolver, TTL, FQDN policy objects, CDN |
| Unexpected `DENY` after zone split | Missing baseline dependency or new environment | Verify owner, DNS/NTP/IdP/log flows, change tickets |

An effective triage sequence traces **hostname → DNS → IP → route → PEP/rule → TCP/UDP → TLS → authentication/authorization → application**. Record source zone, destination zone, protocol, timestamp, identity, rule ID, and policy version so you never modify the wrong control layer.

## 16. Guided Review Questions

1. **Are VLANs and security zones the same thing?**  
   No. VLANs split Layer 2 broadcast domains; security zones define asset groups sharing policies. VLANs can help build zones, but ACLs/firewalls or enforcement points are needed to restrict cross-zone connections.

2. **If database and backend sit in two subnets, is the database immediately safer?**  
   Not enough. If subnets route freely, add policies allowing only exact sources/destinations/ports plus database authorization.

3. **Why shouldn't the DMZ directly access all internal systems?**  
   Public components face higher attack risk; broad connectivity turns them into pivots into Data or Management.

4. **Does a user on VPN inside the internal network gain administrative rights?**  
   No. VPN is a transport channel; permissions must be authenticated and checked at service gateways and apps/control plane.

5. **When using cloud security groups, is IAM still needed?**  
   Yes. Security groups restrict network flows, whereas IAM determines which actions a workload/user can perform on resources.

6. **Does an increase in deny logs after rollout prove the policy is working well?**  
   Not necessarily. It may be malicious traffic, or it may be accidentally blocking DNS, IdP, health checks, or business dependencies.

7. **Why is microsegmentation needed inside a large application zone?**  
   Workloads have distinct needs; narrowing east–west paths reduces impact if one workload is compromised.

8. **Is the enforcement point more important than the zone name?**  
   Policies have no effect if flows take an alternate path bypassing the PEP. Inspect routes, overlays, peers, and host policies.

## 17. Security Zone Design Checklist

- [ ] Asset inventory includes owners, environments, data sensitivity, and business justification for every flow.
- [ ] Zones are defined by function/risk with clear criteria, not merely VLAN/subnet names.
- [ ] Public ingress, user/guest, application, data, management, and shared services are separated as needed.
- [ ] Diagrams cover north–south, east–west, VPN, cloud peering, private endpoints, and overlays.
- [ ] Zone matrix defines permitted new connections; sensitive boundaries apply appropriate default deny.
- [ ] Every rule specifies source, destination, protocol, port, identity where supported, owner, and business reason.
- [ ] IPv4/IPv6, NAT, return traffic, DNS, NTP, IdP, backups, and monitoring are accounted for.
- [ ] Every flow is verified to traverse actual PEPs; no side routes bypass policy.
- [ ] Management and control plane require strong identity, MFA/RBAC/PAM, and proper auditing.
- [ ] Firewalls/SGs/NetworkPolicies work alongside service authentication and authorization.
- [ ] Positive/negative tests, allow/deny monitoring, IDS/IPS, and rollback plans are in place.

## Conclusion

A **security zone** is a policy-design unit that separates assets with differing roles and risks. Segmentation effectiveness lies not in the count of VLANs or subnets, but in **precisely scoped permitted paths, unbypassable enforcement points, verified identities, and violation detection**. Combining a zone matrix, firewalls/ACLs, NAC/Wi-Fi, VPN/ZTNA, DNS, IDS/IPS, IAM/RBAC, and monitoring produces a network architecture capable of containing impact when a device or service is compromised.

**Further Reading:** NIST SP 800-207 (*Zero Trust Architecture*), NIST SP 800-41 Rev. 1 (*Guidelines on Firewalls and Firewall Policy*), NIST SP 800-125B (*Secure Virtual Network Configuration for Virtual Machine Protection*), NIST SP 800-82 (*Guide to Operational Technology Security*), and CIS Controls on Network Infrastructure Management and Network Monitoring and Defense. Check firewall/security group syntax and behavior, NetworkPolicy capabilities, routing/NAT, and identity support for each deployed platform.
