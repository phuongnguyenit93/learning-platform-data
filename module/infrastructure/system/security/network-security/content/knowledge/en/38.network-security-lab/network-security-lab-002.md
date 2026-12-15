# Network Security Lab: Drawing Topology and Trust Boundaries

## 1. Context and Objectives

A network diagram that merely lists routers, switches, and IP addresses is not enough to explain how secure a system is. For security work, it is necessary to see **where data flows from and to**, **which party is trusted at what level**, **where authorization must be enforced**, and **which paths are forbidden**. That is the purpose of drawing a **network topology** alongside **trust boundaries**.

In the **SECURITY_NETWORK_SECURITY** module, knowledge of network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks, and cloud infrastructure is brought together into a verifiable design exercise. Learners apply traffic analysis and threat modeling to produce a security map that supports operations, change reviews, and incident response.

After completing this lab, you can:

1. Read system requirements and build a topology at the network/security zone level.
2. Identify assets, sensitive data, entry points, and subjects with different trust levels.
3. Clearly draw **trust boundaries**, linking each boundary-crossing flow to a policy enforcement point.
4. Build a network flow matrix with direction, protocol, port, identity, encryption, and allow/deny status.
5. Point out potential unauthorized access paths and propose mitigations.
6. Build a test suite to prove the diagram matches the actual enforced policy.

**The final deliverable of the lab** is a fully annotated topology diagram, trust boundary table, flow matrix, and test list with expected results. The lesson provides data and reference answers so you can execute independently in a lab environment.

## 2. Concepts to Distinguish

### 2.1. Physical Topology and Logical Topology

| Perspective | Represents | Used to Answer |
| --- | --- | --- |
| **Physical** | Devices, network ports, cabling, access points, WAN links | Which devices can an outage or traffic pass through? |
| **Layer 2 / Layer 3** | VLANs, subnets, gateways, routing tables, VRF, NAT | What IP paths exist between two zones? |
| **Application logic** | Reverse proxies, APIs, databases, DNS resolvers, IAM, cloud services | Between which components does business data move? |
| **Security** | Trust zones, trust boundaries, enforcement points, identity, allow/deny, sensors | Where is policy enforced and how might it be bypassed? |

In this lesson, prioritize **logical and security** diagrams. A separate physical diagram can be added if evaluating redundant WAN links, single points of failure, or IDS/IPS sensor placement.

### 2.2. Trust Zones, Trust Boundaries, and Enforcement Points

- **Trust zone:** a set of components managed under a similar access policy, such as DMZ, application, data, management, guest Wi-Fi, or cloud resources.
- **Trust boundary:** where **trust assumptions change** as a request or data passes through. For example, Internet → DMZ, application → database, remote staff → administrative privileges.
- **Enforcement point:** where access decisions are actually checked and enforced, such as a next-generation firewall (NGFW), ACL, ZTNA proxy, VPN gateway, PAM/bastion, security group, Kubernetes NetworkPolicy, or database authentication layer.
- **Security control:** a protective policy or mechanism: default deny, MFA, TLS/mTLS, IDS/IPS, WAF, DNS filtering, logging, port restrictions, service authentication.
- **Data flow:** a directed exchange between two components, along with its purpose and operational conditions.

**Important:** a trust boundary does not have to coincide with a VLAN, subnet, or network device. Two processes on the same subnet belonging to different tenants still have a trust boundary; conversely, two different subnets may be managed by the same service policy. **Drawing a boundary line does not automatically create a security control**: you must indicate which mechanism blocks or permits traffic crossing that line.

### 2.3. How to Identify Boundaries

Ask about each flow: do the sender and receiver share the same administration and trust level; are credentials re-verified; does data sensitivity change; does the connection leave a machine, zone, tenant, cloud account, or provider? A “yes” answer usually signals the need to document a trust boundary.

For example, a user logging into a VPN **does not implicitly** grant SSH permission to the database. The VPN network is an entry point; an SSH session or data access still requires specific permission checks at the bastion and target host.

## 3. Problem Statement: Multi-Zone Sales System

The security team is tasked with diagramming the architecture for a sales application with the following components:

- Customers access the public HTTPS portal via NGFW and WAF/reverse proxy.
- The backend application processes orders and accesses the PostgreSQL database.
- Office staff only use the web interface and do not access the database directly.
- Remote staff administer the system via a ZTNA gateway with MFA and a bastion.
- Guest Wi-Fi may only access the Internet; it cannot connect to internal systems.
- A reconciliation workload in the cloud needs to call an approved internal API over a private connection.
- An internal DNS resolver provides name resolution; a SIEM collects security logs.

