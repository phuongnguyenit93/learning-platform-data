# Tracking What Data Is Actually Being Used For

> **Chapter:** Transparency and Explainability  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification and collection minimization to transparent notices and data subject rights; applying Privacy by Design, sharing controls, retention, deletion, and privacy impact assessments.  
> **Audience:** Product, Data Engineering, Backend, Security, Privacy/Legal, QA, Data Governance, and Operations.  
> **Outcome:** A way to track **which person or system used which data category, for what purpose, through which operation, transmitted where, under which policy, and with what evidence**—while identifying what remains unobservable.

## 1. A Harder Question Than "What Data Do We Have?"

An online learning app collects lesson progress to display unfinished modules. Later, the analytics team copies learning events into a data warehouse to measure completion rates, a notification provider uses progress to send reminders, and another team experiments with building a model to predict learners at risk of dropping out.

**The same data category has been used across multiple distinct activities.** Knowing that a `progress` table exists is not enough. Users and organizations also need to know **actual uses**: is the data being read for advertising, transferred to a new vendor, fed into model training, or used solely to display learning progress?

**Tracking what data is being used for** is the ongoing activity of reconciling:

1. **Declared, assessed, and approved purposes** (intent/boundaries).
2. **Designed data, systems, permissions, and processing flows** (capabilities).
3. **Processing operations that actually occurred with evidence** (observable reality).
4. **Gaps or discrepancies** between intent, design, operations, and explanations provided to individuals.

The goal is not to copy every byte of data into a new surveillance system. The goal is to generate **sufficiently reliable, minimal, and auditable evidence** to answer questions regarding processing purposes, usage limits, and impacts on individuals.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish **data inventory**, **data flow map**, **data lineage**, **purpose register**, **processing event**, and **audit trail**.
- Design mechanisms linking purposes to ingestion flows, queries, data jobs, sharing, analytics, and model usage.
- Identify which metadata to record to audit activities without copying personal data into logs.
- Compare **approved purposes** against **declared task purposes** and **observable behavior** to detect *purpose drift*.
- Present information to users at an appropriate level: which data categories are used, for which purposes, which recipients, and how to exercise rights.
- Build tests and operational workflows to manage exceptions, discrepancies, and purpose changes.

## 2. Three Layers to Observe: Declaration, Execution, and Evidence

An organization might have a well-written privacy policy while an SDK still sends data to an unmentioned recipient. Conversely, an unusual-looking technical query might serve data recovery, security, or fulfilling a verified data subject request. Therefore, **never draw conclusions from a single log line or job name alone**.

| Layer | Question | Example Sources | What Cannot Be Concluded Alone |
| --- | --- | --- | --- |
| **Defined purposes and policies** | What is permitted, with which data/people/recipients? | Purpose register, privacy notices, Legal/Privacy decisions, processing contracts | Does not prove systems actually behaved accordingly. |
| **Design and technical capability** | Where can data go, and who can read or export it? | Data inventory, IAM, schemas, APIs, pipeline DAGs, recipient contracts | Having permission does not prove permission was used. |
| **Observed activity** | When did systems/staff process data, for which operation and destination? | Audit logs, job logs, lineage, network egress, consent decisions, access records | Absence of events does not prove absence of processing; logs can be missing or wrong. |
| **Reconciliation and investigation** | Does actual behavior match approved scope and notices? | Policy checks, active testing, variance analysis, vendor evidence | Requires evaluating context and validity, not merely matching IDs. |

**Critical distinction:** A record saying **"job ran with purpose_id=ANALYTICS"** is only the job's self-claim unless cross-checked against configuration, inputs, permissions, outputs, and actual behavior. Purpose cannot be guaranteed solely by a string self-declared by a client or system user.

## 3. Concepts Supporting Usage Tracking

| Concept | Primarily Answers | Role in This Lesson |
| --- | --- | --- |
| **Data inventory** | What data/datasets exist, whose data is it, where is it, who owns it? | List of tracked objects and accountable owners. |
| **Purpose register** | Why is data processed; what conditions, fields, and recipients are allowed? | Reference baseline for reconciliation. |
| **Data flow mapping** | Through which systems and recipients does data travel? | Transmission/reception points to observe. |
| **Data lineage** | From which sources and transformations was a derived dataset created? | Tracing consequences of reuse and replicas. |
| **Processing activity** | Actual action on data: collect, read, export, infer, delete, etc. | Unit of operation to describe or record. |
| **Access audit** | Who or which service accessed which resource and when? | Technical evidence; needs added purpose and context. |
| **Consent/choice state** | Is a given activity eligible under the individual's current choice? | A control input when activities rely on consent. |
| **Explainability** | Why was data processed, which outputs/decisions relate, what can be explained? | Outputs for data subjects, auditors, and operations teams. |

A **data catalog** may hold schemas, owners, and lineage; a SIEM tool may store access events; a privacy system may store purposes and subject requests. You do not have to build "one giant database holding everything." Instead, **link them via stable identifiers, access controls, and evidence**.

## 4. Defining the Unit of Tracking: What Operation Counts as "Using Data"?

In practice, the same `email` field can appear in sign-ins, ticketing, customer support, error logs, dashboards, and downloaded files. To track usage, break activities down by **processing verb and destination**.

| Operation | Example | Appropriate Traces to Inspect |
| --- | --- | --- |
| **Collect / receive** | User submits email in sign-up form | API endpoint, input schema, purpose, target system, form version |
| **Read / lookup** | Support agent opens profile | Actor/service, role, dataset, operation, ticket or business request |
| **Transform / join** | Join learning progress with login visits | Pipeline/job ID, input datasets, output dataset, transformation |
| **Infer / classify** | Compute churn risk score | Purpose, input categories, model/version, output categories, affected individuals |
| **Export / share** | Send recipient details to shipping carrier | Recipient ID, data categories, purpose, transfer job, response |
| **Use for decisions** | Automatically recommend courses or restrict accounts | Decision/process ID, policy/model version, decision category |
| **Retain / copy** | Backups, caches, data warehouses | Copy relationship, storage location, retention policy, access rights |
| **Delete / anonymize / restrict** | Retention expiry or valid request | Dataset, action, scope, completion status, reconciliation points |

