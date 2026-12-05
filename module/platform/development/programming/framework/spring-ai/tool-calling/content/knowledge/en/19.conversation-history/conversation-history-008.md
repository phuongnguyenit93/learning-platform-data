# Distinguishing History Replay from Allowing Action Re-Execution

Replaying conversation history and re-executing a tool are two distinct operations. Replaying history puts saved messages back into the prompt so the model understands the context. Re-executing a tool invokes a callback and can cause new effects on the system—such as sending an email, placing an order, transferring money, or updating data.

An application can replay the same history many times without re-running past actions. Conversely, if the application calls `ToolCallingManager.executeToolCalls(...)` again with an already approved tool call, the callback runs again. Spring AI does not automatically guarantee that confirmation resumption is idempotent; the documentation warns that running the same decision twice will execute the tool twice.

In the `SPRING_AI_TOOL_CALLING` module, two kinds of state must be managed separately: conversation history records what the model said and what results it received; the application's operation ledger records which business actions have been approved, started, completed, or need reconciliation. Never use storing a tool call in history as proof of whether an action did or did not occur.

## 1. Four operations that are commonly confused

| Operation | What is performed? | Does the callback run? |
|---|---|---|
| Replay history | Reads saved messages and resends them in the prompt to restore context | No, not merely because messages are replayed |
| Regenerate model response | Calls the model again with prior history to generate a new reply | Possibly, if the model requests a new tool call |
| Resume tool call | Sends a pending tool call with an allow/deny decision via `ToolCallingManager` | Yes, if the call is allowed |
| Retry action | Re-executes a business command after timeout/error or client request retry | Can cause duplicate side effects without idempotency |

The distinction lies at the execution boundary. An `AssistantMessage` containing tool calls is only a request from the model. A `ToolResponseMessage` is a result recorded in history. Sending these two messages back to the model does not execute callbacks on its own. Callbacks only run when the application sends a tool call into an execution path, such as `ToolCallingManager`.

```mermaid
flowchart TD
    A[Read saved history] --> B[Replay messages into prompt]
    B --> C[Call model to continue conversation]
    C --> D{Does model produce a new tool call?}
    D -->|No| E[Return answer]
    D -->|Yes| F[Application decides whether to execute]
    F --> G[ToolCallingManager / ToolCallback]
    G --> H[Business side effect]

    I[Server-stored paused reply] --> J[Receive allow/deny decision]
    J --> K[Resume with ToolCallingManager]
    K --> G
```

Replay is a read and context-reconstruction operation. Resume/retry is an execution orchestration operation. A replay can cause the model to propose a similar action as before, so services still need idempotency to protect business side effects.

## 2. Replaying history does not mean re-running past tools

LLMs generally do not retain state between two requests. On each model call, the application sends system instructions and the portion of history needed for the model to continue. History can contain:

- `UserMessage`: the user's question or request.
- `AssistantMessage`: reply text or one or more tool calls.
- `ToolResponseMessage`: results of earlier tool calls.
- Other messages per the provider's protocol.

Example of a completed turn:

```text
UserMessage: "Send invoice INV-2048 to the customer."
AssistantMessage: tool call sendInvoice(call_81, invoiceId=INV-2048)
ToolResponseMessage: call_81 -> {"status":"SENT","receiptId":"R-901"}
AssistantMessage: "The invoice has been sent. Receipt ID R-901."
```

When a subsequent turn needs to continue, the application can replay these messages into the prompt. The model sees that the tool call already returned `SENT` and can answer based on that result. Replaying does not invoke `sendInvoice` a second time.

Never omit `ToolResponseMessage` when replaying an assistant message with tool calls. Many providers require every tool call in an assistant message to have a matching tool response. A history with an assistant tool call but missing its tool result can be rejected by the provider or leave the conversation flow invalid.

## 3. The model can generate a new tool call when replaying the same history

Replaying history does not execute old tools by itself, yet calling the model again can still cause it to emit a new tool call. For example:

1. History records that the user wants to send an invoice.
2. The earlier tool succeeded, but its tool result was not saved because the process crashed.
3. The application replays incomplete history or resends the original question.
4. The model requests `sendInvoice` again.

The new tool call may have a different ID from the previous one, even if the tool name and arguments are identical. If the business service relies solely on tool call ID for deduplication, it can still send the invoice a second time.

Therefore, check business state before causing side effects. For sending an invoice, the server can create an `operationId` for that specific invoice-sending intent and keep that ID across every retry of the same action. When the service receives the same operation again, it returns the saved result instead of calling the invoice provider a second time.

## 4. Resuming a tool call awaiting confirmation is real execution

Spring AI 2.1 supports Tool Call Confirmation. When a tool is marked `requiresConfirmation=true`, the tool-calling loop pauses before executing any tool call in that assistant reply. The application receives a `ChatResponse` containing the tool calls awaiting a decision.

```java
@Component
public class BookingTools {

    @Tool(description = "Book a flight ticket", requiresConfirmation = true)
    public BookingResult bookFlight(String flightNumber) {
        return bookingService.book(flightNumber);
    }
}
```

Receiving the paused reply:

```java
ChatResponse reply = chatClient.prompt()
        .user("Book flight VN204 for tomorrow")
        .call()
        .chatResponse();

List<String> awaiting = ToolCallDecisions.awaitingDecision(reply);
if (!awaiting.isEmpty()) {
    // Save the paused reply in server-side storage, bound to the session and approval ID.
    pendingActionStore.save(reply, awaiting, authenticatedUser.id());
}
```

`content()` may be empty when the loop pauses; inspect `chatResponse()` or `chatClientResponse()` along with `ToolCallDecisions.awaitingDecision(...)` to detect the pending confirmation state.

When the user approves, the application must load the paused reply from server-side storage, verify the approver, and construct a decision for every tool call in the reply. Then the application invokes:

```java
ToolExecutionResult result = toolCallingManager.executeToolCalls(
        promptWithOriginalConversationAndTools,
        serverStoredPausedReply,
        decisions);
```

This is an execution call. Allowed calls execute their callbacks; denied calls return a denial message to the model without running the callback. The result contains the conversation history with the paused reply and matching tool responses.

## 5. Persist the paused reply server-side and preserve its original content

A paused reply contains the tool name and arguments generated by the model. End users must never be allowed to edit those values and send them back for the application to execute.

Never accept `ChatResponse`, `AssistantMessage`, or tool call JSON from a client request body as input for resumption. If a client can alter the reply, they could change `transferMoney` to another tool, alter the amount, or forge a higher-privileged request.

Store at minimum:

- Server-generated `approvalId`.
- `sessionId` and the user/tenant owning the session.
- The original paused `ChatResponse`, including tool call IDs, names, and arguments.
- The tool definitions/callback set or contract version required on resume.
- The tool call keys awaiting decisions.
- Authorized approver, decision, timestamp, and processing status.
- A stable `operationId` for each side-effecting action.

On resume, reload the paused reply from server-side storage and verify it still belongs to the current session/user. `ToolCallingManager` executes the tool calls in the reply passed to it; authenticating and authorizing the approver is the application's responsibility. An allow decision also does not replace resource authorization checks inside the business service when the callback runs.

## 6. Every tool call in a reply needs a decision

If an assistant reply has multiple tool calls and at least one requires confirmation, the entire reply pauses before any call executes. On resume, decisions must be supplied for all calls in the reply, including calls not flagged as requiring confirmation by policy.

Suppose the model requests:

| Tool call | Decision |
|---|---|
| `getFlightStatus` | Allow |
| `bookFlight` | Allow after user approval |
| `sendEmail` | Deny |

```java
ToolCallDecisions decisions = ToolCallDecisions.of(
        ToolCallDecision.allow("call_status"),
        ToolCallDecision.allow("call_booking"),
        ToolCallDecision.deny("call_email", "The user did not consent to sending the email."));
```

