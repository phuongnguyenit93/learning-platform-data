# Auditing Restarts and Operator Actions in Spring Batch

## Lesson Objectives

A Spring Batch job processing 35 million transactions fails on partition 19. At 03:15, an operator clicks **Restart** on the dashboard. The UI reports “command sent,” yet minutes later two new `JobExecution`s appear, an old worker is still running, and downstream receives duplicate messages. After the incident, the engineering team needs to know: **who issued the command, under what permissions, targeting which execution, whether the command actually took effect, and whether data was written twice?**

A single `Restart requested` log line or a final `COMPLETED` status cannot answer these questions. The dashboard may have returned HTTP 202, or `JobOperator.restart` may have returned an execution ID—or timed out after `JobRepository` already persisted a new execution. Remote workers may keep processing after losing manager connectivity. You therefore need a **durable, structured audit trail linking control intent to `JobRepository`, worker progress, and business effects**.

**Auditing restarts and operator actions** means recording batch management operations across their full lifecycle: **request → authn/authz → durable intent persistence → dispatch → framework response → observed outcome → business reconciliation**.

This lesson belongs to the **Observability** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed processing; measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating jobs according to real resources.

After this lesson, you will be able to:

- Distinguish audit events, application logs, traces, metrics, `JobRepository`, and the business ledger.
- Define audits for `start`, `stop`, `restart`, `abandon`, replay, backfill, checkpoint repair, and policy changes.
- Record `actor`, `approvalId`, `actionId`, `idempotencyKey`, `jobInstanceId`, `jobExecutionId`, and business period accurately.
- Avoid conflating **command accepted**, **dispatch**, **`JobExecution` `COMPLETED`**, and **business correctness**.
- Design command state tables and append-only audit events in PostgreSQL.
- Illustrate Spring Batch 5.x Java code invoking `JobOperator` with a durable policy/audit boundary.
- Handle races across controllers, `JobRepository`, remote workers, and message brokers.
- Protect audits with IAM, retention, tamper evidence, schema versioning, and sensitive-data rules.
- Test crash windows, implement metrics/trace correlation, and run incident investigation runbooks.

## 1. What Is Operator Action Auditing?

An **operator action** is any human or automated action that alters batch lifecycle state: starting, stopping, restarting, abandoning, replaying, or modifying a coordination policy.

Audits must answer six questions:

| Question | Minimum information |
| --- | --- |
| **Who?** | Principal/service identity, actor type, on-behalf-of |
| **What?** | Command type, target job/instance/execution |
| **When?** | UTC timestamp, action sequence, source system |
| **Why?** | Reason, incident/ticket, and business justification |
| **Authorized?** | Authz decision, policy version, approval reference |
| **Outcome?** | Dispatch result, `JobRepository` observation, business reconciliation |

For instance, an audit record containing only `operator=alice, action=restart, time=03:15` misses: **which execution** was restarted, which business period, whether it was approved, and whether `JobOperator` created a new execution.

### Audit Is History, Not a Single Current Status

One command can emit multiple events:

~~~text
ACTION_REQUESTED
AUTHORIZATION_APPROVED
POLICY_CHECK_PASSED
COMMAND_DURABLY_ACCEPTED
DISPATCH_STARTED
FRAMEWORK_RESPONSE_OBSERVED
JOB_EXECUTION_OBSERVED
BUSINESS_RECONCILIATION_PASSED
ACTION_FINALIZED
~~~

If the response times out, append `DISPATCH_OUTCOME_UNKNOWN`. Never overwrite the `REQUESTED` event with `COMPLETED` and erase history.

## 2. How Audits Differ from Logs, Traces, Metrics, and `JobRepository`

| Source | Purpose | Insufficient to prove |
| --- | --- | --- |
| **Audit ledger** | Who/authorized/requested and control outcomes | Full DB locks/worker execution internals |
| **Application logs** | Debugging and execution diagnostics | Durability, completeness of every action, immutability |
| **Distributed tracing** | Linking spans across services | Retaining every action under sampling/retention |
| **Metrics** | Rates/latencies/error ratios/SLOs | Actor, reason, and approval of a specific action |
| **Spring Batch `JobRepository`** | Job/Step statuses, checkpoints, metadata | Operator identity, authorization, and justification |
| **Business ledger/outbox** | Transaction commits, idempotent event effects | Security policies/approvals |
| **Scheduler logs** | Triggers/misfires/dispatches | Restart checkpoints and business correctness |

Querying `BATCH_JOB_EXECUTION.STATUS='COMPLETED'` does not tell you which operator clicked restart. Auditing `COMMAND_ACCEPTED` does not tell you the job finished. Always **correlate the appropriate sources of truth**, never treating one table as complete proof.

## 3. Operations Requiring Audit

| Operation | Target | Risk |
| --- | --- | --- |
| `START_JOB` | Job + identifying params | Wrong `businessDate`, duplicate instance creation |
| `RESTART_EXECUTION` | Failed/Stopped `JobExecution` | Replaying chunks/side effects |
| `REQUEST_STOP` | Running `JobExecution` | In-flight chunks/remote workers may still commit |
| `ABANDON_EXECUTION` | An execution per runbook | Cuts off normal restart path |
| `BACKFILL_PERIOD` | Past business period | Mixing sources, mutating published data |
| `REPLAY_MESSAGE` | DLQ/request/event | Duplicate downstream side effects |
| `RELEASE_QUARANTINE` | Business run/data | Publishing unvalidated data |
| `PUBLISH_OUTPUT` | Output manifest | Consumers seeing a partial dataset |
| `CHANGE_CONCURRENCY` | Thread/pool/partition count | DB saturation, changed mapping |
| `CHANGE_RETRY_POLICY` | Retry/skip/backoff | Retry storms, silently missing records |
| `CHANGE_SCHEDULE` | Cron/cutoff/recovery window | Dropped or duplicated processing cycles |
| `REPAIR_CHECKPOINT` | `JobRepository`/`ItemStream` state | Large data impact, privileged operation |
| `OVERRIDE_POLICY` | Approval/cutoff business rule | Compliance and audit exposure |

These names form an **application operation catalog**, not the Spring Batch API itself.

Automation is also an actor: auto-restart daemons, cron controllers, Kubernetes operators, or system recovery bots. Record the specific service identity and policy version, never just `actor=SYSTEM`.

## 4. Lifecycle: Request Does Not Equal Job Completion

~~~mermaid
flowchart TD
    U["Human / automation"] --> AU["Authenticate and authorize"]
    AU --> POL{"Policy gate"}
    POL -->|Deny| DEN["Audit DENIED"]
    POL -->|Allow| DB["Persist command intent + audit"]
    DB --> D["Dispatcher"]
    D --> OP["JobOperator"]
    OP --> RES{"Framework response"}
    RES -->|Execution ID| ACK["Audit RESPONSE_OBSERVED"]
    RES -->|Timeout| UNK["Audit DISPATCH_UNKNOWN"]
    ACK --> OBS["Observe JobRepository/workers"]
    UNK --> OBS
    OBS --> VALID["Business reconciliation"]
    VALID --> FIN["Append FINAL OUTCOME"]
~~~

These milestones are **distinct**:

1. **REQUESTED:** actor submits intent.
2. **APPROVED/DENIED:** policy, authorization, and approval checks.
3. **ACCEPTED:** durable command intent is persisted.
4. **DISPATCHING:** preparing/invoking the framework command.
5. **FRAMEWORK_RESPONSE:** method returns an execution ID, boolean, or exception.
6. **EXECUTION_OBSERVED:** `JobRepository` shows a concrete execution/step state.
7. **BUSINESS_VERIFIED:** outputs, events, and side effects are reconciled.

HTTP `202 Accepted` typically confirms only that the request was accepted/queued. Never treat it as evidence of `JobExecution` `COMPLETED`.

## 5. State Machine for a Command

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: Authorization/policy deny
    REQUESTED --> APPROVED: Validation pass
    APPROVED --> DISPATCHING: Durable claim
    DISPATCHING --> DISPATCHED: Framework response observed
    DISPATCHING --> UNKNOWN: Timeout/uncertain
    DISPATCHING --> REJECTED: Confirmed framework rejection
    UNKNOWN --> DISPATCHED: Reconciled execution exists
    DISPATCHED --> RUNNING: JobExecution observed
    RUNNING --> COMPLETED: Job + business validation pass
    RUNNING --> FAILED: Execution/reconciliation failed
    DENIED --> [*]
    REJECTED --> [*]
    COMPLETED --> [*]
    FAILED --> [*]
~~~

This is an **application** state machine, not a Spring Batch enum. Key points:

- `UNKNOWN` means **we do not yet know whether the command took effect**, not “definitely did not.”
- `DISPATCHED` differs from `RUNNING`; `RUNNING` differs from `COMPLETED`.
- A `JobExecution` can be `COMPLETED` while business validation or file publication still `FAIL`s.
- `DENIED` by permissions/policy differs from `REJECTED` by the framework.
- Retrying dispatch from `UNKNOWN` requires **reconciliation** first to avoid duplicate actions.

## 6. Identity and Correlation: Using the Right ID Type

