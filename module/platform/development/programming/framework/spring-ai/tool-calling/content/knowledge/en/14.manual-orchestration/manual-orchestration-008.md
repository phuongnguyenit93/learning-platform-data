# Stopping, Pausing, or Cancelling a Flow Based on Application State

A tool-calling loop may run across multiple model invocations and business operations. While the loop is in progress, application state can change: the user requests a stop, the system needs to pause for data or approval, or a business condition requires cancelling the flow.

Spring AI 2.x provides an automatic loop via `ToolCallingAdvisor`, yet workflow state belongs to the application. `ToolCallingAdvisor` does not automatically know that an order was cancelled, a session expired, or the user clicked a stop button. When exact control over that state is required, the application must check state at execution boundaries and persist enough data to resume or terminate cleanly.

Spring AI 2.1.0 includes a mechanism to pause tool calls awaiting human confirmation, though it is not a general-purpose workflow state machine. Scheduled pauses, order state transitions, budgets, or cancellation commands still must be modeled and persisted by the application.

This lesson uses Spring AI 2.1.0 as the API baseline. We distinguish soft stop, resumable pause, and terminal cancellation; then design a state machine, drive the loop manually with `ToolCallingManager`, apply `ToolCallConfirmation` for actions requiring human approval, and handle in-flight callbacks.

After this lesson, you will be able to:

- Model `RUNNING`, `PAUSE_REQUESTED`, `STOP_REQUESTED`, and `CANCEL_REQUESTED` states.
- Choose state-check boundaries before each model call and before tool execution.
- Pause a loop using checkpoints and resume from the exact waiting step.
- Use `ToolCallConfirmationRequiredException` to halt before running actions requiring approval.
- Cancel flows cooperatively with running callbacks and services.
- Prevent duplicate execution, lost history, or stale requests resuming after state changes.

## 1. Distinguishing Stop, Pause, and Cancel

These three commands carry different semantics. Sharing a single boolean `stopped` flag makes it difficult for the application to decide whether a flow can resume or must be discarded.

| Command | Meaning | Resumable? | Handling In-Flight Work |
|---|---|---|---|
| **Stop** | Soft termination at the nearest safe boundary | Does not auto-resume; yields a `STOPPED` outcome | Lets the current operation finish and then stops, unless business policy dictates otherwise |
| **Pause** | Saves a checkpoint and waits for an event or later time | Yes, via a resume command | Stops before the next step; saves pending tool calls if not yet executed |
| **Cancel** | Terminates the workflow permanently without allowing resumption | No | Sends a cancellation signal to operations that support it; committed operations may require compensation |

Examples:

- The user clicks “Stop” because they already received enough of an answer. The application finishes the current tool batch and makes no further model calls.
- A workflow requires manager budget approval. The application transitions to `PAUSED`, persists the pending request, and resumes once a decision arrives.
- The order was cancelled in the business system. The workflow transitions to `CANCELLED`; subsequent calls and actions must be blocked.

Never treat `pause` as a sleeping thread. A paused workflow should yield control back to the application, persist a checkpoint, and wait for another request or event to resume. This avoids holding threads or HTTP connections open while waiting.

## 2. Designing a State Machine for the Workflow

States should express both control requests and the terminal or settled state reached after the application handles the request.

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> RUNNING: start
    RUNNING --> PAUSE_REQUESTED: pause
    PAUSE_REQUESTED --> PAUSED: checkpoint saved
    PAUSED --> RUNNING: resume
    PAUSE_REQUESTED --> CANCEL_REQUESTED: cancel
    RUNNING --> STOP_REQUESTED: stop
    STOP_REQUESTED --> STOPPED: safe boundary reached
    RUNNING --> CANCEL_REQUESTED: cancel
    PAUSED --> CANCEL_REQUESTED: cancel
    CANCEL_REQUESTED --> CANCELLED: cancellation acknowledged
    RUNNING --> COMPLETED: final answer
    RUNNING --> FAILED: unrecoverable error
    STOPPED --> [*]
    CANCELLED --> [*]
    COMPLETED --> [*]
    FAILED --> [*]
