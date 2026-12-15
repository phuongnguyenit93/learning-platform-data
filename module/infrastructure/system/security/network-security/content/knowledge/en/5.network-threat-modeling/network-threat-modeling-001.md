# Assets to Protect in a Network

## 1. Why Must Network Threat Modeling Start from Assets?

When designing a secure network, the first question is not "where do we need to place another firewall?" but rather **"what needs to be protected, why is it important, and what will happen if it is compromised?"**. The things that need to be protected are called **assets**. An asset can be customer information, encryption keys, administrative privileges, an essential DNS service, a connectivity path, or the ability to keep the entire system operational. An expensive network device is not necessarily the most critical asset; conversely, a small configuration file containing sensitive information can affect many systems.

**Network threat modeling** identifies assets, data flows, trust boundaries, actors that can exert impact, compromise scenarios, and mitigations. The results help decide where to apply network segmentation, firewalls, VPNs, connection authentication, IDS/IPS, DNS protection, wireless networks, and cloud infrastructure. This process needs to combine a business perspective with a technical perspective: what matters to the enterprise may not be clearly visible in a list of IP addresses.

After this lesson, you will be able to:

- Identify **business, data, identity, connectivity, foundational service, and management-plane assets** of a network system.
- Distinguish assets from threats, vulnerabilities, controls, and trust boundaries.
- Build an asset inventory, describe data flows, and identify critical dependencies.
- Prioritize assets based on impact to confidentiality, integrity, and availability rather than hardware value alone.
- Link assets to threat scenarios, defense layers, and ways to verify protection effectiveness.

## 2. Basic Concepts: Assets, Threats, and Risks

### 2.1. Assets Are More Than Servers and Devices

An **asset** is any tangible or intangible component that has value to the organization and needs protection against unwanted events. In a network model, assets can belong to multiple layers:

- **Business:** the ability to operate a payment application, process orders, manage human resources, or maintain an emergency communication channel.
- **Information:** customer records, payroll data, trade secrets, configurations, backups, and data transmitted across the network.
- **Identities and privileges:** administrative accounts, service accounts, session tokens, digital certificates, private keys, Wi-Fi/VPN credentials, and authorization policies.
- **Services and systems:** application servers, DNS, DHCP, NTP, identity management systems (IdP), RADIUS, proxies, VPN gateways, and monitoring services.
- **Transport and control infrastructure:** routers, switches, firewalls, access points, WAN links, routing tables, VLANs, ACLs, security groups, VPCs/VNets, and device management systems.

An asset can exist in multiple locations or states. For example, customer data may reside in a database (*data at rest*), appear in queries between a service and the database (*data in transit*), or be stored in backups. Each state has its own attack surface and protective measures.

### 2.2. Easily Confused Concepts

| Concept | Question to answer | Example |
|---|---|---|
| **Asset** | What needs to be protected? | Customer information database |
| **Security objective** | Which properties must be preserved? | No data exposure; data is not altered improperly; application remains available to serve |
| **Threat** | What event or action could cause harm? | Theft of administrative identity, denial-of-service attack |
| **Vulnerability** | What condition makes the threat easier to materialize? | Exposing administrative ports to the Internet, missing MFA, overly broad ACLs |
| **Attack surface** | Which paths can be reached or abused? | VPN portal, public API, guest Wi-Fi, device management ports |
| **Trust boundary** | Where does the trust level or authority change? | Internet → VPN → application network → database network |
| **Control** | Which safeguard reduces the risk? | MFA, deny-by-default firewall, network segmentation, monitoring |
| **Risk** | What is the concerning impact and how likely is it to occur? | Data breach when a malicious actor uses a compromised account |

For example: **internal DNS** is an asset. **Unauthorized modification of DNS records** is a threat scenario against integrity. **Overly broad zone modification permissions** is a vulnerability. **Configuration change authorization, logging, and change verification** are mitigations. You should not treat the name of a device or the name of a vulnerability as the entire threat model.

### 2.3. Asset Value by CIA and Additional Requirements

Three common attributes for assessing loss are **CIA**:

| Attribute | What happens when violated? | Example assets |
|---|---|---|
| **Confidentiality** | Information is viewed or obtained by unauthorized parties | Payroll data, session tokens, packets containing sensitive information |
| **Integrity** | Data/policies/records are modified without authorization or corrupted | DNS records, firewall configurations, routing paths, transaction information |
| **Availability** | Services or connections cannot be used as needed | VPN gateway, DNS resolver, WAN, application-to-database connectivity |

For networks, it is also necessary to consider **authenticity** (is it the intended device/user/service?), **accountability/traceability** (are there trustworthy logs for investigation?), **resilience/recoverability** (how long does recovery take?), and **operational safety** (especially for industrial or healthcare infrastructure). These additional attributes support assessment, though they do not replace CIA.

## 3. Asset Groups to Protect in a Network System

### 3.1. Layered Asset Map

| Asset group | Concrete examples | What could be lost | Inventory questions |
|---|---|---|---|
| **Business data and services** | Customer data, databases, payment APIs, HR systems | Information exposure, erroneous transactions, business disruption | Where does the data reside, who is allowed to use it, and which transmission flows cross the network? |
| **Identities, sessions, and secrets** | IdP, Active Directory, service accounts, SSH keys, API keys, certificates, VPN keys | Loss of control, impersonation, movement across zones | Who grants privileges, and how are secrets stored, rotated, and revoked? |
| **Servers and endpoints** | Employee workstations, servers, VMs, container nodes, IoT/OT | Data exposure, remote control, becoming an entry point | Which devices are unmanaged or slow to patch? |
| **Network devices and configurations** | Routers, switches, firewalls, ACLs, routing tables, VLANs | Misdirected access flows, blocked traffic, redirected connections | Who has permission to edit them, and how are changes verified? |
| **Foundational network services** | DNS, DHCP, NTP, PKI/CA, RADIUS/802.1X | Connections to wrong destinations, incorrect configuration assignment, inability to authenticate | Does losing the service cause many other systems to fail together? |
| **Access points and connectivity** | Internet uplink, WAN, VPN gateway, private link, Wi-Fi AP | Loss of connectivity, eavesdropping, or unauthorized access | Which paths cross trust boundaries; are redundant paths available? |
| **Cloud and overlay infrastructure** | VPC/VNet, subnets, route tables, security groups, cloud load balancers, private endpoints | Exposure of internal resources or loss of isolation between environments | Are cloud policies consistent with internal network rules? |
| **Management plane** | Bastion/jump hosts, device consoles, management APIs, IaC tools, OOB networks | A single unauthorized change causes widespread impact | Is administrative access separated from user data flows? |
| **Monitoring and response** | Syslog, NetFlow/IPFIX, DNS logs, IDS/IPS, SIEM, alert configurations | Loss of detection, investigation, and event evidence capabilities | Do logs have sufficient sources, synchronized time, and protection against tampering/deletion? |
| **Recovery and external dependencies** | Configuration backups, data backups, ISPs, DNS/IdP/cloud providers | Difficult recovery; cascading disruption | Which assets lie outside direct administrative control, and what fallback plans exist? |

This list is a reference framework; not all assets necessarily exist in a given organization by default. Verify against the actual architecture and agreed scope.

### 3.2. Do Not Overlook "Invisible" Assets

Several critical assets are often missed when simply pulling a device list from network scanning tools:

1. **Access privileges:** permission to modify firewall rules, route tables, or DNS configurations; cloud administrative accounts can affect entire network segments.
2. **Configurations and control state:** routing policies, firewalls, NAT, network policies, certificate configurations, and inter-domain trust rules.
3. **Recoverability:** switch/router configuration backups and the ability to rebuild the network after an incident; without backups, replacement hardware is still insufficient.
4. **Observability:** log streams, system time, IDS/IPS rule sets, and monitoring record storage; without them, an incident can unfold undetected.
5. **Data flows and trust relationships:** connections between an application and a database, between a VPN and an IdP, and between DNS and workstations; these are where controls are needed, even if they are not standalone devices.
6. **Provider availability:** ISP links, external DNS, cloud regions, or third-party identity services are direct dependencies of your own services.

