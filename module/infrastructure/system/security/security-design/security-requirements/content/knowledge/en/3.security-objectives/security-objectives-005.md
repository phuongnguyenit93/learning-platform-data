# Accountability

## 1. What is Accountability?

**Accountability** is the ability to associate actions and outcomes in a system with responsible principals, while maintaining sufficient basis to explain, inspect, and address those actions. In information security, this term is commonly expressed as **attributability** or **auditability/accountability**.

For example, when read permission on a document is broadened, the organization needs to know who initiated the change, which identity executed it, which document and permission recipients were affected, which policy applied, whether the change succeeded, and who is responsible for reviewing anomalies.

Having a log line reading "permissions updated" does not answer those questions. Conversely, collecting massive amounts of data without anyone authorized to inspect it, without an identifiable trusted source, or without a handling process also fails to establish full accountability.

An accountability objective can be stated as follows:

> For sensitive actions within the defined scope, the system and operational processes must provide sufficiently trustworthy evidence linking the initiating principal, executing identity, target object, decision conditions, and outcome; while identifying the person responsible for reviewing, explaining, and acting when needed.

This objective must be translated into concrete requirements for identities, authorization, audit events, evidence protection, queryability, and operational responsibility. Accountability is a property of both processing flows and system governance, not an isolated feature of a log store.

### 1.1. Accountability does not mean concluding intentional human misconduct

System evidence typically shows under which identity and via which path an action occurred. If an account is compromised, credentials are shared, or a device is controlled, one cannot conclude solely from an account name that the owner directly acted or had specific intent.

Therefore, distinguish **binding an action to a verified identity** from **concluding which human actually directed the action**. Investigation may require additional context and evidence. Good requirements state confidence levels along with limitations, rather than promising the system will always prove user intent.

## 2. Distinguishing accountability from related concepts

| Concept | Key question | Relationship to accountability |
|---|---|---|
| Identification | Which identifier does the principal assert or get recognized by? | Provides a reference point, though a self-asserted ID is not yet trustworthy. |
| Authentication | What basis proves identity per the chosen mechanism? | Establishes a basis to link events to identities, bounded by the mechanism's trustworthiness. |
| Authorization | Is the principal permitted to perform this action? | Defines allowance conditions; authorization decisions must be distinguished from execution outcomes. |
| Logging | Which events were recorded? | A means to create trails; logs may miss fields, misrepresent meaning, or be altered. |
| Auditability | Can activities be reviewed and verified using evidence? | Supports explanation and discrepancy detection, yet still requires people and handling processes. |
| Integrity | Were data and evidence altered without authorization? | Helps preserve trustworthiness of records used for accountability. |
| Non-repudiation | Is there suitable evidence so a party cannot easily deny an action linked to them? | A related objective, typically requiring stricter evidence and trust models than ordinary logs. |

An authorized account can still misuse permissions; accountability helps review that usage. An unauthorized account can also generate notable attempts; denied attempts may belong within the scope requiring recording.

Digital signatures or source-authentication mechanisms can help verify origin and detect tampering if keys and verification points are trustworthy. They do not by themselves prove the key owner directly acted, that content is correct in business terms, or that all relevant events were recorded. Do not call a system non-repudiable merely because logs have hashes or signatures.

## 3. Scoping accountability from risk

Not every event requires the same detail level or retention period. Start from assets, impact, and the investigative questions that genuinely need answering.

Suppose a document management service serves multiple organizations. Each organization is a **tenant**, with its own members and data. Document owners can delegate permissions per policy; support staff have time-bound access; background jobs run under service identities.

Actions that may require dedicated audit records include:

- Granting, changing, revoking permissions, or changing group memberships affecting permissions.
- Reading or exporting sensitive data in risk-defined scenarios.
- Deleting documents, altering protection configurations, or performing restores.
- Activating, using, and ending support or emergency access.
- Modifying policies, logging configs, keys, and privileged identities.
- Significant denials or errors that may signal abuse or lost trails.

An initial analysis can use a table:

| Risk | Questions evidence must answer | Scope to record |
|---|---|---|
| R-01: unauthorized expansion of document permissions | Who requested, who approved if applicable, who executed, and how permissions changed? | Permission change lifecycle and data-write outcomes. |
| R-02: using machine identities to obscure the initiator | Who created the job, which run executed, and under which identity? | Job creation, run execution, delegation, and operations on resources. |
| R-03: deleting or altering trails after abuse | Which sources emit events, who can edit/delete, and is data loss detected? | Source configurations, collection pipeline, admin permissions, and integrity checks. |
| R-04: inability to investigate in required time | Did events reach queryable storage, who can query them, and how long does it take? | Collection latency, retention, searchability, and investigation process. |
| R-05: log store becomes a data leak source | Which fields are recorded, who can read them, and how long do they persist? | Log data policy, per-tenant access controls, and deletion/retention. |

If the organization requires accountability for infrastructure administration yet collects only application logs, evidence scope is missing. If investigating permission changes is all that is needed yet entire document contents are logged, data scope may exceed the purpose.

## 4. Building chains of identity and responsibility

### 4.1. Individual identities and shared accounts

For humans performing sensitive operations, individual identities or equivalent mechanisms are needed to link privileged sessions to verified individuals. Shared accounts where multiple people know the same password weaken accountability.

If an operational mechanism mandates using a shared target account, clarify the front-end control layer: who gets issued a session, which session maps to whom, how credentials are protected, and how actions link back to that session. Renaming the target account or adding a manual note does not solve the problem on its own.

Do not log passwords, keys, tokens, or session cookies to "prove who logged in." Use authentication event reference IDs or audit session IDs that cannot be used to log in on a user's behalf.

### 4.2. Initiating principal and executing identity

An action may pass through multiple layers:

```text
Authenticated user
        |
        v
API receives request and creates job
        |
        v
Worker runs under service identity
        |
        v
Data store records the operation
```

Recording only the worker identity makes it hard to know which user initiated the business action. Recording only the user misses the executing component and control paths that could be abused.

Records must distinguish:

- **Initiating principal:** the person or system requesting the action.
- **Executing identity:** the principal used by the component when calling resources or writing data.
- **Represented principal:** if acting via delegation or on behalf of someone, clearly record the represented party and basis.
- **Approver:** if policy requires approval, link to the specific approval decision.
- **Process owner:** the role responsible for explaining and handling anomalies in actions or trails.

Initiator information must come from verified context or protected job records. A client-asserted `initiatorId` field is not trustworthy enough. Similarly, correlation IDs only help link events; they do not by themselves prove identity or permissions.

### 4.3. Delegation and support require separate trails

When support staff operate within a customer's data scope, do not record only the customer as the actor. Preserve the support staff's identity, represented context if any, activated permission scope, authorizer, and expiration.

For jobs triggered automatically by schedules, there may be no human initiator on each run. In that case, record the schedule or trigger configuration, workload identity, config version, and accountable owner. Do not automatically assign a user as the actor merely because they created the schedule earlier.

## 5. Designing meaningful audit events

### 5.1. What to record to explain an action?

An event contract typically needs the following field groups:

| Field group | Content | Notes |
|---|---|---|
| Event identification | Event ID, type, schema version, and emitting source. | Supports distinguishing events and interpreting accurately by version. |
| Principals | Initiating principal, executing identity, delegation or approval when present. | Use stable identifiers from authoritative sources; do not infer from self-asserted data. |
| Target | Tenant, resource type and ID, permission recipient if relevant. | Do not treat metadata as public; limit data by purpose. |
| Action and outcome | Business action, authorization decision, execution outcome, and reason code. | "Permitted" differs from "change persisted successfully." |
| Correlation context | Interaction ID, operation ID, job ID, run ID, attempt ID, and suitable session reference. | Do not use access tokens as correlation keys. |
| Timestamps | Occurrence, recording, and ingestion times per contract. | Clearly specify semantics, time zones, and precision limits. |
| Changes | Before/after diffs or references to required evidence. | Apply only to data permitted to enter audit records. |
| Basis | References to authorization decision, policy, or approval request. | Must have a suitable lookup path to re-explain decisions. |

Required fields vary by event type. Reading a document does not necessarily need before/after values; changing permissions usually requires knowing which permission changed. Contracts must explicitly specify required, optional, and prohibited fields rather than vaguely demanding "log full information."

### 5.2. Example of a permission-change event

Suppose document owner U-17 changes U-27's permission from reader to editor on document D-123 in tenant T-A. The API executes under service identity `document-api`.

