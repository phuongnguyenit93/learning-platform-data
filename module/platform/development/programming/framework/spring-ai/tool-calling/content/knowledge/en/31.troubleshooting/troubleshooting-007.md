# Return Direct Does Not Take Effect as Expected

A developer annotates a tool with `@Tool(returnDirect = true)`, yet at runtime the model still makes another round-trip, reinterprets the data, or replies in a different format from the raw result. Sometimes the tool method ran and returned the exact `String`, yet `ChatClient` did not stop; sometimes the system returns an unexecuted tool call; in other cases the program calls `ChatModel` again even though `ToolCallingManager` reported `returnDirect` as `true`.

To diagnose accurately, pinpoint whether the fault lies **in the metadata declaration layer, the tool selection/execution layer, the loop orchestration layer, or the caller response layer**. Return direct is not a prompt instruction telling the model to stop reasoning. It is a `ToolMetadata` flag inspected by the application or framework **after the tool has been executed**.

This lesson belongs to the *Troubleshooting* chapter of the Spring AI Tool Calling module. It uses Spring AI 2.1.0 as the primary baseline and notes architectural differences from Spring AI 1.x. Examples focus on `@Tool`, `ToolCallback`, `ToolCallingManager`, `ToolCallingAdvisor`, `ToolExecutionResult`, `ChatClient`, `ChatModel`, and handling multiple tool calls.

## 1. Understand the Return-Direct Contract

Spring AI supports two ways to handle the result of a tool call:

1. **Default (`returnDirect = false`):** the tool runs; the application appends the tool response to the conversation; the model can use that response to reason and generate the next reply.
2. **Return direct (`returnDirect = true`):** the tool runs; the application skips sending that result back to the model and returns the tool result content directly to the caller.

With automatic `ChatClient` orchestration, `ToolCallingAdvisor` receives `ToolExecutionResult` from `ToolCallingManager`, checks `returnDirect`, and decides whether to end the loop or call the model again.

~~~mermaid
flowchart TD
    A[User calls ChatClient] --> B[ToolCallingAdvisor calls model]
    B --> C{Model emitted tool calls?}
    C -- No --> D[Return model answer]
    C -- Yes --> E[ToolCallingManager executes callbacks]
    E --> F{All tool calls in turn are returnDirect?}
    F -- No --> G[Feed tool responses back to model]
    G --> B
    F -- Yes --> H[Convert tool results into ChatResponse]
    H --> I[Return to caller without calling model again]
~~~

Note: the return-direct branch triggers only when **the model actually requested a tool** and the call was executed by the manager. If the model answered directly without requesting any tool, a flag on an uncalled tool naturally has no effect.

### What Does Return Direct Not Mean?

- It does not mean the `@Tool` method will automatically run whenever the user mentions it.
- It does not mean a REST controller skips all custom application mapping/serialization.
- It does not automatically validate inputs, check permissions, or authorize side effects.
- It does not ensure the result is interpreted, translated, summarized, or polished by the model; the entire point of the flag is to skip that step.
- It cannot stop a manual loop if the loop author fails to check `ToolExecutionResult.returnDirect()`.
- It is not a flag forcing the model to emit a single tool call instead of multiple tool calls.
- It does not apply to a Java method invoked directly by application code outside the framework's tool-calling loop.

## 2. Symptoms, Causes, and First Checkpoints

| Observed Symptom | Common Cause | Where to Check First |
|---|---|---|
| Tool runs yet model still replies again | `ToolMetadata.returnDirect` is false, or batch includes a non-direct tool | Actual callback metadata and all tool calls in the response |
| Tool does not run; only function/tool call request appears | Calling `ChatModel` directly in 2.x or `ToolCallingAdvisor` disabled | `ChatModel`/`ChatClient` invocation path and advisor registration |
| Only one round ran, yet output is not the expected `String` | `ToolCallResultConverter` serialized a DTO; REST/UI mapped it further | Raw callback result, `ChatResponse` generation, and response layer |
| `returnDirect=true` on annotation, yet callback reports false | Programmatic factory built different metadata, wrapper dropped metadata, wrong callback registered | `callback.getToolMetadata().returnDirect()` on the exact dispatched callback |
| One direct tool does not stop when model calls two tools | The other tool has `returnDirect=false` | List of tool calls in the same assistant response |
| Stream does not show expected result | Reading wrong chunks, client cancelled subscription, different filter/projection | `ChatClient` streaming response and final aggregation |
| `returnDirect` enabled, yet tool asks for user confirmation | `requiresConfirmation` pauses manager before execution | Metadata and `ToolCallDecisions`, approval flow |
| Model calls a different tool with a similar/colliding name | Different catalog/resolver or wrong callback version | `ToolDefinition.name`, registry, and final metadata |
| A custom advisor still modifies the direct result | Advisor outside the tool loop transforms `ChatResponse` or UI post-processes it | Advisor ordering and final response mapping |
| Occurs only on certain providers/models | Provider does not return expected tool-call structure | `ChatResponse.hasToolCalls` and tool call name/arguments |

An effective investigation sequence is: **confirm a tool call occurred → inspect the actual callback's metadata → inspect `ToolExecutionResult.returnDirect()` → verify whether the advisor/manual loop respects the flag → inspect where the caller reads the output**.

## 3. First Check: Did the Model Actually Call the Right Tool?

Do not conclude return direct is broken based only on the final reply. In many requests, the model might not call the tool:

~~~java
@Component
class ReportTools {

