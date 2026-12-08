# Activity Auditing

In a DSL (Domain-Specific Language) system, users can declare configurations, create workflows, modify data, call APIs, or trigger actions affecting business operations. When the system runs in production, organizations need to know **who did what, when, to which object, with what outcome, and through which path**. Activity auditing is the mechanism for recording, protecting, and querying those significant actions.

Activity auditing differs from debugging logs. Technical logs help developers trace bugs in a single run; an audit trail must provide structure, provenance, integrity, and retention suited to accountability, incident investigation, internal controls, and compliance requirements. A secure DSL should model which actions must be audited, what information is captured, which sensitive data must be redacted, who can read audit records, and how records are protected from unauthorized alteration or deletion.

## 1. What Is Activity Auditing?

Activity auditing is the systematic recording of significant actions performed by users, services, workflows, or automated components. An audit record typically describes the actor, action, target, timestamp, request origin, outcome, and relevant context.

Example of an administrator modifying a user's permissions:

~~~json
{
  "eventType": "AccessPolicyChanged",
  "actor": {
    "type": "user",
    "id": "usr-104"
  },
  "target": {
    "type": "role",
    "id": "billing-operator"
  },
  "action": "update",
  "occurredAt": "2026-11-15T04:00:00Z",
  "outcome": "success",
  "requestId": "req-81d2"
}
~~~

This record shows who modified the role, what action occurred, when, and the outcome. A complete audit system may also record filtered before/after state, change rationale, authentication source, and correlation IDs.

### 1.1. Goals

Activity auditing typically serves these goals:

- Tracing changes to data, configuration, and access permissions.
- Investigating anomalous actions or security incidents.
- Proving approval workflows and actor accountability.
- Supporting compliance checks, internal controls, and external audits.
- Detecting policy-violating actions or abnormal access.
- Recovering context when explaining a change.
- Measuring how systems and users operate.

### 1.2. Audit Records vs. Application Logs

Application logs can contain debug details, stack traces, timings, and internal state. Audit records must focus on events meaningful for accountability and governance.

| Characteristic | Application log | Audit record |
|---|---|---|
| Primary purpose | Debugging and operations | Accountability and investigation |
| Structure | May be free-form text | Schema with defined fields |
| Actor/target | May be absent | Typically core elements |
| Integrity | Per log policy | Requires tamper/deletion controls |
| Access | Developers/operators | Per approved permissions and purpose |
| Retention | Per operational need | Per policy, legal, and risk requirements |
| Content | May contain rich technical detail | Records only necessary data |

Never treat every log line as an audit record. A log line can rotate away or lack actor/target metadata, whereas an audit trail must support querying and provenance verification.

### 1.3. Auditing Is Not Employee Surveillance

Auditing records activities significant to the system and business. Data collection must have explicit purpose, scope, and access controls; never log every user interaction or personal detail merely because it is technically possible.

## 2. Scope of Activities to Audit

Not every event carries equal importance. A DSL or platform can categorize actions by domain and risk.

Categories commonly requiring auditing:

| Category | Examples |
|---|---|
| Authentication | Sign-in, sign-out, MFA challenge, token revocation |
| Authorization | Role changes, permission grant/revoke, policy edits |
| Data access | Reading sensitive data, exports, bulk downloads |
| Data mutation | Creating, updating, deleting, restoring records |
| Configuration | Changing endpoints, profiles, feature flags, or secret references |
| Workflow | Starting, approving, rejecting, canceling, or retrying workflows |
| API administration | Creating keys, rotating credentials, changing quotas |
| DSL authoring | Modifying grammars, policies, schemas, or production rules |
| Deployment | Publishing versions, promoting, rolling back |
| Administrative actions | Creating tenants, changing owners, locking accounts |

### 2.1. Risk-Based Auditing

Events can be classified by severity:

- Critical: administrative privilege changes, mass data deletion, security policy edits.
- High: exporting sensitive data, production deployments, authentication config changes.
- Medium: modifying key business data, workflow approvals.
- Low: changing personal preferences or operations without critical impact.

