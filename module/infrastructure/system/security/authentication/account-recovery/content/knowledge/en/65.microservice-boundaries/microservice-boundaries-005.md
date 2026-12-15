# Audit service responsibility

## 1. What is the audit service responsible for?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, recovery flows allow users to regain access when they lose a password, MFA, passkey, or authentication device. Every critical decision must leave a trail: which request was opened, which evidence was evaluated, which policy permitted the credential change, which token was consumed, and what state session revocation has reached.

The audit service is responsible for ingesting, preserving, and providing reconcilable trails of those actions. It must help investigations answer: who or which component performed the action, what target was affected, what the outcome was, under which policy, and where the event originated. To achieve this, the audit service needs origin verification, deduplication, data protection, gap detection, and query access control.

The audit service does not implicitly hold authority to verify identity, issue recovery tokens, or change credentials. A `recovery.completed` event is also not a command for the audit service to reset a password. This is an essential boundary: the component storing evidence must not simultaneously become a bypass path to seize account control.

This lesson focuses on responsibility boundaries between auditing and recovery microservices. After this lesson, learners can assign event ownership, design audit contracts, handle duplicate deliveries or outages, and explain the limits of immutability in a distributed system.

## 2. Distinguishing audit records, domain events, and application logs

A single recovery operation can produce all three data types, but their purposes and protection requirements differ.

| Data type | Core question | Example | Common requirements |
| --- | --- | --- | --- |
| Domain event | What happened in the business domain? | Credential was replaced | Business contract, integration use, safe duplicate handling |
| Audit record | Who did what, to whom, with what outcome and basis? | MFA reset request approved under policy version 8 | Authenticated producer, traceability, retention, read control, and integrity |
| Application log | How is the software behaving? | Repository timeout, broker disconnected | Diagnostics, correlation ID, log levels, sensitive data filtering |
| Metric | What trend is the system exhibiting? | Audit ingest failure rate | Time-series aggregation, cardinality-controlled labels |
| Trace | Which components did a request traverse? | Recovery → risk → credential | Causal relationships and latency, may be sampled |

A domain event can serve as the source for generating an audit record if it contains sufficient context and is properly protected. However, a business event name alone does not guarantee that actor, tenant, policy, and outcome are complete. Application logs or traces may be sampled, expire early, or exist only on one instance, so they cannot serve as a default substitute for mandatory audits.

Conversely, the audit service does not need to copy every debug line or entire business payloads. Storing more increases leak surface and investigation cost. The goal is to retain sufficient meaningful evidence with an intentionally designed field allowlist.

## 3. Dividing decision authority and recording responsibility

Boundaries should follow where decisions and source data are owned, rather than dumping everything security-related into the audit service.

| Component | Owned responsibility | Data or events provided to audit |
| --- | --- | --- |
| Recovery service | Request lifecycle, account and purpose binding, recovery orchestration | Request opened, canceled, expired, approved, or completed |
| Identity verification service | Evaluating evidence per verification contract | Verification outcome, method code, assurance level, and policy version |
| Risk service | Computing and evaluating risk signals | Decision ID, outcome, minimized reason codes |
| Credential service | Changing passwords, disabling MFA, registering new credentials | Credential change outcome, version, or operation ID |
| Session service | Revoking or restricting sessions per policy | Revocation request received, completed, or failed |
| Audit service | Envelope validation, durable storage, deduplication, controlled query and export | Ingested audit records, access trails, and gap reports |
| Detection/SIEM | Analyzing event sequences to detect suspicious behavior | Alerts linked to source events |
| Support/admin service | Executing authorized support actions | Operator, approver, ticket reference, and actual action |

The audit service can supply data to risk or detection, without thereby owning recovery authorization policy. If a decision depends on audit history, the system must define requirements for data freshness and completeness. A lagged projection must not be treated as authoritative proof that "no risky action has occurred."

