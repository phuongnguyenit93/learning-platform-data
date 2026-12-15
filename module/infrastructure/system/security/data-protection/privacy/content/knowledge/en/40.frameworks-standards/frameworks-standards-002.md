# Identify-P and Govern-P Functions

## 1. Identify-P and Govern-P Address Two Foundational Questions

An organization operates a customer care application, a learning platform, and an analytics system. Each system collects a slice of data, uses multiple vendors, generates additional derived data, and stores copies across many locations. When leadership asks, “What personal data are we processing, for what purposes, who is accountable, and which risks should be prioritized?”, engineering teams often have to piece together information from architecture diagrams, contracts, database tables, tickets, and tribal knowledge.

Two Functions in the NIST Privacy Framework—**Identify-P** and **Govern-P**—help organizations resolve this foundational layer:

- **Identify-P:** understand business context, personal data, processing activities, data flows, and the ecosystem of participating parties; identify potential privacy impacts/risks.
- **Govern-P:** establish policies, risk management strategy, roles and responsibilities, training, monitoring, and review so the organization manages privacy risk responsibly.

Two practical questions to remember: **Identify-P answers “What data are we processing, where, with whom, and why?”; Govern-P answers “Who is accountable, and how does the organization decide on and control those risks?”**

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the **Frameworks and Standards** chapter places these two Functions as the foundation for protecting personal data across its entire lifecycle: purpose specification, collection minimization, transparency, Privacy by Design, sharing governance, retention and deletion, data subject rights fulfillment, privacy impact assessment, and continuous improvement.

### Learning Objectives

After this lesson, you can:

- Explain the roles and relationship between Identify-P and Govern-P.
- Build a data inventory and map of processing activities, data flows, purposes, individuals, and participating parties.
- Distinguish data inventorying from risk governance; understand why having an inventory does not automatically mean privacy is well managed.
- Establish policies, roles, risk strategies, training activities, and review mechanisms.
- Link Identify-P/Govern-P outputs with DPIA/PIA, vendor management, architecture, and testing.
- Create evidence records to know who owns data, who decides, what controls exist, and which issues remain open.

## 2. Position of Identify-P and Govern-P in the NIST Privacy Framework

The NIST Privacy Framework is a voluntary, outcome-based framework that helps organizations manage privacy risk when building, operating, or using products and services. It provides a shared structure for engineering, business, legal, security, and executive teams to discuss privacy risks together.

In the Core of NIST Privacy Framework 1.0, the high-level Functions are:

| Function | Primary Purpose | Role in Privacy Management |
| --- | --- | --- |
| **Identify-P** | Develop understanding of processing activities and associated risks | Build inventory, data maps, context, and impact identification |
| **Govern-P** | Establish how the organization manages privacy risk | Policies, risk strategy, accountability, training, and oversight |
| **Control-P** | Develop and implement data processing activities to manage risks | Support individuals in exercising choices and rights; manage processed data |
| **Communicate-P** | Enable the organization and individuals to understand how data is processed and related risks | Notice, transparency, and appropriate communication |
| **Protect-P** | Protect data from unauthorized access, use, disclosure, or alteration | Access control, data protection, security, and incident handling |

This lesson focuses on Identify-P and Govern-P. The two Functions are closely tied to the remaining ones: Identify-P provides the understanding needed to select appropriate Control-P, Communicate-P, and Protect-P activities; Govern-P establishes how the organization makes decisions, allocates resources, and oversees the entire program.

**Do not treat the five Functions as five linear stages.** They reinforce one another and iterate. A purpose change, new vendor, incident discovery, or new data subject request may require updating the inventory, re-assessing risks, and revising policies.

### Core, Profiles, and Implementation Tiers

The NIST Privacy Framework also includes components to help tailor the framework to context:

- **Core:** organizes privacy outcomes into Functions, Categories, and Subcategories.
- **Profiles:** express current or target outcomes selected by the organization based on needs, obligations, strategy, and risk tolerance.
- **Implementation Tiers:** describe the rigor, repeatability, and integration of how the organization manages privacy risk.

