# Model Observability: Data Limitations of Local Models and Compatible Endpoints

## 1. Why Can Telemetry Be Incomplete?

When moving from managed model APIs to models running on a personal machine, internal servers, or OpenAI-compatible gateways, an application can usually still call the model through Spring AI. However, **being able to send and receive requests does not mean having identical observability**.

One endpoint may return text and support streaming yet omit token usage. Another endpoint may return input/output token counts without rate-limit headers, cache breakdowns, reasoning metadata, or model revisions. Some runtimes report model load time and prompt evaluation duration; other servers report only total HTTP duration. Even when a field exists in the native response, the adapter might not map it into Spring AI's standard metadata.

This lesson belongs to the **Model Observability** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool-calling tests, while measuring metrics, traces, cost, and latency to isolate root causes of changes across prompt, model, and pipeline versions.

The goal is to distinguish **which fields the provider guarantees, which fields the adapter converts, which fields exist only in proprietary APIs, and which fields are omitted**. Without separating these sources, dashboards risk showing fake zeros, comparing two models under two different definitions, or drawing wrong conclusions about cost and quality.

After this lesson, you will be able to:

- Distinguish local deployment, OpenAI-compatibility, and observability support.
- Understand standard data in **ChatResponseMetadata**, **Usage**, and **ChatGenerationMetadata**.
- Read token counts, finish reasons, model identity, and runtime timings from Ollama.
- Understand the limitations of OpenAI-compatible endpoints when using **OpenAiChatModel**.
- Distinguish missing fields, zeros, fallback values, and fields not mapped by the adapter.
- Read streaming usage without double-counting chunks.
- Separate model telemetry from HTTP, GPU, CPU, memory, and infrastructure costs.
- Design contract tests to verify each server's actual capabilities.
- Combine telemetry with relevance, fact checking, and datasets to evaluate RAG pipelines.

## 2. Four Independent Capabilities: Local, Compatible, Streaming, and Observability

Spring AI 2.1.0 includes a Chat Models comparison table with separate columns for streaming, retry, observability, local deployment, and OpenAI API compatibility. These are independent capabilities; you cannot infer one column from another.

| Capability | Question to Answer | What Cannot Be Inferred |
| --- | --- | --- |
| **Local** | Can the model run on a local machine or team-managed infrastructure? | Does not mean the API returns full metrics |
| **OpenAI-compatible** | Does the service accept a subset of the OpenAI API protocol/JSON? | Does not mean all fields, options, and error semantics match OpenAI |
| **Streaming** | Can the server deliver responses in multiple chunks? | Does not mean every chunk carries usage or finish reason |
| **Observability** | Does the Spring AI adapter instrument model operations and emit metrics/traces? | Does not mean every native server field is exported |

Examples from the Spring AI 2.1.0 table:

- **Ollama** is marked as supporting local deployment, OpenAI-compatibility, streaming, and observability.
- **DeepSeek via OpenAI proxy** is marked as supporting local deployment and OpenAI compatibility in the comparison table; concrete deployment still depends on your chosen model/server.
- **Groq** is marked OpenAI-compatible rather than local deployment; **Mistral, NVIDIA, and Perplexity** can also be accessed through compatible integrations with their own limitations.
- **Amazon Bedrock Converse** has observability in the Bedrock adapter, yet it is not an OpenAI-compatible endpoint.

The table describes support levels of Spring AI integrations. It does not guarantee that every server in the same category returns identical response metadata. When deploying, inspect the model adapter, server/runtime, model version, and endpoint configuration.

## 3. Three Data Layers: Native Response, Spring AI Metadata, and Host Telemetry

~~~mermaid
flowchart TD
    SERVER["Local runtime / compatible inference server"]
    SERVER --> RAW["Native response / HTTP headers"]
    RAW --> ADAPTER["Spring AI provider adapter"]
    ADAPTER --> NORMAL["ChatResponse / Usage / Generation metadata"]
    SERVER --> HOST["Host and runtime metrics"]
    NORMAL --> APP["Application observations and metrics"]
    HOST --> APP
    RAW --> CONTRACT["Contract tests and raw fixtures"]
    CONTRACT --> APP
~~~

### 3.1. Native Response

These are the fields the server sends over HTTP or an SDK, such as:

- Ollama's **prompt_eval_count**, **eval_count**, and **done_reason**.
- **reasoning_content** from certain OpenAI-compatible inference servers.
- **thought_signature** or extra fields inside tool-call payloads.
- **load_duration**, **eval_duration**, and other runtime timings.
- Gateway-specific HTTP headers.

The native response is evidence of what the server sent. However, that data is only usable if the client/adapter retains it and the application has a way to access it.

### 3.2. Spring AI Metadata

Spring AI provides common interfaces such as:

- **ChatResponseMetadata**: response ID, model, rate limit, usage, and prompt metadata.
- **Usage**: prompt tokens, completion tokens, total tokens, and native usage if supported by the adapter.
- **ChatGenerationMetadata**: finish reason and finish reason category.
- **ChatModel observations**: model operation duration and convention attributes.