For example, a firewall may have many accurate rules, yet if the **firewall administrative account** is compromised, nearly all rules can be modified. In this case, the administrative account and management flow deserve to be treated as critical assets on par with the firewall device itself.

## 4. Identifying Assets Using Data Flows and Trust Boundaries

An IP address inventory tells you *which devices exist*; a data flow diagram helps answer *which assets actually exchange data, where the trust level changes, and who is permitted to perform what action*. Both views must be used together.

### 4.1. Example: Remote Access HR System

Assume an enterprise has remote employees accessing an HR application over a VPN. The application retrieves information from a payroll database; authentication relies on an IdP and MFA. The system writes security logs to a monitoring platform. This is purely an illustrative model; workflows, protocols, and service placement will vary by implementation.

```mermaid
flowchart LR
    subgraph OUT["External zone - untrusted by default"]
        U["Remote employee / endpoint"]
    end
    subgraph EDGE["Boundary 1: Network perimeter"]
        V["VPN gateway"]
        F["Firewall / policy"]
    end
    subgraph APP["Boundary 2: Application zone"]
        A["HR application"]
        N["Internal DNS"]
    end
    subgraph DATA["Boundary 3: Data zone"]
        D["Payroll DB"]
    end
    subgraph ID["Identity and monitoring services"]
        I["IdP / MFA"]
        L["Log platform / SIEM"]
    end

    U -- "VPN tunnel" --> V
    V -- "Allowed flow" --> F
    F -- "Application access" --> A
    A -- "Data query" --> D
    V -. "Authentication" .-> I
    A -. "Name resolution" .-> N
    V -. "Security events" .-> L
    F -. "Network events" .-> L
    A -. "Application events" .-> L
```

From the diagram, the **Payroll DB** is not the only critical asset identified. The model must also include **user devices**, **VPN sessions**, **IdP and MFA**, **firewall policies**, **DNS**, **application permissions on the database**, **transmission paths**, **keys/certificates**, and **detection logs**. The boundary between the VPN and the application network, or between the application and the data zone, must still be controlled. A device being connected to the VPN does not mean it has access to all internal systems.

### 4.2. Examining Each Path with Six Questions

For a flow such as `HR application → Payroll DB`, describe:

1. **Source and destination:** which process/service actually initiates the connection? Which subnet or security zone do both ends reside in?
2. **Data:** is it payroll queries, identity records, tokens, or non-sensitive data?
3. **Permissions:** is the application read-only, allowed to write, or permitted to alter data schemas?
4. **Connectivity and authentication:** are the protocol/port, TLS/mTLS, service identity, and certificate verification appropriate?
5. **Boundaries:** does the flow cross a user zone, application zone, data zone, VPN, tenant, or cloud account?
6. **Observability and recovery:** what is logged, how are alerts raised, and how does the application recover if connectivity is lost?

**A trust boundary does not provide security on its own.** It marks a point requiring close examination because users, policies, trust levels, ownership, or execution environments change. Enforcement mechanisms may include firewalls, cloud policies, application authentication, IAM, encryption, access restrictions, or a combination of multiple layers.

### 4.3. Dependency Diagrams Reveal "Cascading Weak Points"

For example, the HR application may be unable to process new logins if the IdP goes down; the IdP may depend on DNS and NTP; the VPN gateway may also depend on the IdP. In that case, **DNS/NTP/IdP** have a major impact on availability even though they do not store payroll data themselves.

```mermaid
flowchart TD
    DNS["Internal DNS"] --> IDP["IdP / authentication"]
    TIME["NTP / trusted time"] --> IDP
    IDP --> VPN["VPN gateway"]
    IDP --> APP["HR application"]
    VPN --> ACCESS["Users can access service"]
    APP --> ACCESS
    DB["Database"] --> APP
    WAN["WAN / connectivity"] --> VPN
```

