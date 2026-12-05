# Return Direct and Skipping the Model's Follow-up Interpretation Turn

In the standard tool calling flow, after a tool finishes running, Spring AI sends the tool result back to the model. The model reads the result, may invoke additional tools, or crafts the final answer for the user. This is appropriate when the model is needed to summarize, explain, compare, or combine data.

Some tools produce a final result that the application can return directly. For example, a tool generating a formatted report, a query returning complete content, or an action returning a confirmation code that the caller simply needs to receive. Spring AI provides `returnDirect` to skip the model call after tool execution. `ToolCallingAdvisor` returns the tool result directly to the caller and terminates the loop.

`returnDirect` only skips the subsequent interpretation turn. The model is still called initially to decide which tool to use and generate arguments; the application still executes the callback. Thus, it is a result-routing choice, not a way to bypass validation, authorization, or business logic.

After this lesson, you will be able to:

- Distinguish the standard tool calling flow from the `returnDirect` flow.
- Enable `returnDirect` via `@Tool` or `ToolMetadata`.
- Understand what result is returned to the caller and why the model no longer re-interprets it.
- Properly handle batches containing multiple tool calls.
- Distinguish `returnDirect` from execution errors and user confirmation.
- Know how to handle this flag with automatic `ChatClient` execution or manual `ChatModel` orchestration.

## 1. Default flow: tool returns result to the model

By default, `returnDirect` is `false`. When the model requests a tool call, Spring AI executes the callback and appends the result to conversation history. `ToolCallingAdvisor` then calls the model once more so the model can use the result.

```mermaid
sequenceDiagram
    participant U as User
    participant A as ChatClient / ToolCallingAdvisor
    participant M as Model
    participant T as ToolCallingManager
    participant C as ToolCallback

    U->>A: Question
    A->>M: Prompt + tool definitions
    M-->>A: Tool call + arguments
    A->>T: Execute tool call
    T->>C: Invoke callback
    C-->>T: Tool result
    T-->>A: ToolExecutionResult
    A->>M: History + tool result
    M-->>A: Interpreted answer
    A-->>U: Final content
```

The post-tool model turn is helpful when the raw result is not yet the answer. For example, a tool returns five order records, and the model identifies the latest record, explains its status, and responds in natural language.

## 2. Return direct: returning the tool result straight to the caller

When a tool has `returnDirect = true`, `ToolCallingAdvisor` still executes the tool normally. Upon receiving `ToolExecutionResult`, the advisor checks this flag, exits the loop, and returns the execution result directly to the caller as a `ChatResponse` whose generation content is the tool's output.

```mermaid
sequenceDiagram
    participant U as User
    participant A as ChatClient / ToolCallingAdvisor
    participant M as Model
    participant T as ToolCallingManager
    participant C as ToolCallback

    U->>A: Request report
    A->>M: Prompt + tool definitions
    M-->>A: Tool call + arguments
    A->>T: Execute tool call
    T->>C: Invoke callback
    C-->>T: Formatted final result
    T-->>A: ToolExecutionResult(returnDirect=true)
    Note over A,M: Exit loop, do not send tool result back to model
    A-->>U: ChatResponse containing tool result
```

The tool result is not sent back to the model. Therefore, there is no model call to summarize, rephrase, or combine the result with other data. The benefit is saving one model round-trip, reducing latency and the tokens incurred by a post-tool interpretation turn.

Key points to distinguish:

- **The initial model call still occurs:** the model still decides to call the tool and generates arguments.
- **The tool still executes:** the callback and business service still run.
- **Only the post-tool model call is skipped:** there is no model turn receiving the result to generate a new answer.
- **The caller receives the tool's output:** the returned content may be JSON or text produced by the converter, not necessarily natural-language prose.

## 3. Enabling returnDirect with @Tool

For annotation-declared method tools, set `returnDirect = true` directly on `@Tool`:

```java
@Component
public class ReportTools {

    private final ReportService reportService;

    public ReportTools(ReportService reportService) {
        this.reportService = reportService;
    }

    @Tool(
        name = "generate_sales_report",
        description = "Generate a sales report for a date range. "
                + "The returned result is formatted for direct display.",
        returnDirect = true
    )
    public SalesReport generateSalesReport(
            @ToolParam(description = "Start date in ISO-8601") LocalDate from,
            @ToolParam(description = "End date in ISO-8601") LocalDate to) {

        return reportService.generate(from, to);
    }
}
```

