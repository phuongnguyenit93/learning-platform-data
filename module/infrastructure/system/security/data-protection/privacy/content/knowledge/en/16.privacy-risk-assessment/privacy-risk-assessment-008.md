# Risks from Architectural Changes

A learning platform previously ran as a monolith, storing learner profiles and grades inside one internal database. Engineering decides to split into microservices, emit learning events onto a message broker, push data into a data warehouse, and call an external AI service to recommend study paths. Performance-wise, the new architecture may improve. Yet previously grade data sat solely inside Learning Service; now it appears in events, error queues, logs, analytics stores, feature stores, and possibly partner integrations. **Every change to paths, copies, recipients, or processing purposes can shift privacy risks—even when no cyberattack occurs.**

This lesson belongs to the **Privacy Risk Assessment** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Its focus is **privacy risks introduced by architectural change**: detecting changes impacting personal data, before/after modeling, analyzing consequences to data subjects, designing controls, and determining when to review or update impact assessment records. It connects Privacy by Design, purpose limitation, minimization, transparency, lawful basis, consent, sharing, retention, deletion, and subject rights.

> **Core thesis:** “No user-facing feature change” **does not mean** “no change in personal data processing”. When altering architecture, ask: **what data crosses new boundaries, who can view or use it, where/how long else does it persist, does it change purpose or rights execution, and what evidence proves boundaries remain effective?**

## 1. Learning Objectives

After studying, you can:

1. Explain why a technical architectural change can introduce **new privacy risks** even while business features remain unchanged.
2. Distinguish information security risks from risks to data subjects' rights, autonomy, and interests.
3. Map architecture and data flows **before–after** change: sources, copies, transformations, access rights, recipients, storage locations, and retention.
4. Identify characteristic risks of microservices, event streaming, data lakes, cloud, multi-tenancy, SDKs, AI/ML, APIs, and third-party systems.
5. Build **impact review triggers** prior to deployment or when processing risk shifts.
6. Use risk scenarios, impact scales, and likelihood prudently; separate inherent risk from residual risk.
7. Design concrete controls: purpose binding, minimal data, tenant isolation, schema contracts, retention, cross-system deletion, consent gates, audit, and reconciliation.
8. Embed risk assessment into ADRs, pull requests, CI/CD, canaries, production monitoring, and vendor governance.
9. Write test cases covering stale events, replays, restores, out-of-scope sharing, and “no security breach yet privacy impact exists” situations.
10. Recognize limits of automated checks: technical checks support decisions yet **do not replace** conclusions on applicable law and human impact.

## 2. What Is a Privacy-Relevant Architectural Change?

**Architectural change** is modifying system structure, components, relationships, data flows, control planes, or operations. It can happen without showing up in the UI.

Examples:

| Change | What is touted | Overlooked privacy question |
| --- | --- | --- |
| Monolith → microservices | Better scalability | What new copies, service tokens, events, and owners appear? |
| Sync REST → event bus | Service decoupling | How long do payloads stay in queues, DLQs, replays, and new consumers? |
| Database → data lake | Faster analytics | Could data from separate purposes be joined and reused? |
| On-prem → new cloud region | Lower cost | Do processing location, recipients, admin rights, and data transfers change? |
| Single-tenant → multi-tenant | Operational savings | Is there risk of cross-org reads, exports, or analytics? |
| Integrating SDK/AI vendor | Faster feature launch | Where is data sent, stored, reused, or inferred? |
| Adding caches and search indices | Faster queries | Do edits/deletions update these copies too? |
| Adding observability | Easier diagnostics | Do logs/traces carry emails, submissions, or tokens? |
| Changing backup policy | Better recovery | Does it create longer-lived copies and resurrect old states? |

Not **every** architectural change causes high risk or mandates identical assessment procedures. The first step is **screening change scope and impact**; then determine assessment depth per law, risk level, and organizational process.

### 2.1. Distinguish Minor Changes from Material Ones

Updating a stats UI without shifting sources, purposes, recipients, or permissions may carry low privacy impact. Conversely, a single config line `collectAllEvents: true` can trigger large-scale collection. **Lines of code do not measure privacy risk.**

## 3. How Does Privacy Risk Differ from Security Risk?

**Security risk** typically examines loss of confidentiality, integrity, and availability from unauthorized access, alteration, or disruption. **Privacy risk** is broader: even “technically authorized” processing can cause unwanted impacts on individuals if purpose, collection volume, duration, transparency, or control mechanisms fall short.

| Situation | Necessarily a security incident? | Privacy risk can still exist |
| --- | --- | --- |
| Learner data sent to vendor over TLS API | No | New recipient/purpose unassessed; notice lacking |
| ETL joins grades with ad behavior using valid service account | No | Purpose misuse, unexpected classification and profiling |
| Logs store emails and sensitive payloads longer than planned | No attacker needed | Increased retention and exposure surface |
| Tenant A sees Tenant B grades due to IAM bug | Yes | Simultaneously a privacy and security breach |
| Cannot delete data in feature store | No | Data subject rights unfulfilled |
| Model mispredicts, costing learner a scholarship | Possibly no | Unfair decision, inferred data, and missing explanation |
| Well-encrypted warehouse yet every analytics staffer can view | Not necessarily breached | Access permissions overly broad for purpose |

**NIST Privacy Framework** guidance treats privacy risk management as protecting individuals within organizational risk governance; risk registers must not be limited to CVEs or pentest findings.

## 4. Center Individuals Rather Than Scoring Only Company Losses

A common error in risk assessment is asking only: “Will the company get fined?” What matters more is **who is affected and how**.

Consequences worth examining:

- Exposure of grades, health records, contact info, or private learner files.
- Excessive tracking or behavioral linkage across unexpected contexts.
- Inferences about learning ability, personal situation, or traits.
- Marketing, denied opportunities, or disparate treatment from flawed/incomplete data.
- Loss of ability to decline, withdraw consent, access, fix, or delete.
- Unaware who receives data or lacking objection channels.
- Children's or vulnerable people's data processed out of context.
- Prolonged impact as data gets copied, retained, or restored back.

Impacts can be **intangible**: reduced autonomy, pressure, lost privacy, reputational harm, difficulty proving rights, or eroded trust. Never score “low” solely because monetary loss is unquantified.

## 5. Legal Basis and Reference Documents

### 5.1. Vietnam: Personal Data Processing Impact Assessment Dossier

**Law on Personal Data Protection No. 91/2025/QH15**, effective **01/01/2026**, regulates personal data processing impact assessment under **Article 21** and dossier updates under **Article 22**, along with applicable cases and entities.

**Decree 356/2025/NĐ-CP**, effective **01/01/2026**, details under **Articles 19–20** the contents, procedures for impact assessment dossiers, and updates. Key aspects relevant to architectural changes include:

- Describing **purposes, data categories, processing activities, and data flow diagrams**;
- Data protection plans, **system design diagrams**, consent capture methods where relevant, retention/deletion/destruction;
- Compliance assessment, impacts and risks, unintended consequences, measures to reduce/eliminate;
- Updating dossiers upon changes according to **corresponding statutory triggers and deadlines**.

A project migrating from a single DB to an event bus or cloud can render **diagrams, processors, purposes, flows, retention/deletion policies, or safeguards in the dossier inaccurate**. Assess whether dossier updates and related procedures are needed, never skipping with “this is just an infra change”. **Do not assume every architectural change carries the exact same update deadline**; periodic vs. immediate update cases have specific statutory conditions.

