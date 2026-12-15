# Collaborating Across Security, Legal, and Product Teams

> **Chapter:** Security and Privacy  
> **Module Scope:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the personal data lifecycle, from defining purpose, data minimization, transparent notice, and fulfilling data subject rights to *Privacy by Design*, sharing controls, retention, deletion, and privacy impact assessments.  
> **Audience:** Product Managers, Business Analysts, Security Engineers, Software/Data Engineers, Legal, Privacy Specialists, QA, and Operations Managers.

## 1. Why Is Collaboration a Prerequisite for Protecting Privacy?

A feature can be **technically secure** yet still violate privacy if it collects excessive data, uses data outside its stated purpose, or shares it with inappropriate parties. Conversely, a design with a valid purpose and clear notice that exposes its database due to misconfigured permissions fails to protect individuals as well. Thus, no single team holds enough information and decision authority to solve the entire problem alone.

Three primary perspectives complement one another:

- **Product:** What need does the feature serve, which data is genuinely needed, what are users informed of and able to control, and how do design changes affect product value?
- **Legal / Privacy:** What processing basis and obligations apply under governing rules, are notices and subject rights appropriate, and is an impact assessment or third-party condition required?
- **Security:** How could data be accessed, leaked, altered, lost, or misused without authorization, which technical and operational measures are needed, and can they be tested and monitored?

Engineering/Data, QA, Operations, Customer Support, and Data Governance leads participate to turn decisions from those three groups into a system that can run, be verified, and be maintained. Depending on the organization, the privacy lead may sit within Legal, Compliance, Risk Management, or operate as an independent role.

**Learning objectives:** After this lesson, you will be able to divide questions and decision rights across teams; build a responsibility matrix for a data flow; coordinate pre-launch reviews; resolve disagreements using evidence; and design post-launch operational collaboration.

## 2. Distinguishing Data Security and Privacy

| Perspective | Information Security / Security | Privacy Protection / Privacy |
| --- | --- | --- |
| **Core question** | Who or what could cause data to be exposed, corrupted, lost, or accessed without authorization? | Should we collect, use, combine, share, and retain this data for this purpose? What rights and expectations do individuals have? |
| **Primary concern** | Information assets and systems, regardless of whether personal data is involved | Processing of personal data and its impact on individuals |
| **Common measures** | Authentication, access control, encryption, secret management, security logs, incident detection, backups | Purpose limitation, data minimization, notice, appropriate choices, subject rights, retention limits, impact assessments |
| **Testing question** | Can an unauthorized user read this field? | Does this field need to be collected, and is it used strictly for the defined purpose? |
| **Risks to watch** | Unauthorized access, ransomware, data exposure, data corruption, disruption | Excessive tracking, re-identification, unexpected processing, discrimination, opacity, difficulty exercising rights |

**Example:** An e-commerce app securely encrypts purchase history and sends it to an ad platform to build interest profiles without assessing purpose, basis, and appropriate notice. Encryption protects data in transit; it does not answer whether sharing and profiling are appropriate.

Security and Privacy share a large overlap: access control, minimizing sensitive logs, secure deletion, vendor controls, incident response, and traceability serve both. **Threat modeling** focuses on attack scenarios and system weaknesses; **Privacy Impact Assessment (PIA) / Data Protection Impact Assessment (DPIA)** examines processing activities and risks to affected individuals. Insights from both inform a single decision, yet neither replaces the other.

## 3. Who Is Accountable for Which Decisions?

### 3.1. Product: Defining Need and Processing Boundaries

Product Owners or Product Managers are accountable for explaining the feature and its value, defining specific processing purposes, identifying necessary data, proposing data-minimization options, and shaping the user experience. Product must describe core purposes separately from supplemental purposes such as analytics, personalization, or marketing.

For example, when measuring signup completion rates, Product should ask: "Can we count completions by cohort without sending names, emails, and device IDs to the analytics platform?" Product's proposal serves as input for Legal to assess processing conditions and Security to evaluate controls.

Product must never declare processing "already compliant" merely because a feature is important, nor hand all privacy-UX decisions entirely to Engineering.

