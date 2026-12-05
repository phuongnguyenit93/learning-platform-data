# Customizing Continuation Conditions with ToolExecutionEligibilityChecker

In Spring AI 2.x, `ToolCallingAdvisor` drives the tool-calling loop: sending requests to the model, receiving responses, executing eligible tool calls, adding results back to the conversation, and calling the model again. By default, the loop continues whenever the response contains tool calls. When you need to check additional model metadata or provider-specific rules, you can customize this condition using `ToolExecutionEligibilityChecker`. Interface signatures in this article target Spring AI 2.1.0; if your project uses 2.0.x, verify the exact API for your minor version before implementing.

The checker is a small extension point that directly governs execution flow. Returning `true` lets the advisor process tool calls in the response and continue the loop. Returning `false` stops the loop at that response. Therefore, the condition must be designed clearly: it should accurately identify responses containing tool calls while adding only criteria that the provider truly guarantees.

## After This Lesson, You Will Be Able To

- Identify where `ToolExecutionEligibilityChecker` sits in `ToolCallingAdvisor`'s loop.
- Describe the default condition and how the checker decides whether to continue the tool-calling loop.
- Customize the checker using a lambda, builder, or Spring bean.
- Combine `hasToolCalls()` with finish reason or provider-specific metadata.
- Understand the impact when the checker rejects a response that still contains tool calls.
- Distinguish continuation conditions from authorization, operation confirmation, and loop limits.
- Test the checker and handle API differences when upgrading from Spring AI 1.x.

## Where Does the Checker Sit in the Loop?

In Spring AI 2.x, `ChatClient` uses `ToolCallingAdvisor` to manage the tool-calling loop. The advisor is auto-registered in `DefaultChatClient` when a request includes tools, unless the application disables auto-registration or already provides a suitable `ToolAdvisor`.

A basic round unfolds as follows:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant A as ToolCallingAdvisor
    participant M as Model
    participant E as ToolExecutionEligibilityChecker
    participant T as ToolCallingManager
    participant S as Business Service

    U->>C: Question and tool list
    C->>A: Start loop
    A->>M: Prompt + ToolDefinition
    M-->>A: ChatResponse
    A->>E: isToolCallResponse(response)
    alt Checker returns true
        E-->>A: true
        A->>T: Execute tool calls
        T->>S: Invoke callback and service
        S-->>T: Result
        T-->>A: ToolExecutionResult
        A->>M: Conversation history + tool result
        M-->>A: Next ChatResponse
        A->>E: Check new response
    else Checker returns false
        E-->>A: false
        A-->>C: End loop
    end
    A-->>C: Final request result
    C-->>U: Answer
~~~

The checker is called after the model returns a `ChatResponse`. It decides whether that response triggers the next tool execution. If tools run, `ToolCallingManager` locates the callbacks, passes arguments and `ToolContext` to them, collects results, and the advisor calls the model again.

The checker does not execute callbacks itself. Nor does it create or alter `ToolDefinition` instances. Determining which tools are offered to the model and resolving the corresponding callbacks remain the responsibility of other Spring AI components.

## Default Condition

In Spring AI 2.1.0, `ToolExecutionEligibilityChecker` is a functional interface in the package:

~~~java
import org.springframework.ai.model.tool.ToolExecutionEligibilityChecker;
~~~

Interface signature:

~~~java
import org.springframework.ai.chat.model.ChatResponse;

@FunctionalInterface
public interface ToolExecutionEligibilityChecker {

    boolean isToolCallResponse(@Nullable ChatResponse chatResponse);
}
~~~

The default checker allows the loop to continue when the response is non-null and has tool calls:

~~~java
response -> response != null && response.hasToolCalls()
~~~

This condition can be summarized as:

| Model response | Default result | Behavior |
|---|---:|---|
| `null` | `false` | No response to process |
| No tool calls | `false` | Ends the tool-calling loop |
| One tool call | `true` | Allows executing the tool call |
| Multiple tool calls | `true` | Allows processing the tool calls in the response |

