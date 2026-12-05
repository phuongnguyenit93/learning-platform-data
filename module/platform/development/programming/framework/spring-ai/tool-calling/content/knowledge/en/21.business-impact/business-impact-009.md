# Recovering When an Application Stops Mid-Action Chain

An AI request can trigger multiple sequential business actions: checking stock, reserving inventory, capturing payment, creating a shipment, and sending notifications. If the application process stops after reserving stock or capturing payment but before recording the next step, re-sending the entire prompt and re-running the tool loop can produce duplicate side effects.

To recover safely, the application must persist workflow state and per-step outcomes to durable storage. Conversation history helps the model understand context, yet it cannot replace an operation ledger. When the application restarts, a worker reads the persisted state, determines which steps completed, which need reconciliation, and which can rerun using an idempotency key.

Spring AI provides tool invocation and loop orchestration; responsibility for recovering a chain of business actions rests with the application. For multi-step chains with side effects, design them as a durable workflow or saga instead of treating a single `ChatClient.call()` as an atomic transaction.

## Why Cannot the Tool Loop Recover a Workflow Automatically?

In Spring AI 2.x, `ToolCallingAdvisor` orchestrates model turns and executes `ToolCallback` via `ToolCallingManager`. The loop retains message history so the model receives tool results on the next turn. That state serves a single active interaction; it does not automatically persist full business progress to recover after a JVM kill, container replacement, or power loss.

Where the tool-calling loop resides varies by version:

| Version | Execution Mechanism | When Observing and Checkpointing Each Iteration |
| --- | --- | --- |
| Spring AI 1.x | Tool execution loop runs inside `ChatModel` via `ToolCallingManager` | Use user-controlled execution, e.g., disable `internalToolExecutionEnabled` in `ToolCallingChatOptions` and drive each turn manually. |
| Spring AI 2.x | `ToolCallingAdvisor` manages the loop inside `ChatClient`'s advisor chain | Use user-controlled execution by disabling auto-registration per request (`AdvisorParams.toolCallingAdvisorAutoRegister(false)`) or building a custom advisor/orchestrator. |

Loop-control options let the application observe every tool call, yet by themselves they still do not create a durable workflow. Regardless of version, the application must persist an operation ledger, idempotency keys, and side-effect outcomes. When a tool callback merely initiates a background workflow, the automatic loop can remain; when each iteration needs its own checkpoint, own the loop at the application layer.

Example order-creation workflow:

1. Validate products and pricing.
2. Reserve inventory.
3. Capture payment.
4. Create shipment.
5. Send confirmation notification.

Suppose steps 2 and 3 completed, and then the process stopped before persisting step 3's outcome. On restart, the application cannot simply look at conversation history and infer whether funds were captured. Calling the payment capture API again with a new request could charge the customer twice.

Three distinct states must be distinguished:

| State | Meaning | How to Recover |
| --- | --- | --- |
| Confirmed completed | Step outcome and external reference are durably persisted | Skip this step and advance to the next step. |
| Not started | No intent recorded and target system never called | Claim and execute the step. |
| Outcome unknown | Request sent externally, yet process stopped before persisting result | Reconcile with the target system or retry with the same idempotency key. |

Never treat "outcome unknown" as "failed." This is a common gap between external side effects and local database commits.

## Conversation History Differs from Workflow State

Conversation history stores user, assistant, tool call, and tool response messages. Workflow state stores what actually happened in the business domain: whether stock was reserved, what transaction ID payment has, whether a shipment was created, and what step comes next.

| Data | Conversation History | Workflow State / Operation Ledger |
| --- | --- | --- |
| User's question | Yes | Can store a reference or summary if needed for audit. |
| Tool call arguments | May appear in transcript | Store validated inputs and step identity if needed for replay/reconciliation. |
| Tool response | May appear in transcript | Store structured business outcomes and external references. |
| Side-effect status | Not reliable enough to conclude | Authoritative source of truth. |
| Retry count, lease, next attempt | No | Yes. |
| Compensation and reconciliation | No | Yes. |

A model response can be lost after a service already executed a tool. Conversely, conversation history may contain a tool call request whose callback never ran. Therefore, never use the presence of a `ToolResponseMessage` or assistant tool call to deduce database or payment provider state.

On resume, the application reads the operation ledger first. If the model must continue the conversation, build the prompt from a summary derived from verified business state. Never ask the model to guess whether a side effect occurred.

## Modeling Workflows as Durable Steps

