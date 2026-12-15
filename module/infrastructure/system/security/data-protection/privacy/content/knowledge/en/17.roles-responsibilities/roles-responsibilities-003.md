# Responsibilities of the Developer

Within the **Roles and responsibilities** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**, the developer is the person who turns privacy protection decisions into **actual software behavior**. A product may state “we only collect necessary data” or “users can withdraw their choice,” yet those statements hold true only when forms, APIs, SDKs, queues, databases, reports, logs, and related systems actually operate as described.

For example: a learning platform has a toggle to turn off optional analytics. The frontend switches the displayed state to “Off,” yet the SDK already initialized before reading the choice and a background task continues forwarding events to a vendor. The developer cannot consider privacy work complete merely because the UI responds. **Technical responsibility means controlling data accurately at every relevant processing point**, while clearly reporting system assumptions, dependencies, and limitations.

Conversely, developers should not take it upon themselves to decide all legal questions: whether data may be used for a new purpose, which processing basis is suitable, mandatory retention durations, or notice duties in each country are decisions requiring **Product/Business, Privacy/Legal, Security, and processing owners** collaborating by process. Developers are responsible for **asking timely questions, surfacing technical capabilities and risks, enforcing approved conditions, testing, and providing evidence**.

This lesson focuses on the developer’s daily work across the personal data lifecycle: **purpose specification, collection minimization, Privacy by Design, transparent notice, consent/choice, sharing control, retention, deletion, supporting subject rights, and privacy impact assessments**.

> **Core principle:** Developers do not merely protect data from unauthorized access; developers must also help ensure data **is collected within scope, used for the right purpose, shared to the right places, retained for the right duration, and handled accurately for individual rights**. When requirements are unclear, never expand processing based on the assumption “if we have the data, we can use it.”

**Legal note:** Rights, processing conditions, notice duties, deadlines, and PIA/DPIA thresholds vary by law and context. This lesson provides a technical practice framework and does not certify that a specific mechanism or duration always meets every regulation.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Interpret concrete developer responsibilities in Privacy by Design, distinguishing them from Product, Privacy/Legal, Security, Data, Operations, and processing owner roles.
2. Translate assessed purposes, data scopes, retention, rights, and choices into **user stories, data contracts, API designs, controls, and acceptance criteria**.
3. Identify personal data not only in user tables, but also in **events, telemetry, logs, caches, exports, inferred data, backups, and development environments**.
4. Implement **data minimization** across field types, granularity, frequency, recipients, duration, and copy counts.
5. Build **privacy by default**, enforcing consent/choice states at the exact points of data generation and transfer, not only in the UI.
6. Design access, rectification, deletion, restriction, and export for the right subject within applicable rights scope.
7. Manage APIs, SDKs, and recipients so data is not transmitted beyond defined purposes.
8. Protect data in dev/test environments, CI/CD pipelines, logs, monitoring, and incident workflows.
9. Write happy-path and failure-case tests; record evidence in pull requests and operational handoffs.
10. Know when to **escalate issues for purpose, risk, or PIA/DPIA review**, instead of rewriting notice copy or expanding scope unilaterally.

## 2. What Are Developers Accountable For, and What Do They Not Decide Alone?

Developers own the quality of **technical design and execution** within assigned scope. This includes proactively surfacing mismatches between business documentation and actual code.

### 2.1. Responsibilities Developers Typically Perform Directly

- Ask which data is genuinely needed and which purpose uses each field.
- Design APIs, schemas, events, and jobs that process only defined fields.
- Implement access control by **subject, resource, purpose, and role**, not merely logged-in state.
- Apply approved choice states or processing conditions across relevant systems.
- Reduce sensitive data in logs, errors, analytics, caches, and test environments.
- Validate data before transferring to third parties.
- Design TTLs, retention jobs, deletion flows, exception conditions, and copy-handling capability.
- Support tracing source data to computed/inferred data, exports, and reports.
- Write tests, review code, monitor drift, and handle bugs or incidents.
- Update technical docs, flow owners, and operational evidence.

### 2.2. Matters Requiring Coordination or Approval

Developers **do not unilaterally conclude**:

- Whether a new processing purpose has a valid basis.
- Which data may be reused from an old purpose.
- Whether consent is the appropriate basis for a given activity.
- Whether a deletion request can be fully fulfilled or has a retention exception.
- Whether a vendor or data transfer meets relevant conditions.
- Whether a PIA/DPIA is legally mandatory.
- Whether residual risk is acceptable under organizational authority.

Developers must **provide technical facts**, propose data-reduction options, state dependencies, and flag unapproved states. When a required decision is missing, never treat silence as permission to deploy live data processing.

### 2.3. A Practical Allocation Table

| Question | Developer Primarily Responsible For | Who Must Coordinate/Confirm? |
| --- | --- | --- |
| “Do we need to collect IP addresses to display learning progress?” | Technical flow analysis, lower-data options, locating where it is already collected. | Product/Business and Privacy/Legal determine purpose/conditions. |
| “May the tracking SDK run before user choice?” | Designing block points and client/server tests. | Privacy/Legal determines conditions; Product/UX designs choices. |
| “Who can view class reports?” | RBAC/ABAC, resource checks, APIs, and exports. | Business owner defines scope; Security/Privacy reviews. |
| “How long are events retained?” | Implementing retention, TTLs, deletion, and copy checks. | Data owner and Privacy/Legal decide schedules/exceptions. |
| “What copies can learners request?” | Locating exact records, safe export, restricting third-party data. | Rights team and Privacy/Legal decide scope. |
| “Can data be sent to an AI vendor?” | Describing payloads, network flows, logs, technical locations, options. | Vendor management, Security, Privacy/Legal, Business. |
| “What if a bug sent data to the wrong person?” | Containment, impact reduction, preserving evidence, and technical fix. | Incident response, Security, Privacy/Legal, and notification decision-makers. |

Not every organization uses identical titles. What matters is that **every decision has an accountable person and developers do not ship out-of-scope processing simply because approval ownership is unclear**.

## 3. Distinguishing Developer, Security Engineer, and Privacy Officer

Roles overlap yet have different focal points.

**Developers** build software and enforce processing boundaries in code, configs, data, APIs, and automation.

**Security engineers** focus on threats, access controls, confidentiality, abuse prevention, detection, and response. Several privacy controls rely heavily on Security support.

**Privacy officers/DPOs or privacy teams**, when an organization has them, support/monitor or advise on obligations, policies, rights, risk assessments, and governance per actual authority. **Never assume the DPO is directly responsible for writing code or solely owning every business decision.**

**Product/Business** defines the problem, purpose, value, and necessity of the activity; coordinates deciding options within assessed boundaries.

A single design question may involve all four:

> Product asks: “We want to measure course effectiveness.” The developer proposes course-level metrics instead of every click. Security defines access control and transmission safeguards. Privacy/Legal reviews purpose, data, basis, transparency, and rights. The decision is recorded, then the developer implements and tests within scope.

