# Calculating Cost from Actual Usage and Provider Pricing

When integrating AI models into a Spring Boot application, cost does not depend solely on request count. Each request can consume different amounts of input and output tokens; some models price cache-read tokens, cache-write tokens, audio, images, or reasoning tokens separately. A flow with tool calling can also perform multiple model calls before returning the final result.

Spring AI provides `ChatResponseMetadata` and `Usage` to read the figures returned by the provider. Combining usage data with the pricing schedule for the exact model, tier, and effective date lets the application compute cost per request, user, tenant, task, and month. The key is normalizing usage to each provider's billing rules, preserving pricing history, and reconciling calculations against actual invoices.

## 1. Factors That Make Up AI Cost

For token-billed chat APIs, base cost typically consists of input tokens and output tokens:

\[
\text{Token cost} =
\frac{\text{Input tokens}}{1,000,000}\times\text{Input price/MTok}
+\frac{\text{Output tokens}}{1,000,000}\times\text{Output price/MTok}
\]

Where MTok stands for one million tokens. However, actual pricing can break down further:

- Standard input and input read from prompt cache.
- Tokens newly written to cache, which may have a different rate than standard input.
- Output tokens, sometimes including reasoning/thinking tokens depending on the provider's billing rules.
- Modality-specific tokens such as audio or image tokens.
- Per-request fees, audio seconds, TTS characters, generated images, or tool invocation fees.
- Surcharges by tier, context window, regional endpoint, processing speed, or batch/priority mode.

Beyond model fees, the application may pay additionally for embeddings, reranking, vector databases, object storage, web search, external tools, networking, and application hosting infrastructure. Therefore, distinguish **model API cost** from **total operational cost of the AI feature**.

## 2. Reading Actual Usage from Spring AI

Spring AI provides `ChatResponseMetadata` on `ChatResponse`. Metadata can contain response ID, model, rate limit, prompt metadata, and usage. `Usage` exposes prompt tokens, completion tokens, total tokens, and provider-native usage.

When using `ChatClient`, obtain `ChatResponse` via `.chatResponse()`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.stereotype.Service;

@Service
public class AiUsageService {

    private final ChatClient chatClient;

    public AiUsageService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public ChatResponse ask(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .chatResponse();
    }