Organizations can compare Current Profile against Target Profile to identify gaps. A higher Tier should not be treated as legal certification or automatic proof that all processing activities are compliant.

## 3. Identify-P: Understanding Data, Context, and Processing Ecosystem

Identify-P helps an organization develop an understanding of data processed, business environment, processing ecosystem, and related privacy risks. A system diagram showing only database or service names is rarely enough. You need to know **what data, whose, for what purpose, where it travels, who can access it, and what could happen to individuals**.

In the Core of NIST Privacy Framework 1.0, Identify-P has four Categories:

| Category | Practical Question | Common Outputs |
| --- | --- | --- |
| **ID.IM-P — Inventory and Mapping** | What systems, data, components, flows, and interactions exist? | Data inventory, data-flow map, system/component inventory |
| **ID.BE-P — Business Environment** | What are the organization's goals, roles, needs, and requirements? | Business descriptions, purposes, requirements, stakeholders |
| **ID.DE-P — Data Processing Ecosystem** | Who participates in processing, and what are the relationships and dependencies with them? | List of controllers/processors/recipients/vendors and transfer flows |
| **ID.DP-P — Data Processing** | How is data processed and how might processing affect individuals? | Activity inventory, purpose mapping, processing risks and impacts |

The identifiers above are Category IDs from NIST Privacy Framework Core 1.0. When an organization adopts a framework version or updated guidance, it must use the exact version documentation approved in its program.

### 3.1. ID.IM-P — Inventory and Mapping

**Inventory** answers “what exists”; **mapping** answers “how they connect and exchange data”. Both must go together.

A useful inventory may include:

- Systems, applications, APIs, databases, tables, object storage, search indices, and feature stores;
- Personal data categories and derived data;
- Collection sources, storage locations, access points, export paths, and deletion points;
- Technical components, service accounts, SDKs, jobs, and pipelines;
- Access permissions by role, purpose, and data field;
- Development, test, staging, production, analytics, and backup environments.

A good data map shows **paths and trust boundaries**, not just a server list:

~~~mermaid
flowchart LR
    U[User] --> WEB[Web/Mobile App]
    WEB --> API[API Gateway]
    API --> S[Customer Service]
    S --> DB[(Customer DB)]
    S --> Q[Event Queue]
    Q --> N[Notification Service]
    N --> V[Email Provider]
    DB --> A[Analytics Pipeline]
    S --> L[Audit / monitoring]
    DB --> B[Backup]
    DS[Data subject request] --> R[Privacy Operations]
    R --> S
    R --> A
    R --> V
    R --> B
~~~

**Example:** An application displays email only on the profile page, yet email also appears in the event queue, analytics, crash reports, file exports, and provider copies. If the inventory relies solely on the UI, the organization will miss places where access must be restricted or data deleted.

### 3.2. ID.BE-P — Business Environment

You cannot evaluate whether a data field is necessary without knowing the business context and desired outcome. This Category encourages understanding:

- Business goals, products, services, and processes;
- Stakeholders, users, customers, employees, and vulnerable groups;
- Requirements from individuals, customers, partners, and the organization;
- Contractual obligations, legal requirements, and applicable policies;
- Operational constraints, risk tolerance, and leadership priorities;
- How privacy aligns with business objectives and product design.

For example, a requirement to “analyze user behavior to improve the product” must be clarified: which behaviors, at aggregate or individual level, over what timeframe, supporting which decisions, and can the goal be met without retaining identifiers?

**The output should be specific, verifiable purposes**, not vague phrases like “analytics”, “personalization”, or “improve experience” across every activity.

### 3.3. ID.DE-P — Data Processing Ecosystem

Data rarely stays inside a single system. The processing ecosystem may include:

- Internal units and organization-operated systems;
- Cloud, analytics, email, payment, AI/ML, and support providers;
- Subprocessors, integration partners, and data recipients;
- Public data sources or third-party sources;
- APIs, webhooks, SDKs, event buses, and data exchange services;
- Storage/processing locations and cross-border data transfer paths.

