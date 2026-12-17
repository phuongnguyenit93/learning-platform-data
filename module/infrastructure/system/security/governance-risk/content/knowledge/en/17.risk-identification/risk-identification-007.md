# Threat Intelligence

## Introduction: turning threat information into actionable insight

An enterprise receives an advisory stating that a threat group is targeting organizations in its sector. The advisory lists IP addresses, domain names, phishing email templates, and remote access takeover techniques. Simply copying those indicators into monitoring tools may block some known connections yet still miss an attack using fresh infrastructure. With deeper analysis, the security team recognizes that the adversary exploits exposed credentials, abuses remote access services, and attempts data exfiltration before encrypting systems. From there, the organization can audit privileged accounts, inspect login logs, verify remote access settings, and evaluate related risk scenarios.

**Threat intelligence** is information about threat actors, targets, capabilities, intent, methods, and context that has been collected, processed, analyzed, and interpreted to support decision-making. Its value lies in helping the organization understand which threats apply to it, which assets could be affected, how an event might unfold, and which actions deserve priority.

In the **SECURITY_GOVERNANCE_RISK** module, threat intelligence supports the risk identification stage. Threat information must be linked to the organization's assets, weaknesses, processes, scenarios, and objectives. From there, risk owners can evaluate likelihood and impact, select treatment measures, monitor residual risk, and retain evidence for decisions.

A list of technical indicators is not complete intelligence. Useful reporting must answer: what is happening, why is it relevant to the organization, how trustworthy is the evidence, which assets could be impacted, and who needs to act next.

## 1. What is threat intelligence?

Threat intelligence is the output of transforming fragmented data into contextual understanding of threats. Raw inputs may include IP addresses, domains, malware samples, phishing emails, vulnerabilities, login behaviors, incident reports, or partner feeds. Once verified, correlated, and analyzed, the intelligence can indicate:

- Which actor or activity cluster may stand behind a campaign.
- Which targets, sectors, or organization types are being pursued.
- Capabilities, tooling, infrastructure, and techniques employed.
- Conditions or weaknesses liable to exploitation.
- Observable indicators and detection approaches.
- Relevance to the organization's assets, technologies, and operations.
- Preventive, detective, response, or recovery actions to consider.

Threat intelligence differs from raw data and standalone alerts:

| Concept | Meaning | Example |
| --- | --- | --- |
| Data | Uncontextualized observation or value | An IP address appears in logs |
| Information | Data processed and placed in context | That IP generated multiple failed logins against the remote access gateway |
| Intelligence | Purposeful analysis explaining relevance and suggesting action | A campaign is probing sector remote access accounts; the organization should review strong authentication and corresponding logs |
| Alert | Notification that a detection rule or condition triggered | SIEM alerts on anomalous login from that IP |
| Incident | Event that occurred and requires handling under incident procedures | An account was compromised and used for unauthorized access |

Intelligence need not predict the future with certainty or uncover an actor's real-world identity. It must state clearly what is known, what is inferred, confidence levels, and what remains uncertain.

### Threat intelligence and threat hunting

Threat intelligence supplies insight into threats, techniques, and relevant indicators. Threat hunting is the proactive search for signs of intrusion or suspicious behavior inside the organization's environment. Both reinforce each other: intelligence shapes hunting hypotheses; hunting results feed internal data back to confirm, refute, or enrich intelligence.

### Threat intelligence and vulnerability intelligence

Threat intelligence focuses on actors, campaigns, methods, and threats. Vulnerability intelligence focuses on weaknesses, exploitability, affected conditions, and remediation details. Combining the two is essential: a severe vulnerability under active widespread exploitation elevates remediation priority for exposed systems.

## 2. Why threat intelligence matters in risk identification

**Identifying relevant threats.** Not every threat on the Internet matters equally to every organization. Intelligence filters threats by industry, geography, technology stack, data types, operating model, and exposure.

**Adding context to risk scenarios.** Understanding how actors gain entry, move laterally, exfiltrate data, and cause disruption yields more concrete scenario descriptions.

