# Mapping Threats to Controls in Network Threat Modeling

In the **Network Threat Modeling** chapter of the **SECURITY_NETWORK_SECURITY** module, after identifying assets, data flows, trust boundaries, and threats, the next step is selecting **security controls** to reduce risk. This step turns threat modeling outputs into architectural decisions that can be implemented, tested, and operated.

A threat model that merely states "risk of unauthorized access" is not actionable for engineering teams. It must specify **who can do what, through which path, exploiting which condition, causing what impact**, and then link to controls with clear objectives, owners, and effectiveness evidence.

After this lesson, you will be able to:

- Distinguish *threat*, *vulnerability*, *risk*, *control*, and *residual risk* in a network context.
- Formulate threat scenarios tied to a specific **attack path** and **trust boundary**.
- Select and combine controls across network segmentation, firewalls, VPN/ZTNA, connection authentication, IDS/IPS, DNS, Wi-Fi, and cloud.
- Build a **threat → protection objective → control → verification evidence** matrix to feed implementation backlogs.
- Evaluate protection scope, limitations, operational overhead, residual risk, and ways to confirm controls actually work.

## 1. Getting Concepts Straight Before Choosing Controls

| Term | Meaning | Example in a network system |
| --- | --- | --- |
| **Asset** | Component or data needing protection | Customer database, DNS resolver, management server |
| **Threat** | Situation that could harm an asset or security objective | Stolen VPN account leading to internal network access |
| **Threat actor / threat source** | Entity or source capable of producing an adverse action | Internet attacker, privileged insider abusing rights, malware-infected device |
| **Vulnerability / weakness** | Condition that can be exploited | Overly broad firewall rule, missing admin MFA, open DNS resolver |
| **Attack path** | Chain of entry points, links, and boundaries an actor traverses | Internet → VPN → internal subnet → database server |
| **Risk** | Likelihood of a scenario combined with damage if it occurs | Data exposure following compromise of an admin account |
| **Control** | Technical, procedural, or operational safeguard to prevent, detect, limit, or recover | MFA, microsegmentation, egress policy, IDS alerts |
| **Residual risk** | Risk remaining after applying controls, accounting for real effectiveness | Valid VPN session on an already-compromised device |

**A control is not a product name.** "Buy a new firewall" does not express a security requirement. "Block all direct connections from user zones to the database, permit only the app service over TCP/5432, and alert on violations" is a verifiable control objective.

One control can address multiple threats, and one threat usually requires **multiple combined controls**. For instance, to stop unauthorized access via admin accounts, MFA lowers account-takeover likelihood, ZTNA/VPN restricts entry points, least privilege limits internal movement, and anomalous-login monitoring detects failures of earlier layers.

## 2. Starting from Architecture and Trust Boundaries

Picking controls by technology brand causes two failures: deploying unneeded tools while missing truly dangerous paths. Start with a diagram showing **currently permitted flows** alongside **unpermitted flows that could be abused**.

A minimum model should show:

1. **Assets and value:** sensitive data, public services, internal services, control/monitoring systems, cloud resources.
2. **Entry points:** Internet, partner links, VPN/ZTNA, Wi-Fi, public APIs, DNS, cloud management systems.
3. **Trust zones:** Internet, DMZ/edge, application, database, management, user devices, cloud workloads.
4. **Communication flows:** source, destination, protocol, port, connection initiation direction, service identity, encryption needs.
5. **Dependencies:** DNS resolvers, identity provider (IdP), PKI/certificate authority, NTP, edge devices, DDoS mitigation providers.
6. **Owners:** teams accountable for systems, configurations, alerts, and incident response.

Hypothetical architecture example for a web service holding customer data:

```mermaid
flowchart LR
    U["Internet users"] --> E["Edge: CDN/WAF + Load Balancer"]
    E --> A["Application zone: Web/API"]
    A --> D[("Data zone: Database")]
    A --> R["Approved DNS resolver"]
    M["Admin staff"] --> Z["IdP + MFA + VPN/ZTNA"]
    Z --> B["Bastion / Management"]
    B --> A
    B --> D
    E -. "Logs / telemetry" .-> S["SIEM / NDR"]
    A -. "Logs / telemetry" .-> S
    Z -. "Logs / telemetry" .-> S
```

