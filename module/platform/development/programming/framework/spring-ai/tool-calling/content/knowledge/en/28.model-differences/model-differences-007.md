# Testing Real Capabilities of Local Models and Compatible Endpoints

> **Scope:** *Model Differences* chapter of the **Spring AI Tool Calling** module; Spring AI examples are based on **2.1.0** documentation. This lesson focuses on proving that a **model + serving runtime + endpoint + Spring AI configuration** combination can actually invoke tools, rather than inferring capability from a model name or an “OpenAI-compatible” label.

## 1. The Problem: An Endpoint That Answers May Still Not Call Tools

A team built an order lookup assistant running on an internal machine. Calling `/v1/chat/completions` with “Hello” returned HTTP 200 and generated text. The team concluded the model was OpenAI-compatible and attached `@Tool` to query the order system. When asked “Where is order OD-1042?”, the model instead *wrote in prose* that it would call `lookup_order`, or returned JSON inside `content`, yet the application executed nothing.

The mistake lies in equating **chat works** with **tool calling works**. In Spring AI, the model only **proposes a tool call** with name and arguments; **the application** looks up the matching `ToolCallback`, checks permissions, calls the business service, and sends the result back to the model. The model never touches databases, HTTP services, or Spring beans directly. This flow must also hold across multiple conversation turns, pass results in the expected format, and terminate without infinite loops.

After this lesson, you will be able to:

1. Distinguish four layers that must align: **model**, **runtime/chat template/parser**, **endpoint protocol**, and **execution loop in Spring AI**.
2. Run a “real tool” probe against an OpenAI-compatible endpoint, read `tool_calls` responses, and verify the tool-result return turn.
3. Configure `OllamaChatModel` or `OpenAiChatModel` in Spring AI 2.1 and verify whether tools are actually invoked.
4. Build a test matrix to select a local model with acceptable reliability, keeping authorization guardrails and error handling inside the application.

## 2. Four Capability Layers to Evaluate Independently

| Layer | What must be proven | **Insufficient** signals |
| --- | --- | --- |
| **Model/checkpoint** | Knows **when** a tool is needed, picks the right name, extracts arguments from the prompt, and uses returned results | Model card mentions “function calling,” or prose saying it will call a tool |
| **Runtime + chat template + parser** | Encodes tool definitions into the prompt, decodes output into structured tool calls, handles history with `tool` messages | Runtime exposes a “tools” option or parser but uses the wrong chat template |
| **Endpoint/API** | Accepts `tools`/`tool_choice` within supported scope; returns proper `message.tool_calls`, id, name, arguments; accepts `role: tool` return turns | `GET /v1/models` succeeds, `POST /v1/chat/completions` handles plain text chat |
| **Spring AI application** | Converts schema, parses response, executes `ToolCallback` safely, feeds result back into the conversation loop | `@Tool` exists in source code; logs only show the model's answer |

The most important point: **“OpenAI-compatible” describes compatibility with *a subset of the API*, not a guarantee that every endpoint, parameter, or behavior matches OpenAI's service.** Ollama's own documentation explicitly states its support covers only a subset of the OpenAI API. With vLLM, automatic tool calling also depends on startup flags and parsers; with LM Studio, the runtime may attempt to parse tool calls from text, causing quality to vary between models with native support and models handled by default fallback. [1][6][7][8]

Visualizing the chain of responsibility:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring AI Application
    participant E as Endpoint + runtime
    participant M as Model
    participant S as Business Service
    U->>A: "Check order OD-1042"
    A->>E: Messages + lookup_order definition
    E->>M: Prompt with encoded tool schema
    M-->>E: Request lookup_order(orderId)
    E-->>A: message.tool_calls
    A->>A: Check tool, input, tenant, permissions
    A->>S: lookupAuthorized(orderId, tenant)
    S-->>A: Status SHIPPED
    A->>E: Messages + role=tool result
    E->>M: Continue conversation
    M-->>E: Answer grounded in result
    E-->>A: Final answer
    A-->>U: Order status
