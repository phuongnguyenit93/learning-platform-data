# Vendor Governance

> **Chapter:** Policy Governance  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — exploring privacy protection across the entire personal data lifecycle, from purpose specification and collection minimization to transparency notices and data subject rights; applying Privacy by Design, sharing management, retention, deletion, and privacy impact assessments.  
> **Audience:** Privacy/Legal, Procurement/Vendor Management, Product, Security, Data Governance, Engineering, Operations, Compliance, Internal Audit, and risk approvers.  
> **Deliverable:** A verifiable vendor governance workflow: recipient catalog, per-activity role assignment, risk tiers, due diligence evidence, contractual and technical controls, monitoring mechanisms, rights-handling paths, and vendor exit plans.

> **Note:** This is educational material on personal data governance, not legal advice. Party responsibilities, processing conditions, cross-border data transfers, retention periods, subject rights, and exceptions must be checked against applicable laws, contracts, and actual operations. Examples use mock organizations, data, and identifiers.

## 1. Why Is Vendor Governance a Privacy Issue?

An online learning platform uses an email delivery service, a behavioral analytics tool, a video hosting service, and an AI vendor to recommend courses. Engineering might verify that connections use HTTPS, admin accounts enforce MFA, and cloud infrastructure holds security certifications.

Yet critical questions remain unanswered:

- **Which vendors receive personal data**, from which sources, and for which purposes?
- Does the analytics tool automatically capture device IDs, lesson URLs, or location details?
- Is the AI provider allowed to use input data to train its own products?
- Does a vendor engage **subprocessors** unknown to the organization?
- If a learner requests data deletion, who sends the instruction, who executes it, and who verifies it?
- When replacing a vendor, where do copies, logs, and backups remain?
- If a partner changes processing countries or data uses, who must re-evaluate?

**Vendor governance** is the set of policies, roles, decisions, contracts, controls, and monitoring activities ensuring that selecting, using, modifying, and terminating external parties follow defined purposes, manage risks, and preserve clear accountability.

It differs from merely “having a vendor list” or “having an NDA.” An organization truly governs vendors only when it can **explain which data goes to whom, why, on what basis, how it is protected, until when it is used, and how compliance with commitments is verified**.

### Learning Outcomes

After this lesson, you can:

1. Distinguish vendor, recipient, processor, subprocessor, and independent controller by actual processing activity.
2. Build a vendor governance policy with owners, scope, and risk tiering rules.
3. Design workflows across pre-contracting, due diligence, approval, operations, reassessment, change, and offboarding.
4. Reconcile purpose, data minimization, subject rights, retention, security, contracts, and data transfers.
5. Maintain auditable evidence dossiers without creating unneeded personal data stores.
6. Handle scenarios involving new subprocessors, incidents, deletion refusals, activity changes, or service termination.

## 2. Distinguishing Concepts and Governance Scope

### 2.1. Not Every Vendor Holds the Same Role Over Data

| Term | Governance Meaning | Example | Questions to Clarify |
| --- | --- | --- | --- |
| **Vendor / supplier** | Organization supplying a product or service | Cloud, email SaaS, logistics, support, AI | Does the service touch personal data? |
| **Recipient** | Party to whom data is disclosed or transferred under applicable law | Shipping carrier receiving delivery details | Which data categories do they get and for what? |
| **Controller** | Determines core purposes and means within applicable law | Enterprise deciding to use learner data to deliver services | Who decides purpose and processing authority? |
| **Processor** | Processes on behalf of controller under corresponding relationship/terms | SaaS sending newsletters per enterprise instructions | What instructions, DPA, and rights support exist? |
| **Subprocessor** | Engaged by processor to perform part of delegated processing | Hosting provider used by email SaaS | Approved, contractually bound, and monitored? |
| **Independent controller** | Holds own purposes and responsibilities for separate processing | Partner with independent duties/activities upon receiving data | Who must notify, handle rights, and retain data? |
| **Joint controllers** | Multiple parties jointly determining elements within joint control under law | Two parties co-designing a data campaign | How are duties and subject contact points split? |

**Roles attach to activities, not permanently to company names.** An email platform may act as a processor when sending instructed emails, yet act separately regarding service-account administration data. A logistics partner is not automatically a processor for every activity simply because it receives API calls.

### 2.2. Three Governance Layers to Separate

**Relationship governance:** who buys the service, active contracts, business owner, cost, SLA, and primary contacts.

**Privacy and legal governance:** roles, purposes, data types, processing conditions, individual rights, sharing, retention, data transfers, termination duties.

**Security and technical governance:** access controls, APIs, encryption, logs, backups, IAM, incident handling, and execution evidence.

All three layers must connect via a **vendor record** and a change workflow. Never let Procurement sign a new contract without Security knowing endpoints, or let Data build pipelines without Privacy knowing data is shared.

## 3. What Must a Vendor Governance Policy Specify?

An organizational policy should clearly define:

| Policy Component | Minimum Content to Specify |
| --- | --- |
| **Objective** | Protect personal data and subject rights when working with external parties |
| **Scope** | New/existing vendors, SaaS, APIs, SDKs, cloud, AI, manual support, subprocessors |
| **Definitions** | Roles, personal data, recipient, subprocessor, processing activity |
| **Principles** | Specific purpose, data minimization, least privilege, accountability |
| **Owners** | Business Owner, Privacy/Legal, Security, Procurement, Data Owner, Vendor Manager |
| **Risk tiering** | Criteria for impact severity and verification depth |
| **Pre-use prerequisites** | Due diligence dossier, approvals, appropriate contracts, data map, configs |
| **Contract requirements** | Roles, scope, instructions, security, incidents, subject rights, retention, return/deletion, subprocessors |
| **Monitoring** | Periodic and event-driven, metrics, deviation handling, audits |
| **Changes** | Review triggers for new fields, SDKs, purposes, locations, subprocessors, models |
| **Exceptions** | Who may accept risk, compensating conditions, expiry, verification |
| **Offboarding** | Access revocation, data transfer/return, deletion, backups, evidence |
| **Evidence retention** | Record types, access controls, separate retention, no raw data copying |

### How Do Policy, Standard, Procedure, and Evidence Differ?

| Layer | Role | Example |
| --- | --- | --- |
| **Policy** | Organization-wide rules and responsibilities | “Personal data must not be transferred to a new vendor prior to proper assessment and approval.” |
| **Standard** | Measurable minimum control requirements | “All outbound data APIs must enforce tenant/recipient binding and an approved field allowlist.” |
| **Procedure / Runbook** | Steps, owners, forms, timelines | Vendor registration flow, DPIA check, escalation |
| **Evidence / Record** | Concrete proof of execution | Data flows, test results, contracts, decisions, vendor confirmations |

**Lesson:** A good policy lacking execution procedures is an untested promise. An encrypted API lacking recipient and purpose policies is also inadequate for privacy governance.

## 4. Core Principles Applicable to Every Vendor

1. **Purpose before sharing:** never pick a tool first and try to justify transmitted data afterward.
2. **Minimization:** transfer only fields, precision, and volume needed for the approved task.
3. **Assign roles accurately:** never slap on a processor label to dodge independent-controller duties.
4. **Control recipients:** know who accesses data, including remote support and subprocessors.
5. **Risk-based assessment:** avoid sending the exact same 200-question sheet to every vendor type.
6. **Protection by design and default:** block SDKs/exports when conditions fail; least privilege; minimal test data.
7. **Rights enforceability:** know how to locate, access, rectify, restrict, delete, or return data within applicable law.
8. **Bounded duration and exit path:** when purpose/contract ends, enforce retention, return/deletion, and copy handling.
9. **Verify reality:** look past brochures, certificates, or ticket statuses.
10. **Periodic re-review:** purposes, data flows, vendors, and laws evolve.
11. **Protect evidence:** audits and vendor registers must not become new PII duplication stores.
12. **Separate decision authority:** Business Owner owns need, Privacy assesses conditions, Security assesses controls, authorized governance decides residual risk.

## 5. Vendor Governance Lifecycle

Governance does not stop once software licenses are purchased.

~~~mermaid
flowchart TD
    A["Business need<br/>and purpose"] --> B["Screen data,<br/>recipients, and risks"]
    B --> C["Due diligence<br/>Privacy + Security + Legal"]
    C --> D{"Approved for<br/>specific scope?"}
    D -->|"Not yet"| E["Redesign, minimize data,<br/>add proof, or reject"]
    E --> C
    D -->|"Yes"| F["Contract / DPA / SLA<br/>and integration controls"]
    F --> G["Deploy to operations<br/>& update vendor register"]
    G --> H["Monitor, reassess,<br/>DSARs, and incidents"]
    H --> I{"Changes or<br/>new risks?"}
    I -->|"Yes"| C
    I -->|"No"| J["Continue under control"]
    J --> H
    H --> K["Offboarding:<br/>return, delete, revoke, verify"]
~~~

| Stage | Exit Question |
| --- | --- |
| 1. Proposal | Which need does the vendor solve; is there a lower-data option? |
| 2. Screening | Involves personal data, sensitive categories, children, or many subjects? |
| 3. Due diligence | Roles, processing locations, subprocessors, security, rights, and incident track record? |
| 4. Decision | Who approves, under what deployment conditions and residual risks? |
| 5. Contracting | Do contracts/DPAs and audit rights match actual operations? |
| 6. Integration | Do fields, purposes, recipients, permissions, logs, SDKs, and APIs match scope? |
| 7. Operations | Any alerts, changes, rights requests, incidents, or newly generated data? |
| 8. Reassessment | Which risks shifted enough to require re-verification? |
| 9. Termination | Which data must be returned/deleted/validly retained, including copies and subprocessors? |

