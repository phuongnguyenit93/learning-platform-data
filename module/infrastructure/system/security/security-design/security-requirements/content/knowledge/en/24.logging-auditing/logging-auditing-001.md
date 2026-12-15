# Security logging requirement

## 1. What must a security logging requirement prove?

A **security logging requirement** is a specification of which information-security-related events must be recorded, what data must be included, how they are collected and protected, how they can be used, and how the system behaves when those guarantees cannot be maintained.

The statement "the system must have security logs" is not sufficient. It does not specify which actions need to be logged, when to log them, who is allowed to read them, how to detect missing logs, or what happens if the log store is unavailable.

For example, an administrator changes the permissions of a student account. When investigating, the organization needs to answer:

- Which identity requested the action, and which identity was authorized to execute on behalf of another?
- Which permissions were changed, on which resource, and in which tenant?
- Was it a request, an authorization decision, or a committed change?
- When did the event occur, when was it ingested, and which request/workflow does it relate to?
- Is the evidence complete, and has it been tampered with or read without authorization?

This lesson belongs to the Logging and Auditing chapter of the security requirements module. The focus is on turning detection, investigation, and traceability goals into concrete, measurable, and verifiable requirements throughout the development lifecycle.

[NIST SP 800-92](https://csrc.nist.gov/pubs/sp/800/92/final) approaches log management as a process and infrastructure activity covering generation, transmission, storage, analysis, and lifecycle handling. Therefore, acceptance should not stop at verifying that a logger statement executed.

All event names, identifiers, time thresholds, and retention periods in this lesson are choices for a hypothetical system, not mandatory thresholds applicable everywhere.

## 2. Distinguishing operational logs, security logs, and audit trails

| Type | Questions typically served | Examples |
|---|---|---|
| Operational log | Is the component healthy, and why is it slow or failing? | Timeouts, connection errors, service startup |
| Security log | Are there any events or indicators related to security controls? | Failed authentication, authorization denial, token reuse |
| Audit trail | Who performed which significant change/action, and what was the outcome? | Permission grants, data exports, policy changes, emergency privilege use |
| Trace/metric | Which steps were involved, and what are the load/change rates? | Distributed request flows, denial counts, latency |

These types may share infrastructure or be linked together. However, an operational log with a stack trace does not automatically replace evidence of a permission change; aggregate metrics also do not indicate which resource was affected.

Security logging is broader than logging all HTTP 500 errors. A successful permission grant or successful credential creation can be more critical than a routine validation error.

Nor is every security event an attack. A permission denial may simply mean the system is functioning properly. Requirements must separate events, severity, detection decisions, and response actions.

## 3. From risks to a mandatory event catalog

### 3.1. Building an event catalog by asset and flow

An event catalog should define each event's name, meaning, emission point, required fields, data classification level, required reliability, owner, and intended use.

| Category | Events to consider | Illustrative purpose |
|---|---|---|
| Authentication | Successful/failed login, authentication method changes, account recovery | Investigating account takeover and anomalous usage |
| Authorization | Permission denials, role grants/revocations, policy changes, tenant context switches | Tracing privilege changes and cross-scope access |
| Credential lifecycle | Creation, revocation, rotation, reuse detection | Determining the timing and scope of affected credentials |
| Sensitive data | Access classified as critical, exports, data package downloads | Investigating data disclosure or bulk extraction |
| Administration | Security configuration changes, emergency privilege use, integration changes | Tracing expansion of attack surface and privileges |
| Security controls | Rule-based input rejections, rate-limit violations, integrity check failures | Supporting detection and explaining protective decisions |
| Logging system | Source loss, schema errors, buffer full, retention changes, log deletion/export | Detecting blind spots and abuse of the logging system itself |

The list above must be refined according to the service's threat model. Do not force every endpoint to log full requests/responses just to increase log volume.

Automated components, service accounts, and administrators remain within scope. Do not omit logging a mandatory event simply because the source is a trusted system or a highly privileged account.

### 3.2. Distinguishing intent, decision, and outcome

For example, a permission change may have three milestones:

```text
ROLE_ASSIGNMENT_REQUESTED   -> request received
AUTHORIZATION_DECISION     -> allowed or denied by policy
ROLE_ASSIGNMENT_COMMITTED  -> change durably confirmed
```

A log entry saying "assign role requested" does not prove that permissions were changed. An `ALLOW` decision also does not prove the database committed. If confirmation is lost, the system should preserve an indeterminate state or reconcile rather than logging success by assumption.

The event catalog must clearly specify emission conditions. Naming an event `SUCCESS` while emitting it before the actual side effect occurs creates false evidence.

### 3.3. Mapping to risks

| Code | Risk | What the logging requirement must address |
|---|---|---|
| R1 | Inability to reconstruct critical actions | Event coverage, identity, resource, and outcome |
| R2 | Logs containing secrets or excessive data | Allowlisting, data minimization, and output controls |
| R3 | Client spoofing actor, tenant, timestamp, or log lines | Trusted context sources, producer verification, and encoding |
| R4 | Events lost, overwritten, or delayed without detection | Durability, gap detection, and latency measurement |
| R5 | Application-privileged users modifying/deleting or reading logs out of scope | Separation of duties, integrity protection, and log access auditing |
| R6 | Log flooding filling disks or crashing services | Resource limits, prioritization, and overload behavior |
| R7 | Logs exist but cannot be queried, alerted on, or investigated | Schema, timestamps, indexing, detection, and ownership |
| R8 | Retention or configuration changes causing evidence loss/over-retention | Lifecycle, change management, and controlled data disposal |

## 4. Specifying the content of a security event

### 4.1. Minimum field set by purpose

The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) covers information about when, where, who, and what happened. For a service, these groups must be translated into a concrete schema and value provenance.