Adapters may normalize some fields, omit others, or place proprietary data into metadata. Two providers sharing the **ChatResponse** type does not mean they deliver the same level of detail.

### 3.3. Host/Runtime Telemetry

The following data typically lives outside **ChatResponse**:

- CPU utilization, GPU utilization, and GPU memory.
- RAM, VRAM, disk I/O, and network throughput.
- Loaded model count, queued requests, and queue depth.
- Container throttling, process restarts, OOMs, and driver errors.
- Power draw, server cost, and hardware utilization.

**gen_ai.client.operation** measures model operations at the Spring AI layer. It does not automatically act as a GPU or OS monitor. Investigating local resource usage requires dedicated exporters or telemetry from the host, container, and inference runtime.

## 4. Reading Standard Data from ChatResponse

Spring AI provides **ChatResponseMetadata** to read metadata mapped by the provider adapter:

~~~java
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatModel.call(prompt);

ChatResponseMetadata metadata = response.getMetadata();

String responseId = metadata.getId();
String reportedModel = metadata.getModel();
Usage usage = metadata.getUsage();

Integer inputTokens = usage != null
        ? usage.getPromptTokens()
        : null;

Integer outputTokens = usage != null
        ? usage.getCompletionTokens()
        : null;

Integer totalTokens = usage != null
        ? usage.getTotalTokens()
        : null;
~~~

This snippet illustrates the standard metadata reading path. Getters may lack useful values if the provider omits the information or the adapter does not support the mapping.

### 4.1. Distinguishing Raw Finish Reason and Category

**ChatGenerationMetadata** contains the provider-specific raw finish reason and normalized category:

~~~java
import org.springframework.ai.chat.metadata.ChatGenerationMetadata;
import org.springframework.ai.chat.metadata.FinishReasonCategory;

ChatGenerationMetadata generationMetadata =
        response.getResult().getMetadata();

String rawFinishReason = generationMetadata.getFinishReason();

FinishReasonCategory category =
        generationMetadata.getFinishReasonCategory();
~~~

Common categories in Spring AI include:

| Category | Meaning |
| --- | --- |
| **COMPLETED** | Model finished generating the answer |
| **TRUNCATED** | Answer cut off by length/token limit |
| **TOOL_CALL** | Model requested tool execution |
| **FILTERED** | Safety filter or refusal stopped the answer |
| **OTHER** | Raw reason has no cross-provider meaning or is unrecognized by Spring AI |
| **UNSPECIFIED** | Provider did not supply a reason |

Raw finish reasons should still be stored when investigating a specific provider. Categories help aggregate across providers, yet cannot retain all native semantics.

A provider may use the same raw reason `STOP` for both normal answers and tool calls. Adapters may need to inspect the response payload as well to classify accurately. Therefore, never write a blanket rule like "finish reason stop is always COMPLETED."

## 5. Ollama: Runtime Data Can Be Richer Than Standard Usage

Ollama offers both a native chat API and an OpenAI-compatible API. Spring AI provides a dedicated **OllamaChatModel** adapter, and you can also use **OpenAiChatModel** to call Ollama via its compatible endpoint.

Ollama's native API can return the following fields in the final response:

| Ollama Field | Meaning | Unit |
| --- | --- | --- |
| **model** | Model name used | String |
| **created_at** | Response creation time | Timestamp |
| **done** | Whether response/stream finished | Boolean |
| **done_reason** | Runtime stop reason | String |
| **prompt_eval_count** | Prompt tokens processed | Tokens |
| **eval_count** | Output tokens generated | Tokens |
| **total_duration** | Total runtime processing time | Nanoseconds |
| **load_duration** | Model loading time | Nanoseconds |
| **prompt_eval_duration** | Prompt evaluation time | Nanoseconds |
| **eval_duration** | Output generation time | Nanoseconds |

These are **Ollama API fields**, not mandatory fields of the OpenAI-compatible protocol.

### 5.1. Reading Durations and Token Generation Speed

Suppose a sample response contains:

~~~json
{
  "model": "llama3.2",
  "done": true,
  "done_reason": "stop",
  "prompt_eval_count": 800,
  "eval_count": 120,
  "total_duration": 4200000000,
  "load_duration": 300000000,
  "prompt_eval_duration": 700000000,
  "eval_duration": 2800000000
}
~~~

This is simulated data for illustration. From it you can calculate:

~~~text
Prompt tokens       = 800
Output tokens       = 120

Load duration       = 0.30 seconds
Prompt eval         = 0.70 seconds
Generation duration = 2.80 seconds
Total duration      = 4.20 seconds

Output tokens/second =
    eval_count / eval_duration * 1,000,000,000
  = 120 / 2,800,000,000 * 1,000,000,000
  ≈ 42.86 tokens/second
~~~

Do not divide **eval_count / total_duration** and call it generation speed if comparing against Ollama's runtime formula. **total_duration** can include model loading and other overhead. Keep metric names and formulas consistent when comparing.

### 5.2. What Does Dedicated OllamaChatModel Map?

