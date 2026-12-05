# Model Observability: Reading Input, Output, and Total Token Usage

## 1. Why Does Token Usage Matter?

A Spring AI application can feed far more data to a model than the question visible to the user: system prompts, conversation history, RAG chunks, tool declarations, and tool results. When the model responds, the provider may also bill tokens for generated output, tool calls, reasoning steps, or multimodal data.

To evaluate changes to a prompt, model, or pipeline, you need to observe at least three quantities:

- **Input tokens / prompt tokens:** tokens recorded by the provider for the call's input.
- **Output tokens / completion tokens:** tokens recorded by the provider for the generated output.
- **Total tokens:** total consumption reported by Spring AI or the provider for the call or exchange.

Simulated example of a RAG Q&A turn:

~~~text
Question and system instructions:     180 tokens
Context from retriever:               900 tokens
History and other data:               120 tokens
------------------------------------------------
Input tokens:                       1,200 tokens
Output tokens:                        160 tokens
Total tokens:                       1,360 tokens
~~~

**These numbers are illustrative only**, not tokenizer output or benchmark results. Token counts cannot be inferred accurately by counting characters, words, or lines in Markdown.

This lesson belongs to the **Model Observability** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. The module combines datasets, relevance evaluation, fact checking, and RAG/tool-calling testing with metrics, traces, cost, and latency to trace the root causes of quality regressions across prompt, model, and pipeline versions.

**Objectives:**

1. Read `ChatResponseMetadata.getUsage()` and understand `getPromptTokens()`, `getCompletionTokens()`, and `getTotalTokens()`.
2. Distinguish missing usage, zero usage, partial usage, and usage aggregated across multiple model calls.
3. Read cache read/write tokens, `getNativeUsage()`, and their provider-specific limitations.
4. Avoid double-counting tool-calling loops, stream chunks, and `total`-labeled metrics.
5. Build Prometheus dashboards for token usage and detect missing usage.
6. Estimate costs by model/unit price without confusing total tokens with an invoice.
7. Correlate tokens with latency, quality metrics, and RAG/evaluation versions.

## 2. What Tokens Do Not Measure Directly

| Concept | Unit | Reflects | Not Equivalent To |
| --- | --- | --- | --- |
| Characters in the question | Code units or Unicode characters | Text length | Prompt tokens |
| Word count | Natural language words | Phrasing length | Provider's tokenizer |
| Prompt tokens | Tokens per model/provider | Call input | Only the user's text |
| Completion tokens | Tokens per model/provider | Call output | Only displayed text |
| Total tokens | Per usage schema | Total consumption | Number of API requests |
| Model operations | Count of `ChatModel` calls | Model activity | Number of user questions |
| User requests | Product-level requests | Business traffic | Number of tool loops or retries |

A Vietnamese sentence may be split differently by two models' tokenizers. Output tokens can also include tool-call arguments or special tokens that the user never sees as a rendered text block.

### 2.1. What Does Input Typically Include?

Depending on the provider and how the prompt is built:

- System instructions and conversation messages.
- Retrieval context injected into the RAG turn.
- Chat history/memory actually attached to the prompt.
- Tool definitions, function schemas, and tool results.
- Structured data fields, or multimodal inputs if supported by the model.

**Never take user question length alone as the input token count.** A 30-token question can travel alongside 4,000 tokens of context and a long list of tool schemas. Conversely, a token spike might come from chat memory rather than the retriever.

### 2.2. Output Tokens Can Differ from Final Answer Tokens

In a tool-calling loop, the first model turn may generate tool-invocation instructions; only a later call produces the final answer. Total output tokens for the loop can exceed the estimated tokens of the displayed reply. Models with reasoning tokens or specialized outputs also follow provider-specific accounting rules.

Do not infer `outputTokens=0` merely because displayed text is empty. First inspect provider usage and the model call outcome.

## 3. How Usage Flows in Spring AI

Spring AI 2.1.0 standardizes reading usage via `org.springframework.ai.chat.metadata.Usage` returned in `ChatResponse` metadata.

~~~mermaid
flowchart TD
    Q["Question + history + RAG context"] --> P["Prompt"]
    P --> M["ChatModel.call(prompt)"]
    M --> PR["Provider / model"]
    PR --> RES["ChatResponse"]
    RES --> META["getMetadata()"]
    META --> US["getUsage(): Usage"]
    US --> IN["getPromptTokens()"]
    US --> OUT["getCompletionTokens()"]
    US --> SUM["getTotalTokens()"]
    US --> CACHE["cache read / cache write"]
    US --> NATIVE["getNativeUsage()"]
    M --> OBS["Micrometer: gen_ai.client.operation"]
    OBS --> COUNTER["gen_ai.client.token.usage"]