```json
{
  "schemaVersion": 1,
  "eventId": "EVT-2048",
  "eventType": "document.permission.changed",
  "source": "document-api",
  "environment": "production",
  "occurredAt": "2026-01-10T08:15:30Z",
  "recordedAt": "2026-01-10T08:15:30.040Z",
  "tenantRef": "T-A",
  "initiatingActor": {
    "type": "user",
    "subjectRef": "U-17"
  },
  "executingPrincipal": {
    "type": "service",
    "subjectRef": "document-api"
  },
  "resource": {
    "type": "document",
    "resourceRef": "D-123"
  },
  "targetSubjectRef": "U-27",
  "action": "document.permission.change",
  "authorizationDecisionRef": "DEC-812",
  "policyVersion": "POL-7",
  "outcome": "succeeded",
  "change": {
    "from": "reader",
    "to": "editor"
  },
  "operationRef": "OP-915",
  "interactionRef": "INT-621"
}
```

This is an illustrative schema, not a mandatory standard. Permission-change data is allowed inside the example's separately controlled audit store; that does not mean all before/after values may enter general application logs.

The field `outcome=succeeded` may only be emitted according to committed semantics of a successful change. A pre-transaction allowance decision must not be mistakenly logged as a completed change. If the operation failed or only partially succeeded, event type and outcome must reflect that state.

### 5.3. Time and event ordering

When an action occurs, when the application logs the event, and when the central store ingests it can differ. Those differences matter during investigations and latency measurements.

Components need consistent time conventions, proper clock-skew monitoring, and sufficient basis to interpret timestamps. In distributed systems, sorting timestamps alone does not always prove causal order because clocks can skew and events can arrive late.

To link relationships, use operation IDs, job IDs, data versions, or per-source sequence numbers where appropriate. Measuring elapsed durations inside a single process may require monotonic clocks; calendar timestamps serve a different purpose. Do not mix the two to create an illusion of greater precision than reality.

## 6. Ensuring trails exist and remain trustworthy

### 6.1. Do not decouple business changes from recording obligations

A major flaw is updating permissions successfully and only then attempting to send a log via a call that can fail unhandled. In that case, data changed yet evidence can be lost.

For high-impact operations, requirements may mandate confirming success only after the change and corresponding audit event are durably persisted via a consistent mechanism. One implementation pattern saves business changes and the event in the same transaction, then forwards the event to the audit store via a separate process. This pattern is commonly called a transactional outbox.

This is an architectural option, not a mandatory prescription. What must be proved is that no path confirms success while dropping mandatory events; if transaction success is unknown due to connection loss, the system must support determining the outcome via operation ID and resend policies.

An event sitting in an outbox is not yet protected against every source-store administrator. Evaluate the interval prior to forwarding into a storage domain with independent protection mechanisms and source-tampering detection.

### 6.2. Distinguishing event emission, delivery, and queryability

An event may have been written by the application yet not reached the investigation store. Therefore, separate commitments should exist:

| Stage | What to guarantee | Evidence examples |
|---|---|---|
| Emission at source | Right type, right time, complete fields per contract. | Reconciling actions and events in integration tests. |
| Durable persistence | No committed trail lost under in-scope failure types. | Stopping processes at checkpoints, verifying state and events after restart. |
| Delivery and ingestion | Error feedback, retries, deduplication, and backlog detection. | Simulating pipeline outages, reconciling event counts and queue states. |
| Indexing and querying | Events findable by required keys and within required deadlines. | Querying from the investigation interface, not only checking local files. |
| Retention and end-of-lifecycle | Evidence persists for the right duration and is deleted per policy. | Checking permissions, retention configs, and expiration handling outcomes. |

If the central store temporarily fails, the system may continue certain operations using durable local buffering at the source within designed limits. Specify capacity, alerts, fault tolerance duration, and behavior when recording guarantees can no longer be met.

Do not assume every operation must halt when logging fails. For example, revoking permissions in an emergency has different operational needs than granting additional privileges. Policy must govern behavior per action type, evidence-storage mechanism, and accepted exceptions; do not let error-handling code silently drop recording obligations.

### 6.3. Retries and duplicate events must not distort the story

An operation may be retried multiple times; an event may be delivered multiple times. These are two different phenomena.