### 3.2. Legal and Privacy Leads: Explaining Obligations and Constraints

Legal/Privacy identifies applicable regulatory frameworks by context, assesses processing bases and purpose limits, transparency duties, feasibility of subject rights, sharing and data-transfer conditions, retention limits, roles across organizations, and whether a PIA/DPIA or special approval workflow is required.

This team **should not respond merely with "yes/no."** A useful output is a conditional launch decision: which purposes are under consideration, which data categories are in scope, what UI or contract changes are required, which points remain unverified, who is accountable, and when re-review is needed.

Actual approval authority must follow organizational governance. Dedicated data protection roles under certain legal regimes may carry independent statutory duties; an internal coordination matrix does not alter those legal obligations.

### 3.3. Security: Reducing Technical Risk and Providing Verifiable Evidence

Security analyzes attack surfaces, trust flows, and access paths; specifies protection requirements commensurate with sensitivity and processing scope; and tracks configurations, vendors, incidents, and test evidence. Core questions include: who can read data, does data enter logs/telemetry, how is bulk access restricted, can deletion be verified, and can anomalous access be detected?

Security can recommend encryption, privilege separation, data masking, export restrictions, key management, and monitoring. Those controls **do not by themselves turn an inappropriate processing purpose into an appropriate one**.

### 3.4. Engineering, Data, QA, and Operations: Executing Decisions Accurately

Engineering and Data Engineering validate feasibility, map real data flows, and design APIs, data stores, expiration limits, and third-party integrations. QA writes tests proving privacy requirements work. Operations/SRE manage configurations, logs, backups, recovery workflows, and scheduled deletion jobs. Customer Support operates intake channels, routes requests, and communicates with individuals under approved procedures.

In smaller organizations, one person may hold multiple roles. Even then, **decisions on purpose, obligation interpretation, and technical verification must still be identified distinctly** to avoid gaps.

## 4. Sample RACI Matrix and Decision Authority

RACI stands for **R – Responsible** (executes the work), **A – Accountable** (ultimately accountable for the deliverable), **C – Consulted**, and **I – Informed**. The table below illustrates an organization with four groups: P = Product, L = Legal/Privacy, S = Security, E = Engineering/Data. Each row has one **A** to clarify internal coordination; this does not mean any group can override law or organizational approval policies.

| Deliverable / Decision | P | L | S | E | Required Output |
| --- | :---: | :---: | :---: | :---: | --- |
| Define feature, purpose, and minimal data | **A/R** | C | C | C | Purpose doc, data fields, and alternatives |
| Assess processing basis, notice, and legal conditions | R | **A/R** | C | I | Conditional conclusion, obligations, and unverified items |
| Assess info-security risk, design controls | C | C | **A/R** | R | Threat model, security requirements, test plan |
| Map data flows and inventory storage locations | C | C | C | **A/R** | Data flow map verified against live systems |
| Coordinate privacy impact assessment when needed | R | **A/R** | C | C | PIA/DPIA record, mitigations, and decision |
| Design choices and notices in the UI | **A/R** | C | I | R | Reviewed UX, clear acceptance criteria |
| Implement access control, retention, deletion, and monitoring | C | C | R | **A/R** | Code/configuration and test evidence |
| Assess processing/sharing conditions with vendors | R | **A/R** | C | C | Sharing scope, required contracts/conditions |
| Coordinate feature launch decision | **A/R** | C | C | R | Release checklist, conditions satisfied |
| Technical response during a security incident | I | C | **A/R** | R | Incident record, scope, containment, and evidence |
| Assess incident notification duties and content | C | **A/R** | R | C | Notification conclusion, approver, evidence |

**How to use:** Tailor RACI to your actual structure and delegated authorities. A single project may also involve Procurement, Vendor Management, Data Governance, DPO, HR, or Customer Support. When a decision carries legal consequences or high risk beyond project-team authority, escalate to the appropriate approval level per organizational policy. An **A** in the table never removes independent responsibilities or roles prescribed by law.

### Rules for Resolving Disagreements

When Product wants to collect more data, Legal has not yet confirmed a basis, and Security believes technical controls can be deployed safely:

1. Record it as **a specific decision item**, including purpose, data, user impact, expected benefit, and assumptions.
2. Each team presents domain evidence while clearly flagging missing information.
3. Propose scope-reduction alternatives: drop fields, use aggregates, restrict recipients, change measurement method, or disable optional tracking.
4. Lock mandatory conditions and the approver; unmet blockers must block launch or escalate per organizational governance.
5. Record the conclusion with date, accountable owner, reference docs, and **re-evaluation triggers**. Never use "Security approved" as a substitute for conclusions on purpose or processing basis.

## 5. Collaboration Workflow from Proposal to Operations

```mermaid
flowchart TD
    A["Product describes purpose<br/>and proposed data"] --> B["Engineering maps data flows<br/>and integrations"]
    B --> C["Legal/Privacy reviews<br/>obligations and risks"]
    B --> D["Security assesses<br/>threats and controls"]
    C --> E["Jointly select<br/>Privacy by Design option"]
    D --> E
    E --> F{"Launch conditions<br/>met?"}
    F -->|"No"| G["Revise design / resolve open items<br/>or escalate decision"]
    G --> E
    F -->|"Yes"| H["QA tests; Product coordinates<br/>launch decision"]
    H --> I["Monitor operations, subject rights,<br/>retention, incidents, changes"]
    I -->|"Purpose / flow changes"| A
```

This workflow does not mean every feature needs a massive committee. Review rigor should be **proportionate to data type, scale, and risk**, without skipping purpose definition and data lifecycle planning.

### Stage 1 — Intake Changes and Triage Review Depth

Product creates a shared request (*privacy intake*) as early as writing the feature brief. Minimum details include feature goal, user groups, proposed personal data, data sources, recipients, system locations, storage, deletion methods, changes to notices/subject rights, and launch timeline.

Signals that should trigger deeper review: adding new data categories or purposes; processing contextually sensitive data; behavioral tracking, profiling, or decisions with significant effects; data of children or vulnerable people; sharing with new vendors; cross-border transfers; sharp scale increases; retention changes; or adding data-collecting AI/SDKs. Whether a DPIA or special procedure is mandatory must be verified by Legal/Privacy under applicable rules.

### Stage 2 — Map How Data Actually Moves

Engineering/Data confirm the flow **collect → transmit → process → store → share → copy → access → retain → delete**. Account for browser/mobile SDKs, APIs, queues, analytics stores, logs, caches, export files, staging environments, backups, and vendors. Product confirms which purpose each flow serves; Legal/Privacy checks obligations; and Security identifies trust boundaries, access permissions, and monitoring.

Specifically distinguish **the party determining purposes and means of processing** from **the party processing under instructions** under applicable law. Those roles cannot be inferred solely from labels like "partner" or "vendor."

### Stage 3 — Lock Principles and Controls into Design

Product proposes collection minimization and transparent UX; Legal/Privacy defines conditions for purpose, notices, and individual rights; Security and Engineering define access limits, protection at rest and in transit, environment isolation, log management, deletion mechanisms, and third-party controls.

Every decision must translate into **testable acceptance criteria**. "Comply with privacy" is too vague; "analytics events contain no email or phone number; optional behavior events fire only after applicable processing conditions are met" is verifiable.

### Stage 4 — Verify Evidence Before Launch

QA, Engineering, and Security test both happy paths and edge cases: improper access permissions, log events containing banned fields, disabling supplemental collection, deletion failure retries, data export permissions, and out-of-scope recipients. Product checks UX and notices. Legal/Privacy confirms unresolved legal conditions have been settled or escalated per process.

A good launch checklist records **evidence**, not merely "reviewed" checkmarks. Examples: link to the final data flow doc, test cases and outcomes, applicable notice copy, vendor conditions, verified purposes/bases, and decisions on open items.

### Stage 5 — Operations and Re-Evaluation

Post-launch, monitor authorization bugs, data access, deletion schedules, subject requests, third-party changes, SDK updates, and user complaints. Whenever data shifts to a new purpose or the feature changes, return to intake. Privacy is **ongoing work**, not a one-time certificate.

## 6. Practical Scenario: Adding a Behavioral Analytics SDK