An arrow in the diagram indicates that **the component at the arrowhead depends on the preceding component**. A dependency may be continuous during normal operation or apply only during startup, authentication, or recovery. When assessing criticality, you must confirm the actual dependency type; otherwise, you may misjudge the impact when a component stops operating.

## 5. Process for Building an Asset Inventory for Threat Modeling

### Step 1: Define Scope and Business Objectives

Set boundaries for the model: an application, a network zone, a site-to-site connection, an enterprise Wi-Fi system, or an entire hybrid cloud environment. Specify the environment (production, staging), owning unit, critical services, and external components that still affect the system.

Example: "Protect payroll data and maintain HR application access for remote employees in production; includes VPN, IdP, DNS, firewall, application, database, and dependent logging infrastructure."

### Step 2: Gather Evidence from Multiple Sources

Cross-check data from **CMDB/asset inventory**, IPAM, approved network diagrams, endpoint management systems, cloud inventory, Infrastructure as Code repositories, firewall/switch/router configurations, DNS zones, certificate records, IAM systems, and traffic logs. System owners must confirm which parts are business-critical. Different sources may diverge due to ephemeral assets, configuration drift, or unmanaged assets.

Do not assume "not seen in CMDB" means "does not exist." Nor should you assume that discovering a device by IP means you have correctly identified its owner, value, and dependencies. If scanning is needed, perform it strictly within approved scope and testing authorization.

### Step 3: Record Key Attributes of Each Asset

An inventory record for threat modeling should include at least:

| Field | Meaning | Example |
|---|---|---|
| `asset_id`, `name`, `type` | Unique identifier, name, and type | `NET-APP-01`, HR application, application |
| `business_owner`, `technical_owner` | Business and operational accountable owners | HR process owner, application operations team |
| `environment`, `zone`, `location` | Environment, network zone, deployment location | production, application zone, cloud region |
| `data_classification` | Sensitivity of processed/stored data | Internal, confidential, sensitive personal data per organizational policy |
| `exposure`, `entry_points` | Who can reach it and through which paths | Only from VPN and authorized user groups |
| `dependencies`, `data_flows` | Dependencies and allowed connections | IdP, DNS, Payroll DB; app → DB |
| `security_objectives` | Impact to confidentiality, integrity, availability | C: high; I: high; A: medium |
| `controls`, `logging`, `recovery` | Existing safeguards and verification methods | RBAC, TLS, segmentation; logs; backup and RTO/RPO |
| `last_verified`, `evidence` | Verification timestamp and supporting evidence | Date of IaC reconciliation and owner sign-off |

Illustrative sample record (the values below are for learning purposes only, not a pre-built configuration of a real system):

```yaml
asset_id: NET-DATA-001
name: Payroll database
type: data_store
environment: production
zone: sensitive-data
business_owner: HR
technical_owner: Platform-DB
data_classification: confidential
security_objectives:
  confidentiality: high
  integrity: high
  availability: high
exposure: private-network-only
allowed_data_flows:
  - source: NET-APP-001
    purpose: read-write-through-application
dependencies:
  - NET-ID-001
  - NET-BACKUP-001
existing_controls:
  - restricted-network-policy
  - service-identity
  - tls-in-transit
  - database-audit-logging
evidence_to_verify:
  - policy-as-code-review
  - permission-review
  - restore-test
```

Fields such as `type`, `security_objectives`, and `data_classification` should use the organization's standardized taxonomy. The template above records assets, dependencies, and evidence; it does not replace an active CMDB or authorization policy.

### Step 4: Connect Assets to Data Flows and Dependencies

For each critical asset, document **who calls it**, **what it calls**, **which foundational services it requires**, **which paths cross other trust boundaries**, and **minimum required permissions**. Pay special attention to administrative paths outside business paths: an application may have read-only database access, while operations staff may have permission to modify the entire configuration through a jump host. Missing either path leaves threat scenarios uncovered.

### Step 5: Assign Ownership and Lifecycle

Each asset needs a risk decision owner and a technical control implementer. New assets, zone moves, ownership transfers, or decommissioning must update the inventory, flow diagrams, and connectivity policies alike. For short-lived cloud or container assets, combine automated discovery with ownership and deployment purpose metadata.

