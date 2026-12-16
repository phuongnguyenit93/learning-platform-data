# Data Retention, State Deletion, and Access Trails

A dataflow can create multiple copies of the same information: events at the source, records in queues, operator state, window/join results, checkpoints, changelogs, retry queues, sinks, logs, and traces. Consequently, deleting a record from a target database does not necessarily remove that data from the graph. Copies may persist in state stores, recovery snapshots, dead-letter queues, or observability systems.

Data lifecycle management must answer three questions: **which data to retain and for how long, which copies and states to delete, and which access trails to keep for auditing without creating another sensitive data store**. These three decisions are tightly coupled: retaining too long increases risk and cost; deleting too early breaks recovery or auditability; logging too much detail exposes the very data the pipeline is meant to protect.

This lesson belongs to the **Security and Resources** chapter of the `DATAFLOW_PROGRAMMING` module. It focuses on data retention, TTL, state cleanup, deletion propagation, checkpoints/backups, access auditing, trace/log minimization, and verifying deletion workflows in distributed graphs.

## Learning Objectives

After this lesson, you will be able to:

1. Classify dataflow data by purpose, sensitivity, and lifecycle.
2. Design retention policies across events, state, queues, checkpoints, sinks, and observability data.
3. Distinguish TTL based on processing time, event time, and ingestion time.
4. Understand why logical expiration differs from physical deletion in storage and backups.
5. Design deletion workflows with lineage, tombstones, retries, and idempotency.
6. Handle state, changelogs, checkpoints, replicas, DLQs, and backups during deletion.
7. Record access trails sufficient for auditing while avoiding unnecessary payload/secret storage.
8. Separate audit logs from debug logs, metrics, and distributed traces.
9. Test retention, deletion, access control, and checkpoint recovery.
10. Track evidence proving data has expired or been deleted per policy.

## 1. Mapping Data and Copies in a Dataflow

Consider a transaction-processing graph:

```mermaid
flowchart LR
    S["Source event log"] --> Q["Input queue"]
    Q --> V["Validate / normalize"]
    V --> ST["Keyed and window state"]
    ST --> C["Checkpoint / changelog"]
    ST --> K["Sink database"]
    V --> DLQ["Retry / dead-letter"]
    V --> O["Logs / traces / audit"]
    C --> R["Recovery / restore"]
```

An event can be stored across multiple layers:

| Data layer | Examples | Lifecycle risks |
| --- | --- | --- |
| Source | Broker topics, object files, CDC logs | Broker/file retention may outlive graph state. |
| Transport | Queues, buffers, in-flight batches | Records linger when downstream slows or retries. |
| Operator state | Keyed state, windows, join buffers, caches | Stale state may outlive original event expiration. |
| Recovery data | Checkpoints, snapshots, changelogs, savepoints | Restores can resurrect deleted data. |
| Failure paths | Retry topics, DLQs, quarantine | Poison records can sit indefinitely without policy. |
| Sink | Databases, search indices, data lakes, caches | May have replicas, materialized views, and backups. |
| Observability | Logs, traces, profiles, diagnostic dumps | Payloads or sensitive identifiers can leak into logs. |
| Access audit | Who accessed what, when, under what permissions | Audit records need protection and separate retention. |

### Four Concepts to Distinguish

- **Retention:** duration data is permitted to exist for a defined purpose.
- **Expiration:** point at which data is no longer valid for use under policy.
- **Logical deletion:** marking data as deleted or inaccessible through applications.
- **Physical deletion:** removing bytes or copies from storage per system capabilities, including replicas and backups as they age out.

An expired TTL might only stop reads from returning a record; compaction or physical cleanup may run asynchronously later. Document the exact guarantees provided by each storage engine.

## 2. Classifying Data Before Setting Retention

Do not set a single TTL across the entire graph. Each data type has distinct purposes and constraints.

| Category | Purpose | Policies to define |
| --- | --- | --- |
| Raw events | Replay, business audit, reprocessing | Source retention, partition/time range, replay permissions. |
| Normalized events | Inter-operator transport | Queue/buffer TTL and max in-flight duration. |
| Keyed state | Per-entity/key accumulation | Inactivity or business-lifecycle TTL, cleanup strategy. |
| Window/join state | Waiting for correlated events | Window duration, allowed lateness, cleanup timers. |
| Caches | Reducing repeated lookups | Short TTL, eviction, and invalidation on deletion. |
| Checkpoints/changelogs | Graph recovery | Retention per recovery objective and deletion propagation. |
| Retries/DLQ | Investigation and error handling | Retry horizon, quarantine expiry, redaction, and access. |
| Sink data | Serving downstream consumers | Business retention, delete APIs, replica/backup policies. |
| Debug logs/traces | Performance troubleshooting | Sampling, redaction, short retention, narrow access. |
| Security audits | Proving access/modification actions | Integrity, separated access, and approved retention. |

### Assigning Purpose and Sensitivity

Each dataset or state store should carry baseline metadata: owner, purpose, data classification, source, schema/version, retention rule, deletion method, downstream copies, and authorized roles. Classify by actual content; a pseudonymized identifier can still re-identify an individual if a mapping table exists.

Apply data minimization at the source: ingest only fields the graph requires. If an operator only computes group totals, avoid keeping identifying payloads inside state once aggregation completes.

## 3. Designing Retention Policies

A retention policy must be implementable and verifiable, never vague like "keep as long as needed." Specify:

1. **Scope:** which datasets, topics, state descriptors, keyspaces, sink tables, log indices, or trace stores apply.
2. **Purpose:** why retention is needed and which operators consume it.
3. **Start time:** measured from event time, ingestion time, processing time, last access, or a business state transition.
4. **Duration:** specific TTL or expiration date.
5. **Action:** expire, compact, delete, anonymize, aggregate, or archive.
6. **Propagation:** which copies, checkpoints/changelogs, replicas, and backups must be handled.
7. **Exceptions:** justified holds, retry windows, or approved operational needs.
8. **Verification:** metrics, deletion receipts, reconciliation, and proof of completion.

### Example Policy Matrix

| Dataset | TTL anchor | Expiration action | Verification |
| --- | --- | --- | --- |
| Input buffer | Enqueue time | Process/ack or evict per overflow policy | Queue age and unacked counts. |
| Session state | Last activity | Delete state after inactivity TTL | State entry counts and expiry counters. |
| Window state | Watermark / window end | Clean up after allowed lateness | Active window counts and cleanup lag. |
| Retry/DLQ | First failure time | Retry within budget, then quarantine/expire | DLQ age and unresolved counts. |
| Debug traces | Creation time | Purge per short retention | Trace store expiry/retention reports. |
| Security audits | Audit event write time | Archive/delete per approved policy | Audit integrity and retention job status. |

Example policies illustrate structure, not universal defaults. Actual durations must follow business purpose, contracts, organizational rules, and applicable obligations.

## 4. Choosing the Right Clock for TTL

TTL behaves properly only when its anchor reflects the true meaning of the data. Dataflows commonly use three clocks:

| Clock | Meaning | Suited for | Risks |
| --- | --- | --- | --- |
| Event time | When the event occurred per payload/domain | Windows, sessions, business event lifecycles | Skewed producer clocks, late events, tampered timestamps. |
| Ingestion time | When source/connector received the event | Ingest retention, retry horizons, source operations | Does not reflect business time; replays reset ingestion time. |
| Processing time | When runtime processes the record | Cache TTLs, temporary resource caps, operational timeouts | Depends on worker clocks; unsuitable for business age decisions. |

Example: an event occurs on day 1 and reaches the pipeline on day 10. If policy says "keep at most 30 days from ingestion," expiry counts from day 10. If policy says "ignore business events older than 7 days," compare event time against the business cutoff; the two policies are not interchangeable.

### Clock Skew and Replays

- Synchronize host/runtime clocks and monitor skew between producers and workers.
- Validate timestamps within plausible bounds; never trust client timestamps unchecked.
- Replays must not accidentally extend business retention when policy anchors to event time or original ingestion time.
- Store `createdAt`, `ingestedAt`, and `processedAt` separately when provenance and operational timing must stay distinct.
- Use monotonic clocks for in-process durations/timeouts; use wall clocks for calendar anchors and audit timestamps.

### TTL and Watermarks Are Not the Same

Watermarks estimate event-time progress to decide when windows can emit/clean up; TTL governs data/state expiration. A window may close on a watermark while physical bytes remain in storage. Conversely, a processing-time TTL might purge state before watermarks confirm all late events have arrived.

Never use watermarks as the sole mechanism to enforce fixed data retention, and never use short TTLs in place of allowed-lateness policies if doing so drops valid results.

## 5. TTL for Keyed State, Windows, and Join State

Stateful operators retain data longer than single-record processing. Design retention alongside state semantics.

### Keyed State

For keyed state, define when a key becomes inactive: from the first event, last update, or a business transition such as session close. Inactivity TTLs refresh on each update; absolute TTLs remain fixed from initial creation.

| TTL type | Calculation | Example use |
| --- | --- | --- |
| Absolute | `createdAt + duration` | Retain temporary results for a fixed max span. |
| Inactivity/sliding | `lastUpdatedAt + duration` | Keep active sessions/caches alive longer. |
| Event-time | `eventTimestamp + duration` or watermark cleanup | State tied to business time. |
| Lifecycle-based | Driven by domain state | Delete state when order/session/device hits terminal state. |

Enforce state TTL on both reads and background cleanup. Relying only on background cleanup allows operators to return expired state until cleanup runs. Checking only on reads leaves storage growing indefinitely.

### Window State

Window state typically cleans up after window end plus allowed lateness, or once watermarks pass cleanup boundaries. Verify:

- Has a window emitted while state lingers because cleanup timers failed to fire?
- Do idle partitions stall the graph-wide watermark?
- Are late events arriving post-cleanup rejected, side-outputted, or reopening windows?
- Do state snapshots/checkpoints still hold cleaned-up windows?
- Does high key cardinality in windows bloat state?

### Join and Temporal State

Join operators buffer records from one side waiting for matches on the other. Bound retention via join time bounds, watermarks, allowed lateness, and unmatched-record rules. Never buffer unmatched records indefinitely; apply timeouts, side outputs, or cleanup policies.

### Java Example: Checking Expiry on Read

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

public final class ExpiringValue<T> {
    private final T value;
    private final Instant expiresAt;

