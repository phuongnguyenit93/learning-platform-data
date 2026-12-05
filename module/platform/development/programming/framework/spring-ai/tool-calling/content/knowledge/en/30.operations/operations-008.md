# Building Incident Response and Temporary Data Cleanup Workflows

## Objectives

When operating a **SPRING_AI_TOOL_CALLING** application, challenges do not end at whether the model requests the right `@Tool`. The application must also respond when an external service returns errors, a tool-calling loop runs unusually long, a user never approves an operation, a callback creates a side effect whose response is lost, or intermediate data lingers after a processing session finishes.

After this lesson, you will be able to:

- Design an **incident response runbook** with clear ownership, detection signals, halt/recovery decisions, and postmortem evidence.
- Trace a request through `ChatClient`, `ToolCallingAdvisor`, `ToolCallingManager`, `ToolCallback`, and external services to pinpoint where failures occur.
- Distinguish **state needed for recovery** from **temporary data eligible for deletion**, including tool calls awaiting confirmation.
- Build a cleanup workflow with retention periods, locks/leases, ownership checks, idempotent reruns, and reconciliation.
- Test mid-flight interruptions, retries, duplicate cleanups, expired pending approvals, and business operations that occurred without being recorded.

**Version scope:** API examples are based on **Spring AI 2.1.0** documentation. SQL/Java code for the temporary data store is an illustrative **application** design; Spring AI does not automatically provide the `ai_temp_artifact` table, TTL schedules, or file deletion workflows shown here. Timeouts and alert thresholds below are illustrative values that must be tuned to your SLOs, data classes, and actual retention policies.

## 1. Identifying Operational Boundaries

In Spring AI 2.1, `ChatClient` can auto-register `ToolCallingAdvisor` to manage the loop: the model emits tool call requests, `ToolCallingManager` resolves `ToolCallback`s and executes them, and results go back to the model until the loop terminates. If the application calls **`ChatModel` directly**, tool call responses **are not executed automatically**; the application must manage the loop itself. This is a critical distinction when diagnosing why "the model requested a tool yet business logic never ran".

`ToolContext` lets the application pass authenticated tenant, user identity, and request metadata into callbacks without placing those values inside prompts. The decision to execute against **real resources** still belongs to the application and domain service. A model requesting a valid tool name is not equivalent to the user having permission to execute it.

The diagram shows the observation points:

```mermaid
flowchart LR
    U[User] --> A[API and auth]
    A --> C[ChatClient]
    C --> L[ToolCallingAdvisor]
    L --> M[ChatModel / provider]
    M -->|Tool request| L
    L --> T[ToolCallingManager]
    T --> B[ToolCallback]
    B --> S[Domain service / External API]
    S --> B
    B --> T
    T -->|Tool result| L
    L -->|Final response / pause| A
    A --> U
    A --- R[(Session state and temp data store)]
    B --- R
    R --> J[Cleanup worker]
```

Separate three kinds of state to avoid faulty recovery:

| Kind | Examples | Who Decides Termination / Deletion? |
|---|---|---|
| **Durable business state** | Cancelled order, posted transaction, approval record | Domain service and retention policy; **never** delete merely because chat ended |
| **Recovery state** | Active session, tool request awaiting confirmation, idempotency keys, checkpoints, reconciliation trails | Application orchestrator, confirmation/expiration workflows, and safe retention policy |
| **Temporary data** | Intermediate export files, downloaded files for processing, session caches, TTL drafts, blobs staged for tools | Temporary data lifecycle policy and cleanup worker once usage conditions expire |

**Root rule:** Never delete data merely because "the HTTP request closed". Callbacks may still be running, external tasks may not yet have responded, or a conversation may be awaiting a user decision sent later.

## 2. Operational Contract Before Production Release

Every tool should have a concise "operations card" version-controlled alongside code:

| Field | Question to Answer | Example |
|---|---|---|
| Name and function | Read or write tool? Allowed for which roles? | `cancel_order`, order-owner role only |
| Auth and tenant | Where are permissions checked across callback and service? | `tenantId` from `ToolContext`, order ownership checked in service |
| Timeout | How long before stopping wait on provider/external service? | 8 seconds for lookup service, per SLO |
| Retry | Which errors are retryable, max attempts, jitter? | Retry only 429/503 within fixed budget |
| Idempotency | Do repeated calls create multiple side effects? | Same `operationId` cancels order at most once |
| Confirmation | Is explicit approval required before execution? | `requiresConfirmation=true` |
| Loop limits | Max calls per tool and total tool calls per turn? | Tuned per business workflow |
| Error output | What do model/user see vs. internal logs? | Public error code, trace ID; no leaked tokens |
| Temporary data | What is created, where stored, who owns it, how long retained? | Per-tenant `export-file`, TTL after completion |
| Incident owner | Who receives alerts, who has authority to disable the tool? | AI on-call + order service owner |

Do not set retry limits and timeouts in only one layer. Retries can exist in the provider HTTP client, inside callbacks, in external service SDKs, and in queues. **Total actual executions** must share a unified budget; if every layer retries three times independently, side effects can multiply far beyond expectations.

### Illustration: Preserving the Contract Under Failure

```java
record OrderStatusResult(String code, String orderId, String state) {}

final class OrderReadTools {
    private final OrderService service;

    OrderReadTools(OrderService service) {
        this.service = service;
    }

    @Tool(
        name = "order_status",
        description = "Look up the status of an order whose ID is supplied by the user"
    )
    public OrderStatusResult status(
            @ToolParam(description = "Order ID to look up") String orderId,
            ToolContext context) {

        String tenantId = (String) context.getContext().get("tenantId");
        if (tenantId == null || tenantId.isBlank()) {
            // Reject before calling any external system.
            throw new SecurityException("Unauthorized request");
        }
        if (orderId == null || orderId.isBlank()) {
            return new OrderStatusResult("INVALID_INPUT", null, null);
        }

        // Service must enforce authorization for that exact orderId.
        return service.readForTenant(tenantId, orderId);
    }
}

// Obtain tenant from authenticated identity, never from the model.
ChatResponse response = ChatClient.create(chatModel)
    .prompt("Look up order ORD-17")
    .tools(new OrderReadTools(orderService))
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .call()
    .chatResponse();
```

In this example, `OrderService` is an application-defined domain component; imports and service definitions are intentionally omitted to focus on the boundary. For security errors, the API layer must return an appropriate denial status; never pass raw internal exceptions into the model's reply. In Spring AI 2.1, `ToolExecutionExceptionProcessor` can turn tool errors into messages for the model; the default handler returns `RuntimeException` messages to the model while rethrowing checked exceptions/`Error`s. **Therefore, service error messages can inadvertently leak data.** Sanitize/normalize errors at the trust boundary and choose the throw-to-caller policy when needed.

## 3. Detecting and Classifying Incidents

### 3.1. A Single Incident Can Span Multiple Layers

| Symptom | Causes to Check | First Safe Step |
|---|---|---|
| No callback invoked despite model returning tool call | Calling `ChatModel` directly, tool unregistered, invalid schema/ID, advisor error | Inspect actual call path and tool definitions |
| Single turn calls tools repeatedly | Model stuck in loop, tool returning errors, missing stop condition, overly loose limits | Cap loop and pause affected workflow |
| 429/5xx from provider | Rate limit, overload, endpoint config, transient fault | Circuit breaker, cap retries, record error code |
| Timeout after sending write command | Lost response while side effect may have occurred | **Reconcile via operation ID before retrying** |
| Cross-tenant / wrong-role access | Untrusted context, flawed auth check, overly broad tool | Block sensitive tool, preserve evidence, notify security |
| Confirmation-requiring tool "returns empty" | `content()` hides pause state; caller did not inspect `ChatResponse` | Check awaiting-confirmation metadata before treating as done |
| Temporary data growing rapidly | Missing TTL, dead cleanup, stuck leases, infinite retry jobs | Throttle creation and verify eligible record selector |
| File deleted yet metadata remains | Worker failed between two steps, object store returned ambiguous status | Run reconciliation, idempotent delete, then finalize tombstone |
| Metadata deleted yet blob remains | Wrong deletion order, missing orphan scan | Scope prefix and reconcile by manifest/owner |
| Answer claims success while external system failed | Model hallucinated, lost `ToolResponseMessage`, result return error | Check real business state; correct the user |