For each party, understand their **actual role**, data received, purposes, usage rights, onward sharing potential, retention, deletion, and incident responsibilities. A “vendor” label in a contract does not automatically dictate legal role. Party roles must be determined based on actual activities and applicable regulations.

A participant table:

| Participant | Data Received | Purpose | Role/Relationship to Clarify | Control Question |
| --- | --- | --- | --- | --- |
| Customer Service | Profiles and support requests | Service operations | Decides purpose or internal processing depending on structure | Who has permission to view sensitive fields? |
| Cloud Provider | Stored data and technical metadata | Infrastructure | Processing relationship per contract and practice | Processing regions, subprocessors, backups, and deletion? |
| Analytics Vendor | Events and user attributes | Measurement | Own role and purpose need evaluation | Cross-tracking or data reuse? |
| Support Vendor | Forwarded ticket content | Customer support | Processor/recipient depending on actual setup | Who can view, download, and store separately? |

### 3.4. ID.DP-P — Data Processing

This Category centers on **actual processing operations** and their impacts. Review the entire chain:

1. Collecting or receiving data;
2. Recording, normalizing, classifying, and linking;
3. Querying, analyzing, scoring, inferring, or using;
4. Transferring, sharing, publishing, or granting access;
5. Retaining, backing up, long-term archiving;
6. Modifying, restricting, anonymizing/pseudonymizing;
7. Deleting, destroying, or ceasing processing.

A processing activity can generate new data. For example, a system does not collect “financial risk level” directly, yet infers a score from transaction history. That score can still affect individuals and must be inventoried, assigned a purpose, access-restricted, and impact-assessed.

**Core question:** What impacts could this activity create for individuals, even when the organization only processes a reference ID or inferred data?

## 4. Govern-P: Establishing How the Organization Governs Risk

Once data and processing activities are known, the organization needs a decision system: who is accountable, what criteria apply, when approval is required, what staff must do, what risks are accepted, and who monitors.

In the Core of NIST Privacy Framework 1.0, Govern-P has five Categories:

| Category | Content | Common Outputs |
| --- | --- | --- |
| **GV.PO-P — Governance Policies, Processes, and Procedures** | Privacy governance policies, processes, and procedures | Internal privacy policy, procedures, standards, and approval gates |
| **GV.RM-P — Risk Management Strategy** | Privacy risk management strategy | Risk appetite/tolerance, priorities, acceptance criteria, and escalation |
| **GV.RR-P — Roles and Responsibilities** | Roles, responsibilities, and authorities | RACI, owners, approvers, points of contact, and decision rights |
| **GV.AT-P — Awareness and Training** | Awareness and training | Role-based training program, completion evidence, and comprehension assessments |
| **GV.MT-P — Monitoring and Review** | Monitoring and review | KPIs, audits, periodic reviews, exception handling, and improvement |

### 4.1. GV.PO-P — Governance Policies, Processes, and Procedures

Policies must translate principles into **concrete behaviors and decisions**. For example:

- Collect only fields needed for specified purposes;
- Do not send production data to analytics or AI vendors unless assessed;
- Default files and objects containing personal data to private;
- Do not log raw requests/responses without an approved need;
- Deletion requests have a workflow, SLA/policy, owner, and copy reconciliation;
- Changes to purpose, data categories, or recipients must trigger privacy review;
- Data incidents have containment, impact assessment, and notification procedures per applicable requirements.

High-level policies should be operationalized into engineering standards, design checklists, DPIA templates, CI/CD rules, contracts, and runbooks. If a policy only sits on a documentation portal without owners, checks, or consequences for violations, it rarely produces effective control.

### 4.2. GV.RM-P — Risk Management Strategy

Risk management strategy defines how the organization views, prioritizes, and responds to privacy risks:

- Risk acceptance goals and principles;
- Criteria for assessing impacts on individuals, vulnerable groups, and the organization;
- Prioritization by severity, likelihood, scale, sensitivity, and irreversibility;
- Conditions for accepting, mitigating, avoiding, or transferring risk;
- Decision authority and escalation workflows;
- How privacy risk connects to enterprise risk, security risk, and product risk.

