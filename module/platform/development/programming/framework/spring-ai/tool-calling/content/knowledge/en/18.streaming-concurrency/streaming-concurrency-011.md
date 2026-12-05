# Canceling a Stream and Handling Work Already Started or Committed

When a user closes a tab, disconnects SSE, or clicks a Cancel button, the application can receive a Reactor cancellation signal. That signal stops emitting data to the subscriber and propagates upstream to the publisher per Reactive Streams rules. However, a tool callback may have already started running, a transaction may have already committed, or an external system may have already accepted a payment or email request. Canceling the stream does not automatically undo those effects.

With Spring AI, a streaming request can pass through multiple iterations: the model emits a tool call, the application executes the callback, the tool result is sent back to the model, and the model continues streaming. When the subscription is canceled, the application needs to prevent subsequent iterations, forward the stop request to work that can still be stopped, accurately record effects that already completed, and compensate when business policy allows.

This guide uses Spring AI 2.1.0, Reactor, and Spring Framework as its baseline. It distinguishes three concepts:

- **Stream cancellation:** the subscriber no longer wants to receive data.
- **Work cancellation:** the application asks a running task to stop.
- **Undo or compensation:** business-level handling to reverse or balance an effect that already occurred.

These three can happen together, yet they are not synonymous. A sound design must determine the state of each task and each side effect before informing the user that the request has been canceled.

## Three Lifecycles to Track Separately

Do not use a single `cancelled` boolean flag for the entire request. A request may lose its connection while work keeps running; a tool may finish even after the request is canceled; or work may need compensation after a side effect has committed.

| Lifecycle | Example states | Meaning |
|---|---|---|
| Subscription/stream | ACTIVE, CANCELLED, COMPLETED, ERROR | Data delivery state toward one subscriber. |
| Run/workflow | RUNNING, CANCEL_REQUESTED, CANCELLED, COMPLETED, FAILED, PARTIAL | State of the overall AI run and business steps. |
| Tool operation | NOT_STARTED, RUNNING, COMMITTED, CANCELLED, COMPENSATION_PENDING, COMPENSATED, FAILED | State of a single tool execution and its side effect. |

For example, the user disconnects SSE while a tool is generating a report:

1. Subscription transitions to CANCELLED.
2. The application records that the subscriber has left.
3. If policy requires stopping the run when no subscriber remains, the run transitions to CANCEL_REQUESTED.
4. The tool checks its cancellation token and stops if still in a safely stoppable phase.
5. If the report file was already created and saved, the application must delete the file per policy or keep it as a completed output; the cancel signal does not delete the file automatically.

A terminated stream state is not enough to infer business state. Persist both.

## What Does Reactor Cancellation Actually Mean?

In Reactive Streams, a subscriber can invoke Subscription.cancel() to ask the publisher to stop emitting data. Reactor propagates the cancel signal upstream through the pipeline. Operators such as take, next, and timeout can also trigger cancellation.

Key points:

- Cancellation is a data-flow control signal, not a business rollback command.
- A publisher or data source may release resources upon receiving cancellation.
- An asynchronous source can abort an in-flight request if both client and server support it.
- A running blocking task may not stop immediately; interruptibility depends on the scheduler, thread, I/O library, and how the callback handles interruption.
- If an external service has already received and processed the command, dropping the client connection does not guarantee that service avoided side effects.
- A cancellation signal carries no specific reason. It could originate from the user, a timeout, take(1), a downstream subscriber, or another operator.

Therefore, never treat cancellation as proof that a tool never ran or that data did not change.

### doOnCancel and doFinally

Reactor provides hooks to observe cancellation:

~~~java
Flux<String> answerStream = chatClient.prompt()
        .user(question)
        .tools(tools)
        .stream()
        .content()
        .doOnCancel(() -> runRegistry.markStreamCancelled(runId))
        .doFinally(signalType ->
                runRegistry.recordStreamTermination(runId, signalType.name()));
~~~

- doOnCancel runs when the subscription receives cancellation.
- doFinally runs when the pipeline terminates via complete, error, or cancel; the callback receives SignalType.

Both hooks are suited for recording status, releasing local resources, or signaling a coordinator. Do not run a lengthy compensation workflow, make blocking HTTP calls, or wait on transactions inside doOnCancel/doFinally. Send a command to a cancellation coordinator or durable job manager to handle on its own lifecycle.

