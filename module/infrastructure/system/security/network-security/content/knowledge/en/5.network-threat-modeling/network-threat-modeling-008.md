# Information Disclosure in Network Threat Modeling

**Information disclosure** is a situation in which data is exposed to an actor not authorized to know it. In **STRIDE**, this is the **I** category, primarily impacting the **Confidentiality** property of the CIA triad (Confidentiality – Integrity – Availability). For network systems, information can leak in transit, at intermediary devices, in monitoring logs, over management protocols, from cloud configurations, or through seemingly harmless metadata.

This lesson belongs to the **Network Threat Modeling** chapter within **SECURITY_NETWORK_SECURITY**: network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks, and cloud infrastructure. The goal is to spot leakage paths, analyze data flows and trust boundaries, prioritize protections, and verify the effectiveness of secure network architecture.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Explain Information Disclosure and distinguish it from other STRIDE threat categories.
2. Identify assets to protect, parties able to observe data, transmission paths, and **trust boundaries**.
3. Model exposure risks for **payloads**, **authentication secrets**, **operational info**, and **metadata** across network components.
4. Author a threat record specifying preconditions, consequences, mitigations, verification methods, and residual risk.
5. Apply defense in depth using encryption, authentication, segmentation, egress policies, log protection, and authorized monitoring.

## 2. Nature of Information Disclosure

Information is considered disclosed when an unauthorized party can **read, infer, or collect** information intended to remain confidential. That party might be an eavesdropper on a public network, an internal account exceeding its granted scope, a compromised network device, an out-of-scope service provider, or another application sharing infrastructure.

### 2.1. Types of Information Commonly Exposed

| Asset category | Examples | Consequences if disclosed |
| --- | --- | --- |
| Personal and business data | Customer info, order numbers, internal records, reports | Privacy violations, reputational harm, financial loss |
| Authentication secrets | Passwords, API keys, OAuth tokens, session cookies, private keys | Account takeover, unauthorized service access, broadened incident scope |
| Infrastructure secrets | VPN configs, TLS private keys, admin credentials, DB connection strings | Identity impersonation, attacks on internal systems |
| Application data | Request/response bodies, attachments, backups | Content exposure despite UI-level authorization |
| Network structure info | Internal hostnames, private IPs, software versions, topology, firewall rules | Aids reconnaissance and target selection |
| Metadata | IP addresses, timing, frequency, packet sizes, queried domain names | Inferring user behavior, service relationships, or sensitive events |

Not all technical data is secret. **Sensitivity depends on context**: a public hostname may be harmless, whereas a hostname naming an internal financial administration system can reveal structure and purpose. When threat modeling, explicitly state *who is permitted to view* each data type.

### 2.2. Comparison Within STRIDE

| STRIDE category | Typical question | Distinction from Information Disclosure |
| --- | --- | --- |
| Spoofing | Who can impersonate a server or user? | Impersonation can lead to leakage, yet the focus is identity |
| Tampering | Who can alter a message? | Focus is integrity, even though it may pair with data leakage |
| Repudiation | Who can deny an operation? | Focus is evidence and accountability |
| **Information disclosure** | **Who can learn data they are not authorized to know?** | **Focus is confidentiality** |
| Denial of service | Who can make a service unavailable? | Focus is availability |
| Elevation of privilege | Who can gain privileges beyond those granted? | Privilege escalation can enable reading unauthorized data |

A scenario can belong to **multiple** categories. For instance, an attacker impersonates an internal server (**Spoofing**) so clients send tokens to it (**Information disclosure**). In a threat record, multiple labels may appear, yet you must still specify **what information is leaked**.

## 3. Thinking in Terms of Data, Flows, and Trust Boundaries

Do not start with a vague question like "does the system have encryption?" Follow the **data lifecycle** and entities able to access data at each step:

1. **Creation and collection:** user inputs data, devices emit telemetry, applications mint tokens.
2. **Transmission:** data traverses Wi-Fi, routers, VPNs, firewalls, load balancers, proxies, and provider networks.
3. **Processing:** services decrypt, authenticate, authorize, route, or forward data.
4. **Storage:** databases, object storage, caches, snapshots, backups, queues, and analytics platforms.
5. **Logging, copying, sharing, deletion:** access from SOC, APM systems, support teams, partners, or debug tools.

At each step, ask five questions:

- **Asset:** Which values must stay confidential? What is their sensitivity and who owns them?
- **Flow:** Is data in plaintext or encrypted? Who can read it at source, in transit, and at destination?
- **Boundary:** Does data move from a higher-trust zone to a lower-trust zone or a third party?
- **Preconditions:** What privileges, network reachability, misconfigurations, or app flaws are needed for exposure?
- **Controls:** Which mechanisms prevent, detect, and limit damage? How are they verified?

### 3.1. Sample Data Flow Diagram (DFD)

Suppose an order management portal consists of employee browsers, an edge tier, an API, a database, and a monitoring platform:

~~~mermaid
flowchart LR
    U[Employee browser] -->|HTTPS| E[Edge / WAF / Reverse proxy]
    E -->|Internal TLS| A[Order API]
    A -->|Protected DB connection| DB[(Database)]
    A -->|Filtered Logs / Traces| L[(Monitoring system)]
    E -->|Filtered access logs| L
    A -->|Lookup / Service call| X[Auxiliary service]
    subgraph Public["Device & Internet zone: low trust"]
      U
    end
    subgraph DMZ["Edge zone"]
      E
    end
    subgraph Internal["Internal service zone"]
      A
      DB
      X
    end
    subgraph Operations["Operations / SOC zone"]
      L
    end
~~~

Zones on the diagram are **logical boundaries for analysis**, not assertions that real deployment already isolates them securely. Each arrow is a flow needing specified data, sender/receiver identities, protocols, intermediaries, encryption termination points, and authorized observers.

For example: HTTPS from browser to edge protects only **that leg**. If the reverse proxy terminates TLS and forwards requests containing cookies over HTTP to the API on a shared network, another exposure surface emerges. If the API logs full Authorization headers, leakage happens at the **processing/logging point** even when both network legs use TLS.

### 3.2. Tabulating Data Flows

| ID | Source → Destination | Data | Boundary | Points to inspect |
| --- | --- | --- | --- | --- |
| F1 | Browser → Edge | Session cookies, API requests | User device → Internet/edge | TLS, hostname, certificates, HSTS, Secure cookies |
| F2 | Edge → API | Authenticated identity, request payload | DMZ → service network | TLS/mTLS if appropriate, forwarded header checks, ACLs |
| F3 | API → Database | Order data, queries | Service → data zone | DB account permissions, connection protection, segmentation |
| F4 | API/Edge → Logs | URLs, error codes, traces, user info | Production → operations | Redaction, log read permissions, retention and export |
| F5 | API → Auxiliary service | Customer IDs, service tokens | App zone → other service | Workload identity, egress allowlists, minimal data |

**Key principle:** trust boundaries do not automatically align with subnets. A service account with organization-wide log read rights, a cloud admin account, or an observability agent inside a container can cross logical boundaries without a direct subnet-to-subnet network connection.

## 4. Information Disclosure Surfaces in Networks

### 4.1. In-Transit Eavesdropping and Per-Hop Encryption

Typical risks:

- **HTTP, Telnet, FTP, or unencrypted management protocols:** expose transmitted info whenever an actor can observe traffic.
- **Insecure TLS configs:** allow legacy versions, skip certificate checks, suffer manipulated trust stores, or use certificates mismatched to target names.
- **Uninventoried TLS termination:** load balancers/WAFs decrypt and forward plaintext over another leg.
- **TLS interception / SSL inspection:** an intermediary authorized to decrypt for security policy also becomes a concentrated sensitive-data point requiring strict protection and access control.
- **Backend fails to verify peer identity:** traffic is encrypted yet connects to the wrong service; transport encryption does not replace endpoint authentication.