The default condition fits most applications because models typically emit tool calls as the signal asking the application to run an action or fetch data. However, some providers expose distinct metadata or finish reasons. When you need extra confirmation that the model actually ended its turn in a tool-calling state, add that criterion to the checker.

## Customizing with a Lambda

The simplest example declares a checker and passes it into `ToolCallingAdvisor`'s builder:

~~~java
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.model.tool.ToolExecutionEligibilityChecker;

ToolExecutionEligibilityChecker checker = response ->
        response != null && response.hasToolCalls();

ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
        .toolExecutionEligibilityChecker(checker)
        .build();
~~~

The snippet above matches the default checker's behavior. It is useful when you want explicit configuration or plan to extend the condition further.

To also check the finish reason, you can write:

~~~java
ToolExecutionEligibilityChecker strictChecker = response ->
        response != null
                && response.hasToolCalls()
                && "tool_calls".equals(response.getMetadata().getFinishReason());

ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
        .toolExecutionEligibilityChecker(strictChecker)
        .build();
~~~

This condition requires all three simultaneously:

1. The response is non-null.
2. The response contains at least one tool call.
3. The finish reason metadata equals `tool_calls`.

The string `tool_calls` in the example illustrates how a provider may report turn termination. Not all providers use the same string. Before adopting this, inspect the actual metadata values returned by your model/provider. If the provider exposes a more stable enum or finish reason category, prefer that over brittle string comparisons.

### Why Is hasToolCalls() Still Required?

The finish reason indicates how the model stopped its turn, but a finish reason alone does not prove the response contains valid tool calls. Combining it with `hasToolCalls()` ensures the checker continues only when the response genuinely carries tool invocation requests.

For example, the following condition is overly broad:

~~~java
ToolExecutionEligibilityChecker unsafeChecker = response ->
        response != null
                && "tool_calls".equals(response.getMetadata().getFinishReason());
~~~

If a provider returns a finish reason inconsistent with the response payload, this condition could let the advisor proceed even with zero tool calls. Keep the `hasToolCalls()` check as the baseline, then layer metadata checks on top.

## Attaching the Checker to ToolCallingAdvisor

There are two common configuration patterns: constructing the advisor explicitly or exposing the checker as a Spring bean for auto-configuration to pick up.

### Explicit Advisor Configuration

When you need to construct the advisor yourself, pass the checker to `ToolCallingAdvisor.Builder`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.model.tool.ToolExecutionEligibilityChecker;

@Configuration(proxyBeanMethods = false)
public class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(ChatModel chatModel) {
        ToolExecutionEligibilityChecker checker = response ->
                response != null
                        && response.hasToolCalls()
                        && "tool_calls".equals(
                                response.getMetadata().getFinishReason()
                        );

        ToolCallingAdvisor toolCallingAdvisor = ToolCallingAdvisor.builder()
                .toolExecutionEligibilityChecker(checker)
                .build();

        return ChatClient.builder(chatModel)
                .defaultAdvisors(toolCallingAdvisor)
                .build();
    }
}
~~~

`ToolCallingAdvisor` is a `ToolAdvisor`, so `DefaultChatClient` recognizes that the advisor is already in the chain and does not auto-add a second tool advisor. Spring AI requires at most one advisor responsible for the tool-calling lifecycle in a chain.

When configuring the advisor manually, do not also add another `ToolCallingAdvisor` to the same chain. If your application uses another custom advisor to drive the tool lifecycle, that advisor must also adhere to the `ToolAdvisor` mechanism.

### Providing the Checker as a Spring Bean

With Spring Boot, you can declare `ToolExecutionEligibilityChecker` as a bean. The auto-configured `ToolCallingAdvisor` builder will pick up this checker:

~~~java
@Configuration(proxyBeanMethods = false)
public class ToolEligibilityConfiguration {