~~~

| Method on `Usage` | Meaning | Type |
| --- | --- | --- |
| `getPromptTokens()` | Input tokens | `Integer` |
| `getCompletionTokens()` | Output tokens | `Integer` |
| `getTotalTokens()` | Total tokens | `Integer` |
| `getCacheReadInputTokens()` | Input tokens read from prompt cache when available | `Long`, nullable |
| `getCacheWriteInputTokens()` | Input tokens written to prompt cache when available | `Long`, nullable |
| `getNativeUsage()` | Provider's native usage object | `Object`, nullable |

`getTotalTokens()` has a default calculation from prompt and completion tokens; depending on the implementation, it may also reflect a provider-reported total. Usage data reflects the **provider's accounting conventions**, not an objective measure of answer quality.

### 3.1. Java Example with ChatModel

~~~java
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public final class ModelUsageInspector {

    private final ChatModel model;

    public ModelUsageInspector(ChatModel model) {
        this.model = model;
    }

    public void inspect(String question) {
        ChatResponse response = model.call(new Prompt(question));

        if (response == null || response.getMetadata() == null) {
            System.out.println("No ChatResponse metadata");
            return;
        }

        Usage usage = response.getMetadata().getUsage();
        if (usage == null) {
            System.out.println("No usage available to read");
            return;
        }

        Integer inputTokens = usage.getPromptTokens();
        Integer outputTokens = usage.getCompletionTokens();
        Integer totalTokens = usage.getTotalTokens();

        System.out.println("Input tokens: " + inputTokens);
        System.out.println("Output tokens: " + outputTokens);
        System.out.println("Total tokens: " + totalTokens);
    }
}
~~~

This is an **API example**, not code already executed against a provider. In a Spring Boot application, you can inject a configured `ChatModel` bean; a valid API key/endpoint is required to call a real model.

### 3.2. Reading Usage from ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

// chatClient is a configured ChatClient.
ChatResponse response = chatClient.prompt()
        .user("What is the return window for online orders?")
        .call()
        .chatResponse();

if (response != null && response.getMetadata() != null) {
    Usage usage = response.getMetadata().getUsage();
    if (usage != null) {
        System.out.println(usage.getPromptTokens());
        System.out.println(usage.getCompletionTokens());
        System.out.println(usage.getTotalTokens());
    }
}
~~~

Choose `chatResponse()` to preserve metadata. Calling `call().content()` returns only text and does not directly expose `ChatResponseMetadata` to the caller. `ChatClient.call()` alone does not trigger the model until a terminal method such as `chatResponse()` or `content()` is invoked.

## 4. Total Tokens: When to Add, When Not To

A standard total is typically understood as:

~~~text
total = input + output
~~~

Example:

| Part | Token Count |
| --- | ---: |
| Input | 1,200 |
| Output | 160 |
| **Total** | **1,360** |

A common mistake is summing `input + output + total`, yielding 2,720 — **double** the actual usage in the example.

### 4.1. What If the Numbers Do Not Add Up?

Suppose a provider reports:

~~~text
input  = 900
output = 100
total  = 1050
~~~

Do not manually "fix" it to 1,000 before investigating. There may be schema differences, multimodal usage, data aggregated across mismatched levels, or extra adapter logic.

How to investigate:

1. Confirm all three values belong to the **same model call/response**.
2. Check whether they are **per-turn** or an **aggregate of a ChatClient loop**.
3. Inspect the provider's native usage if available.
4. Check whether the provider accounts for cached/reasoning tokens under special rules.
5. Verify the response is not stream chunks summed repeatedly.
6. Record the Spring AI version, SDK, provider/model, and timestamp.

Only after verifying should you decide whether an adapter bug exists. **Never silently adjust usage** just to make summary tables look tidy.

### 4.2. Distinguishing Provider-Reported vs. Estimated Numbers

`Usage` is metadata Spring AI receives from the provider/adapter. If a provider does not report usage, you can use a tokenizer to **estimate**, but you must tag it `ESTIMATED` rather than `PROVIDER_REPORTED`. Estimates can be inaccurate when prompts include tool schemas, multimodal inputs, or special token accounting.