Instead of storing a single `completed` flag for the whole chain, persist individual steps. Each step has a stable identifier and its own status.

Example order workflow:

| Order | Step Key | Action | Outcome to Persist |
| ---: | --- | --- | --- |
| 1 | `VALIDATE_ORDER` | Validate data and pricing | Price version, total amount, eligibility checks. |
| 2 | `RESERVE_STOCK` | Reserve inventory | Reservation ID, hold expiration. |
| 3 | `CAPTURE_PAYMENT` | Capture funds | Payment ID, status, amount, and currency. |
| 4 | `CREATE_SHIPMENT` | Create shipment | Shipment ID, tracking number. |
| 5 | `SEND_CONFIRMATION` | Send notification | Notification ID or delivery status. |

Each step needs:

- `workflowId`: workflow identifier.
- `stepKey`: stable step name within the workflow version.
- `status`: current status.
- `idempotencyKey`: stable key for a single logical action.
- `attemptCount` and `nextAttemptAt`: retry control.
- `requestSnapshot` or reference to validated inputs.
- `resultSnapshot` or external reference after execution.
- `startedAt`, `completedAt`, `lastErrorCode`.
- `leaseOwner`, `leaseUntil`, and `version` for worker coordination.

Do not store full prompts, `ToolContext`, or personal data in the operation ledger unnecessarily. Persist only the minimal payload needed to resume business logic; encrypt sensitive fields and enforce appropriate retention.

### Suggested Status Table

Workflows can use these statuses:

| Status | Meaning |
| --- | --- |
| `ACCEPTED` | Request accepted and workflow persisted. |
| `RUNNING` | A worker is actively processing. |
| `WAITING_RETRY` | A step hit a transient error and awaits retry time. |
| `WAITING_APPROVAL` | Awaiting confirmation from an authorized person. |
| `NEEDS_RECONCILIATION` | Side-effect outcome unclear or requires manual reconciliation. |
| `COMPENSATING` | Executing compensating actions. |
| `SUCCEEDED` | All required steps completed. |
| `FAILED` | Workflow stopped due to an unrecoverable error. |
| `COMPENSATED` | Steps needing compensation succeeded. |
| `CANCELLED` | Workflow canceled before further side effects occurred. |

Each step can use `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, `RETRYABLE_FAILURE`, `TERMINAL_FAILURE`, `UNKNOWN_OUTCOME`, `COMPENSATION_PENDING`, and `COMPENSATED`. Separating `UNKNOWN_OUTCOME` from `FAILED` prevents workers from accidentally re-running an operation that may already have succeeded.

## The Operation Ledger Is the Source of Truth

A simple schema can separate workflows and steps:

```sql
CREATE TABLE business_workflow (
    id                  UUID PRIMARY KEY,
    tenant_id           VARCHAR(100) NOT NULL,
    workflow_type       VARCHAR(100) NOT NULL,
    workflow_version    INTEGER NOT NULL,
    idempotency_key     VARCHAR(200) NOT NULL,
    status              VARCHAR(40) NOT NULL,
    current_step        VARCHAR(100),
    version             BIGINT NOT NULL DEFAULT 0,
    lease_owner         VARCHAR(150),
    lease_until         TIMESTAMP,
    next_attempt_at     TIMESTAMP,
    last_error_code     VARCHAR(100),
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL,
    CONSTRAINT uq_workflow_tenant_idempotency
        UNIQUE (tenant_id, idempotency_key)
);

CREATE TABLE workflow_step (
    id                  UUID PRIMARY KEY,
    workflow_id         UUID NOT NULL REFERENCES business_workflow(id),
    step_key            VARCHAR(100) NOT NULL,
    status              VARCHAR(40) NOT NULL,
    idempotency_key     VARCHAR(250) NOT NULL,
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    request_ref         VARCHAR(500),
    result_ref          VARCHAR(500),
    external_reference  VARCHAR(200),
    started_at          TIMESTAMP,
    completed_at        TIMESTAMP,
    last_error_code     VARCHAR(100),
    version             BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_workflow_step UNIQUE (workflow_id, step_key),
    CONSTRAINT uq_step_idempotency UNIQUE (idempotency_key)
);
```

This is a starter schema, not a mandatory standard. You can add `workflow_event`, `outbox_event`, `workflow_compensation`, or audit tables as needed. If a step performs multiple sub-invocations, use a dedicated invocation table instead of overwriting a single `external_reference`.

`workflow_version` identifies which logic created the workflow. When deploying new code versions, workers must continue older workflows under compatible definitions or explicit migrations; never silently reinterpret old steps using new code with altered semantics.

## Record Intent First, Call Target System Second

Every side effect should have a committed intent record before calling the external system. Then the callback calls the provider using a stable idempotency key and persists the outcome.

```mermaid
sequenceDiagram
    participant Worker as Workflow worker
    participant DB as Operation ledger
    participant API as Payment provider

    Worker->>DB: Claim CAPTURE_PAYMENT
    DB-->>Worker: Lease + idempotency key
    Worker->>DB: Persist intent / IN_PROGRESS
    DB-->>Worker: Commit
    Worker->>API: Capture payment + idempotency key
    API-->>Worker: Payment ID + status
    Worker->>DB: Save external reference + SUCCEEDED
    DB-->>Worker: Commit
