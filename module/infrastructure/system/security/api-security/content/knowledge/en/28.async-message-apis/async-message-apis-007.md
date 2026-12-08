# Deleting Messages and Logs Under Retention Policies

In the **Async and Message APIs** chapter of the `SECURITY_API_SECURITY` module, data flowing through queues, topics, event streams, and workers must have explicit retention limits. Messages can contain personal data, transaction records, access tokens, tenant identifiers, or business state. If kept indefinitely, stale data persists inside brokers, dead-letter queues (DLQs), logs, consumer copies, and backups, increasing the impact of a breach or unauthorized access.

A **retention policy** defines what data is kept, for how long, when the retention clock starts, who may access it, and how expired data is deleted or rendered inaccessible. It is a security and data governance control, not merely a disk-cleanup setting.

A complete policy tracks data across its entire lifecycle: from producer message creation, broker storage and delivery, consumer processing, retries/DLQs, to logs, traces, analytics stores, and backups. Deleting a message from a queue does not mean every copy has disappeared.

## Why Is a Retention Policy Needed?

Keeping data longer than necessary increases multiple risks:

- **Data exposure:** old messages in queues, DLQs, or logs can be read if an operator account or broker is compromised.
- **Secret leakage:** tokens, session IDs, API keys, or credentials accidentally logged or placed in payloads may still be valid after the workflow ends.
- **Privacy violations:** personal data remains in replicas and downstream systems long after the processing purpose has ended.
- **Replay and reprocessing:** older events stored in streams or archives can be replayed, repeating side effects if consumers are not idempotent.
- **Expanded attack surface:** DLQs and archives are often monitored less closely than primary queues while still containing valuable data.
- **Resource waste:** unneeded data inflates storage, backup, search, and recovery costs.

Overly short retention also carries risks. Messages may expire before consumers process them, reconciliation or forensic data may be lost, and incident recovery becomes harder. Retention periods must therefore reflect purpose, business needs, contracts, legal obligations, and data sensitivity.

## Distinguishing Actions Often Grouped Together as "Deletion"

Messaging and storage systems have different semantics. Define clearly which action is performed:

| Concept | Meaning | What Must Not Be Assumed |
|---|---|---|
| Acknowledge (ACK) | Consumer confirms message receipt/processing per broker protocol | ACK does not delete copies in consumers, logs, DLQs, or backups |
| Expiration / TTL | Message or record expires after a configured duration | TTL expiry does not mean bytes are immediately overwritten on disk |
| Delete | Marks or requests the broker/storage to remove a record | Not every broker supports per-message delete; replicas/backups may remain |
| Purge | Bulk deletion of messages or records in a queue/store | May delete unprocessed messages; verify scope before running |
| Tombstone | Marker indicating a key was deleted in a log-compacted stream | Tombstones do not immediately remove all older records and replicas |
| Retention cleanup | Background job removing expired records | Physical cleanup can lag behind logical expiration time |
| Cryptographic erasure | Destroying encryption keys so data can no longer be decrypted | Effective only if every copy is encrypted under the destroyed key scope |

ACK is a delivery protocol state; TTL is a time rule; delete/purge are removal operations; tombstone is a deletion marker in certain log systems. Never use these terms interchangeably in operational documentation.

## Building Retention Policies by Data Type

Never apply a single retention period to every message and log. First classify the data and determine its retention purpose.

### 1. Payload Classification

A practical classification:

| Data Category | Examples | Retention Principle |
|---|---|---|
| Public/technical event | Cache invalidation, public catalog update signals | Retain briefly for operational needs; avoid putting personal data in payloads |
| Operational event | Job state, notification status, retry metadata | Keep long enough for workers to finish, retry, and investigate incidents |
| Business record | Payment status, order event, invoice reference | Match business lifecycle, reconciliation, and applicable recordkeeping duties |
| Personal data | Email, phone number, address, linkable user ID | Minimize fields; enforce purpose-based retention and deletion workflows |
| Secret/credential | Access token, refresh token, API key, session cookie | Omit from messages/logs whenever possible; if unavoidable, encrypt, restrict access, and expire very quickly |
| Security/audit metadata | Actor, action, resource ID, timestamp, outcome | Retain per investigation/audit requirements; minimize fields and restrict access |

Pseudonymous IDs can still constitute personal data if they can be linked back to an individual. Hashing does not automatically anonymize data, especially when the input domain is small or reversible.

