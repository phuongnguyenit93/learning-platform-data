# Auditing Operator Permissions in Spring Batch

## 1. Goals and Context

When Spring Batch processes high data volumes using multi-threaded steps, parallel steps, partitioning, or remote workers, job control no longer resides in a single process. A human operator may start, stop, restart jobs, or adjust permissions from an admin console; simultaneously, a service account may trigger automated operations. Every operation can affect multiple workers, data across multiple tenants, and job restart state.

**Auditing operator permissions** must answer two groups of questions:

1. **How were permissions granted?** Who was granted, updated, or revoked which privileges; on which jobs, tenants, and environments; who approved; and are the permissions still active?
2. **How were permissions used?** Who requested what operation, whether the system allowed or denied it under which policy, whether the command was accepted, and what happened to the job afterward?

The goal is not merely keeping an action history. Audits also serve as evidence for incident investigations, detecting privilege overreach, reconciling against `JobRepository`, and verifying the least-privilege principle. A row in `BATCH_JOB_EXECUTION` or worker logs **cannot automatically substitute for a security audit**: they primarily describe job execution and typically omit authorization decisions, operator identities, or permission grant/revocation history.

After this lesson, you will be able to design scoped permission matrices, place enforcement points in front of `JobOperator`, emit traceable audit events, maintain consistency across distributed runs, and establish periodic access-review workflows.

## 2. Distinguishing Authentication, Authorization, and Auditing

| Component | Question to Answer | Example in Batch Operations |
|---|---|---|
| Authentication | Who is the calling person or process? | OIDC/OAuth2 principal `ops-042`; service account `batch-scheduler`; worker workload identity |
| Authorization | Is that principal allowed to run this action on this resource? | `ops-042` is permitted to `RESTART` job `invoiceJob` for tenant `vn-retail` in production |
| Decision audit | What did the system decide, and under which policy? | `DENY` because tenant lies outside permitted scope |
| Operation audit | How did invoking the job-control mechanism turn out? | `JobOperator.restart(7812)` returned new execution `7820` |
| Final outcome audit | How did the job actually finish? | Execution `7820` transitioned to `COMPLETED` after all partitions finished |
| Permission change audit | Who granted or revoked which privileges? | Administrator revoked `BATCH_ABANDON` from an account after shift end |

Key distinction: **being allowed to execute** differs from **succeeding**, and an accepted `stop` command differs from the job **having fully stopped**. In horizontally scaled multi-worker environments, the gap between these milestones can stretch out and must be reflected in audits.

Minimum audit scope spans three planes:

- **Control plane:** admin API/UI/CLI, schedulers, authorization engine, and facades calling `JobOperator`.
- **Execution plane:** `JobExecution`, `StepExecution`, partitions, workers, retries, and restarts; recording correlation back to operator requests.
- **Identity/permission plane:** identity provider, roles/groups, policies, privilege elevation approvals, and account lifecycles.

## 3. Designing Permissions by Action and Resource Scope

Spring Batch exposes job administration operations via `JobOperator` and metadata via `JobExplorer`/`JobRepository`. The application must place its authorization layer ahead of every control call path; never assume an internal endpoint or service is safe just because it runs on a private network.

### 3.1. Sample RBAC Matrix

| Action | `BATCH_VIEWER` | `BATCH_RUNNER` | `BATCH_OPERATOR` | `BATCH_ADMIN` |
|---|:---:|:---:|:---:|:---:|
| View scoped job lists, statuses, and metrics | Yes | Yes | Yes | Yes |
| `START` permitted jobs | No | Yes | Yes | Yes |
| `STOP` running jobs | No | No | Yes | Yes |
| `RESTART` eligible failed/stopped jobs | No | No | Yes | Yes |
| `ABANDON` executions | No | No | No | Yes, requires reason/approval |
| Modify sensitive operational settings | No | No | Per approved catalog | Yes, within scope |
| `GRANT_PERMISSION` / `REVOKE_PERMISSION` | No | No | No | Via separate IAM workflow |

Illustrative matrix, not default Spring Batch rules. **Even `BATCH_ADMIN` must be bounded by tenant, environment, and job group.** Separate grantors from approvers for sensitive operations; IAM admin rights do not automatically permit modifying batch data.

A sufficiently strict policy should evaluate simultaneously:

~~~text
Decision = f(
  actor identity + account status,
  action,
  environment,
  tenant,
  job name / job group,
  resource state,
  permission scope + validity window,
  policy version,
  approval conditions
)
~~~

For example, an operator holding `RESTART` on `billingJob` in staging must still be denied when requesting to restart a production execution. Likewise, two tenants sharing the same job name remain two separate scopes.

### 3.2. Operations Requiring Tight Control

- **`START`:** check job is allowlisted, tenant is valid, and `JobParameters` are validated; reject parameters that could redirect a job onto another tenant's data.
- **`STOP`:** target a specific execution and check current status; stop signals may take time for workers to reach a safe stopping point.
- **`RESTART`:** resolve job and tenant from **persisted, trusted metadata** of the prior execution; check restart preconditions to avoid reprocessing data redundantly.
- **`ABANDON`:** alters continuation/restart eligibility; requires elevated privilege, justification, and a separate approval workflow.
- **Changing concurrency, worker pools, queues, or retry policies:** can overload resources or let multiple instances mutate data concurrently; audit as a sensitive operational change.
- **Changing roles/scopes:** record before and after values, expiration, approving authority, and application result.

Never rely on client-supplied `tenantId`, `jobName`, or `executionId` as sole proof for authorization. For actions on an existing execution, query `JobExplorer` to determine the job and scope bound to that execution. The tenant stored in metadata must be server-verified or assigned at job creation; unchecked initial user parameters are equally untrustworthy.

## 4. Reconcilable Audit Event Model

Emit **multiple immutable events** at distinct milestones, linked via `requestId`/`correlationId`, rather than mutating a single log row until the job finishes.

| Event Type | Trigger Point | Required Information |
|---|---|---|
| `OPERATOR_AUTHZ_DECISION` | After policy evaluation, before privileged action | `ALLOW`/`DENY`, actor, action, resource, reasonCode, policyVersion |
| `OPERATOR_COMMAND_RESULT` | After `JobOperator` invocation | Accepted/failed, new execution ID if any, normalized error code |
| `BATCH_EXECUTION_OUTCOME` | When reliable execution outcome arrives | Execution ID, final status, timestamp, correlation ID |
| `OPERATOR_PERMISSION_CHANGED` | On grant, revocation, scoping, or renewal | Grantor/actor, target subject, before/after, scope, approval reference |
| `OPERATOR_PERMISSION_REVIEWED` | On completing an access review cycle | Reviewer, reviewed permission set, findings, keep/revoke decisions |

Each event should carry an independent `eventId`, UTC `occurredAt`, schema version, and emitting component identity; `requestId` may repeat across events belonging to one command. Never place a unique constraint on `requestId` in the audit table, as that would drop phases of the same transaction.

Example **denial on cross-tenant restart**:

~~~json
{
  "schemaVersion": 1,
  "eventType": "OPERATOR_AUTHZ_DECISION",
  "eventId": "4fb91441-68f8-43b9-a85b-04fb5a689421",
  "occurredAt": "2026-11-26T03:15:22Z",
  "requestId": "req-c3dd97",
  "correlationId": "trace-2af413",
  "actor": {"subject": "ops-042", "type": "HUMAN", "authn": "OIDC"},
  "action": "RESTART",
  "resource": {
    "environment": "production",
    "tenantId": "tenant-b",
    "jobName": "invoiceReconcileJob",
    "executionId": 7812
  },
  "decision": "DENY",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "policyVersion": "batch-rbac-2026-11"
}
~~~

Audits must capture enough facts to reconstruct **the permission evaluation at the moment of the event**, since roles and policies can change later. When permissions inherit from IAM groups, record the grant source or reference a versioned effective-permissions snapshot.

An append-only event table can be designed as follows (PostgreSQL illustration, trimmed for brevity):