### 3.1. Do Not Transfer Responsibility to a Document

A document marked “Privacy approved” does not prove code works correctly. Conversely, passing technical tests does not by itself prove an activity meets all legal obligations. Connect **decision → requirement → implementation → testing → operations**.

## 4. Illustrative RACI for Privacy Activities

RACI describes **R – Responsible** (executes), **A – Accountable** (ultimately accountable under process), **C – Consulted** (consulted), **I – Informed** (informed). The table below is only an **organizational example**, not a single prescribed org chart.

| Activity | Product/Business | Developer | Privacy/Legal | Security | Operations/Data |
| --- | --- | --- | --- | --- | --- |
| Define feature purpose | **A/R** | C | C | C | C |
| Design minimal data | A | **R** | C | C | C |
| Assess processing conditions | A per governance mechanism | C | **R/C** per authority | C | I |
| Design data contract/API | C | **A/R** within technical scope | C | C | C |
| Implement authorization and encryption | C | **R** | C | **A/C** per structure | C |
| Configure choice/consent | A for UX/scope | **R** technical | C for conditions | C | C |
| Draft and approve notice | A for business content | C for system facts | **R/C** | C | I |
| Execute retention/deletion | A for need | **R** technical | C | C | **R** operations |
| Handle data subject requests | C | **R** technical support | C per rights | C | **R** case management |
| PIA/DPIA and risk approval | A per mechanism | C/R provide evidence | **R/C** specialist | C/R | C |
| Respond to data exposure bugs | I/A per authority | **R** isolate/remediate | C on obligations | **R** technical coordination | R support |

**RACI must be tailored** so each major decision has a real Accountable party, rather than blindly copying the table. If legal accountability rests with the organization as controller, hiring a vendor or assigning tasks to a developer does not transfer that responsibility away.

## 5. Responsibilities Across the Software Development Lifecycle (SDLC)

Developers must bake privacy into daily decisions, rather than waiting for pre-release checks.

| Phase | Developer Must Do | Deliverable Evidence |
| --- | --- | --- |
| **Discovery/refinement** | Clarify purpose, data, users, recipients, rights, and risks. | Questions, assumptions, field inventory, draft flow diagram. |
| **Requirements** | Define data contracts, default constraints, negative paths, acceptance criteria. | User stories, acceptance criteria, PRIV-* requirements. |
| **Architecture** | Design data boundaries, access control, scoped IDs, retention, and rights flows. | ADRs, data flow map, trust boundary diagrams. |
| **Implementation** | Enforce schemas, field filtering, permissions, consent gates, TTLs, safe logs. | Code, configs, migrations, unit tests. |
| **Review** | Check new data, SDKs, queries, logs, permissions, and impactful actions. | PR checklist, review findings, discrepancy notes. |
| **Test/release** | Test happy/denial paths, sync bugs, exports, caches, backfills, recipients. | Test reports, deployment checks, and release conditions. |
| **Operations** | Monitor drift, incidents, retention jobs, DSARs, copies, and config drift. | Dashboards, alerts, runbooks, reassessment schedule. |
| **Change/decommission** | Review new purposes/recipients; handle data and rights when retiring features. | Change decisions, cleanup evidence, dependency maps. |

In Agile workflows, these steps repeat every sprint. **A feature changing only a few lines of code can still be a material change** if it adds a data field or a new recipient.

## 6. First Step: Understand the Data Before Coding

Before creating an endpoint or migration holding personal data, the developer should know at least:

1. **Who is the data subject?** Learners, instructors, parents, visitors, or people mentioned inside content.
2. **Where does the data originate?** User input, partner API, automatic tracking, or inferred outputs.
3. **What is the assessed purpose?** Login, progress, certificates, support, metrics, or marketing.
4. **Which fields are mandatory?** Each field needs a concrete rationale.
5. **Who needs to access or receive it?** Internal services, instructors, vendors, dashboards.
6. **How long is it retained?** Approved policy/criteria, exceptions, and trigger points.
7. **Are choices or rights supported?** Notices, consent, withdrawal, access, rectification, deletion.
8. **Is new data generated?** Progress metrics, prediction scores, embeddings, segment labels.
9. **Are there unclear legal constraints or risks?** Children, sensitive data, transfers, profiling.
10. **What is the dependency map?** Event bus, warehouse, logs, caches, backups, vendors.

If critical answers are still “unknown,” **document the gap, owner, and prerequisites before deploying live processing**. Do not plug in 365 days or label a purpose “analytics” just to make a data contract syntactically valid.

## 7. Data Minimization Is a Responsibility in Code

One of the most effective ways developers protect data is **not collecting, generating, transmitting, or retaining unnecessary data**.

### 7.1. Six Dimensions of Minimization

- **Data categories:** drop fields not serving the purpose.
- **Precision:** do not collect exact GPS if coarse region suffices; do not collect millisecond timestamps if dates suffice.
- **Frequency:** record completion events rather than every mouse movement.
- **Subject scope:** do not collect an entire class if only one course’s aggregate is needed.
- **Recipients/copies:** transmit only needed fields to services that genuinely need them.
- **Duration:** limit raw data and copies no longer serving the purpose.

### 7.2. Learning Progress Feature Example

| Field | Used For What? | How the Developer Should Examine It |
| --- | --- | --- |
| Internal learner ID | Link progress to right subject. | Use only within defined scope; do not replace with email in every event. |
| Lesson ID | Identify completed lesson. | Needed if purpose tracks per-lesson completion. |
| Completion status | Display progress. | Needed; can emit only on state transitions. |
| Completion time | Reconciliation/stats if needed. | Check whether minute, hour, or day precision suffices. |
| Email | Send notifications or manage account. | Do not inject into progress events if internal ID suffices. |
| GPS coordinates | Unneeded for basic functionality. | Do not collect without separate purpose/conditions. |
| Every cursor action | Unneeded for basic functionality. | Do not enable just because the SDK supports it. |
| “Dropout risk” output | Separate inference purpose. | Do not generate without review and impact assessment. |

### 7.3. Reduce at the Source, Do Not Wait Until the Warehouse

If an SDK collects and sends data to a vendor first and the team filters it in an internal warehouse later, filtering **does not undo the prior collection/transfer**. Developers must enforce controls at event generation and before any transfer boundary.

### 7.4. Minimize Derived Data as Well

Fields computed from personal data can remain personal data. A “needs help” label or embedding vector may carry signals about an individual even without an email address. Purpose, recipients, retention, and update/deletion paths are still required.

## 8. Designing Data Contracts and Schemas

A data contract clarifies what data may appear at a processing point. Developers should prefer **approved field allowlists** and schema enforcement instead of accepting every client-sent field and dumping it into the database.

### 8.1. Illustrative Event Contract

