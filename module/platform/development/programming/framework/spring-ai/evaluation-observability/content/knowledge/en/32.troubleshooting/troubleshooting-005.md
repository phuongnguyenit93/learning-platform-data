# Missing, Discrepant, or Double-Counted Token Counts

> **Chapter:** Troubleshooting  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG or tool-calling flow testing; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between provider-reported tokens, application-estimated tokens, and tokens billed by the billing system.
2. Understand how input, output, reasoning, cached, multimodal, and embedding tokens may be reported under different semantics.
3. Analyze token discrepancies caused by prompt templates, chat history, RAG context, tool schemas, retries, fallbacks, and streaming.
4. Prevent double-counting tokens when multiple Observations, callbacks, response chunks, or wrapper layers record the same call.
5. Extract usage from Spring AI `ChatResponse` and record token usage per model invocation.
6. Design low-cardinality metrics and a detailed ledger for reconciliation by logical run, attempt, and provider request.
7. Build tests, dashboards, and runbooks to locate causes of missing, discrepant, or double-counted tokens.

## 1. Symptoms and Problem Scope

A RAG request is recorded with 1,200 input tokens on the application dashboard, yet the provider reports 1,850 tokens. In another case, the dashboard records 3,000 output tokens while the response has only a few hundred words. During streaming, the token count stays 0 even though content is returned. Sometimes total usage doubles right after adding a listener.

These phenomena can stem from different causes:

- The application only counts the user prompt, omitting system messages, chat history, tool definitions, or retrieved context.
- The local tokenizer does not match the provider's tokenizer/model version.
- The provider returns usage in a final response or separate usage event, while code only reads content chunks.
- The application sums tokens from every streaming chunk while the provider sends cumulative usage across multiple chunks.
- One logical run calls models multiple times due to query rewriting, reranking, tool loops, retries, or fallbacks.
- The same usage is summed in both a response handler and an Observation listener.
- Prompt caching, reasoning tokens, or multimodal payloads follow distinct reporting rules.
- Usage is absent from the response, yet code turns `null` into `0` and treats it as an exact measurement.
- Dashboards compare different time windows or denominators.

**Before fixing calculations, determine at which level tokens are being counted and which source is authoritative for the question being answered.** Token estimates are useful for planning; provider usage is useful for reconciling calls; invoice/billing exports are the ultimate authority for charges owed.

## 2. Three Metric Sources That Must Not Be Equated

### 2.1. Application-Side Tokenizer Estimate

An application may run a tokenizer or estimation algorithm before sending a request to:

- Estimate whether the prompt exceeds the context window.
- Truncate chat history or retrieved documents.
- Select a model based on budget.
- Estimate cost prior to calling the provider.
- Track input content length.

Estimates depend on model, tokenizer, version, encoding, message serialization format, and request components. If the tokenizer does not match the exact model/provider, the figure is only an approximation.

A character or word counter is not a tokenizer. Rules of thumb like "4 characters equal 1 token" are rough heuristics and cannot be used for billing figures or concluding context window violations.

### 2.2. Provider-Reported Usage

Providers may return usage in response metadata, response body, streaming usage events, or a usage API endpoint. In Spring AI, synchronous responses commonly expose usage through `ChatResponse` metadata:

~~~java
ChatResponse response = chatClient.prompt()
        .user("Summarize the content into three points.")
        .call()
        .chatResponse();

var usage = response.getMetadata().getUsage();
if (usage != null) {
    Number inputTokens = usage.getPromptTokens();
    Number outputTokens = usage.getCompletionTokens();
    Number totalTokens = usage.getTotalTokens();
}
~~~

The accessors above represent common Spring AI usage interfaces; check the API and adapter for the version you use. A provider/adapter may omit fields, return `null`, or support usage only on certain models/endpoints. Never replace missing data with `0`.

Provider usage is usually the most suitable source for measuring a specific invocation. However, you must understand provider semantics: the total field may or may not include certain token groups; cached/reasoning tokens may be sub-breakdowns; streaming may require enabling an include-usage option.

### 2.3. Billing or Invoice Usage

Final billed charges may be based on:

- Input tokens.
- Output tokens.
- Cached input tokens.
- Reasoning tokens or model-specific token groups.
- Image/audio/video usage in separate units.
- Embedding tokens.
- Batch/realtime pricing.
- Model, region, tier, pricing effective date, and contract terms.
- Credits, discounts, minimum charges, or other adjustments.

Therefore, provider response usage and invoices do not necessarily match in units or aggregation timing. Provider usage reconciles requests; billing exports are the authority for actual cost under provider policies.

### 2.4. Comparison Table