This diagram suggests at least four **trust boundaries**: Internet → edge, edge → application, application → data, and admin user/device → management plane. Each boundary crossing should answer:

- Who or which workload is allowed to **initiate** connections?
- Are identification, authentication, and authorization required before access?
- Which exact **destinations, ports, and methods** are permitted?
- Does data require encryption and peer authentication?
- If one zone is compromised, what stops an attacker from advancing to the next?
- If a control fails, which signal appears and who responds?

**Never assume "inside the network is trustworthy."** An internal-subnet host can be compromised, a cloud workload can be misconfigured, and a valid VPN account can be abused. Models must consider scenarios past the initial perimeter defense.

## 3. Writing Threats as Actionable Scenarios

### 3.1. Threat Statement Formula

A strong description follows this structure:

> **Actor / trigger condition** → **entry point and attack path** → **weakness / broken assumption** → **adverse behavior** → **asset and impact**.

Insufficiently specific example: "Could suffer lateral movement attack."

More specific example: "When a container in the application zone is compromised, if all workloads on the same subnet can connect freely, an attacker can reach TCP/5432 directly on another database host and try credentials extracted from the app environment, increasing risk of unauthorized customer data access."

With a concrete scenario, controls can be placed precisely:

- Restrict **paths** from applications to databases by workload identity and required port.
- Issue least-privilege database credentials without sharing secrets across services.
- Encrypt and authenticate app ↔ database links where appropriate.
- Monitor traffic to the database from unlisted workloads and alert on unusual logins.
- Maintain procedures to isolate compromised workloads and revoke credentials.

**Crucial distinction:** network segmentation restricts who can *connect* to the database; it does not restrict what *queries* an already-permitted connection can run. Database privileges and application defenses are mandatory companion controls.

### 3.2. Using STRIDE to Discover Threat Categories, Then Turning Them into Scenarios

STRIDE is a question-prompting set, not a mandatory product checklist:

| STRIDE category | Network question | Typical threat |
| --- | --- | --- |
| **Spoofing** | Can users, devices, workloads, or endpoints be impersonated? | Rogue Wi-Fi device; unverified server certificates |
| **Tampering** | Can data or configurations be altered in transit? | Unauthorized alteration of DNS responses or routing config |
| **Repudiation** | Is there enough trail to assign accountability for key security actions? | Firewall rule change lacking audit logs |
| **Information disclosure** | What data or metadata leaks via transit or configuration? | Internal API exposed to Internet; sensitive DNS queries observed |
| **Denial of service** | Which bottlenecks can be exhausted of resources? | SYN flood, UDP amplification, connection table exhaustion |
| **Elevation of privilege** | Can access in one zone be leveraged for higher privileges? | Regular VPN account reaching management network directly |

Enrich with incident history, live logs, authorized tests, and known attack techniques. STRIDE helps **surface risk types**, while decisions must still rest on the target system's architecture and exploitation conditions.

## 4. Workflow for Mapping Threats to Controls

The workflow below repeats cleanly for each threat, from on-premises systems to cloud or hybrid networks.

### Step 1 — Record Scenario and Exposure

Create a short record covering: threat ID, affected asset, entry point, attack path, trust boundary, preconditions, impact, and existing controls. Distinguish **technical possibility** from **operational likelihood**: a service unrouted from the Internet has different exposure than a public service.

Example:

```yaml
threat_id: T-NET-012
scenario: "Compromised application workload probes internal database"
asset: "Customer database"
entry_point: "Public API"
trust_boundary: "Application zone -> Data zone"
preconditions:
  - "An application workload is compromised"
  - "Network permits unnecessary connections to database"
impact:
  - "Risk of data exposure or tampering"
  - "Potential incident spread to data zone"
current_controls:
  - "Firewall between two subnets"
gaps:
  - "Current rule allows entire application subnet to database port"
```

Tool names, zoning styles, and port numbers in examples are illustrative; real deployments must draw from live inventories and architectures.

### Step 2 — Define Measurable Protection Objectives

Convert the threat into one or more **security requirements**. Example:

**"Only authorized API workloads may connect to the DB on its service port; other workloads are blocked and generate a trace sufficient for investigation."**

This objective has three verifiable parts: legitimate flows work, unauthorized flows are blocked, and appropriate events are observable. This grounds control evaluation rather than merely checking whether an appliance is powered on.