You do not need **raw record contents** in audits to know "a job read the progress table and created a new dataset." A metadata model can describe dataset, field categories, purpose, operation, actor, recipient, and evidence.

### Two Levels of Observation

- **Activity or dataset level:** "Job REPORT-17 aggregated the progress table into completion metrics at 02:00." Suitable for governing purposes, lineage, permissions, and sharing at scale.
- **Individual-linked level:** "Which activities may involve learner A's data?" May be necessary for rights fulfillment or incidents, but requires justification, verification, and proper lookup tooling. Never log names and user IDs into every log by default just for search convenience.

## 5. Building a Purpose–Data–Operation–Recipient Linkage Model

To explain what data is being used for, link the following entities:

| Entity | Core Metadata | Control Conditions |
| --- | --- | --- |
| **Purpose** | `purpose_id`, plain description, owner, approval status | Processing basis/conditions, subject groups, eligible fields, and operations |
| **Dataset** | `dataset_id`, data types, system, source, owner | Classification, retention, subject scope, access permissions |
| **Operation** | `operation_id`, action, initiator/service, timestamp | Within approved purpose and permissions? |
| **Flow edge** | source, destination, data transferred, method | Permitted recipient, fields, purpose, and sharing requirements |
| **Derived dataset/model** | `output_id`, `input_ids`, transformation/model version | Output purpose, inference risk, impact on subjects |
| **Evidence** | event/correlation ID, policy version, check outcome | Trustworthiness, integrity, access, retention, and verifiability |
| **Data subject linkage** | How data links to groups or subjects when needed | Access real identifiers only with proper authority and valid purpose |

Illustrative relationship:

~~~mermaid
flowchart LR
    P["Purpose P-COURSE:<br/>display progress"] --> O1["Read progress records"]
    D[("Dataset: course_progress")] --> O1
    O1 --> U["Learner UI"]
    D --> O2["Statistics job"]
    P2["Purpose P-METRIC:<br/>count completions"] --> O2
    O2 --> R[("Aggregated report")]
    D -.-> O3["Dropout prediction model"]
    P3["Purpose P-RISK:<br/>pending review"] -.-> O3
    O3 -.-> X["Do not deploy until<br/>conditions are met"]
~~~

This diagram shows that **reading the same dataset does not imply the same purpose**. Different jobs may require different policies, access permissions, notices, retention, and impact assessments.

## 6. Eight-Step Process to Track Actual Usage

### Step 1 — Choose Scope and Verification Questions

Do not start with "collect all logs." Pick a meaningful flow, such as "In which features and services is learning progress used?" Identify purposes to examine, in-scope systems, and the level of evidence actually required.

**Output:** control questions, processing scope, owners, and known observation limits.

### Step 2 — Bind Purpose IDs to Approved Activities

Product/Business together with Legal/Privacy define each specific purpose, data categories, subject groups, recipients, processing basis/conditions, and constraints. Assign a stable `purpose_id` and version it when scope changes. Do not treat a broad label like "analytics" as sufficient if it spans multiple distinct purposes.

**Output:** approved purpose register or flagged items requiring verification.

### Step 3 — Reconcile Inventory and Data Flows

Engineering/Data trace tables, APIs, topics, queues, SDKs, warehouses, logs, caches, export files, third parties, and storage of derived data. A data flow can contain personal data even if it passes through a system without long-term storage at the source.

**Output:** ID-tagged list of datasets/operations/recipients and flow diagrams; blind spots explicitly documented.

### Step 4 — Select Appropriate Observation Points

Observation is typically needed at **APIs/services**, **job schedulers/ETL**, **data access layers/warehouses**, **event producers/consumers**, **export pipelines**, **SDKs**, and **vendors**. Logging every row-level read is rarely necessary: start with high-risk operations such as personal data exports, model runs, sharing, purpose changes, and sensitive data usage.

**Output:** list of observation points, event types, expected coverage, and operators.

### Step 5 — Record Minimal Processing Metadata

Design an event structure containing `operation_id`, `purpose_id`, `dataset_ids`, `action`, `actor/service`, `recipient` if any, `policy decision`, timestamp, and correlation ID. Limit logging raw personal values; use references and metadata, and control access/retention for the audit logs themselves.

**Output:** governed processing-event contract and protection controls.

### Step 6 — Reconcile Events Against Approved Policies

Do not merely check whether `purpose_id` exists. Evaluate whether **operation, data category, subject group, recipient, and policy version** are permitted for that purpose. Watch for flows lacking `purpose_id`, tasks self-declaring wrong purposes, out-of-role access, or derived jobs adding new data sources.

**Output:** allow/deny/review verdicts where enforceable, plus alerts/discrepancies for investigation.

### Step 7 — Investigate Discrepancies and Take Action

Classify causes: mislabeled metadata, missing logs, un-updated business changes, overly broad access, misuse of purpose, or technical bugs. Never assume every discrepancy is a proven violation. If serious concerns arise, restrict tasks/partners and follow appropriate response procedures.

**Output:** issue with owner, evidence, impact assessment, remediation, deadline, and post-fix verification.

### Step 8 — Turn Evidence into Transparency, Rights, and Improvements

Use verified data to update privacy notices, data maps, retention, impact assessments, or individual explanations; publish only what can be substantiated and aligns with applicable law. When a new feature/SDK/recipient is introduced, re-trigger relevant steps prior to release.