```

An enum can represent the states:

```java
public enum WorkflowStatus {
    READY,
    RUNNING,
    PAUSE_REQUESTED,
    PAUSED,
    STOP_REQUESTED,
    STOPPED,
    CANCEL_REQUESTED,
    CANCELLED,
    COMPLETED,
    FAILED
}
```

State transitions must be guarded. For example, `resume` is valid only when the current status is `PAUSED`; never allow `CANCELLED` to transition back to `RUNNING`. Stop, pause, and cancel commands should be idempotent so client retries after a timeout do not push the workflow into invalid states.

In multi-instance deployments, persist state keyed by `workflowId` in a database or shared state store. Use versioning or optimistic locking so two workers cannot resume the same checkpoint concurrently. Never use a static application-wide `AtomicBoolean`, as one user's state would affect other users' workflows.

## 3. Identifying Safe Boundaries to Check State

A manual loop typically follows these steps:

1. Call the model to receive an answer or tool calls.
2. Check application state.
3. Call `ToolCallingManager` to execute tool calls.
4. Persist tool results and update conversation history.
5. Check state again before calling the model on the next round.

Key checkpoints:

| Checkpoint | Purpose |
|---|---|
| Before calling the model | Avoid making another request when the workflow is stopped, paused, or cancelled |
| After the model returns a response | Avoid executing tool calls if state just changed |
| Before each business action | Prevent stale callbacks from running after permissions or state were revoked |
| After a tool batch completes | Save history, then stop or pause before the next round |
| Immediately before committing a side effect | Narrow the race window between a cancel command and write operations |

A pause or cancel command may arrive while a model request is in flight. The application checks state immediately when the response returns. If the response contains tool calls, persist them in pending state; execute them only after a `PAUSED` workflow is resumed and permissions/state are rechecked. Under `STOP_REQUESTED` or `CANCEL_REQUESTED`, pending tool calls must not run.

`ToolCallingManager.executeToolCalls(...)` may execute multiple tool calls within a single response. Checking state right before calling the manager guards the entire batch. If checks are required between individual callbacks in a batch, place execution guards inside callbacks/services or build a finer-grained orchestrator. Never assume the manager will halt mid-batch when a state flag changes.

## 4. When Is Manual Loop Control Needed?

For simple flows, `ChatClient` and `ToolCallingAdvisor` automatically execute model rounds, run callbacks, and feed results back into history. This fits most conversations.

When the application must make decisions on each iteration—such as pausing on order state, stopping on budget limits, or checkpointing after each tool—use `ChatModel` directly. In Spring AI 2.x, `ChatModel.call(prompt)` returns a response that may contain tool calls; `ChatModel` does not execute those tool calls automatically. The application calls `ToolCallingManager` and builds the next prompt itself.

```java
ToolCallback[] callbacks = ToolCallbacks.from(new OrderTools());

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(callbacks)
    .build();

Prompt prompt = new Prompt(List.of(new UserMessage(question)), options);
ChatResponse response = chatModel.call(prompt);
```

Once a response is received, the application checks `response.hasToolCalls()`. If absent, the model turn produced a final answer. If present, the application checks state before calling `toolCallingManager.executeToolCalls(prompt, response)`.

Do not disable `ToolCallingAdvisor` auto-registration and expect tool calls to still run automatically. When using `ChatClient` with the advisor disabled, `.tools(...)` still sends tool definitions to the model, while execution and subsequent rounds become the application's responsibility.

## 5. Building the State Controller

A small control layer lets callbacks, endpoints, and orchestrators share transition rules:

```java
public interface WorkflowControlStore {

    WorkflowStatus status(String workflowId);

    boolean transition(
        String workflowId,
        WorkflowStatus expected,
        WorkflowStatus next
    );

    void markFailed(String workflowId, String errorCode);
}
```

`transition` should be a compare-and-set operation at the storage layer. If another request already changed the state, it must return `false` so the caller reloads current state and handles it cleanly.

Control endpoints should not mutate conversation content directly. They only issue state commands:

```java
public void requestPause(String workflowId) {
    requireTransition(workflowId, WorkflowStatus.RUNNING,
        WorkflowStatus.PAUSE_REQUESTED);
}

public void requestStop(String workflowId) {
    requireTransition(workflowId, WorkflowStatus.RUNNING,
        WorkflowStatus.STOP_REQUESTED);
}

