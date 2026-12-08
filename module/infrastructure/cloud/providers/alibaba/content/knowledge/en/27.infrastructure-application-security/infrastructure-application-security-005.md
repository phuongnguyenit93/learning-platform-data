# Cloud Firewall and Network Boundary Traffic Control

A Java system on Alibaba Cloud might use ECS or ACK to run Spring Boot, ALB to receive HTTPS, RDS to store data, OSS to hold files, and a NAT Gateway to connect to external services. Even with servers placed inside a VPC and attached to security groups, the system still has **network boundaries** that require control: Internet inbound to public resources, application outbound to the Internet, cross-VPC connectivity, and internal communication flows. Without controls, a compromised host could call external command-and-control servers, scan other VPCs, or exfiltrate data; conversely, overly broad or misordered policies can sever Java services from legitimate dependencies.

**Alibaba Cloud Cloud Firewall** is a centrally managed firewall service supporting connection control and intrusion detection/prevention at boundary points matching your topology. This lesson belongs to the **Infrastructure and Application Protection** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, aligned with designing and operating accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, and event integrations securely, scalably, observably, and cost-effectively. The focus is not "open ports until tests pass," but **defining valid flows, enforcing policies at the right boundary, observing before blocking, and verifying actual paths**.

Supported capabilities, Regions, and firewall types depend on **edition, billing mode, and network architecture**. Examples are sandbox learning scenarios, not production change playbooks to run without risk assessment.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **north–south traffic** (Internet ↔ cloud system), **east–west traffic** (between internal networks/resources), and **egress** traffic via NAT.
2. Choose Internet Firewall, NAT Firewall, VPC Firewall, or security groups / "internal firewall" per traffic path, recognizing when traffic **does not traverse** Cloud Firewall.
3. Understand ACL evaluation order, Allow/Monitor/Deny actions, priority rules, and a critical detail: **Cloud Firewall ACLs permit unmatched traffic by default**.
4. Distinguish ACLs from IPS/threat intelligence, WAF, Anti-DDoS, security groups, Kubernetes NetworkPolicies, and RAM permissions.
5. Design least-privilege inbound/outbound policy sets without disrupting management paths, DNS, updates, monitoring, and service dependencies.
6. Roll out changes safely: inventory → measure traffic → Monitor → specific rules → scoped deny → verify → rollback.
7. Use traffic logs, IPS events, operation logs, and SLS to investigate allow/drop decisions, monitor risks, and control costs.
8. Practice protecting a Spring Boot application on ECS/ACK, testing normal and blocked cases, and troubleshooting failures layer by layer.

## 2. What Is a Network Boundary and Why Protect It?

In the cloud, a private IP address does not guarantee safety. An ECS without a public IP can still **initiate outbound Internet connections via a NAT Gateway**; two private VPCs can communicate via Cloud Enterprise Network (CEN), VPC peering, or hybrid links; an ACK Pod can reach RDS using private addresses. Always ask **who initiates the session, through what path, and to which resource**.

| Traffic Type | Example | Protection Goal |
|---|---|---|
| **Inbound north–south** | Internet client → EIP/ALB/CLB/public ECS | Reduce exposed service surface; publish only required ports/sources |
| **Outbound north–south** | ECS/Pod → public services, OSS public endpoints, package registries | Block malicious domains/IPs, restrict outbound traffic and exfiltration |
| **NAT egress** | ECS without public IP → Internet NAT Gateway → SaaS API | Govern shared outbound paths for private workloads |
| **Cross-VPC east–west** | App VPC → Data VPC via CEN | Block unauthorized lateral access, segment trust zones |
| **Hybrid path** | VPC ↔ IDC/on-prem via VBR/CEN | Control connectivity across the cloud–datacenter boundary |
| **Intra-VPC internal** | API ECS → RDS in same VPC, Pod → Pod | Prefer security groups / NetworkPolicy / NACL and appropriate internal controls |

**Do not infer that every packet inside the same VPC traverses VPC Firewall.** Specific VPC Firewall coverage depends on CEN/transit router/peering topology and traffic diversion configuration. For direct intra-VPC traffic not crossing a protected boundary, use security groups, NACLs, or Kubernetes NetworkPolicies depending on the layer. Certain intra-VPC segmentation features have specific prerequisites; always verify path diagrams and Region/edition documentation.

## 3. Overview of Cloud Firewall Types

Per Alibaba Cloud Cloud Firewall documentation, distinguish four control categories:

| Type | Typical Traffic Path | Prerequisites | Do Not Expect |
|---|---|---|---|
| **Internet Firewall** | Traffic crossing the Internet boundary of protected public assets | Enable protection per supported asset/IP; inbound/outbound rules | Managing every private intra-VPC packet or unprotected assets |
| **NAT Firewall** | Private ECS/ACK/ECI to Internet **via an Internet NAT Gateway with NAT Firewall attached** | Supported gateway, route/Region, active firewall | Observing egress that bypasses this NAT Gateway |
| **VPC Firewall** | Inter-VPC, VPC–IDC/hybrid via CEN/VBR/peering in supported topologies | Edition, proper route/attachment and traffic diversion; cross-account auth if needed | Automatic segmentation of all Pod–Pod / same-VPC traffic not crossing the boundary |
| **Internal firewall / Security Group Control** | ECS inbound/outbound traffic by security group | Security group attached to ENI/instance; rules published | Equivalent to an inline VPC firewall for all internal traffic |

The product may also provide **DNS firewall**, explicit proxy, and extended capabilities depending on edition. Do not assume they are active merely because the account purchased Cloud Firewall. Choose features based on actual traffic flows and support conditions.

### 3.1. Network Flow Diagram

~~~mermaid
flowchart LR
    NET["Internet"] -->|"Inbound HTTPS"| IF["Internet Firewall"]
    IF --> ALB["Public ALB/CLB or public ECS"]
    ALB --> API["Spring Boot on ECS/ACK"]
    API -->|"Private SQL"| RDS["Private RDS"]
    API -->|"Egress via NAT"| NAT["Internet NAT Gateway"]
    NAT --> NF["NAT Firewall"]
    NF --> EXT["External SaaS / update repository"]
    API -->|"CEN / TR"| VF["VPC Firewall"]
    VF --> OTH["Other VPC / IDC"]
    SG["Security Group / NetworkPolicy"] -. "Internal resource controls" .-> API
    SG -. "Protects RDS path" .-> RDS
~~~

This diagram depicts **logical control points**, not a guaranteed device ordering across every topology. For some public load balancers, supported asset/forwarding paths and Internet Firewall enablement must be verified in the console. NAT Firewall may deploy via product-managed redirection/attachment. Never edit production route tables based solely on an illustrative diagram.

### 3.2. Cooperating Layers

- **RAM/STS**: who may create/edit firewalls, ECS, VPC, NAT, routes, and read logs.
- **VPC routes/vSwitches/NACLs**: which paths traffic can take and subnet segmentation.
- **Security groups**: inbound/outbound filtering at the ENI/instance level by port and source/destination.
- **Cloud Firewall ACL**: controls flows at protected boundaries via allow, monitor, or deny.
- **Cloud Firewall IPS**: detects exploits/attacks using threat intelligence and signatures with separate modes.
- **WAF**: L7 HTTP/HTTPS web application defense against bots, SQL injection, and anomalous requests.
- **Anti-DDoS**: mitigates volumetric attacks to preserve public availability.
- **Java application**: JWT/OIDC, RBAC/ABAC, input validation, rate limiting, secure headers, query-level authorization.

**An Allow firewall rule does not prove an application endpoint is secure.** Conversely, a firewall Deny can make an API appear "unable to reach RDS," yet the actual root cause could still be a security group, route, DNS, or JDBC credentials.

## 4. Support Scope and Edition Selection

Alibaba Cloud Cloud Firewall offers multiple purchasing options:

| Offering Type | Common Scope per 2026 Docs | Caveats |
|---|---|---|
| **Pay-as-you-go** | Internet/NAT and VPC Firewall billed by enabled features/units | Charged per instance, traffic, features, and applicable policies |
| **Premium subscription** | Suited for north–south focus; Internet and NAT Firewall | **Does not support VPC Firewall** per edition comparison table |
| **Enterprise subscription** | Internet/NAT/VPC, enterprise scope and inter-VPC links | Higher cost, quotas, and bandwidth; requires topology planning |
| **Ultimate subscription** | Larger-scale enterprise capabilities | Not every feature/Region is available by default |

