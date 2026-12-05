# Avoiding Double Execution When Combining Manual Loops with Advisors

A tool call should have only one component responsible for its execution. In Spring AI 2.x, `ChatClient` auto-registers `ToolCallingAdvisor` to orchestrate the tool-calling loop. If the application also runs its own loop via `ToolCallingManager`, or adds another advisor that executes tools, the same request can be processed twice.

This is especially dangerous for tools with side effects such as sending notifications, placing orders, issuing refunds, updating records, or cancelling transactions. A duplicate invocation can create two transactions or send two external messages. The solution is to assign a clear single loop owner per request: either let `ToolCallingAdvisor` orchestrate automatically, or disable auto-registration and orchestrate manually. When extending advisors, distinguish observing advisors from advisors that own the tool call lifecycle.

In the `SPRING_AI_TOOL_CALLING` module, the application is responsible for executing callbacks and guarding business side effects. Advisors and `ToolCallingManager` are orchestration components; they do not provide exactly-once guarantees for business operations. For write tools, service-level idempotency is still required.

## 1. Core Rule: One Loop, One Owner

Within a single request, choose one of the following models:

| Model | Loop Owner | Who Calls `ToolCallingManager`? |
|---|---|---|
| Automatic `ChatClient` | `ToolCallingAdvisor` | Advisor calls it internally |
| Manual `ChatClient` | Application/orchestrator | Application code calls it once per response with tool calls |
| `ChatClient` with custom tool advisor | Custom advisor implementing `ToolAdvisor` | Custom advisor calls the manager |
| Direct `ChatModel` in Spring AI 2.x | Application/orchestrator | Application code calls the manager |

Never let two components jointly own the lifecycle of a tool call. Specifically, never allow `ToolCallingAdvisor` to run callbacks automatically and then pass the already-processed `ChatResponse` to another manual loop to execute again.

```mermaid
flowchart TD
    A[Model returns ChatResponse] --> B{Who owns the tool loop?}
    B -->|Automatic ChatClient| C[ToolCallingAdvisor]
    B -->|Manual ChatClient| D[Opt out of auto advisor]
    B -->|Direct ChatModel| E[No advisor loop]
    C --> F[ToolCallingManager executes once]
    D --> G[Application calls ToolCallingManager once]
    E --> G
    F --> H[Tool result / next round]
    G --> H
    H --> I[Current owner decides next model call]
```

Both automatic loops and manual loops are valid. Bugs occur when both process the same response or when both are registered in the same advisor chain without a clear boundary.

## 2. Why Can Double Execution Happen?

Spring AI 2.1 auto-registers `ToolCallingAdvisor` in `DefaultChatClient` unless auto-registration is disabled or the advisor chain already contains a `ToolAdvisor`. Auto-registration still occurs whether tools are added statically, per request, or injected dynamically at runtime by another advisor.

Several configurations commonly cause confusion:

1. **Auto advisor + manual manager:** a custom advisor/hook captures an intermediate response containing tool calls after an execution path already handled it, then passes that same response to `ToolCallingManager` a second time. In a normal ChatClient request, the advisor usually returns a final result without tool calls; the bug arises when the application reuses an intermediate response or manually re-runs the same tool calls.
2. **Auto advisor + second manual advisor:** the application adds `ToolCallingAdvisor` or a custom advisor containing tool execution logic while leaving auto-registration active.
3. **Custom advisor calling manager without marking ownership:** the advisor executes tools but does not implement the `ToolAdvisor` marker; `DefaultChatClient` may also add the default `ToolCallingAdvisor`.
4. **Manual loop missing opt-out on every turn:** the first request disables auto-registration, but a subsequent request omits that configuration. From that turn onward, the default advisor takes over the loop again.
5. **Retry/replay after timeout:** the callback already completed its business side effect, but the response was lost; the application resends the same request and the service runs it a second time.

Common mistake in a custom flow retaining the same response:

```java
ChatResponse rawResponse = responseCapturedByCustomHook;

ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, rawResponse);

// Bug: re-executing the same tool calls from the same response.
ToolExecutionResult duplicate =
        toolCallingManager.executeToolCalls(prompt, rawResponse);
```

This example assumes `rawResponse` is an intermediate response already processed by an execution path. On the normal automatic path, `ToolCallingAdvisor` has already continued until a final answer or a stopping condition. Callers should consume `ChatClient`'s final result rather than pulling an intermediate response out of a hook/custom advisor to re-execute tool calls already handled by the prior execution path. If the response still holds tool calls because it is awaiting confirmation, resume the proper confirmation flow rather than invoking callbacks directly.

## 3. Automatic ChatClient: Let ToolCallingAdvisor Own the Entire Loop

This is the simplest option for standard conversational applications:

```java
String answer = chatClient.prompt()
        .user("Send the receipt to the customer for order ORD-2048")
        .tools(invoiceTools)
        .call()
        .content();
```

In Spring AI 2.1's default configuration:

- `DefaultChatClient` auto-registers a `ToolCallingAdvisor` if the advisor chain does not yet have a `ToolAdvisor`.
- The advisor sends tool definitions to the model, receives tool calls, calls `ToolCallingManager`, and feeds tool responses back to the model.
- The advisor loops until the model emits no more tool calls or a stop condition such as `returnDirect`/confirmation applies.
- The application receives the final response via `.content()` or `chatClientResponse()`.

When using this path, do not invoke `ToolCallingManager` manually on the same response. If you need a custom manager, resolver, or exception processor, supply a customized `ToolCallingAdvisor.Builder<?>` to auto-configuration or replace the default advisor via your version's extension point.

Do not add a manual `ToolCallingAdvisor` simply thinking `ChatClient` needs to be told to enable its tool loop. In Spring AI 2.x, auto-registration already handles that.

## 4. Manual ChatClient: Must Disable Auto-Registration on Every Request

If the application needs to inspect every turn itself—for example, to record progress, check conditions between turns, or wait on an external workflow—disable automatic `ToolCallingAdvisor` on the request:

```java
ChatClientResponse response = chatClient.prompt()
        .user(question)
        .options(chatOptions)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();
```

When auto-registration is disabled, tool definitions are still sent to the model, but tool calls in the response are not executed automatically. Application code becomes the loop owner and must:

1. Check `response.chatResponse().hasToolCalls()`.
2. Call `ToolCallingManager.executeToolCalls(...)` exactly once for that response.
3. Use `ToolExecutionResult.conversationHistory()` as history for the next turn.
4. Send the next request with `AdvisorParams.toolCallingAdvisorAutoRegister(false)` again.
5. Stop when the model returns a final answer or when `result.returnDirect()` is `true`.

**Keep opt-out enabled on every request in the loop.** If you disable it only on the first request, a subsequent request can fall back into auto mode and shift orchestration ownership between application code and the advisor mid-turn.

## 5. Correct Manual Loop Example with ChatClient

The example below uses the same tool options for the initial call and all subsequent turns. It preserves message history, disables auto advisor on every turn, and calls the manager only once per response containing tool calls.