| ID | Role |
| --- | --- |
| `actionId` | Stable identity of a logical operator command |
| `idempotencyKey` | Prevents re-submitting the same command on HTTP/network retries |
| `requestId` | Identity of one HTTP/API attempt; may change across retries |
| `traceId` | Links spans; may be missing under sampling |
| `approvalId` | Scoped and time-bound approval |
| `actorId` | Verified principal/service identity |
| `jobName` | Job definition |
| `jobInstanceId` | Logical instance by job name + identifying params |
| `oldJobExecutionId` | Attempt being restarted/stopped |
| `newJobExecutionId` | New attempt created by the framework upon restart |
| `stepExecutionId` | Specific worker step attempt |
| `businessRunId` | Domain identity spanning executions |
| `partitionName` | Logical input scope, not hostname |
| `sourceVersion` | Immutable input snapshot |
| `messageCorrelationId` | Matches requests/replies; not business idempotency by default |

**Never use `JobExecution` ID as a business event idempotency key** because it changes on restart. Never use `traceId` as `actionId` if traces can be sampled out or replaced across retries.

## 7. Authentication, Authorization, and Approvals

A production restart command requires:

- Trustworthy SSO/OIDC/mTLS/service-account identity.
- RBAC/ABAC scoped by environment, job name, business period, and operation.
- Reason and incident/ticket reference for high-risk actions.
- Scoped, expiring approvals; two-person rule for abandon, cutoff bypass, checkpoint repair, or financial replay.
- Auditing `DENIED` attempts per security policy without leaking sensitive details.
- Re-checking `JobRepository` and ownership **right before dispatch**, rather than relying on stale state from approval time.

### Illustrative Permissions

| Role | Start nonprod | Restart prod failed | Stop prod | Abandon/repair |
| --- | --- | --- | --- | --- |
| Developer | By scope | No by default | No by default | No |
| Operator | By scope | Conditional | Per policy | High-level approval |
| Incident commander | Per incident | Per incident | Per incident | May require two-person |
| Recovery bot | Job allow-list | Transient within window | Limited | No by default |
| Auditor | Read-only | No | No | No |

**Never trust a client-supplied `X-User` header**. Actor identity must come from the security context or verified gateway. Approval `APR-123` for restarting execution #8100 must never be reused to abandon execution #9100.

## 8. Structured Event Schema

~~~json
{
  "schemaVersion": 1,
  "actionId": "example-uuid",
  "eventSequence": 3,
  "eventType": "DISPATCH_STARTED",
  "occurredAt": "2026-11-26T03:15:02.345Z",
  "operation": "RESTART_EXECUTION",
  "actor": {
    "principal": "ops-alias-17",
    "type": "HUMAN",
    "authnMethod": "SSO"
  },
  "authorization": {
    "decision": "ALLOW",
    "policyVersion": "batch-ops@12",
    "approvalId": "APR-123"
  },
  "target": {
    "jobName": "settlementJob",
    "jobInstanceId": 7021,
    "oldExecutionId": 8100,
    "businessRunId": "settlement-2026-11-25-v1"
  },
  "reasonCode": "TRANSIENT_DB_FAILURE",
  "requestId": "request-example",
  "traceId": "trace-example"
}
~~~

IDs are **illustrative only**. Production systems should use standard UUIDs and organizational actor IDs without storing raw tokens or PII.

`ACTION_REQUESTED` captures the **initial intent**. When `JobRepository` confirms a new execution, append `EXECUTION_OBSERVED`—**never overwrite** `REQUESTED`.

## 9. Current Command State vs. Append-Only Event History

An audit system can split:

1. `operator_action` holding **current state** for fast queries by dispatchers and reconcilers.
2. `operator_audit_event` holding all **immutable events** for auditing.

~~~mermaid
flowchart LR
    R["Operator request"] --> C[("operator_action state")]
    C --> E[("operator_audit_event append-only")]
    C --> D["Dispatcher"]
    D --> J[("Spring Batch JobRepository")]
    J --> REC["Reconciler"]
    REC --> E
    REC --> C
    E --> SIEM["Archive / SIEM"]
~~~

If you only `UPDATE` one row from `REQUESTED` to `COMPLETED`, you lose history of `DENIED`, timeouts, and dispatch retries. If you store only raw events without a projection/index, the dispatcher struggles to find `UNKNOWN` actions needing recovery. The two structures complement each other.

## 10. PostgreSQL Schema for Commands and Events

~~~sql
CREATE TABLE operator_action (
    action_id UUID PRIMARY KEY,
    environment TEXT NOT NULL,
    operation TEXT NOT NULL,
    idempotency_scope TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    actor_type TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    incident_id TEXT,
    approval_id TEXT,
    job_name TEXT NOT NULL,
    job_instance_id BIGINT,
    target_execution_id BIGINT,
    business_run_id TEXT,
    source_version TEXT,
    identifying_params_digest CHAR(64),
    state TEXT NOT NULL,
    new_execution_id BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    version BIGINT NOT NULL DEFAULT 0,
    UNIQUE (
        environment, operation,
        idempotency_scope, idempotency_key
    )
);

CREATE TABLE operator_audit_event (
    audit_event_id BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    action_id UUID NOT NULL
        REFERENCES operator_action(action_id),
    event_seq INTEGER NOT NULL CHECK (event_seq > 0),
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_id TEXT NOT NULL,
    payload JSONB NOT NULL,
    prev_event_hash CHAR(64),
    event_hash CHAR(64),
    UNIQUE (action_id, event_seq)
);

CREATE INDEX idx_operator_action_target
    ON operator_action (
        environment, job_name, target_execution_id
    );

CREATE INDEX idx_operator_action_pending
    ON operator_action (state, updated_at);

CREATE INDEX idx_operator_audit_time
    ON operator_audit_event (occurred_at, audit_event_id);
~~~

### Rules

- `operator_action` can `UPDATE` `state`/`version` via optimistic locking.
- `operator_audit_event` permits `INSERT` only for the application role; this account must not have `UPDATE`/`DELETE` privileges on history.
- Hash columns are placeholders; **you do not have a hash chain** until canonical hashing, verification, and external anchoring are implemented.
- `new_execution_id` stays `NULL` until framework/reconciler evidence confirms it.
- One action can have multiple dispatch attempts and observed events.

## 11. Durable Request and Audit Event in the Same Transaction

Upon receiving a new request, persist command intent and the `REQUESTED` audit event in the same database transaction:

~~~sql
BEGIN;

INSERT INTO operator_action (
    action_id, environment, operation,
    idempotency_scope, idempotency_key,
    actor_id, actor_type, reason_code, incident_id,
    approval_id, job_name, job_instance_id,
    target_execution_id, business_run_id,
    source_version, identifying_params_digest, state
)
VALUES (
    :actionId, :environment, :operation,
    :scope, :idempotencyKey,
    :actorId, :actorType, :reasonCode, :incidentId,
    :approvalId, :jobName, :jobInstanceId,
    :targetExecutionId, :businessRunId,
    :sourceVersion, :paramsDigest, 'REQUESTED'
);

INSERT INTO operator_audit_event (
    action_id, event_seq, event_type, actor_id, payload
)
VALUES (
    :actionId, 1, 'ACTION_REQUESTED',
    :actorId, CAST(:sanitizedPayload AS jsonb)
);

COMMIT;
~~~

This is **illustrative SQL with bind parameters**; execute it via real JDBC/Spring transaction management.

If `idempotencyKey` already exists in the same scope, look up the existing action and compare the **request fingerprint**. If the key matches while target/payload differ, return a conflict rather than treating it as the same action.

Persisting durable intent **before** calling `JobOperator` prevents losing all evidence if the JVM dies right after dispatch. Still, a **dual-system gap** remains between the audit DB and `JobRepository` when two resource managers do not commit atomically; a reconciler is still needed.

## 12. Audit Integrity, Retention, and Timestamps

Append-only is an event-storage policy, not a guarantee that a DBA could never tamper with rows. Defense layers include:

- Application DB role restricted to `INSERT`/`SELECT` on audit events—no `UPDATE`/`DELETE`.
- Backups, access logging, and separating operator privileges from audit-storage administration.
- Legal/contractual retention policies; never allow operators to delete their own action history.
- For high integrity, a hash chain with **canonical encoding**, periodic verification, and an external signed/WORM anchor.
- Archives with manifests/checksums enabling end-to-end incident replay.
- Never store passwords, access tokens, full `JobParameters`, or unnecessary PII.
- DB-assigned timestamps for durable persistence time, supplemented with client/request timestamps when helpful.
- `event_seq` to guarantee causal order within **one action**, rather than relying solely on millisecond clocks across multiple JVMs.

For a hypothetical hash chain:

\[
h_i=\mathrm{SHA256}
  (\mathrm{domain}\parallel h_{i-1}\parallel
   \mathrm{canonicalEventBytes}_i)
\]

If a privileged admin can edit the chain and recompute hashes, the chain **is not tamper-proof** without an external anchor. Size protections to your threat model.

### When Is Redaction Needed?

If events involve sensitive business keys/parameters, apply an allowlist and sanitize payloads before saving. A SHA-256 fingerprint over low-entropy inputs can still be brute-forced; consider HMAC per threat model and never treat a plain hash as full anonymization.