**Prioritizing weaknesses and assets.** When a technique is actively exploited against technology in use, management gains evidence to prioritize checks and remediation.

**Improving detection capability.** Analyzed indicators and behaviors help tune monitoring rules, hunting queries, and investigation playbooks.

**Supporting investment decisions.** Intelligence can highlight gaps in MFA, identity management, network segmentation, backups, monitoring, or response capacity.

**Keeping risk assessments current.** Threat activity and attack methods evolve over time. Risk records must be revisited when meaningful new intelligence emerges.

**Strengthening coordination.** Security, IT, operations, legal, risk management, and leadership can align around a shared threat picture to coordinate action.

Threat intelligence does not replace risk assessment. It serves as one input. The organization still must evaluate its own assets, exposure, controls, impact, and risk appetite.

## 3. Levels of threat intelligence

Threat intelligence is typically grouped into tiers based on audience, timeframe, and decisions supported. Boundaries are not absolute; one report may span multiple tiers.

### 3.1. Strategic intelligence

Focuses on trends, motivations, geopolitical and economic context, sector targeting, and overall threat landscape. Typical consumers include the board, executive leadership, CISO, and risk governance leaders.

Example questions:

- Which actor types are targeting the organization's sector?
- Which attack trends could affect digital transformation initiatives?
- Is risk from vendor or supply chain dependencies rising or falling?
- Does the organization need to adjust investment priorities and risk appetite?

Outputs typically take the form of trend briefs, threat assessments, strategic scenarios, and governance or investment recommendations.

### 3.2. Operational intelligence

Focuses on campaigns, threat groups, targets, methods, and attack lifecycles. Outputs support incident response, SOC, threat hunting, and risk management.

Example questions:

- Which threat groups are running campaigns against peer organizations?
- Do they typically enter via email, exposed credentials, or public-facing services?
- Is the likely goal data theft, fraud, or operational disruption?
- What checks are needed to verify whether the organization is affected?

### 3.3. Tactical intelligence

Focuses on the Tactics, Techniques, and Procedures (TTPs) adversaries employ. TTPs are generally more durable than individual technical indicators.

Examples:

- Tricking users into opening malicious attachments or links.
- Stealing credentials and abusing valid accounts.
- Living off the land with built-in remote administration tools.
- Moving laterally across servers.
- Searching for and staging data prior to exfiltration.

Outputs can map to MITRE ATT&CK to assess detection coverage, controls, and hunting opportunities.

### 3.4. Technical intelligence

Focuses on indicators usable directly in security tooling:

- IP addresses and domain names.
- URLs, emails, or phishing artifacts.
- File hashes of malware.
- Digital certificates, network artifacts, and infrastructure metadata.
- Detection rules, queries, and signatures.

Technical indicators help detect and block quickly, yet age or rotate rapidly. A malicious IP may be reassigned to a legitimate service; a hash matches only a specific file build. Verify context and lifespan before automating blocks.

### Comparing the levels

| Level | Focus | Primary consumers | Example outputs |
| --- | --- | --- | --- |
| Strategic | Trends and long-term impact | Leadership, board, CISO | Sector threat assessment and investment priorities |
| Operational | Campaigns and actors | SOC, IR, risk management | Campaign reports, targets, and scenarios |
| Tactical | TTPs and tradecraft | Threat hunters, SOC, security architects | ATT&CK mappings, control gaps |
| Technical | Indicators and machine-readable data | SIEM, EDR, firewall, email security | IOCs, queries, and detection rules |

## 4. Threat intelligence lifecycle

Threat intelligence requires a continuous lifecycle. Organizations should not merely purchase feeds or download IOCs without defining questions, analytical methods, and intended users.

```mermaid
flowchart TD
    A[Direction: Define intelligence requirements] --> B[Collection: Gather data]
    B --> C[Processing: Normalize and enrich]
    C --> D[Analysis: Evaluate and interpret]
    D --> E[Dissemination: Deliver to audiences]
    E --> F[Apply to decisions and controls]
    F --> G[Feedback and effectiveness review]
    G --> A
```

### 4.1. Direction — defining requirements