Severity helps prioritize storage, alerting, and review. Never omit auditing for a mandatory action simply because it was assigned a low tier.

### 2.2. Successful and Failed Actions

Auditing must consider both successful and failed actions. A denied access attempt can be crucial in security investigations; a failed modification explains why a user could not complete a business step.

### 2.3. Read Access

Reading sensitive data may require auditing, especially for financial records, personal data, or administrative secrets. However, recording every read at massive scale can generate huge volumes. Clearly define which resources and operations must be logged.

### 2.4. Bulk Operations

An export or update spanning thousands of records should emit an aggregate audit event with scope, count, filter, or job ID. Creating a separate record per row is unnecessary if doing so overloads the system, provided detailed traceability remains possible per policy.

## 3. Audit Event Model

An audit event needs a stable schema and sufficient fields for querying. Start with a structure such as:

~~~text
AuditEvent
├── id
├── eventType
├── occurredAt
├── recordedAt
├── actor
├── action
├── target
├── outcome
├── source
├── context
├── correlation
└── details
~~~

### 3.1. Event ID

A unique ID allows referencing records in reports, support cases, or incidents. IDs must remain stable as records traverse the storage pipeline.

### 3.2. Event Type

Event type describes the event category, such as `UserRoleGranted`, `ConfigurationPublished`, or `SensitiveRecordViewed`. Use stable domain names and avoid generic event names like `Update` or `Activity`.

### 3.3. Occurred Time vs. Recorded Time

`occurredAt` is when the action actually happened at the emitting source. `recordedAt` is when the audit system received and stored the record. Separating the two timestamps helps reveal latency, delayed messages, or unsynchronized producer clocks.

### 3.4. Actor

The actor is the subject performing the action. An actor can be a user, service account, workflow engine, scheduled job, or system process.

An actor record may contain:

- Actor type.
- Stable ID.
- Display name at event time if needed.
- Tenant or organization.
- Authentication method.
- Delegation/impersonation context if applicable.

Never store display names alone, as names can change or collide. A stable ID is essential for historical queries.

### 3.5. Action

Action describes the operation, such as `create`, `update`, `delete`, `approve`, `deny`, `export`, `execute`, `publish`, or `revoke`. Standardize the action vocabulary so reports do not need to reconcile multiple synonymous spellings.

### 3.6. Target

The target is the affected object: user, role, order, policy, workflow, configuration, or other resource. Records should store target type and identifier; a display name snapshot can be kept for lookups after resource deletion.

### 3.7. Outcome

Outcome indicates `success`, `denied`, `failed`, `partially_completed`, or `pending`. Distinguish actions denied prior to execution from actions that started and failed midway.

### 3.8. Source and Context

Source can be API, UI, CLI, scheduled task, integration, or workflow. Context may contain request ID, session ID, IP address, client ID, trace ID, and application version—store only fields with a clear purpose.

## 4. Actors, Delegation, and Identity

An operation may be performed on behalf of someone else or automated by a service.

### 4.1. Human Actors

A human actor is an authenticated user. Audit records must link to a stable identity and tenant context.

### 4.2. Service Actors

Service accounts or workload identities perform background actions. Records should identify the service and version or deployment identity if investigations must trace which code path executed.

### 4.3. Delegation and Impersonation

An administrator may act on behalf of a user, or a support system may impersonate an account for diagnostics. Audits must distinguish:

- Initiating actor: who started the action.
- Effective actor: the identity used to execute.
- Subject: the person or resource targeted.
- Delegation reason: justification or ticket authorizing delegation.

Never record impersonated actions as if the impersonated user acted independently. Obscuring the initiating actor weakens investigative capability.

### 4.4. Anonymous and Unauthenticated Activity

Unauthenticated requests may still require auditing, such as repeated failed logins or blocked requests. When no actor ID exists, records can use an anonymous principal plus filtered request source details.