- Operation IDs link a single business intent or transaction per contract.
- Attempt IDs distinguish processing attempts or resends when investigation is needed.
- Event IDs enable recognizing whether an event was previously received.
- Job IDs and run IDs link asynchronous steps.

The audit store may deduplicate repeated event deliveries based on event ID per contract. Do not delete security-relevant attempts merely because they share an operation ID—for instance, multiple denied attempts followed by one success. Deduplication must preserve information required by the accountability objective.

### 6.4. Protecting integrity and detecting tampering

Controls that typically need to work together include restricting read/write/delete permissions, separating application privileges from evidence administration privileges, securing transport channels, policy-based retention, configuration monitoring, and storing copies in an appropriate administrative domain.

Distinguish **preventing edits** from **detecting edits**. An append-only store can restrict edits under a specific permission model. Hash chains or signatures can help detect alterations if there are trustworthy anchors, keys, and verifiers. If an attacker can alter the data, reference records, keys, and verification outputs alike, remaining guarantees change.

Also consider halting emission or omissions before writing. Hashing existing events does not by itself prove all actions that should have been logged are present. Business-state reconciliation, source-health tracking, per-source sequence numbers, or appropriate completeness checks may be needed.

These limits must be stated in the threat model. Do not write "logs can never be altered under any circumstances" when the architecture protects only against a specific set of identities and tampering vectors.

## 7. Keeping evidence useful without creating new leak sources

### 7.1. Minimizing data by investigative questions

Audit stores can contain user IDs, sensitive resources, permission histories, and activity details. They are themselves assets requiring protection. Logging entire requests, responses, or document contents often increases sensitive data without necessarily helping answer investigative questions.

Define permitted fields, masked fields, and prohibited fields. For example, a permission-change log may need the recipient ID and before/after permissions, but does not need passwords, tokens, encryption keys, or document contents. Network addresses and device details should only be collected with an appropriate purpose, scope, and policy.

Internal identifiers or pseudonyms can still be re-linked to humans or activities. Do not assume replacing names with IDs renders data harmless. Identity mapping tables, if required for investigation, must also have managed read permissions and retention periods.

### 7.2. Controlling reading, exporting, and administration of evidence

Investigation permissions do not necessarily include log-store administration permissions. Tenant administrators should see evidence only within their assigned scope; support staff do not automatically have permission to search activity across all customers.

Specify who may query, export, change retention periods, and delete or disable emitting sources. Those actions may themselves require separate audit trails. Avoid relying entirely on the store being administered to prove an administrator has not tampered with that store.

Retention periods must tie to identified purposes and needs. They must cover queryable storage, cold archives, investigative exports, and backups per policy. Do not promise simultaneous deletion across all copies if the actual design operates on different lifecycles.

### 7.3. Protecting against misleading log content

Fields such as user-entered reasons or resource names can contain untrusted content. If concatenated directly into plain text, newlines or control characters can cause readers and tools to misinterpret event boundaries.

Contracts should use structured formats, size limits, appropriate output encoding, and separation between user-supplied data and system-established fields. Controlled reason codes and references to request records are typically easier to verify than relying solely on a free-text self-asserted statement.

## 8. Turning accountability objectives into concrete requirements

The following requirements continue using the document management example. Thresholds such as 60 seconds and 90 days are **illustrative lesson values** and must be re-selected based on project risk and operational capability.

### ACC-01 — Linking principals and execution paths

> For in-scope document permission changes, support access usage, and restores, audit records must distinguish initiating principal, executing identity, and represented principal where applicable. Identifiers must come from verified sources, use appropriate identifier namespaces, and link to corresponding sessions, jobs, or trigger configs. Client-asserted identity fields must not serve as bases for accountability.

**Acceptance criteria:** test direct users, support staff acting on behalf of users, and background jobs. Each case must trace the exact identity path; spoofing the initiator field in requests must not cause evidence to record the wrong authenticated principal.

### ACC-02 — Do not confirm permission changes as successful without mandatory evidence

> For each accepted permission change, the system must durably persist the business change together with the corresponding audit event via a consistent mechanism prior to confirming success. The event must state resource, tenant, permission recipient, before/after permissions, principals, decision basis, and outcome. Behavior when recording cannot be guaranteed must be specified per operation type, including emergency exceptions if any.