With **OllamaChatModel**, Spring AI maps token counts into standard **Usage**. The adapter also places several runtime details into **ChatResponseMetadata** as key-value metadata, such as:

- **created-at**
- **total-duration**
- **load-duration**
- **prompt-eval-duration**
- **eval-duration**
- **prompt-eval-count**
- **eval-count**
- **done**

Exact key names and mapping behavior are adapter details. When upgrading Spring AI, check the API/source for that exact version instead of assuming these keys exist across all providers.

You can read metadata fields in a type-safe manner:

~~~java
import java.time.Duration;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;

ChatResponse response = ollamaChatModel.call(prompt);
ChatResponseMetadata metadata = response.getMetadata();

Object loadValue = metadata.get("load-duration");
Object promptEvalValue = metadata.get("prompt-eval-duration");
Object evalValue = metadata.get("eval-duration");
Object totalValue = metadata.get("total-duration");

Duration loadDuration =
        loadValue instanceof Duration d ? d : null;
Duration promptEvalDuration =
        promptEvalValue instanceof Duration d ? d : null;
Duration evalDuration =
        evalValue instanceof Duration d ? d : null;
Duration totalDuration =
        totalValue instanceof Duration d ? d : null;
~~~

Do not force every metadata value into a **Duration**: another provider may omit these keys or use different value types.

### 5.3. Ollama Streams: Stats Usually Arrive in the Final Chunk

Ollama's streaming API emits JSON objects over time. Intermediate chunks typically carry message deltas and **done=false**; the final response has **done=true** and can include token counts, durations, and finish reason.

~~~mermaid
sequenceDiagram
    participant App as Spring AI application
    participant O as Ollama runtime
    App->>O: POST /api/chat stream=true
    O-->>App: chunk 1, message delta, done=false
    O-->>App: chunk 2, message delta, done=false
    O-->>App: chunk 3, message delta, done=false
    O-->>App: final chunk, done=true, usage and timing
    App->>App: Aggregate message and metadata
~~~

When observing streaming:

- Do not assume every chunk has **prompt_eval_count** or **eval_count**.
- Do not sum repeated usage values if they represent response totals.
- Do not conclude token usage is 0 if the subscriber cancels before the final chunk.
- When using **MessageAggregator** or the adapter's aggregation path, read the final aggregated response per the adapter's contract.
- When processing raw Ollama streams directly, keep status as **USAGE_PENDING** until the final event arrives.

### 5.4. Local Runtime Timings Are Not Host Metrics

**load_duration** helps identify model loading time, while **prompt_eval_duration** and **eval_duration** separate prefill from generation. However, these figures do not show everything:

- Average and peak GPU utilization.
- Available VRAM or memory fragmentation.
- CPU throttling or actual active threads.
- Queue depth and how long a request waited before processing.
- Multiple models competing for shared hardware resources.

To understand why a local model is slow, pair response metadata with host/container/runtime metrics. A model call can be slow due to model loading, long context, busy hardware, or queueing; **total_duration** alone cannot separate them.

## 6. OpenAI-Compatible Endpoints: Shared Protocol, Distinct Semantics

Spring AI lets you point **OpenAiChatModel** at an endpoint other than OpenAI, such as Ollama, vLLM, or an inference gateway. In Spring Boot, configuring the base URL and model can look like:

~~~properties
spring.ai.openai.base-url=http://localhost:8000
spring.ai.openai.api-key=
spring.ai.openai.chat.model=meta-llama/Llama-3-8B-Instruct
~~~

Some local servers require a **/v1** suffix; check the server's documentation for the exact URL. An empty API key is only valid when the server genuinely requires no authentication.

### 6.1. extraBody Passes Server-Specific Parameters

A server may support **top_k**, **repetition_penalty**, **min_p**, or **num_predict** even though the standard OpenAI API does not define those fields.

Spring AI provides **extraBody** to send such parameters:

~~~java
import java.util.Map;
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
        .model("llama3.2")
        .extraBody(Map.of(
                "num_predict", 100,
                "top_k", 40,
                "repeat_penalty", 1.1
        ))
        .build();

ChatResponse response = openAiChatModel.call(
        new Prompt("Summarize the following content...", options));
~~~

**extraBody** is flattened into the top-level JSON request. Spring AI does not validate these keys against the inference server's schema; they are sent directly to the server. Consequently:

- A key valid for vLLM may not be valid for Ollama.
- One server might silently ignore unsupported keys.
- Another server might return HTTP 400.
- Never use **extraBody** with the official OpenAI API if it sends fields rejected by the API.

### 6.2. OpenAI-Compatible Does Not Mean All Response Fields Match

A server may be compatible for basic requests/responses yet differ in:

- Usage fields and input/output token calculation.
- **finish_reason** and safety/refusal representation.
- Tool call IDs, tool argument deltas, and extra payloads.
- Reasoning content.
- JSON mode or provider-native structured output.
- Multimodal input/output.
- Rate-limit headers.
- Error bodies, retryable status codes, and timeout behavior.