Keys are typically tool call IDs. For providers without IDs or with duplicate IDs, Spring AI uses positional keys `#0`, `#1`, ... as decision keys. Obtain keys via `ToolCallDecisions.toolCallKeys(assistantMessage)` and resume with the original paused reply, preserving the initial order of tool calls.

Do not send an allow decision only for the tool requiring confirmation while omitting the remaining calls. `ToolCallingManager` checks for one decision per tool call in the reply and rejects decisions that do not belong to the reply.

The deny message is returned to the model as a tool result. Spring AI does not sanitize this message automatically; the application must strip sensitive data, malicious content, or internal details before passing it to `ToolCallDecision.deny(key, message)`.

## 7. The same resume decision can run a tool twice

Tool Call Confirmation keeps the loop stateless in Spring AI. The framework returns the paused reply to the application and awaits a resume request. It does not automatically persist executed state or lock out decision replay.

If the application calls `executeToolCalls(prompt, reply, decisions)` twice with the same paused reply and decisions, allowed tools can execute twice. That is not history replay; it is invoking the execution path twice.

Scenarios that can cause duplicate execution:

- The user clicks the “Approve” button twice.
- The browser resends a POST due to timeout or retry.
- An API gateway retries a request after the backend ran the tool and lost the response.
- Two instances process the same `approvalId` concurrently.
- A worker re-processes a queue message after a consumer fails to ack.
- The process called an external service successfully but crashed before saving completion state.

Do not rely on disabling a UI button or an in-memory JVM `boolean` flag. You need durable state in the database and an atomic update so only one worker acquires the right to execute an approval.

## 8. Distinguishing conversation history from an operation ledger

History and an operation ledger serve different purposes:

| Data | Question answered | Usable to prevent duplicate execution? |
|---|---|---|
| Conversation history | What did the user and model exchange? What results did tools return in the chat? | Insufficient |
| Session event log | Which messages and runtime events were appended to the session? | Can assist audit/state, but still needs operation identity and atomic claim |
| Approval record | Who approved which paused reply, and when? | Prevents resuming the same approval twice if updated atomically |
| Operation ledger | Which business action started/finished under which operation ID? | Yes, serves as the application-level idempotency checkpoint |
| Provider idempotency key | Has the external service already processed this command? | Yes, if the provider supports and retains the key per contract |

A `ToolResponseMessage` containing `{"status":"SENT"}` proves the model received a result. It does not replace durable transaction state in the invoicing service. Conversely, the operation ledger can know an invoice was sent even if the tool response was never saved to the session.

## 9. Use a stable operation ID for side-effecting actions

When the user approves an action, the server creates an `operationId` and stores it alongside the paused reply, tool call key, actor, resource, and payload hash. Every retry of the same action must reuse that operation ID.

Example state table:

```sql
CREATE TABLE tool_operation (
    operation_id       VARCHAR(64) PRIMARY KEY,
    approval_id        VARCHAR(64) NOT NULL,
    tool_call_key      VARCHAR(128) NOT NULL,
    tool_name          VARCHAR(128) NOT NULL,
    payload_hash       VARCHAR(128) NOT NULL,
    status             VARCHAR(32) NOT NULL,
    result_json        TEXT,
    created_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL,
    UNIQUE (approval_id, tool_call_key)
);
```

States may include:

```text
PENDING_APPROVAL
       |
       +---- deny ----> DENIED
       |
       +---- allow ---> APPROVED
                            |
                            +---- claim atomically ---> RUNNING
                                                          |
                                                          +--> SUCCEEDED
                                                          +--> FAILED_RETRYABLE
                                                          +--> UNKNOWN_OUTCOME
```

`operationId` is generated and persisted once. Do not generate a new ID whenever a client retries. `payloadHash` detects if an operation ID is reused with a different tool name or arguments; that case must be rejected.

## 10. Claiming approvals atomically

Before calling `ToolCallingManager`, the application service must claim the approval using a compare-and-set operation in the database. Only one request transitions from `APPROVED` to `RUNNING`.