**Never skip early stages merely because a vendor already exists in the company.** A vendor approved for transactional email is not automatically approved for health behavior analytics, geolocation, or AI model training.

## 6. Proposal Step: Define Need Before Supplying Data

Business Owners must state intended outcomes, alternatives, and proposed minimal data. Product/Data Owners together with Privacy/Legal determine subject groups and conditions, while Security evaluates data-flow risks.

### Demand Registration Template

| Attribute | EdTech Example | What Must Be Verified |
| --- | --- | --- |
| Need | Send class schedule notifications | Why not use internal systems or less data? |
| Purpose | Send notifications for enrolled courses | Are ads separated from transactional alerts? |
| Subject groups | Enrolled learners | Are children/guardians/mentioned individuals involved? |
| Data | Email, class ID, language | Are full name, birth date, scores, or address truly needed? |
| Recipient | Email Delivery Service A | Any subprocessors or own-purpose processing? |
| Frequency | Event-triggered per approved flow | Do queues/batches hold data longer than expected? |
| Return values | Delivery status and error codes | Does metadata leak other user IDs automatically? |
| Retention | Per contract and approved schedule | How do logs, bounce lists, and backups persist? |

### Checking Lower-Data Options

An email sender might only need target address and message content. If the tool asks to sync **full learner profiles**, require justification for every field and check selective-sync configs. That a vendor can ingest 50 fields does not mean the organization must send all 50.

### No-Go Condition for Live Testing

If actual recipients, purposes, data rights, or destinations remain unconfirmed, never feed real personal data into sandboxes “just to see how the vendor works.” Use mock data and escalate unclear items to authorized owners.

## 7. Vendor Register: A Single Governance Reference

A useful **vendor catalog** connects business owners, processing activities, and datasets—rather than just listing company names, sales emails, and contract end dates.

### Recommended Record Structure

| Field Group | Attributes | Purpose |
| --- | --- | --- |
| Identity | vendor_id, legal entity name, service, business owner | Trace exact party and contract |
| Role | activity_id, role_by_activity, legal obligations | Avoid confusing processors with independent controllers |
| Purpose | purpose_id, feature, function | Bound use to approved activities |
| Data | data_categories, subject_groups, inventory_refs | Capture personal data scope |
| Flows | source, destination, recipients, access locations | Know how data travels |
| Subprocessors | subprocessor_refs, scope, and terms | Track recipient chain |
| Laws/regulations | jurisdiction_review, cross_border_review_ref | Bind authorized legal assessments |
| Contracts | DPA_ref, contract_ref, term, audit_rights | Know active commitments and limits |
| Security | security_assessment_ref, controls, gaps | Assess safeguards and evidence |
| Lifecycle | retention_ref, deletion_method, offboarding_plan | Ensure controlled exit |
| Subject rights | DSR_channel, scope_support, response_ownership | Prevent missing recipients |
| Incidents | incident_contact, notification_workflow | Maintain contact and escalation paths |
| Monitoring | risk_tier, last_review, next_review, open_actions | Prevent stale reviews |

**Never store raw PII inside the vendor register** when metadata suffices. Links to contracts, reports, and tickets require appropriate access permissions.

### One Partner With Multiple Activities

For example, an email platform handles **transactional alerts**, **newsletters**, and **campaign analytics**. Never use a single flag “Vendor A: approved” for all three. Maintain one shared vendor entry yet separate **activities / purposes / datasets / roles / approvals**; each new activity must undergo its own risk evaluation.

## 8. Risk Tiering and Due Diligence Depth

Risk tiers must reflect **potential impact and actual processing depth**, not contract dollar value or vendor brand recognition.

### Evaluation Factors

| Factor | Examples Raising Risk |
| --- | --- |
| Data | Sensitive data, children, exact identifiers, granular location, transaction history |
| Scale | Large subject volume, cross-source aggregation, continuous updates |
| Functionality | Profiling, automated decisions, continuous tracking, employee monitoring |
| Access depth | Admin rights, production access, decryption keys, bulk exports |
| Sharing | Many subprocessors, automated onward sharing |
| Location | Cross-border processing, multi-country, remote access |
| Purpose creep risk | Vendor claims right to reuse inputs for other products or models |
| Rights enforceability | No way to delete/return data or search records by subject |
| Observability | Missing logs, no reports, refuses outcome verification |
| Lock-in | Hard to replace vendor; outage severely impacts subject rights |

### Illustrative Risk Tiers for Workflow Design

| Illustrative Tier | Relationship Type | Corresponding Review Depth |
| --- | --- | --- |
| **Low** | Vendor touches no personal data or only verified non-identifiable corporate data | Evidenced screening; review on change |
| **Medium** | Processor handling limited contact info, clear scope, narrow rights | Privacy screening, baseline security controls review, proper contract |
| **High** | Large-scale personal data, production access, or multiple subprocessors | Deep diligence, DPA/architecture/audit checks, deletion/DSAR, designated approver |
| **Very High** | Special sensitive data, children, high-impact profiling/AI, complex transfers/sharing | Cross-functional review, impact assessment where needed, mitigation plan, senior approval |

**These tiers are examples**, not statutory scoring scales. Organizations must define risk appetite, criteria, and consistent actions; a high-risk vendor is not automatically banned forever, yet **must never launch with unresolved critical gaps and no authorized decision**.

### Never Assess Purely by Numeric Score

If a vendor collects children’s data across regions without identifying subprocessors, scoring 90/100 on security questions still fails to solve the core gap. Pair scores with **red flags/gates** such as unclear purpose, missing governance rights, banned data handling, or unmet legal conditions.

## 9. Privacy and Security Due Diligence

Vendor diligence must seek **evidence matching the proposed activity**, not a generic copied questionnaire.

### 9.1. Purpose and Data Questions

1. Which data is received directly, auto-collected, or inferred from inputs?
2. Which purposes does the vendor execute on our behalf, and are there independent activities?
3. Is data used for product improvement, ads, model training, or onward sale/sharing?
4. Can all unrequested auto-collection features be disabled?
5. Does the vendor use aggregated, pseudonymized, or truly anonymous data; what proves identifiability limits?
6. Could sensitive fields accidentally leak into URLs, logs, or support tickets?

### 9.2. Control Questions

1. Who can read data; are tenants and vendor staff permissions isolated?
2. How is data protected in transit, at rest, in backups, and during support access?
3. How does the vendor manage secrets, keys, and administrative access?
4. Are data access logs, anomaly detection, and incident reporting channels in place?
5. Can data be restricted by field/purpose and APIs protected via identity/authorization?
6. Are patching, change testing, vulnerability handling, and config monitoring active?

### 9.3. Lifecycle and Rights Questions

1. Can a subject’s data be located via an authorized ID?
2. Are mechanisms available to support access, rectification, restriction, deletion/return, or other legal rights?
3. On deletion, how are caches, logs, warehouses, indexes, subprocessors, and backups handled?
4. Can request received, executed, and verified be distinguished?
5. What are data retention periods and contract-end procedures?
6. When delegating to subprocessors, how are terms and accountability maintained?

### 9.4. Governance Questions

1. Does the vendor maintain a subprocessor list and notify changes per agreement?
2. From which jurisdictions will data be processed, stored, or accessed?
3. Are audit rights, independent reports, or proof proportionate to scale/risk provided?
4. During an incident, who detects, who notifies, via which channel, and on what timeline?
5. Can the vendor alter privacy policies, models, or data rights without a review workflow?
6. Are offboarding plans and data export/recovery drills tested for service exit?

### Diligence Outputs Must Be Specific

**Avoid:** “Security: good; vendor approved.”

**Prefer:** “Vendor receives email and transaction reference for P-NOTIFY; processor role recorded per assessment; full profile sync disabled; subprocessors and processing locations reviewed; DPA includes DSAR support clauses; one open gap on search-index deletion confirmation must resolve before live data; owner and re-review date logged.”

## 10. Reading Vendor Certificates, Reports, and Answers Correctly

Independent audit reports, certifications, penetration test summaries, policy docs, and architecture diagrams cut diligence effort. Still, **evidence must match the real service and activity scope**.

| Evidence Type | Useful to Verify | Does Not Prove by Itself |
| --- | --- | --- |
| Security management certification | Management system exists within certified scope | Every feature processes within valid purpose |
| Control audit report | Control scope, period, exceptions, customer responsibilities | Organization’s own setup is configured properly |
| Pen-test summary | Technical risk at test time and scope | Zero vulnerabilities or vendor fulfills subject rights |
| Privacy notice/DPA template | Published commitments, roles, and terms | Live API/SDK behavior matches paper 100% |
| Architecture diagram | Data flows, segmentation, recipients | No hidden side paths omitted from diagram |
| Deletion test proof | Execution/verification capability in one scope | Every copy and edge case gets erased |
| Incident history | Response process and past track record | No future incidents will happen |

### Check Scope and Timeliness

A report covering one core service may exclude beta SDKs or AI add-ons. Expired certificates or recent subprocessor swaps trigger reassessment. Claims like “zero data retention” must be checked against logs, backups, retention rules, and live data paths—**never rely blindly on one sales brochure line**.