    @Tool(
            description = "Fetch the content of an existing report by ID",
            returnDirect = true)
    public String fetchReport(
            @ToolParam(description = "Report ID") String reportId) {
        return "REPORT:" + reportId;
    }
}
~~~

Called via `ChatClient`:

~~~java
String answer = ChatClient.create(chatModel)
        .prompt()
        .user("Fetch report R-100 using the fetchReport tool")
        .tools(new ReportTools())
        .call()
        .content();
~~~

The snippet declares the flag properly, yet **the model still decides whether to emit a tool call**. A prompt mentioning a tool name is not proof that the model actually used it. When debugging, collect these signals:

- `ChatResponse.hasToolCalls` on the first model iteration.
- Tool call names and count emitted by the model.
- Which callback `ToolCallingManager` dispatched.
- Return value and metadata of the callback after execution.
- Model call count before and after the callback.

Avoid logging raw arguments, prompts with personal data, or sensitive tool results. Log only tool names, tool-call IDs, success/failure outcomes, and sanitized metadata flags.

### Distinguish `ChatClient` From `ChatModel` in 2.x

In Spring AI 2.x:

- `ChatClient` auto-registers `ToolCallingAdvisor` by default and manages the tool loop.
- Direct `ChatModel` only sends definitions to the model and receives tool-call requests; **it does not execute tools automatically**.

Therefore, the code below only retrieves the raw model response:

~~~java
ToolCallback[] callbacks = ToolCallbacks.from(new ReportTools());

ChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .build();

ChatResponse response = chatModel.call(
        new Prompt("Fetch report R-100", options));

// response may contain tool calls, but callbacks have not run yet.
~~~

If you chose direct `ChatModel`, you must execute via `ToolCallingManager` and check `returnDirect` inside your manual loop; see Section 8. Never use results from direct `ChatModel` to conclude the `returnDirect` annotation was ignored.

### `ChatClient` Auto-Orchestration Can Be Disabled

In Spring AI 2.1.0, auto-registration of `ToolCallingAdvisor` can be turned off:

~~~properties
spring.ai.chat.client.tool-calling.enabled=false
~~~

Or disabled for a single request:

~~~java
ChatClientResponse response = chatClient.prompt()
        .user("Fetch report R-100")
        .tools(new ReportTools())
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();
~~~

In that mode, tools may still be sent to the model, yet callbacks are not executed automatically by `ChatClient`. If the application intentionally uses a custom `ToolAdvisor`, inspect its implementation; never assume every custom advisor handles `returnDirect` like the built-in `ToolCallingAdvisor`.

## 4. Inspect Metadata on the Actual Runtime `ToolCallback`

Return direct lives in `ToolMetadata`, not in JSON arguments, `Prompt`, `ToolContext`, or `ToolDefinition.inputSchema`.

~~~java
ToolCallback[] callbacks = ToolCallbacks.from(new ReportTools());

for (ToolCallback callback : callbacks) {
    System.out.printf(
            "tool=%s, direct=%s%n",
            callback.getToolDefinition().name(),
            callback.getToolMetadata().returnDirect()
    );
}
~~~

For `ReportTools.fetchReport` above, the callback must report `returnDirect=true`. If it reports `false`, check first:

1. `@Tool` sits on the exact method scanned by the factory.
2. The tool passed to `ChatClient` is the exact object/`ToolCallback` inspected.
3. Another `ToolCallback` bean, resolver, or registry declares the same name.
4. A wrapper/adapter delegates `getToolMetadata()` instead of returning default metadata.
5. A programmatic callback actually attached `ToolMetadata.returnDirect(true)`.
6. Dependency versions and `@Tool` imports match the active Spring AI runtime.

**Do not look only at `@Tool` in source code and assume the runtime callback carries that flag.** A function callback or remote callback may be built from a different source without that annotation.

### Distinguish `ToolDefinition` and `ToolMetadata`

~~~text
ToolDefinition:
  name, description, inputSchema  -> model selects tool and builds arguments

ToolMetadata:
  returnDirect, requiresConfirmation, ... -> Spring AI orchestrates tool

ToolContext:
  tenantId, actorId, correlation ID       -> internal data passed to callback
~~~

If a custom `ToolCallback` returns the right name and schema while its `getToolMetadata()` ignores the original config, the model still selects the tool and the method still runs, yet `ToolCallingAdvisor` sees `returnDirect=false`.

## 5. Declaring `returnDirect` by Tool Type

### `@Tool` Method

~~~java
class ExportTools {

    @Tool(
            name = "downloadReport",
            description = "Return existing report content by ID without modifying data",
            returnDirect = true)
    String downloadReport(String reportId) {
        return "REPORT:" + reportId;
    }
}
~~~

Inspect the callbacks built from this exact object using `ToolCallbacks.from(...)`. Do not place `returnDirect` on DTOs or services that are not registered as tools.

### Programmatic `MethodToolCallback`

~~~java
Method method = ReflectionUtils.findMethod(
        ExportTools.class, "downloadReport", String.class);

ToolCallback callback = MethodToolCallback.builder()
        .toolDefinition(ToolDefinitions.builder(method)
                .description("Return report content by ID")
                .build())
        .toolMethod(method)
        .toolObject(new ExportTools())
        .toolMetadata(ToolMetadata.builder()
                .returnDirect(true)
                .build())
        .build();
~~~

For manually constructed callbacks, `returnDirect` must be placed in `ToolMetadata` on the builder. Putting "return directly" in the `ToolDefinition` description alone does not flip the technical flag.