    @Bean
    ToolExecutionEligibilityChecker toolExecutionEligibilityChecker() {
        return response ->
                response != null
                        && response.hasToolCalls()
                        && "tool_calls".equals(
                                response.getMetadata().getFinishReason()
                        );
    }
}
~~~

This fits when you want a shared eligibility policy for the auto-configured `ChatClient`. If your application builds `ToolCallingAdvisor` or its builder manually, pass the checker directly to avoid depending on unused auto-configuration.

Register only one checker bean if you want a single application-wide default policy. If multiple modules declare checker beans, resolve bean selection explicitly using configuration or qualifiers according to your application's wiring conventions.

## What Happens When the Checker Returns False?

The checker is not merely a metadata filter. Its return value decides whether the advisor continues the tool-calling loop for the current response.

Suppose the model returns:

~~~json
{
  "tool_calls": [
    {
      "name": "getOrderStatus",
      "arguments": {
        "orderId": "DH-1024"
      }
    }
  ],
  "finish_reason": "stop"
}
~~~

With a checker requiring the finish reason to be `tool_calls`, the result will be `false`. The advisor stops the loop and the tool call in that response is not handed off to the loop's normal execution step. The application must not assume the order was looked up or that the model produced a final answer.

This behavior is intentional when a provider returns metadata incompatible with your policy. However, if the condition is too strict or compares against the wrong provider string, the application may halt before a valid tool call. Users may then receive an incomplete response or no useful text answer, depending on the model response and how the application handles results.

Therefore:

- Inspect logs/metadata whenever the checker rejects a response containing tool calls.
- Never apply provider A's finish reason value verbatim to provider B.
- Provide an appropriate message or fallback if a response stops without a final answer.
- Test both cases where the checker returns `true` and `false`.

## Which Policies Belong in the Checker?

The checker fits best for conditions derivable directly from `ChatResponse`, such as:

| Policy | Suitable for the checker? | Notes |
|---|---|---|
| Response must have tool calls | Yes | This is the default behavior |
| Finish reason must indicate tool calls | Yes | Inspects provider metadata |
| Do not continue on empty response | Yes | Checks null and response structure |
| Ignore tool calls from an abnormal finish state | Yes | Depends on provider metadata |
| Allow only users in tenant X | No | Checker does not receive principal or request context |
| Require user confirmation before writing data | No | Use Tool Call Confirmation or an approval workflow |
| Cap at N iterations per request | Not directly | Checker does not receive iteration count or request context |
| Check record access permissions | No | Enforce inside the callback or business service |

The checker receives `ChatResponse`; it does not directly receive `ChatClientRequest`, `ToolContext`, user identity, or an iteration counter. Hence, never rely on it as the sole enforcement point for permissions or request-scoped policies.
The checker returns a single boolean for the entire response. If a response contains multiple tool calls, the checker does not selectively pick individual calls; when accepted, the call list is passed to `ToolCallingManager` to process per the manager's policies.

### The Checker Does Not Replace Authorization

A checker returning `true` only means the response is eligible for the tool-calling loop to continue. It does not prove the user is authorized to run the tool or access the resource.

For instance, the model requests `getCustomerInfo` with `customerId=C-1024`. The checker may accept the response because it contains a valid tool call. Still, the callback must extract tenant/user from a trusted context and require the service to verify authorization before querying.

Never move permission checks into the checker and omit them from the service. Callbacks may be invoked from other paths, and security policies must be enforced where business execution occurs.

### The Checker Is Not an Operation Confirmation Mechanism

If a tool performs side effects like issuing refunds, deleting data, or submitting transactions, `true` from the checker does not imply user consent. The checker has no UI to prompt the user and holds no approval state.

In Spring AI 2.1.0, Tool Call Confirmation enables `ToolCallingManager` to pause before executing tools requiring confirmation, return the awaiting calls to the application, and resume once the user allows or denies them. Use that mechanism for approvals; the checker only handles response-based continuation eligibility.

## Loop Limits and Per-Request State