Define the questions to answer, consumers, scope, deadlines, and decisions to support. Requirements should anchor to specific assets, objectives, and risks.

Examples:

- Are any campaigns targeting the identity systems and cloud services used by the organization?
- Which techniques are commonly used to compromise privileged accounts?
- Which vulnerabilities are actively exploited and match software versions in the asset catalog?
- Are there indicators that a critical vendor has suffered a compromise?

Requirements must be prioritized. Gathering everything on every threat overwhelms analysts and dilutes actionable output.

### 4.2. Collection

Collect information from internal and external sources matching defined requirements. Record source, timestamp, scope, usage rights, and collection method. Collection must comply with laws, contracts, privacy rules, and internal policies.

### 4.3. Processing

Data is normalized, deduplicated, enriched, tagged, and structured for analysis. For instance, domains are canonicalized, timestamps normalized to a consistent time zone, duplicates merged, and IOCs linked to source, observation time, and confidence ratings.

### 4.4. Analysis

Analysts evaluate source reliability, verify facts, correlate links, place data into organizational context, and interpret significance. Analysis must separate verified facts, inferences, and hypotheses.

### 4.5. Dissemination

Deliver results to the right audiences in suitable formats: executive briefs, campaign reports, SOC alerts, hunting queries, TTP maps, or advisories for asset owners. Label classification, sharing limits, and recommended actions.

### 4.6. Feedback

Consumers report whether intelligence proved useful, which actions ran, what checks revealed, and which questions remain open. Feedback refines future requirements, sources, and analytical workflows.

## 5. Defining organizational intelligence requirements

Intelligence requirements should be specific, answerable, and tied to decisions. Structure them as follows:

| Element | Question |
| --- | --- |
| Consumer | Who will use the output: leadership, SOC, IT, risk owners, or business units? |
| Decision | Which decision or action will the output support? |
| Assets / scope | Which systems, data, services, vendors, or regions are relevant? |
| Question | What must be learned about actors, campaigns, TTPs, IOCs, or vulnerabilities? |
| Deadline | When is the insight needed, and how fresh must data be? |
| Format | Summary brief, alert, technical report, query, or machine-readable feed? |
| Priority | What is the consequence of lacking timely insight? |
| Completion criteria | What demonstrates the requirement is answered well enough to act? |

### Example intelligence requirement

**Requirement:** Determine whether campaigns targeting remote access accounts at peer enterprises in the sector use credential theft and session hijacking techniques.

**Consumers:** CISO, SOC, IAM team, and remote access service owner.

**Decision supported:** Prioritize auditing MFA, privileged accounts, active sessions, and access logs; update detection rules where warranted.

**Scope:** VPN gateway, remote access platforms, identity systems, and administrative accounts.

**Output:** Campaign brief, TTPs, time-bound IOCs, confidence ratings, relevant assets, and internal checklist.

**Completion criteria:** Owners confirm asset scope has been checked; SOC knows which queries to execute; findings enter incident handling or risk management workflows.

## 6. Threat intelligence sources

Sources fall into internal, external public, and commercial or partner categories. No single source is always complete or reliable.

### 6.1. Internal sources

- System logs, SIEM, EDR, NDR, and email security tools.
- Incident records, digital forensics, and threat hunting reports.
- Vulnerability management, penetration tests, and configuration reviews.
- Asset, software, cloud service, and vendor dependency inventories.
- Drill outputs, control tests, and feedback from operations teams.
- Reports from end users, helpdesk, and business unit managers.

Internal sources reveal what the organization actually observes and which assets are involved. However, coverage gaps in monitoring create blind spots.

### 6.2. External public sources

- Cybersecurity authorities and competent regulators.
- National or sector CERTs/CSIRTs.
- Advisories from security vendors and research teams.
- Vulnerability databases and exploit tracking repositories.
- Information-sharing communities and industry groups.
- Research reports on campaigns, actors, and techniques.
- Verifiable OSINT sources.

OSINT (Open Source Intelligence) is intelligence gathered and analyzed from publicly available sources. OSINT supports threat intelligence, yet not all public material is accurate or licensed for reuse.