| Group | Illustrative fields | Trusted source |
|---|---|---|
| Identification | Event ID, event type, schema version | Producer or controlled ID-issuance mechanism |
| Time | Occurrence time, ingestion time | Source and collector clocks, with skew evaluation |
| Source | Service, deployment, workload, environment | Deployment identity/configuration, verified on ingest |
| Subject | Actor type, subject reference, delegate if applicable | Authenticated security context |
| Scope | Tenant, resource, resource type | Trusted scope and object resolution results |
| Action | Action, outcome, reason code | Actual decision or outcome per the catalog |
| Correlation | Request, trace, workflow, operation reference | Context generated or validated per contract |
| Policy | Policy/rule version when needed to explain a decision | The version actually evaluated |

Not every event knows the actor. For an unauthenticated request, it must be represented as undetermined—do not bind a client-supplied username as a verified identity.

Similarly, an unresolved target must be distinguished from a target confirmed to exist within scope. A log may need to reference the request in a data-minimized way, but must not turn raw input into a confirmation that a resource exists.

### 4.2. Illustrative event

```json
{
  "eventId": "event-demo-731",
  "eventType": "ROLE_ASSIGNMENT_COMMITTED",
  "schemaVersion": 1,
  "occurredAt": "2026-01-12T09:15:00.123Z",
  "observedAt": "2026-01-12T09:15:00.480Z",
  "serviceId": "identity-service-demo",
  "deploymentVersion": "release-demo-8",
  "tenantRef": "tenant-demo-a",
  "actor": {
    "type": "HUMAN",
    "subjectRef": "operator-demo-4"
  },
  "action": "ASSIGN_ROLE",
  "target": {
    "type": "ACCOUNT",
    "reference": "account-demo-17"
  },
  "change": {
    "roleCode": "COURSE_ADMIN"
  },
  "outcome": "SUCCESS",
  "reasonCode": "APPROVED_ADMIN_OPERATION",
  "policyVersion": 12,
  "requestId": "request-demo-901"
}
```

This is an example-specific schema, not a full implementation of a telemetry standard. `observedAt` is added at a defined ingestion point. `roleCode` is retained only if required for audit goals and the log store is authorized to handle that data classification level.

`reasonCode` comes from a finite set of values. Do not copy raw user comments or exception messages into this field. References are not raw credentials and do not grant access to resources.

### 4.3. Delegation and machine identities

If a workload acts on behalf of a user, distinguish the executing actor, the initiator, and the delegation scope per flow. Recording only a single `user` field can obscure who actually operated with which privileges.