Do not wire requestCancel(runId) directly into every doOnCancel if product policy allows work to continue after a client leaves. Distinguish a subscriber disconnect event from an explicit business cancellation request.

### Recording the Source of a Cancellation Request

Because a Reactor cancellation signal carries no reason, record the cancellation source where the event originates:

~~~java
public enum CancellationSource {
    USER_REQUEST,
    CLIENT_DISCONNECT,
    REQUEST_TIMEOUT,
    ADMIN_ACTION,
    SECURITY_POLICY,
    SERVER_SHUTDOWN
}
~~~

A cancel endpoint can record USER_REQUEST; a timeout handler records REQUEST_TIMEOUT; an SSE hook records only CLIENT_DISCONNECT. Do not guess the cancellation source from SignalType.CANCEL. The source and timing help decide whether the run should continue in the background, stop immediately, or transition to compensation.

## Canceling a ChatClient Stream and the ToolCallingAdvisor Loop

In Spring AI 2.x, ChatClient auto-registers ToolCallingAdvisor. The advisor manages the model/tool loop: calling the model, receiving tool calls, executing via ToolCallingManager, appending tool results to conversation history, and calling the model again until no tool calls remain.

When using .stream(), responses are emitted as a Flux. If the subscriber cancels, cancellation propagates through the reactive pipeline and no new iteration should be initiated once cancellation has been observed. However, if a callback has already been dispatched, the application must not assume the callback or underlying side effects were rolled back or stopped instantaneously.

A loop can be at various points when cancellation arrives:

| Point when cancel arrives | What may have happened | Action to take |
|---|---|---|
| Before model request is sent | No model call or tool execution yet. | Mark the run canceled and do not initiate the request. |
| Model is streaming text | Possibly no tool call yet. | Cancel subscription/model request if provider client supports it. |
| Model is streaming partial tool arguments | No complete tool call yet. | Do not dispatch partial arguments; stop the iteration. |
| Model returned complete tool call, not yet dispatched | No callback has run yet. | Check cancellation before dispatch and skip the call if the run is canceled. |
| Callback is running | Tool may have read data or created side effects. | Pass cancellation token; wait for actual status and check commit boundary. |
| Tool committed, model not called again yet | Side effect already occurred. | Record committed result; do not claim the operation did not happen. |
| Model is generating final answer | Prior side effects may have completed. | Stop remaining stream output; preserve verified business state. |

If precise control is needed before each tool dispatch, approval, or cancellation, the application can disable ToolCallingAdvisor auto-registration and orchestrate manually via ToolCallingManager. If only progress observation is needed, a custom advisor inside the loop generally preserves better composition.

## Distinguishing Disconnect from a Business Cancellation Request

Closing a tab or losing network connectivity is a transport event. A user clicking Cancel is an explicit business intent. These two events should not automatically share the same policy.

| Event | Default to consider | Example |
|---|---|---|
| Browser disconnect | Detach subscriber; run may continue in background. | A report takes 30 seconds; the user can reopen the page to view results. |
| User clicks Cancel | Send cancellation request to the run. | The user no longer wants to continue the lookup or request processing. |
| Request timeout | Stop waiting for the request and apply deadline policy. | Gateway closes the request after 20 seconds. |
| Server shutdown | Persist state and hand off/recover job per policy. | An instance restarts while a task is running. |
| Policy/security revoke | Stop subsequent steps and block new dispatches. | User permissions are revoked mid-workflow. |

If the application chooses to cancel a run upon subscriber disconnect, document that behavior and test flaky network conditions. For long-running tasks or tasks with side effects, it is usually better to decouple the job from the SSE connection lifecycle: SSE is purely a status observation channel, while the job has its own ID and durable state.

## Designing APIs for Cancellable Jobs

For tasks that can outlive an HTTP connection, create the job first and return a runId:

~~~java
@PostMapping("/reports")
public Mono<ResponseEntity<ReportAccepted>> startReport(
        @RequestBody ReportRequest request) {

    return reportRunService.start(request)
            .map(runId -> ResponseEntity.accepted()
                    .body(new ReportAccepted(runId, "RUNNING")));
}

@GetMapping(value = "/reports/{runId}/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public Flux<ServerSentEvent<RunEvent>> events(@PathVariable String runId) {
    return reportRunService.events(runId)
            .doOnCancel(() -> reportRunService.detachSubscriber(runId));
}