### 5.2. GDPR: Article 25 and DPIA under Article 35

Under **GDPR**:

- **Article 25** requires data protection by design and by default.
- **Article 35(1)** requires a DPIA **prior to processing** when a type of processing is likely to result in a **high risk** to individuals' rights and freedoms, considering nature, scope, context, purposes, and new technologies.
- **Article 35(7)** lists assessment elements: processing description, necessity/proportionality, risks, and mitigation measures.
- **Article 35(11)** requires review where necessary, at least when processing risk changes.
- **Article 36** relates to prior consultation with the supervisory authority under prescribed conditions; it cannot be replaced with an arbitrary checkbox in Jira.

A GDPR DPIA **is not identical in scope, triggers, content, or procedure** to Vietnam's impact assessment dossier. Products serving multiple regions must determine **which law actually governs which activity**.

### 5.3. Technical Reference Documents

The NIST Privacy Framework is a **voluntary** toolkit helping organizations identify and govern privacy risk; it does not itself certify compliance. It helps organize identify, govern, control, communicate, and protect functions.

This lesson is academic, technical, and operational guidance; not legal rulings for a specific firm. Real deployments must verify applicable statutes, contracts, and activity specifics.

## 6. Define the “Unit of Change” Before Assessing

Do not use a pull request title as sole scope. Assessment should examine a structured **architecture change unit**:

| Component | Example |
| --- | --- |
| `changeId` | `ARCH-PRIV-008` |
| Feature/flow | Stream learning progress to analytics pipeline |
| Before change | Internal Learning DB, direct API reads |
| After change | DB → event broker → ETL → warehouse → model |
| Purpose | Learning reports, with risk of expanding to ads |
| Data categories | Student ID, course ID, grades, time events |
| Subject groups | Learners, including children if product serves them |
| Parties | Controller, cloud provider, data processor, vendor |
| Environments/regions | Production, backups, processing regions |
| Policy changes | Access rights, consent, retention, deletion |
| Dependencies | SDKs, ETL, CRM, BI, DSAR rights |
| Decision-makers | Product/data/privacy/security/engineering owners |

The **right unit of assessment** is usually **affected processing activities and data**, not simply a repository, pod, or microservice.

### 6.1. Distinguish *Change Delta* from Current State

Assess:

- **Before:** what was designed, approved, and currently runs;
- **After:** how data will actually flow, where it sits, and new actions;
- **Delta:** changes in boundaries, data, recipients, purposes, duration, rights, and controls;
- **Cumulative impact:** multiple small changes combining into larger data/processing power.

A migration keeping the exact logical diagram yet expanding a service account from one table to the entire warehouse remains a **material risk change**.

## 7. Mapping Before–After Data Flows

### 7.1. Before Change

```mermaid
flowchart LR
    U["Learner"] --> A["Learning Monolith"]
    A --> DB[("Learning DB")]
    DB --> R["Restricted internal reports"]
    A --> N["Transactional email when needed"]
```

### 7.2. After Change

```mermaid
flowchart LR
    U["Learner"] --> API["Learning API"]
    API --> DB[("Learning DB")]
    API --> B["Event Broker"]
    B --> DLQ["Dead-letter Queue"]
    B --> ETL["Stream ETL"]
    ETL --> WH[("Data Warehouse")]
    WH --> BI["BI Dashboard"]
    WH --> FEAT["Feature Store"]
    FEAT --> AI["AI/ML Service"]
    AI --> V["External Processor if used"]
    DB --> BACK["Backup / Replica"]
    API --> OBS["Logs / Traces"]
    B --> OBS
    ETL --> OBS
```

Not every arrow above is a violation. Yet every **new node** raises questions: which data, why needed, who has access, for what purpose, kept how long, how deleted and recovered?

### 7.3. Delta Inspection Table

| Attribute | Before | After | What to assess |
| --- | --- | --- | --- |
| Data copies | Main DB | DB, broker, DLQ, warehouse, cache | Increases retention and exposure surface? |
| Recipients | Internal | Internal + new processor | Roles, contracts, transparency, locations |
| Purposes | Track study | Track + analytics + prediction | Purpose expansion / lawful basis? |
| Identifiers | Backend student ID | ID appears across many events | Linkability and inference risks? |
| Access rights | Academic team | Data engineers/analysts/service accounts | Least privilege, tenant isolation? |
| Deletion | DB by ID | DB + queue + features + warehouse | Are deletion/restriction/replay complete? |
| Observability | Minimal API logs | Distributed traces | Over-logging payloads/PII? |

**Do not assess solely from diagrams drawn by architects.** Verify with event schemas, cloud configs, IAM roles, ETL rules, and observed staging data.

## 8. Classifying Architectural Change Triggers

Triggers should automatically route a change into **privacy impact screening**:

| Trigger | Example | Questions to clarify |
| --- | --- | --- |
| New data type | New SDK captures device ID or location | Needed, disclosed, with proper legal basis? |
| New purpose | Study grades used for job recommendations | Is new purpose compatible/permitted? |
| New recipient | Sending events to vendor | Roles, contracts, sharing conditions? |
| Region/cross-border shift | Enabling backup in another region | Transfer obligations and access shifts? |
| Identifier change | Replacing email with stable global ID | Increases cross-context linkage? |
| Data topology shift | Internal store → event bus | New copies/consumers/retention? |
| Permission change | Service account gets read across all tenants | Over-access and data isolation? |
| Retention change | Increasing logs from 7 to 180 days | Purpose, minimization, and deletion? |
| Scoring/decision shift | AI generates learner evaluations | Classification risk and explanation rights? |
| Deletion shift | Soft-delete instead of hard-delete | Do actual rights and retention change? |
| Backup architecture shift | New regional snapshots | Restores, surviving copies, and locations? |
| User group change | Adding minor learners | Extra protective conditions? |
| Scale expansion | One class → entire school | Scope/impact/headcount surge? |

**Trigger ≠ high risk conclusion.** A trigger mandates **structured review**. Accountable people decide severity, controls, and concrete obligations.

## 9. Microservices: Distributed Permissions and Data

Splitting a monolith into services can introduce risks:

1. **Broadened service permissions:** Notification Service account directly reads Learning DB instead of calling a data-minimized API.
2. **Ungoverned copies:** each service caches a profile copy for speed.
3. **Lost purpose context:** API has `purposeId`, downstream payloads retain only `studentId`.
4. **Forgotten tenants:** a new service omits tenant checks when reading unique IDs.
5. **Version drift:** Service A processed consent withdrawal; B still reads stale cache.
6. **Processor chains:** services invoke SDKs or vendors unlisted in data maps.
7. **Half-baked edits/deletions:** requests cross multiple services yet only one updates.

### 9.1. Controls

- **Data ownership:** define source of record and owner per data class.
- **Contract/API allowlists:** share only fields needed for approved purposes.
- **Service identity:** authenticate service-to-service and scope permissions per action/tenant.
- **Purpose binding:** enforce processing context in policy checks, not just logs.
- **Distributed rights orchestration:** execute edits, restrictions, deletions, and reconciliation at every sink.
- **Privacy review for new dependencies:** each added consumer gets data/purpose review.