    public void recordUsage(ChatResponse response) {
        ChatResponseMetadata metadata = response.getMetadata();
        Usage usage = metadata == null ? null : metadata.getUsage();

        if (usage == null) {
            // Provider did not return standard usage for this request.
            return;
        }

        Integer promptTokens = usage.getPromptTokens();
        Integer completionTokens = usage.getCompletionTokens();
        Integer totalTokens = usage.getTotalTokens();
        Long cacheReadTokens = usage.getCacheReadInputTokens();
        Long cacheWriteTokens = usage.getCacheWriteInputTokens();

        String model = metadata == null ? null : metadata.getModel();
        String responseId = metadata == null ? null : metadata.getId();

        // Store these fields in the usage ledger with request/task/tenant ID.
        // Do not log entire prompts or responses just to compute cost.
    }
}
```

`promptTokens` is the token count used to process the prompt; `completionTokens` is the token count generated for the response; `totalTokens` is usually the sum of the two groups. Values may be absent if the provider or adapter does not supply usage. Keep unavailable status as `null` or a dedicated state rather than converting it to `0`, because "unreported" differs from "zero consumed".

### 2.1. Usage and Rate-Limit Metadata Are Different Concepts

`Usage` describes the resources consumed by the request. `RateLimit` describes the account/provider's limits and remaining quota, such as remaining requests or tokens and reset timestamps. Never use remaining quota counts for billing; use usage and pricing schedules to calculate cost.

Some providers return rate-limit info in HTTP headers. Spring AI adapters may map those values into `ChatResponseMetadata.getRateLimit()`. Support depends on each model implementation; when no data is available, Spring AI may return `EmptyRateLimit` with zero accessors. Distinguish this case from an actual remaining quota of 0.

### 2.2. Usage in Streaming

With `.stream()`, usage metadata may appear only on the final chunk or depend on how the provider supports usage during streaming. Do not sum `completionTokens` across every chunk unless chunks carry independent incremental usage. Check the final response and adapter documentation; if the provider omits usage in streams, record an unavailable status or use a measurement mechanism explicitly marked as estimated. Never substitute chunk character counts for actual billing tokens.

## 3. Cache Tokens and Normalizing Usage

Prompt caching can lower costs when part of a prompt repeats across requests. However, providers represent cache tokens differently:

| Provider | Example Native Fields | Common Billing Rule |
|---|---|---|
| OpenAI | `prompt_tokens`, `cached_tokens` in prompt token details | Total prompt tokens may include cached tokens; subtract cached tokens from standard-rate input |
| Anthropic | `input_tokens`, `cache_read_input_tokens`, `cache_creation_input_tokens` | Standard input, cache read, and cache write are reported in separate buckets; total input is the sum of all three |
| Google Gemini | `promptTokenCount`, `cachedContentTokenCount`, and other usage metadata | Consult model/API docs to confirm whether cached tokens are included in prompt total or reported separately |

Spring AI 2.1 provides unified accessors `Usage.getCacheReadInputTokens()` and `Usage.getCacheWriteInputTokens()` when supported by the adapter. These methods can return `null` if the provider does not support them or the request had no cache hit/write. When needing to distinguish the two cases, inspect native usage and adapter documentation.

Do not mechanically take `promptTokens` and add cache read/write tokens on top. In some APIs, cache tokens are already included in the prompt total; in others, the standard input field represents only the uncached portion. Adding incorrectly can double-count tokens or omit cache write charges.

### 3.1. Normalizing into Billable Buckets

To share one formula, build a per-provider/model adapter layer that converts native usage into non-overlapping buckets:

| Normalized Bucket | Meaning |
|---|---|
| `uncachedInputTokens` | Input tokens billed at the standard input rate |
| `cacheReadInputTokens` | Input tokens read from cache |
| `cacheWriteInputTokens` | Input tokens newly written to cache |
| `outputTokens` | Output tokens billed at the model's output rate |
| `audioInputUnits` / `audioOutputUnits` | Audio units if the provider bills separately by token, second, or minute |
| `imageUnits` | Image units or image tokens when priced separately |
| `toolRequests` | Number of tool calls carrying separate charges |

Token buckets must be mutually exclusive according to the provider's billing rules. The adapter needs to know whether `promptTokens` already includes cached tokens, how cache creation is billed, and how reasoning, image/audio, and other specialized fields are accounted for.

For example, if one API reports 10,000 total prompt tokens including 4,000 cached tokens, the normalized buckets are 6,000 standard input and 4,000 cache read. If another API reports 6,000 standard input, 4,000 cache read, and 1,000 cache write separately, keep those three buckets as-is. Do not force two native schemas into the same subtraction if field definitions differ.

### 3.2. Tool Calling Can Produce Multiple Model Calls

A conversation turn with tool calling can involve: the model emitting a tool call, the application executing the tool, and then the model receiving the tool result and generating an answer. Thus, a single user action can consume tokens across multiple model calls.

In Spring AI 2.1, `Usage` on the response of a multi-step tool-calling flow is accumulated across the model calls in the exchange. `UsageCalculator` sums standard counts and cache metrics. However, provider-specific native usage cannot be merged; `getNativeUsage()` may return `null` after aggregating multiple calls.

If every step uses the same model and pricing, aggregated usage is helpful for computing total token cost. If a workflow can switch models/providers between steps, record each model call individually along with its model ID, provider ID, and corresponding price card. Never apply a single price schedule to the summed tokens of different models.

## 4. Reading Pricing for the Exact Model and Billing Conditions

Provider pricing is usually published per one million tokens or per specific unit. Before calculating, identify all relevant attributes:

- Exact provider and model ID invoked.
- API/endpoint used, since the same provider can offer multiple APIs with different billing.
- Processing tier: standard, batch, flex, priority, or negotiated tier.
- Context window or prompt length threshold if pricing changes with context size.
- Processing region and global vs. regional endpoint.
- Input, output, cache read, cache write, and modality-specific rates.
- Effective date window of the pricing schedule.
- Currency, taxes, discounts, credits, or contractual adjustments.

Do not hard-code prices inside Java services. Store pricing in versioned configuration or database tables with `effectiveFrom`/`effectiveTo`. Every usage record should reference the exact price card used for calculation so historical bills remain explainable after provider price changes.

### 4.1. Fields to Store in a Price Card

A minimal price card can contain:

| Field | Example |
|---|---|
| `providerId` | `openai`, `anthropic`, `google` |
| `modelId` | Exact model ID from configuration/response |
| `apiType` | Chat Completions, Responses, Messages, Gemini API |
| `serviceTier` | `standard`, `batch`, `priority` |
| `region` | `global`, `us`, or a specific region |
| `contextBand` | Context length tier governing pricing |
| `inputPricePerMillion` | Standard input price / 1M tokens |
| `cacheReadPricePerMillion` | Cache read price / 1M tokens |
| `cacheWritePricePerMillion` | Cache write price / 1M tokens |
| `outputPricePerMillion` | Output price / 1M tokens |
| `currency` | `USD` |
| `effectiveFrom`, `effectiveTo` | Time range when the pricing is effective |
| `sourceUrl`, `retrievedAt` | Source URL and update timestamp |

For multimodal models or services charged per request/second/character, add separate rate cards per unit. Never fold an audio-minute rate into a token rate if the provider publishes a different billing structure.

### 4.2. Prices Change Over Time

Providers can update models, cut prices, change tiers, add cache fees, or retire older models. Check official pricing before launching or adjusting budgets. Some pricing pages also differentiate rates by regional endpoint, batch mode, context window, or service tier.

Do not copy numbers from blog posts, comparison articles, or unofficial pages into your billing system. Store official pricing snapshots with effective dates; if an enterprise contract has custom pricing, use the contracted invoice or rate card rather than public list prices.

## 5. Token Cost Calculation Formula

Once usage is normalized into non-overlapping buckets, the formula can be written as:

\[
\begin{aligned}
C_{token} = \frac{1}{1,000,000}(&U_iP_i + C_rP_r \\
&+ C_wP_w + U_oP_o)
\end{aligned}
\]

Where:

- \(U_i\): uncached input tokens.
- \(C_r\): cache read input tokens.
- \(C_w\): cache write input tokens.
- \(U_o\): output tokens.
- \(P_i, P_r, P_w, P_o\): corresponding prices per one million tokens.

If the provider does not support caching, cache buckets are 0 and input is billed at the standard input rate. If the provider bills cache writes as a multiplier of the input price, either store the converted cache-write rate in the price card or store the multiplier alongside the rate card for consistent calculation.

## 6. Implementing the Cost Calculator with BigDecimal

Never use `double` for monetary calculations because floating-point errors accumulate across millions of requests. Use `BigDecimal`, preserve precision during calculation, and round only for display or invoice reconciliation.

Example data model for normalized usage and pricing:

```java
import java.math.BigDecimal;
import java.time.LocalDate;