Effective **October 15, 2025**, documentation describes Billing 2.0 for new purchases; existing customers may remain on Billing 1.0. Therefore, verify the exact **billing mode, instance specification, bandwidth/traffic, rule quotas, log analysis, and supported Regions** on your active account. Never commit budgets based on list prices from another Region or older billing model.

Counting **firewall instances** under Billing 2.0 depends on type: Internet Firewall is typically per protected Region; NAT Firewall per NAT Gateway; VPC Firewall per corresponding connection/transit router/VPC peering; multi-account setups may add member-based instance counts. Network topology, gateway counts, and Regions directly affect billing.

### 4.1. Questions to Answer Before Purchasing or Enabling

1. Do we need protection for public IPs, NAT egress, or CEN/peering?
2. Are the deployment Regions of ECS/ACK/NAT/Transit Router in the **supported Regions** list?
3. Are the ALB/CLB/EIP/NAT/VPC topology types visible and supported in the Cloud Firewall console?
4. What is the actual peak bandwidth, including promotional spikes or batch transfers?
5. What are the quotas for policies, IP address books, log analysis/SLS, and member accounts?
6. Is there an approved out-of-band management path and rollback plan before enabling VPC/NAT firewall?

## 5. Critical Rule: Enabling a Firewall Does Not Mean Default-Deny

This is the most common misconception: Cloud Firewall documentation explicitly states that **when no ACLs are configured**, traffic traversing Internet/NAT/VPC firewalls is **allowed by default**. With ACLs configured, the firewall evaluates rules in **priority order**; on the first match it executes the action and stops; **if no rule matches, traffic is still Allowed**. <u>Therefore, enforcing "allow only required sources/ports" requires explicit deny rules at the end.</u>

~~~mermaid
flowchart TD
    PK["Traffic traverses protected firewall"] --> RULE["Evaluate ACLs by priority order"]
    RULE --> MATCH{"Rule matches?"}
    MATCH -->|"Yes"| ACT["Allow / Monitor / Deny per rule"]
    MATCH -->|"No"| NEXT{"More rules?"}
    NEXT -->|"Yes"| RULE
    NEXT -->|"No"| ALLOW["ACL default Allow"]
    ACT --> STOP["Stop ACL evaluation"]
~~~

**Important note:** "ACL default-Allow" applies to **access-control policy evaluation** and does not mean **IPS** will ignore malicious traffic. The IPS threat engine has separate modes and rules; a request may also be blocked by security groups, WAF, or other controls. Never infer from "Cloud Firewall defaults to Allow" that all network paths are unrestricted.

### 5.1. Components of a Rule

| Field | Meaning | Illustrative Example |
|---|---|---|
| Source | IP/CIDR, IP address book, and in some modes region | `198.51.100.0/24` |
| Destination | IP/CIDR, address book, domain, or region depending on boundary/mode | `203.0.113.20/32` |
| Protocol | TCP, UDP, ICMP, ANY, or app protocol when supported | TCP |
| Destination port | Single port, port range, or ANY | TCP 443 |
| Application | HTTP/HTTPS/TLS or other protocol recognition if supported | HTTPS |
| Direction/boundary | Inbound/outbound at Internet, NAT, or inter-VPC | Internet Inbound |
| Action | Allow, Monitor, Deny/Drop | Monitor |
| Priority | Priority value/group; lower numbers take higher priority | 1 before 50 |
| Validity/enable | Active, scheduled, or time-bounded if supported | Enabled, Always |
| Owner/change ID | Purpose, ticket, owner | `SEC-CHG-001` |

IPs `198.51.100.0/24` and `203.0.113.0/24` are **documentation-reserved ranges**, not real production IPs. In live accounts, replace them with verified CIDRs and explicit allowlists. Supported rule fields vary across firewall types: for instance, Internet inbound and NAT outbound differ in region matching; domain matching also depends on application identification.

### 5.2. Allow, Monitor, and Deny Actions

| Action | Does Traffic Pass? | When to Use |
|---|---|---|
| **Allow** | Yes, if other layers also permit it | Explicitly approved flow |
| **Monitor** | **Yes**; only logs/records matches | Canary/observation before blocking, discovering hidden dependencies |
| **Deny / Drop** | No, if rule matches and is active | Prohibit destinations, ports, sources, or all traffic outside allowlists |

**Monitor is not a "soft protection" mode that partially blocks attacks.** It permits traffic while collecting match evidence so you can evaluate impact before switching to Deny. UI labels for Deny/Drop may vary across boundaries and versions; confirm the exact stored action.

### 5.3. Rule Ordering and Policy Propagation Time

Per ACL documentation, **lower priority numbers are evaluated first**; specific/high-frequency rules should precede broad rules. Example:

| Priority | Source | Destination | Port | Action |
|---:|---|---|---|---|
| 1 | Approved gateway IP | Public service IP | TCP 443 | Allow |
| 10 | Approved monitoring IP | Public service IP | TCP 443 | Allow |
| 50 | ANY | Public service IP | ANY | Deny |

**Never invert the order** to place Deny ANY at priority 1 and Allow at 10, because the first rule drops all traffic before specific allows are reached. Notice the Deny rule scopes destination to the **public service IP** rather than the entire cloud account to avoid blocking unrelated assets.

Creating, editing, or deleting ACLs takes time to deploy to the engine: documentation notes **several minutes** (overview pages mention around three minutes; rule config pages mention three to five minutes). Do not test immediately and conclude a policy failed; verify rule status, propagation delay, and actual traffic logs.

## 6. Internet Firewall: Controlling Public Assets

Internet Firewall applies to the **public Internet boundary** of supported resources that have **protection enabled**. An IP listed in the asset table with **Unprotected** status may bypass expected ACL/IPS enforcement and omit firewall traffic logs.

### 6.1. Public HTTPS Scenario

Suppose a Spring Boot service sits behind a public ALB and only needs HTTPS 443 exposed. Design:

1. Inventory actual public resources: ALB/EIP/CLB/ECS and ingress IPs; verify supported asset lists.
2. Enable firewall protection for the **target resources and Regions**.
3. Observe inbound traffic for 7–14 days (indicative window; align with business cycles).
4. Allow TCP 443 to public frontends, plus health checks/monitoring from trusted sources only if required.
5. Block unauthorized ports with scoped Deny rules; never expose databases, JMX, SSH, or Actuator publicly.
6. Configure backend **security groups** to accept traffic only from trusted ingress components, never exposing port 8080 directly to the Internet.
7. Use WAF for L7 controls (bots, SQLi/XSS/HTTP abuse) and Anti-DDoS aligned with availability risk.

**Do not assume** inbound HTTPS traffic can always be matched by domain via the `Host` header inside encrypted requests. Matching fields require firewall recognition, and encrypted traffic depends on TLS inspection / application identification modes.

### 6.2. Console Navigation Overview

Current product docs use navigation paths similar to:

- **Firewall → Internet Firewall**: inspect assets and protection status.
- **Protect → Access Control → Policy Configuration → Internet Border**: create inbound/outbound ACLs and set priorities.
- **Prevention Configuration → IPS Configuration**: configure threat engine mode per scope.
- **Detection & Response → Log Audit / Log Analysis**: inspect traffic and security events.

Menu names vary by UI version and edition. **A new rule does not replace enabling protection on the asset.** If traffic still passes after a Deny rule, first check whether the asset is **Protected**, the rule is **Enabled**, and deployment completed.

## 7. NAT Firewall: Controlling Outbound Internet Traffic for Private Assets

ECS or ACK workloads without public IPs can still send data outbound via an **Internet NAT Gateway**. NAT Firewall protects **traffic traversing a NAT Gateway with firewall attached**, which is especially useful for blocking malicious domains, data exfiltration, and C2 connections.