SQL example:

```sql
UPDATE tool_approval
SET status = 'RUNNING',
    started_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE approval_id = :approvalId
  AND status = 'APPROVED'
  AND version = :expectedVersion;
```

If the updated row count is `1`, the current request claimed the approval. If it is `0`, another request claimed it or the approval is no longer in a runnable state. Read the current status:

- `SUCCEEDED`: return the saved result without running the callback.
- `RUNNING`: return an in-progress status or tell the client to check back later.
- `DENIED`/`CANCELLED`: do not run.
- `UNKNOWN_OUTCOME`: reconcile before deciding whether to retry.

Do not hold a database transaction open while calling a model or a long-running network service. Separate the durable claim step, execution, and result persistence. If the process crashes after claiming, recovery workers must inspect operation state and the target system before proceeding.

## 11. Idempotency must sit close to the business side effect

Claiming the approval prevents two requests from resuming the same approval simultaneously. It is not enough to handle a crash occurring after the external service executed the action but before the application persisted `SUCCEEDED`.

Example invoice-sending service:

```java
@Service
public class InvoiceApplicationService {

    private final ToolOperationRepository operations;
    private final InvoiceGateway invoiceGateway;

    public InvoiceApplicationService(
            ToolOperationRepository operations,
            InvoiceGateway invoiceGateway) {
        this.operations = operations;
        this.invoiceGateway = invoiceGateway;
    }

    public InvoiceResult sendOnce(
            String operationId,
            String invoiceId,
            String payloadHash) {

        ToolOperation operation = operations.require(operationId);
        operation.requireSamePayload(payloadHash);

        if (operation.isSucceeded()) {
            return operation.savedResult(InvoiceResult.class);
        }

        if (!operation.isClaimedByCurrentExecution()) {
            throw new OperationAlreadyRunningException(operationId);
        }

        InvoiceResult result = invoiceGateway.send(
                invoiceId,
                operationId); // Pass operationId as idempotency key if the gateway supports it.

        operations.markSucceeded(operationId, result);
        return result;
    }
}
```

`ToolOperationRepository`, `InvoiceGateway`, and the status methods in this example are application components. `InvoiceGateway.send(..., operationId)` must forward the operation ID in the idempotency header/field per the provider's contract. If the provider does not support idempotency, the application must use reconciliation or a reconcilable workflow; exactly-once cannot be claimed from a local database transaction alone.

If the side effect lives in the same database, business state and the operation ledger can be written in a single transaction. If the side effect lives in an external system, use a transactional outbox, provider idempotency keys, and state reconciliation to handle crashes between the two systems.

## 12. Binding an operation ID to a tool call without letting the model choose it

`operationId` is application metadata, not a parameter for the model to invent. Do not add an `operationId` field to the tool input schema and trust whatever value the model passes.

For a single action in a request, the application can pass the operation ID via trusted context or a callback wrapper created for that approval. For a reply containing multiple tool calls, each call needs its own operation ID, stored by `approvalId` and tool call key. When dispatching callbacks, the adapter/wrapper looks up the corresponding operation ID from server-side approval state.

Example of a tool reading the operation ID from application-populated `ToolContext`:

```java
@Component
public class InvoiceTools {

    private final InvoiceApplicationService invoiceService;

    public InvoiceTools(InvoiceApplicationService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @Tool(description = "Send an invoice approved by the user.")
    public InvoiceResult sendInvoice(
            @ToolParam(description = "Invoice ID") String invoiceId,
            ToolContext toolContext) {

        String operationId = requireTrustedString(toolContext, "operationId");
        String payloadHash = requireTrustedString(toolContext, "payloadHash");
        return invoiceService.sendOnce(operationId, invoiceId, payloadHash);
    }
}
```

This example assumes one operation ID was bound for the current callback/request. If a reply contains multiple actions to execute, do not share one `operationId` across all of them; bind a separate operation ID per call inside the dispatching adapter.

## 13. Resuming properly with ToolCallingManager