**Output:** up-to-date, auditable purposes and flows, while users receive accurate explanations.

~~~mermaid
flowchart TD
    A["Select purposes and scope"] --> B["Purpose register + data inventory"]
    B --> C["Data flow / lineage / recipients"]
    C --> D["Observe APIs, jobs, SDKs,<br/>exports, and access"]
    D --> E["Processing metadata events"]
    E --> F{"Matches policy, scope,<br/>recipient, and permissions?"}
    F -->|"Yes"| G["Maintain evidence<br/>and monitoring"]
    F -->|"No / unclear"| H["Review, block task if needed,<br/>investigate and remediate"]
    G --> I["Transparency, subject rights,<br/>retention, impact assessment"]
    H --> I
    I --> J{"Processing changed?"}
    J -->|"Yes"| B
    J -->|"No"| G
~~~

## 7. Designing Processing-Tracking Events Without Creating a New Personal Data Store

An operational event should describe the **type of operation**, not copy user records. Example:

~~~json
{
  "event_id": "proc-2026-example-024",
  "occurred_at": "2026-11-30T10:12:00+07:00",
  "operation_id": "JOB-COURSE-AGGREGATE",
  "action": "AGGREGATE",
  "declared_purpose_id": "P-COURSE-METRICS",
  "policy_version": "scope-4",
  "input_dataset_ids": ["DS-COURSE-PROGRESS"],
  "output_dataset_ids": ["DS-WEEKLY-METRICS"],
  "data_categories": ["learning_progress"],
  "subject_group": "learners",
  "actor_type": "service",
  "actor_ref": "course-metrics-job",
  "recipient_ref": "internal-reporting",
  "policy_decision": "ALLOW",
  "correlation_ref": "run-example-204",
  "verification_status": "observed_by_pipeline"
}
~~~

In real systems, this event **should not** include lists of learner names/emails, raw progress payloads, access tokens, or queries containing secrets. Required granularity depends on risk and audit requirements; certain fields such as `actor_ref`, `correlation_ref`, and timestamps may still relate to individuals/staff and must be access-controlled and retention-bound.

### Four Properties of Valuable Evidence

1. **Trusted source:** Events are emitted from controlled execution or monitoring layers, rather than simply copying client-supplied purpose strings.
2. **Linkable:** Contains IDs connecting to the purpose register, data, jobs, code changes, or business requests.
3. **Detects absence:** Maintains an inventory of expected emission points and reconciliation methods; never assume "no event means no action."
4. **Bounded:** Metadata/audits do not collect beyond need, expose raw data, retain indefinitely, or lack accountable owners.

### Two Event Types to Distinguish

| Event | Meaning | Example |
| --- | --- | --- |
| **Policy decision** | A task is evaluated for permission before execution | "DENY because recipient is not approved." |
| **Processing observation** | A task started, finished, or produced specific output | "Export job completed, sent to recipient X." |

**An ALLOW decision does not prove processing occurred; a COMPLETED event does not prove permission.** Comparing both is needed to evaluate **control workflows** and **actual behavior**. Add FAILED/PARTIAL/CANCELLED statuses so failed jobs are never reported as complete.

## 8. Blocking Purpose Misuse: From Observation to Enforcement

Tracking is more valuable when the system can **block clearly out-of-scope tasks** rather than only detecting them afterward. Still, do not turn an event missing metadata into an automated legal verdict; handle safely via policies tailored by task type.

### 8.1. Illustrative Processing Policy

~~~yaml
purpose_id: "P-COURSE-METRICS"
description: "Measure lesson completion rates by aggregated group"
owner: "Learning Product"
legal_privacy_review: "approved_in_training_scenario"
scope_version: "scope-4"
allowed_operations:
  - "AGGREGATE"
allowed_data_categories:
  - "learning_progress"
allowed_sources:
  - "DS-COURSE-PROGRESS"
allowed_destinations:
  - "DS-WEEKLY-METRICS"
allowed_recipients:
  - "internal-reporting"
disallowed_operations:
  - "SEND_TO_ADVERTISER"
  - "TRAIN_BEHAVIORAL_AD_MODEL"
handling_unknown_policy: "REVIEW_AND_BLOCK_FOR_THIS_PURPOSE"
monitoring:
  require_decision_event: true
  require_observation_event: true
  drift_alerts:
    - "new_destination"
    - "new_data_category"
    - "new_recipient"
    - "purpose_mismatch"
review_triggers:
  - "new_source"
  - "changed_transform"
  - "new_recipient"
  - "new_purpose"
~~~

These values **only simulate a policy structure**. In real products, Legal/Privacy must verify processing conditions, subjects, and necessity; Product owns business need; Engineering/Security decide technical implementation.

### 8.2. Pre-Query or Pre-Export Decision

~~~pseudo
function handleProcessingRequest(request):
    actor = authenticateAndAuthorize(request)
    policy = findApprovedPolicy(request.purposeId)
    if policy is missing:
        return blockAndReview()

    data = resolveDatasetMetadata(request.datasetIds)
    recipient = resolveVerifiedRecipient(request.recipientId)
    if not policy.permits(actor, request.operation, data, recipient):
        recordMinimalDecision("DENY", request)
        return deny()

    if not requiredContextAndRightsSatisfied(request, policy):
        recordMinimalDecision("REVIEW", request)
        return blockAndReview()

    decisionId = recordMinimalDecision("ALLOW", request)
    outcome = executeWithApprovedFieldContract(request, policy)
    recordProcessingOutcome(decisionId, outcome.metadataOnly)
    return outcome.approvedResponse
~~~

The snippet above is **pseudocode**. Real processing requires strong authentication, versioned policies, transactions, log protection, error handling, and activity-specific checks. If a policy is unclear, an auxiliary job may be paused for review; do not indiscriminately halt unrelated legitimate operations such as account security, rights fulfillment, or data deletion.