~~~yaml
event_contract:
  id: learning.lesson_completed.v1
  status: draft_requires_approval
  purpose: display_learning_progress
  subject_category: learner
  producer: learning_api
  allowed_fields:
    - learner_scoped_id
    - course_id
    - lesson_id
    - completed
    - completion_day
  disallowed_for_this_purpose:
    - raw_email
    - precise_gps
    - advertising_identifier
    - mouse_movement_history
    - unrelated_support_notes
  consumers:
    - progress_service
    - approved_course_reporting_service
  retention_ref: verified_progress_retention_required
  source_data_owner: assigned_product_owner
  privacy_review_ref: pending
  schema_review_ref: pending
  change_triggers:
    - new_field
    - new_consumer
    - new_purpose
    - changed_retention
~~~

Pending/required values denote **conditions requiring verification**, not approval. A purpose field written in YAML does not by itself prove processing is permitted under applicable law.

### 8.2. Validation at Boundaries

Checks should cover:

- Data types, value ranges, sizes, and formats.
- Disallowed fields, including “debug” fields.
- Product/class-scoped identifiers and source validity.
- Whether the sender is authorized to emit events on behalf of the subject.
- Whether sensitive fields leak into validation/schema errors.
- Whether contract versions and consumers remain compatible with changes.
- Whether rejected payloads are dumped verbatim into logs or dead-letter queues.

**Rejecting excess payloads while logging raw payloads verbatim** still creates an out-of-purpose data store.

## 9. Privacy by Default Is System Behavior

**Privacy by default** requires initial configurations not to enable redundant processing or processing missing required conditions.

Examples:

- Learning profiles are not public to everyone by default.
- Class reports display only data belonging to authorized resources.
- Optional analytics events are collected only once conditions for that purpose are met.
- Data fields are not auto-included in every object merely because the backend table has those columns.
- Exports do not default to full account details.
- Inferred results are not auto-shared with every staff member who can log in.

### 9.1. Do Not Treat the UI as the Only Enforcement Point

Turning off a button in the frontend is insufficient if:

- The SDK auto-starts on app launch.
- The backend still emits events.
- Periodic ETL pulls old data for out-of-scope analysis.
- A queue holds unchecked messages.
- Caches serve results to users whose access was revoked.
- Third parties keep receiving data after config changes.

Identify **enforcement points** and test each one.

### 9.2. Handling Unknown States

When the system cannot fetch choice state or permissions, do not default to “unknown = permitted” for activities allowed only with a valid choice. Failure behavior must be assessed per function and applicable basis; do not apply one blanket “block all services” or “allow everything” rule across the entire system.

## 10. Responsibilities for Consent and User Choices

Developers implement **choice mechanisms aligned with defined conditions**; they do not decide unilaterally that all activities need consent or that continued user usage suffices.

### 10.1. Separating Three Layers

1. **Processing basis/conditions per purpose:** assessment outcome from authorized functions.
2. **User decision when choice applies:** grant, deny, modify, or withdraw; scope and timestamp.
3. **Technical enforcement policy:** APIs, SDKs, jobs, and recipients process only under valid conditions.

Clear **purpose_id** values are required. A single “Allow everything” toggle should not span distinct purposes when applicable conditions require separation.

### 10.2. What Developers Must Test

- No choice yet: how does the system behave?
- User declines optional purpose: do SDKs and APIs stop collecting/sending?
- User re-enables: which state takes effect and from when?
- Withdrawal: are jobs, queues, caches, and recipients handled within scope/conditions?
- Account switch on the same device: does state leak onto the wrong person?
- Connection loss to the choice service: is there an approved fallback path?
- Restore from backup: do old states overwrite newer decisions?
- Notice update: does it auto-convert everyone to “consented”?

**Privacy notices and consent evidence are two distinct artifacts.** Opening a notice does not prove a user consented to all purposes.

### 10.3. Pseudocode Controlling Optional Events

~~~text
function publishOptionalAnalyticsEvent(event, subject, purpose):
    policy = loadApprovedProcessingPolicy(purpose)
    state = loadCurrentChoiceState(subject, purpose)

    if not policy.isApplicable:
        return NOT_PERMITTED

    if policy.requiresConsent and not state.isValidGrant:
        return NOT_PERMITTED

    payload = allowlistedFieldsForPurpose(event, purpose)

    if payload contains any unexpected field:
        return REJECT_AND_LOG_METADATA_ONLY

    return publishToApprovedConsumers(payload, purpose)
~~~

This pseudocode illustrates control logic, not production code. Actual processing conditions may differ; rely on assessment results and verify timestamps, data types, recipients, network errors, race conditions, and policy versions.

## 11. Developers and Supporting Data Subject Rights

Data subject rights are executable only if the system can **find accurately, understand accurately, and process accurately** across relevant locations. Specific rights and limits depend on applicable law.

### 11.1. Right to Know and Be Informed

Developers supply technical facts to notices and rights teams: which data types are recorded, sources, purposes, recipients, storage locations, inferred data, and execution paths. Do not let a notice claim “no data shared” while an SDK actually sends data to a vendor.

### 11.2. Right of Access/Copy

Provide tools to query the right subject, verify scope, and exclude third-party data. Do not export solely by unverified self-declared email if that risks mis-matching; do not dump every joined table if columns fall outside the fulfilled right.

### 11.3. Rectification

Updating one field in the primary database is insufficient if warehouses, search indexes, caches, dashboards, and models use stale copies. Maintain **lineage** and processes to identify dependencies for appropriate recomputation or invalidation.

### 11.4. Erasure/Restriction

Distinguish erasable data, data retained under valid obligations, data in dependent systems, and cases requiring processing restriction. Developers implement decisions per approved policy, rather than assuming “delete account” wipes every copy immediately.

### 11.5. Withdrawing Consent or Objecting

Depending on applicable basis and rights, ensure state affects all in-scope processing points. A withdrawal event must not only update a preference table while ignoring queues, batch jobs, or SDKs.

## 12. Identifying the Right Person and Authorizing the Right Resource

Identification mistakes create risks of both **wrongful disclosure** and **editing/deleting the wrong person’s data**.

### 12.1. Scoped Identifiers

If two schools share student ID “1234,” do not merge records solely on that ID. Use scoped IDs or trusted source mappings. Duplicate names, birthdates, or emails also have limitations.

### 12.2. Authentication Does Not Equal Authorization

A validly logged-in instructor does not automatically gain access to every class. Authorization checks must rely on **role, course/class relationship, resource, and purpose** per design.

### 12.3. Never Trust the Client

Parameters like `learner_id`, `class_id`, or `is_admin` sent from a browser cannot serve as authorization proof. Backend endpoints must verify identity, relationships, and access policies on every call.

### 12.4. Exports and Background Tasks Must Also Enforce Permissions

Dashboard rules must apply to export APIs, jobs, caches, and reports. Many vulnerabilities appear not on main screens, but on CSV export endpoints or rarely tested routes.

### 12.5. Verifying Rights Requesters