## 5. Missing Usage Is Not Zero Tokens

When building dashboards, distinguish the following cases:

| Case | Meaning to Report |
| --- | --- |
| No `ChatResponse` due to timeout/exception | Usage undetermined; requires a separate model error status |
| `ChatResponseMetadata` is empty | Missing metadata |
| `getUsage() == null` | No usage reported |
| `getUsage() instanceof EmptyUsage` | `EmptyUsage` returns zeros, which can be a missing-data placeholder |
| `getPromptTokens() == null` | Input token count unavailable |
| `getCompletionTokens() == null` | Output token count unavailable |
| Provider reports 0 with evidence | Explain per provider API rather than labeling as missing |
| Stream canceled before usage arrived | Usage may be missing or incomplete |

Spring AI includes an `EmptyUsage` implementation whose getters return 0. Relying solely on `getTotalTokens()==0` can confuse a "no data available" placeholder with **a call that genuinely consumed 0 tokens**.

### 5.1. Java: Creating a Classified Usage Record

The snippet below is **application-defined**, not a built-in Spring AI API. It preserves `null` when data is missing:

~~~java
import org.springframework.ai.chat.metadata.EmptyUsage;
import org.springframework.ai.chat.metadata.Usage;

public final class UsageReader {

    public enum Status {
        REPORTED,
        PARTIAL,
        NOT_REPORTED
    }

    public record Snapshot(
            Status status,
            Integer input,
            Integer output,
            Integer total,
            Long cacheRead,
            Long cacheWrite) {
    }

    private UsageReader() {
    }

    public static Snapshot read(Usage usage) {
        if (usage == null || usage instanceof EmptyUsage) {
            return new Snapshot(
                    Status.NOT_REPORTED, null, null, null, null, null);
        }

        Integer input = usage.getPromptTokens();
        Integer output = usage.getCompletionTokens();
        Integer total = usage.getTotalTokens();
        Long cacheRead = usage.getCacheReadInputTokens();
        Long cacheWrite = usage.getCacheWriteInputTokens();

        if (input == null && output == null && total == null) {
            return new Snapshot(
                    Status.NOT_REPORTED, null, null, null,
                    cacheRead, cacheWrite);
        }

        Status status =
                input != null && output != null && total != null
                        ? Status.REPORTED
                        : Status.PARTIAL;

        return new Snapshot(
                status, input, output, total, cacheRead, cacheWrite);
    }
}
~~~

`REPORTED` only means all three fields exist; it **does not prove** the provider independently reported all three or that the numbers are guaranteed accurate. If a project needs billing audits, also store the usage source, raw provider response, and appropriate retention policies.

### 5.2. Unit Test Without Calling a Model

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.metadata.DefaultUsage;
import org.springframework.ai.chat.metadata.EmptyUsage;

import static org.assertj.core.api.Assertions.assertThat;

class UsageReaderTest {

    @Test
    void readsThreeStandardValues() {
        var result = UsageReader.read(
                new DefaultUsage(1200, 160, 1360));

        assertThat(result.status())
                .isEqualTo(UsageReader.Status.REPORTED);
        assertThat(result.input()).isEqualTo(1200);
        assertThat(result.output()).isEqualTo(160);
        assertThat(result.total()).isEqualTo(1360);
    }

    @Test
    void distinguishesMissingUsage() {
        assertThat(UsageReader.read(null).status())
                .isEqualTo(UsageReader.Status.NOT_REPORTED);

        var empty = UsageReader.read(new EmptyUsage());
        assertThat(empty.status())
                .isEqualTo(UsageReader.Status.NOT_REPORTED);
        assertThat(empty.total()).isNull();
    }
}
~~~

Test results only verify the **Java handling path**; they do not verify that a real provider actually sent accurate tokens. For a different Spring AI dependency version, re-check the `DefaultUsage` constructor and corresponding `Usage` types before copying.

## 6. Cache Tokens: Reads/Writes and Double-Counting Risk

Prompt caching can reduce latency or cost when prompt prefixes are reused. Spring AI 2.1.0 provides portable accessors:

~~~java
Long cacheRead = usage.getCacheReadInputTokens();
Long cacheWrite = usage.getCacheWriteInputTokens();
~~~