public void requestCancel(String workflowId) {
    WorkflowStatus current = controlStore.status(workflowId);
    if (current == WorkflowStatus.RUNNING
            || current == WorkflowStatus.PAUSE_REQUESTED
            || current == WorkflowStatus.PAUSED) {
        requireTransition(workflowId, current, WorkflowStatus.CANCEL_REQUESTED);
    }
}
```

This illustrates a control API; `requireTransition` must verify workflow ownership and handle state conflicts. Users may only stop or cancel workflows they are authorized to control.

## 6. Controlling the Loop with `ToolCallingManager`

The following example illustrates a blocking loop. `CheckpointStore` is an application-defined abstraction for saving prompts, pending tool-call responses, or conversation history after callbacks finish.

```java
public RunOutcome run(String workflowId, Prompt initialPrompt) {
    Prompt prompt = initialPrompt;

    while (true) {
        WorkflowStatus beforeModel = controlStore.status(workflowId);
        if (beforeModel != WorkflowStatus.RUNNING) {
            return stopAtBoundary(workflowId, beforeModel, prompt, null);
        }

        ChatResponse response = chatModel.call(prompt);

        if (!response.hasToolCalls()) {
            WorkflowStatus afterModel = controlStore.status(workflowId);
            if (afterModel == WorkflowStatus.CANCEL_REQUESTED) {
                return markCancelled(workflowId);
            }
            // No more tool calls or subsequent rounds; complete atomically.
            // If pause/stop arrives right as the final answer returns, this policy
            // prioritizes the completed result; cancel still takes precedence.
            controlStore.markCompletedUnlessCancelled(workflowId, response);
            return RunOutcome.completed(response);
        }

        WorkflowStatus beforeTools = controlStore.status(workflowId);
        if (beforeTools != WorkflowStatus.RUNNING) {
            checkpointStore.savePendingToolCalls(workflowId, prompt, response);
            return stopAtBoundary(workflowId, beforeTools, prompt, response);
        }

        ToolExecutionResult result;
        try {
            result = toolCallingManager.executeToolCalls(prompt, response);
        }
        catch (ToolCallConfirmationRequiredException ex) {
            checkpointStore.savePendingConfirmation(workflowId, prompt, response);
            controlStore.transition(workflowId,
                WorkflowStatus.RUNNING, WorkflowStatus.PAUSED);
            return RunOutcome.awaitingApproval();
        }

        checkpointStore.saveConversationHistory(
            workflowId, result.conversationHistory()
        );

        WorkflowStatus afterTools = controlStore.status(workflowId);
        if (afterTools == WorkflowStatus.CANCEL_REQUESTED) {
            return markCancelledAfterCompletedActions(workflowId, result);
        }
        if (afterTools == WorkflowStatus.PAUSE_REQUESTED) {
            checkpointStore.saveReadyForNextModel(
                workflowId, result.conversationHistory()
            );
            controlStore.transition(workflowId,
                WorkflowStatus.PAUSE_REQUESTED, WorkflowStatus.PAUSED);
            return RunOutcome.paused();
        }
        if (afterTools == WorkflowStatus.STOP_REQUESTED) {
            controlStore.transition(workflowId,
                WorkflowStatus.STOP_REQUESTED, WorkflowStatus.STOPPED);
            return RunOutcome.stopped(result);
        }

        if (result.returnDirect()) {
            controlStore.transition(workflowId,
                WorkflowStatus.RUNNING, WorkflowStatus.COMPLETED);
            return RunOutcome.completedDirect(result);
        }

        prompt = new Prompt(result.conversationHistory(), initialPrompt.getOptions());
    }
}
```

This is an orchestrator skeleton; `RunOutcome`, `CheckpointStore`, and `stopAtBoundary` are application-defined types. In a production implementation, handle `transition` failures caused by concurrent updates, persist `STOPPED`/`PAUSED`/`CANCELLED` accurately per command, and ensure checkpoints are written before returning control to the caller.

The loop checks state before model requests and before tool batches. Once a batch finishes, it persists conversation history and loops back to the top; if stop/pause/cancel was requested, the next check prevents the upcoming model request. If immediate reaction mid-batch is required, individual callbacks must check state themselves as shown in a later section.

## 7. Pausing and Resuming from Checkpoints

A checkpoint must capture which step the workflow paused at. At minimum, persist:

- `workflowId`, version, and current status.
- Iteration count and checkpoint timestamp.
- Completed conversation history up to that point.
- Prompt/options needed for the next request.
- If the model requested tools not yet executed: the tool-call response and the prompt it answered.
- If callbacks already ran: recorded tool results so they are not executed again.
- Domain context required to resume, excluding unnecessary secrets.

You can model the checkpoint phase:

```java
public enum CheckpointPhase {
    READY_FOR_MODEL,
    PENDING_TOOL_EXECUTION,
    READY_FOR_NEXT_MODEL,
    WAITING_FOR_CONFIRMATION
}
```

On resume, dispatch by phase:

| Saved Phase | Resume Action |
|---|---|
| `READY_FOR_MODEL` | Call the model with the saved prompt |
| `PENDING_TOOL_EXECUTION` | Execute the exact pending response via `ToolCallingManager` |
| `READY_FOR_NEXT_MODEL` | Call the model with history already containing tool results |
| `WAITING_FOR_CONFIRMATION` | Apply verified decisions and execute permitted calls |

Never resume by resending the original prompt if a tool call already executed. Doing so can cause the model to request the same action again. For write operations, every tool call needs an idempotency key or business key to guard against duplicate execution if a worker crashes after the service commits but before the checkpoint is saved.

`Prompt`, `ChatResponse`, and tool call messages have specific structures. If checkpoints must survive restarts, define a versioned storage DTO and tested serializer for your messages/tool calls; do not assume every Spring AI object serializes safely with default Jackson settings. You can store data in Session Memory or an event log alongside the workflow continuation record.

When receiving a resume command, perform a compare-and-set from `PAUSED` to `RUNNING`, acquire a lease so only one worker resumes, and load the latest checkpoint. If the state transition fails, do not rerun callbacks.

## 8. Using `ToolCallConfirmation` to Pause for Approval

Spring AI 2.1.0 provides a built-in pause mechanism for tool calls requiring human approval. Mark methods with side effects using `requiresConfirmation = true`:

```java
public class OrderTools {