When a DSAR involves specific personal data, verify identity and authority **proportionally to risk**. Do not default to forcing ID uploads for public inquiries, nor rely solely on an unverified email or student ID when exporting sensitive data.

## 13. Retention, Deletion, and Responsibility for Copies

Retention limits cannot stay solely in policy prose. Developers must build execution paths and **test evidence**.

### 13.1. Do Not Pick Retention Periods Yourself

For each data type, obtain an assessed duration or criteria: accounts, progress, security logs, support records, analytics events, inferred data, exports, backups, consent evidence, and rights request records may all differ.

Developers build retention mechanisms **against approved policies**, rather than picking 30/90/365 days out of scheduler convenience.

### 13.2. Distinguish Storage Locations

| Storage Location | Risk if Missed | Developer Responsibility |
| --- | --- | --- |
| Primary business store | Data lingers after purpose ends. | Design expiry/deletion and exception conditions. |
| Data warehouse | Copies or derived tables remain. | Trace ETL and retention rules. |
| Search index | Old records remain searchable. | Handle state synchronization. |
| Cache | Deleted data stays displayed. | Invalidation, TTLs, and access checks. |
| Queue/dead-letter | Records can be replayed. | Limit payloads, message age, and replay guards. |
| Log/trace | Sensitive data outside needs. | Redaction, logging policy, and retention schedule. |
| Backup | Old data reappears after restore. | Recovery procedures, reapplying delete/restrict states. |
| Vendor/exports | Data outside primary systems. | Clarify ownership; support notice/deletion per conditions. |

### 13.3. Steps to Execute a Deletion Request

1. Receive scope decision after verifying rights and valid exceptions.
2. Locate original records, dependent sources, and recipients.
3. Block jobs that re-ingest or regenerate data within target scope.
4. Execute deletion/restriction per policy and system.
5. Handle derived data, caches, indexes, exports, and recipients per obligations.
6. Record outcomes and necessary retention exceptions minimally.
7. Verify restores/replays do not return data to prohibited states.
8. Hand over evidence to respond to the data subject.

Do not mark “done” simply because a delete query on one table returned success.

## 14. Logging, Tracing, and Monitoring Are Also Data Processing

Logs are where personal data easily appears **by accident**. A 400 error may dump the raw request body; a trace may capture an authorization header; a dead-letter queue may hold sensitive payloads longer than the primary DB.

### 14.1. Data That Generally Should Not Enter Logs by Default

- Passwords, OTPs, session tokens, cookies, or secret keys.
- ID document scans and DSAR verification artifacts.
- Free-text content from support tickets or sensitive submissions.
- Full user profiles and third-party data.
- Emails/addresses/phone numbers unless genuinely needed for monitoring purposes.
- AI payloads, prompts, or responses holding unneeded personal data.
- Identity mapping tables and fields enabling cross-purpose linking.

### 14.2. Safer Logging

- Use structured logs with a **field allowlist**.
- Log error codes, operation types, scoped correlation IDs, and states instead of full payloads.
- Mask or strip sensitive fields before the log sink.
- Enforce role-based access on logs; apply appropriate retention schedules.
- Inspect log forwarding to APM/SIEM vendors.
- Test error conditions, exceptions, retries, and message queues.
- Avoid reusing one persistent tracking ID to link across purposes unnecessarily.

### 14.3. Do Not Let Tests Leak Extra Data

When testing log redaction, use synthetic data to verify rules. Never inject real user information into logs just to “prove” the blocker works.

## 15. How Security Engineering Supports Privacy

Developers typically work with Security to implement:

- Authentication, authorization, and least privilege.
- Encryption in transit and at rest proportional to risk.
- Key, secret, token, and session lifetime management.
- Access controls on APIs, datastores, and analytics systems.
- Protections against bulk export or unauthorized access.
- Monitoring configuration drift and anomalous behavior.
- Vulnerability management and incident response.
- Environment, service, and identifier-scope isolation.

Still, **encrypted data can still be data that never needed collecting**. Ask “why does this data exist?” rather than stopping at “is it encrypted?”.

### 15.1. Privacy Threat Modeling

A threat model should cover **privileged abuse**, out-of-purpose data joining, statistical re-identification, and harmful decisions from inferred data—not just external attackers.

Example: an instructor has dashboard access yet views reports for unassigned classes, or a vendor receives two datasets sharing the same learner ID and links activities across purposes.

## 16. SDKs, APIs, Vendors, and Data Sharing

When integrating a vendor, the developer must maintain a **technical fact sheet**: which exact fields go out, when, via which path, for which purpose, and to which recipient.

### 16.1. Before Integration

- Check default configurations of SDKs and APIs.
- List auto-collected data: device IDs, IP, timestamps, user agents, events, payloads.
- Determine whether data is sent before user interaction or before conditions are met.
- Verify actual domains/endpoints and processing regions via verifiable docs and configs.
- Document recipients, purposes, functions, and payload bounds.
- Coordinate with Vendor Management/Privacy/Legal/Security when conditions, contracts, or transfers need review.

### 16.2. During Implementation

- Filter fields at the source, not only after the recipient receives them.
- Do not pass full account profiles into SDKs just to tag an event.
- Bind purpose and choice state where appropriate.
- Control errors and retries so data is not re-sent after conditions change.
- Configure permissions, access keys, and retention per assessed contract.
- Keep data flow maps updated; do not add uncatalogued endpoints without review.

### 16.3. After Integration

- Test actual network traffic and payloads across states.
- Re-review when the vendor updates SDKs, processing regions, or sub-services.
- Track SDK version and dependency changes.
- Check recipient support for rights requests, deletion, and incident handling.
- Do not treat a vendor’s “privacy-first” marketing claim as proof the product meets requirements.

A minor library update can change **recipients or data types**; that is a review trigger.

## 17. Frontend, UX, and Transparency Responsibilities

Frontend developers also hold critical accountability: where users enter data, read explanations, and express choices.

### 17.1. Right Information at the Right Point

- Forms mark required and optional fields accurately.
- Just-in-time notices link to the full, version-matched notice.
- If a feature uses new or inferred data, users have a way to understand before use per applicable conditions.
- Withdrawal/preference change mechanisms are not buried out of sight.
- Do not use colors, placement, or misleading flows to nudge consent.

### 17.2. Do Not Equate UI with Enforcement

An “opt out of marketing email” switch must connect to backend, queues, send schedules, and recipients. A “delete data” button must create a tracked request with scoped statuses and outcomes, rather than merely hiding the account in the UI.

### 17.3. Accessibility and Language

Notices, rights channels, and choices must support keyboards, screen readers, mobile devices, and appropriate languages. Translations must not alter the meaning of rights, purposes, or choices. Developers work with UX/Privacy to test these.

### 17.4. Avoiding Accidental Collection

Autofill, hidden fields, form telemetry, crash reporting, or session replay tools can capture sensitive user inputs. Inspect actual configs, mask sensitive inputs, and bound tools by purpose—especially on support and rights forms.