A product team wants to learn where users drop off in the account-opening flow. The SDK vendor proposes auto-capturing IPs, device IDs, timestamps, page URLs, and interaction sequences; the SDK may send data to vendor infrastructure outside the current system. The product goal is improving completion rates.

### 6.1. First Review Session: What Must Each Group Do?

| Group | Questions to Resolve | Desired Option or Evidence |
| --- | --- | --- |
| **Product** | Which steps need measurement? Must events link to individuals? | Step-level metrics, preferring aggregated events without identifiers |
| **Engineering / Data** | What does the SDK capture by default? Can fields be disabled, proxied, or measured server-side? | Data flow, inspected sample payloads, destination list |
| **Legal / Privacy** | Is measurement defined as a distinct purpose? What are the basis, notice, and choice mechanics under applicable rules? | List of conditions to complete; PIA/DPIA conclusion if relevant |
| **Security** | What risks exist in SDK keys, receiving domains, dashboard permissions, exfiltration, and data protection? | Threat model, vendor review, least-privilege policy |
| **QA / Operations** | Can we prove only permitted events are sent? Who monitors after SDK updates? | Network payload tests and plan to detect unexpected data |

**Initial design needing revision:** sending both user emails and device IDs via the SDK so analytics can segment signup funnels. Those identifiers may exceed what is needed to measure completion rates and increase individual trackability.

**Option under consideration:** capture "started," "step_passed," and "completed" events using short-lived session IDs if needed for funnel analysis, omit email/name/phone from payloads, consider aggregated data, and cap retention and viewing rights. If purpose and applicable rules require prior conditions before collection, enable processing only after those conditions are satisfied. The team must verify actual vendor configuration and policies rather than relying blindly on SDK marketing claims.

```mermaid
flowchart LR
    U["User"] --> F["Signup UI"]
    F --> A["Business API<br/>data needed for account"]
    A --> DB[("Account Store")]
    F --> M["Measurement Events<br/>reduced identifiability"]
    M --> AG["Metrics Store<br/>restricted access"]
    AG --> R["Step Funnel Report"]
```

The diagram is a **sample design pattern** and does not imply every system may collect client-side events by default. Evaluate whether session info or event combinations can still identify a person; if so, continue applying appropriate personal data protections.

### 6.2. Conditional Decision and Acceptance Criteria

A decision record might state:

> *Proposed purpose:* Measure drop-off rate per signup step to optimize the flow.  
> *Design limits:* Do not send email, full name, phone number, auth tokens, or form contents to the analytics platform; use only approved fields.  
> *Pre-launch conditions:* Legal/Privacy completes review of purpose, basis, and notice under applicable rules; Security verifies destinations, required contracts/controls, and access permissions; Engineering/QA provides inspected payload test logs; Product confirms UI choices if needed.  
> *Open items:* Verify vendor data retention/deletion mechanisms, whether SDK updates can auto-add fields, and whether a DPIA is required.  
> *Decision:* Launch only once mandatory conditions are resolved and approved by authorized owners per internal procedure.

Key test cases:

1. Register using test data; inspect all network requests, payloads, and logs to ensure no prohibited fields leak.
2. Test state branches, configs, and appropriate choices; when conditions are unmet, restricted events must not fire.
3. Sign in with an employee account lacking analytics permissions; verify detailed data cannot be viewed or exported.
4. Test access/deletion request workflows within applicable scope; identify where data was copied and vendor support capability.
5. Verify whether SDK config/version changes introduce new fields; place a release gate blocking unapproved changes.

### 6.3. When Timeline Disagreements Arise

Product wants to ship this week; Legal/Privacy lacks information on the vendor's data transfers; Security verified the SDK has no critical vulnerabilities. The sound conclusion is **resolving the missing information or using an alternative measurement approach that meets conditions**, and only then deciding to ship. Vulnerability scan results do not replace verifying destination flows and data-sharing conditions.

## 7. Collaborating in Common Operational Scenarios

### 7.1. Receiving Data Subject Requests