Similarly, recording a support event stating that an agent was authorized does not replace authorization checks at the point of execution. Auditing records the basis and outcome provided by authoritative sources; permissions must be enforced before the action.

## 4. Capabilities the audit service should provide

### 4.1. Ingesting events from authenticated origins

Producers must be authenticated via workload identity or an equivalent mechanism. The service must not trust a `producer_id` field inside JSON merely because the sender filled it in. Actual identity from the connection, workload token, broker, or gateway must be checked against a producer registry.

The registry can specify which producer may emit which event types, for which tenant scopes, and which schema versions. For example, the credential service may publish credential change outcomes, yet must not claim the role of authoritative decision source for document verification if it does not own that domain.

Schema validation only proves payload shape. A compromised producer can still emit false events within its permitted scope. Limiting producer privileges, cross-checking multiple sources, and monitoring anomalous behavior remain necessary.

### 4.2. Preserving records and provenance

Audit records should retain original event IDs, authenticated producer identity, producer occurrence time, audit ingestion time, and schema metadata. If audit adds derived fields, they must be clearly distinguished from producer-declared fields.

Producers must not be allowed to overwrite accepted events. When an error is discovered, append a correction record referencing the original record, actor, and reason. This preserves what occurred rather than silently rewriting history.

### 4.3. Providing access-controlled search

Support staff may only need to view recovery status and processing milestones. Investigators may be granted permission to see decision IDs or privileged action sequences. Read access must be segregated by tenant, role, job purpose, and field sensitivity.

The tenant in a query must come from an authorized context, not solely from a user-supplied query parameter. Every export or privileged access must itself be audited, volume-limited, and monitored to prevent turning the audit store into a bulk data harvesting source.

### 4.4. Reporting pipeline health

The audit service must surface how completely the system is receiving events: backlog, lag, schema failures, silent producers, quarantined events, and sequence gaps. Absence of error alerts does not mean the audit pipeline is healthy.

A component that merely accepts HTTP and writes to console logs does not provide reliable audit capability. It requires explicit definitions of durable acknowledgment timing, crash recovery, and investigation of events that have not yet entered the queryable store.

## 5. Designing the audit event contract

A minimal contract must support identification, binding, and reconciliation. The example below represents an event emitted by the recovery service after its local completion transaction succeeds; values only illustrate structure.

```json
{
  "event_id": "8f25b1a1-245d-4f6c-bf9e-8f404d2c41d4",
  "event_type": "recovery.completed",
  "schema_version": 1,
  "producer_id": "account-recovery",
  "tenant_ref": "tenant_2f8",
  "request_ref": "rr_7b2",
  "subject_ref": "subject_91a",
  "source_sequence": 12,
  "occurred_at": "2026-11-24T09:12:13.420Z",
  "correlation_id": "corr_6f1",
  "causation_event_id": "c82792af-9f12-4e21-b940-f3dde731664b",
  "actor": {
    "kind": "END_USER",
    "actor_ref": "actor_b10",
    "authentication_context_ref": "authctx_31"
  },
  "action": "PASSWORD_RESET",
  "outcome": "SUCCEEDED",
  "decision": {
    "decision_ref": "decision_22",
    "policy_version": "recovery-policy-8",
    "reason_code": "RECOVERY_REQUIREMENTS_SATISFIED"
  },
  "effect": {
    "credential_operation_ref": "cop_17",
    "auth_version_after": 42,
    "session_revocation_state": "REQUESTED"
  }
}
```

Reference identifiers should be opaque IDs or minimized identifiers by design. Opaque IDs can still be sensitive data when linked to accounts; naming alone does not anonymize data.

`occurred_at` is when the source recorded the event per contract definition. If an event is constructed inside a transaction before commit and published afterward, do not represent that timestamp as the exact commit time unless the system actually measured it. Audit adds `received_at` for ingestion timing rather than replacing source time semantics.

`source_sequence` in the example increments monotonically per request at the producer and is allocated in the same transaction as the event. If a producer cannot guarantee that, drop the sequence promise or use another clearly defined mechanism. Per-request sequences do not establish global ordering across all services.