The design goal is to **allow exact necessary flows** without creating open paths from the Internet, guest network, or user workstations to the database and management network.

### 3.1. Lab Scope and Assumptions

The addresses below are **illustrative addresses**, not representing any production network. All changes and connectivity tests are performed only on lab infrastructure or authorized systems.

| Zone | Sample Subnet / Range | Notable Components | Relative Trust Level |
| --- | --- | --- | --- |
| Z0 — Internet / external parties | Unmanaged | Customers, remote staff networks, Internet | Untrusted |
| Z1 — DMZ / edge | 10.60.10.0/24 | NGFW, WAF/reverse proxy **10.60.10.10**, ZTNA gateway | Externally exposed zone |
| Z2 — Application | 10.60.20.0/24 | Backend API **10.60.20.10** | Conditionally trusted |
| Z3 — Data | 10.60.30.0/24 | PostgreSQL **10.60.30.10** | Highly sensitive |
| Z4 — Management | 10.60.40.0/24 | Bastion **10.60.40.10** | Highly privileged |
| Z5 — Office | 10.60.50.0/24 | Staff machines, access switches | Managed devices without implicit server rights |
| Z6 — Guest Wi-Fi | 10.60.60.0/24 | Guest devices via guest SSID | Untrusted |
| Z7 — Security services | 10.60.70.0/24 | DNS **10.60.70.53**, SIEM **10.60.70.20** | Supporting infrastructure needing protection |
| Z8 — Cloud | 10.80.10.0/24 | Reconciliation job and cloud gateway | Separate operational domain, conditionally trusted |

**Deployment assumptions:** subnets have gateways and segmentation, and inter-zone traffic is controlled at the NGFW or equivalent segmentation policy. The Internet gateway has necessary NAT/routing. The cloud gateway has an IPsec site-to-site VPN or private connection terminating under control at the organization's edge. The example is a **logical diagram**; physical links, device interfaces, and specific routes are defined by a separate network design.

**Data scope:** customer account data, shipping addresses, and orders are stored in Z3. Sensitive data must not be transferred to Z0/Z6 via unapproved paths. The operations team is responsible for protecting both the traffic and administrative privileges of systems holding this data.

## 4. Practical Step 1: Draw the Overall Topology

Draw the zones by trust level; each zone contains key components. Arrows represent **intended logical flows**, with ID labels to cross-reference the matrix table. A direct arrow between two services does **not** mean traffic bypasses the firewall; mandatory control points are specified in the trust boundary table and deployment policy.

~~~mermaid
flowchart LR
    subgraph OUT["Z0 | External Sources"]
        INTERNET["Internet Customers"]
        REMOTE["Remote Staff"]
    end
    subgraph EDGE["Z1 | DMZ and Network Edge"]
        FW["NGFW / NAT / IPS"]
        WAF["WAF + Reverse proxy<br/>10.60.10.10"]
        ZTNA["ZTNA gateway + MFA"]
    end
    subgraph APPZONE["Z2 | Application"]
        API["Backend API<br/>10.60.20.10"]
    end
    subgraph DBZONE["Z3 | Data"]
        DB[("PostgreSQL<br/>10.60.30.10")]
    end
    subgraph ADMIN["Z4 | Management"]
        BASTION["Bastion / PAM<br/>10.60.40.10"]
    end
    subgraph OFFICE["Z5 | Office"]
        STAFF["Staff Machines"]
    end
    subgraph GUEST["Z6 | Guest Wi-Fi"]
        VISITOR["Guest Devices"]
    end
    subgraph SECURITY["Z7 | Security Services"]
        DNS["DNS resolver<br/>10.60.70.53"]
        SIEM["SIEM<br/>10.60.70.20"]
    end
    subgraph CLOUD["Z8 | Cloud"]
        JOB["Reconciliation Job"]
        CGW["Cloud VPN gateway"]
    end

    INTERNET -->|"F01 TLS/443"|FW
    FW -->|"F01"|WAF
    STAFF -->|"F07 TLS/443"|WAF
    WAF -->|"F02 TLS/8443"|API
    API -->|"F03 TLS TCP/5432"|DB
    REMOTE -->|"F04 TLS/443 + MFA"|ZTNA
    ZTNA -->|"F05 SSH/22"|BASTION
    BASTION -->|"F06 SSH/22"|API
    VISITOR -->|"F08 Internet only"|FW
    API -.->|"F09 DNS/53"|DNS
    FW -.->|"F10 Syslog TLS/6514"|SIEM
    WAF -.->|"F10 logs"|SIEM
    ZTNA -.->|"F10 logs"|SIEM
    JOB -->|"Private tunnel"|CGW
    CGW -->|"F11 via IPsec"|FW
    FW -->|"F11 TLS/8443"|API