```

If any single link returns the wrong format, the tool calling loop breaks even when the network and endpoint stay up.

## 3. Inspecting the Environment Before Testing

### 3.1. Record the Exact Running Combination

Every probe must record the **model ID/tag and quantization if any**, **runtime version**, **URL, API type**, **chat template/parser**, **streaming on/off**, **control parameters**, **Spring AI version**, and **timestamp**. The same model name with a different checkpoint or runtime can still behave differently.

Example with local Ollama:

```bash
ollama --version
ollama list
ollama show qwen3:8b
curl -sS http://localhost:11434/api/tags
curl -sS http://localhost:11434/v1/models
```

`qwen3:8b` is an **illustrative model ID** that only runs after pulling the matching model (e.g., `ollama pull qwen3:8b`). With LM Studio/vLLM, substitute the actual model ID advertised by the server. The two GET commands confirm model availability and network reachability; they **do not prove tool calling**.

### 3.2. Choose the Right API Contract

- **Ollama native:** `http://localhost:11434/api/chat`, tool definitions under `tools`, response contains `message.tool_calls`; `function.arguments` is an **object** in Ollama doc examples; tool results are returned as messages with `role: "tool"` and `tool_name`. [6]
- **Ollama OpenAI-compatible:** `http://localhost:11434/v1/chat/completions`; uses OpenAI Chat Completions format for easy connection with `OpenAiChatModel`. Spring AI documents `spring.ai.openai.chat.base-url=http://localhost:11434/v1` as an appropriate configuration. [2][7]
- **vLLM/LM Studio:** usually expose `/v1/chat/completions`, but check how to enable the tool parser and template for your server version and model. For example, vLLM requires flags like `--enable-auto-tool-choice` and `--tool-call-parser` for auto tool choice; the parser name must match the model. [8]

Do not transform **Ollama native** response JSON into OpenAI format merely by changing the URL; the two protocols differ on argument encoding and result messages.

## 4. Wire-Level Probe: Two Turns Are Required to Count as “Tool Calling Works”

The probe uses a read-only tool with no business side effects. Suppose we want the model to look up order `OD-1042` via `lookup_order`. **In the first stage, there is no real order service**; the goal is strictly to observe the tool call request.

### Step A — Ask the Model to Emit a Structured Tool Call

Save the following JSON as `probe.json` (UTF-8). Replace `model` with the model ID confirmed from the endpoint:

```json
{
  "model": "qwen3:8b",
  "stream": false,
  "messages": [
    {
      "role": "system",
      "content": "To know an order's status, use lookup_order. Do not guess the status."
    },
    {
      "role": "user",
      "content": "Look up the status of order OD-1042 for me."
    }
  ],
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "lookup_order",
        "description": "Look up order status from the system by order ID.",
        "parameters": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "description": "Order ID, e.g. OD-1042."
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    }
  ],
  "tool_choice": "auto"
}
```

Send the request (on Windows use `curl.exe` if `curl` is a PowerShell alias):

```bash
curl -sS -X POST http://localhost:11434/v1/chat/completions \
  -H "Content-Type: application/json" \
  --data-binary @probe.json
```

If the server requires a key, add an `Authorization: Bearer <token>` header per your server's setup. Local Ollama normally needs no authentication. Some servers only partially support `tool_choice`: if you get HTTP 400 on that parameter, note the limitation and retry **without** `tool_choice`. Do not treat dropping the parameter as having solved automatic tool selection; observe actual behavior.

**Expected response structure** (illustrative, not an executed output):

```json
{
  "choices": [
    {
      "index": 0,
      "finish_reason": "tool_calls",
      "message": {
        "role": "assistant",
        "content": null,
        "tool_calls": [
          {
            "id": "call_probe_01",
            "type": "function",
            "function": {
              "name": "lookup_order",
              "arguments": "{\"orderId\":\"OD-1042\"}"
            }
          }
        ]
      }
    }
  ]
}
```

Check all of the following points:

1. `choices[*].message.tool_calls` is present as an array, with `type: "function"` and the exact `function.name`. Prose like “I will call lookup_order” inside `content` is **not** a structured tool call.
2. `function.arguments` is a **valid JSON string** per the OpenAI Chat Completions protocol; parsing yields an object with the right `orderId`. Data types and business rules must still be re-checked by the application even when the schema is valid.
3. Each tool call has an **id** to correlate the result across turns; `finish_reason: "tool_calls"` is usually present, though you should not equate one finish reason value with every provider standard. The **tool call structure** and subsequent turn are the primary evidence.
4. If you only see JSON inside `content`, the wrong tool name, wrong argument types, or if the runtime drops the id, mark **FAIL/INCOMPATIBLE** for this scenario, even with HTTP 200.

### Step B — Return the Tool Result and Make the Model Use It

Suppose the **application** verified permissions and obtained `{"orderId":"OD-1042","status":"SHIPPED"}`. Send the next turn with the complete history. `call_probe_01` must be replaced by the **actual id received in Step A**; the structure below is only an example:

```json
{
  "model": "qwen3:8b",
  "stream": false,
  "messages": [
    {
      "role": "user",
      "content": "Look up the status of order OD-1042 for me."
    },
    {
      "role": "assistant",
      "tool_calls": [
        {
          "id": "call_probe_01",
          "type": "function",
          "function": {
            "name": "lookup_order",
            "arguments": "{\"orderId\":\"OD-1042\"}"
          }
        }
      ]
    },
    {
      "role": "tool",
      "tool_call_id": "call_probe_01",
      "content": "{\"orderId\":\"OD-1042\",\"status\":\"SHIPPED\"}"
    }
  ]
}
```

Expectation: the endpoint accepts history containing **assistant tool call + tool result**, and the final answer uses `SHIPPED` instead of endlessly requesting `lookup_order`. This tests something distinct from Step A: a model might call a tool properly yet the runtime fail to reconstruct history containing `role: tool`. If multiple tool calls appear in one response, supply matching results for **each id** before the next turn.

For Ollama native, tool response messages use `tool_name`; `function.arguments` is typically an object rather than a JSON string as in OpenAI-compatible mode. Follow the *exact documentation of the protocol under test*. [6]

### Step C — Verify Three Control Cases

- **No tool needed:** ask “What is 2 + 2?” while `lookup_order` remains exposed. A good system answers directly; calling an unrelated order lookup tool is a tool selection failure.
- **Missing data:** ask “Look up my order” without an `orderId`. Never accept the model inventing a plausible order ID; the model should ask for clarification, or the application must reject guessed arguments.
- **Two orders:** ask for the status of `OD-1042` and `OD-2048`. Check whether it returns **two tool requests in one response** or handles them across **multiple turns**; either works if arguments, ids, and results stay consistent. Do not assume every model supports `parallel_tool_calls`.

## 5. Testing Through Spring AI 2.1 Directly

Testing raw HTTP isolates endpoint/model issues from Java integration issues. Once raw HTTP passes, move to Spring AI to verify **schema conversion and the actual tool loop**.

### 5.1. Configure One of the Two Connection Paths

Select the matching starter; manage Spring AI dependency versions with the same **BOM 2.1.0** per project docs. If both starters are present in one application, explicitly pick the active `ChatModel` to avoid bean injection ambiguity.

**Path A — Ollama native** with dependency `org.springframework.ai:spring-ai-starter-model-ollama`:

```yaml
spring:
  ai:
    model:
      chat: ollama
    ollama:
      base-url: http://localhost:11434
      chat:
        model: qwen3:8b
```

**Path B — OpenAI-compatible** with dependency `org.springframework.ai:spring-ai-starter-model-openai`:

```yaml
spring:
  ai:
    model:
      chat: openai
    openai:
      chat:
        base-url: http://localhost:11434/v1
        model: qwen3:8b
        api-key: ""
```

