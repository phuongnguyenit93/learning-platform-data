# Model Observability: Distinguishing Cached Tokens, Ordinary Tokens, and Missing Information

## 1. Why Must These Three Cases Be Kept Separate?

In a Spring AI application, a question sent to a model often travels alongside a system prompt, tool schemas, conversation history, and RAG documents. When part of the input repeats across turns, some providers support **prompt caching** to reuse computation from previously seen prefixes. Caching can reduce cost or latency, yet it does **not** mean "the model used zero tokens."

There are three distinct cases that must be tracked separately when evaluating usage:

1. **Tokens read from cache** (*cache read*): the provider/adapter reports a portion of the input was served from cache.
2. **Ordinary tokens** (*ordinary/uncached input*): the portion of input processed outside cache read/write, per verified provider conventions.
3. **Unavailable information** (*unavailable/unknown*): the response or adapter provides no cache metrics; you must never claim zero hits.

In addition, there are **cache write / cache creation tokens**, meaning tokens written into the cache to serve future calls. A cache write is a different operation from a cache read and may be billed under different rules.

Consider two responses with the same `getPromptTokens() == 1500`:

~~~text
Turn A:
  promptTokens          = 1500
  cacheReadInputTokens  = 1000
  cacheWriteInputTokens = null

Turn B:
  promptTokens          = 1500
  cacheReadInputTokens  = null
  cacheWriteInputTokens = null
~~~

In Turn A, there is evidence of **1,000 cached read tokens**. In Turn B, there is no evidence to claim "zero cache hits": `null` could mean the adapter lacks support, the provider did not report it, or no caching occurred per the API's semantics.

This lesson belongs to the **Model Observability** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module: evaluating Spring AI quality via datasets, relevance, fact checking, and RAG/tool-calling testing while measuring metrics, traces, cost, and latency to trace changes across prompt/model/pipeline versions.

**After this lesson, you will be able to:**

- Read `Usage.getCacheReadInputTokens()` and `getCacheWriteInputTokens()` in `ChatResponse`.
- Distinguish **null**, **zero**, **positive**, `EmptyUsage`, and inconsistent numbers.
- Understand how Spring AI versions affect `getPromptTokens()` when caching is active.
- Know when ordinary input can be derived and when `UNKNOWN` must be reported.
- Write Java/JUnit code to classify cache usage and detect missing data.
- Monitor caching with Micrometer, trace attributes, and custom application metrics if needed.
- Estimate cost without double-counting cache read/write or tool-loop usage.
- Correlate cache efficiency with response quality and RAG latency.

## 2. Concepts and Boundaries

| Concept | What It Represents | Always Reported by Provider? |
| --- | --- | --- |
| `promptTokens` | Input tokens per the standardized usage interface | No |
| `completionTokens` | Reported output tokens | No |
| `totalTokens` | Total usage per interface | No; sometimes computed by default |
| `cacheReadInputTokens` | Input tokens read from cache | No |
| `cacheWriteInputTokens` | Input tokens written/created in cache | No |
| `ordinaryInputTokens` | Input tokens outside cached portions per billing rules | No default portable getter |
| **Cache hit** | A call where at least part of input reused cache | Confirmed only when evidence exists |
| **Cache write** | Creating/updating cache entries for future turns | Not a cache hit |
| **Missing cache data** | No cache numbers reported | Must not be treated as zero |

**Request-level cache hit** differs from **cached token ratio**: a request with 1 cached read token and a request with 2,000 cached read tokens both count as "one request with a hit," yet the amount of reused tokens differs vastly.

### 2.1. Cache Read and Cache Write Are Not Two Names for the Same Metric

- `cacheReadInputTokens > 0`: read tokens were reported, giving evidence of reusing cached content.
- `cacheWriteInputTokens > 0`: tokens were reported as written into cache, potentially for future use.
- Both can be positive in the same turn when a provider reads part of a prefix and writes a new suffix.
- A successful write **does not prove** that turn achieved cache-read cost savings.

### 2.2. Does Ordinary Input Always Equal promptTokens Minus cacheRead?

**No.** Some providers represent native input tokens as separate uncached tokens; some Spring AI adapters normalize total input to already include cache read/write. Before writing a subtraction formula, you must know the semantics of the **exact provider/adapter version**.

Do not apply one universal formula across OpenAI, Anthropic, Bedrock, Gemini, or custom gateways merely because they share the `Usage` interface.

## 3. Reading Usage in Spring AI

Spring AI 2.1.0 exposes `org.springframework.ai.chat.metadata.Usage` with common getters:

~~~java
import org.springframework.ai.chat.metadata.Usage;

Integer inputTokens = usage.getPromptTokens();
Integer outputTokens = usage.getCompletionTokens();
Integer totalTokens = usage.getTotalTokens();

Long cacheRead = usage.getCacheReadInputTokens();
Long cacheWrite = usage.getCacheWriteInputTokens();

Object nativeUsage = usage.getNativeUsage();
~~~

Both cache getters return a nullable `Long`. According to the docs, `null` may mean the provider does not support or did not supply the corresponding value. Never automatically run `Objects.requireNonNullElse(cacheRead, 0L)` and report it as measured data.

Data flow:

~~~mermaid
flowchart TD
    P["Prompt containing system + user + RAG + tools"] --> M["ChatModel.call or stream"]
    M --> PROVIDER["Provider / model / prompt cache"]
    PROVIDER --> RESPONSE["ChatResponse"]
    RESPONSE --> META["ChatResponseMetadata"]
    META --> USAGE["Usage"]
    USAGE --> IN["getPromptTokens()"]
    USAGE --> OUT["getCompletionTokens()"]
    USAGE --> TOTAL["getTotalTokens()"]
    USAGE --> READ["getCacheReadInputTokens()"]
    USAGE --> WRITE["getCacheWriteInputTokens()"]
    USAGE --> RAW["getNativeUsage()"]
    M --> OBS["gen_ai.client.operation"]
    OBS --> TRACE["Traces / model metrics"]
~~~

The diagram only describes the flow **when the provider returns the relevant metadata**. Not every field is present across all models and streaming modes.

### 3.1. Java Example Reading from ChatModel

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.metadata.Usage;

public final class CacheUsageReader {

    private final ChatModel model;

    public CacheUsageReader(ChatModel model) {
        this.model = model;
    }

    public Usage read(String question) {
        ChatResponse response = model.call(new Prompt(question));

        if (response == null || response.getMetadata() == null) {
            return null;
        }

        return response.getMetadata().getUsage();
    }
}
~~~

This illustrates how to read usage; `null` means **there is no Usage available to inspect**, not that the model processed 0 tokens.

### 3.2. Example via ChatClient

~~~java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

// chatClient is already configured.
ChatResponse response = chatClient.prompt()
        .user("What is the return window for online orders?")
        .call()
        .chatResponse();

Usage usage = response == null || response.getMetadata() == null
        ? null
        : response.getMetadata().getUsage();

if (usage != null) {
    Long read = usage.getCacheReadInputTokens();
    Long write = usage.getCacheWriteInputTokens();
    System.out.println("Cache read: " + read);
    System.out.println("Cache write: " + write);
}
~~~

`call().content()` returns only text; use `chatResponse()` to access usage. Do not log raw prompts or API keys when inspecting cache behavior.

## 4. Important Spring AI Change Since 2.0.3

According to the **Spring AI Upgrade Notes**, starting in **Spring AI 2.0.3**, both the **Anthropic** and **Bedrock Converse** adapters include cache read and cache write tokens in `Usage.getPromptTokens()`, as well as in the trace attribute `gen_ai.usage.input_tokens`. Prior to that change, prompt token counts in those adapters could reflect only the uncached portion.

For Anthropic, `getTotalTokens()` also includes cached input; Bedrock already provided a provider-reported total containing those components. The two dedicated cache getters remain available.

**Consequence:** if an application previously "compensated for cache" by adding `cacheRead + cacheWrite` onto `getPromptTokens()`, remove that workaround when using normalized adapters. Otherwise, you **double-count input**.

Simulated example on a Spring AI version with normalized accounting:

~~~text
getPromptTokens()          = 2000
getCacheReadInputTokens()  = 1200
getCacheWriteInputTokens() =  300
getCompletionTokens()      =  180

Total of input + output    = 2180

WRONG if counted as:
  2000 + 1200 + 300 + 180 = 3680
~~~

These numbers illustrate semantics only. When comparing data between Spring AI 2.0.2 and 2.1.0, store `springAiVersion` and normalize validly or keep statistical series separate so you do not mistakenly conclude prompts grew longer merely because **counting changed**.

### 4.1. Anthropic Native Usage Can Differ from Normalized Numbers

Suppose the raw provider response looks like:

~~~json
{
  "usage": {
    "input_tokens": 500,
    "cache_read_input_tokens": 1200,
    "cache_creation_input_tokens": 300,
    "output_tokens": 180
  }
}
~~~

Per the provider's semantics here, `input_tokens` is the ordinary portion while cache read/write are reported separately. With a Spring AI adapter that normalizes total input, you may observe:

~~~text
Spring AI promptTokens     = 500 + 1200 + 300 = 2000
Spring AI cacheReadTokens  = 1200
Spring AI cacheWriteTokens = 300
~~~

**This is not a mandatory mapping for every provider.** For accurate analysis, cross-check native usage and the adapter version.

## 5. Cache Usage Mapping Varies Across Providers

According to the Spring AI Reference 2.1.0:

| Provider Adapter | Cache Read Getter | Cache Write Getter | Notes |
| --- | --- | --- | --- |
| **Anthropic** | Yes | Yes | Provides cache creation/read data |
| **AWS Bedrock** | Yes | Yes | Subject to corresponding API/model support |
| **OpenAI** | Yes | Not listed in getter support table | SDK/provider API may provide other native details |
| **Google Gemini** | Yes | Not listed in getter support table | May include per-modality breakdown |
| **DeepSeek** | No | No | `null` does not prove actual reads are zero |
| **Mistral** | No | No | Distinguish missing field from zero hits |
| **Ollama** | No | No | Do not infer internal caching from cache getters |
| **Other providers** | Depends on adapter/version | Depends on adapter/version | Check actual API and metadata |

The table refers to **Spring AI getters**, not claiming that a provider lacks another cache type or newer fields in its own API. APIs and adapters can update on different schedules.

### 5.1. Why Might a Cache-Capable Provider Show No Hits?

Possible reasons include:

- The prompt is below the minimum length required for caching.
- The prefix changes due to timestamps, request IDs, tool schemas, or message ordering.
- TTL expired or the entry was evicted.
- Routing shifted to a different cache region or deployment.
- The request ran on a model or mode where caching does not apply.
- The provider hit cache, but the adapter has not mapped the metadata.
- Cache metadata only arrives upon call/stream completion.

**A single `null` value is not enough to distinguish these causes.**

## 6. Designing UNKNOWN, EXPLICIT_ZERO, and POSITIVE States

A reliable system stores both **the value** and **the certainty of that value**.

