# Recursive Loops, Wrong Advisor Order, or Mixed Conversation History

A RAG request can end up calling the model multiple times, retrieving documents repeatedly, or injecting history from another conversation into the prompt. Common symptoms include repeated responses, continuous tool calls, unexpected multiple retrieval passes, answers echoing old content, two users seeing the same context, or a stack overflow error when an advisor re-invokes the very `ChatClient` currently executing it.

In Spring AI, distinguish three mechanisms:

- **Advisor chain** is the sequence of advisors processing the request before it reaches the model and processing the response on the return path.
- **Recursive advisor** can re-run the downstream portion of the chain multiple times. `ToolCallingAdvisor` uses this mechanism to execute the tool loop.
- **Session memory** stores conversation events and builds the active view for each model invocation. Session ID and advisor ordering determine which history enters the prompt.

Most bugs in this area stem from confusing the boundaries between a single `ChatClient` call, a tool loop, and a conversation turn. This lesson uses the Session Memory and Advisor APIs of Spring AI 2.1.0 as a baseline; if your project uses a different version, verify APIs and defaults against your exact running release.

## 1. Recognizing Symptoms

| Symptom | Common Cause | Verification Signal |
|---|---|---|
| One question triggers unexpected multiple model calls | Advisor calls `ChatClient` again or recursive loop lacks a stop condition | Stack trace repeats the same advisor; model call count grows rapidly |
| Tool is called again despite already having a result | Model keeps requesting the tool, tool result fails to advance progress, or tool loop lacks a limit | Same tool name/arguments appear across multiple rounds |
| Retrieval runs on every tool round | RAG advisor sits inside `ToolCallingAdvisor` | Single request triggers multiple similarity searches |
| History is missing from the prompt | Session ID not passed, memory advisor absent from chain, or request creates a fresh ID | Active view is empty or belongs to a different session |
| Two conversations get mixed | Shared session ID, default conversation ID, or trusting client-supplied ID without verification | Messages from another principal appear in the same session |
| User message or tool result is duplicated | Using Session Memory while also appending history manually or registering two memory advisors | Single message appears multiple times in the active view |
| Model sees tool call without tool result | Advisor/filter drops part of the tool interaction | Prompt has assistant tool call without matching tool response |
| Concurrent requests on same session interleave messages | Two `ChatClient` calls run concurrently on the same session | Event ordering no longer matches user turns |
| Logging advisor reports wrong duration while streaming | Running logic immediately after `nextStream()` when the `Flux` is constructed | Logs "completed" before the stream finishes |

Do not jump to concluding an infinite recursion merely because one request makes multiple model calls. A tool loop, structured-output validation retry, or properly bounded recursive advisor can legitimately execute multiple rounds. Identify which advisor loops, how many times it runs, and what condition terminates it.

## 2. The Advisor Chain Operates Like a Stack

Spring AI orders advisors via `getOrder()`. **Lower numeric values run first** as the request heads toward the model. The response unwinds back through the chain, so the advisor that ran first processes the response last.

Example chain with three advisors A, B, and C:

```text
Request
  |
  v
A.before
  |
  v
B.before
  |
  v
C.before
  |
  v
Chat Model
  |
  v
C.after
  |
  v
B.after
  |
  v
A.after
  |
  v
Response
```

Consequently, "the advisor executed first" can mean its request handling runs first while its response handling runs last. If one advisor needs to read data added by another advisor, clearly verify whether that data is populated on the request path or the response path.

Rules for reading a chain:

- Lower order values have higher precedence and wrap advisors with higher order values.
- The first advisor receives the request first and receives the response last.
- If two advisors share the exact same order, do not rely on deterministic ordering between them.
- Both `defaultAdvisors(...)` and per-request advisors join the chain; never infer execution order solely from builder call order.
- Advisors can modify requests, short-circuit requests, or invoke downstream advisors; not all advisors are passive observation middleware.

## 3. Recursive Advisors Create Loop Boundaries

A recursive advisor can execute the downstream portion of the chain multiple times. `CallAdvisorChain.copy(this)` creates a sub-chain starting from the advisors after the current recursive advisor. Advisors standing before it do not re-run on every iteration.

For instance, if the order is A → Loop → B → C → Model:

```text
First pass:
A -> Loop -> B -> C -> Model

Next pass initiated by Loop:
          Loop -> B -> C -> Model

Subsequent pass:
          Loop -> B -> C -> Model
```

Advisor A runs only once for the request. B and C run on every iteration of `Loop`. This is intentional behavior, yet if B performs retrieval, writes audits, or calls external services, those costs and side effects repeat as well.

`ToolCallingAdvisor` is a built-in recursive advisor. It sends the request to the model, executes tool calls if the response contains them, appends results to the current turn's history, and re-invokes the downstream chain until the eligibility check indicates no more tool calls remain. `StructuredOutputValidationAdvisor` can also repeat requests when output fails schema validation.

## 4. Distinguishing Legitimate Tool Loops from Unintended Recursive Calls

A legitimate tool loop typically follows this pattern:

1. The model receives the question and decides to call a tool.
2. `ToolCallingManager` locates and executes the `ToolCallback`.
3. The tool result is appended to the current turn's history.
4. The model receives the tool result and decides whether to call another tool or answer.
5. The loop stops when the response contains no tool calls, a tool specifies `returnDirect`, or execution limits trigger.

An unintended loop looks different:

- An advisor calls `chatClient.prompt().call()` inside `adviseCall()`. The new request traverses the entire advisor chain again, including the calling advisor itself.
- A custom advisor calls `chain.nextCall()` multiple times without an explicit retry condition.
- A tool consistently returns instructions prompting the model to call that same tool again.
- A tool execution eligibility checker always returns `true` even when no tool calls remain in the response.
- An advisor writes a message into history, reads back its own message, and re-triggers itself.

### Anti-Pattern: Calling the Full `ChatClient` from Inside an Advisor

```java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    // Wrong: the new request passes back through ChatClient and this same advisor chain.
    return chatClient.prompt()
        .messages(request.prompt().getInstructions())
        .call()
        .chatClientResponse();
}
```

This snippet initiates a brand-new `ChatClient` call instead of continuing the active chain. If `chatClient` registers this same advisor, the advisor can call itself recursively until the stack overflows or the request exhausts resources.

### Fix When You Only Need to Forward the Request

```java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    // Pre-process request if needed.
    ChatClientResponse response = chain.nextCall(request);
    // Post-process response after the rest of the chain completes.
    return response;
}
```

`chain.nextCall(request)` continues from the next advisor in the current chain. It does not start a new `ChatClient` call.

## 5. When Retries Are Truly Needed, Bound the Loop

Some advisors need to re-invoke the downstream chain—for example, validating structured output and asking the model to fix errors. In that case, build a sub-chain with `chain.copy(this)`, enforce a maximum attempt count, and define clear stopping conditions.

```java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    CallAdvisorChain downstream = chain.copy(this);
    ChatClientResponse response = downstream.nextCall(request);

    int maxRetries = 2;
    for (int attempt = 0;
            attempt < maxRetries && needsCorrection(response);
            attempt++) {

        ChatClientRequest retryRequest =
            addValidationFeedback(request, response, attempt + 1);

        response = downstream.nextCall(retryRequest);
    }

    return response;
}
```

`needsCorrection(...)` and `addValidationFeedback(...)` are application logic. The snippet only illustrates recursive advisor structure. Each iteration must inspect the previous result to decide whether to retry; never replay the exact same request endlessly.

Safety rules:

- Enforce `maxRetries` or an equivalent budget cap.
- Stopping conditions must inspect actual outcomes, not just attempt counts.
- Each retry must meaningfully update the request, such as attaching validation errors.
- Avoid side effects like sending emails or writing records before knowing whether a request will retry.
- To write an audit record once per full call, place the advisor outside the recursive boundary or use idempotency keys.
- To observe individual iterations, place the advisor inside the recursive boundary.

## 6. Reading Default Ordering of Session Memory and `ToolCallingAdvisor` Properly

In Spring AI 2.1.0, `SessionAdvisors` creates two advisors positioned differently around the tool loop:

| Advisor | Default Order | Position | Role |
|---|---:|---|---|
| `SessionTurnAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 200` | Outside tool loop | Manages one `ChatClient` turn, session, and compaction |
| `ToolCallingAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 300` | Recursive boundary | Loops model/tool calls until done |
| `SessionMemoryAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 1000` | Inside tool loop | Reads active view and persists each round's messages |