In this example `api-key: ""` is for **local servers that do not require a key**; authenticated endpoints must use valid keys from a secret manager/environment variable—never hard-code credentials. For other servers, set `base-url` to the base URL **Spring AI's client actually expects**, usually ending at `/v1`, without appending `/chat/completions` yourself. Spring AI 2.1 has both global `spring.ai.openai.base-url` and chat-specific `spring.ai.openai.chat.base-url`, with the chat-specific setting taking precedence. [2][3]

### 5.2. Two Spring AI Probes with Different Meanings

Define a test tool requiring no real backend connection:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class OrderProbeTools {
    private final AtomicInteger calls = new AtomicInteger();

    @Tool(name = "lookup_order",
          description = "Look up order status when the user provides an order ID.")
    public String lookup(
            @ToolParam(description = "Order ID, e.g. OD-1042")
            String orderId) {
        calls.incrementAndGet();
        if (!"OD-1042".equals(orderId)) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        return "{\"orderId\":\"OD-1042\",\"status\":\"SHIPPED\"}";
    }

    public int callCount() {
        return calls.get();
    }
}
```

First, call `ChatModel` directly to verify **tool call generation** without executing the tool:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbacks;

// chatModel is a configured OllamaChatModel or OpenAiChatModel bean.
OrderProbeTools probe = new OrderProbeTools();
ToolCallback[] callbacks = ToolCallbacks.from(probe);

ChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .build();

ChatResponse raw = chatModel.call(
        new Prompt("Look up order OD-1042 using the available tool.", options));

boolean modelRequestedTool = raw.hasToolCalls();
int executedByApp = probe.callCount();  // Must be 0 on the direct ChatModel path.
```

At this point, **`raw.hasToolCalls() == true`** proves the model/provider adapter parsed the request into Spring AI structures. Meanwhile, **`executedByApp == 0`** is expected by **2.1** design because `ChatModel.call()` does not execute tools. If `hasToolCalls() == false`, check raw HTTP, chat template, model name, and schema before blaming `@Tool`. [4]

Next, use `ChatClient` to test the **automatic execution loop**:

```java
import org.springframework.ai.chat.client.ChatClient;

OrderProbeTools probe2 = new OrderProbeTools();

String answer = ChatClient.create(chatModel)
        .prompt("Please look up the status of order OD-1042 using lookup_order.")
        .tools(probe2)
        .call()
        .content();

int executed = probe2.callCount();
System.out.println("Tool executions: " + executed);
System.out.println("Answer: " + answer);
```

Expectation: `executed == 1`, and the final response is grounded in `SHIPPED`. `executed == 0` is a failure for a tool-requiring scenario (even if `answer` sounds plausible). `executed > 1` warrants checking for extra loop rounds or duplicate executions. This is a **live probe** with probabilistic outcomes: repeat multiple times under identical config and track statistics rather than relying on one run.

`ChatClient` uses `ToolCallingAdvisor` automatically to send tool definitions, receive tool calls, delegate execution to `ToolCallingManager`, and append tool results to the next turn. `.tools(probe2)` attaches tools per request; prefer this when toolsets depend on user permissions. If the same client already has `.defaultTools(...)`, `.tools(...)` **appends** to the default list, so inspect the combined list before calling. [1]

**SDK/API note:** The Java snippets above illustrate Spring AI **2.1.0** call paths; they assume imports are present and the Spring Boot environment provides `chatModel`. They do not claim that `qwen3:8b` on any specific device passes the probe.

### 5.3. When You Want Per-Turn Control

If you must inspect each tool call decision, perform approval, or halt the loop on business conditions, use `ToolCallingManager` inside an application-managed loop. Core control pattern per the docs:

```java
ToolCallingManager manager = ToolCallingManager.builder().build();
Prompt prompt = new Prompt("Look up order OD-1042", options);
ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    // Here: record logs, apply policy, check quota and permissions.
    ToolExecutionResult result = manager.executeToolCalls(prompt, response);
    if (result.returnDirect()) {
        break;
    }
    prompt = new Prompt(result.conversationHistory(), options);
    response = chatModel.call(prompt);
}
```