~~~

The diagram above is a **logical topology**, insufficient for direct implementation. When translating to a construction/implementation design, you must add NIC counts, interfaces, trunk/access VLANs, routes, HA gateways, NAT addresses, IPsec termination points, and network sensor placements. A single F01 or F11 arrow may traverse multiple physical hops.

### 4.1. Lab Notation Conventions

| Symbol | Meaning |
| --- | --- |
| **Z0–Z8** boxes | Network zones or administrative domains |
| Solid arrow with Fxx | Primary proposed/evaluated access flow |
| Dashed arrow | Supporting flows such as DNS and logs, still requiring policy |
| **TB-xx** in boundary table | Location of trust level transition and access check |
| Database icon | Asset containing data requiring protection |
| Protocol/port label | Suggested connection requirement; must be verified with service owner |

Do not rely solely on red/green color as evidence of access rights. If drawing with diagrams.net, Visio, or similar tools, include a legend for “allow/deny/proposed”, as black-and-white printouts or color-vision-impaired viewers must still understand the diagram.

## 5. Practical Step 2: Mark the Trust Boundaries

Identify where transitions occur from one trust domain to another. Place codes **TB-01...TB-08** on boundary-crossing edges in your diagram and link them to the following table:

| Boundary | Boundary-Crossing Flows | Core Security Question | Enforcement Point / Required Conditions |
| --- | --- | --- | --- |
| **TB-01** Internet → DMZ | F01, F04 | Who can connect to the edge? | NGFW limits published services; WAF on web branch; ZTNA authenticates identity, MFA |
| **TB-02** DMZ → application | F02 | Which services can the reverse proxy call? | Firewall/segmentation allows only WAF to API TCP/8443; TLS, appropriate API auth |
| **TB-03** Application → data | F03 | Which services can read/write the DB? | Only backend allowed to DB TCP/5432; TLS and least-privilege DB account |
| **TB-04** Administrator → privileged zone | F04–F06 | Does the identity have system operations rights? | ZTNA + MFA + device check + bastion/PAM, session logging, time-bound privileges |
| **TB-05** Office → serving systems | F07 | Which services can staff use? | HTTPS only to published interface; no direct path to DB/management |
| **TB-06** Guest → corporate network | F08 | Can guest Wi-Fi break out of the guest zone? | Separate SSID/VLAN, client isolation as needed, deny to internal RFC1918, controlled Internet egress |
| **TB-07** Application zone → infrastructure services | F09–F10 | Can DNS, logs, and monitoring be abused? | Approved resolver; DNS/egress limits; ACL/log transport and SIEM access control |
| **TB-08** Cloud → on-premises | F11 | Are cloud workloads trusted like internal hosts? | Dedicated IPsec, cloud/on-prem segmentation, workload auth, TLS, allow exact API and service |

**Note:** a single flow can cross **multiple** trust boundaries. For example, administrative session F04–F06 travels from the Internet through ZTNA to the bastion, then crosses into Z2. Edge MFA does not replace SSH authorization on the target machine; sessions to target hosts must be granted and logged by role. Similarly, IPsec only protects transit between two gateways and does not automatically verify the API caller.

### 5.1. Illustrating a Path Crossing Multiple Boundaries

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Internet Customer (Z0)
    participant W as WAF/Reverse proxy (Z1)
    participant A as Backend API (Z2)
    participant D as PostgreSQL (Z3)
    C->>W: HTTPS 443 | via NGFW / TB-01
    W->>W: Inspect HTTP, apply rate limit / WAF policy
    W->>A: HTTPS 8443 | TB-02
    A->>A: Authenticate and check business authorization
    A->>D: TLS PostgreSQL 5432 | TB-03
    D-->>A: Data scoped to authorized permissions
    A-->>W: Filtered data response
    W-->>C: HTTPS response
~~~

At each hop, record **who is responsible for the control**. Business authentication and response filtering are application-layer controls; network controls only restrict IP paths and protocols and do not prove which SQL queries are valid.

### 5.2. Boundaries Must Be Marked at the Permission Level, Not Just IP

Consider two scenarios:

1. Two workloads in the same subnet Z2 use different service accounts. The first workload has permission to update orders, while the second can only read status. **A trust boundary by service identity still exists**, even though the network diagram has no router between them.
2. The ZTNA gateway sees multiple users exiting from the same NAT IP. If the management rule only allows “NAT IP → bastion”, everyone can share one network path. **Bastion/PAM must verify the user and role** independently of IP restrictions.