~~~mermaid
flowchart LR
    POD["ACK Pod / private ECS"] --> ROUTE["VPC route"]
    ROUTE --> NAT["Internet NAT Gateway"]
    NAT --> FW["NAT Firewall"]
    FW --> API["HTTPS SaaS API"]
    FW -. "Deny" .-> BAD["Known malicious host"]
    LOG["NAT traffic logs"] -. "Observe" .-> FW
~~~

This covers **egress via that NAT Gateway**. If a service uses internal endpoints, another gateway, an explicit egress proxy, or another Internet path, NAT Firewall on this gateway **may not see** that traffic. Having policies alone is insufficient: verify **route tables / egress topology** and firewall status.

### 7.1. Why Egress Allowlisting Is Harder Than Inbound

A Java application may call:

- Alibaba Cloud OSS via public or internal endpoints.
- Alibaba Cloud OpenAPIs such as STS, KMS, or management endpoints.
- Payment providers, SaaS webhooks, and partner APIs.
- Container registries, package repositories, NTP/DNS depending on architecture.
- Observability/error-reporting endpoints and certificate checks (CRL/OCSP) depending on client/policy.
- AI model/service APIs in other Regions depending on product configuration.

Applying Deny ANY too early lets Pods start, yet **image pulls, key rotation, log shipping, payments, or token retrieval** silently break. Build an outbound destination inventory listing FQDN/IP/port, owner, criticality, and IP volatility.

### 7.2. Domain Allowlists Do Not Imply Static IPs

SaaS providers frequently use CDNs, DNS load balancing, and rotating IPs. Domain matching at the firewall relies on DNS/application visibility, engine mode, and TLS recognition. If a domain is unrecognized, a **Loose ACL engine** may permit traffic to favor availability. Switch to **Strict** only after understanding the impact on unknown traffic and thorough testing; do not assume Strict is universally safe across all protocols.

Do not hardcode dynamic public IPs from a single `nslookup` as a long-term solution. Prefer product-supported domain/IP address books; if strict HTTP host/path control is legally or technically required beyond NAT ACL capabilities, use a dedicated egress proxy/gateway.

### 7.3. Recommended NAT Egress Workflow

1. Verify SNAT entries and confirm ECS/ACK traffic routes through the target Internet NAT Gateway.
2. Enable NAT Firewall in sandbox; verify asset sync, status, and traffic logs.
3. Create **Monitor** rules for expected destinations, gathering evidence on domains/IPs/ports and error rates.
4. Create Allow rules for approved destinations and required ports.
5. Add a scoped lower-priority Deny rule for destinations outside the allowlist.
6. Test live calls to OSS/STS/SaaS and adjust for unrecognized IPs/domains.
7. Monitor 403/connection timeouts and traffic Drop logs; roll back per runbook if unexpected failures occur.

Note: if the objective is isolating an ACK cluster from Internet access, NAT Firewall only governs **NAT egress**; combine it with Kubernetes NetworkPolicy, SGs/NACLs, and appropriate egress architecture.

## 8. VPC Firewall: Inter-VPC and Hybrid Boundaries

VPC Firewall governs **east–west traffic** across inter-VPC links and VPC–on-prem paths via CEN/transit routers, VBRs, and VPC peering in supported topologies. Deployment and scope vary by architecture:

| Architecture | Example Flow | What to Evaluate |
|---|---|---|
| CEN Enterprise Edition Transit Router | App VPC ↔ Data VPC or ↔ IDC | TR attachments, Regions, route/traffic diversion, asymmetric paths |
| CEN Basic Edition Transit Router | VPC A ↔ VPC B/VBR as supported | Quotas/routes, enable/rollback procedures |
| VPC peering / Express Connect | App VPC ↔ Shared Services VPC | Same/cross-Region conditions, cross-account auth, route propagation |
| Same-VPC resources | ECS ↔ RDS, Pod ↔ Pod | **Does not traverse VPC Firewall by default**; use SG/NetworkPolicy/NACL |

### 8.1. Application Segmentation Scenario

Assume trust zones:

~~~text
VPC-APP     10.10.0.0/16  : Spring Boot API / ACK
VPC-DATA    10.20.0.0/16  : RDS/Redis/data services
VPC-SHARED  10.30.0.0/16  : DNS, monitoring, bastion/management

Allow (example, after verifying topology):
- APP application subnet -> DATA RDS endpoint TCP 3306
- APP -> SHARED monitoring endpoint TCP 443
- Authorized admin -> SHARED bastion (approved admin port)
- Return session traffic handled by stateful engine per product behavior

Controlled Deny:
- APP -> DATA outside approved services
- APP -> SHARED direct admin/SSH bypassing bastion
- Unapproved VPC -> DATA
~~~

IPs and subnets are **illustrative**, not live configs. For managed RDS, hostnames/IPs may change on failover; firewall rules must avoid blocking the new IP after failover. Verify **domain-matching support at that boundary**, database endpoints, routing, and SGs.

**Never manually divert all inter-VPC traffic through the firewall by editing routes ad hoc** without verifying topology: asymmetric forward/reverse paths break stateful connection tracking. Enabling/disabling VPC Firewall takes time and can briefly disrupt **long-lived connections**; schedule a change window and test in sandbox first.

### 8.2. VPC Firewall Does Not Replace Security Groups

Security groups still govern instance/ENI access. VPC Firewall enforces controls at the boundary, but existing SG rules remain active. A connection can be **CFW Allowed yet SG Denied**. During troubleshooting, inspect all of:

1. Target hostname DNS resolution.
2. Route tables and CEN/TR peering attachments.
3. Firewall status and ACL/IPS logs.
4. Source and destination security groups / NACLs.
5. Target port listener, TLS, and authentication.

Never cite "CFW already Allows it" as justification to open an RDS security group to `0.0.0.0/0`.

## 9. Internal Firewall and Security Groups

For ECS, security groups act closest to the ENI/instance, filtering ingress/egress by IP/port/protocol. Cloud Firewall offers **security group management / internal firewall** depending on edition; rules sync into ECS security groups rather than creating an inline VPC-firewall-style appliance for all internal flows.

Typical requirements:

- Public frontend/ALB accepts 443 from the Internet.
- Backend Spring Boot ECS accepts 8080 **only from approved security groups/sources**.
- RDS allows 3306 only from backend subnets or security groups per product support.
- SSH/RDP not publicly exposed; use bastion / Session Manager with MFA per policy.

Base policies on **resource identities, security group references, or managed CIDRs** when supported rather than ephemeral ACK Pod IPs. In Kubernetes, SGs/NACLs and **NetworkPolicy** operate at different layers: SGs govern ENI/node/pod networking per CNI, while NetworkPolicy selects Pods when enforced by the CNI. Never assume every ACK cluster enforces NetworkPolicy by default.

## 10. Cloud Firewall IPS and ACL Policies Are Separate Mechanisms

**ACLs** inspect source/destination/protocol/port/domain/application and enforce Allow/Monitor/Deny per rules. **IPS** inspects attack patterns, threat intelligence, exploit attempts, and anomalies passing through the engine.

| Aspect | ACL | IPS |
|---|---|---|
| Question | Does this connection match approved access policy? | Does this traffic show exploit/malicious indicators? |
| Key data | IP, CIDR, port, protocol, domain, application, direction | Signatures, threat intelligence, behavior, virtual patches |
| Common actions | Allow, Monitor, Deny/Drop | Monitor or Block by threat mode/rule |
| Default behavior | No matching policy → **Allow** | Engine may default to **Block** when protection is enabled per edition/config |
| Misconfig risk | Breaking needed services or leaving access too wide | IPS false positives blocking legitimate requests |

Per IPS docs, the engine supports **Monitor** and **Block** with **Loose/Medium/Strict** sensitivity levels. In some setups, IPS defaults to Block once Cloud Firewall is activated; verify actual asset/rule settings rather than guessing from license state. When investigating a blocked flow, check the rule module in logs—**Access Control**, **Threat Intelligence**, **Basic Protection**, or **Virtual Patching**.

### 10.1. IPS Signals Differ from ACL Rules