**Acceptance criteria:** simulate failures at points before/after data writes and event forwarding; no state exists where success is confirmed without mandatory durable evidence. When responses are lost, querying by operation ID and resending must keep outcomes consistent without creating false history.

### ACC-03 — Evidence queryable within time limits

> Under conditions up to 500 events per second, each event not exceeding 4 KiB, over a 30-minute measurement window in the agreed test environment, every in-scope event durably persisted at the source must be queryable at the investigation interface within a maximum of 60 seconds. Measurement starts at durable persistence and ends when querying by event ID returns accurate and complete fields.

**Acceptance criteria:** reconcile event ID sets at the source against queryable sets, measure latency, and inspect contents. Do not count duplicate records as evidence for a missing ID. Pipeline outage scenarios must have separate commitments for buffering, alerting, and post-recovery catch-up time, rather than implicitly assuming normal thresholds hold.

This requirement measures events persisted at the source. To check for omissions before persistence, ACC-02, business-action reconciliation, and threat-model completeness checks remain necessary.

### ACC-04 — Protecting evidence throughout retention

> Permission-change audit events must be retained for 90 days per the example's policy. Business-executing identities must not edit or delete ingested events in the protected audit store. Query, export, retention-config change, and administration permissions must be separated by defined roles. Unauthorized access, config changes, or loss of emitting sources must be detected per the monitoring contract.

**Acceptance criteria:** test with business, investigative, and administrative identities per the permission model; verify tenant limits, delete permissions, config-change permissions, and admin trails. Compare integrity mechanisms against in-scope threat actors, including protection limits at the source prior to ingestion.

Choosing 90 days here does not imply that duration suits every organization. In real projects, determine retention periods, legal/operational holds, applicability scope, and end-of-lifecycle procedures based on actual system constraints.

### ACC-05 — Not recording prohibited data in audit records

> In-scope events must conform to schemas and allowed field lists. Do not log passwords, tokens, session cookies, secret keys, or document contents. User-supplied data must be bounded and safely represented without altering structures or system-established identities.

**Acceptance criteria:** use marker data in tests to inspect success, denial, failure, and retry paths; verify prohibited markers do not appear in in-scope logs, investigative exports, or error queues.

### ACC-06 — Defined review and response responsibilities

> Every alert type for lost emitting sources, missing events, or anomalous privilege usage must have an assigned recipient, priority level, handling deadline, and escalation conditions. Reviews must leave outcomes, accountable owners, and follow-up actions per approved procedure.

**Acceptance criteria:** drill an alert from detection until a person claims it, inspects evidence, and records resolution outcomes within that alert type's deadline. If deadlines or owners are not yet finalized, operational requirements are not ready for acceptance.

## 9. Tracing requirements to architecture and risks

| Risk | Related requirements | Enforcement points | Evidence to collect |
|---|---|---|---|
| R-01: unable to explain permission changes | ACC-01, ACC-02 | Business API, identity source, and consistent event persistence mechanism. | Reconciling changes, identities, authorization decisions, and events. |
| R-02: machine jobs obscure initiators | ACC-01 | Job records, workers, delegation relationships. | Flows from request to execution run and impacted resources. |
| R-03: trails altered or emission stopped | ACC-02, ACC-04, ACC-06 | Emitting sources, collection pipeline, protected store, and monitoring. | Permission tests, integrity checks, completeness reconciliations, and alert drills. |
| R-04: evidence unfindable when needed | ACC-03, ACC-06 | Ingestion, indexing, querying, and investigation operations. | Latency, event ID sets, query permissions, and drill results. |
| R-05: evidence store leaks data | ACC-04, ACC-05 | Event schemas, query, export, and retention permissions. | Prohibited-data tests, tenant isolation, and copy lifecycles. |

The matrix illustrates that one risk may need multiple requirements and one requirement may support multiple risks. Avoid looking for a single component and delegating all accountability to it.

The business-owning team must define which events are meaningful and what counts as success. The logging platform team owns the collection pipeline and protection per contract. The identity team ensures authoritative identity sources and lifecycles. Investigative or control roles are assigned responsibility for querying, reviewing, and responding. The owner of cross-cutting requirements must verify these pieces truly connect together.

## 10. End-to-end acceptance scenario