Therefore, combine **network topology** with **identity and access topology**. You can annotate service accounts, PKI/mTLS, RBAC, and PAM roles next to critical arrows.

## 6. Practical Step 3: Build the Flow Matrix

Each row must include ID, source, destination, direction, port, data nature, authentication method, enforcement point, and decision. This matrix will serve as input for firewall/security group policies and test cases.

### 6.1. Flows to Allow

| ID | Source → Destination | Protocol/Port | Conditions and Controls | Purpose |
| --- | --- | --- | --- | --- |
| **F01** | Internet → WAF in DMZ | TCP/443, HTTPS | NGFW/NAT publishes HTTPS only; WAF filters requests | Public web |
| **F02** | WAF 10.60.10.10 → API 10.60.20.10 | TCP/8443, HTTPS | Segmentation allows WAF only; TLS re-encryption, appropriate auth | API forwarding |
| **F03** | API 10.60.20.10 → DB 10.60.30.10 | TCP/5432, PostgreSQL with TLS | Firewall allows specific source only; DB authenticates with least-privilege service identity | Business queries |
| **F04** | Remote administrator → ZTNA | TCP/443, TLS | MFA, device posture, identity-based policy | Access gateway entry |
| **F05** | ZTNA → bastion 10.60.40.10 | TCP/22, SSH (lab model) | ZTNA policy + bastion authentication, appropriate operation rights | Admin jump point entry |
| **F06** | Bastion → API 10.60.20.10 | TCP/22, SSH | Approved admins only, short-lived keys/credentials; session audit | Backend maintenance |
| **F07** | Staff machines Z5 → WAF | TCP/443, HTTPS | Web interface only; app authentication and authorization | Business operations |
| **F08** | Guest Z6 → Internet | Per approved egress policy | Firewall and guest Wi-Fi; no route/allow to internal zones | Guest Internet |
| **F09** | API → DNS resolver 10.60.70.53 | UDP/TCP 53 | Internal resolver only; query limits, DNS log monitoring | Name resolution |
| **F10** | Log producers → SIEM 10.60.70.20 | TCP/6514 Syslog over TLS in example | Log source authentication, source/destination limits, certificate management | Event centralization |
| **F11** | Cloud reconciliation job → internal API | TCP/8443 HTTPS over IPsec tunnel | Gateway, firewall, service auth/mTLS, minimal API scope | Approved data sync |

**Implementation note:** path F10 represents logs from NGFW/WAF/ZTNA; other devices may use agents, HTTPS, or other collection protocols. Do not assume every device supports Syslog TLS/6514. Flow F08 must clearly specify DNS, captive portal, proxy, and required ports per the guest network Internet policy; avoid writing “any/any” just to keep the lab short.

### 6.2. Flows to Explicitly Deny

| ID | Source → Destination | Why Must It Be Blocked? |
| --- | --- | --- |
| **D01** | Guest Z6 → DB Z3 (all ports) | Guest network has no right to access internal data |
| **D02** | Office machines Z5 → DB Z3 TCP/5432 | Users operate through the application, never directly against DB |
| **D03** | Internet → API Z2 directly TCP/8443 | Only WAF/reverse proxy may reach the API |
| **D04** | Internet → bastion Z4 TCP/22 | Administration must go through ZTNA/MFA |
| **D05** | API Z2 → any host/port in Z3 | Allow only the DB at its exact address and protocol |
| **D06** | Cloud job Z8 → management network Z4 | Reconciliation only needs the API, not admin privileges |
| **D07** | Guest Z6 → internal resolver Z7 | Prevent guests from abusing internal DNS/services |
| **D08** | Unmanaged machines → ZTNA/admin connection | Does not meet device and identity requirements |

The **default deny** rule should be applied at appropriate boundaries and enforcement points, after inventorying dependencies such as DNS, NTP, backup, monitoring, HA, and device management paths. Separating VLANs while keeping an inter-zone **allow any any** rule eliminates most of the value of segmentation.

## 7. Practical Step 4: Attach Risks to Boundaries

Marking trust boundaries becomes meaningful when each boundary is paired with **a security assumption that could be broken** and how to test that assumption.