When a person requests to view, correct, restrict processing of, or delete data, clear intake ownership is needed. Support/Product coordinates communication and status; Legal/Privacy clarifies rights, exceptions, and deadlines under applicable rules; Engineering locates records across all systems and executes actions; Security governs proportional identity verification, access controls, and preventing disclosure to the wrong person. Proving completion must balance with **minimizing retained proof records**.

```mermaid
sequenceDiagram
    participant C as Requester
    participant P as Support/Product
    participant L as Legal/Privacy
    participant E as Engineering
    participant S as Security
    C->>P: Submit data-related request
    P->>S: Determine proportional identity verification
    P->>L: Confirm scope and fulfillment conditions
    L-->>P: Guidance on rights, exceptions, deadlines
    P->>E: Dispatch verified, eligible request
    E-->>P: Outcomes across primary, secondary, recipients
    P-->>C: Respond per applicable process
```

Do not demand excessive additional identifying data when an appropriate verification method already exists. Do not promise every deletion request will be granted unconditionally; some data may require retention under valid obligations, with scope and reasons explained.

### 7.2. Retention, Deletion, and Data Recovery

Product confirms when the business need ends; Legal/Privacy defines retention conditions, obligations, and exceptions; Engineering builds expiration jobs and deletion across databases and secondary systems; Security checks operational permissions, audit trails, backups, and prevents accidental restoration of deleted data. Relevant vendors need a channel to receive deletion instructions and provide confirmation where appropriate.

For example, event registration data whose purpose has ended still sits in CSV files downloaded by staff. Deleting the main table alone is insufficient. Teams must check export destinations, download permissions, retention limits, and cleanup capabilities across real storage locations. Retention periods have no universal number across organizations: purpose, basis, and start triggers must be justified and tested in deployment.

### 7.3. Sharing Data with Partners and Vendors

Product explains why the partner is needed and which data must be sent. Legal/Privacy evaluates party roles, usage scope, notices, contracts, and regulatory transfer conditions. Security reviews access controls, encryption, monitoring, incident commitments, and administrative privileges. Engineering proves the live outbound flow, API field limits, and mechanisms to halt sharing/delete upon contract end.

Never equate "third party holds a security certificate" with "permitted to receive all data." Simultaneously verify **purpose – necessity – processing conditions – controls – end-of-lifecycle capability**.

### 7.4. Incidents Potentially Affecting Personal Data

Coordinating when an alert flags an employee account abnormally exporting a customer list:

| Lead | Immediate Action Upon Alert | Evidence to Preserve |
| --- | --- | --- |
| Security / Incident Response | Contain scope, preserve controlled evidence, identify access type and affected data | Access traces, timeline, scope, and containment outcomes |
| Engineering / Operations | Block access path, fix bug, verify record counts and affected systems, support safe recovery | Change IDs, operational logs, permission-controlled verification data |
| Legal / Privacy | Assess whether event requires notification, to which authorities/individuals, deadlines, and content per applicable rules | Legal assessment, decisions, accountable approver, timestamps |
| Product / Customer Support | Prepare appropriate user communications, manage feature impact, and handle post-incident inquiries | Approved messaging, support channels, handled responses |

**A shared timeline and a single incident record** prevent teams from relying on conflicting numbers. Security prioritizes containment and investigation; Legal/Privacy does not wait until systems are "100% stable" to begin assessing obligations; Product sends external notices only under proper authorization and verified facts. Notification deadlines must be checked against applicable regulations rather than assuming one universal hour threshold for all incidents.

## 8. Ready-to-Use Project Collaboration Templates

### 8.1. Privacy Intake Template

```yaml
feature: "Signup completion rate analytics"
product_owner: "<owner>"
purpose: "Measure completion counts per step"
affected_people: ["Users creating accounts"]
personal_data: ["Session ID if any", "Step-level events"]
necessary_fields: ["Step ID", "Event type", "Timestamp"]
data_sources: ["Signup UI"]
data_recipients: ["Internal analytics store or reviewed vendor"]
storage_and_access: "<location, permissions, controls>"
retention_and_deletion: "<conditions, approved duration, deletion locations>"
user_notice_and_rights: "<notice, request channel, choices if needed>"
third_parties_or_transfers: "<vendor, processing region, items to verify>"
privacy_review: "<owner, assessments required>"
security_review: "<owner, risks and controls>"
decision: "<approved_with_conditions | rework | deferred>"
open_items: ["<item to verify, owner, due date>"]
```