`Ordered.HIGHEST_PRECEDENCE` is `Integer.MIN_VALUE`; thus `+ 1000` is still a very large negative number. Do not mistake `+ 1000` for running before `+ 300` just by glancing at the offset. Compare full integer values.

`SessionAdvisors.builder(sessionService).build()` wires both advisors with default orders suited to the tool loop. If you instantiate advisors manually or alter orders, understand how behavior changes:

- `SessionTurnAdvisor` wraps the whole turn, enabling handling of the final loop outcome and compaction.
- `SessionMemoryAdvisor` executes inside every model round, persisting tool calls and tool results in sequence.
- Using only `SessionMemoryAdvisor` omits compaction managed by `SessionTurnAdvisor`.
- Using only `SessionTurnAdvisor` does not persist conversation messages.

Do not assign random orders or identical orders to these two advisors. When customizing, preserve the boundary between "once per turn" and "once per model round".

## 7. Placing Advisors Before or After the Tool Loop

An advisor's position dictates how many times it executes:

| Position | Execution Count | Best Suited For |
|---|---|---|
| Before recursive advisor | Once per `ChatClient` call | Shared setup, whole-call timing, generating correlation IDs |
| After recursive advisor | Once per loop iteration | Observing individual model rounds, processing tool results, adding per-round context |
| Outside entire `SessionTurn` | Wraps the whole turn and session logic | Request-level correlation/auditing |
| Inside `SessionMemory` | Runs per model round and sees memory-augmented request | Per-round prompt processing |

Example advisor observing each tool round:

```java
public final class ToolRoundObserver implements CallAdvisor {

    private final ToolRoundMetrics metrics;

    public ToolRoundObserver(ToolRoundMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public String getName() {
        return "tool-round-observer";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long startedAt = System.nanoTime();
        ChatClientResponse response = chain.nextCall(request);
        metrics.recordRound(System.nanoTime() - startedAt);
        return response;
    }
}
```

With `ToolCallingAdvisor` at order `HIGHEST_PRECEDENCE + 300`, an observer at `+ 400` sits inside the loop and runs once per round. To measure total call duration, place the observer at an order lower than `+ 300` and time around `chain.nextCall(...)`.

An advisor that sends a "request completed" notification must not sit inside the tool loop, or the notification could fire multiple times.

## 8. Diagnosing Repeated RAG Advisor Executions

`QuestionAnswerAdvisor` and `RetrievalAugmentationAdvisor` are also advisors in the same chain. If placed after `ToolCallingAdvisor`, they can run again after every tool round. This helps when tool results alter the question or demand fresh retrieval, but is wasteful if retrieval only needs to run once for the whole request.

Before changing order, answer two questions:

1. Does retrieval need to see tool results from the previous round?
2. Does retrieval need to re-run after every tool call?

If retrieval is needed every round, keep the advisor inside the loop and monitor search counts. If retrieval is needed only once, place the advisor before `ToolCallingAdvisor` using an order compatible with your Spring AI version.

Example configuring placement before the tool loop:

```java
var retrievalAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(documentRetriever)
    // Order must be lower than ToolCallingAdvisor.DEFAULT_ORDER.
    // Keep it after SessionTurnAdvisor if it needs to sit inside the full session turn.
    .order(ToolCallingAdvisor.DEFAULT_ORDER - 50)
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build(),
        retrievalAdvisor
    )
    .build();
```

This snippet illustrates ordering intent: the retrieval advisor sits between `SessionTurnAdvisor` (`+200`) and `ToolCallingAdvisor` (`+300`). Confirm that your RAG advisor builder supports `order(...)` in your exact project version; do not infer order from `defaultAdvisors(...)` argument order.

An important trade-off: `SessionMemoryAdvisor` sits inside the tool loop by default, so a retrieval advisor placed before the tool loop does not automatically see history injected by Session Memory into the prompt. If retrieval needs history, clarify the query before calling `ChatClient` using `SessionService`/`Query.history()` or design a bounded query transformation step. Do not move the entire memory advisor outside the loop just so retrieval sees history if the application still needs per-round tool interaction persistence.

## 9. Avoiding Two Concurrent History Management Mechanisms

A common cause of mixed or duplicated history is using Session Memory while also managing message history manually.

Do not simultaneously:

- Use `SessionAdvisors` to automatically read and write messages.
- Manually append the same user message/assistant response to the session after each call.
- Pass manual history into the prompt while Session Memory also injects the active view.
- Register both `MessageChatMemoryAdvisor` and `SessionMemoryAdvisor` for the same conversation.

Doing so can duplicate turns, double tool transcripts, or put two divergent system/history copies into the prompt.

In Spring AI 2.1.0, `MessageChatMemoryAdvisor` and the `ChatMemory` API were deprecated in favor of Session Memory. For new code, pick one clear history management mechanism. When migrating, do not run both mechanisms concurrently on the same session stream unless you have a concrete data migration plan and strict ownership boundaries.

## 10. Distinguishing `ToolCallingAdvisor` Internal History from Session Memory

`ToolCallingAdvisor` can maintain its own transcript of tool rounds within a turn. When Session Memory sits inside the loop, Session Memory also manages history across rounds. If both append the full transcript, the prompt can duplicate messages.

With auto-registered `ToolCallingAdvisor`, `DefaultChatClient` detects a `MemoryAdvisor` inside the loop and disables internal conversation history automatically so the memory advisor manages rounds. If instantiating `ToolCallingAdvisor` manually, you must configure `disableInternalConversationHistory()` when a memory advisor sits inside the loop.

Example:

```java
ToolCallingAdvisor toolLoop = ToolCallingAdvisor.builder()
    .disableInternalConversationHistory()
    .advisorOrder(Ordered.HIGHEST_PRECEDENCE + 300)
    .build();

SessionTurnAdvisor turnAdvisor =
    SessionTurnAdvisor.builder(sessionService).build();

SessionMemoryAdvisor memoryAdvisor =
    SessionMemoryAdvisor.builder(sessionService).build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(turnAdvisor, toolLoop, memoryAdvisor)
    .build();
```

This is a manual configuration illustrating responsibilities. When instantiating `ToolCallingAdvisor` manually, ensure `SessionTurnAdvisor`, the tool loop, and the memory advisor have aligned orders, and configure tool manager and compaction per your application. For typical applications, prefer `SessionAdvisors.builder(...)` to avoid wiring errors.

## 11. Mixed History Across Conversations

Session Memory requires a session ID on every request. Spring AI does not fall back to a shared default session when an ID is missing; omitting a session ID throws an error. This is deliberate because a shared session would mix history across multiple users.

Common mistakes:

| Mistake | Consequence | Fix |
|---|---|---|
| Hardcoding one session ID for all requests | All users write into one history | Generate a dedicated session per conversation |
| Using user ID as session ID for all chats | Different topics from the same user get mixed | Create dedicated conversation/session IDs; store owner mapping |
| Generating a fresh UUID on every request | Every turn starts with empty history | Persist and reuse the conversation's session ID |
| Trusting client-sent session ID without checking owner | Another user can read/write someone else's session | Resolve session from a server-side conversation registry |
| Forgetting to call `SessionAdvisors.session(sessionId)` | Memory advisor has no session to read/write | Pass session ID on every call |
| Using `InMemorySessionRepository` across multiple production instances | Each instance keeps separate history and loses data on restart | Use JDBC or a shared repository |

Generate session IDs server-side when opening a conversation. Store `conversationId -> owner/principal -> sessionId` mappings in a controlled data store. On every request, authenticate the principal, verify conversation ownership, and look up the internal session ID. Never treat a client-supplied value as authorization proof.

Example:

```java
String sessionId = conversationRepository
    .requireOwnedSessionId(authenticatedPrincipal, conversationId);

String answer = chatClient.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
```

`requireOwnedSessionId(...)` is application logic. It must reject nonexistent conversations or conversations not owned by the current principal. `SessionAdvisors.session(...)` only passes the session ID into advisor context; it does not replace application authorization.

## 12. Never Running Two Concurrent Calls on the Same Session

The session event log records turns sequentially. Spring AI Session Memory requires at most one `ChatClient` call per session at a time. If two requests on the same session run concurrently, their messages can interleave. With an active tool call awaiting results, the second request can cause the session to treat an unfinished tool call as an abandoned turn.

A failure scenario:

```text
Request A: User "Find the root cause of the 503 error"
Request A: Assistant requests calling tool getDeploymentStatus

Request B: User "What about rollback?"
Request B: SessionTurnAdvisor sees Request A's tool call has no result yet

Request A: Actual tool result arrives late
```