When the application passes `ReportTools` to `ChatClient`, Spring AI supplies the tool definition to the model. If the model selects this tool and the tool call qualifies for direct return, the `SalesReport` result is converted and returned directly to the caller.

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .build();

ChatResponse response = chatClient.prompt()
        .user("Generate a sales report from November 1 to November 30, 2026")
        .tools(reportTools)
        .call()
        .chatResponse();

String output = response.getResult().getOutput().getText();
```

With `returnDirect`, `output` is the converted content from the tool result. Do not write caller code assuming it is always a model-generated prose answer. If the UI needs a table, chart, or file, design the result DTO and presentation layer accordingly.

## 4. Enabling returnDirect with ToolMetadata

For `FunctionToolCallback`, `MethodToolCallback`, or a custom `ToolCallback`, set the flag in `ToolMetadata`:

```java
ToolMetadata metadata = ToolMetadata.builder()
        .returnDirect(true)
        .build();

ToolCallback reportTool = FunctionToolCallback
        .builder("generate_sales_report", reportService::generate)
        .description("Generate a formatted sales report for direct return")
        .inputType(ReportRequest.class)
        .toolMetadata(metadata)
        .build();
```

For a custom `ToolCallback`, return this metadata from `getToolMetadata()`:

```java
private final ToolMetadata metadata = ToolMetadata.builder()
        .returnDirect(true)
        .build();

@Override
public ToolMetadata getToolMetadata() {
    return this.metadata;
}
```

`ToolMetadata` describes how the framework handles the tool's result. It does not change the input JSON Schema or the callback's Java signature. Input data is converted normally; the method still returns an object or value that the converter can represent.

## 5. What the caller receives depends on the result converter

A tool callback returns results per the `ToolCallback` contract. Spring AI converts the Java result into a string through `ToolCallResultConverter`. The default converter uses Jackson to serialize the object to JSON. If a custom converter is configured, the directly returned content follows the format produced by that converter.

Example DTO:

```java
public record SalesReport(
        LocalDate from,
        LocalDate to,
        BigDecimal totalRevenue,
        long orderCount,
        String currency) {
}
```

With the default converter, the caller can receive a JSON string like:

```json
{
  "from": "2026-11-01",
  "to": "2026-11-30",
  "totalRevenue": 128500000.00,
  "orderCount": 248,
  "currency": "VND"
}
```

If the caller wants to display prose, you can write a converter returning formatted text. However, decide clearly which layer owns presentation: either the converter creates display-ready content, or the application receives JSON and renders the UI. `returnDirect` does not require the result to be JSON or plain text; it only decides whether the result goes back to the model.

## 6. Conditions when a response has multiple tool calls

A model response can contain multiple tool calls in a single turn. Spring AI honors `returnDirect` only if **all tool calls in that turn are allowed and every invoked tool has `returnDirect = true`**.

| Tool calls in the same response | Turn outcome |
| --- | --- |
| One tool, `returnDirect = true`, allowed | Return tool result directly; exit loop. |
| Multiple tools, all `returnDirect = true`, all allowed | Return tool results directly; exit loop. |
| At least one tool has `returnDirect = false` | Results are sent back to the model to continue. |
| A tool call is denied | Direct return is not honored; results are sent back to the model. |
| A tool call requires confirmation before running | Entire batch pauses before execution; application processes decision and resumes. |

For example, suppose the model requests `get_order` and `get_payment_status` together. If `get_order` enables direct return but `get_payment_status` does not, Spring AI must send the turn's results back to the model so the model can synthesize them. One direct-enabled tool cannot unilaterally end the turn while another tool in the batch still needs model processing.

This rule keeps a single consistent outcome for the entire turn. If you want a specific tool to return directly, either encourage the model to request that tool in its own turn, or design a composite tool that performs the needed steps and returns a single final result.

## 7. When should you use returnDirect?

Enable direct return only when the tool's output is already complete for the caller. Typically suitable cases:

- **Complete retrieval output:** the tool returns a normalized document or content that the application displays verbatim.
- **Reports or artifacts:** the tool generates a report, file, or data structure ready for the caller to consume.
- **Confirmation receipts:** the tool executes an action and returns a concise receipt with clear status and reference code.
- **Machine-readable output:** the caller is another component that parses JSON and renders it, needing no model rewrite.
- **Latency-sensitive paths:** a post-tool interpretation turn adds no value for the use case.

Do not use direct return when:

- Raw results need to be summarized or explained to the user.
- The model needs to compare multiple results or combine them.
- The result needs to be adapted into an answer matching conversational context.
- The tool only returns partial data and the model must decide the next step.
- The output is `null`, empty, or lacks enough information for the caller to understand what happened.

For example, `search_orders` returning 20 matching orders should usually let the model summarize, unless the caller needs the raw list directly. `generate_invoice_pdf` returning a file ID and an access-checked download URL may suit direct return if the UI handles that URL.

## 8. Return direct does not mean the tool skips execution or security

`returnDirect` does not reduce application responsibilities. The model can still generate bad arguments or suffer prompt injection. The callback must still validate inputs, authenticate the actor, authorize resource access, and enforce business limits before producing a result.

For example, a tool returning a financial report directly must verify:

- Is the user authorized to view reports for that unit/tenant?
- Is the date range within the permitted scope?
- Does the returned data contain internal fields or unnecessary personal information?
- Is the result oversized or containing an unprotected download URL?
- Does creating the artifact require auditing or confirmation first?

Do not include sensitive data in the output just because the model will not see it. The caller receives the result directly, so filtering data at the service and DTO layers remains mandatory.

## 9. Distinguishing returnDirect from confirmation and errors

These three mechanisms have distinct meanings:

| Mechanism | Does the tool run? | Does the model receive the tool result? | Execution flow |
| --- | --- | --- | --- |
| `returnDirect = true` and allowed | Yes | No | Advisor returns tool result to caller and ends loop. |
| Confirmation pending | Not yet | No tool result yet | Advisor pauses and returns pending-decision info to application. |
| Confirmation denied | Denied tool does not run | Receives denial notice as tool result | Result returns to model to respond appropriately. |
| Tool execution error | Tool started and failed or did not finish | Depends on exception processor | Error is thrown to caller or converted to an error tool response. |

In Spring AI 2.1.0, `requiresConfirmation = true` causes `ToolCallingManager` to pause the entire batch before running any tool call in the response. The application must collect decisions for each tool call, then resume via `ToolCallingManager.executeToolCalls(...)`. When any call is denied, results are not returned directly; the model receives tool responses informing it of the decision.

If a callback throws an error, `ToolExecutionExceptionProcessor` decides whether to throw the exception to the application or send an error message back to the model. `returnDirect` does not turn failures into successes and does not replace exception handling.

## 10. Return direct with automatic ChatClient execution

This is the simplest case. `DefaultChatClient` automatically registers `ToolCallingAdvisor`; the advisor reads metadata, processes batches, and decides whether to return directly or call the model again.

```java
ChatResponse response = chatClient.prompt()
        .user("Generate the November sales report")
        .tools(reportTool)
        .call()
        .chatResponse();