### 8.3. Why Not Trust Self-Declared `purpose_id`?

Someone with read access to the progress store could run a full export query and tag it `P-METRICS`. That label **does not turn an export into an aggregation**. Verify query type, output data, field volume, recipient, permissions, and destination. For automated jobs, inspecting pipeline DAGs, code reviews, and output schemas provides complementary evidence.

## 9. Tracing Derived Data and Inference Models

Data usage does not stop when reading a source table. A job can generate new datasets, prediction scores, embeddings, or reports. From a transparency perspective, you must know **which sources contributed, which operation produced the output, whether the output can still relate to individuals, and what it is used for next**.

| Asset | Input | Operation | Output | What to Check |
| --- | --- | --- | --- | --- |
| Progress table | Completed lessons | Record progress | Individual profile | Purpose of providing learning functionality |
| Weekly report | Multiple progress profiles | Aggregate | Group completion rates | Group sizes, re-identification risk, retention |
| Recommendation model | Progress and selected topics | Train/infer | Course suggestions | New or existing purpose, conditions, model version, impact |
| Dropout score | Learning history, behavior | Score | Per-person risk label | Inferred data can be personal data; who sees/uses it for decisions |
| Shared dataset | Selected progress fields | Filter and transfer | Vendor copy | Actual fields sent, purpose, rights, and deletion capability |

Even after aggregation or pseudonymization, **do not assume data is anonymous**. Assess individual identifiability via small groups, mapping keys, auxiliary data, and context. Training a model on personal data does not mean every weight is always personal data, nor does it mean outputs and inference risks can be ignored; evaluate realistically.

### How Does Lineage Help Rights and Deletion?

When users request deletion/restriction under applicable conditions, lineage diagrams help locate derived datasets and relevant recipients. However, knowing source-to-target routes does not mean every output record can be automatically deleted; assess linkability to individuals, retention duties, technical design, and cases where selective immediate deletion is infeasible. When needed, build and verify appropriate remediation or restriction plans.

## 10. Tracking in Hard-to-See Places

### 10.1. SDKs, Cookies, and Silent Collection

SDKs may automatically send page URLs, IPs, device IDs, timestamps, session attributes, or events. A purpose catalog stating "traffic statistics" does not prove the SDK only counts aggregates. Inspect live requests, capture configurations, recipients, and choice states where consent applies; do not rely solely on tool marketing docs.

### 10.2. Ad-Hoc SQL and BI Tools

A BI report can export granular data beyond need when an analyst changes filters. Check dataset permissions, executed queries, column counts/types, destinations, and export files. Storing raw SQL strings is not always necessary if they contain personal values; retain query IDs, fingerprints, sources/destinations, and query logs in a separate controlled store when needed.

### 10.3. Queues, Batches, and Scheduled Jobs

Events may be enqueued while permitted yet processed after policy/consent changes. For activities where permission can be revoked, consumers need policies re-checking updates before executing side effects. Audits must distinguish **queued, started, completed, cancelled**, avoiding conclusions drawn solely from enqueue events.

### 10.4. Logs, Support Tickets, and Exports

Customer support may paste phone numbers, ID photos, or transaction histories into tickets; debugging may log request bodies; staff may download CSVs to personal machines. These introduce both **new personal data** and **new uses or off-track copies**. Assess inventorying, access restrictions, export detection, and appropriate retention.

### 10.5. Vendors and Post-Transfer Processing

Internal audits can prove data was sent to party X, but do not automatically prove how X used it or when X deleted it. Establish contracts, subprocessor lists, reports, evidence, reasonable technical checks, and rights-request workflows. Separate **sent**, **acknowledged by vendor**, **processed**, and **verified terminated**.

### 10.6. Unobservable Activities

Having no log of reading a PDF file does not prove nobody downloaded a copy earlier. Access controls on source stores, export restrictions, managed formats, or manual inventory processes may be required. Documentation must explicitly record **observation limits** rather than claiming complete coverage.

## 11. End-to-End Scenario: Online Learning Platform

### 11.1. Known Purposes

Assume the platform has these assessed purposes:

| Code | Purpose | Data Categories to Check | Assumed Limits in Scenario |
| --- | --- | --- | --- |
| **P-LEARN** | Display progress and resume lessons | Learner ID, completed lessons | Learning service and authorized learner/contacts only |
| **P-STATS** | Measure course completion rates by group | Progress at appropriate granularity | Aggregated reports only; no identifiable profile exports |
| **P-NOTIFY** | Send assessed study reminders | Contact channel and relevant schedule | Notification vendor receives only needed fields |
| **P-RECOMMEND** | Suggest courses by interest | Progress, selected topics | Data and processing conditions must be verified separately |
| **P-ADPROFILE** | Target ads based on learning behavior | Behavioral history and identifiers | **Not approved in this scenario** |

This is a hypothetical model for practicing controls, **not a conclusion that all listed activities are lawful**. In particular, P-RECOMMEND may require additional conditions, transparency, or impact assessments under applicable frameworks.

### 11.2. Observations from the System

| Event / Flow | Declared | Technical Observation | Check Result |
| --- | --- | --- | --- |
| Job COURSE-REPORT-01 reads progress and generates summary report | P-STATS | Output is counts over sufficiently large groups; no external recipient | Consistent under assumptions; still check re-identification risk |
| SDK sends user ID + full lesson URLs to analytics | P-STATS | External recipient and data more granular than purpose config | **Discrepancy needing review**; do not assume metrics are anonymous |
| Support agent looks up email and progress via ticket | P-LEARN/SUPPORT | Accessed from Support account with ticket ID | Verify permissions, support purpose, and ticket scope |
| Experimental job generates dropout scores from learning history | P-ADPROFILE | Derives new per-person data | Block/review due to unapproved purpose |
| API sends email and study schedule to notification vendor | P-NOTIFY | Matches field contract, approved recipient | Aligns with design if conditions and evidence are complete |
| Data warehouse generates full-profile CSV file | P-STATS | Detailed copy, not aggregate statistics | Discrepancy needing investigation; restrict exports and handle generated file |