| Boundary | Hypothetical Threat Scenario | Potential Impact | Priority Controls |
| --- | --- | --- | --- |
| TB-01 | Internet sends malicious requests or credential stuffing | Account takeover, service disruption | WAF, rate limit, authentication, log monitoring |
| TB-02 | DMZ is compromised and scans the entire application subnet | Lateral movement from edge | Allow WAF → API exact port, hardening, IDS/IPS |
| TB-03 | Backend is compromised and uses an over-privileged DB account | Data exposure/modification | Open only 5432 to DB, DB RBAC, audit, secrets protection |
| TB-04 | Operator account leaked or admin session hijacked | Infrastructure takeover | Phishing-resistant MFA where possible, PAM, JIT, session logging |
| TB-05 | Office workstation infected with malware | Unauthorized access to backend/DB | Endpoint security, inter-zone blocking, app auth |
| TB-06 | Guest device probes internal network | Exposure of internal services | Wi-Fi isolation, guest VLAN, internal deny |
| TB-07 | DNS manipulated or logs not sent | Traffic redirection, loss of detection | Approved resolver, DNS logging, TLS for logs, SIEM health |
| TB-08 | Workload/cloud credentials leaked | Pivot from cloud to on-prem | Bidirectional segmentation, mTLS/service identity, cloud SG, cloud audit |

You can apply the **STRIDE** framework for further review: Spoofing, Tampering, Repudiation, Information disclosure, Denial of service, and Elevation of privilege. Do not force all six categories onto every edge; select risks grounded in actual data, connectivity, and permissions.

### Attack Path Exercise

Suppose a staff laptop in Z5 is infected with malware. Trace the path:

~~~text
Compromised Z5 laptop
  -> [D02: DENY] Direct Z3 DB
  -> [F07: ALLOW] WAF/web interface
  -> [TB-02] API only processes authenticated/authorized requests
  -> [TB-03] DB only allows connections from API and minimal SQL privileges
~~~

Key takeaway: **D02 reduces the chance of direct DB access**, yet malware can still abuse the user's web account via F07. Hence segmentation does not replace strong authentication, session control, and business-level authorization. Document **residual risks** on the diagram rather than marking the path “completely safe”.

## 8. Practical Step 5: Convert the Diagram into Control Rules

So implementers do not have to guess, annotate beside each boundary: **owner**, **source/destination**, **protocol**, **identity subject**, **logging**, **expiration**, and **fallback path**.

Example policy description for application → DB:

~~~yaml
# Vendor-neutral example; not an actual firewall configuration.
ruleId: LAB-TB03-APP-DB
boundary: TB-03
decision: allow
source:
  zone: Z2
  cidr: 10.60.20.10/32
  workloadIdentity: sales-api
destination:
  zone: Z3
  cidr: 10.60.30.10/32
service:
  protocol: tcp
  destinationPort: 5432
  transportEncryption: tls
databaseAuthorization: least-privilege-role
enforcement:
  network: inter-zone-firewall
  application: postgresql-authz
logging:
  networkFlow: true
  databaseAudit: true
owner: application-and-database-teams
purpose: "Backend queries order data"
reviewCycle: "Per organization policy"
~~~

The `/32` addresses fit here because the lab assumes fixed IPs for the API and DB hosts. When deployed on Kubernetes, auto-scaling groups, or HA databases with dynamic IPs, you can use resource groups or managed workload/identity selectors. Group membership changes must still be monitored to prevent accidental privilege expansion.

**Do not generate rules for every pair of zones** just because they are drawn on the diagram. Flows without business purpose must be denied at the appropriate enforcement point. If bypass paths exist (alternate routes, secondary NICs, peering, IPv6, other firewalls), the topology must show them or explicitly document them in assumptions/limitations.

### 8.1. Three Types of Controls That Must Work Together

1. **Network:** routing/VRF/VLAN, NGFW, ACL, security groups, NACL, NetworkPolicy, host-level segmentation; controls which connections can reach a resource.
2. **Identity and application:** MFA, ZTNA/PAM, mTLS, IAM, service accounts, RBAC at database/API; controls who and which operations are permitted.
3. **Detection and operations:** IDS/IPS, DNS logs, firewall flow logs, WAF logs, SIEM, policy reconciliation, change management; detects and investigates behavior violating assumptions.

For example, a site-to-site VPN encrypts flow F11, yet it cannot alone ensure the cloud job calls only the intended API endpoint; network policy and service authentication are needed at both ends.

## 9. Practical Step 6: Design Verification Tests

A diagram only reflects **design intent** until reconciled against actual configurations and live traffic. Create a test table to answer: do legitimate flows work, are invalid flows blocked, and can operators see the evidence?