`session_revocation_state = REQUESTED` only states that the revocation request was recorded per contract; it does not prove all sessions are already invalidated. When the session service completes, it emits its own outcome event with the same operation reference or causal link.

### 5.1. Fields that should not appear

Do not include the following in regular audit payloads:

- Old or new passwords, raw recovery tokens, OTPs, recovery codes, and secret keys.
- Private keys, reusable credential material, or session cookies.
- Document scans, facial photos, verification videos, or full knowledge-based answers.
- Full request bodies, token-bearing URLs, or authorization headers.
- Anti-fraud algorithm details and signals that audit readers do not need to know.

Instead, use decision IDs, method types, assurance levels, or references to a separately access-controlled evidence store. If IP addresses or device details must be stored, define purpose, granularity, read permissions, and retention. Do not copy them automatically "just in case."

### 5.2. Schema evolution and event semantics

Adding an optional field differs from changing what `SUCCEEDED` means. Producers and consumers must agree on required fields, valid value sets, size limits, and how unsupported versions are handled.

Never silently change `recovery.completed` from "credential changed in local transaction" to "all effects across all services finished." When completion semantics change, use a version or event type that clearly expresses the new contract.

## 6. Recording actions in the same transaction as source data

### 6.1. Two common gaps

If the recovery service commits a change and then calls audit over HTTP, the process may crash in between. The account changed, yet no event was sent.

If it calls audit first and then commits, audit may store "password changed" while the business transaction rolls back. Synchronous HTTP calls do not turn two databases into a single transaction.

The common pattern is a transactional outbox. Business data and the event to publish are written to the same database within the same local transaction. A relay reads committed outbox rows and forwards them afterward.

```mermaid
flowchart LR
    R[Recovery service] --> T[Local transaction]
    T --> B[(Local request / token / credential)]
    T --> O[(Audit outbox)]
    O --> L[Relay]
    L --> Q[Broker or audit ingest]
    Q --> A[Audit service]
    A --> S[(Audit store)]
    S --> V[Authorized lookup]
```

The diagram represents only local data actually inside the recovery service's transaction. If credentials are owned by another service's database, do not draw an arrow and pretend it participates in the same transaction. In that case, each service records its own owned outcome, and the orchestration protocol must distinguish intermediate states.

### 6.2. Illustrative write path

The pseudocode below illustrates transaction boundaries, not a complete recovery implementation:

```text
completePasswordRecovery(command):
    validateCommandAndRequiredProofs(command)
    preparedPasswordHash = hashPassword(command.newPassword)

    begin local transaction
        lock account and recovery request in a fixed order
        recheck request purpose, expiry and final decision validity
        consume recovery token with a conditional update
        require exactly one token consumed

        apply credential change if owned by this database
        record session revocation intent / version as designed
        mark local recovery outcome

        event = buildAllowlistedAuditEventFromCommittedIntent()
        insert event into local audit_outbox
        require outbox insert succeeded
    commit local transaction

    return the outcome defined by the recovery contract
```

The function name building the event expresses the intent to commit; the relay publishes rows only after commit. Never emit a "completed" event externally from inside a transaction before knowing the commit result. If the outbox insert fails for a mandatory-audit action, roll back the business change rather than catching the exception and merely writing an application log.

Required event values must be validated before commit. An outbox guarantees a row exists; it does not guarantee the event has all fields, leaks no secrets, or is accepted by consumers. Schema contracts and allowlist checks at the source prevent accumulating uningestible events.

### 6.3. Do not overclaim "exactly once"

A relay may send successfully and crash before marking the row sent. On restart, it sends the same event again. Therefore, the delivery path typically has at-least-once semantics: events can duplicate, and consumers must tolerate that.

Each event gets an `event_id` assigned when writing to the outbox and preserved across retries. Never generate a new ID on each send attempt. Audit acknowledges successful ingest only after the record is durably persisted per contract; the relay marks completion only upon receiving an appropriate durable acknowledgment from the broker or audit endpoint.