| Source | Purpose | Reliability / Limitations |
|---|---|---|
| Tokenizer estimate | Preflight, truncation, context budget | Can diverge due to tokenizer/model or request serialization |
| Spring AI Usage metadata | Invocation/response usage if supported by adapter | Depends on provider and endpoint; fields may be missing |
| Provider usage API/logs | Request/model reconciliation | May arrive delayed, differ in scope, or exist only on some endpoints |
| Billing export/invoice | Billed cost | Aggregated by billing cycle, pricing rules, and adjustments |

Do not collapse everything into a single `tokens` field. Store the source and usage type so you know where every number came from.

## 3. Understanding Token Categories

### 3.1. Input/Prompt Tokens

Input tokens usually cover everything the model receives, though exact scope depends on the provider:

- System/developer instructions.
- User message.
- Resent assistant history.
- Tool/function definitions and JSON schemas.
- RAG retrieved documents/context.
- Metadata or formatting instructions.
- Multimodal content such as image/audio/video represented or billed by separate rules.

An application counting only the user message misses many components of the actual request.

### 3.2. Output/Completion Tokens

Output tokens may include:

- Answer text.
- Tool call names and arguments generated by the model.
- Structured output/JSON.
- Reasoning or thinking tokens if reported by the model/provider.
- Model/endpoint-specific tokens.

Counting words in the displayed answer is not equivalent to output token usage. Tool arguments consume tokens even if users never see them in the final response.

### 3.3. Reasoning Tokens

Some models report reasoning/thinking tokens separately. Depending on the provider, they may be a sub-breakdown of output/completion usage or presented under a separate schema. Never add reasoning tokens onto completion tokens if the provider already includes them in the completion total; verify the official model semantics.

If you need to track reasoning separately, store the provider-native field alongside total usage and document the inclusion relationship explicitly. Never double-add subfields.

### 3.4. Cached Tokens

Prompt caching may serve part of the input from cache at a different rate. Cached tokens are often a classification of input usage, not always an extra category added on top of total input.

Example:

~~~text
input_tokens       = 2,000
cached_input       =   800
uncached_input     = 1,200
~~~

In this example, if `cached_input` is a subset of `input_tokens`, do not sum them to 2,800. However, providers use different naming/semantics; verify before writing formulas.

### 3.5. Multimodal Tokens and Other Units

Image/audio/video may be metered in tokens, patches, frames, audio seconds, chunks, or provider-specific units. Some APIs convert payloads into internal tokens without exposing conventional tokenizer counts.

Do not compare image/audio usage directly with text tokens without unit normalization. Store usage details by modality and provider-native units when available.

### 3.6. Embedding Tokens

RAG typically involves at least two kinds of model usage:

- `EmbeddingModel` processing queries or documents.
- `ChatModel` generating answers.

Embedding usage does not necessarily appear inside `ChatResponse` usage. One logical RAG run may call query embedding once, batch ingestion embedding separately, and `ChatModel` multiple times. Measure each model invocation individually and group by operation.

Ingestion embedding is typically a pipeline/indexing cost and should not be added to online query cost if a dashboard measures latency/cost per user request. When reporting total corpus lifecycle cost, separate ingestion and serving clearly.

## 4. Why Providers and Applications Count Differently

### 4.1. Actual Prompts Are Longer Than What the App Sees

A Spring AI request may combine:

| Component | Easily Missed in Manual Estimates? |
|---|---|
| System prompt | Yes |
| User prompt | Usually no |
| Chat history | Yes |
| Rendered template variables | Yes |
| Retrieved `Document` content | Yes |
| Document metadata/formatting | Yes |
| Tool definitions/schema | Yes |
| JSON/structured output instructions | Yes |
| Provider wrappers/special tokens | Yes |
| Image/audio payloads | Yes |

Especially in RAG, context content can be many times longer than the question. Counting tokens before attaching retrieved documents substantially underestimates usage.

### 4.2. Chat History and Prompt Templates

`ChatClient` may combine system messages, user messages, advisors, memory, or prompt templates. The final payload sent to the model can differ from the source template:

- Template variables are substituted with real content.
- Advisors inject context, memory, or instructions.
- Conversation history appends multiple prior turns.
- Message roles/formatting are serialized per adapter rules.
- History may be trimmed or transformed before calling the model.

To check an estimate, inspect the rendered representation right at the model invocation boundary and apply a compatible tokenizer if available. Never estimate solely from unrendered template strings.

### 4.3. Tool/Function Schemas

When a model is allowed to call tools, the request may contain tool descriptions, names, parameters, and JSON schemas. These consume input tokens even if the model invokes no tool on that turn.

If the model emits a tool call, the tool name and arguments may also appear in output usage. Tool results are then typically sent back in a subsequent model request, increasing input usage on the follow-up invocation.

Tool execution itself is not LLM token usage. Only content sent to or generated by the model counts toward model token usage.

### 4.4. RAG Context and Document Duplication

Discrepancies can arise from:

- Duplicate chunks inserted into the prompt.
- The same document appearing across multiple query branches.
- Metadata serialized as text.
- Both reranker outputs and retrieved context sent to the model.
- Query rewriting adding another model call.
- Context concatenated in both a prompt advisor and the service layer.

Counting document count is insufficient to infer tokens. Two sets of equal document counts can vary hugely in token count depending on length and content.

### 4.5. Tokenizer/Model Mismatch

Tokenizers depend on the model and sometimes the model version. Factors causing estimate drift:

- Using the tokenizer of a similar-looking model rather than the exact model.
- A model alias pointing to a newer version.
- Different special tokens and message framing.
- Tool schemas or multimodal payloads not simulated by the local tokenizer.
- Different token distributions for Unicode, code, URLs, JSON, and non-English languages.

When the context window is a hard constraint, use a supported provider/model-specific tokenizer and keep a safety margin. When provider usage returns, record estimation error to calibrate your estimator.

### 4.6. Providers Adding Internal Content

Providers may apply internal wrappers, safety instructions, metadata, or serialization that the application never sees in raw prompt text. Clients cannot always reconstruct the exact final server-side token sequence.

This is why estimates must never be treated as authoritative billing usage.

## 5. Retries, Fallbacks, and Tool Loops Increase Total Tokens

### 5.1. One Logical Request Can Have Multiple Invocations

Example:

~~~text
Logical RAG run #R1
  1. Query rewrite          300 input + 40 output
  2. Retrieval embedding     25 input
  3. Answer generation    2,000 input + 350 output
  4. Tool call               700 input + 60 output
  5. Tool result follow-up 1,100 input + 250 output
~~~

Illustrative figures. If a dashboard records only the answer-generation invocation, the logical run total is incomplete. If a dashboard sums both parent operation usage and all child invocation usages, tokens are double-counted.

### 5.2. Retries

When a provider times out or returns a transient error, the client may resend the request:

| Unit | Count |
|---|---:|
| Logical request | 1 |
| Model attempts | 2 |
| Provider requests processed | Possibly 1 or 2 |
| Successful responses | 1 |

An attempt that timed out on the client may still have been processed and billed by the provider. You cannot conclude an attempt had zero usage simply because the application never received a response.

If the same prompt is retried twice and the provider processes both, total usage/cost may include both. Store attempts separately and aggregate up to the logical run. Never overwrite the first attempt with the successful response of a later attempt.

### 5.3. Model Fallbacks

Falling back from model A to model B creates separate invocations with different tokenizers and prices. Record the actual provider/model of each attempt; never attribute the entire run's usage to the initially configured model.

### 5.4. Tool Loops

An agent turn may call a model, execute a tool, send tool results back to the model, and repeat for multiple rounds. Each model call has its own input/output usage. Total tokens for the logical run equal the sum of non-overlapping usage across model invocations actually recorded by the provider.

Do not count tool execution output as model output tokens. Do not omit tool schemas or tool results from the input of subsequent turns.

## 6. Streaming: Usage May Arrive in the Final Chunk or a Separate Event

### 6.1. Content Chunks Are Not Usage Records

Streaming APIs emit multiple content chunks. Chunks may carry only text deltas, tool-call deltas, or partial metadata. A provider may send usage only in:

- The final chunk.
- A separate usage event.
- A final response after the stream completes.
- A separate API endpoint for querying usage.

If the application simply calls `.content()` to extract strings, usage metadata may be stripped from the pipeline.

### 6.2. Do Not Sum Cumulative Usage Across Chunks

Some protocols emit repeated usage snapshots or cumulative usage fields. If code sums every snapshot:

~~~text
chunk 1: total = 10
chunk 2: total = 25
chunk 3: total = 40

Wrong: 10 + 25 + 40 = 75
Right: final cumulative usage = 40
~~~

Conversely, if a protocol sends delta usage per event, deltas must be summed exactly once. Read your adapter/provider semantics rather than guessing from chunk fields.

### 6.3. Streaming Without Usage

If content arrives yet usage is `null`:

1. Check whether the provider supports usage on that streaming endpoint/model.
2. Check the corresponding include-usage option for your adapter and version.
3. Use an API returning `ChatResponse`/metadata instead of content-only if usage is needed.
4. Check whether the stream completed normally or was cancelled/disconnected.
5. Check whether the final usage event was filtered or lost during mapping.
6. If provider usage is unavailable, record an estimate with `source=estimated` and appropriate confidence.

Never convert `null` usage into `0` and report that the request consumed zero tokens.

### 6.4. Spring AI Streaming

With Spring AI, you can consume a stream of `ChatResponse` objects instead of content only:

~~~java
Flux<ChatResponse> responses = chatClient.prompt()
        .user("Summarize the retrieved sources.")
        .stream()
        .chatResponse();