| Field | Meaning | Note |
| --- | --- | --- |
| `cacheRead` | Input tokens read from cache per provider | May be billed at a different rate |
| `cacheWrite` | Input tokens written to cache | May incur a cache-creation price |
| `null` | Unsupported or not reported | Does not mean 0 |
| `0` | Provider/adapter recorded 0 | Check whether the metric is actually supported |

According to the support matrix in the Spring AI 2.1.0 documentation, for example Anthropic and AWS Bedrock support cache read/write, while OpenAI and Google Gemini expose cache read via documented adapters. This is **version-dependent** and does not mean a provider will always produce cache hits.

### 6.1. Cache Reads Are Usually Not Additional Tokens

Example:

~~~text
Input tokens:                  1200
Output tokens:                  160
Total tokens:                  1360
Cached input tokens read:       800
~~~

Do not compute a sum like `1360 + 800 = 2160`. For many providers, cached input is a **subset of input** billed at a different rate. If an adapter/provider has different semantics, consult its usage docs and invoices to confirm.

Similarly, do not blindly add `cacheWrite` on top of reported input tokens. Some providers price cache creation with separate mechanisms; confirm pricing rules before estimating cost.

### 6.2. Do Not Assume Subtraction Works Across All Providers

Sometimes a cost formula looks like:

~~~text
input_cost =
    uncached_input_tokens * ordinary_input_rate
  + cache_read_tokens    * cache_read_rate
  + cache_write_tokens   * cache_write_rate
~~~

However, this is a **mental framework** that only works if token groups are disjoint and the provider confirms that split. Do not invent `uncached_input_tokens = input - cache_read - cache_write` for every model without verifying cache accounting.

## 7. Native Usage: Provider-Specific Granular Data

`Usage.getNativeUsage()` lets you access the SDK's native usage object when present. Beyond standard input/output, a provider may report:

- Provider-specific cached tokens.
- Reasoning tokens in completion.
- Audio or multimodal tokens.
- Accepted/rejected tokens in certain generation modes.
- Other usage breakdowns that impact pricing.

The Spring AI 2.1.0 documentation gives an example using the OpenAI Java SDK:

~~~java
// Applies only if native usage is CompletionUsage
// from the corresponding OpenAI SDK, not every provider.
if (usage.getNativeUsage()
        instanceof com.openai.models.completions.CompletionUsage nativeUsage) {

    nativeUsage.promptTokensDetails().ifPresent(details ->
        details.cachedTokens().ifPresent(tokens ->
            System.out.println("Cached = " + tokens)));

    nativeUsage.completionTokensDetails().ifPresent(details ->
        details.reasoningTokens().ifPresent(tokens ->
            System.out.println("Reasoning = " + tokens)));
}
~~~

**Never blindly cast** native usage from Anthropic, Ollama, or a gateway to an OpenAI SDK object. The native object can be a different type or `null`. When upgrading SDKs/providers, re-verify field names and types as well.

### 7.1. Portable Data and Native Data Serve Two Purposes

| Purpose | Recommended Source |
| --- | --- |
| Comparing total input/output across providers | Standard `Usage` getters |
| Reading portable cache counts | `Usage` cache getters when supported |
| Investigating reasoning/audio tokens | Provider-specific native usage |
| Cost by token category | Usage plus official billing rules |
| Benchmarking on the same dataset | Usage + model/prompt versions + quality labels |

Do not try to replace standard usage metrics entirely with native objects in a multi-provider system; native shapes may not merge cleanly across calls.

## 8. Tool-Calling Loops: Final Usage May Already Be Aggregated

In Spring AI 2.1.0, when `ChatClient` orchestrates a **tool-calling loop**, it may invoke `ChatModel` multiple times before producing the final answer. The documentation states that `response.getMetadata().getUsage()` on the ChatClient response already holds the **aggregated usage across all model calls** in that exchange.

~~~mermaid
sequenceDiagram
    participant U as User
    participant CC as ChatClient
    participant M as ChatModel
    participant T as Tool
    U->>CC: Ask order status
    CC->>M: Model call #1
    M-->>CC: Call tool + usage #1
    CC->>T: getOrderStatus
    T-->>CC: Tool result
    CC->>M: Model call #2
    M-->>CC: Answer + usage #2
    CC-->>U: ChatResponse + aggregate usage
~~~

Hypothetical example:

| Level | Input | Output | Total |
| --- | ---: | ---: | ---: |
| Model call #1 | 500 | 50 | 550 |
| Model call #2 | 800 | 120 | 920 |
| **ChatClient aggregate** | **1300** | **170** | **1470** |