### Programmatic `FunctionToolCallback`

~~~java
public record ReportRequest(String reportId) {
}

ToolCallback callback = FunctionToolCallback
        .builder("downloadReport", (ReportRequest r) -> "REPORT:" + r.reportId())
        .description("Fetch report content by ID")
        .inputType(ReportRequest.class)
        .toolMetadata(ToolMetadata.builder()
                .returnDirect(true)
                .build())
        .build();
~~~

`ReportRequest` and `ExportTools` are illustrative fixtures. At runtime, verify `callback.getToolMetadata().returnDirect()` right after building and before registering with `ChatClient`. Do not confuse a `FunctionToolCallback` constructor with a `@Tool` method annotated elsewhere in source: they are separate callback objects whose metadata can differ.

## 6. Biggest Trap: Multiple Tool Calls in the Same Model Response

Spring AI evaluates `returnDirect` **across the entire batch of tool calls requested by the model in the same turn**, rather than deciding per individual call and stopping upon hitting one direct tool.

Suppose the model requests two tools at once:

| Tool Call | `returnDirect` | Outcome for the Whole Batch |
|---|---|---|
| `downloadReport` | `true` | Not enough to return direct |
| `getReportMetadata` | `false` | Entire batch is non-direct |

Result: both tool calls run per manager rules, tool results are returned to the model, and the loop continues. This is **intentional by design**, not the annotation breaking.

### Aggregation Rule

~~~text
If the model returns 1 tool call:
    batch returnDirect = that tool's returnDirect

If the model returns N tool calls in the same iteration:
    batch returnDirect = AND(returnDirect of every called tool)

Even a single tool with returnDirect = false:
    batch returnDirect = false
    => tool results are sent back to the model
~~~

Do not confuse two consecutive model turns with a single batch of multiple tool calls. When turn 1 has a single direct tool and runs, the advisor stops the loop. Conversely, if the model emits three tools in **one response**, all three metadata flags are combined.

### How to Handle When You Want a Tool to Stop the Loop

1. If all outputs can be returned verbatim to the caller, consider setting `returnDirect=true` on every tool in the group after defining the multi-result format.
2. If an auxiliary tool only prepares data, design a use-case-level tool that performs the reads/joins in the service and returns one consolidated result.
3. If the model must interpret the combined output, set `returnDirect=false` and let the model continue; do not force `returnDirect` toward contradictory goals.
4. If you need a custom stop rule (e.g., stop when a specific tool succeeds regardless of other tools), that is a **custom orchestration policy**, not default `returnDirect` behavior. When redesigning, account for side effects, call limits, and execution order.

Do not rewrite tool descriptions to say "please call only one tool at a time" and treat that as a guarantee. The model can still emit multiple tool calls; safety rules must live in the application and be tested against real response shapes.

### Batches With Rejected or Confirmation-Pending Tools

In Spring AI 2.1.0, `requiresConfirmation` is a separate mechanism. If any tool call in a batch requires human approval, `ToolCallingManager` pauses the entire batch before executing. After resuming, if any tool was denied, the batch will not return direct as a fully approved batch would.

Therefore:

- **Before tools run:** never use `returnDirect` to explain why the loop paused.
- **After approval:** inspect `ToolExecutionResult.returnDirect()` on the post-resume execution.
- **After denial:** handle the denial message per policy; never force a direct return of an unexecuted result.

## 7. Check `ToolCallingAdvisor` and Execution Mode

Having valid metadata on the tool is only a necessary condition. Execution must also flow through the orchestrator that checks the flag.

### Default `ChatClient`

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(new ReportTools())
        .build();

String result = chatClient.prompt()
        .user("Fetch report R-100")
        .call()
        .content();
~~~

By Spring AI 2.1.0 design, `ChatClient` auto-registers `ToolCallingAdvisor` unless disabled or replaced. When the callback has `returnDirect=true` and the model invokes only that callback in the turn, `ToolCallingAdvisor` executes it, checks `ToolExecutionResult.returnDirect()`, stops the loop, and returns the tool output as the `ChatResponse` generation content.

This **does not** mean the `String` result travels untouched over the network to a browser. Controllers, SSE adapters, DTO mappers, or frontends may still alter, encode, trim, or omit fields. When debugging, separate what `ChatClient` returns from what the end user sees.

### Check for a Custom `ToolAdvisor`

Spring AI 2.x enforces a rule of one `ToolAdvisor` per advisor chain. If the application uses a custom `ToolAdvisor`, `ToolSearchToolCallingAdvisor`, or a `ToolCallingAdvisor` subclass, inspect the exact implementation running:

- Does it call `ToolCallingManager.executeToolCalls`?
- Does it check `ToolExecutionResult.returnDirect()` before the next model round?
- Do `doBeforeCall`/`doAfterCall` or `doFinalizeLoop` hooks transform the response?
- Does an advisor outside the loop modify the final `ChatClientResponse`?
- Does a setting disable auto-registration or swap in a different orchestration loop?

When a custom loop intentionally ignores `returnDirect`, changing the method annotation cannot fix it. Adjust the policy where `ToolExecutionResult` is consumed.

### A Direct Java Call Does Not Trigger `returnDirect`

~~~java
String raw = reportTools.fetchReport("R-100");
~~~

This line is just a Java method invocation. The `@Tool` annotation does not intercept normal Java control flow. Similarly:

~~~java
String raw = callback.call("{\"reportId\":\"R-100\"}");
~~~