| Test ID | Test Condition | Expected Result | Evidence Source |
| --- | --- | --- | --- |
| **T01** | Internet client calls HTTPS to WAF | F01 allowed; only published service ports | WAF access log, NGFW log |
| **T02** | Internet client calls Z2 API directly | D03 blocked | Route/policy/firewall deny log |
| **T03** | WAF calls API TCP/8443 | F02 works, valid auth/TLS | Reverse proxy log, API log |
| **T04** | API calls DB TCP/5432 with valid service identity | F03 succeeds, only approved SQL rights | DB audit, firewall flow |
| **T05** | Another host in Z2 attempts DB access | Denied unless approved | Segmentation point log |
| **T06** | Guest Wi-Fi connects to DB or internal DNS | D01/D07 blocked | Gateway/firewall deny log |
| **T07** | Guest Wi-Fi accesses Internet per egress policy | F08 works within allowed scope | Guest gateway log |
| **T08** | Remote administrator without valid MFA/posture | F04/F05 not granted | ZTNA identity log |
| **T09** | Approved admin accesses bastion, then SSH to API | F04–F06 per rights and time limit; session audited | ZTNA/PAM/bastion log |
| **T10** | Cloud job calls approved API | F11 works over tunnel and service auth | Gateway, app, cloud flow logs |
| **T11** | Cloud job attempts to access Z4 bastion | D06 blocked | Cloud SG/NGFW deny log |
| **T12** | API resolves DNS via approved resolver | F09 succeeds; resolver and query logged | Resolver query log |
| **T13** | Break log pipeline / change inter-zone rule | SIEM detects disconnected log source; drift detectable | Monitoring and policy check |
| **T14** | Establish IPv6 or alternate route access, if present | Does not create out-of-policy bypass path | Effective policy and logs |

For block tests, seeing the application “timeout” **does not prove the firewall blocked it**: a timeout can also come from routing, DNS, or the target not listening. You must combine logs at the enforcement point, policy analyzers, and end-to-end tests from the true source zone.

When testing rules on a stateful firewall, distinguish **new connections** from **established sessions**. Deleting an allow rule may not automatically terminate open sessions, depending on the device. Explicitly state session-handling requirements during policy changes, especially for administrative connections and time-bound exceptions.

### 9.1. Filling Out the Results Table

You can use this template:

| Test ID | Expected | Actual | PASS/FAIL | Evidence and Tester |
| --- | --- | --- | --- | --- |
| T01 | ALLOW HTTPS to WAF | Not run yet | NOT RUN | Fill in after execution |
| T02 | DENY Internet to API directly | Not run yet | NOT RUN | Fill in after execution |
| T06 | DENY Guest to DB | Not run yet | NOT RUN | Fill in after execution |
| T09 | Admin via ZTNA + bastion with audit | Not run yet | NOT RUN | Fill in after execution |

This is an **expected result template**, not a report claiming tests were executed. Do not mark PASS before measured data exists.

## 10. Expanding the Lab: DNS, Wi-Fi, VPN, IDS/IPS, and Cloud

### 10.1. Trust Boundaries for DNS

DNS is not merely a supporting protocol; internal resolvers can become observation and query control points. Determine:

- Which internal clients may query the DNS resolver at Z7, over UDP/TCP 53 or approved secure DNS protocols.
- Which upstream resolvers are queried; whether DNS-over-TLS (DoT), DNSSEC validation, malicious domain filtering, or anomalous query policies are needed.
- Whether public DNS paths bypass the corporate resolver; in strict environments, DNS egress and DoH management must rely on platform capabilities.
- Whether DNS query logs protect personal data with proper access control and retention.

If the same resolver serves multiple zones, define policies per client/zone and avoid turning it into an unintended path to internal services.

### 10.2. Trust Boundaries for Wi-Fi

SSIDs are not proof of segmentation if SSIDs are bridged into the same VLAN or the firewall still lets guests reach internal networks. When diagramming:

- Show staff and guest SSIDs, VLAN/VRF, gateways, and inter-zone policies.
- Note appropriate Wi-Fi authentication: 802.1X/WPA2-Enterprise or WPA3-Enterprise for managed networks, guest onboarding as needed.
- Specify guest isolation and policies for DNS, captive portal, Internet egress; test D01/D07 from an actual guest device.
- If IoT or BYOD devices exist, consider separating them from staff and management networks using dedicated zones/policies.

### 10.3. Trust Boundaries for VPN and ZTNA

An authenticated and encrypted tunnel is only a **transport channel**. Explicitly draw which subnets and applications the client can reach after VPN/ZTNA termination. Consider split tunneling, device posture, unknown devices, valid tokens/sessions, and revoked permissions. For privileged administration, routing through a bastion/PAM centralizes audit and narrows target hosts.

### 10.4. Trust Boundaries for IDS/IPS