History may end up with tool calls/results no longer matching expected order. Therefore, serialize requests by session ID:

- Use a keyed lock or queue keyed by session ID.
- Allow only one active call executing per session.
- Different sessions can still run in parallel.
- Set timeouts and handle full queues to prevent holding requests indefinitely.
- If a request is canceled, record turn status and resolve pending tool calls per policy before accepting the next turn.

Do not use a global `synchronized` lock across all sessions unnecessarily; that degrades throughput across independent users.

## 13. Keeping Tool Calls and Tool Results Paired

Tool calls are part of conversation history. If the prompt contains an assistant message requesting a tool call without its matching tool result, the model may repeat the call or reason over an unfinished action.

Session Memory persists both tool calls and tool results to preserve the tool loop. `EventFilter` also guards against placing a tool call into the prompt when its counterpart is missing. Therefore:

- Do not manually strip tool results merely because they are not user/assistant text.
- Do not serialize session history through a DTO keeping only `UserMessage` and `AssistantMessage` if the application uses tool calling.
- Do not manually add tool results a second time if the advisor already persisted them.
- With `returnDirect` or a tool loop ending without another model round, `SessionTurnAdvisor` handles persisting the final tool result.
- When a request aborts mid-turn, check whether the session has an unresolved tool call before accepting the next request.

If persisting history to an external store, preserve all message/event types and ordering. Never flatten tool calls into prose and treat that as equivalent history.

## 14. Using Per-Request State, Not Mutable Fields on Singleton Advisors

A single advisor instance can serve many concurrent requests. Storing `currentSessionId`, `currentRequestId`, `lastResponse`, or `iteration` in mutable fields on an advisor allows request A to overwrite request B's state.

Faulty design example:

```java
public final class DebugAdvisor implements CallAdvisor {

    private String currentSessionId;
    private int iteration;

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {
        currentSessionId = readSessionId(request);
        iteration++;
        return chain.nextCall(request);
    }
}
```

This is shared mutable state across calls. Behavior can vary depending on which request ran first or which thread wrote last.

Keep advisors stateless. Per-request data belongs in the advisor context of `ChatClientRequest`/`ChatClientResponse`; context flows through the chain and updates via `updateContext(...)`. For state spanning recursive iterations, use the session/event store or call-scoped context following its proper lifecycle. For state spanning multiple requests, use a repository/cache keyed by session/principal with concurrency controls.

Never use `ThreadLocal` as a substitute for request context in reactive or streaming flows; execution can switch threads during stream processing.

## 15. Configuring Loop and Tool Execution Limits

Tool loops require limits on call count, time, and cost. If the model keeps requesting tools or a tool returns data that never lets the model finish, one request can burn large amounts of tokens and time.

Safeguards:

- Configure an appropriate tool-call limit in `ToolCallingManager`/your version's tool-calling mechanism.
- Set per-tool and overall request timeouts.
- Cap retries on output-validation advisors.
- Use an appropriate `ToolExecutionEligibilityChecker` if your provider uses special finish reasons; by default `ToolCallingAdvisor` continues while responses contain tool calls.
- Return a clear error when limits are exceeded; never pretend the model finished the task.
- Record model round count, tool call count, token usage, and elapsed time.
- For tools with side effects, use idempotency keys and confirm actions per policy.

Never configure a checker that always returns `true`. The checker must end the loop when responses carry no tool calls or when state forbids continuing. When customizing the checker, test responses with tool calls, normal final responses, null responses, and unexpected provider finish reasons.

## 16. Distinguishing Blocking and Streaming Advisors

For `CallAdvisor`, `chain.nextCall(request)` returns the response after the downstream chain completes. For `StreamAdvisor`, `chain.nextStream(request)` returns a `Flux`; code immediately following that call runs when the stream is created, not when the entire stream completes.

Faulty example:

```java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    Flux<ChatClientResponse> response = chain.nextStream(request);
    audit.markCompleted(); // Wrong: stream may not have completed yet.
    return response;
}
```

Proper approach:

```java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    return chain.nextStream(request)
        .doOnNext(this::observeChunk)
        .doOnComplete(() -> audit.markCompleted())
        .doOnError(audit::markFailed);
}
```