When the application retains the conversation, store the prompt/history and paused reply on the server. When the user approves:

1. Authenticate the approver and verify approval permission for the specific action.
2. Read the original paused reply from storage.
3. Verify the approval is still `APPROVED`, unexpired, and unclaimed.
4. Claim the approval atomically.
5. Build complete `ToolCallDecisions` for every call.
6. Call the same `ToolCallingManager` with the prompt carrying the right tool callbacks and the stored paused reply.
7. Save tool results and operation status.
8. Continue the conversation using `ToolExecutionResult.conversationHistory()`.

Illustrative orchestration example:

```java
public ResumeResult resumeApprovedAction(
        String approvalId,
        AuthenticatedUser actor) {

    StoredApproval approval = approvalStore.loadForActor(approvalId, actor.id());
    approval.requirePendingOrApproved();
    approval.requireSameSessionAndTenant(actor);

    ClaimResult claim = approvalStore.claimAtomically(approvalId, actor.id());
    if (!claim.acquired()) {
        return claim.toResumeResult(); // Already ran, currently running, or no longer valid.
    }

    Prompt prompt = approval.toPromptWithOriginalToolsAndHistory();
    ChatResponse pausedReply = approval.pausedReply();
    ToolCallDecisions decisions = approval.toDecisions();

    try {
        ToolExecutionResult result = toolCallingManager.executeToolCalls(
                prompt, pausedReply, decisions);
        approvalStore.complete(approvalId, result.conversationHistory());
        return ResumeResult.completed(result);
    }
    catch (RuntimeException ex) {
        approvalStore.recordFailureOrUnknownOutcome(approvalId, ex);
        throw ex;
    }
}
```

Types like `StoredApproval`, `ClaimResult`, and `ResumeResult` are application abstractions. This code illustrates where to place the claim and where to call the manager; claim/complete transitions must be durably persisted. If an exception occurs after the tool already caused a side effect, do not automatically reset the approval back to `APPROVED` to rerun it. Transition to `UNKNOWN_OUTCOME` and reconcile by operation ID.

## 14. Do not resume a pause already closed by a new user turn

A confirmation can be abandoned: instead of approving, the user sends a new question. Once the new turn has been accepted, the old pause is no longer a pending request eligible for resumption.

Spring AI Session Memory handles open tool calls from an earlier turn via `SessionTurnAdvisor`. On the next turn, the advisor writes a neutral tool result:

```text
No result was recorded for this tool call.
```

This message states exactly what the log knows. If the earlier round failed after the callback ran, the tool may already have caused a side effect even though no tool result was saved. The advisor does not rerun the tool. If the application wants to record that the user actively rejected the action, submit a deny decision through the confirmation flow before accepting the new message.

Once the new message has been accepted, do not resume the old pause. If resumed later, the tool result would become a second answer for the same tool call and the read guard could strip it from the prompt.

## 15. Session history is an append-only log, not an operation ledger

Spring AI 2.1 Session Memory stores conversations as an append-only log of `SessionEvent` entries. Events carry an ID, session ID, timestamp, type, and message or payload. Compaction creates boundary events to change the active view without editing or deleting older events.

```java
SessionEvent messageEvent = SessionEvent.builder()
        .sessionId(sessionId)
        .message(new UserMessage("Check status of invoice INV-2048"))
        .build();

sessionService.appendEvent(messageEvent);

List<Message> activeHistory = sessionService.getActiveMessages(sessionId);
List<SessionEvent> fullLog = sessionService.getEvents(sessionId, EventFilter.all());
```

An event can be appended idempotently if the same committed event ID is reused: Spring AI does not create duplicate events and does not bump the log version. This guarantees against duplicate event writes in the session repository. It does not mean calling `ToolCallback` again with the same event ID will avoid side effects.

Keep these cleanly separated:

- `SessionEvent.id`: identifies an event in history.
- `toolCall.id`: identifies a model request to invoke a tool.
- `approvalId`: identifies an approval request.
- `operationId`: identifies a business action to prevent duplicate execution.

