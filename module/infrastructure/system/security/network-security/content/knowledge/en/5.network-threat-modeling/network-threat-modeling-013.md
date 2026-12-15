# Limitations of a Threat Model

> **Chapter:** Network Threat Modeling  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Knowledge scope:** Network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, Wi-Fi, cloud infrastructure, traffic analysis, intrusion monitoring, and secure network architecture.

## 1. What Can and Cannot a Threat Model Do?

**Threat modeling** is the process of identifying assets to protect, systems and data flows, trust boundaries, threat actors, attack feasibility, and risk treatments. Outputs typically include system diagrams, attack scenarios, assumption lists, risk assessments, and control plans.

A threat model helps security teams **ask the right questions, select appropriate controls, and justify decisions**. Yet it reflects only **the scope, data, assumptions, and point in time when it was created**. Even a thorough model cannot prove that a system is 100% secure, that every risk was discovered, that every control works properly, or that the future will mirror today.

Example: a diagram reads "Internet → WAF → Application → Database (private)." From that alone, you cannot conclude the database genuinely lacks a public endpoint, that cloud IAM denies direct access, or that all packets traverse the WAF. Those claims require **configuration evidence and operational verification**.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain limitations regarding scope, completeness, accuracy, and freshness of a threat model.
2. Identify blind spots of DFD, STRIDE, attack trees, and MITRE ATT&CK when applied to networks.
3. Distinguish assumptions, evidence, proposed controls, verified controls, and residual risk.
4. Analyze limitations of segmentation, firewalls, VPNs, IDS/IPS, DNS, Wi-Fi, and cloud from a threat-modeling perspective.
5. Establish verification workflows and model update triggers when systems or threats evolve.

## 2. Four Major Limitation Categories

| Limitation group | Questions to ask | Consequence if ignored |
|---|---|---|
| **Scope** | Which systems, environments, users, and third parties does the model include? | Attack paths outside the diagram are mistaken for non-existent. |
| **Information and assumptions** | How trustworthy are inventories, architectures, access rights, and inputs? | The model reasons soundly from false premises and reaches wrong conclusions. |
| **Methods and people** | Do the team's analytical tools and expertise uncover the scenarios that matter? | Cross-layer flaws, chained attacks, or process risks are missed. |
| **Time and verification** | Does the model still match the live system? Have safeguards been verified? | Config drift, cloud edits, and broken controls invalidate old conclusions. |

**Model limitations** are not a reason to skip threat modeling. What matters is surfacing unknowns openly, tracking residual risk, and anchoring every key conclusion to evidence.

## 3. Scope Limitations: Off the Diagram Does Not Mean Out of Risk

To stay focused, teams pick a boundary—such as a VPC running internal apps and VPN access flows. Yet an attack scenario can start on an unmapped component and traverse multiple trust zones.

Commonly forgotten scope items:

- **Endpoints:** malware-infected laptops, stolen SSO tokens, disabled EDR/MDM.
- **Office networks and Wi-Fi:** guest SSIDs, IoT, VLANs, switch ports, rogue APs, host-to-host lateral hops.
- **Management paths:** bastions, SSH/RDP, hypervisor admin, cloud consoles, break-glass accounts.
- **Supporting infrastructure:** DNS, DHCP, IdP, NTP, CAs, monitoring, backups, CI/CD, and provider services.
- **Unexpected paths:** IPv6 alongside IPv4, NAT, split tunneling, backup routes, public APIs separate from main ingress.
- **Operational processes:** temporary grants, "opened during incident" rules, shift handoffs, disaster recovery.

A threat model must state **in scope**, **out of scope**, relevant dependencies, and **owners accountable** for gaps. Unexamined areas must be marked *not assessed*, never assumed *low risk*.

| Component | Recorded scope | Next step |
|---|---|---|
| App VPC, DB subnet, firewall | In scope | Map data flows and access matrix. |
| DNS and IdP providers | External dependency | Check SLAs, fallbacks, and dependency paths. |
| Contractor laptops | No posture data yet | Coordinate with endpoint/IAM teams to verify. |
| Admin backup system | Out of scope for this cycle | Assign owner and schedule separate review. |