String result = response.getResult().getOutput().getText();
```

When direct return is honored, `ChatResponse` contains generation content from the tool output. When direct return is not honored, the final response is usually the answer generated by the model after receiving tool results. Therefore, if the caller needs to know whether the output is report JSON or a synthesized sentence, rely on an application response contract or application-managed metadata rather than guessing just because the content starts with `{`.

With streaming (`.stream()`), `ToolCallingAdvisor` still orchestrates the loop and applies the same direct-return rules. If the UI needs to show tool-call progress or recognize the final output, inspect `ChatResponse`/chunks and do not assume every text chunk is a model-interpreted final answer.

## 11. Return direct with manual ChatModel orchestration

When calling `ChatModel` directly and invoking `ToolCallingManager` yourself, the application orchestrates the loop. `ToolExecutionResult` provides `returnDirect()` to signal that tool results must be returned to the caller instead of sent back to the model.

General flow:

```java
ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, chatResponse);

if (result.returnDirect()) {
    // Convert ToolExecutionResult into generations to return to the caller.
    List<Generation> generations = ToolExecutionResult.buildGenerations(result);
    return buildApplicationResponse(generations);
}

// Only when not direct, pass conversationHistory into the next prompt.
Prompt nextPrompt = new Prompt(result.conversationHistory(), chatOptions);
ChatResponse nextResponse = chatModel.call(nextPrompt);
```

`buildApplicationResponse(...)` is an application-defined method producing the response type needed by the calling layer. The key is checking `result.returnDirect()` before calling the model again. If you ignore this flag and always send `conversationHistory()` back to `ChatModel`, the application will inadvertently execute the interpretation turn the tool requested to skip.

When orchestrating manually, the application must also handle batches, confirmations, errors, timeouts, round limits, and conversation history itself. `returnDirect` does not automatically break out of an application-written loop.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling direct on raw results | User receives JSON or cryptic data instead of an explanation | Enable only when output is caller-ready; otherwise let the model interpret. |
| Thinking direct skips the first model call | Misunderstands cost and execution lifecycle | Direct only skips the post-tool model call. |
| Thinking direct skips callback execution | Neglects side-effect and permission checks | Callback still runs normally; protect the service like any other tool. |
| Only one tool in a batch enables direct | Expects direct return while advisor still calls the model | Ensure every tool call in the batch is allowed and has direct enabled. |
| Tool returns `void`/`null` with direct enabled | Caller receives no useful confirmation content | Return a status receipt or use an appropriate result converter. |
| Using direct for actions needing user approval | Bypasses confirmation design | Use `requiresConfirmation`/confirmation policy and resume per decision. |
| Caller assumes natural-language prose always | UI or API fails to parse output | Define clear response contracts for direct results and normal model answers. |
| Manual orchestration ignores `returnDirect()` | Still calls model after tool, adding latency and tokens | Check the flag before building the next prompt. |

## 13. Testing returnDirect

Tests should verify model call counts, tool call counts, and the content the caller receives.

| Scenario | Tool executions | Post-tool model calls | Expected outcome |
| --- | ---: | ---: | --- |
| Single direct tool, execution succeeds | 1 | 0 | Caller receives tool output. |
| Single non-direct tool | 1 | 1 or more | Tool result goes back to model to interpret/continue. |
| Two tools in batch, both direct and allowed | 2 | 0 | Tool results are returned directly. |
| Two tools in batch, only one direct | 2 | Yes | Batch results return to model. |
| A tool call is denied | Depends on decision | Yes | Denial response sent back to model; not direct. |
| A tool requires confirmation | 0 before decision | Not resumed yet | Advisor returns confirmation-pending state. |
| Tool throws exception | Depends on failure point | Depends on processor | Exception or error tool response per config. |
| Direct tool returns DTO | 1 | 0 | Caller receives string created by result converter. |

Recommended assertions:

1. Spy on `ChatModel` to verify only the initial model call happens when direct return is honored.
2. Spy on the callback to verify the tool still executes the expected number of times.
3. Verify the final `ChatResponse` contains the tool output, not follow-up model-generated content.
4. For batches, verify one non-direct tool disables direct return for the whole turn.
5. For confirmation, verify no callback runs before a decision arrives.
6. With custom converters, verify the caller receives the exact expected format.
7. For tools with side effects, verify authorization, auditing, and idempotency still hold.

## 14. Decision workflow for enabling direct return

Before setting `returnDirect = true`, answer these questions:

1. Is the tool result already complete for the caller to use?
2. Does the caller need the model to explain, summarize, or combine results?
3. If a response contains multiple tool calls, can all of those tools be direct?
4. Does the output converter produce readable or easily parseable content?
5. Does the tool require confirmation, authorization, or side-effect checks?
6. Can the API/UI distinguish a direct tool result from a model-generated answer?

If the output needs model interpretation, keep the default `returnDirect = false`. If the output is already the final result and needs no further model turn, enable direct for that tool and test both single-call and batch paths.

## Key takeaways

- By default, tool results return to the model so it can continue the conversation.
- `returnDirect = true` causes `ToolCallingAdvisor` to exit the loop and return the tool result directly to the caller.
- The tool still executes; direct return only skips the post-tool model call.
- It can be enabled via `@Tool(returnDirect = true)` or `ToolMetadata.builder().returnDirect(true)`.
- If a response contains multiple tool calls, direct return is honored only when all calls are allowed and all tools enable direct return.
- Tool results are converted into content via `ToolCallResultConverter`; callers may receive JSON or text, not necessarily natural-language prose.
- Confirmation and errors are separate branches; direct return does not bypass approval steps or error handling.
- When orchestrating manually with `ChatModel`, the application must check `ToolExecutionResult.returnDirect()` and skip calling the model again when true.

## References

- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)
- [Spring AI 2.1.0 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/2.1/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 Reference — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/2.1/api/tools/tool-call-confirmation.html)
- [Spring AI API — ToolMetadata](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/metadata/ToolMetadata.html)
- [Spring AI API — ToolExecutionResult](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolExecutionResult.html)

The examples and rules in this article are based on Spring AI 2.1.0. When using another version, verify the APIs of `ToolMetadata`, `ToolCallingAdvisor`, and `ToolExecutionResult`, especially if the application manually orchestrates the tool calling loop.