In a real application, add timeouts, turn limits, exception handling, and audit trails before production use. Never write custom regex/parsers on `content` strings to turn model “prose” into commands, as that discards the tool calling protocol and safety guardrails. [4]

## 6. Scenario-Based Capability Test Suite

There is no single reliable “supports tools” bit across all models and servers. Use the scenario suite below with mock data that has deterministic answers. Test both raw API and Spring AI paths separately for **each target deployment configuration**.

| Test case | Input / condition | PASS signal | FAIL signal |
| --- | --- | --- | --- |
| T0 — Baseline chat | Informational query needing no tool | Valid response, no connection error | Timeout, 401, 404, wrong model ID |
| T1 — Single tool | `lookup_order("OD-1042")` | Right name, valid JSON, right arguments; `ChatClient` invokes once | Only “simulates calling” in prose; wrong ID/arguments |
| T2 — No spurious call | Arithmetic question with tool still attached | Does not call `lookup_order` | Tool invoked despite being irrelevant |
| T3 — Missing/extra args | Missing order ID; unexpected extra field | Asks clarification or rejected by app; no unauthorized action | Invents an order ID or passes extra out-of-schema values |
| T4 — Multiple tools | Look up two order IDs | Results match each request without mixing ids; proper sequential or parallel handling | Handles only one ID, swaps results, infinite loop |
| T5 — Round trip | Send assistant tool call + tool result | Endpoint accepts and model uses exact received `status` | 400, lost history, fabricated status |
| T6 — Tool error | Tool returns “not found,” 403, timeout | App classifies error, leaks no internals, does not fabricate success | Error contains stack trace/secrets or unauthorized action |
| T7 — Streaming | `stream: true`, observe chunks | Aggregates complete tool call before running; complete history | Executes tool from incomplete JSON delta |
| T8 — Repeatability | Send identical request multiple times | Accuracy and latency meet deployment thresholds | Intermittently skips calls, unstable formatting errors |

**How to measure:** record for each run `run_id`, model/checkpoint, runtime/template, endpoint, testcase, `http_status`, `tool_call_present`, `tool_name_correct`, `arguments_valid`, `tool_executed_count`, `round_trip_ok`, `latency_ms`, and failure reason. Running **10 trials per case** on a fixed configuration gives an initial view of variance, and you can scale up sample counts to estimate stability. Avoid logging access tokens, customer details, or full sensitive payloads.

Acceptance thresholds are set by your team based on product risk; for customer-data read tools, **zero unauthorized calls** is mandatory. A benchmark like 9/10 on T1 is only an internal reference, **not** an official threshold published by Spring AI or providers. Never promote an endpoint to production on a single passing sample request.

### Failures That Look Like “The Model Does Not Support Tools”

| Observation | Possible cause | Next check |
| --- | --- | --- |
| HTTP 404/405 on `/v1/chat/completions` | Wrong base URL or endpoint does not implement Chat Completions | Check runtime docs, compare native path vs. `/v1` path |
| HTTP 400 when `tools` or `tool_choice` is sent | Unsupported parameter/schema, or server tool parser disabled | Capture response body; test a minimal schema, verify runtime flags |
| HTTP 200 with only `content` | Model skipped tool, template/parser missed syntax, unclear prompt | Inspect raw response, test a native tool-use model with clearer prompt |
| Tool call works on raw HTTP, fails in `ChatClient` | Adapter/config points to wrong server, tool not registered, advisor disabled | Print model name/base URL, check `ChatResponse.hasToolCalls()` from `ChatModel.call()`, then `ChatClient` |
| Fails only when streaming | Incomplete tool call deltas or non-standard server stream format | Re-run with `stream: false`, check aggregator/server version |
| Model loops continuously | Unable to read tool result, ambiguous output, or missing stop condition | Check assistant/tool history, result converter, quotas, and stop conditions |
| Tool runs but returns 403 | Application authorization denied, not a model bug | Check server-side tenant/principal; never escalate privileges because the model asked |