This is direct `ToolCallback` execution returning a `String`. There is no model loop to terminate. Such tests are great for verifying result conversion, yet they do not prove `ToolCallingAdvisor` honors `returnDirect`.

## 8. When Orchestrating `ChatModel` Manually, Check `ToolExecutionResult`

In Spring AI 2.1.0, `ChatModel.call(prompt)` does not execute tools automatically. An application can write its own loop; that loop itself must honor `returnDirect`:

~~~java
ChatModel model = ...;
ToolCallingManager manager = ToolCallingManager.builder().build();

ToolCallback[] callbacks = ToolCallbacks.from(new ReportTools());
ChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .build();

Prompt prompt = new Prompt("Fetch report R-100", options);
ChatResponse response = model.call(prompt);

while (response != null && response.hasToolCalls()) {
    ToolExecutionResult execution =
            manager.executeToolCalls(prompt, response);

    if (execution.returnDirect()) {
        // Do not call the model again. Return results directly to caller.
        List<Generation> directGenerations =
                ToolExecutionResult.buildGenerations(execution);
        return new ChatResponse(directGenerations);
    }

    prompt = new Prompt(execution.conversationHistory(), options);
    response = model.call(prompt);
}

return response;
~~~

`model`, `manager`, and `return` are shown as the body of a service method returning `ChatResponse`. The key step is **checking `execution.returnDirect()` right after `executeToolCalls` and before building a new model request**.

### Wrong Example: Always Calling the Model After Tools

~~~java
while (response.hasToolCalls()) {
    ToolExecutionResult execution =
            manager.executeToolCalls(prompt, response);

    // Wrong: ignores execution.returnDirect()
    prompt = new Prompt(execution.conversationHistory(), options);
    response = model.call(prompt);
}
~~~

Here every tool result—even direct ones—goes back to the model because application code unconditionally loops. Adding `@Tool(returnDirect=true)` does not alter this `while` loop.

### Do Not Return `conversationHistory` Assuming It Is Final Text

`ToolExecutionResult.conversationHistory()` is a list of messages including dialogue and tool responses. It is not automatically an HTTP response body or user-facing `String`. When returning a `ChatResponse`, Spring AI provides `ToolExecutionResult.buildGenerations(execution)` to turn tool results into generations.

If an external API needs a dedicated DTO, define explicitly how to extract authorized, validated content from the tool results. Never just grab the last message and force it into a `String` when a batch may contain multiple outputs or carry essential metadata such as tool-call IDs.

### With `ChatClient` When Auto `ToolAdvisor` Is Off

If using `ChatClient` while managing tool execution yourself via `AdvisorParams.toolCallingAdvisorAutoRegister(false)`, apply the same rules:

1. Inspect the full `ChatClientResponse` or `ChatResponse` for `hasToolCalls`.
2. Pass the matching `Prompt` and response to `ToolCallingManager`.
3. If `ToolExecutionResult.returnDirect()` is `true`, stop and return directly.
4. Only when `false`, pass `conversationHistory` into the next turn's prompt.

Never issue a follow-up prompt missing tool-call history or lacking the needed tool callbacks, as the provider may reject it or the model will miss the executed results.

## 9. Return Direct and Result Formatting

Tool outputs are always converted to a `String` for the tool-calling protocol by `ToolCallResultConverter`. The default converter relies on Jackson to serialize Java results. This has two consequences:

- If a tool returns a DTO, the caller may see a raw JSON result instead of natural-language prose.
- If a tool returns a `String` or custom format, inspect the actual output at the callback boundary; do not guess quotes, escape sequences, or whitespace from the Java return type.

Example:

~~~java
public record ReportPayload(
        String reportId,
        String status,
        List<String> sections) {
}

@Tool(
        description = "Return report data for client display",
        returnDirect = true)
ReportPayload getReport(String reportId) {
    return reportService.readAuthorized(reportId);
}
~~~

Setting `returnDirect` does not automatically turn `ReportPayload` into Markdown or a localized summary. It returns the serialized tool result produced by the configured converter. If the UI expects JSON with a stable schema, design the DTO and test the converter; if the UI expects readable prose, return a formatted `String` or configure an appropriate custom `ToolCallResultConverter`.

### Do Not Toggle `returnDirect` to Fix Serialization Bugs

If a tool result "looks" malformed, inspect:

1. The method or `Function` callback return type.
2. The active `ToolCallResultConverter`.
3. The actual `callback.call(json)` output.
4. The `ChatResponse` generation content after `ToolCallingAdvisor`.
5. Whether an API/controller serializes or wraps the result a second time.

For example, a controller might return:

~~~java
return Map.of("answer", chatClient.prompt().user(question)
        .call().content());
~~~

The HTTP response is then JSON with an `answer` field, even though `ChatClient` returned direct. That is application response formatting, not a Spring AI bug.

### Return Direct Does Not Mean "Zero Tokens"

The model must still be invoked **at least once** to choose the tool and generate arguments. `returnDirect` skips the model continuation **after** tool execution when eligible—not the initial model call. Seeing one model request before the tool executes is completely normal.

## 10. Streaming: Inspect the Final Aggregated Result, Not Just Raw Chunks

In `ChatClient` streaming, `ToolCallingAdvisor` also supports `returnDirect`. However, streams emit multiple `ChatResponse` chunks, and providers may stream argument fragments before a complete tool call exists.

Common observation pitfalls:

| Symptom | Explanation |
|---|---|
| UI sees no intermediate tool-call chunks | `ToolCallingAdvisor` may filter tool-call chunks from the caller stream; an advisor inside the loop sees each iteration |
| UI sees partial arguments and assumes execution happened | Partial `ToolCallPart` is not a complete tool call; manager processes only completed calls |
| Stream cancels before tool result | Cancellation can prevent subscribers from receiving the final generation |
| Tool runs yet frontend shows nothing directly | SSE mapper forwards only text or skips the chunk type carrying the result |
| Model call count is unclear | One user turn can span multiple model iterations; log per iteration and per tool call |

When debugging, try the blocking path first:

~~~java
ChatResponse response = chatClient.prompt()
        .user("Fetch report R-100")
        .tools(new ReportTools())
        .call()
        .chatResponse();

System.out.println(response.getResult().getOutput().getText());
~~~

If the blocking path returns the exact tool output without model continuation while streaming/UI misbehaves, the bug likely lives in the streaming aggregator, subscriber, or response transformer rather than `@Tool` metadata.

With streaming:

~~~java
Flux<ChatResponse> chunks = chatClient.prompt()
        .user("Fetch report R-100")
        .tools(new ReportTools())
        .stream()
        .chatResponse();

return chunks;
~~~

This snippet lives inside a controller/service returning a `Flux`. When the UI needs only text, `stream().content()` works, yet during diagnostics inspect full `ChatResponse` objects so you do not miss finish reasons, tool-call parts, or related metadata.

### Manual Streaming Must Aggregate Before Checking `returnDirect`

If orchestrating `ChatModel.stream` or `ChatClient.stream` with `ToolAdvisor` disabled, never check `hasToolCalls` on individual chunks. In Spring AI 2.1.0, `ChatClientMessageAggregator` / `MessageAggregator` aggregates an iteration's response before invoking `ToolCallingManager`. After `manager.executeToolCalls`, check `returnDirect` just like the blocking path before starting another model stream.

Never execute callbacks from incomplete JSON argument fragments. A partial `ToolCallPart` may lack an ID, name, or closing JSON braces; executing early can cause erroneous or duplicate side effects.

### Return Direct Does Not Guarantee the Client Is Still Connected

A tool may start running before an SSE subscriber cancels. Therefore:

- Cancelling a subscription does not roll back a tool.
- Returning direct does not automatically abort transactions or trigger compensation.
- If a tool causes side effects, the application service needs idempotency, operation state, and status lookup.
- For work that must finish after client disconnect, run a durable job/workflow and return an operation ID instead of coupling tool execution to the SSE connection.

## 11. Differences Across Spring AI Versions

Spring AI 1.x and 2.x use different orchestration mechanisms. Reading mismatched documentation can lead to "valid" configuration that does nothing.

| Version | Who Owns the Default Tool Loop? | Where to Check `returnDirect` |
|---|---|---|
| Spring AI 1.x | Internal `ChatModel` tool execution loop per version options | `ToolCallback` metadata and manager/model internal execution behavior |
| Spring AI 2.0/2.1 | `ToolCallingAdvisor` inside `ChatClient` | `ToolMetadata` → `ToolExecutionResult.returnDirect` → `ToolCallingAdvisor` |
| Spring AI 2.x using direct `ChatModel` | Application must orchestrate itself | Your custom loop must check `execution.returnDirect` |

In 1.x, you may encounter examples using `internalToolExecutionEnabled(false)` to turn off auto tool execution. In 2.x, the per-`ChatModel` internal execution loop was removed; do not treat that old flag as a fix for `ToolCallingAdvisor`'s `returnDirect`.

Confirm your actual version via dependency management and matching docs. For Spring AI 2.1.0, review `returnDirect`, `requiresConfirmation`, and batch support together. When comparing 1.0, 1.1, 2.0, and 2.1, run version-specific tests rather than assuming a property behaves identically.

## 12. Quick Evidence-Chain Diagnosis

Instead of changing multiple things at once, gather evidence in sequence:

~~~mermaid
flowchart TD
    A[Tool does not return direct as expected] --> B{Did tool callback actually run?}
    B -- No --> C[Check model tool call, ChatModel vs ChatClient, ToolAdvisor]
    B -- Yes --> D{Runtime callback returnDirect = true?}
    D -- No --> E[Check annotation, factory, Function callback, wrapper]
    D -- Yes --> F{Batch has more than one tool call?}
    F -- Yes --> G{Do all tools have returnDirect=true?}
    G -- No --> H[Expected behavior: whole batch sent to model]
    G -- Yes --> I[Check ToolExecutionResult.returnDirect]
    F -- No --> I
    I --> J{execution.returnDirect true?}
    J -- No --> K[Check confirmation, error, custom manager, policy]
    J -- Yes --> L{Was model called again?}
    L -- Yes --> M[Manual loop/custom advisor ignored flag]
    L -- No --> N[Check result converter, ChatResponse, stream/UI mapping]
~~~

Minimum evidence checklist for a failure:

1. Exact Spring AI version.
2. Entry point: `ChatClient.call()`, `ChatClient.stream()`, or `ChatModel.call()/stream()`.
3. Presence of `ToolCallingAdvisor`, `ToolSearchToolCallingAdvisor`, or a custom `ToolAdvisor`.
4. Tool names offered to the model in the request.
5. How many tool calls the model returned in the same response.
6. `getToolMetadata().returnDirect()` on each actual runtime callback.
7. Whether `ToolCallingManager` executed each call successfully.
8. `ToolExecutionResult.returnDirect()` at the manager boundary.
9. Model call count before and after execution.
10. Raw tool result `String`, `ChatResponse` generation text, and final HTTP/SSE payload.