A single request may involve multiple model calls and tool-call iterations. The checker can prevent a response from triggering the next round, yet the interface itself receives only a `ChatResponse`. It does not receive the current iteration count or request budget.

Do not place mutable counters inside a singleton checker like this:

~~~java
@Component
public class CountingChecker implements ToolExecutionEligibilityChecker {

    private int iteration;

    @Override
    public boolean isToolCallResponse(ChatResponse response) {
        iteration++;
        return response != null && response.hasToolCalls() && iteration < 5;
    }
}
~~~

A singleton bean can be shared across concurrent requests. Request A's counter will interfere with request B, causing premature stops or runaway continuation. If you need per-request iteration limits, choose one of these approaches:

- Use an application-controlled loop with a local counter per request.
- Build a custom advisor whose state is initialized and scoped to the request lifecycle.
- Use `ToolCallingAdvisor` hooks to observe each iteration and manage per-request state without sharing mutable state across requests.
- Enforce limits in the orchestration/service layer for business budgets such as model call counts, latency, or cost.

A checker can be a stateless lambda inspecting response metadata. That design is simpler, easier to test, and safer under concurrent traffic.

## Interaction with ToolCallingAdvisor and Conversation History

When the checker permits continuation, `ToolCallingAdvisor` forwards tool calls to `ToolCallingManager`, appends tool results to history, and sends that history to the model on the next iteration. By default, the advisor manages conversation history internally inside the loop.

If the checker returns `false`, no new tool results are added from the rejected response. Consequently, the application must recognize that the response is not equivalent to a completed tool-calling round.

The checker does not alter advisor ordering either. If other advisors need to observe each iteration, place them at the right order in the chain or use `ToolCallingAdvisor` hooks. If you prefer managing all history and execution manually, call `ChatModel` directly and orchestrate with `ToolCallingManager`; the application then owns the loop's continuation condition.

## API Differences Between Spring AI 1.x and 2.x

Extension names and locations changed when Spring AI moved the tool-calling loop out of individual `ChatModel` implementations into `ToolCallingAdvisor`.

| Version | API | Where applied | Status |
|---|---|---|---|
| Spring AI 1.x | `ToolExecutionEligibilityPredicate` | ChatModel internal tool execution | Legacy API |
| Spring AI 2.0 | `ToolExecutionEligibilityChecker` | `ToolCallingAdvisor.Builder` | New API |
| Spring AI 2.1 | `ToolExecutionEligibilityChecker` | `ToolCallingAdvisor.Builder` | Used for advisor-controlled loops |

In 1.x, the predicate accepted both `ChatOptions` and `ChatResponse`, typically checking `internalToolExecutionEnabled` alongside whether the response had tool calls. Spring AI 2.0 deprecated `ToolExecutionEligibilityPredicate` and removed the `internalToolExecutionEnabled` flag; Spring AI 2.1 removed `ToolExecutionEligibilityPredicate` and `DefaultToolExecutionEligibilityPredicate`.

Instead, use `ToolExecutionEligibilityChecker` on `ToolCallingAdvisor`. The new checker depends solely on `ChatResponse`, so policies that previously depended on `ChatOptions` should move to the appropriate advisor or orchestration layer.

Do not confuse `ToolExecutionEligibilityChecker` with the legacy `ToolExecutionEligibilityPredicate`. Although their goals are similar, their signatures and integration points differ.

## Testing the Checker

Tests should focus on the exact conditions the checker is responsible for. There is no need to call a real model to test a simple lambda.

Core test cases:

- Response is null: returns `false`.
- Response has no tool calls: returns `false`.
- Response has tool calls and matching finish reason: returns `true`.
- Response has tool calls but mismatched finish reason: returns `false`.
- Metadata lacks finish reason: behaves per chosen policy, typically `false` under strict checks.

Mockito test example (exact metadata getter names may vary by response/provider type and version):

~~~java
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.model.ChatResponse;