Do not use microservice count as a privacy metric; what counts is **data paths, access holders, and real boundaries**.

## 10. Event Streaming: Data Persisting Where Nobody Remembers

Message brokers decouple services yet spawn multiple data lifecycles:

- Events **persisted durably** for consumers to read later;
- Topic retention may outlast expectations;
- Replication across regions or clusters;
- Dead-letter queues holding parse errors and sensitive payloads;
- Replays/backfills re-emitting data after subjects withdraw consent or request deletion;
- New consumers reading history for unassessed purposes;
- Schema evolution adding unnecessary personal fields.

### 10.1. Anti-Pattern and Minimal Contract

**Anti-pattern:**

```json
{
  "eventType": "LessonViewed",
  "studentEmail": "learner@example.test",
  "fullName": "Nguyen Demo",
  "fullSubmissionText": "private study notes",
  "courseId": "C-10",
  "eventTime": "2026-11-20T08:00:00Z"
}
```

A “lesson viewed” event rarely needs **full name, email, and entire submission text** for every consumer.

**More minimal example (synthetic):**

```json
{
  "schemaVersion": 4,
  "eventType": "LessonViewed",
  "subjectRef": "scoped-token-123",
  "tenantRef": "tenant-A",
  "purposeId": "learning_progress",
  "courseId": "C-10",
  "eventTime": "2026-11-20T08:00:00Z",
  "dataPolicyVersion": "purpose-policy-v8"
}
```

While `subjectRef` remains linkable to an individual, it still requires protection. A pseudonymous ID **is not automatically anonymous**.

### 10.2. Event Control Questions

- Do events truly need personal identifiers or just aggregate stats?
- Are topics, clusters, mirrors, and DLQs under governed retention?
- Do consumer ACLs restrict exact purpose, environment, and tenant?
- Does schema registry catch newly added sensitive fields?
- Can data subjects locate, fix/delete/restrict data in consumers and copies?
- Do replays check permissions and active states or apply proper exclusion rules?
- Is there evidence consumers updated after policy shifts, not just “event emitted”?

**Setting TTL on a topic alone does not handle copies already landed in warehouses, logs, vendors, or exports.**

## 11. ETL, Warehouses, and *Purpose Drift* Risk

ETL pipelines make repurposing data from Purpose A to Purpose B trivial.

Example:

- Study events measure progress in Learning Service;
- ETL joins them with emails and course purchase history;
- BI displays learner segments by grades and financial status;
- CRM uses outputs to send ads;
- Feature store feeds outputs into selection models.

Even if every hop uses valid accounts and encryption, the combined chain can exceed **disclosed scope, legal basis, or necessity**.

### 11.1. Pipeline Control Table

| Risk | Safeguard |
| --- | --- |
| Using `SELECT *` exports unneeded new fields | Schema allowlist at source and sink |
| Unassessed cross-purpose joins | Policy permitting joins by purpose and lineage |
| Exports lacking retention limits | TTL, data lifecycle, inventory, and owner |
| BI defaulting to cross-tenant access | Row-level security and purpose-based scoping |
| Pseudonymous data easily re-linked | Restrict mapping, permissions, and assess linkability |
| Analytics snapshots ignoring deletion | Per-subject delete/refresh pipelines and downstream updates |
| Backfills recreating restricted data | Exclusion conditions and write-time checks |
| Models using flawed/disputed features | Data quality, lineage, and update capability |

### 11.2. SQL Field-Restriction Example

```sql
-- Hypothetical example: select only fields needed for learning reports.
SELECT
    tenant_id,
    scoped_subject_id,
    course_id,
    completion_percent
FROM approved_learning_progress
WHERE tenant_id = :authorized_tenant
  AND processing_purpose = 'learning_progress';
```

SQL predicates are just one layer. You need **trusted `processing_purpose` sources, service roles, join restrictions, and sink policies**. If clients supply their own purpose parameter, the filter protects nothing.

## 12. Cloud Migration: Storage Regions, Infra Permissions, and Hidden Copies

Moving workloads to cloud or between regions requires separating:

- **Storage locations**: primary data, replicas, snapshots, CDNs, and logs;
- **Processing locations**: analytics, support, ops, or vendor access;
- **Providers**: cloud provider vs. other party responsibilities;
- **Admin rights**: service accounts, support access, break-glass;
- **Backups and recovery**: where snapshots sit, who can restore;
- **Diagnostic/log copies**: centralized telemetry possibly sitting in another region;
- **Cross-border transfers**: separate conditions and records assessed under applicable law when triggered.

### 12.1. Do Not Confuse DB Region with the Entire Data Flow

A DB in Region A does not prove **all data** stays in Region A. An observability tool may ingest traces in Region B; email or AI vendors may process elsewhere; backups replicate to Region C. Build a **per-flow residency/transfer map**, not a screenshot of one database setting.

**Using cloud is not inherently high risk**, nor is on-prem inherently safe. Assessments must rely on concrete data, permissions, purposes, parties, and safeguards.

## 13. Multi-Tenant Shifts and Organizational Boundaries

Moving from database-per-tenant to shared databases raises **cross-tenant data leakage** risks. On a learning platform, one learner may belong to multiple classes/schools while each organization's data holds distinct purposes and rights.

Checks required:

- Do all queries verify tenant on backend, or can clients self-declare?
- Is row-level security verified for both APIs and analytics/BI?
- Do cache keys include tenant and scope?
- Do object storage paths and signed URLs restrict subject/tenant?
- Do event partitions or topics enforce matching permissions?
- Do search indices support tenant isolation?
- Do exports and webhooks map to the exact receiving organization?
- Do staff with cross-tenant access have genuine need and audits?

A global ID does not grant global read permission. **Identifier keys and read authorization are two distinct concepts.**

## 14. SDKs and Third-Party Libraries: Small Changes Can Collect Big Data

Adding an analytics, crash-reporting, ad, or support SDK can:

- Capture device IDs, IPs, events, URLs, screen contents, or session replays;
- Execute **before** privacy choice screens;
- Send data to recipients missing from data maps;
- Create separate records with distinct retention and policies;
- Remote-update configs and alter payloads;
- Capture sensitive info entered in free text.

### 14.1. Lifecycle Controls for SDKs

1. Define real **purpose** and evaluate legal basis/processing conditions.
2. Inventory **which fields the SDK can capture**, not just vendor name.
3. Block initialization or transmission for purposes lacking valid choice.
4. Enable data-minimization modes and strip sensitive fields.
5. Test payloads on web/mobile across undecided, declined, consented, and withdrawn states.
6. Govern versions, remote configs, recipients, regions, and retention.
7. Upon ending purpose or vendor, halt collection and handle existing data per duties.

**A frontend consent flag fails** if the SDK fires auto-init events before the flag is checked.

## 15. AI/ML and Inferred Data: Risk Does Not Sit Only in Inputs

Adding recommendation or auto-grading models creates **new personal data** like predicted scores, dropout labels, or behavioral segments.

| Question | Why important |
| --- | --- |
| Which fields enter the model? | Using sensitive/unneeded data? |
| By whom are outputs stored? | Are features or scores linked to individuals? |
| What is the inference purpose? | Study advice or academic/advertising decisions? |
| Which external parties receive prompts, files, embeddings? | Vendors, rights, and retention must be assessed |
| Are inputs/outputs saved for training? | Secondary purpose needs checking |
| Is children's data involved? | Added risks and protective conditions |
| Do learners know and have inspection/correction paths? | Transparency, accuracy, rights |
| Does the model drive significant decisions? | May trigger special statutory assessment duties |