## 11. Decisioning: Approve, Conditional, Reject, or Review

Diligence outputs must be **scoped, evidenced decisions**, never a permanent “safe partner” stamp.

| Proposed Status | Meaning | Action |
| --- | --- | --- |
| APPROVED_FOR_SCOPE | Meets criteria for specific purpose/dataset/recipient | Integrate within approved scope; monitor per plan |
| CONDITIONALLY_APPROVED | Explicit conditions must finish prior to each processing stage | Block risky stages until conditions clear; set owner & deadline |
| PENDING_INFORMATION | Missing proof on roles, data, subprocessors, or controls | Test with mock data if appropriate; no out-of-scope live data |
| REJECTED | Unacceptable risk or missing mandatory conditions | Do not deploy; find alternatives |
| SUSPENDED | Active incident, major change, or unresolved risk | Restrict flows per approved plan; re-review |
| OFFBOARDING | Terminating relationship and disposing data | Transfer/return/delete, revoke permissions, verify outcomes |

### Exception Governance

An exception must capture: **unmet requirement, business rationale, risk to individuals, affected data scope, compensating controls, authorized risk acceptor, expiration date, monitoring, and remediation plan**.

Exceptions must never bypass mandatory legal conditions. If risk exceeds the deployment team’s authority, escalate and withhold live data until prerequisites pass.

## 12. Contracts and DPAs: Turning Duties Into Enforceable Commitments

A **Data Processing Agreement (DPA)** or data-processing terms are critical in controller–processor relationships under applicable law. Contracts must reflect **who does what with which data** and what happens when users exercise rights, vendors change, or services end.

### 12.1. Clause Groups to Inspect

| Clause Group | Points to Express / Assess |
| --- | --- |
| Subject matter and duration | Service, processing operations, term, responsibilities |
| Purpose, data types, subjects | Avoid vague “all data as requested” phrasing |
| Legal roles | Controller–processor, independent, or joint roles where applicable |
| Instructions | Who gives instructions, form, scope, handling unlawful/conflicting instructions |
| Security and authorization | Personnel confidentiality, technical/org safeguards, access limits |
| Subprocessors | Authorization terms, change notices, liability, flow-down obligations |
| Subject rights | Support for verification, access, rectification, restriction, erasure, portability |
| Incidents | Detection, notification, investigation cooperation, contacts, evidence |
| Assessment support | Info for impact assessments, audits, inspections, accountability |
| Sharing/transfers | Scope, regions, conditions, recipients, changes |
| Retention | Duration and conditions for retaining data, copies, logs, backups |
| Termination | Return or deletion, outcome confirmation, handling remaining copies/open requests |
| Disputes/amendments | Escalation, term modifications, transition obligations |

Under EU GDPR, **Article 28** is a key reference for controller–processor duties, covering instructions, rights support, subprocessors, and end-of-processing under applicable conditions. Never copy GDPR clauses blindly into every jurisdiction or vendor relationship; Legal/Privacy must assess local legal frameworks and real roles.

### 12.2. Distinguish DPA From NDA

An **NDA** mainly governs confidentiality. A **DPA** governs personal data processing operations, rights, responsibilities, instructions, security, subprocessors, evidence, and specific conditions. Signing an NDA does not substitute for a DPA when processing terms are required.

### 12.3. Testable Commitments

“Vendor will support deletion requests as fast as possible” is hard to govern. Specify execution mechanics: contact point, instruction authentication, subject lookup method, response statuses, operational SLAs aligned with legal deadlines, error handling, copy verification, and escalation.

Likewise, “use data only for customer’s purposes” needs **specific purpose descriptions**, limits on secondary use, inputs/outputs, SDKs, logs, AI, and service changes.

### 12.4. Avoid Overly Broad Clauses

If a vendor claims rights to use “all provided data to develop and improve any products,” evaluate whether this creates a **new independent purpose**, which roles and bases apply, how rights work, and whether features can be limited/disabled via negotiation. Never assume a boilerplate clause is harmless.

## 13. Governing Subprocessors and Supply Chains

A processor may hire subprocessors for hosting, email delivery, video transcoding, error analytics, or AI features. This chain widens **the gap between organizational decisions and where data actually runs**.

~~~mermaid
flowchart LR
    C["Organization / Controller"] --> A["Processor A:<br/>Email SaaS"]
    A --> B["Subprocessor B:<br/>Cloud storage"]
    A --> D["Subprocessor C:<br/>Delivery telemetry"]
    B -.-> E["Backup/DR"]
    D -.-> F["Support systems"]
    A --> R["Scope reports,<br/>incidents, DSAR, deletion"]
    R --> C
~~~

### 13.1. Fields to Know

| Field | Reason |
| --- | --- |
| Subprocessor legal entity | Accurate entity and contacts |
| Delegated activity | Know which service slice uses the data |
| Data categories | Which fields and sensitivity tiers are shared |
| Processing/access locations | Assess local rules and data transfers |
| Storage scope & retention | Prevent uncontrolled lingering copies |
| Contractual obligations | Rights, security, deletion, audits, incidents |
| Change conditions | Notice/consent/objection mechanics if applicable |
| Rights & offboarding support | When deleting at A, how B/C handle data |

### 13.2. When a Vendor Adds a Subprocessor

Do not just update a spreadsheet cell. Workflow:

1. Receive vendor change notice/proposal per applicable terms.
2. Locate which data and activities shift to the new party.
3. Assess roles, conditions, security, access countries, subject rights, and risks.
4. Decide approval, objection, or contract amendment under law and agreements.
5. Test critical flows and update data map/vendor register.
6. Track effective dates, outcomes, and pending rights requests.

### 13.3. Accountability Does Not Stop at Tier-1 Vendors

When someone requests erasure, **“we called Vendor A’s API”** does not prove Subprocessors B and C processed it. Depending on roles and law, processors must propagate obligations; the organization must govern outcomes and note anything unverified.

Never send instructions directly to an unfamiliar subprocessor without **proper authority or valid channels**; use agreed accountability chains and escalation paths.

## 14. Assessing Cross-Border Transfers and Remote Access

Data transfers happen beyond copying databases to foreign data centers. They also arise when remote vendor support reads data from another region, a subprocessor processes logs abroad, an AI tool receives prompts via API, or disaster-recovery backups replicate across regions.

### 14.1. Flows Requiring Review

- **Physical storage** of databases, object stores, backups, and logs.
- **Operational access locations** of vendor personnel or remote support.
- **API/SDK flows** hitting external endpoints, analytics, and AI tools.
- **Subprocessors** located in other jurisdictions.
- **Return transfers** during support, report exports, or incident investigations.
- **Automated region changes** during failover or disaster recovery.

### 14.2. Assessment Record Elements

| Category | Evidence |
| --- | --- |
| Flows | Source, destination, actor, data category, recipient |
| Purpose | Why transfer is needed; are lower-data options viable? |
| Roles | Who decides purposes, who processes on instruction? |
| Conditions | Legal assessment under applicable regime and required mechanisms |
| Safeguards | Encryption, IAM, access limits, monitoring, accountability |
| Onward recipients | Subprocessors, support locations, change mechanisms |
| Rights & lifecycle | DSAR support, retention, deletion, return, backups |
| Approval | Accountable owner, timestamp, conditions, re-review trigger |

**Different laws establish different mechanisms.** Under GDPR, Chapter V governs transfers outside its scope; in Vietnam, review active personal data protection legislation and related decrees. Never declare compliance solely because TLS is enabled or a cloud region was picked.

### 14.3. Controlling Failover Shifts

If a vendor fails over processing from an approved region to an unreviewed region during an outage, **an infrastructure choice becomes a data-flow change**. Policies should require vendors to disclose failover behavior so organizations can configure controls, monitor, or prepare mitigation plans.

## 15. Controlling Purpose, Conditions, and Choice After Sharing

Vendor governance goes beyond secure transit; it must ensure **data is neither sent nor used for unready purposes**.

### 15.1. Separating Purpose Types

| Activity | Example | Governance Focus |
| --- | --- | --- |
| Feature delivery | Sending OTPs, lesson alerts | Only fields needed for feature; separate basis/conditions |
| Marketing | Sending promos, ad audiences | Check conditions, choices, opt-outs, downstream sync |
| Product analytics | Measuring linkable usage | Fields/events, identifiability, and purpose |
| AI development | Using content/progress to train models | New purpose, usage rights, outputs, copies, vendor terms |
| Security | Logs for abuse detection | Minimization, access limits, proper retention |

Never use **“service improvement”** to bundle ads, profiling, AI training, support, and security together. Purposes and conditions must stay specific enough to govern fields, recipients, retention, and rights.

### 15.2. Before Enabling SDKs

Analytics tools can automatically emit URLs, IPs, cookies, device IDs, and events on initialization. Reviews must test **real payloads and firing timing**, not just vendor docs. For consent-based activities, if conditions remain unverified, SDKs or affected features must never fail-open.

### 15.3. When Users Change Choices

If user choices or processing conditions change, trace impact on:

1. Frontend SDKs and active app sessions.
2. APIs and data-producing services.
3. Queues and scheduled jobs.
4. Analytics stores, feature stores, and derived data.
5. Vendors and subprocessors receiving feeds.
6. Retention and deletion/restriction rights on already-processed data.