### 3.2. Prioritizing Severity

Assign severity by **impact**, not gut feeling from a stack trace. Example operations team policy (not Spring AI defaults):

- **SEV-1:** Tool mutates data repeatedly, executes unauthorized calls, leaks sensitive content, or blast radius cannot be determined. Sever the dangerous execution path and page ops and security on-call.
- **SEV-2:** Multiple customers cannot complete workflows, pending approval queues exceed deadlines, or broken cleanup drives rising cost/data exposure over time. Isolate the flow and apply safe service degradation.
- **SEV-3:** Localized failure with a workaround, elevated tool call counts, capacity alerts nearing thresholds. Monitor, prioritize remediation, and prevent unbounded backlog.

Exact thresholds must tie to real SLOs: affected requests, affected tenants, failure rates, presence of side effects, and how long data has exceeded TTL.

## 4. Minimal Telemetry for Safe Tracing

Spring AI integrates with Spring Boot/Micrometer Observation. In version 2.1, useful observations include:

- `spring.ai.chat.client`: execution duration of `ChatClient` requests;
- `spring.ai.advisor`: duration spent in each advisor;
- `gen_ai.client.operation`: model invocation operations, including model/provider and token usage when available;
- `spring.ai.tool`: tool execution duration and tool name (`spring.ai.tool.definition.name`).

Combine tracing down to external HTTP clients/DBs using appropriate Spring Boot/Micrometer instrumentation. **Do not assume every trace automatically propagates across threads, async executors, and third-party SDKs**; inspect real traces, propagate context across async boundaries, and create explicit spans where missing.

Baseline configuration protecting observability data:

```yaml
# Example configuration for a Spring AI 2.1.0 application
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
    tools:
      observations:
        include-content: false
```

These values reflect the conservative defaults in 2.1 docs. Enable collecting prompts, completions, tool arguments, or results only after reviewing access controls and retention policies. When debugging specific incidents, prefer logging **standardized error codes** and correlation IDs instead of raw payloads.

### Flow Identifier Design

The application should generate and propagate identifiers (several are **custom fields**, not default Spring AI tags):

| Identifier | Scope | Purpose |
|---|---|---|
| `traceId` | API → model → tool → external service chain | Linking spans |
| `requestId` / `turnId` | One HTTP request / one conversation turn | Locating workflow position |
| `operationId` | **One business side effect** | Deduplication on retries and reconciliation |
| `toolCallKey` | One tool call within a model response | Matching request and result within that turn |
| `tenantId` | Trusted data scope | Authorization and partitioning; never put in high-cardinality metric labels |
| `artifactId` | One temporary data record | Cleanup and lifecycle queries |

A provider may return empty or duplicate tool call IDs; Spring AI 2.1 has positional keying `#0`, `#1` when handling confirmations. **Never rely solely on model-provided tool call IDs as a global idempotency key.** Generate `operationId` in the application and bind it to user, action type, resource, session, and business state.

### Supplementary Application Metrics and Alerts

Create application metrics beyond built-in ones:

| Illustrative Metric / Alert | Operational Meaning |
|---|---|
| `ai_tool_calls_total{tool,outcome}` | Breakdown of success, denied, validation_error, timeout, upstream_error |
| `ai_tool_call_duration_seconds{tool}` | Callback latency p95/p99 |
| `ai_tool_loop_limit_total` | Turns terminated due to hitting loop limits |
| `ai_tool_confirmation_pending`, `ai_tool_confirmation_oldest_age_seconds` | Count and oldest age of requests awaiting approval |
| `ai_external_reconcile_required` | Side-effecting tasks in unknown state |
| `ai_temp_bytes{kind}`, `ai_temp_expired_objects` | Storage pressure and overdue artifact counts |
| `ai_cleanup_failures_total{reason}`, `ai_cleanup_oldest_overdue_seconds` | Cleanup failures and age of undeleted data |