~~~sql
CREATE TABLE batch_operator_audit (
    event_id          UUID PRIMARY KEY,
    event_type        VARCHAR(64) NOT NULL,
    occurred_at       TIMESTAMPTZ NOT NULL,
    request_id        VARCHAR(128) NOT NULL,
    correlation_id    VARCHAR(128),
    actor_subject     VARCHAR(200) NOT NULL,
    target_subject    VARCHAR(200),
    environment       VARCHAR(40) NOT NULL,
    tenant_id         VARCHAR(100),
    job_name          VARCHAR(200),
    execution_id      BIGINT,
    action            VARCHAR(64) NOT NULL,
    decision          VARCHAR(16),
    outcome           VARCHAR(32),
    reason_code       VARCHAR(100),
    policy_version    VARCHAR(80),
    approval_ref      VARCHAR(128),
    event_details     JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX ix_operator_audit_request
    ON batch_operator_audit (request_id, occurred_at);

CREATE INDEX ix_operator_audit_scope_time
    ON batch_operator_audit (tenant_id, job_name, occurred_at DESC);
~~~

Only the audit service account receives `INSERT`; reporting accounts receive `SELECT` only; routine batch admin paths get zero `UPDATE`/`DELETE` on audit history. For strict compliance, replicate to immutable/WORM storage, enforce retention, time-partition the table, and verify integrity. Limit read access to audit logs as well, since logs reveal sensitive details about jobs and operators.

**Never log** access tokens, refresh tokens, passwords, connection strings, secrets in `JobParameters`, item personal data, unfiltered payloads, or stack traces holding secrets. Store only allowlisted parameters or suitable fingerprints/hashes; log normalized error codes instead of raw exception messages. Source IPs are meaningful only when extracted from trusted proxies/gateways and must never serve as sole identity proof.

## 5. Flow from Operator Request to Job Outcome

~~~mermaid
sequenceDiagram
    actor Operator
    participant API as Admin API
    participant Policy as Authorization policy
    participant Audit as Audit store
    participant JO as JobOperator
    participant Repo as JobRepository
    Operator->>API: RESTART execution #7812 + identity
    API->>Repo: Look up execution metadata / scope
    API->>Policy: Check actor, action, tenant, job, environment
    Policy-->>API: ALLOW or DENY + reason
    API->>Audit: Record OPERATOR_AUTHZ_DECISION
    alt DENY
        API-->>Operator: 403 with safe error
    else ALLOW
        API->>JO: restart(7812)
        JO->>Repo: Create/update execution
        JO-->>API: new execution or error
        API->>Audit: Record OPERATOR_COMMAND_RESULT
        API-->>Operator: Control call result
        Repo-->>Audit: Status event via listener/reconciler
    end
~~~

Design practices to enforce consistently:

1. Place every control action behind an **audited service/facade**. Endpoints, CLIs, schedulers, and internal services must pass through the exact same policy.
2. **Persist authorization decisions durably before calling privileged commands.** For sensitive actions, if audit logging fails, reject the action and alert operations (fail closed).
3. Record `JobOperator` invocation outcomes with the new execution ID or error code. **Call acceptance does not imply the job reached `COMPLETED`.**
4. Capture final execution outcomes via `JobExecutionListener`/events or reconciliation from `JobExplorer`/`JobRepository`. Account for delayed events across distributed workers.
5. Log `DENY` events even when requests are rejected early at gateways, security filters, `@PreAuthorize`, or API authorization handlers. Auditing only inside the service misses 401/403 rejections before the service layer.

### 5.1. Java Example: Guarding the Restart Command

The snippet below illustrates the structure for an application using Spring Batch and Spring Security. `OperatorPermissionPolicy`, `TenantScopeResolver`, and `OperatorAuditSink` are application-implemented interfaces; `OperatorAuditSink` must write durably. The example focuses on the protection flow and omits the HTTP controller and database persistence code.

~~~java
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.launch.JobOperator;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;

record BatchTarget(String tenantId, String jobName, long sourceExecutionId) {}

interface OperatorPermissionPolicy {
    boolean mayRestart(Authentication actor, BatchTarget target);
}

interface TenantScopeResolver {
    // Read only server-verified/assigned scope recorded when the execution was created.
    String fromPersistedExecution(JobExecution execution);
}

interface OperatorAuditSink {
    // Methods must persist durably, assign distinct eventIds, and be idempotent by eventId.
    void decision(String requestId, String actor, String action,
                  BatchTarget target, boolean allowed, String reasonCode);
    void commandResult(String requestId, String actor, String action,
                       BatchTarget target, String result,
                       Long newExecutionId, String reasonCode);
}

@Service
public class AuditedRestartService {
    private final JobExplorer jobExplorer;
    private final JobOperator jobOperator;
    private final TenantScopeResolver scopeResolver;
    private final OperatorPermissionPolicy permissionPolicy;
    private final OperatorAuditSink audit;

    public AuditedRestartService(
            JobExplorer jobExplorer,
            JobOperator jobOperator,
            TenantScopeResolver scopeResolver,
            OperatorPermissionPolicy permissionPolicy,
            OperatorAuditSink audit) {
        this.jobExplorer = jobExplorer;
        this.jobOperator = jobOperator;
        this.scopeResolver = scopeResolver;
        this.permissionPolicy = permissionPolicy;
        this.audit = audit;
    }

    public long restart(long executionId, Authentication actor, String requestId)
            throws Exception {
        // Authenticated actor and normalized requestId supplied by gateway/controller.
        JobExecution previous = jobExplorer.getJobExecution(executionId);
        if (previous == null) {
            audit.decision(requestId, actor.getName(), "RESTART",
                    null, false, "TARGET_NOT_FOUND");
            throw new AccessDeniedException("Not found or unauthorized");
        }

        BatchTarget target = new BatchTarget(
                scopeResolver.fromPersistedExecution(previous),
                previous.getJobInstance().getJobName(),
                executionId);

        boolean allowed = permissionPolicy.mayRestart(actor, target);
        audit.decision(requestId, actor.getName(), "RESTART", target,
                allowed, allowed ? "POLICY_ALLOW" : "POLICY_DENY");

        if (!allowed) {
            throw new AccessDeniedException("Not found or unauthorized");
        }

        try {
            long newExecutionId = jobOperator.restart(executionId);
            audit.commandResult(requestId, actor.getName(), "RESTART", target,
                    "ACCEPTED", newExecutionId, null);
            return newExecutionId;
        } catch (Exception ex) {
            // Store normalized error code, never raw ex.getMessage().
            audit.commandResult(requestId, actor.getName(), "RESTART", target,
                    "FAILED", null, "BATCH_RESTART_FAILED");
            throw ex;
        }
    }
}
~~~

For production, add API-layer checks for authentication, validation, and rate limiting; scope-safe metadata lookups; restart precondition checks; and stable error-code mapping. Protect every other entry point (`start`, `stop`, `abandon`, scheduler launchers) under the same principles. Relying solely on `@PreAuthorize("hasAuthority('BATCH_RESTART')")` on a controller is insufficient: that annotation checks only a coarse role, whereas job/tenant scoping requires resource-specific policies; rejections caught by the annotation must also be audited at that layer.

Crucially, if `audit.commandResult(...)` fails **after `jobOperator.restart(...)` already created an execution**, throwing an HTTP exception does not roll back the job. Mark the command as needing reconciliation, raise an alert, and query `JobRepository` by correlation IDs; **never blindly resend `RESTART` just because the client saw an error**.

### 5.2. Linking to Execution Outcomes

When a job finishes, `JobExecutionListener.afterJob` can emit an event carrying `jobExecutionId`, `BatchStatus`, `ExitStatus`, and the trusted correlation ID. This event requires deduplication keys and its own retry mechanism. Avoid placing all audit persistence synchronously on the listener path where a logging failure could break business results or lose events; consider a durable outbox with a consumer forwarding to the audit sink.

Key investigative queries:

- `requestId = req-c3dd97`: who requested what, and did policy allow or deny it?
- `sourceExecutionId = 7812`: which operation spawned the new execution and who initiated it?
- `newExecutionId = 7820`: did the final execution end `FAILED`, `STOPPED`, or `COMPLETED`?
- Job overdue without an outcome: still legitimately running, lost event, or worker crash?

## 6. Auditing Grants, Changes, and Revocations of Operator Permissions

Logging `START`/`STOP`/`RESTART` alone does not prove why an operator held permission at that moment. Maintain a dedicated audit stream for the **privilege lifecycle**.

An `OPERATOR_PERMISSION_CHANGED` event must capture:

- **Acting administrator** and **subject gaining/losing access** (two distinct fields).
- Permission, scope (environment, tenant, job group), **before/after** values, and effective timestamp.
- Change source: IAM group, role binding, policy-as-code, or on-call temporary elevation.
- Reason, ticket/approval reference, approver, expiration time, and whether application succeeded or failed.
- Policy version and correlation ID linking back to the IAM system.

Example: an engineer is granted `BATCH_ABANDON` for `invoiceReconcileJob` in production from 09:00 to 10:00 to clear a stuck execution. The audit record must clearly show requester, approver, narrow scope, expiration, and actual revocation—never vague entries like "admin granted access."

Controls to keep privileges from silently sprawling:

1. **Effective-permissions inventory:** periodically export subjects, inherited groups, roles, scopes, expirations, and account statuses. Snapshot versions matter because group memberships/policies can change without emitting batch app events.
2. **Periodic access reviews:** job or data owners certify who may start/restart/stop/abandon jobs in their tenant; record `OPERATOR_PERMISSION_REVIEWED` and exceptions.
3. **Joiner/mover/leaver:** revoke access on role changes, departures, or retired service accounts; check residual grants and active credentials.
4. **Separation of duties:** requesters of privilege elevation cannot approve their own requests; keep `GRANT_PERMISSION` separate from sensitive job-execution roles when required by policy.
5. **Temporary access:** enforce TTLs, job/tenant scoping, automatic IAM expiry, and alerts if privileges persist past expected expiration.

If permission changes live inside the application database, write the change and audit outbox entry in the same transaction. When IAM lives externally, you cannot assume a shared transaction across systems: use correlation IDs, ingest IAM audit events, and run periodic state reconciliation.

## 7. Consistency Challenges Under Scaling and Distributed Execution

### 7.1. Multi-Instance APIs and Duplicate Requests

Two API replicas may receive the same `requestId` simultaneously due to client retries or timeouts. Never use audit logs to block duplicate commands; build a **command ledger / idempotency store** with a proper unique key (e.g., subject + action + resource + idempotency key) tracking request progress. Same key with same payload returns the prior result or in-progress status; same key with different payload must be rejected.

A failure window exists between the command ledger and `JobOperator` calls. When they cannot share an atomic transaction, resolve ambiguous states by querying `JobRepository` and reconciling rather than blindly replaying dangerous commands.

### 7.2. Partitioning, Remote Chunking, and Worker Identity

One operator request can spawn dozens of `StepExecution`s across multiple threads, processes, and workers. Distinguish:

- **Initiating actor:** the person/service who requested `START` or `RESTART` via the control plane.
- **Executing principal:** the service account/workload identity of the manager and each worker.
- **Execution correlation:** job execution ID, partition ID, request ID, trace ID, retry attempt, worker instance ID.

A worker may retry on a different machine; the new worker's identity does not replace the initiating actor. Never trust a client-supplied `X-Operator-Id` header. When passing correlation over a broker, use server-verified metadata, mTLS/workload identity for workers, and appropriate signing or integrity protection; permit only non-sensitive trace metadata on queues.

`SecurityContextHolder` is typically thread-bound; multi-threaded steps and remote processing **do not automatically propagate the request principal**. Record the initiating identity inside execution metadata by design so workers execute under **worker-scoped privileges** while audits still trace back to the requesting operator.

### 7.3. Transactions, Outboxes, and Eventual Consistency

Auditing is an evidence system, so durability comes first. Design options:

| Design | Strength | Limitations to Handle |
|---|---|---|
| Synchronous audit write before command | Guarantees `ALLOW`/`DENY` evidence before action | Sink outages can block operations; monitor availability |
| Outbox in same DB as app changes | Reduces "DB commit but lost event" risk | Covers only that DB transaction; not atomic with external jobs/brokers |
| Event bus with retries and idempotent consumers | Scales across replicas/workers | At-least-once delivery yields duplicates or out-of-order events |
| Reconcile audits with `JobRepository` and IAM | Detects missing events and ambiguous states | Requires correlation keys and explicit reconciliation rules |

Use `eventId` as the deduplication key on audit consumers. Never claim "exactly once" across DB, message broker, and workers without an end-to-end atomic mechanism covering all of them. Define explicit unresolved states such as `PENDING_RECONCILIATION` instead of guessing `FAILED` or `COMPLETED`.

## 8. Observability and Protecting the Audit Store

Security audits require storage, access controls, and retention separated from ordinary application logs. Useful metrics include:

- Count of `DENY` decisions by action, environment, and reasonCode; detect spikes over time.
- Count of `ABANDON` calls, concurrency edits, and high-privilege grants; alert when approval references are missing.
- Rate of commands having a decision yet missing a command result, or new executions lacking outcomes past SLA thresholds.
- Audit write latency, unpublished outbox backlog, schema validation failures, and audit sink unavailability.
- Drift between IAM permission snapshots and approved grants; expired accounts still retaining privileges.

Never place `userId`, `requestId`, or `jobExecutionId` into high-cardinality Prometheus labels. Keep those values in searchable logs/traces or audit records, while using low-cardinality metric labels such as `action`, `environment`, `decision`, and `reasonCode`.

Periodically audit who queried or exported audit records; enforce clock synchronization across nodes, separate log-admin privileges from batch-ops privileges, encrypt data appropriately, and enforce retention and deletion policies. For long-term retention records, test both recoverability and archive integrity.

## 9. Real-World Scenario and Test Criteria

**Scenario:** In production, `invoiceReconcileJob` processes tenant-scoped data using partitioning across eight workers. Execution `7812` for tenant B entered `FAILED`. An operator from tenant A holding `BATCH_OPERATOR` attempts to restart that execution.

1. API authenticates the operator, inspects metadata for execution `7812`, and resolves tenant B from the verified source.
2. Policy confirms the role allows `RESTART` in general, yet its scope covers only tenant A; decision is `DENY`.
3. Audit persists `OPERATOR_AUTHZ_DECISION` with `TENANT_SCOPE_MISMATCH`, skips `JobOperator.restart`, and returns an error revealing zero tenant B details.
4. The operator receives temporary tenant B scope via the approval workflow. `OPERATOR_PERMISSION_CHANGED` records the validity window and approver.
5. When the operator retries under valid permissions, audit logs `ALLOW`, logs the command result creating a new execution, and eventually captures the real outcome from `JobRepository`. Each partition links to the new execution for traceability.

Minimum test suite:

| Test Case | Expected Outcome |
|---|---|
| Unauthenticated operator | Gateway returns `401`, logs security audit; zero job-control calls |
| Right role, wrong tenant/job scope | `DENY` with reasonCode, leaks zero execution details |
| Valid `RESTART` on already completed/unrestartable batch | `ALLOW` and command `FAILED` with business error code; never mislogged as `COMPLETED` |
| `STOP` accepted while workers still draining | Logs accepted command; final outcome tracks actual execution status |
| Two API replicas receive same idempotency key | Never triggers two independent control actions; audit and command ledger reconcile |
| Audit store fails before privileged action | Fail closed; `JobOperator` is not invoked |
| Audit store fails after command took effect | Alerts and reconciles against `JobRepository`; no blind retry |
| Worker retries / moves to another node | Records new worker identity while tracing back to initiating actor |
| Temporary permission expires or is revoked | Next request denied; permission-change event recorded |
| IAM policy or group changes | Permission snapshot and policy history explain past decisions |

A complete test verifies both the **security outcome** (accurate allow/deny) and the **evidence outcome** (all expected events exist, linking request → command → execution → result). Distributed environment tests should deliberately inject timeouts, disconnects, duplicate messages, and worker restarts to verify reconciliation.

## 10. Implementation Checklist

- [ ] Defined catalog of actions, roles, tenants, job groups, environments, and explicit grant conditions.
- [ ] All APIs, schedulers, and direct `JobOperator` call paths pass through the same authorization/audit enforcement point.
- [ ] Durably log both `ALLOW` and `DENY`, including early rejections at security filters/gateways.
- [ ] Decision, command result, final outcome, and permission-change events include identity, UTC timestamp, correlation ID, and policy version.
- [ ] Audits exclude secrets, item data, and sensitive payloads; operators have no permission to alter audit history.
- [ ] Retries, multi-instance APIs, partitioning, and remote workers enforce idempotency, identity correlation, and reconciliation.
- [ ] Fail-closed policy for privileged actions, alerts on audit loss, and runbooks for ambiguous command states.
- [ ] Effective-permissions inventory, periodic reviews, expired-access revocation, and approval evidence for sensitive operations.

**Core principle:** Operator permissions must bind to both the action *and* the exact resource scope; audits must prove who held permission, how it was exercised, whether the command took effect, and how the job ended. In scaled Spring Batch, reliable conclusions come from linking IAM policies, control-plane decisions, `JobOperator` invocation events, and ground-truth state from `JobRepository`.