A `WITHDRAWN` flag in the UI does not prove the vendor stopped. Enforce **state versioning, pre-side-effect checks, and propagation evidence** within approved scope.

## 16. Technical Controls Must Reconcile With Contracts

Policies and DPAs must translate into architecture. Security/Engineering must verify **channels, data, permissions, observability, and kill switches**.

| Control | Execution Example | Required Tests |
| --- | --- | --- |
| Recipient allowlist | Send only to approved tenant/vendor endpoints | Requests to other targets blocked |
| Field allowlist | Send email + alert ID instead of full profile | Excess fields neither sent nor stored |
| Tenant/subject binding | API operates only on right controller’s accounts | Wrong-tenant / wrong-subject tests |
| Workload identity | Dedicated service credentials, narrow scopes | Invalid credentials cannot read data |
| Encryption | Protect in transit and at rest per risk | Verify configs and key permissions |
| Egress monitoring | Observe outbound data/targets lawfully | Detect new endpoints or flows |
| Choice/purpose gate | Run tracking only under valid conditions | Test UNKNOWN/DENIED/WITHDRAWN states |
| Controlled logging | Minimal audit metadata, no raw PII | Fault injection with mock canary data |
| Request versioning/idempotency | Prevent duplicate or out-of-order delete/send | Retry, duplicate, stale event tests |
| Scoped deletion | Delete only approved scope and track copies | Compare outcomes per dataset/vendor |
| Restore safeguards | Block resurrecting validly deleted data after restore | Restore drills with test data |

### A High-Impact Mistake

An endpoint sends full learner profiles to an AI vendor even though the feature only needs topic extraction. Transport encryption does not cure **sending excessive data**. Trim payloads, strip unneeded fields, restrict storage/training, and re-review purpose/recipient.

### Vendor Staff Access Permissions

If technical support needs production read access, enforce scoped, time-bound permissions, identity verification, logs, and reviews. Never hand out shared admin accounts merely because a vendor appears in a contract and passed initial diligence.

## 17. Supporting Subject Rights Through Vendors

When individuals request access, rectification, restriction, erasure, or other rights, know **which vendors hold data, who may instruct them, and when work truly completes**.

### 17.1. Coordination Workflow

~~~mermaid
sequenceDiagram
    participant U as Subject
    participant O as Privacy Operations
    participant L as Legal/Privacy
    participant D as Data / Engineering
    participant V as Vendor Processor
    participant S as Subprocessor
    U->>O: Submit rights request
    O->>L: Verify right type / conditions / scope
    L->>D: Actionable slice
    D->>V: Authenticated instruction + scope
    V->>S: Forward instruction if in scope
    S-->>V: Outcomes and exceptions
    V-->>D: ACK / EXECUTED / VERIFIED
    D-->>O: Per-system evidence & open items
    O-->>U: Accurate status response
~~~

### 17.2. Distinguishing Four Outcomes

| Outcome | What May Be Asserted | What Must Not Be Asserted |
| --- | --- | --- |
| SENT | Request dispatched via approved channel | Vendor received it |
| ACKNOWLEDGED | Vendor confirmed receipt | Data rectified/deleted |
| EXECUTED | Vendor reported task ran | All downstream copies verified |
| VERIFIED | Scope reconciled against suitable criteria | Zero unobservable copies exist anywhere |

### 17.3. Required Vendor Capabilities and Clauses

- Authenticated instruction intake with tenant isolation.
- Subject lookup via appropriate IDs/methods without sending unnecessary sensitive documents.
- Internal SLAs compatible with statutory deadlines without substituting for law.
- Status tracking split by dataset/copy/subprocessor.
- Handling not-found data, timeouts, identity mapping errors, or exceptions.
- Secure data return path when access/portability requests are granted.
- Never leak other people’s data or entire tenants during a single request.

**Never order vendors past their legal authority.** For activities where recipients act as independent controllers, evaluate separate duties and forwarding/intake mechanics rather than assuming one technical delete command wipes everything.

## 18. Incidents, Breaches, and Coordination Duties

A vendor incident may involve unauthorized access, misconfiguration, out-of-purpose sharing, accidental deletion, lost backups, or out-of-scope reuse. **A hacker is not required to create a privacy impact.**

### 18.1. When a Vendor Reports an Incident

1. Verify authenticated reporting channels and receiving owner.
2. Log timestamps, services, activities, data categories, and known scope.
3. Require vendor containment, evidence preservation, and clarity on verified vs. unverified facts.
4. Check connections, credentials, egress, access, and involved subprocessors.
5. Trigger Security, Privacy/Legal, and owner investigation per risk tier.
6. Assess statutory reporting/notification duties via authorized decision-makers.
7. Track remediation, re-verify, and update the vendor risk register.

### 18.2. Minimum Information to Request

| Fact | Useful Format |
| --- | --- |
| Timeline | Start, detection, containment, verification milestones with confidence levels |
| Data scope | Field types and subject groups—avoid sending full raw records unnecessarily |
| Access/processing | Read, exported, modified, lost, mis-sent, or merely exposed? |
| Root cause | Config, code, permissions, personnel, subprocessor, change |
| Containment | Keys, endpoints, permissions, jobs, tokens handled |
| Copies | Affected caches, logs, backups, exports, subprocessors |
| Open questions | Unverified data and missing evidence |
| Remediation | Owner, target date, verification, recurrence prevention |

### 18.3. Two Common Governance Errors

**“Vendor says there’s no problem”:** insufficient without inspection scope, evidence provenance, and observability limits.

**“We turned off the API so the incident is over”:** data may already have been received, copied, or used before cutoff. Investigate **realized impact** and remaining obligations.

## 19. Retention, Deletion, and Return While Cooperating

Retention policies live beyond internal databases. Vendors may keep data in primary stores, logs, caches, derived tables, snapshots, backups, and subprocessor systems.

### 19.1. Vendor Lifecycle Matrix

| Location | Question | Governance Control |
| --- | --- | --- |
| Service store | Kept how long and triggered by what? | Approved retention and accountability |
| Caches/indexes | Visible after rectification/deletion? | TTL/invalidation and testing |
| Logs | Contain emails, device IDs, or content? | Minimal logging, access limits, retention |
| Support exports | Do vendor staff download files? | Controls on creation/viewing/deletion and proof |
| Analytics/features | Any derived personal data? | Lineage, scope, processing review |
| Backups/snapshots | Selective deletion and restore behavior? | Rotation, protection, restore guards |
| Subprocessors | How does data flow onward and persist? | Responsibility chain and confirmation |

### 19.2. Distinguish Deletion, Anonymization, and Restriction

Pseudonyms or hashes can still link to individuals; never call data anonymous solely because names were removed. If a vendor retains slices under valid obligations, define **record types, purpose, retention, access controls, and blocking other uses**. Never use “backups” or “compliance” as blanket excuses to keep all data indefinitely.

### 19.3. Preventing Out-of-Scope Resurrection

When vendor backups restore, data predating deletion or withdrawal orders can reappear. Ask vendors how they **prevent validly deleted/restricted data from re-entering active processing**. Minimal deletion ledgers or equivalents must be designed per rules and tested.

### 19.4. Deletion Evidence at Vendors

A deletion certificate or confirmation email helps, yet may fall short for high-impact data. Request outcomes per dataset, system, subprocessor, backup scope, exceptions, and open remediation plans. Never force vendors to send back all deleted PII as “proof” when lower-data verification exists.

## 20. Operational Monitoring and Drift Detection

Post-approval, organizations must catch gaps between **what was approved** and **what is actually processed**.

### Signals to Track

| Signal | Example | Action |
| --- | --- | --- |
| API/SDK sends new fields | SDK adds device ID or detailed URLs | Block/assess fields and purpose |
| New recipient | Telemetry hits secondary endpoint | Verify vendor/subprocessor and contract |
| Location shift | Failover routes to new region | Assess transfers and risks |
| Policy/DPA change | Vendor claims right to train on data | Review and decide before continuing new purpose |
| Security incident | Unauthorized access or export bug | Incident workflow, evidence, remediation |
| DSAR failure | Vendor unresponsive or deletes wrong scope | Escalation, tests, contract updates |
| Missed SLA | Overdue ACK/execution or fix | Owner and remediation plan |
| Expired certifications | Artifact no longer covers live service | Request updated proof |
| Subprocessor change | Vendor adopts new AI/storage subprocessor | Scoped reassessment |
| New business need | Product wants data for ads | Approve as new activity |

### Event-Driven vs. Periodic Reviews

**Periodic reviews** verify vendors still operate within approvals and records remain current. **Event-driven reviews** fire immediately when risks or activities shift; never wait for next year’s audit if an SDK is leaking data to a new endpoint today.

### Metrics That Must Not Mislead

“100% of vendors have signed contracts” does not show whether live data exceeds purpose, subprocessors were reviewed, or deletion works. Pair with **data-flow coverage, blind-spot counts, rights statuses, SLA breaches, unapproved changes, and live evidence**.

## 21. Auditing and Decision Traceability

A vendor governance process must answer an auditor’s question:

> “Why does the organization use this vendor for that group’s data, who approved it, what was checked, and what evidence shows processing stays within permitted scope?”

### Records to Link