    public ExpiringValue(T value, Instant createdAt, Duration ttl) {
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("ttl must be positive");
        }
        this.value = value;
        this.expiresAt = createdAt.plus(ttl);
    }

    public Optional<T> readAt(Clock clock) {
        if (!clock.instant().isBefore(expiresAt)) {
            return Optional.empty();
        }
        return Optional.ofNullable(value);
    }

    public Instant expiresAt() {
        return expiresAt;
    }
}
```

This illustrates logical expiration on the read path. The storage engine still needs background cleanup/compaction to reclaim bytes. Production code must also decide whether `null` values are valid, inject clocks for testing, and persist expiry metadata if state survives restarts.

## 6. Deleting State in Distributed Graphs

Deleting state in a single operator does not automatically delete upstream or downstream copies. A deletion request needs explicit scope and identification:

- Subject/key: entity, tenant, session, or data subject to delete.
- Dataset/state descriptors: affected operators, tables, indices, caches, topics, and object stores.
- Time range/version: which timeframe or schema versions apply.
- Request ID: unique identifier for idempotent retries.
- Reason/authority: business basis or approved request.
- Completion state: `pending`, `in_progress`, `partially_completed`, `completed`, or `blocked`.

### Deletion Propagation Graph

```mermaid
flowchart TD
    R["Deletion request"] --> I["Resolve identity and lineage"]
    I --> S["Source / event store"]
    I --> O["Operator keyed/window state"]
    I --> C["Checkpoint / changelog"]
    I --> D["Sink / index / cache"]
    I --> F["Retry / DLQ"]
    I --> A["Logs / traces / audit metadata"]
    S --> V["Verify each target"]
    O --> V
    C --> V
    D --> V
    F --> V
    A --> V
    V --> Z["Deletion receipt"]
```

Lineage must be known before running deletions. Without knowing which sources fed a sink or cache, the system cannot prove all copies were handled.

### Tombstones and Delete Markers

In append-only logs or compacted key-value topics, old records cannot be edited in place. Emit tombstones/delete markers keyed appropriately so downstream consumers know the entity was deleted. Tombstones need sufficient retention so every consumer/replica receives them before compaction or expiry removes the marker.

Tombstones do not automatically purge copies in every system. Consumers must handle markers by deleting corresponding state, sink rows, caches, and indices; if a consumer was offline longer than marker retention, run reconciliation/replay or apply a snapshot deletion registry on restart.

### Idempotent Deletion

A request may run multiple times due to timeouts or worker restarts. Delete operations must be idempotent: repeated execution yields the same final state. Track `deletionRequestId`, version/epoch, and per-target state so a request is never marked completed while a target still fails.

## 7. Checkpoints, Changelogs, Backups, and Recovery Copies

Checkpoints capture state for graph recovery. Deleting a key from live state while an older checkpoint still holds it means restoring that checkpoint resurrects deleted data. This is one of the most common mistakes in dataflow deletion designs.

### Locations to Account For

| Component | Required action |
| --- | --- |
| Live state store | Delete key/namespace or write tombstone; verify reads return nothing. |
| Changelog/state log | Emit delete marker or compact per semantics; verify consumers applied it. |
| Active checkpoints | Take a new checkpoint post-deletion or apply a deletion manifest on restore. |
| Old savepoints/snapshots | Expire per retention; if restored, replay deletion ledger before opening traffic. |
| Replicas/standbys | Propagate deletes and monitor replication lag. |
| Backups/archives | Expire on schedule, or ensure restore workflows replay the deletion registry. |
| Caches/indices/materialized views | Invalidate/delete by key and await confirmation. |

### Restores Must Preserve Completed Deletions

Two common strategies:

1. **Rewrite snapshots:** after deletions apply, emit a fresh checkpoint/snapshot without deleted state; expire older snapshots per policy.
2. **Deletion ledger:** persist an independent list of deletion markers/versions and replay them after restoring an older snapshot but before admitting new traffic.

Regardless of strategy, handle races between checkpoints and deletions. For example, a checkpoint starting before a deletion and completing afterward could still contain old state while appearing newest unless ordered via barriers or versions.

### Immutable Backups

Some backups cannot be modified per record. Policies must specify maximum backup retention, who may restore, and how the deletion ledger is replayed post-restore. Never claim physical deletion is complete while immutable copies remain within retention.

### Crypto-Erasure

If data is encrypted with per-tenant/per-dataset keys, destroying the key renders ciphertext copies unreadable. This aids deletion in some architectures, yet works only when:

- Every copy of the data is encrypted under that controlled key.
- No plaintext copies, caches, exports, or copies under other keys remain.
- Key backups/escrow and recovery procedures do not retain decryption capability.
- Key rotation and key destruction produce audit evidence.
- Residual unencrypted metadata/identifiers are assessed separately.

Crypto-erasure does not replace deletion propagation if plaintext or derived copies exist.

## 8. Controlled Deletion Workflows

A deletion workflow should execute as a stateful, retryable process producing per-target evidence.

### Steps

1. **Authenticate request:** verify caller, permissions, and authority to request deletion.
2. **Resolve identity:** map subject ID to keys, tenants, partitions, and datasets; avoid retaining sensitive mappings longer than needed.
3. **Build deletion plan:** enumerate affected sources, operator state, checkpoints, sinks, caches, DLQs, logs/traces, and backups.
4. **Create deletion record:** persist request ID, version/epoch, timestamp, scope, and initial state in a protected ledger.
5. **Propagate markers:** dispatch tombstones/commands to each target with timeouts and retry budgets.
6. **Apply target deletion:** each target deletes state/data, invalidates caches, or applies redaction per policy.
7. **Reconcile:** verify targets processed the exact request ID/version and no data remains accessible via read paths.
8. **Handle backup windows:** document backups still within retention and rules for replaying deletions on restore.
9. **Issue receipt:** summarize completed targets, pending targets, exceptions, and verification evidence.
10. **Close request:** mark completed only when policy completion criteria are met; document any exceptions explicitly.

### Java Example: Deletion Command and Target Results

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

record DeletionCommand(
        UUID requestId,
        String subjectRef,
        long deletionEpoch,
        Instant requestedAt) {}

record TargetResult(
        String target,
        boolean completed,
        String detail) {}

interface DeletionTarget {
    String name();
    TargetResult delete(DeletionCommand command);
}

final class DeletionCoordinator {
    private final List<DeletionTarget> targets;

    DeletionCoordinator(List<DeletionTarget> targets) {
        this.targets = List.copyOf(targets);
    }

    List<TargetResult> execute(DeletionCommand command) {
        return targets.stream()
                .map(target -> {
                    try {
                        return target.delete(command);
                    } catch (RuntimeException error) {
                        return new TargetResult(
                                target.name(), false, error.getClass().getSimpleName());
                    }
                })
                .toList();
    }
}
```