If you need the total tokens for **one ChatClient exchange**, use 1470. **Do not add 550 and 920 on top of 1470**, because those two turns are already included.

### 8.1. Why Can Native Usage Be Null After a Tool Loop?

Spring AI uses `UsageCalculator` to aggregate standard tokens and cache counters. However, provider-specific native objects cannot be merged generically across multiple responses. When `ChatClient` aggregates usage across multiple model calls, **`getNativeUsage()` returns `null`** according to the documentation.

Therefore:

~~~text
aggregate.getPromptTokens()      = may be the input sum
aggregate.getCompletionTokens()  = may be the output sum
aggregate.getTotalTokens()       = may be the sum for the entire loop
aggregate.getNativeUsage()       = null after multi-call aggregate
~~~

**A null native object does not mean standard usage is missing.** If you need native usage per turn, collect it directly on each `ChatModel` call and attach it to separate workflow events.

### 8.2. Choosing the Right Aggregation Level

| Level | Denominator | How to Measure |
| --- | --- | --- |
| **Model call** | One model invocation | Provider usage for that turn |
| **ChatClient exchange** | One exchange, possibly containing tool calls | ChatClient's aggregated usage |
| **Evaluation case** | One case with answer, judge, RAG/tools | Application-defined sum of non-overlapping parts |
| **Batch/dataset** | Multiple cases | Sum fully measured cases; report missing |

When a case also invokes `RelevancyEvaluator` or a fact checker after answering, the judge turn is **not automatically included in the answer ChatClient's usage**. To compute total case cost, track components separately by `workflow_role=answer`, `judge`, `embedding`, etc., and sum them **without overlap**.

## 9. Streaming: Do Not Mechanically Sum Tokens from Every Chunk

With `ChatClient.stream().chatResponse()`, the application receives a `Flux<ChatResponse>`. Events may carry partial text or metadata, and usage can arrive differently depending on the provider/adapter.

**Do not do this:**

~~~java
// Anti-pattern: can throw NullPointerException or double-count
// if the provider emits cumulative usage across multiple chunks.
long total = chunks.stream()
        .mapToLong(c -> c.getMetadata()
                .getUsage().getTotalTokens())
        .sum();
~~~

This code rests on **false assumptions**, not a working example. Some chunks may lack metadata; the trailing usage figure may be cumulative rather than an incremental delta per chunk.

### 9.1. Safe Handling Approach

1. Use `Flux<ChatResponse>` instead of `Flux<String>` when metadata is needed.
2. Check whether the provider/SDK sends usage on the final chunk.
3. Prefer responses aggregated by a supported API/aggregator when available.
4. If aggregating manually, explicitly define how **whole-turn usage** is extracted so totals are never added multiple times.
5. For `CANCEL` or `ON_ERROR` streams, record missing/incomplete rather than assigning 0 tokens.
6. Reconcile with provider billing when exact cost numbers are required.

Measuring `time to first token` or full-stream latency is separate from reading token usage. Emitting text early in a stream does not mean total tokens are known before the stream finishes.

### 9.2. Canceled Streams May Still Be Billed

A client canceling mid-stream may never receive full usage, even though the provider already processed the prompt and generated partial output. Never treat rendered character count as the exact number of billed tokens.

~~~text
streamStatus = CANCELLED
usageStatus = UNKNOWN_OR_PARTIAL
providerInvoice = requires reconciliation if auditing is needed
~~~

These status names are **illustrative application conventions**, not Spring AI enums.

## 10. Token Usage in Micrometer and Prometheus

Spring AI provides the `gen_ai.client.token.usage` metric for instrumented model calls. In Prometheus, the counter is typically exported as:

~~~text
gen_ai_client_token_usage_total
~~~

Per the Spring AI Metrics Reference 2.1-SNAPSHOT, the counter uses the `gen_ai_token_type` label:

| Label Value | Meaning |
| --- | --- |
| `input` | Input tokens |
| `output` | Output tokens |
| `total` | Total tokens |
| `gen_ai_operation_name=chat` | Filter to chat model operations only |
| `gen_ai_system` | Provider identified by instrumentation |
| `gen_ai_request_model` | Requested model |
| `gen_ai_response_model` | Model reported by the response if available |

**If a provider does not return token usage, that call does not increment the token usage counter.** The `gen_ai.client.operation` timer may still count the call. Therefore, dashboards must distinguish "usage unavailable" from "0 tokens used."