If acknowledgment comes from a broker, it only proves the broker received it per the broker's durability configuration, not that the final audit store has ingested it. Outbox deletion, broker retention, and end-to-end reconciliation must rest on the actual guarantees chosen by the architecture.

## 7. How the audit service handles duplicates, out-of-order delivery, and malformed events

### 7.1. Deduplicating without overwriting history

A deduplication key can be `(authenticated_producer_id, event_id)`. The producer part comes from the authenticated source identity, not solely from JSON. A typical ingest transaction validates the envelope, inserts the audit record and dedup entry, commits, and only then acknowledges.

If the key already exists and the corresponding content matches, it may be a valid retry. If the same ID arrives with different content, the service must detect the conflict and quarantine or raise an investigable error. Never use upsert to replace an old payload with a new one.

A fingerprint over a canonicalized data representation can aid content comparison. Fingerprints only support comparison; unkeyed hashes do not prove producer trustworthiness or that data was not altered by a concurrently authorized writer. Canonicalization rules, included fields, and rule versioning must be defined so JSON key ordering differences are not treated as business changes.

### 7.2. Arrival order is not occurrence order

A completion event may arrive before an approval event due to retries, multiple partitions, or varying latencies. Audit can still store immutable source records, flag missing links, and update search projections when delayed events arrive.

Do not alter timestamps to force the story into order. Use request references, causation IDs, committed scoped sequences, and producer identities to reconstruct sequences. `received_at` helps investigate transport paths; it does not determine business ordering between two services with clock skew.

A sequence gap may indicate a lost event, or simply delayed arrival. Use sequences to conclude missing events only when you understand how the source assigns numbers, how long the waiting window is, and whether any event types are filtered out of the viewed stream.

### 7.3. Malformed events must have a handling path

Events with invalid schemas, excessive sizes, or unauthorized producers must not be silently dropped. Rejection or quarantine mechanisms, owner alerts, and controlled reprocessing workflows are needed. Never let a poison message retry endlessly and stall an entire partition.

Quarantine stores are also sensitive data. A payload rejected for containing a raw token can still leak that token if copied verbatim into a dead-letter queue or error log. Minimize data in error reports, tightly protect payloads needing investigation, and apply appropriately short retention.

## 8. When auditing is disrupted, what should the recovery flow do?

No blanket rule of "always bypass on audit failure" or "halt everything on audit failure" fits every action. You must define where minimal evidence must be durably stored before permitting a sensitive mutation, then design availability policy around that condition.

With an outbox, temporary unavailability of central audit differs from the source failing to record local evidence. In the first case, business data and events can still commit together within accepted backlog and outage bounds. In the second case, allowing credential changes to succeed breaks the established guarantee.

| Scenario | Conditions to consider | Behavior under a mandatory durable-audit policy |
| --- | --- | --- |
| Central audit temporarily down, local outbox still writable | Backlog and lag within operational limits | Can continue authorized actions, persist outbox, and monitor forwarding |
| Local outbox fails to write during password reset | No durable evidence in the same transaction | Roll back mutation; return unsuccessful outcome per contract |
| Outbox nearing capacity or lag exceeds policy threshold | Ability to sustain zero-loss guarantees | Apply backpressure or pause designated sensitive actions |
| Support staff replacing MFA via emergency process | Special privileges, approvals, and required evidence | Execute only when designed emergency process conditions are satisfied |
| Reading recovery request status | Content sensitivity and access-audit requirements | Apply access-specific policy rather than inferring from credential-change policy |
| Repeated invalid token submissions pre-authentication | Flood risk and data limits | Log security events via appropriate path, bound resources, and monitor dropped telemetry |

The table rows are a policy model for analysis. Real systems must lock down action groups, durability requirements, and halt conditions prior to deployment rather than silently falling back to best-effort on errors.