## 4. Diagram and Abstraction Limitations

### 4.1. A DFD Is Not a Full Network Map

A **Data Flow Diagram (DFD)** depicts external entities, processes, data stores, data flows, and *trust boundaries*. It excels at prompting questions about sensitive data and boundary crossings.

However, a DFD typically omits enough detail on:

1. **Data plane vs. control plane:** application transport paths differ from management flows for routers, firewalls, hypervisors, and cloud control planes.
2. **Actual routing:** NAT, policy routing, ECMP, asymmetric send/return paths, backup links, tunnels, or stacked network overlays.
3. **Effective access rules:** rule ordering, inherited rules, default allows, security groups, NACLs, host firewalls, and identity-based rights.
4. **IPv4/IPv6:** the two address families can carry separate policies; ICMPv6/Neighbor Discovery is required for connectivity.
5. **Ephemeral systems:** pods/containers with dynamic IPs, autoscaling workloads, instances spun up/down with label-based permissions.
6. **Link layer and external dependencies:** broadcast/multicast, Wi-Fi, ARP/NDP, DNS, BGP, or external services.

Thus, boundaries on a diagram are **architectural hypotheses**. Confirming segmentation actually blocks unauthorized access requires inspecting **routes, ACLs, firewall rules, IAM rights, live flows, and connectivity tests**.

### 4.2. Over-Simplification and Over-Detail Both Hurt

Collapsing an entire "Backend" into one box hides management, backups, and internal interfaces. Drawing every IP/port on a single chart makes the model unreadable and rapidly obsolete.

Use layered views: **architecture overview** → **key data or business flows** → **attack-path detail on high-risk components**. Documentation should clarify which questions each level answers and which facts still live in technical configurations.

## 5. Analytical Method Limitations

Frameworks reduce omissions, yet **never guarantee 100% coverage**.

| Method | Value | Limitations |
|---|---|---|
| **STRIDE** | Prompts across spoofing, tampering, repudiation, info disclosure, DoS, and elevation | Does not automatically uncover every attack path, third-party dependency, or operational edge case. |
| **Attack trees** | Breaks a harmful goal into steps and preconditions | Bounded by the author's chosen goals, branches, and assumptions; unimagined branches are missed. |
| **MITRE ATT&CK** | Shared language for adversary behaviors, aiding telemetry and control mapping | Not an exhaustive list of all techniques or proof that defenses suffice. |
| **3×3 / 5×5 risk matrices** | Supports discussion and relative prioritization | Scores are often subjective; not measured statistical probabilities or quantified loss. |

For instance, applying STRIDE to a VPN surfaces **Spoofing** on stolen credentials and **Elevation of Privilege** when users reach management subnets. Yet the taxonomy **does not automatically reveal** social engineering of MFA prompts, emergency privilege exceptions, or an authenticated device that has become untrustworthy.

**Team bias** also creates blind spots. Network engineers focus on routes and firewalls, app teams on APIs, IAM teams on privileges, SOC on logs, while ops knows the exceptions. Cross-functional reviews of critical flows uncover cross-layer dependencies hard for one specialty to spot.

## 6. Input Data and Assumption Limitations

Verify these assumptions before using them to close risks:

- "All app access goes through VPN."
- "All servers ship complete logs to SIEM."
- "The database only has a private IP, so the Internet definitely cannot reach it."
- "The firewall enforces the exact rules in design docs."
- "Only admins can reach management ports."
- "DNS protection covers every device and every query method."

### Assumption and Evidence Register

| ID | Assumption | If false | Evidence to check | Status |
|---|---|---|---|---|
| A-01 | DB is non-public | Direct path bypasses application | Public endpoints, route tables, SGs/NACLs, reachability test | Unverified |
| A-02 | Admin only via VPN + MFA | Alternate admin path or non-MFA account exists | VPN policy, IdP, bastion, IAM, access logs | Unverified |
| A-03 | IDS sees all critical flows | Attacks traverse unmonitored zones | Sensor map, traffic mirror/tap, alert tests | Unverified |
| A-04 | Segmentation covers IPv6 | IPv6 provides unpoliced access path | Dual-stack configs and per-zone tests | Unverified |