## 13. Audit Database and `JobRepository` Do Not Commit Together

Suppose the audit store lives in DB A and Spring Batch's `JobRepository` lives in DB B:

~~~text
T0  Audit DB A commits command ACCEPTED
T1  Dispatcher claims DISPATCHING
T2  JobOperator.restart(#8100)
T3  JobRepository B creates JobExecution #8155
T4  Response network lost
T5  Dispatcher has not written DISPATCHED to DB A yet
~~~

Seeing `DISPATCHING` in DB A and blindly firing another restart causes duplicate commands. No simple JDBC transaction provides atomicity across DB A, DB B, a broker, and external APIs.

### Handling Protocol

1. Persist **durable command intent** before dispatching.
2. Execute a durable claim/conditional transition so only one dispatcher owns the command.
3. Persist audit event `DISPATCH_STARTED`.
4. Call `JobOperator` **outside the audit DB transaction**.
5. Persist the framework response if received; on timeout, transition to `UNKNOWN`.
6. Reconciler queries `JobRepository` and worker/side effects.
7. Retry dispatch only when proven safe, never solely because a timer elapsed.
8. Attach the newly discovered execution to the **original action** instead of spawning a new action due to the lost response.

**`@Transactional` on the audit store does not cover `JobOperator` or business resources**. If commands dispatch through a queue/outbox, the queue itself can redeliver; idempotency and reconciliation remain required.

## 14. Operator Action Idempotency

HTTP clients can resend requests on timeouts, double-clicks, or gateway retries:

~~~text
POST /batch/operator-actions/restart
Idempotency-Key: ops-incident-123-attempt-1

{
  "oldJobExecutionId": 8100,
  "approvalId": "APR-123",
  "reasonCode": "DB_RECOVERED"
}
~~~

An **idempotency key** represents **one logical command**, staying identical across retries of the same request. `(environment, operation, idempotency_scope, idempotency_key)` can carry a unique constraint.

- If the key already exists with the **same normalized request**, return the existing `actionId`/status.
- If the key already exists with a **different target/payload**, return conflict and log a security audit event.
- A new valid restart request after a subsequent `FAILED` run needs its own `actionId`/ticket/approval—never recycle keys and erase history.
- Retain keys long enough to block delayed retries from re-triggering destructive commands.

**Command idempotency is not business writer idempotency**. Double-click protection on the API does not stop workers from double-writing during chunk replay. Business operations need their own ledger and unique event identities.

## 15. Conditional State Transitions So Only One Dispatcher Claims

A controller may dispatch only after winning a database compare-and-set:

~~~sql
UPDATE operator_action
SET state = 'DISPATCHING',
    updated_at = now(),
    version = version + 1
WHERE action_id = :actionId
  AND state = 'APPROVED'
  AND version = :expectedVersion
RETURNING action_id, target_execution_id, version;
~~~

If 0 rows return, the state changed or another dispatcher claimed it. **Never call `JobOperator`** based on a stale `SELECT state`.

In the same DB transaction, append `DISPATCH_CLAIMED` with `eventSeq` assigned under a serializing rule. Never commit state first and try to `INSERT` the audit event in a separate transaction if your invariant forbids missing audit events.

### Old vs. New Fencing

If Controller A claims an action and then hits a GC pause, its lease expires and Controller B reclaims it; A must never overwrite B's status afterward. Include a `claimToken` or `recoveryGeneration` in update predicates. Still, DB fencing cannot cancel a `JobOperator` call that already reached the framework, so **real reconciliation remains mandatory**.

## 16. Java: Dispatcher Using `JobOperator` and a Durable Audit Store

Java 17 / Spring Batch 5.x example. `OperatorActionStore` is an application interface without a concrete implementation here; transactions and policies are the application's responsibility.

~~~java
import java.util.UUID;
import org.springframework.batch.core.launch.JobOperator;

record RestartAction(
        UUID actionId, long oldExecutionId) {}

interface OperatorActionStore {
    // Atomic claim of APPROVED -> DISPATCHING
    // together with append-only audit event.
    boolean claimApprovedAction(UUID actionId);

    // Persist response and event in one DB transaction.
    void recordFrameworkResponse(
            UUID actionId, long newExecutionId);

    // Do not claim the job definitely did not start.
    void recordOutcomeUnknown(
            UUID actionId, String errorCategory);
}

public final class AuditedRestartDispatcher {

    private final JobOperator operator;
    private final OperatorActionStore store;

    public AuditedRestartDispatcher(
            JobOperator operator,
            OperatorActionStore store) {
        this.operator = operator;
        this.store = store;
    }

    public String dispatch(RestartAction action) {
        if (!store.claimApprovedAction(action.actionId())) {
            return "ALREADY_CLAIMED_OR_INVALID_STATE";
        }

        try {
            long newId = operator.restart(
                    action.oldExecutionId());

            store.recordFrameworkResponse(
                    action.actionId(), newId);

            return "DISPATCHED newExecutionId=" + newId;
        } catch (Exception failure) {
            store.recordOutcomeUnknown(
                    action.actionId(),
                    failure.getClass().getSimpleName());

            return "UNKNOWN_RECONCILE_BEFORE_RETRY";
        }
    }
}
~~~

### Limitations to Keep in Mind

- This code **does not** implement authentication, approval, policy, SQL, `JobRepository` lookups, or reconciliation.
- `claimApprovedAction` must be a durable CAS, not a read-then-write.
- Catching `Exception` conservatively marks `UNKNOWN`: an exception might be a clean framework rejection or a response/audit-DB failure; production code should classify by exception type and evidence.
- If `recordOutcomeUnknown` also fails, the action may stay stuck in `DISPATCHING`. The reconciler must scan stale commands.
- If `JobOperator` returned an ID while the audit update threw, the `catch` still marks `UNKNOWN`; under that state you **must never claim the restart failed**.
- Returning `DISPATCHED` is not `JobExecution` `COMPLETED`.
- Spring Batch APIs can evolve across versions; check your actual dependencies and `JobOperator` configuration before use.

**Never hold an audit row lock across a long-running `JobExecution`.** The command-claim DB transaction must close before invoking external calls.

## 17. What Should the Dashboard API Return?

An asynchronous API returns the action identity instead of claiming the job finished:

~~~json
{
  "actionId": "b49356d6-e2ae-4c83-aec4-d1a90e96f92b",
  "operation": "RESTART_EXECUTION",
  "oldExecutionId": 8100,
  "state": "ACCEPTED",
  "statusUrl": "/batch/operator-actions/b49356d6-e2ae-4c83-aec4-d1a90e96f92b"
}
~~~

The UI should separate:

- `ACCEPTED`: durable request persisted in the audit store.
- `APPROVED`: policy/authorization granted.
- `DISPATCHED`: framework response observed.
- `RUNNING`: `JobRepository` shows the new `JobExecution` running.
- `EXECUTION_COMPLETED`: framework execution finished.
- `BUSINESS_VERIFIED`: outputs/side effects passed quality gates.

For `UNKNOWN`, display **“Reconciling — do not auto-resubmit”**. An HTTP 202 is not a final outcome, and a lost HTTP response does not prove the command wasn't saved.

## 18. `JobOperator.restart` and `JobInstance` Identity

`JobOperator.restart(oldExecutionId)` creates a new `JobExecution` for the **same `JobInstance`** when restart is permitted:

~~~text
jobName=settlementJob
businessDate=2026-11-25        [IDENTIFYING]
sourceGeneration=V17           [IDENTIFYING]

JobInstance 7021
  JobExecution 8100 FAILED
  JobExecution 8155 STARTED -> COMPLETED
~~~

Audit records store old execution ID, new execution ID, `JobInstance` ID, and the identifying parameter fingerprint. If an operator changes `run.id=now` to force a launch, a **new `JobInstance`** may be created; audit that new operation as `START_JOB`/`REPROCESS_REVISION` instead of disguising it as a restart.

Business event identities must never use `JobExecution` ID because it changes across attempts. To stay replay-safe, rely on stable business event IDs/source versions and idempotent writers.

## 19. Stop Request Does Not Mean Workers Have Stopped

In Spring Batch, `stop` is typically a cooperative, controlled stop request:

~~~text
03:15 STOP_REQUESTED execution 8100
03:15 JobOperator processes stop request
03:16 StepExecution still processing a long chunk
03:17 Chunk commits/rolls back
03:17 JobExecution STOPPED (if stop completes)
~~~

Audits should record:

- `STOP_REQUESTED`.
- `STOP_DISPATCHED`.
- `STOPPING_OBSERVED`.
- `STOPPED_OBSERVED`.
- `INFLIGHT_WORK_RECONCILED`.

The return value of `JobOperator.stop` (per API/version) **does not prove every worker JVM stopped** or every transaction rolled back.

A Kubernetes kill/`SIGKILL` differs from a graceful stop: audits must record the actual mechanism rather than marking `STOPPED_CLEANLY` just because a pod vanished. If a worker remains stale `STARTED`, follow recovery/ownership runbooks before restarting.

## 20. Abandon and Checkpoint Repair Are High-Risk Operations

`ABANDON_EXECUTION` typically represents a decision not to resume an execution via normal restart. It is not the default fix for transient failures.

Minimum audit fields:

- Reason the execution cannot or should not be restarted.
- Reconciled data/`StepExecution`/checkpoint evidence.
- Senior/two-person approval if required by policy.
- Before/after snapshots and alternative recovery path.
- Affected `JobInstance`/business period scope and downstream impact.

**Never run ad hoc SQL directly against `BATCH_JOB_EXECUTION` or `BATCH_STEP_EXECUTION` to unlock a job**. Whenever repair is truly unavoidable, require a runbook, backup, scope lock, dry-run, sanitized before/after audit, approval, and independent verification.

## 21. Reconciling `JobRepository` When Dispatch Is `UNKNOWN`

A reconciler can:

1. Fetch the old `JobExecution` and `JobInstance` from `JobRepository`/`JobExplorer`.
2. Query new `JobExecution`s belonging to the same `JobInstance`.
3. Compare framework timestamps, status, action ownership, and command correlation.
4. Check whether remote workers/`StepExecution`s are still running.
5. Reconcile checkpoints and business side effects when commit outcomes are unclear.
6. Append `EXECUTION_OBSERVED` along with the evidence source.
7. Transition the action to `DISPATCHED`/`REJECTED` given sufficient proof, or keep `UNKNOWN`.
8. For high-risk commands, escalate if unresolved instead of auto-re-dispatching.

### Be Careful Attributing an Execution to an Action

Seeing an execution start near the command timestamp **does not prove** that command created it if other automation targets the same `JobInstance`. You need target-level ownership, durable action correlation, and linked framework logs/ledgers.

Even a `COMPLETED` execution may still need business reconciliation, since file outputs, outboxes, or external APIs might not yet satisfy the contract.

## 22. Action-Level Idempotency Differs from Target-Level Exclusion

Two operators can submit **two distinct valid idempotency keys** both trying to restart execution #8100:

~~~text
Operator A: action A1, key incident-900-retry-1
Recovery bot: action B7, key auto-recover-900
Both see JobExecution 8100 FAILED
~~~

Per-action unique keys only block **retries of the same request**, not two competing commands targeting **the same target**. Add admission/ownership locking on a logical key such as `environment + jobName + jobInstanceId + operation risk` per policy.

### Durable Locks Are Not Java `synchronized`

Controllers can run across multiple JVMs/pods. `synchronized` in one instance does not protect another. Use database conditional claims, properly managed advisory locks, distributed leases/fencing, or an appropriate coordination mechanism.

Sample auxiliary schema:

~~~sql
CREATE TABLE operator_target_claim (
    environment TEXT NOT NULL,
    job_instance_id BIGINT NOT NULL,
    operation_group TEXT NOT NULL,
    action_id UUID NOT NULL,
    claim_generation BIGINT NOT NULL,
    lease_until TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        environment, job_instance_id, operation_group
    )
);
~~~