Mitigate with **TLS 1.3** or **properly configured TLS 1.2** per compatibility needs, full certificate/hostname verification, private key governance, migrating management protocols to SSH/SNMPv3 where appropriate, mTLS client auth for select service links, and encrypting legs behind reverse proxies when risk demands.

Note: in **HTTP/3**, QUIC integrates TLS 1.3; policies inspecting only TCP/443 may miss sessions running over UDP/443.

### 4.2. DNS and Connection Metadata

Even when application content is encrypted, an observer can still see or infer:

- Source/destination IP addresses, connection timing, volume, and session duration.
- Domain names via unencrypted DNS; server name hints in certain TLS configurations.
- Relationships between internal hosts and public services, work schedules, or system usage levels from traffic patterns.

**DNS over HTTPS (DoH)** and **DNS over TLS (DoT)** can protect DNS query contents on the leg to supporting resolvers, yet the resolver still sees queries, and destination IPs plus other metadata remain observable. **DNSSEC** verifies authenticity/integrity of DNS answers; it **does not encrypt** DNS queries. **Encrypted ClientHello (ECH)** can reduce exposure of certain TLS ClientHello fields when supported by both client and infrastructure, without providing complete anonymity.

When securing DNS, identify **trusted resolvers**, query-logging locations, retention policies, read access permissions, and DNS paths actually used by apps. DNS/DoH egress rules must balance privacy with network monitoring and governance needs.

### 4.3. Wireless Networks, Guest Networks, and Endpoints

Open Wi-Fi or rogue access points can expose traffic to monitoring and redirection. **WPA2-Enterprise/WPA3-Enterprise** with proper authentication and configuration protects wireless links and access identities; **HTTPS/TLS** remains necessary because Wi-Fi-layer protection covers only one link hop. VPNs can add an encrypted tunnel up to the VPN endpoint, yet traffic beyond that endpoint must be evaluated independently.

Isolate employee, guest, and IoT networks; restrict access to internal services; manage Wi-Fi certificates/credentials properly. Never assume users on the same corporate network are allowed to read one another's data.

### 4.4. Management Protocols and Network Devices

Routers, switches, firewalls, hypervisors, and monitoring systems can leak:

- Passwords or API keys in configuration backups.
- SNMP v1/v2c community strings; unencrypted Telnet/HTTP management sessions.
- Routing tables, ACLs, interface details, management addresses, and account lists.
- Incident dumps containing configs, tokens, crash dumps, or user info.

Priority measures: **separate management plane**, access through controlled management networks/VPNs, SSH/HTTPS/SNMPv3, MFA for appropriate consoles, least privilege, and protected device backups. Allow only approved management systems to reach management ports.

### 4.5. Network Segmentation and Lateral Movement

On a flat network, a compromised workstation or workload gains broader visibility into service discovery, file shares, internal traffic, and management protocols than needed. **Segmentation** (VLANs, subnets, inter-zone firewalls, network policies, and workload identities) limits how many systems each endpoint can reach.

However, segmentation **does not encrypt** data and does not fix broken API authorization. Pair segmentation with application controls, connection authentication, and egress controls to curb data collection or exfiltration after a workload is compromised.

### 4.6. Logs, IDS/IPS, APM, and Debug Tools

Monitoring components need enough data to detect incidents, yet excessive logging can create a new sensitive data store:

- HTTP access logs storing URLs with sensitive tokens/query strings.
- Reverse proxies/APMs storing Authorization headers, Cookies, response bodies, or payment details.
- IDS/IPS or packet captures retaining raw payloads for extended periods.
- Stack traces and error messages exposing configs, hostnames, internal IPs, connection strings, or user info.
- Log dashboards or search tools granted overly broad access or accidentally shared externally.

**Solutions:** specify allowed log fields, mask/strip tokens and PII at collection time, limit packet captures, enforce RBAC, encrypt at rest, set retention, control exports, and audit log reads/downloads. For systems supporting investigations, consider pseudonymized data or isolated datasets with restricted access.

### 4.7. Cloud Infrastructure, Containers, and Third Parties