@PostMapping("/reports/{runId}/cancel")
public Mono<CancelResult> cancel(@PathVariable String runId) {
    return reportRunService.requestCancellation(runId);
}
~~~

detachSubscriber only records that the observation channel closed. The cancel endpoint is what sends the business stop request. runId must undergo ownership or admin authorization checks before reading status, viewing events, or canceling the job.

Job state should be persisted durably if recovery after restart is required:

~~~java
public enum RunStatus {
    QUEUED,
    RUNNING,
    CANCEL_REQUESTED,
    CANCELLED,
    CANCEL_TOO_LATE,
    COMPLETED,
    COMPLETED_WITH_SIDE_EFFECTS,
    COMPENSATION_PENDING,
    COMPENSATED,
    COMPENSATION_FAILED,
    PARTIAL,
    FAILED
}
~~~

Do not use an in-memory Disposable as the sole source of truth for a long-running job. Disposable is useful for canceling a local subscription, but does not survive restarts and cannot tell whether an external transaction has committed.

## Propagating Cancellation into a Running Tool

A tool callback should check cancellation at safe boundaries:

1. Before starting work.
2. Before each I/O step or resource-intensive step.
3. Before executing an irreversible side effect.
4. After receiving an external service result and before starting the next step.

The application can define its own cancellation token:

~~~java
public interface RunCancellation {
    boolean isCancellationRequested();

    void throwIfCancellationRequested();
}
~~~

Pass the token or authenticated run ID via ToolContext or a per-run registry. Never take cancellation state from model-generated arguments.

~~~java
@Component
class ReportTools {

    private final ReportService reportService;
    private final RunControlRegistry runControls;

    ReportTools(ReportService reportService, RunControlRegistry runControls) {
        this.reportService = reportService;
        this.runControls = runControls;
    }

    @Tool(description = "Generate a report for the current user")
    public ReportResult generateReport(
            String reportType,
            ToolContext toolContext) {

        String runId = requireTrustedRunId(toolContext);
        RunCancellation cancellation = runControls.cancellationFor(runId);

        cancellation.throwIfCancellationRequested();
        ReportPlan plan = reportService.prepare(reportType);

        cancellation.throwIfCancellationRequested();
        return reportService.generate(plan, cancellation);
    }
}
~~~

RunCancellation, RunControlRegistry, and the services in this example are application abstractions. For a long-running task, ReportService.generate must check the token inside processing loops and between I/O calls; checking only once at the start of the method is insufficient.

### Canceling an In-Flight HTTP Request

If a service uses WebClient, reactive pipeline cancellation can propagate to an in-flight client request. However, if the target server has already received the request and started processing, dropping the client connection does not guarantee the server stops or undoes the effect.

For HTTP write operations:

- Use an application-generated idempotency key or operation ID.
- Provide a status lookup endpoint keyed by operation ID.
- If the API supports it, use a dedicated cancel endpoint by operation ID.
- After canceling, query the actual status before deciding to retry or compensate.
- Never resend a write command solely because the client failed to receive a response; the prior request may have succeeded.

### Canceling a Blocking Task

Future.cancel(true) or thread interruption can ask a thread to stop, but only works if the task and underlying libraries cooperate with interruption. Never treat it as a guarantee that a JDBC driver, payment SDK, file operation, or remote server has stopped.

Never swallow InterruptedException. Restore interrupt status when appropriate and exit processing at a safe boundary. If the operation has already committed, switch to post-commit state handling instead of falsely reporting CANCELLED.

## Distinguishing Transaction Rollback from Committed Side Effects

Cancellation can trigger a rollback while an operation is still inside an active reactive transaction. Spring Framework specifies that a cancel signal on a reactive transaction triggers rollback; this applies when the entire work participates in the same ReactiveTransactionManager and the pipeline has not yet committed.

Example:

~~~java
public Mono<Void> updateOrderReactive(String orderId) {
    return transactionalOperator.transactional(
            orderRepository.markProcessing(orderId)
                    .then(auditRepository.insertProcessingEvent(orderId))
    );
}
~~~

If the subscriber cancels the pipeline before the transaction finishes, TransactionalOperator can roll back that transaction. Test with your actual transaction manager and database.

However, there are boundaries rollback cannot cross:

- An imperative method using @Transactional has already finished and committed before the callback returns.
- A payment API has already accepted the transaction.
- An email/SMS has already been sent.
- A message has already been processed by an external consumer.
- A file has already been uploaded to object storage or another system.
- Another database committed without a shared distributed transaction.

A database transaction only guarantees atomicity within the scope managed by its transaction manager. It does not automatically roll back an HTTP request or a sent email. Never hold a database transaction open while waiting on a model stream or external service; doing so prolongs locks and does not achieve cross-system rollback.

## Identifying the Commit Boundary for Each Tool

Each tool may have multiple steps and types of effects. Record the exact point at which the effect takes force:

| Tool | Before commit | After commit | Handling when cancel arrives late |
|---|---|---|---|
| Report generation | Querying and assembling temporary content. | File saved and report ID assigned. | Keep the report, delete per policy, or mark result completed. |
| Reservation | Checking availability and holding temporary reservation. | System confirms booking. | Send a booking cancellation request if still allowed; record separate cancellation state. |
| Payment | Validating and authorizing. | Payment provider confirms capture. | Issue refund/void per provider state; do not assume local transaction rolled back. |
| Email sending | Drafting content and queuing. | Mail service accepted/sent message. | Can send a follow-up correction email; usually cannot recall a sent email. |
| Profile update | Validating and preparing changes. | Database transaction commits. | Create an audited compensating update or keep the change per policy. |

Before commit, cancellation may allow stopping and discarding uncommitted changes. After commit, the accurate status is usually COMPLETED_WITH_SIDE_EFFECTS, COMPENSATION_PENDING, or CANCEL_TOO_LATE, depending on the API contract. Never return CANCELLED if the effect occurred without being compensated.

## Handling Side Effects with Idempotency and an Operation Ledger

A common issue occurs when a user cancels without receiving a response and then retries. The first request may have produced a side effect even though the browser never saw the result. If the new request runs again, the application could send two emails, create two bookings, or charge twice.

Assign an operation ID/idempotency key to each operation with side effects:

~~~java
public record OperationCommand(
        String runId,
        String operationId,
        String idempotencyKey,
        String action,
        String resourceId) {
}
~~~

In the database, place a unique constraint on the idempotency key within the appropriate scope. Before executing:

1. Look up the operation by idempotency key.
2. If already COMMITTED, return the stored result instead of executing again.
3. If currently RUNNING, return an in-progress status or attach to the active operation.
4. If CANCEL_REQUESTED before commit, stop at a safe boundary.
5. If the operation failed before any side effect, retry per policy.
6. If the outcome is unknown due to a timeout, query provider status before retrying.

The operation ledger should store run ID, operation ID, action type, resource reference, status, idempotency key, timestamps, sanitized result, and necessary correlation info. Do not store secrets or sensitive payloads without a clear need and protection policy.

Idempotency is not rollback. It prevents a command from being applied repeatedly by accident and lets the application look up the result of a previous execution.

## Compensating Completed Effects with a Saga

When a workflow spans multiple services that cannot share a single transaction, model the steps as a saga. Each successful step can have a corresponding compensating action.

Example order placement and payment flow:

| Step | Effect | Possible compensating action |
|---|---|---|
| 1. Reserve stock | Inventory is reserved. | Release reservation. |
| 2. Create order | Order transitions to created state. | Cancel order if not yet shipped. |
| 3. Capture payment | Payment is captured. | Refund or void per provider status. |
| 4. Send confirmation | Email is sent. | Send correction email; cannot guarantee recalling old email. |

Compensation is a new business action meant to balance an earlier effect; it is not an atomic rollback. Compensation itself can fail, require retries, or need operator intervention. Track COMPENSATION_PENDING, COMPENSATED, and COMPENSATION_FAILED separately.

Do not run compensation solely because the browser disconnected. First determine whether the run received a business cancellation request, which operations committed, and whether policy permits reversal.

### Using an Outbox So Compensation Commands Are Never Lost

If cancellation must dispatch a compensation command to a worker or message broker, write the operation status and outbox message in the same database transaction. The worker reads the outbox, performs compensation using an idempotency key, and updates status.

An outbox prevents the scenario where the database records COMPENSATION_PENDING but the application crashes before publishing the message. Workers must support retries, deduplication, and dead-letter handling.

## Handling Races Between Cancel and Commit

A common race condition:

1. The tool checks isCancellationRequested() and gets false.
2. The user submits cancel.
3. The tool proceeds to call the payment provider.
4. The payment provider capture succeeds.
5. The run is marked CANCELLED.

This outcome is wrong because run status claims canceled while payment has committed.

Do not check cancellation solely via a single boolean read. Coordinate run state and operation state with an atomic/transactional transition:

~~~sql
UPDATE tool_operation
SET status = 'COMMITTING', version = version + 1
WHERE operation_id = :operationId
  AND status = 'RUNNING'
  AND cancel_requested = FALSE;
~~~

If the update modifies zero rows, cancellation or another state transition won the race; the tool must not begin committing. If the operation already transitioned to COMMITTING, the cancel handler knows the operation crossed the safe boundary and transitions to awaiting outcome/compensation per policy.

For external providers, you cannot hold a database transaction open to lock the provider. Use operation IDs, idempotency keys, and a state machine to reconcile status after the request. Also handle timeout scenarios where the provider succeeded but the client never received the response.

## Canceling Before Dispatch, While Running, and After Commit

A coordinator can expose these operations:

| Operation | Timing | Expected outcome |
|---|---|---|
| requestRunCancellation(runId) | User submits cancellation request. | Atomically transition run from RUNNING to CANCEL_REQUESTED. |
| checkBeforeModelCall(runId) | Before each model iteration. | Do not initiate a new model request if run is canceled. |
| checkBeforeToolDispatch(runId, toolCallId) | After complete tool call, before dispatch. | Do not run new callbacks if cancellation won. |
| signalRunningOperation(operationId) | Tool is running. | Propagate cancellation token to cooperative work. |
| recordCommit(operationId, result) | Side effect is confirmed. | Persist COMMITTED status and sanitized result. |
| scheduleCompensation(operationId) | Cancel arrived after commit and policy allows compensation. | Create a durable compensation job. |
| finalizeRun(runId) | No steps remain to run. | Choose CANCELLED, PARTIAL, COMPLETED, or appropriate compensation state. |

With Spring AI 2.1.0, Tool Call Confirmation is a mechanism to pause before a tool call executes and await a human decision. It fits pre-side-effect approval. Confirmation differs from cancellation: confirmation decides whether a call is permitted to run; cancellation asks to stop an in-progress run or operation.

## Never Wrap the Entire Tool Loop in One Transaction

A tool loop can span multiple model calls, callbacks, and external systems. Never open a database transaction spanning the entire loop:

- The model provider may take many seconds or time out.
- Tools may call external services that do not participate in the transaction.
- A tool result may need to go back to the model before the next step is known.
- The user may cancel or need to approve between iterations.
- Long transactions hold connections/locks and heighten deadlock risk.

Use short transactions for each local data change. Persist durable workflow state between steps. When multiple services must coordinate, use sagas/outboxes and compensation instead of trying to simulate a distributed transaction.

## Status Returned to the User

Upon receiving cancellation, determine what actually happened before returning status:

| Status | When used | Appropriate message |
|---|---|---|
| CANCELLED | Stopped before any side effect or all uncommitted changes rolled back. | "The request has been canceled." |
| CANCEL_REQUESTED | Cancellation received, but a tool is running/outcome not yet determined. | "Stopping the task and checking status." |
| COMPLETED_WITH_SIDE_EFFECTS | Effect committed before cancellation arrived. | "The operation completed before the cancellation request was processed." |
| COMPENSATION_PENDING | Committed and compensation is underway. | "The operation has already occurred; the system is processing the reversal request." |
| COMPENSATED | Compensating action completed and verified. | "The effect has been compensated." |
| COMPENSATION_FAILED | Compensation failed or requires intervention. | "Cannot automatically undo; support assistance is required." |
| PARTIAL | Some steps completed while others did not run or failed. | Clearly state completed parts and remaining parts. |

Never display "Payment canceled" if you only sent a cancel request to the payment provider. Only confirm after the provider returns an appropriate void/refund status and the application has persisted the result.

## Testing Cancellation and Side Effects

Tests should control cancellation timing using latches/barriers or fake services instead of relying on arbitrary Thread.sleep() calls.