### 11.3. Detecting and Handling the SDK Discrepancy

1. **Capture evidence:** Purpose description, SDK config, request metadata, observed data types, recipients, and timestamps (using test data).
2. **Assess root cause:** Did the SDK add default properties, did code explicitly send user ID, or did actual purpose expand without review?
3. **Restrict activity if needed:** Block out-of-scope fields/flows, disable auxiliary features, or pause transmission pending an authorized decision.
4. **Determine transferred data:** Time window, affected subject groups, and recipients; do not extrapolate user counts from one sample request.
5. **Coordinate:** Product, Privacy/Legal, Engineering/Data, Security, and vendor review conditions, notices, further use, retention, and remediation.
6. **Verify post-fix:** Use network tests and backend/vendor checks; update purpose register, data map, change checklist, and evidence.

### 11.4. Explaining to Learners

Do not hand learners raw logs containing cryptic technical tables or other people's personal data. A helpful explanation might be at this level:

> "Learning progress is used to display lessons you have completed and help you resume courses. Aggregated information may be used to evaluate lesson completion for published purposes. If personalized recommendations are activated under applicable conditions, certain progress and topic-interest data may be used to generate suggestions. You can view information on purposes, recipients, and rights channels in the Privacy section."

In real products, wording must reflect **verified actual behavior**, processing conditions, recipients, and relevant choices; never publish "aggregated reporting only" while an SDK continues transmitting user IDs. When discrepancies are found, do not mask them with vague phrasing; route to assessment, remediation, and notification under applicable obligations.

## 12. From Internal Tracking to Data Subject Transparency

Tracking data is not solely for auditors. It enables organizations to explain things on a solid basis:

| User Question | Metadata and Evidence to Locate | Limits When Answering |
| --- | --- | --- |
| "Why does the service need this data?" | Purpose, required data, functionality, and verified basis/conditions | Do not use vague reasons like "business development." |
| "What activities is my information used for?" | Relevant data categories, purpose, processing activity, and systems | Do not guess individual usage history solely from aggregate data. |
| "Is my information transferred externally?" | Data flows, recipients, scope, export evidence, and contracts | Distinguish intended recipients from actual transfers; protect others' data. |
| "Why did I receive this recommendation?" | Input data types, logic/policy at suitable explanation level, outputs | Do not make individual-level causal claims if the system cannot substantiate them. |
| "What can I change or delete?" | Data subject linkage, purpose, retention, applicable rights and exceptions | Do not promise full deletion if valid retention obligations exist; avoid blanket refusals. |
| "Where does data remain after closing my account?" | Storage systems, replicas, recipients, retention, and processing status | Distinguish retention for legal obligations from new uses for other purposes. |

### Three Levels of Explanation

**Product level:** Readable notice describing data categories, purposes, recipients, and rights. This describes **how the service is designed/processed in general**.

**Activity level:** Describes observed data flow categories, control results, and scope applicable to a feature or reporting period.

**Individual level:** Where appropriate rights/conditions apply, identifies which data relates to a specific person, purposes, and verifiable events. This level requires identity verification, authority checks, and protecting third-party data.

Do not conflate these three levels. A dashboard reading "15,000 feature uses" does not reveal whether **individual A** was included in model B. If only aggregated data exists, explain the observation limits rather than inventing granular claims.

## 13. Writing Evidence-Based Transparency Notices

To keep notices from becoming detached boilerplate, link every key claim to where it is verified:

| What Needs to Be Stated | Internal Evidence Available |
| --- | --- |
| Which data categories we collect | Inventory, schema, payloads, SDK configs |
| Which purposes we use data for | Purpose register, feature specs, job/processing maps |
| Who/which recipient categories we share with | Data flows, contracts, export logs, vendor inventory |
| Inference, personalization, or decision workflows | Model cards, input/output lineage, purposes, and impacts |
| How long we keep data | Retention register, expiration jobs, backup policies |
| What choices/rights users have | Consent/rights flows, applicable conditions, and test results |

**Poor example:** "Your data is used only to improve your experience" — overly broad, identifies no actual activity.

**Better example (must be verified against the system):** "When you complete a lesson, we save your completion status to display progress. We use aggregated metrics from this status to measure course completion rates. If you enable personalized recommendations and the activity relies on that choice under applicable conditions, the system may use progress and selected topics to suggest upcoming lessons."

Do not promise "we never share" if the business uses cloud/email vendors; conversely, there is no need to disclose infrastructure details that create security risks when compliant transparency options exist. Content must be **accurate, intelligible, sufficiently specific, and updated when reality changes**.

## 14. Tracking Must Not Become Excessive Surveillance

A common paradox: to prove data is processed strictly per purpose, an organization builds an audit log recording **every action, every record, and every detail about users**, creating a new personal data store even more sensitive than the original one.

### 14.1. Metadata Minimization

Favor **`dataset_id`, `purpose_id`, `action`, `service`, timestamp, `recipient`, `policy version`, and outcome** instead of raw data values. If individual correlation is strictly required for a rights workflow, store references in a separate permission-restricted layer with its own purpose and retention period. Never assume centralized logs need full emails, national IDs, or IP addresses in every event.

### 14.2. Separate Employee Audits from Customer Behavioral Tracking

Monitoring employee access supports security and operational accountability; however, employee logs themselves can be personal data, especially in workplace monitoring contexts. Define clear purposes, permissions, and uses, avoiding turning privacy tooling into out-of-scope productivity evaluation.