## 18. Developers and Inferred Data, Analytics, and AI

Development teams must not assume model scores, embeddings, or user segments are “no longer personal data” merely because values were transformed.

### 18.1. Questions Before Using a Model

1. Which specific purpose is the model used to achieve?
2. Which source data is necessary, and where can it be reduced?
3. Does data involve children or sensitive groups?
4. Which new outputs about individuals does the model produce?
5. Do outputs merely suggest content or affect opportunities/decisions?
6. Who sees or receives outputs, and for how long?
7. How are outputs updated, corrected, or invalidated when source data is wrong?
8. Are external vendors or training/reuse activities requiring assessment?
9. Are bias, inaccuracy, and rights-impact tests performed?
10. Is a PIA/DPIA or deeper review required by law and risk?

### 18.2. Provenance and Lineage

If two learners’ progress records are mis-merged, a model may generate false labels. Developers must know **which sources produced each output** to fix sources, recompute results, recall exports, and check recipients.

### 18.3. Do Not Expand Purpose via Prompts

A team might send existing data to a model with the prompt “analyze as deeply as possible.” That does not authorize inferring attributes or building new profiles outside purpose. Bound inputs, tasks, outputs, retention, and output users.

## 19. Development, Testing, and CI/CD Environments

### 19.1. Test Data

Prefer **synthetic data, simulated data, or appropriately de-identified and assessed data**. Do not copy production databases onto laptops/staging just to reproduce bugs easily.

If personal data is truly needed in test environments, there must be an assessed purpose, conditions, scope, access controls, duration, and safeguards. Do not call a copy “anonymous” while lookup tables or linkable attributes remain.

### 19.2. Secrets and Configuration

- Never commit tokens, passwords, or keys for systems holding personal data.
- Do not let test environments share production credentials without valid mechanisms.
- Control permissions of pipelines, bots, and artifacts.
- Do not emit personal payloads into build logs, test reports, or screenshots.
- Check what fields CI/CD artifact stores and error analyzers retain.

### 19.3. Data Migrations and Backfills

Migrations can multiply copies or move data across regions. Before running, developers must check:

- Is selected data strictly within scope?
- Does it add fields or alter purposes?
- Are retention schedules and permissions preserved?
- Are there safe rollback paths, log minimization, and temp-file cleanup?
- Will backfills resurrect deleted/restricted data or withdrawn choices?
- Who approves changes carrying significant impact?

A backfill query succeeding does not prove data was not processed out of purpose.

## 20. Technical Diagram: Privacy Controls in a Learning Platform

An illustrative flow:

~~~mermaid
flowchart LR
    U["Learner"] --> WEB["Web/Mobile and contextual notices"]
    WEB --> AUTH["Auth and Authorization Service"]
    WEB --> API["Learning API: schema and purpose"]
    AUTH --> API
    API --> DB[("Account/Progress Data")]
    API --> EVT["Allowlisted Event Producer"]
    EVT --> BUS["Event bus / queue"]
    BUS --> JOB["Conditional progress/analytics jobs"]
    JOB --> WH[("Reporting warehouse & derived data")]
    API --> CHOICE["Purpose-scoped choice state"]
    CHOICE --> EVT
    CHOICE --> JOB
    JOB --> VENDOR["Assessed Vendor"]
    DB --> RIGHTS["Rights fulfillment service"]
    WH --> RIGHTS
    RIGHTS --> U
    DB --> RET["Retention and deletion handler"]
    WH --> RET
    API --> LOG["Minimal logs and monitoring"]
~~~

**Points developers must verify:**

- Web/mobile does not send excess data or start SDKs violating conditions.
- API checks subject, resource, schema, and purpose scope.
- Event producer filters fields before publishing, without logging full payloads on error.
- Background jobs recheck state and stop processing outside applicable conditions.
- Reporting warehouse maintains lineage, retention, access controls, and derived-data correction mechanisms.
- Vendors receive only assessed payloads/conditions.
- Rights service returns data to the right person within proper scope and handles copies.
- Retention does not apply solely to the primary database.
- Monitoring catches drift without creating sensitive log stores.

The diagram **does not verify** that every flow has a basis or processing authority; it is an architectural sketch to validate against the real system.

## 21. Pseudocode Example: Recording Learning Progress Endpoint

An example of control ordering:

~~~text
function completeLesson(request, authenticatedSubject):
    policy = loadApprovedPurposeAndDataPolicy("learning_progress")
    if policy is missing or inactive:
        return HOLD_PROCESSING_FOR_REVIEW

    if not canAccessCourse(authenticatedSubject, request.courseId):
        return FORBIDDEN_WITHOUT_PERSONAL_DETAILS

    event = {
        learnerScopedId: deriveAuthorizedLearnerId(authenticatedSubject),
        courseId: validateCourseId(request.courseId),
        lessonId: validateLessonId(request.lessonId),
        completed: true,
        completionDay: approvedDayPrecision(now())
    }

    if not matchesApprovedContract(event, policy):
        return REJECT_WITH_METADATA_ONLY_LOG

    saveProgressUnderApprovedRetention(event)
    publishOnlyToApprovedConsumers(event, policy)
    return MINIMAL_SUCCESS_RESPONSE
~~~

### 21.1. What the Example Illustrates

- Users cannot supply someone else’s learner ID to record progress for them.
- Payloads are built from **approved fields** instead of copying raw requests.
- Purposes and retention mechanisms are not assumed.
- Error responses do not disclose personal information.
- Recipients must have defined scopes.

### 21.2. What the Example Does Not Solve Yet

Pseudocode does not replace:

- Real authentication and replay protection rules.
- Verifying legitimacy of a lesson completion.
- Transaction, race condition, retry, and idempotency handling.
- Rate limits and abuse protections.
- Rectification/deletion and warehouse/backup sync mechanisms.
- Assessed legal conditions for the purpose.
- End-to-end testing.

Do not deploy pseudocode directly as production code.

## 22. Rights Workflow: Designing Multi-System Discovery and Handling

A key lesson for developers is that rights requests **are not just queries on the user table**.

### 22.1. Data to Identify

| Source | Example | How to Review |
| --- | --- | --- |
| Account | Name, email, status. | Identity and verification source. |
| Progress | Completion events, certificates. | Course-scoped data and history. |
| Derived | Rates, recommendation labels. | Lineage and post-edit/delete updates. |
| Analytics | Events and segments. | Purpose, choice, and duration. |
| Support | Tickets, attachments. | Third-party content and sensitive data. |
| Logs | Security indicators. | Permission scope and valid exceptions. |
| Vendors | Email, analytics, AI. | Coordination duties and processing evidence. |
| Backups | Recovery copies. | Retention policy and restore handling. |

Not all data is provided or deleted verbatim on every request; **rights scope and exceptions** must be evaluated under applicable law.

### 22.2. Orchestration Pseudocode