```java
public ManualToolResult runManually(String systemText, String question) {
    ToolCallback[] tools = ToolCallbacks.from(invoiceTools);
    ChatOptions chatOptions = ToolCallingChatOptions.builder()
            .toolCallbacks(tools)
            .build();

    List<Message> initialMessages = List.of(
            new SystemMessage(systemText),
            new UserMessage(question));

    Prompt prompt = new Prompt(initialMessages, chatOptions);

    ChatClientResponse response = chatClient.prompt()
            .messages(initialMessages)
            .options(chatOptions)
            .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
            .call()
            .chatClientResponse();

    int round = 0;
    int maxRounds = 8;

    while (response.chatResponse() != null
            && response.chatResponse().hasToolCalls()) {

        if (++round > maxRounds) {
            throw new IllegalStateException("Exceeded tool calling limit.");
        }

        ToolExecutionResult result = toolCallingManager.executeToolCalls(
                prompt, response.chatResponse());

        if (result.returnDirect()) {
            return new ManualToolResult(
                    null, result.conversationHistory(), true);
        }

        prompt = new Prompt(result.conversationHistory(), chatOptions);

        response = chatClient.prompt()
                .messages(result.conversationHistory())
                .options(chatOptions)
                .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                .call()
                .chatClientResponse();
    }

    String answer = response.chatResponse() == null
            ? null
            : response.chatResponse().getResult().getOutput().getText();

    return new ManualToolResult(answer, List.of(), false);
}

public record ManualToolResult(
        String answer,
        List<Message> directToolHistory,
        boolean direct) {
}
```

`chatClient`, `toolCallingManager`, and `invoiceTools` are Spring-injected; imports are omitted. The application must map `directToolHistory` to tool outputs per its own result contract. Do not call the model again when `direct=true`.

If the prompt includes a system message, memory, or other context, ensure the `Prompt` passed to the manager and the message list sent through ChatClient describe the exact same conversation turn. Never build a trimmed history that makes the manager process a response against a prompt different from the one that produced it.

## 6. Scoping Opt-Out Properly

There are two ways to disable auto-registration:

```java
// Per request — suitable when only one use case orchestrates manually.
.advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
```

```yaml
# Global — applies to all requests on the auto-configured ChatClient.
spring:
  ai:
    chat:
      client:
        tool-calling:
          enabled: false
```

Prefer per-request opt-out when most of the application still uses the automatic loop. Global configuration is appropriate only when every use case has its own orchestrator or a deliberately registered custom tool advisor.

Do not confuse this property with disabling tool definitions. When auto-registration is disabled, tool definitions can still be sent to the model; only automatic execution of tool responses is turned off. The caller must handle any returned tool calls itself.

## 7. Custom Advisors: Distinguishing Observing Advisors from Executing Advisors

Not every advisor participating alongside tool calling should call `ToolCallingManager` itself.

**Observing advisors** only log per-round requests/responses, emit progress events, or record metrics. They do not own the tool lifecycle and must never invoke the manager. You can place an observing advisor inside `ToolCallingAdvisor` using an order higher than `ToolCallingAdvisor.DEFAULT_ORDER`:

```java
public class ToolCallObservingAdvisor implements CallAdvisor, StreamAdvisor {

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {
        ChatClientResponse response = chain.nextCall(request);
        auditService.record(response);
        return response;
    }

    // adviseStream(...) can observe each chunk similarly.
}
```

This advisor only observes; `ToolCallingAdvisor` remains the sole owner of the execution loop. Never call `ToolCallingManager` inside `adviseCall` or `adviseStream` of an observing advisor.

**Tool-lifecycle-owning advisors** actually replace default orchestration. In Spring AI 2.1, custom advisors of this type must implement the `ToolAdvisor` marker:

```java
public final class CustomToolLoopAdvisor
        implements CallAdvisor, StreamAdvisor, ToolAdvisor {

    // Custom implementation owns detecting tool calls,
    // calling manager, updating history, and deciding the next round.
}
```

`ToolAdvisor` informs `DefaultChatClient` that the chain already contains a component owning the tool lifecycle. Auto-registration will no longer add the default `ToolCallingAdvisor`. If a custom advisor only observes without executing, do not implement this marker; let the default advisor continue managing the loop.

The snippet above is a type declaration skeleton; a real class must implement all `CallAdvisor` and `StreamAdvisor` methods along with loop logic and history handling.

## 8. The Single-ToolAdvisor Rule in Spring AI 2.1

In Spring AI 2.1, `ToolCallingAdvisor` implements `ToolAdvisor`, and `DefaultChatClient` enforces an invariant: each advisor chain has at most one tool advisor.