This skeleton illustrates orchestration. Production implementations must persist request/target state before and after each step, retry idempotently by `requestId`/`deletionEpoch`, protect `subjectRef`, bound concurrency, and separate permanent from transient failures. Never log full subject IDs in error logs.

### Races Between New Data and Deletion

If new events for the same subject arrive while deletion runs, define an explicit policy:

- Block ingestion for that subject during deletion; or
- Assign a deletion epoch/version and reject older-version events; or
- Permit post-deletion data while cleanly separating the new generation from the old generation.

Without versioning or barriers, a consumer can process a stale event after a tombstone and recreate deleted state.

## 9. Access Trails: Auditing, Logging, and Tracing Differ

Three observability types serve distinct purposes:

| Type | Primary question | Characteristics |
| --- | --- | --- |
| Security audit | Who performed which action on which resource, when, and with what outcome? | Must meet coverage policies, enforce integrity, and never be arbitrarily sampled. |
| Application/debug log | Which stage failed, and which branch executed? | Can be more detailed, yet needs redaction, sampling, and short retention. |
| Distributed trace | Which stages did a request traverse and where was time spent? | Often sampled; never serves as complete proof of every access. |

For example, a trace shows a request passed through `state-reader`, yet does not prove principal identity or authorization decisions at read time. Audit events must record actor/service identity, action, resource reference, and policy decision.

### Actions Worth Auditing

- Reading/exporting data under protected classifications.
- Changing retention, TTL, state descriptors, or deletion policies.
- Creating, executing, cancelling, or approving deletion requests.
- Restoring checkpoints, savepoints, or backups containing expired/deleted data.
- Changing ACLs, roles, service accounts, secrets, or encryption keys.
- Replaying topics, reading DLQs, downloading diagnostic dumps, or broadening query scopes.
- Accessing production data from support/debug environments.

Auditing every public-field read is unnecessary. Tune granularity by risk, control requirements, and operability; ensure privileged actions and policy changes are traceable.

## 10. Designing Access Audit Events

Audit events should capture who/what/when/where/outcome without copying business payloads.

### Minimal Audit Schema

| Field | Meaning | Security note |
| --- | --- | --- |
| `auditEventId` | Unique ID of the audit record | Never use as a metric label. |
| `occurredAt` | Timestamp of the action | Synchronize clocks and keep UTC. |
| `actor` | User/service principal | Use stable subject references; avoid tokens/credentials. |
| `action` | `READ`, `EXPORT`, `DELETE`, `RESTORE`, `POLICY_CHANGE`... | Bounded enum. |
| `resourceType` | Topic, state, checkpoint, table, trace index... | Never embed raw payloads in resource names. |
| `resourceRef` | Resource identifier | Mask/pseudonymize if linkable to sensitive data. |
| `decision` | `ALLOW`/`DENY` and policy/rule version | Log denials too to detect probing/abuse. |
| `outcome` | `SUCCESS`/`FAILURE`/`PARTIAL` | Distinguish authorization decision from execution result. |
| `requestId` | Workflow correlation | Never use bearer tokens as correlation IDs. |
| `reasonCode` | Business/approval reason | Bounded codes; no free-form PII. |
| `sourceContext` | Service, environment, or network zone | Keep only details needed for investigation. |

### Example Audit Event

```json
{
  "auditEventId": "aud-71c9",
  "occurredAt": "2026-12-06T08:30:00Z",
  "actor": "service:retention-worker",
  "action": "DELETE_STATE",
  "resourceType": "keyed-state",
  "resourceRef": "tenant-ref:7ac2",
  "decision": "ALLOW",
  "policyVersion": "retention-policy-v4",
  "outcome": "SUCCESS",
  "requestId": "del-9b21",
  "reasonCode": "RETENTION_EXPIRED"
}
```

This uses a pseudonymized reference instead of a direct subject identifier. If reverse lookup is needed for investigations, keep the mapping in a separate store with strict permissions and controlled retention.

### Never Log Secrets or Payloads

Strictly exclude from audits and debug logs:

- Access tokens, refresh tokens, API keys, private keys, passwords, or session cookies.
- Full event payloads when event ID, schema, and error code suffice.
- Raw PII, payment data, or unnecessary free-form content.
- Query strings or headers that may hold credentials or personal data.
- Verbatim exception messages if libraries may embed payloads or secrets.

Use field allowlists on audit schemas and apply structured redaction prior to log serialization. Post-hoc regex scrubbing alone is brittle because secrets appear across many encodings and formats.

## 11. Protecting Audit Trail Integrity and Access

An audit trail is reliable only when audited actors cannot quietly alter or erase their own trails.

### Separating Permissions and Storage

- Audit-writing workloads use identities permitted only to append/create—never update or delete historical records.
- Pipeline operators do not implicitly hold permission to delete the audit store.
- Investigators receive scoped read access; export permissions are controlled separately.
- Retention jobs run under dedicated service identities and emit audit events for retention actions themselves.
- Keep audit sinks in a separate security boundary or dedicated storage/account so compromised graph workloads cannot wipe audit history.

### Integrity Controls

- Append-only/WORM or equivalent storage policies when tamper resistance is required.
- Hash chains, signatures, or checksums to detect tampering where required by the threat model.
- Time synchronization, sequence numbers/offsets, and gap detection on audit streams.
- Separate replication and backups with tested restores.
- Alerts when audit sinks stop ingesting or retention policies change.

Hash chains alone do not prevent tampering if an attacker can rewrite the whole chain and swap the root hash. Protect signing keys/checkpoints independently or anchor integrity checkpoints in a separate system.

### Authorization and Least Privilege

Each source, operator, sink, retention worker, and audit writer needs its own service identity. Grant permissions strictly by resource/action:

- Source readers read only required topics/partitions.
- Operators read/write only their own state namespaces.
- Sink writers write only to target tables/indices without reading the entire database unnecessarily.
- Deletion coordinators issue commands; individual deletion targets enforce deletion within their own scopes.
- Audit writers only append; audit readers only read.
- Debug operators lack default permissions to download raw production payloads.

Use a secret manager or workload identity for short-lived credentials; never embed secrets in graph configs, source code, environment dumps, exceptions, or trace baggage. Rotate credentials on schedule and audit permission grants/revocations.

## 12. Traces and Logs Can Leak Data

Distributed tracing propagates context across async boundaries, message headers, and operators. Baggage and span attributes can be copied across many services and exported to tracing backends.

### Safe Tracing Rules

- Attach only necessary correlation IDs, stages, operators, partition groups, and outcomes to spans.
- Never put raw event payloads, emails, phone numbers, tokens, or full customer IDs into span attributes.
- Use opaque references or keyed hashes when correlating traces with subjects; protect the hashing key.
- Redact URL paths/queries, HTTP headers, and exception fields before export.
- Restrict trace viewing permissions and enforce trace store retention.
- Sampling can apply to debug traces, yet must never replace mandatory audit events.

### Logs and DLQs

DLQs typically preserve raw payloads for debugging and replay. This concentrates failed records—sometimes including secrets or malformed payloads. Restrict read/export access, enforce TTLs, encrypt, and redact; when raw payloads must be preserved for investigation, restrict access tightly and bound retention.

Error logs should record `errorCode`, `stage`, `schemaVersion`, `eventRef`, and `requestId`. When payloads are needed for reproduction, place them in a dedicated secure quarantine store with short retention and audit every access.

## 13. Encryption, Partitioning, and Data Isolation

Retention and deletion work only when data stays protected throughout its lifetime.

### Encryption

- Encrypt in transit across sources, operators, brokers, state stores, sinks, and observability backends.
- Encrypt at rest across disks, snapshots, backups, and DLQs.
- Separate key management from data; scope keys per tenant/dataset and rotate under control.
- Never log plaintext during decryption or state dumps; restrict debug access to decrypted data.
- Account for temporary copies, local spill, swap, and crash dumps in your threat model.

Encryption does not replace access control. Any service identity authorized to decrypt and read data can still inspect payloads; enforce authorization on both resources and keys.

### Tenant Isolation

In multi-tenant dataflows, every state key, cache entry, queue message, and deletion command must retain trustworthy tenant context. Never trust client-supplied tenant IDs alone; validate tenant from authenticated identities/tokens or trusted ingress metadata.

- Partition state and caches by tenant or namespace with ownership checks.
- Enforce tenant boundaries on read, write, and delete paths alike.
- Prevent tenant A's deletion request from deleting tenant B's keys via key collisions.
- Separate quotas, retention policies, and audit scopes across tenants when contracts differ.
- Test cross-tenant reads/writes/deletes and cache key collisions.

### Resource Limits for Retention Jobs

Retention cleanup consumes CPU, I/O, network, and storage transactions. Aggressive cleanup jobs can starve the main pipeline.

- Run cleanup in bounded, rate-limited batches.
- Prefer partition/range deletes where storage supports them over full-dataset scans.
- Isolate executors or resource budgets for cleanup vs. active processing paths.
- Monitor deletion backlogs, cleanup throughput, and storage compaction lag.
- Support pause/resume and checkpointed retries so cleanup resumes cleanly after failures.

## 14. Metrics and Lifecycle Evidence

Monitor both retained data volumes and cleanup/deletion progress. Never attach user IDs, event IDs, or raw keys as metric labels.