### 8.1. "Fail closed" requires exact scoping

For a credential change requiring mandatory audit, fail closed can mean refusing to commit unless minimal evidence is written in the source transaction. That does not require a synchronous round trip to the central audit store on every recovery.

If special policy requires central-store confirmation before executing an action, a multi-step protocol with pending states, operation IDs, timeouts, and unknown-outcome handling is required. Never emit `SUCCEEDED` just to ask permission for an action that has not happened yet.

When a client times out after commit, the state from the client's perspective may be unclear. The service must use operation IDs and stored outcomes for reconciliation instead of guessing that timeout means rollback and running another credential change.

### 8.2. Auditing failures of failed actions

Wrong token attempts or blocked requests may not create a successful business transaction. If failure events are written inside the transaction about to roll back, the audit record is lost too.

Rejected events need a separate write path or appropriate transaction with clear durability and resource policies. Pre-authentication, avoid storing full user-submitted values or generating large records for arbitrary payloads. Combine rate limits, size caps, allowed detail levels, and metrics on throttled events to reduce audit-path abuse.

## 9. What are the limits of immutability and integrity?

### 9.1. Append-only is a privilege and operational policy

A table without a `PUT` endpoint can still be modified directly by a DBA, migration, or over-privileged account. Protecting history requires separating append, query, retention admin, and infrastructure operation privileges; restricting update or delete roles; monitoring privileged operations; and maintaining copies or suitable storage mechanisms.

Encryption at rest protects data against certain unauthorized storage-device access. It does not stop an application holding decryption privileges from modifying records. TLS protects transport between endpoints; it does not prove that producer-sent content is truthful.

When higher investigative assurance is needed, producer signatures, signed manifests, hash chains, WORM retention for a window, or checkpoints outside the primary store's control can be used. Mechanism choice must fit the threat model and practical key management capability.

### 9.2. Hash chains do not make every record the truth

If each record includes the hash of the previous record, altering a record breaks verification against a known checkpoint. However, if an attacker can modify all data and every related checkpoint, they can recompute the chain. Detecting that requires independently protected checkpoints or signatures.

A valid signature proves the message binds to the signing key assuming the key is protected. It does not prove the user actually passed all verification steps if the key-holding producer was compromised or verification logic was flawed.

Store integrity and stream completeness also differ. A million intact records do not prove the million-and-first event was never dropped. Verifying completeness requires reconciling against outboxes, producer sequences, or authoritative source data.

### 9.3. Corrections and data retention

Keeping immutable history does not mean keeping all personal data indefinitely. Retention design must specify data categories, durations, purposes, access permissions, replicas, and controlled deletion procedures. Legal or investigative holds require dedicated, predefined workflows.

When corrections are needed, append a record identifying which fields are amended and referencing the original. When sensitive data reaches deletion expiry, design upfront for impacts on indexes, exports, backups, hash chains, and verifiability. Never use a hash chain as an excuse to silently retain data beyond policy.

## 10. Protecting tenants, actors, and audit read access

### 10.1. Tenant in payload is a claim to verify

In a multi-tenant producer model, audit ingest must check which scopes a producer is allowed to emit events for. A valid workload token does not implicitly authorize writing events under any tenant's name.

On the read path, every query and export must enforce the authorized tenant scope. Caches, search indexes, object storage paths, and export jobs must preserve that boundary too. Checking tenant at the API while omitting the filter in the search store query can still leak recovery history.

### 10.2. Acting actor differs from affected account

In self-service recovery, the actor may be a user proving ownership without yet holding a normal session. In assisted actions, the actor is the staff member or workload executing the change, while the subject is the customer account. Never record the actor as the account owner merely because that account's credentials were changed.

When delegation or multi-party approval exists, represent the initiator, executor, approvers, and references to the corresponding authorization decisions. Never log `"SYSTEM"` for every backend action, as that erases the distinction between automated and human actions.