| Scenario | Expected result to verify |
|---|---|
| Cancel before model call starts | No request sent to the model. |
| Cancel while model streams text | Stream stops and no new iteration starts. |
| Cancel while partial tool arguments stream | Callback does not run because no complete tool call exists. |
| Cancel after complete tool call, before dispatch | Cancellation gate blocks the callback. |
| Cancel while callback is running | Callback stops at cancellation checkpoint if possible; operation state reflects reality. |
| Blocking callback ignores interruption | Run does not report operation stopped until state is determined. |
| Cancel before commit in reactive transaction | Transaction rolls back per actual config and transaction manager. |
| Cancel after database commit | Does not assume rollback; transitions to keep-result or compensation policy. |
| Cancel after payment capture | Queries provider and executes void/refund if business rules allow. |
| Client disconnects while job runs in background | Subscriber detached; job continues per policy. |
| User clicks Cancel | Run receives an authenticated cancellation request. |
| Two concurrent cancel requests | Only one valid state transition; idempotent handling. |
| Cancel races with commit | Atomic transition determines winner; never misreports status. |
| Retry after lost response | Idempotency key prevents duplicate side effects. |
| Compensation fails | Persists COMPENSATION_FAILED and raises alert/processing queue item. |
| Server restarts mid-workflow | Run and operations recover from durable state/outbox. |

Test Reactor cancellation signals, explicit cancel APIs, timeouts, and disconnects. They can all trigger pipeline cancellation, yet must be recorded with the proper source to apply the right policy.

## Hands-On Exercise

Build a cancellable report generation flow:

1. POST endpoint creates a report run and returns runId.
2. SSE endpoint only observes events for the run; browser disconnect only detaches the subscriber.
3. POST /reports/{runId}/cancel endpoint submits an authenticated cancellation request.
4. Report generation tool receives run ID from ToolContext and checks cancellation between steps.
5. Before saving the final file, the tool uses an atomic state transition to check cancellation.
6. If the file has not committed, stop and clean up temporary files.
7. If the file has already been saved, record operation COMMITTED; do not return a fake CANCELLED.
8. If policy requires deleting the report post-commit, create a compensation job via the outbox.
9. Test disconnecting SSE, clicking Cancel before commit, clicking Cancel after commit, and restarting the worker.
10. Resend the same command with the idempotency key to verify no duplicate report is created.

You are done when you can accurately answer: whether the subscription was canceled, whether the run received a cancel request, which tools started, which operations committed, and which compensations remain pending.

## Pre-Implementation Checklist

- [ ] Separated subscription, run, and individual tool operation states.
- [ ] Distinguished browser disconnect from explicit business cancellation.
- [ ] Used doOnCancel/doFinally for lightweight observation and cleanup; never run long compensation inside hooks.
- [ ] Checked cancellation before model calls and before tool dispatch.
- [ ] Passed cancellation tokens to long-running tasks and checked at safe checkpoints.
- [ ] Did not assume blocking callbacks or remote services stop immediately on subscriber cancel.
- [ ] Defined commit boundaries for each tool with side effects.
- [ ] Relied on reactive transaction rollback only when operations truly live in that transaction and have not committed.
- [ ] Implemented idempotency keys and an operation ledger for writes.
- [ ] Used saga/compensation when committed side effects must be reversed.
- [ ] Persisted compensation requests durably with an outbox for background handling.
- [ ] Implemented atomic transitions to resolve races between cancel and commit.
- [ ] Never retried write commands without reconciling prior execution state.
- [ ] Decoupled long jobs from the SSE lifecycle and supported resume/status lookup.
- [ ] Returned accurate statuses: CANCELLED, CANCEL_REQUESTED, COMPLETED_WITH_SIDE_EFFECTS, COMPENSATION_PENDING, or PARTIAL.
- [ ] Wrote tests for disconnect, explicit cancel, timeout, partial tool calls, commit races, duplicate requests, and restarts.

Stream cancellation only stops data transmission. Canceling work requires cooperative mechanisms at the application and tool layers. For committed effects, the application must either record the outcome or execute a verifiable compensating action. When these three lifecycles are managed separately, users receive truthful statuses and the system avoids duplicate or lost side effects.

## References

- [Spring AI 2.1.0 – ToolCallingAdvisor and tool execution lifecycle](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 – Tool Calling and Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring Framework – Programmatic Transaction Management and Cancel Signals](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Spring Framework 6.2 – Reactive Transaction Cancel Signals](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/programmatic.html)
- [Project Reactor – Mono doOnCancel and doFinally](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