This template is strictly an information-capture structure; every field must be populated from the real system. Never put real personal data or system secrets into training materials.

### 8.2. Decision Log Template

| Field | What to Record |
| --- | --- |
| **Decision ID / date** | Change ID, timestamp, and document version |
| **Issue** | What decision is blocked, root cause, and impact of delay |
| **Options** | Approaches considered, including whether no-collection or reduced-data options were evaluated |
| **Three-perspective analysis** | Product: value/UX; Legal: conditions; Security: risks/controls |
| **Decision and authority** | Selected option, mandatory conditions, authorized approver |
| **Evidence** | Data flow, impact assessment if needed, test report, contracts, notices |
| **Residual risk** | Risks to individuals and mitigations; owner |
| **When to re-evaluate** | Changes in purpose, data types, vendors, scale, configs, or applicable law |

The decision log must be concise enough for teams to update regularly and clear enough for a newcomer to understand why the system processes data as it does today.

### 8.3. Pre-Launch Checklist

- [ ] Processing purposes are specifically described and each data field has been challenged on necessity.
- [ ] A data map verified by Engineering exists, covering logs, caches, copies, and third parties.
- [ ] Legal/Privacy has reviewed basis, notices, subject rights, and PIA/DPIA needs by context.
- [ ] Security has identified risk scenarios, permissions, safeguards, and test evidence.
- [ ] Sharing/transfer conditions and vendor usage limits have been addressed.
- [ ] Retention limits, deletion mechanisms, and exceptions have owners and are tested across relevant systems.
- [ ] QA has verified live behavior: what data is transmitted, who can read it, and how individual requests work.
- [ ] Open items have clear owners, due dates, and decision authority.
- [ ] Post-launch owners know what to monitor and when to trigger re-review on system changes.

## 9. Designing Effective Cross-Team Working Cadences

### Aligning on a Collaboration Rhythm

A pragmatic workflow can include: **15–30 minute intake** at requirement kickoff; parallel specialist reviews for identified issues; a brief decision sync with authorized leads if disagreements remain; evidence verification at the release gate; and periodic reviews triggered by data, vendor, or incident changes. Durations are operational examples, not mandatory SLAs.

Instead of passing around disconnected documents, maintain **one unified source of truth**: purpose, flow diagram, Legal/Privacy conditions, Security requirements, QA criteria, residual risks, and decisions. Every comment must have an owner and drive a concrete action. When one group changes an assumption, update the shared record and notify affected teams.

### Choosing Metrics That Reflect Real Effectiveness

| Trackable Metric | Meaning | Interpretation Warning |
| --- | --- | --- |
| Share of data changes completing intake before design | Early detection, less late rework | Do not encourage rubber-stamp form-filling just to hit targets |
| Share of privacy/security conditions with pre-launch evidence | Ability to turn requirements into controls | Quality of evidence matters more than checkbox counts |
| Open-item resolution time and overdue open items | Collaboration efficiency and clear ownership | Never force-close unresolved risks |
| Expiration/deletion job success rate, errors, and recovery time | Lifecycle execution capability | Check secondary systems and vendors too |
| Share of subject requests resolved within conditions/deadlines | Data rights operational capability | Deadlines and exceptions depend on applicable rules |
| Count of SDK/partner changes re-reviewed | Governance over emerging changes | Many reviews may reflect strong control, not always a bad sign |

Metrics only reveal trends and bottlenecks. An organization cannot prove compliance solely through high checklist completion rates.