    @Tool(
        description = "Cancel an order after an authorized user confirms",
        requiresConfirmation = true
    )
    public String cancelOrder(String orderId) {
        return orderService.cancel(orderId);
    }

    @Tool(description = "Look up order status")
    public OrderStatus getOrderStatus(String orderId) {
        return orderService.getStatus(orderId);
    }
}
```

Before execution, `ToolCallingManager` checks `ToolCallConfirmationPolicy`. If the response contains a tool call requiring confirmation, the manager throws `ToolCallConfirmationRequiredException`; no tool call in that response runs. `ToolCallingAdvisor` catches the exception and returns the pending response to the application.

The application detects a response awaiting approval:

```java
ChatResponse reply = chatClient.prompt()
    .user("Cancel order ORD-104")
    .tools(orderTools)
    .call()
    .chatResponse();

List<String> awaiting = ToolCallDecisions.awaitingDecision(reply);
if (!awaiting.isEmpty()) {
    // Save reply and prompt server-side; display request to the approver.
}
```

After authenticating the approver and collecting one decision per tool call in the response, the application resumes using the same `ToolCallingManager`:

```java
ToolCallDecisions decisions = ToolCallDecisions.of(
    ToolCallDecision.allow("call_1"),
    ToolCallDecision.deny("call_2", "Order is not eligible for cancellation.")
);

ToolExecutionResult result = toolCallingManager.executeToolCalls(
    savedPrompt, savedReply, decisions
);
```

Keys in the example are illustrative; use actual keys from `ToolCallDecisions.toolCallKeys(...)` or response metadata. On resume, retrieve `savedReply` from server-side storage. Never accept a raw `ChatResponse` or arguments from a browser and pass them straight to the manager, as clients could alter tool call contents.

`ToolCallConfirmation` is designed for approving individual tool calls. Broader application-state pauses—such as waiting on an external service or waiting until a maintenance window—still require application checkpoints and a state machine.

If the application replaces the default `ToolCallingManager` with a custom implementation, ensure the `executeToolCalls(prompt, reply, decisions)` overload is delegated as well. The interface's default method throws `UnsupportedOperationException`; omitting it breaks post-approval resumption even if the initial pause works.

## 9. Checking State Directly Inside Callbacks

A batch can contain multiple tool calls. If cancellation is requested after the first callback finishes but before the second callback starts, checks placed only outside `executeToolCalls` will miss that change.

For sensitive tools, pass an application-created `workflowId` and cancellation token in `ToolContext`:

```java
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(toolCallbacks)
    .toolContext(Map.of(
        "workflowId", workflowId,
        "cancellationToken", cancellationToken
    ))
    .build();