1. **Business justification:** rationale and alternatives considered.
2. **Data scope:** subject groups, datasets, purposes, data categories, recipients.
3. **Role/legal review:** role determination, conditions, legal assessments where needed.
4. **Risk assessment:** criteria, risk tier, gaps, owners, safeguards.
5. **DPA/contract:** versions, relevant clauses, responsibilities.
6. **Architecture/tests:** data flows, API/SDK tests, permissions, live checkpoints.
7. **Operational records:** incidents, rights requests, SLAs, verification results.
8. **Change history:** updates to purposes, fields, vendors, subprocessors, or locations.
9. **Offboarding evidence:** data return/deletion, permission revocation, open issues.

### Bounded Retention and Access for Evidence

Vendor registers and audit trails may hold staff names, contact info, subject refs, or risk details. Govern them as protected data: **collect only what is needed, restrict access, set retention limits, and avoid building a second user-profile store**.

### Audits Do Not Replace Operations

A polished report lacking checks on data egress, access, and deletion during incidents does not prove compliance. Evidence must stem from **observed operational reality** within inspectable scope.

## 22. Role Assignment Using RACI

RACI uses **R = Responsible, A = Accountable, C = Consulted, I = Informed**. This table is suggestive and must adjust to actual delegations and governing law.

| Activity | Business Owner | Privacy/Legal | Procurement/Vendor | Security | Data/Engineering | SRE/Operations |
| --- | --- | --- | --- | --- | --- | --- |
| Business need & alternatives | A/R | C | C | C | C | I |
| Assess roles, basis, rights, transfers | C | A/R | C | C | C | I |
| Technical & security assessment | C | C | C | A/R | R per system | C |
| Review contract/DPA | C | A on privacy terms | R coordinate signing | C | C | I |
| Maintain vendor register & reviews | A for owned vendors | C | R | C | C | I |
| Implement field/recipient/tenant controls | A for business reqs | C | I | C/Reviewer | R | R infra slice |
| Coordinate rights handling at vendor | I | A on scope/decision | R vendor outreach | C | R technical ops | C |
| Triage technical incidents | I | C | R vendor outreach | A/R | R support | R support |
| Determine incident notification duties | C | A/R | C | C supply evidence | I | I |
| Decide to reduce or stop vendor | A per business/risk authority | C per legal duties | R coordinate | C | C | C |
| Return/delete data on offboarding | A on termination | C/A on legal requirements | R manage partner | C | R data slice | R infra slice |

**Note on Accountable:** Some rows carry accountability across distinct dimensions (business, legal, technical). When publishing an internal RACI, **split tasks into fine-grained decisions** so each carries one clear A—for instance, separating “approve deletion obligations” from “execute and verify deletion.”

### Three Delegation Failures

1. **“Vendor handles everything”:** no business owner oversees instructed processing.
2. **“Security reviewed it so it’s lawful”:** confuses security controls with processing conditions and subject rights.
3. **“Privacy checks APIs alone”:** Privacy defines scope, while technical controls need Engineering/Security owners and evidence.

## 23. Governance Metrics and Review Cadence

### Reference Metrics

| KPI/KRI | Objective | Limitation to Note |
| --- | --- | --- |
| % PII vendors with owner/role | Know who is accountable | Role label does not replace checking actual activity |
| % activities with purpose & data map | Trace data usage flows | Maps may miss side SDKs/jobs |
| Vendors with unreviewed subprocessors | Catch uncontrolled chains | Must check scope and risk |
| Activities lacking legal/privacy approval | Block unconditioned data flows | Distinguish new activities from trivial changes |
| % vendors with valid current evidence | Reduce diligence gaps | Certificates do not prove all controls |
| Vendors showing data field drift | Catch excess transmission | Requires live payload tests |
| % vendor subject rights at VERIFIED | Measure real rights execution | ACK is not fulfillment |
| Overdue incidents/remediations | Manage open risks | Never trade honest reporting for pretty numbers |
| Expiring contracts lacking offboarding plans | Prevent forgotten data | Separate conditional renewals from exits |
| % vendor changes reviewed pre-prod | Change governance | Paper review fails without testing |

### Setting Cadence

Low-risk vendors can be reviewed on change or appropriate cycles; high-risk vendors need tighter frequency, dedicated owners, and deeper monitoring. **Never invent mandatory month counts** absent internal policy or specific regulations.

### Threshold Alerts

Set alerts on concrete signals, such as:

- Activity sends PII without an owner or approved purpose.
- A new subprocessor appears without required review/conditions.
- DSAR nears deadline while processor has returned only ACK.
- Vendor misses deadline for resolving a high-risk finding.
- Data reaches a new endpoint/region outside the data map.
- Prior deletion orders exist, yet restores resurrect data.

Thresholds should create **work items with owners and SLAs/escalation**, not unmonitored notification emails.

## 24. Offboarding: Ending Service Without Leaving Data Behind

A vendor relationship may end due to cost, architecture shifts, breaches, M&A, or product sunset. **Revoking an API key does not mean the recipient returned or deleted data.**

### 24.1. Eight-Step Offboarding Process

1. **Scope activities ending:** affected purposes, datasets, flows, services, and users.
2. **Check contractual and legal obligations:** return/deletion terms, retention exceptions, transit safeguards.
3. **Shut off new data flows appropriately:** disable SDKs, APIs, batches/exports, service accounts; stop spawning out-of-scope copies.
4. **Transfer needed and permitted data:** verify format, integrity, access controls, reconciliation; avoid copying unneeded historical clutter.
5. **Instruct vendor on remaining data:** primary stores, caches, logs, backups, support docs, subprocessors.
6. **Revoke access:** credentials, tokens, keys, staff accounts, support channels, and webhooks.
7. **Verify outcomes:** per-system status, valid exceptions, open subject rights, retention periods of held copies.
8. **Close record with evidence:** owner sign-off, retain needed governance docs, flag residual risks, and review on demand.

### 24.2. Verification Checklist

| Component | Question Before Closing Contract |
| --- | --- |
| Live data | Stopped sending to and using data at old vendor? |
| Data to return | Received complete export with integrity, permissions, and proper format? |
| Data to delete | Clear instructions issued and execution verified? |
| Validly retained data | Clear basis, purpose, duration, and restricted access? |
| Copies | Caches, search, logs, backups, exports, and subprocessors handled? |
| Access rights | Service accounts, vendor staff, admins, secrets, tokens revoked? |
| Pending subject rights | Who takes over intake, deadlines, and evidence handoff? |
| Incidents & disputes | Any open incidents, legal holds, or investigations? |
| Audit | Who signed off, on what date, with what confidence level? |

### 24.3. When a Vendor Cannot Prove Deletion

Never mark **DELETED** just to hit KPIs. Record `UNVERIFIED/OPEN`, affected data scope, relevant clauses, required actions, owner, escalation, and interim safeguards. Legal/Privacy assesses legal consequences; Vendor Management handles contracts; Security/Engineering supplies evidence and blocks new flows.

### 24.4. Migrating From Old Vendor to New Vendor

Migrations can **double personal data footprints** across both parties. Plans must define cutover dates, minimal data allowed to migrate, coexistence windows, rollback safety, disabling legacy syncs, and cleanup criteria afterward. Never restore full production snapshots to a new vendor merely to test integration.

## 25. Governance Architecture: Linking Policy to Data Flows and Real Action

When managing many vendors, storing PDFs in contract folders is insufficient. Tie governance decisions directly to **technical control points**.

~~~mermaid
flowchart LR
    P["Policy + Purpose Register"] --> A["Vendor / Activity Register"]
    I["Data Inventory + Lineage"] --> A
    A --> R["Risk / Approval / Contract"]
    R --> E["Enforcement:<br/>API, SDK, Queue, IAM"]
    E --> V["Vendor + Subprocessor"]
    V --> O["Outcome / Evidence"]
    O --> M["Monitoring + Reassessment"]
    M --> R
    O --> D["DSAR / Retention / Incident"]
    D --> M
~~~

### 25.1. Separating Decision, Enforcement, and Evidence

**Policy decision** defines what is permitted within approved scope. **Enforcement** blocks out-of-scope operations where data is read, copied, or exported. **Evidence** proves where decisions and actions occurred. All three are mandatory; a vendor approval checklist does not replace data-egress enforcement.

### 25.2. Purpose-Scoped Export Control Example

~~~typescript
type VendorExport = {
  vendorId: string;
  activityId: string;
  purposeId: string;
  tenantRef: string;
  datasetId: string;
  requestedFields: string[];
  recipientRef: string;
};

async function mayExport(
  caller: VerifiedWorkloadIdentity,
  request: VendorExport
): Promise<"ALLOW" | "BLOCK" | "REVIEW"> {
  if (!await isAuthorizedForTenant(caller, request.tenantRef)) {
    return "BLOCK";
  }

  const approval = await getActiveApprovedVendorActivity(
    request.vendorId, request.activityId
  );
  if (!approval) return "REVIEW";

  if (!approval.matchesPurposeDatasetAndRecipient(request)) {
    return "BLOCK";
  }

  if (!request.requestedFields.every(
    field => approval.approvedFields.includes(field)
  )) {
    return "BLOCK";
  }

  const conditions = await getCurrentApprovedConditions(request);
  if (conditions !== "SATISFIED") return "BLOCK";

  return "ALLOW";
}

// At data emission points, verify authorization/policy version
// and enforce schema on real payloads, never relying solely on UI checks.
~~~