### 10.1. Difference Between Response Usage and Metrics

- `response.getMetadata().getUsage()` gives token counts for **a single response/exchange**.
- `gen_ai_client_token_usage_total` is a **cumulative counter** across model calls grouped by tags and time.

Do not combine both the token counter and ChatClient aggregate usage into one sum without selecting a single measurement level. If the underlying model calls inside ChatClient were already recorded by the counter, ChatClient's aggregated usage is not an additional batch of tokens.

Attributes such as `gen_ai.usage.input_tokens` in traces belong to high-cardinality observation details; they are **not timer labels by default**. For token charts, use the dedicated token usage metric.

## 11. PromQL: Reading Input, Output, and Total

With Spring Boot Actuator and the Prometheus registry configured:

~~~bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/prometheus
~~~

These are **self-verification commands**, not output executed in this workspace. Inspect actual series before copying PromQL, since versions/registries may normalize label names differently.

**Input and output tokens per minute by model:**

~~~promql
sum by (gen_ai_system, gen_ai_request_model, gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="chat",
    gen_ai_token_type=~"input|output"
  }[5m])
) * 60
~~~

**Total tokens per minute by model:**

~~~promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="chat",
    gen_ai_token_type="total"
  }[5m])
) * 60
~~~

Use the `total` series only when the provider reports it reliably; if `total` is absent while `input`/`output` exist, sum those two. **Do not add input + output + total.**

### 11.1. Input/Output Ratio

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="chat",
    gen_ai_token_type="input"
  }[5m])
)
/
sum by (gen_ai_system) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="chat",
    gen_ai_token_type="output"
  }[5m])
)
~~~

A high ratio often signals long prompts/context relative to output, though it does not by itself prove the retriever is poor. The `output` denominator can be 0 or missing, in which case the panel should show "insufficient data."

### 11.2. Average Tokens Across All Model Calls

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="chat",
    gen_ai_token_type="total"
  }[5m])
)
/
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m])
)
~~~

**Coverage warning:** the numerator only increases when the provider reports usage, whereas the denominator may count calls without usage. Consequently, this division measures **reported tokens per completed model call**, not the exact average token usage across all calls if the missing rate is significant.

If you want `average_token_per_reported_call`, collect an additional counter for **calls with valid usage** at the application layer or a suitable observation system.

## 12. Estimating Cost Without Confusing It with an Invoice

For providers billed per million tokens:

~~~text
estimated_cost =
    input_tokens / 1_000_000 * input_price_per_million
  + output_tokens / 1_000_000 * output_price_per_million
~~~

Example with **completely hypothetical pricing**:

| Category | Price |
| --- | ---: |
| Input | 1.50 USD / million tokens |
| Output | 6.00 USD / million tokens |

With 1,200 input and 160 output tokens:

~~~text
Input  = 1200 / 1_000_000 * 1.50 = 0.00180 USD
Output =  160 / 1_000_000 * 6.00 = 0.00096 USD
Estimated total                  = 0.00276 USD
~~~

The prices above are **not actual pricing for any provider**.

### 12.1. Reasons Estimates Differ from Invoices

- Cache read/write has separate unit prices.
- Reasoning, audio, image, or specialized outputs are billed differently.
- Retries, tool calling, and single requests invoking multiple models.
- Providers not reporting full usage on failed or canceled stream calls.
- Model aliases or response models differing from configured names.
- Region, account, pricing tier, timing, and rounding.

To audit cost, store the pricing sheet version, provider/model, usage provenance, and missing status. **Do not multiply `totalTokens` by a single flat rate** when input and output have different prices.

## 13. Pairing Usage with RAG Quality and Latency

Patterns worth investigating:

| Signal | Hypothesis | What Else to Inspect |
| --- | --- | --- |
| Input tokens increase after RAG change | `topK`, chunk size, or chat history grew | Document context, retriever config, prompt version |
| Output increases | Model gives longer explanations or makes tool calls | Answer, tool events, finish reason |
| Total increases without pass-rate gain | Redundant context or ineffective pipeline | Relevance, fact checking, expert labels |
| Tokens drop, quality drops | Important chunks cut off or output capped | Retrieval coverage, `TRUNCATED` |
| Latency rises, tokens stay flat | Provider/network/concurrency/retry changes | Traces, HTTP, runtime metrics |
| Cost rises, tokens stay flat | Price/model/cache mix changed | Pricing version, cache breakdown |
| ChatClient usage exceeds final call | Tool loop occurred | Child model calls, aggregation logic |