### 15.1. Misconceptions About Embeddings

An embedding vector lacking a user's name can still link to personal documents via metadata, indices, or similarity queries. When shifting search to a vector database, examine:

- Scope of metadata, join keys, and tenants;
- Ability to drop/delete vectors when source documents are deleted;
- Persistence in indices, caches, snapshots, and vendors;
- Content leakage via queries or generated outputs;
- Embedding regeneration after backfills;
- Rights to reuse data for model training or improvement.

Never claim “converted to embeddings so data is anonymous”.

## 16. Observability, Logs, and Traces: When Support Tools Spawn New Data Stores

Distributed tracing can carry URLs, query strings, headers, tokens, emails, or payloads to a central store. Risks get missed because developers treat logs as “non-product data”.

**Questions to ask:**

- Do logs capture request bodies holding submissions, emails, phone numbers, health info?
- Do traces contain `Authorization` or access tokens?
- Do logs track tenant/source purpose and enforce proper read permissions?
- Does log retention exceed diagnostic needs?
- Do processors/vendors receive logs or remote support tools?
- Do error logs copy payloads into Slack/tickets/screenshots?
- Upon deletion/restriction, are logs and derived stores reviewed per law and policy?

### 16.1. Redaction Before Emission

Prefer **not generating sensitive data** in logs. For technical logging, record error codes, protected correlation IDs, service names, and minimal metrics. Redacting after sending to vendors may already be too late.

Tests must simulate payloads with sensitive data and check **traces, error reporting, DLQs, and dashboards**, not merely the primary logger.

## 17. Backups, Retention, and Deletion Rights After Topology Shifts

Adding snapshots, replicas, caches, archives, or event replays increases the chance **data outlives its purpose** and hinders rights execution.

Example:

- Primary DB deletes email upon a valid request;
- Old events remain in broker, ETL re-runs;
- Warehouse recreates deleted data rows;
- Snapshot restored after an outage;
- Recently closed user reappears in CRM.

### 17.1. Necessary Lifecycle Controls

- Inventory all copies: production, search, caches, analytics, backups, vendors;
- Owner and retention per copy;
- Separate physical deletion, processing restriction, and grounded retention;
- Handle old events and backfills so data does not resurrect;
- Restore playbooks re-applying rights/consent decisions newer than snapshots;
- Reconcile requested vs. executed vs. verified;
- Contact channels and honest feedback to subjects.

Never run a single `DELETE users` and declare “deleted everywhere”. Conversely, not every backup permits record-level deletion; evaluate exact conditions and safeguards under applicable law.

## 18. Subject Rights When Data Becomes Distributed

An architectural change must be tested across at least four typical rights flows:

| Request | Architectural risk | Test |
| --- | --- | --- |
| Access/portability | New stores uninventoried; pseudonyms unfindable | Subject search plan, data map, and reliability |
| Rectification | Source fixed; cache/model/BI keep stale values | Lineage, versioning, and reconciliation |
| Withdraw/object/restrict | Queues or SDKs keep processing old states | Point-of-use checks and purpose-aligned sync |
| Deletion/termination | Data lakes, vendors, or replays recreate data | Deletion graph, proper tombstones/retention, and restore tests |

Rights and conditions for each request must reflect legal frameworks. Yet migrating architectures must never render existing rights impossible without assessment and mitigations.

### 18.1. Architectural Constraints to Design Early

- Stable, scoped subject IDs and protected mappings;
- Data lineage from source to copies/derivatives;
- Mechanisms to locate data by subject and purpose;
- Ability to halt processing at point of use;
- Ways to fix, delete, restrict, and reconcile across needed consumers;
- Managing choice effective timestamps and policy versions;
- Vendor APIs/contracts supporting rights execution;
- Controlled retention/backups.

If a data lake supports only monthly queries without locating data by subject, assess that risk **before** designing ETL to ingest personal data there.

## 19. Modeling Risk Scenarios by *Data Flow*

To avoid overly abstract evaluations, each risk needs **actor, data, path, condition, consequence, and control**.

**Scenario template:**

```text
WHEN  [architectural change/condition occurs]
AND   [control point is missing or inadequate]
THEN  [data/processing activity may exceed scope]
LEADS TO [specific impact on individuals]
DETECTED BY [evidence/testing/monitoring]
MITIGATED BY [controls and accountable owner]
```

Example:

> When adding a Marketing consumer to the `LearningProgressUpdated` topic while the topic still carries detailed grades, if the broker checks only topic-read permissions without purpose governance, marketing can build segments from grades **outside the assessed activity**. Consequently, learners face unexpected profiling/ad targeting. Mitigate via minimal-data events, consumer approvals, purpose policies, ACL governance, and pre-release negative tests.

### 19.1. Scenario Categories to Review

1. **Disclosure:** data reaches unauthorized recipients or other people.
2. **Purpose drift:** data used for secondary purposes lacking proper basis/scope.
3. **Overcollection:** capturing extra fields or overly granular tracking.
4. **Overretention:** copies persist past limits/criteria.
5. **Linkability:** joining sources raises identification or inference power.
6. **Inaccuracy:** flawed/stale data drives unsuitable decisions.
7. **Loss of agency:** unable to know, choose, withdraw, object, or exercise rights.
8. **Exclusion/unfair effect:** derived data impairs opportunities or benefits.
9. **Governance gap:** unclear controller, owner, or vendor accountability.
10. **Recovery drift:** replays/restores bring back invalid data/states.

## 20. Risk Scoring: Helpful Yet No Substitute for Judgment

An internal matrix can combine:

- **Likelihood (L)**: probability the scenario occurs given controls, complexity, and operational experience.
- **Severity (S)**: impact on **individual rights, freedoms, and interests**, weighing data types, linkability, vulnerable groups, headcount, and duration.

### 20.1. Example 1–5 Scale

| Level | Likelihood (L) | Impact (S) on subjects |
| --- | --- | --- |
| 1 | Very unlikely under current conditions, with control evidence | Brief inconvenience, very narrow scope |
| 2 | Unlikely, requires multiple simultaneous conditions | Limited, remediable impact |
| 3 | Possible, depends on processes/systems | Clear effect on data control or rights |
| 4 | Likely in certain flows, weak control points | Major, prolonged impact, or hits vulnerable groups |
| 5 | Near certain in specific flows or observed repeatedly | Severe/hard-to-remediate harm, significant effects |

Illustrative calculation:

```text
inherent_score = likelihood_before_controls * severity
residual_score = likelihood_after_controls  * severity_after_controls

1..4   -> routine monitoring
5..9   -> mitigation plan/owner needed
10..14 -> appropriate privacy/security review needed
15..25 -> do not release before addressing and proper approval
```

**This is a hypothetical scale for learning assessment**, not statutory thresholds of Vietnam, GDPR, or NIST. Multiplying two ordinal numbers serves solely to **prioritize**, never generating exact probabilities. Many risks involving statutory principles or severe harm **cannot be “accepted” just because a score is low**.

### 20.2. Inherent Risk, Controls, and Residual Risk