This is **pseudocode**, not production logic. Components like legal conditions, subject verification, consent checks, credential scoping, TOCTOU/race protections, retries, and logging must be engineered separately. Above all, data must never export simply because a vendor is marked “approved” for **a different activity**.

### 25.3. Behavior When Policy Is Unavailable

Never allow every flow through when the registry fails. For optional secondary personal data collection/sharing lacking verified conditions, **block side effects and alert**; for independent essential features, design assessed degraded modes. When DSAR intake errors, maintain a controlled fallback intake channel so requests are never dropped.

## 26. Case Study A — Learning Platform Adopts an Analytics Tool

### Context

A learning platform wants to know which lessons drive course completions. Analytics Vendor A proposes an SDK capturing **user ID, full URLs, device info, IP, and click events**. Marketing wants to reuse the data for targeted promotions. Vendor A uses Subprocessor B to store logs and proposes using data to improve its own AI models.

### 26.1. Analyzing Needs and Data

| Proposal | Assessment |
| --- | --- |
| Count completions per lesson | Can consider aggregate options without all identifiers |
| Use persistent user ID | Must justify necessity and linkability controls |
| Auto-capture IP/URL/device | Inspect SDK payloads and conditions; strip unneeded fields |
| Use data for advertising | Separate purpose; never inferred from learning analytics |
| Vendor uses data for AI training | Distinct activity/purpose; requires reviewing roles, rights, and contracts |
| Subprocessor B stores logs | Must know data types, storage location, retention, and notice mechanisms |

### 26.2. Governance Workflow

1. Product documents measurement purpose and minimal required outputs.
2. Data Owner lists events/fields, subject groups, and data flows.
3. Privacy/Legal assesses processing conditions and data reuse.
4. Security tests real SDK behavior on mock data, especially pre-condition requests.
5. Vendor Management assesses A/B, contracts, subprocessors, and locations.
6. AI training and ad risks are blocked via clauses/configs or omitted from use.
7. Deploy only approved flows; monitor SDK and payload changes.
8. Design retention, subject rights, vendor deletion, and offboarding plans.

### 26.3. Acceptance Tests

- SDK **emits zero data** for activities missing verified conditions.
- Payloads contain zero fields outside the data contract.
- Switching users or tenants never cross-attributes learners.
- Marketing events never fire merely because analytics was approved.
- Vendor receives zero training data beyond agreed terms.
- When learners change choices or submit valid rights requests, orchestration and proof work.
- When SDK upgrades, regression tests flag new fields/endpoints.

### 26.4. Sample Decision

**Conditionally approved** for minimal aggregated event sets once needed controls and contracts finalize; **not approved** for advertising or AI training without independent review. This illustrates scoped decisioning, not a legal ruling on real cases.

## 27. Case Study B — Marketplace and Delivery Carrier

### Context

Customer An places an order shipped to Binh. The marketplace transfers Binh’s phone number and address to Delivery Carrier C. Carrier C uses a routing app from Partner D and retains shipping proofs per its own procedures. Binh, despite having no buyer account, requests deletion of their phone number after delivery completes.

### Governance Questions

1. Is C a processor, independent controller, or holding mixed roles across activities?
2. Which data does the marketplace actually need to send for delivery?
3. Should D receive full personal identity, or minimal routing instructions?
4. Who informs Binh and via which channel does Binh exercise rights?
5. Do valid transaction/proof retention exceptions apply to phone-number deletion?
6. Who holds authority to instruct C and trace data at D?

### Handling Table

| Location / Activity | Assessment Points | Lead |
| --- | --- | --- |
| Marketplace — order | Delivery/proof rights and purposes; two subjects’ data | Product/Data Owner + Privacy |
| C — shipping | Roles, basis, delivery data, retention | Vendor Management + Legal/Privacy |
| D — routing | Subprocessor vs. independent recipient, fields and location | C and org per verified relationship |
| SMS alerts | Scope and communication state | Engineering + Privacy |
| Deletion/rectification | Verify Binh, copies, exceptions, per-system results | Privacy Operations + Engineering + recipients |

### Learning Point

One cannot issue a blind “DELETE all order data” command because the order contains An’s data and may carry statutory retention duties. Nor can Binh’s request be denied merely for lacking an account. Good governance connects **accurate roles, multi-subject rights, data minimization, and multi-party coordination**.

## 28. Case Study C — Using an AI Vendor for Support Tickets

### Context

An enterprise wants an AI SaaS to summarize customer support tickets. Tickets include names, emails, order IDs, and occasionally health details, third-party info, or attached images. The AI vendor claims data is “secure,” yet default terms may permit using requests to improve services.

### 28.1. Specific Risks

| Risk | Questions to Resolve |
| --- | --- |
| Excess data | Must full tickets, images, addresses, and third-party info be sent? |
| Vendor purpose | Are inputs/outputs used for vendor training or analytics? |
| Model/feature data | Are embeddings, prompts, responses, and derived data retained? |
| Subprocessors | Where do model hosting, logging, and support access run? |
| Output errors | Can summaries misattribute info or leak other tickets? |
| Rights/deletion | Can prompts, inputs, outputs, and copies be located and deleted per subject when needed? |
| Incidents | Does vendor supply timelines, scope, and evidence? |
| Model changes | Can model providers or retention policies shift silently? |

### 28.2. Risk-Reduction Options

- Send only text slices needed for summarization after removing/redacting unneeded data appropriately.
- Exclude sensitive ticket categories or withhold vendor usage if safeguards fall short.
- Assess roles and training-use clauses—never assume “zero retention” without proof.
- Check logs, prompt histories, subprocessors, and deletion/return capabilities.
- Retain termination/halt rights if vendor changes terms, models, or storage locations.
- Test that others’ data never leaks into responses and raw tickets stay out of debug logs.

### 28.3. Decision Point

A vendor can pass security checks while **failing data minimization and purpose requirements**. Procurement must never stop at certifications; Privacy/Legal, Security, and Product must examine live flows and processing conditions, especially when sensitive data or non-direct individuals appear.

## 29. Per-Activity Vendor Register Sample

This YAML is illustrative, **not a mandatory legal template**, and contains zero real customer data. Approvals stay pending until authorized review completes.

~~~yaml
vendor_id: "VEN-DEMO-EMAIL-01"
vendor_name: "Demo Notification Provider"
business_owner: "Customer Communications"
vendor_manager: "Procurement Operations"
privacy_owner: "Privacy Office"
security_owner: "Security Engineering"
contract:
  master_agreement_ref: "contract-demo-01"
  dpa_ref: "dpa-demo-01"
  current_status: "UNDER_REVIEW"
  termination_plan_ref: "offboard-demo-01"
activities:
  - activity_id: "ACT-NOTIFY-01"
    description: "Send event-driven learning notifications"
    purpose_id: "P-COURSE-NOTIFY"
    role_review: "pending_privacy_confirmation"
    subject_groups:
      - "registered_learners"
    dataset_refs:
      - "DS-COURSE-NOTIFICATION"
    permitted_fields:
      - "contact_address"
      - "template_ref"
      - "course_ref"
    prohibited_fields:
      - "full_learning_history"
      - "government_id"
    recipient_scope:
      - "approved_tenant_for_notifications"
    data_flow_ref: "flow-demo-001"
    jurisdiction_review_ref: "pending"
    retention_ref: "pending_legal_privacy_review"
    rights_support:
      access: "supported_with_instruction"
      rectify: "supported_with_instruction"
      erase: "supported_with_instruction"
      restriction: "requires_scope_review"
    approval:
      status: "PENDING"
      approved_scope: []
subprocessors:
  register_ref: "subprocessor-demo-index"
  last_checked: "2026-11-30"
security_review:
  risk_tier: "TO_BE_DETERMINED"
  evidence_refs: []
  open_findings: []
controls:
  server_side_recipient_allowlist: true
  field_level_export_contract: true
  tenant_specific_credentials: true
  minimal_audit_logging: true
  monitored_retention_and_deletion: "pending_test"
operations:
  dsar_contact_ref: "approved-vendor-support-channel"
  incident_channel_ref: "approved-security-contact"
  escalation_owner: "Vendor Management"
  last_review_at: "2026-11-30"
  next_review_at: "set_by_approved_risk_tier"
change_triggers:
  - "new_processing_purpose"
  - "new_data_field"
  - "new_subprocessor"
  - "cross_border_change"
  - "incident"
  - "contract_or_training_policy_change"
offboarding:
  data_return_plan: "pending"
  deletion_and_backup_evidence: "pending"
  credential_revocation: "pending"
~~~

### How to Use

Each activity holds its own ID, purpose, role, dataset, field scope, and approval status. If the same vendor is used for marketing or AI, add a **new activity** and assess its conditions separately; never turn one vendor record into an all-data pass.

### Warning About Data Inside Records

Never put user names, emails, phone numbers, or ID documents into the vendor register. When tracing specific rights requests, log a case reference linking to access-controlled records. Vendor records themselves require access policies and retention caps.

## 30. Vendor Activity Change Request Sample

In policy governance, one of the greatest risks is **scope drift**: vendors or internal teams alter features without re-evaluating prior approvals.

### Illustrative Change Request

~~~yaml
change_id: "VCH-DEMO-023"
vendor_id: "VEN-DEMO-EMAIL-01"
activity_id: "ACT-NOTIFY-01"
change_type: "ADD_ANALYTICS_FIELD"
requested_by_role: "Product Owner"
requested_at: "2026-11-30"
description: "Add per-learner email open tracking metrics"
data_change:
  fields_added:
    - "learner_tracking_reference"
    - "open_event_timestamp"
  new_subject_groups: []
  downstream_recipients: "to_be_verified"