| Cache Getter Value | Application-Defined Status | Meaning |
| --- | --- | --- |
| `null` | `UNKNOWN` | No number available to draw conclusions |
| `0L` | `EXPLICIT_ZERO` | Getter returned 0; check provenance |
| `800L` | `POSITIVE` | Getter reported 800 cached tokens |
| Negative number | `INVALID` | Anomalous metadata |

A zero only proves **the getter returned 0**; to assert "the provider supports caching and had no hit," confirm the object actually mapped a zero sent by the provider.

### 6.1. EmptyUsage Differs from a Provider-Reported Zero

Spring AI has `EmptyUsage`, which returns 0 for basic usage getters. This object may be used when usage metadata is absent:

~~~java
import org.springframework.ai.chat.metadata.EmptyUsage;
import org.springframework.ai.chat.metadata.Usage;

Usage usage = new EmptyUsage();

System.out.println(usage.getPromptTokens());      // 0
System.out.println(usage.getCompletionTokens());  // 0
System.out.println(usage.getTotalTokens());       // 0
~~~

**Do not automatically treat `EmptyUsage` as proof the provider consumed 0 tokens.** Another `Usage` instance genuinely reporting 0 may exist; evaluate the data source and context.

### 6.2. Java Example: Snapshot Preserving Missing Values

~~~java
public enum CacheFieldState {
    UNKNOWN,
    EXPLICIT_ZERO,
    POSITIVE,
    INVALID
}
~~~

~~~java
public record CacheQuantity(CacheFieldState state, Long tokens) {

    public static CacheQuantity from(Long raw) {
        if (raw == null) {
            return new CacheQuantity(CacheFieldState.UNKNOWN, null);
        }
        if (raw < 0) {
            return new CacheQuantity(CacheFieldState.INVALID, raw);
        }
        if (raw == 0) {
            return new CacheQuantity(
                    CacheFieldState.EXPLICIT_ZERO, 0L);
        }
        return new CacheQuantity(CacheFieldState.POSITIVE, raw);
    }
}
~~~

~~~java
import org.springframework.ai.chat.metadata.EmptyUsage;
import org.springframework.ai.chat.metadata.Usage;

public final class CacheUsageInspector {

    public record Snapshot(
            boolean usagePresent,
            Integer promptTokens,
            Integer completionTokens,
            Integer totalTokens,
            CacheQuantity read,
            CacheQuantity write) {
    }

    private CacheUsageInspector() {
    }

    public static Snapshot inspect(Usage usage) {
        if (usage == null || usage instanceof EmptyUsage) {
            return new Snapshot(
                    false, null, null, null,
                    CacheQuantity.from(null),
                    CacheQuantity.from(null));
        }

        Integer prompt = usage.getPromptTokens();
        Integer completion = usage.getCompletionTokens();

        // Some implementations sum prompt + completion by default
        // to compute total. Keep null when component data is missing.
        Integer total = prompt != null && completion != null
                ? usage.getTotalTokens()
                : null;

        return new Snapshot(
                true, prompt, completion, total,
                CacheQuantity.from(usage.getCacheReadInputTokens()),
                CacheQuantity.from(usage.getCacheWriteInputTokens()));
    }
}
~~~

**This class is application-written**, not a built-in Spring AI API. `usagePresent=true` only means there is a non-`EmptyUsage` object; it **does not guarantee all fields have values**. For providers returning an independent total even when prompt/output are missing, verify the implementation and adjust the code before reading `total` separately.

### 6.3. JUnit Testing All Groups Without Calling an LLM

Spring AI provides a six-argument `DefaultUsage` constructor: `prompt, completion, total, native, cacheRead, cacheWrite`.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.metadata.DefaultUsage;
import org.springframework.ai.chat.metadata.EmptyUsage;

import static org.assertj.core.api.Assertions.assertThat;

class CacheUsageInspectorTest {

    @Test
    void missingUsageIsNotZero() {
        var missing = CacheUsageInspector.inspect(null);
        assertThat(missing.usagePresent()).isFalse();
        assertThat(missing.read().state())
                .isEqualTo(CacheFieldState.UNKNOWN);

        var empty = CacheUsageInspector.inspect(new EmptyUsage());
        assertThat(empty.usagePresent()).isFalse();
        assertThat(empty.promptTokens()).isNull();
    }

    @Test
    void positiveReadAndUnknownWriteAreDifferent() {
        var usage = new DefaultUsage(
                2000, 180, 2180, null, 1200L, null);

        var result = CacheUsageInspector.inspect(usage);
        assertThat(result.promptTokens()).isEqualTo(2000);
        assertThat(result.read().state())
                .isEqualTo(CacheFieldState.POSITIVE);
        assertThat(result.read().tokens()).isEqualTo(1200L);
        assertThat(result.write().state())
                .isEqualTo(CacheFieldState.UNKNOWN);
    }

    @Test
    void explicitZeroIsPreserved() {
        var usage = new DefaultUsage(
                1000, 80, 1080, null, 0L, 0L);

        var result = CacheUsageInspector.inspect(usage);
        assertThat(result.read().state())
                .isEqualTo(CacheFieldState.EXPLICIT_ZERO);
        assertThat(result.write().state())
                .isEqualTo(CacheFieldState.EXPLICIT_ZERO);
    }

    @Test
    void canReportBothCacheDirections() {
        var usage = new DefaultUsage(
                2000, 180, 2180, null, 1200L, 300L);

        var result = CacheUsageInspector.inspect(usage);
        assertThat(result.read().tokens()).isEqualTo(1200L);
        assertThat(result.write().tokens()).isEqualTo(300L);
    }