| Metric | Meaning | Signal to investigate |
| --- | --- | --- |
| `state_entries{operator}` | Active state entries | Unbounded growth or failure to drop after expiry. |
| `state_expired_total{operator}` | Logically expired entries | Stays flat despite prolonged state inactivity. |
| `state_cleanup_lag_seconds{operator}` | Delay between expiry and physical cleanup | Cleanup backlog or slow compaction. |
| `deletion_requests{status}` | Requests by status | Prolonged growth in pending/partial requests. |
| `deletion_target_failures{target,error_type}` | Failures by target and error category | A sink, checkpoint, or DLQ rejecting deletes. |
| `deletion_completion_seconds` | Time from request to completion | Exceeding internal deletion SLAs. |
| `expired_records_in_dlq` | DLQ records past retention | DLQ cleanup stalled or misconfigured. |
| `audit_events_written_total` | Audit events persisted | Audit sink lag or write failures. |
| `audit_pipeline_lag_seconds` | Delay shipping audits to storage | Audit trail falling behind real time. |

Use low-cardinality labels such as `operator`, `target`, `status`, `error_type`, and `environment`. Specific `requestId` and `subjectRef` values belong in access-controlled secure logs or audit records.

### Deletion Receipts

A deletion receipt may record request ID and deletion epoch; handled scope/dataset targets; per-target status, completion time, and verification method; backups still within retention; exceptions/holds; and hashes/references to evidence without raw payloads.

A receipt proves the workflow ran against known targets; it does not by itself prove unknown copies outside lineage vanished. State verification scope and limits transparently.

## 15. Testing Retention, Deletion, and Auditing

Testing must span normal paths, retries, restarts, and restores. Unit-testing an `isExpired()` helper is insufficient to prove data disappears across the graph.

### TTL Tests

- Entries before expiry remain readable; at expiry boundary they become expired per defined convention.
- Absolute TTLs do not refresh on updates; inactivity TTLs refresh properly on valid activity.
- Event-time TTLs handle late events and watermarks per policy.
- Processing-time TTLs remain unaffected by payload timestamps.
- Clock skew, timezones, daylight saving transitions, and replays do not unexpectedly extend TTLs.
- Expired state is never returned while awaiting physical cleanup.

### Deletion Propagation Tests

- Delete a subject across all operator state, sinks, caches, indices, retries/DLQs, and replicas.
- Submit the same `deletionRequestId` repeatedly; final state stays identical with no extra side effects.
- Crash after partial target completion; retries resume pending targets cleanly.
- Stale events arriving after a tombstone do not recreate deleted state.
- Checkpoints taken before deletion do not resurrect deleted state.
- Restoring an older backup replays the deletion ledger before admitting traffic.
- Cross-tenant deletion requests are denied.

### Audit Tests

- Both allow and deny decisions emit audit events per policy.
- Audit events contain actor/action/resource/time/outcome/request ID.
- Tokens, passwords, raw payloads, and PII never appear in audits, debug logs, or traces.
- Trace sampling never drops mandatory audit events.
- Audit writers cannot update/delete historical records; graph operators cannot read/export out-of-scope audits.
- Audit sink outages trigger alerts and bounded buffering/retries without silent drops.

### Recovery Tests

- Halt the graph mid-deletion and restart; the deletion ledger resumes cleanly.
- Restore pre-deletion and post-deletion checkpoints and verify identical final outcomes.
- Kill a cleanup job mid-batch; retries do not mistakenly delete newer-generation data.
- Replication lag and compaction delays do not mark workflows complete prematurely.

## 16. Java Example: Structured Access Auditing

Audit writers accept normalized events and are append-only. Authentication and authorization run before invoking the writer; audits record decisions and outcomes rather than deciding access themselves.

```java
import java.time.Clock;
import java.time.Instant;

record AccessAuditEvent(
        String auditEventId,
        Instant occurredAt,
        String actorRef,
        String action,
        String resourceType,
        String resourceRef,
        String decision,
        String policyVersion,
        String outcome,
        String requestId,
        String reasonCode) {}

interface AuditSink {
    void append(AccessAuditEvent event);
}

final class AuditedStateReader {
    private final AuditSink audit;
    private final Clock clock;

    AuditedStateReader(AuditSink audit, Clock clock) {
        this.audit = audit;
        this.clock = clock;
    }

    void recordReadDecision(
            String auditId,
            String actorRef,
            String stateRef,
            String requestId,
            String policyVersion,
            boolean allowed) {
        audit.append(new AccessAuditEvent(
                auditId,
                clock.instant(),
                actorRef,
                "READ_STATE",
                "keyed-state",
                stateRef,
                allowed ? "ALLOW" : "DENY",
                policyVersion,
                "NOT_EXECUTED",
                requestId,
                allowed ? "POLICY_MATCH" : "INSUFFICIENT_PERMISSION"));
    }
}
```

This illustrates the schema and audit call site. `recordReadDecision` records only the authorization decision, so `outcome` is `NOT_EXECUTED`; to capture whether the subsequent read succeeded or failed, emit a follow-up outcome audit event tied to the same `requestId`. In production, inject clocks for testability; audit sinks require durable appends, bounded retries/buffers, and alerts on write failures. If policy mandates fail-closed, abort sensitive operations when audits cannot be written; if fail-open is permitted, back it with an approved risk decision and reconciliation. Never pass raw `stateRef` if it embeds direct identifiers.

## 17. Access Control and Secrets Across the Lifecycle