- An ACL Deny on 443 drops both legitimate HTTPS and attacks without inspecting payload.
- IPS Block can drop an exploit pattern over TCP 443 even though the ACL Allows 443.
- WAF decrypts/inspects L7 HTTP per deployment mode; do not assume CFW sees every HTTPS request body.
- For outbound Internet, **TLS inspection** exists under specific product conditions; evaluate certificates, sensitive data, performance, and compliance.
- Per current docs, **VPC Firewall does not support TLS/SSL decryption inspection like the Internet boundary**; do not treat the firewall as a complete DLP solution for encrypted traffic.

An IPS event does not prove the source compromised the host; correlate with Security Center, system logs, Java logs, ARMS traces, and recent deployments.

## 11. How WAF, Anti-DDoS, Security Center, and Cloud Firewall Work Together

~~~mermaid
flowchart TD
    PUBLIC["Public traffic"] --> DDOS["Anti-DDoS: volumetric protection"]
    DDOS --> CF["Cloud Firewall: network ACL + IPS"]
    CF --> WAF["WAF: web/API traffic inspection"]
    WAF --> ALB["ALB / API Gateway / Ingress"]
    ALB --> APP["Java Spring Boot"]
    APP --> SG["SG / NetworkPolicy"]
    SG --> DB["RDS / internal dependencies"]
~~~

This diagram shows **logical defense layers**; the **actual path and order of WAF/CFW/Anti-DDoS** depend on CNAME/DNS, proxy forwarding, public IP mapping, product attachments, and configuration. Never assume purchasing all three services automatically puts every request through all three.

| Requirement | Typical Best-Fit Layer | Why |
|---|---|---|
| Expose only TCP 443 publicly | CFW Internet ACL + SG | Controls ports and source/destination |
| Block SQLi/XSS/bots on APIs | WAF + application validation | Understands HTTP semantics and request content |
| Absorb large volumetric DDoS floods | Anti-DDoS + CDN/ALB capacity | Handles volumetric traffic |
| Block C2 egress from private ECS | NAT Firewall IPS/ACL | Governs NAT outbound paths |
| Restrict App VPC to call only Data VPC | VPC Firewall + SG | Inter-VPC network segmentation |
| Restrict OSS/RDS access | RAM/STS, SG, database auth | Identity/data permissions are not network ACLs |
| Protect Pods within the same cluster | Kubernetes NetworkPolicy, service auth, mTLS | Cloud Firewall does not inspect every Pod–Pod flow |
| Detect malware on hosts | Security Center, EDR, and hardening | Network firewalls do not replace host detection |

## 12. Designing Policy Sets from a Traffic Matrix

Before writing rules, create a **traffic matrix** with owners and purposes. Example for a Java order-management app:

| Flow ID | Source | Destination | Protocol/Port | Direction/Boundary | Purpose | Decision |
|---|---|---|---|---|---|---|
| F01 | Internet clients | Public ALB | TCP 443 | Internet inbound | HTTPS API | Allow |
| F02 | Internet clients | Public ECS SSH | TCP 22 | Internet inbound | Disallow public SSH | Deny |
| F03 | ACK/ECS backend | Private RDS | TCP 3306 | Internal SG/VPC path | SQL | Allow via SG/DB allowlist |
| F04 | Private app subnet | Payment SaaS | TCP 443 | NAT outbound | Payments | Allow approved destination |
| F05 | Private app subnet | Unknown external IP | ANY | NAT outbound | No business need | Monitor → Deny after review |
| F06 | App VPC | Data VPC | TCP 3306 | CEN VPC firewall | DB service access | Allow |
| F07 | App VPC | Data VPC | TCP 22 | CEN VPC firewall | Disallow lateral SSH | Deny |
| F08 | Monitoring agent | SLS/ARMS endpoint | TCP 443 | Actual outbound path | Telemetry | Allow |
| F09 | Bastion | Private backend admin | Approved port | SG/internal | Emergency O&M | Allow with MFA/audit |

Include **DNS, NTP, image registries, key/token rotation, health checks, database failover, STS/KMS, and sidecar egress** if present. Never assume every Java call traverses NAT; calling an OSS internal endpoint stays inside the VPC and does not match F04.

### 12.1. Policy Specification as Structured Data

Approved decisions can be tracked in code review/tickets:

~~~yaml
# ILLUSTRATIVE POLICY CATALOG - NOT OFFICIAL CLOUDFW YAML/API SCHEMA
policyId: cfw-nat-prod-allow-payment
environment: production
boundary: nat
direction: outbound
sourceCidr: 10.10.20.0/24
destination: approved-payment.example.invalid
protocol: TCP
port: 443
application: HTTPS
action: Monitor
priority: 10
owner: team-payments
changeTicket: SEC-2026-001
expiresOn: "2026-12-31"
rollbackAction: disable-policy
~~~

`approved-payment.example.invalid` is non-existent and illustrative only. This is an **internal catalog**, not input for `aliyun` CLI or Cloud Firewall APIs because schemas do not match. Provision policies via console/API/Infrastructure-as-Code **matching the real API** after approval.

Review records should specify: account, Region, asset/gateway/VPC firewall ID, exact source/destination, direction, action, priority, effective window, approver, test plan, and rollback plan.

## 13. Rollout Workflow: Inventory → Monitor → Allow → Deny

Safe execution typically follows 7 phases:

### 13.1. Phase 1: Inventory and Current State

- List public EIP/ALB/CLB/ECS, Internet NAT Gateways, VPC/CEN/TR/peering.
- Identify source/destination pairs, ports, owners, traffic volume, schedules, and Regions.
- Check Cloud Firewall edition, quotas, status, and Region support.
- Export SG/NACL/network policies; design an emergency management path.
- Align monitoring and alerts to catch breakage right after rule changes.

### 13.2. Phase 2: Enable Protection and Observe

- In sandbox, enable protection on target assets/gateways/firewalls.
- Confirm Protected status, topology/routing, and service health.
- Collect traffic logs and legitimate app connections over a representative period.
- Use **Monitor** for questionable flows before flipping to Deny.
- For VPC Firewall, pick a maintenance window and review route risks; enable/disable actions may affect long-lived sessions.

### 13.3. Phase 3: Build Specific Allowlists

- Allow approved sources/ports/destinations; document owner and change request.
- Place specific rules at higher priority than broad deny rules.
- Account for dynamic IPs, FQDNs/CDNs, and domain identification modes.
- Keep dedicated rules for observability, authentication, deployment, and failover.

### 13.4. Phase 4: Narrow-Scope Denies

- Create Deny rules for an explicit asset/subnet/destination rather than account-wide immediately.
- Analyze which traffic will match; check priority order and rule quotas.
- Roll out via canary/batches, wait for engine propagation, then test.
- Expand scope gradually once false positives and connection drops remain low.

### 13.5. Phase 5: Multi-Layer Verification

- Java API health/readiness, RDS queries, OSS GET/PUT, payment sandbox, telemetry.
- CFW traffic logs and IPS events, SG/NACL logs (if available).
- ARMS traces / HTTP p95/p99 / error rates and CloudMonitor network/RDS metrics.
- DNS resolution, TCP handshake, HTTP/TLS app-layer responses.
- Synthetic negative tests against blocked ports **in sandbox only**.

### 13.6. Phase 6: Rollout and Rollback

- Keep snapshots / versioned policy catalogs and pre-change baselines.
- If an API loses connectivity, prefer **disabling the specific new rule** or reverting the approved change; never disable the entire firewall or open `0.0.0.0/0` indefinitely.
- For VPC Firewall, reverting network/traffic diversion has specific semantics—not always instantaneous—and can drop connections; avoid unplanned route edits.
- Record reason, time window, accountable owner, and post-rollback verification.

### 13.7. Phase 7: Ongoing Operations

- Review zero-hit rules, overly broad rules, and expired exceptions.
- Review Internet exposure, outbound anomalies, attack events, and false positives.
- Reassess topology when adding NAT/Regions/VPCs/peering or member accounts.
- Re-test after DNS/CDN changes, RDS failover, EIP updates, or ACK network changes.
- Monitor costs for firewall instances, bandwidth/traffic, log retention, and quotas.

## 14. Practical Testing with Network Tools and Java Applications

The commands below are **read/probe checks from authorized sandbox clients/Pods only**; they do not modify security policies and are not out-of-scope scanning techniques.