Sample experiment on the same 50 cases:

| Simulated Metric | Pipeline A | Pipeline B |
| --- | ---: | ---: |
| Mean input tokens/case | 1,100 | 1,850 |
| Mean output tokens/case | 150 | 145 |
| Relevance pass rate | 82% | 84% |
| P95 model latency | 1.4 seconds | 2.2 seconds |
| Retrieval source coverage | 88% | 89% |

In this illustrative data, Pipeline B uses significantly more input in exchange for a small quality gain. You cannot conclude B is "not worth the cost" before checking the business impact of the improved cases, model pricing, and judge uncertainty.

When **comparing answer prompts/models**, keep the judge model/rubric and dataset fixed. If you change the judge at the same time, the pass rate may shift due to the **yardstick**, not the answer model.

### 13.1. Combined Answering and Scoring Flows

A RAG case can involve:

~~~text
1 user request
  - Embedding query
  - Vector search
  - ChatModel answer #1
  - Possibly ChatModel answer #2 after tool call
  - RelevancyEvaluator judge model call
  - Possibly FactCheckingEvaluator judge model call
~~~

There is no single `ChatModel.getUsage()` number that covers **all** of these steps. Tag roles such as `answer`, `judge`, and `embedding` and define a separate per-case sum. Do not mix **online serving cost** with **offline scoring cost**.

## 14. What Should a Usage Record Contain?

Application-designed JSON example:

~~~json
{
  "caseId": "return-policy-047",
  "datasetVersion": "rag-eval-v6",
  "workflowRole": "answer",
  "provider": "example-provider",
  "requestedModel": "chat-alias-v2",
  "reportedModel": "chat-model-revision-A",
  "promptVersion": "answer-prompt-v9",
  "retrieverVersion": "retriever-v5",
  "usageStatus": "REPORTED",
  "inputTokens": 1200,
  "outputTokens": 160,
  "totalTokens": 1360,
  "cacheReadInputTokens": 800,
  "cacheWriteInputTokens": null,
  "latencyMs": 1130,
  "finishCategory": "COMPLETED"
}
~~~

This is **not a payload automatically emitted by Spring AI**. Fields like `caseId`, dataset, role, and versions are supplied by the workflow layer.

Data storage principles:

1. Attach usage to the **exact model call** or exact aggregate exchange.
2. Store usage source/status: reported, partial, missing, estimated.
3. For tool-loop aggregates, do not re-add child model calls.
4. For evaluation cases, keep answer and judge usage separate.
5. Flag stream cancellations/errors and usage reliability.
6. Store requested/reported model, provider, and pricing version.
7. Never put raw prompts, PII, or internal documents into metrics just to track tokens.

## 15. Data Quality and Telemetry Security

Metric labels should have bounded value sets such as `gen_ai.system`, `gen_ai.operation.name`, `gen_ai.token.type`, `workflow.role`, or controlled model groups.

**Never use** user IDs, emails, phone numbers, order IDs, API keys, request UUIDs, raw prompts, or raw responses as low-cardinality metric labels. Doing so risks both data leakage and time-series explosion.

By default, Spring AI does not emit prompt and completion content because they can be sensitive. You do not need to enable content logging just to read token usage:

~~~properties
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
~~~

If detailed logging is genuinely needed to debug a fault, use non-sensitive test data, redaction, access controls, and proper retention policies.

### 15.1. Tracking Usage Data Completeness

An application can add custom metrics:

| Application-Defined Metric | Purpose |
| --- | --- |
| `usage_reported_calls` | Calls with complete usage |
| `usage_partial_calls` | Calls with only partial numbers |
| `usage_missing_calls` | Calls with no usage |
| `usage_inconsistent_calls` | Data differing from expected definition |
| `usage_aggregated_exchanges` | ChatClient exchanges aggregating multiple calls |
| `pricing_rule_missing` | No applicable pricing found for model/timestamp |

These names are **suggested designs**, not default Spring AI metrics. Token dashboards should show the **percentage of calls with usage**, preventing missing data from looking cheap.