~~~text
function processApprovedRightsAction(case):
    verifyCaseDecisionAndScope(case)
    verifyRequesterIdentityAndAuthorityAsRequired(case)

    targetRecords = locateSubjectRecordsWithVerifiedIdentityMapping(
        case.subjectReference,
        case.approvedScope
    )

    affectedSystems = mapDataLineageAndRecipients(targetRecords)
    actionPlan = applyApplicableRightsRules(affectedSystems, case)

    for each system in actionPlan:
        executeOnlyApprovedAction(system, case)
        recordMinimalStatusAndExceptions(system)

    validateDependentDataAndSafeDelivery(case)
    return actualVerifiedOutcomeForRightsTeam(case)
~~~

Check real execution steps and resilience; never mark success while jobs or recipients remain pending within required scope.

## 23. Acceptance Criteria: Writing Testable Conditions

Statements like “system is privacy compliant” or “data is well protected” are insufficient for QA.

### 23.1. Test Criteria for Data Minimization

~~~gherkin
Feature: Record progress with minimal data

  Scenario: Learner completes a lesson
    Given the learner is authenticated and authorized in the current course
    When the system confirms lesson completion
    Then the event contains only approved fields for progress
    And contains no email, precise location, or advertising identifiers
    And consumers receive only fields within approved scope

  Scenario: Client injects extra personal data
    Given the client sends a payload with an outsideApprovedContract field
    When the API validates the request and data contract
    Then the out-of-contract field is neither stored nor forwarded
    And error logs contain no values from the rejected field
~~~

### 23.2. Test Criteria for Choice and Authorization

~~~gherkin
Feature: Purpose-based permission and choice control

  Scenario: User declines optional analytics
    Given this analytics purpose requires valid consent
    And the learner's current state is declined
    When the frontend opens and the analytics job triggers
    Then the SDK collects no events for that purpose
    And the API emits no events to the corresponding recipient
    And background jobs process no data outside approved conditions

  Scenario: Instructor does not belong to the course
    Given the instructor only has permission to view course A
    When the instructor requests reports for course B
    Then the API returns no data from course B
    And report downloads enforce the same permission limits
~~~

### 23.3. Test Criteria for Retention and DSAR

~~~gherkin
Feature: Cross-system retention and subject rights

  Scenario: Data exceeds retention schedule with no valid exception
    Given a record has exceeded its approved retention policy
    When the expiry job runs
    Then the system processes the record per approved policy
    And updates dependent data states per design
    And records minimal execution evidence

  Scenario: Source data is rectified
    Given a progress metric depends on an erroneous completion state
    When the source fix request is approved and executed
    Then dependent results are recomputed or invalidated per policy
    And stale results stop displaying outside approved conditions
~~~

**These scenarios are illustrative**, not statutory processing rules or retention policies. Real acceptance criteria must reflect the organization’s assessed decisions, architecture, permissions, and exceptions.

## 24. Pull Requests and Code Reviews Through a Privacy Lens

Every PR touching personal data should include concrete questions proportional to the change.

### 24.1. Review Question Table

| Question | Example Evidence |
| --- | --- |
| Does the PR add new fields, events, or data sources? | Schema diff, contract, and necessity rationale. |
| Does it change purpose or consumers? | Decision record and matching approval. |
| Is new data entering logs, metrics, traces, or crash reports? | Log tests, configs, and synthetic output samples. |
| Is data transferred to other services/vendors? | Data flow and filtered payload. |
| Does it affect choice/consent states? | Tests for unset, declined, withdrawn, network failure. |
| Does it affect authorization and exports? | Cross-access and resource-level tests. |
| Does it affect retention, backfills, or backups? | Retention schedule, migration plan, and restore tests. |
| Is there new derived/AI data? | Lineage, purpose, recipients, freshness, and impact. |
| Does it change notices or rights? | Link to request/version and content owner response. |
| Are there assumptions or conditions awaiting approval? | Record blockers; avoid fake “done” labels. |

### 24.2. Illustrative PR Description Template

~~~yaml
privacy_review:
  change_id: PR-EXAMPLE-104
  affects_personal_data: true
  purpose_reference: approved_progress_purpose_required
  new_fields:
    - lesson_completion_day
  new_recipients: []
  new_derived_outputs: []
  log_payload_review: required
  access_control_tests:
    - learner_course_scope
    - instructor_cross_course_denied
  choice_state_tests: not_applicable_to_this_processing_purpose_after_review
  retention_review: required
  data_flow_documentation: updated
  legal_privacy_escalation: determine_from_change
  unresolved_blockers:
    - confirm_completion_day_necessity
  release_eligible: false
~~~

The template intentionally leaves unresolved states; developers must report truthfully. Never let pipelines auto-approve merely because a field was populated.

## 25. Code Review Must Examine Errors and Secondary Paths

Many privacy bugs occur during exception handling, not normal user paths.

### 25.1. Common Bugs

- Validation rejects extra fields yet logs the **entire request body**.
- Exception handlers send stack traces containing emails and tokens to external tools.
- Queue retries replay events after a user withdrew choice.
- Data exports bypass authorization by querying repositories directly.
- Caches or CDNs continue serving reports after permissions are revoked.
- Backfill jobs re-ingest records already processed for deletion.
- SDKs initialize before reading policies/choices.
- A new field automatically leaks into all responses via serialization.
- Data migrations create unscheduled copies lacking retention limits.
- AI prompts include support info unnecessary for recommendation purposes.
- Legacy account data gets merged with another account solely by email.
- Staging copies still receive production data even when a feature is off.

### 25.2. Inspection Principle

**Where does data go on success? Where does data go on failure? Who has access during retries, rollbacks, restores, and account changes?** These questions belong in design and testing.

## 26. Triaging and Reporting Risk: When to Escalate?

Developers need not perform full PIAs/DPIAs alone, yet must recognize signals to route to the right team **before harm happens**.

### 26.1. Notable Signals

- Adding sensitive data or data involving children.
- Granular, continuous, or newly scaled behavioral tracking.
- Combining multiple data sources to build profiles.
- Models inferring attributes or making automated decisions affecting rights/benefits.
- Data reused for purposes distinct from original purposes.
- Increasing retention duration or expanding recipients.
- New vendor or transferring data to another processing location.
- A feature unable to execute deletion/rectification within needed scope.
- Misidentification or re-identification risk from analytics sets.
- Drift between running code and published notices/consents.
- A bug exposing others’ data or exporting wrong subjects.

### 26.2. Risk Reports Need Complete Information

Send accountable parties:

1. Which activity or change is proposed.
2. Data categories, subjects, and purpose.
3. Sources, recipients, retention, and planned technical flow.
4. Which conditions/assessments are missing.
5. Potential consequences to individuals.
6. Data reduction options or alternative designs.
7. Existing controls, limits, and test results.
8. Which decisions must be made before processing live data.

**Never self-accept risk by marking “low”** before knowing who is affected, who receives data, or what the processing basis is.