## 6. Classifying Criticality and Selecting Priority Assets

### 6.1. Assess by Business Impact

Do not judge criticality solely by hardware purchase price. A low-cost DNS resolver can affect thousands of users; a small data backup copy can contain strictly confidential information.

Assets can be roughly grouped into four tiers according to organizational policy:

| Priority tier | Interpretation | Conditional examples |
|---|---|---|
| **Very high — crown jewels** | Loss of control can cause severe or widespread consequences | Sensitive data, privileged identity issuance systems, critical root keys |
| **High** | Disruption or compromise significantly impacts operations | Main perimeter firewalls, VPN gateways, critical DNS/IdP |
| **Medium** | Impact is containable within a bounded scope; feasible recovery options exist | An internal service with alternate paths and minimal sensitive data |
| **Low** | Small, localized impact with straightforward recovery | Isolated test environment containing no real data |

These examples are not default ratings: the same DNS server may be **very high** if it serves all critical services, or lower if independent redundancy exists. Determine priority based on data, dependencies, blast radius, and business requirements.

### 6.2. Factor in Sensitivity, Exposure, and Recoverability

For assets with the same business impact tier, review priority may differ due to:

- **Exposure:** assets with public interfaces, located on guest Wi-Fi, or accessible by third parties require different scrutiny than assets with strictly limited flows.
- **Privilege:** administrative accounts, IAM systems, or cloud management channels have the ability to alter many other assets.
- **Centralized dependency:** a single DNS, IdP, or WAN path can become a *single point of failure*.
- **Detectability:** lack of logs, lack of device identification, or lack of a baseline increases investigation difficulty.
- **Recoverability:** Recovery Time Objective (**RTO**), Recovery Point Objective (**RPO**), redundancy options, and restore test evidence.

**Note:** the criticality of an *asset* differs from the *risk score of a scenario*. A very critical asset may already be well protected; a less critical asset can still carry a high-risk scenario if its access path leads to a crown jewel asset.

### 6.3. An Easy-to-Apply Qualitative Scoring Template

When comparing multiple scenarios, the project team can use an internal scale for **impact** and **likelihood**, such as 1–5. The score `impact × likelihood` only helps prioritize review order and **is not a precise statistical probability**. Record the rationale for scoring and the conditions of each tier.

Illustrative example:

| Scenario | Related assets | Impact (1–5) | Likelihood (1–5) | Illustrative score | Priority action |
|---|---|---:|---:|---:|---|
| Cloud misconfiguration accidentally exposes database to Internet | Sensitive data, security group | 5 | 3 | 15 | Narrow network permissions; review changes and configuration alerts |
| An internal DNS server stops operating | DNS, applications, and login | 4 | 3 | 12 | Check HA/failover, monitoring, and recovery |
| Isolated test machine is disrupted | Test environment | 1 | 2 | 2 | Maintain baseline configuration and backups as needed |

The numbers are **assumed** by the analyst in the example; for a real system, they must be backed by configuration data, exposure levels, operational history, business assessment, and active controls. After adding controls, re-evaluate **residual risk** instead of assuming that having a firewall reduces risk to zero.

## 7. Linking Assets to Threat Scenarios

Only after identifying the right assets should you examine actions or events that could violate security properties. **STRIDE** is a prompt framework for questioning each component and data flow:

| STRIDE category | Questions for network assets | Example assets and defense directions |
|---|---|---|
| **Spoofing** | Who could impersonate a user, device, or service? | VPN/IdP: phishing-resistant MFA where appropriate, device certificates, service identities |
| **Tampering** | Who could alter content or transmission policies? | DNS/routes/firewalls: change control, configuration authorization, integrity checks |
| **Repudiation** | Is there sufficient evidence of who changed a configuration or accessed data? | Admin accounts/logs: time-synchronized, protected, and retained logs per requirements |
| **Information Disclosure** | Where could data or keys be read? | Databases/APIs/packets: authorization, encryption in transit, secrets protection |
| **Denial of Service** | What happens if a foundational service or link stops operating? | DNS/WAN/VPN: capacity headroom, rate limiting, redundancy, and recovery plans |
| **Elevation of Privilege** | Could narrow permissions be turned into broad administrative rights? | Jump hosts/IAM/cloud: least privilege, separation of duties, monitoring of admin actions |