**Do not equate privacy risk with security risk.** Securely stored data that is over-collected, used for the wrong purpose, or retained too long still creates privacy risk. Conversely, a security breach can cause privacy harm even when the organization had a valid processing purpose.

Example: Analytics uses pseudonymous IDs yet tracks an individual across multiple apps. Security controls may block outsiders from accessing it, but privacy questions around behavioral linking and user expectations still require separate evaluation.

### 4.3. GV.RR-P — Roles and Responsibilities

A privacy program needs to know who:

- Determines purposes and means of processing;
- Is accountable for data and systems;
- Designs, implements, and tests permissions and technical safeguards;
- Reviews impacts, provides legal advice, and audits;
- Receives, coordinates, and responds to individual requests;
- Manages vendors, contracts, and subprocessors;
- Has authority to accept or escalate residual risk.

**Accountability** requires showing who decided what, based on what information, when, and whether verification mechanisms exist. Saying “the team is responsible” is usually insufficient without designated owners and decision authority.

### 4.4. GV.AT-P — Awareness and Training

Training should match job duties:

| Group | Relevant Content |
| --- | --- |
| Product/Business | Purposes, choices, transparency, journey risks, and product changes |
| Developer/Architect | Data minimization, field authorization, logs, APIs, retention, SDKs/vendors, and privacy tests |
| Data Scientist/ML Engineer | Dataset lineage, train/test leakage, model memorization, feature stores, and test data |
| Support/Operations | Request verification, access permissions, ticket handling, exports, and secure communication |
| Procurement/Vendor Manager | Due diligence, processor roles, subprocessors, data transfers, and deletion |
| Executive/Decision Owner | Risk appetite, DPIA, accountability, incidents, and risk acceptance |

Do not measure only course completion rates. Test practical application: do developers recognize PII in logs, do support staff know how to route deletion requests, and does procurement check subprocessors and retention?

### 4.5. GV.MT-P — Monitoring and Review

Govern-P needs mechanisms to monitor whether policies and processes actually work:

- Periodically update inventories/data maps;
- Track changes to purposes, data, systems, and vendors;
- Inspect access, exports, sharing, logs, and retention;
- Track DSRs/DSARs, overdue requests, complaints, and rework;
- Review KPIs and exceptions;
- Re-review DPIAs upon changes or new risks;
- Verify effectiveness of corrective actions after incidents;
- Report to authorized leadership and update strategy.

A review is valuable only when it has **scope, evidence, findings, owners, due dates, and decisions**. Meeting minutes without actions or decisions are insufficient to prove risk is managed.

## 5. Combining Identify-P and Govern-P in a Cycle

~~~mermaid
flowchart TD
    A[ID.BE-P: Context and purposes] --> B[ID.IM-P: Inventory and data map]
    B --> C[ID.DE-P: Processing ecosystem]
    C --> D[ID.DP-P: Processing activities and impacts]
    D --> E[Govern-P: Policies and risk strategy]
    E --> F[Roles, training, and monitoring mechanisms]
    F --> G[Controls, decisions, and actions]
    G --> H[Measurement and review]
    H -->|Changes or gaps detected| B
    H -->|Update goals/context| A
~~~

This cycle illustrates interaction; it does not enforce a rigid single-pass sequence. For instance, a new contract with a cloud provider can immediately alter ID.DE-P, trigger Govern-P vendor review policies, and require updating the data map.

### Example Output Mapping

| Identify-P Finding | Govern-P Decision |
| --- | --- |
| Email discovered in APM logs | Logging policy prohibits raw PII; platform owner must implement redaction and tests |
| Children's data discovered being sent to vendor | Risk strategy requires high-level review; procurement/privacy owner inspects recipient |
| Data discovered copied to backups without clear expiry | Retention policy and DBA accountability issued; restore checks implemented |
| New API discovered returning extra sensitive fields | Change management triggers review; CI tests allowlists and field authorization |
| Deletion rights found not propagating to vector store | ML/search owner adds deletion workflow and reconciliation evidence |