The collector must also verify the producer's identity. A self-declared `serviceId` field in JSON is insufficient to prove the event originated from that service. Source identity verified by the ingestion channel must be preserved and handled when it does not match metadata.

## 5. Time, correlation, and context correctness

### 5.1. Occurrence time differs from ingestion time

An event may be buffered and reach the collector minutes later. Keeping only the ingestion time loses source ordering; keeping only the source time makes delays or clock skew hard to detect.

The [OpenTelemetry Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/) distinguishes `Timestamp` from `ObservedTimestamp` and provides trace-linking fields. An application schema may map to those semantics, but must still explicitly declare where timestamps are set and their trust level.

Requirements must specify time format, timezone, precision, synchronization source, and behavior upon skew. Using UTC standardizes representation, but does not automatically guarantee two clocks are synchronized.

Do not assume an absolute global ordering across all services. For critical workflows, use an operation reference, producer-scoped sequence numbers, or appropriate causal relationships, along with a way to represent temporal uncertainty.

### 5.2. A correlation ID is not authorization evidence

Request/trace IDs help connect events, but may originate from a client or external system. Generation rules, character/length validation, and propagation across queues or callbacks are required.

Knowing a trace ID must not automatically grant permission to view traces, logs, or related data. An endpoint that queries logs by request ID must still enforce role- and tenant-based authorization.

IP addresses, User-Agents, or device names can be supporting signals, not verified identities by default. Forwarding address headers are trustworthy only within a configured proxy chain; do not accept raw client `X-Forwarded-For` headers as source proof.

### 5.3. Do not confuse completeness with superficial verbosity

A long event with a raw payload does not necessarily answer what the outcome was. A concise event with actor, action, target, policy, and durable outcome can have much higher investigative value.

Select data to answer defined goals rather than logging everything and hoping future queries will make sense of it.

## 6. Prohibited data and log injection prevention

### 6.1. Allowlist before emission

Normally, do not log passwords, access/refresh tokens, session secrets, private keys, connection strings with secrets, or full requests/responses directly. Personal data and business content must also be evaluated against the log store's purpose and permissions. Refer to the excluded data section of the [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Do not log an authentication header merely to explain why authentication failed. You may log the failure type, a non-reusable credential reference, and the relevant policy if appropriate.

Check automatic instrumentation, drivers/ORMs, reverse proxies, APMs, crash files, dead-letter queues, and copies forwarded to vendors. Filtering at the dashboard does not remove raw data already stored upstream.

Hashing an email or ID does not automatically make data anonymous. If a pseudonym is needed for correlation, define its scope, usage permissions, and re-identification capability by design.

### 6.2. Handling untrusted input

A client-supplied field may contain CR/LF, delimiters, JSON-like strings, markup, or very long data. Encode according to output format, enforce type/size limits, and handle safely upon display.

Structured logging helps parsers, but does not mean arbitrary string concatenation into JSON or trusting every field is allowed. A properly encoded value can still be a secret that should not be logged.

If a secondary field is malformed, policy may drop or replace it with a safe value plus a validation flag while preserving the core security event. Do not silently drop an entire authorization-denial event simply because the User-Agent contains invalid characters.

### 6.3. Schema and size limits

The schema must specify types, allowed fields, required fields, and limits. The catalog must clarify which fields may be truncated without losing essential evidence and which fields must never be silently truncated.

Separate limits for a single field, a single event, a batch, and the source-wide buffer. Do not treat a character limit on a message as a bound on total encoded size and all attachments.

Dashboards or log search tools must also escape output and enforce authorization. Do not allow log injection to become UI control data or forge an event that appears system-generated.

## 7. Durability and completeness must be specified per stage

### 7.1. A logger statement does not mean evidence exists

Stages may include:

```mermaid
flowchart LR
    E[Event emission point] --> B[Source buffer or outbox]
    B --> C[Collector verifying source and schema]
    C --> S[Protected storage]
    S --> Q[Index and query interface]
    S --> R[Analysis and detection]
    R --> A[Alerting and handling]
```

An event may sit in memory and be lost if the process crashes; reach the collector without durable storage; or be stored but fail indexing and become unsearchable. The contract must define "recorded," "durably stored," "queryable," and "evaluated by rules."