| Scenario | Pre-L | Pre-S | Proposed controls | Hypothetical residual L/S |
| --- | ---: | ---: | --- | --- |
| Marketing reads progress topic with grades | 4 | 4 | Purpose-specific topics, policy ACLs, payload allowlist | 2 / 3 |
| Tenant A exports B's data from shared DB | 3 | 5 | RLS, backend auth, cross-tenant tests | 1 / 5 |
| DLQ holds submissions indefinitely | 4 | 3 | Redaction, TTL, owner, sweep, and audit | 2 / 2 |
| Restore resurrects deleted profiles | 3 | 4 | Rights replay, restore gate, periodic testing | 1 / 3 |
| AI vendor keeps prompts beyond purpose | 3 | 5 | Data minimization, contract, config/verification mechanism | 2 / 4 |

Numbers are **purely illustrative**, to be replaced by organizational data and methods. No control counts as effective simply from appearing on a slide; **operational verification** is required.

## 21. Privacy by Design Controls Across Architectural Layers

| Layer | Key controls | Evidence |
| --- | --- | --- |
| Product/purpose | Purpose registry, lawful review, accurate notices | Purpose records and approvals |
| UI/consent | Per-purpose choice, never auto-enable consent-needing flows | UX and network tests |
| API/gateway | Identity, tenant/purpose policy, minimal data fields | Auth tests, protected access logs |
| Data model | Owner, classification, source of record, retention | Schema reviews, inventory |
| Events | Allowlist payloads, topic ACLs, consumer approvals, TTL/DLQ | Schema contracts, replay tests |
| ETL/analytics | Lineage, purpose-specific datasets, column/RLS | Pipeline tests, access reviews |
| Cloud/IAM | Least privilege, region/transfer maps, secret management | IaC diffs and reviews |
| AI/ML | Limit inputs, outputs, purposes, vendors, and rights | Data cards/model assessments |
| Vendor | Data processing terms, recipient scope, rights cooperation | Contracts, result evidence |
| Lifecycle | Deletion/rectification, backup restore, retention | End-to-end rights tests |
| Observability | Never log sensitive payloads, TTL, permissions | Log sampling/control scans |
| Operations | Incident response, drift monitoring, owners | Dashboards and runbooks |

**Defense in depth** keeps one failing layer from letting the entire flow break boundaries. Still, avoid adding extra data-logging layers just to prove governance.

## 22. Architecture Decision Records and Risk Assessment Records

A change needs an **Architecture Decision Record (ADR)** linked to its privacy risk dossier. The ADR answers *why this architecture*, while privacy assessment answers *impacts on individuals and processing conditions*.

### 22.1. Hypothetical YAML Template for Change Records

```yaml
changeId: ARCH-PRIV-008
title: "Migrate learning events to event bus and warehouse"
version: 2
architectureBefore: "learning-service -> operational-db"
architectureAfter: "learning-service -> broker -> etl -> warehouse"
processingPurposes:
  - learning_progress
dataClasses:
  - scoped_student_reference
  - course_progress
  - completion_score
subjectGroups:
  - learners
newRecipients:
  - analytics_processor_under_review
newStorage:
  - event_topic
  - dead_letter_queue
  - analytics_warehouse
riskTriggers:
  - new_data_copy
  - new_processor
  - replay_and_retention
  - expanded_linkability
assessment:
  applicableLawReview: pending
  lawfulBasisReview: pending
  noticeReview: pending
  rightsImpactReview: pending
  transferReview: pending
  riskScenarios:
    - riskId: RISK-EVENT-01
      impact: purpose_drift
      initialRating: high
      mitigationRef: CONTROL-CONSUMER-SCOPE
      residualRating: to_be_verified
release:
  privacyOwnerApproval: pending
  dataOwnerApproval: pending
  securityReview: pending
  evidenceRefs: []
```

**Never treat `approved` in YAML as valid without a real approval workflow.** This is an instructional template. Statutory filings must follow exact forms and procedures under applicable law, never substituted with this ADR.

### 22.2. Linking Evidence

Trace:

```text
Architecture Change
  -> Data Flow Delta
  -> Affected Purposes / Data Classes / Recipients
  -> Legal + Privacy Screening
  -> Risk Scenarios
  -> Controls / Owners
  -> Tests + Evidence
  -> Residual Risk + Decision
  -> Release Gate
  -> Runtime Monitoring / Reassessment
```

Every arrow is a verification question. A change can be **blocked from release** for missing evidence, not just for discovered exploitable flaws.

## 23. Integrating Assessment into SDLC and CI/CD

### 23.1. Pre-Merge Checkpoints

When a PR alters schemas, events, IAM, SDKs, region configs, or retention, automatically require declarations:

- Added a new **data class**?
- Added a new **purpose** or new consumer?
- Moves data across organizational/geographic boundaries?
- Alters service permissions or tenant isolation?
- Introduces new copies/TTLs/backups?
- Affects access, rectification, erasure, restriction, objection, or consent?
- Updated data maps, notices, vendor contracts, and impact assessments where needed?

Automation can **detect signals**; legal/risk decisions require proper owners.

### 23.2. Lifecycle Gates

```mermaid
flowchart TD
    A["Design/ADR + change manifest"] --> B["Data-flow diff and trigger screening"]
    B --> C{"Privacy-relevant delta?"}
    C -->|"None, proven"| D["Store evidence and review as needed"]
    C -->|"Yes or unclear"| E["Privacy risk assessment + legal review"]
    E --> F["Controls, owners, and residual risk"]
    F --> G["Schema/IaC/API/DSAR tests"]
    G --> H{"Release conditions met?"}
    H -->|"No"| I["Fix design, minimize data, or cut scope"]
    I --> E
    H -->|"Yes"| J["Approve / canary / release"]
    J --> K["Runtime monitoring + drift + incident response"]
    K --> L{"Risk/purpose changed?"}
    L -->|"Yes"| E
    L -->|"No"| D
```

### 23.3. Canaries Do Not Excuse Pre-Processing Obligations

Canaries can verify runtime behavior with synthetic data or permitted scopes. Yet **never use real personal data to test an activity lacking legal basis or mandatory controls**. Canaries serve technical verification **after** conditions for that activity have been met.

## 24. TypeScript Example: Detecting Deltas Needing Review

The code below is solely a **screening helper**, not an automated compliance grader.

```ts
type ArchitectureManifest = {
  purposes: readonly string[];
  dataClasses: readonly string[];
  recipients: readonly string[];
  regions: readonly string[];
  processingSystems: readonly string[];
  ttlDaysByStore: Readonly<Record<string, number | null>>;
  crossTenantAnalytics: boolean;
};

type ReviewTrigger =
  | "new_purpose"
  | "new_data_class"
  | "new_recipient"
  | "new_region"
  | "new_processing_system"
  | "retention_change"
  | "cross_tenant_change";

function added(
  before: readonly string[],
  after: readonly string[],
): string[] {
  const old = new Set(before);
  return after.filter((item) => !old.has(item));
}

function screenArchitectureChange(
  before: ArchitectureManifest,
  after: ArchitectureManifest,
): ReviewTrigger[] {
  const triggers: ReviewTrigger[] = [];
  if (added(before.purposes, after.purposes).length) {
    triggers.push("new_purpose");
  }
  if (added(before.dataClasses, after.dataClasses).length) {
    triggers.push("new_data_class");
  }
  if (added(before.recipients, after.recipients).length) {
    triggers.push("new_recipient");
  }
  if (added(before.regions, after.regions).length) {
    triggers.push("new_region");
  }
  if (added(before.processingSystems, after.processingSystems).length) {
    triggers.push("new_processing_system");
  }

  const allStores = new Set([
    ...Object.keys(before.ttlDaysByStore),
    ...Object.keys(after.ttlDaysByStore),
  ]);
  if ([...allStores].some((store) =>
    before.ttlDaysByStore[store] !== after.ttlDaysByStore[store]
  )) {
    triggers.push("retention_change");
  }
  if (before.crossTenantAnalytics !== after.crossTenantAnalytics) {
    triggers.push("cross_tenant_change");
  }
  return [...new Set(triggers)];
}
```