Whenever evidence is missing or fails at one step, narrow the search there first. For instance, if callback metadata is `false`, do not investigate streaming yet. If `execution.returnDirect` is `true` while code calls the model again, do not tweak annotations.

## 13. Direct Unit Tests to Rule Out Metadata Bugs

The first test needs no live model. Build `ToolCallback` instances from a `@Tool` fixture and assert metadata:

~~~java
class ReturnDirectToolTest {

    @Test
    void annotationIsReflectedInToolMetadata() {
        ToolCallback[] callbacks = ToolCallbacks.from(new ReportTools());

        ToolCallback callback = Arrays.stream(callbacks)
                .filter(c -> "fetchReport".equals(
                        c.getToolDefinition().name()))
                .findFirst()
                .orElseThrow();

        assertThat(callback.getToolMetadata().returnDirect()).isTrue();

        String output = callback.call("{\"reportId\":\"R-100\"}");
        assertThat(output).contains("REPORT:R-100");
    }
}
~~~

This example uses JUnit Jupiter and AssertJ; add the corresponding imports in real test files. Asserting `callback.call` only proves the method and result converter work—it **does not prove the model loop stopped**.

### Testing a Multi-Tool Batch With the Manager

A deterministic test can build a fake `ChatResponse` with two tool calls. Use a real `ToolCallingManager` with fixture callbacks, without any `ChatModel`:

~~~java
class BatchTools {

    @Tool(returnDirect = true)
    public String getReport() {
        return "REPORT";
    }

    @Tool
    public String getMetadata() {
        return "METADATA";
    }
}

@Test
void mixedBatchMustContinueToModel() {
    ToolCallback[] tools = ToolCallbacks.from(new BatchTools());

    ChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(tools)
            .build();

    Prompt prompt = new Prompt("Fetch report and metadata", options);

    AssistantMessage toolCalls = AssistantMessage.builder()
            .toolCalls(List.of(
                    new AssistantMessage.ToolCall(
                            "c1", "function", "getReport", "{}"),
                    new AssistantMessage.ToolCall(
                            "c2", "function", "getMetadata", "{}")))
            .build();

    ChatResponse requested = new ChatResponse(
            List.of(new Generation(toolCalls)));

    ToolCallingManager manager = ToolCallingManager.builder().build();
    ToolExecutionResult executed =
            manager.executeToolCalls(prompt, requested);

    assertThat(executed.returnDirect()).isFalse();
}
~~~

Here `getReport` has `returnDirect=true`, while `getMetadata` defaults to `false`. Therefore the manager must return `returnDirect=false` for the entire batch. A companion test marks both methods `@Tool(returnDirect=true)` and asserts `executed.returnDirect()` is `true`.

To keep tests independent of providers, construct assistant tool-call messages using the constructor for your exact version. Spring AI 2.1.0 uses `AssistantMessage.ToolCall(id, type, name, arguments)`, typically with type `function`.

### Testing a Single Direct Tool

~~~java
@Test
void aSingleDirectToolReturnsDirect() {
    ToolCallback[] tools = ToolCallbacks.from(new ReportTools());

    ChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(tools)
            .build();
    Prompt prompt = new Prompt("Fetch report R-100", options);

    AssistantMessage oneCall = AssistantMessage.builder()
            .toolCalls(List.of(new AssistantMessage.ToolCall(
                    "c1", "function", "fetchReport",
                    "{\"reportId\":\"R-100\"}")))
            .build();

    ChatResponse requested = new ChatResponse(
            List.of(new Generation(oneCall)));

    ToolExecutionResult executed = ToolCallingManager.builder()
            .build()
            .executeToolCalls(prompt, requested);

    assertThat(executed.returnDirect()).isTrue();
    assertThat(ToolExecutionResult.buildGenerations(executed))
            .isNotEmpty();
}
~~~

This test proves the manager runs the callback and computes the direct flag accurately. It still does not prove `ChatClient`/Advisor stops calling the model; for final proof, add an integration test using a scripted/fake `ChatModel` and count invocations.

## 14. Integration Test: Count Model Calls

Configure a scripted fake `ChatModel`:

- **First call:** returns an `AssistantMessage` containing one `fetchReport` tool call.
- **Second call (if reached):** returns `"MODEL CONTINUED"`.

Run `ChatClient` with `ToolCallingAdvisor` and `ReportTools`:

~~~java
String answer = ChatClient.create(scriptedChatModel)
        .prompt("Fetch report R-100")
        .tools(new ReportTools())
        .call()
        .content();

assertThat(scriptedChatModel.callCount()).isEqualTo(1);
assertThat(answer).contains("REPORT:R-100");
~~~

`scriptedChatModel` is a custom test fake returning scripted responses in sequence, not a built-in Spring AI class of that name. For reliable tests:

1. Always have the fake emit the tool call on round 1 rather than letting a live model decide.
2. Record every invocation of `ChatModel.call`.
3. When `returnDirect=true` with one tool call, call count must equal 1.
4. Flip the tool flag to `false` and re-run: model continuation should produce call count 2 and final answer `MODEL CONTINUED`.
5. Add a non-direct tool to the batch: it must also trigger the second model round.
6. Test both `ChatClient.call` and `ChatClient.stream` if your app supports streaming.

Instead of a custom fake `ChatModel`, you can use Mockito with an `Answer` returning the first and second `ChatResponse`, stubbing the exact `ChatModel` API for your project version. Never rely on a live model provider for round-counting tests, as the provider might skip the tool call and make tests flaky.