In the cloud, Information Disclosure can arise from:

- Misconfigured public object storage or snapshots, flawed ACLs, overly broad account sharing.
- Secrets stored in environment variables, container images, config files, or pipeline logs, inadvertently read by unauthorized people or services.
- Unauthorized access to workload metadata/identities due to loose network and application boundary controls.
- Security groups, routes, peering, or network policies opening paths to data zones unnecessarily.
- Streaming data to SaaS, webhooks, or analytics platforms without checking access scope and retention.

Cloud security is a **shared responsibility**: providers secure portions of underlying infrastructure, while customers must configure identities, network policies, encryption, access controls, logs, and data. Never treat "in a private subnet" or "managed service" as guaranteeing confidentiality.

## 5. Modeling Disclosure Scenarios with STRIDE

### 5.1. Formula for Describing a Threat

A useful threat record typically follows this pattern:

> **At [component/flow], [actor] under [preconditions] can [action/observation], causing [asset] to be exposed to [unauthorized party], resulting in [consequence].**

Example:

> On the API → log system flow, an analyst account limited to performance tracking yet granted full log read access can view tokens in Authorization headers and abuse still-valid authenticated sessions.

Recording cause, data source, boundary, blast radius, and preconditions turns a generic remark into actionable work with an owner and verification criteria.

### 5.2. Threat Tree Diagram

~~~mermaid
flowchart TD
    I["Information disclosure: order data read without authorization"]
    I --> A["Data exposed in transit"]
    I --> B["Data exposed at processing point"]
    I --> C["Data exposed in copies"]
    A --> A1["Unprotected proxy–API leg"]
    A --> A2["Client skips server verification"]
    B --> B1["API lacks object-level authorization"]
    B --> B2["Debug proxy logs secret headers"]
    C --> C1["Logs/traces contain personal data"]
    C --> C2["Backups or storage overly permissive"]
~~~

This diagram helps raise questions at each branch: can it occur, what evidence proves the condition exists, which controls are active, and who owns it? Branches represent neither exploit steps nor claims that every system has those flaws.

### 5.3. Threat Record Template

| Field | What to record |
| --- | --- |
| ID / STRIDE | Unique ID; label **I – Information disclosure** |
| Asset / sensitivity | Specific data, owner, classification tier |
| Component / flow | DFD node or flow ID, protocol, encryption termination points |
| Actor / preconditions | Who can observe? Required privileges, vantage point, preconditions? |
| Scenario | Disclosure mechanism and unauthorized recipient |
| Impact | Number of users/assets affected; operational, financial, privacy impact |
| Current controls | Encryption, identity, ACLs, redaction, segmentation, monitoring |
| Additional mitigations | Concrete changes and owner |
| Verification | Config evidence, tests, log queries, assessment results |
| Residual risk | Unresolved scope, assumptions, and risk acceptor |

Example threat record for **F4 (API/Edge → Logs)**:

| Field | Illustrative value |
| --- | --- |
| ID | NTM-I-008 |
| Asset | Access tokens, session IDs, personal data in responses |
| Boundary | Production app → logging/SOC platform |
| Preconditions | Middleware logs full request headers or payloads; logging users have read access |
| Scenario | Token copies in logs accessed by parties unauthorized for the original session |
| Impact | Exposed auth secrets, heightened risk of unauthorized access and incident spread |
| Current controls | Log shipping over TLS, group-based dashboard permissions |
| Action items | Stop logging Authorization/Cookie, trim logged payloads, review export rights, shorten retention |
| Verification | Test request with **dummy token**, search logs/traces for token pattern; audit read and download permissions |
| Residual risk | Historical logs may still hold data; needs remediation plan per capability and retention policy |

Notable point: **TLS on the log shipping stream does not solve secrets already placed inside log contents**. The right control removes unnecessary data and governs access at generation, storage, and query points.

## 6. Risk Assessment and Prioritization

Not all disclosures carry equal severity. When assessing, determine:

- **Sensitivity:** private keys and access tokens have different impact than properly anonymized aggregate metrics.
- **Exposure scope:** one account, one machine, the entire system, multiple organizations, or years of records.
- **Likelihood:** are conditions already present, or do they require special privileges/network vantage points? Is the service Internet-exposed?
- **Persistence and detectability:** is exposure transient or persisted indefinitely in backups/logs? Are reads and exports monitored?
- **Actual controls:** are safeguards deployed, tested, and maintained, or only written in docs?

A simple matrix can support **internal work prioritization**, not statistical probability:

| Score | Likelihood (L) | Impact (I) |
| --- | --- | --- |
| 1 | Rare, requires multiple special conditions | Low impact, tightly bounded scope |
| 2 | Unlikely | Minor impact, easy to contain |
| 3 | Possible | Affects substantial data or a user group |
| 4 | High likelihood | Critical data exposed, multiple functions affected |
| 5 | Very likely or conditions actively observed | Severe secret leakage, widespread impact |

**Illustrative priority score = L × I** (1–25); organizations should define thresholds fitting their context and legal obligations. Hypothetical examples:

| Risk | L | I | Score | Handling direction |
| --- | ---: | ---: | ---: | --- |
| API logs tokens readable by many groups | 4 | 5 | 20 | Prioritize stripping tokens from logs, narrowing access, handling historical data |
| Internal leg sends plaintext order data over shared segment | 3 | 4 | 12 | Evaluate TLS/mTLS, segmentation, and segment observation privileges |
| Traffic metadata exposed only within controlled infrastructure | 2 | 2 | 4 | Review privacy needs and maintain monitoring |

Scores are **assumptions for exercise purposes**, not findings on a real system. Very high-impact risks or auth-secret leaks may warrant urgent action even if L × I does not rank highest; owners must record decisions and rationale.

## 7. Selecting Defenses by Leakage Path

| Risk surface | Prevention | Detection / verification |
| --- | --- | --- |
| Payload exposure in transit | End-to-end TLS across actual legs, hostname validation, mTLS where appropriate, VPN for tunneled flows | Inspect TLS configs, certs, and flows via authorized captures |
| Exposure on Wi-Fi and guest access | Appropriate WPA-Enterprise, guest/IoT isolation, HTTPS, and network access control | Verify VLANs, ACLs, Wi-Fi policies, and lateral traffic |
| Secrets leaked from device admin | SSH/HTTPS, SNMPv3, MFA, dedicated management plane, secret vault | Audit configs, access permissions, and backups |
| Hostname/DNS query leakage | Managed resolvers, DoT/DoH where appropriate, shorter DNS retention, limit sharing | Verify DNS paths and resolver log permissions |
| Unauthorized lateral access | Segmentation, east–west policies, network ACLs, workload identity, app authz | Test from unauthorized zones and review firewall rules |
| Exposure via proxies, APM, and logs | Data minimization, redaction, RBAC, retention, encryption at rest | Dummy-token tests, review query/export permissions |
| Exposure via cloud storage, backups | Private-by-default, least-privilege IAM, encryption, proper key management, share limits | Config checks, access reviews, public-access alerts |
| Unnecessary outbound transfers | Need-based egress allowlists, service identities, upload/partner controls | Flow logs, anomaly detection, policy-based exfiltration monitoring |

### 7.1. Role of Firewalls, IDS/IPS, and Monitoring

**Firewalls** primarily restrict reachable network paths; **IDS/IPS** can detect or block certain anomalous patterns on traffic they observe; **WAFs** protect certain HTTP layers depending on placement. These tools **do not replace API authentication/authorization** or data access policies.

When traffic is encrypted, mid-network observers typically see only metadata (absent authorized decryption). Adding telemetry at applications, reverse proxies, DNS resolvers, identity providers, or storage systems surfaces risks invisible to network sensors. Telemetry collection must respect **collecting enough to defend without over-storing secrets**.

### 7.2. Data Minimization and Shortening Secret Lifetimes