```

If the process crashes after the provider captured payment but before `SUCCEEDED` commits, the step stays in `IN_PROGRESS` or `UNKNOWN_OUTCOME`. When the lease expires, a new worker must reconcile or retry using the exact same idempotency key. Providers supporting idempotency will return the outcome of the original logical operation rather than creating a new transaction.

Never use `attemptCount` to generate a new idempotency key on every retry. If each attempt gets a fresh key, the provider treats it as a new operation and may charge multiple times. Bind keys to the workflow and step, such as `workflowId:CAPTURE_PAYMENT:v1`.

## Idempotency: Retrying Without Repeating Side Effects

In distributed systems, workers may not know whether a prior request reached the target system. Retries are necessary, and safe retries require idempotency.

An operation is idempotent when re-executing it with the same logical identity creates no additional effects and returns an equivalent outcome. Examples:

- `reserveStock(orderId, sku)` creates only one reservation for the same order/SKU.
- `capturePayment(orderId, paymentAttemptId)` captures only once for the same payment attempt.
- `createShipment(orderId)` does not create a second shipment if one already exists for that order.
- `sendConfirmation(orderId, notificationType)` does not send duplicate emails when a worker retries.

### Generating a Stable Idempotency Key

```java
import java.util.UUID;

public record StepIdentity(
        UUID workflowId,
        String stepKey,
        int logicalVersion) {

    public String idempotencyKey() {
        return this.workflowId + ":" + this.stepKey + ":v" + this.logicalVersion;
    }
}
```

Keys must be persisted in the ledger before execution and reused across every retry. If a user resubmits the same request, the workflow submission API also needs its own idempotency key to avoid spawning two equivalent workflows.

### When the Target System Does Not Support Idempotency

Prefer passing a unique application-generated `clientReference` and querying by it before retrying. For example, before calling `createShipment` again, query the partner API by `clientReference` or order reference. If a shipment already exists, store the external reference in the ledger and continue.

If neither querying nor idempotency keys are available, retries cannot guarantee avoiding duplicate side effects. Move the step to `NEEDS_RECONCILIATION`, require manual reconciliation, or design an adapter with local deduplication. Never infinitely auto-retry an operation whose outcome cannot be verified.

## Transaction Boundaries: Never Hold Transactions During Model or External API Calls

Never open a long database transaction spanning the entire tool loop, model requests, and HTTP calls. Those operations have unbounded durations; holding transactions open ties up connections/locks and still cannot roll back side effects committed in external systems.

Use short transactions instead:

1. Transaction A: create the workflow, initial steps, and outbox event.
2. Transaction B: claim the workflow/step, increment version/attempt, and record intent.
3. No open database transaction: call the model or external service.
4. Transaction C: persist the result, external reference, and step status.
5. Transaction D: determine the next step or write compensation/outbox events.

Example workflow creation transaction:

```java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

public record CreateOrderCommand(
        String tenantId,
        String subjectId,
        CreateOrderRequest request) {}

@Service
public class WorkflowSubmissionService {

    private final WorkflowRepository workflowRepository;
    private final WorkflowStepRepository stepRepository;
    private final OutboxRepository outboxRepository;