~~~

Exact stream types and how adapters forward usage events depend on provider/version. Inspect the entire response stream, including terminal/final events if provided by the adapter. Do not assume every chunk carries usage or that final usage always sits on the last content chunk.

When an application switches to `.content()`, response metadata may no longer be preserved. If usage measurement is required, process `ChatResponse` at an appropriate layer before mapping to content for the client.

### 6.5. Cancellation and Partial Streams

If a client disconnects, the stream is cancelled before the provider emits final usage. In that case:

- Partial input/output tokens may already have been consumed.
- The provider may meter partial usage or only publish usage upon completion.
- The application may receive no final usage.
- Retries or resumes may trigger new requests.

Record status as `usage_missing` or `partial` instead of inventing final usage. If partial output estimation is needed, clearly tag the source and estimation method.

## 7. Extracting Usage in Spring AI

### 7.1. Synchronous Extraction from `ChatResponse`

Metadata extraction example:

~~~java
import java.util.Optional;
import org.springframework.ai.chat.model.ChatResponse;

public record TokenUsage(
        Long inputTokens,
        Long outputTokens,
        Long reportedTotalTokens) {
}

public final class SpringAiUsageExtractor {

    public Optional<TokenUsage> extract(ChatResponse response) {
        if (response == null || response.getMetadata() == null) {
            return Optional.empty();
        }

        var usage = response.getMetadata().getUsage();
        if (usage == null) {
            return Optional.empty();
        }

        return Optional.of(new TokenUsage(
                asLong(usage.getPromptTokens()),
                asLong(usage.getCompletionTokens()),
                asLong(usage.getTotalTokens())));
    }

    private Long asLong(Number value) {
        return value == null ? null : value.longValue();
    }
}
~~~

Preserve `null` for fields not reported by the provider. Never substitute `0`. Package names and usage return types can change across versions; adjust to the actual API in your Spring AI BOM.

### 7.2. Calling `ChatClient` and Recording Usage

~~~java
ChatResponse response = chatClient.prompt()
        .system("Answer concisely and based on sources.")
        .user(question)
        .call()
        .chatResponse();

usageExtractor.extract(response).ifPresent(usage ->
        usageRecorder.record(
                "provider-alias",
                "model-alias",
                "answer",
                usage));
~~~

Provider/model names here should be configured aliases from a bounded set of values. Never take arbitrary model names from user input or stuff request IDs into metric tags.

### 7.3. Recording Usage into Micrometer

Example of a token-direction counter:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public final class TokenUsageMetrics {
    private final MeterRegistry registry;

    public TokenUsageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            String provider,
            String model,
            String operation,
            TokenUsage usage) {
        increment(provider, model, operation,
                "input", usage.inputTokens());
        increment(provider, model, operation,
                "output", usage.outputTokens());
    }

    private void increment(
            String provider,
            String model,
            String operation,
            String direction,
            Long amount) {
        if (amount == null || amount <= 0) {
            return;
        }

        registry.counter(
                "app.ai.tokens",
                "provider", provider,
                "model", model,
                "operation", operation,
                "direction", direction)
                .increment(amount.doubleValue());
    }
}
~~~

Micrometer can export this meter as a counter series, typically with a `_total` suffix in Prometheus. Use only low-cardinality tags such as provider alias, model alias, operation, and direction. Never use conversation ID, trace ID, prompt hash, user ID, tenant ID, or document ID as metric tags.

This example only records input/output. If cached/reasoning/modality breakdowns are needed, create distinct fields after verifying provider semantics and ensure subsets are not added into totals again.

### 7.4. Do Not Record the Same Usage Across Multiple Layers

Pick one owner to record usage for each model invocation:

- A service wrapper records once upon receiving the response; or
- A dedicated Observation handler records once per lifecycle; or
- An adapter/listener records usage per provider response.

If multiple layers increment counters, you must enforce idempotency/deduplication by invocation key in a ledger. Metric counters cannot automatically know whether two increments represent the same response.

Never increment usage inside a response handler, inside `doOnNext` for the same `ChatResponse`, and again in a parent RAG span.

## 8. Separating Logical Run, Model Invocation, and Attempt

### 8.1. Three Identifier Levels

| Level | Meaning | Example |
|---|---|---|
| Logical run | An evaluated RAG/agent task | One user question |
| Model invocation | One logical call to a model endpoint | Query rewrite, answer generation |
| Attempt | One transmission try of an invocation, including retries | First timed out, second succeeded |

One logical run can have multiple invocations; one invocation can have multiple attempts. Usage should attach to the actual attempt/response and roll up to invocation and logical run according to policy.

### 8.2. Detailed Ledger

A ledger table can include:

| Field | Purpose |
|---|---|
| `logical_run_ref` | Opaque reference of the RAG/evaluation run |
| `invocation_ref` | Identifier for a single model call |
| `attempt_number` | Attempt sequence number |
| `provider_request_ref` | Provider ID if available and permitted to store |
| `provider/model` | Actual model that processed the call |
| `operation` | `rewrite`, `embedding`, `answer`, `tool_followup`, `rerank` |
| `usage_source` | `provider`, `estimate`, `billing_export` |
| `input/output/total` | Usage per defined semantics |
| `cached/reasoning/modality` | Native breakdowns if supported by provider |
| `status` | `success`, `timeout`, `error`, `cancelled`, `usage_missing` |
| `timestamp` | UTC timestamp of invocation/response |
| `price_version` | Pricing table version used to estimate cost |

Ledgers require appropriate ACLs, retention, and redaction. Never store raw prompts, retrieved documents, or tool arguments solely to count tokens.

### 8.3. Idempotency and Duplicate Responses

If the same response passes through multiple callbacks, you need a deduplication key. You can use invocation reference + attempt number + provider request ID when these values are stable and non-sensitive.

Do not use Trace ID as the sole idempotency key when one trace contains multiple model invocations. Trace ID identifies the entire trace, not a single model request.

If a provider returns no request ID, generate an invocation reference in the application before sending. On retry, create a new attempt while keeping the same logical invocation reference or linking them in your data model.

### 8.4. Aggregating a Logical Run

Example:

~~~text
logical_run R1
  invocation rewrite / attempt 1: 120 input + 30 output
  invocation answer  / attempt 1: timeout, usage missing
  invocation answer  / attempt 2: 1,800 input + 260 output
  invocation tool-followup / attempt 1: 900 input + 80 output
~~~

Minimum provider-confirmed usage is the sum of invocations with known usage. Timed-out attempts are marked `unknown`, never set to `0`. If a provider billing export later confirms the timed-out attempt was processed and billed, reconcile the ledger using that evidence.

## 9. Reconciling Tokens with Cost

### 9.1. Token Count Is Not Cost

Cost can be calculated by usage category:

~~~text
estimated_cost =
    input_tokens  * input_price_per_token
  + output_tokens * output_price_per_token
  + cached_tokens * cached_input_price_per_token
  + modality_units * modality_price_per_unit
~~~

This is an illustrative formula. Do not add cached tokens a second time if they are already included inside `input_tokens`; separate uncached vs. cached according to pricing sheet semantics. Reasoning tokens must also be verified as either included in output pricing or priced separately.

### 9.2. Price Version

Model pricing can change by:

- Provider and model version.
- Input/output/cached token tiers.
- Region or endpoint.
- Batch/realtime mode.
- Context length tier.
- Contracts/discounts/credits.
- Effective date/time of usage.

When estimating cost, record `price_version` or effective date. Recomputing historical usage with today's price table can produce wrong results.

### 9.3. Three-Layer Reconciliation

| Layer | Question |
|---|---|
| Application usage | How many tokens did the app record per invocation? |
| Provider usage | How much usage did the provider report for processed requests? |
| Billing export | How much did the provider charge in units/money over the billing period? |

Compare within the same model, project/tenant, time range, and usage category. Billing exports may aggregate late or include adjustments; never expect online dashboards to match invoices instantaneously.

## 10. Metrics and Dashboards

### 10.1. Suggested Metric Names

| Metric | Type | Meaning |
|---|---|---|
| `app.ai.tokens` | Counter | Recorded input/output tokens |
| `app.ai.invocations` | Counter | Number of model invocations |
| `app.ai.usage.missing` | Counter | Responses missing usage |
| `app.ai.usage.estimated` | Counter | Invocations with estimate only |
| `app.ai.usage.discrepancy` | DistributionSummary | Divergence of estimate vs. provider |
| `app.ai.retry.attempts` | Counter | Retry attempt count |
| `app.ai.usage.reconciliation.delay` | Timer | Wait time for provider/billing reconciliation |

Metric names and types must align with registry conventions. Never record `usage_missing` as `token=0`; missing data is a different state from genuinely zero tokens.

### 10.2. PromQL Token Throughput

Input tokens per second by model:

~~~promql
sum by (model) (
  rate(app_ai_tokens_total{direction="input"}[5m])
)
~~~

Output tokens per second:

~~~promql
sum by (model) (
  rate(app_ai_tokens_total{direction="output"}[5m])
)
~~~

Token usage by operation:

~~~promql
sum by (operation, direction) (
  increase(app_ai_tokens_total[1h])
)
~~~

Actual series names depend on Micrometer Prometheus naming conventions. Verify labels and suffixes from the endpoint before using queries.

### 10.3. Missing Usage Rate

If an invocation counter and a usage-missing counter share the same scope:

~~~promql
sum(rate(app_ai_usage_missing_total[15m]))
/
sum(rate(app_ai_invocations_total[15m]))
~~~

Ensure both counters count the same invocation unit and cohort. If `usage_missing` is incremented per response chunk while `invocations` counts per logical run, the ratio is meaningless.

### 10.4. Estimate Discrepancy

You can track relative divergence:

~~~text
relative_difference =
  (provider_reported_input - estimated_input)
  / max(provider_reported_input, 1)
~~~

Analyze by model/provider/operation and tokenizer version. Do not apply one blanket threshold across all models or multimodal requests. Keep both estimate and provider usage so the estimator can be calibrated.

### 10.5. Recommended Dashboard Groupings

| Group | Panels |
|---|---|
| Volume | Input/output tokens, invocation count, tokens per logical run |
| Data quality | Usage missing, estimated-only, discrepancy distribution |
| Execution | Attempts, retries, fallback, tool calls, streaming cancellations |
| Cost | Estimated cost by model/operation/price version |
| Provider reconciliation | Provider usage vs. application usage vs. billing export |
| RAG evaluation | Tokens per answer, context tokens, Recall@K, relevance, latency |

Aggregate metrics alone are insufficient to investigate a specific run. Use an access-controlled ledger/evaluation evidence store to drill down by opaque reference.

## 11. Causes of Double-Counting Tokens

### 11.1. Counting the Same Response at Multiple Layers

A response can be recorded in:

- `ChatModel` service wrapper.
- `ChatClient` advisor.
- Observation handler.
- Listener/callback.
- Streaming finalizer.
- Parent RAG aggregation.

If all of them increment the counter, tokens get multiplied. Pick a single owner per invocation and aggregate parents only from the ledger rather than re-recording child usage as a new invocation.

### 11.2. Summing Every Streaming Chunk

If every chunk carries cumulative usage, summing all chunks double-counts. If chunks carry delta usage, deltas must be summed. If only the final chunk carries usage, record only final usage.

Never assume semantics; save provider response fixtures in tests and verify adapter mapping.

### 11.3. Adding `total` Together with `input` and `output`

Example:

~~~text
input_tokens  = 1,000
output_tokens =   200
total_tokens  = 1,200
~~~

When `total` already equals `input + output`, never sum all three to 2,400. `total_tokens` is usually the provider-reported sum; `input`/`output` are components. Providers may occasionally define additional token categories, so always follow exact semantics.

### 11.4. Adding Cached/Reasoning Tokens a Second Time

If cached tokens are a subset of input and reasoning tokens are a subset of completion, adding them onto the total again double-counts. Store details for pricing breakdowns, yet mark `included_in` or equivalent inclusion semantics.

### 11.5. Adding Estimates and Provider Usage Together

Never sum a tokenizer estimate with provider usage for the same invocation. Estimates are predictions; provider usage is the measurement. You can store both to track discrepancy, but actual token totals must use one source per policy.

### 11.6. Retries/Fallbacks Are Not Instrumentation Duplicates

Two attempts actually processed by the provider can consume twice the usage. That is real incurred usage, not an instrumentation duplicate. Keep attempts separate so retry cost is distinguished from double-recording bugs.

## 12. Ensuring Usage Data Quality

### 12.1. Invariants

For typical usage, you can check:

- Token counts are non-negative.
- Provider/model/operation have valid values.
- Each invocation/attempt has at most one authoritative usage snapshot, except under a defined incremental protocol.
- Totals and component counts follow provider semantics.
- Usage source is explicitly recorded.
- Missing values are not converted to zero.
- Logical run aggregates do not double-count parent and child records.
- Retry attempts are kept separate.
- Units for text, image, audio, and video tokens are never mixed.

Do not enforce `total = input + output` across every provider if usage includes reasoning/cached/modality categories with separate semantics. Configure invariants per model/provider schema.

### 12.2. Fixture Testing

Build fixtures for:

1. Synchronous response with full prompt/completion/total.
2. Response missing usage.
3. Usage with only prompt or only completion.
4. Cached tokens as a subset of input.
5. Reasoning detail included in completion.
6. Streaming with usage only in final event.
7. Streaming sending repeated cumulative usage.
8. Streaming sending delta usage.
9. Stream cancelled before final event.
10. Retry timeout followed by success.
11. Fallback to another model.
12. Tool call and follow-up invocation.

Fixtures must reflect actual adapter payloads/semantics. Never assume every provider emits the same schema.

### 12.3. Idempotency Testing

Send the same usage event through the consumer twice in a test and verify the ledger stores only one authoritative record for the same invocation/attempt. If metric counters cannot roll back, emit metrics only after the ledger accepts the record or use an idempotent aggregation pipeline.

Do not construct deduplication keys from prompt hashes; prompts may be sensitive and two legitimate invocations can share the exact same prompt.