### 2. Defining When the Retention Clock Starts

Policies must specify which event starts the retention timer:

- `createdAt`: when the producer created the event.
- `publishedAt`: when the broker accepted the message.
- `processedAt`: when the consumer successfully processed it.
- `closedAt`: when the transaction or business case closed.
- `lastAccessAt`: when the data was last accessed, used only when clearly justified.

For example, retry queues may count TTL from publish time so messages do not linger forever when a consumer is broken. Reconciliation records may count retention from transaction close. Without a defined start trigger, services may calculate retention inconsistently and leave copies alive longer than intended.

### 3. Every Policy Needs an Owner and Expiration Action

A policy should specify at minimum:

- Applicable data class, topic/queue/table/index, or log stream.
- Processing purpose and data classification.
- Retention start trigger and retention duration.
- Expiration action: expire, delete, purge, compact, redact, or crypto-erase.
- Copies covered: retry queues, DLQs, archives, consumer databases, search indexes, analytics, and backups.
- Owner, approval authority, and operators.
- Exceptions/legal holds, release conditions, and review dates.
- Completion evidence, retry behavior on partial deletions, and monitoring metrics.

Illustrative configuration example:

```yaml
retentionPolicies:
  notification-command:
    classification: operational
    retentionFrom: publishedAt
    brokerMaxAge: 3d
    retryMaxAge: 3d
    deadLetterMaxAge: 14d
    payloadLogging: false
    consumerArchiveMaxAge: 7d
    onExpiry: delete
    owner: messaging-platform

  payment-audit-event:
    classification: business-audit
    retentionFrom: transactionClosedAt
    brokerMaxAge: 7d
    deadLetterMaxAge: 30d
    payloadLogging: false
    auditMetadataMaxAge: 365d
    onExpiry: purge-after-hold-check
    owner: payments
```

These numbers are examples illustrating policy structure, not default compliance periods. Actual retention durations must be approved by data owners, security, legal, and operations based on purpose and applicable obligations.

## Broker Retention: Queues vs. Event Streams

The same deletion operation does not work across all messaging technologies. Understand your broker's semantics before setting policies.

### 1. Queues with ACK and TTL

In traditional queues, messages typically remain until a consumer receives and ACKs them, or until message TTL or broker policies expire them. If a consumer dies before ACKing, the broker may redeliver. Therefore:

- ACK confirms delivery only under broker semantics; check whether copies persist in retry queues or DLQs.
- TTL should cap maximum message age so queues never accumulate data indefinitely.
- Retries need maximum attempts, backoff, and overall deadlines to avoid infinite retry loops.
- DLQs must have their own retention. Moving a message to a DLQ should not implicitly preserve it longer than necessary beyond the primary queue.
- Queue purges can delete unprocessed messages. Run purges only after confirming target, scope, and business impact.

### 2. Log-Based Streams

Event streaming platforms store records in append-only logs. Consumers read by offset; committing an offset does not delete the record from the log. Data is cleaned up by topic/partition retention time, retention size, or compaction policy.

In log-compacted topics, the latest record per key is retained to represent current state. A tombstone (a record with a key and null value per platform semantics) marks a key as deleted. However, tombstones are retained only for a configured window before compaction removes both the tombstone and older records for that key. Thus, a tombstone does not mean instantaneous physical removal from all segments, replicas, or backups.

When designing streams:

- Choose retention time/size based on replay, recovery, and consumer lag needs.
- Identify which consumer groups need to re-read data and their maximum offline duration.
- Never keep events containing PII indefinitely merely to preserve full-history replay.
- If per-subject or per-tenant deletion is required, design keys, tombstones, and downstream deletion workflows from day one; do not assume time-based retention satisfies targeted deletion requests.
- Verify compaction, tombstone retention, segment cleanup, replica, and backup semantics on the specific broker in use.

### 3. Retry Queues and DLQs

A DLQ holds messages that failed after retry limits for investigation or reprocessing. DLQs are frequently omitted from retention policies even though they often hold malformed payloads, sensitive fields, and detailed context.

Apply these principles:

- Minimize payloads; prefer storing event IDs, error codes, schema versions, and references to protected records.
- Cap DLQ retention time and message counts.
- Mask or strip tokens, secrets, and PII not needed for investigation.
- Define who may view, export, and redrive messages.
- Before redriving, verify schema/version, permissions, and current business state; never blindly replay old events.
- Upon expiration, delete messages and all DLQ/archive copies per policy.