    public WorkflowSubmissionService(
            WorkflowRepository workflowRepository,
            WorkflowStepRepository stepRepository,
            OutboxRepository outboxRepository) {
        this.workflowRepository = workflowRepository;
        this.stepRepository = stepRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public UUID submit(CreateOrderCommand command, String idempotencyKey) {
        return this.workflowRepository
                .findByTenantIdAndIdempotencyKey(command.tenantId(), idempotencyKey)
                .map(BusinessWorkflow::getId)
                .orElseGet(() -> {
                    BusinessWorkflow workflow =
                            this.workflowRepository.save(BusinessWorkflow.accepted(command, idempotencyKey));
                    this.stepRepository.saveAll(WorkflowSteps.initialOrderSteps(workflow.getId()));
                    this.outboxRepository.save(OutboxEvent.workflowAccepted(workflow.getId()));
                    return workflow.getId();
                });
    }
}
```

This example assumes a unique constraint `(tenant_id, idempotency_key)` and handles race conditions when two concurrent requests send the same key. In real code, catch duplicate-key violations at the transaction boundary and reload the existing workflow; do not rely solely on `find` before `insert` for race protection.

Never place `.call()` or HTTP requests inside this `@Transactional` method. The transaction only records initial state and events for workers to process after commit.

## Using Transactional Outbox to Avoid Losing Launch Requests

A common bug is committing a workflow to the database and then publishing a message to a broker. If the application crashes between the two operations, the workflow exists without a message for workers to pick up. Doing it in reverse can emit a message pointing to an uncommitted workflow.

A transactional outbox closes that gap by writing the workflow and outbox event in the same database transaction. A publisher reads unsent outbox records and dispatches them to the broker. Publishing may repeat, so consumers must still be idempotent.

```mermaid
flowchart LR
    A[API request] --> B[DB transaction]
    B --> C[Workflow row]
    B --> D[Outbox event]
    D --> E[Outbox publisher]
    E --> F[Queue / event broker]
    F --> G[Workflow worker]
    G --> H[Claim step + execute]
    H --> I[Persist result]
```

Spring Modulith's Event Publication Registry can persist publication records within the same transaction and resubmit incomplete publications. With a broker or custom outbox, ensure events can be republished after crashes and consumers deduplicate them. Never treat broker delivery as strictly once.

## Workers Recovering After Application Restarts

Workers must not scan only workflows in `FAILED` status. When a process dies abruptly, a workflow may still have status `RUNNING` or a step in `IN_PROGRESS`. Leases let workers determine that a previous worker no longer owns the job after a timeout window.

Recovery workflow:

1. Find workflows with `PENDING` steps, due `RETRYABLE_FAILURE` steps, or `IN_PROGRESS` steps whose leases expired.
2. Claim via an atomic/optimistic-lock operation so only one worker holds ownership at a time.
3. Renew leases during long operations; an old worker must fail to commit if its lease/version expired.
4. Read stored steps. Skip `SUCCEEDED` steps.
5. For `UNKNOWN_OUTCOME`, reconcile with the target system before deciding to retry.
6. For unstarted steps, persist intent before executing.
7. Save results and update workflow state inside short transactions.
8. Advance to the next step or branch to retry/compensation/reconciliation.

### Claiming with Leases and Optimistic Locking

A repository can claim a workflow using a conditional update:

```sql
UPDATE business_workflow
SET lease_owner = :workerId,
    lease_until = :leaseUntil,
    status = 'RUNNING',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :workflowId
  AND version = :expectedVersion
  AND status IN ('ACCEPTED', 'WAITING_RETRY', 'RUNNING')
  AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
  AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP);
```

If the updated row count is 1, the worker claimed successfully. If 0, another worker claimed the workflow or the version changed. The worker must reload state and never continue with stale data.

Leases alone are insufficient if an old worker continues running after its lease expires. Use a monotonically increasing `version` or fencing token; every result write must include the claimed token. The database rejects writes carrying stale tokens. For target systems supporting fencing/versioning, pass the token downstream to prevent stale workers from creating side effects after losing their lease.

### Heartbeats and Lease Duration

If a step can run longer than the lease, the worker must renew its lease periodically. Lease duration should exceed the expected heartbeat interval and align with operation timeouts. When a worker fails to renew, it must stop initiating new side effects; any in-flight outcome must be reconciled by the next worker.

Do not set leases too short, causing two workers to thrash over the same workflow. Do not set leases too long, leaving jobs stalled after process crashes. Measure actual processing times and choose a duration with a safe margin.

## Recovery Worker Pseudocode

```java
import java.util.UUID;