purpose_review:
  existing_purpose_id: "P-COURSE-NOTIFY"
  proposed_purpose_id: "P-NOTIFY-ANALYTICS"
  privacy_approval: "PENDING"
risk_review:
  classification: "PENDING"
  reassessment_required: true
required_checks:
  - "purpose_and_legal_conditions"
  - "field_and_recipient_minimization"
  - "sdk_and_vendor_data_flow"
  - "retention_and_subject_rights"
  - "cross_border_or_subprocessor_implications"
  - "negative_and_regression_tests"
release_gate:
  live_personal_data_allowed: false
  exception_reference: null
owners:
  business: "Learning Product"
  privacy: "Privacy Office"
  security: "Security Engineering"
  implementation: "Data Platform"
outcome:
  decision: "PENDING"
  evidence_refs: []
~~~

### Six-Step Change Process

1. Specify exact change and compare against approved scope.
2. Determine whether it introduces a new purpose or stays a technical method within old scope.
3. Reassess data types, subjects, subprocessors, locations, retention, and rights.
4. Review contracts, notices, and legal conditions where needed.
5. Deploy within approved scope with tests and monitoring.
6. Record version, outcomes, approver, and rollback/offboarding plans.

**Never use having enabled the feature in a sandbox with real data** as grounds for retroactive approval. If early testing is needed, use mock data in controlled environments.

## 31. Residual Risk Governance and Exception Decisions

No vendor carries zero risk. Governance must distinguish **risk reducible via controls**, **mandatory legal conditions**, and **missing evidence**.

### 31.1. Red Flags Requiring Immediate Stop or Escalation

| Signal | Why It Matters | Response |
| --- | --- | --- |
| Vendor refuses to disclose data uses | Cannot bound scope or accept risk | Demand clarity; withhold unconditioned live data |
| Vendor demands training on all inputs | Potential independent out-of-scope purpose | Privacy/Legal review, negotiate limits, or pick alternatives |
| Subprocessors unidentified | Blind to recipient chain and locations | Reassess, demand evidence and change terms |
| Vendor rejects all subject-rights mechanisms | May block fulfilling applicable obligations | Verify law/role, find workarounds, or do not deploy |
| No data deletion/return plan at exit | Data risks indefinite retention | Require technical/contractual commitment pre-signing |
| API leaks across tenants or exports excess fields | Out-of-scope disclosure risk | Block risky integration; require fix and re-test |
| Vendor alters policy without notice | Uncontrolled scope drift | Enforce change-notice and review clauses/ops |
| Vendor reports issues lacking owner or evidence | Cannot scope or remediate impact | Escalate; suspend new data per decision if needed |
| Sensitive or children’s data enters unexpectedly | Major shift in risk and rules | Review scope, PIA/DPIA if needed, tighten controls |
| Vendor moves data to unreviewed location | Alters data-transfer obligations | Halt/limit affected flows; Legal/Privacy assesses |

### 31.2. Risk Acceptance Mechanism

A risk-acceptance decision must document:

- **Specific risk:** what could happen to whom and which data?
- **Evidence:** discovered via tests, diligence, incidents, or missing facts?
- **Compensating measures:** drop fields, narrow access, disable features, monitor.
- **Scope:** vendor, activity, purpose, data categories, recipients.
- **Authorized decider:** specified title and delegation.
- **Duration:** re-review milestone or auto-expiry condition.
- **Tracking:** owner and required follow-up actions.
- **Applicable law:** mandatory obligations **cannot be waived** by a risk-acceptance signature.

### 31.3. Combining With Privacy Impact Assessments

When high risk arises from scale, data types, technology, profiling, or impact on vulnerable groups, **PIA/DPIA or similar assessments under applicable regimes** may be needed. Vendors must supply data flows, security controls, subprocessors, retention, AI inputs/outputs, and evidence; Privacy/Legal coordinates with authorized decision-makers on procedural mandates.

**Do not confuse:** DPAs and security certifications never replace PIA/DPIA or necessity conclusions.

## 32. Testing Vendor Promises Before and After Deployment

Every key commitment needs **acceptance criteria**, checked via API tests, traffic observation, config reviews, drills, or vendor evidence depending on risk and audit rights.

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T-01 | SDK lacks valid conditions for a purpose | Collects/sends zero data for that purpose |
| T-02 | Event holds fields outside data contract | Blocked and absent at vendor |
| T-03 | User A tries fetching User B’s data | Denied without revealing record existence |
| T-04 | Tenant A supplies Tenant B’s ID | Cross-tenant access/export rejected |
| T-05 | Vendor endpoint changes | Unapproved endpoint receives zero live data |
| T-06 | User withdraws marketing choice | Jobs/consumers/vendors stop out-of-scope use |
| T-07 | Stale event arrives after new state | Never restores restricted profile or old choice |
| T-08 | Vendor sends ACK for deletion command | Case does not auto-flip to VERIFIED |
| T-09 | Vendor executes partially; subprocessor errors | Marked PARTIAL; escalated with open evidence |
| T-10 | Access request hits multi-subject record | Export hides third-party data outside conditions |
| T-11 | Record deleted in primary store | Check index/cache/warehouse and replay jobs |
| T-12 | Backup restores old snapshot | Never reactivates deleted/restricted data before handling |
| T-13 | Vendor token expires or revoked | Fails closed; no unapproved fallback channel |
| T-14 | Vendor reports incident | Reaches designated contact, escalation, evidence path |
| T-15 | SDK or model version upgrades | Regression tests catch field/recipient/retention shifts |
| T-16 | Old vendor offboards | Flow halted, credentials revoked, return/deletion/copy proof |
| T-17 | Vendor staff requests live support access | No default admin; scoped, owned, time-bound access |
| T-18 | Logs carry mock canary payload | Never appears in logs against policy |

### How to Prove Something **Did Not Happen**

If a test requires “zero data sent before consent,” lacking a backend log line is **insufficient**. Inspect client network traffic, SDK initialization, API gateways, queues, and vendor endpoints within observable scope. Record unverified blind spots rather than marking PASS merely because no error surfaced.

### Post-Change Re-Testing

Tests covering fields, SDKs, purposes, access, or vendor backends must re-run after relevant changes. Never assume last year’s version test still guarantees the new version collects nothing extra.

### Testing Safely

Use mock data, test accounts/tenants, and approved environments. Never send real personal data to an unreviewed vendor solely to see how they store it, nor trigger real production incidents to test response playbooks.

## 33. Case Exercises

### Exercise A — Urgent Customer-Management SaaS Rollout

A Business Owner wants to launch a CRM SaaS tomorrow, uploading 50,000 customer records with email, phone, purchase history, support notes, and birth date. The vendor sent a security certificate yet lacks a subprocessor list and backup deletion policy.

**Tasks:**

1. Propose an initial risk tier and contributing factors.
2. Identify which data is genuinely needed for the described purpose.
3. Draft five top-priority due diligence questions.
4. Write an illustrative **APPROVED_FOR_SCOPE, CONDITIONALLY_APPROVED, PENDING, or REJECTED** decision with conditions.
5. Assign duties across Business Owner, Security, Privacy/Legal, and Procurement.

**Hint:** Vendor reputation does not replace recipient lists or subject rights. Fields can be trimmed and tested with mock data, yet live data must wait until critical conditions resolve.

### Exercise B — Email Vendor Adds a Subprocessor

Email Vendor A announces that next month it will use Service B to analyze delivery engagement in a new region. The existing contract covers only sending emails and storing delivery statuses.

**Task:** Draft a change request covering activity, forwarded data, roles, locations, purposes, added fields, contract needs, and approval gates. Note user disclosure channels if warranted post-assessment.

**Hint:** Do not just add B’s name to the register. Evaluate the analytics purpose, transfer terms, field types, retention, and rights on shared data.

### Exercise C — Recipient Refuses Deletion

A user requests erasure of marketing records. Processor A confirms deleting the contact in its database, yet Subprocessor B keeps logs and snapshots. A replies: “For security reasons we cannot delete any logs.”

**Tasks:**

1. Distinguish data potentially under valid retention from data needing review.
2. What concrete evidence and reasons must A supply?
3. What is the DSAR status when only the primary store deleted?
4. Propose DPA escalation and alignment with applicable statutory deadlines.
5. Describe principles for an honest response to the user.

**Hint:** Do not purge logs needed for valid duties; equally reject indefinite retention of every copy under a generic “security” excuse. ACK/EXECUTED is not VERIFIED.

### Exercise D — Switching AI Ticket-Summarization Vendors

The company swaps AI Vendor X for Y on support tickets. X retains prompt histories, outputs, embeddings, and logs; Y asks for all production tickets to warm up context. Several tickets include non-customer third-party info.

**Task:** Design X’s offboarding and Y’s onboarding: purpose, minimal fields, conditions, roles, derived data, subject rights, backups, contracts, processing locations, and tests. Separate data retained under valid obligations from unneeded transfers.

**Hint:** Migration does not justify dumping all history into Y. Verify X actually handled legacy data, whether Y trains on inputs, and who decides conclusions.

### Exercise E — Non-Account Delivery Recipient