These IDs can be cross-linked inside the operation ledger, yet they have distinct scopes and meanings. Never use an event ID in place of an operation ID.

## 16. SessionTurnAdvisor and read guard protect history validity

Session advisors help keep history valid when a tool loop pauses or fails:

- `SessionMemoryAdvisor` runs inside the tool loop, persisting tool calls and tool results per round.
- `SessionTurnAdvisor` runs outside the loop, persisting results when a loop terminates without another model round—such as `returnDirect` or exceeding the tool-call limit.
- If an older turn has a tool call without a result, `SessionTurnAdvisor` records `UNANSWERED_TOOL_RESULT` on the next turn.
- The read guard excludes assistant tool calls without complete following tool responses and excludes tool responses without a preceding call from the prompt.
- When writing a result for an open call, the advisor uses a version check so it does not append the result again if another writer already wrote it.

The read guard keeps prompts valid. It cannot verify whether a tool did or did not cause a side effect. When the log says “No result was recorded”, it only means no result event was written; it does not prove the callback never ran.

## 17. Serialize turns on the same session

Session Memory appends history in event order, yet the log does not track a “this turn is still running” state on its own. If a second request arrives on the same session while the first request's tool has not finished, the advisor can observe an open tool call and record an unanswered result. When the first callback later completes, its real result can become a second answer and get dropped from the prompt by the read guard.

For this reason, Spring AI recommends only one active call per session at a time. The application must serialize requests by session ID using a queue, distributed lock, or time-bounded session lease. Do not rely solely on `synchronized` within one JVM if the application runs across multiple instances.

```mermaid
sequenceDiagram
    participant A as Request A
    participant L as Session lock/queue
    participant S as Session + Tool loop
    participant B as Request B
    A->>L: Acquire session lease
    L-->>A: Granted
    A->>S: Start turn and tool call
    B->>L: Request same session
    L-->>B: Wait / queue
    S-->>A: Persist tool result and final reply
    A->>L: Release lease
    L-->>B: Granted
    B->>S: Replay complete history, start next turn
```

Leases need TTLs and fencing/versioning to handle process crashes. If a lease expires while an old callback is still running, the operation ledger and idempotency in the business service must still protect against duplicate side effects.

## 18. Notes when using legacy ChatMemory

In Spring AI 2.1, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are deprecated in favor of Session Memory; they are scheduled for removal in 3.0. In addition, legacy repositories such as `JdbcChatMemoryRepository` do not support tool-call messages: `AssistantMessage` with tool calls and `ToolResponseMessage` can be filtered out from history on save.

For applications using tool calling, verify whether the repository retains complete tool-call/result messages. Session JDBC stores the required message types and events. Regardless of which repository is chosen, history is only a context/audit source; action state still requires its own operation ledger.

## 19. Scenarios and right decisions

| Scenario | Right action | What to avoid |
|---|---|---|
| User reopens an old conversation | Replay active history and continue with the model | Re-running every callback that appeared in history |
| Process crashes after tool ran but before saving result | Reconcile operation/provider by operation ID; record verified result | Calling the tool again merely because history lacks `ToolResponseMessage` |
| Tool call awaiting confirmation | Load server-side paused reply, verify approver, claim approval, then resume | Accepting paused reply from client or calling manager twice |
| Client retries approve button | Return saved status/result from approval/operation ledger | Generating a new operation ID and re-sending the side effect |
| Model is called again and emits a similar new tool call | Service checks idempotency key per business action | Comparing only the model-generated tool call ID |
| User sends a new message while old pause is unapproved | Close old pause using deny/unanswered policy per application rules | Resuming the old pause after the new turn was accepted |
| History is missing half of a tool pair | Fix persistence/filtering or let read guard drop invalid pairs | Sending a prompt containing an assistant tool call without a result |
| Two concurrent requests on the same session | Serialize turns per session | Letting messages and tool results interleave |

## 20. Testing replay and execution independently

Tests must prove that replaying history never executes callbacks, while resume/retry properly controls side effects.