If you need to aggregate the full response to measure usage or write audits, use `ChatClientMessageAggregator` or handle terminal signals properly. Never block the stream just to await the response when the application uses reactive execution.

## 17. Step-by-Step Diagnostic Workflow

When encountering loops or mixed history, proceed in order:

1. **Reproduce with a test session:** use a fixed query, simulated principal, and simple tool.
2. **Count `ChatClient` calls and model rounds:** distinguish one call with multiple tool rounds from multiple independent calls.
3. **List the advisor chain:** print `getName()` and `getOrder()` of every configured advisor; mark the recursive boundary.
4. **Calculate expected invocations:** advisors before the loop run once; advisors after the loop run once per round.
5. **Audit custom advisors:** search for `chatClient.prompt()` calls inside advisors, unbounded `chain.nextCall()` loops, and mutable fields.
6. **Verify session IDs:** confirm every request carries the right session ID and accurate owner/principal mapping.
7. **Verify memory mechanisms:** confirm only one history mechanism writes to a given conversation.
8. **Inspect tool transcripts:** pair every tool call with its tool result and verify event ordering.
9. **Test concurrency:** send two concurrent requests on the same session and verify locking/queuing serializes them.
10. **Test streaming separately:** measure completion/error signals on stream termination, not at `Flux` creation time.

Test three additional setups: no tools, a tool called once, and a tool requested across multiple rounds by the model. These three setups separate advisor chain bugs from tool provider or model bugs.

## 18. Error Matrix and Remediation

| Observation | Likely Cause | Remediation |
|---|---|---|
| Stack trace repeats the same advisor | Advisor re-invokes `ChatClient` | Use `chain.nextCall()` or a bounded sub-chain |
| An advisor runs N times for one request | Advisor sits inside recursive boundary | Adjust order if it should run only once |
| RAG search repeats after every tool result | RAG advisor sits inside tool loop | Move retrieval outside loop if re-running is unnecessary |
| Tool call repeats with identical arguments | Tool output stalls model progress or loop limit missing | Inspect tool output, schema, checker, and tool-call limit |
| History is empty on every turn | Session ID changes or is missing | Resolve session ID from conversation registry |
| Another user's history appears | Shared session ID or missing owner check | Isolate sessions and verify principal ownership |
| Messages are duplicated | Both Session Memory and manual append write | Pick a single write path |
| Tool results are missing | Custom filter/repository drops tool events | Preserve full tool events and inspect serializer |
| History interleaves across two requests on same session | Concurrent calls | Serialize by session ID |
| Audit marks completed before stream finishes | Logic runs immediately after `nextStream()` | Use `doOnComplete`/`doFinally` |
| Tokens/latency spike abnormally | Retry, RAG, or tool loop repeating | Count rounds, enforce budgets, and monitor metrics |

## 19. Observing Advisors and Sessions Without Exposing Data

Spring AI provides observations for `ChatClient` and advisors. Use traces to identify which advisors consume time and their execution order. Record:

- Advisor names and orders.
- Pseudonymized request/trace IDs.
- Pseudonymized session IDs or correlation IDs that cannot be used to access sessions.
- Model round count, tool call count, and retrieval count.
- Per-advisor duration, total call duration, and tool execution time.
- Count of messages/events in the active view.
- Compaction outcomes and estimated tokens.
- Loop termination errors, tool timeouts, or limit breaches.

Do not log full prompts, completions, session history, or sensitive tool arguments in production. Prompt/completion logging is typically disabled by default because content may carry private data. If enabled for investigation, restrict environment, duration, access permissions, and masking policies.

Useful metrics:

| Metric | Purpose |
|---|---|
| `chat_client_calls_total` | Total `ChatClient` requests |
| `chat_model_rounds_per_call` | Model rounds per call |
| `tool_calls_per_round` | Tool calls per round |
| `advisor_invocations_total` | Advisor invocations by name/order |
| `rag_retrievals_per_call` | Retrievals per call |
| `session_active_events` | History events read |
| `session_duplicate_message_detected` | Sign of duplicated message writes |
| `session_concurrent_call_rejected` | Requests blocked/queued due to active session call |
| `tool_loop_limit_exceeded` | Tool loop limit breaches |
| `advisor_retry_exhausted` | Exhausted advisor retries |