    @Test
    void rejectsNegativeCacheValue() {
        assertThat(CacheQuantity.from(-1L).state())
                .isEqualTo(CacheFieldState.INVALID);
    }
}
~~~

These are **data-classification unit tests**; they do not prove a real provider returned accurate metadata. Integration tests are still needed to verify provider adapters, SDKs, streaming mode, and Spring AI versions.

## 7. When Can Ordinary Input Be Calculated by Subtraction?

A commonly suggested formula:

~~~text
ordinaryInputTokens =
    promptTokens - cacheReadInputTokens - cacheWriteInputTokens
~~~

**Apply it only when all of the following conditions are verified:**

1. `promptTokens` **includes** both cache read and cache write portions in the adapter version in use.
2. Read and write counts are **non-overlapping** categories according to the provider.
3. Every figure belongs to the **same model call** or an aggregate verified at the same level.
4. Both cache fields contain trustworthy numbers—never replace `null` with 0.
5. No other input token category requires separate accounting under the provider contract.
6. The difference is non-negative and respects reasonable bounds.

Example **assuming verified semantics**:

~~~text
promptTokens         = 2000
cacheReadInputTokens = 1200
cacheWriteInputTokens=  300

ordinaryInputTokens  = 2000 - 1200 - 300 = 500
~~~

However, if `cacheWrite == null`, the result is **UNKNOWN**—do not default to `2000 - 1200`. If subtraction produces a negative number, record `INCONSISTENT_USAGE` and investigate the adapter/provider; never silently clamp with `Math.max(0, value)`.

### 7.1. Defensive Calculator in Java

~~~java
public final class OrdinaryInputCalculator {

    private OrdinaryInputCalculator() {
    }

    // Call only when provider contract confirms:
    // prompt includes cache, and read/write do not overlap.
    public static Long derive(
            int promptTokens, Long read, Long write,
            boolean verifiedAccounting) {

        if (!verifiedAccounting || promptTokens < 0
                || read == null || write == null) {
            return null; // UNKNOWN, cannot derive
        }

        if (read < 0 || write < 0) {
            throw new IllegalArgumentException("Negative cache count");
        }

        long remainder = (long) promptTokens - read - write;

        if (remainder < 0) {
            throw new IllegalStateException(
                    "Cache tokens exceed prompt tokens");
        }

        return remainder;
    }
}
~~~

This logic encodes **a verified set of assumptions**, not an automatic Spring AI calculation. In practice, applications should configure `verifiedAccounting` based on audited provider/version pairs rather than letting callers arbitrarily pass `true`.

## 8. Do Not Double-Count Cache When Calculating Total Tokens or Cost

If `getPromptTokens()` already includes cache reads and writes, then:

~~~text
promptTokens       = 2000
completionTokens   = 180
totalTokens        = 2180

cacheReadTokens    = 1200   // input breakdown
cacheWriteTokens   = 300    // input breakdown

DO NOT compute total = 2180 + 1200 + 300
~~~

The cache breakdown is a **classification of input**, not necessarily extra tokens outside the total.

### 8.1. Estimating Cost Across Categories with Different Unit Prices

A formula is valid only after confirming input categories are **disjoint**:

~~~text
estimatedCost =
    ordinaryInputTokens / 1_000_000 * ordinaryInputRate
  + cacheReadTokens     / 1_000_000 * cacheReadRate
  + cacheWriteTokens    / 1_000_000 * cacheWriteRate
  + outputTokens        / 1_000_000 * outputRate
~~~

Providers may have multiple cache pricing tiers by TTL, modality, or API type; in such cases finer grouping is required. `getNativeUsage()` can help if the adapter preserves raw data.

Example with **completely hypothetical unit prices**:

| Category | Tokens | Price USD / million tokens |
| --- | ---: | ---: |
| Ordinary input | 500 | 2.00 |
| Cache read input | 1,200 | 0.20 |
| Cache write input | 300 | 2.50 |
| Output | 180 | 8.00 |

~~~text
Ordinary =  500 / 1,000,000 * 2.00 = 0.00100 USD
Read     = 1200 / 1,000,000 * 0.20 = 0.00024 USD
Write    =  300 / 1,000,000 * 2.50 = 0.00075 USD
Output   =  180 / 1,000,000 * 8.00 = 0.00144 USD
Estimated total                    = 0.00343 USD
~~~

These figures are purely for practicing the math, **not current pricing for OpenAI, Anthropic, or Bedrock**. If `cacheWrite` is missing, never assume a write price of 0. When exact billing is required, reconcile with official provider billing reports.

### 8.2. Evaluate Cache Benefit Across Multiple Turns, Not a Single Write

A cache write may cost more per token than ordinary input, while multiple subsequent reads save money. When analyzing ROI, combine **cache creation cost + read turn costs + expired/miss turns** over the same observation window; never declare savings solely because `cacheWrite > 0`.

## 9. Cache-Hit Rate and Reused Token Fraction

Two metrics are frequently confused:

| Metric | Conditional Formula | Purpose |
| --- | --- | --- |
| **Request hit rate** | Calls with `read > 0` / calls **with known read status** | How many turns had at least one cache read? |
| **Cached-input fraction** | Sum of cacheRead / sum of promptTokens across **the same fully measured set** | Share of input tokens read from cache |
| **Cache write rate** | Sum of cacheWrite / time | How much new cache is being created? |
| **Usage coverage** | Calls with cache metadata / expected total calls | Is there enough evidence to analyze? |

Example with four calls:

| Call | Prompt Tokens | Cache Read | How to Handle |
| --- | ---: | ---: | --- |
| A | 1,000 | 700 | Known positive |
| B | 2,000 | 0 | Known explicit zero |
| C | 1,500 | `null` | **Missing data** |
| D | 500 | 300 | Known positive |

Assuming prompt tokens include cached reads and examining only A, B, and D:

~~~text
cached-input fraction = (700 + 0 + 300) / (1000 + 2000 + 500)
                      = 1000 / 3500
                      ≈ 28.57%

request hit rate      = 2 / 3 ≈ 66.67%
coverage              = 3 / 4 = 75%
~~~

**Do not put C into the denominator as if `read=0`.** Doing so artificially depresses the cached-input fraction. Likewise, do not report `2/3` as the hit rate **across all requests**, because C's data is missing.

### 9.1. Cache-Eligible Requests Can Still Miss

Cache hits depend on TTL, minimum prefix length, and prefix content. `eligibleCalls` and `callsWithReportedCache` are distinct counts. To measure caching optimization effectiveness, also track the fraction of eligible calls, not just `read>0` counts.

Suggested statuses `CACHE_ELIGIBLE`, `CACHE_INELIGIBLE`, and `CACHE_STATUS_UNKNOWN` are **application designs**, not Spring AI enums.

## 10. Traces and Metrics: Where to Find Cache Data

Spring AI uses Micrometer Observation for `ChatModel` operations, typically named `gen_ai.client.operation`. Usage data can be recorded as **trace attributes**:

| Trace Attribute | Meaning |
| --- | --- |
| `gen_ai.usage.input_tokens` | Normalized input tokens |
| `gen_ai.usage.output_tokens` | Output tokens |
| `gen_ai.usage.total_tokens` | Total usage |
| `gen_ai.usage.cache_read.input_tokens` | Tokens read from cache |
| `gen_ai.usage.cache_creation.input_tokens` | Tokens written/created in cache |

**Not every provider/response populates all of these attributes.** In the Spring AI Reference, this group is documented for model observations; when data is absent, do not infer 0.

At the metrics layer, Spring AI provides `gen_ai.client.token.usage`. When exported to Prometheus, the counter is typically named:

~~~text
gen_ai_client_token_usage_total
~~~

Values `gen_ai_token_type=input`, `output`, and `total` reflect standard token groups. **Do not assume this counter already separates `cache_read` and `cache_write`**; the two cache fields may reside in traces or require additional application instrumentation.

### 10.1. Why Not Compute Production Cache Rates from Raw Traces?

Traces may be **sampled**, e.g., capturing only 10% of requests. A few traces showing `cacheRead>0` are helpful for diagnostics, yet they do not automatically represent overall traffic. To compute production hit rates, use a data source with stable coverage, such as application counters recorded at a single measurement point or official provider reports.

**Choose the right denominator:** a single `ChatClient` request may make multiple `ChatModel` calls due to tool calling. Cache reads per **model call** differ from cache reads per **user request**. If one user request calls the model three times, you cannot take the call hit rate and label it the user hit rate.

### 10.2. Prometheus Has Input, Output, and Total

Example query for input token rate by provider:

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="chat",
    gen_ai_token_type="input"
  }[5m])
)
~~~

Query for output tokens:

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_operation_name="chat",
    gen_ai_token_type="output"
  }[5m])
)
~~~

For a metric containing `input`, `output`, and `total` series, **do not add all three together** because `total` already represents the sum. Use `total` alone, or add `input` and `output` when needed and confirmed both have data.

A flat token counter during an interval **does not prove the model used zero tokens**: calls may simply lack usage data. The `gen_ai.client.operation` timer may still show completed calls increasing.

## 11. Micrometer Example: Creating Cache Metrics with Coverage

If you need a per-provider cache dashboard, the application can emit **custom counters** from `CacheUsageInspector.Snapshot`. The example uses bounded labels without recording user IDs or raw prompts:

~~~java
import io.micrometer.core.instrument.MeterRegistry;

public final class CacheObservationMetrics {

    private final MeterRegistry meters;

    public CacheObservationMetrics(MeterRegistry meters) {
        this.meters = meters;
    }

    public void record(String provider,
            CacheUsageInspector.Snapshot snapshot) {

        // provider must come from an allowlist/bean config, never directly
        // from a user-entered text field.
        if (!snapshot.usagePresent()) {
            meters.counter(
                    "application.cache.usage.calls",
                    "provider", provider,
                    "kind", "all",
                    "status", "USAGE_MISSING"
            ).increment();
            return;
        }

        recordField(provider, "read", snapshot.read());
        recordField(provider, "write", snapshot.write());
    }

    private void recordField(
            String provider,
            String kind,
            CacheQuantity quantity) {

        meters.counter(
                "application.cache.usage.calls",
                "provider", provider,
                "kind", kind,
                "status", quantity.state().name()
        ).increment();

        if (quantity.state() == CacheFieldState.POSITIVE) {
            meters.counter(
                    "application.cache.usage.tokens",
                    "provider", provider,
                    "kind", kind
            ).increment(quantity.tokens());
        }
    }
}
~~~

These are **application metrics**, not default Spring AI metrics. Attach them at **a single recording point per model call** to avoid double-counting. Do not record ChatClient's aggregated usage as if it were an extra model call if the child calls were already recorded.

### 11.1. Adding Missing-Data Statistics

You can define:

| Custom Counter | When Incremented |
| --- | --- |
| `application.cache.usage.calls{status="USAGE_MISSING"}` | No readable `Usage` |
| `application.cache.usage.calls{kind="read",status="UNKNOWN"}` | No read count available |
| `application.cache.usage.calls{kind="read",status="EXPLICIT_ZERO"}` | Read count is 0 |
| `application.cache.usage.calls{kind="read",status="POSITIVE"}` | Read count is positive |
| `application.cache.usage.calls{kind="write",status="POSITIVE"}` | Write count is positive |
| `application.cache.usage.tokens{kind="read"}` | Positive read token count recorded |

Do not assume metric names without verifying how Micrometer/Prometheus normalizes them into series names. For instance, timers and counters use different suffixes depending on the registry.

### 11.2. PromQL for Custom Metrics

Assuming the custom token counter exports as `application_cache_usage_tokens_total`, you can query cache read tokens/minute:

~~~promql
sum by (provider) (
  rate(application_cache_usage_tokens_total{
    kind="read"
  }[5m])
) * 60
~~~

Cache write tokens/minute:

~~~promql
sum by (provider) (
  rate(application_cache_usage_tokens_total{
    kind="write"
  }[5m])
) * 60
~~~

Ratio of calls **with positive reads among calls with reported read status**:

~~~promql
sum by (provider) (
  rate(application_cache_usage_calls_total{
    kind="read",
    status="POSITIVE"
  }[5m])
)
/
sum by (provider) (
  rate(application_cache_usage_calls_total{
    kind="read",
    status=~"POSITIVE|EXPLICIT_ZERO"
  }[5m])
)
~~~

The denominator excludes `UNKNOWN`, so the chart title must explicitly say **"cache read positive rate on reported calls,"** not "cache hit rate across all calls."

When the denominator is 0 or the series is absent, display **insufficient data** rather than showing 0%. Before deploying to production, verify exact series and label names at `/actuator/prometheus`.

## 12. RAG Scenario: Long Prompt Yet Low Cache Reads

RAG can inject different documents into the prompt on each request. An example prompt layout:

~~~text
[Fixed system instructions]
[Tool definitions]
[Conversation history]
[Retrieved chunks for this turn]
[Current question]
~~~

**System instructions and tool definitions** are usually more stable than RAG chunks. Some providers cache by prefix, so the **placement and ordering of prompt sections** can influence cache reuse.

### 12.1. Reasons a Prefix Constantly Changes

- Inserting a timestamp or request ID at the start of the system prompt.
- Changing the order of tool definitions between calls.
- Serializing a map to JSON with unstable key ordering.
- Placing dynamic retrieved content ahead of repeated instructions.
- Embedding per-user metadata at the beginning of otherwise shared prompts.
- Changing models, template versions, cache settings, or routing.
- Cache entries expiring past TTL or requests failing eligibility criteria.

Suggested comparison:

~~~text
Less stable:
  [timestamp] [system] [tool schemas] [RAG] [question]

Likely more stable:
  [fixed system] [fixed tool schemas] [RAG] [question]
~~~

This is a **suggestion to test**, not a guarantee that one layout is always optimal across every provider. Caching can also depend on length thresholds, TTLs, cache breakpoints, and SDK rules.

### 12.2. Optimizing Cache Is Not Equal to Optimizing Relevance

Suppose after increasing the number of RAG chunks:

| Hypothetical Metric | Pipeline A | Pipeline B |
| --- | ---: | ---: |
| Mean input tokens/case | 1,200 | 2,200 |
| Mean cache read tokens/case | 500 | 900 |
| P95 answer latency | 1.4 seconds | 1.9 seconds |
| Relevance pass rate | 82% | 84% |
| Retrieval source coverage | 90% | 92% |

B has more cached tokens, yet total input and latency also rose. You cannot conclude B is better just because cache reads increased. Compare **actual/estimated cost, relevant sources, answer completeness, and quality per expert labels**.

If the judge model or rubric also changed during the experiment, the relevance rate is no longer a stable yardstick for evaluating cache/prompt impact.

## 13. Tool Calling: Aggregated Usage May Already Include Cache Read/Write

A single `ChatClient` exchange may call the model twice in a tool-calling loop, then return a final `ChatResponse` with aggregated usage.

~~~mermaid
sequenceDiagram
    participant U as User
    participant CC as ChatClient
    participant CM as ChatModel
    participant TOOL as Tool
    U->>CC: Ask order status
    CC->>CM: Model call #1
    CM-->>CC: Tool request + Usage #1
    CC->>TOOL: getOrderStatus
    TOOL-->>CC: Tool result
    CC->>CM: Model call #2
    CM-->>CC: Final answer + Usage #2
    CC-->>U: ChatResponse + aggregated Usage
~~~

Spring AI 2.1.0 documents that `UsageCalculator` aggregates **standard input/output/total** as well as cache read/write fields across multiple model calls. The native usage object cannot be merged generically and may be `null` after multi-call aggregation.

Calculation-only example:

| Level | Input | Cache Read | Cache Write | Output |
| --- | ---: | ---: | ---: | ---: |
| Model call #1 | 600 | 300 | 0 | 40 |
| Model call #2 | 900 | 450 | 100 | 120 |
| **ChatClient aggregate** | **1500** | **750** | **100** | **160** |

When reporting cost for **one ChatClient exchange**, use the aggregate row **or** the sum of the two model calls; **never add all three rows together**.

### 13.1. Judge Usage Is Not Automatically Inside the Answer Aggregate

A RAG evaluation might run:

~~~text
Answer ChatClient exchange: aggregated usage across calls
RelevancyEvaluator:         another judge model turn
FactCheckingEvaluator:      possibly another judge turn
Embedding / retrieval:      separate usage if reported by provider/model
~~~