For example, one server might return **reasoning_content** while another omits it even though both run a reasoning-capable model. Some endpoints require replaying reasoning in follow-up turns; others reject that field with HTTP 400.

**API-compatible describes protocol compatibility, not a guarantee of equivalent features or telemetry.**

## 7. Common Limitations on Compatible Endpoints

### 7.1. Token Usage Omitted or Unmapped

Some inference servers omit **usage** in responses; some return usage only in the final stream chunk; others return proprietary fields like **prompt_eval_count** and **eval_count**.

When the adapter receives no usage:

- **ChatResponseMetadata.getUsage()** may be missing or contain only fallback data.
- **gen_ai.client.token.usage** may stay flat.
- The model operation timer can still record calls.
- A flat token dashboard does not prove the model consumed zero tokens.

If usage tracking is required, inspect the raw response and adapter mapping. Never estimate tokens from character count and store it as provider-reported data.

### 7.2. Inconsistent Finish Reasons

One server may use **stop**, while another uses **end_turn**, **length**, **tool_calls**, or custom values. Sometimes **stop** only indicates the stream ended rather than conveying the business stop reason.

Spring AI provides **FinishReasonCategory** to normalize classifiable cases. However, if the provider omits a finish reason or the adapter cannot interpret it, the category may be **UNSPECIFIED** or **OTHER**.

Store both the raw reason and the category. When a provider uses custom tool-call or refusal fields, verify whether the adapter inspects them during classification.

### 7.3. Reasoning Content May Be Missing or Non-Replayable

With OpenAI-compatible servers, **reasoning_content** is emitted at the inference server's discretion. Spring AI can map it into **ReasoningPart**, yet cannot invent data the server never sent.

Two critical situations:

- Some reasoning endpoints such as DeepSeek thinking mode require replaying reasoning content in assistant history; omitting it can trigger HTTP 400.
- Other endpoints such as Groq reject **reasoning_content**; in that case disable replay via **spring.ai.openai.chat.replay-reasoning-content=false**.

If reasoning is absent, do not assume the model performed no reasoning. The server may hide the text, report only token counts, omit the field, or the adapter may not map it.

### 7.4. Tool Calls May Require Extra Fields

Some OpenAI-compatible providers attach extra fields to tool-call objects. For instance, Google Gemini's OpenAI-compatible endpoint may include **thought_signature** in an extra payload; this field must be preserved when replaying tool-call history.

Spring AI can retain extra properties on tool-call objects inside **OpaquePayload** and replay them in subsequent requests. However, the documentation limits this mechanism to extra fields **on the tool-call object**; extra fields nested deeper inside the function object are not preserved in the same way.

When a tool loop succeeds on the first turn yet returns HTTP 400 on the next turn, inspect tool-call history and provider-specific payloads—not just function names and arguments.

### 7.5. Rate-Limit Metadata May Be Absent

**ChatResponseMetadata.getRateLimit()** is only useful when the provider/server returns the corresponding headers and the adapter maps them. A local server may have no quotas or rate-limit headers under the common contract.

Spring AI uses **EmptyRateLimit** when rate-limit info is unavailable; its accessors return 0. Check **instanceof EmptyRateLimit** before interpreting zero as an actual quota or zero remaining requests.

An internal gateway may still enforce its own quotas even if the underlying model runs locally. If a gateway enforces rate limits, instrument at the gateway layer or expose corresponding adapter metadata.

### 7.6. Cache Metrics May Not Be Standardized

In Spring AI 2.1.0, the cache usage metrics table marks Ollama as not supporting unified cache read/write getters. That refers to **adapter mapping**, not proving the runtime lacks any internal caching mechanism.

Never set **cacheReadTokens = 0** merely because **getCacheReadInputTokens()** returns nothing. If the runtime exposes proprietary cache fields, read native metadata or runtime APIs and store them with a distinct provenance label.

## 8. Data Limitations and Interpretation Guide

| Data Category | Available on Local/Compatible Servers? | Common Limitation | How to Handle |
| --- | --- | --- | --- |
| Model name | Yes | May be an alias or `latest` tag | Store both requested model and reported model |
| Model digest/revision | Depends on runtime | Not every `ChatResponse` includes it | Record digest/runtime version from model inventory |
| Prompt/output tokens | Depends on API | May be missing or trailing-chunk only | Record `REPORTED`, `MISSING`, or `PARTIAL` |
| Total tokens | Depends on API/adapter | May be computed by Spring AI from input + output | Store calculation method and provenance |
| Finish reason | Depends on response | Raw values differ | Store raw reason and normalized category |
| Reasoning content | Depends on model/server/parser | May be hidden or unsupported | Do not infer from empty content |
| Tool call metadata | Depends on server | Extra fields may require replay | Contract-test multi-turn tool loops |
| HTTP status/error | Depends on transport | Error bodies have custom schemas | Collect HTTP spans and redacted logs |
| Rate limits | Depends on server/gateway | Headers may be absent | Distinguish `EmptyRateLimit` from real quotas |
| Cache read/write | Depends on runtime/adapter | Unified getters may be null | Keep `UNKNOWN`, inspect native APIs |
| Load/prefill/generation duration | Present on some local runtimes | Names, units, and start points vary | Store provider-native timings separately |
| CPU/GPU/VRAM | Not inside general `ChatResponse` | Requires host/runtime exporters | Join by timestamp/instance |
| Pricing/billing | Local usually lacks per-token billing | Compute cost sits in infrastructure | Estimate from time/resources and internal rates |