## 10. Common Collaboration Pitfalls and Fixes

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Bringing in Legal and Security right before launch day | Hard to alter design after engineering investment | Intake at requirement drafting and review proportionately to risk |
| Product states purpose broadly as "improve experience" | Cannot verify data necessity or prevent repurposing | Write purposes tied to concrete features, data, and outcomes |
| Security reviews only third-party vulnerabilities | Misses whether sharing data is appropriate at all | Combine purpose/basis review, vendor review, flows, and safeguards |
| Legal forwards raw statutory text without implementation conditions | Engineering doesn't know what code or tests to write | Translate obligations into behaviors, acceptance criteria, and owned conditions |
| Engineering relies on outdated diagrams | Misses logs, SDKs, CSV exports, and new vendors | Inspect live data flows and real payloads on changes |
| Verbal approvals with no decision log | Unclear accountability and when to re-assess | Record conclusions, conditions, evidence, owners, and re-review triggers |
| Treating account deletion as deleting all data | Copies linger in logs, caches, reports, and backups | Design lifecycle and test across every storage location |
| Each team sends separate incident updates | Conflicting info, slow decisions, and potential harm to individuals | Shared incident record, authorized leads, and verified messaging |

## 11. Group Exercise: Resolving a Conflicting Change

**Context:** An online learning app wants to recommend relevant content to learners. Product proposes retaining 24 months of lesson-view history and sending per-user events to a new analytics vendor. Legal/Privacy has not yet established the basis for personalization or data-transfer rules; Security discovers the vendor allows shared admin accounts; Engineering notes recommendations can be computed from shorter history inside internal systems.

Split into four roles: Product, Legal/Privacy, Security, and Engineering/QA. Complete in sequence:

1. **Define purpose:** Write at most two sentences stating feature value, processing purpose, and affected groups; separate personalization from mandatory learning operations.
2. **Minimize data:** Propose at least two options, including one that shares no individual-level data with the vendor; state pros and cons.
3. **Controls and obligations:** List conditions Legal/Privacy must verify and three Security controls to validate, including eliminating shared accounts.
4. **RACI and evidence:** Assign owners for purpose, basis, flow design, implementation, testing, and launch decision. Give each item one verifiable output.
5. **Decision:** Choose *revise design*, *defer for additional conditions*, or *launch once evidence suffices*. Write a brief decision log including risks to learners, decision authority, and re-review trigger.

**Evaluation hints:** A strong option proves personalization needs without defaulting to 24-month retention or transferring full history; resolves admin access controls; avoids asserting compliance prematurely before verification; and includes test paths, retention, deletion, and learner rights handling across the entire flow. No single technical answer fits every organization.

## 12. Self-Check Knowledge Questions

Answer using concrete examples rather than merely repeating terminology:

1. A service encrypts data well yet collects phone numbers unnecessarily. What different questions must Security and Privacy ask?
2. Why must Product own stating the purpose before Legal/Privacy evaluates obligations?
3. When integrating a new SDK, who must clarify transmitted data, contracts, permissions, and payload testing?
4. Does RACI allow a team to bypass legal conditions or organizational authority? Why or why not?
5. If a user requests data deletion while the system has backups and third parties, which leads must coordinate?
6. During a personal data incident, why must notification assessment and technical investigation run in parallel early on?
7. What minimum evidence and conditions should a launch decision with open items include?

**Reference answer guide:** (1) Security inspects access/safeguards, Privacy inspects necessity/purpose; (2) unclear purpose prevents accurate processing assessment; (3) Product, Engineering, Legal/Privacy, Security, and QA each own distinct deliverables; (4) no, RACI allocates internal coordination only; (5) Product/Support, Legal/Privacy, Engineering, Security, and vendors; (6) preserving evidence, scoping, obligations, and messaging require shared facts; (7) purpose, data flow, conditions, tests, decision, approver, residual risks, and re-review triggers.

## 13. Takeaways for Practical Work

Effective collaboration begins with one shared question: **"What purpose does this data serve, how is it processed, and who is affected?"** Product defines needs and user experience; Legal/Privacy defines obligations, conditions, and individual rights; Security defines technical risks and controls; Engineering/QA implements and proves system behavior.

When four streams of information—**purpose, obligations, controls, and evidence**—are documented in one shared record from design through operations, an organization can better govern minimal collection, transparency, subject rights, sharing, retention, deletion, and privacy impact assessments. Decisions should be revisited whenever data, purposes, or operations change; sustaining that collaboration is what turns *Privacy by Design* into reality.