public void recover(UUID workflowId) {
    ClaimedWorkflow claim = this.workflowTransactions.claim(workflowId, workerId);
    if (claim == null) {
        return; // Another worker owns it or the workflow is not due yet.
    }

    try {
        while (claim.hasNextStep()) {
            WorkflowStep step = claim.nextStep();

            if (step.isSucceeded()) {
                claim = this.workflowTransactions.advance(claim);
                continue;
            }

            if (step.hasUnknownOutcome()) {
                ReconciliationResult reconciliation =
                        this.stepExecutor.reconcile(step, claim.fencingToken());
                if (reconciliation.isConfirmedSucceeded()) {
                    claim = this.workflowTransactions.markSucceeded(claim, step, reconciliation.result());
                    continue;
                }
                if (!reconciliation.isSafeToRetry()) {
                    this.workflowTransactions.markNeedsReconciliation(claim, step);
                    return;
                }
            }

            this.workflowTransactions.markInProgress(claim, step);
            StepResult result = this.stepExecutor.execute(
                    step,
                    step.idempotencyKey(),
                    claim.fencingToken());
            claim = this.workflowTransactions.markSucceeded(claim, step, result);
        }

        this.workflowTransactions.markWorkflowSucceeded(claim);
    }
    catch (RetryableStepException ex) {
        this.workflowTransactions.scheduleRetry(claim, ex.errorCode());
    }
    catch (UnknownExternalOutcomeException ex) {
        this.workflowTransactions.markNeedsReconciliation(claim, ex.stepKey());
    }
    catch (Exception ex) {
        this.workflowTransactions.markFailedOrCompensating(claim, ex);
    }
}
```

This pseudocode illustrates processing order rather than a complete implementation. `workflowTransactions` methods must open short transactions and enforce fencing tokens/versions. `stepExecutor.execute(...)` calls target systems outside any transaction. If the worker crashes between those lines, the lease expires and the next worker reconciles using the idempotency key.

Never catch all exceptions and immediately mark `FAILED`. Classify timeouts, ambiguous network errors, transient errors, terminal business errors, and permission errors. Each category has a distinct recovery policy.

## Classifying Retries and Capping Attempts

Not every error is retryable:

| Error Category | Examples | Handling Strategy |
| --- | --- | --- |
| Retryable | HTTP 429, 503, timeout before provider receives request | Retry with backoff, jitter, and attempt limits. |
| Unknown outcome | Socket timeout after sending capture command; connection drop before response | Reconcile or retry with the same idempotency key. |
| Terminal business error | Out of stock, order already canceled, invalid state | Stop workflow or initiate compensation per policy. |
| Authorization error | User/tenant lacks permission | Do not auto-retry; record audit and stop. |
| Invalid input | Schema mismatch or invalid business inputs | Request input fix; do not retry same payload. |
| Internal defect | Programming bug, violated invariant | Stop, alert operators, and investigate. |

Retries should use exponential backoff with jitter—e.g., 1s, 2s, 4s, 8s plus random jitter and a max attempt cap. Schedule `nextAttemptAt` in the ledger instead of sleeping threads. Once attempts are exhausted, transition to `NEEDS_RECONCILIATION` or `FAILED` depending on whether side-effect status can be determined.

Never retry a non-idempotent operation solely because the error was an HTTP timeout. A timeout does not prove the provider never executed the operation.

## Using Sagas to Compensate Completed Steps

A multi-system workflow cannot be protected by one database transaction. If a later step fails and business rules require undoing earlier steps, use a Saga: each forward action has a corresponding compensating action.

Examples:

| Forward Action | Compensating Action |
| --- | --- |
| Reserve stock | Release reservation. |
| Capture payment | Refund or void authorization depending on payment state. |
| Create shipment | Cancel shipment if permitted by carrier. |
| Send email | Cannot unsend an email; send a correction notice if appropriate. |

Compensation is not physical rollback. It is a new business action that can fail, incur fees, or require approval. For example, refunds take time to settle; carriers may refuse shipment cancellation once parcels are picked up.

When a step hits a terminal failure:

1. Stop creating new forward side effects.
2. Read the list of `SUCCEEDED` steps in execution order.
3. Create compensation records for steps requiring compensation in reverse order.
4. Execute each compensation with its own idempotency key.
5. Persist each compensation's status and retry safely if needed.
6. Once all compensations finish, mark the workflow `COMPENSATED`; if any step cannot be compensated, move to `NEEDS_RECONCILIATION`.

Never execute compensation for a step in `UNKNOWN_OUTCOME` before reconciling. If you do not yet know whether funds were captured, issuing a refund could create an erroneous reverse transaction without an original charge.

## Distinguishing Retry, Resume, and Compensation

| Action | Purpose | Precondition |
| --- | --- | --- |
| Retry | Re-execute an incomplete step | Retryable error or confirmed prior attempt never ran; must use idempotency. |
| Resume | Continue from the next incomplete step | Prior steps already have durable, valid outcomes. |
| Reconcile | Determine the outcome of an ambiguous side effect | Cross-check external/client reference with the target system. |
| Compensate | Run balancing actions for already-succeeded steps | Workflow cannot proceed and business rules require reversal. |
| Manual intervention | Escalate decision to an operator/authorized person | Outcome unverifiable or no safe automated compensation exists. |

Do not call every recovery path "retry workflow." A single workflow might need to resume step 4, retry step 3, reconcile step 2, or compensate step 1. Clear status names keep dashboards and operations unambiguous.

## Integrating Durable Workflows with Spring AI

`ChatClient` is well suited to accepting requests, analyzing intent, and proposing actions. `ToolCallback` should invoke an application service capable of enforcing permissions and writing to the operation ledger. For long chains, the API should create the workflow and return a tracking ID while workers execute in the background.

Recommended flow:

1. Endpoint authenticates user and tenant.
2. Application generates `workflowId` and request idempotency key.
3. `ChatClient`/model proposes a plan or calls a tool to create a business request.
4. Application validates plan, permissions, limits, and requests approval.
5. Transaction persists workflow, steps, and outbox event.
6. Workers claim the workflow, call tools/services step-by-step, and record outcomes.
7. After a restart, recovery workers resume from the operation ledger.
8. Upon completion, the application saves results and can send a summary to the model to craft a user-friendly response.

Never ask the model to decide whether payment was captured or a shipment was created based solely on the chat transcript. Those facts must come from the ledger or reconciliation queries against target systems.

### Tool Callbacks Should Call an Application Service

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderWorkflowTools {

    private final WorkflowSubmissionService workflowSubmissionService;

    public OrderWorkflowTools(WorkflowSubmissionService workflowSubmissionService) {
        this.workflowSubmissionService = workflowSubmissionService;
    }

    @Tool(description = "Start order fulfillment after the application validates the request")
    public WorkflowAccepted startOrderFulfillment(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext toolContext) {

        String tenantId = requiredString(toolContext, "tenantId");
        String subjectId = requiredString(toolContext, "subjectId");
        return this.workflowSubmissionService.submitFromTool(
                tenantId, subjectId, orderId);
    }
}
```