This is an application-created table, **not a Spring Batch schema**. Safety depends on the update/reclaim protocol and state reconciliation, not merely the `CREATE TABLE` statement.

### Lease Expiration Does Not Prove the Old `JobOperator` Call Vanished

The old controller may have paused right after calling restart. When a lease expires, the new controller must query `JobRepository` and worker ownership before retrying the command; database fencing only blocks stale status writes—it **cannot undo an external call already sent**.

## 23. Local/Remote Partitioning: Auditing Logical Work Identity

With partitioning, an operator may stop/restart a manager `JobExecution` while multiple worker `StepExecution`s process separate ranges.

~~~mermaid
flowchart TB
    ACT["Action A1: stop JobExecution 8100"] --> M["Manager JobExecution 8100"]
    M --> P0["StepExecution P0 COMPLETED"]
    M --> P1["StepExecution P1 STARTED"]
    M --> P2["StepExecution P2 FAILED"]
    P1 --> W["Remote worker JVM"]
    W --> DB[("Business DB + JobRepository")]
    DB --> REC["Audit outcome reconciler"]
    REC --> ACT
~~~

Audit/evidence should record:

- `jobInstanceId`, `jobExecutionId`, `stepExecutionId`.
- Stable `partitionName` and input range/shard identity.
- `workerInstanceId` per observation, never used as the logical partition identity.
- `sourceVersion`/`inputManifestId`.
- Last confirmed checkpoint/committed business key if contract permits logging.
- Worker status/progress and broker request/reply evidence.
- Stop/restart outcome for each `StepExecution` as needed.

### Key Distinctions

- Manager receiving a stop request **does not** prove an active partition worker rolled back.
- Worker reporting `COMPLETED` **does not** prove the reply reached the manager.
- `StepExecution` status **does not** replace checking business side effects.
- When a worker switches JVMs after restart, logical partition identity must stay constant to trace across the period.
- For file outputs, audits should reference the **validated attempt manifest** chosen by the finalizer, not just a host file path.

An operator restart report must list **which partitions actually re-executed**, rather than assuming from “whole job restarted” that every partition ran again.

## 24. Remote Chunking: Correlation and ACKs Differ from Business Idempotency

Remote chunking involves multiple distinct identities:

~~~text
managerJobExecutionId = 8100
chunkRequestId         = chunk-0051
messageCorrelationId   = corr-e8e
workerDeliveryId       = broker-delivery-934
businessEventId        = payment-event-123
operatorActionId       = operator-a1
~~~

Each ID serves a separate purpose. A reply timeout can occur **after worker DB commit**:

~~~text
Manager sends chunk C51
Worker processes and commits business DB
Worker reply is lost
Manager sees timeout
Operator requests restart
Chunk/business event may be processed again
~~~

The audit should emit `CHUNK_REPLY_OUTCOME_UNKNOWN` with references; the reconciler then checks `JobRepository`, the business ledger, and broker state. Never claim `worker_failed` merely because the manager missed a reply.

**Message correlation ID is not a business idempotency key by default**. After a restart, the same business event may land in a different chunk with a new correlation ID and broker delivery.

## 25. Auditing Identifying `JobParameters` and Source Snapshots

A `JobInstance` is identified by job name and **identifying `JobParameters`**. Example:

~~~text
jobName=settlementJob
businessDate=2026-11-25       [IDENTIFYING]
sourceGeneration=V17          [IDENTIFYING]
cutoffUtc=2026-11-25T17:00Z   [IDENTIFYING]
scheduledAtUtc=...            [NON-IDENTIFYING]
~~~

An operator restart on **the same `JobInstance`** must never silently alter `businessDate` or `sourceGeneration`. Adding an identifying `run.id=now` to “force a launch” usually creates a new `START_JOB`/`REPROCESS_REVISION`, requiring a different audit operation and approval.

### Versioned Fingerprinting

Never hash an unstable `JobParameters.toString()` string. Instead:

1. Allowlist data-affecting identifying keys, excluding secrets.
2. Fix key ordering and type representation.
3. Canonicalize dates/UTC, booleans, numbers, and nulls.
4. Length-prefix or serialize in an unambiguous canonical format.
5. Attach `parameterFingerprintVersion`.
6. Store a SHA-256 fingerprint, or HMAC if your threat model requires it.
7. When `JobOperator` creates a new execution, compare the identifying subset against the original instance.

A hash detects parameter drift; it **does not prove source bytes stayed unchanged**. For file inputs, also require immutable URIs/object generations and checksums; for DB sources, enforce cutoff/watermark/query contracts.

## 26. Trace Context and Structured Logs Across Services

A dashboard action can flow through:

~~~mermaid
sequenceDiagram
    participant UI as Operator UI
    participant API as Control API
    participant A as Audit DB
    participant D as Dispatcher
    participant JR as JobRepository
    participant W as Remote Worker
    participant B as Business DB

    UI->>API: Restart request actionId=A1
    API->>A: REQUESTED/APPROVED
    API-->>UI: 202 actionId=A1
    D->>A: Claim A1
    D->>JR: JobOperator.restart oldExecution=8100
    JR-->>D: newExecution=8155
    D->>A: Dispatch result
    JR->>W: Resume/re-execute Steps
    W->>B: Business updates
    W-->>JR: Step progress/results
    D->>A: Observed execution/reconciliation
~~~

### Suggested Context Fields

- `actionId`: spans API, dispatcher, and reconciler.
- `traceId`/`spanId`: per request/interaction; sampling may omit spans.
- `jobInstanceId`, `jobExecutionId`, `stepExecutionId`: framework context.
- `businessRunId`, `sourceVersion`, `partitionName`: business context.
- `operatorPrincipal`: stored in audits; minimize sensitive data when propagating to logs.
- `requestId`/`messageCorrelationId`: technical transport correlation.

**MDC/`ThreadLocal` does not automatically cross executor threads, broker messages, or remote JVMs**. To trace across workers, explicitly propagate context in headers/`ExecutionContext`/request metadata within security and size limits. Never serialize raw security principals or JWTs for “easier tracing.”

## 27. Structured Log Examples and Phase Separation

Control API log:

~~~text
event=operator_action_requested
actionId=A1
operation=RESTART_EXECUTION
actorType=HUMAN
actorRef=operator-17
jobName=settlementJob
oldJobExecutionId=8100
businessRunId=settlement-2026-11-25-v1
policyDecision=PENDING
~~~

Dispatcher log:

~~~text
event=operator_action_dispatch_finished
actionId=A1
oldJobExecutionId=8100
newJobExecutionId=8155
dispatchOutcome=RESPONSE_OBSERVED
durationMs=147
~~~

Reconciler log:

~~~text
event=operator_action_business_verified
actionId=A1
newJobExecutionId=8155
jobBatchStatus=COMPLETED
partitionCountExpected=24
partitionCountValidated=24
businessKeyMismatch=0
publishedOutputVersion=manifest-v3
~~~

These three logs capture **distinct phases**. Database audit events remain the durable record; logs support operations and search.

### Logging Boundaries

Never log full `JobParameters`/payloads, customer IDs, passwords, or broker credentials. Never store raw SQL containing sensitive bind values in audits. Use sanitized IDs or hashed references per policy.

## 28. Metrics: Measuring Commands and Outcomes Separately

| Suggested metric | Meaning |
| --- | --- |
| `batch_operator_actions_requested_total` | Operator requests received |
| `batch_operator_actions_denied_total` | Authorization/policy denials |
| `batch_operator_actions_approved_total` | Passed policy gate |
| `batch_operator_dispatch_attempts_total` | Dispatcher framework invocations |
| `batch_operator_dispatch_unknown_total` | Uncertain responses |
| `batch_operator_restarts_observed_total` | New restart executions confirmed by evidence |
| `batch_operator_stops_observed_total` | Stop states confirmed by `JobRepository` |
| `batch_operator_actions_reconciled_total` | Actions reaching a final determination |
| `batch_operator_actions_stale_total` | Commands stuck in `UNKNOWN`/`DISPATCHING` |
| `batch_operator_command_latency_seconds` | Request → dispatch latency |
| `batch_operator_reconcile_latency_seconds` | `UNKNOWN` → evidence latency |
| `batch_operator_business_verify_seconds` | Dispatch → business PASS latency |
| `batch_audit_append_failures_total` | Durable audit write failures |
| `batch_audit_integrity_check_failures_total` | Hash/sequence/archive verification failures |
| `batch_operator_policy_override_total` | High-risk override requests |

Names are **illustrative**, not auto-emitted by Spring Batch/Actuator. Outcome metrics should distinguish `ACCEPTED`, `UNKNOWN`, `DENIED`, and business `VERIFIED`.

### Avoiding High Cardinality

Use stable labels like `operation`, `jobName`, `environment`, `outcome`, and `errorCategory`. Never put unbounded `actorId`, `actionId`, `jobExecutionId`, `requestId`, or `businessRunId` into Prometheus labels. Keep exact identifiers in structured logs and audits.

## 29. Dashboard: From Operational Questions to Drill-Down

A well-designed dashboard answers in order:

1. How many operator actions are currently `REQUESTED`/`APPROVED`/`DISPATCHING`/`UNKNOWN`?
2. Are any actions past `maxUnknownAge` without reconciliation?
3. Who overrode restart policies in production?
4. Which `JobInstance`s had multiple restart attempts within a time window?
5. After operator restarts, how many executions reached `COMPLETED` yet failed output validation?
6. Did any new `JobExecution` appear without a matching approved action or scheduler trigger?
7. Did any `STOP` command succeed while workers remained active past the grace period?
8. Did late restarts delay `publishSLA` or create backlog for the next cycle?

Every data point should drill down to the **audit action timeline**, `JobRepository`, `StepExecution`s, logs/traces, business reconciliation, and downstream manifest/outbox evidence.

**Never place a prominent Restart button on the same screen before showing target identity, risk, approval, and action status**; a single accidental click in production can trigger irreversible side effects.

## 30. Security Alerts and Anomaly Detection

Useful alerts:

- Operator attempts `ABANDON_EXECUTION` outside an incident/approval.
- An unauthorized role invokes a production restart.
- Repeated denied actions from the same principal/source.
- Two-person approval reused for a mismatched target.
- Multiple actions targeting the same `JobInstance` in a short burst.
- A `JobExecution` restart appears **without matching action or scheduler evidence**.
- Audit append failures or audit DB going read-only/offline.
- `UNKNOWN` commands overdue for reconciliation.
- `Stop` accepted while workers continue producing business commits past deadline.
- Audit integrity check failure, missing archive, or unauthorized modification.

Security and operations must collaborate: an alert might reflect legitimate auto-recovery or a compromised automation account. Gather scope, actor identity, policy version, and asset impact before concluding.

## 31. Audit Volume and Throughput Scaling

A 30-million-item job does not require **30 million operator audit events**. Operator action auditing differs from per-item processing telemetry.

- Audits record one event for `REQUESTED`/`APPROVED`/`DISPATCHED`/`OBSERVED`/`FINAL` per **operator command**.
- Step/chunk/item progress belongs in metrics and sampled/structured logs.
- Auditable business effects belong in a dedicated **business ledger/outbox**.
- Across many partitions, record summaries and references rather than logging every heartbeat as an audit event.
- Retain **every high-risk operator action** per policy—never sample operator audits arbitrarily.

### Audit DB Capacity

Audit writes increase when automation restarts repeatedly, `JobRepository` hosts many jobs, or detailed events accumulate. Plan for:

- Indexes on actor/job/`actionId`/time without over-indexing and slowing `INSERT`s.
- Time-based partitioning/archival for large audit tables.
- Compliance-driven backups and retention.
- Monitoring latency and connection pools on the audit DB.
- Separate retention for mutable command state vs. immutable event history.
- Ingestion backpressure when SIEM/archive is down; **never drop durable events** merely to shrink a queue.

**Never dump every business record into operator audits**: doing so inflates I/O, cost, and sensitive-data risk without improving operator accountability.

## 32. When Audit Storage Fails: Fail Closed or Degraded?

A critical policy question: should operators be allowed to restart production when the audit DB cannot persist `REQUESTED`?

Options:

| Policy | Fits | Risk |
| --- | --- | --- |
| **Fail closed** for high-risk commands | Financial stop/restart/abandon/replay demanding accountability | Slower recovery during an audit DB outage |
| **Durable local/secondary queue** | Infrastructure guaranteeing intent is not lost | Needs replay/backup/dedup handling |
| **Break-glass** per incident policy | Severe incidents needing immediate recovery | Requires independent approval and mandatory post-audit |
| **Best-effort logging only** | Low-risk operations per policy | Insufficient for critical compliance |

**Never claim something was audited just because `logger.info` succeeded**: logs may not be durable or SIEM may be disconnected. If policy mandates durable auditing prior to action, audit DB failure must **block the action** or invoke an approved break-glass protocol.

### Break-Glass Is Not Skipping History

If your organization permits emergency recovery while the audit DB is down, record the event in a **durable, independently controlled emergency ledger** with incident/actor/approval details, then reconcile/import into the primary audit store preserving provenance. Never let “emergency” become a routine audit bypass.

## 33. Separating Audit Read Access from Execution Privileges

Never grant one role permissions to:

- Restart production jobs.
- Modify approval policies.
- Edit or delete audit events.
- Purge logs or traces.
- Edit `JobRepository` metadata.

Separate duties:

- **Operator:** submits actions within granted scope and views necessary outcomes.
- **Approver:** approves specific risk/targets without auto-executing.
- **Auditor:** read-only across authorized history, zero dispatch access.
- **Audit writer service:** appends events/updates current state per contract, never `DELETE`s history.
- **DB administrator:** administers storage under break-glass and database auditing.
- **Automated recovery:** narrow permissions bound by allowlists, retry budgets, and business windows.

### Reading Audits Is Also Sensitive

Audits can expose operator identities, customer names, business volumes, and system architecture. Enforce row-level/tenant isolation, encryption, access logging, and data minimization per policy. Under regulatory rules, viewing sensitive audit records may itself need auditing.

## 34. Schema Evolution and Event Types

Audits must outlive individual service releases. For example, an event from last year used `restartRequested` while the new system uses `ACTION_REQUESTED`.

Ensure:

- Explicit `auditSchemaVersion`.
- Stable event type definitions and matching schema registry/documentation.
- Additive changes with defaults, or a migration/replay strategy.
- Never change the meaning of `COMPLETED` from “framework completed” to “business verified” under the same event name.
- Avoid arbitrary custom payloads that auditors cannot parse.
- Test that legacy events still render in newer dashboard versions.
- When changing canonical hashing, pin `hashAlgorithmVersion`/`canonicalizerVersion`.
- Audit query reports must show timelines alongside source schema versions, never silently dropping unknown event types.

**An audit event that fails to parse after a deploy is an observability incident**, because accountability history cannot be reconstructed during an investigation.

## 35. Forensic Timeline: Restart Succeeded While Response Vanished

Concrete scenario:

~~~text
03:15:00.100  Operator A submits action A1, restart #8100
03:15:00.120  Audit DB commits ACTION_REQUESTED
03:15:00.170  Policy APPROVED, claimed DISPATCHING
03:15:00.220  Dispatcher calls JobOperator.restart(8100)
03:15:00.310  JobRepository creates JobExecution #8155
03:15:00.330  Dispatcher loses connection before receiving response
03:15:02.000  Dashboard shows DISPATCH_OUTCOME_UNKNOWN
03:15:04.000  Reconciler finds #8155 on JobInstance #7021
03:15:04.100  Audit appends EXECUTION_OBSERVED
03:50:00.000  JobExecution #8155 COMPLETED
03:55:00.000  Business reconciliation PASS
03:56:00.000  Output manifest COMMITTED
03:56:00.100  Action A1 FINALIZED (BUSINESS_VERIFIED)
~~~

**Wrong response:** UI says “restart failed, try again,” and the operator calls `JobOperator.restart(8100)` a second time before re-querying. That can spawn competing actions or confuse operators with an exception because the instance is already running.

**Right response:** leave action A1 in `UNKNOWN`, query `JobRepository`, locate execution #8155 with linking evidence, update the audit timeline, and track to the final business outcome. Never erase the timeout record; it is vital forensic history.

### What If #8155 Cannot Be Proven to Come from Action A1?

Preserve **uncertainty** or escalate per runbook rather than fabricating attribution. Automation B may have fired a restart concurrently; target-level ownership and traces must be strong enough to distinguish them.

## 36. SQL to Trace Actions, Events, and `JobRepository`

Using section 10's schema, query an action's timeline:

~~~sql
SELECT
    a.action_id,
    a.operation,
    a.state AS current_state,
    a.job_name,
    a.job_instance_id,
    a.target_execution_id,
    a.new_execution_id,
    e.event_seq,
    e.event_type,
    e.occurred_at,
    e.actor_id,
    e.payload
FROM operator_action AS a
JOIN operator_audit_event AS e
  ON e.action_id = a.action_id
WHERE a.action_id = :actionId
ORDER BY e.event_seq;
~~~

Find stuck `UNKNOWN` or `DISPATCHING` actions:

~~~sql
SELECT
    action_id,
    job_name,
    job_instance_id,
    target_execution_id,
    state,
    updated_at,
    now() - updated_at AS state_age
FROM operator_action
WHERE state IN ('UNKNOWN', 'DISPATCHING')
  AND updated_at < now() - INTERVAL '5 minutes'
ORDER BY updated_at;
~~~

`5 minutes` is an **illustrative** threshold; tune to P99 dispatch/reconcile latency and incident policy.

### Connecting to `JobRepository`

Spring Batch tables typically follow `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION` per version schema. Prefer reading via `JobExplorer`/repository APIs instead of direct cross-table joins, especially when `JobRepository` lives in another database.

When running read-only SQL for investigation:

- Match the exact schema/version of your Spring Batch deployment.
- Never `UPDATE` metadata to “fix status.”
- Never assume outputs are right solely because `STATUS=COMPLETED`.
- When `JobRepository` and audits reside in separate DBs, cross-source queries are a **logical join**, not a cross-DB transactional snapshot.

### Why Keep Both Timestamps and Event Sequence?

`ORDER BY occurred_at` can misorder events arriving from multiple JVMs with clock skew. `event_seq` assigned within each action preserves causal audit order; timestamps measure lag and cross-system correlation.

## 37. Unit Tests: Policy Deny, Allow, and Idempotency

Unit tests should verify:

1. User lacking production restart privileges → `DENIED`, never dispatched.
2. Approval for execution #8100 cannot be used for #8101.
3. Expired, revoked, or wrong-period approval → `DENIED`.
4. Destructive restart after output publication → requires revision/approval.
5. Idempotency key with same payload → returns existing action.
6. Same key with different payload → `CONFLICT`.
7. `claimApprovedAction` returning `false` → `JobOperator` never invoked.
8. `JobOperator.restart` returning an ID → state `DISPATCHED`, **not** `BUSINESS_VERIFIED`.
9. `JobOperator` timeout → state `UNKNOWN`, no automatic retry.
10. Audit response write failure after framework success → stays `UNKNOWN` and requires reconciliation.

### JUnit 5 + Mockito Example

Minimal unit test for section 16's skeleton:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.*;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.launch.JobOperator;

class AuditedRestartDispatcherTest {

    @Test
    void doesNotDispatchWithoutDurableClaim()
            throws Exception {

        JobOperator operator = mock(JobOperator.class);
        OperatorActionStore store =
                mock(OperatorActionStore.class);

        UUID actionId = UUID.randomUUID();
        when(store.claimApprovedAction(actionId))
                .thenReturn(false);

        var dispatcher =
                new AuditedRestartDispatcher(operator, store);

        String result = dispatcher.dispatch(
                new RestartAction(actionId, 8100L));

        assertTrue(result.contains("NOT_CLAIMED"));
        verify(operator, never()).restart(anyLong());
    }

    @Test
    void recordsFrameworkResponseButNotCompletion()
            throws Exception {

        JobOperator operator = mock(JobOperator.class);
        OperatorActionStore store =
                mock(OperatorActionStore.class);

        UUID actionId = UUID.randomUUID();
        when(store.claimApprovedAction(actionId))
                .thenReturn(true);
        when(operator.restart(8100L))
                .thenReturn(8155L);

        var dispatcher =
                new AuditedRestartDispatcher(operator, store);

        String result = dispatcher.dispatch(
                new RestartAction(actionId, 8100L));

        assertTrue(result.contains("8155"));
        verify(store).recordFrameworkResponse(
                actionId, 8155L);
        verify(store, never()).recordOutcomeUnknown(
                any(), anyString());
    }
}
~~~

Uses Mockito/JUnit 5; does not include Maven/Gradle configuration or a Spring context. This test verifies only invocation-level policy; it **does not prove real database transactions, `JobRepository` restarts, or remote workers**.

## 38. Integration Tests with a Real `JobRepository`

An integration test can use Spring Batch test support with a real database (such as PostgreSQL Testcontainers with compatible schema):

1. Create a business run with immutable input `V17` and stable identifying `JobParameters`.
2. Run the job and intentionally fail a step/chunk `FAILED` after committing several transactions.
3. Assert `JobExecution` #1 is `FAILED` and `JobInstance` ID is saved.
4. Create an `APPROVED` operator action, persisting audit `REQUESTED` before dispatch.
5. Invoke `JobOperator.restart(oldExecutionId)`.
6. Assert the new `JobExecution` shares the **same `JobInstance` ID** and valid status.
7. Assert the action ledger holds `DISPATCH`/`OBSERVED` events in sequence.
8. Assert `JobExecution` `COMPLETED` **does not automatically** mark business verification before outputs are checked.
9. Run business reconciliation, assert zero missing/duplicate items, and append `BUSINESS_VERIFIED`.
10. Test changing identifying params to create a new instance → verify it is not mislabeled as a restart of the old instance.

### Testing Note

Mocking `JobOperator` and asserting one call does not prove the framework restarts from the right checkpoint. Test against a **real `JobRepository`/`StepExecution`s** and side effects. When `JobRepository` and the business DB are separate, inject crashes around commit boundaries to verify idempotency.

## 39. Fault Injection: Failure Window Matrix

| Injected fault | Expected audit outcome | Additional checks |
| --- | --- | --- |
| API dies before durable intent | Not `ACCEPTED`, not dispatched | UI can retry with key |
| API dies after durable intent before response | Action exists | `GET` action by idempotency key |
| Dispatcher dies before claim | `APPROVED` stays pending | Re-dispatch policy |
| Dispatcher dies after claim before call | `DISPATCHING` stale | Reconcile / safe retry |
| `JobRepository` creates execution, response lost | `UNKNOWN` → `OBSERVED` | No extra restart |
| Audit DB fails recording response | `UNKNOWN`/stale | Reconciler discovers `JobExecution` |
| Two controllers claim same action | One CAS wins | No duplicate calls |
| Two actions with different keys hit same target | Target exclusion | No simultaneous restarts |
| Stop request accepted while worker keeps running | `STOPPING`/`UNKNOWN` | Never mark `STOPPED` prematurely |
| Remote chunk reply lost after DB commit | Outcome `UNKNOWN` | Ledger blocks duplicates |
| Worker JVM dies after business commit | Execution/recovery evidence | Checkpoint vs. DB reconcile |
| `JobRepository` outage during operator action | No false success | Pause/reconcile |
| Outbox publish ACK lost | Possible duplicate delivery | Consumer inbox |
| Approval revoked before dispatch | `DENIED` or canceled | Old approval rejected |
| Audit event append failure | Alert/fail closed per policy | Never drop events silently |
| Archive hash chain tampered | Integrity alert | External anchor/backup |
| Policy/config deployed between approval and call | Revalidate against version | Scope/expiry |
| Operator force-restarts after SLA | Audit late approval | SLA breach still recorded |

**Fault injection must assert audit history, framework state, and business data**, not just HTTP responses. An `UNKNOWN` state must not fail a test when it is the **accurate representation of incomplete information**; test that the reconciler resolves it afterward.

## 40. Load Testing Audits in Multi-Partition Environments

The module focuses on scaling large-data workloads; the audit subsystem must never become a bottleneck across every chunk.