## Deleting Data in Consumers and Downstream Systems

Once a consumer processes a message, payloads can be replicated across many stores. Deleting from the broker covers only one segment of the lifecycle.

Build a data-flow inventory for each event type:

```mermaid
flowchart TD
    P[Producer] --> Q[Queue / topic]
    Q --> C[Consumer]
    Q --> R[Retry queue]
    R --> D[Dead-letter queue]
    C --> DB[Operational database]
    C --> S[Search index / cache]
    C --> A[Analytics / data lake]
    P --> L[Application logs]
    Q --> M[Broker metrics / traces]
    DB --> B[Backup / snapshot]
    S --> B
    A --> B
    L --> B
```

For each node, document where data lives, who owns it, its retention period, and supported deletion mechanisms. Commonly overlooked copies include:

- Consumer databases and inbox/idempotency tables.
- Outbox tables and transactional event archives.
- Retry queues, DLQs, replay topics, and object storage.
- Search indexes, caches, materialized views, and exported reports.
- Data lakes, warehouses, and copies seeded into test environments.
- Logs, traces, error trackers, crash dumps, and support attachments.
- Backups, snapshots, replicas, and immutable archives.

### 1. Handling Per-Subject or Per-Tenant Deletion Requests

When a personal data deletion or tenant offboarding request arrives, orchestrate deletion across systems:

1. Verify the request and subject/tenant scope against trusted identities; never accept arbitrary IDs and delete without authorization checks.
2. Create a deletion job with a unique ID, policy version, scope, and SLA deadline.
3. Emit deletion events or send commands to systems owning copies.
4. Each consumer validates the command, deletes or anonymizes data within its scope, and reports status.
5. Retry failed steps idempotently; track states such as `PENDING`, `IN_PROGRESS`, `COMPLETED`, `PARTIAL`, or `BLOCKED_BY_HOLD`.
6. Verify replicas, indexes, caches, and exports are handled; explicitly report locations that expire only via backup lifecycles.
7. Retain minimal proof of completion without retaining the deleted payload or PII.

Deletion events should avoid carrying full personal data. Use protected subject references or scoped, short-lived identifier tokens that only authorized consumers can resolve to internal records.

### 2. Do Not Lose Deletion Events

A deletion command is a critical business message. It requires durable delivery, retries, idempotency, and monitoring just like any other message. If a deletion command is dropped, data can linger in downstream stores even after the primary broker's TTL expires.

Use a transactional outbox to record the deletion job atomically with the deletion request state. Publishers read the outbox and dispatch commands to consumers. Consumers record the deletion job ID to handle redeliveries safely. A periodic reconciliation job compares expected acknowledgements against actual status to catch unresponsive systems.

Never delete orchestration records prematurely before all consumers complete or an approved exception is recorded. The deletion ledger itself should hold only minimal metadata: job ID, target system, status, timestamp, and result code.

## Retention Policies for Application Logs, Traces, and Audit Logs

Logs support debugging, incident investigation, and accountability, but are also a major reservoir of sensitive data. Distinguish at least three log classes:

| Type | Purpose | Management Approach |
|---|---|---|
| Application logs | Debugging and application operations | Do not log payloads by default; apply redaction, access control, and short environment-based TTLs |
| Distributed traces/telemetry | Monitoring latency, dependencies, and cross-service errors | Do not attach tokens/PII to spans; apply sampling and observability-based retention |
| Security/audit logs | Tracking actor, action, resource, and outcome | Minimal fields, separated read/write permissions, tamper resistance, and compliance-driven retention |

### 1. Do Not Log Full Messages by Default

Avoid writing raw message bodies, authorization headers, cookies, access tokens, refresh tokens, API keys, payment details, or personal data to logs. When investigation context is needed, log controlled metadata:

- Event ID or correlation ID containing no direct PII.
- Provider/tenant/service IDs in appropriate internal identifier form.
- Event type, schema version, and queue/topic.
- Receipt time, processing duration, retry count, and status.
- Normalized error codes rather than stack traces containing request data.
- Hashes/fingerprints when payload correlation is needed, after assessing reversal risks.

Redaction must happen before data reaches the log sink. Masking solely in the UI dashboard is insufficient because raw values still reside in agent buffers, collectors, or storage. Check exception messages, HTTP client debug logs, broker client logs, and tracing instrumentation as well.