## 6. From Framework to Product: Learning Platform Example

Suppose a learning platform has student, parent, teacher, and support staff accounts. The system records profiles, learning progress, message contents, contact information, and some analytics data.

### 6.1. Applying Identify-P

**ID.BE-P:** Identify purposes including account creation, course delivery, user support, notifications, and product quality measurement. Advertising or profiling purposes, if any, must be examined separately.

**ID.IM-P:** Inventory Account, Learning, Support, Notification, and Analytics services; databases, caches, event queues, mobile SDKs, logs, backups, search indices, and reports.

**ID.DE-P:** Document cloud provider, email provider, analytics provider, support tools, and content partners; identify actual data received, processing locations, subprocessors, and access rights.

**ID.DP-P:** Describe each operation such as profile creation, progress recording, completion level inference, notification sending, report exporting, access/deletion request handling, and backups.

### 6.2. Applying Govern-P

- **GV.PO-P:** Issue a standard to send only minimal analytics events; do not send message contents, documents, or full email addresses unless needed for measurement.
- **GV.RM-P:** Prioritize risks involving children's data, private communications, cross-linked data, and bulk exports.
- **GV.RR-P:** Designate Product Owner, Data Owner, service owners, privacy lead, and vendor owners; specify who approves purpose changes.
- **GV.AT-P:** Train developers on API field authorization, support on data request rights, and procurement on subprocessors.
- **GV.MT-P:** Quarterly reconcile inventory against cloud, SDK, and vendor configurations; monitor DSR deadlines, log scans, and post-retention deletion.

### 6.3. Verifiable Deliverables

| Deliverable | Related Function/Category | How to Verify |
| --- | --- | --- |
| Data inventory and flow diagram | ID.IM-P | Reconcile against code, schemas, cloud resources, and vendors |
| Purpose and context list | ID.BE-P | Business owners confirm each purpose |
| Vendor/recipient register | ID.DE-P | Reconcile contracts, traffic, and subprocessors |
| Processing activity register | ID.DP-P | Review each collection, use, sharing, retention, and deletion operation |
| Privacy policy/processes | GV.PO-P | Check owner, version, and enforcement mechanisms |
| Risk register and risk appetite | GV.RM-P | Review prioritization and residual risk decisions |
| RACI/decision log | GV.RR-P | Verify authorities and actual owners |
| Training evidence | GV.AT-P | Test comprehension through role-based exercises |
| Review/KPI/audit records | GV.MT-P | Verify findings have actions closed with evidence |

## 7. Designing Data Inventories and Processing Registers

An inventory should be detailed enough to support decisions without turning into a second personal data warehouse.

### 7.1. Data Inventory Template

| Metadata Field | Content |
| --- | --- |
| Asset ID | Unique asset or system identifier |
| System / component | Application, service, table, queue, bucket, or SDK name |
| Data category | Data category, e.g., contact, transaction, health, behavioral |
| Data subjects | Users, children, parents, employees, or other groups |
| Source | Direct, internal, vendor, or public source |
| Purpose reference | Approved purpose ID |
| Data owner | Role accountable for the data |
| Processing locations | Storage locations, processing locations, regions |
| Recipients | Services, vendors, or recipients |
| Access model | Roles, field-level permissions, service accounts |
| Retention/deletion | Triggers, duration, exceptions, deletion paths |
| Evidence reference | Data contracts, diagrams, tests, reviews, and decisions |

There is no need to copy email values, names, or ID numbers into the inventory. Usually **data categories and reference locations** are sufficient. If sample data must be stored for proof, protect it like identifiable personal data.

### 7.2. Processing Activity Register Template