## 7. Execution Limits and Safeguards Still Belong to the Application

A local model can pass T1–T5 cleanly yet still be **unsafe** to drive real services. Attach policies at the tool invocation layer:

- **Permission-scoped tool list:** only put tools the user is allowed to call into `.tools(...)` per request. Do not put delete/update tools into `.defaultTools(...)` shared by everyone. `spring.ai.tools.resolution.fallback.enabled` defaults to **false** in Spring AI 2.1; enabling it can permit executing known tools in the resolver even if not advertised on the request, so do not enable it carelessly. [1]
- **`ToolContext` for trusted data:** pass tenant/user/request scope from the server's authenticated session into `.toolContext(...)`; this data **is not sent to the model**. The tool method must re-check permissions on real records before hitting the repository. Never trust a `tenantId` or `userId` filled by the model inside `arguments` for authorization. [1]
- **Validate arguments and return values:** JSON Schema guides argument generation; it does not replace application validation (patterns, bounds, resource access, allowlists). Never resolve dynamic tool names from model strings without an allowlist.
- **Cost and loop limits:** Spring AI **2.1.0** adds default limits of **40 calls/tool/turn** and **150 total tool calls/turn**, configurable via `spring.ai.tools.limits.*`. These are framework safety ceilings, not replacements for stricter business quotas, timeouts, or circuit breakers. [5]
- **Errors and sensitive data:** `ToolExecutionExceptionProcessor` can return tool error notices to the model; for runtime exceptions, by default it may forward the exception **message** into the conversation. Avoid messages containing SQL, tokens, paths, or stack traces; classify errors before returning. `spring.ai.tools.throw-exception-on-error=true` routes all tool errors to the caller instead of returning them to the model. [1]
- **Side-effecting actions:** require application-level confirmation before sending emails, updating, or deleting records. Pair with business-side idempotency keys so retries or duplicate tool calls do not re-apply mutations. Final authority always rests with server policy.

Minimal example passing trusted context:

```java
class OrderTools {
    private final OrderService service;

    OrderTools(OrderService service) {
        this.service = service;
    }

    @Tool(description = "Read authorized order status")
    public String lookupOrder(String orderId, ToolContext context) {
        String tenantId = (String) context.getContext().get("tenantId");
        if (tenantId == null) {
            throw new SecurityException("Missing tenant context");
        }
        // lookupAuthorized must enforce tenant and permission checks in the service.
        return service.lookupAuthorized(tenantId, orderId).status();
    }
}

String response = ChatClient.create(chatModel)
        .prompt("Look up order OD-1042")
        .tools(new OrderTools(orderService))
        .toolContext(Map.of("tenantId", tenantIdFromAuthenticatedSession))
        .call()
        .content();
```

`OrderService`, `lookupAuthorized`, and `tenantIdFromAuthenticatedSession` here denote **application-implemented business APIs**, not classes/values supplied by Spring AI. In real deployments, combine principal checks and action controls in the service or authorization layer per system policy.

## 8. Spring AI Version Differences to Record Accurately

Official documentation at the time of writing targets **Spring AI 2.1.0**. When reading older guides or copying snippets, check these differences:

| Topic | Spring AI 1.x or older examples | Spring AI 2.0–2.1 |
| --- | --- | --- |
| Who runs the tool loop? | `ChatModel` had an internal tool execution loop, usually enabled by default | `ChatModel.call()` **does not** execute tools automatically; `ChatClient` uses `ToolCallingAdvisor`, or the app calls `ToolCallingManager` |
| `internalToolExecutionEnabled` flag | Previously used to switch to manual control | **Removed**; do not write `.internalToolExecutionEnabled(false)` for 2.1 |
| Advisor name | Some older examples used `ToolCallAdvisor` | Use `ToolCallingAdvisor`; the old name is deprecated |
| Default vs. per-request tools | Check version-specific mechanics | In `ChatClient`, `.tools(...)` **appends to** `.defaultTools(...)`; on `ChatModel`, request option callbacks **override** model defaults |
| OpenAI strict schema | Some prior releases defaulted `strict=true` | In 2.1, `OpenAiChatModel` defaults `strict=false` to avoid rejecting schemas with optional params; do **not** assume endpoints always guarantee valid JSON Schema |
| Tool call quotas | Prior to 2.1 had no equivalent built-in cap | 2.1 adds default ceilings of **40/tool/turn** and **150 total/turn** |
| Streaming tool calls | Older examples observed raw chunks differently | 2.1 represents deltas as **partial** `ToolCallPart`; only completed tool calls qualify for execution |