## 16. Common Issues and How to Address Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `getUsage() == null` | Provider/adapter did not report it | Record missing, inspect model metadata |
| Totals are 0 on every turn | `EmptyUsage` or mock | Inspect usage class and actual call path |
| Total is doubled | Added input + output + total | Choose total **or** input + output |
| Tool loop double-counted | Added ChatClient aggregate to child calls | Choose one aggregation level |
| `getNativeUsage() == null` after tool loop | Native objects cannot be aggregated | Read native usage on individual ChatModel calls |
| Cache tokens inflate total abnormally | Added cache read/write onto total | Check provider cache accounting |
| Stream tokens grow with chunk count | Summed usage across all chunks | Use valid aggregation |
| Stream canceled, usage missing | No final metadata received | Record `UNKNOWN_OR_PARTIAL`, check billing |
| Token metrics lower than expected | Provider omitted usage or calls errored | Monitor coverage and retries |
| Short output text yet high output tokens | Reasoning/tool/multimodal tokens | Inspect native usage and request |
| Input grows after RAG update | Added context/history/tool schemas | Compare versions and chunk counts |
| Cost rises while tokens stay steady | Price/alias/cache mix changed | Check pricing and model identity |
| Pass rate drops while tokens stay unchanged | Semantic error or judge drift | Check dataset, sources, answer, and judge |
| PromQL has no series | Missing exporter, no model calls, or missing usage | Inspect `/actuator/prometheus` |

## 17. Hands-On Exercises

### Exercise 1. Reading the Three Usage Fields

Create a service calling `ChatModel.call(new Prompt(...))` and read `getPromptTokens()`, `getCompletionTokens()`, and `getTotalTokens()`. Record when a provider omits usage instead of defaulting to 0.

### Exercise 2. Writing UsageReader Unit Tests

Use `new DefaultUsage(1200, 160, 1360)` and `new EmptyUsage()`. Test missing usage, partial numbers, mismatched totals, and cache tokens. Design a validation step rather than silently altering usage.

### Exercise 3. Testing Tool Calling

Configure `ChatClient` with a tool fetching order details. Read final usage from `chatResponse()` and compare it with individual ChatModel turns if instrumented. Explain why **the two levels must not be summed**.

### Exercise 4. Streaming

Measure one completed stream and one canceled stream. Check when usage metadata arrives and whether it repeats across chunks. Explain how to avoid double-counting and how to represent missing/partial usage.

### Exercise 5. Building a Prometheus Dashboard

Create panels for input, output, and total tokens/minute by provider/model. Use only labels and series actually exported by the application. Add a usage-coverage chart if you emit custom metrics.

### Exercise 6. Measuring RAG

Run 30 expert-labeled cases with a fixed judge model/rubric while varying `topK` or chunk size. Compare input/output/total usage, source coverage, relevance pass rate, and latency. Analyze cases that consumed extra tokens without improving quality.

### Exercise 7. Estimating Cost

Using hypothetical pricing of 1.50 USD/million input tokens and 6 USD/million output tokens, calculate the cost of 1,200 input + 160 output tokens. Then assume 800 input tokens were cache reads; state the provider's accounting rules before computing any discount.

## 18. Summary

In Spring AI, read usage from `ChatResponseMetadata.getUsage()` using its three primary fields:

- `getPromptTokens()` — input tokens.
- `getCompletionTokens()` — output tokens.
- `getTotalTokens()` — total consumption.

Cache read/write and native usage add granularity when supported by the provider. **Zero is different from missing data; total tokens is different from input + output + total; ChatClient tool-loop usage is different from per-model-call usage.**

The `gen_ai.client.token.usage` metric and `gen_ai_client_token_usage_total` enable monitoring by provider/model, but they only reflect turns where the provider reported usage. Combined with datasets, relevance, fact checking, RAG context, traces, latency, and versioned pricing tables, you can evaluate whether higher token spend actually improves quality or merely makes the pipeline more expensive.

## References

- [Spring AI 2.1.0 Reference — Chat Response Metadata / Usage](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `Usage` APIs, cache metrics, native usage, and aggregated usage in tool calling.
- [Spring AI 2.1.0 API — Usage](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/metadata/Usage.html): data types and method semantics.
- [Spring AI API — EmptyUsage](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/metadata/EmptyUsage.html): implementation returning 0 values, to be distinguished from missing data.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics/traces for `ChatModel`.
- [Spring AI 2.1-SNAPSHOT — Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): `gen_ai_client_token_usage_total` counter, token type tags, PromQL.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `chatResponse()`, streaming, and metadata.