Buyer An places an order shipped to Binh. Binh requests access/deletion of their phone number. The carrier may act as an independent controller for some operations; a separate SMS vendor processes on the marketplace’s instructions.

**Task:** Map relationships and subject rights, intake points, proportionate verification without over-collecting, actions routed to each party, exceptions to review, and protecting An’s data.

**Hint:** Never refuse Binh for lacking an account and never send full order details to Binh. Roles follow actual activities.

### Exercise F — Vendor Still Active Past Approval

An internal team keeps streaming events to a vendor reviewed three years ago. Since then, the vendor added an SDK, changed storage regions, trained models on data, and broadened support staff permissions.

**Task:** Design a reassessment: which changes require verification, which tests detect drift, who holds authority to temporarily block egress, which records update, and conditions to continue.

**Hint:** “Approved years ago” never covers new activities and destinations. Use per-activity vendor registers, reconcile policy against reality, and verify risk-decision authority.

### Exercise Self-Evaluation

| Criterion | Meets Expectations When |
| --- | --- |
| Need & minimization | Explains why each data group is or isn’t needed |
| Roles & accountability | Distinguishes processor/subprocessor/independent controller and RACI |
| Policy & contract | Links decisions to purposes, data, DPAs/fitting clauses |
| Controls & testing | Covers network/API/rights tests without blindly trusting vendor claims |
| Lifecycle | Handles changes, incidents, retention, deletion, backups, offboarding |
| Evidence & owners | Separates verified vs. unverified items, decisions, and approvers |

Score each criterion 0 = missing, 1 = outlined without verification, 2 = complete with evidence/owners. This scale is for self-study only, not a legal compliance conclusion.

## 34. Operating Cadence for Vendor Governance Teams

### On New Requests

Procurement/Business Owners trigger screening as soon as evaluating a new vendor or SaaS feature. Privacy, Security, and Data inspect live processing before personal data exits internal systems. Assign enough co-owners so **accountability never vanishes when one buyer changes roles**.

### On Every Release / Change

Product/Engineering compares new fields, SDKs, APIs, models, endpoints, and regions against approved activities. Changes touching purposes, subjects, recipients, retention, or rights pass the review gate. Never skip testing under “only a minor SDK bump.”

### Periodically

Vendor Management checks contracts, subprocessors, evidence, and review schedules. Security checks controls, findings, and test outcomes. Privacy/Legal checks activity shifts, obligations, and rights. Business Owners confirm ongoing purpose necessity; services no longer needed trigger exit plans.

### During Incidents or Rights Requests

Cases carry owners, milestones, scope, secure communications, escalation, and VERIFIED outcomes where achievable. Lead teams must never override Privacy/Legal on legal duties or Engineering on technical verification.

### Upon Termination or Non-Renewal

Initiate offboarding early enough before contract cutoff to handle lingering data, access revocation, and open rights requests. Unverified completion remains an open risk—never purge the entry from the vendor register immediately.

## 35. Vendor Governance Checklist Before Processing Live Data

### Policy and Accountability

- [ ] Vendor has Business Owner, Vendor Manager, and Privacy/Security contacts.
- [ ] Specific purpose/activity, business justification, and lower-data options documented.
- [ ] Legal roles evaluated per activity, not inferred from vendor labels.
- [ ] Risk tier assigned, authorized approvals captured, and gaps addressed.
- [ ] Policy/requirement docs carry versions, review dates, and reassessment triggers.

### Data and Lifecycle

- [ ] Datasets, fields, subject groups, precision, and frequency logged in data inventory.
- [ ] Data flows trace sources, vendors, subprocessors, access/storage locations, and copies.
- [ ] Each new purpose (ads, analytics, AI training) undergoes separate review.
- [ ] Payload, log, test-data, and derived-data limits configured.
- [ ] Retention, deletion/return, backups, restores, and valid exceptions addressed.
- [ ] Subject rights handling planned, including non-account users and multi-subject records.

### Contracts and Legal

- [ ] Contracts/DPAs or suitable instruments reflect roles, purposes, conditions, security, and rights.
- [ ] Subprocessor usage/change rules and notification windows specified.
- [ ] Cross-border transfers or remote access reviewed by Privacy/Legal under applicable law.
- [ ] Channels for instructed lookup/rectification/deletion, SLAs/escalation, and verification exist.
- [ ] Incident procedures, audit rights, evidence, and exit obligations agreed.

### Technical and Operational

- [ ] Tenant/subject/recipient authorization and least-privilege credentials enforced.
- [ ] Field allowlists and live SDK/API checks run prior to enablement.
- [ ] Unconditioned secondary processing never fails open.
- [ ] Logs, tracing, backups, and support exclude out-of-scope data.
- [ ] Negative tests cover wrong tenant, wrong subject, excess fields, stale consent, and vendor timeouts.
- [ ] SENT/ACK/EXECUTED/VERIFIED distinguished, with owners on incomplete cases.
- [ ] Drift monitoring, incident escalation, review cycles, and vendor-halt triggers exist.
- [ ] Offboarding plan covers credential revocation, data return/deletion, and downstream copies.

### Review Closure Condition

Someone uninvolved in the review can trace:

**Business need → purpose/condition → subject/dataset → vendor role → recipients/subprocessors → contract/risk approval → technical controls → observed processing → retention/rights → incident/change monitoring → offboarding evidence**.

Whenever destinations or owners remain unknown, mark **unverified** rather than ticking PASS.

## 36. End-of-Lesson Self-Check Questions

1. Why might an “approved” vendor still require review when launching a new purpose?
2. How do vendor, recipient, processor, subprocessor, and independent controller differ?
3. Can one vendor hold multiple roles across different activities simultaneously?
4. How do DPAs and NDAs solve different problems?
5. What info belongs in a vendor register beyond company name and contract expiry?
6. Why doesn’t a high security score suffice to approve an SDK collecting children’s data?
7. Which risk categories can a new subprocessor alter?
8. Does remote access by vendor staff in another country belong in data-flow reviews?
9. Does encrypting data prove sharing obeys purpose limits?
10. Why must analytics SDKs be tested on live payloads instead of trusting brochures?
11. When a user withdraws marketing choice, which external systems may need updates?
12. Is a vendor ACK on a deletion request enough to close a DSAR?
13. Can keeping logs for “compliance” justify retaining all data indefinitely?
14. Which stores and copies must offboarding policies cover?
15. When restoring backups, what prevents deleted data from re-entering active processing?
16. If a vendor changes AI input uses, what workflow must trigger?
17. During an incident, how do Security and Privacy/Legal duties differ?
18. Which criteria help tier vendors by real risk?
19. Can security certificates completely replace purpose and rights assessments?
20. Why do risk exceptions require owners, scope, and review dates?
21. How do event-driven reviews differ from periodic reviews?
22. How do you test that zero data egress occurs outside approved scope?
23. If a vendor refuses to list subprocessors, what can and cannot be concluded?
24. Why must audit records and vendor registers also enforce minimization and access controls?

**Answer Hint:** Vendor governance attaches to activities and purposes, never perpetual company-level licenses. Assign accurate roles, control data/recipients/subprocessors, pair diligence and contracts with live system observation. Rights support requires verified outcomes, cross-copy retention/deletion, and lawful exception handling. When vendors change, reassess risk and approvals. Audit proof must support accountability without duplicating excess PII.

## 37. References and Usage Boundaries

1. **Regulation (EU) 2016/679 (GDPR)** — particularly articles on processing principles, controller/processor responsibilities, security, subject rights, and data transfers; consult Articles 5, 24–28, 32, Chapter III, and Chapter V where applicable: [GDPR Text on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **European Data Protection Board (EDPB)** — guidance distinguishing controller/processor under GDPR, useful for per-activity role assessment: [Guidelines 07/2020](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-072020-concepts-controller-and-processor-gdpr_en).
3. **NIST Privacy Framework** — privacy risk governance framework connecting processing inventories, controls, governance, and improvement: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
4. **NIST Cybersecurity Framework** — reference for security risk management, detection, response, and recovery involving third parties: [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework).
5. **Vietnam — Law on Personal Data Protection No. 91/2025/QH15** and implementing instruments including **Decree 356/2025/ND-CP**: consult active versions and sector rules to establish exact roles, processing conditions, transfers, subject rights, and party duties. References: [Government Gazette](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm), [Government Legal Portal](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).
6. **OWASP Cheat Sheet Series** — technical practices for access control, logging, error handling, and API security: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).

**How to read:** Legislation and official guidance establish applicable legal conditions; NIST/OWASP support technical safeguards. Never treat a security standard as proof of lawful processing. Templates, tiers, SLAs, and examples in this lesson are educational suggestions, not universal quantitative obligations.

## 38. Takeaways and Application

**Vendor governance manages an active data processing relationship across its entire lifecycle—not just contracts or security scores.** Organizations must know what vendors do with whose data, for what purpose, under which roles and conditions, which onward recipients exist, how controls are verified, and what happens when activities change or end.

In your next project, pick **one external service touching personal data**, build an **activity-based vendor register**, map **data flows to at least one subprocessor or copy**, assign risk tiers, write **five testable control requirements**, simulate **one subject rights request and one vendor change**, and draft an **evidenced offboarding plan**. When every decision has an owner, every flow has clear boundaries, and unverified points stay visible rather than hidden, you turn *Privacy by Design* into **accountable, verifiable vendor governance**.