```

The `@Tool` method accepts `ToolContext`, checks the token, and passes it down to the service:

```java
@Tool(description = "Execute an order processing step")
public ProcessingResult processOrder(
        OrderRequest request,
        ToolContext toolContext) {

    CancellationToken token = (CancellationToken) toolContext.getContext()
        .get("cancellationToken");

    token.throwIfCancellationRequested();
    return orderService.process(request, token);
}
```

`CancellationToken` is an application abstraction. The service should check the token before expensive steps and before committing side effects. `ToolContext` is application-supplied data; never ask the model to generate `workflowId`, tenant, or tokens in JSON arguments.

If a callback is a `FunctionToolCallback` wrapping a simple `Function<I, O>` that does not accept `ToolContext`, wrap the callback with an execution guard or switch to a callback/adapter that supports context. Either way, business services should still verify permissions and state at execution boundaries so other callers are protected too.

## 10. Cancelling an In-Flight Callback

Cancelling a workflow does not mean every in-flight operation stops immediately. A callback may be executing an HTTP call, running a database query, or committing a transaction. Flipping workflow state to `CANCELLED` does not automatically undo committed side effects.

Design cancellation cooperatively:

1. The cancel endpoint records `CANCEL_REQUESTED` and signals the worker handling the workflow.
2. Callbacks check the token at safe interruption points.
3. Services propagate timeouts/cancellation down to HTTP clients, databases, or background tasks where supported.
4. Before committing, the service rechecks state and permissions one last time.
5. The orchestrator records `CANCELLED` once tasks stop or reach a defined terminal boundary.

Never use `Thread.stop()` to cancel a callback. `Future.cancel(true)` only sends an interrupt; running code must check interruption flags or use interruptible/cancellable APIs. With Reactor, disposing a subscription cancels upstream signals and stops new chunks, but does not guarantee a blocking callback that already started will roll back or halt immediately.

If a callback already committed a side effect before receiving the cancel signal, the application must decide whether to accept that outcome or execute a compensating action. For instance, cancelling an order already dispatched to a partner may require calling a separate void API; never assume an application database transaction can roll back external systems.

## 11. Stopping a Streaming Loop

With `.stream()`, subscribing returns a `Disposable`. The application can store the subscription per workflow and dispose of it when the user requests cancellation:

```java
Disposable subscription = chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .stream()
    .content()
    .subscribe(
        this::publishToken,
        error -> markFailed(workflowId, error),
        () -> markCompletedIfStillRunning(workflowId)
    );

subscriptions.put(workflowId, subscription);
```

When receiving a cancel command:

```java
public void cancelStreamingWorkflow(String workflowId) {
    requestCancel(workflowId);

    Disposable subscription = subscriptions.remove(workflowId);
    if (subscription != null) {
        subscription.dispose();
    }
}
```

This is a transport-layer reactive cancellation mechanism. It stops the subscriber and signals upstream cancellation; it does not replace your state machine, checkpoints, or service-level cancellation tokens. A tool call that already started executing before dispose may still finish.

With blocking `.call()`, there is no `Disposable` to cancel. To support cancellation from another request, run orchestration in a lifecycle-managed worker, persist shared workflow state, and have callbacks/services check cancellation tokens. Never hold an HTTP request thread open waiting for a user to resume.

## 12. Using `ToolExecutionEligibilityChecker` While Keeping the Auto Loop

If you only need to prevent a tool response from initiating the next execution round, supply a `ToolExecutionEligibilityChecker` to `ToolCallingAdvisor`:

```java
ToolExecutionEligibilityChecker checker = response ->
    response != null
        && response.hasToolCalls()
        && workflowControl.isRunning(workflowId);

ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
    .toolExecutionEligibilityChecker(checker)
    .build();