STRIDE helps systematize questions but does not automatically uncover every threat. You must also consider operator error, misconfiguration, hardware failure, natural disasters, third-party incidents, and impacts from unobserved dependencies.

### 7.1. Example Table Linking Assets → Events → Defense Layers

| Critical asset | Scenario to analyze | Defenses and verification methods |
|---|---|---|
| Device administrative accounts | Account is hijacked and used to alter ACLs or routes | MFA/admin access control, bastion, authorization; reconcile admin lists and change logs |
| Internal DNS | Records are modified improperly or resolver goes down | Restrict zone edit permissions, anomaly monitoring, redundancy; test failover and review audit logs |
| VPN gateway | Unauthorized remote access or VPN overload | Strong authentication, policy-compliant trusted devices, timely patching, session monitoring; test role-based access |
| Enterprise Wi-Fi | Unapproved device accesses the same internal zone | 802.1X/EAP-TLS where appropriate, separate guest Wi-Fi, device control; review policies and sample connections |
| Data segment | Machine in user zone connects directly to database | Deny-by-default between zones, allow only specific flows; verify connectivity matrix from authorized locations |
| Cloud VPC/VNet | Rules or routes create unexpected access paths | IaC review, policy guardrails, configuration and drift monitoring; review effective routes/security rules |
| IDS/IPS and logs | Loss of event sources or disabled rules | Monitor log continuity, config modification permissions, telemetry-loss alerts; perform event ingestion checks |
| Keys, certificates, and secrets | Secrets used out of scope or expired causing service outage | Key/certificate lifecycle management, usage scope limits, revocation and rotation; reconcile age and access permissions |

The measures above must match the real risks of each environment. For example, DNSSEC can help authenticate the origin and integrity of DNS data within an appropriate validation chain, but it **does not replace** protecting zone administration accounts or authorizing internal DNS access.

## 8. Hands-On Example: Identifying Crown Jewels in a Hybrid Network

Assume a company has employees using laptops to access an HR system over VPN. The internal application runs on cloud VMs, the database containing payroll data sits in a separate zone, and IdP and DNS are managed by the infrastructure team. Firewalls or security groups control flows between zones, while centralized logging supports intrusion detection.

### 8.1. Listing Assets by Impact Level

| Asset | Why protection is needed | Assumed priority |
|---|---|---|
| **Payroll data and database access permissions** | Data leakage or corruption directly impacts employees, legal obligations, and operations | Very high |
| **IdP, privileged accounts, and authentication keys** | Governs authentication and authorization and can affect multiple services | Very high |
| **HR application and service identity** | Legitimate path for reading/writing payroll data; misconfigured permissions cause leakage or tampering | High |
| **VPN gateway, authorized laptops** | Remote access entry point; device posture affects session trust level | High |
| **Firewalls/security groups and route tables** | Determines which connections cross boundaries and isolates the data zone | High |
| **DNS, certificates, and system time** | Supports name resolution and authentication; failure can have cascading effects | High, architecture-dependent |
| **Logs/SIEM and backups** | Supports detection, investigation, and recovery after errors or incidents | High |

The tiers above are **assumptions for lesson purposes**. Business owners must confirm confidentiality and service continuity requirements.

### 8.2. Writing Asset-Based Threat Hypotheses

**Scenario A — Remote access account is abused.** The target asset is payroll data; the access path goes through user identity, VPN, and the application. Questions to verify: what factors does the VPN authenticate, does the application enforce per-role authorization properly, do laptops meet device policies, and do logs help detect anomalous login sessions? A successful VPN session must not by default allow direct database connectivity.