**Limitations:**

- `ttlDays` alone fails to reflect full deletion policies, copies, and storage conditions.
- Manifests may be incomplete or out of sync with runtime; cross-check IaC, code, network flows.
- Function sees only set changes, missing **reduced permissions breaking functionality**, swapped recipient roles keeping old names, or purpose drift without ID changes.
- Adding a region does not prove a cross-border transfer occurs; it is a **trigger to verify**.
- DSAR feasibility and user impacts cannot be inferred from simple manifests.
- Never invoke `screenArchitectureChange` on client inputs to authorize release; manifests need trusted provenance and approval permissions.

### 24.1. Illustrative Vitest Tests

```ts
import { describe, expect, it } from "vitest";

const before: ArchitectureManifest = {
  purposes: ["learning_progress"],
  dataClasses: ["scoped_student_id", "course_id"],
  recipients: ["internal_learning_service"],
  regions: ["region-a"],
  processingSystems: ["learning_db"],
  ttlDaysByStore: { learning_db: 365 },
  crossTenantAnalytics: false,
};

describe("architecture privacy screening", () => {
  it("flags an added recipient and processing system", () => {
    const after: ArchitectureManifest = {
      ...before,
      recipients: [...before.recipients, "new_analytics_vendor"],
      processingSystems: [...before.processingSystems, "warehouse"],
    };
    expect(screenArchitectureChange(before, after))
      .toEqual(expect.arrayContaining([
        "new_recipient",
        "new_processing_system",
      ]));
  });

  it("flags retention change even without new data fields", () => {
    const after: ArchitectureManifest = {
      ...before,
      ttlDaysByStore: { learning_db: 730 },
    };
    expect(screenArchitectureChange(before, after))
      .toContain("retention_change");
  });

  it("does not manufacture a legal conclusion", () => {
    expect(screenArchitectureChange(before, before)).toEqual([]);
    // No triggers in manifest does not prove
    // all real-world activities were verified.
  });
});
```

Tests prove only that the helper spots a few flags. Add **integration tests**, event schema diffs, IAM, vendor configs, data maps, permission policies, and runtime payload checks.

## 25. Privacy Testing After Architectural Changes

A team can have 100% passing unit tests and zero CVEs yet still mishandle data/purposes because **tests fail to observe actual flows**.

### 25.1. Scenario Test Matrix

| ID | Change or incident | Result to prove |
| --- | --- | --- |
| ARCH-01 | Split Learning API into microservice | No out-of-scope fields or recipients added |
| ARCH-02 | New service uses full-DB read account | Least privilege and needed-data limits enforced |
| ARCH-03 | Marketing consumer added to study-grade topic | Policy blocks unapproved purpose |
| ARCH-04 | Event schema adds phone number | Schema/data-review gate catches it |
| ARCH-05 | Topic receives longer TTL | Triggers retention review and updates records if needed |
| ARCH-06 | DLQ stores submission payloads | Redaction, retention, access rights, error handling |
| ARCH-07 | Replay old events post consent withdrawal | Does not recreate out-of-scope processing |
| ARCH-08 | Events arrive out of order | Newer rights/consent decisions not overwritten |
| ARCH-09 | Consumer processes event twice | Idempotency; no unbounded copies created |
| ARCH-10 | Analytics joins grades with email for ads | Runs only if purpose/conditions assessed |
| ARCH-11 | Warehouse runs `SELECT *` | Contract test blocks fields outside allowlist |
| ARCH-12 | Analytics table has pseudonyms only | Linkability assessed, never assumed anonymous |
| ARCH-13 | Tenant A queries B's data via BI | Blocked and properly audited |
| ARCH-14 | Cache key omits tenant | Test catches cross-organization data |
| ARCH-15 | Object URL lacks scope/expiry | Unauthorized access denied |
| ARCH-16 | Added cloud region or log sink | Processing location map and law/sharing check |
| ARCH-17 | Backups created in new region | Snapshots/retention/restores inventoried |
| ARCH-18 | AI vendor receives sensitive tickets | Excess data blocked, purpose and recipient assessed |
| ARCH-19 | Embeddings store learner-linking metadata | Treated as linkable data, protected properly |
| ARCH-20 | Model creates scholarship-affecting labels | Consequences, provenance, transparency, and rights reviewed |
| ARCH-21 | Ad SDK auto-fires events before choice | No transmission outside conditions |
| ARCH-22 | User disables marketing after job queued | Worker checks active state at execution time |
| ARCH-23 | Deleted in DB yet remains in feature store | Incomplete reconciliation flagged and fixed |
| ARCH-24 | Restore snapshot predating deletion request | Re-apply newer rights actions before serving |
| ARCH-25 | CRM email updated yet old event overwrites | Versioning/correction events block stale updates |
| ARCH-26 | New trace logs Authorization token | Pre-emission redaction, monitoring, and response |
| ARCH-27 | Search index keeps restricted profiles | Query-time usage and updates controlled |
| ARCH-28 | Export report to new partner | Role, purpose, data type, and approved scope |
| ARCH-29 | Recipient acks “received” deletion request | Never equated to executed/reconciled |
| ARCH-30 | New service lacks owner/data map | Gate demands inventory completion |
| ARCH-31 | UI copy says no sharing yet new flow exists | Transparency reviewed and fixed before processing |
| ARCH-32 | Client sends spoofed `purposeId` to bypass policy | Backend verifies; never trusts self-declared purpose |
| ARCH-33 | Learners include children and data enters new features | Extra safeguards and representative rights assessed |
| ARCH-34 | Architectural change labeled “infra-only” | Data/ACL/event diffs catch real impact |
| ARCH-35 | CI passes yet prod vendor logs out-of-policy data | Runtime monitoring alerts and halts flow |
| ARCH-36 | Analytics store lacks DSAR connector | Rights execution risk assessed pre-go-live |
| ARCH-37 | Canary uses real data before review finishes | Processing blocked until conditions met |
| ARCH-38 | Event log captures third-party info in group work | Restricted, redacted, disclosure avoided |
| ARCH-39 | Dropped old vendor yet snapshots/exports remain | Offboarding and retention/rights verified |
| ARCH-40 | Added tiny-group aggregate report | Re-identification potential and thresholds assessed |

**Each test** needs preconditions, synthetic data, architecture/policy spec, action, expected behavior, and evidence from **real execution sinks**. Checking only HTTP 200 proves nothing about consumers, vendors, logs, or backups.