Record **confidence level**, **evidence source**, **verification date**, and **owner** for every high-risk assumption. Distinguish assessments built on old docs from evidence pulled from live configurations.

## 7. Time Limitations: A Model Can Age After One Change

A threat model is a snapshot at a moment in time. In practice, temporary firewall ports open, new routes appear, cloud IAM grants expand, contractors receive VPN access, DNS changes, apps deploy new APIs, or networks enable dual-stack.

~~~mermaid
flowchart TD
    A[Day 1: Model and policies approved] --> B[Day 10: Ops subnet added]
    B --> C[Day 11: Temp rule opened for incident]
    C --> D[Day 30: Rule never revoked]
    D --> E[Model still depicts minimal access]
    E --> F[Risk perception diverges from live system]
~~~

Establish **update triggers** whenever:

- Adding data flows, partners, Internet-facing services, APIs, or admin channels.
- Changing subnets, firewalls, routers, VPNs, DNS, Wi-Fi, remote access models, or cloud network policies.
- Changing identities, MFA, permission groups, allowed endpoints, or service accounts.
- Enabling IPv6, adding Kubernetes environments, shifting cloud regions, or adding hybrid links.
- Experiencing incidents, impactful vulnerabilities, new adversary behaviors, or discovered rule errors.

Periodic reviews scaled to criticality also help, yet **scheduled reviews do not replace immediate reassessment upon major changes**. System owners must know who triggers reviews and how to spot gaps between diagrams and live configurations.

## 8. Limitations of Risk Scoring

Likelihood and business impact are commonly rated "low/medium/high" or 1–5. A result of 4 × 5 = 20 on a 5×5 matrix is a **conventional priority rank**, not scientific probability or monetary loss.

Sources of uncertainty:

- Adversary goals, capabilities, and resources are uncertain.
- Reachability/exploitability data on the exact target system may be incomplete.
- Impact shifts with data, timing, recovery speed, customers, and legal duties.
- Attacks chain multiple flaws; risks across IAM, network, and logs are not independent.
- Historical incident records may be incomplete or suffer reporting bias.

**CVSS** expresses standardized technical severity of a vulnerability, yet **is not directly an organization's probability of attack** or a system's business loss.

Rather than writing only "High," capture **scenario**, **attack path**, **asset**, **consequence**, **illustrative priority score**, **confidence**, **evidence**, **controls**, **residual risk**, and **owner**.

| Field | Illustrative example |
|---|---|
| Scenario | Contractor VPN account compromised, unauthorized access to management subnet. |
| Path | Contractor device → VPN gateway → ACL → management port. |
| Impact | Firewall config modification, service outage, or sensitive data access. |
| Likelihood/impact | Assumed 3/5 and 5/5, used solely for relative prioritization. |
| Confidence | Low: rules and MFA protection on contractor accounts not yet verified. |
| Required evidence | Effective ACLs, role mappings, access logs, test connection with limited user. |
| Controls | Management segmentation, phishing-resistant MFA, least privilege, EDR, monitoring. |
| Residual risk | Valid devices/accounts can still be compromised or abused. |

Never downgrade risk merely because a control appears in documentation; require implementation evidence and matching verification results.

## 9. "Control Present on Diagram" Differs from "Effective Control"