## 9. Java: Creating Telemetry Snapshots with Provenance

An application class should preserve **values** alongside **data status** and **data source**. The following example reads a response without coercing missing fields into zero:

~~~java
import java.time.Duration;

import org.springframework.ai.chat.metadata.ChatGenerationMetadata;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.EmptyRateLimit;
import org.springframework.ai.chat.metadata.EmptyUsage;
import org.springframework.ai.chat.metadata.FinishReasonCategory;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;

public record ModelTelemetry(
        String requestedModel,
        String reportedModel,
        Integer inputTokens,
        Integer outputTokens,
        Integer totalTokens,
        String rawFinishReason,
        FinishReasonCategory finishCategory,
        Duration loadDuration,
        Duration promptEvalDuration,
        Duration evalDuration,
        Duration totalDuration,
        boolean usageReported,
        boolean rateLimitReported) {

    public static ModelTelemetry from(
            String requestedModel,
            ChatResponse response) {

        ChatResponseMetadata metadata = response.getMetadata();
        Usage usage = metadata.getUsage();

        ChatGenerationMetadata generation =
                response.getResult().getMetadata();

        Integer input = usage != null ? usage.getPromptTokens() : null;
        Integer output = usage != null ? usage.getCompletionTokens() : null;
        Integer total = usage != null ? usage.getTotalTokens() : null;
        boolean usageReported = usage != null && !(usage instanceof EmptyUsage);

        if (!usageReported) {
            input = null;
            output = null;
            total = null;
        }

        return new ModelTelemetry(
                requestedModel,
                metadata.getModel(),
                input,
                output,
                total,
                generation.getFinishReason(),
                generation.getFinishReasonCategory(),
                duration(metadata, "load-duration"),
                duration(metadata, "prompt-eval-duration"),
                duration(metadata, "eval-duration"),
                duration(metadata, "total-duration"),
                usageReported,
                !(metadata.getRateLimit() instanceof EmptyRateLimit)
        );
    }

    private static Duration duration(
            ChatResponseMetadata metadata,
            String key) {

        Object value = metadata.get(key);
        return value instanceof Duration duration ? duration : null;
    }
}
~~~

This example targets Spring AI 2.1.x using Ollama's runtime metadata keys. For other providers, duration keys may not exist; **null** is the right value when data is absent.

### 9.1. Adding Explicit Usage Status

If the application needs coverage analysis, also record an explicit status:

~~~java
public enum DataStatus {
    REPORTED,
    PARTIAL,
    MISSING,
    FALLBACK,
    INVALID
}
~~~

Suggested classification:

| Status | When to Use |
| --- | --- |
| REPORTED | Provider/adapter returned all expected fields per contract |
| PARTIAL | Some fields present while others are missing |
| MISSING | No fields or no usage object present |
| FALLBACK | Adapter or application substituted default values |
| INVALID | Wrong type, negative value, or constraint violation |

**EmptyUsage** and **EmptyRateLimit** have getters returning 0. Without checking the object type, dashboards can confuse fallbacks with real measurements. In other adapters, `null` in the raw response might be converted to 0 before constructing `Usage`; check the mapping of the version you run.

## 10. Streaming: Reading Metadata at the Right Time

### 10.1. Not Every Chunk Has Usage

Ollama's native stream sends message deltas first. The final chunk can carry usage and durations. Another OpenAI-compatible endpoint might omit trailing usage or emit it only when a server-specific option is enabled.

A streaming application should track:

- Subscription start timestamp.
- Timestamp when the first chunk with text arrives.
- Text/reasoning/tool-call deltas.
- Final chunk or terminal event.
- `onComplete`, `onError`, and `cancel`.
- Final usage status.

### 10.2. Do Not Sum Usage If Chunks Carry Cumulative Totals

Suppose a server emits the same `prompt_tokens` across multiple chunks or emits usage only on the final event. Summing every chunk will double-count.

How to handle:

1. Determine whether chunk usage is a **delta** or **cumulative**.
2. Sum deltas only when the contract explicitly specifies deltas.
3. If usage appears only on the final chunk, read the final chunk or aggregated response.
4. If the stream is canceled before the final event, mark `PARTIAL` or `MISSING`.
5. Never infer usage from character count or chunk count.

### 10.3. Measuring TTFT and Full Duration Separately

Ollama's **total_duration** is not TTFT. TTFT is the elapsed time from starting the request/subscription until the first chunk containing user-visible content arrives.

~~~text
request_started_at
first_visible_chunk_at
stream_completed_at

TTFT = first_visible_chunk_at - request_started_at
Full stream duration = stream_completed_at - request_started_at
~~~