### 4.5. Identity Snapshots

If a user is deleted or renamed, the ID must remain queryable. Display name snapshots can be stored, yet must be treated as supplemental metadata rather than primary keys.

## 5. Before/After State and Data Changes

For update operations, audits can record which fields changed and their before/after values.

Example:

~~~json
{
  "eventType": "CustomerAddressChanged",
  "target": {
    "type": "customer",
    "id": "cus-204"
  },
  "changes": [
    {
      "field": "deliveryAddress.city",
      "before": "Da Nang",
      "after": "Ho Chi Minh City"
    }
  ]
}
~~~

### 5.1. Field-Level Auditing

Field-level auditing is useful when exact changes must be known. You can log only audit-permitted fields rather than serializing the entire object.

### 5.2. Snapshots vs. Diffs

Snapshots capture full state at a point in time; diffs record changed fields. Diffs are more compact yet require schema/versioning to interpret. Snapshots aid restoration yet easily retain excessive data.

### 5.3. Sensitive Fields

Passwords, access tokens, private keys, secrets, and sensitive payment details must never be written verbatim into audits. For personal data, policies must specify whether to record, mask, hash, or log only change occurrence.

### 5.4. Redaction

Redaction should occur before records leave a trust boundary. If sensitive data is logged to intermediate stores and masked only in the UI, raw copies can still leak from log systems.

### 5.5. Deleted Resources

When a target is deleted, the audit record must retain enough identification and context to understand what was affected. Resource type, ID, owner, or name snapshot can be preserved per retention policy without keeping unnecessary full payloads.

## 6. Declaring Audit Policies in a DSL

A security-aware DSL can allow declaring audit policies by resource and operation.

Illustrative syntax:

~~~text
audit policy CustomerData {
    on Customer.create
    on Customer.update
        capture changedFields
    on Customer.delete
        capture targetIdentity
    on Customer.read
        when classification >= CONFIDENTIAL
    exclude fields [password, accessToken, secret]
    retention 365d
}
~~~

### 6.1. Audit Policies

Policies specify which events to record, detail level, trigger conditions, and retention class. Policies can attach to resources, operations, services, or domains.

### 6.2. Capture Modes

Common modes:

- Metadata only: actor, action, target, time, outcome.
- Changed fields: record only modified fields.
- Redacted snapshot: snapshot with sensitive data stripped.
- Reference only: record IDs of related artifacts or transactions.
- Aggregate summary: summary counts for bulk operations.

### 6.3. Conditional Auditing

Auditing can be conditioned on classification, tenant, outcome, or risk level. Conditions must have deterministic semantics and never let clients disable mandatory auditing.

### 6.4. Inherited Policies

Policies may inherit from parent domains or resources. Specify whether child policies can widen, narrow, or only escalate audit levels. For security-critical audits, child policies must not silently weaken parent requirements.

### 6.5. Explicit Exclusions

Exclusions must be reviewed and justified. Field exclusion lists must never be abused to evade recording mandatory actions.

## 7. Auditing APIs and DSL Operations

If a DSL defines APIs or business operations, audit metadata can be attached directly to operations.

Example:

~~~text
@audit(
    event = "OrderCancelled",
    capture = [actor, target, reason, outcome]
)
operation cancelOrder(orderId: OrderId, reason: String) {
    authorize "orders.cancel"
    execute cancel(orderId, reason)
}
~~~

### 7.1. Auditing at Boundaries

Auditing at the API boundary captures request, principal, and initial outcome. However, if business logic executes asynchronously, emit additional events for the final execution outcome.

### 7.2. Accepted Does Not Mean Completed

An API returning `202 Accepted` only confirms work was queued. Audits must distinguish `request accepted` from `job completed` or `failed`.

### 7.3. Internal Operations

Internal operations can mutate critical data without passing through public APIs. Auditing must sit at the domain/service layer or transaction boundary so alternate execution paths are not missed.