The tool does not call payment, inventory, and shipping directly in sequence. It creates a validated workflow. Business workers then execute the action chain with checkpoints and recovery. If a request is just a lightweight lookup, the tool can call a service synchronously; switch to a durable workflow when the chain is long, has side effects, or must survive process crashes.

`requiredString(...)` is a helper reading required keys from `ToolContext` and checking types/non-blank values. `submitFromTool(...)` must share the exact same operation ledger and idempotency constraints as the submission endpoint; never create an execution path that bypasses permissions or checkpoints simply because the request originated from the model.

### Returning a Workflow ID Instead of Holding the HTTP Request Open

```java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

public record WorkflowAccepted(UUID workflowId, String status) {}

@RestController
@RequestMapping("/workflows")
public class WorkflowController {

    private final WorkflowSubmissionService submissionService;
    private final WorkflowQueryService queryService;

    @PostMapping
    public ResponseEntity<WorkflowAccepted> submit(
            @AuthenticationPrincipal AppPrincipal principal,
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @RequestBody CreateOrderRequest request) {

        UUID workflowId = this.submissionService.submit(
                new CreateOrderCommand(principal.tenantId(), principal.subjectId(), request),
                idempotencyKey);
        return ResponseEntity.accepted().body(
                new WorkflowAccepted(workflowId, "ACCEPTED"));
    }

    @GetMapping("/{workflowId}")
    public WorkflowStatus getStatus(
            @AuthenticationPrincipal AppPrincipal principal,
            @PathVariable UUID workflowId) {
        return this.queryService.getStatusForTenant(principal.tenantId(), workflowId);
    }
}
```

This example illustrates an asynchronous API. `getStatusForTenant(...)` must verify workflow access permissions and tenant scope; never allow users to guess UUIDs to read someone else's workflow. The submit endpoint must validate the `Idempotency-Key` header, enforce length/format limits, and handle unique constraint conflicts on duplicate requests.

Clients can poll the status endpoint or receive SSE/events when the workflow changes. Closing the HTTP connection must not automatically cancel an accepted workflow unless the business supports an explicit authenticated cancel command.

## Do Not Use Model Calls as Transaction Coordinators