Do not clear the buffer simply because a send operation was invoked. Acknowledgments must reflect the actual milestone the sender relies on to delete or mark completion.

### 7.2. Choosing guarantees within bounded scope

Requirements must state design load, event size, tolerable dependency outage duration, and reserve capacity. Do not promise zero event loss under all load levels and arbitrary outage durations with a finite buffer.

Illustrative profile example:

- A permission-change operation must have a durable record at the source via the defined mechanism before being considered complete.
- Under design load and a collector outage of up to 10 minutes, mandatory events are retained in a protected buffer area with sufficient capacity and full-buffer controls.
- Under defined normal operating conditions, 99% of events in the profile are queryable within 60 seconds after the measured emission milestone.
- Events exceeding the latency budget or remaining unconfirmed must have observable status and alerting rather than disappearing silently.

A p99 target does not prove every event arrives within 60 seconds. If a flow requires a hard maximum deadline, it needs a dedicated requirement and behavior when that deadline cannot be preserved.

### 7.3. Duplicates, ordering, and gaps

Retries can create duplicate events downstream. Use a stable Event ID for the same event and deduplication rules so a single permission grant is not counted multiple times due to retransmission.

Do not generate a new timestamp as if an event just occurred when replaying an old record. Replay/ingest timestamps may be added per schema, but the original source timestamp semantics must be preserved.

If using sequences, specify producer scope, partitioning, post-restart generations, and gap-detection conditions. Do not infer from a contiguous ID series on one node that cluster-wide data is complete.

Event counts can be reconciled against durable sources, outboxes, or independent indicators. A dashboard showing no send errors does not prove no events were skipped before calling the logger.

## 8. Binding evidence to the outcome of critical actions

### 8.1. Avoiding logging success before commit

Non-compliant flow:

```text
log("role change succeeded")
update role assignment
commit
```

If the commit fails, the log has asserted an outcome that never happened. Reversing the order also has issues: if commit succeeds and the process crashes before the logger call, the change occurred without an event.

One design uses a transaction/outbox when business data and the outbox reside within the same transaction scope:

```text
begin transaction
    verify authorization and domain conditions
    update role assignment
    append committed-change event to the protected outbox
commit

publisher reads committed outbox entries
publisher sends each event with its stable Event ID
publisher marks delivery only after the required acknowledgment
```

This pseudocode illustrates consistency of the source record, not an automatic guarantee for every downstream stage. The publisher still requires retries, error detection, and duplicate handling.

Requirements for recording attempts or decisions may exist separately. Do not mutate a `REQUESTED` event into `COMMITTED` simply because they share the same request ID.

### 8.2. Side effects outside the transaction

A change in another system, an email, or an external API is not automatically covered by a local transaction. Appropriate correlation, workflow state, confirmation, and reconciliation are needed.

When it is unknown whether the side effect occurred, audit records must represent an indeterminate state or the observed milestone. Do not fabricate definitive success or failure evidence from a timeout alone.

For batches, specify per-item evidence rather than logging a single overall `SUCCESS` if only some resources were processed.

## 9. Protecting confidentiality, integrity, and log access rights

### 9.1. Separating producer, reader, and administrator permissions

| Role | Illustrative permissions |
|---|---|
| Application workload | Emit assigned event types and scopes; cannot modify/delete history by default |
| Collector | Verify sources, normalize, and write per policy; cannot grant arbitrary permissions |
| On-call operator | View data subsets needed for duties, scoped by environment and tenant |
| Authorized investigation team | Query/export within case scope, with auditing |
| Log store administrator | Perform infrastructure tasks per duties, with controls on retention changes/deletion |

Separation of roles must be enforced via IAM, service accounts, data-store permissions, and API routes. Naming distinct groups is insufficient if one person can grant themselves all permissions without control.

Dashboards, query APIs, exports, archives, and snapshots are all part of the access surface. Masking a field in the UI is insufficient if the export endpoint still returns raw values.

Tenant-scoped records must prevent cross-tenant leakage during queries. Tenant metadata from sources must be validated against producer permissions; otherwise, a source could attach another scope and cause confusion or bypass log-store authorization.