### 7.4. Bulk APIs

For bulk updates, records should capture operation ID, filter/scope, expected count, success count, failure count, and final outcome. If individual items are queryable, maintain correlation to item-level outcomes.

## 8. Auditing Workflows and Events

Workflows can span hours or days across multiple services and actors. Auditing must connect steps into a readable history.

Example:

~~~text
WorkflowStarted
    |
    v
ApprovalRequested
    |
    v
ApprovalGranted
    |
    v
PaymentCaptured
    |
    v
ShipmentCreated
    |
    v
WorkflowCompleted
~~~

### 8.1. Workflow Instance IDs

Each workflow run needs a unique ID. Business keys like `orderId` can link multiple workflow instances yet do not replace the workflow ID.

### 8.2. Step Auditing

Record step started, completed, failed, retried, skipped, or compensated. You need not audit every internal technical log inside a step; choose milestones with operational and business significance.

### 8.3. Human Approvals

Approval audits should record approver, timestamp, decision, rationale, policy/version, and approved subject. If content changes after approval, the previous approval may no longer be valid.

### 8.4. Event Correlation

Correlation IDs and causation IDs link commands, events, and workflow transitions. Audit records should retain these IDs to reconstruct causal chains.

### 8.5. Retries and Compensation

Technical retries should not look like brand-new business actions. However, attempt counts and per-attempt outcomes may be needed for investigation. Compensation is a new business action and requires its own audit record.

## 9. Integrity and Tamper Resistance of Audit Trails

An audit trail is trustworthy only if unauthorized modification or deletion can be detected.

### 9.1. Append-Only Storage

A common model permits only inserting records, denying updates and deletes to normal application accounts. Corrections are recorded as new entries linked to the original record.

### 9.2. Hash Chaining

Each record can include a hash of the previous record:

~~~text
H0 = hash(record0)
H1 = hash(record1 || H0)
H2 = hash(record2 || H1)
...
~~~

If an old record is altered, subsequent hashes fail to match. Hash chains require independently protected anchors or checkpoints so an attacker cannot rewrite the entire chain.

### 9.3. Digital Signatures

Records or batches can be signed using protected keys. Verification keys must be managed so auditors can verify signatures later. Maintain key rotation and record key versions.

### 9.4. WORM Storage

Write Once Read Many storage prevents edits or deletions during the configured retention period. This fits critical audits, though storage administration and backup permissions must still be controlled.

### 9.5. Trusted Timestamps

Producer timestamps can be inaccurate or forged. Record both `occurredAt` and `recordedAt` at the receiver, synchronize clocks, and use a timestamping service when stronger evidentiary assurance is needed.

### 9.6. Tamper Detection

Periodically verify hashes, signatures, sequences, and record counts. If gaps or mismatches appear, raise security alerts and preserve forensic evidence.

## 10. Transactions and Audit Delivery Guarantees

A critical risk is a business action succeeding without writing its audit record, or an audit record persisting while the business transaction rolls back.

### 10.1. Atomic Audit Writes

If audit records and business updates share a database, write them within the same transaction. When the transaction commits, both persist; on rollback, both abort.

### 10.2. Transactional Outbox

If audits go to a separate system, an outbox table stores the audit event inside the business transaction. A dispatcher forwards records to the audit service. Consumers must deduplicate because delivery may repeat.

### 10.3. Fail-Open vs. Fail-Closed

When the audit backend is unavailable, the system needs clear policy:

- Fail-closed: reject critical actions if auditing cannot be recorded.
- Fail-open: permit actions while writing to durable buffers or fallback queues.
- Degraded mode: allow only low-risk operations and alert operations.

There is no universal choice for all actions. Decisions must reflect risk and business requirements.

### 10.4. Durable Buffering

In-memory buffers lose data on process crash. Intermediate queues require persistence, retries, monitoring, and capacity caps. When full, behavior must be deterministic rather than silently dropping records.

### 10.5. Audit Write Failures