- If the chain has no `ToolAdvisor`, ChatClient adds the default `ToolCallingAdvisor`.
- If the chain already has an advisor implementing `ToolAdvisor`, ChatClient skips auto-registration and uses that advisor.
- If two custom advisors both implementing `ToolAdvisor` are registered, chain creation fails fast.

This invariant helps prevent stacking two tool-calling advisors. It does not catch every manual call to `ToolCallingManager` inside an application service. Therefore, application code must still adhere to the single-owner rule per response.

For example, in Spring AI 2.1, if you want a custom-configured `ToolCallingAdvisor`, register it once:

```java
ToolCallingAdvisor toolAdvisor = ToolCallingAdvisor.builder()
        .toolCallingManager(customToolCallingManager)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(toolAdvisor)
        .build();
```

Because the advisor already implements `ToolAdvisor`, ChatClient does not add a second default advisor. You do not need to both add this advisor and call `AdvisorParams.toolCallingAdvisorAutoRegister(false)` just to prevent duplicates; the marker expresses ownership. If you want to orchestrate manually outside advisors, opt out and omit any tool advisor on that request.

## 9. Version Differences: Spring AI 2.0 vs. 2.1

Auto-registration behavior evolved across 2.x releases:

| Version | Behavior to Note |
|---|---|
| Spring AI 1.x | `ChatModel` had an internal tool execution loop; orchestration differed from 2.x's advisor architecture |
| Spring AI 2.0 | `ChatClient` began auto-registering `ToolCallingAdvisor`; older code that added the advisor manually could accidentally end up with two advisors in the chain |
| Spring AI 2.1 | Added `ToolAdvisor` marker and single-tool-advisor invariant; lifecycle-owning custom advisors must implement the marker to suppress auto-registration |

Upgrade notes point out that code which manually added `ToolCallingAdvisor` before auto-registration was introduced may encounter duplicate advisors. The migration path is to remove manual registration and rely on auto-registration, or opt out and register a single custom advisor. Starting in 2.1, the `ToolAdvisor` marker clarifies ownership and catches conflicts earlier.

Do not blindly apply 2.1 examples to older 2.0.x releases. Verify your project's exact patch version, advisor chain, and auto-configuration.

## 10. Direct ChatModel Has No Automatic ToolCallingAdvisor

In Spring AI 2.x, `ChatModel.call(prompt)` and `ChatModel.stream(prompt)` return raw model responses, including tool calls. They do not run callbacks automatically and have no `ChatClient` advisor chain.

Consequently, when calling `ChatModel` directly:

- Pass tool definitions via `ToolCallingChatOptions`.
- Check `ChatResponse.hasToolCalls()`.
- Call `ToolCallingManager.executeToolCalls(...)` once.
- Use `conversationHistory()` to call the model again.
- Stop when no tool calls remain or `returnDirect()` is true.

`AdvisorParams.toolCallingAdvisorAutoRegister(false)` is not needed on the direct `ChatModel` path because there is no `DefaultChatClient` auto-registering advisors. However, if your application wraps `ChatModel` inside a custom advisor/orchestrator, still ensure only one component executes callbacks.

## 11. Do Not Confuse Double Advisors with Business Retries or Replays

Even when an advisor chain contains only one tool advisor, business side effects can still repeat due to:

- HTTP clients retrying requests after a timeout.
- Queues or workflow engines redelivering the same job.
- Users resubmitting requests when they do not see an immediate response.
- The model re-requesting a tool after receiving an ambiguous result.
- The application resuming a conversation from an older checkpoint and re-running tool calls.
- Two concurrent requests asking for the same action.

`ToolCallingManager` orchestrates callback invocation; do not treat it as an idempotency store or exactly-once business guarantee. Calling `executeToolCalls(...)` again on the same tool call can run the callback again. `ToolCall` IDs are useful for matching tool responses to assistant messages, but should not be the sole guard against duplicate transactions across separate model generations.