## 15. Errors, Confirmation, and Side Effects Can Mask Symptoms

### A Tool Exception Is Not a Valid Tool Result

A `ToolCallback` can throw `ToolExecutionException` or fail JSON parsing. `ToolExecutionExceptionProcessor` in `ToolCallingManager` decides whether to throw out to the caller or place the error into a tool response for the model to handle. Thus, seeing another model call after a failure does not necessarily mean `returnDirect` was ignored; verify first whether the callback actually succeeded.

Never enable `returnDirect` to hide business errors, and never return `"SUCCESS"` merely because the framework expects a `String`. For tools with side effects, store operation state and enforce idempotency to prevent duplicate runs after timeouts.

### `requiresConfirmation` Runs Before the Callback

When a tool requires confirmation, `ToolCallingManager` can pause the entire batch for user approval. While paused, there is no tool result to return direct. If the app calls only `.call().content()`, the paused reply may appear empty or incomplete. Use `.call().chatResponse()` and `ToolCallDecisions.awaitingDecision(response)` to detect pending approval.

Once resumed with valid decisions, the `ToolExecutionResult` of the approved batch determines whether to return direct. A denied tool keeps the batch from returning direct under Spring AI 2.1.0 rules.

### Return Direct Does Not Bypass Security

`returnDirect` is not a shortcut around authorization, confirmation, validation, quotas, or audits. Moreover, bypassing model continuation can pass raw outputs straight to the API caller; sanitize sensitive data and enforce permissions before running the tool.

If a tool returns third-party HTML, Markdown, or URLs, the client must treat the content according to its trust level and defend against injection/XSS. Skipping the model does not make output inherently safe to render verbatim.

## 16. Diagnostic Logging Without Leaking Information

`returnDirect` saves a model call, yet troubleshooting becomes hard if you do not know which callbacks actually executed. Log minimal fields per user turn:

| Observation Field | Example | Purpose |
|---|---|---|
| `runId` / trace ID | opaque identifier | Correlate model invocation with callback |
| framework version | 2.1.0 | Distinguish 1.x vs. 2.x behavior |
| entry point | `ChatClient.call` / `stream` / `ChatModel.call` | Identify loop owner |
| `modelIteration` | 1, 2, ... | See whether continuation happened |
| `toolCallId` + `toolName` | `c1` / `fetchReport` | Distinguish calls sharing a tool name |
| `toolCountInResponse` | 1 or 2 | Spot mixed-direct batches |
| `callbackDirect` | true/false | Flag on actual runtime `ToolCallback` |
| `executionDirect` | true/false | `ToolCallingManager` decision |
| `executionOutcome` | success / denied / failed | Separate errors from valid outputs |
| `finalSource` | model / direct tool result | Verify where output came from |

For metrics, never place raw JSON arguments, tool results, JWTs, tenant secrets, or user IDs into low-cardinality tags. To investigate a specific request, use access-controlled traces/logs with proper retention.

When benchmarking latency, measure both model call count and end-to-end latency from request start to final response. A successful direct return still pays tool execution time, serialization, and controller networking. Never conclude `returnDirect` failed solely because overall latency barely dropped.

### Safe Log Message Pattern

~~~text
tool_iteration runId=... iter=1 toolCalls=2
tool_dispatch   runId=... tool=getReport       direct=true  outcome=success
tool_dispatch   runId=... tool=getMetadata     direct=false outcome=success
tool_execution  runId=... groupDirect=false
model_iteration runId=... iter=2
~~~

In this scenario, the second model turn is **expected** because the batch has mixed direct flags. Logging only `getReport.direct=true` and blaming the framework would be the wrong conclusion.

## 17. Essential Regression Test Suite

| Case | Expected Outcome |
|---|---|
| Single `@Tool(returnDirect=true)` called | Tool runs; manager `direct=true`; no model continuation |
| Default `@Tool` (`false`) | Tool runs; manager `direct=false`; model may continue |
| Batch of two tools both `direct=true` | Manager `direct=true` for whole batch |
| Batch with one `true`, one `false` | Manager `direct=false`; entire batch returns to model |
| Model calls no tool | Model answer returned; `returnDirect` has no effect |
| Direct `ChatModel` without manager | Only tool-call request returned; callback does not run |
| Manual loop checks `result.returnDirect()` | Stops cleanly after direct result |
| Manual loop forgets flag check | Test catches unintended extra model call |
| Programmatic `FunctionToolCallback` missing metadata | `getToolMetadata().returnDirect()` is not `true` |
| Wrapper callback fails to delegate metadata | Contract test detects lost flag |
| Callback fails argument parsing | Error path is not treated as direct success |
| Tool requires confirmation | Pauses before execution; handled separately |
| Batch has one denied tool on resume | Does not return direct like fully approved batch |
| Stream completes | Tool result surfaces cleanly after aggregation |
| Stream cancelled mid-way | Never assumes tool rolled back or client received final |
| Controller wraps `ChatResponse` | Distinguishes result conversion from response DTO |
| Tool returns DTO | Checks JSON string and client parser |
| Tool has side effects | Permissions/idempotency remain enforced |
| Spring AI version upgrade | Re-run contract tests for metadata, manager, and advisor |

### Testing a Custom Wrapper That Drops Metadata

A monitoring wrapper around a tool can easily break `returnDirect` if it forgets to delegate `ToolMetadata`:

~~~java
public final class LoggedToolCallback implements ToolCallback {

    private final ToolCallback delegate;

    public LoggedToolCallback(ToolCallback delegate) {
        this.delegate = delegate;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    @Override
    public String call(String input) {
        return delegate.call(input);
    }

    @Override
    public String call(String input, ToolContext context) {
        return delegate.call(input, context);
    }
}
~~~

If the wrapper omits `getToolMetadata` or always returns default `ToolMetadata`, the tool keeps its name and schema while `returnDirect` silently flips from `true` to `false`. Key assertion:

~~~java
ToolCallback original = ToolCallbacks.from(new ReportTools())[0];
ToolCallback wrapped = new LoggedToolCallback(original);

assertThat(wrapped.getToolDefinition())
        .isEqualTo(original.getToolDefinition());
assertThat(wrapped.getToolMetadata().returnDirect())
        .isEqualTo(original.getToolMetadata().returnDirect());
~~~

Also test the wrapper's `returnDirect` behavior inside a mixed tool-call batch, because metadata bugs may only appear when the manager evaluates the full batch.

## 18. Hands-On Exercise: Reproduce and Fix Four Incidents

Create three tools:

1. `fetchReport(reportId)`, `returnDirect=true`, read-only access to an existing report.
2. `getReportMetadata(reportId)`, `returnDirect=false`, returns author and creation date.
3. `exportReport(reportId)`, `returnDirect=true`, protected by an access-control service.

Perform these steps:

1. Build `ToolCallbacks.from(...)` and assert each tool's metadata.
2. Use a fake `ChatModel` returning a single `fetchReport` tool call, verifying `ChatClient` calls the model only once.
3. Use a fake returning both `fetchReport` + `getReportMetadata` in the same turn, verifying model continuation still runs.
4. Change `getReportMetadata` to `direct=true` and verify manager `direct=true` for the batch.
5. Call `ChatModel.call` directly and observe only a tool-call request; add a manager loop and `if (result.returnDirect())`.
6. Intentionally remove `if (result.returnDirect())` and re-run so tests catch the redundant model call.
7. Wrap `exportReport` in a broken wrapper that omits `ToolMetadata`; observe test failure, then fix the wrapper so the test passes.
8. Test a DTO response containing JSON and verify the controller does not double-serialize into the wrong format.
9. Switch to streaming, verify results after aggregation, and handle subscriber cancellation.
10. Add `requiresConfirmation` to `exportReport` and verify paused replies separately from direct results.

Record for every test case: model call count, tool calls in the batch, callback metadata, `ToolExecutionResult.returnDirect`, raw tool result, final `ChatResponse`, and any error. Consider the issue resolved only when metrics deterministically explain why the loop stopped or continued.

## 19. Pre-Conclusion Checklist Before Blaming Return Direct

- [ ] Confirmed exact Spring AI version (1.x vs. 2.0/2.1).
- [ ] Model actually returned a tool call matching the target callback name.
- [ ] The runtime callback is the exact one registered on the request, not a namesake elsewhere.
- [ ] Inspected `getToolMetadata().returnDirect()` on the actual callback.
- [ ] `@Tool` or programmatic builder explicitly sets `returnDirect=true`.
- [ ] Wrappers/adapters delegate `ToolDefinition`, `ToolMetadata`, and both `call` overloads.
- [ ] If multiple tool calls appear in one response, all of them have `direct=true`.
- [ ] Not confusing direct `ChatModel` with auto-orchestrating `ChatClient`.
- [ ] `ToolCallingAdvisor` is active and not unintentionally disabled or replaced.
- [ ] Custom `ToolAdvisor`/manual loops check `ToolExecutionResult.returnDirect()`.
- [ ] Confirmation pauses and error paths are separated from successful execution.
- [ ] If paused for approval, resume output is handled by its dedicated rules.
- [ ] In streaming, tool calls aggregate completely before dispatch and subscribers do not drop final results.
- [ ] `ToolCallResultConverter`, `ChatResponse`, controller, and UI responsibilities are kept distinct.
- [ ] Counted actual model calls instead of guessing from response text.
- [ ] Direct callback tests, manager tests, and fake-model advisor integration tests are in place.
- [ ] Return direct never weakens authorization, confirmation, auditing, or idempotency.
- [ ] Logs/metrics filter sensitive info and never emit raw tool arguments.

**Conclusion:** when `returnDirect` fails to take effect as expected, the four most diagnostic questions are: **(1)** did a tool call actually occur, **(2)** does the executed `ToolCallback` have `direct=true` metadata, **(3)** do all tool calls in the same turn have `direct=true`, and **(4)** does the loop owner respect `ToolExecutionResult.returnDirect`? If all four hold yet output still looks unexpected, inspect result conversion, streaming, and the API/UI rendering layer. Pinpointing the exact boundary lets you fix the bug without breaking tool contracts or introducing unintended side effects.

## References

- [Spring AI 2.1.0 — Tool Calling: Return Direct, ToolMetadata, Result Conversion](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor: Return Direct, Ordering, and Auto-Registration](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — ChatModel Tool Calling: ToolExecutionResult in Manual Loops](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.0 — Tool Call Confirmation: Pause, Resume, and Return Direct](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1.x API — ToolMetadata and returnDirect()](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/metadata/ToolMetadata.html)
- [Spring AI 2.1.x API — ToolExecutionResult and buildGenerations()](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolExecutionResult.html)
- [Spring AI 2.1.x API — @Tool annotation](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/annotation/Tool.html)