| Activity ID | Activity | Purpose | Data | Individuals | Participants | Retention | Rights/Measures |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PA-01 | Create student profile | Deliver learning service | ID, display name, minimal contact channel | Students | Account Service | Per account policy | Access control, edit/delete |
| PA-02 | Send notifications | Essential activity alerts | Contact endpoint, notification type | Students/parents | Notification, email provider | Per operational requirement | Payload minimization, vendor controls |
| PA-03 | Usage analytics | Measure feature quality | Event code, timestamp, feature group | Users | Analytics service/vendor | Per measurement purpose | Restricted ID, consent/choice where applicable |

Rows in the table are illustrative. Purposes, lawful bases, retention, roles, and applicable conditions must be determined for the actual system; do not copy examples as legal decisions.

## 8. Govern-P in Policy and Decision Design

An effective Govern-P program should translate each principle into **policy statements, procedures, owners, controls, and evidence**.

### Linkage Template

| Policy Statement | Procedure/Control | Owner | Evidence |
| --- | --- | --- | --- |
| Do not log personal data unnecessarily | Structured logging allowlist, marker scan | Platform owner | Log configuration, test results |
| Process data only for approved purposes | Purpose register, change review | Product/Data owner | Approval records, processing register |
| Third parties receive data strictly within scope | Vendor review, data contract, egress controls | Vendor owner | Contract, payload tests, review |
| Expired data must be handled per policy | Scheduled deletion, downstream reconciliation | Data owner/DBA | Deletion reports, restore tests |
| Individual rights are received and fulfilled | DSR workflow, deadline engine, case owner | Privacy Operations | Case metadata, completion evidence |
| Significant risk changes must be evaluated | DPIA screening and change gate | Privacy lead | DPIA, risk decisions, release approvals |

### Managing Exceptions

Not all exceptions can be avoided, but exceptions must be controlled:

- Describe the request and why standard policy cannot be met;
- Record affected data, systems, individuals, and purposes;
- Assess risks and compensating controls;
- Assign an owner, approver, and expiration date;
- Track expiry dates and closure conditions;
- Do not auto-renew or copy exceptions across systems.

A “temporary” exception without an end date or review becomes an unapproved de facto policy.

## 9. Connecting Identify-P/Govern-P with DPIA/PIA

**DPIA/PIA** needs inputs from Identify-P:

- Description of context and purposes;
- Map of flows, data, and affected individuals;
- Ecosystem of participating parties;
- Processing operations, scale, and sensitive data;
- How activities may impact individuals.

Govern-P turns the assessment into decisions:

- Who owns each risk and safeguard?
- What criteria determine acceptable risk?
- Who approves, and when is escalation or consultation required?
- What conditions must be met before release?
- When must the DPIA be re-reviewed?
- Who tracks open actions?

~~~mermaid
flowchart TD
    A[Identify-P: context / inventory / ecosystem / processing] --> B[Privacy risk assessment]
    B --> C[DPIA / PIA]
    C --> D[Govern-P: policy and risk strategy]
    D --> E[Roles, owners and approvals]
    E --> F[Controls and action plan]
    F --> G[Tests and evidence]
    G --> H[Monitoring and review]
    H -->|Changed data/purpose/vendor| A
    H -->|New or changed risk| B
~~~

For example, if an inventory uncovers precise geolocation being sent to an advertising SDK, a DPIA must evaluate purpose, linkability, and impact. Govern-P must specify who has authority to halt the flow, who reviews the contract, who replaces the SDK, and who verifies post-deployment evidence.

## 10. Metrics to Verify Identify-P and Govern-P Work

Do not just count documents or training sessions. Metrics should show whether the inventory is trustworthy, accountability is clear, and findings are resolved.

| Group | Suggested Metric | Meaning |
| --- | --- | --- |
| Inventory | Percentage of systems/flows with confirmed owner and data map | Measures coverage and currency |
| Data lineage | Number of flows missing clear recipient or retention | Finds blind spots in the ecosystem |
| Purpose governance | Percentage of purposes with owner and approval | Checks accountability |
| Vendor | Percentage of processors reviewed within cycle | Reduces external risk |
| Policy | Number of overdue or ownerless exceptions | Detects unenforced policies |
| Risk | Percentage of overdue DPIA actions and residual risk levels | Measures risk reduction capacity |
| Roles | Percentage of systems with clear owner and decision rights | Reduces accountability gaps |
| Training | Pass rate on role-based scenario assessments | Measures applied capability, not attendance |
| Monitoring | Percentage of findings with actions and closure evidence | Measures review effectiveness |
| Change review | Percentage of purpose/vendor/data changes triggering privacy review properly | Checks governance embedded in development |