### 14.1. Measuring DNS and TCP/HTTPS Connectivity

~~~bash
# From an authorized Linux ECS or debug Pod in sandbox
getent hosts api.example.invalid

# Test an approved HTTPS endpoint; replace with real test target
curl -v --connect-timeout 3 --max-time 10 \
  https://api.example.invalid/health

# Test TCP connectivity to an approved host
nc -vz -w 3 db.test.internal 3306

# Check actual outbound IP when traversing NAT
# (using an IP-echo service trusted/controlled by your organization)
curl -sS --max-time 5 https://egress-check.example.invalid/
~~~

Domains `*.example.invalid` are placeholders and **cannot resolve unless replaced**. `nc` only checks TCP port reachability, not JDBC credentials or TLS. `curl -v` can print sensitive URLs/queries/headers; in production, use only on approved endpoints with protected logs.

### 14.2. Checking RDS at the Java Layer

A network rule allowing TCP 3306 can pass while the application still fails due to passwords, DB privileges, hostnames, or JDBC timeouts. Spring Boot should configure sensible connection timeouts and controlled health readiness.

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 12
      connection-timeout: 1500
      validation-timeout: 1000

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

This is an illustrative Spring Boot config, **not a Cloud Firewall config**. Never expose actuator health/metrics to the Internet without control, and never place DB passwords in lesson YAML.

### 14.3. Probing Downstream APIs with Java 17 HttpClient

This Java 17 example uses `java.net.http.HttpClient` to measure HTTP status and latency. In Java 17, `HttpClient` **does not implement `AutoCloseable`**, so reuse the client and do not wrap it in `try-with-resources`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class OutboundProbe {
    public static void main(String[] args) throws Exception {
        // Target only approved sandbox hostnames.
        URI url = URI.create(
            "https://approved-api.example.invalid/health");

        HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest req = HttpRequest.newBuilder(url)
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        long started = System.nanoTime();
        HttpResponse<Void> resp = http.send(req,
            HttpResponse.BodyHandlers.discarding());

        long elapsedMs = Duration.ofNanos(
            System.nanoTime() - started).toMillis();
        System.out.println("status=" + resp.statusCode()
            + " latencyMs=" + elapsedMs);
    }
}
~~~

**Never test using user- or model-supplied hostnames**, which risks SSRF or unauthorized scanning. A `ConnectException` can stem from DNS, routes, SGs, CFW, network policy, or a down server; never conclude "Cloud Firewall blocked it" from a stack trace alone.

## 15. Troubleshooting Order When Connectivity Is Blocked

An ordered checklist prevents editing the wrong rule:

~~~mermaid
flowchart TD
    FAIL["Java request timeout / TCP reset / 403"] --> DNS{"DNS resolves right host/IP?"}
    DNS -- "No" --> FIXDNS["Check PrivateZone/DNS/Region"]
    DNS -- "Yes" --> PATH{"Route and egress path correct?"}
    PATH -- "No" --> FIXPATH["VPC route / NAT / CEN / TR"]
    PATH -- "Yes" --> PROTECT{"Cloud Firewall protects asset/path?"}
    PROTECT -- "No" --> SG["Check SG/NACL/NetworkPolicy"]
    PROTECT -- "Yes" --> LOG{"CFW traffic / IPS logs?"}
    LOG -- "Dropped by ACL" --> RULE["Check priority/source/dest/port"]
    LOG -- "Dropped by IPS" --> IPS["Inspect threat/virtual patch event"]
    LOG -- "Allow/Monitor" --> SG
    LOG -- "No logs" --> COVER["Check coverage/status/time range"]
    SG --> APP["Target listening? TLS/JDBC/auth valid?"]
~~~

### 15.1. Typical Cases

| Symptom | Likely Cause | Do Not Hastily Do |
|---|---|---|
| No logs in Cloud Firewall | Asset Unprotected, traffic takes another path, wrong time range/Log Analysis config | Conclude the firewall is "broken" |
| Traffic log shows Allow yet app times out | SG/NACL, DNS, target not listening, JDBC auth, app timeout | Broaden CFW permissions arbitrarily |
| Traffic log shows Drop by ACL | Wrong source/dest/port or priority, overly broad terminal Deny | Disable IPS to fix an ACL issue |
| IPS log blocks while ACL Allows | Threat engine / virtual patch rule blocked it | Disable all of Cloud Firewall |
| NAT policy shows zero hits | Traffic does not traverse that NAT Gateway | Widen NAT policy rules |
| VPC Firewall enabled; long-lived connections reset | Traffic cutover / route asymmetry / transition | Edit production route tables without a plan |
| HTTPS domain rule fails to match | Loose/Strict engine, domain recognition, TLS visibility | Assume Host header is always identifiable |
| TCP port 3306 open yet JDBC 1045 | Wrong database credentials/privileges | Open RDS to the entire Internet |
| ACK Pod cannot reach RDS | Pod/ENI SG, NetworkPolicy, route, RDS allowlist | Blame VPC Firewall by default |

### 15.2. Interpreting Log Actions

When inspecting Cloud Firewall **Traffic Logs** and **Event Logs**, distinguish:

- Source/destination IP and port, inbound/outbound, Region, asset, rule ID.
- **Action**: allow/monitor/drop and deciding module.
- Application identification status, especially for domain/HTTPS rules.
- Network bytes, start time, session info, and hit count if present.
- Threat severity/signature on IPS events.
- Timestamp when the rule was created/pushed to the engine.

A Cloud Firewall **Allow** event only confirms **CFW itself** did not drop the recorded flow; it does not prove end-to-end connectivity succeeded. SLS logs and Java traces help correlate timestamps, IPs, and 5-tuples, though logs across products differ in latency, sampling, and schema.

## 16. Log Audit, Log Analysis, and Security Event Observability

Per 2026 Cloud Firewall docs, **Log Audit** retains logs for about **7 days** by default, providing traffic, IPS/security events, and operation logs. For longer retention, extended SQL/search, or exports, enable **Log Analysis** integrated with **Alibaba Cloud Simple Log Service (SLS)** and check billable scope.

| Log Group | Useful Data | Use Case |
|---|---|---|
| Internet/NAT/VPC Traffic Logs | Source, destination, port, protocol, flow, action, rule ID | Why traffic was allowed or dropped |
| IPS Event Logs | Attack category, threat, signature/risk, action | Confirm exploit attempts / C2 |
| Operation Logs | Who created/edited/deleted rules, setting changes, timestamp | Auditing and rolling back changes |
| Log Analysis/SLS | Queries/SQL, extended retention, dashboards, exports | Forensics and compliance audits |
| ARMS/Java logs | `requestId`, `traceId`, status, client errors | Correlate app symptoms with network events |

### 16.1. `log_type` Values in SLS

Log Analysis documentation lists several `log_type` values (when corresponding features/boundaries are active):

~~~text
internet_log       : Internet firewall IPv4 traffic
ipv6_firewall_log  : Internet firewall IPv6 traffic
nat_firewall_log   : NAT firewall traffic
vpc_firewall_log   : VPC firewall traffic
dns_firewall_log   : DNS firewall traffic
internet_ips_log   : Internet IPS events
vpc_ips_log        : VPC IPS events
~~~

This list does not mean every account emits every log type. Field names differ across traffic and event schemas; always inspect **Data Preview / Log Fields** in your actual Logstore before writing SQL or SIEM parsers.

An **illustrative query** after enabling Log Analysis and indexing the relevant field:

~~~sql
* | SELECT log_type, count(*) AS events
    GROUP BY log_type
    ORDER BY events DESC
~~~

To filter dropped traffic, use the **exact action/ACL field name** in your ingested schema; never assume every log type uses an identical `action` field. Enable SQL analytics only on supported Logstore types/editions.

### 16.2. How CFW Logs Differ from Java Application Logs

- CFW describes **network sessions** and rules.
- Java logs describe **HTTP/JDBC business behavior** and SDK errors.
- ARMS traces show **latency** across spans.
- CloudMonitor/RDS metrics show **CPU, throughput, and connection saturation**.
- ActionTrail/RAM activity logs show **permission and network resource changes** per feature configuration.