An effective rule is **do not transmit, copy, or log sensitive data unless truly necessary**. For example, rather than forwarding full customer profiles to traffic analytics, send pseudonymized IDs or aggregate metrics meeting the goal. When tokens are required, govern lifetimes, privilege scopes, rotation, and revocation.

Masking data by hashing **does not automatically** guarantee anonymity if source values are predictable, linkable, or recoverable via dictionaries. For personal data, assess re-identification risk even after removing direct names.

## 8. Information Disclosure Threat Modeling Workflow

A workflow suited for architecture review sessions:

1. **Scope:** services, environments (on-premises, hybrid, cloud), sensitive data, users, and third parties.
2. **Draw DFD:** list components, data stores, external entities, directed flows, and trust boundaries. Mark **TLS termination** and plaintext zones explicitly.
3. **Label data:** which contents are confidential? Are passwords, tokens, PII, private keys, or sensitive metadata in flows or copies?
4. **Enumerate scenarios:** think like a Wi-Fi observer, log reader, ops account, compromised service, and limited-privilege partner.
5. **Write threat records:** specify preconditions, leakage mechanism, impact, controls, and verification steps. Link each threat to DFD nodes/flows.
6. **Prioritize and assign:** base on impact, feasibility, and data persistence; assign owners, due dates, and pass criteria.
7. **Verify:** controlled testing, config and log reviews, document corroborating evidence; recalculate residual risk.
8. **Update on changes:** adding APIs, switching CDN/WAF, moving workloads to cloud, enabling HTTP/3, changing DNS resolvers, or widening monitoring access can all alter leakage paths.

Minimum outputs from a threat modeling session should include **a bounded DFD**, **an asset list**, **prioritized threat records**, **a mitigation plan**, and **verification evidence**.

### 8.1. Review Checklist

- [ ] Identified all flows carrying sensitive data and who is authorized to read them.
- [ ] Recorded where TLS/VPN terminates and the trust level of every subsequent leg.
- [ ] Checked authentication, authorization, key management, and token lifetimes.
- [ ] Considered DNS, Wi-Fi, HTTP/3/QUIC, and metadata risks.
- [ ] Evaluated device management, internal access paths, firewalls, and segmentation.
- [ ] Checked logs, traces, packet captures, backups, and export permissions.
- [ ] Assessed cloud storage, IAM, workload secrets, and third-party sharing.
- [ ] Assigned owners, tests, evidence, and residual risks.

## 9. Controlled Hands-On Practice

Run only on **your own test systems or authorized environments**; use dummy data and dummy tokens. These exercises prioritize verifying configs and evidence rather than accessing anyone else's data.

### Exercise A — Compare Observable Information in HTTP vs. HTTPS

Create or use a lab test service. Send requests containing only a dummy string, e.g., `demo_order=123`, over HTTP inside the lab network and over certificate-verified HTTPS. Observe using an authorized packet capture tool like Wireshark:

~~~text
http
tls
tcp.port == 80
tcp.port == 443
udp.port == 443
quic
~~~

Answer:

- In the HTTP scenario, which request elements appear in plaintext in the packet capture?
- In the HTTPS scenario, which metadata remain visible? Can you directly read paths, cookies, and bodies from the network observation point?
- If client and server use HTTP/3, is filtering only `tcp.port == 443` still sufficient?
- Was the certificate verified? What changes if requests traverse a TLS-terminating proxy?

Note: Browser Developer Tools display contents **after client-side decryption**. That does not prove an on-path observer can read TLS payloads.

### Exercise B — Check Whether Dummy Tokens Leak into Logs

In a lab environment, configure a simple endpoint accepting a **dummy** header such as `Authorization: Bearer DEMO_TOKEN_DO_NOT_USE`. Send a valid request, then inspect application, reverse proxy, and APM logs:

1. Does the dummy token appear verbatim anywhere?
2. Do request/response bodies contain personal fields that need not be logged?
3. Can a role limited to performance stats search or export logs containing secrets?
4. After enabling redaction, do sensitive values disappear from **new logs**? What remediation plan is needed for old logs?

