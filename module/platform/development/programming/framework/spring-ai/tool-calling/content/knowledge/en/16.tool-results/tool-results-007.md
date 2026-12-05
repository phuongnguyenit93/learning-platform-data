# Coordinating returnDirect When a Response Requests Multiple Tools

In Spring AI, `returnDirect` determines whether a tool's result is returned straight to the application or sent back to the model for further reasoning. This attribute is configured per tool, yet when a model response requests multiple tools in the same round, Spring AI applies a **group-level** rule:

**Only when all tools called in that round have `returnDirect = true` are the results returned directly to the caller. If even one tool has `returnDirect = false`, all tool results from that round are sent back to the model.**

This behavior directly affects how you design tool groups. Marking a single tool as direct does not mean its individual result will bypass the model in every case; the final routing depends on the other tools the model requested in the same turn.

## 1. What does returnDirect mean?

By default, a tool's result is added to conversation history as a `ToolResponseMessage`. The model receives that result in the next request so it can explain, synthesize, or decide to invoke additional tools.

When a tool has `returnDirect = true`, the application intends to use the tool result as the final output. Spring AI skips the next model call and returns the tool result to the caller. This is useful when:

- The tool returns a complete document or dataset that needs no rewriting by the model.
- The result is already the final answer determined by a business service.
- You want to avoid an extra model turn solely to rephrase data.
- You want to terminate the reasoning loop immediately after an action or query completes.

`returnDirect` is metadata controlling result routing after a tool runs. It does not determine whether the model selects that tool, does not replace authorization, and does not prevent the callback from executing.

## 2. Rule when one response requests multiple tools

Suppose the model returns a response containing three tool calls:

- `getOrderSummary`: `returnDirect = true`.
- `getDeliveryStatus`: `returnDirect = false`.
- `getInvoice`: `returnDirect = true`.

Spring AI still executes the tool calls from the response. Afterward, `ToolCallingManager` evaluates the aggregate result. Because `getDeliveryStatus` does not enable direct return, `ToolExecutionResult.returnDirect()` is `false`. All tool results in that round are sent back to the model.

| Tool calls in the same round | Aggregate `returnDirect()` | Behavior |
| --- | --- | --- |
| Tool A: `true`; Tool B: `true` | `true` | Return tool results directly to caller without another model call |
| Tool A: `true`; Tool B: `false` | `false` | Send both A and B results back to the model |
| Tool A: `false`; Tool B: `true` | `false` | Send both A and B results back to the model |
| Tool A: `false`; Tool B: `false` | `false` | Send both A and B results back to the model |

The rule can be expressed as a logical AND:

~~~text
Round-level returnDirect = true
    if and only if every tool call in the round has returnDirect = true
~~~

There is no built-in mechanism to return Tool A directly to the caller while simultaneously sending Tool B back to the model in the same round. This is a `ToolExecutionResult`-level decision, not a per-callback return channel.

~~~mermaid
flowchart TD
    A[Model returns multiple tool calls] --> B[ToolCallingManager executes callbacks]
    B --> C[Read returnDirect of each tool]
    C --> D{All true?}
    D -->|Yes| E[Return tool results directly]
    E --> F[No further model call]
    D -->|No| G[Append all tool results to history]
    G --> H[Call model with updated history]
    H --> I[Model synthesizes or requests next round]
~~~

## 3. Declaring returnDirect with @Tool

With annotation-based declarations, set `returnDirect = true` on the method that should return directly:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderService orderService;
    private final DeliveryService deliveryService;

    public OrderTools(
            OrderService orderService,
            DeliveryService deliveryService) {
        this.orderService = orderService;
        this.deliveryService = deliveryService;
    }

    @Tool(
        name = "get_order_summary",
        description = "Retrieve a system-confirmed order summary. Use when order data should be returned directly.",
        returnDirect = true
    )
    public OrderSummary getOrderSummary(
            @ToolParam(description = "Order ID") String orderId) {
        return orderService.getSummary(orderId);
    }

    @Tool(
        name = "get_delivery_status",
        description = "Look up delivery status so the model can combine it with other information."
    )
    public DeliveryStatus getDeliveryStatus(
            @ToolParam(description = "Order ID") String orderId) {
        return deliveryService.getStatus(orderId);
    }
}
~~~

In this example:

- `get_order_summary` has `returnDirect = true`.
- `get_delivery_status` omits the attribute, so it defaults to `false`.

If the model calls only `get_order_summary`, the result is returned directly. If the model requests both methods in the same response, the aggregate result has `returnDirect = false`; both results are sent back to the model so it can combine order and delivery information.