For write tools, generate an idempotency key in the application/service layer bound to an identified business action. For instance, when a user confirms sending an invoice, the server creates an `operationId`; all retries of that action reuse that ID. Persist processing state with a unique constraint or idempotency table and return the stored result if the action already finished.

```java
@Transactional
public InvoiceSendResult sendInvoiceOnce(
        String operationId, String orderId, String actorId) {

    Optional<InvoiceOperation> existing =
            operationRepository.findByOperationId(operationId);
    if (existing.isPresent()) {
        return existing.get().toResult();
    }

    authorizationService.requireCanSendInvoice(actorId, orderId);

    InvoiceOperation operation =
            operationRepository.save(InvoiceOperation.started(operationId, orderId));

    InvoiceSendResult result = invoiceService.send(orderId);
    operation.complete(result);
    return result;
}
```

This illustrative code must be deployed with a unique constraint on `operationId` and proper handling of concurrent contention. When sending invoices via an external service, a database transaction cannot roll back an already dispatched call; use a transactional outbox or provider-supported idempotency key to stay retry-safe.

Never take `operationId` directly from model-generated arguments. The server should bind the ID to a validated request, confirmation session, or business command. The model supplies only business parameters such as `orderId`; the application owns action identity and execution authority.

## 12. Handling Confirmation Without Running Tools Before Approval

For sensitive operations, use Spring AI's Tool Call Confirmation mechanism instead of running the tool first and asking for confirmation afterward. When the manager signals that confirmation is needed, the tool-calling loop pauses; tool calls in the assistant reply have not run yet.

The application must:

1. Receive the response containing pending tool calls.
2. Present normalized action details and parameters to an authorized approver.
3. Record allow/deny decisions tied to actor, resource, parameters, and expiration.
4. Submit decisions via `ToolCallingManager` using your version's confirmation API.
5. Continue the conversation with the processed tool results.

Never let `ToolCallingAdvisor` run a tool without confirmation while also feeding the same response to a manual executor to run again. Nor should you invoke callbacks directly after a user clicks approve if the manager owns the resume execution step. Let the same manager/execution path apply the decisions.

Confirmation and idempotency solve two different problems: confirmation verifies an authorized human consents to the action; idempotency prevents the same action from being applied repeatedly on retry or replay.

## 13. Testing to Detect Duplicate Execution

Do not assert only on the final answer. Count how many times callbacks are invoked and how many times business side effects occur.

| Test Case | Setup | Expectation |
|---|---|---|
| Auto mode | ChatClient with tools, no opt-out | Advisor runs callback; application does not call manager again |
| Manual mode | Opt-out on initial and every subsequent request | Manager runs each tool call exactly once; advisor does not auto-run |
| Missing opt-out | Omit opt-out on a subsequent request | Test catches orchestration ownership shifting to the default advisor |
| Explicit advisor | Add custom `ToolCallingAdvisor` in 2.1 | Auto-registration is suppressed by `ToolAdvisor`; only one advisor owns the loop |
| Custom owner | Custom loop advisor implementing `ToolAdvisor` | No second default advisor is added |
| Observer advisor | Advisor only records metrics, ordered inside the loop | Observer runs on each iteration; never executes callbacks |
| Duplicate response | Intentionally call manager twice with the same response | Test proves callbacks can run twice; business idempotency blocks duplicate effect |
| Retry after timeout | Service completed but caller missed response | Retry returns stored result without applying side effect a second time |
| Parallel requests | Two concurrent requests share the same operation ID | Unique constraint/idempotency protects a single business effect |
| returnDirect | Tool returns directly | Manual loop stops without further model calls |
| Confirmation | Tool requires approval | Callback does not run before an allow decision |

Example using a counter to assert single callback execution:

```java
AtomicInteger executions = new AtomicInteger();

@Tool(description = "Send a test notification.")
public String sendTestNotification(String message) {
    executions.incrementAndGet();
    return "sent";
}

// After running one ChatClient request with a mock model returning exactly one tool call:
assertThat(executions).hasValue(1);
```