Never merely log an audit failure into the same failing backend and consider it handled. Maintain independent metrics/alerts and recovery procedures for missed records if permitted by policy.

## 11. Querying and Searching Audits

Auditing is effective when authorized users can locate exact records without scanning the entire repository.

Common filters:

- Time range.
- Actor ID or actor type.
- Action/event type.
- Target type and target ID.
- Tenant or organization.
- Outcome.
- Request, trace, or correlation ID.
- Source system.
- Classification or severity.

### 11.1. Query by Actor

For example, finding all actions by an administrator during a window to investigate privilege changes.

### 11.2. Query by Target

Inspecting a resource's history reveals who edited, deleted, restored, or altered its access permissions.

### 11.3. Query by Correlation

When one request triggers many events and workflow steps, correlation IDs retrieve the entire related chain.

### 11.4. Indexing

Indexing timestamp, tenant, actor, target, and event type speeds queries. Avoid indexing arbitrary payload fields, which increases cost and risks exposing sensitive data in indexes.

### 11.5. Pagination

Audit queries can return massive datasets. Use cursors or stable pagination, cap page sizes, and define a total ordering such as `(recordedAt, eventId)`.

### 11.6. Exports

Exporting audit data must itself be audited. Export records should capture requester, filter, scope, count, format, timestamp, and destination. Export privileges are typically more sensitive than single-record read access.

## 12. Audit Read Access Control

Audit data can contain personal data, administrative actions, and internal system details. Not everyone should view every record.

### 12.1. Role-Based Access

Define roles such as `audit-reader`, `security-investigator`, and `audit-admin` with distinct privileges. An `audit-reader` can query without managing retention; an `audit-admin` can configure the system without necessarily reading sensitive payloads.

### 12.2. Per-Tenant Scope

Tenant users may view audits belonging only to their tenant. Platform administrators may hold broader visibility, subject to justification and dedicated auditing.

### 12.3. Separation of Duties

Someone authorized to configure auditing must not simultaneously be able to erase their own tracks. Separate duties across application admins, audit operators, and storage administrators to reduce conflicts of interest.

### 12.4. Break-Glass Access

In emergencies, temporary access can be granted with justification, expiration, and approval. Break-glass usage must be audited through an independent or strongly protected channel.

### 12.5. Auditing the Audit System

Reading, exporting, changing retention, editing access policies, and altering integrity settings on the audit store must all be audited. Otherwise investigators cannot tell who accessed or tampered with the evidence system.

## 13. Privacy and Data Minimization

Audits can become toxic data stores if they capture every request body or snapshot.

### 13.1. Purpose Limitation

Every recorded field must serve a specific purpose such as traceability, security investigation, or compliance. Never collect unnecessary information.

### 13.2. Data Minimization

Prefer IDs, field names, outcomes, and metadata. Store before/after values only when explicitly required. Never copy entire request bodies into audits by default.

### 13.3. Pseudonymization

Identities can be replaced with tokens or pseudonymous IDs in certain reports. Re-identification mappings must be protected and restricted to authorized personnel.

### 13.4. Redaction and Masking

Partially mask values like emails or account numbers when readers need only recognition. For secrets, tokens, and passwords, remove values completely rather than partial masking.

### 13.5. Retention and Deletion

Audit retention must align with purpose, law, and organizational policy. Upon expiration, securely delete or archive data. For personal data, balance audit retention obligations with applicable erasure/processing-restriction rights.

### 13.6. Data Residency

Audit records may be subject to geographic residency rules. Pipelines forwarding data to analytics or backups must respect those boundaries.

## 14. Retention, Archiving, and Lifecycle

Not every audit record needs to be stored forever.

A lifecycle may include:

~~~text
Hot storage
    |
    | after active query window
    v
Warm storage
    |
    | after retention threshold
    v
Immutable archive
    |
    | legal/policy expiry
    v
Secure deletion
~~~

### 14.1. Hot Storage

Recent data is queried frequently and requires indexes and low latency.