For example, a Java HTTP 503 paired with CFW Allow and RDS CPU 99% means editing firewall rules is the wrong fix. Conversely, a legitimate CFW Drop on an unapproved outbound call appears as a `ConnectException` in Java; check the rule ID to explain it.

### 16.3. Log Security and Retention

IP addresses, domain requests, and metadata can be sensitive data. Never paste raw logs, tokens, or credentials into chats or public tickets. Restrict IAM/RAM read access to Log Analysis, configure retention/archival per policy, and purge copies on schedule. When enabling TLS inspection, review organizational data-privacy obligations and certificate policies.

## 17. Operating IPS: Blocking Levels, False Positives, and Virtual Patching

IPS can block exploit/bot/C2 indicators before applications are patched, subject to key limits:

1. **Threat intelligence can be inaccurate or stale**; false positives may block legitimate partners/APIs.
2. **Monitor mode** is suitable during risk assessment, but **does not block** malicious traffic.
3. **Block Loose/Medium/Strict** differ in coverage; Strict is not always suitable for false-positive-sensitive systems.
4. **Virtual patching** reduces exploitation risk while waiting to patch, **and does not replace OS/JDK/Spring Boot patches**.
5. For encrypted HTTPS traffic, DPI/TLS inspection depends on boundary/mode; full payload visibility is not guaranteed.
6. Threat detection and connection allowlists serve different purposes; an ACL-Allowed IP can still be Blocked by IPS.

Scenarios to test in sandbox using benign and authorized samples without sending real exploits:

- CFW ACL blocking an unapproved port.
- IPS flagging an authorized test flow or reviewing a historical event.
- Toggling Monitor ↔ Block in sandbox and verifying behavior.
- Adding a narrowly scoped rule exception **with false-positive evidence**, owner, TTL, and audit.
- Verifying health checks, update services, and payment sandbox remain unaffected.

## 18. IAM/RAM, Policy Change Permissions, and Multi-Account Environments

Cloud Firewall needs permissions to read ECS, VPC, SLB, SLS, CEN, and related services. Alibaba Cloud uses a **service-linked role** named `AliyunServiceRoleForCloudFW` with a dedicated policy for service operations; it is **not a role for developers to assume arbitrarily**.

Workflow:

1. An authorized administrator activates Cloud Firewall and grants the service-linked role via the wizard.
2. Assign **read-only RAM roles** to investigators; only SRE/network-security should modify policies under change control.
3. Separate requester, approver, and rule-applying automation when duties require it.
4. Across multiple Alibaba Cloud accounts, use **multi-account management** and Resource Directory / delegated administrator where edition supports it.
5. Verify extra cross-account authorizations if CEN connects VPCs from other accounts; never assume adding a member account automatically completes all cross-account permissions.
6. Audit changes via Cloud Firewall Operation Logs and configured cloud auditing.

**Never** place `*:*` AccessKeys in CI to create firewall rules. For IaC/automation, prefer least-privilege RAM roles and peer-reviewed pipelines with change approval. A misconfigured Deny at the Internet boundary can take down the entire system; protect changes beyond YAML unit tests.

## 19. How Should Java Applications Be Designed Behind Firewalls?

Cloud Firewall does not require rewriting Spring Boot code, but applications must **tolerate restricted networks and transient failures**.

### 19.1. Explicit Timeouts

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PartnerClient {
    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public int healthStatus() throws Exception {
        URI approved = URI.create(
            "https://partner-test.example.invalid/health");

        HttpRequest req = HttpRequest.newBuilder(approved)
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        return http.send(req,
            HttpResponse.BodyHandlers.discarding()).statusCode();
    }
}
~~~

`partner-test.example.invalid` is a placeholder. Use **approved fixed endpoints/hostnames** to prevent SSRF; never pass user- or model-supplied URLs to HTTP clients without allowlisting. In Java 17, `HttpClient` does not implement `AutoCloseable` as in newer versions, so do not write `try (HttpClient ...)` in sample code.

### 19.2. Retries and Circuit Breakers

A Deny rule is a policy decision, not a transient network glitch. If Java endlessly retries policy-blocked 403s or timeouts, it only adds load, cost, and log noise.

Recommendations:

- Bound connect/read timeouts and **overall request deadlines**.
- Use bounded retries with backoff + jitter **only for properly classified transient errors**.
- Use idempotency/reconciliation for operations with side effects (payments, OSS uploads, DB writes).
- Apply circuit breakers, bulkheads, and rate limiting on egress APIs to prevent retry storms.
- Log `requestId`, `destinationAlias`, `exceptionType`, `elapsedMs`—never full Authorization headers or signed URLs.
- Distinguish **HTTP application 403s** from CFW network Drops (which usually surface as timeouts/resets); CFW does not return HTTP 403 like an application server by default.
- Separate readiness and liveness probes so downstream outages do not trigger mass Pod restarts.

### 19.3. Management and Instrumentation Paths Also Need Allow Rules

Java APIs behind ALB and monitoring agents may need:

- Connectivity to RDS/Redis/Tair private endpoints.
- Shipping logs/traces to SLS/ARMS.
- Calling OSS, STS, KMS, or required SDK endpoints.
- Reaching services across CEN or NAT Gateway.
- Pulling container images / JAR dependencies during deploy.

When adopting deny-all egress, inventory every one of these flows. Losing observability right when enabling a firewall blinds operations and complicates rollback.

## 20. Managing Risk When Enabling VPC Firewall or Changing Routes

VPC Firewall may require diverting traffic through the inspection component. Unlike adding one inbound rule on an EIP, changing network paths can affect many services and long-lived connections.

Before changing:

1. Export **route tables, transit router attachments, peerings, security groups**, and firewall policies (via approved management tools).
2. Map sources/destinations, forward/return paths, Regions, AZs, and VPC CIDRs; watch for **asymmetric routes** and overlapping CIDRs.
3. Pick a maintenance window; coordinate with RDS, Java, API, and infra owners.
4. Establish a canary flow in a sandbox VPC with baseline p95/p99 and connection-error metrics.
5. Enable only after verifying Region/edition/bandwidth/permissions; check status post-cutover.
6. Verify TCP, plus UDP/ICMP if used, and monitor long-lived connections.
7. Expand protection only after core flows succeed; preserve rollback readiness and change tickets.

VPC peering docs note that enable/disable operations can take **5–30 minutes** depending on route entries and briefly interrupt some long-lived connections. Other topologies have their own constraints. Never promise "zero downtime" simply because a console wizard offers a single click.

### 20.1. Avoid Out-of-Process Route Edits

Some VPC Firewalls deploy service-managed VPCs, vSwitches, and route tables. Editing those resources manually can sever network paths. When troubleshooting, follow topology docs or work with Alibaba Cloud Support—**never delete managed ENIs, routes, or security groups** simply because they look "outside the app VPC."

## 21. Domain Controls, TLS, and Application Reliability

### 21.1. Limits of Domain-Based Rules

Firewalls infer domains from DNS/TLS/application metadata, yet cannot always determine the true destination FQDN. Matching difficulties arise with:

- Clients connecting directly by IP, using alternate DNS, or stale cached DNS.
- HTTPS/TLS, Encrypted ClientHello (ECH), or traffic lacking clear metadata.
- CDN hostnames rotating IPs frequently.
- HTTP/2 connection reuse or proxy tunneling.
- Unrecognized application protocols or non-standard ports.

Internet firewall docs distinguish **Loose** and **Strict** modes for unrecognized traffic. When denying by domain, confirm whether a miss comes from a wrong rule or an **unknown domain** passed through by the engine. Never treat a "deny example.com" rule as absolute proof that all IPs serving that domain are blocked.

### 21.2. TLS Inspection and Privacy

TLS inspection enables deeper HTTPS visibility for policy enforcement, while introducing requirements:

- Legal/privacy policy approval before decrypting traffic.
- Distributing certificates/trust chains properly to clients.
- Excluding flows with certificate pinning or unsupported mTLS.
- Assessing added latency, failure modes, and decryption capacity.
- Protecting logs that may capture URLs or sensitive data.
- Knowing **which boundaries support inspection** and exclusions; never assume VPC Firewall decrypts TLS.