The model may suggest the next step based on current outcomes, yet deciding whether execution is allowed belongs to the orchestrator. Never let a single generated answer directly drive uncheckpointed side effects.

- Persist the validated plan before executing long chains.
- Attach `workflowVersion` and stable `stepKey` values to every step.
- If calling the model again after a restart, feed the prompt a summary from the ledger and the list of remaining permitted steps; omit secrets and full PII.
- Never treat a provider-generated tool call ID as a business idempotency key. Tool call IDs only correlate requests and responses in the transcript.
- Never allow the model to reorder already-executed steps if doing so violates business invariants.
- For new decisions from the model, persist the proposal and re-verify permissions, state, and preconditions before updating the workflow plan.

If a workflow needs a decision branch based on tool output, the orchestrator can ask the model to propose a branch. The application then validates the branch, persists the decision, and continues. If the process stops after the model responds but before persisting the decision, you can call the model again—without repeating already-executed side effects.

## Handling Workflow Versioning and Data Evolution

Workflows can outlive a single deployment. New code may rename tools, change schemas, revise pricing policies, or change compensation calculations. Therefore:

- Persist `workflowVersion` and step versions.
- Maintain compatible handlers for in-flight workflows or write explicit migrations.
- Never reuse the same `stepKey` for an action with different semantics.
- Store snapshots of accepted prices/terms when the workflow starts if business consistency demands it.
- For legacy workflows that cannot continue automatically, transition to `NEEDS_RECONCILIATION` instead of reinterpreting them under new code.
- Encrypt request/result snapshots containing PII or financial data; prefer external references and minimal data.

Never use Java serialized objects as the sole persistence format for long-lived workflows. Use versioned JSON/schemas or stable columns so new workers can read older workflows.

## Observability and Recovery Operations

A durable workflow requires dashboards and alerts so operators know which jobs are stuck:

- Workflow counts by status and tenant.
- Count of `IN_PROGRESS` steps with expired leases.
- Count of `UNKNOWN_OUTCOME` steps and reconciliation wait times.
- Retry counts, wait durations, and retry success rates.
- Count of pending or failed compensations.
- Age of the oldest incomplete workflow.
- Provider errors, timeouts, duplicate idempotency keys, and lease conflicts.

Logs/traces should include `workflowId`, `stepKey`, `attempt`, `workerId`, correlation ID, and permitted external references. Never log tokens, sensitive payment data, or full payloads. Every state transition should emit an audit event so the decision trail can be reconstructed.

Recovery workers need concurrency caps, backoff, and batch size limits. When a workflow fails repeatedly, route it to an operator queue rather than letting one worker monopolize resources endlessly.

## Testing Failure Points Mid-Action Chain

Normal tests are not enough. Simulate process crashes inside dangerous windows:

| Stopping Point | State After Restart | Expected Behavior |
| --- | --- | --- |
| Before recording intent | Step remains `PENDING` | Worker claims and executes. |
| After recording intent, before calling provider | `IN_PROGRESS`, no external result | Reconcile; if provider confirms no operation occurred, retry with same key. |
| Provider succeeded, before saving result | `UNKNOWN_OUTCOME` or expired lease | Query by idempotency/client reference; do not create a new operation. |
| After saving result, before emitting next event | Step `SUCCEEDED`, outbox still pending | Publisher resends event; worker skips succeeded step. |
| Stale worker continues after lease expired | Stale version/fencing token | Result write rejected; workflow remains uncorrupted. |
| Compensation succeeded, before marking completed | Compensation may have taken effect | Retry with same compensation idempotency key or reconcile first. |
| Application deploys new version | Older workflow version | Uses compatible handler or moves to reconciliation. |

### Testing Payment Idempotency

```java
@Test
void retryAfterCrashDoesNotCapturePaymentTwice() {
    String key = "wf-123:CAPTURE_PAYMENT:v1";

    paymentProvider.capture("order-123", key);
    paymentProvider.capture("order-123", key); // simulate worker retry

    verify(paymentProvider, times(2)).capture("order-123", key);
    assertThat(fakeProvider.capturedTransactionsFor("order-123")).hasSize(1);
}
```

This test assumes `fakeProvider` accurately models the provider's idempotency contract. With real providers, run sandbox integration tests to verify that repeating the key returns the existing transaction without a second capture.

### Testing Recovery Skipping Completed Steps