## 27. Incident Response: Developer Duties on Privacy Bugs

An incident can arise from hacks, misconfigurations, bugs, mis-sent data, or out-of-scope processing with no attacker involved.

### 27.1. Upon Detection

- **Stop or limit impact** per runbook and authority; do not keep emitting data just to finish a batch.
- Record the event, timestamp, involved systems, and potentially affected scope.
- Preserve needed evidence in a controlled manner, **without copying personal data everywhere**.
- Notify Incident Response/Security/Privacy per procedure.
- Assist in identifying actual fields, recipients, systems, timeframes, and record counts.
- Check whether data reached queues, logs, vendors, caches, or exports.
- Fix root causes, write regression tests, and monitor post-fix effects.

### 27.2. Do Not Unilaterally Conclude Notification Obligations

An organization may have statutory duties to notify individuals or authorities in some cases. Developers should supply technical facts and timelines, yet **must not declare “no notification needed” merely because the bug was patched**.

### 27.3. Example

A class report used a wrong filter, letting an instructor view another class’s data. Patching the query is necessary yet insufficient; determine who could have viewed/downloaded, timestamps, exports, actual permissions, and recurrence controls.

## 28. Operations: Measure What Matters

Metrics should reflect **data handling quality**, not just how many PRs checked a box.

| Metric | Meaning | How to Avoid Misinterpretation |
| --- | --- | --- |
| **% of data contracts with purpose/owner** | Data control coverage. | Denominator must include events, SDKs, jobs, and vendors. |
| **Out-of-allowlist fields blocked** | Detecting excess data at boundaries. | Many alerts may mean good tests; classify sources. |
| **Uninventoried data transfer points** | Data flow gaps. | Never assume “none found” equals zero. |
| **State-based consent/choice tests** | Ability to honor choices. | Do not test UI buttons only; cover queues, jobs, and SDKs. |
| **Cross-resource access tests** | Prevent out-of-scope data viewing. | Include APIs, exports, caches, admin tools. |
| **Retention job coverage** | Stores having retention schedules and handlers. | Include derived data and copies. |
| **DSAR fulfillment dependencies** | Ability to locate/correct/delete in right places. | Do not count primary DB alone. |
| **Log exposure findings** | Risk of sensitive data in logs. | Check exception handlers and APMs. |
| **Privacy change reviews** | Data/purpose changes undergoing review. | Avoid counting only UI story reviews. |
| **Mis-delivery or mis-attribution incidents** | Real impact on individuals. | Track root causes and remediation. |
| **Evidenced controls** | Tested controls actually running. | Do not equate “designed” with “operated.” |

**Do not introduce excessive individual surveillance solely to measure privacy quality.** Use test results, system metadata, and appropriate aggregates.

## 29. Developer Practice Scenarios

### Scenario A — SDK Sends Data Before User Choice

An app has a toggle to disable optional telemetry, yet the SDK initializes on the splash screen and transmits identifiers before the choice UI renders.

**Question:** What must the developer do?

**Hint:** Check purpose and applicable processing conditions, place controls **before SDK collection/transmission**, test first-time users, declines, withdrawals, offline, restarts, and recipients; do not merely tweak button labels.

### Scenario B — Adding Email to Progress Events

An analyst requests email in every event for easier querying; events already carry an internal learner ID.

**Question:** Should it be added right away?

**Hint:** Ask purpose, necessity, and restricted-access join options. Assess propagation into event buses, warehouses, logs, and vendors. Without an established rationale/basis, do not add by default.

### Scenario C — Sensitive Data in Logs

A bug triggers a 500 error; logging prints the full support payload containing learner info.

**Question:** What actions are needed beyond patching the 500 bug?

**Hint:** Identify which data entered logs, where logs go/retention, access permissions; reduce impact and coordinate incident evaluation if needed. Switch logging to allowlists, add tests, and handle recorded data per procedure.

### Scenario D — Instructor Viewing Permissions

An instructor in Class A changes a URL parameter and views Class B’s grades even though the frontend only renders Class A.

**Question:** Where is the flaw?

**Hint:** Backend lacks resource-level authorization. Audit all APIs, exports, and caches; check exposed data; write cross-class access tests.

### Scenario E — Deletion Requests and the Warehouse

A learner successfully deletes their account in the account service; the warehouse and inferred tables still keep events linkable to them.

**Question:** What is the developer’s responsibility?

**Hint:** Trace lineage, obtain deletion/exception scope per workflow, propagate mechanisms to dependent sources, check caches/queues/backups/vendors, and confirm status only with evidence.

### Scenario F — AI Vendor Changes Storage Behavior

An AI vendor adds request retention to improve its service, while the team’s code still sends learner assignments containing personal data.

**Question:** Are software changes needed?

**Hint:** Trigger vendor, purpose, condition, payload, and retention review; consider filtering data, updating configuration, or pausing transmission until conditions are satisfied. Do not treat vendor changes as outside technical responsibility.

### Scenario G — Model Creates a New Label

The Data team adds a “dropout risk” label from progress and surfaces it on advisor dashboards, even though the earlier PRD only covered completion rates.

**Question:** What must the developer flag?

**Hint:** This is inferred data and potentially a new purpose/impact; requires reviewing recipients, accuracy, retention, rights, transparency, basis, and PIA/DPIA as needed. Do not ship because “it’s just one column.”

### Scenario H — Mis-Merging Two Profiles

Two learners at different schools share the same school-issued ID. The pipeline joins solely on that ID, giving one profile both learners’ grades.

**Question:** How do we fix this permanently?

**Hint:** Scoped identifiers, provenance, uniqueness tests, splitting mis-merged profiles, fixing dependent outputs, checking who received exports, and change management controls.

### Scenario I — Real Data in CI

An automated test exports production data into a public artifact for developers to debug easily.

**Question:** Priority action?

**Hint:** Cut the exposure path, assess scope and incident impact, switch to synthetic data or appropriate safeguards, restrict artifact access, and set retention. Do not just delete the artifact from the dashboard while ignoring copies.

### Scenario J — Adding a Debug Flag

A developer adds a field logging request payloads temporarily and plans to remove it in two weeks.

**Question:** Can this be done without review?

**Hint:** Must assess personal data, purpose, conditions, access level, duration, toggle controls, and log sinks; use minimal metadata or synthetic data where possible. “Temporary” does not make over-collection valid.

### Scenario K — Unclear Retention Policy

Product says “keep progress data forever for future certificates,” without assessing necessity or duration.

**Question:** How should the developer handle the backlog item?

**Hint:** Log the blocker/decision needed, propose minimal retention options, design configurable mechanisms; never treat “forever” as an approved policy.

### Scenario L — Notice Updated, Yet Data Differs in Reality

The privacy page states the app sends no events to ad partners, while an SDK still connects to an ad endpoint.

**Question:** Fix the text or fix the system?