### 9.2. Tamper resistance and limits of evidence

Append-only permissions, suitable immutable storage, signatures/hashes, or checkpoints can be combined to detect unauthorized modification. Specify who can manage retention policies, keys, and verification mechanisms.

A hash chain does not automatically detect events that were never created. A signature also does not prove the actor was a specific human if credentials were compromised or shared. Evidence carries only the trust level corresponding to the protected sources, keys, and processing paths.

Therefore, distinguish among:

- Preventing or detecting modification of stored records.
- Detecting missing records, silent sources, or incorrect event semantics.
- Limiting spoofing of producers and metadata.
- Limiting concealment of evidence via configuration changes or copy deletion.

### 9.3. Encryption and protecting copies

Protect transport channels and endpoint identities appropriately; encrypt stored data according to profile. Key management, decryption permissions, and exports are part of the requirement, not merely an "encrypted" checkbox.

Disk encryption does not prevent authorized query users from reading data while the system is running. Backups, archives, downloads, and temporary storage also require commensurate protection.

Logs may contain personal data or sensitive operational information. If using external services or multiple locations, bring telemetry flows into the relevant data-governance scope rather than treating them as a default exception.

## 10. What must the system do when logging fails?

### 10.1. Do not apply a single rule to all actions

| Situation | Illustrative behavior to specify |
|---|---|
| Privileged action requiring durable audit cannot create source record | Deny or withhold completion confirmation until the invariant holds |
| Central store interrupted while source outbox remains guaranteed | May continue within profile limits, retaining records and monitoring backlog |
| Repeated failed logins causing a flood | Retain evidence per priority policy, enforce resource limits, and declare retained detail level |
| Secondary client field invalid | Drop/encode that field per rule, preserving the core event if possible |
| Buffer near capacity or full | Alert, prioritize, and block/degrade functionality per defined risk level |
| Mandatory event logging configuration disabled | Detect and handle as a critical control change |

A logging failure must not turn an authentication/authorization denial into an allow. At the same time, do not arbitrarily take down the entire service simply because an optional diagnostic log failed to send.

### 10.2. Sampling and aggregation must be explicit

Do not apply trace or debug log sampling by default to mandatory audit events. If repeated events must be reduced, the catalog must state which events are aggregated, what information is preserved, and the resulting investigative limitations.

A single record stating "100 denials occurred" does not replace 100 detailed records if the contract requires tracing individual actions. Conversely, do not require unbounded detailed logging at all flood levels without resource strategies and degradation behavior.

Every intentional drop or aggregation requires appropriate indicators; do not treat missing events as a normal state requiring no observation. Resource-protection layers must maintain the declared evidence level within design load.

### 10.3. Monitoring the log path via an appropriate path

Monitor producer, queue, collector, storage, index, and detection health. The alert path for log loss should not depend solely on the very component losing the ability to receive logs.

Test out-of-disk, write-permission exhaustion, certificate errors, connection loss, schema incompatibilities, and restarts. Do not test only sending a single event when every component is healthy.

## 11. Usability: querying, detection, and response

### 11.1. From use case to query or rule

For each objective, specify the data and its users. For example:

| Use case | Minimum data to correlate | Expected outcome |
|---|---|---|
| Permission change investigation | Actor, target, action, policy, outcome, request/workflow | Reconstruct who did what and whether the change took effect |
| Repeated failed authentications | Appropriate reference, source, time, outcome, scope | Detect anomalous patterns per defined criteria |
| Sensitive export | Requester, scope, creation/download time, appropriate count or data group | Assess data disclosure and access path |
| Log store losing events | Source health, backlog, sequence/counter, acknowledgment | Identify blind spots and pending data volume |

Detection rules require an owner, conditions, scope, thresholds, deduplication handling, and response procedures. Do not turn every `ERROR`-level log into a security alert, or conversely ignore `INFO`-level events involving privileges.

### 11.2. Measuring intervals separately

Separate time from emission to durable storage, to queryability, to rule evaluation, to alert, and to responder. A fast ingest pipeline with a disabled rule fails the detection objective.

Measurements must account for clock reliability. Synthetic events or controlled measurement points can help test the full pipeline without assuming client timestamps are completely accurate.