```java
@Test
void recoveryContinuesAtNextPendingStep() {
    givenWorkflow("wf-123")
            .step("RESERVE_STOCK", SUCCEEDED)
            .step("CAPTURE_PAYMENT", SUCCEEDED)
            .step("CREATE_SHIPMENT", PENDING);

    recoveryWorker.recover(UUID.fromString("wf-123"));

    verify(inventoryService, never()).reserve(any(), any());
    verify(paymentService, never()).capture(any(), any());
    verify(shippingService).createShipment(any(), any());
}
```

### Testing Unknown Outcomes

Simulate the provider receiving a payment request and completing capture while the worker crashes before updating the ledger. When recovery runs, verify it queries by client reference or retries with the same idempotency key—generating no new key and no second transaction.

Additional tests to include:

1. Two workers claim the same workflow concurrently: only one receives a valid lease/version.
2. Old worker writes after its lease was claimed by a new worker: fencing token blocks overwrite.
3. Retryable error: `nextAttemptAt` is scheduled and workers do not retry early.
4. Terminal error: workflow stops and creates compensations in reverse order.
5. Compensation failure: workflow remains `COMPENSATING` or `NEEDS_RECONCILIATION`, never `COMPENSATED`.
6. Outbox publisher crashes after broker receives event but before marking sent: event can resend and consumer does not repeat side effects.
7. Duplicate submit requests with the same idempotency key: returns the same workflow ID.
8. Request from another tenant reads workflow ID: rejected.
9. Model invoked again after restart: prompt built from ledger without repeating succeeded steps.
10. Legacy workflow encounters new code version: compatible handler runs or routes to reconciliation.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing only conversation history | Cannot tell whether side effects happened | Maintain an operation ledger per step. |
| Retrying the entire tool loop | Duplicate charges, orders, or notifications | Resume from incomplete step with idempotency. |
| Marking `FAILED` immediately on timeout | May overlook a succeeded side effect | Use `UNKNOWN_OUTCOME` and reconciliation. |
| Holding DB transactions while calling providers | Holds locks/connections without rolling back external APIs | Use short transactions around state transitions. |
| Publishing events after commit without outbox | Events lost if process crashes in between | Write outbox inside the same transaction. |
| Using leases without fencing/versions | Stale worker can overwrite newer worker's results | Verify fencing tokens on every commit. |
| Generating a new idempotency key per attempt | Provider treats retries as new operations | Use stable keys scoped to workflow and step. |
| Compensating while outcome is unclear | Erroneous refunds or resource releases | Reconcile before compensating. |
| Treating compensation like rollback | Fails to handle external side effects | Design compensation as durable, idempotent, retryable steps. |
| Using the model as source of state truth | Model can reason inaccurately | Read the ledger or query target systems. |
| Failing to version workflows | New deployments misinterpret older workflows | Store workflow/step versions and keep compatible handlers. |

## Implementation Rollout Checklist

1. Identify which action chains produce side effects and where crashes can interrupt mid-chain.
2. Model workflows with steps that carry stable keys and explicit states.
3. Create an operation ledger, unique idempotency constraints, and external reference storage.
4. Write workflows and outbox events in the same transaction.
5. Have workers claim via leases/versions, heartbeats, and fencing tokens.
6. Persist intent before side effects; call providers outside transactions; persist results in short transactions.
7. Use stable idempotency keys and reconciliation for ambiguous outcomes.
8. Classify retryable, terminal, and authorization errors; configure backoff and attempt caps.
9. Design saga compensations for reversible side effects; route non-compensable cases to operator queues.
10. Integrate `ToolCallback` with application services and workflow orchestrators; never let models self-confirm business outcomes.
11. Test crashes at every boundary, duplicate requests, concurrent workers, outbox replays, and legacy workflow versions.
12. Monitor stuck workflows, expired leases, reconciliations, and compensations via dashboards and audits.

Recovering after an application stops mid-chain is not replaying the raw sequence of tool calls. It means resuming a business workflow from durable state—knowing exactly which steps succeeded, which have unknown outcomes, and which need compensation. When an operation ledger, idempotency, outboxes, leases, and sagas work together, applications survive process restarts without turning retries into new side effects.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Reference — User-Controlled Tool Execution](https://docs.spring.io/spring-ai/reference/api/tools.html#_user_controlled_tool_execution)
- [Spring Framework Reference — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Modulith Reference — Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Batch Reference — Restartability](https://docs.spring.io/spring-batch/reference/job/configuring-job.html)
- [Spring Batch Reference — Recovering a Job](https://docs.spring.io/spring-batch/reference/job/advanced-meta-data.html)