### Step 3 — Select a Risk Treatment Strategy

Not every threat warrants deploying the same suite of products:

- **Avoid:** eliminate unneeded connections or features, e.g., remove management APIs from the Internet.
- **Mitigate:** apply controls reducing success likelihood or damage, e.g., microsegmentation, MFA, and logging.
- **Transfer / share:** upstream DDoS mitigation services or insurance can shift part of operational impact, yet **organizational accountability and residual risk remain**.
- **Accept:** formally document and approve residual risk per authority, timeframe, and monitoring conditions.

Mandatory security baselines, legal duties, or internal regulations must still be met even when estimated risk scores are low.

### Step 4 — Select Controls at Multiple Points Along the Attack Path

Look for ways to **block entry**, **narrow post-compromise privileges**, **detect**, and **isolate/recover**. Classify by purpose:

| Control type | Purpose | Examples in network security |
| --- | --- | --- |
| **Preventive** | Stop unauthorized behavior or shrink attack surface | Default-deny ACLs, segmentation, MFA, mutual TLS, 802.1X Wi-Fi auth |
| **Detective** | Surface policy violations or exploitation indicators | IDS/NDR, DNS query analytics, firewall flow logs, cloud audit logs |
| **Responsive / corrective** | Block, contain, and fix active violations | Device quarantine, token/cert revocation, rollback of bad rules |
| **Recovery** | Safely restore operational capability | Restoring approved config versions, failover, verified service recovery |
| **Compensating** | Temporarily reduce risk when preferred control isn't yet feasible | Monitored bastion with tight allowlist while per-workload auth isn't ready |

A single control like IPS may both detect and block, yet must be measured separately for each role. Likewise, logging without an alert-triage workflow only partially fulfills monitoring needs.

### Step 5 — Check Fit, Blind Spots, and Operational Impact

Before committing to controls, ask:

- **Coverage:** does the control cover the exact trust boundary across IPv4/IPv6, ingress/egress, internal paths, cloud, and remote access?
- **Enforcement:** does it genuinely block bad flows or only observe? Can any access path bypass it?
- **Identity:** do rules bind to managed user/workload identities or rely solely on mutable IPs?
- **Observability:** do logs, metrics, timestamps, source/dest IDs, and correlation IDs support investigation?
- **Reliability:** how will appliance loss, bad updates, expired certs, or config drift impact availability?
- **Cost/operability:** can the team maintain rules, update access lists, handle false positives, and respond to alerts?
- **Dependencies:** does the control depend on DNS, IdP, PKI, or cloud APIs; if those fail, does it fail-open or fail-closed per scenario?

For instance, IDS cannot reliably inspect payloads inside encrypted TLS/QUIC. Supplement with signals from endpoints, reverse proxies, applications, or approved metadata instead of assuming network sensors read everything.

### Step 6 — Design Pre-Deployment Verification

Define **positive** and **negative** tests in the right network zones, along with evidence capture. Example:

1. Valid API workload connects to database successfully.
2. Another workload in the same zone cannot connect directly to the database.
3. Port and direction restrictions persist after restarts or redeployments.
4. Logs capture blocked connections with timestamps, sources, and destinations sufficient for investigation.
5. During a test isolation of a compromised workload, unapproved flows stop without unintended disruption to remaining services.

Run tests against authorized resources. For controls carrying outage risk, favor staging, phased rollouts, and rollback plans.

### Step 7 — Record Residual Risk, Owner, and Review Cadence

After testing, update risk based on real evidence. Record **control owner**, risk approver, review date, alerts to act on, and triggers to reopen the threat model—such as architecture edits, new open ports, cloud migrations, or incidents.

**A control is effective only when properly configured, verified, and operated.** A rule written in docs yet unapplied, or an IDS whose alerts nobody reads, must not count as completed risk mitigation.

## 5. Threat → Control Matrix Across Network Defense Layers

The table below illustrates selecting controls by **scenario**, not product catalog. "Preventive" and "detective/responsive" controls usually combine to address residual risk.