For unauthenticated requests, the actor field must reflect the actual unverified level. Never assert a typed email is a proven identity. If linking attempts by submitted address is needed, use an intentionally designed, properly keyed data-minimization scheme; unkeyed email hashes can be brute-forced against common address lists.

### 10.3. Auditing audit access

Querying recovery history and exporting data can reveal when devices were lost, MFA was replaced, or support acted. Record who viewed, which scope, which purpose or ticket, and whether an export occurred.

This access-audit path must avoid infinite loops like "reading an audit record triggers a new audit read event." A dedicated access-event stream with explicit rules can be used. Investigators must not be able to arbitrarily delete their own access trails.

Break-glass access, if present, must have usage conditions, time limits, and dedicated monitoring. Calling an access "emergency" does not create default permission to bypass tenant isolation or audit logging.

## 11. Monitoring and end-to-end reconciliation

An audit pipeline needs more signals than row counts in the destination table. Useful signals include:

- Unforwarded outbox row count, oldest row age, and remaining capacity.
- Latency from event creation to broker receipt, then to durable audit storage and search projection updates.
- Counts of valid duplicates, same-ID content conflicts, and unauthorized origins.
- Schema errors, unsupported versions, quarantined events, and unprocessed duration.
- Sequence gaps within committed scopes, heartbeats, or silent producer indicators.
- Export counts, denied queries, and anomalous privileged access.

Do not place `request_id`, email addresses, or tokens into metric labels. They explode time-series cardinality and can leak sensitive data into monitoring systems. Use bounded labels such as event type, producer name, and outcome class; put investigation details in controlled channels.

End-to-end reconciliation must account for cases where a relay marked delivery successful yet audit has not persisted because only a broker ack was received. Define who owns replay, how long replay data is retained, and whether re-ingestion preserves the original `event_id`.

### 11.1. Reconciliation cannot recreate lost evidence

Suppose the source database indicates a request completed, yet audit lacks the corresponding event. Reconciliation jobs can detect the discrepancy and emit a recovery record carrying provenance, discovery time, and references to source data.

Never fabricate an event as if recorded at the original time if reliable actor, policy, or decision references no longer exist. Recovery records must clearly distinguish what is confirmed from current data versus what cannot be reconstructed. Reconciliation surfaces and addresses gaps; it does not pretend the gap never existed.

### 11.2. SLOs must reflect what needs guaranteeing

Separate durable storage time from searchable time. An event may be safe in the ingest store while the search index lags behind. Investigation UIs must indicate data freshness or processed watermarks so viewers do not mistake empty search results for non-existent events.

Alert thresholds and action-halting policies must align with flow sensitivity, backlog capacity, recovery time, and detection requirements. Do not pick arbitrary numbers and treat them as safety guarantees.

## 12. Example: support-assisted MFA replacement and async session revocation

A user loses their MFA device, a support agent takes the request, and policy requires independent approval. The audit service stores events from each source without replacing those sources in deciding whether recovery is allowed.

| Milestone | Owning source | Event or state to record | What cannot yet be concluded |
| --- | --- | --- | --- |
| Request intake | Recovery service | Request opened, initiating actor, purpose `MFA_RESET` | Does not prove requester is authorized to replace MFA |
| Verification complete | Verification service | Outcome, decision reference, method, and policy version | Does not prove credentials changed |
| Required approval obtained | Support/approval service | Approver, ticket, approval scope, and expiration | Does not grant reuse for another purpose |
| Change applied | Credential service | Credential operation committed or failed | Does not prove all old sessions are invalidated |
| Session revocation requested | Orchestrator | Operation ID, status `REQUESTED` | Not yet `APPLIED` |
| Revocation enforced | Session service | Revoked scope, outcome, and source timestamp | Must account for cache or stateless token guarantees |
| Ingested and indexed | Audit service | Ingest receipt, provenance, and projection watermark | Grants no additional recovery authority |