## 26. Case Study: Monolith → Event-Driven Analytics → AI Recommendations

### 26.1. Context

Platform A runs many courses and wants a progress dashboard. Legacy system:

- Learning DB holds submissions, grades, course lists;
- One internal report aggregates learner completion counts;
- Support views only role-authorized info;
- Edit/delete rights execute via a simple workflow.

Proposed new design:

1. Emit `LearningEvent` after every activity.
2. Push all events through a broker.
3. Ingest into warehouse for BI.
4. Build per-individual learning features.
5. Send features and partial ticket contents to an AI vendor for recommendations.
6. Feed the same features to CRM advertising.
7. Retain all events “to easily train models later”.

### 26.2. Analysis by Risk Category

| Risk | Causing condition | Impact on subjects |
| --- | --- | --- |
| Purpose expansion | Study advice + CRM ads share one source | Unexpected profiling |
| Overcollection | Full ticket text inside events | Sensitive context exposed, excessive processing |
| Linkability | Stable Student ID across all pipelines | Joins learning, behavior, and contact data |
| Overretention | Keeping events indefinitely | Data persists past purpose expiration |
| New recipients | AI vendor | Unexplained/unassessed sharing |
| Subject rights | Feature store lacks per-subject search/delete | Hard to fulfill delete/fix/restrict requests |
| Observability | Traces log prompts/tickets | Extra sensitive copies outside data map |
| Replay/restore | Old events re-ingest data | Rights-processed data resurrected |
| Children's protection | Minor learners present | Severe consequences and extra protective duties |

### 26.3. Privacy by Design Redesign

**Proposed approach:**

1. Define **separate purposes** for progress dashboard, study recommendations, ads; assess legal basis/conditions and necessity upfront.
2. Use a **minimal** progress event schema: scoped subject ID, course ID, activity type, needed timestamp; keep full tickets out.
3. Build **one aggregate flow** for class reports and an **identifiable flow** only when needed for purpose with proper permissions.
4. Establish data lineage across sources, broker, warehouse, feature store, AI, and all recipients.
5. Bound the AI vendor by data types, purposes, retention, rights, and contracts.
6. **Separate CRM ads** from study recommendations; never auto-share features lacking matching conditions and choice.
7. Define TTLs, DLQ handling, and retention for broker/warehouse/features, backups, and exports.
8. Build cross-system DSAR workflows; enforce versions, restriction/consent gates in consumers, backfills, and restores.
9. Test with synthetic data, assess impact, and verify runtime payloads before enabling real data.
10. Align privacy notices and UI strictly with approved flows.

### 26.4. Release Decision

**Do not ship full scope** if any remain:

- A consumer lacking clear purpose or permissions;
- Vendor lacking assessed liability/data/regions;
- Events carrying excess fields and infinite retention;
- Inability to execute rights on feature store;
- Inability to prove SDK/queue/pipeline honors choice changes;
- Missing required risk conclusions/approvals.

Can **reduce scope** by shipping only non-identifying aggregate dashboards while withholding AI/CRM transfers and high-risk features, **provided the narrowed option meets applicable conditions**. That is architectural risk reduction, not merely writing another policy document.

## 27. Post-Release Monitoring: Risk Shifts Over Time

A design approved today can drift a month later via new consumers, SDK updates, vendor configs, or product demands.

### 27.1. Tracking Drift

- **Schema drift:** new PII fields appearing in events/ETL/APIs.
- **Recipient drift:** new endpoints/buckets/regions receiving data.
- **Purpose drift:** new consumers or cross-purpose joins.
- **Permission drift:** IAM permissions rising or RLS disabled.
- **Retention drift:** TTL altered, DLQ growing, snapshots retained longer.
- **Identity drift:** global IDs appearing, enabling cross-context joins.
- **Rights drift:** DSAR failure rate in new systems; data resurrected.
- **Documentation drift:** data maps, notices, impact records mismatching runtime.

### 27.2. Operational Metrics

| Metric | Meaning | Limitation |
| --- | --- | --- |
| Changes with privacy screening rate | Review coverage | Screening does not prove compliance |
| Flows lacking owner/purpose | Governance gaps | Must also hunt unknown flows |
| Sensitive fields outside schema allowlist | Overcollection detection | Check false positives/negatives |
| Unreviewed new consumers | Purpose drift risk | Verify actual operational permissions |
| Unverified copies/retention rules | Overretention risk | Inventories can go stale |
| Unreconciled rights requests | Rights fulfillment capacity | Do not count closed tickets alone |
| Tenant isolation failures | Insufficient data separation | Do not wait for real data leaks |
| Replay/restore data resurrections | Lifecycle quality | Test periodically |
| Residual risks with owners and deadlines | Accountability | Does not mean risk dropped |
| Runtime payloads matching registry | Data/purpose consistency | Sample across proper environments |

**Do not over-monitor individual learner behavior just to monitor privacy.** Prefer technical metadata, synthetic tests, and bounded governance events.

## 28. When Controls Fail: Response Workflow

Suppose monitoring detects a new consumer received study grades and emails for an unassessed purpose:

1. **Contain flow:** disable consumer/ACL or halt out-of-scope transmission when safe and appropriate.
2. **Preserve minimal evidence:** log timestamps, schema, endpoint, record counts, and affected scope securely.
3. **Establish facts:** which subjects, data, recipients, purposes, and timeframes were affected?
4. **Assess privacy + security + legal:** is it a data protection incident, notification duty, or breach of processing conditions?
5. **Remediate data:** halt processing, delete/restrict/coordinate recipients, and handle copies per rules.
6. **Review subject rights:** were people with active withdrawals, objections, deletions, or corrections impacted?
7. **Fix architectural root cause:** policy and consumer approvals, schema gating, data map, IAM, retention.
8. **Regression testing:** reproduce with synthetic data, verify bad flow is gone.
9. **Update impact assessments/records if applicable:** document conditions, consequences, and new controls.
10. **Feedback/reconciliation:** track actual remediation, never treating “command sent” as done.

**Never assume every finding triggers the same notification format or deadline.** Duties depend on law, breach type, risk level, and concrete facts; accountable reviewers must assess.

## 29. Anti-Patterns in Assessing Architectural Changes

| Anti-pattern | Why dangerous | Better approach |
| --- | --- | --- |
| “Just an infra change, zero privacy impact” | Shifts permissions, locations, recipients, and copies | Before–after data-flow diff |
| “TLS and encryption exist so data use is allowed” | Security does not replace purpose/lawful review | Assess basis, purpose, necessity |
| “Extend retention to ease debugging unreviewed” | Keeps data beyond purpose | Retention rules, owners, limits, evidence |
| “DLQ is not a database” | DLQ still holds personal payloads | Inventory, ACL, TTL, and redaction |
| “Pseudonym ID = anonymous” | Can link back to individuals | Assess linkability and mapping |
| “All internal consumers can read” | Purposes and permissions differ | Per-consumer/purpose policy |
| “Cloud DB region is where all data lives” | Logs, vendors, and backups sit elsewhere | Transfer/residency map |
| “Adding AI needs just an AI badge” | Inputs/outputs/recipients may change | Dataflow, notice, and rights analysis |
| “Last year's PIA suffices” | Risk shifts, records go stale | Reassessment triggers/reconciliation |
| “Low score so skip law” | Processing conditions do not convert to scores | Separate compliance review |
| “Green CI means privacy passed” | Tests miss purpose/operations | UX + API + event + vendor + DSAR tests |
| “Deleting DB is enough” | Features, events, and backups remain | Deletion graph/restore controls |
| “Vendor acked request means deleted” | Execution unconfirmed | Evidence and reconciliation |
| “All impacts are corporate fines” | Ignores subject rights and harms | Human-centered impact model |
| “No logs means no data” | May lack evidence or inventory | Proper monitoring, bounded conclusions |