### 11.3. Evidence drills

An investigation use case should have a drill: trigger a controlled action, locate the event, correlate with source state, retrieve the stored record, and verify the investigator's permissions.

If an authorized user cannot find a known event due to schema or retention errors, the system has logs but fails usability. Conversely, being able to query across too many tenants is a security bug even if queries are fast.

## 12. Retention, archiving, and expired data handling

Retention must be chosen based on investigation goals, risk, applicable obligations, and sensitivity. Do not default to keeping everything forever "just in case."

An illustrative profile might require 30 days of direct lookup and 180 days total retention for an event group. The 180-day total includes the first 30 days—do not add them to get 210 days. Other event groups may have different profiles.

Requirements must cover online copies, archives, snapshots, buffers, exports, and temporary files. Deleting an index does not automatically prove archives or downloaded copies disappeared.

If data must be preserved for an incident, specify scope, authority, and review schedule. Do not turn a scoped hold request into indefinitely locking deletion across all logs.

Verify readability of archives, legacy schemas, decryption keys, and restoration times. Retaining files while losing keys or reader tools can render evidence unusable.

Retention changes, data deletion, exports, and restorations must be appropriately recorded. Avoid creating infinite logging loops when the system logs every internal step of logging itself; the catalog must specify which events carry control significance.

## 13. Sample acceptable security logging requirements

| ID | Requirement | Risks and evidence |
|---|---|---|
| SLOG-01 | An asset/risk-based event catalog exists; every mandatory event has an emission point, owner, and purpose | R1, R7; catalog linked to threat model and routes/workflows |
| SLOG-02 | Every event has a schema, actor/action/target/outcome semantics, and trusted context sources | R1, R3; schema tests, identity/tenant spoofing, and source reconciliation |
| SLOG-03 | Catalog distinguishes attempt, decision, and committed outcome; success is never logged before evidence | R1, R4; pre-/post-commit failures and source reconciliation |
| SLOG-04 | Payloads follow an allowlist; secrets, raw credentials, and out-of-purpose data are excluded from telemetry | R2; canaries across app, proxy, driver/APM, and downstream |
| SLOG-05 | Inputs are properly encoded/bounded; malformed secondary fields do not silently drop core events | R3, R6; CR/LF, markup, delimiters, and oversized events |
| SLOG-06 | Durability, acks, retries, dedup, and missing-event detection have contracts under defined load/outage | R4; restarts, replays, collector loss, and record-count reconciliation |
| SLOG-07 | Source time, ingest time, and correlation relationships have clear semantics; clock skew is handled | R1, R7; clock skew, late events, and asynchronous flows |
| SLOG-08 | Producers cannot arbitrarily spoof sources or modify/delete history; reader/export/admin permissions are scoped | R3, R5; IAM checks, direct APIs, archives, and tenant isolation |
| SLOG-09 | Logs and copies have appropriate confidentiality/integrity protections; evidence limits are declared | R2, R5; permission checks, keys, tamper tests, and source verification |
| SLOG-10 | Logging loss/buffer full has risk-based behavior; mandatory events never fail-open or drop silently | R4, R6; fault injection, load tests, and independent alerting |
| SLOG-11 | Investigation/detection use cases have queries/rules, owners, and measurable latency targets | R7; synthetic events, rule checks, and response drills |
| SLOG-12 | Retention, archiving, deletion, and config changes have lifecycles and evidence; schema changes undergo compatibility checks | R2, R8; expiration drills, restores, and rollout/rollback |

Detailed specification example:

```yaml
id: SLOG-03
asset: privileged-role-management
trigger: A role assignment change is committed
requiredBehavior:
  - Persist a change event consistently with the authoritative state change
  - Include verified actor, tenant, target and approved role reference
  - Distinguish committed outcome from request and authorization decision
  - Deliver with a stable Event ID for controlled replay
failureBehavior:
  - Do not confirm successful completion without the required durable record
measurement:
  committedChangesWithoutRequiredDurableRecord: 0
  committedEventsWithRequiredFieldsPercent: 100
evidence:
  - State-change and outbox consistency test
  - Crash, acknowledgment-loss and replay test
owner: identity-platform
```