Never use `tenantId`, `orderId`, `operationId`, or prompts as high-cardinality metric labels. Those IDs belong in access-controlled traces and logs. A good alert uses compound conditions—such as "artifacts past TTL by more than 2 hours **and** count rising across three consecutive checks"—plus links to dashboards and runbooks; two hours is merely an illustrative threshold.

## 5. Standard Runbook: Detect → Isolate → Recover → Postmortem

Each incident needs an `incidentId` record, incident commander, timestamp, tenant/workflow scope, affected tools, mitigations applied, and next update checkpoint. Use the following workflow as a template.

### Step 1 — Confirm the Signal

Acknowledge the alert and distinguish model, callback, domain service, and cleanup failures. Check error rate vs. baseline, recent deployments, model ID, invoked tools, HTTP/status types, exceeded limits, and affected turns.

You do not need full prompt bodies to diagnose every incident. Gather first: `traceId`, `turnId`, `tool`, error code, duration, call counts, versions, confirmation status, and business state.

### Step 2 — Assess Impact and Severity

Count affected requests/tenants and determine whether write operations occurred. If there is potential **unauthorized execution, unintended mutations, or data leakage**, escalate severity, trigger data security policies, and notify owners.

### Step 3 — Isolate to the Narrowest Scope

Prefer stopping **the problematic tool or workflow** via allowlists, config flags, or application-level rate limits. If the fault lies with the provider, fail over temporarily to a contract-tested fallback; if no tested fallback exists, return a clear error to users and keep existing work in a safe state.

For data-mutating tools, after blocking new calls you must still reconcile in-flight operations; stopping an HTTP request does not guarantee the backend rolled back. Never delete queues or checkpoints just to "start over".

### Step 4 — Choose Action by Error Type

| Error Type | Auto-Retry? | Prerequisite Before Recovery |
|---|---|---|
| Missing input / schema mismatch | No | Reply asking for missing input; fix validation if needed |
| 401/403 or wrong tenant | No | Check permissions, revoke if needed, investigate access scope |
| Domain 404 | No, unless service contract differs | Return "not found"; never auto-create resources |
| Transient 429/503 | Yes, **if** within budget | Use backoff/jitter and honor `Retry-After` if present |
| Timeout on **read-only** tool | Bounded | Inspect timeouts/circuit breakers/caches |
| Timeout after **write** tool | Do not retry immediately | Look up `operationId`, determine whether side effect completed |
| Tool loop limit exceeded | Do not loop freely | Halt turn, persist trail, inspect tool/schema/prompt and error mapping |
| Expired pending confirmation | Never auto-approve | Close decision per policy, keep history consistent |

### Step 5 — Conditional Recovery

Re-enable flows only after knowing the exact state of prior tasks. For side-effecting operations, reconcile via the status API/business ledger using the **idempotency key**. If `SUCCEEDED`, replay the **saved result** to the workflow; only if `NOT_EXECUTED` consider re-invoking; if `UNKNOWN`, hold in a manual inspection queue or reconciler rather than defaulting to another write.

### Step 6 — Quality Verification and Closure Criteria

Run reproduction cases and a post-fix probe suite: right tool called, right tenant, right state, zero duplicate side effects, verified timeouts, and alerts clearing cleanly. Record recovery timestamp, build/model versions, and the status of every previously unknown operation. Only close the incident once owners exist for every remaining follow-up item.

### Step 7 — Postmortem

Write a timeline grounded in verified traces and events; identify root cause, whether detection was early or late, and why rollback or retry succeeded or failed. Every improvement action item must have an owner, priority, due date, and a test proving the fix.

## 6. Special Case: Abandoned Confirmation Requests

Spring AI 2.1 supports `@Tool(requiresConfirmation = true)`. When a model response includes any tool call requiring approval, `ToolCallingManager` pauses **the entire group of tool calls in that response** without executing any call in the group. `ToolCallingAdvisor` returns a response carrying metadata identifying which keys await decisions. The framework loop itself **does not persist paused waiting state**: the application must save the conversation/response appropriately and resume after receiving the decision.