@Test
void shouldRejectResponseWithoutToolCalls() {
    ChatResponse response = mock(ChatResponse.class);
    when(response.hasToolCalls()).thenReturn(false);

    assertThat(checker.isToolCallResponse(response)).isFalse();
}

@Test
void shouldAcceptToolCallWithExpectedFinishReason() {
    ChatResponse response = mock(ChatResponse.class);
    ChatResponseMetadata metadata = mock(ChatResponseMetadata.class);

    when(response.hasToolCalls()).thenReturn(true);
    when(response.getMetadata()).thenReturn(metadata);
    when(metadata.getFinishReason()).thenReturn("tool_calls");

    assertThat(checker.isToolCallResponse(response)).isTrue();
}
~~~

For strict checkers, add tests for mismatched finish reasons and null metadata if the API allows it. If the interface marks the response nullable, test the null case directly:

~~~java
assertThat(checker.isToolCallResponse(null)).isFalse();
~~~

Beyond unit tests, write integration tests with a fake model or `ChatModel` stub to verify the actual loop:

1. The model returns a response with tool calls and valid metadata.
2. The checker permits continuation.
3. Tools execute the expected number of times.
4. Tool results are added to history.
5. The model receives the next turn and returns a final answer.
6. With invalid metadata, the checker stops and callbacks are not executed.

If your application supports multiple providers, run dedicated metadata tests per provider. A checker built for OpenAI's finish reason may reject valid responses from another provider that uses a different value.

## Common Pitfalls

- **Omitting hasToolCalls():** checking only finish reason can send responses without tool calls into the execution path.
- **Hardcoding one finish reason for all providers:** providers use different values or metadata structures. Verify real responses.
- **Confusing the checker with authorization:** the checker only decides whether a response triggers the next iteration; services must still check permissions.
- **Using the checker to request user confirmation:** the checker cannot interact with users. Use Tool Call Confirmation or a dedicated workflow.
- **Keeping a counter in a singleton checker to cap iterations:** concurrent requests share state. Use per-request state or an application-driven loop.
- **Assuming checker false means the tool call failed safely:** callbacks were not executed by that loop, but the response may still contain unexecuted tool calls. Handle the stopped state appropriately.
- **Using the legacy Predicate API in Spring AI 2.x:** migrate to the checker attached to `ToolCallingAdvisor`.
- **Adding multiple ToolCallingAdvisors to one chain:** Spring AI expects one advisor managing the tool lifecycle. Attach the checker to the existing advisor rather than adding a second advisor.

## Checklist Before Customizing Continuation Conditions

- [ ] Confirmed the Spring AI version and corresponding checker API.
- [ ] Checker always handles null and checks `hasToolCalls()`.
- [ ] Finish reason or additional metadata verified against the active provider.
- [ ] Checker attached to the proper `ToolCallingAdvisor.Builder` or registered as a bean.
- [ ] No duplicate tool advisors created in the same advisor chain.
- [ ] Checker is not used for authorization or operation confirmation.
- [ ] No per-request counters stored in a singleton checker.
- [ ] Tests cover valid responses, responses without tool calls, and mismatched finish reasons.
- [ ] Integration tests verify callbacks execute only when the checker accepts.
- [ ] Suitable fallback exists when the loop halts on a response containing tool calls.

## Design Takeaways

`ToolExecutionEligibilityChecker` is the extension point that decides whether a `ChatResponse` triggers the next tool-calling iteration. By default, it accepts any non-null response containing tool calls. When needed, you can add checks on finish reasons or provider metadata via `ToolCallingAdvisor.Builder` or a Spring bean.

Keep `hasToolCalls()` as the foundational check, verify metadata against each provider, and keep the checker stateless. The checker governs only loop continuation; authorization remains in callbacks/services, confirmation belongs in the approval workflow, and per-request budgets belong in an orchestration layer with per-request state.

## References

- [Spring AI 2.1.0 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 Upgrade Notes — ToolExecutionEligibilityChecker](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI 2.1.0 Reference — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