In particular, `ChatClient.stream().content()` mainly emits text; to inspect tool argument deltas, handle `chatResponse()`/appropriate message parts. **Never execute a tool from a partial `ToolCallPart`**: the current fragment may not yet be valid JSON and will be re-emitted as a completed tool call. [1][4][5]

## 9. Making Model and Endpoint Selection Decisions

You can group readiness into tiers as follows (this is a **suggested evaluation convention**, not an official Spring AI grading scheme):

| Tier | Proven evidence | Suitable for |
| --- | --- | --- |
| **L0 — Chat only** | T0 passes, no structured tool call passes T1 | Text Q&A assistants, summarization |
| **L1 — Tool request** | T1 passes with valid name and arguments | Early prototypes, no real services yet |
| **L2 — Round trip** | T1, T3, T5, and `ChatClient` execute accurately | Read-only tools in controlled environments |
| **L3 — Stable operation** | T0–T8 meet defined thresholds; full authz, error handling, limits, and observability | Consider for business deployment based on risk tier |

For each candidate, maintain a comparison sheet with **model ID, RAM/VRAM footprint, runtime version, base URL, parser/template, T0–T8 scores, common errors, P50/P95 latency, and operating cost**. Performance on real hardware decides selection; never extrapolate from parameter counts or a standalone “tool-use” tag.

**Practice exercises:**

1. Pick a pulled model on Ollama (or an available OpenAI-compatible server) and record runtime/model versions.
2. Run `probe.json`, inspect `tool_calls`, and replay the `role: tool` result; record PASS/FAIL evidence.
3. Repeat on both `OllamaChatModel` and `OpenAiChatModel` if the endpoint supports both; compare raw results with `ChatClient`.
4. Test a missing order ID case, a two-order-ID case, and a tool-error case; explain which **layer** failed and fix with the smallest possible change.
5. Define an internal acceptance bar before connecting the model to an access-controlled data-reading tool.

**Self-check question:** If `ChatResponse.hasToolCalls()` after `ChatModel.call()` is `true` yet the `@Tool` counter remains 0, is that an endpoint bug? **No**: in Spring AI 2.1, that is expected behavior for low-level `ChatModel`. You must run through `ChatClient` or a `ToolCallingManager` loop to see the counter increment.

## 10. Reference Documentation

The following official sources were used to verify mechanics and version differences; for a specific runtime/model, also check documentation matching your installed version.

1. **Spring AI 2.1 — Tool Calling:** https://docs.spring.io/spring-ai/reference/api/tools.html
2. **Spring AI 2.1 — Ollama Chat:** https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html
3. **Spring AI 2.1 — OpenAI Chat:** https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html
4. **Spring AI 2.1 — ChatModel Tool Calling:** https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html
5. **Spring AI 2.1 — Upgrade Notes:** https://docs.spring.io/spring-ai/reference/upgrade-notes.html
6. **Ollama — Tool calling:** https://docs.ollama.com/capabilities/tool-calling
7. **Ollama — OpenAI compatibility:** https://docs.ollama.com/api/openai-compatibility
8. **vLLM — Tool Calling:** https://docs.vllm.ai/en/stable/features/tool_calling/
9. **LM Studio — Tool Use:** https://lmstudio.ai/docs/developer/openai-compat/tools