`OrderService`, `DeliveryService`, `OrderSummary`, and `DeliveryStatus` are application-defined business components.

## 4. Declaring with ToolMetadata

When building `MethodToolCallback` or `FunctionToolCallback` programmatically, configure `returnDirect` via `ToolMetadata`:

~~~java
import org.springframework.ai.tool.metadata.ToolMetadata;

ToolMetadata directMetadata = ToolMetadata.builder()
    .returnDirect(true)
    .build();
~~~

Pass the metadata into the callback builder:

~~~java
MethodToolCallback callback = MethodToolCallback.builder()
    .toolDefinition(toolDefinition)
    .toolMetadata(directMetadata)
    .toolMethod(method)
    .toolObject(toolObject)
    .build();
~~~

For function-based callbacks, pass the same metadata to `FunctionToolCallback.Builder`. This is helpful when tools are registered dynamically or metadata varies by application configuration.

If `returnDirect` is not set, the default is `false`: results are sent back to the model.

## 5. Analyzing mixed scenarios

Suppose a sales assistant exposes three tools:

| Tool | returnDirect | Role |
| --- | --- | --- |
| `getOrderSummary` | `true` | Returns a standardized order summary |
| `getDeliveryStatus` | `false` | Provides delivery status for the model to interpret |
| `getRefundPolicy` | `false` | Provides policy details for the model to explain conditions |

### Scenario A: calling only a direct tool

The model requests only `getOrderSummary`.

- The callback executes.
- `ToolExecutionResult.returnDirect()` is `true`.
- `ToolCallingAdvisor` exits the loop.
- The caller receives `getOrderSummary`'s result; the model does not receive the tool result and produces no follow-up answer.

This works well when `OrderSummary` is already a response DTO that the UI can render.

### Scenario B: calling a direct tool alongside a regular tool

The model requests `getOrderSummary` and `getDeliveryStatus` in the same response.

- Both callbacks execute.
- One tool has `returnDirect = false`, so `ToolExecutionResult.returnDirect()` is `false`.
- Both tool results are added to conversation history.
- The model receives both the order result and delivery status to generate its next answer.

`getOrderSummary` still runs normally. Its direct flag simply has no isolated effect in a mixed batch.

### Scenario C: all tools are direct

The model requests `getOrderSummary` and another tool that also has `returnDirect = true`, such as `getInvoiceDocument`.

- Both callbacks execute.
- Every tool in the round is direct.
- `ToolExecutionResult.returnDirect()` is `true`.
- The model loop terminates and tool results are returned to the caller.

The caller is responsible for combining or displaying both results. There is no subsequent model turn to produce a single synthesized paragraph.

## 6. How ToolCallingAdvisor handles aggregate results

With `ChatClient`, `ToolCallingAdvisor` orchestrates the tool calling loop:

1. Sends the prompt and tool definitions to the model.
2. Receives a response containing one or more tool calls.
3. Calls `ToolCallingManager.executeToolCalls(...)`.
4. Checks `ToolExecutionResult.returnDirect()`.
5. If `true`, exits the loop and returns tool results to the caller.
6. If `false`, appends tool results to history and calls the model again.

Example:

~~~java
String response = chatClient.prompt()
    .user("Tell me the status of order ORD-100.")
    .tools(orderTools)
    .call()
    .content();
~~~

`ChatClient` automatically enforces the all-or-nothing rule. If the model calls a single direct tool or multiple tools that are all direct, the results return without a model synthesis turn. If at least one tool is non-direct, the advisor sends all results from that round back to the model and continues.

If the application needs to read multiple direct results completely, retrieve the `ChatResponse` and inspect the list of `Generation` objects in the response rather than assuming `content()` is always a single merged summary. Direct results originate from the tools; the model does not rewrite or merge them.

## 7. Manual control with ChatModel

When using `ChatModel` directly, the application orchestrates the loop itself. After `executeToolCalls(...)`, it must check `returnDirect()` before calling the model again:

~~~java
ToolExecutionResult execution =
    toolCallingManager.executeToolCalls(prompt, response);

if (execution.returnDirect()) {
    // All tools in the response are direct.
    // Return tool results to the calling layer without calling ChatModel again.
    return ToolExecutionResult.buildGenerations(execution);
}

// At least one tool is non-direct: send all tool results back to the model.
prompt = new Prompt(execution.conversationHistory(), chatOptions);
response = chatModel.call(prompt);
~~~

`ToolExecutionResult.returnDirect()` already aggregates the metadata of callbacks in the response. The application does not need to loop over each callback manually and pick out individual direct results. When the value is `false`, `conversationHistory()` contains the tool call requests and corresponding results to build the next prompt.