### 14.3. Protect Integrity and Read Permissions

Investigative events are valuable only when emitted by trusted sources, protected against unauthorized modification/deletion via proper design, and read-restricted. Tier audit data: routine operations, security events, individual-linked data, or legal-request records may require distinct access controls.

### 14.4. Set Audit Retention Periods

Audit logs also require retention tied to purpose, obligations, and risk; never keep them forever simply because they are called "evidence." When deleting/anonymizing logs, weigh investigative needs, retention duties, and appropriate traceability with documented decisions and verification.

### 14.5. Do Not Treat Absence of Evidence as Evidence of Absence

Missing events can result from un-instrumented paths, dropped logs, non-standard execution, clock skew, silent features, or users accessing exported files. The accurate conclusion is **"no evidence from this observation source,"** not "no processing occurred."

## 15. Scope-Reconciliation Query Patterns

An organization can use controlled metadata tables to spot discrepancies. Example logical schema:

~~~text
approved_purpose_operations
  purpose_id | operation_id | dataset_id | recipient_id | policy_version

processing_observations
  event_id | occurred_at | purpose_id | operation_id | dataset_id
  recipient_id | status | policy_version | evidence_ref
~~~

### 15.1. Finding Operations Without Corresponding Purposes

The query below is **illustrative** SQL for a model where one observation corresponds to one dataset and recipient. Real systems may have multiple datasets/recipients per event and must normalize or structure logic differently.

~~~sql
SELECT
    o.event_id,
    o.operation_id,
    o.dataset_id,
    o.recipient_id,
    o.purpose_id,
    o.occurred_at
FROM processing_observations AS o
LEFT JOIN approved_purpose_operations AS p
  ON p.purpose_id = o.purpose_id
 AND p.operation_id = o.operation_id
 AND p.dataset_id = o.dataset_id
 AND p.recipient_id = o.recipient_id
 AND p.policy_version = o.policy_version
WHERE o.status = 'COMPLETED'
  AND p.purpose_id IS NULL;
~~~

**Interpretation:** Results form a list **needing review**, not automatically a list of violations. Causes may include a missing policy entry, version mismatch, a security/rights activity approved via a separate path, or genuine out-of-scope behavior.

### 15.2. Checking Outputs of Aggregation Flows

If the goal is generating summary reports, checking read permissions on the progress table is not enough. You must also verify the **output schema**, absence of identifying fields, avoidance of overly small groups, actual recipients, and re-identification risk. This typically requires job metadata, schema/lineage checks, and mock-data tests rather than a single reconciliation query.

### 15.3. Monitoring Observation Completeness

Reconcile actual jobs run in the scheduler against received observations; deployed API versions against enabled instrumentation points; gateway exports against export events. Aim for **scoped coverage** and handle dropped events, without claiming 100% coverage while manual or external systems remain.

## 16. Detecting Purpose Drift and Handling Discrepancies

**Purpose drift** occurs when data is reused for a new activity without corresponding updates to documentation, processing conditions, transparency, or controls.

| Signal | Risk | First Action |
| --- | --- | --- |
| BI job begins exporting new sensitive fields | Report exceeds necessary data | Compare source/target schemas, purpose, access, and business need |
| New vendor appears in egress flows | Unintended third-party sharing | Verify integration, payload fields, contract, and conditions |
| New SDK transmits stable user IDs | Tracking/identification beyond measurement purpose | Inspect live requests, config, choices, and approved purpose |
| Model job adds CRM data source | Inference beyond original purpose | Check feature/data lineage and impact assessment |
| Staff reads data warehouse outside ticket scope | Access exceeding need or role | Check permissions, ticket, action history, and valid justification |
| Logs gain multiple personal fields after release | Redundant data store created | Compare logging config, sample metadata, and redaction |
| Recipient fails to confirm deletion | Processing continues past intended lifecycle | Follow up on contracts, request status, escalation |
| Policy describes aggregate stats while job outputs per-person records | Mismatch between notice and reality | Review purpose, outputs, and conditions; fix flow or notice post-assessment |

### Alert-Handling Workflow

1. **Assign owner and priority** based on data, affected user scope, exposure likelihood, and impact.
2. **Preserve evidence safely:** event IDs, config versions, flow descriptions, timestamps, without creating unnecessary copies of sensitive data.
3. **Verify signal accuracy:** metadata mislabeling, missing mapping, test data, valid activity missing policy entry, or actual scope breach.
4. **Reduce impact if needed:** pause auxiliary jobs, revoke permissions, restrict exports, fix SDK config, or request vendor pause per workflow.
5. **Assess obligations:** coordinate Security, Privacy/Legal, and owners to determine whether an incident occurred, notifications/remediation are needed, or a PIA/DPIA revisit is required.
6. **Close the loop:** fix policy/code, test, update inventory/maps, assess affected data, and record justified conclusions.

Do not automatically turn every alert into a declaration of "a legal violation occurred"; nor treat post-discovery documentation updates as sufficient to retroactively legitimize past actions.

## 17. Evidence-Based Subject Rights, Retention, and Impact Assessments

### 17.1. When a Subject Requests to View Data

Requesters may want to know which information the organization processes about them and for what purposes. Workflows should use the inventory to locate datasets, the purpose register to explain purposes, data maps/lineage to identify systems/recipients, and evidence to verify relevant activities within permitted scope.

**Never send entire raw audit logs:** logs may contain employee info, other customers' data, security details, or out-of-scope records. Verify identity, authority, applicable conditions, and protect third-party rights.

### 17.2. Upon Consent Withdrawal or Choice Change

For consent-based processing, verify conditions and scope of the change under applicable law. Preference events and linked jobs/recipients must update to prevent out-of-scope future processing. Metadata tracking detects batches still running or vendors yet to confirm. Do not assume withdrawal automatically deletes all data validly held for other purposes.