Retention jobs and deletion workers often hold broad privileges. They inspect sensitive metadata and purge multiple copies, so govern them as privileged workloads.

### Service Identities

- Give each workload a distinct identity; never share one admin service account across sources, sinks, audits, and deletions.
- Scope grants by action/resource; delete permission must not implicitly grant permission to read/export full payloads.
- Separate permissions to request, approve, and execute deletions when risk requires separation of duties.
- Revoke permissions when jobs/services retire; periodically audit unused identities.

### Secret Handling

- Fetch credentials from a secret manager/workload identity at runtime startup or rotation.
- Keep tokens/passwords out of graph YAML, command lines, logs, traces, metrics, and exceptions.
- Never pass secrets inside event payloads or message headers unless required by protocol and properly secured.
- Rotate keys/credentials so consumers update without logging secrets.
- When deleting a tenant/dataset, review dedicated keys, key caches, and key backups under crypto-erasure policies.

### Debug and Break-Glass Access

Accessing production payloads for debugging should be time-bounded exceptions: require a ticket/reason, approver, narrow scope, expiration timer, and audit events. Grant temporary access and revoke automatically rather than leaving broad standing privileges for convenience.

## 18. Operating Retention and Deletion Workflows

### When Retention Policies Change

1. Identify affected datasets, state stores, backups, and consumers.
2. Verify duration changes will not break replay/recovery or downstream SLAs.
3. Version the policy and audit the author/approver.
4. Roll out target by target, watching cleanup lag and storage impact.
5. Verify checkpoint/restore paths under the updated policy.
6. Reconcile results and retain policy versions to explain historical decisions.

### When a Deletion Request Arrives

1. Authenticate caller and verify deletion authority.
2. Resolve subject/key/tenant and construct a deletion plan from lineage.
3. Persist request ID, epoch, and target list.
4. Block or version new data to prevent stale state resurrection.
5. Delete live state, sinks, caches, indices, retries/DLQs, and replicas.
6. Take a fresh checkpoint or update the deletion ledger for restores.
7. Track backups against retention; never report physical deletion earlier than guaranteed.
8. Verify each target and issue a receipt stating clear scope/exceptions.

### When Audit/Trace Stores Fail

- Inspect audit queues/buffers, write errors, and replication lag.
- Preserve an encrypted, quota-bounded local spool if supported by the architecture.
- Never silently disable audits or fall back to broader-access general logs.
- If unable to write audits, enforce the defined fail-open/fail-closed policy per action.
- Upon recovery, replay buffered audits in sequence and check for gaps/duplicates.

## 19. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Setting TTL only at the sink | Operator state and checkpoints still retain data | Maintain a graph-wide inventory and lineage. |
| Confusing watermarks with physical deletion | Closed windows still occupy state/backups | Separate event-time cleanup from storage retention. |
| Anchoring TTL to replay time | Replays accidentally extend old data lifetimes | Preserve original event/ingest timestamps per policy. |
| Deleting live state while ignoring checkpoints | Restores resurrect deleted data | Fresh snapshots or post-restore deletion ledger. |
| Tombstones expiring before offline consumers | Offline consumers miss delete markers | Size marker retention to max outage or reconcile. |
| Non-idempotent delete requests | Retries fail or delete newer-generation data | Request IDs, deletion epochs, and per-target state. |
| Logging full payloads/exceptions | Creates sensitive copies outside retention plans | Field allowlists, redaction, and secure quarantine. |
| Using sampled traces as audits | Missing trails for unsampled accesses | Independent, unsampled audit events per policy. |
| Sharing pipeline admin privileges on audit stores | Operators can alter or wipe evidence | Separate storage/identities and append-only stores. |
| Keeping DLQs indefinitely | Poison payloads become permanent data stores | TTL, redaction, access reviews, and unresolved counters. |
| Unbounded cleanup scans | Deletions starve graphs/storage | Batched/rate-limited deletes, budgets, and checkpointed jobs. |
| Claiming deletion complete while backups remain | Claims exceed actual guarantees | Document backup retention and restore deletion workflows. |

## 20. Retention Exceptions, Holds, and End of Lifecycle

Data may occasionally need to be kept beyond standard TTLs due to incidents, investigations, disputes, or approved requests. Manage exceptions as explicit states with clear scopes and review dates.

### Retention Holds

- Bind holds to specific datasets/subjects/timeframes, approvers, reasons, and start timestamps.
- Pause deletion strictly within the required scope; never disable TTL across the whole graph.
- Assign an owner responsible for reviews and expiration/re-evaluation dates.
- Audit creating, modifying, extending, or lifting holds.
- Once lifted, return data to the deletion queue and track progress under policy.

### Derived Data

Aggregates or features can still link back to subjects if groups are small or mappings/keys persist. Evaluate re-identification risk before considering aggregates anonymized. When deletion policies cover derived data, lineage must identify related aggregates, feature stores, indices, and model inputs; remediation may require recomputing, subtracting/retracting contributions, or expiring batches.

### Audit Data Also Requires Retention

Do not keep access audits forever merely because they are audits. Define purpose, minimal fields, retention duration, archive/deletion mechanisms, and authorized roles. At expiry, delete or anonymize per policy; if proof of prior deletion actions is needed, receipts should hold minimal request/target statuses rather than deleted payloads.

## 21. Implementation Checklist

**Inventory and policy**