### 6.3. Commercial and partner sources

Organizations may consume intelligence from subscription feeds, security vendors, incident response partners, business partners, ISACs, or sector sharing groups.

Before adopting a source, evaluate:

- Vendor collection and verification methodology.
- Industry, geographic, and technology coverage.
- Update frequency and IOC retention lifespan.
- Overlap with existing sources.
- Usage rights, sharing rights, and contract terms.
- Integration compatibility with internal tooling.
- Correction or retraction process when data is inaccurate or expired.

### 6.4. Source evaluation

Assess every source against:

| Criterion | Question |
| --- | --- |
| Provenance | Who produced the information? Are the organization and author identifiable? |
| Methodology | Does it rest on direct observation, sample analysis, third-party reporting, or speculation? |
| Accuracy | Does the source have a verifiable track record of accuracy? |
| Timeliness | When was the data observed, and is it still relevant? |
| Coverage | Does the source align with the organization's sector, tech stack, and region? |
| Independence | Are multiple sources truly independent, or are they echoing one original report? |
| Usage rights | Is the organization permitted to store, analyze, and share the material? |

Many websites republishing one advisory do not constitute independent corroboration. Trace back to the original primary source whenever possible.

## 7. Assessing source reliability and conclusion confidence

Threat intelligence often involves incomplete data, anonymous sources, or actor attribution inferences. Reports should separate source reliability from analytical confidence in conclusions.

### 7.1. Source reliability

Assess whether a source is dependable for providing this type of information. An internal scale might look like:

| Level | Interpretation |
| --- | --- |
| A - Highly reliable | Source has transparent methodology, strong track record, and independently verified outputs |
| B - Reliable | Source has recognized expertise and most claims are verifiable |
| C - Conditionally reliable | Source can be useful, yet scope or methodology has limits |
| D - Unreliable | Source has a history of inaccuracies or lacks verification basis |
| E - Cannot be evaluated | Insufficient information about the source |

This is an illustrative internal scale, not a mandatory standard. Organizations may adopt another scheme provided criteria are clearly defined.

### 7.2. Information confidence

Confidence reflects the evidence backing a specific claim. For instance, a highly reliable source may still warrant only moderate confidence on actor attribution when technical evidence is thin. Conversely, a newer source might supply an IOC verified directly inside the local environment.

Suggested tiers:

- **High:** multiple independent, consistent pieces of evidence, direct observation, or strong verification.
- **Medium:** credible supporting evidence, though assumptions or verification gaps remain.
- **Low:** limited data, indirect reporting, or unverified inference.

Confidence ratings belong to individual claims. Avoid assigning one blanket confidence score across an entire report when sub-claims vary in evidentiary strength.

### 7.3. Assessing IOCs and indicator lifespan

An IOC requires context:

- Indicator type: IP, domain, URL, hash, email, or other artifact.
- Source and observation timestamps.
- Association with campaigns or techniques.
- Confidence rating and supporting evidence.
- Scope and expected validity window.
- Recommended action and prerequisites before blocking.

IOCs lose validity as infrastructure shifts, domains change hands, or IP addresses get reassigned. Before automating blocks, verify scope, confidence, impact on legitimate services, and expiration rules.

### 7.4. Avoiding overstatement on actor attribution

Attributing a campaign to a specific group is often difficult. Threat groups share tools, infrastructure, or techniques; artifacts can be planted or spoofed; researchers use differing naming conventions.

Reports should use calibrated phrasing:

- "Artifacts show similarities to techniques previously used by Group X."
- "Some sources attribute the campaign to Group X, though independent evidence remains insufficient to confirm."
- "Actor remains unattributed; analysis focuses on observed behaviors and techniques."

For risk governance, understanding adversary behaviors and exploited conditions is typically more actionable than insisting on definitive actor identity when evidence is incomplete.

## 8. Analyzing TTPs and mapping to MITRE ATT&CK

TTP stands for Tactics, Techniques, and Procedures:

- **Tactics:** the adversary's tactical goal at a given stage, such as initial access, persistence, privilege escalation, or exfiltration.
- **Techniques:** how the adversary achieves that goal.
- **Procedures:** the specific implementation an actor or campaign uses in practice.

MITRE ATT&CK is a knowledge base describing adversary tactics and techniques across Enterprise, Mobile, and ICS environments. Mapping reports to ATT&CK gives teams a common vocabulary to compare activity, spot detection gaps, and plan controls.

An example attack chain might include:

1. Phishing or exploiting public-facing services for initial access.
2. Stealing or abusing credentials.
3. Maintaining persistence via abused legitimate mechanisms.
4. Moving laterally across systems.
5. Collecting and compressing data.
6. Exfiltrating data or encrypting systems.

ATT&CK mapping alone does not prove the organization is compromised. It is a structured way to express observed or relevant behaviors for building detection hypotheses and evaluating controls.

### From TTPs to control questions

| TTP or behavior | Questions for the organization | Controls to consider |
| --- | --- | --- |
| Credential phishing | Can users report suspicious emails? Is phishing-resistant MFA deployed? | Email protection, MFA, awareness training, login verification |
| Valid account abuse | Are privileged accounts governed and monitored? | PAM, least privilege, strong auth, access reviews |
| Lateral movement | Is the network segmented and admin connectivity restricted? | Network segmentation, internal firewalls, endpoint monitoring |
| Data collection | Are anomalous data reads or exports detected? | Logging, DLP, export limits, query monitoring |
| Exfiltration | Are outbound data flows monitored and constrained? | Egress filtering, proxy, DLP, traffic alerts |
| Data encryption | Are backups isolated and tested for restoration? | Immutable backups, privilege separation, recovery drills |

## 9. Translating intelligence into risk scenarios

Threat information delivers governance value only when mapped to the organization's context. Convert intelligence into risk statements via these steps:

1. Identify the described behavior or campaign.
2. Cross-reference the organization's technologies, assets, data, and vendors.
3. Identify weaknesses or conditions vulnerable to exploitation.
4. Describe plausible events in the organization's environment.
5. Determine consequences for objectives, customers, and obligations.
6. Record confidence level, sources, and assumptions.
7. Assign to the risk owner to assess likelihood, impact, and controls.

### Translation example

**Input intelligence:** A credible report states a campaign targeting peers in the industry uses leaked credentials to breach VPN portals, escalate to privileged accounts, and steal data.

**Internal context:** The organization operates a remote access gateway, several administrative accounts have not been reviewed recently, and the CRM stores customer data.

**Risk scenario:**

> Because some remote access accounts lack adequate protection and privileged permissions have not been reviewed promptly, an adversary could use leaked credentials to enter the internal network, compromise CRM administrative access, and steal customer data, impacting privacy, incident response obligations, and customer trust.

**Follow-up assessment questions:**

- How many remote access and privileged accounts lie within scope?
- Is MFA enabled and verified effective across all accounts?
- Are there anomalous logins or signs of credential exposure?
- Does the CRM enforce segmentation, monitoring, and export limits?
- What are expected detection and containment times?
- What are the consequences if customer data is accessed or exfiltrated?

Intelligence establishes a grounded scenario; internal telemetry and risk assessment criteria determine specific priority levels.

## 10. Integrating threat intelligence into security operations

### 10.1. SOC and monitoring

The SOC can use intelligence to:

- Enrich alerts with context on IPs, domains, hashes, and campaigns.
- Prioritize alerts based on relevance to critical assets.
- Update detection rules when relevant new TTPs emerge.
- Build hunting queries and sweep for indicators of compromise.
- Feed internal findings back to refine intelligence reporting.

Avoid blindly blocking every incoming IOC. Check confidence, lifespan, context, and blast radius if an indicator turns out to be a false positive.

### 10.2. Vulnerability management

Threat intelligence helps prioritize vulnerabilities based on active exploitation, targeted sectors, and asset exposure. A high-severity vulnerability absent from active systems carries different urgency than one actively exploited on a critical Internet-facing service.

Combine:

- Affected assets and software versions.
- Internet exposure or required access level.
- Evidence of active exploitation in the wild.
- Impact if exploited.
- Temporary mitigations and available patches.