## 13. Ordered Diagnostic Runbook

1. **Identify measurement level:** logical run, model invocation, or attempt?
2. **Identify source:** tokenizer estimate, Spring AI usage metadata, provider usage API, or billing export?
3. **Check synchronous response:** is usage `null`, and which fields are populated?
4. **Check the actual prompt:** system, user, history, advisors, RAG context, tool schemas, and structured output.
5. **Check model/tokenizer:** alias/version, tokenizer version, and multimodal support.
6. **Check streaming:** final usage event, cumulative/delta semantics, cancellation, and mapping to `ChatResponse`.
7. **Check invocation graph:** rewrite, embedding, answer, tool loop, retry, and fallback.
8. **Check double counting:** response handler, listener, observation, chunk consumer, and parent aggregation.
9. **Check total/detail semantics:** are cached/reasoning/modality subsets or additive?
10. **Reconcile with provider:** request reference, actual model, usage, and UTC timestamp.
11. **Reconcile with billing:** price version, usage category, project/tenant, and invoice period.
12. **Add fixture/regression tests:** preserve every discovered edge case.

### 13.1. Symptom Matrix

| Symptom | Likely Cause | Evidence to Inspect |
|---|---|---|
| App estimate lower than provider | Omitted system/history/RAG/tool schema or mismatched tokenizer | Rendered request, tokenizer/model version |
| Provider usage is `null` | Unsupported adapter/endpoint, stream missing final usage | Response metadata, provider options, terminal event |
| Streaming count is 0 | Reading content only, discarding `ChatResponse` metadata | Stream type and final usage event |
| Token count grows with chunk count | Summing cumulative snapshots or counting chunks as tokens | Chunk fixtures and usage semantics |
| Token count nearly doubles after adding listener | Two layers recording the same invocation | Listener registration, response handler, metric owner |
| Total equals input+output, dashboard shows double | Summing total together with components | Aggregation formula |
| RAG run shows abnormally low tokens | Omitting query rewrite/tool follow-up/embedding or context | Invocation graph and operation ledger |
| Retries drive up cost | Provider processed earlier attempt despite client timeout | Attempt IDs, provider request usage |
| Embedding cost missing from RAG cost | Measuring `ChatModel` alone | Embedding usage and cost scope |
| Cached tokens inflate total unexpectedly | Cached usage added on top despite being a subset | Provider usage schema |
| Large error during model fallback | Using initial model's tokenizer/pricing | Actual model per attempt |
| Billing differs from provider response usage | Pricing tiers, delayed billing, modality, or adjustments | Billing export and price version |
| Second request records first request's usage | Shared mutable accumulator/callback state | Concurrency test, invocation key |

## 14. Common Mistakes

1. **Using word/character counts as exact token counts.** Tokenizers depend on the model and serialization.
2. **Counting only the user message.** System, history, RAG context, and tool schemas may also be sent.
3. **Treating estimates as provider usage.** The two sources serve different purposes.
4. **Turning `null` usage into `0`.** Missing data does not mean zero tokens consumed.
5. **Reading only content during streaming.** Metadata/final usage events can be lost.
6. **Summing every usage snapshot on every chunk.** Cumulative usage gets double-counted.
7. **Adding `total` together with `input` and `output`.** `total` usually already includes the components.
8. **Adding cached/reasoning breakdowns again.** These fields may be subsets.
9. **Ignoring retries/fallbacks.** One logical run can generate multiple billable provider requests.
10. **Merging embedding into `ChatModel` usage.** These are separate operations/models.
11. **Treating tool execution itself as token usage.** Tools only consume model tokens for content sent to or generated by the model.
12. **Recording usage in multiple listeners.** The same response can increment counters multiple times.
13. **Attaching run IDs or prompt hashes to metric labels.** Cardinality and privacy risk spike.
14. **Comparing mismatched time windows.** Counters and provider reports must share the same scope/time window.
15. **Using current prices to recompute historical cost.** `price_version`/effective dates are required.
16. **Assuming a client timeout means the provider did not charge.** The request may still have been processed.
17. **Enforcing `total = input + output` for all modalities/models.** Usage schemas may have distinct semantics.

## 15. Self-Practice Exercise

**Scenario:** A dashboard records a logical RAG run at 2,400 tokens. Provider usage for the answer call is 3,100 tokens. After enabling streaming and adding a usage listener, the dashboard jumps to around 6,000 tokens. The run includes query rewriting, retrieval embedding, a tool call, and one retry.

Tasks:

1. Build the invocation graph for query rewrite, embedding, answer, tool call, and follow-up.
2. Record logical run reference, invocation reference, and attempt number separately.
3. Extract `ChatResponse` usage metadata for synchronous calls and preserve `null` for missing fields.
4. For streaming, keep the `ChatResponse` stream and verify final usage event/cumulative semantics.
5. Compare an estimate on the rendered prompt against provider-reported input usage.
6. Account for system prompt, chat history, retrieved context, tool schemas, and structured output.
7. Separate embedding usage from `ChatModel` usage.
8. Check whether the retry attempt was processed by the provider despite the client timeout.
9. Find any listener/service wrapper recording the same response multiple times.
10. Check whether total, input/output, or cached/reasoning are being summed multiple times.
11. Record metrics with bounded tags; store drill-downs in an ACL-protected ledger.
12. Reconcile provider usage and billing exports by model, price version, and time range.
13. Write fixtures for missing usage, streaming final events, cumulative usage, and retries.
14. Verify the logical run total does not double-count parent and child records.

**Self-Check Questions:**

- How do tokenizer estimates, provider usage, and billing usage differ?
- Why does counting only the user message yield lower input tokens than the provider?
- On which invocations are tool schemas and tool results counted?
- Should cached tokens be added on top of input total?
- When reasoning tokens are a subset of completion, how do you avoid double counting?
- Why might usage not appear in content chunks?
- What should you do if a stream is cancelled before the final usage event?
- Can a timed-out retry still be billed by the provider?
- Why does one logical run need multiple invocation records?
- How do you distinguish duplicate instrumentation from two real attempts?

## 16. Deployment Checklist

- [ ] Every usage record identifies its source: `provider`, `estimate`, or `billing_export`.
- [ ] Logical run, model invocation, and attempt are kept distinct.
- [ ] Actual provider/model/operation are recorded for every invocation.
- [ ] `ChatResponse` metadata usage is read and `null` is preserved for missing fields.
- [ ] Estimates are never treated as authoritative billing usage.
- [ ] Estimates run on the rendered prompt, including system/history/RAG/tool schemas when present.
- [ ] Tokenizers match model/version or estimate confidence is explicitly recorded.
- [ ] Streaming preserves `ChatResponse` metadata and handles final/delta/cumulative usage per provider semantics.
- [ ] Cancelled/partial streams are marked `usage_missing`/`partial` rather than `0`.
- [ ] Embedding usage is measured separately from `ChatModel` usage.
- [ ] Retries/fallbacks/tool loops are stored as separate invocations/attempts.
- [ ] Only a single owner records usage per invocation, or deduplication is enforced.
- [ ] Totals are never added together with input/output components.
- [ ] Cached/reasoning/modality breakdowns have clear inclusion semantics.
- [ ] Metric tags have low cardinality and never contain prompts/user/tenant/run/trace IDs.
- [ ] Ledgers have appropriate ACLs, retention, and redaction.
- [ ] Dashboards compare identical scope, model, operation, and time windows.
- [ ] Cost estimates store `price_version` and are reconciled with billing exports.
- [ ] Fixtures exist for sync, streaming, missing usage, retries, fallbacks, and tool loops.
- [ ] Alerts exist for abnormal spikes in missing usage or discrepancies.

## Summary

Missing, discrepant, or double-counted tokens usually result from conflating three sources: tokenizer estimates, provider-reported usage, and billing. Estimates help with preflight checks but can omit system prompts, history, RAG context, tool schemas, multimodal payloads, or differ in tokenizer. Provider usage is best suited for reconciling invocations when adapters/endpoints return full metadata. Billing exports are the final authority for cost under provider pricing rules and cycles.

In Spring AI, read usage from `ChatResponse` metadata when available, preserve `null` for unprovided fields, and process streaming at the `ChatResponse`/final usage event level rather than extracting content alone. Separate logical runs, model invocations, and attempts to reflect query rewriting, embeddings, tool loops, retries, and fallbacks. Assign a single owner to record usage per invocation; never sum cumulative chunks, totals with input/output, or cached/reasoning subsets twice. Finally, use low-cardinality metrics and an access-controlled ledger to reconcile provider usage, estimates, and billing across the same model, time range, and price version.

## References

- [Spring AI — Chat Models](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatResponse`, metadata, and usage.
- [Spring AI — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient` call/streaming APIs.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): metrics and observations for `ChatClient`/`ChatModel`/`EmbeddingModel`.
- [Spring AI — Embedding Models](https://docs.spring.io/spring-ai/reference/api/embeddings.html): embedding API and response metadata.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counter semantics and rate aggregation.
- [Micrometer — Meter Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html): meter registration and registry behavior.
- [OpenTelemetry — GenAI Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/): attributes for models, operations, and token usage.
- [OpenAI API — Usage](https://platform.openai.com/docs/guides/usage): provider usage reporting and reading API usage.
- [OpenAI API — Pricing](https://openai.com/api/pricing/): pricing by model and usage category.
- [tiktoken](https://github.com/openai/tiktoken): tokenizer and limitations of token estimation by encoding/model.