### 14.2. Warm Storage

Less frequently queried data moves to lower-cost storage while remaining searchable.

### 14.3. Archiving

Archives can use immutable storage, compression, and catalog metadata for long-term audits.

### 14.4. Retention Classes

Assign retention by event category or classification. Do not apply a single duration to all event types when requirements differ.

### 14.5. Legal Holds

During investigations or disputes, a set of records may need preservation past normal retention. Legal holds require an owner, scope, start/end times, and a dedicated audit trail.

### 14.6. Secure Deletion

At expiry, data must be deleted per policy across primary storage, replicas, and backups as technically feasible. Retain deletion evidence if required by compliance audits.

## 15. Alerting and Anomaly Detection

Audit records can feed security analytics and alerting.

Example rule:

~~~text
alert ExcessiveDeniedAccess {
    when count(
        AccessDenied
        by actor.id
        within 5m
    ) > 20
    severity HIGH
}
~~~

### 15.1. Rule-Based Detection

Detect spikes in failed logins, abnormal exports, off-hours admin privilege changes, or repeated access to unrelated resources.

### 15.2. Baselines and Anomaly Detection

The system can compare current behavior against baselines per actor, tenant, or service. Findings should be treated as investigative signals rather than conclusive proof of malice.

### 15.3. Alert Fatigue

If every change fires an alert, operators will ignore them. Distinguish audit records (stored comprehensively per policy) from alerts (triggered only when action is needed).

### 15.4. Cross-Source Correlation

Correlating API, identity provider, database, cloud control plane, and workflow audits reveals suspicious action chains. Synchronize timestamps and normalize identities.

## 16. Auditing in Distributed Systems

A single action can traverse gateway, services, workflow engine, message broker, and database. Each component may emit its own records.

### 16.1. Correlation IDs and Trace IDs

Correlation IDs link business events; trace IDs link technical spans. Propagate both across service boundaries, yet never substitute them for actor or target identity.

### 16.2. Duplicate and Out-of-Order Records

Message delivery can duplicate or arrive late. Audit ingestion must deduplicate by event ID where appropriate and preserve `occurredAt`/`recordedAt` to distinguish ordering.

### 16.3. Clock Skew

Node clocks can drift. Do not rely solely on producer timestamps to establish causal order. Sequence numbers or causal metadata may be needed.

### 16.4. Partial Failures

A service can commit a change yet fail to publish the audit event. Transactional outbox or CDC helps close this gap.

### 16.5. Centralized Audit Services

A centralized audit service unifies schemas, retention, access controls, and querying. However, it becomes a critical dependency requiring capacity planning, failover, and buffering.

### 16.6. Tamper Boundaries

If every service has read/write/delete access to the entire audit store, centralized storage is insufficiently protected. Use append-only ingestion identities and separate storage administration privileges.

## 17. Auditing Configuration Changes and DSL Source

A DSL can govern security policies, workflows, API schemas, or production configurations. Modifying DSL source can have major impact even without direct CRUD operations.

### 17.1. Versions and Source Revisions

Audit events on DSL publishing must record version, commit/source revision, author, reviewer, and artifact digest. This links runtime behavior to the exact deployed language definition.

### 17.2. Policy Changes

Authorization policy changes must store policy ID, version, diff or signed artifact reference, approver, and effective time.

### 17.3. Configuration Promotion

When a profile promotes from staging to production, audits must record artifact/config digest, target environment, actor, and approval record.

### 17.4. Rollbacks

A rollback is a new action, not an erasure of prior release history. Audits must record rolled-back version, restored version, rationale, and outcome.

### 17.5. DSL Executions

If a DSL executes scripts or workflows, record execution ID, definition version, initiating actor, filtered input references, outcome, and major side effects.

## 18. Schema and Storage Design

Audit schemas must be extensible yet retain standard fields for querying.

### 18.1. Common Envelopes

A common envelope can include event ID, event type, schema version, `occurredAt`, `recordedAt`, actor, target, action, outcome, and context.