| ID / Threat and impact | Primary preventive controls | Detection, response, and key limits |
| --- | --- | --- |
| **T01 – Internet service DDoS**, saturating bandwidth or exhausting resources | Reduce public footprint; upstream/CDN DDoS scrubbing; rate limits and traffic-tier load distribution | Monitor traffic, errors, latency, saturation; runbooks to engage protection. On-prem firewalls cannot rescue links saturated upstream |
| **T02 – Lateral movement** from compromised host/workload to data zone | Role-based segmentation, default-deny east–west, need-based allowlists, service-to-service auth, least-privilege DB rights | Flow logs/NDR catch anomalous links; isolate workload and revoke secrets. Rules allowing real APIs can still be abused via the app |
| **T03 – Remote access credential theft** leading to management net | IdP + phishing-resistant MFA where available, device controls, app-scoped VPN/ZTNA, bastion, least privilege | Login logs, anomaly detection, session review; revoke sessions/tokens. VPN encrypts transit yet does not prove user or device safety |
| **T04 – DNS spoofing or tampering** altering target destinations | Centrally managed resolvers; restrict query/config-edit rights; DNSSEC validation where ecosystem supports; protect DNS admin channel/rights | Monitor record changes, odd replies, validation errors; restore records/keys. DNSSEC authenticates signed DNS data, **does not encrypt queries** |
| **T05 – On-path eavesdropping or endpoint impersonation** | TLS/mTLS or appropriate encryption; verify certs and hostnames; key management | Monitor handshake errors, expiring certs, misconfigs; rotate keys/revoke certs. Encryption does not stop authorized account abuse |
| **T06 – Rogue Wi-Fi (evil twin) / unauthorized devices** | WPA3-Enterprise or approved enterprise config, 802.1X/EAP-TLS, **validate auth server certificate**, isolate guest and corporate nets | WIDS/WIPS, RADIUS logs, device management; isolate unknown gear. Enabling 802.1X without client cert validation leaves spoofing risk |
| **T07 – Overly broad cloud public ingress** exposing admin/DB services | Private endpoints where fit, need-based security groups/NSGs, IaC policies, restrict firewall/cloud edit rights | CSPM/config audits, cloud flow logs, change alerts, IaC rollback. Stateful security groups and stateless NACLs differ by provider |
| **T08 – Data exfiltration over outbound channels** from infected host/workload | Need-based egress allowlists, proxies, policy-governed DNS/DoH, data and secret scoping | Monitor egress volume, unfamiliar destinations, DNS analytics, app logs; isolate host. Encryption and valid channels can mask bad traffic; pair with endpoint/app signals |
| **T09 – Port scans, service probing, or protocol exploits** at perimeter | Minimize public ports, patch services, restrict admin sources, targeted IPS/WAF, segmentation | IDS/IPS, port inventory, vulnerability management, triage findings. Detecting port scans does not stop app-layer exploits |

Do not copy the entire table as a universal checklist. Deploy only controls addressing active threats or mandatory baselines after verifying compatibility with business flows.

## 6. Deep Dive into Control Groups and Effective Scopes

### 6.1. Network Segmentation, Firewalls, and Microsegmentation

**Network segmentation** divides systems into zones of differing trust and function. **Microsegmentation** applies finer policies across individual workloads, hosts, or services. Both reduce **blast radius** when one point is compromised.

For the threat of a compromised web app connecting to data, express requirements such as:

```text
Internet       -> Edge HTTPS                 : ALLOW TCP/443
Edge           -> Designated Web/API         : ALLOW required app port
Valid Web/API  -> Database                   : ALLOW TCP/5432 (e.g., PostgreSQL)
Other workload -> Database                   : DENY + LOG per policy
User zone      -> Database                   : DENY
Admin zone     -> Bastion/ZTNA               : ALLOW after authentication
All other src  -> Management ports           : DENY
```

This is a **logical policy**, not syntax for a specific firewall. Implementation must specify IP/identity selectors, protocols, directionality, stateful return handling, IPv6, dynamic DNS, and rule updates as workloads scale.

- **Deny by default** curbs unexpected paths, yet requires solid inventorying to avoid breaking essential dependencies.
- **Stateful inspection** permits return packets for accepted connections, yet does not replace application authentication.
- **Security groups, NACLs, Kubernetes NetworkPolicy, and host firewalls** differ in scope, evaluation order, and features; never treat them as interchangeable.
- **NAT is not an authentication control**, and lacking a public IP does not block paths via peering, VPNs, proxies, or cloud accounts.

### 6.2. VPN, ZTNA, Device Authentication, and Service Identity