If you want the cost of the **entire evaluation case**, sum **non-overlapping parts** and tag roles as `answer`, `judge`, and `embedding`. When comparing quality, pin the judge model and rubric if your goal is evaluating changes to the answer model/prompt.

### 13.2. Why Null Native Usage After a Tool Loop Is Not an Error

A single OpenAI native object cannot faithfully represent two separate responses, especially when their breakdowns differ. Spring AI can retain aggregated standard usage in `getPromptTokens()` and the cache getters while setting `getNativeUsage()` to `null`.

**Do not infer cache usage is zero because `getNativeUsage() == null`.** Check the two standard cache getters first; if you need provider-specific per-turn breakdowns, instrument each `ChatModel` call.

## 14. Streaming, Cancellations, and Technical Errors

With `ChatClient.stream().chatResponse()`, a `Flux<ChatResponse>` can emit chunks with partial metadata. Some providers send usage only at the end of the stream; when connections fail or users cancel early, full usage may not arrive.

**Do not mechanically sum cache counts across every chunk:**

~~~java
// ANTI-PATTERN: can both throw NPE and double-count.
long totalRead = chunks.stream()
        .mapToLong(c -> c.getMetadata()
                .getUsage().getCacheReadInputTokens())
        .sum();
~~~

This snippet rests on wrong assumptions: per-chunk usage is not necessarily an **incremental delta**, getters can be `null`, and trailing metadata may never arrive.

### 14.1. Stream State Classification

| Application Status | Meaning |
| --- | --- |
| `STREAM_COMPLETED` | Normal completion signal received |
| `STREAM_CANCELLED` | Subscriber canceled before completion |
| `STREAM_ERROR` | Publisher emitted `onError` |
| `USAGE_COMPLETE` | Sufficient usage received per application criteria |
| `USAGE_PARTIAL` | Only partial token/cache data available |
| `USAGE_UNKNOWN` | No evidence to draw conclusions |

These names are not default Spring AI usage enums. When usage is missing due to cancellation/error, **do not assign $0** to that call; the provider may already have processed and billed part of it. For accurate billing reconciliation, check provider-side reports.

### 14.2. A Stream with Read Metadata but No Write Metadata

You may observe `cacheRead > 0` while write is missing. Record **read known, write unknown**; do not assume write=0, especially if the adapter currently exposes only the read getter. Conversely, seeing write > 0 and read `null` does not count as a cache hit.

## 15. Usage Records for Version Comparisons

An evaluation case should store enough data to analyze **quality, cost, and coverage**:

~~~json
{
  "caseId": "return-policy-051",
  "datasetVersion": "rag-eval-v7",
  "workflowRole": "answer",
  "springAiVersion": "2.1.0",
  "provider": "example-provider",
  "requestedModel": "answer-model-alias",
  "reportedModel": "answer-model-revision",
  "promptVersion": "answer-v12",
  "retrieverVersion": "retriever-v5",
  "usageState": "REPORTED",
  "promptTokens": 2000,
  "completionTokens": 180,
  "totalTokens": 2180,
  "cacheReadInputTokens": 1200,
  "cacheWriteInputTokens": null,
  "cacheReadState": "POSITIVE",
  "cacheWriteState": "UNKNOWN",
  "ordinaryInputTokens": null,
  "latencyMs": 1220,
  "relevancePass": true
}
~~~

This is an **application-designed schema**, not a payload emitted automatically by Spring AI. `ordinaryInputTokens=null` is intentional: because write tokens are unknown, subtraction cannot be verified. `relevancePass=true` is merely an illustrative evaluation label and does not prove factual accuracy outside context.

### 15.1. Distinguishing Data Provenance

A production record may need:

- `usageOrigin=PROVIDER_REPORTED` or `ESTIMATED`.
- `cacheMetricsOrigin=SPRING_AI_ADAPTER`, `NATIVE_SDK`, or `UNAVAILABLE`.
- `accountingRulesVersion` indicating whether cache read/write are included in input.
- `pricingRulesVersion` and currency unit.
- `traceId`, model call role, and streaming status.
- `rawMetadataAvailable` if raw data is retained under security policy.

Never attach unique `caseId` or request UUID values as Prometheus low-cardinality labels. Use access-controlled traces/logs to trace individual cases.

## 16. Security: You Do Not Need Raw Prompts to Track Cache Tokens

By default, Spring AI does not emit prompt/completion content because they can be sensitive. Related flags:

~~~properties
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
~~~

Typically, tracking cache reads and writes only requires `Usage` metadata—not logging actual system prompts, RAG documents, or user messages.

Avoid putting into metric labels:

- API keys, bearer tokens, or endpoints with secrets.
- Emails, phone numbers, user IDs, order IDs.
- Prompts, completions, tool arguments, RAG documents.
- Unique request IDs or case IDs.
- Arbitrary user-supplied model/deployment names with unbounded cardinality.

If you need deeper investigation into cache misses, compare **prompt versions or controlled checksums** rather than storing full production prompts. Whenever raw content is genuinely required, enforce proper approval, redaction, retention, and access controls.

## 17. Troubleshooting Common Issues