### 18.2. Domain-Specific Details

Event-specific details like changed fields, workflow steps, or policy diffs can live in a typed payload per event type. Avoid turning the entire record into an unschematized blob, which hinders search and governance.

### 18.3. Schema Versioning

When adding fields or changing semantics, version the schema. Consumers and query tools must handle older versions throughout the retention window.

### 18.4. Indexing Strategy

Prioritize indexing frequently queried fields like tenant, timestamp, actor, target, and event type. Large payloads can be stored separately and referenced by ID.

### 18.5. Partitioning

Partition by time or tenant to support retention and queries. Partitioning strategies must prevent one large tenant from skewing load and preserve integrity chains if hash chaining is used.

### 18.6. Data Normalization

Actors and targets can be stored by ID with snapshot metadata. Avoid joins relying on current mutable data if resource names or states can change after the event.

## 19. APIs for Reading and Managing Audits

Audit services typically expose APIs for querying, exporting, and managing policies.

Example API reference:

~~~http
GET /v1/audit-events?actorId=usr-104&from=2026-11-01T00:00:00Z
GET /v1/audit-events/{eventId}
POST /v1/audit-exports
GET /v1/audit-exports/{exportId}
~~~

### 19.1. Query APIs

Query APIs need typed filters, time bounds, pagination, and authorization. Do not allow clients to query arbitrary payload paths if doing so leaks data.

### 19.2. Export Jobs

Large exports should run asynchronously. The API returns a job ID, status, record count, and expiring download link. Both export creation and download must be audited.

### 19.3. Policy Management

Changing audit policies, retention, or redaction rules requires dedicated permissions and audit records. Two-person approval can be required for critical policies.

### 19.4. Integrity Verification APIs

Auditors can request verification of hash chains or signatures over a record range. Results must include scope, timestamp, algorithm, and verification status.

## 20. Securing the Audit Pipeline

The audit pipeline must be protected as a security-critical component.

Common controls:

- Authenticate producers and validate schemas.
- Use TLS in transit.
- Encrypt storage and backups.
- Append-only ingestion.
- Separate write, read, config, and delete privileges.
- Manage signing keys in HSMs or key managers.
- Control exports and downloads.
- Rate-limit to prevent flooding.
- Monitor ingestion lag and record loss.
- Back up and test restore capability.
- Audit all changes to the audit system itself.

### 20.1. Producer Spoofing

Never trust client-submitted actor/source IDs. Derive identity from authenticated context or verify via signatures/service identities.

### 20.2. Log Injection

User values may contain newlines or control characters. Structured serialization and escaping prevent record forgery on display or export.

### 20.3. Resource Exhaustion

Attackers may generate huge event volumes or massive payloads. Enforce size limits, quotas, sampling only for optional telemetry, and dedicated protection for mandatory audits.

### 20.4. Storage Administrator Risks

Storage administrators may hold high privileges. Immutable storage, key separation, independent checkpoints, and external verification reduce the risk of one person erasing tracks undetected.

## 21. Testing and Verifying Auditing

Audit functionality must be tested for coverage, correctness, integrity, and failure handling.

Key test cases:

1. Mandatory actions emit the proper audit event.
2. Actor, target, action, and outcome are populated accurately.
3. Failed/denied operations are recorded per policy.
4. Sensitive fields are redacted prior to persistence.
5. Events carry accurate correlation/request IDs.
6. Duplicate delivery does not create duplicate logical records.
7. Outbox recovers after process crash.
8. Unavailable audit backend triggers the right fail policy.
9. Append-only permissions block unauthorized updates/deletes.
10. Hash chain/signature verification detects record tampering.
11. Query authorization enforces tenant and role boundaries.
12. Exports are audited and properly scoped.
13. Retention and legal holds work properly.
14. Old schema versions remain queryable.
15. Clock skew and late events preserve timing metadata.
16. Audits of audit administration itself are recorded.
17. Bulk operations produce appropriate summaries and item traces.
18. Backups/restores do not break integrity metadata.