Record evidence using dummy strings; never paste real credentials into reports, ticket systems, or AI tools.

### Exercise C — Architecture Diagram Review

Using the diagram in Section 3, suppose the system adds: employees connecting via corporate Wi-Fi; the edge sending data to a third-party analytics service; SOC retaining logs for 90 days; and a new service using object storage as a cache. Mark:

- Three new or modified trust boundaries.
- At least five potential disclosure paths, noting **who is authorized** and **who is not authorized** to receive the data.
- Mitigations for each path; distinguish **encryption**, **authorization**, **data minimization**, and **monitoring**.
- Repeatable tests to prove remediation.

## 10. Synthesis Scenario: Admin Portal with Leakage Risk

An enterprise runs an admin portal accessed over HTTPS. Connections to the reverse proxy are valid with no certificate warnings. However, the API forwards full request headers to an APM system. Meanwhile, log exports are accessed by an external support team for performance analysis.

**STRIDE analysis:**

1. **Assets:** session tokens and session-bound business data.
2. **Flow:** browser → reverse proxy → API → APM → support team.
3. **Boundary:** data permitted inside an app session crosses into the monitoring platform and outside the original scope.
4. **Threat:** Information Disclosure on the API → APM flow and in APM read/export permissions; user-facing HTTPS still works properly.
5. **Impact:** log recipients can learn auth secrets or customer content they are unauthorized to view.
6. **Mitigations:** stop logging Authorization/Cookie, filter fields, enforce least privilege on APM, control exports and retention; define revocation for exposed tokens and handling of historical data if affected.
7. **Verification:** dummy tokens do not appear in new logs; support accounts cannot read out-of-scope data; sensitive downloads and queries are audited per policy.

Takeaway: **secure HTTPS does not guarantee the entire data-processing chain is secure**. Threat modeling must examine copies, auxiliary destinations, third-party privileges, and flows outside the main transaction.

## 11. Knowledge Self-Check

**Question 1.** An API uses TLS 1.3, yet the backend writes access tokens to logs. Is this Information Disclosure?

*Suggested answer:* Potentially yes, if logs are stored/read by parties unauthorized to know the token; TLS protects transit, not log contents.

**Question 2.** Does DNSSEC hide queried domain names from an eavesdropper?

*Suggested answer:* No. DNSSEC authenticates DNS data; DoT/DoH protects query contents on the leg to the resolver when properly deployed.

**Question 3.** Is a firewall blocking all connections between two VLANs enough to stop data leakage through an allowed SaaS service?

*Suggested answer:* No. You must evaluate egress flows, service account permissions, outbound data, and partner policies.

**Question 4.** Why does discovering destination domains or IPs still matter in threat modeling when HTTPS encrypts payloads?

*Suggested answer:* Metadata can reveal service relationships, access habits, operating hours, and infrastructure structure.

**Question 5.** When a reverse proxy terminates TLS, what must be added to the DFD?

*Suggested answer:* The TLS termination point, the proxy → backend flow, encryption and authentication status of the downstream leg, and who can observe/log payloads at the proxy.

**End-of-lesson exercise.** Design an Information Disclosure threat record for a system with a VPN, DNS resolver, IDS/IPS, WAF, and two data subnets. Specify assets, flows, trust boundaries, actors, preconditions, consequences, controls, priority, and verification checks; do not merely write "need to enable HTTPS."

## 12. Key Takeaways

- Information Disclosure in STRIDE focuses on **confidentiality**: data read, inferred, or collected by unauthorized actors.
- Analyze **both content and metadata**, in transit, at encryption termination points, in logs, in backups, and at third-party services.
- **Encryption, authentication, authorization, segmentation, egress control, and data minimization** address different links; no single measure protects the full data lifecycle.
- DFDs and trust boundaries pinpoint exactly where data changes custodianship, replacing the assumption that "the internal network is safe."
- A strong threat record specifies **assets, preconditions, leakage paths, impacts, controls, owners, and verification methods**; after deployment, re-evaluate residual risk.