If a stream emits no visible chunks, TTFT may be `null` or an incomplete status. Never record 0.

## 11. Metrics and Traces: Shared Telemetry Can Still Have Gaps

Spring AI can emit the **gen_ai.client.operation** model observation and **gen_ai.client.token.usage** token counter for supported providers. The model duration metric can still exist even when the provider omits token usage.

| Telemetry | Observable in Spring AI | Limitation |
| --- | --- | --- |
| Model operation duration | Yes on instrumented adapters | Does not automatically split load/prefill/generation |
| Model/provider tags | Yes | Model tag may be an alias |
| Input/output/total token counter | When usage data is present | Counter stays flat if usage is missing |
| Finish reason | When adapter receives and maps it | Raw reasons may vary by provider |
| HTTP request span | Depends on adapter/transport | Do not assume all local endpoints share one HTTP span name |
| Host/GPU metrics | Not a general model observation | Requires dedicated exporters |
| Cache metrics | Depends on provider mapping | Missing getter does not mean runtime cache does not exist |

### 11.1. Separating Model Operations from Endpoint Requests

One user request can invoke the model multiple times due to tool loops, retries, or evaluators. Conversely, one model operation can make multiple HTTP attempts due to internal SDK retries.

When designing dashboards:

- ChatClient operation: counts framework-layer workflows.
- `gen_ai.client.operation`: counts model invocations.
- HTTP client observation: counts HTTP attempts if instrumented by the adapter.
- `spring.ai.tool`: counts tool executions.
- Host metrics: measure runtime/instance resources.

Never substitute model call counts for user request counts. Never sum parent-child durations. Never compare HTTP attempt counts between two providers if one has dedicated HTTP instrumentation and the other does not.

### 11.2. Tracking Usage Coverage

An application counter can show how many model calls actually reported usage:

~~~text
application.model.usage.calls{status="REPORTED"}
application.model.usage.calls{status="PARTIAL"}
application.model.usage.calls{status="MISSING"}
application.model.usage.calls{status="FALLBACK"}
~~~

These names are application-defined metrics, not default Spring AI metrics. Use low-cardinality tags such as `provider`, `model_family`, `transport`, and `status`; avoid request IDs, user IDs, or arbitrary user-supplied model aliases.

If the counter is exported as **application_model_usage_calls_total** with labels **provider** and **status**, you can calculate usage coverage as:

~~~promql
sum by (provider) (
  rate(application_model_usage_calls_total{status="REPORTED"}[5m])
)
/
sum by (provider) (
  rate(application_model_usage_calls_total{
    status=~"REPORTED|PARTIAL|MISSING|FALLBACK"
  }[5m])
)
~~~

This is the coverage ratio of an application counter, not a built-in Spring AI metric. When the denominator is 0 or the series is absent, dashboards must show "insufficient data" rather than 0%.

## 12. Contract Testing for Each Endpoint

Do not test only that **chatModel.call()** returns a string. Verify the data contract that your observability pipeline depends on.

### 12.1. Response Fixture Suite

| Fixture | Required Contents |
| --- | --- |
| Complete success | Model name, usage, finish reason, response ID |
| Success missing usage | Text present without input/output counts |
| Partial usage | Input only or output only |
| Non-standard finish reason | Server-specific raw reason |
| Tool call | Tool-call ID, name, arguments, and extra fields if any |
| Reasoning | With/without `reasoning_content` or native thinking |
| Completed stream | Deltas and final usage event |
| Canceled stream | Partial chunks only, no final event |
| HTTP error | Server status code and error body |
| Rate limit | With/without rate-limit headers |

### 12.2. Example Test Ensuring Missing Usage Is Not Faked as Zero

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.metadata.EmptyUsage;
import org.springframework.ai.chat.metadata.Usage;

class UsageCoverageTest {

    @Test
    void distinguishesMissingUsageObject() {
        Usage usage = new EmptyUsage();

        assertThat(usage.getPromptTokens()).isZero();
        assertThat(usage.getCompletionTokens()).isZero();

        // Zeros from EmptyUsage are not proof that the provider
        // actually reported zero consumption.
        assertThat(usage).isInstanceOf(EmptyUsage.class);
    }
}
~~~

This test verifies `EmptyUsage` semantics; integration tests are still required to check whether the real adapter/server returns usage.

### 12.3. Contract Tests for Compatible Endpoints

For a local inference server or gateway, verify:

1. The request body includes standard fields required by the server.
2. `extraBody` is serialized to the right top-level keys.
3. Whether the server returns HTTP 400 on unsupported keys or ignores them.
4. Whether `ChatResponseMetadata.getModel()` reflects the reported model or only the configured alias.
5. Whether usage includes prompt/output/total.
6. Whether finish reasons map to the expected category.
7. Whether tool-call history preserves required extra fields.
8. Whether streaming emits a final usage event.
9. Whether timeouts, retries, and HTTP errors are observed properly.
10. Whether RateLimit/Cache fields carry real data or only placeholders.

Using Testcontainers or Docker Compose, you can spin up the inference server in CI to verify the contract on every version upgrade. Retain redacted raw fixtures to diff response schema changes.