## 30. Pre-Approval Checklist for Architectural Changes

- [ ] Clearly described **before, after, and delta** of personal data processing.
- [ ] Identified subjects, vulnerable groups, data categories, and sensitivity.
- [ ] Purpose registry, lawful assessment, and notices reflect post-change activities.
- [ ] Triggers check whether impact assessment filings/updates are required under applicable law.
- [ ] Data flow map and lineage include every new sink, consumer, processor, vendor, and location.
- [ ] Evaluated added purposes, data joinability, or personal inference.
- [ ] No unneeded fields collected/pushed; schema allowlists exist.
- [ ] Service accounts, tenant isolation, APIs, and IAM verified on backend.
- [ ] Events/topics/DLQs/replays have scope, permissions, retention, and error controls.
- [ ] ETL/warehouse/BI/feature store cannot self-expand purposes or readers.
- [ ] Logs/traces/crash reports omit out-of-scope sensitive payloads.
- [ ] Regions, data transfers, and third-party rights reviewed where relevant.
- [ ] AI/SDKs enforce input/output, recipient, and data-lifecycle controls.
- [ ] Mechanisms exist to execute access, edit, restrict, object, withdraw, and delete at new sinks.
- [ ] Backups/restores and backfills do not revive rights-processed states.
- [ ] Risk register contains concrete scenarios, individual impacts, owners, controls, and evidence.
- [ ] Residual risk reviewed/approved per authority, not merely scored.
- [ ] Tests cover cross-tenant, purpose drift, payloads, consent, vendors, and DSAR.
- [ ] Reconciled UI copy, privacy notices, contracts, and runtime.
- [ ] Valid canary, rollback, drift monitoring, and incident response plans exist.
- [ ] Blind spots recorded honestly; release blocked when mandatory conditions are missing.
- [ ] ADR, PIA/DPIA/equivalent records, and controls updated per review findings.

## 31. Self-Check Questions and Exercises

### 31.1. Questions

1. Why can splitting a monolith into microservices raise privacy risk even if UI stays identical?
2. Give three scenarios of **technically authorized** data processing that still carry privacy risk.
3. Distinguish **architectural change** from **processing purpose change**; why can they intertwine?
4. When moving to event streaming, which copies are often missed in data maps?
5. A topic holding study grades is read by Marketing Service. Which privacy questions must be answered first?
6. Why does a stable pseudonymous ID not automatically make data anonymous?
7. Does moving a DB to a new region prove all data sits solely in that region? Why?
8. When must access, rectification, restriction, and erasure capabilities be reviewed post-change?
9. Why can a backup cause data “resurrection” and how should that be handled?
10. How does GDPR Article 35 differ in principle from Vietnam's impact assessment dossier framework?
11. On an L × S scale, why never use a low score to waive legal obligations?
12. Do consent metrics or test pass rates suffice to prove a system is transparent and has valid purposes?
13. An SDK starts collecting on page load before user choice; what should be tested?
14. What personal data can an AI model generate beyond user inputs?
15. What roles do data lineage and a purpose registry play in change assessments?
16. If a vendor has not confirmed data deletion, can the workflow be marked complete?
17. How do you detect drift between assessment docs and live transmitted data?
18. Name an architectural change that can **reduce** risk and how to verify the reduction.

### 31.2. Practice Exercise

Suppose a learning platform has this current architecture:

- `identity_db` — accounts and contacts;
- `learning_db` — submissions, grades, progress;
- `support_service` — tickets;
- `notification_service` — sends study reminders;
- `backup_archive` — scheduled snapshots.

Proposed new project:

- Publish progress events to `event_broker`;
- Ingest to `analytics_warehouse` and `feature_store`;
- Send select features to `recommendation_ai_vendor`;
- Connect CRM to market new courses;
- Move backups to another cloud region;
- Increase log retention from 14 to 180 days.

Perform:

1. Draw **two before/after flow diagrams**, marking systems, roles, tenant boundaries, recipients, and storage locations.
2. Build a **delta** table for data categories, purposes, copies, recipients, regions, retention, and rights execution.
3. Write at least **six risk scenarios** with triggering conditions, consequences **to learners**, likelihood, severity, and mitigation measures.
4. Separate **course recommendations**, **progress reports**, and **CRM marketing**, assessing purpose-expansion potential.
5. Propose minimal event schemas, consumer policies, DLQ retention, and rights-respecting replay mechanisms.
6. Design a **deletion/rectification graph** covering DB, warehouse, features, AI, and vendor.
7. Create a sample **change risk register** with approval states and required evidence.
8. Write at least **ten test cases** covering cross-tenant, new schema fields, vendor, cloud region, log payloads, replay, restore, and DSAR.
9. State which aspects need review under Vietnamese law and when GDPR DPIA would apply if relevant, **without conflating the two procedures**.
10. Propose how to narrow release scope when all risks cannot be fixed immediately.

**Evaluation criteria:** Strong solutions show **how data and purposes transform, concrete human risks, where controls sit, who is accountable, and what evidence permits release approval**.

## 32. Key Takeaways and Reference Sources

- **Architecture is a decision about personal data flows.** Shifting storage regions, consumers, permissions, or joins can alter privacy risk.
- **Privacy harm exists without breaches.** Secondary purposes, overcollection, and unfair decisions all require assessment.
- **Assess before/after, not just features.** Watch copies, recipients, retention, regions, rights, and derived data.
- **Risks must describe consequences to data subjects**, not just fines or downtime.
- **Privacy by Design** prioritizes minimal data, purpose binding, tenant isolation, event controls, rights, and lifecycles.
- **Inherent risk differs from residual risk**; controls only count when backed by operational evidence.
- **Impact assessment is a living activity.** Need review triggers when risks or processing activities shift.
- **Legal procedures differ between Vietnam and GDPR.** Evaluate specific cases and timelines under the actually applicable law.

**Official sources and reference frameworks:**

1. [Law on Personal Data Protection No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160), particularly Articles 21–22 on conducting and updating personal data processing impact assessments (Government Legal Portal).
2. [Decree No. 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160), particularly Articles 19–20 on impact assessment dossiers and dossier updates (Government Legal Portal).
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), particularly Articles 5, 25, 35–36 (EUR-Lex).
4. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — voluntary framework helping organizations identify and govern privacy risk.
5. [EDPB — Data Protection Impact Assessment](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/data-protection-impact-assessments-dpia-and-determining_en) — guidance on impact assessments and high-risk criteria where GDPR applies.

This lesson teaches **system assessment and design**, not automated legal verdicts. Each change must be weighed against law, scale, data types, recipients, contracts, and real-world conditions.

When reviewing a new architecture diagram, ask: **“After this change, who could be affected by data traveling farther, staying longer, joining more broadly, or becoming harder to control—and what evidence do we have that this has been prevented or mitigated?”**