### Metric Definitions Must Be Transparent

For example, “percentage of systems with a data map” must define:

- What is the denominator of all systems in scope?
- What counts as **having a data map**: a file existing, or owner-confirmed, version-accurate, and listing all recipients?
- When and on what cadence is it measured?
- Are decommissioned systems, systems under construction, or systems without personal data handled separately?

A high KPI can mask low quality if data maps are stale or omit new SDKs/queues. Combine coverage rates with sampling checks, document age, and post-review findings.

## 11. Common Confusions

| Confusion | Correct Understanding |
| --- | --- |
| Identify-P is just database inventorying | Must include context, ecosystem, flows, and processing activities with impacts |
| Govern-P is just writing a privacy policy | Includes risk strategy, roles, training, monitoring, and review |
| The two Functions are one-time steps | Must be updated iteratively as products, data, vendors, and regulations change |
| Having an inventory means processing is permitted | Inventory describes activities; purposes, lawful bases, and necessity still require assessment |
| Having a policy means controls are in place | Requires owners, implementation, testing, evidence, and exception handling |
| Security and privacy are the same | Security protects assets; privacy also examines whether processing is reasonable, necessary, transparent, and respects rights |
| Vendors are external so they are excluded from inventory | Ecosystem participants and sharing flows must be identified |
| A single KPI proves program effectiveness | Must examine data quality, test outcomes, residual risk, and individual impacts |
| High Tier or Profile equals compliance | They support planning and communicating maturity; they do not replace legal assessment |

## 12. Practical Implementation Roadmap

An organization lacking a full inventory can roll out incrementally:

### Phase 1 — Build the Foundation

- Pick a product or data flow with significant impact to start;
- Identify owners, objectives, stakeholders, and boundaries;
- Gather system diagrams, data tables, APIs, vendors, and storage locations;
- Build an initial inventory and explicitly flag unknown areas.

### Phase 2 — Assess and Govern

- Describe processing activities and purposes;
- Identify risks and affected individual groups;
- Establish policies, acceptance/escalation criteria, and RACI;
- Prioritize remediation actions by impact level.

### Phase 3 — Integrate with Development

- Embed minimization, field authorization, and retention requirements into design reviews;
- Add privacy reviews to change management;
- Integrate tests and evidence into CI/CD;
- Assess SDKs/vendors before granting data access.

### Phase 4 — Monitor and Expand

- Measure inventory currency and open actions;
- Sample-review data flows, access permissions, and recipients;
- Deliver role-based training grounded in real mistakes;
- Compare Current Profile and Target Profile;
- Expand to the next high-risk product or process.

Do not wait for a perfect inventory before fixing an obvious data exposure flow. When a significant risk is known, contain and remediate it while continuing to complete the broader picture.

## 13. Practical Scenario: Adding an AI Provider to Summarize Tickets

**Context:** The product team wants to integrate an external AI API to summarize support request contents. Ticket contents may contain emails, phone numbers, health details, or children's information entered by users.

### Applying Identify-P

1. **ID.BE-P:** Clarify the purpose as reducing ticket reading time; benefits can be measured by handling time and summary quality.
2. **ID.IM-P:** Identify that tickets reside in DBs, search indices, logs, caches, exports; identify the new API, prompts, responses, and telemetry.
3. **ID.DE-P:** Assess the AI provider, subprocessors, processing regions, prompt retention, use of data for service improvement, and deletion capability.
4. **ID.DP-P:** Describe text extraction, field masking, prompt sending, summary receiving, result storage, and staff review.

### Applying Govern-P