When threats involve unauthorized users or devices entering the network, an encrypted tunnel **is only part of the solution**. Answer who may connect, whether devices meet posture policies, which apps are reachable, and when re-authentication is needed.

- For admins: use IdP, phishing-resistant MFA where fit, managed devices, role-based access, bastions, and sensitive session logging.
- For services: prefer workload identities, certificate rotation, and mTLS when mutual authentication is needed; still enforce least-privilege app/DB rights.
- For partners: carve out dedicated restricted zones and policies; a private interconnect alone does not justify full internal network access.

**ZTNA** commonly grants access per application, identity, and context; the marketing term does not guarantee uniform capabilities across products. Verify actual policies and bypass paths.

### 6.3. IDS/IPS, Traffic Monitoring, and Alert Triage

**IDS** primarily detects suspicious signals, while **IPS** can intervene/block depending on deployment mode. **NDR**, **SIEM**, firewall telemetry, resolvers, and endpoints complement one another since each sees only part of the picture.

For lateral movement threats, combine:

1. Firewalls block unauthorized inter-zone connections by default.
2. Flow logs and NDR flag a user-zone host contacting multiple data-zone hosts for the first time.
3. Identity and database logs reveal which account logged in or was denied.
4. Response playbooks define verification thresholds, host isolation, evidence capture, and business-aligned access recovery.

Note that **anomalous signals do not prove an attack**. Legitimate software rollouts, authorized inventory scans, and backups also trigger unusual traffic. Controls need triage workflows to filter false positives and prioritize response.

### 6.4. DNS, Wi-Fi, and Cloud Environments

Threats in these three domains are often missed by traditional "client–server" diagrams:

| Environment | Commonly missed trust boundaries | Controls to evaluate |
| --- | --- | --- |
| **DNS** | Workload → resolver; resolver → authoritative service; admin → zone config | Managed resolvers, recursion limits, DNSSEC validation where fit, protect zone-edit accounts/rights, policy-aligned logs |
| **Wi-Fi** | Unknown/guest device → internal WLAN; client → RADIUS server | Enterprise auth, server cert validation, client/guest isolation, role-based VLANs, rogue AP monitoring |
| **Cloud/hybrid** | Internet → public endpoint; VPC/VNet → peering/transit; workload → managed service; admin → control plane | Private connectivity where needed, minimal security groups/NSGs, IAM, IaC, audit trails, change monitoring, multi-layer route/policy checks |

For example, "cloud storage exposed to the Internet" may stem from **resource access permissions** rather than firewall rules. Primary controls must govern IAM, resource policies, and public access settings; network filtering alone may miss the actual access path.

## 7. Prioritizing Controls by Risk and Feasibility

Time, budget, and operational capacity are always finite. Use a **Likelihood (L)** and **Impact (I)** scale from 1 to 5 to aid discussion, with team-wide definitions:

- **Likelihood:** exposure level, preconditions, incident history, exploitability, actor opportunity, and active controls.
- **Impact:** harm to data confidentiality/integrity/availability, service continuity, customers, and organizational obligations.
- **Screening score:** `R = L × I` gives rough ordering; values are **qualitative ratings**, not statistical probabilities or monetary losses.

Illustrative example of **risk before and after planned controls**:

| Threat | Initial (L × I) | Priority controls | Post-deployment & verified estimate | Notes |
| --- | --- | --- | --- | --- |
| T02 – lateral movement to DB | 4 × 5 = **20** | Workload segmentation, service auth, connection audit | 2 × 5 = **10** | If valid API is compromised with broad DB rights, impact stays high |
| T03 – remote access account stolen | 4 × 4 = **16** | Phishing-resistant MFA, device control, per-app access | 2 × 4 = **8** | Monitor session hijacking and post-login behavior |
| T04 – DNS tampering | 3 × 4 = **12** | Protect zone edit rights, resolvers, and appropriate validation | 2 × 4 = **8** | Not all domains or records deploy DNSSEC |

These scores **illustrate the method only**; they are not measurements of a real system. Never lower scores simply because a tool was "purchased." Every risk reduction requires verification evidence, coverage scope, and an accountable approver.

Beyond risk scores, prioritize controls considering:

1. **Mandatory baselines:** minimum security, audit, contractual, and legal obligations cannot be skipped over low risk scores.
2. **Major attack-path cuts:** well-placed boundary segmentation can mitigate multiple threats simultaneously.
3. **Rapid exploitability:** public assets under active exploitation usually outrank hard-to-reach issues.
4. **Lead time and dependencies:** use monitored interim controls if target architecture takes longer.
5. **Operational outage risk:** sweeping firewall, DNS, or IdP changes can break operations without validation and rollback plans.

## 8. From Threat Model to Testable Backlog

Do not stop at a table reading "deploy WAF, VPN, IDS." A usable backlog specifies **pass criteria**, scope, implementer, required logs, and open residual risks.

### 8.1. Control Record Template

```yaml
control_id: C-SEG-012
related_threats:
  - T-NET-012
objective: "Only approved API workloads are permitted to open connections to DB"
enforcement_point: "Firewall/security policy between application and data zones"
policy:
  allowed_source: "Approved API workload service identity / group"
  allowed_destination: "Database service"
  allowed_protocol: "TCP"
  allowed_port: 5432
  default_action: "Deny all other sources"
owner: "Network/platform team"
dependencies:
  - "Inventory of workloads and valid connections"
  - "Configuration and change management process"
evidence:
  - "Deployed rules and change history"
  - "Positive connectivity test succeeds"
  - "Access test from unauthorized workload is denied"
  - "Logs showing blocked connections"
residual_risk: "Compromised valid API workload can still attempt DB queries"
review_trigger: "Changes to service, DB, network, or related incident"
```

In live systems, also track **deployment status**, verification date, approver, and ticket/change request links. Fields in the template manage control governance and are not device config files to apply directly.

### 8.2. Minimum Deliverables

| Artifact | Required content | Artifact consumer |
| --- | --- | --- |
| **Threat register** | Scenarios, assets, attack paths, risk levels, assumptions, evidence | Security architect, risk owner |
| **Control matrix** | Threat ID ↔ control ID ↔ objective ↔ coverage ↔ owner | Security/network/platform teams |
| **Network policy specification** | Source, destination, protocol/port, identity, direction, action, rationale | Firewall, cloud, Kubernetes implementers |
| **Validation evidence** | Positive/negative tests, log/telemetry outputs, execution date | QA, SecOps, auditors |
| **Residual-risk decision** | Remaining risk, handling plan, approval, review due date | Business and security owners |
| **Runbook** | Alert criteria, on-call owner, isolation, recovery, rollback triggers | SOC/SecOps and operations |

Cross-links among artifacts allow tracing **which threat each deployed control addresses** and which threats still lack adequate safeguards.

## 9. Complete Example: Protecting a Database After an App Compromise

### 9.1. Context and Threat

A platform has a public reverse proxy, backend API pool, and PostgreSQL holding customer data. The API reads/writes data, while reporting needs to connect only to a dedicated reporting service. Currently, every app on the shared subnet can open TCP/5432 to the database.

Threat to address:

> **T-NET-012:** If an API container is compromised, broad internal network connectivity lets it probe or connect to databases outside its required scope. Combined with exposed credentials, this can lead to unauthorized data access.

**Desired security invariant:** only listed API services can connect from the application zone to the database; the database accepts no direct connections from the Internet, user subnets, or unneeded workloads.

### 9.2. Placing Controls Along the Attack Path

| Point on attack path | Selected control | Why needed |
| --- | --- | --- |
| Internet → reverse proxy/API | Expose only needed endpoints; TLS, app authn/authz, WAF/rate limits per threat | Reduces initial compromise likelihood |
| API workload → database zone | Default-deny; allowlist **exact workloads**, DB target, TCP/5432 | Prevents unrelated workloads from reaching DB |
| Valid API → database | Per-service credentials, least-privilege DB rights, encrypted/authenticated links | Limits damage even if valid network path is abused |
| Anomalous communication | Flow logs, DB login audits, alert on new sources contacting DB or auth error spikes | Detects attempts to bypass or abuse policy |
| Confirmed intrusion | Isolate workload, revoke secrets, inspect logs/forensics, redeploy from trusted image | Bounds blast radius and ensures clean recovery |

**Choosing one firewall rule alone is insufficient:** that rule cannot separate valid queries from malicious queries sent by an allowed service. Keep restricting identity and data privileges.

### 9.3. Pre-Acceptance Verification Suite

Execute in staging or an authorized test environment, then re-verify upon production rollout:

| Test | Input condition | Expected outcome |
| --- | --- | --- |
| **Positive A** | Valid API service → DB on declared port | Connection and business operations succeed |
| **Negative B** | Unlisted workload → DB TCP/5432 | Connection blocked and logged if logging is enabled |
| **Negative C** | User-subnet host → DB TCP/5432 | Direct connection disallowed |
| **Negative D** | API service → unlisted DB port | Connection blocked |
| **Detection E** | Blocked access attempt during test window | Logs show exact source/dest/time; alert reaches right owner per criteria |
| **Resilience F** | Redeploy API or rotate pod/IP addresses | Rules remain bound to intended selector/identity without accidentally widening |

Use standard connectivity tools or authorized packet captures on permitted hosts to verify SYN/ACK, timeouts, or resets at each point. **A failed connection alone does not prove the firewall blocked properly:** the target app might be down, DNS wrong, or routes broken. To prove control enforcement, reconcile rules/flow logs with target-side behavior.

When tests pass, threat T-NET-012 moves from "insufficiently controlled" to "mitigated on selected attack paths." Still document residual risk of valid API compromise or leaked credentials and track companion requirements like anomalous query monitoring.

## 10. Common Mistakes When Mapping Threats to Controls

1. **Naming products instead of requirements:** "IDS solves attacks" is too vague. Specify signals to detect, data sources, alert thresholds, and responders.
2. **Picking controls at the wrong layer:** TLS protects data in transit yet does not stop SQL injection; WAF does not replace port policies between app and DB.
3. **Preventing without detecting:** an unauthorized rule edit can disable prevention; monitor configs and traffic.
4. **Checking only Internet inbound:** overlooks east–west traffic, cloud admin, outbound, guest Wi-Fi, and partner links.
5. **Confusing "has VPN" with "properly authorized":** VPN creates a transport tunnel; least privilege, MFA, and session monitoring are still needed.
6. **Relying blindly on IP/port:** addresses shift with NAT and autoscaling; app protocols may run on non-standard ports or inside tunnels.
7. **Marking done without testing:** rules may attach to the wrong interface/subnet, omit IPv6, or be shadowed by higher-priority rules.
8. **Ignoring operational outage risk:** misconfigured controls can break DNS, DB connections, or admin access.
9. **Omitting residual risk:** controls have blind spots; require risk sign-off and re-assessment triggers.

## 11. Self-Practice Exercise

**Scenario:** an enterprise operates employee Wi-Fi, guest Wi-Fi, a camera/IoT management network, internal DNS, and a cloud web application. Currently, guest Wi-Fi can route to some internal subnets; technicians share one VPN account to manage devices. The SOC collects firewall logs but has no automated alerts.

Draft three threat records using this template:

```text
Threat ID:
Asset:
Actor + preconditions:
Entry point / attack path / trust boundary:
Impact:
Preventive control:
Detective control:
Responsive / recovery control:
Positive test:
Negative test:
Owner:
Residual risk:
```

Suggested directions for three candidate threats:

- **Guest Wi-Fi → IoT management zone:** separate VLANs/SSIDs and block routing/firewall paths between guest and management; monitor denied connections; verify guest devices reach only Internet/approved services.
- **Shared VPN account abuse:** move to individual identities, MFA, role-based access, and session recording; test that standard accounts cannot reach out-of-scope admin zones.
- **Firewall edit exposing cloud service:** manage rules via IaC, authorize changes, alert on new public ingress, and define rollback; verify changes trigger alerts and unneeded ports stay closed.

For each threat, explain why the chosen controls sit **on the right attack path**, how they could fail, and what evidence suffices to accept residual risk.

## 12. Summary

**Mapping threats to controls** converts network risks into **measurable protection requirements**, then selects layered controls matching points along the attack path. Strong outputs clearly answer: *which asset is protected, against which scenario, blocked where, detected how, operated by whom, tested how, and what residual risk remains*.

In secure network architecture, **segmentation/firewalls** constrain access paths, **VPN/ZTNA and identity controls** authenticate principals, **TLS/mTLS** protect connections, **DNS/Wi-Fi/cloud controls** address specialized boundaries, and **IDS/IPS plus monitoring** detect and respond when earlier layers fall short. The threat–control matrix and verification evidence bridge threat modeling into real network security design, implementation, and operations.