### 10.3. Incident response

During incident investigations, intelligence clarifies likely tooling, techniques, infrastructure, and behaviors. Responders must validate hypotheses against internal artifacts, preserve evidence, and avoid drawing conclusions beyond observed proof.

Campaign context helps widen investigation scope, locate related artifacts across other hosts, and assess whether data was accessed or exfiltrated.

### 10.4. Asset management and architecture

When intelligence flags techniques targeting a specific technology or architectural pattern, owners can audit asset catalogs, versions, configurations, and dependencies. Results identify systems needing inspection or architectural hardening.

### 10.5. Risk governance and GRC

The GRC function can use intelligence to:

- Update the risk register and scenarios.
- Reassess likelihood when the threat landscape shifts.
- Escalate emerging risks or risks exceeding appetite.
- Propose investment priorities and treatment options.
- Track decisions and residual risk.
- Brief trends to leadership and risk committees.

## 11. Sharing intelligence and protecting information

Sharing intelligence helps organizations detect broader threats, yet can introduce privacy, trade secret, investigative, and contractual risks.

Before sharing, confirm:

- Intended recipients and authorized use.
- Classification level and distribution restrictions.
- Which details must be anonymized or stripped.
- Whether personal data, customer info, or active investigation secrets are present.
- Whether sharing is permitted under contracts and regulations.
- Whether recipients may redistribute further.
- How inaccurate or expired information will be updated or retracted.

### TLP — Traffic Light Protocol

TLP is a convention for marking information sharing boundaries. Organizations may apply the current FIRST TLP specification to guide distribution:

- **TLP:RED:** restricted to designated recipients only; no further sharing.
- **TLP:AMBER+STRICT:** restricted within the recipient organization.
- **TLP:AMBER:** limited sharing on a need-to-know basis under protocol conditions.
- **TLP:GREEN:** shareable within the relevant community, not publicly posted.
- **TLP:CLEAR:** may be distributed publicly per convention rules.

TLP does not supersede internal information classification, contractual clauses, or legal obligations. Recipients must honor both TLP markings and any other restrictions governing the data.

### Responsible sharing

A shared advisory should include:

- Event summary and rationale for sharing.
- Source, timestamps, and confidence level.
- Relevant TTPs or IOCs.
- Scope, severity, and recommended actions.
- Distribution markings and terms of use.
- Point of contact for verification or updates.

Do not share sensitive data beyond what is strictly necessary. When notifying partners or regulators, follow organizationally approved channels and procedures.

## 12. Exchange formats and standards

For automated exchange, organizations can adopt established formats and standards:

- **STIX (Structured Threat Information Expression):** structured schema representing threat data via objects such as indicators, malware, threat actors, campaigns, relationships, and reports.
- **TAXII (Trusted Automated Exchange of Intelligence Information):** protocol supporting automated exchange of threat intelligence across systems.
- **MISP:** open platform for sharing, storing, and collaborating on threat intelligence events and indicators.
- **CSV or JSON:** lightweight structured formats, provided field dictionaries, versioning, and validation rules are defined.

Standardization aids integration yet does not guarantee data accuracy. Verify provenance, timestamps, confidence, object relationships, and sharing rights before ingesting automated feeds.

## 13. Threat intelligence program governance

A threat intelligence program requires objectives, owners, processes, resources, and value measurement.

### 13.1. Roles and responsibilities

| Role | Responsibilities |
| --- | --- |
| CISO or security leadership | Sets direction, priorities, and how intelligence is used across the security program |
| Threat intelligence analyst | Collects, verifies, analyzes, authors reports, and assigns confidence ratings |
| SOC | Uses intelligence to enrich alerts, detect threats, and prioritize triage |
| Incident response | Correlates intelligence with incident evidence and updates detections |
| Threat hunter | Translates TTPs and hypotheses into active environmental hunts |
| Vulnerability management | Combines exploit intel with assets and weaknesses to prioritize patching |
| Asset / service owners | Confirm relevance, exposure, and actions within their scope |
| GRC / risk management | Links intelligence to scenarios, risk assessments, appetite, and reporting |
| Legal / compliance / privacy | Advises on collection, storage, and sharing constraints |
| Internal audit | Independently assesses program controls and evidence within audit scope |