### 17.3. When Deletion or Legal Retention Applies

Inventory/lineage helps locate primary stores, replicas, derived data, caches, logs, backups, and recipients. Tracking expiration jobs verifies whether tasks ran. **A `delete_requested` event differs from `delete_completed`**, and `delete_completed` at the source does not prove all replicas were handled.

### 17.4. During Privacy Impact Assessments

Divergence between intended processing and actual observations is a vital input for PIA/DPIA. An organization may have assessed aggregated data while live systems actually run per-person profiling. Review necessity, proportionality, transparency, identifiability, subject groups, decision impact, access permissions, and mitigations; whether formal assessment is mandatory depends on the legal regime.

## 18. Role Allocation and Operational Cadence

| Role | Key Deliverables | Accountable Evidence |
| --- | --- | --- |
| **Product/Business** | Define permitted purposes and business behavior; communicate changes | Purpose statements, feature briefs, decision logs |
| **Legal/Privacy** | Verify basis/conditions, transparency, rights, exceptions, and impacts | Legal/privacy reviews, conditional scopes, notice content |
| **Data Governance** | Manage dataset IDs, owners, catalogs, lineage, and metadata rules | Inventory and mapping reliability |
| **Engineering/Data** | Instrument APIs, ETL, jobs, exports, schemas/lineage, field enforcement | Processing events, pipeline tests, live configs |
| **Security** | Authentication, authorization, audit controls, anomalous access detection | IAM reviews, alerts, investigations, and mitigations |
| **Operations/SRE** | Event reliability, infra changes, backups, vendor integrations | Dashboards, monitoring, runbooks, lost-event handling |
| **QA/Support** | Purpose testing, evidence-backed inquiry responses, accountless edge cases | Test cases, tickets, and response records |

### Appropriate Cadence

**Pre-release:** review data flows, purposes, and observation points; block unapproved activities; update notices if needed.

**In operations:** alert on new recipients, export activities, schema changes, untagged jobs, or audit coverage loss. Prioritize by risk rather than raw alert counts.

**Periodic reviews:** sample high-risk datasets/activities to compare inventory against reality, trace lineage, and verify vendors. Record review dates and remaining gaps.

### Useful Metrics

| Metric | Meaning | Pitfall to Avoid |
| --- | --- | --- |
| Share of datasets with owner/purpose map | Level of data governance | Filling in arbitrary purposes just to meet targets. |
| Share of key flows with observations | Detection coverage | Claiming 100% coverage just because declared jobs emit logs. |
| Unreviewed new recipients | Risk of out-of-scope sharing | Counting without assessing risk severity. |
| Time to close drift alerts | Drift remediation capability | Closing alerts by turning off monitoring. |
| Share of jobs with output lineage | Traceability of derived data | Logging job names without knowing actual outputs. |
| Share of purpose changes reviewed pre-deploy | Privacy by Design integration | Rubber-stamp approvals without testing. |

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Privacy policy states purposes, so we have tracking." | Unknown whether systems diverge from text. | Link descriptions to actual events, jobs, data, and recipients. |
| Having only a data catalog without flow checks | Know tables exist, not which purposes used them. | Add purpose maps, lineage, and operation observations. |
| Trusting client-supplied `purpose_id` | Easily mislabeled or spoofed. | Verify policies, permissions, actions, data, and outputs at trusted sources. |
| Logging full payloads into audits | Creates new personal data store and increases risk. | Use metadata, references, access controls, and retention. |
| Assuming no logs means no usage | Hides blind spots in SDKs, file exports, and third parties. | Document coverage limits and reconcile independent sources. |
| Tracking only read queries, ignoring derived data | Unknown if data feeds models/partners downstream. | Track input–transform–output lineage and output purposes. |
| Recording system-level purpose instead of per-operation | One dataset gets reused across multiple purposes. | Scope at operation/flow/recipient level. |
| Treating an ALLOW event as proof of completion | Confuses pre-check decision with actual execution. | Record decision and outcome separately, then reconcile. |
| Treating every alert as a legal breach | Wastes resources, produces wrong conclusions. | Triage technically, investigate context, and conduct Legal/Privacy review. |
| Considering tracking done once data is sent to partners | Unknown how partners use/retain/delete data. | Track contracts, confirmations, rights, and verifiable evidence. |
| Sending raw logs to data-requesting individuals | May expose others' data or security secrets. | Verify rights, aggregate/redact, and review exceptions. |
| Editing docs to match faulty flows without fixing flows | Out-of-scope activity may persist. | Block/adjust behavior, review conditions, then update transparency. |

## 20. Practical Exercises

### Exercise A — Data Warehouse Purpose Drift

A centralized data warehouse holds accounts, learning progress, access history, and support tickets. Reporting uses it to measure course completion rates. Recently, Marketing asked to export a list of "low-engagement" learners with emails to run ads, even though the report's original purpose was strictly aggregated statistics.

**Tasks:**

1. Define the `purpose_id` and permitted data/operations for the aggregate report.
2. Identify where out-of-scope email queries or exports can be detected.
3. Propose a processing-event model storing no raw personal content.
4. List three signals needing investigation and controls to block out-of-scope exports.
5. Describe who must review the marketing purpose and what open conditions remain.

**Answer hint:** Purpose `P-METRICS` permits only specific fields and aggregated outputs; inspect BI queries/exports, output schemas, recipients, permissions, and lineage. Ad-targeting requests are a separate purpose requiring review—never rely solely on warehouse access or statistical purposes.

### Exercise B — Unexpected SDK Tracking

A web app claims to count only total button clicks. Testing reveals an SDK sends hashed emails, device IDs, and full URLs to an analytics vendor.