Distinguish passive monitoring/alerting **IDS** from inline blocking **IPS**. On the diagram, place sensors on paths requiring visibility: Internet↔DMZ, DMZ↔application, application↔data, cloud↔on-prem as appropriate. If traffic is encrypted, sensors only see metadata or content decrypted at an appropriate point; do not assume IDS can read all HTTPS/mTLS.

### 10.5. Trust Boundaries for Cloud

Cloud introduces boundaries of **account/project/subscription, VPC/VNet, subnet, security group, IAM role, and managed service**. Do not conclude peering or IPsec puts two networks at the same trust level. For F11, specify cloud job identity, source addresses/groups, IPsec endpoints, routing, TLS/mTLS at the API, and logging on both sides.

## 11. Diagram Fault-Finding Exercise

Suppose the original designer added the following policies to the lab:

~~~text
R01: ALLOW source=10.60.0.0/16 destination=10.60.30.0/24 port=ANY protocol=ANY
R02: ALLOW source=0.0.0.0/0 destination=10.60.40.10/32 port=22 protocol=TCP
R03: ALLOW source=10.60.60.0/24 destination=10.60.70.0/24 port=ANY protocol=ANY
R04: ALLOW source=10.80.0.0/16 destination=10.60.0.0/16 port=ANY protocol=ANY
~~~

**Task:** map each rule to the relevant trust boundaries, explain why the scope violates flows F01–F11, and propose replacements.

**Reference answers:**

| Rule | Deviation from Objectives | Remediation |
| --- | --- | --- |
| R01 | Allows nearly the entire internal network into the DB zone, breaking TB-03 | Allow only API 10.60.20.10/32 → DB 10.60.30.10/32 TCP/5432; add other flows only if separately approved |
| R02 | Exposes bastion SSH to the Internet, bypassing ZTNA/PAM, risking TB-01/TB-04 | Allow only controlled ZTNA endpoint into bastion, enforcing MFA and identity |
| R03 | Guests can reach DNS/SIEM infrastructure, violating TB-06/TB-07 | Block guest to Z7; provide guest DNS via a separate/approved path |
| R04 | Cloud workloads have overly broad access to all on-prem, violating TB-08 | Allow only authenticated cloud job → API 10.60.20.10/32 TCP/8443; narrow cloud SG and on-prem policy |

Note: the rules are written in simplified form to practice reading topology. Real rules also involve order, ingress/egress zones, NAT, firewall type, address objects, and session state. When analyzing, check the **effective policy** to avoid misinterpreting because another allow/deny is active.

## 12. Process for Finalizing and Delivering Diagrams

### 12.1. Execution Steps

1. **List assets:** identify zones, IPs/address groups, roles, stored data, and owners.
2. **Define scope and trust assumptions:** what is external, where privileges lie, where sensitive data lives, which systems are third-party managed.
3. **Draw blocks and connection paths:** show placement of edge, proxy, API, DB, admin, user, guest, cloud, DNS, SIEM.
4. **Label boundaries:** assign TB-xx codes to every trust-domain crossing; identify enforcement points and policy owners.
5. **Build the flow matrix:** each Fxx is a single purposeful flow with exact protocol/port/direction; account for NAT and IPv6.
6. **List deny flows:** check guest, user, Internet, and cloud paths to sensitive resources; do not draw only allowed paths.
7. **Threat modeling:** pick at least three hypothetical intrusion paths, assess impact, controls, and residual risk.
8. **Reconcile against actual configuration:** firewall policy, routing, security groups, IAM, Wi-Fi config, DNS, and tunnels; clearly note unverified items.
9. **Controlled testing:** run T01–T14 applicable to the infrastructure; save logs, states, and results.
10. **Review and update:** system owner and security team validate diagram; add version date, review schedule, and routing/asset changes.

### 12.2. Required Deliverables Package

| Document | Minimum Content |
| --- | --- |
| **Topology overview** | Zones, component names, logical connections, legend, and version |
| **Trust boundary register** | TB-ID, source/destination, subjects, trust conditions, controls, owner |
| **Flow matrix** | F-ID, direction, IP/selector, protocol/port, purpose, allow/deny |
| **Threat notes** | Attack paths, assumptions, impact, mitigations, residual risk |
| **Validation sheet** | Test ID, conditions, expected, actual, result, related logs/screenshots |
| **Change history** | Author, edit date, reason, ticket, and uncertain items |

Diagrams may be saved as **Mermaid, SVG, or diagrams.net files**, provided they remain readable and editable. Exported images or PDFs for approval should accompany the editable source diagram.

### 12.3. Suggested Grading Rubric (100 Points)