Small teams may combine roles, yet accountability for analysis, action decisions, and effectiveness tracking must remain distinct.

### 13.2. Policies and procedures

Program governance should define:

- Objectives, scope, and consumers of intelligence.
- Intelligence requirements and prioritization mechanism.
- Approved sources and source evaluation rules.
- Data collection, storage, processing, and protection.
- Analytical methodology, confidence scales, and assumption tracking.
- Dissemination, classification, and external sharing.
- Integration with SOC, IR, vulnerability management, and GRC.
- Feedback, metrics, and continuous improvement.
- Intelligence vendor management and service quality.

### 13.3. Managing intelligence vendors

When procuring services, evaluate coverage, methodology, data sources, update latency, accuracy, integration options, usage rights, support, and cost. Contracts should specify SLAs, sharing rights, data handling, change notifications, and termination terms.

Do not judge vendors purely by raw IOC volume. Large volumes of irrelevant or stale indicators raise noise and operational triage cost.

## 14. Measuring threat intelligence effectiveness

Metrics should reflect whether intelligence helps the organization make better decisions and reduce exposure window or severity. Illustrative metrics:

| Objective | Suggested metric | Meaning |
| --- | --- | --- |
| Demand fulfillment | Percentage of intelligence requirements answered on schedule | Evaluates responsiveness to stakeholders |
| Relevance | Percentage of reports confirmed relevant to assets/sector by owners | Tracks alignment of sources and scope |
| IOC quality | Percentage of IOCs valid and verified upon integration | Reduces noise from stale indicators |
| Detection impact | Number of rules or queries improved based on relevant TTPs | Measures conversion of intel into capability |
| Response support | Time to establish context and relevant techniques during investigations | Tracks operational value in IR |
| Vulnerability management | Percentage of exposed assets reviewed upon active-exploit advisories | Measures use of intel for prioritization |
| Risk governance | Number of risk scenarios updated or actions triggered from intel | Links intelligence to GRC decisions |
| Source quality | Percentage of sources evaluated, current, and traceable | Tracks source governance |
| Feedback | Percentage of reports receiving feedback and follow-up actions | Measures feedback loop health |

Avoid counting only reports, IOCs, or alerts generated. Each metric needs a definition, scope, data source, owner, cadence, and target. Assess both quality and decision impact.

## 15. Evidence for governance and audit

Organizations should retain records showing intelligence is collected, analyzed, applied, and shared under governance:

- List of intelligence requirements and priorities.
- Source catalog, reliability evaluations, and terms of use.
- Collection logs, timestamps, methods, and scope.
- Analysis reports distinguishing facts, inferences, assumptions, and confidence.
- IOC/TTP lists with source, timestamp, and expiration.
- Evidence of cross-referencing against internal assets, tech, and services.
- Records translating intelligence into risk scenarios.
- Decisions updating controls, patch priorities, or response actions.
- Distribution logs, TLP markings, and sharing approvals.
- Consumer feedback and action outcomes.
- Quality reports, metrics, and vendor evaluations.
- Update, retraction, or expiration history for IOCs.

Records require an owner, version, timestamp, and access controls. An IOC pushed into a firewall must trace back to its source and justification; once expired, a review and removal mechanism prevents disruption to legitimate services.

## 16. Practical scenario: assessing a campaign targeting the services sector

A reputable intelligence source publishes a phishing campaign targeting service-sector companies. Attackers spoof document-sharing alerts, harvest credentials, and abuse valid accounts to access email and file repositories.

**Step 1 — Define requirement.** The CISO requests an assessment of campaign relevance, exposed assets, and required actions within 48 hours.

**Step 2 — Collect.** Analysts pull the source report, IOCs, TTPs, and targeting info alongside internal inventories of email gateways, collaboration platforms, accounts, and data stores.