**Tasks:** (1) Distinguish declared claims from observed behavior; (2) explain indirect identifiability; (3) design a lower-data alternative; (4) specify post-fix tests and review of already-transferred data; (5) draft an updated notice only after evidence is confirmed.

**Answer hint:** Hashed emails can still relate to individuals if linkage exists; SDKs do not automatically anonymize data. Check automatic requests, recipients, and processing conditions, not just fields explicitly sent by developers.

### Exercise C — Tracing Data Used for AI

A support system stores customer chat transcripts. Data teams use a subset of tickets to train a summarization model, then add purchase history to the training set.

**Tasks:** Draw source–training set–model–output lineage; identify purposes and subject groups; propose metadata to log when training runs; state reuse risks and conditions requiring review before adding purchase history.

**Answer hint:** Training is an activity with its own purpose, inputs, model version, and affected people; it can produce derived data. Adding purchase history alters processing scope and requires checking necessity, basis/conditions, recipients, retention, and appropriate impact assessments.

### Exercise D — User Asks "Who Used My Data?"

A non-logged-in user provided a phone number as a delivery recipient. They ask what their data was used for and who it was shared with.

**Tasks:** Design an appropriate verification flow; use inventory, purpose register, data map, and evidence to respond; note audit limits; separate disclosable info from data belonging to the buyer and support agents.

**Answer hint:** Do not force the requester to own a buyer account; verify connection to the data proportionately, check rights under applicable law, provide evidence-backed descriptions of purposes/recipients, and protect others' privacy.

### Exercise E — An Audit Log That Is "Too Good"

Security builds a system tracking every access and records full request bodies, login tokens, national IDs, addresses, and health data in central logs, arguing "more detail equals more transparency."

**Tasks:** Propose a minimal metadata schema, access controls, and retention; define when deep investigation using source data is justified; explain how to test that logs do not capture out-of-scope sensitive data.

**Answer hint:** Audits should record operation, purpose, dataset, actor/service, recipient, policy/outcome, and trusted correlation IDs; avoid payloads/tokens; when granular investigation is needed, access source stores via approved, separately audited workflows.

## 21. Checklist for a New Feature

- [ ] Purposes and **actually intended operations** are clearly written.
- [ ] Purposes have verified owners, data scopes, subjects, recipients, and processing conditions.
- [ ] Datasets, APIs, SDKs, ETLs, jobs, models, file exports, and recipients within scope are inventoried.
- [ ] IDs link purpose – dataset – operation – recipient – evidence.
- [ ] Suitable observation points, trusted sources, and coverage limits are defined.
- [ ] Processing events record only necessary metadata, without creating redundant personal data copies.
- [ ] Decision events and processing outcomes are separated and reconcilable.
- [ ] Policies/reviewers are triggered for new purposes, data, models, or recipients.
- [ ] Aggregation jobs are tested for output schemas and indirect identifiability.
- [ ] SDKs are tested for live requests, auto-attached fields, and applicable choices/conditions.
- [ ] Tests exist to detect out-of-scope fields, queries, and exports.
- [ ] Alert response, impact assessment, restriction, and remediation workflows have clear owners.
- [ ] Audit logs have appropriate access controls, integrity, retention, and sensitive-data handling.
- [ ] Processes exist to reconcile vendors, retention/deletion, and derived data.
- [ ] Notices and explanatory docs link to **tested operational evidence**.
- [ ] **Unmonitored gaps** are explicitly known, never claiming no processing occurred just because logs are missing.

### "Review-Ready" Criterion

Someone outside the project can pick a random flow and trace:

**Dataset → data category/subject group → approved purpose → operation → actor/service → recipient/output → decision/outcome evidence → conditions/retention → transparency content and remaining unverified items**.

If any link cannot be established, record the missing-evidence status, risk level, and owner to inspect. A checklist does not by itself certify legal compliance.

## 22. End-of-Lesson Self-Check Questions

1. Which questions separate a data inventory from processing observations?
2. Why is a self-logged `purpose_id` in a job insufficient to prove purpose-compliant usage?
3. How do an `ALLOW` event and a `COMPLETED` event prove different things?
4. Which points require observation if data flows across SDKs, APIs, queues, data warehouses, and vendors?
5. Why is not seeing an event insufficient to claim an activity never happened?
6. What lineage and metadata does a predictive model built on learner data need?
7. If an approved purpose only permits aggregate reporting but outputs include individual emails, what must be done?
8. How can an audit log become a new privacy problem itself?
9. When a subject asks what their data was used for, why shouldn't you send raw logs?
10. How does usage tracking connect to erasure rights, retention, and PIA/DPIA?
11. Does a vendor confirming file receipt mean they deleted it on time?
12. When must both privacy notices and enforcement mechanisms be updated rather than just changing text?

**Reference hints:** Inventory states what data exists; observation states what actions were seen. Purpose IDs hold value only when reconciled against actor, action, data, output, permissions, and recipient. Decision is pre-execution verdict; outcome is execution result. Absence of logs may indicate a blind spot. Trace lineage for derived data, handle drift via review/remediation, keep audit metadata minimal, and avoid exposing third-party data when explaining. Deletion and individual rights require evaluating replicas and valid retention conditions.

## 23. Conclusion

**Transparency is not merely claiming data will be used for good purposes; transparency requires the ability to explain using verified activities.** An organization knows what it is doing with data when it can link approved purposes to tables, jobs, queries, models, accessors, recipients, and outcomes—while candidly identifying where evidence is still lacking.

For your next feature, pick **one personal dataset and three operations using it**. Build a purpose–operation–recipient table, log metadata for operations using test data, run a test simulating **purpose misuse**, inspect both policy decisions and processing outcomes, and try explaining the result in plain language to users. That connects *data discovery*, *purpose limitation*, *Privacy by Design*, and subject rights into a system that can be continuously tracked, explained, and improved.