In many cases, egress control via **IP, domain, and proxy policies** paired with deterministic egress architecture is more reliable than expecting DPI to see all HTTP payloads.

## 22. Firewall Costs and Performance

Cloud Firewall costs may depend on edition/billing model, number of firewall instances, traffic/bandwidth volume, extended policy quotas, TLS inspection, log analysis/SLS, and add-ons. Beyond direct charges:

- Adding inspection hops can raise latency or throttle throughput near capacity limits.
- Size capacity for peaks and traffic bursts, not just average bandwidth.
- NAT egress also incurs NAT/EIP/data-transfer and related service fees.
- Long-term traffic logging in Log Analysis incurs SLS ingest/storage/query fees.
- Ineffective rules can trigger Java retries, multiplying traffic and cost.
- Unexpected hairpinning or cross-AZ/cross-Region routing adds both cost and latency.

| Component | Pre-Enablement Checks | Post-Enablement Monitoring |
|---|---|---|
| Internet Firewall | Assets/Region/IPv4-IPv6/peak bandwidth | Protected assets, drops, latency, 5xx |
| NAT Firewall | NAT gateways, egress routes, SNAT flows | Outbound traffic, unknown domains, drops |
| VPC Firewall | CEN/TR/peering topology, instance count, throughput | East–west sessions, route status, retransmits |
| IPS | Threat engine mode/rules | True positives, false positives, blocked events |
| Log Analysis | Retention, log types, SLS pricing | Daily ingest/storage and query cost |
| Operations | RAM roles, automation ownership | Rule changes, unused rules, audit findings |

**Cost guardrail:** deploy in sandbox first, set budgets/alerts, measure representative traffic, and then choose the right plan. Never assume PAYG is always cheaper or subscription is always cheaper: peak volume and boundary count decide.

## 23. Hands-On Exercise: Protecting a Spring Boot API with Internet, NAT, and VPC Firewalls

**Learning context:** a Java order-management app runs on ECS or ACK; a public ALB serves HTTPS, RDS MySQL resides in a private network, the backend calls a payment sandbox via NAT, and a shared-services VPC connects via CEN. Build everything in a **sandbox account** with an owner and cost caps. Do not apply corresponding changes directly to production.

### Part A — Inventory and Traffic Matrix

1. Diagram VPC-APP, VPC-DATA, VPC-SHARED, Internet NAT Gateway, public ALB/EIP, and CEN/TR paths.
2. List exact sources/destinations, protocols/ports, Regions, service owners, and business purposes.
3. Verify Cloud Firewall edition, Region support, policy/instance quotas, and account pricing.
4. Confirm whether public assets are protected, whether the NAT Gateway is the Pod egress path, and whether CEN traverses VPC Firewall.
5. Draft allowlists for HTTPS ingress, private DB, payment sandbox, telemetry, and image registry.

### Part B — Protecting the Internet Boundary

1. Enable Internet Firewall for supported sandbox assets.
2. Send valid HTTPS requests; check traffic logs and verify protection status.
3. Create Monitor rules for unknown inbound/sources and inspect match counts.
4. Create an Allow 443 rule for approved scope and Deny non-business ports on the asset with proper priority.
5. Verify HTTPS succeeds and unapproved ports fail at the network layer.
6. Reconcile backend SGs: ensure port 8080 and RDS 3306 are not publicly exposed.

### Part C — Protecting NAT Egress

1. Verify routes from ECS/ACK private subnets to the Internet NAT Gateway.
2. Enable NAT Firewall on the sandbox gateway.
3. Observe connections to payment sandbox, OSS endpoints along actual routes, and telemetry.
4. Create Monitor rules for unknown destinations, then allowlist approved services.
5. Add a Deny rule for an unneeded test destination; verify Drop logs and Java timeout/exception handling.
6. Never test with real malware/C2 hostnames; use organization-controlled sandbox endpoints.

### Part D — VPC Firewall

1. Verify CEN/TR/peering topology and edition compatibility for VPC Firewall.
2. Pick a sandbox maintenance window and back up routes/policies.
3. Enable protection on App → Shared VPC flows and verify critical paths.
4. Allow 443 to monitoring; Deny unauthorized SSH; preserve approved bastion admin ports.
5. Confirm HTTP/DB services are unaffected and check rule match logs.
6. Observe long-lived connections / route asymmetry and test an approved rollback.

### Part E — Logs, Alerts, and Reporting

1. Open Log Audit and locate Allow/Monitor/Drop traffic logs and any IPS events.
2. Correlate with ARMS Java traces and CloudMonitor RDS/ECS network metrics.
3. Create alerts for spikes in Drops toward the payment sandbox or surges in public port scans.
4. Verify RAM policies: developers can only read/query, while only operators modify ACLs.
5. Report before/after: protected assets, policy count, blocked attempts, false positives, p95/p99 latency, daily traffic volume, and cost estimate.
6. Clean up **test rules/resources by ID** and verify state; never delete production logs or firewalls.

**Acceptance criteria:** learners identify which traffic traverses each firewall, explain why ACL default-Allow is insufficient, implement properly prioritized allowlists and final denies, prove legitimate connections stay intact while prohibited ones fail, and provide log evidence alongside rollback and cost plans.

## 24. Minimum Verification Matrix

| ID | Scenario | What to Prove |
|---|---|---|
| T01 | Internet Firewall protection not enabled on asset | ACL rules do not automatically protect that resource |
| T02 | Firewall enabled with no ACLs | Unmatched traffic is still Allowed by ACL default |
| T03 | High-priority Allow TCP 443, low-priority Deny ANY | Authorized HTTPS works; other ports are blocked |
| T04 | Priority inverted with Deny first | Canary test fails as expected; detected and rolled back |
| T05 | Monitor rule matched | Traffic passes while appearing in logs for analysis |
| T06 | Tested immediately after creating rule | Must wait for propagation / active state before concluding |
| T07 | Asset Unprotected | Corresponding traffic logs missing due to coverage gap |
| T08 | CFW Allows yet SG Denies | Connection still fails; investigate at the right layer |
| T09 | NAT egress via protected gateway | Outbound traffic logged and policy-matched |
| T10 | Egress bypassing that NAT Gateway | NAT Firewall does not record out-of-path flows |
| T11 | Domain/IP changes via CDN | Dynamic matching verified with no accidental drops |
| T12 | IPS Blocks on an ACL-Allowed flow | Distinguish Access Control from IPS events |
| T13 | Asymmetric VPC CEN route | Verify return paths and long-lived connections |
| T14 | Java connect timeout | Do not blame CFW without log/route evidence |
| T15 | Admin/bastion management flow | Not locked out after deny-all rules |
| T16 | Log Audit retention | Default 7-day logs exist; Log Analysis needed for longer retention |
| T17 | Unauthorized Cloud Firewall console access | RAM user cannot edit ACLs outside permissions |
| T18 | ACK HPA scales Pods out | New Pods inherit egress architecture and rules |
| T19 | New NAT Gateway or VPC added | New boundary protection is not inherited from old boundaries |
| T20 | Rule rollback test in sandbox | Only the new rule reverts without broadening all access |
| T21 | Billing/log ingest spike from traffic surge | Dashboards/cost alerts detect the spike |
| T22 | Multi-account VPC unauthorized | Protection cannot be enabled or visibility is incomplete |
| T23 | Health monitoring via DNS/STS/SLS | Not accidentally blocked by egress policy |
| T24 | Overly broad Deny rule | Caught prior to production rollout |

## 25. Common Pitfalls