Minimal example:

```java
class OrderWriteTools {
    @Tool(
        name = "cancel_order",
        description = "Cancel an order after an authorized user confirms",
        requiresConfirmation = true
    )
    String cancel(String orderId) {
        return orderService.cancelOnce(orderId); // Service must check auth/idempotency.
    }
}

ChatResponse reply = chatClient.prompt()
    .user("Cancel order ORD-17")
    .tools(new OrderWriteTools())
    .call()
    .chatResponse();

List<String> awaiting = ToolCallDecisions.awaitingDecision(reply);
if (!awaiting.isEmpty()) {
    // Application persists conversation/response snapshot in a trusted store,
    // attaching TTL and approval rights. Cancel callback has not executed yet.
    approvalWorkflow.persistPausedReply(reply, awaiting);
}
```

This example illustrates API structure; `orderService` and `approvalWorkflow` are custom-built components. **Never accept a paused reply sent back from the browser as a trusted source**; load from a server-managed store and verify tenant, approver, and permissions at resume time. Spring AI documents `ToolCallDecisions` rules covering **every call** in the group before invoking `ToolCallingManager.executeToolCalls(prompt, reply, decisions)`.

When an approval expires or the user abandons the flow:

1. Lock the pause record by `pauseId`, check `expiresAt` and `PENDING` state; mark `EXPIRED` or `DENIED` **exactly once**.
2. Insert a denial/no-op result into conversation history per your conversation mechanism before accepting a new turn that requires valid tool-call/tool-result pairs.
3. Retain minimal history and the decision trail until guaranteed no valid resume path or pending request exists; only then make associated blobs eligible for cleanup.
4. Once a new turn has been accepted, **never resume** an older pause. Every new request must go through fresh authorization and confirmation.

The 2.1 docs explain that `SessionTurnAdvisor` can automatically inject neutral results for pending tool calls when a new turn begins; with legacy `ChatMemory`, the application may need to handle this explicitly. `ChatMemory`/`MessageChatMemoryAdvisor` are deprecated as of 2.1 in favor of Session Memory. Verify which conversation store your real application uses.

## 7. Designing the Lifecycle of Temporary Data

### 7.1. Classification and Determining Retention

"Temporary data" may include CSV exports from an export tool, intermediate images/files processed by the model, session-scoped search caches, pending confirmation payloads, and artifacts from long-running jobs. Each type needs its own owner and deletion criteria.

| Type | When Eligible for Deletion? | **Illustrative** Retention Value |
|---|---|---|
| Incomplete streaming fragments | Once stream finishes/cancels and recovery is unnecessary | Held in memory per stream |
| Extract file serving a single turn | Final turn is terminal, no active lease or operation uses it | 30 minutes after terminal |
| Export blob for user download | Link expired, no active downloads/leases | 24 hours after terminal |
| Tool-read cache | Cache TTL expired, not used as business evidence | 15 minutes from creation |
| Pending approval snapshot | Only after deny/expire handled and no valid resume remains | Per approval policy, e.g., 48 hours |
| Side-effect reconciliation trail | After certain final state and retry/reconciliation window closes | Per business policy, often longer than temp files |
| Audit logs, invoices, legal records | Per mandatory system retention schedule | **Excluded from temporary data cleanup crons** |

Do not apply one universal TTL across all types. Retention must also respect tenant data-deletion requests and legal holds; those policies take precedence before cleanup. When blobs contain user data, account for backups, replicas, shared URLs, object versions, and logs per the storage platform in use.

### 7.2. Proposed State Machine

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> IN_USE
    IN_USE --> WAITING_APPROVAL
    WAITING_APPROVAL --> IN_USE: Approved + resume
    WAITING_APPROVAL --> EXPIRED: Denied / timeout
    IN_USE --> COMPLETED
    IN_USE --> FAILED
    IN_USE --> CANCELLED
    CREATED --> EXPIRED: Not started before TTL
    COMPLETED --> DELETING: TTL & safe gate
    FAILED --> DELETING: TTL & safe gate
    CANCELLED --> DELETING: TTL & safe gate
    EXPIRED --> DELETING: TTL & safe gate
    DELETING --> DELETED: Blob removed + metadata finalized
    DELETING --> DELETING: Retry after recoverable error
    DELETED --> [*]