| Symptom | Do Not Conclude Immediately | Investigation Path |
| --- | --- | --- |
| `cacheRead=null` | Provider definitely had 0 hits | Check adapter support, native metadata, and stream status |
| `cacheRead=0` | Cache disabled or provider broken | Verify real provider data, prompt eligibility, and TTL |
| `cacheWrite>0`, no read yet | Cost savings already achieved | Wait for read data and account for cache-creation cost |
| Input tokens jump after upgrade | Prompt got longer | Check Spring AI 2.0.3 accounting changes |
| Derived ordinary input is negative | Ordinary = 0 | Check faulty token-group assumptions and call scope |
| Cache reads drop after prompt edit | Adapter broke | Inspect prefix changes, tool definitions, TTL, routing |
| Cost rises while total tokens stay flat | Model used more tokens | Check cache pricing mix, rate version, and retries |
| Token counter lacks cache breakdown | No caching occurred | Check trace attributes or add custom metrics |
| Cache read positive yet latency stays high | Cache is useless | Check network, output tokens, tool loops, provider load |
| High cache reads yet relevance drops | Cache caused wrong answers | Inspect dataset, context, prompt, and judge |
| Native usage null after tool loop | All cache info was lost | Read standard aggregate getters or per-model-call data |
| Stream canceled and usage missing | The call was definitely free | Reconcile with provider billing |
| All usage values are 0 | Model consumed 0 tokens | Check `EmptyUsage`, mocks, and missing metadata |

### 17.1. Debugging Workflow When Cache Reads Drop

1. Confirm `getUsage()` exists and is not `EmptyUsage`.
2. Check whether `cacheRead` is a real number, `0L`, or `null`; record the corresponding status.
3. Check provider/model, Spring AI version, adapter, and SDK.
4. Check whether `getPromptTokens()` includes cache tokens in that version.
5. Inspect prompt prefixes, system messages, tool ordering, and RAG context.
6. Inspect TTL/eligibility, backend routing, and traffic composition.
7. Compare read/write counts, latency, token usage, and estimated cost.
8. Cross-check RAG and judge quality on the same dataset.
9. Document evidence-backed causes, marking `UNKNOWN` if unverified.

## 18. Hands-On Exercises

### Exercise 1. Classifying Metadata

Create three `DefaultUsage` instances with `cacheRead = null`, `0L`, and `750L`. Use `CacheUsageInspector` to classify them. Explain why `null` must never be converted to 0.

### Exercise 2. Testing Version Changes

Suppose one pipeline uses Spring AI 2.0.2 and another uses 2.1.0 with the Anthropic adapter. Design an accounting rule table to ensure prompt token comparisons are not skewed by the change in cached-input accounting.

### Exercise 3. Conditional Ordinary Calculation

Given input=2,000, read=1,200, write=300, and confirmation that the two cache groups do not overlap, calculate ordinary input. Then test write=null and read=2,500, explaining when the result is `UNKNOWN` versus `INVALID`.

### Exercise 4. Cache Write and Cost

Using the hypothetical unit prices in Section 8, calculate cost across ordinary/read/write/output groups. Test a case where cache writes are priced differently by TTL, and explain why a single flat rate cannot be applied without a breakdown.

### Exercise 5. Prometheus Cache Metrics

Create custom metrics as in Section 11 and inspect `/actuator/prometheus` output. Plot cache read tokens/minute, write tokens/minute, and positive read ratio **on reported samples**, while also surfacing missing data.

### Exercise 6. Stable RAG Prefix

Build a 20-question dataset with varying RAG chunks. Compare two prompt-assembly patterns with a stable versus unstable system/tool prefix. Measure cache read/write, latency, tokens, and relevance while holding the judge model/rubric fixed.

### Exercise 7. Tool Calling and Judge

Have `ChatClient` call the model twice in a tool loop, followed by `RelevancyEvaluator` calling a separate judge. Read both aggregate usage and per-model-call usage, and identify which pieces are added once to compute the total case cost.

### Exercise 8. Canceled Streaming

In an integration test, intentionally cancel a stream mid-way. Check whether trailing usage arrives and record `USAGE_PARTIAL` or `USAGE_UNKNOWN` appropriately; never record \$0 cost when metadata is missing.

## 19. Summary

Three essential principles:

1. **Cache read**, **cache write**, and **ordinary input** are distinct concepts; positive reads are evidence of cache reuse, positive writes are evidence of cache creation, and ordinary input requires verified provider rules to determine.
2. **Missing data is not zero.** `null`, `EmptyUsage`, `0L`, and positive counts must be classified separately. Dashboards should transparently show cache-metric coverage.
3. **Do not double-count usage.** Since Spring AI 2.0.3, Anthropic/Bedrock include cached input in `getPromptTokens()`; never re-add cache read/write on top. Never add ChatClient aggregates together with child calls when summing costs.

When evaluating Spring AI applications using relevance, fact checking, and RAG/tool-calling data, place cache usage alongside **output quality, latency, tokens, cost, and prompt/model/pipeline versions**. Caching helps optimize operations, yet by itself never confirms that retrieved data is right or that answers are appropriate.

## References

- [Spring AI Reference — Chat Response Metadata / Prompt Cache Usage Metrics](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): cache getters, provider table, cumulative usage, and native usage in tool calling.
- [Spring AI Upgrade Notes — Prompt Token Usage with Caching](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-0.html): Spring AI 2.0.3 changes for Anthropic and Bedrock.
- [Spring AI API — Usage](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/Usage.html): `getPromptTokens()`, `getCacheReadInputTokens()`, `getCacheWriteInputTokens()`.
- [Spring AI API — DefaultUsage](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/DefaultUsage.html): six-argument constructor and cache fields.
- [Spring AI API — EmptyUsage](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/EmptyUsage.html): placeholder usage returning zeros.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): ChatModel observations, cache trace attributes, and token metrics.
- [OpenAI API — Prompt Caching](https://developers.openai.com/api/docs/guides/prompt-caching): cache token categories and API/provider breakdown interpretation.
- [Claude Platform Docs — Prompt Caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching): native cache creation/read usage, TTL, and category-based billing.