- [ ] Inventory sources, queues, operator state, checkpoints, changelogs, sinks, caches, DLQs, backups, logs, traces, and audit stores.
- [ ] Assign owner, purpose, classification, schema/version, and retention rule to each dataset.
- [ ] Define TTL clocks/anchors; separate event time, ingestion time, and processing time.
- [ ] Distinguish logical expiry, logical deletion, and physical deletion guarantees.
- [ ] Define exception/hold policies and review dates.

**State and deletion**

- [ ] Configure TTL/cleanup on keyed/window/join state matching semantics.
- [ ] Ensure read paths never return expired state while awaiting physical cleanup.
- [ ] Cover sources, state, checkpoints, changelogs, sinks, caches, replicas, DLQs, and derived data in deletion lineage.
- [ ] Size tombstone retention for offline consumers; reconcile consumers that miss markers.
- [ ] Support ID/epoch, idempotency, per-target status, and receipts on deletion requests.
- [ ] Replay the deletion ledger when restoring old checkpoints/backups before serving traffic.

**Access trails and protection**

- [ ] Emit audit events with actor/action/resource/time/decision/outcome/request ID.
- [ ] Separate audits from debug logs and distributed traces; never substitute trace sampling for audits.
- [ ] Strip/redact payloads, credentials, tokens, and PII via allowlists.
- [ ] Enforce append-only audit stores, separated roles, and integrity checks.
- [ ] Enforce least privilege, rotation, and revocation on service identities and secrets.
- [ ] Enforce tenant boundaries across read, write, and delete paths.

**Operations and verification**

- [ ] Bound cleanup/deletion jobs with batches, rate limits, retries, and pause/resume.
- [ ] Track metrics for state counts, expiry, cleanup lag, deletion backlogs/failures, and audit pipeline lag.
- [ ] Test TTLs, deletion propagation, audit leakage, restarts/restores, and cross-tenant isolation.
- [ ] Accurately reflect backups still within retention in receipts and restore runbooks.
- [ ] Document procedures for audit sink outages and break-glass access.

## 22. Self-Check Questions

**Question 1.** Why is deleting a row in the sink insufficient to claim data has been removed from a dataflow?

**Answer:** Data may remain in source logs, queues, keyed/window state, checkpoints, changelogs, caches, DLQs, replicas, backups, or observability stores.

**Question 2.** How does TTL anchored to event time differ from ingestion time?

**Answer:** Event-time TTL tracks when the business event occurred; ingestion-time TTL tracks when the pipeline received it. Replays and late events separate the two anchors.

**Question 3.** Does a watermark passing window end mean state has been physically deleted?

**Answer:** No. Watermarks advance event-time progress and cleanup eligibility; physical cleanup may run later, and snapshots/backups may still retain state.

**Question 4.** Why can an old checkpoint resurrect deleted data?

**Answer:** Snapshots may hold pre-deletion state. Restores require fresh snapshots or replaying the deletion ledger before admitting traffic.

**Question 5.** What factors determine minimum tombstone retention?

**Answer:** Maximum consumer offline/lag duration, replication delay, and reconciliation capabilities; markers expiring before consumers catch up cause missed deletions.

**Question 6.** What properties make a deletion request safe to retry?

**Answer:** Unique request ID, deletion epoch/version, per-target status tracking, and idempotent operations.

**Question 7.** Why can distributed traces not replace security audits?

**Answer:** Traces may be sampled and focus on latency/paths; audits must capture access/privilege actions per coverage policy with actor/resource/outcome.

**Question 8.** Which fields should be excluded from audit and debug logs?

**Answer:** Tokens, passwords, private keys, session cookies, raw payloads, and unnecessary PII; use references/allowlists and redaction.

**Question 9.** What should the system do when the audit sink is temporarily unavailable?

**Answer:** Follow the defined fail-open/fail-closed policy per action; apply bounded buffering/retries, alert, and reconcile gaps. Never silently disable audits.

**Question 10.** Why do audit logs also need a retention policy?

**Answer:** Audit logs can hold sensitive metadata and pose risk if retained indefinitely; define purpose, minimal fields, retention, and dedicated access controls.

## Key Takeaways

- Dataflows create multiple copies: sources, queues, operator state, checkpoints, changelogs, sinks, caches, DLQs, backups, logs, and traces.
- Retention policies must specify scope, purpose, clock, duration, action, propagation, exceptions, and verification.
- Event time, ingestion time, and processing time carry distinct semantics; replays must not accidentally extend retention.
- Logical TTL expiry differs from physical cleanup; watermarks do not guarantee bytes are erased.
- Deletions must propagate across state, sinks, replicas, caches, DLQs, checkpoints, and backup/restore paths.
- Tombstones must outlive consumer outages; deletion requests require IDs/epochs, idempotency, and per-target tracking.
- Audits, debug logs, and distributed traces serve different roles; trace sampling never replaces auditing.
- Access audits retain only necessary metadata, omitting credentials and sensitive payloads; audit stores require append-only semantics and separated roles.
- Cleanup jobs also require bounded resources, metrics, retries, and restart/restore testing.
- Deletion receipts must honestly report verification scope and any remaining backups or exceptions.

A dataflow manages data lifecycles well when **it knows where data lives, why it is kept, who can access it, and how every copy is handled upon expiration or deletion requests**. Access trails must be thorough enough to investigate privileged actions without becoming an indefinite copy of sensitive data.