In integration tests, have the mocked model return a deterministic sequence: first request a tool call, next return the final answer. Verify model call count, manager invocation count, and service side-effect count. Test auto mode and manual mode separately; never mix both mechanisms in the same request just to test.

## 14. Observing Loop Ownership in Logs and Traces

When investigating incidents, you need to know which mode a request ran under. Record metadata such as:

- `toolLoopMode`: `advisor`, `manual`, or `custom-advisor`.
- `advisorType` and number of `ToolAdvisor` instances in the chain.
- `conversationId` or correlation ID.
- `toolName`, tool call ID, operation ID, and contract version.
- Model round count, callback count, and success/failure outcome.
- Idempotency outcome: `started`, `replayed`, `completed`, or `rejected`.

Never log raw arguments or results containing personal data, tokens, payment details, or secrets. When the same operation ID appears multiple times, distinguish a callback executed twice by two loop owners from transport-level request retries/replays.

## 15. Common Mistakes

| Configuration | Consequence | Fix |
|---|---|---|
| ChatClient auto mode plus manual manager call on same tool call | Callback may run twice | Use only the advisor's final result |
| Manual loop missing opt-out on later turns | Auto advisor takes over mid-loop | Keep `AdvisorParams.toolCallingAdvisorAutoRegister(false)` on every request |
| Custom advisor calling manager without implementing `ToolAdvisor` | Default auto advisor may still be added | Implement the marker in 2.1 or opt out explicitly |
| Adding explicit ToolCallingAdvisor without checking version | Advisors may stack on versions lacking the invariant | Use default auto-registration or configure exactly one advisor |
| Two custom ToolAdvisors in the same chain | Chain fails fast in 2.1 | Keep only one tool lifecycle owner |
| Observer advisor calling manager | Duplicates loop-owning advisor | Observer only records; order it inside the loop |
| Using ChatModel directly while expecting framework auto-execution | Tool calls are returned without running callbacks | Orchestrate manually via ToolCallingManager |
| Assuming manager guarantees exactly-once | Retries/replays can repeat side effects | Enforce idempotency in business services |
| Using tool call ID as sole deduplication key | Model may emit new IDs on another generation | Use server-managed operation IDs |

## 16. Pre-Release Checklist

- Every request clearly designates `advisor`, `manual`, or `custom-advisor` as the loop owner.
- Auto mode never calls `ToolCallingManager` manually on the same response.
- Manual ChatClient mode disables auto-registration on the first and every subsequent request.
- Lifecycle-owning custom advisors implement `ToolAdvisor` on Spring AI 2.1.
- Observing-only advisors never call the manager and are ordered properly inside the tool loop.
- No chain has two tool lifecycle owners.
- `returnDirect` and confirmation halt/resume the loop properly.
- Callbacks enforce authorization in services rather than relying on tool visibility.
- Write tools carry operation IDs/idempotency and handle post-timeout retries.
- Integration tests verify callbacks and business effects occur only once in normal operation.
- Replay/concurrency tests prove idempotency.
- Logs/traces distinguish duplicate advisor execution from request retries/replays.

## 17. References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): auto tool loop, manual execution, `AdvisorParams.toolCallingAdvisorAutoRegister(false)`, and `ToolAdvisor` marker.
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): single-`ToolAdvisor` invariant, advisor order, custom advisors, and opt-out.
- [Spring AI 2.1 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): manual loop when calling `ChatModel` directly.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): auto-registration changes and migrating from manual advisor registration.
- [Spring AI — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): pausing the tool-calling loop to await a user decision.

Prevent double execution by establishing a single loop owner per request. Use automatic `ToolCallingAdvisor` for standard flows; disable auto-registration on every turn when the application orchestrates manually; or implement `ToolAdvisor` properly when a custom advisor owns the lifecycle. Finally, guard write operations with idempotency because even a single loop can be invoked again by retries or replays.