### 21.1. Coverage Tests

For every operation marked auditable, tests must prove both success paths and key failure paths emit records per policy.

### 21.2. Redaction Tests

Use sentinel values such as fake passwords or tokens and verify they never appear in audit records, logs, exports, or diagnostics.

### 21.3. Failure Injection

Simulate audit store disconnects, full queues, dispatcher crashes, and unavailable signing services. Verify fail-open/fail-closed behavior per action class.

### 21.4. Integrity Tests

Modify one byte in a fixture or delete one record to confirm the verifier detects hash mismatches or sequence gaps.

## 22. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating application logs as audit trails | Missing actor, target, schema, and integrity | Use structured audit events |
| Omitting failed/denied actions | Misses attack signals and process errors | Audit all outcomes per policy |
| Storing display names only | Unable to trace identity after rename | Store stable actor IDs |
| Logging full request bodies | Accumulates secrets and personal data | Data minimization and redaction |
| Allowing record updates/deletes | History can be altered undetected | Append-only, signatures, or WORM |
| Writing audits post-commit without outbox | Business changes may lack audits | Atomic writes or transactional outbox |
| Missing correlation | Hard to link distributed steps | Propagate correlation/trace metadata |
| Not auditing exports/reads of sensitive data | Unknown who viewed or extracted data | Audit access per classification |
| Same person managing and deleting audits | Conflict of interest | Separation of duties and immutable archives |
| No retention policy | Kept too long or deleted too soon | Retention classes and legal holds |
| Alerting on every event | Alert fatigue | Separate audit completeness from alert policies |
| Not auditing audit policy changes | Attackers can disable auditing | Audit-of-audit and approvals |

## 23. Activity Auditing Design Principles for a DSL

When building an audit model and runtime, apply these principles:

1. **Identify critical actions.** Classify by resource, operation, and risk.
2. **Use structured schemas.** Actor, action, target, time, outcome, and correlation must have explicit fields.
3. **Distinguish actor and subject.** Preserve initiating identity during delegation or impersonation.
4. **Record both successes and failures.** Cover denied, failed, partial, and completed per policy.
5. **Minimize sensitive data.** Redact before persistence and export.
6. **Ensure integrity.** Append-only, hash chains, signatures, or immutable storage matched to risk.
7. **Bind audits to transactions.** Use atomic writes or outbox/inbox to prevent gaps.
8. **Govern read and export permissions.** Enforce tenant scoping, separation of duties, and audit-of-audit.
9. **Define retention.** Include hot/warm/archive tiers, legal holds, and secure deletion.
10. **Support controlled querying.** Index by actor, target, timestamp, type, and correlation.
11. **Monitor the audit system.** Track ingestion lag, failures, integrity, and storage capacity.
12. **Test failure paths.** Do not test only happy paths.
13. **Link to DSL versions.** Record source revision, policy version, and artifact digest on publish or execution.
14. **Separate audit records from alerts.** Record comprehensively per policy while alerting only when action is needed.
15. **Audit changes to the audit system itself.** Policies, retention, access, and key configurations must all be audited.

## 24. Conclusion

Activity auditing systematically records significant actions by users, services, and workflows. A trustworthy audit record identifies actor, action, target, timestamp, source, and outcome; for data mutations, it can capture filtered field-level diffs. Audit trails must be protected against unauthorized edits or deletions, bound to transactions, and governed by explicit access controls and retention.

In a DSL ecosystem, audit policies can be declared alongside resources and operations, telling the compiler and runtime which actions to record, which capture modes are allowed, and which data requires redaction. For workflows and distributed systems, correlation, outbox patterns, idempotency, and schema versioning link records into an explainable history.

When auditing is designed as part of the contract and security architecture, organizations can investigate incidents, prove changes, detect anomalous behavior, and satisfy governance controls without over-collecting data.