**Scenario B — Cloud security group is configured too broadly.** The target asset is the data zone and connectivity policies. Questions to verify: does the database have a public interface, do routes create unintended paths, and how are policy changes approved and monitored? Verification methods include reviewing effective policies, inspecting IaC, and testing connectivity permissions from authorized sources.

**Scenario C — DNS or IdP stops operating.** The directly affected asset is the identity service, but **the HR application and employee access** can lose availability together. Verify redundancy mechanisms, recovery time, behavior of cached valid credentials, and planned recovery test results.

**Scenario D — Loss of observability.** If the VPN remains operational while the gateway stops sending logs, the organization may fail to detect anomalous behavior in time. The assets to protect here are telemetry streams, monitoring configurations, and investigative capability. Check "missing logs" alerts, integrity, and record retention periods.

### 8.3. Turning the Model into Architectural Decisions

- **Data zone:** only the application and controlled administrative paths are allowed to connect; enforce service identities and least privilege at the data layer.
- **User/VPN zone:** authorize by role and access conditions, never treating a VPN connection as permission to access the entire network.
- **Management plane:** separate administrative privileges and flows from user traffic; protect accounts, policy modification operations, keys, and backup configurations.
- **Foundational services:** examine dependency risks on DNS, IdP, certificates, and links; define detection and recovery procedures when they are disrupted.
- **Detection and response:** collect logs from points where policies and boundaries can be verified, including VPN, firewall, IdP, application, and cloud control plane.

Outputs should be **validated flow diagrams, an asset list with owners, an allowed connectivity matrix, prioritized risk scenarios, and verifiable action items**. A network diagram and IP list alone are not enough.

## 9. Protecting Assets Across Multiple Layers

Defense layers should be tied to the assets and boundaries being protected:

| Defense layer | Primary assets protected | Practical verification |
|---|---|---|
| **Network segmentation and firewalls/ACLs** | Data, application, management, and user zones | Allowed-flow matrix, path checks, and removal of stale rules |
| **VPN, connection authentication, Zero Trust** | Identities and access from less-trusted devices/zones | Proof of identity, device posture, and per-resource authorization |
| **TLS/mTLS, certificate management, secrets** | Data in transit, service identities, and keys | Peer authentication checks, certificate lifecycle, and secret access permissions |
| **IDS/IPS, network monitoring, and logging** | Detection, analysis, and response capabilities | Log completeness checks, alert quality, telemetry continuity |
| **Protection of DNS/DHCP/NTP and foundational services** | Integrity of name resolution, client configuration, and time | Change control, redundancy, anomaly alerts, and failover tests |
| **Wireless networks** | Device authentication and guest/IoT Wi-Fi isolation | 802.1X policy where appropriate, zone separation, and roaming/guest access review |
| **Cloud network/IAM/IaC** | VPC/VNet, routes, security groups, control plane, and workloads | Drift reviews, effective permission checks, traceable change workflows |
| **Backups, HA, and incident recovery plans** | Recoverability of data, configurations, and services | Restore/failover tests, comparing results against committed RTO/RPO |

**Defense in depth** does not mean deploying every tool for every asset. For example, protecting a database requires combining network connection limits, application permission controls, service authentication, encryption, logging, and recovery plans. If a network-layer policy is wrong, database access permissions still provide the next layer of defense; if an application account has overly broad permissions, a firewall alone cannot restrict every action inside an allowed connection.

## 10. Reviewing the Model and Maintaining It Through Changes

For each critical asset, conduct a short review using these questions:

1. **Identification:** are the owner, function, deployment location, and versions/copies of the asset known?
2. **Value:** have consequences of losing confidentiality, integrity, and availability—along with recovery requirements—been defined?
3. **Entry paths:** who/which devices can reach it, over which protocols, and across which boundaries?
4. **Permissions:** are administrative and business permissions separated and scoped to need?
5. **Dependencies:** would an outage of DNS, IdP, cloud, ISP, or another server stop the asset from functioning?
6. **Evidence:** are there configurations, logs, policy review results, and recovery tests proving that controls work?
7. **Lifecycle:** have recent changes in network, application, identity, or cloud infrastructure been reflected in the model?