## 13. Building a Capability Matrix per Actual Server

A configuration table should document tested capabilities rather than just model names:

| Provider/Endpoint | Transport | Usage | Finish Reason | Stream Usage | Reasoning | Tool Extras | Host Metrics |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Ollama native | Ollama API | Prompt/eval counts if in response | `done_reason` | Final event | Thinking depends on model/runtime | Tool fields per API | Host/runtime exporter |
| Ollama OpenAI-compatible | OpenAI Chat Completions | Depends on compatibility mapping | Raw reason per server | Depends on server | May include reasoning field | May differ from native API | Host/runtime exporter |
| vLLM | OpenAI-compatible | Per server config/version | Per API/parser | Per streaming contract | Parser may emit reasoning | Extra fields per version | vLLM + host metrics |
| DeepSeek endpoint | OpenAI-compatible | Per model response/API | Per provider | Per endpoint | Thinking mode may require replay | Per API contract | Provider/gateway metrics |
| Custom gateway | Custom contract | Forwarded/normalized by gateway | Forwarded/normalized by gateway | Depends on gateway | May be redacted/stripped | Payload may be dropped | Gateway exporter |

This table is a template to populate from integration test results. Do not treat "depends on server" cells as failures; they are reminders to verify before feeding fields into dashboards or cost formulas.

## 14. Attaching Model Identity and Runtime Version to Results

Model names can be aliases or moving tags like `latest`. When a local model is updated, the same alias can point to different weights, quantization, or templates.

At minimum, record:

- `provider`: `ollama`, `vllm`, `custom gateway`, etc.
- `endpoint_id`: endpoint config name, never a URL containing secrets.
- `requested_model`: model string sent in the request.
- `reported_model`: model string returned by the server.
- `model_digest` or revision if supplied by the runtime.
- Quantization and context settings if available.
- `runtime_version`: Ollama/vLLM/gateway version.
- `spring_ai_version`: adapter version.
- `prompt_version`, `retriever_version`, `dataset_version`.
- `transport`: native provider API or OpenAI-compatible.

These fields help distinguish quality regressions caused by prompts, weights, quantization, runtime updates, or adapter upgrades.

## 15. Connecting to Relevance, Fact Checking, and RAG Cost

Model telemetry tells you how many tokens a call used and how long it took based on reported figures. It **does not evaluate** whether the answer is relevant, grounded, or factually accurate.

When comparing a local model against a compatible endpoint, keep the dataset and rubric constant:

| Metric | Source | Question |
| --- | --- | --- |
| Input/output tokens | Provider usage or adapter mapping | How many tokens did each model call consume? |
| Prompt eval/generation duration | Native runtime metadata if available | Was time spent in prefill or decode? |
| P95/P99 latency | Model observations | Did the latency distribution shift? |
| Relevance pass rate | Relevancy evaluator | Did the answer stay focused on the question? |
| Fact-check pass rate | Grounding/evaluator dataset | Are claims supported by the sources? |
| Retrieval coverage | Vector store/retrieval traces | Did context include the necessary documents? |
| Host resource usage | CPU/GPU/memory exporter | Was the model resource-constrained? |
| Estimated compute cost | Internal rate sheet and runtime metrics | What is the local cost per case? |

With local models, there may be no per-token invoice. However, cost is not zero: account for server/GPU costs, electricity, depreciation, operations, and concurrency. Explicitly label this an **internal estimate**, not provider billing.

A RAG pipeline can execute multiple model calls: embedding, answering, tool calls, judge, and fact checking. Answer usage does not automatically include separate judge or embedding calls. Separate roles before summing the total cost of an evaluation case.

## 16. Common Interpretation Mistakes

| Symptom | Common Wrong Conclusion | Correct Interpretation |
| --- | --- | --- |
| `getUsage()` missing | Model used zero tokens | Provider/adapter did not supply usage |
| Token count is 0 | Request was free or prompt was empty | Check `EmptyUsage`, fallbacks, and raw response |
| No cache getters | Runtime uses no caching | Adapter does not map unified cache metrics |
| No rate-limit headers | Server enforces no request limits | Gateway may enforce its own quotas |
| HTTP 200 | Answer is correct | Only proves the HTTP request succeeded |
| `finish_reason=stop` | Answer is always complete | Check tool calls, refusals, and provider mapping |
| No reasoning content | Model did no reasoning | Server may hide or omit the field |
| Stream lacks usage | Stream consumed no tokens | Final event may be missing or subscriber canceled early |
| High `total_duration` | Model decoding is slow | May be due to loading, prefill, queueing, or host contention |
| Model name unchanged | Weights unchanged | Alias may point to a new revision |
| No GPU metrics in trace | Model is not using GPU | Host metrics live outside `ChatResponse` |
| Endpoint is OpenAI-compatible | Every option works like OpenAI | Server supports a subset and custom extensions |
| First tool call works, next turn fails | Tool schema is wrong | Provider-specific payload may be lost in history |

## 17. Investigation Workflow When Local Telemetry Is Missing