1. **GV.PO-P:** Policy requires review before sending ticket contents to an AI vendor; send only approved fields.
2. **GV.RM-P:** Assess risks of exposing sensitive content, inferences about children, secondary sharing, and inaccurate summaries.
3. **GV.RR-P:** Identify product owner, AI service owner, privacy reviewer, security reviewer, and vendor owner.
4. **GV.AT-P:** Train staff that summaries may be inaccurate and sensitive data must never be manually copied into prompts outside approved workflows.
5. **GV.MT-P:** Monitor payloads, access, redaction failures, retention, vendor changes, and complaints.

### Illustrative Design Decisions

| Option | Benefit | Risk / Question | Required Evidence |
| --- | --- | --- | --- |
| Send full ticket | Summary has full context | Exposes unnecessary data; vendor retains prompts | Do not select without assessment and valid basis |
| Mask identifier fields before sending | Reduces direct exposure | Free-text content may still identify individuals | Redaction tests, sample scans with synthetic data |
| Send only the excerpt needing summary | Reduces data volume | May lack context | Prompt scope, quality tests |
| Process with internal model | Stronger infrastructure control | Still carries log, checkpoint, access risks | Inventory, threat model, access tests |
| Switch to labels/metadata without content | Significantly reduces data | May not meet product quality | A/B or utility evaluation |

The team should not assume masking a few fields justifies sending entire free-text payloads freely. Inspect free-text fields, prompt templates, responses, logs, and recipient retention. If adequate controls cannot be proven, narrow the feature or defer integration.

### Self-Assessment Questions

1. Which Identify-P Category does the AI vendor receiving ticket prompts fall under, and what else must be documented?
2. Who is responsible for approving the purpose and data sent to the provider?
3. If a telemetry SDK automatically sends prompts even though code only forwards summaries, how must inventory and governance be updated?
4. Into which controls and evidence should a “no PII sent” policy be translated?
5. When the vendor changes subprocessors or retention, which two Functions require re-review?

## 14. Checklist for Applying Identify-P and Govern-P

| Group | Verification Question | Output Evidence |
| --- | --- | --- |
| ID.BE-P | Are purposes, needs, stakeholders, and requirements clear? | Business context, purpose register |
| ID.IM-P | Have systems, data, components, flows, and copies been inventoried? | Asset inventory, data-flow map |
| ID.DE-P | Have all vendors, recipients, subprocessors, and dependencies been identified? | Ecosystem register, vendor reviews |
| ID.DP-P | Have collection, use, inference, sharing, retention, and deletion along with impacts been described? | Processing activity register, risk scenarios |
| GV.PO-P | Do policies/procedures have owners, versions, and enforcement mechanisms? | Policy, standard, runbook |
| GV.RM-P | Are strategy, prioritization thresholds, and risk acceptance authorities defined? | Risk strategy, risk register, decision log |
| GV.RR-P | Are accountable owners and approvers defined? | RACI, owner register |
| GV.AT-P | Is training role-based and comprehension measured? | Training plan, scenario assessment |
| GV.MT-P | Are reviews, KPIs, audits, exception handling, and improvement actions in place? | Monitoring reports, CAPA, review minutes |
| Integration | Do data/vendor/purpose changes trigger inventory and DPIA updates? | Change management evidence |

## 15. Key Takeaways

- **Identify-P helps organizations understand data and processing activities:** business context, inventory and mapping, participant ecosystem, processing methods, and impacts.
- **Govern-P helps organizations manage risks accountably:** policies, strategy, roles, training, monitoring, and review.
- **Inventory must accompany data flows and purposes.** A database list alone does not show who receives data or what impacts may occur.
- **Governance must turn into action.** Every policy needs an owner, controls, evidence, exception handling, and authorized decision-makers.
- **Both Functions interact continuously with DPIAs and other privacy Functions.** When purposes, data, vendors, or systems change, re-identify and re-govern risks.
- **The Framework supports organizational decision-making and improvement.** A Profile, Tier, or checklist alone does not replace evaluating legal obligations, individual rights, or real-world control effectiveness.