| Control | What threat models easily miss | How to verify |
|---|---|---|
| **Network segmentation** | Exception routes, overly broad policies, IPv6 paths, IAM bypasses | Matrix of source/zone → destination → port/protocol; routes, flow logs, deny/allow tests. |
| **Firewalls / security groups** | Rule order, default allows, stale exceptions, host firewalls, return flows | Effective configs, change history, path connectivity tests. |
| **VPN and authentication** | VPN protects only transit; authenticated endpoints can still be compromised or abused | MFA, device posture, role permissions, session logs, secondary admin paths. |
| **IDS/IPS/NDR** | Encrypted flows, wrong sensor placement, throughput caps, false positives/negatives | Telemetry coverage and end-to-end alert verification drills. |
| **DNS protection** | Alternate resolvers, off-policy DoH/DoT, DNS misconfiguration | Egress policies, resolver logs, client query behavior. |
| **Wi-Fi** | Rogue APs, broken client isolation, VLAN mismatches, weak IoT devices | WPA-Enterprise/802.1X config if used, VLANs, access tests. |
| **Cloud network** | Public endpoints, NACLs/SGs, service mesh, route/IAM changes | API inventories, policy-as-code, drift detection, testing. |
| **SIEM/SOC** | Incomplete log sources, dropped events, unworked alerts | Reconcile assets with telemetry, inject controlled test events, verify response. |

A control can also break networking if misapplied: blocking all ICMP breaks Path MTU Discovery; on IPv6, blocking legitimate ICMPv6 Neighbor Discovery breaks connectivity. Threat models must weigh **both overly broad access and blocking essential control traffic**.

## 10. Limitations Against Chained Attacks and Novel Threats

Adversaries can chain seemingly independent steps:

~~~text
Phish login credentials
  → exploit MFA exception or already-trusted device
  → connect to VPN with valid identity
  → traverse overly permissive subnet
  → abuse admin account or cloud API
  → exfiltrate data, disrupt systems, or disable monitoring
~~~

Modeling only **VPN** misses cloud permissions. Checking only **firewalls** misses identity state. Reviewing only the **application** overlooks backups and management channels. A conclusion true at one component can **fail across a multi-component attack path**.

Nor can threat models reliably predict zero-day vulnerabilities, novel exploit variants, firmware bugs, vendor outages, simultaneous multi-service failures, or operator errors. Technical checklists cannot cover every future risk. Pair them with **defense in depth, detection, incident response, and recovery** when key assumptions break.

## 11. Example: Managing Cloud Infrastructure from Office and Remote Machines

Suppose an organization runs a cloud network-management app; employees connect via SSO/VPN, the database sits in a private subnet, DNS uses an external provider, and the SOC ingests logs. This is purely a **hypothetical learning model**.

~~~mermaid
flowchart LR
    H[Employees and devices] --> W[Wi-Fi / LAN]
    H --> I[Internet]
    W --> V[VPN / Identity]
    I --> V
    V --> F[Firewall / Cloud routes]
    F --> A[Management application]
    A --> D[(Database)]
    A --> N[DNS / external services]
    A -. Audit logs .-> S[SOC / SIEM]
    F -. Network logs .-> S
~~~

The diagram highlights major trust boundaries: **endpoint → access network → authenticated zone → cloud → data**, plus DNS and SOC dependencies. However, it **omits** direct cloud management channels, service account permissions, public endpoints, and IPv6 subnet paths.

### Gap List to Convert into Concrete Work

| Blind spot | Risk | Evidence or action |
|---|---|---|
| Drew VPN only, forgot public cloud management endpoints | Bypass VPN gateway | Inventory endpoints, routes, SGs/NACLs; authorized external reachability checks. |
| Omitted IAM/SSO from model | Over-privileged identities bypass network limits | Audit roles, permission groups, access policies, and grant logs. |
| Assumed SIEM "collects all logs" | Misses bypass paths or delays response | Reconcile data sources against inventory, emit test events, verify alerts. |
| Checked only IPv4 | IPv6 has different policy, creating surprise paths | Inspect dual-stack and allowed/blocked IPv6 flows. |
| Ignored guest Wi-Fi and IoT | Lateral movement risk from untrusted segments | Verify VLANs, isolation, and test outcomes per SSID/role. |
| Forgot temporary incident rules | Expanded permissions linger with no expiry | Audit change logs, expiry rules, and exception owners. |
| Ignored DNS and outbound links | Control bypass, data leaks, or external service failure | Inspect resolver policies, egress, DNS logs, and DNS failure plans. |