1. Identify the active adapter: `OllamaChatModel`, `OpenAiChatModel` with a local base URL, or a custom provider.
2. Record the Spring AI version, runtime version, and model revision.
3. Save a redacted raw response fixture from a successful call.
4. Check whether the raw fields exist in the response.
5. Check whether the adapter maps those fields into `ChatResponseMetadata`, `Usage`, or `ChatGenerationMetadata`.
6. For streaming, inspect the final chunk and subscriber termination state.
7. Distinguish `null`, `EmptyUsage`, `EmptyRateLimit`, fallbacks, and provider-reported zeros.
8. Inspect HTTP status codes, retries, timeouts, and error schemas.
9. Add host/runtime metrics when investigating CPU/GPU/memory bottlenecks.
10. Run contract tests before updating dashboards or cost models.
11. Attach `usage_status` and `telemetry_source` to evaluation records.
12. Conclude "no data" or "unsupported by server" only after inspecting both the native response and adapter mapping.

## 18. Hands-On Exercises

### Exercise 1. Comparing Native Ollama and OpenAI-Compatible

Run the same Ollama model through both `OllamaChatModel` and `OpenAiChatModel` pointed at the compatible endpoint. Compare `ChatResponseMetadata`, `Usage`, finish reasons, runtime durations, and trace attributes. Note which fields appear in one path but are missing in the other.

### Exercise 2. Inspecting the Streaming Final Chunk

Call Ollama with `stream=true`. Capture intermediate chunks and the final event. Confirm where token counts and durations appear, then compare with Spring AI's aggregated response. Test canceling before the final event and check the usage status.

### Exercise 3. vLLM Endpoint with extraBody

Configure `top_k`, `repetition_penalty`, and a custom key via `extraBody`. Verify whether the server accepts, ignores, or rejects invalid keys. Document which request options are standard versus server extensions.

### Exercise 4. Reasoning and Multi-Turn History

Use one endpoint with reasoning mode and one without reasoning support. Inspect `AssistantMessage.getReasoning()`, reasoning replay on subsequent turns, and HTTP 400 behavior when required fields are missing or rejected. Never use the absence of reasoning text as a quality metric.

### Exercise 5. Tool-Call Extra Payload

Use a compatible endpoint with an extra field such as `thought_signature`. Run a multi-turn tool loop, verifying the payload remains in assistant message history and is replayed. Test a fixture missing extra fields to observe the failure.

### Exercise 6. Usage Coverage Dashboard

Create application metrics for `REPORTED`, `PARTIAL`, `MISSING`, and `FALLBACK`. Compare token usage by provider, computing means/costs only over the subset with valid coverage. Display coverage alongside token totals.

### Exercise 7. RAG Evaluation

Run the same dataset against a local model and a hosted/compatible endpoint. Keep prompt, retriever, `topK`, judge model, and rubric constant. Compare relevance, fact-check pass rate, latency, input/output usage, and host resources. Explain cases where token usage is missing yet model duration is present.

## 19. Summary

When using local models or compatible endpoints, the most important constraint is that **observable data depends on the response contract and adapter mapping**:

- Local deployment, OpenAI compatibility, streaming, and observability are independent capabilities.
- `ChatResponseMetadata`, `Usage`, and `ChatGenerationMetadata` only surface data returned by the provider/server and mapped by the adapter.
- Ollama can return token counts and runtime durations in the final response; those fields do not replace host/GPU telemetry.
- OpenAI-compatible endpoints may support a protocol subset, while reasoning, tool payloads, usage, finish reasons, and extra parameters still depend on the server.
- `null`, `EmptyUsage`, `EmptyRateLimit`, fallbacks, and zero must be kept distinct.
- Missing token usage or cache fields does not mean the model consumed no resources.
- To compare local models and compatible endpoints, store model/runtime versions, run contract tests, and publish telemetry coverage.
- Combine operational telemetry with relevance, fact checking, retrieval coverage, and datasets to evaluate true quality.

## References

- [Spring AI 2.1.0 — Chat Models Comparison](https://docs.spring.io/spring-ai/reference/api/chat/comparison.html): columns for observability, local deployment, streaming, and OpenAI API compatibility.
- [Spring AI 2.1.0 — Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html): `OllamaChatModel`, configuration, streaming, reasoning, and structured output.
- [Spring AI 2.1.0 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): local OpenAI-compatible endpoints, `extraBody`, reasoning content, tool-call extra properties, and HTTP observations.
- [Spring AI 2.1.0 — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `ChatResponseMetadata`, `Usage`, `RateLimit`, `EmptyRateLimit`, and cache usage support.
- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `ChatClient`/`ChatModel` observations, metrics, token usage, and privacy defaults.
- [Ollama API — Chat completion](https://github.com/ollama/ollama/blob/main/docs/api.md): native response fields, streaming final event, prompt/eval counts, and runtime durations.
- [Ollama API — OpenAPI schema](https://github.com/ollama/ollama/blob/main/docs/openapi.yaml): chat/generate response schema and runtime fields.