```

When the checker returns `false`, the advisor does not advance that response to the next tool execution round. If the response still contains tool calls, the caller must recognize it as a pending request, save a checkpoint, and handle it according to workflow state. Never treat that response as a normal final answer.

The checker is a guard before processing a tool response; it does not cancel an in-flight model request, interrupt an already running callback, or save checkpoints automatically. Because the checker in this example closes over `workflowId`, scope the advisor per workflow or use a request-safe context mechanism. Never share a single mutable variable across multiple workflows.

If you need checks before each model request, each callback, and after each batch, manual orchestration is generally clearer. You can extend `ToolCallingAdvisor` via hooks or custom advisors, but the application must still persist continuation state and define behavior for each status.

## 13. Avoiding Duplicate Execution on Pause or Cancel

A common failure mode occurs when a service finishes a side effect, but the worker stops before saving the tool result. On resume, the application might not know the callback already ran and invoke it a second time.

Risk mitigation measures:

- Generate a stable idempotency key per tool call, e.g., `workflowId + toolCallId`.
- Track per-action status: `PENDING`, `STARTED`, `SUCCEEDED`, or `FAILED`.
- Write results and checkpoints in the same transaction when both live in the same database.
- For external systems, use provider idempotency keys or a transactional outbox.
- On resume, inspect the action ledger before re-invoking a callback.
- Never allow two workers to resume the same checkpoint concurrently; use leases or optimistic locking.

Cancel cannot guarantee rolling back committed side effects. If business rules require reversal, define compensation actions and track explicit states like `COMPENSATION_PENDING`/`COMPENSATED` in the workflow.

## 14. Testing State Control

Tests should cover all states and timing windows in which control commands can arrive.

| Scenario | Expected Outcome |
|---|---|
| Stop before model request | Model is not called; workflow becomes `STOPPED` |
| Pause before model request | Prompt is saved; workflow becomes `PAUSED` and can resume |
| Pause after model response with tool calls | Prompt + response are saved; no callbacks run until resume |
| Cancel after model response | Pending tool calls are not executed; workflow becomes `CANCELLED` |
| Pause after tool batch finishes | Updated history is saved; resumes from the next model call |
| Cancel during long callback | Token reaches service; service stops at cancellation check |
| Tool call requiring confirmation | Manager pauses entire batch before any callback runs |
| Concurrent duplicate resume | Only one worker acquires the lease and continues |
| Worker crash after side effect | Idempotency key prevents callback from duplicating side effect |
| Cancel after side effect commits | Workflow records completed outcome or runs compensation |
| Stream subscription disposed | Stops emitting new chunks; running service follows its own cancellation |

In addition to unit tests for state transitions, write integration tests for race conditions between `requestCancel`, `executeToolCalls`, and service commits. Use latches or test doubles to pin when a callback starts, issue a cancel command, and verify the callback honors the contract.

## 15. Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Status becomes `CANCELLED` yet tools keep running | Callback already started and ignores cancellation | Pass cancellation token to service and check before side effects |
| Pause then resume runs tools twice | Checkpoint saved before tool results or resumed from original prompt | Persist phase and per-tool-call idempotency keys |
| Workflow paused yet thread stays blocked | Using sleep/blocking wait instead of checkpoints | Save state and return control to the application |
| Tool calls still run after stop | Checked state only after manager execution | Check before the batch and inside callbacks/services |
| One callback in batch ran while another needed approval | Processing individual callbacks before checking whole batch | Use `ToolCallConfirmationPolicy`; manager checks first and pauses entire batch |
| Resumed turn lacks prior tool history | Saved only final text answer | Persist assistant tool calls and tool responses in checkpoint/session history |
| Two workers run the same workflow | Missing lock or compare-and-set on resume | Use leases, versions, and atomic transitions |
| Disposing stream yet side effect still completes | Disposing subscription does not roll back callbacks | Cooperative cancellation and business-layer compensation |

## 16. Implementation Checklist

- Every workflow has an explicit ID, status, version, and owner.
- Stop, pause, and cancel have distinct transitions and outcomes.
- State is persisted in shared storage if workflows span multiple instances.
- The orchestrator checks state before model requests, before tool batches, and after batches.
- Callbacks/services check state immediately before side effects.
- Pause saves sufficient prompt, pending response, or updated history to resume the right phase.
- Resume uses leases or compare-and-set to prevent concurrent duplicate execution.
- Tool calls with side effects use idempotency keys and an action ledger.
- Cancel signals long-running callbacks and defines policies for committed side effects.
- Tools requiring approval use `requiresConfirmation`/`ToolCallConfirmationPolicy`.
- Logs record workflow ID, iteration, tool call ID, and status; sensitive arguments are masked.

## 17. Key Takeaways

- `ToolCallingAdvisor` runs the loop automatically, but workflow state and stop authority belong to the application.
- Soft stop finishes at a safe boundary; pause saves a checkpoint to resume; cancel is terminal and may require cooperative cancellation.
- `ChatModel` in Spring AI 2.x returns raw tool calls; the application uses `ToolCallingManager` to execute them and manually controls the next round.
- `ToolCallConfirmation` is the built-in pause mechanism for approvals: if one call in a response needs approval, no call in that response runs before a decision.
- Checking state at the top of the loop is insufficient; callbacks/services must guard side effects and long-running work too.
- Resume requires phase-aware checkpoints, idempotency keys, and locks/leases to prevent duplicate execution.
- Disposing a streaming subscription does not guarantee rolling back or halting an already running blocking callback.

When a workflow depends on business state, let the application own the state machine and invoke `ToolCallingManager` at decision points. Persist checkpoints at safe boundaries, re-verify state before every action, and propagate cancellation down to services. Doing so lets your flow stop, pause, or cancel cleanly without losing history or accidentally repeating completed operations.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
