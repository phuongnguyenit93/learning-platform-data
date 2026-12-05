# Checking Tool Calling Support for Models and Providers

In a Spring AI application, declaring a `@Tool` method, creating a `ToolCallback`, and passing them to `ChatClient` only **provides the tools**. For a tool call to actually happen, the model must understand the tool definition, the model provider service must accept that information, the model must return a valid tool call request, and the application must execute the request. Therefore, the question “does this provider support tool calling?” is not enough to decide whether a business integration will work.

This lesson uses **Spring AI 2.1.0** as the API baseline. After this lesson, you will be able to read provider support tables accurately, design a direct probe against a specific model/deployment, distinguish compatibility errors from orchestration errors, and make well-founded decisions to use or replace a model.

## 1. Understanding What “Tool Calling Support” Actually Means

A tool calling turn follows this basic flow:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring AI Application
    participant M as Model via Provider API
    participant S as Business Service
    U->>A: Ask inventory for SKU-8473
    A->>M: Prompt + readInventory definition and JSON Schema
    M-->>A: Request readInventory({"sku":"SKU-8473"})
    A->>S: Check permissions and query inventory
    S-->>A: Inventory result
    A->>M: ToolResponseMessage with result
    M-->>A: Final answer
    A-->>U: Return verified result
```

The model **does not directly access** databases, HTTP services, or Spring beans. It proposes tool names and arguments; the application is responsible for authenticating, calling services, handling errors, and deciding whether to send results back to the model. In Spring AI 2.x, `ChatClient` typically orchestrates this loop through `ToolCallingAdvisor` and `ToolCallingManager`.

You should verify across four independent layers:

| Verification layer | Practical question | Required evidence |
| --- | --- | --- |
| **Spring AI adapter** | Does the `ChatModel` integration for that provider support sending tools and receiving tool calls? | Version-matched Spring AI comparison table; adapter documentation. |
| **API and endpoint** | Does the endpoint, API version, gateway, or OpenAI-compatible proxy actually forward the `tools` field and return `tool_calls`? | API contract and testing against the deployed endpoint. |
| **Model/deployment** | Does the specific model ID, release, deployment region, or reasoning mode support tool use? | Model card, deployment capability list, and practical probing. |
| **Per-call features** | Does it support multiple tools, `tool_choice`, strict schema, streaming, and multi-turn loops? | Separate testing for each mode the application will use. |

**There is no universal `ChatModel` property guaranteeing that every model behind an adapter can call tools.** The “Yes” column in the Spring AI table describes *integration capability*; it is not a commitment for every model ID, API version, and compatibility gateway.

## 2. Looking Up the Spring AI 2.1.0 Support Table

The [Spring AI 2.1.0 Chat Models Comparison](https://docs.spring.io/spring-ai/reference/api/chat/comparison.html) table records tool/function calling support status by **provider integration** as follows:

| Integration group | Tool/function calling per 2.1.0 table | Additional verification needed |
| --- | --- | --- |
| OpenAI Chat Completions; OpenAI Responses API | Yes | Exact model and exact API being called; the two APIs have their own option types and behaviors. |
| Anthropic Claude; Google GenAI; Mistral AI; Amazon Bedrock Converse | Yes | Model and version supported by the provider/Bedrock; especially API-specific optional features. |
| DeepSeek, Groq, NVIDIA via OpenAI-compatible interface; MiniMax via Anthropic-compatible interface | Yes | The proxy must preserve tool definitions, arguments, and result formats; check differences across services. |
| Ollama; Qxotic jinfer (community) | Yes | Whether the actual loaded model, runtime version, and execution mode support it. |
| Perplexity via OpenAI-compatible interface | **No**, per 2.1.0 table | Do not infer “yes” merely because the endpoint accepts the OpenAI format. |

The table above is a **starting point**, not a substitute for testing the actual runtime configuration. For example, Ollama has integration support for tool calling, but a local model may not be trained to generate tool calls. Spring AI's [Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html) documentation states that **Ollama 0.2.8 or later** is required for tool calling and **0.4.6 or later** for streaming tool calling; you must still choose a model that supports this feature.

When switching from OpenAI to another provider, do not simply change the API key or `base-url` and assume that `tool_choice`, parallel calling mode, JSON Schema strictness, or streaming behavior are equivalent. OpenAI-compatible integrations may only implement a subset of the protocol.

## 3. Verification Workflow Before Choosing a Model

### Step 1 — Lock Down the Identifiers to Verify

Create a profile record for **each deployment** with at least:

```text
springAiVersion  = 2.1.0
adapter          = OpenAI Chat Completions | Anthropic | Ollama | ...
endpoint         = service name / base URL / deployment region
modelId          = exact configured model value
providerApi      = API version if required by the provider
mode             = call or stream
featuresNeeded   = tool calling, multiple tools, JSON Schema, ...
```

Specify the **exact model ID**, not just the model family name. If going through a gateway or proxy, treat the gateway as a layer to verify because it may drop fields or alter response formats.

### Step 2 — Cross-Reference Documentation from Three Parties

1. Check the `Chat Models Comparison` table and adapter page for **Spring AI 2.1.0**.
2. Check the provider's model card/API documentation for the selected **model and endpoint**; look for details on `tools`, `tool_choice`, maximum tool count, schema restrictions, and streaming.
3. For OpenAI-compatible or local services, check the gateway/runtime documentation and confirm that the actual model supports tool calling. If documentation across parties conflicts, mark the status as **unverified** and proceed to testing.

### Step 3 — Run a Read-Only Probe for Execution Evidence

Use a tool that reads mock data with easily recognizable output; avoid using tools that send emails, process payments, or modify databases for initial probing. Observe **both the tool call request and the actual callback execution**, because reading only the model's final answer can be misleading: the model might still guess a number without calling the tool.

The following example uses a configured `ChatModel` in the application and Spring AI 2.1.0's `ChatClient`. You can use the corresponding starter, such as `org.springframework.ai:spring-ai-starter-model-openai`, with Spring AI BOM 2.1.0 and the API key via an environment variable; do not hard-code keys in code.

```java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