Example scale profile:

~~~text
24 remote partitions
4 active manager JobExecutions
100 operator/recovery actions per hour
Audit events per action: 5–12
Worker metrics frequency: every 10 seconds
Business ledger events: millions, stored separately
~~~

Never push per-item heartbeats into the operator audit table. High-risk operator actions still need complete durable records, while per-item progress belongs in controlled metrics and logs.

### Metrics to Benchmark

- p95/p99 durable action `INSERT` latency.
- Audit database pool waits and write failure rates.
- Query latency by `actionId`/`jobInstanceId`.
- Reconciler scan time for `UNKNOWN` commands.
- Event archive lag and integrity verification lag.
- `JobRepository` read load from frequent status polls.
- Concurrent operator actions awaiting ownership.
- SIEM export and PII-filtering overhead.

**Never add a `JobRepository` query every 10 ms per partition just for a “real-time” UI**. Use bounded polling, event notifications, caching with stale markers, and SLA-aligned rate limits.

## 41. Case Study: 35 Million Transactions and Two Restarts

Suppose a payment system processes **35,000,000 transactions** across 24 remote partitions and 8 worker JVMs. Input `payments-V17` is immutable; target outputs are a PostgreSQL ledger and a downstream event outbox.

### Initial Failure

~~~text
02:00 JobInstance 7021, JobExecution 8100 STARTED
03:01 DB deadlocks spike on partition 19
03:08 JobExecution 8100 FAILED, 26M events committed
03:15 Operator A submits restart action A1 with approval APR-123
03:15 JobOperator creates JobExecution 8155
03:15 Response lost, dashboard shows UNKNOWN
03:16 Recovery bot detects old FAILED, tries to restart again
03:17 Reconciler finds 8155, blocks bot dispatch
04:00 JobExecution 8155 COMPLETED
04:08 Reconciliation confirms 35M business records valid
04:10 Outbox/manifest publication passes policy
~~~

### If Auditing Were Just a Log Line

The team would not know whether restart A1 created an execution. Operator B could click Restart a second time, causing overlapping `StepExecution`s or duplicate side effects; worker logs across nodes might miss evidence due to rotation or sampling.

### With Proper Auditing

- Actor A is authenticated, and approval targets execution 8100.
- API persists `ACTION_REQUESTED`/`APPROVED` durably and assigns `actionId` A1.
- Dispatcher claims the action and calls `JobOperator`.
- Lost response → audited as `UNKNOWN` instead of `FAILED`.
- Reconciler queries `JobRepository`, finds `8155` under the same `JobInstance` plus worker evidence.
- Target-level claim blocks the bot trying to restart `JobInstance` 7021 while 8155 is `STARTED`.
- Final action transitions to `BUSINESS_VERIFIED` only after ledger/outbox reconciliation `PASS`es.
- Deduplicated side effects stay recorded in the business ledger with stable event IDs.

### Illustrative Scorecard

| Indicator | Hypothetical value | Meaning |
| --- | ---: | --- |
| Input unique events | 35,000,000 | Business cycle |
| Committed before failure | 26,000,000 | Must not reapply as duplicate effects |
| Remaining per snapshot | 9,000,000 | Must recover |
| Operator actions requested | 2 | A1 and bot proposal |
| Actions actually dispatched | 1 | Target exclusion `PASS` |
| `UNKNOWN` outcomes reconciled | 1 | Lost response resolved |
| Duplicate business effects | 0 | Ledger/idempotency `PASS` |
| Output key mismatches | 0 | Business reconciliation `PASS` |

Numbers are **hypothetical**, not real benchmarks or Spring Batch defaults. If the bot was blocked before durable command creation, “requested” counts depend on your event catalog semantics; dashboards must define that clearly.

**Lesson:** strong auditing prevents duplicate commands while outcomes are uncertain, yet only correctness gates prove **zero missing or duplicated data**.

## 42. Runbook: Investigating an Abnormal Operator Restart

**Step 1 — Scope the action.** Identify `actionId`, actor, operation, environment, target execution/`JobInstance`, and business period.

**Step 2 — Verify permissions.** Inspect principal, role, policy version, approval scope/expiry, incident ticket, and any impersonation trail.

**Step 3 — Reconstruct the timeline.** Sort events by `eventSeq`; check `REQUESTED`, `APPROVED`, `DISPATCHING`, `RESPONSE`/`UNKNOWN`, `JOB_OBSERVED`, and `FINAL`.

**Step 4 — Verify `JobRepository`.** Check old/new `JobExecution` IDs, `JobInstance` ID, `StepExecution`s, timestamps, and checkpoints. Never look only at one final status.

**Step 5 — Check concurrency.** Did another controller or automation target the same business run? Were target claims and leases/fencing intact?

**Step 6 — Inspect remote workers/broker.** Check manager timeouts, chunk replies, active worker instances, unfinished partitions, and `JobRepository` progress.

**Step 7 — Inspect business effects.** Check ledger/unique event IDs, outbox, files/manifests, DLQs, and downstream API outcomes. Separate committed from unknown.

**Step 8 — Choose remediation.** If `UNKNOWN`, reconcile before dispatching. If unauthorized, revoke access/rotate credentials/trigger incident response. If duplicated, run business compensation or reprocess a new revision.

**Step 9 — Preserve evidence.** Export audit timelines, signed archive references, logs/traces, and DB snapshots within policy; never purge failed attempts prematurely.

**Step 10 — Close the incident.** Only once action outcome, business data, publication, and security scope have verified evidence; record root cause and follow-up tests.

### Things Not to Do

- Creating a new `JobInstance` with `run.id=now` to “retry” after a response timeout.
- Marking an action `SUCCESS` merely because the UI received HTTP 200.
- Deleting `UNKNOWN` events to tidy up a dashboard.
- Editing `JobRepository` directly without a runbook.
- Reducing audit retention to save disk mid-incident.
- Re-sending payments/emails/APIs before knowing commit outcomes.
- Exposing raw `JobParameters` or principal tokens in incident reports.

## 43. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Logging `Restart requested` is enough audit.” | Logs can drop/rotate and lack actor, approval, and outcome. |
| “HTTP 202 means the restart finished running.” | It only means the command was accepted. |
| “`JobOperator` returning an execution ID means business data is right.” | Requires `JobRepository` completion and reconciliation. |
| “Timeout means the command never took effect.” | A new `JobExecution` may already have been created. |
| “`JobExecution` `COMPLETED` means the operator action fully succeeded.” | File/outbox/consumer stages can still `FAIL`. |
| “Using `traceId` as unique action ID always works.” | Traces have sampling/propagation rules distinct from command identity. |
| “`JobExecutionId` is a business event idempotency key.” | IDs change on restart and do not prevent domain duplicates. |
| “`Idempotency-Key` stops every operator race.” | Two different keys can still target the same execution. |
| “`@Transactional` spans audit DB, `JobRepository`, and broker.” | Not atomic across resources without a supporting protocol. |
| “`stop()` returning true means every worker stopped.” | Stop requires observation; remote workers may stay in-flight. |
| “`Abandon` is a faster way to restart.” | It usually cuts off normal restartability and requires strict policy. |
| “`@StepScope` guarantees per-thread auditing.” | Scopes to `StepExecution`; context propagation is separate. |
| “`PartitionName` equals hostname.” | Logical partition identity must stay stable across worker JVMs. |
| “Kafka `correlationId` is a business `eventId`.” | The two IDs serve different purposes. |
| “A hash chain in the audit DB cannot be altered by DB admins.” | Admins can rewrite events and recompute hashes without external anchors. |
| “Putting `actorId` in detailed metrics is better.” | High cardinality and PII risk; keep in audits/logs. |
| “When audit storage is down, best-effort logging is always fine.” | High-risk actions may demand fail-closed or break-glass. |
| “Operators allowed to restart should be allowed to edit audits.” | Violates separation of duties. |
| “Patching `JobRepository` via SQL to clear stale `STARTED` is always safe.” | Requires ownership/reconciliation/repair runbooks. |
| “Auditing every item into the same table is great observability.” | Creates bottlenecks and mixes business ledgers with operator audits. |

## 44. Production Operator Action Audit Checklist

### Identity, Permissions, and Approvals

- [ ] Trustworthy actor identity from verified SSO/OIDC/mTLS/gateway.
- [ ] Separate `HUMAN` vs. `AUTOMATION`, recording `onBehalfOf` when applicable.
- [ ] RBAC/ABAC restricts environment, job, business period, and operation.
- [ ] High-risk actions require reason, incident/ticket, and scoped approval.
- [ ] Approvals include approver, target, expiry, policy version, and revocation status.
- [ ] Two-person approval enforced for special operations if mandated by org policy.
- [ ] Operators cannot edit or delete their own audit events.
- [ ] `DENIED` commands are audited per security policy.
- [ ] Break-glass uses an independent durable record and mandatory post-incident review.

### Command Identity and Lifecycle