**Hint:** Inspect **actual flows**, purpose, and conditions; halt improper processing, notify authorized teams, reconcile promises with configuration, and test post-remediation. Do not add vague text to mask drift.

## 30. Self-Check Questions

**Q1.** Why can developers not rely solely on having a privacy notice page?

*Hint:* Notices describe, yet code and data must enforce accurately; test SDKs, APIs, jobs, logs, and recipients.

**Q2.** Can a developer pick a processing basis independently just because a feature needs to ship?

*Hint:* No. Coordinate with authorized roles and deploy only within defined scope.

**Q3.** Why can validation that rejects extra fields still violate minimization?

*Hint:* If rejected payloads are logged verbatim or dumped to dead-letter queues, data is still processed.

**Q4.** If UI disables analytics yet background jobs still run, does the control pass?

*Hint:* No for purposes gated by that state; enforcement must span all processing points.

**Q5.** What differs between authentication and authorization?

*Hint:* Authentication verifies who is acting; authorization determines what they may do to which resources.

**Q6.** Why is deleting from the primary database insufficient to confirm fulfilling a rights request?

*Hint:* Derived stores, logs, caches, exports, backups, and recipients exist; scope and consequences must be assessed.

**Q7.** Can an AI label generated from learning data be personal data?

*Hint:* Yes, if linked to an identifiable individual; requires purpose, permissions, retention, and lineage.

**Q8.** Can privacy and security conflict?

*Hint:* Trade-offs exist, such as overly detailed security logs. Design to collect enough for security while bounding fields, access, and time.

**Q9.** When must a small PR be escalated?

*Hint:* When it alters data categories, purposes, recipients, inferred data, retention, rights, or increases risk.

**Q10.** What qualifies as adequate “technical evidence”?

*Hint:* Contracts, tests, configs, data flows, synthetic test logs, rights outcomes, retention schedules, and deployment evidence; not merely a PR checkbox.

## 31. Developer Checklist Before Merge and Release

### 31.1. Purpose, Data, Architecture

- [ ] I know the **specific purpose** of the change and applicable decisions are established.
- [ ] I have identified **data subjects** and direct, indirect, or derived sources.
- [ ] Every new field has a necessity rationale; non-collection/reduction options were checked.
- [ ] Granularity, frequency, recipients, and retention are bounded by need.
- [ ] Data contracts and schemas are verified; out-of-scope payloads do not enter logs.
- [ ] Related data flow diagrams or lists exist: APIs, SDKs, events, queues, warehouses, caches, logs, backups, and vendors.
- [ ] Data is not reused for new purposes without matching review.
- [ ] Test/staging data is not copied from production outside assessed conditions.

### 31.2. Rights, Choices, Transparency

- [ ] Access control is verified backend-side by subject, role, and resource.
- [ ] Exports, search, caches, and background jobs enforce matching limits.
- [ ] If purpose relies on consent, the system uses valid state and supports withdrawal per policy.
- [ ] I tested new users, declines, withdrawals, account switches, disconnects, and retries where applicable.
- [ ] UI, API, SDK, job, and recipient states do not conflict.
- [ ] Notice and contextual disclosures match actual data/purposes/recipients.
- [ ] Choice or rights mechanisms are accessible without misleading flows.
- [ ] I can explain where data resides to support access, rectification, restriction, and deletion.

### 31.3. Retention, Sharing, Security

- [ ] Retention/deletion policies are approved or clearly flagged as blockers.
- [ ] Derived data, logs, caches, exports, and backups are accounted for in the lifecycle.
- [ ] Retention jobs handle exceptions, replays, restores, and evidence.
- [ ] Vendors and SDKs receive only defined fields, purposes, and configs.
- [ ] No tokens, passwords, OTPs, or sensitive payloads exist in code, logs, or CI artifacts.
- [ ] Cross-subject access, IDOR, and data export paths are tested.
- [ ] Permissions and identity mapping tables are restricted by need.
- [ ] I know how to report incidents and signs of increased privacy risk.

### 31.4. Review, Testing, and Handoff

- [ ] Acceptance criteria cover happy paths and **negative paths**.
- [ ] Automated/manual tests cover schemas, permissions, choices, logs, and retention appropriately.
- [ ] Data/purpose/recipient changes received matching reviews.
- [ ] Unproven assumptions are not written as approved conclusions.
- [ ] An owner is accountable for post-release monitoring.
- [ ] Monitoring catches drift without generating excessive personal data.
- [ ] Rollbacks/backfills/restores do not bypass deletion or choice states.
- [ ] PRs, ADRs, data inventory, and API docs are updated within scope of change.
- [ ] If unresolved risks exist, release blockers are clearly recorded and respected.

## 32. Summary of Responsibilities for a Concrete Change

Suppose a developer is assigned: **“Add study duration analytics to suggest reminder timing.”**

A thorough approach:

1. **Clarify purpose:** remind learners upon request or use data for ads/selection?
2. **Clarify data:** total duration per session or every second-level access timestamp?
3. **Check conditions:** have Privacy/Legal/Business defined bases and choices?
4. **Design minimally:** only required fields, frequency, and precision.
5. **Map data flow:** frontend, event bus, warehouse, model, reminder service, vendor, logs.
6. **Design permissions:** what can learners and instructors see, on which resources?
7. **Design lifecycle:** how long are sources/outputs kept; how are account edits/deletions handled?
8. **Design experience:** accurate activity notice, choices where fitting, and modification path.
9. **Write tests:** unset choice, decline, network error, other user, queue retry, logs, retention.
10. **Check dependencies:** do new inferred data or new vendors require review/PIA?
11. **Block release if conditions missing:** do not self-mark approved in the backlog.
12. **Monitor post-release:** are there new events, excess payloads, choice drift, or overdue data?

Developer accountability shows in **the quality of questions, data design, in-code controls, testing, and traceability**, not just lines of code shipped.

## 33. Summary

**Developers turn privacy requirements into software systems that actually operate properly.** Responsibilities cover data minimization, schemas and data contracts, privacy by default, resource-level authorization, consent/choice enforcement where applicable, supporting subject rights, bounding sharing, retention/deletion, and controlling logs, SDKs, AI, pipelines, and copies.

Developers must **coordinate and escalate issues** to Product/Business, Privacy/Legal, Security, Data, Operations, and authorized persons—especially when new purposes, new data categories, or unassessed risks appear. Developers cannot grant a feature a legal basis simply by writing code, yet also cannot shirk technical accountability merely because a notice or approval document exists.

In **SECURITY_DATA_PROTECTION_PRIVACY**, developer responsibilities span the personal data lifecycle: from **purpose specification** and **collection minimization** to **transparency, subject rights, sharing, retention, deletion, and impact assessment**. In practice, this is how **Privacy by Design** is executed across design, development, testing, deployment, and operations.

**A developer doing privacy well asks not only “does the system run?”, but also “is the system processing the right data, for the right person, for the right purpose, for the right duration, and strictly matching what was disclosed?”**