public record BillableUsage(
        long uncachedInputTokens,
        long cacheReadInputTokens,
        long cacheWriteInputTokens,
        long outputTokens) {
}

public record PriceCard(
        String providerId,
        String modelId,
        String serviceTier,
        String currency,
        LocalDate effectiveFrom,
        LocalDate effectiveTo,
        BigDecimal inputPricePerMillion,
        BigDecimal cacheReadPricePerMillion,
        BigDecimal cacheWritePricePerMillion,
        BigDecimal outputPricePerMillion) {
}
```

Calculator:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class TokenCostCalculator {

    private static final BigDecimal ONE_MILLION =
            new BigDecimal("1000000");

    public BigDecimal calculate(BillableUsage usage, PriceCard price) {
        return charge(usage.uncachedInputTokens(), price.inputPricePerMillion())
                .add(charge(usage.cacheReadInputTokens(),
                        price.cacheReadPricePerMillion()))
                .add(charge(usage.cacheWriteInputTokens(),
                        price.cacheWritePricePerMillion()))
                .add(charge(usage.outputTokens(), price.outputPricePerMillion()))
                .setScale(10, RoundingMode.HALF_UP);
    }

    private BigDecimal charge(long tokens, BigDecimal pricePerMillion) {
        if (tokens < 0) {
            throw new IllegalArgumentException("Token count cannot be negative");
        }
        if (tokens == 0) {
            return BigDecimal.ZERO;
        }
        if (pricePerMillion == null) {
            throw new IllegalStateException("Missing rate for bucket with usage");
        }

        return BigDecimal.valueOf(tokens)
                .multiply(pricePerMillion)
                .divide(ONE_MILLION, 12, RoundingMode.HALF_UP);
    }
}
```

This code assumes all rates in a `PriceCard` share the same currency and per-million-token unit. If a bucket is unsupported by a provider, configure its rate according to provider billing rules; if actual usage arrives without a rate, the calculator fails fast rather than silently dropping cost.

