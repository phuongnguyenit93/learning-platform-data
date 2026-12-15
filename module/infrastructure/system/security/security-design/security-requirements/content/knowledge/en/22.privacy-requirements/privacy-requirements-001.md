# Privacy by design

## 1. Objective and Scope

Privacy by design is an approach that embeds privacy objectives into product decisions, business processes, architecture, and operations from the initial concept stage. A system meeting this approach must be able to explain why it processes data, enforce processing limits by design, and produce evidence that those limits are active in practice.

In the **Privacy requirement** chapter of the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, this lesson focuses on translating information security objectives and threat models into concrete, measurable, and verifiable security and privacy requirements. Learners will practice:

- Distinguishing between privacy objectives, security controls, and data protection defaults.
- Identifying risks to individuals from both misuse and properly functioning processing activities.
- Specifying data, purposes, permissions, choices, logging, retention, and recovery.
- Placing enforcement points directly in the data flow rather than merely stating intent in documentation.
- Establishing traceability from risks to requirements, architecture, test criteria, and operational evidence.

The requirement IDs, retention periods, and thresholds in this lesson belong to **a hypothetical design for learning purposes**. Lawful bases for processing, context-specific obligations, and retention requirements must be determined in the organization's applicable compliance profile; this lesson does not assume all activities rely on consent.

## 2. Understanding What Needs to Be Designed

### 2.1. Privacy Includes How the System Uses Data

Security helps protect data against unauthorized access, modification, or disruption. Privacy questions also include: does that data need to be collected at all, is its use appropriate to the context, and what do affected individuals understand and what choices can they exercise?

For example, a report sent correctly to an authenticated manager can still cause harm if it infers an employee's health or competence from the course topics they view. Neither a compromised account nor stolen data is required for a privacy risk to arise.