## 8. Choosing a design based on result goals

The all-or-nothing rule should shape how you organize tools and workflows.

| Goal | Design approach |
| --- | --- |
| Want the model to synthesize multiple data sources | Keep `returnDirect = false` on all tools in the group |
| A single tool already returns the final answer | Set `returnDirect = true` on that tool |
| Multiple tools return final data and the caller combines them | Set `returnDirect = true` on all tools callable in the same round; caller handles all results |
| Need the model to combine a direct tool with a regular tool | Avoid mixed flags if a synthesis turn is required; set the related tools to `false` |
| Multiple internal operations but want one direct result | Create an aggregate tool that calls the needed services and returns a single final DTO |
| Need multiple sequential steps | Split into separate turns or workflow stages with distinct tool sets |

### Approach 1: let the model synthesize

If the UI expects a natural-language response combining order, shipping, and invoice details, let the tools return results to the model:

~~~java
@Tool(description = "Look up order summary.")
public OrderSummary getOrderSummary(String orderId) { ... }

@Tool(description = "Look up delivery status.")
public DeliveryStatus getDeliveryStatus(String orderId) { ... }

@Tool(description = "Look up invoice.")
public InvoiceSummary getInvoiceSummary(String orderId) { ... }
~~~

Do not set `returnDirect = true` on tools in this group. The model will receive all results and generate the final response.

### Approach 2: create an aggregate tool

If the application already knows which services must be called and wants to return one complete DTO without needing model synthesis, combine the work into a single tool:

~~~java
@Tool(
    name = "get_order_overview",
    description = "Get complete order overview, including order, delivery, and invoice details.",
    returnDirect = true
)
public OrderOverview getOrderOverview(String orderId) {
    OrderSummary order = orderService.getSummary(orderId);
    DeliveryStatus delivery = deliveryService.getStatus(orderId);
    InvoiceSummary invoice = invoiceService.getSummary(orderId);

    return new OrderOverview(order, delivery, invoice);
}
~~~

The model sees a single tool and the caller receives a single aggregated result. The application orchestrates the internal services directly; the model does not have to choose multiple individual tools.

### Approach 3: split the workflow into stages

If one stage requires the model to analyze data while the final stage returns a document or DTO directly, split them into requests with appropriate tool sets:

1. The first request provides lookup tools with `returnDirect = false`; the model synthesizes and determines what data is needed next.
2. The application validates results, permissions, and workflow state.
3. The subsequent request provides only the final result-producing tool with `returnDirect = true`.

Do not include the final direct tool in the same default group as analysis tools if you want to guarantee a prior synthesis turn. Note that per-request `.tools(...)` are combined with client `defaultTools(...)`; inspect the final tool set exposed to the model.

## 9. What returnDirect does not do

`returnDirect` only controls the result path after a callback executes. It does not:

- Force the model to call only one tool in a response.
- Allow one direct tool to bypass non-direct tools in the same batch.
- Skip executing the remaining tools in the response.
- Verify that the user is authorized to perform the action.
- Automatically merge multiple results into a single DTO or paragraph.
- Bypass exception handling, action confirmation, or tool-call limits.
- Guarantee that the model picks the direct tool over another tool.

In particular, never use `returnDirect = true` as a safeguard for tools with side effects. If a tool sends email, issues refunds, or modifies data, proper authorization, idempotency, and confirmation are still required. Direct return only occurs after the tool has already run.

## 10. Combining with errors and confirmation

`returnDirect` does not replace the tool error-handling mechanism. If a callback throws an error, `ToolExecutionExceptionProcessor` decides whether to send an error message back to the model or throw an exception to the application. Explicitly test cases where a direct tool fails inside a multi-tool batch.

Confirmation is also an independent decision:

- `requiresConfirmation` or `ToolCallConfirmationPolicy` decides whether execution must pause before running the tool to wait for human approval.
- `returnDirect` decides whether to call the model again after the tool has executed successfully.

If a batch includes a tool requiring confirmation, `ToolCallingAdvisor` can pause the entire batch before executing the response's calls. Once a decision arrives, the application resumes execution per the confirmation flow; afterward, the `returnDirect` rule still applies to the batch's results.

## 11. Testing multi-tool coordination

Write tests with model responses containing multiple tool calls in a single round. Do not test callbacks solely in isolation.