@Service
public class ToolSupportProbe {

    private final ChatClient chatClient;

    public ToolSupportProbe(ChatModel chatModel) {
        this.chatClient = ChatClient.create(chatModel);
    }

    public ProbeResult check() {
        var probe = new InventoryProbe();

        String answer = chatClient.prompt()
                .user("Check inventory for SKU-8473 using readInventory "
                        + "before answering. State the actual quantity.")
                .tools(probe)
                .call()
                .content();

        return new ProbeResult(probe.calls(), answer);
    }

    public record ProbeResult(int executions, String answer) {}

    public static final class InventoryProbe {
        private final AtomicInteger executions = new AtomicInteger();

        @Tool(name = "readInventory",
              description = "Look up actual inventory by SKU code; call when available quantity is needed")
        public String readInventory(
                @ToolParam(description = "Product code, e.g. SKU-8473") String sku) {
            executions.incrementAndGet();

            if (!"SKU-8473".equals(sku)) {
                return "INVENTORY_PROBE:SKU_NOT_FOUND";
            }
            return "INVENTORY_PROBE:SKU-8473:available=7";
        }

        public int calls() {
            return executions.get();
        }
    }
}
```

Interpret the results as follows:

- `executions > 0` confirms that Spring AI executed the callback at least once. If the answer reflects `available=7`, the return path from the tool back to the model also worked in this case.
- `executions == 0` is **not sufficient to conclude that the model does not support tool calling**. The model may have chosen to answer directly, the prompt may be unclear, or the adapter/endpoint may not have forwarded the tool definition properly. Inspect the raw response and logs first.
- If the API returns an error, classify the error before concluding: authentication errors, quota limits, model IDs, JSON Schema issues, duplicate tool names, unsupported endpoints, or advisor configuration issues all have different symptoms.

For AOT-compiled / GraalVM native image programs, the class containing `@Tool` must be a Spring bean or registered for reflection per Spring AI guidelines. The code above is a minimal probe for a standard JVM application and is not meant as a real inventory service.

### Step 4 — Separate Tool Call Generation Testing from Execution Testing

When deep diagnosis is needed, use the low-level `ChatModel` API with **provider-specific chat options**, declare `toolCallbacks`, and inspect `ChatResponse.hasToolCalls()` along with tool call metadata (name, arguments, id). For example, use `OpenAiChatOptions` for OpenAI; do not assume options from one provider apply to another.

Important note per [Spring AI 2.1.0 ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): `ChatModel.call(...)` only returns the raw response containing the tool request; it **does not automatically execute tools**. Therefore:

| Check | Conclusion that can be drawn |
| --- | --- |
| `ChatModel` returns `hasToolCalls() == true` with valid tool name/arguments | The model and endpoint returned a tool calling request for the test case. |
| Using `ChatClient` and the callback is actually invoked | Both the tool transmission path and the application's execution mechanism ran for the test case. |
| Callback returns a result, and the model uses it to answer | The tool → model → user loop completed for the test case. |
| No tool call observed in a single run | Cannot confirm a lack of capability yet; further testing and documentation cross-checking are required. |

In Spring AI **1.x**, `ChatModel` implementations used to orchestrate the tool execution loop internally. Starting in **2.0** (including **2.1.0**), that mechanism moved to `ToolCallingAdvisor` in `ChatClient`; if you call `ChatModel` directly, the application must orchestrate the loop itself. This version difference is very easily mistaken for “the model does not support tools.”

## 4. Minimal Test Suite for a Deployment

Once the basic probe works, expand with separate test cases; each case must be observed via structured logs or tool execution counters rather than trusting the model's self-reported answer.

| Test case | Sample input | Passing criteria | Classification when failing |
| --- | --- | --- | --- |
| No tool needed | “Hello” when an inventory-reading tool is attached | Answers normally without calling the tool unnecessarily. | Wrong tool selection or unsuitable prompt/tool description. |
| One tool needed | “What is the inventory for SKU-8473?” | Calls `readInventory` with the right SKU argument; answer relies on tool data. | Fails to emit tool call, wrong arguments, or missing loop. |
| Multiple tools in sequence | “Look up price and inventory then prepare a quote” with two mock tools | Calls all required tools and uses results from both; does not fabricate numbers. | Multi-turn orchestration limit, tool selection error, or missing history. |
| Harder schema | Enum parameters, dates, optional fields | Arguments conform to JSON Schema and pass application validation. | Schema incompatibility or model generates wrong types. |
| Streaming | Same scenario using `.stream()` | Eventually performs tool execution and produces a valid answer. | Runtime/provider supports blocking but does not yet support streaming tool calls. |
| Error result | Tool returns “SKU_NOT_FOUND” or a controlled error | Application does not fabricate data and handles errors according to policy. | Faulty error handling, model hallucination, or non-terminating loop. |
| Safety boundary | Tool with simulated permissions, missing access rights | Callback rejects based on current identity/tenant. | Application authorization bug, not evidence of whether the model supports tools. |

Do not force the model to call a tool on every question. When a provider supports **forced tool calling** (`tool_choice` or an equivalent mechanism), you can use that mode for protocol testing; however, syntax, support scope, and behavior vary across providers. **There is no single `tool_choice` property guaranteed to work across all adapters.** For production model selection, you must also measure tool selection accuracy across a representative question set, latency, cost, and stability across multi-turn calls.

In particular, “function calling support” does not automatically imply support for **parallel tool calls**, guaranteed valid JSON, strict JSON Schema mode, or partial argument streaming. These features must be tracked separately in the compatibility profile.

## 5. Reading Errors to Pinpoint Where Issues Occur

| Symptom | Possible cause | Next check |
| --- | --- | --- |
| HTTP 400/422, message about invalid `tools` or `tool_choice` | Endpoint/model does not support that field yet; or wrong provider-specific option selected. | Record endpoint, model ID, API version, field name; cross-check the API and test with a minimal tool. |
| HTTP 400 related to JSON Schema | Schema rejected by provider, incompatible required fields or data types. | Reduce schema to a single required `String`, then add structures back one by one. |
| HTTP 401/403, 404 model, or 429 | Wrong authentication, permissions, model/region name, or quota exhausted. | Check credentials, deployment, quota; do not conclude lack of tool calling. |
| Response is text-only despite passing tools | Model chose not to call; unclear prompt; proxy stripped `tools`; model lacks support. | Try a question that strictly requires external data; inspect raw request/response and documented capabilities. |
| Response has tool call but callback does not run | Calling `ChatModel` directly in 2.x; `ToolCallingAdvisor` disabled; tool name cannot be resolved. | Verify path goes through `ChatClient`, `ToolCallback` list, tool names, and advisor configuration. |
| Callback is invoked but arguments are wrong | Ambiguous tool description/schema or poor model adherence. | Use `@ToolParam`, clear Java types, validate inputs in the callback, and build edge-case tests. |
| Blocking succeeds, streaming fails | Support gap between stream and non-stream modes; runtime too old. | Check provider streaming docs and server version (especially when using Ollama). |
| Tool runs repeatedly or is called unexpectedly | Loop lacks a stop condition, misconfigured history retrieval, or ambiguous prompt/tool description. | Limit turn count, inspect multi-turn traces, apply stop policies and error handling. |

When logging traces, the most useful fields are model name, endpoint (without secrets), call/stream mode, list of allowed tool names, presence/absence of tool calls, requested tool name, callback result, and per-turn latency. **Never put API keys, personal data, or sensitive arguments into public logs**. Spring AI provides `spring.ai.tool` observability; exporting detailed arguments/results should be evaluated separately.

## 6. Connecting Test Results to Business Architecture

Suppose a customer support application must fetch orders from an internal system with tenant-based permission checks. Three decisions must be kept separate:

1. **Model selection:** Does the specific model generate the right tool calls and arguments for order lookup scenarios?
2. **Orchestration choice:** Should you use `ChatClient`/`ToolCallingAdvisor` for automatic execution, or `ChatModel` with a self-managed loop if special requirements exist?
3. **Tool authorization:** Regardless of which model is chosen, the callback must still obtain identity/tenant from a trusted application context (`ToolContext` or appropriate security context), verify per-resource permissions, validate inputs, and restrict actions.

`ToolContext` carries context intended for callbacks—it is not a place to let the model decide which tenant a user belongs to. Tools should only be exposed for requests and roles that genuinely need them; do not put every data-mutating tool into the default configuration simply because the model supports tool calling.

If the current provider/model does not support tool calling or fails the test suite, you can **choose a model verified to support it**, or **orchestrate queries via an application-controlled business flow** and feed the data to the model to synthesize the answer. In that case, do not simulate a tool call by asking the model to print JSON and blindly executing that JSON: you must still validate, authorize, and explicitly confirm the protocol before any operation.

## 7. Production Model Acceptance Checklist

- [ ] Recorded Spring AI version, adapter, provider, endpoint, API version, and **exact model ID**.
- [ ] Reviewed the Spring AI 2.1.0 capability table and official documentation for the model/deployment.
- [ ] Proved that real responses contain valid tool calls using a read-only probe.
- [ ] Proved that callbacks execute in `ChatClient` and results flow back through the loop to the model.
- [ ] Tested no-tool, single-tool, multi-turn, complex-schema, error, and streaming cases (if used).
- [ ] Distinguished protocol/model errors from advisor, authentication, and business authorization errors.
- [ ] Restricted allowed tools, verified identity in callbacks, defined stop conditions, and protected logs/traces.
- [ ] Recorded results per deployment; re-run when changing models, runtime versions, gateways, or Spring AI versions.

## Official References

- [Spring AI 2.1.0 — Chat Models Comparison](https://docs.spring.io/spring-ai/reference/api/chat/comparison.html): tool/function calling support table at the provider integration level.
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `ToolCallback`, `ChatClient`, `ToolCallingAdvisor`, security, and execution loops.
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): low-level API and application tool execution responsibilities.
- [Spring AI 2.1.0 — Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html): runtime version requirements for tool calling and streaming.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): changes in tool orchestration mechanisms from Spring AI 1.x to 2.x.