A single threat model need not expand into the entire ecosystem. Each gap requires an **owner-backed decision**: investigate immediately, hand off to a related model, verify by testing, or formally accept risk with justification.

## 12. Illustrating Residual Risk Assessment

A team deploys VPN, enforces MFA, and blocks management subnets from regular employees. They want to downgrade the risk "VPN account abused to compromise network gear" from **high** to **low**.

Before changing the rating, answer:

1. **Are controls deployed?** Does live config match design, including contractor groups and emergency accounts?
2. **Are there alternate paths?** Can cloud consoles, bastions, public IPs, or IPv6 bypass the gateway?
3. **Do controls fit the scenario?** Is MFA phishing-resistant, are devices managed, and do users hold least privilege?
4. **Is there operational evidence?** Do reachability tests and logs show denied unauthorized flows and alerts on anomalies?
5. **What if controls fail?** Do extra segmentation, admin activity monitoring, backups, and recovery plans exist?

A well-founded conclusion reads: "Access surface reduced; residual risk provisionally rated **medium** with **moderate-low confidence**, pending contractor privilege tests and log verification." This wording distinguishes known facts from remaining work.

| Status | Meaning | Example |
|---|---|---|
| **Identified** | Threat and impact described | Scenario of hijacked VPN account documented. |
| **Mitigated** | Controls and evidence reduce risk | ACLs narrow access, MFA enforced, access tests pass. |
| **Residual risk** | Risk remaining after controls | Valid accounts can still be compromised or abused. |
| **Not assessed** | Insufficient scope/data to evaluate | Non-VPN management paths not yet reviewed. |

**Not assessed cannot become low risk** without analysis or formal risk acceptance.

## 13. Reducing Limitations Through Continuous Verification

Threat modeling belongs to **analysis and decision-making**; testing, audits, captures, telemetry, and operations provide **empirical evidence**. Combine them in a loop:

~~~mermaid
flowchart LR
    A[Inventory and context] --> B[Flows and trust boundaries]
    B --> C[Threats, assumptions, priority]
    C --> D[Control design]
    D --> E[Deployment]
    E --> F[Testing and observation]
    F --> G[Drift and residual risk]
    G --> B
~~~

### Verification Layers to Use

- **Configuration:** reconcile diagrams against network inventories, routes, firewall rules, security groups/NACLs, VPN, DNS, cloud IAM permissions, and host firewalls.
- **Reachability:** test a matrix of *source → destination → protocol/port → IPv4/IPv6 → expected allow/deny* from authorized zones and identities.
- **Monitoring:** confirm sensors see traffic, alerts fire, and responders can investigate from logs.
- **Recovery scenarios:** test backups/restores, DNS/IdP dependencies, break-glass rights, and behavior when VPN or firewalls fail.
- **Operations:** link tickets and config-change events to threat model items; detect and resolve drift.

Penetration testing, tabletop exercises, or controlled adversary emulation can supply evidence for priority scenarios within authorized scope. **One passing test does not prove a system is safe against every attack path at every moment**.

### Auditable Assessment Record

~~~yaml
# Illustrative threat model record; not device configuration
id: NET-TM-013-01
asset: "Network infrastructure management system"
trust_boundary: "VPN access -> Cloud management subnet"
threat: "Valid account compromised and moving laterally beyond privileges"
assumption: "Administrative privileges are restricted by identity and device"
assumption_status: "needs_evidence"
candidate_controls:
  - "MFA and device posture checks"
  - "Firewall restricting access to management subnet"
  - "Logging and anomalous access detection"
validation:
  - "Reconcile roles and effective rules"
  - "Reachability tests with low-privilege user"
  - "Verify logs and alerts"
confidence: "medium"
residual_risk: "pending_validation"
owner: "Network Security + IAM"
review_trigger: "Changes to VPN, IAM, routes, or firewall"
~~~

When changing risk levels, capture **new evidence**, **update date**, and **decision maker**. Labels like *needs_evidence* and *pending_validation* stop "proposed" from being mistaken for "verified."