The model must be updated when **new services**, **connectivity changes**, **newly opened ports**, **provider changes**, **new groups granted VPN/Wi-Fi**, **cloud migrations**, **authentication changes**, or **incidents** occur. Periodic reviews are also important, though scheduled reviews alone can miss risks introduced immediately after a change.

### Common Pitfalls

| Pitfall | Why it creates gaps | How to fix |
|---|---|---|
| Listing only routers, switches, and servers | Misses data, secrets, administrative rights, and business boundaries | Start from business objectives and data flows |
| Assuming the internal network is trusted | Overlooks risks from compromised accounts, endpoints, or cross-zone flows | Authorize per resource, authenticate, and enforce controls across every boundary |
| Looking only at assets with IP addresses | Misses cloud control planes, IAM accounts, policies, backups, SaaS | Combine multiple inventory sources and confirm owners |
| Ignoring dependencies | Underestimates cascading failures from DNS, IdP, WAN, or PKI | Map dependencies and verify recoverability |
| Treating a configured control as already effective | Rules may be wrong, logs missing, redundancy never tested | Tie every control to verification evidence |
| Equating asset criticality with risk score | Misses the distinction between asset value and compromise scenarios | Value assets first, then assess individual risk scenarios |

## 11. Practice Exercises

**Exercise 1 — Classify assets.** An enterprise has: (A) customer data; (B) a VPN gateway; (C) a cloud deployment API key; (D) an internal DNS system; (E) firewall rules; (F) administrative access logs. Assign them to appropriate asset groups and identify the priority CIA attributes for each.

*Hint:* A is information, prioritizing confidentiality and integrity; B is an access point, prioritizing availability and access authentication; C is a secret/identity, prioritizing confidentiality and privilege management; D is a foundational service, prioritizing integrity and availability; E is a control policy, prioritizing integrity; F is monitoring evidence, prioritizing integrity, traceability, and availability during investigations. All three CIA attributes may still require protection depending on business requirements.

**Exercise 2 — Map flows.** For a cloud order management application, employees connect over corporate Wi-Fi; the application uses an external IdP and a database in a private subnet. Draw the entry points and trust boundaries, identifying at least five assets other than the database. A solution may include Wi-Fi APs and device authentication, IdP, accounts/sessions, the application, security groups, DNS, certificates, logs/SIEM, and WAN links. Specify what changes if each dependency is compromised.

**Exercise 3 — Prioritize risks.** A cloud security group is modified, making a data service reachable from an unintended source. Identify the target assets, the change in attack surface, two mitigations, and at least two pieces of verification evidence. An appropriate answer: data and network policy are the assets; network reachability expanded; restrict inbound by source/need and require IaC review; verify via effective rules, change history, approved connectivity tests, and drift alert logs.

**Exercise 4 — Identify single points of failure.** Suppose a VPN and an application share one IdP, and the IdP depends on a group of DNS resolvers. If the resolvers stop operating, determine the direct and indirect impacts, and raise questions about failover, RTO, and testing methods. You cannot assume all sessions drop immediately, since cache behavior and existing sessions depend on implementation: each connection type must be verified.

## 12. Summary

A useful network threat model must connect **assets to protect → value and protection objectives → access paths/dependencies → threat scenarios → controls → verification evidence**. Network assets encompass more than devices: data, identities, keys, DNS, administrative privileges, connectivity, cloud policies, detection systems, and recoverability can all determine a service's security posture. Only by accurately identifying crown jewels and their dependencies can engineering teams prioritize segmentation, firewalls, VPNs, IDS/IPS, monitoring, and recovery based on real business impact.

### Further Reading

- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): risk assessment framework based on assets, impact, and threat conditions.
- [NIST SP 800-154 — Guide to Data-Centric System Threat Modeling](https://csrc.nist.gov/pubs/sp/800/154/ipd): a data-centric approach to threat modeling; this is a reference **draft**, not a finalized standard.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): principles for access control based on resources and trust boundaries.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): catalog of security and privacy controls.
- [OWASP — Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): questions and practices for asset- and data-flow-based threat modeling.