Select the price card by `providerId`, `modelId`, tier, region, context band, and request timestamp. Never use the latest price card to recalculate historical requests after prices have changed.

## 7. Example Cost Calculation for One Request

Suppose an illustrative price card has the following hypothetical rates. These numbers are for practicing the calculation, not an actual provider's pricing:

| Bucket | Usage | Hypothetical Rate / 1M Tokens | Cost |
|---|---:|---:|---:|
| Uncached input | 12,000 | 2.00 USD | 0.0240 USD |
| Cache read | 8,000 | 0.20 USD | 0.0016 USD |
| Cache write | 1,000 | 2.50 USD | 0.0025 USD |
| Output | 1,500 | 10.00 USD | 0.0150 USD |
| **Total** | **22,500** | — | **0.0431 USD** |

Calculation:

\[
C = \frac{12,000\times2 + 8,000\times0.2 + 1,000\times2.5 + 1,500\times10}{1,000,000}
= 0.0431\text{ USD}
\]

The example processes 22,500 total tokens, but cost cannot be computed by multiplying 22,500 by a single rate because each bucket has a different price.

## 8. Calculating Cost Across an Entire Workflow

The cost of a single user action can span multiple line items:

```text
One customer support interaction
  ├─ Chat model: classify the request
  ├─ Embedding: vectorize the question
  ├─ Vector search: retrieve documents
  ├─ Chat model: draft the answer
  ├─ Tool: look up order via internal/external API
  ├─ Chat model: synthesize tool output
  └─ TTS: read the answer as audio (if selected by user)
```

Total workflow cost:

\[
C_{workflow}=\sum C_{model\ calls}+C_{embedding}+C_{rerank}
+C_{tools}+C_{media}+C_{storage}+C_{infrastructure}
\]

Some services bill per request or duration rather than tokens. For example, web search may bill per search call; TTS may bill per character, token, or audio unit; image generation may bill by image resolution and quality. Store those usage types separately and apply each service's dedicated rate card.

### 8.1. Include Retries and Fallbacks

If the first request times out after the provider already processed and billed it, and the application retries or fails over to a secondary provider, costs can accrue across multiple calls. Do not store only the final call.

Every model invocation should record:

- `requestId` and `workflowId` to correlate calls.
- `providerId`, `modelId`, endpoint, and service tier.
- Attempt number, retry/fallback reason, and result status.
- Usage, price card version, and computed cost.
- `tenantId`, `userId`, or `taskType` per data authorization policies.

Compute total workflow cost by summing all invocations, including failed attempts for which the provider still reported usage. If the provider omits usage on a failed request, mark it as undetermined and reconcile against the invoice instead of assigning zero cost.

### 8.2. Cost per Successful Task

Cost per request does not reflect final efficiency if some requests fail or must be re-run. A useful metric is:

\[
\text{Cost per successful task}=
\frac{\text{Total cost of all attempts}}{\text{Number of successfully completed tasks}}
\]

For example, Model A costs 0.02 USD per call but succeeds on only 80% of tasks. Model B costs 0.025 USD per call and succeeds on 98%. When factoring in retries or human corrections, the cheaper per-request model can be more expensive per successful task.

## 9. Aggregating Cost by Day, Month, User, and Tenant

A usage ledger can store one record per model invocation:

| Field | Purpose |
|---|---|
| `occurredAt` | Timestamp when usage occurred |
| `workflowId` / `requestId` | Links steps within one operation |
| `providerId` / `modelId` | Selects the right pricing schedule |
| `priceCardId` | Preserves the pricing version applied |
| `promptTokens`, `completionTokens` | Standard Spring AI usage |
| `cacheReadTokens`, `cacheWriteTokens` | Cache usage, if any |
| `billableUsage` | Non-overlapping buckets after normalization |
| `costAmount`, `currency` | Calculated cost |
| `tenantId`, `taskType` | Allocates cost by business scope |
| `status`, `attempt` | Success, error, retry, or fallback |

From the ledger, you can aggregate:

- Cost by model/provider and service tier.
- Cost by day, week, month, and billing period.
- Cost by user, tenant, feature, or task type.
- Input/output/cache ratios and average tokens per request.
- Retry/fallback cost and cost of failed requests.
- Cost per successful task.
- Top workflows consuming high tokens or abnormal cost.