A useful scenario is changing permissions via a background job while injecting an event-pipeline failure:

```text
Given:
  U-17 has permission to request permission changes on D-123 in T-A.
  Job J-42 is created from U-17's authenticated request.
  Worker runs under identity W-DOC.
  The event pipeline to the central store is temporarily down.

When:
  J-42 changes U-27's permission per allowed policy.

Then:
  Permission changes only within the verified resource and tenant scope.
  If the operation is confirmed successful, the change and mandatory event
  were durably saved per system commitments.
  Evidence distinguishes U-17 as initiator and W-DOC as executing identity.
  The system detects backlog per monitoring contract.
  After pipeline recovery, the event is queryable with accurate content,
  no events are lost, and duplicate deliveries are handled.
```

Additional test cases are needed for spoofed initiating principals, insufficient permissions, operations failing after authorization allowance, cross-tenant log queries, and administrators attempting to alter logging configurations. Each case must inspect business data, evidence content, and corresponding access permissions.

Testing merely that a logging function was called is insufficient. Evidence must tie to software version, configuration, load model, failure types, and tested identity scope. Finite test suites also do not prove every action will be perfectly explainable in all situations.

## 11. Maintaining accountability in the development lifecycle

Event schemas and business semantics can evolve. When renaming events, adding fields, or changing how success is defined, manage versions so query tools and investigators still interpret older data accurately. Do not change a field's meaning while keeping the same interpretation across the system.

Identity changes must also be handled. Renaming accounts must not break historical links; reusing an identifier for someone else can cause misattribution. Account deletion or termination must follow data lifecycle policies while clarifying retention of references and mappings needed for evidence still within retention periods.

When adding APIs, background jobs, support paths, or integrations, review the scope of actions requiring logging and principal chains. When changing logging stores, keys, or backups, re-verify latency, querying, integrity, permissions, and recovery. Restoring application data while losing event or identity links can still fail the accountability objective.

Exceptions such as using shared accounts during incidents or temporarily losing collection paths must have scope, duration, approver, compensating controls, and termination plans. Do not let old exceptions become permanent defaults for subsequent operations.

## 12. Common confusions

| Statement | Problem | How to specify more clearly |
|---|---|---|
| "Having logs means having accountability." | Lacks trustworthy identities, event semantics, protection, or responders. | Specify principal chains, actions, outcomes, evidence, and review duties. |
| "Account X appears, so person X definitely did it directly." | Accounts can be shared, compromised, or used via delegation. | Record authentication level, session, and execution path; state conclusion limits. |
| "Being permitted means execution succeeded." | Transactions can fail after authorization decisions. | Separate authorization decisions from business outcomes. |
| "Hashes or signatures make logs non-repudiable." | Still depends on origin, keys, completeness, and trust model. | State exact protected properties along with verification conditions. |
| "Logging more makes explaining easier." | Increases leaks, noise, and cost without necessarily adding evidence. | Select fields based on investigative questions and data policies. |
| "If the central log store is unreachable, just ignore the error." | Can lose mandatory events or create silent blind spots. | Define durable persistence, buffering, alerts, and behavior per operation type. |
| "An earlier timestamp always proves an action happened first." | Clock skew and async processing can distort inferences. | Combine job relationships, operation IDs, versions, and timing info. |

## 13. Practice exercise

A system allows technical support vendors to run jobs modifying document metadata within a tenant. Support access is granted temporarily; jobs can be resent and run under a service account. Edits must not expose document contents.

Perform the following steps:

1. List the requester, approver if applicable, represented principal, executing identity, and process owner.
2. Write accountability objectives for granting support access, using access, and metadata edit outcomes.
3. Propose an event contract distinguishing required, optional, and prohibited fields. State how trustworthy identity sources are preserved.
4. Define when success is recorded, mechanisms preventing evidence loss, and handling when log delivery fails.
5. Set queryability, retention, read/export permissions, and tamper-detection requirements with risk-justified thresholds.
6. Write test cases for success, denial, resend, expired permission, wrong tenant, and recording outage; state limits of gathered evidence.

A good result answers who initiated, which system executed, which permissions were used, which data was impacted, what actually completed, and who will act when evidence shows discrepancies. That is how accountability becomes an implementable and verifiable security obligation across the development lifecycle.