| Category | Points | Evaluation Criteria |
| --- | ---: | --- |
| Topology and assets | 20 | Correct zones, roles, connections, data, and legend |
| Trust boundaries and enforcement | 25 | Critical TBs present, clear permission constraints and enforcement locations |
| Flow matrix | 20 | Complete directions, protocols/ports, purposes, identities, allow/deny |
| Threat modeling | 15 | Identifies paths, impacts, controls, and residual risks |
| Testing and evidence | 15 | Includes both allow/deny tests, effective policy checks, correlated logs |
| Maintainability | 5 | Versioning, owner, scope/assumptions, update process |

Scoring is a practice rubric, not a compliance standard for a specific organization.

## 13. Common Mistakes When Drawing Trust Boundaries

**Mistake 1 — Merely drawing VLANs and assuming safe segmentation.** If the router or firewall has an allow any-any rule, all zones can still reach each other. Attach actual policies to boundary-crossing edges.

**Mistake 2 — Drawing a single “HTTPS” arrow without stating direction and source.** Systems may have reverse proxies, NAT, and multiple addresses. Clearly indicate initiator, receiver, destination port, whether TLS termination/re-encryption occurs, and authentication requirements.

**Mistake 3 — Assuming VPN/private links equate to security.** Tunnels protect or connect traffic; service identity, network policies, and API permissions still require control.

**Mistake 4 — Forgetting management, DNS, logging, and backup paths.** Supporting flows often carry high privilege or system-wide impact. Draw them, while distinguishing them from primary business flows.

**Mistake 5 — Omitting user/guest/cloud zones.** When these zones are missing, reviewers easily overlook entry points and lateral paths.

**Mistake 6 — Failing to verify IPv6, NAT, and alternate routes.** An accurate IPv4 diagram can still be bypassed over IPv6 or peering links. Document existing paths and associated policies.

**Mistake 7 — Using ambiguous line styles/colors.** Include a legend distinguishing legitimate, proposed, denied, and unverified flows; avoid confusing “desired” with “enforced”.

**Mistake 8 — Trusting the diagram more than actual state.** Infrastructure drift, dynamic IPs, changing group memberships, or routing updates make effective policy diverge from design. Diagrams must be verified and updated across the system lifecycle.

## 14. End-of-Lab Self-Assessment

Answer using the diagrams and tables you created:

1. **How many trust boundaries exist between an Internet customer and order data?** At least TB-01, TB-02, and TB-03 in this model; application/database authentication layers serve as additional control points.
2. **If the WAF is compromised, what prevents it from accessing the DB directly?** TB-02 allows WAF only to the API on the exact port; TB-03 allows only the approved API to the DB, combined with DB auth and minimal SQL permissions.
3. **Why does F11 traversing IPsec still require mTLS or API authentication?** The tunnel protects/connects two networks; it does not prove every cloud workload is authorized to call the API.
4. **Can guest Wi-Fi share a physical switch with the office network?** Yes, if L2/L3 segmentation, firewall, uplinks, and related policies enforce properly. Sharing physical hardware does not mean sharing the same trust level.
5. **If the “guest → DB” test fails with a timeout, can it be marked PASS yet?** No. You must inspect deny logs/policies and rule out routing errors or an unlistening service.
6. **Does an arrow crossing two zones guarantee traffic passes through the firewall on the diagram?** No. You must inspect routing/physical topology and effective enforcement points; drawn lines only describe logical intent.
7. **What must be done when a new workload in an autoscale group gets a different IP from the old one?** Update the managed object set/selector or identity mechanism, assess impact, and reconcile permission scope.

### Submission Checklist

- [ ] Logical diagram includes at least Internet, DMZ, app, DB, admin, user, guest, and supporting service zones.
- [ ] Legend, Fxx codes, and TB-xx codes sufficient to cross-reference diagram and tables.
- [ ] Clear understanding of where sensitive data resides and which users truly need access.
- [ ] Each trust boundary has an enforcement point and appropriate auth, encryption, and logging requirements.
- [ ] Allow/deny matrix included, covering guest, management, and cloud paths.
- [ ] Hypothetical intrusion scenarios and residual risk assessment included.
- [ ] Test plan, actual results, and evidence included, or untested cases clearly marked.
- [ ] Scope, assumptions, owner, version date, and update procedure when the system changes included.

**Target outcome:** someone who did not participate in the design can still look at the topology and know **where assets are, where data flows, where trust boundaries lie, who may cross boundaries by what mechanism, and how it is tested**. With all of that information, the diagram becomes a practical tool for network security design, operations, and monitoring.