Keep metric label cardinality low. Never attach raw queries, raw session IDs, principal IDs, or source text as labels.

## 20. Regression Testing Advisor Order

Create a fake advisor that records invocation counts. Place one advisor before the tool loop and one inside the loop. Use a fake model returning one tool call followed by a final answer.

Expected results:

| Advisor | Position | Expected Count |
|---|---|---:|
| Whole-call observer | Before `ToolCallingAdvisor` | 1 |
| Tool-round observer | After `ToolCallingAdvisor` | Model round count |
| `SessionTurnAdvisor` | Outside loop | 1 |
| `SessionMemoryAdvisor` | Inside loop | Every model round |

Tests must assert invocation counts, not just final answer text. Whenever changing advisor order, update expected invocation counts to catch advisors accidentally crossing the recursive boundary.

## 21. Testing Session Isolation and Unmixed History

Create two separate sessions:

```java
String sessionA = "test-session-a";
String sessionB = "test-session-b";

chatClient.prompt()
    .user("My project uses PostgreSQL.")
    .advisors(SessionAdvisors.session(sessionA))
    .call()
    .content();

chatClient.prompt()
    .user("My project uses MongoDB.")
    .advisors(SessionAdvisors.session(sessionB))
    .call()
    .content();
```

On the next turn, send a history-dependent question to each session. Verify session A contains only PostgreSQL context and session B contains only MongoDB context. Do not check only the final answer; inspect the active view or prompt fixture received by the model.

Add tests for:

- Missing session ID must be rejected, never defaulting to a shared session.
- Principal B cannot use a conversation ID owned by Principal A.
- Two requests on the same session are serialized.
- Requests on different sessions can run concurrently.
- User messages are not appended twice.
- Tool calls and tool results remain validly paired after reading history.
- New sessions start with an empty active view.

## 22. Versioning and Persistence

Session Memory 2.1 stores history as an append-only event log and builds an active view for the model. `SessionRepository` provides an in-memory implementation for tests and JDBC for production. `ChatClient` does not store conversation state itself; advisors read and write sessions via `SessionService`.

Notes:

- `InMemorySessionRepository` does not share data across instances and loses data on process restart; use only for tests/demos.
- For multi-instance production, use the JDBC repository or an appropriate shared repository.
- Do not run multiple schema/session adapter versions concurrently without verifying event compatibility.
- Compaction establishes a boundary for the active view without deleting the underlying log.
- When migrating from `ChatMemory` to Session Memory, re-verify session IDs, tool events, active views, and advisor ordering.

If only one instance sees proper history while another instance returns empty history, inspect the repository backend and datasource/namespace before modifying advisor order.

## 23. Pre-Closure Incident Checklist

- [ ] Advisor chain is listed by actual `getOrder()`.
- [ ] Recursive boundaries are explicitly identified.
- [ ] Advisors meant to run once sit before recursive advisors.
- [ ] Advisors meant to run per round sit after recursive advisors.
- [ ] Custom advisors never re-invoke `ChatClient` on the same chain unboundedly.
- [ ] Recursive retries have explicit caps and stopping conditions.
- [ ] Per-request state lives in advisor context/session store, never in mutable singleton fields.
- [ ] `SessionTurnAdvisor` and `SessionMemoryAdvisor` are configured for their proper roles.
- [ ] Only one conversation history writer runs per flow.
- [ ] Session IDs are server-generated and ownership is verified on every request.
- [ ] At most one `ChatClient` call executes per session at any time.
- [ ] Tool calls and tool results preserve pairing and ordering without being filtered apart.
- [ ] RAG advisors sit inside the tool loop only when per-round retrieval is genuinely needed.
- [ ] Streaming advisors handle completion/error on `Flux` terminal signals.
- [ ] Metrics confirm round counts and retrieval counts stay within expected budgets.
- [ ] Prompt/history logging never exposes sensitive data.

Recursive loops, wrong advisor ordering, and mixed conversation history are three related problems that require separate diagnosis. Locate the recursive boundary to see which advisors run once vs. repeatedly; inspect session IDs and history writers to keep conversations isolated; and verify concurrency and tool transcripts. When these boundaries are clear, a RAG pipeline becomes predictable, avoids redundant retrieval/model calls, and keeps each conversation's history independent.

## References

- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1.0 — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1.0 — ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/)