- [ ] `actionId` independent of HTTP `requestId`, `traceId`, and `JobExecutionId`.
- [ ] Idempotency key clearly scoped with payload fingerprinting/conflict detection.
- [ ] Command intent persisted durably **before** `JobOperator` dispatch.
- [ ] Audit `REQUESTED` and command state commit atomically within the same DB resource.
- [ ] State transitions use conditional updates/optimistic versioning.
- [ ] Target-level exclusion blocks two commands with different keys targeting the same `JobInstance`.
- [ ] Dispatch timeouts move to `UNKNOWN`, never assuming `FAILED`.
- [ ] Stale `UNKNOWN`/`DISPATCHING` commands tracked by a reconciler with deadlines.
- [ ] Reconciler inspects `JobRepository` and business side effects before retrying.
- [ ] Framework responses and observed executions audited as distinct events.
- [ ] `JobExecution` `COMPLETED` separated from `BUSINESS_VERIFIED`/`PUBLISHED`.
- [ ] Never inject `run.id=now` into identifying parameters just to force a restart.
- [ ] `stop`/`abandon` actions have dedicated states/evidence and policies, not a shared boolean flag.

### Metadata and Distribution

- [ ] Stores old/new `JobExecution` IDs, `JobInstance` ID, `businessRunId`, and source version.
- [ ] Identifying `JobParameters` have a canonical versioned fingerprint without exposing secrets.
- [ ] Source snapshots, cutoffs, and partition ranges remain stable across restarts.
- [ ] `stepExecutionId`, `partitionName`, and `workerInstance` recorded where relevant.
- [ ] Lost worker replies recorded as `UNKNOWN` rather than asserting worker failure.
- [ ] Remote worker ownership/recovery/fencing verified before re-dispatching.
- [ ] Business event IDs remain durable across restarts, distinct from correlation IDs.
- [ ] Audits reference outbox/inbox/idempotency and file manifests.
- [ ] Runbook/reconciler handles cross-resource gaps between `JobRepository` and audit DB.

### Storage, Observability, and Operations

- [ ] Audit events are append-only via DB permissions, backups, and retention policies.
- [ ] Hash chains/anchors claimed only once implemented and verified.
- [ ] Audit schemas are versioned and legacy events remain readable after deploys.
- [ ] No raw tokens, passwords, PII, or arbitrary full `JobParameters` stored.
- [ ] Audit read access controlled and logged when required.
- [ ] Structured logs carry `actionId`/phase/old-new execution IDs.
- [ ] Distributed trace propagation does not depend on `ThreadLocal` across brokers.
- [ ] Metrics separate accepted, denied, unknown, and reconciliation latency.
- [ ] High-cardinality IDs stay in logs/audits, never metric labels.
- [ ] Explicit audit DB failure policy: fail-closed or break-glass.
- [ ] Alerts exist for unauthorized actions, repeated restarts, and audit integrity failures.
- [ ] Backups/archives, legal holds, retention, and restore tests in place.
- [ ] Dispatchers/reconcilers enforce resource budgets, bounded polling, and no retry storms.
- [ ] Runbook preserves evidence and verifies business reconciliation before closing incidents.

### Testing

- [ ] Unit tests cover `DENIED`/`APPROVED`, expired/revoked approvals, and scope mismatches.
- [ ] Unit tests cover duplicate vs. conflicting idempotency-key payloads.
- [ ] Unit tests verify conditional claims allow only one dispatcher to win.
- [ ] Unit tests cover `JobOperator` responses and `UNKNOWN` timeouts.
- [ ] Integration tests use a real `JobRepository` restarting the same `JobInstance`.
- [ ] Integration tests verify audit transactions and event sequences.
- [ ] Fault injection covers `JobRepository` creating an execution while the response is lost.
- [ ] Fault injection covers audit DB outages and post-dispatch event append failures.
- [ ] Fault injection covers two operators restarting the same execution concurrently.
- [ ] Fault injection covers a remote worker still committing after a manager timeout.
- [ ] Verified zero duplicate side effects across business DB, outbox, and files.
- [ ] Verified SIEM/archive/retention and tamper-evidence per risk policy.

## 45. Self-Check Questions

**1. Besides `JobExecutionId`, what must a restart audit prove?**

Authenticated actor, operation, target `JobInstance`/business period, reason, approval, policy decision, timestamps, dispatch attempts, framework outcome, and business reconciliation. A bare execution ID never tells you who requested it or whether it was authorized.

**2. Why is logging “Restart requested” insufficient?**

Logs can rotate or drop, lack durable authorization checks, and do not reliably link to framework or external side effects. Audits require a durable lifecycle and non-overwritable history.

**3. Does HTTP `202 Accepted` prove the job restarted successfully?**

No. It only indicates the request was accepted/queued; you still need `JobRepository` observation followed by business verification.

**4. Does `JobOperator.restart` returning `newExecutionId` prove business outputs are correct?**

No. That ID only reflects the framework creating/accepting an execution. The `JobExecution` can still fail, outputs can be partial, or side effects can remain unreconciled.

**5. The dispatcher timed out after `JobRepository` already created an execution. Should it immediately resend the restart?**

No. Mark `UNKNOWN` and inspect `JobRepository`/workers/side effects to avoid spawning competing attempts or double-writing business data.

**6. Why shouldn't `actionId`, `requestId`, and `traceId` be used interchangeably?**

One action can span multiple HTTP attempts/traces; `actionId` must remain stable across retries. Traces may be sampled out, and `requestId` can change per attempt.

**7. Should `JobExecutionId` be used as a transaction deduplication key?**

Not by default. The ID changes on restart; business event/operation IDs must stay stable across attempts.

**8. If two operators submit two different idempotency keys for the same `JobInstance`, does API idempotency prevent the race?**

No. You need **target-level durable exclusion/claiming** on top of per-action deduplication.

**9. Why are both an append-only audit table and a mutable `operator_action` table needed?**

Mutable state lets dispatchers and reconcilers quickly query commands needing work; append-only history preserves the complete sequence and forensic proof for investigations.

**10. Can we mark an entire action `FAILED` if updating audit status fails right after `JobOperator.restart`?**

No. `JobOperator` may already have started an execution. Mark `UNKNOWN` and reconcile.

**11. Does `JobOperator` accepting a stop request mean all remote partitions stopped?**

No. In-flight chunks may still be committing, or stale workers may miss the signal; verify observed `STOPPED`/`StepExecution` and business state.

**12. When does `abandon` require senior approval?**

Whenever it cuts off normal restartability or affects checkpoints/recovery data. Approval tiers follow organizational risk policy and should rarely be automated like transient retries.

**13. Why must audits record `sourceVersion` and `businessDate`?**

To prove restarts process the exact same immutable input and business period. Changing sources between attempts can break checkpoints even with the same `JobInstance` ID.

**14. Is a remote chunk `correlationId` a stable idempotency key for business events?**

Not by default. The same event may land in a different chunk after restart. Use a stable domain event ID and a ledger/inbox.

**15. Why isn't a hash chain in the audit DB enough to stop a privileged admin from altering history?**

An admin can edit events and recompute hashes. You need an external signed anchor/WORM/independent evidence when your threat model demands strong tamper-evidence.

**16. Should `actorId`/`actionId`/`jobExecutionId` be used as Prometheus labels?**

Not by default, due to high cardinality and PII risks. Use low-cardinality labels and keep exact IDs in structured logs/audits.

**17. If the audit DB is down, should production restarts be allowed?**

Depends on policy. For high-risk commands, fail closed or use a break-glass protocol with an independent durable record—never treat a best-effort logger as sufficient audit.

**18. When an operator restart is approved while another bot creates a `JobExecution` during the same incident, can we attribute that execution to the operator action?**

Only with strong linking evidence. Close timestamps alone do not prove causality; require ownership and correlation.

**19. A job finishes with `BatchStatus` `COMPLETED`, yet file reconciliation `FAIL`s. What is the final action audit state?**

Never mark `BUSINESS_VERIFIED`. Record framework completion and reconciliation `FAIL` separately, triggering incident remediation per policy.

**20. Which test best proves the system handles lost responses?**

Create a `JobExecution` in `JobRepository` and drop the response before the audit writes `DISPATCHED`; verify the action enters `UNKNOWN`, the reconciler discovers the existing execution, and no second dispatch occurs.

**21. Why shouldn't every single item record be audited in `operator_audit_event`?**

This is an operational control audit, not a per-item business ledger. Millions of item events cause bottlenecks, storage costs, and data-exposure risks; track per-item correctness in domain ledgers and appropriate metrics.

**22. When can an operator action/incident be closed as complete?**

Once evidence covers the request/approval, framework execution, involved workers, business side effects, and publication/reconciliation per contract—and every `UNKNOWN` outcome is resolved or explicitly escalated.

---

**Key takeaway:** Auditing restarts and operator actions is a **structured chain of evidence**, not a few log lines or a success flag. Persist **who requested it, permissions and justification, exact target, durable command identity, each dispatch step, and actual `JobRepository` state**. In distributed Spring Batch, a response timeout usually means **`UNKNOWN`**, never proving the command failed to execute. Durable idempotency, target-level ownership, append-only history, and reconcilers prevent duplicate restarts; business ledgers, outboxes, file manifests, and output validation prove data correctness. Close an action as complete only once you have **separated framework control outcomes from business impact and preserved auditable proof**.