### 2. Set Distinct Retention Periods per Log Type

Application logs, traces, and audit logs do not need identical retention:

- Debug logs can be kept briefly and enabled only temporarily.
- Operational logs are kept long enough for trend analysis and incident response.
- Security audit logs are kept per investigation, contractual, and regulatory needs.
- Logs containing unintended sensitive data must be isolated, access-restricted, and purged under incident procedures.

Never use the long retention of audit logs as an excuse to store full message payloads. Audit logs should capture who did what, to which object, when, and with what outcome—without duplicating the entire message.

### 3. Securing Logs and Purge Jobs

Log stores need encryption in transit and at rest, role-based access control, separation between retention administration and log reading, and auditing of export/delete actions. For high-integrity audit logs, use tamper-evident or immutable storage; long retention does not mean every operator may read them.

Purge jobs should:

- Run under a service identity scoped to delete only the target dataset and tenant scope.
- Use bounded batches to avoid locking tables or overloading storage.
- Support dry-run/preview for broad sweeps and verify policy version.
- Honor active legal holds and approved exceptions.
- Support idempotent retries, checkpoints, and metrics on processed records.
- Never log deleted payloads inside the purge job's own logs.

## Backups, Snapshots, and Physical Deletion

Backups have independent lifecycles and often cannot delete individual records on demand. Therefore, policies must explicitly document:

- Which backups contain the data: database snapshots, broker snapshots, object versions, archives, replicas, and off-site backups.
- Creation cadence, retention period, location, encryption, and restore authorization.
- When backups expire and age out per lifecycle rules.
- How completed deletion requests are re-applied after restoring an older backup.
- Whether cryptographic erasure applies and which keys must be destroyed.

If data was deleted in production while older backups still exist, ensure backups are protected, never queried as active data, and trigger deletion ledger reconciliation upon restore before re-opening access. Never restore deleted data back into live environments without re-applying prior deletion requests.

Cryptographic erasure helps when each tenant or dataset uses a dedicated key and every copy is decryptable only with that key. Destroying the key renders the data undecryptable by design. However, if plaintext copies, exports, or backups encrypted under a different key exist, destroying one key will not erase those copies. Prove encryption coverage and key destruction processes before relying on this method.

Never promise "immediate deletion from all backups" if the architecture only supports periodic backup expiration. Clearly state maximum backup lifecycle duration, interim protections, and restore handling.

## Legal Holds and Retention Exceptions

Certain data may need to be preserved for litigation, audits, or legal obligations. A legal hold must be a controlled exception:

- Has a documented basis, data scope, and approver.
- Records start time, accountable owner, and review schedule.
- Preserves only data within the hold scope; never halts system-wide purging.
- Restricts access and logs every view or export.
- Returns data to normal purge schedules once released and verifies completion.

Never use a legal hold as a blanket label to postpone deletion indefinitely. When a deletion request conflicts with preservation duties, escalate to data owners/legal counsel under applicable rules; record `BLOCKED_BY_HOLD` status rather than silently ignoring the request.

## Example Periodic Purge Workflow

An expiration worker can follow this flow:

```text
repeat:
    batch = claim records where expires_at <= now
            and legal_hold = false
            and deletion_state is not completed
            order by expires_at
            with a bounded batch size

    for record in batch:
        mark deletion_state = IN_PROGRESS
        delete payload from the owning store
        delete or invalidate derived copies according to policy
        mark deletion_state = COMPLETED
        record minimal audit metadata

    stop when no eligible records remain
```

This is pseudocode describing the flow, not literal SQL. In implementation, use database-appropriate transactions/locking, prevent two workers from claiming the same record, and dispatch deletions to external stores via an outbox or retryable job. If a step fails, persist checkpoints for safe recovery.

For queues or brokers that do not support per-message deletion, rely on TTL/retention cleanup, migrate traffic to a fresh topic/queue, or use tombstones/compaction per platform semantics. Never purge an entire queue to satisfy one subject's deletion request if valid messages for other subjects remain in the queue.

## Testing Retention and Deletion

Retention is behavior that must be tested automatically and verified in operations:

| Scenario | Expected Result |
|---|---|
| Message within retention window | Processed normally per policy and access permissions |
| Message past TTL | Not delivered as active; cleaned up per broker semantics |
| Consumer ACKs message | Broker acts per protocol; downstream copies still follow their own policies |
| Message moved to DLQ | Separate DLQ retention and access policies apply |
| Retries exceed max age | Retries halt or transition state per policy; never persist indefinitely |
| Event in compacted stream | Tombstone/compaction verified against configured duration and broker semantics |
| Subject/tenant deletion request | All registered consumers receive deletion job and report status |
| Consumer offline during deletion event | Job retries/reconciles; never marks global completion prematurely |
| Concurrent purge job instances | No missed records or duplicate side effects |
| Active legal hold | Only held-scope data preserved; audit trail recorded |
| Legal hold released | Data re-enters purge schedule and is processed |
| Older backup restored | Deletion ledger applied before exposing data to users |
| Logs contain tokens or PII | Redaction blocks sink ingestion; incidents handled per procedure |
| Purge store temporarily fails | Checkpoints retained, controlled retries, alerts on SLA breach |

Verify both outcomes and side effects: confirm messages are no longer consumed, data is absent from DLQs/indexes/caches, logs contain no payloads, and backup restores do not resurrect deleted records. Checking queue message counts alone is insufficient.

## Monitoring and Operational Evidence

Monitor at minimum:

- Expired-TTL message counts and maximum message age per queue/topic.
- Backlogs, retry counts, and DLQ message counts/ages.
- Expired records awaiting purge and purge lag.
- Deletion jobs by state (`PENDING`, `PARTIAL`, `COMPLETED`, `BLOCKED_BY_HOLD`).
- Consumer response rate on deletion commands and unacknowledged systems.
- Log/archive/backup storage volumes and latest lifecycle cleanup timestamps.
- Backup restore count and deletion ledger reconciliation outcomes.
- Secret/PII detections in logs and remediation time.

Audit metadata should prove policies executed: policy version, dataset, scope, timestamp, processed count, outcome, and actor/service identity. Never retain payloads or unnecessary personal data merely to prove deletion occurred.

## Common Mistakes

- Assuming ACK means data was deleted everywhere.
- Setting TTL only on the primary queue while forgetting retry queues, DLQs, and archives.
- Treating offset commits in event streams as deleting records from the broker.
- Assuming tombstones physically erase data immediately across segments, replicas, and backups.
- Logging entire payloads into application logs for easy debugging and retaining logs forever.
- Deleting messages from the broker while forgetting consumer databases, search indexes, caches, data lakes, and exports.
- Marking a deletion job complete when one consumer has not yet confirmed.
- Applying one retention period across all data types and purposes.
- Running broad purges without previewing scope, checking tenants, or checking legal holds.
- Restoring old backups without re-applying completed deletion requests.
- Using legal holds to retain all data with no review date.

## Implementation Checklist

- [ ] Data inventory covers producer, broker, consumer, retries, DLQs, logs, archives, and backups.
- [ ] Data is classified and retention purposes are defined per message/log type.
- [ ] Retention policies specify start trigger, duration, expiration action, owner, and exceptions.
- [ ] TTL/retention on queues, topics, retries, and DLQs are configured separately per need.
- [ ] ACK, TTL, purge, compaction, and tombstone semantics of the chosen broker are verified.
- [ ] Consumer databases, caches, search indexes, analytics, and outboxes have retention/deletion processes.
- [ ] Deletion jobs have IDs, state tracking, idempotent retries, and reconciliation.
- [ ] Application logs and traces exclude payloads, secrets, and PII beyond approved needs.
- [ ] Audit logs are separated with access controls, integrity protection, and appropriate retention.
- [ ] Backups have lifecycles, encryption, and post-restore deletion ledger procedures.
- [ ] Legal holds have explicit scope, approval, review schedules, and release workflows.
- [ ] Purge jobs use least privilege, bounded batches, checkpoints, and minimal audit metadata.
- [ ] Tests cover TTLs, DLQs, consumer copies, deletion propagation, backup restores, and partial failures.
- [ ] Dashboards monitor purge lag, backlogs, DLQ age, and incomplete deletion jobs.

A retention policy is only effective when enforced across the entire data lifecycle. Minimize payloads at the producer, configure appropriate TTLs and broker retention, delete or anonymize downstream copies, restrict logs, manage backups, and verify outcomes. This reduces exposed sensitive data while preserving what is genuinely needed for operations, auditing, and recovery.