1. **Buying Cloud Firewall and assuming all traffic is blocked by default.** Unmatched ACL traffic is Allowed.
2. **Giving Deny ANY higher priority than valid Allow rules.** Breaks services.
3. **Using NAT Firewall to govern connections not traversing the NAT Gateway.** Wrong vantage point.
4. **Assuming VPC Firewall inspects all intra-VPC Pod–Pod / ECS–RDS flows.** Always check traffic paths.
5. **Enabling VPC Firewall or editing CEN routes without a change window or rollback.** Disrupts long-lived sessions.
6. **Ignoring Region and edition support.** Premium lacks VPC Firewall per current edition tables.
7. **Configuring firewalls while neglecting SGs/NACLs/NetworkPolicies.** One layer's Allow cannot override another layer's Deny.
8. **Using IPS to fix ACL misconfigurations.** Different engines and event logs.
9. **Enabling IPS Strict without measuring false positives.** Can drop legitimate traffic.
10. **Relying solely on domain names when TLS traffic cannot be identified.** Rules may fail to match.
11. **Allowing Internet 443 while forgetting apps need STS/KMS/telemetry/updates.** Breaks indirect dependencies.
12. **Running live attacks or port scans outside sandbox scope.** Violates testing boundaries.
13. **Skipping logs because "the rule applied successfully."** Lacks enforcement proof.
14. **Granting developers account-wide firewall admin rights.** Risks opening production boundaries.
15. **Ignoring billing for instances, traffic, and log analysis.** Costs surge on traffic spikes.
16. **Forgetting new NATs/IPv6/Regions during scale-out.** New assets remain unprotected.
17. **Opening all ports/IPs upon seeing a Java timeout.** Masks root causes instead of fixing them.
18. **Omitting owner/expiry on exception rules.** Temporary access becomes permanent.
19. **Assuming TLS inspection is always available with zero side effects.** Carries technical, certificate, and compliance limits.
20. **Treating Cloud Firewall as a replacement for WAF, Anti-DDoS, and Java app auth.** Each layer mitigates distinct risks.

## 26. Pre-Production Checklist

- [ ] Cloud account, Region, edition, quotas, and billing mode confirmed.
- [ ] Network topology mapped across Internet/EIP/ALB/NAT/VPC/CEN/TR/peering/RDS/ACK.
- [ ] Target assets/gateways/firewalls verified in Protected/Enabled status.
- [ ] Traffic traversing firewalls distinguished from internal traffic bypassing them.
- [ ] Traffic matrix documented for inbound/outbound/east–west with owners and purposes.
- [ ] ACL default-Allow, Monitor/Allow/Deny actions, and priority ordering verified.
- [ ] Broad Denies preceded by specific allowlists and canary-tested.
- [ ] Management paths, health checks, DNS, STS/KMS, OSS, SLS/ARMS, and critical APIs remain unblocked.
- [ ] Security groups, NACLs, and NetworkPolicies reviewed alongside CFW policies.
- [ ] IPS mode and false-positive risk evaluated separately.
- [ ] Domain recognition / TLS visibility and unknown-traffic handling verified.
- [ ] VPC/NAT firewall enablement scheduled in a change window with rollback plan.
- [ ] Allow/deny behaviors tested in sandbox and cross-checked in Traffic Logs / IPS Events.
- [ ] Metrics track p95/p99, 5xx, network errors, RDS connections, and telemetry-loss alerts.
- [ ] Least-privilege RAM enforced; operation/audit logs retained per policy.
- [ ] Log retention set, Log Analysis/SLS enabled if needed, and costs estimated.
- [ ] Cadence established to review rule exceptions, expirations, unused rules, and topology changes.

## 27. Self-Check Questions

1. How does north–south traffic differ from east–west traffic?
2. Why does an ECS instance without a public IP still carry outbound Internet risks?
3. Does NAT Firewall observe Pod connections to an OSS private endpoint, and why or why not?
4. Does enabling Internet Firewall with no ACLs automatically deny all traffic?
5. If an Allow 443 rule has priority 10 and Deny ANY has priority 1 and both match, what happens?
6. Does Monitor mode block requests?
7. Does a smaller priority number evaluate earlier or later?
8. Why might a newly created rule not take effect instantaneously?
9. How does an Unprotected Internet asset affect ACL enforcement and traffic logs?
10. When CFW Traffic Logs show Allow yet Spring Boot still times out, what must be checked next?
11. Why does VPC Firewall not replace all SGs/NetworkPolicies inside the same VPC?
12. For inter-VPC links via CEN/Transit Router, why is route asymmetry a risk?
13. How do Cloud Firewall ACLs differ from IPS in purpose and actions?
14. Can IPS Block a request even when an ACL Allows it?
15. When are WAF or Anti-DDoS needed in addition to Cloud Firewall?
16. Why can deny-all egress break telemetry, key rotation, or payment sandboxes?
17. What identification limits do domain-based rules encounter on HTTPS?
18. Why does TLS inspection require privacy and certificate-compatibility evaluation?
19. How do default Log Audit and SLS-integrated Log Analysis differ in retention and cost?
20. How should Cloud Firewall operator IAM permissions be separated from a Java application role?
21. Why can billable firewall instance counts increase when adding Regions, NAT Gateways, or VPC connections?
22. Outline a safe rollout plan from Monitor to Deny on NAT Firewall.
23. Why can an HTTP 403 error not simply be attributed to a Cloud Firewall Deny?
24. What evidence is required to conclude "the policy accurately blocks the intended flow"?

## 28. Official References

Below are Alibaba Cloud resources per 2026 documentation. Menu names, feature support, pricing, and quotas vary by Region, edition, and billing mode.

### Overview and Firewall Types

- [Cloud Firewall — What is Cloud Firewall](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/product-overview/what-is-cloud-firewall) — Internet/NAT/VPC boundaries, ACL/IPS, and WAF/Anti-DDoS integration.
- [Cloud Firewall — Feature comparison and edition selection](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/functions-and-features) — Premium/Enterprise/Ultimate/pay-as-you-go and VPC Firewall capabilities.
- [Cloud Firewall — Supported regions](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/product-overview/supported-regions) — protectable boundaries by Region.
- [Cloud Firewall — Internet firewall](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/internet-firewall) — public assets, protection status, and troubleshooting.
- [Cloud Firewall — NAT Firewall](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/nat-firewalls) — NAT Gateway egress and policies.
- [Cloud Firewall — VPC Firewall overview](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/overview-of-vpc-firewalls) — CEN/TR, VBR, peering, and topology limits.
- [Cloud Firewall — VPC peering protection](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/configure-a-vpc-firewall-for-vpcs-connected-by-using-an-express-connect-circuit) — enable/disable, routing, and long-lived connections.

### Access Control and Intrusion Prevention

- [Cloud Firewall — Overview of access control policies](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/overview-of-access-control-policies) — ACL **default Allow**, match fields, priority, and actions.
- [Cloud Firewall — Configure Internet boundary policies](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/create-inbound-and-outbound-access-control-policies-for-the-internet-firewall) — inbound/outbound, allow/deny/monitor, priority, and domain engine.
- [Cloud Firewall — Access control policy examples](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/use-cases/configure-access-control-policies) — properly ordered examples across Internet/VPC/Internal.
- [Cloud Firewall — IPS configuration](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/prevention-configuration) — Monitor/Block and Loose/Medium/Strict modes.
- [Cloud Firewall — Intrusion Prevention](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/intrusion-prevention) — threat detection, TLS inspection, and limits.

### Logs, RAM, and Operations

- [Cloud Firewall — Log Audit](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/log-audit) — Traffic Logs, Event Logs, Operation Logs, and 7-day retention.
- [Cloud Firewall — Log Analysis overview](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/overview-of-log-analysis) — SLS integration and extended retention.
- [Cloud Firewall — Log fields](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/log-fields) — `log_type` per firewall and IPS events.
- [Cloud Firewall — FAQ about network traffic analysis](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/faq-about-network-traffic-analysis) — distinguishing CFW allow/drop from security groups and connectivity errors.
- [Cloud Firewall — Service-linked role authorization](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/security-and-compliance/authorize-cloud-firewall-to-access-other-cloud-resources) — role `AliyunServiceRoleForCloudFW`.
- [Cloud Firewall — Multi-account management](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/use-centralized-account-management) — Resource Directory/delegated administrator, centralized policies.
- [Cloud Firewall — Purchase subscription](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/purchase-the-cloud-firewall-subscription-edition) — billing models, instances, bandwidth, and policy quotas.

**Remember:** Cloud Firewall only protects **traffic that actually traverses a boundary with protection enabled**. Sound operations require four steps: **map topology and inventory → define valid flows → apply ACL/IPS with right priorities and placement → verify via logs, metrics, and tests**. Cloud Firewall is a vital defense layer, yet does not replace security groups, network policies, WAF, Anti-DDoS, RAM, or Java application authentication.