| Test case | Scenario | Expected outcome |
|---|---|---|
| Replay completed turn | Load user, assistant tool call, tool result, and final answer; call model with history | Old callback is never invoked again |
| Replay incomplete pair | History has assistant tool call without tool result | Read guard/validation prevents sending invalid history |
| Resume approved pause | Server stores paused reply; valid approver allows | Callback runs for the exact stored tool call |
| Duplicate resume | Submit the same approval request twice | Only one request claims; subsequent one gets saved status/result |
| Concurrent resume | Two instances claim the approval simultaneously | Only a single claimant executes |
| Crash after side effect | Provider finishes but app has not persisted result | Reconciliation/provider idempotency returns the same result without a second side effect |
| Regenerate model response | Replay history and model emits a new tool call with the same business intent | Operation ledger blocks duplicate business effect |
| Deny decision | User rejects the tool call | Callback does not run; tool result reflects denial |
| New turn closes pause | New message arrives before resume | Old pause cannot be resumed |
| Event append retry | Re-append the same `SessionEvent` ID | No duplicate event created; no impact on operation execution |
| Same session concurrent turns | Two requests target the same session | Application queue/lease runs each turn sequentially |

Simple test example for a callback counter:

```java
@Test
void replayingHistoryDoesNotExecuteThePreviousToolAgain() {
    List<Message> completedHistory = List.of(
            new UserMessage("Send invoice INV-2048"),
            assistantMessageWithToolCall("call_81", "sendInvoice"),
            toolResponse("call_81", "{\"status\":\"SENT\"}"),
            new AssistantMessage("The invoice has been sent."));

    chatModel.call(new Prompt(completedHistory));

    verify(invoiceTool, never()).sendInvoice(anyString(), any());
}
```

This is a sketch test: `assistantMessageWithToolCall(...)` and `toolResponse(...)` construct valid messages matching the application's API/provider. Integration tests should use a mock model to verify no callback is dispatched solely because old messages appear in the prompt.

## 21. Checklist against unintended action re-execution

- Distinguish history replay, model response regeneration, confirmation resumption, and business action retries.
- Paused replies are stored server-side, never accepted from the client.
- Approvers are authenticated and authorized for the specific resource/action.
- Every tool call has a server-managed approval key and operation ID.
- Resumption is claimed atomically using durable state.
- Data-writing callbacks check idempotency right inside the business service.
- Payload hashes prevent reusing an operation ID for different arguments.
- Provider idempotency keys or reconciliation handle crashes after side effects.
- Tool results are recorded only after determining the execution outcome.
- Never auto-retry an operation in `UNKNOWN_OUTCOME` state.
- History always preserves valid assistant tool calls and tool responses per protocol.
- Understand `SessionTurnAdvisor`/read guard as history protection, not an exactly-once guarantee.
- Requests on the same session are serialized at the application/distributed level.
- Test that replay does not run callbacks, plus duplicate resume, concurrent resume, and crash windows.
- Audit logs separate approval, tool execution, and message persistence.

## 22. References

- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): session append-only event log, active view, session service, and idempotent event append.
- [Spring AI 2.1 — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): message events, turn boundaries, event IDs, append semantics, and optimistic concurrency.
- [Spring AI 2.1 — ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionMemoryAdvisor`, `SessionTurnAdvisor`, read guard, unanswered tool results, and the single-call-per-session limit.
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): paused replies, allow/deny decisions, resuming via `ToolCallingManager`, and the non-idempotent replay warning.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): application ownership of tool execution and the tool-calling loop.
- [Spring AI — Chat Memory and migration to Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): deprecation status of the `ChatMemory` API and migration table to Session Memory.

Replay history so the model understands what has already happened. Resume or retry only when the application has a pending execution action, a verified decision, and a durable operation ID. Conversation history holds context; the operation ledger holds the truth about business side effects. Separating these two responsibilities lets an application recover conversations after failures without accidentally sending emails, placing orders, or updating data a second time.