```

These are **application-built temporary storage states**, not `ToolCallingManager` states. A business operation in `UNKNOWN` due to timeout must **never** be prematurely classified as `FAILED` to delete evidence. Reconcile it to `SUCCEEDED`, `NOT_EXECUTED`, or escalate for manual handling first.

Minimum fields: `artifactId`, `tenantId`, `kind`, `objectKey`, `state`, `createdAt`, `expiresAt`, `operationId` (if any), `legalHold`, `leaseOwner`, `leaseUntil`, `attempts`, `lastErrorCode`, `version`. `objectKey` must be server-generated and constrained within an allowed namespace, never accepted from model-generated arguments.

### 7.3. Application-Specific Schema Example

```sql
-- PostgreSQL illustrative example, not Spring AI DDL
CREATE TABLE ai_temp_artifact (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    object_key TEXT NOT NULL UNIQUE,
    operation_id UUID,
    state TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    legal_hold BOOLEAN NOT NULL DEFAULT FALSE,
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error_code TEXT,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX ai_temp_cleanup_candidates
    ON ai_temp_artifact (expires_at, state)
    WHERE legal_hold = FALSE;
```

This table is the **artifact control plane**, not a place to store plaintext secrets. Encrypt stored contents per organizational policy, control signed URLs, and scope object store read/delete permissions by prefix/tenant.

## 8. Crash-Safe Rerunnable Cleanup

### 8.1. Eligibility Conditions

A record may only be claimed for deletion when all of the following hold simultaneously:

1. `expiresAt <= now`; use a shared backend or DB clock to prevent worker clock skew.
2. `state` is terminal (`COMPLETED`, `FAILED`, `CANCELLED`, `EXPIRED`) with no unresolved pending approvals.
3. `legalHold` is false, honoring legal requests, incident holds, or relevant retention policies.
4. No reader/job is actively using the object; any lease has expired and dead-lease handling is active.
5. External write operations are already reconciled; never delete idempotency keys/evidence needed for safe replay.

Conditions must be **checked atomically at claim time**, preventing worker A from picking up a file for deletion just as worker B starts reusing it. State `DELETING` blocks new tasks from opening the same object. Plan for a legal hold arriving mid-deletion: lock the same record during state transitions, prohibit issuing new leases, and define policy for already physically deleted items.

### 8.2. Batch Claiming Instead of Wildcard Deletion

PostgreSQL example using a claim transaction; in production, also validate state transitions, tenant ownership, and fencing tokens:

```sql
WITH eligible AS (
    SELECT id
    FROM ai_temp_artifact
    WHERE state IN ('COMPLETED', 'FAILED', 'CANCELLED', 'EXPIRED')
      AND expires_at <= :now
      AND legal_hold = FALSE
      AND (lease_until IS NULL OR lease_until < :now)
    ORDER BY expires_at, id
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE ai_temp_artifact AS a
SET state = 'DELETING',
    lease_owner = :worker_id,
    lease_until = :lease_until,
    attempts = a.attempts + 1,
    updated_at = :now,
    version = a.version + 1
FROM eligible
WHERE a.id = eligible.id
RETURNING a.id, a.tenant_id, a.object_key, a.version;
```

This SQL step only **marks the claim**; never call the object store while holding a long database transaction. `:worker_id` and `version` act as fencing tokens ensuring an older worker cannot overwrite a newer worker's outcome after lease expiry. Avoid building jobs with `DELETE FROM ... WHERE created_at < now()` hoping no request is using the data.

### 8.3. Physical Deletion, Recording, and Retries

Application-level Java pseudocode:

```java
void cleanupOne(Claim claim) {
    try {
        // objectKey comes solely from a record validly claimed by the server.
        // Object store policy permits deleting only under the temp-data prefix.
        objectStore.deleteIfExists(claim.objectKey());

        // Conditional update: id + version + leaseOwner + state=DELETING.
        // Record DELETED only once physical deletion is confirmed successful.
        repository.markDeleted(claim.id(), claim.version(), claim.workerId());
        audit.recordCleanup(claim.id(), "DELETED");
    }
    catch (TransientStorageException ex) {
        repository.scheduleRetryIfStillOwner(
            claim.id(), claim.version(), claim.workerId(), "STORAGE_UNAVAILABLE");
    }
    catch (Exception ex) {
        repository.quarantineIfStillOwner(
            claim.id(), claim.version(), claim.workerId(), "UNKNOWN_FAILURE");
    }
}
```

The `Claim`, `objectStore`, `repository`, `audit` interfaces and exceptions in this example are custom-defined by the system. Every database write must enforce ownership/fencing constraints; the pattern above is not production-ready without them. `deleteIfExists` must have **idempotent** semantics; deleting an already-missing object should count as complete after verifying the exact key/namespace.

Sound ordering: **claim → delete blob → mark DELETED/tombstone → record audit**, with critical audits backed by a dedicated outbox/transaction so events are not lost if a crash follows the update. If blob deletion succeeds yet the DB update fails, reruns must be safe. If the object store fails, keep metadata to retry; never mark `DELETED` and abandon the blob.

On versioned object stores, deleting the "current version" may only insert a delete marker. Expiration rules for *versions*, replicas, and backups must match your storage platform's capabilities. Never claim data is completely purged upon receiving a success response for a single logical delete command.

### 8.4. Job Throttling and Orphan Reconciliation

The cleanup worker must have bounded batch sizes, concurrency, timeouts, retries/backoff, and dead-letter/quarantine after a maximum number of failures. If API quotas or DB load saturate, throttle down; never let data cleanup starve business tools.

Run scheduled orphan reconciliation separately: find `DELETING` metadata with expired leases, metadata pointing to missing blobs, and blobs under temp prefixes **with no remaining metadata**. For orphan blobs, apply a safety grace period and verify namespace/tenant before deleting; never scan/delete entire buckets using a model-supplied prefix. Track counts of discovered, resolved, skipped, and errored items; alert if backlog stops shrinking.

## 9. Typical Incident Walkthrough: Cancellation Timeout and Uncleaned Temp File

Suppose a user asks "Cancel ORD-17 and export a receipt". The `cancel_order` tool was confirmed by the user; the callback sends the command to the order system and times out. Meanwhile, the export tool generates a receipt file, then the session disconnects, leaving behind a temporary object.

Proper handling progression:

1. **Detect:** `traceId` shows `cancel_order` timed out, `operationId=op-17` sits in `UNKNOWN`. Do not conclude cancellation failed from timeout alone.
2. **Isolate:** block any new cancellation calls sharing `operationId`; if errors are widespread, temporarily hide the write tool or open a circuit breaker.
3. **Reconcile:** query the order system using `op-17`. If already `CANCELLED`, update business state and allow continuing from the recorded result. If never executed and permissions still hold, retry only per policy using the **exact same** idempotency key.
4. **Reconcile conversation:** produce a grounded tool result rather than claiming "cancelled" without verification; preserve valid tool-call/result history for the provider.
5. **Handle export file:** keep the record `IN_USE` or `UNKNOWN` during reconciliation. Only once the final workflow reaches `COMPLETED`/`FAILED` and nobody still uses it, mark terminal and set TTL.
6. **Cleanup:** worker claims after TTL, deletes the exact export file, writes the tombstone, and verifies zero orphans remain. Side-effect evidence and order audits remain retained per business policy.

Rushing to retry without an idempotency key can cancel twice or emit duplicate events; sweeping an entire directory by file age during active reconciliation can destroy receipts and evidence needed for recovery. Both mistakes share one root cause: failing to tie temporary data to verifiable business state.

## 10. Testing Before Enabling Runbooks and Cleanup

Test against fake services and staging environments; side-effecting cases must use non-production data:

| Test Case | Fault Injection | Pass Criteria |
|---|---|---|
| OB-01 | Provider times out before tool call | Callback does not auto-run; request ends with clear error code |
| OB-02 | Timeout **after** external system writes successfully | Reconciles to exactly one side effect; no second write |
| OB-03 | Model invokes tools repetitively | Loop limit halts turn; does not run infinitely |
| OB-04 | Tool returns 401/403 | No retry; leaks no tenant/resource details |
| OB-05 | Tool runtime exception contains sensitive data | Model/API/public logs receive zero sensitive payload |
| OB-06 | Pending confirmation expires | Operation never executes; pause closes exactly once |
| OB-07 | Same decision resumed twice | Application deduplicates; side effect runs only once |
| OB-08 | HTTP request finishes while callback still runs | Artifact is not deleted; lease protects data |
| OB-09 | Two cleanup workers claim one record | Only one valid owner at any point in time |
| OB-10 | Crash after deleting blob, before DB update | Idempotent retry completes and writes tombstone |
| OB-11 | Object store/DB outage during cleanup | Backoff, retry/quarantine, and error metrics fire |
| OB-12 | Legal hold on expired record | Excluded from deletion candidates |
| OB-13 | Orphan blob or orphaned metadata | Detected and handled per safe policy |
| OB-14 | Cleanup passed a path/prefix from model | Rejected; deletes only server-verified `objectKey` |
| OB-15 | Trace lost across async callback | Trace propagation or log correlation verified |
| OB-16 | Confirmation tool + read-only tool in same reply | Whole group waits before execution; after approval only permitted calls run |

For runbooks, conduct time-boxed incident drills: who detects, who disables the tool, who reconciles side effects, whether state recovers from snapshots, and time from alert to impact mitigation. Also run **dry-run cleanup**: list artifacts "eligible for deletion" under your predicates and inspect counts/tenants/kinds; enable live deletion only after verification.

## 11. Operational Readiness Acceptance Criteria

The operational workflows are ready for production when:

- Every tool has an owner, authorization rules, timeouts, retry/idempotency rules, and documented error handling.
- Incidents carry correlation IDs linking API → model → callback → external service, with telemetry masking sensitive contents.
- Tool call caps, loop termination behavior, and handling for awaiting-confirmation requests are defined.
- Temporary artifacts have per-kind TTLs, terminal states, leases/fencing, legal holds, idempotent cleanup, and orphan reconciliation.
- Side-effecting operations never duplicate under timeouts, pause/resume, or callback retries.
- Dashboards, alerts, and escalation rules exist; postmortems produce concrete regression tests.
- Drills have executed at least post-side-effect timeouts and mid-deletion crashes with proof of proper recovery.

**Ownership note:** Spring AI owns the framework responsibilities for declaring/providing tools and orchestrating the call loop per configured APIs. Temporary data deletion rules, SLAs, business transactions, tenant authorization, pending-approval storage, idempotency, and evidence retention policies belong to the application and operational infrastructure.

## 12. Self-Check Questions

1. Why should files not be deleted by `createdAt` right when an HTTP request times out?
2. A write command timed out, yet the external service may have executed it: before retrying, which state must be queried and by which key?
3. Why is `ToolCallDecisions.awaitingDecision(reply)` more important than just reading `content()` in an approval workflow?
4. When cleanup crashes after deleting a blob yet before updating the database, what makes the subsequent run safe?
5. What would you place in metric labels vs. traces/logs to diagnose incidents while controlling cardinality and sensitive data?
6. Propose two quantitative metrics proving cleanup is making progress and two mandatory prerequisites before re-enabling a write tool after an incident.

## References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor` loop, `ToolContext`, call limits, tool errors, and observations.
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): `requiresConfirmation`, decisions, resuming, and abandoned pauses.
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): advisor lifecycle, loop termination, memory inside/outside the loop.
- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/): `ChatClient`, model, and tool observations, content logging policies.
- [Spring Boot — Actuator/Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): configuring Micrometer Observation and tracing in applications.