NIST describes how privacy risks can arise from normal processing operations even when no cybersecurity incident has occurred. [NIST SP 1800-29B, Section 3.4](https://www.nccoe.nist.gov/publication/1800-29/VolB/index.html#privacy-considerations).

Therefore, the threat model must consider attackers, privilege-abusing insiders, misconfigurations, and overly broad feature designs.

### 2.2. Privacy by Design and Privacy by Default

| Aspect | Question to Answer | Design Example |
| --- | --- | --- |
| Privacy by design | How do the overall product and data lifecycle protect privacy? | Separating identity stores, limiting analytics data, designing deletion and recovery verification |
| Privacy by default | If the user takes no action, to what extent is data processed and shared? | Non-public profiles; optional recommendations off; do not activate when choice state is missing |
| Security by design | How does the system protect confidentiality, integrity, and availability? | Object-level authorization, workload authentication, encryption, and privilege controls |
| Applicable compliance profile | What conditions and obligations must the organization meet in a specific context? | Defining purposes, bases, responsibilities, retention periods, and corresponding evidence |

Defaults are part of the overall design. A toggle disabled in the UI is insufficient if the backend still emits events to the pipeline by default or an SDK already sends data before the user makes a choice.

A legal record alone also does not prove that runtime behaves accordingly. Requirements must connect commitments to observable behavior and accountable owners.

## 3. Seven Foundational Principles and How to Use Them

The Privacy by Design framework is presented with seven foundational principles. The table below summarizes them concisely from a design perspective rather than as a certification checklist. [Information and Privacy Commissioner of Ontario: Privacy by Design](https://www.ipc.on.ca/sites/default/files/legacy/2018/01/pbd.pdf).

| Principle | Meaning |
| --- | --- |
| Proactive not reactive; preventative not remedial | Identify risks before harm occurs |
| Privacy as the default setting | Users do not have to fix unfavorable defaults themselves |
| Privacy embedded into design | Build data protection into the product architecture |
| Full functionality — positive-sum, not zero-sum | Find solutions that satisfy both functionality and privacy |
| End-to-end security — full lifecycle protection | Cover collection, use, retention, and disposal |
| Visibility and transparency | Enable verification of actual behavior against commitments |
| Respect for user privacy | Provide clear information and choices that are easy to understand and exercise |

To apply these, the team must turn each principle into a question with a concrete output. For example, for the learning platform in this lesson:

- Before adding an event, who verifies that the objective cannot be achieved with less granular data?
- Do accounts created via UI, API, bulk import, and migration share the same defaults?
- If email is removed from the analytics store, does the course completion report still meet its objective?
- Can we detect when a newly added SDK starts sending unlisted data?
- When restoring a backup, where does the system obtain the current authoritative choice state?

Finding a positive-sum solution does not mean every trade-off disappears. If an option retains residual risk, the benefit, impact, mitigations, decision owner, and review conditions must be documented explicitly.

## 4. Translating Principles into Engineering Objectives

Three engineering objectives can be used to test how concrete a design is:

| Objective | Design Question |
| --- | --- |
| Predictability | Can users and operators reliably understand what the system will do with data? |
| Manageability | Can data collection, correction, deletion, and disclosure be managed at fine granularity? |
| Disassociability | Can data be processed without linking it to individuals or devices beyond operational needs? |

These objectives are introduced in NIST privacy engineering. [NIST SP 1800-29B: privacy engineering objectives](https://www.nccoe.nist.gov/publication/1800-29/VolB/index.html#privacy-considerations).

Applied to the example:

| Objective | Illustrative Decision | Required Evidence |
| --- | --- | --- |
| Predictability | Disclose that optional recommendations use completion state, not support ticket content | Notice content matches actual schema and payload |
| Manageability | Maintain choice state per purpose and version; background tasks re-check before processing | Opt-out tests with already queued jobs |
| Disassociability | Recommendation pipeline uses purpose-scoped identifiers and lacks read access to the email table | Service permission tests and field-level inspection |

Disassociability does not equate to full anonymity. Remaining fields, linkability across sources, holders of mapping keys, and inferred outputs must all be evaluated.

## 5. End-to-End Scenario: Multi-Tenant Learning Platform

The platform has learner accounts, course progress, and reports for assigned instructors. The product team wants to add:

1. Progress-based course recommendations.
2. Achievement sharing with classmates.
3. Class-level completion trend reports.

Each participating organization is a `tenant`. In the hypothetical design:

- Core functionality stores progress needed for learners to continue their courses.
- Instructors view only their assigned classes and the field set approved for their role.
- Personalized recommendations and achievement sharing are optional features, disabled initially.
- Operational reporting has a separate purpose profile; it does not default to sharing the same choice as recommendations.
- Support ticket content is not used for recommendations or model training.
- Public leaderboards or public learner profiles are not created in this version.

The fact that an organization manages accounts does not automatically grant every administrator access to all learning history. Conversely, a learner disabling recommendations does not automatically disable core progress saving. Each purpose and permission must be specified separately.

### 5.1. Minimum Data per Feature

| Feature | Required Data in Example | Data Excluded from This Flow |
| --- | --- | --- |
| Account identification | Account ID within tenant; contact attributes needed for login method | Full identity provider claims or full profile |
| Progress saving | Learner ID, course, lesson, completion state, sufficient timestamp | Precise location, device contacts, browsing history |
| Optional recommendations | Purpose-scoped ID, course, and completion state within permitted scope | Email, real name, support content, login tokens |
| Trend reporting | Course, time window, aggregated counts for approved groups | Individual identity lists in aggregated outputs |
| Support | Ticket ID, user-submitted content, and data needed to resolve the ticket | Automatic copy of all device activity |
| Audit | Subject reference, operation, decision, purpose, version, timestamp | Passwords, tokens, ticket content, full response bodies |

"Necessary" must have a business justification, not be inferred from how easy a field is to collect. If a feature can achieve its goal using weekly completion state, that must be explained before selecting an action-by-action event stream.

### 5.2. Defaults Must Be Consistent Across All Account Creation Paths

| Creation or Change Path | Design Default |
| --- | --- |
| Standard sign-up | Optional recommendations and sharing disabled |
| Creation via API | Backend enforces the same defaults regardless of UI |
| Bulk account import | Blank cells are not treated as consent |
| Legacy migration | Indeterminate state must not be converted to enabled |
| Identity system sync | Optional choices are not accepted from non-authoritative claims |
| New purpose added | Remains inactive until its profile and required conditions are met |

Do not use a single `privacy_enabled` flag to control everything. A single global state cannot clearly represent which purpose is permitted, which condition changed, and which job must stop.

## 6. Data Mapping and Risk Modeling

### 6.1. Minimum Record for Each Processing Activity

Each flow must specify an owner, purpose, source, fields, affected subjects, authorized readers, recipients, usage window, deletion schedule, copies, and change conditions.

| Record Component | Example for Personalized Recommendations |
| --- | --- |
| Intended outcome | Recommend courses relevant to the learner's own progress |
| Dataset | Purpose-scoped identifier, course, completion state |
| Conditions | Approved purpose; current choice permits processing |
| Processor | Internal recommendation service with dedicated identity |
| Output | Recommendation list returned only to the corresponding learner |
| Out of scope | HR evaluation, advertising, sharing with instructors, vendor training |
| Lifecycle | Defined end-of-use cutoff, active store deletion, and separate backup schedule |
| Evidence | Schema, service permissions, decisions, lineage, and choice tests |

Caches, queues, logs, analytics stores, exports, and vendors must be included. Recording only the primary database misses numerous copies.

### 6.2. Identifying Harm to Individuals

Risks must capture impact on individuals, not only organizational losses.

| Risk | Scenario | Potential Impact |
| --- | --- | --- |
| R-01 | Overly granular event collection when only completion state is needed | Unnecessary surveillance, loss of autonomy |
| R-02 | Optional recommendations or sharing enabled automatically at sign-up | Processing outside user choice and expectations |
| R-03 | Instructor or admin views data outside assigned classes | Exposure of learning history, unfair evaluation impact |
| R-04 | Joining progress data with email and support tickets | Out-of-purpose inference, increased identifiability |
| R-05 | Learner withdraws choice while queued jobs still process | Choice has no real effect |
| R-06 | Small-group reports or repeated queries expose individuals | Inferring non-completers or sensitive topics |
| R-07 | SDK, logs, or pipeline send extra data | Creating a shadow tracking store outside published records |
| R-08 | Primary DB deleted while cache, exports, and backups still serve stale data | Data continues to be used past end-of-use cutoff |
| R-09 | Vendor uses data to train its own product | Purpose creep and loss of control |
| R-10 | Old backup restores an "enabled" choice state | Invalidates newer choices and resurrects data |
| R-11 | Data export or deletion request fails to verify the true subject | Leakage or impact on the wrong person |
| R-12 | Overly vague notice, hard-to-find options, or forced opt-in to learn | Users cannot understand or exercise choices |

Evaluate likelihood and impact according to organizational criteria. Groups with limited bargaining power, shared devices, or very small classes may require different safeguards. Do not treat a numeric score as proof that a risk has been resolved.

## 7. Choosing an Architecture That Minimizes Data and Linkability

### 7.1. Separating Processing Paths by Purpose

```mermaid
flowchart TD
    A[Learner] --> B[Authentication and tenant check API]
    B --> C[Core feature: minimum progress]
    B --> D[Purpose-scoped choice management]
    C --> E[Authorization-enforced progress store]
    B --> F[Restricted-access identity store]
    C --> G{Current recommendation conditions allow?}
    D --> G
    G -->|No| H[Do not emit optional data]
    G -->|Yes| I[Select fields and generate purpose-scoped ID]
    I --> J[Queue with reference and lineage]
    J --> K[Worker re-checks conditions]
    K --> L[Recommendations only for the right learner]
    E --> M[Separate purpose-scoped reporting]
    M --> N[Group controls and approved outputs]
    N --> O[Assigned instructor]
```

The diagram represents control points; it does not require each box to be a separate microservice. What matters is that permissions, data, and responsibilities across processing paths can be distinguished, tested, and revoked.

A gate placed only after the queue is too late if placing optional data onto the queue was already unauthorized. Data emission must be blocked upfront, and conditions must be re-checked at consumption because state can change.

### 7.2. Separating Identifiers by Purpose

The recommendation service does not need the email table. Random identifiers managed via a dedicated mapping store or an evaluated purpose-scoped identifier mechanism can be used. Mapping access permissions must be separated from analytics permissions.

Do not use the same global identifier across all systems if doing so enables unnecessary cross-system linking. Hashing email alone does not guarantee disassociability: email domains can be guessed, and identical hashes still link across datasets.

Pseudonymous identifiers can still relate to an individual. The data, mapping keys, outputs, and usage permissions must still be protected accordingly. Pseudonymization does not automatically make data anonymous.

### 7.3. Evaluating Technologies Against Specific Risks

Encryption reduces unauthorized reading but does not prevent a service holding the key from using data for the wrong purpose. Aggregation reduces detail but does not guarantee safety if groups are too small or differencing queries are possible.

Differential privacy, on-device processing, secure aggregation, or privacy-enhancing computation may fit certain problems. Selecting a technology must include its threat model, parameters, limitations, and evaluation method; merely naming a technology in an architecture does not produce an acceptable requirement.

## 8. Specifying Privacy by Design Requirements

### 8.1. Requirement Template

A good requirement clearly states:

> For **subject and purpose**, when **triggering an activity**, the system **must allow or prevent a specific behavior**, within **field, resource, and recipient scope**, based on **authoritative conditions**, at **a specific enforcement point**, with **timelines and verifiable evidence**.

Examples:

| Vague Description | Verifiable Description |
| --- | --- |
| Collect minimal data | Recommendation flow accepts only fields in the approved schema; email, real name, and support content must not be written to the queue or recommendation store |
| Respect user choice | When permission state is missing or unverifiable, do not emit optional data; worker checks current state before processing |
| Deletable | Every eligible deletion request tracks a list of target stores, per-store status, errors, and evidence; never declare completion from a single DELETE statement |
| Privacy by default | All account creation paths initialize optional features as disabled, including migrations and imports |

### 8.2. Illustrative Requirement Set

Example milestones: recommendation data is used for at most 7 days from creation; active stores are deleted within 24 hours after the end-of-use cutoff; each backup snapshot is retained for at most 35 days from creation; decision logs are retained for 30 days; drift alerts fire within 5 minutes.

These are engineering assumptions for building test criteria, not legal deadlines.

| ID | Requirement | Key Acceptance Criteria |
| --- | --- | --- |
| PBD-01 | Every processing activity must have an approved record of purpose, fields, source, recipients, owner, and lifecycle prior to activation | No route, event, or integration in the deployment inventory may emit data without a record |
| PBD-02 | Optional recommendations and sharing must be off by default in UI and backend; missing, unmigrated legacy, or unverifiable state must not be interpreted as enabled | Sign-up, API, import, migration, and identity sync all remain off when conditions are not met |
| PBD-03 | Recommendation flow must emit only the approved minimum schema; out-of-scope fields must be stripped or rejected prior to persistence and forwarding | Test data containing email, tokens, or support content does not appear in queues, recommendation stores, logs, or recipient payloads |
| PBD-04 | Every access and release must verify identity, tenant, object, action, purpose, and allowed field set | Other learners, other tenants, and unassigned instructors cannot read data, including via cache or export |
| PBD-05 | Optional flows must use current choice from the authoritative source before emission and before processing; withdrawal must not be bypassed by queues, caches, or retries | After the defined withdrawal decision boundary, no new work is accepted under an old revision |
| PBD-06 | Before enabling optional features, users must see purpose, data, recipients, and how to turn them off in clear language; declining must not block the core example functionality | UI does not pre-select or coerce opt-in; network does not initialize SDKs or send optional data prior to permitting conditions |
| PBD-07 | Recommendation store must not contain direct identifiers; recommendation service must lack read access to mapping stores and support data | Field inspection and service permission tests confirm email cannot be joined under existing permissions |
| PBD-08 | Recommendation data must cease use at the 7-day mark or earlier termination cutoff; eligible active records must be deleted within 24 hours thereafter; backups follow a separate schedule | Verify age, usage conditions, store checklist, and deletion evidence; per-store failures are not masked by an overall completion status |
| PBD-09 | View, correction, export, or deletion requests must verify the subject and scope, carry a work ID, and reconcile relevant stores | Other accounts are untouched; export files download only under current authorization within a 15-minute window and exclude unauthorized third-party data |
| PBD-10 | Audit must record decisions, purposes, revisions, subject references, actions, and outcomes with minimal data; never log secrets or raw business content; decision logs expire after 30 days | Sample events preserve traceability without email, tokens, or support content; deletion schedule and log read permissions are verified |
| PBD-11 | Recipients and vendors must receive only approved payloads, purposes, and configurations; unauthorized reuse for proprietary model training must not be enabled | Payload tests, configuration checks, and processing records exist; integrations cannot activate when conditions are unmet |
| PBD-12 | Data must be protected by classification in transit, at rest, and in operational tools; privileges are separated, controlled, and traceable | Test wrong identities, excessive service permissions, invalid connections, and unauthorized dump access |
| PBD-13 | Recovery must lock affected flows until current choice states, permissions, deleted records, and policies are reconciled from authoritative sources | Pre-withdrawal backups do not re-enable recommendations or serve blocked data |
| PBD-14 | Adding fields, SDKs, purposes, recipients, joins, or models must trigger change review and update requirements, diagrams, notices, and tests before deployment | Changes lacking records are blocked by deployment gates; configuration drift is detected and alerted within 5 minutes as defined |
| PBD-15 | Group reports may only release from an approved query set; groups under 10 individuals are suppressed and differencing queries must be controlled | No small-group outputs or arbitrary query paths allow individual inference; never claim a threshold of 10 alone creates anonymity |

PBD-03 must be implemented in both collection interfaces and data gateways. A malicious request may include out-of-contract fields; the requirement is not to persist or forward them via raw body logs before validator processing.

PBD-09 enumerates the request-handling capabilities of the hypothetical system. Whether a specific request is fulfilled, restricted, or retained for another reason must rely on the applicable profile, an authorized decision-maker, and a traceable rationale.

## 9. Enforcing Defaults and Choices at Runtime

### 9.1. Purpose-Scoped State Model

```yaml
subject_ref: learner-example
tenant_ref: tenant-example
purpose_id: OPTIONAL_COURSE_RECOMMENDATION
choice:
  state: DISABLED
  revision: 12
  recorded_at: "2026-01-01T00:00:00Z"
  notice_version: recommendation-notice-v2
policy:
  purpose_version: 3
  allowed_fields:
    - purpose_subject_ref
    - course_ref
    - completion_state
    - completion_week
  forbidden_sources:
    - support_case_content
    - identity_contact_directory
```

This is an illustrative schema, not a runnable project configuration. `notice_version` indicates the notice associated with a choice event; by itself it does not prove the choice is valid or substitute for a lawful processing basis.

If the choice state is unreachable, the optional recommendation flow stops. Core functionality may continue if its own conditions remain satisfied. A failure in the choice service must neither permit all processing nor disable unrelated core functionality by default.

### 9.2. Pseudocode for Optional Data Emission Gate

```text
publishRecommendationInput(request, progressEvent):
    identity = authenticate(request)
    scope = resolveVerifiedTenantAndSubject(identity, progressEvent)

    require authorize(identity, scope, "use-progress-for-recommendation")

    purpose = loadCurrentApprovedPurpose("OPTIONAL_COURSE_RECOMMENDATION")
    deny optional processing if purpose is missing or inactive

    choice = loadAuthoritativeCurrentChoice(scope.subject, purpose)
    deny optional processing if choice is unavailable
    deny optional processing if choice.state is not ENABLED

    payload = selectApprovedFields(progressEvent, purpose)
    payload.subject = resolvePurposeScopedReference(scope.subject, purpose)

    require payload matches approved schema
    require payload contains no forbidden field

    commitOptionalWorkAtDefinedDecisionBoundary(
        scope, purpose.version, choice.revision, payload
    )
```

Workers must re-check conditions before reading or processing optional data and before releasing outputs when required. A signed message proves only its origin; it does not guarantee that the choice remains permitted at runtime.

### 9.3. Specifying Races Between Withdrawal and In-Flight Work

Define the boundary at which the system accepts an activity, then coordinate that boundary with choice updates. If a withdrawal committed before the acceptance point, an old revision must not be used to accept new work.

Previously validly accepted work must be tracked separately: can it be canceled, where has the data traveled, and is the output still held at a release gate? Requirements must specify stop conditions, cleanup of intermediate data, and checks prior to subsequent steps.

Do not promise to recall every byte already sent externally. The design must provide mechanisms to stop future processing and handle copies within control, alongside documented boundaries for recipients.

## 10. Lifecycle: Retention, Deletion, and Recovery

### 10.1. Distinguishing End-of-Use from Physical Deletion

In the example:

```text
use_until  = earlier of (created_at + 7 days)
             and applicable eligibility end cutoff
delete_by  = use_until + 24 hours for active stores
```

The 24-hour window for active store deletion does not permit continued use of recommendation data. Records pending deletion must be blocked from normal processing.

If data is retained for another valid purpose or an approved retention exception, permissions, rationale, duration, and accountable owner must be separated. Never use an unbounded exception to keep all copies indefinitely.

### 10.2. Deletion Is a Multi-Store Workflow

The workflow must identify databases, event stores, queues, caches, search indices, analytics stores, export files, mapping tables, and relevant recipients.

Each step needs status, safe retries, and evidence. Do not report deletion complete when only the primary database returns success. If one store temporarily fails deletion, block usage within request scope and accurately report remaining un-deleted locations.

Deletion-tracking records must also minimize data and obey a retention schedule. Do not copy full profiles into a "deleted log."

### 10.3. Backups Have Separate Schedules and Must Not Resurrect Data

The hypothetical design retains each snapshot for at most 35 days from creation. That does not mean all related copies are deleted within 35 days of a user's request; timing must be calculated against actual existing copies and backup creation schedules.

Expired backups must be disposed of by procedure. Backups still within their retention window must not be returned to serving paths while bypassing current deletion and choice states.

Current withdrawal records, policies, and deletion markers must be protected from rolling back alongside a restored snapshot, or be reconstructible from trusted history. If current state cannot be verified, affected flows remain locked.

## 11. Group Reporting, Recipients, and User Rights

### 11.1. Never Treat Group Thresholds as Proof of Anonymity

PBD-15 uses a threshold of 10 as one example safeguard. Overlapping groups, repeated queries, differencing inference, external sources, and auxiliary metrics that expose suppressed groups must also be evaluated.

For example, if a report for the whole class and the same report excluding one person are both released, the difference can reveal that individual. Therefore, query sets, filters, and granularity must be controlled rather than only counting cells per output.

Small groups may simply receive a notice that reporting conditions are not met. Never replace real counts with arbitrary random values and call that privacy protection.

### 11.2. Recipients Must Be Part of the Design

For vendor integrations, define payloads, purposes, processing locations under the applicable profile, retention, sub-processors, settings governing data use for model training, and offboarding procedures.

Do not inspect only contracts. Observe actual payloads, API permissions, live configurations, and deletion or reconciliation workflows. A successful HTTP response does not prove a recipient processed data for the intended purpose.

### 11.3. Designing Choices Users Can Actually Exercise

Notice content should explain practical outcomes: which data drives recommendations, who sees outputs, where to turn them off, and what happens to pending work.

In the example, declining recommendations does not hinder taking courses. The UI must not use pre-selected choices, misleading phrasing, or hidden decline buttons. Settings must work with keyboards and assistive technologies per product accessibility requirements.

View or export requests must verify the true subject, prevent cross-tenant access, and limit download windows. When outputs contain information about others, include a scoping step rather than exporting all related data verbatim.

## 12. Traceability from Risks to Testing

### 12.1. Requirements and Enforcement Point Matrix

| Requirement | Primary Risks | Enforcement Point | Evidence |
| --- | --- | --- | --- |
| PBD-01 | R-01, R-07, R-09 | Data catalog and deployment gates | Records per route, event, integration, and owner |
| PBD-02 | R-02 | UI, API, import, migration | Common default test suite across all creation paths |
| PBD-03 | R-01, R-04, R-07 | Schemas, emission and ingestion gates | Actual fields in queues, logs, stores, and payloads |
| PBD-04 | R-03, R-11 | Authorization and export gates | Object, tenant, role, cache hit, and export tests |
| PBD-05 | R-05, R-10 | Choice store, emission gate, worker | Pre/post acceptance withdrawal, retries, stale caches |
| PBD-06 | R-02, R-12 | UI and SDK initialization | Interaction observation, opt-out ability, and network traffic |
| PBD-07 | R-04 | Mapping store, service permissions | Schemas, identity join permission tests |
| PBD-08 | R-08 | Scheduler, expiry checks, deletion workflow | End-of-use cutoffs, per-store status, overdue handling |
| PBD-09 | R-11 | Request verification and export download gate | Wrong subject tests, mixed data, expiry, and revocation |
| PBD-10 | R-07 | Audit, logging, operational permissions | Log contents, deletion schedules, and privileged access |
| PBD-11 | R-09 | Adapters and recipient management | Payloads, configurations, and processing records |
| PBD-12 | R-03, R-07, R-09 | Network, storage, identity, governance | Unauthorized connection and privilege tests |
| PBD-13 | R-10 | Runbooks and recovery flow locks | Drills using old snapshots after permission/choice changes |
| PBD-14 | R-01, R-04, R-07, R-09 | Change process and drift monitoring | Record versions, blocking gates, alerts |
| PBD-15 | R-06 | Query set and report release gate | Small-group, overlapping query, and differencing tests |

### 12.2. Key Acceptance Test Cases

| Case | Condition and Action | Expected Outcome |
| --- | --- | --- |
| AT-01 | Create account and leave settings unchanged | Recommendations and sharing off; no optional data emitted |
| AT-02 | Create via API/import with missing choice fields | Backend keeps defaults disabled |
| AT-03 | Migrate data with indeterminate state | Not automatically converted to permitted |
| AT-04 | Decline recommendations only, then continue course | Core progress works under its own conditions; recommendation flow does not run |
| AT-05 | Inject email, token, or support content into test input | None of these fields appear in queues, recommendation stores, logs, or recipients |
| AT-06 | Learner or instructor accesses out-of-scope resources | Blocked at API, cache hits, and exports |
| AT-07 | Opt in, then withdraw before job acceptance | New job cannot be accepted with old revision |
| AT-08 | Withdraw while queued jobs and retries are pending | Worker checks current state, halts unauthorized processing, and handles intermediate data per policy |
| AT-09 | Choice service unreachable | Optional flow stops; "unknown" is never treated as permitted |
| AT-10 | Recommendation service attempts to read email or mapping table | Denied by technical permissions |
| AT-11 | Past 7-day mark while deletion job has not yet run | Data is no longer used; active stores deleted within 24-hour SLA |
| AT-12 | One store fails deletion or export file remains | Workflow accurately reports incomplete parts; never declares overall completion |
| AT-13 | Change subject on export download or use link past 15 minutes | Download fails; no unauthorized third-party data included |
| AT-14 | 9-person report and two differencing queries | Small group suppressed; query pair enabling out-of-scope inference blocked |
| AT-15 | Load page prior to opt-in; monitor network and client storage | No SDK loaded or optional data sent prior to permitting conditions |
| AT-16 | Vendor enables proprietary model training outside scope | Integration cannot be activated |
| AT-17 | Restore backup taken prior to withdrawal | Flow locked until reconciled; blocked recommendations or data are not re-enabled |
| AT-18 | Add unreviewed event field or SDK | Deployment gate blocks; synthetic drift triggers alert on schedule |
| AT-19 | Inspect audit across allow, deny, and error cases | Decisions are traceable; no secrets or raw business content logged |

"Do not collect or emit" tests must inspect every location where data could surface. A disabled UI toggle is insufficient; inspect requests, SDKs, queues, logs, and destination stores using synthetic test data—never real user data—to prove absence of leakage.

Observing no data in a single observability tool also does not prove the entire flow abstains from processing. Cross-check against diagrams, configurations, and data egress inventories.

## 13. Embedding Requirements into the Development Lifecycle

| Stage | Activities | Verifiable Outputs |
| --- | --- | --- |
| Ideation | State benefits, affected subjects, lower-data alternatives, and risks | Processing objectives, alternatives, and accountable owners |
| Specification | Document purposes, fields, defaults, permissions, and lifecycle | Tagged requirements and acceptance criteria |
| Design | Map flows, place blocking gates, separate permissions and identifiers | Diagrams, schema contracts, architectural decisions |
| Implementation | Build enforcement gates and user workflows | Code, configurations, and migrations with correct defaults |
| Testing | Test allow, deny, concurrency, failure, and recovery paths | Evidence linked to requirement IDs |
| Release | Reconcile changes against records and notices | Approved version, feature-enablement conditions |
| Operations | Measure drift, overdue deletions, permissions, and recipients | Alerts, reconciliations, incident handling |
| Decommissioning | Stop processing, revoke permissions, dispose of data and integrations | Flow closure evidence and legitimately retained records |

A privacy impact assessment is a helpful activity to systematize purposes, flows, impacts, and controls. When the applicable context mandates a specific assessment format, follow that process; do not assume every feature carries identical obligations.

Product owners are responsible for purposes and benefits. Engineers are responsible for implementation and technical boundaries. Data, privacy, and security leads collaborate to evaluate conditions, risks, and evidence. Authority to accept risk must be assigned by the organization, not implicitly left to the developer writing code.

## 14. Measurement and Common Pitfalls

### 14.1. Meaningful Metrics

| Metric | Measurement and Limitations |
| --- | --- |
| Processing record coverage | Flows with valid records / total identified flows; must supplement with unregistered-flow discovery |
| Default coverage | Account creation paths proven to enforce correct defaults / total supported paths |
| Unlisted fields at ingestion gates | Count of rejected fields and sources; do not log full payloads to count them |
| New activities after withdrawal using old revisions | Measured at the defined decision boundary; example target is 0 |
| Overdue end-of-use or active store deletion | Track the two milestones separately; by store and valid exceptions |
| Traceability coverage | Decisions/outputs reconcilable to purpose and version / total independently observed outputs |
| Drift detection latency | From observed synthetic change to alert; compared against the 5-minute mark |

Number of privacy buttons, user opt-in rates, or signed documents do not prove data is being processed properly. Metrics must tie to behavior and observed scope.

### 14.2. Design Mistakes and Fixes

| Mistake | Consequence | Specification Fix |
| --- | --- | --- |
| Adding a privacy policy only at project end | Commitments mismatch deployed flows | Define data requirements during ideation and design |
| Using one blanket consent for all features | Fails to distinguish purposes or conditions | Model each activity and appropriate state separately |
| Disabling only in the UI | Backend, SDK, or queue still runs | Block before data emission and re-check at workers |
| Different defaults between UI and import | Imported accounts unintentionally enabled | Unified default test suite across all creation paths |
| Assuming encryption equals sufficient privacy | Authorized services still use data too broadly | Limit purposes, fields, recipients, and retention |
| Hashing emails and calling them anonymous | Individuals still guessable or linkable | Evaluate linkability, mapping permissions, and outputs |
| Treating fixed group thresholds as absolute guarantees | Differencing queries still disclose | Control queries and assess inference risks |
| Deleting primary DB and closing the request | Copies and exports still serve data | Workflow with lineage, per-store status, and reconciliation |
| Restoring backup and immediately reopening flows | Old choices and data return | Lock and reconcile against current state before serving |
| Putting real data in logs for QA | Creates an extra sensitive data store | Use synthetic data and minimal metadata |

## 15. Practice Exercise

The team wants to add an enterprise progress leaderboard. The current proposal uses real names, learning time in minutes, per-lesson statuses, and support question content. The feature is enabled by default for all tenants; admins can download a CSV of all learners.

Develop a reviewable proposal that includes:

1. Specific purposes, benefits, and potential impacts on learners.
2. Two lower-data alternatives, explaining which functions remain satisfied.
3. A data map covering identity stores, progress, reporting, caches, exports, and recipients.
4. At least six tagged requirements covering defaults, minimization, authorization, choice, lifecycle, and logging.
5. Acceptance tests covering new accounts, imports, out-of-class instructors, small groups, mid-flight withdrawal, and backup recovery.
6. Residual risks, authorized decision-makers, and re-evaluation conditions.

Self-check hint: before selecting technologies, ask whether an individual leaderboard is truly needed or whether an aggregated report meets the goal. A requirement set meeting lesson objectives must link business benefits to minimal data, enforcement points, exercisable choices, and verifiable evidence across the lifecycle.