### Accountability Split

- **System owner:** identifies assets, business impact, and approves priorities/residual risk per process.
- **Control owner:** implements, maintains, and supplies evidence that controls operate.
- **Security and architecture team:** leads analysis, challenges assumptions, inspects cross-layer paths.
- **SOC and operations:** monitors, records changes, spots exceptions, and flags incidents requiring model updates.

## 14. Common Misconceptions

| Misconception | Reality |
|---|---|
| "We ran STRIDE so every risk is covered." | The method guides questioning; it does not close the threat list. |
| "Diagram shows a firewall so zones are isolated." | Requires live rules, routes, IAM, IPv4/IPv6, and testing. |
| "Threat model approved means system is safe." | Approving analysis decisions does not verify deployment or operations. |
| "A score of 20/25 is exact probability." | Scores are usually relative and assumption-driven, not measured odds. |
| "Having IDS/IPS means every attack is detected." | Sensors may lack visibility, decryption, proper config, or miss events. |
| "Not written in docs means low risk." | May simply be unexamined; mark as unassessed area. |
| "Passed pentest so no updates needed." | Environments, permissions, vendors, and attack techniques keep changing. |
| "Controls exist so risk is zero." | Controls can fail, be bypassed, or leave parts of the attack path uncovered. |

## 15. Network Threat Model Review Checklist

- [ ] Priority assets, security objectives, and business impacts are concretely described.
- [ ] Assessment boundaries, out-of-scope components, dependencies, and accountable owners are documented.
- [ ] Data flows are separated from management paths and trust boundaries.
- [ ] Relevant Internet, VPN, LAN/Wi-Fi, DNS, cloud, IAM, endpoints, and third parties are included.
- [ ] IPv4/IPv6, NAT, routes, exceptions, and unintended paths are considered.
- [ ] Assumptions, evidence, confidence levels, and verification dates are tracked.
- [ ] STRIDE/ATT&CK/attack trees are used as aids, not guarantees of completeness.
- [ ] Priority risks have owners, implementation status, test plans, and closure criteria.
- [ ] Logging/IDS/IPS coverage and recovery when a control fails are verified.
- [ ] Identified, mitigated, residual risk, and not assessed states are clearly separated.
- [ ] Post-change update triggers, model versioning, and criticality-based review schedules exist.
- [ ] Risk ratings are never lowered without supporting evidence or formal risk acceptance.

## 16. Self-Check Questions

**1. If a DFD draws no path from the Internet to the database, is the DB guaranteed unreachable publicly?**  
No. Reconcile endpoints, routes, rules, IAM, and reachability tests. Diagrams capture design intent, not live configuration proof.

**2. Why does a high CVSS score not automatically equal high business risk across every system?**  
Because exposure, reachability, existing safeguards, involved data, and business impact all depend on context.

**3. Once MFA is deployed, is VPN account takeover risk eliminated?**  
No. Examine MFA methods, devices, session tokens, exception paths, privilege segmentation, and behavioral monitoring.

**4. When live cloud rules differ from the threat model, how do you handle it?**  
Verify the discrepancy, assess impact, fix the config or update the model via valid decision, and re-test. Never trust an outdated diagram over live system evidence.

**5. If an attack technique is absent from a checklist, can it be ignored?**  
No. Consider adversary goals and assets, add relevant scenarios, assess risk, and update detection coverage.

## 17. References

- [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): modeling approach and assessment lifecycle.
- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): principles of risk analysis, assumptions, and uncertainty.
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework): risk governance, protect, detect, respond, and recover.
- [MITRE ATT&CK](https://attack.mitre.org/): adversary behavior knowledge base for analysis and monitoring scope.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): illustrates turning requirements into verifiable criteria at the application layer.

**Remember:** a threat model is a **decision-support map under incomplete information**. It delivers value when it explicitly documents scope and assumptions, ties into configuration evidence, acknowledges residual risk, and stays updated as infrastructure or attack methods evolve.