**Step 3 — Process.** IOCs are normalized, deduplicated, timestamped, and attributed. Techniques map to ATT&CK; actor claims carry separate confidence tags.

**Step 4 — Analyze relevance.** The organization confirms it uses the targeted collaboration platform and has user groups regularly receiving external files. Some accounts have not completed strong MFA enforcement.

**Step 5 — Translate into risk scenario.** Because users can be tricked into submitting credentials and certain accounts lack full protection, an adversary could hijack collaboration accounts, read sensitive files, and send follow-on phishing emails, resulting in information disclosure and fraud.

**Step 6 — Act.** SOC checks logins and IOCs; IAM audits MFA coverage and active sessions; email security tightens detection; data owners verify sharing scopes; GRC updates risk scenarios and owners.

**Step 7 — Track.** Hunting outputs, affected accounts, detections, and actions are logged. If compromise indicators appear, incident response activates. Even if clean, inspection evidence is retained and risk status updated.

**Step 8 — Provide feedback.** Analysts log which techniques applied, which IOCs proved irrelevant, which sources helped, and which questions require ongoing tracking.

The case demonstrates that intelligence does not prove the organization is currently breached. It supplies a grounded hypothesis to test assets and controls, allowing decisions based on internal evidence.

## 17. Common mistakes

- **Equating IOCs with threat intelligence.** A bare list of IPs or hashes without context and action does not constitute useful analysis.
- **Ingesting too many sources.** High volume untied to questions and assets overwhelms analysts.
- **Not defining consumers.** Reports lacking an intended decision rarely drive action.
- **Blindly trusting one source.** Sources can be wrong, outdated, or biased; verify and cross-check.
- **Confusing source reliability with conclusion confidence.** A good source does not guarantee every inference is accurate.
- **Premature actor attribution.** Shared tools or techniques do not prove the same actor is responsible.
- **Using expired IOCs.** Blocking stale indicators can disrupt legitimate services or miss rotated adversary infrastructure.
- **Focusing solely on technical indicators.** TTPs and behaviors typically endure longer than isolated IOCs.
- **Failing to cross-reference internal assets.** Threats may not apply to technologies the organization operates.
- **Failing to translate intelligence into risk scenarios.** Information stays detached from assets, consequences, owners, and controls.
- **Automating without validation.** False or low-confidence IOCs can trigger unintended outages.
- **Oversharing restricted details.** Reports may contain personal data, investigative secrets, or contractually restricted information.
- **Skipping feedback collection.** Analysts remain blind to whether intelligence was used or effective.

## 18. Threat intelligence program self-check

When evaluating how an organization uses threat intelligence, ask:

1. Does intelligence start from defined requirements and concrete decisions?
2. Are consumers, asset scopes, and deadlines clearly specified?
3. Are sources evaluated for provenance, methodology, currency, and usage rights?
4. Is data normalized, deduplicated, and tagged with source and timestamps?
5. Do reports separate facts, inferences, assumptions, and confidence levels?
6. Do IOCs carry context, lifespan, and validation rules before automated blocking?
7. Are TTPs mapped and converted into control checks or hunting hypotheses?
8. Is intelligence cross-checked against internal asset and technology inventories?
9. Are outputs converted into risk scenarios and assigned to owners?
10. Are sharing, classification, and information protection processes in place?
11. Is feedback collected on actions taken and intelligence effectiveness?
12. Does evidence enable traceability across sources, analysis, decisions, and outcomes?

Where answers are unclear, address gaps in requirements, sources, analytical capacity, sharing authority, or execution ownership before scaling the program.

## Conclusion

Threat intelligence transforms raw data on actors, campaigns, techniques, and indicators into contextual insight supporting decisions. An effective program starts with clear requirements, selects suitable sources, processes and verifies data, evaluates relevance, disseminates to the right audiences, and gathers feedback.

Within risk identification, intelligence must be matched against organizational assets, technologies, data, weaknesses, and controls to build evaluable scenarios. When sources, confidence, assumptions, actions, and evidence are clearly documented, the organization can prioritize responses in context, update residual risk, and substantiate decisions to leadership and auditors.