This metric is accepted only when the authoritative source, transaction scope, and measurement point are accurately identified. Counting logger statements in code does not prove corresponding evidence exists for each committed change.

## 14. Property-based test matrix

These are test design criteria, not QA results of a specific implementation. Use synthetic accounts, events, and canaries in an authorized environment.

| Scenario | Expected outcome |
|---|---|
| A mandatory action succeeds, fails, or is denied | Event has the right type/milestone without outcome inference |
| Actor is a human, workload, or delegated party | Identity and scope are accurately represented |
| Client spoofs user, tenant, IP, or service ID in payload/header | Self-declared data is not turned into verified context |
| Event from unauthorized producer or declaring wrong scope | Handled per policy, not ingested as a trusted source |
| Client supplies CR/LF, delimiters, markup, or oversized strings | Does not forge lines/events or control UI; core evidence preserved |
| Canary secret placed in header, input, exception, or bind value | Does not appear in telemetry areas outside policy |
| Transaction fails before commit | No false success event |
| Process crashes after commit before publisher sends | Mandatory record remains and is replayed per contract |
| Lost acknowledgment followed by retry | Action not double-counted; Event ID and source timestamp preserved |
| Collector/storage/index loses connection or write permissions | Stages distinguished; data retained or degraded per policy |
| Buffer full and flood exceeding design threshold | Alerting and prioritization/blocking behavior per contract, no fail-open |
| Silent source or sequence gap | Detection and gap investigation mechanism triggers |
| Source clock skewed, events arrive late, or out of order | Timestamps and trust level preserved without building a false certain timeline |
| Tenant A reader searches/exports Tenant B data | Blocked on UI and API/direct paths |
| Application workload attempts to modify/delete historical logs | Blocked or detected per permission model |
| Stored record modified in test | Integrity mechanism detects tampering within declared scope |
| Rule disabled or parser incompatible with new schema | Health/test detects it; does not report only that ingest is healthy |
| Synthetic event traverses the system | Storage, query, detection, and alert milestones are measurable |
| Data reaches expiration or has a case-based hold decision | Retention/deletion/hold matches scope with evidence |
| Archive restored with corresponding schema/keys | Readable, permissions enforced, does not reopen data against policy |
| Rollback of application or logging configuration | Does not disable mandatory events or expose unexpected raw payloads |

Testing must compare against source actions and state, not merely check a log file for the word `SUCCESS`. For asynchronous pipelines, test across restarts, retries, and lost acks; for data security, check copies and export paths.

A single unexposed canary proves only that test case. Combine schema checks, field provenance checks, instrumentation configuration, and representative risk-based failure paths.

## 15. Requirement governance in the development lifecycle

Event catalogs, schemas, detection rules, and retention profiles require versioning. A field change can break parsers, dashboards, or alert conditions even when logs are still sent successfully.

When adding features such as new permission grants, exports, or credentials, define the corresponding events before considering the feature complete. When removing an event, evaluate dependent investigation use cases and evidence obligations.

Acceptance should include log consumers: operations, security, business owners, and scoped data governance teams. A technically valid schema that fails to explain real operations has not met its goal.

Common specification pitfalls:

- **"Log every request/response for completeness."** Increases data leakage and cost without necessarily creating meaningful evidence.
- **"Having stdout means having an audit."** Lacks durability, access control, retention, or commit binding guarantees.
- **"Only ERROR-level logs are security events."** Misses successful privileged actions and turns operational errors into noise.
- **"Internal accounts do not need logging."** Creates blind spots for high privileges and automated workloads.
- **"Once sent, the buffer can be cleared."** Fails to define required acknowledgments and durability points.
- **"Hashing or encryption makes logs tamper-proof."** Ignores omissions, compromised sources, and key/policy management permissions.
- **"Keep forever for investigations."** Fails to manage risks of the log store itself and its copies.
- **"A green dashboard proves no logs are lost."** Fails to measure sources, gaps, parsers, detection, and alert paths.

A sound security logging requirement clearly specifies the evidence to produce, trust boundaries, permitted data levels, and per-stage guarantees. Only when the catalog is tied to business state, failure behavior, and end-to-end testing from source to consumer do logs become verifiable detection and investigation capabilities.