| Test case | Tool metadata | Expected verification |
| --- | --- | --- |
| Single direct tool | A = `true` | `returnDirect()` is `true`; no further model call |
| Two direct tools | A = `true`, B = `true` | `returnDirect()` is `true`; both results returned to caller |
| Direct then non-direct | A = `true`, B = `false` | `returnDirect()` is `false`; both tool results sent back to model |
| Non-direct then direct | A = `false`, B = `true` | `returnDirect()` is `false`; both tool results sent back to model |
| Two non-direct tools | A = `false`, B = `false` | `returnDirect()` is `false`; model receives both results |
| Multi-tool batch, one tool fails | Mixed direct/non-direct | Exception processor handles properly; do not assume direct skips errors |
| Batch with confirmation | One tool requires approval | No callback in the batch runs before a policy decision |
| Aggregate tool | Single callback calling multiple services | A single direct result is returned |

An example test checking the aggregate decision can use a mock `ToolExecutionResult` or callback test:

~~~java
assertThat(execution.returnDirect()).isTrue();
~~~

For a mixed batch:

~~~java
assertThat(execution.returnDirect()).isFalse();
assertThat(execution.conversationHistory())
    .anyMatch(message -> message instanceof ToolResponseMessage);
~~~

In integration tests, mock `ChatModel` to return a response with two tool calls. Verify:

- Both callbacks execute the expected number of times.
- When all are direct, no subsequent model request occurs.
- When one callback is non-direct, the model receives history containing all tool responses from that round.
- The caller receives all generations or responses per the application's API contract.

## 12. Common design mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Direct tool does not return directly | Another tool in the same response has `returnDirect = false` | Inspect all tools callable in the same round |
| Only one result is displayed | Caller reads a single generation or content field when multiple direct tool results exist | Process all `ChatResponse.getResults()` per the response contract |
| Model is still called after a direct tool | `ToolExecutionResult.returnDirect()` is `false` due to a mixed batch | Set tools needing synthesis to non-direct or split stages |
| Model does not synthesize results | All tools in the batch are direct | Set `returnDirect = false` for the group requiring model analysis |
| Direct data lacks desired formatting | Caller expected the model to normalize the result | Return a stable DTO from the service or use a non-direct tool |
| Write tool still runs even though caller got no model answer | Confused `returnDirect` with approval or authorization mechanisms | Enforce authorization/confirmation before the callback runs |
| Runtime tool added and unexpected direct tool appears | `defaultTools(...)` is still combined with `.tools(...)` | Inspect the merged tool set or separate client/request scopes |

## 13. Pre-enabling checklist for returnDirect

- Is the tool's result truly the final answer requiring no model interpretation?
- Can the model request multiple tools in the same response?
- Do all tools callable in the same round have appropriate metadata?
- If a non-direct tool appears, is the application okay with sending all results back to the model?
- If all tools are direct, can the caller handle multiple results without model synthesis?
- Should multiple tools be replaced by a single aggregate tool returning a final DTO?
- Do default tools and per-request tools accidentally form a mixed batch?
- Are authorization, confirmation, idempotency, and exception handling addressed independently?
- Do integration tests cover both all-direct and mixed cases?

## Hands-on exercise

An order-processing assistant has three tools:

- `getOrderSummary`: returns an order summary.
- `getDeliveryStatus`: returns delivery status.
- `getInvoiceDocument`: returns an invoice document.

Design and test three scenarios:

1. Set `returnDirect = true` on both `getOrderSummary` and `getInvoiceDocument`. Verify both results are returned to the caller with no follow-up model turn.
2. Set `returnDirect = true` on `getOrderSummary` and keep `getDeliveryStatus` at default `false`. Verify both results are sent back to the model and the model can synthesize an answer.
3. Create `getOrderOverview` calling all three internal services and returning one DTO with `returnDirect = true`. Compare the response contract and model call count with the two scenarios above.

After completing the exercise, explain why a single direct tool cannot detach its own result from a mixed batch, and when an aggregate tool is preferable to asking the model to call multiple direct tools.

## Key takeaways

`returnDirect` is declared per tool but applied to the aggregate outcome of a round. If every tool in the response is direct, Spring AI returns the tool results directly to the caller and ends the model loop. If even one tool is non-direct, all results from that round are sent back to the model. Therefore, choose metadata according to the goal of the entire group: keep non-direct when the model should synthesize; mark all as direct when the caller consumes multiple raw outputs; and when a single consolidated final output is needed, consider an aggregate tool or splitting the workflow into stages.

## References

- [Spring AI 2.1.0 — Tool Calling / Return Direct](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor / Return Direct](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [ToolExecutionResult API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolExecutionResult.html)
- [ToolMetadata API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/metadata/ToolMetadata.html)