If the credential service succeeds while the session service is temporarily down, recovery must sit in a state matching the orchestration contract—for example, "credential changed, session revocation pending" or another product-designed waiting state. Audit stores events reflecting that state, and detection can alert if pending lasts too long.

Never emit `SESSION_REVOCATION_APPLIED` from the recovery service just because it published a message. The session service is the source knowing how far enforcement progressed. Also never perform a fake rollback by editing events to "no change occurred" when credentials actually changed in another service.

During investigations, analysts link records by request reference, operation reference, and causation. They must be able to see missing or unconfirmed milestones too. A tidy timeline that hides pending states is more dangerous than one accurately reflecting incompleteness.

## 13. Scenarios to verify during implementation

The scenarios below are design and verification criteria for a real application, not a claim that a project's pipeline has been executed or tested in this article.

| Scenario | Expected outcome |
| --- | --- |
| Source rolls back recovery operation after outbox insert | Does not publish a success event for a rolled-back transaction |
| Source process crashes after commit before relay runs | Event remains in outbox and can be forwarded after recovery |
| Relay sends successfully then crashes before marking sent | Retry preserves same ID; audit creates no duplicate business record |
| Two different payloads reuse same ID from same producer | Conflict detected; original record is not overwritten |
| Producer declares a tenant outside its permitted scope | Rejected or quarantined per policy, with investigation signal |
| Completion event arrives before request-opened event | Preserves source record; projection indicates missing link or pending correlation |
| Central audit down while local outbox writes durably | Behavior follows backlog policy; forwarding monitored and recovered |
| Outbox insert fails during mandatory-audit credential change | Business transaction does not commit |
| Session revocation still pending | Not displayed or emitted as already fully revoked |
| Malformed payload contains a secret token | Secret not copied verbatim into error logs or unprotected quarantine |
| Tenant A support agent queries tenant B | Receives no data; denied access appropriately logged |
| Event missing in audit while source shows completion | Reconciliation detects, investigates, or records provenance-clear recovery entry |
| Admin edits history or alters retention policy | Restricted or audited per designed privilege and verification model |

Verification should cover multiple instances, duplicate messages, commit/acknowledge boundary failures, and projection lag. Calling an endpoint once and seeing a row in a table does not prove durability or resistance to trail loss.

## 14. Common responsibility division mistakes

| Design mistake | Consequence for recovery flow | Remediation direction |
| --- | --- | --- |
| Audit service decides whether to allow account reset | Creates an extra grant path prone to policy drift | Keep decisions at authoritative business owners; audit holds basis and outcomes |
| Using sampled application logs instead of mandatory audit | Missing trails for sensitive actions | Build an event path with durability contracts and data controls |
| Calling audit post-commit and ignoring errors | Credential changes occur without durable events | Write outbox in the same source transaction |
| Emitting `SUCCEEDED` before mutation commits | History asserts something that never happened | Publish committed outcomes; distinguish intent from outcome |
| Trusting JSON-declared `producer_id` and tenant | Producers can spoof identity or write cross-tenant | Verify workload identity and event emission permissions |
| Upserting by event ID to handle retries | Old payloads can be silently altered | Immutable dedup, content comparison, and conflict detection |
| Logging raw tokens for easier debugging | Audit store becomes a recovery privilege source | Use references and allowlists; strip reusable secrets |
| Treating broker ack as queryable audit | Blindness to downstream lag or ingest failure | Track each durability and projection milestone |
| Calling a hash chain proof that the system never lies | Ignores compromised producers and dropped events | Separate integrity protection, origin auth, and completeness checks |
| Merging audit read access with credential write access | Personnel or workloads hold overly broad privileges | Separate read, write, investigation, admin, and execution roles |

Proper boundaries give each component a verifiable responsibility. Recovery and authentication services decide, execute what they own, and record durable source events. The audit service preserves trails, surfaces provenance and completeness, and provides authorized querying. When distributed failures occur, history must accurately show what is known and what still awaits confirmation, so investigations and incident response never rely on an inferred completion outcome.