When summing, group by currency first. Only add USD to USD, or VND to VND after converting at a recorded exchange rate. Store the exchange rate, source, and conversion date so reports remain reproducible.

## 10. Estimating Budgets from Real Traffic

To forecast monthly budgets, you need actual usage data by task type. A simple model:

\[
\text{Monthly cost} = \sum_{t=1}^{n}
\text{Requests}_t\times\text{Average cost per request}_t
\]

Where each task group may use different models, prompts, and output lengths. Example:

| Task | Requests/Month | Avg Cost/Request | Monthly Cost |
|---|---:|---:|---:|
| Ticket classification | 100,000 | 0.0008 USD | 80 USD |
| RAG Q&A | 40,000 | 0.012 USD | 480 USD |
| Document analysis | 5,000 | 0.08 USD | 400 USD |
| Audio generation | 2,000 | 0.025 USD | 50 USD |
| **Total** | **147,000** | — | **1,010 USD** |

These numbers only illustrate budget modeling. Once data is available, use actual distributions and examine p50/p95 tokens, not just averages. A handful of rare long requests can account for most of the spend.

To build reliable forecasts:

1. Collect usage across at least one representative traffic cycle.
2. Group by model, task type, tenant, and modality.
3. Calculate mean, p50, p95 costs, and retry rates.
4. Multiply by projected volume, accounting for seasonality and growth.
5. Build low/base/high scenarios for token lengths and request volumes.
6. Set alert thresholds and hard caps per tenant/feature if needed.
7. Compare forecasts against actual invoices to calibrate.

## 11. Monitoring and Reconciling Against Provider Invoices

API usage lets the application estimate cost per request. Provider invoices remain the final source of truth because they may include discounts, credits, batch pricing, regional uplifts, tool fees, or contractual adjustments.

A reconciliation workflow should include:

1. Aggregate the usage ledger by provider, project, model, and billing period.
2. Recompute cost using the price card effective at each request's timestamp.
3. Pull invoice/usage exports from the provider console.
4. Compare token counts, models, tiers, regions, and non-token fees.
5. Investigate requests missing usage, unrecorded retries, or changed model aliases.
6. Document discrepancies, root causes, and adjustments with an audit trail.

Do not expect API figures and invoices to match to the last digit if the provider applies rounding rules, batch discounts, credits, or charges omitted from response metadata. Large discrepancies, however, must be investigated.

## 12. Special Considerations in Cost Calculation

### 12.1. Reasoning/Thinking Tokens

Some models have dedicated tokens for reasoning or thinking. Depending on the provider, they may be counted inside output tokens, surfaced separately in native usage, or billed differently. Never add reasoning tokens on top of `completionTokens` if they are already included. Read model docs and native usage to prevent double counting.

### 12.2. Image and Audio Tokens

Images may be billed by image tokens, resolution, patch/crop count, or image units. Audio may be billed by input/output audio tokens, seconds/minutes, or combined with text tokens. Do not substitute file size or character count for provider-reported usage.

If the adapter omits modality details, mark cost as estimated or pull figures from provider usage exports. Never assign all multimodal charges to the text input rate.

### 12.3. Embeddings and Auxiliary Models

A RAG request typically calls an embedding model for the query; when new documents are ingested, there is also embedding cost for document chunks. Rerankers can have their own pricing schedules. Tracking only the chat model understates true AI cost.

Record usage separately for embeddings, reranking, moderation, transcription, and TTS, linked by workflow ID for feature or tenant attribution.

### 12.4. Application Cache vs. Provider Prompt Cache

These two cache types behave differently:

- **Application response cache:** the application returns a stored result without calling the model. When a cache hit genuinely skips the provider call, zero new model usage is incurred.
- **Provider prompt cache:** the request is still sent to the provider, but a portion of input tokens is read from cache and may be billed at a lower rate.

Do not record an application cache hit as a provider cache read. Track application-layer cache hits and provider-reported cache reads/writes separately.

### 12.5. Currency, Taxes, and Discounts

Providers typically publish prices in USD, while invoices may be converted to another currency or include regional taxes. If internal reporting is in VND, keep the original cost, exchange rate, conversion date, and converted amount. Never overwrite the original USD figure with a converted number.

## 13. Data-Driven Cost Optimization

Once you have a usage ledger, optimize based on specific drivers:

- Shorten system prompts or drop obsolete conversation history.
- Use prompt caching for long, stable prefixes when supported by the provider.
- Route classification or simple tasks to smaller models.
- Cap output tokens according to real product needs.
- Use structured output with only required fields.
- Trim RAG context, deduplicate passages, and improve retrieval precision.
- Invoke tools only when genuinely needed and cap tool-calling rounds.
- Use batch APIs for non-real-time workloads when discounted pricing applies.
- Cache reusable, non-sensitive results at the application layer.
- Monitor retries/fallbacks to eliminate cost spikes from errors or timeouts.

Never optimize by cutting tokens to the point where quality degrades. Track cost per successful task, accuracy, human escalation rate, and latency together to pick the right trade-offs.

## 14. Securing Usage Data and Cost Ledgers

Usage records can include tenant ID, model ID, timestamp, request ID, and operational metadata. Storing full prompts or responses is unnecessary for cost calculation. If content linkage is required, store reference IDs protected by access controls.

Principles:

- Never log API keys, authorization headers, or sensitive raw payloads.
- Restrict read access to usage ledgers and invoice exports.
- Partition data by tenant when isolation is required.
- Keep an audit trail for adjustments to price cards or historical costs.
- Define retention policies for granular usage and summary reports.
- Never let clients supply `modelId`, `tenantId`, or price card IDs for usage recording; the backend must determine those values.

## 15. Testing the Cost Calculator

Unit tests for the calculator should cover at least:

| Scenario | Expected Outcome |
|---|---|
| Missing usage | Mark unavailable; do not treat as 0 unless verified |
| Input tokens only | Calculate at input rate |
| Output tokens only | Calculate at output rate |
| Cache read/write present | Apply exact rate to each bucket without double counting |
| Token count equals 0 | Bucket cost equals 0 |
| Negative token count | Reject invalid usage data |
| Missing rate for non-zero bucket | Raise price card configuration error |
| Expired pricing schedule | Do not apply that price card to new requests |
| Model/tier/region mismatch | Never select the wrong rate card |
| Retries and tool loops | Sum all invocations, not just the final response |
| Mixed currencies | Never add directly without currency conversion |
| Rounding | Keep full precision while summing; round only on display/reconciliation |

Beyond unit tests, test normalization adapters using native usage fixtures from each provider. When a provider changes its API response, tests will catch missing or double-counted buckets. Periodic reconciliation against invoice exports is a vital integration check.

## 16. Implementation Checklist

- [ ] Retrieve usage from `ChatResponseMetadata.getUsage()` when provided by the provider.
- [ ] Record provider ID, model ID, request ID, and workflow ID.
- [ ] Separate prompt tokens, completion tokens, total tokens, and cache metrics.
- [ ] Normalize native usage into non-overlapping billable buckets.
- [ ] Handle null/unavailable usage without defaulting to zero.
- [ ] Account for cumulative usage in tool-calling loops and retries/fallbacks.
- [ ] Record each invocation individually when workflows can span multiple models or providers.
- [ ] Maintain price cards by model, API, tier, region, context band, and effective date.
- [ ] Use `BigDecimal` for monetary calculations.
- [ ] Account for modality, tool, embedding, rerank, and non-token infrastructure fees when applicable.
- [ ] Aggregate by request, workflow, user, tenant, and billing period.
- [ ] Retain original currency, exchange rate, and conversion date if reporting in VND.
- [ ] Reconcile the usage ledger against provider invoices/exports.
- [ ] Test caching, missing usage, retries, tool loops, and expired price cards.
- [ ] Secure the usage ledger and avoid storing unnecessary sensitive payloads.

## References

- [Spring AI Reference – Chat Response Metadata and Usage](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI Javadoc – Usage](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/Usage.html)
- [OpenAI API Pricing](https://developers.openai.com/api/docs/pricing)
- [Anthropic API Pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- [Anthropic Prompt Caching and Usage Fields](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- [Google Gemini API Pricing](https://ai.google.dev/gemini-api/docs/pricing)

## Conclusion

To calculate AI costs accurately, extract actual usage from Spring AI and provider-native responses, normalize it into non-overlapping billable buckets, and apply pricing matching the exact model, tier, region, and timestamp. `ChatResponseMetadata` and `Usage` provide standard metrics; native usage handles caching, reasoning, and modalities when required. Version price cards by effective dates, compute with `BigDecimal`, sum all model invocations across workflows, and reconcile regularly against invoices. This enables applications to track costs by request, tenant, and task, forecast budgets, and optimize around cost per successful task.
