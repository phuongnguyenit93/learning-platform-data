# Observability by Component and Provider in Spring AI

A Spring AI application may call multiple models, use multiple vector stores, invoke tools across different services, and grade quality with custom evaluators. When switching from provider A to provider B, the dashboard may still show model call durations, yet **token usage, finish reason, rate-limit metadata, or cost may be missing or carry different meanings**. In that case, comparing two providers on the same chart can lead to wrong conclusions.

To evaluate properly, you must understand observability along two dimensions:

- **By component:** ChatClient, ChatModel, embedding model, vector store, advisor/retriever, tool callback, HTTP client, and evaluator.
- **By provider:** each model/provider may return different metadata, usage, streaming behavior, errors, limits, and pricing details.

Spring AI provides a common API layer so applications can work across multiple providers. That abstraction standardizes how calls are made, yet **does not mean every provider supplies identical observability data**. You must distinguish shared normalized fields, provider-specific metadata, and data the application must measure itself.

This lesson belongs to the **Observability Platforms** chapter, **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module aims to evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool-calling tests, while measuring metrics, traces, cost, and latency to pinpoint causes of regressions across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Map observability capabilities per component and per provider used by the application.
2. Distinguish normalized data from Spring AI abstractions vs. provider-specific metadata.
3. Identify which data is typically available at ChatModel, embeddings, vector store, tools, HTTP client, and evaluator levels.
4. Design a unified schema for model ID, token usage, finish reason, latency, errors, and cost without losing original provenance.
5. Handle cases where providers omit usage, streaming reports usage only in the final chunk, retries occur, or responses are truncated.
6. Compare providers/models using identical datasets and measurement rules, avoiding apples-to-oranges comparisons.
7. Build custom instrumentation for observability gaps and write adapter contract tests per provider.
8. Protect prompts, responses, tool arguments, metadata, and RAG data inside logs/traces.

## 2. Two Dimensions of Observation: Component and Provider

**Component-level observation** answers: which operation in the pipeline is running, how long did it take, and where did errors occur? **Provider-level observation** answers: which metadata does a specific model/service supply, how is usage accounted for, and which limits are taking effect?

```mermaid
flowchart TD
    APP["Spring AI application"] --> COMP["Component layer"]
    APP --> PROV["Provider layer"]
    COMP --> CC["ChatClient / advisors"]
    COMP --> CM["ChatModel"]
    COMP --> EMB["EmbeddingModel"]
    COMP --> VS["VectorStore"]
    COMP --> TOOL["Tool callback"]
    COMP --> EVAL["Application evaluator"]
    PROV --> P1["Provider A adapter"]
    PROV --> P2["Provider B adapter"]
    PROV --> P3["Self-hosted / gateway"]
    CM --> P1
    CM --> P2
    CM --> P3
    EMB --> P1
    EMB --> P2
    EVAL --> N["Normalized evaluation and telemetry"]
    P1 --> N
    P2 --> N
    P3 --> N
```

One provider may serve both chat and embeddings, yet **that does not mean both APIs share the same usage schema or streaming support**. Likewise, a vector store running in the same cloud as a model provider remains a separate observability component.

### 2.1. Four Questions Before Reading a Dashboard

1. **Which component is being measured?** Whole workflow, a single model invocation, an HTTP request, retrieval, or an evaluator?
2. **Which provider is supplying the data?** The configured model name may differ from the model ID returned in the response.
3. **Was metadata actually provided?** A missing field does not mean the value is 0.
4. **Are units and semantics identical?** Tokens, latency, finish reasons, and retries must have unified definitions before comparing.

### 2.2. Do Not Infer Capabilities from a Provider's Name

A provider's name alone is not enough to conclude every model under that provider shares the same token usage, streaming metadata, cached/reasoning token breakdown, finish reason, tool calling, structured output, rate-limit headers, or request IDs. Capabilities can vary by **model family, endpoint, API version, region, SDK version, and configuration**. Capabilities must be verified for the exact deployed combination.

## 3. Instrumentation Map by Spring AI Component

| Component | Data typically needed | Possible source | Often needs to be added |
|---|---|---|---|
| **ChatClient** | Duration of full client/advisor call, feature, exit status. | Spring AI Observation and application context. | End-to-end workflow, user/task outcome, quality verdict. |
| **ChatModel** | Model/provider, duration, response metadata, token usage when available, errors. | Spring AI abstraction and provider adapter. | Rate-card cost, missing usage handling, provider-specific fields. |
| **EmbeddingModel** | Input count, duration, model, errors, dimensions. | Spring AI/provider response when supported. | Usage/cost, batch size, per-document attribution. |
| **VectorStore** | Query duration, top-k, result count, errors. | Spring AI integration/vector store client. | Recall@k, retrieval relevance, index freshness, ACL correctness. |
| **Advisor / Retriever** | Document count, filter/rerank, context assembly, timing. | Spring AI advisor or application instrumentation. | Source validity, used-context mapping, retrieval quality. |
| **Tool callback** | Tool name, callback duration, technical exceptions. | Spring AI tool observation if version supports it. | Business status, authorization, idempotency, and consistency. |
| **HTTP client** | HTTP status, transport latency, timeouts, retries, trace propagation. | Spring Boot/Micrometer/client instrumentation. | Semantics of model/tool payloads and business state. |
| **Evaluator** | Grading duration, criterion, verdict, judge errors. | Application/evaluation code. | Gold data, rubric version, claim-level evidence, judge calibration. |
| **Business workflow** | Verified task outcome, operation state, business events. | Authoritative business backend. | Correlation with request/trace/evaluation runs. |

### 3.1. ChatClient Is Not ChatModel

One ChatClient call can wrap advisors, retrieval, multiple model calls, tool callbacks, and output processing. A ChatModel observation is closer to **one invocation of a model**. A workflow having one ChatClient request yet multiple ChatModel invocations is completely valid when the model calls a tool and then resumes generating an answer.

```text
ChatClient workflow: 1
  ChatModel invocation #1: requests tool
  Tool callback: looks up order status
  ChatModel invocation #2: synthesizes result
```

When measuring model cost, sum usage across both invocations. When counting user requests, count one workflow. Never use model call counts as the denominator for task success.

### 3.2. VectorStore Duration Is Not Retrieval Quality

A vector store returning results in 80 ms only tells you the search operation finished fast. It does not tell you whether the documents are on-topic, still valid, properly authorized, inside top-k, or dropped by a reranker/filter. To evaluate retrieval, you need a dataset with queries, relevant document IDs, and metrics like Recall@k, Precision@k, MRR, or NDCG. Those quality metrics belong to the application/evaluation layer and do not emerge automatically from a vector-search span.

### 3.3. Tool Callback Duration Is Not Business Success

```text
Technical execution: callback threw no exception
HTTP result:         200 OK
Business outcome:    FAILED
Assistant claim:     "Successfully cancelled"
Consistency verdict: FAIL
```

A tool callback can finish cleanly because the backend returned a valid `status=FAILED` response. Only the authoritative backend confirms whether a transaction succeeded. Never treat span status or HTTP status as the source of truth.

## 4. Observability by Provider: A Matrix to Verify

Rather than asserting a provider always supports a given field, maintain a **capability matrix** keyed by model, endpoint, and adapter version. The matrix below is an assessment template, not a ranking or vendor guarantee.

| Capability | What to verify per provider/model | Meaning when observing |
|---|---|---|
| Response/model ID | Is the actual model ID present in the response? | Confirms the serving model; detects alias/route shifts. |
| Input/output token usage | Are separate token counts and totals returned? | Computes usage and cost if data is trustworthy. |
| Cached/reasoning token breakdown | Are breakdowns and semantics clear? | Enables more accurate cost/usage comparisons. |
| Finish reason | Does it distinguish stop, length, tool call, refusal, or other states? | Distinguishes complete answers from truncated ones or pending tool transfers. |
| Streaming usage | Does usage arrive on the final chunk, terminal metadata, or not at all? | Prevents recording usage as 0 before terminal data arrives. |
| Tool/function calling | Are tool call IDs, arguments, finish reasons, and parallel calls exposed? | Traces model–tool loops and reconciles callbacks. |
| Structured output | Are schema/JSON modes and distinct validation errors supported? | Measures output compliance against real capability. |
| Rate limit metadata | Are request/token quotas, retry-after, or headers returned? | Separates quota errors from network/model failures. |
| Request/correlation ID | Does the provider return an ID for support lookup? | Links internal traces with provider logs/support when permitted. |
| Retry semantics | Does the SDK, gateway, or app retry? | Avoids ambiguously counting one logical request multiple times. |
| Embedding usage | Are usage/counts/costs exposed for the embedding endpoint? | Captures full RAG cost, not just chat tokens. |
| Multimodal usage | Is separate metadata returned for images/audio or other modalities? | Prevents assuming all billing uses text tokens. |

### 4.1. Creating a Versioned Capability Record

```yaml
provider: provider-a
modelFamily: chat-family-x
endpointKind: chat-completions
adapterVersion: 1.2.0
capabilities:
  responseModelId: verified
  inputOutputUsage: verified
  streamingFinalUsage: verified
  cachedTokenBreakdown: unknown
  finishReason: verified
  toolCalls: verified
  rateLimitHeaders: verified
  embeddingUsage: not_applicable
lastVerifiedAt: "2026-11-27"
```

This is an **illustrative internal schema**, not a standard Spring AI configuration. A `verified` value must rest on test/integration responses for that exact model/endpoint/adapter. `unknown` means unverified; `not_applicable` means the capability does not belong to that endpoint. Never fill in `false` merely because the team has not tested it yet.

### 4.2. Distinguishing "Unsupported" from "Absent in This Response"

- **Unsupported:** the provider/endpoint does not supply the capability per contract.
- **Not reported:** the capability may exist, yet this particular response omitted the field.
- **Not collected:** the provider returned the data, yet the adapter/app has not extracted or exported it.

These three cases require different actions. If usage is missing because a streaming response has not finished, wait for terminal metadata; if the adapter failed to map the field, fix the adapter; if the endpoint does not support it, state that capability gap explicitly in cost reports.

## 5. Normalizing Metadata While Preserving Original Semantics

When an app uses multiple providers, do not build dashboards around an arbitrary provider-specific field set. Define a minimal **normalized schema** for shared concepts plus an extension section for provider-specific metadata.

### 5.1. Suggested Schema for a Model Invocation

```json
{
  "invocationId": "inv-204",
  "provider": "provider-a",
  "endpointKind": "chat",
  "configuredModel": "chat-alias",
  "reportedModel": "chat-family-x-2026-10",
  "adapterVersion": "1.2.0",
  "promptVersion": "support-v4",
  "pipelineVersion": "rag-v3",
  "usage": {
    "inputTokens": 1820,
    "outputTokens": 420,
    "totalTokens": 2240,
    "status": "reported"
  },
  "finishReason": "stop",
  "durationMs": 940,
  "technicalOutcome": "success",
  "providerRequestReference": "redacted-or-internal-reference"
}
```

This is an **illustrative custom-designed application schema**. Not every provider returns `reportedModel`, usage, or finish reason. Normalized values should preserve links to original fields for investigation and clearly indicate which fields came from the provider vs. which were inferred by the adapter.

### 5.2. Avoid Misleading Default Values

Avoid turning missing usage into 0:

```java
long inputTokens = usage == null ? 0 : usage.getPromptTokens();
```

If `usage == null`, defaulting to 0 makes dashboards appear as if the provider used **0 tokens**. Represent status explicitly:

```text
usage.status = reported | missing | unsupported | incomplete
inputTokens  = null when data is unavailable
outputTokens = null when data is unavailable
```

When computing totals or cost ratios, publish both the count of invocations with complete usage and the count missing usage. Never silently drop all incomplete samples if doing so skews average cost.

### 5.3. Keep Both Configured Model and Reported Model

An application may configure an alias like `support-chat-current`, while the provider response reports the actual model revision. Store:

- **Configured model:** the alias name in application config.
- **Reported model:** the value returned by the provider, if any.
- **Model family:** a managed group for aggregating metrics.
- **Deployment/prompt/pipeline version:** application-controlled versions.

Do not overwrite the alias with the reported model without keeping provenance; doing so can obscure routing/rollout settings.

## 6. Token Usage: Differences by Provider and Request Type

### 6.1. Input/Output Tokens

Typically distinguish input/prompt tokens, output/completion tokens, and total tokens according to **the provider's definition**. Never assume `total = input + output` across every API. Providers may count cached tokens, reasoning tokens, audio/image tokens, or apply custom accounting. Preserve raw fields and document normalization rules.

### 6.2. Cached and Reasoning Tokens

Some providers/models report tokens read from cache or hidden/reasoning tokens. They can carry different pricing and quota limits. When a provider supplies a breakdown:

1. Keep total input/output in the common schema.
2. Store cached/reasoning breakdowns in extension fields with explicit names and units.
3. Determine whether they are a **subset** or **additive** under the provider's contract.
4. Do not add them into total again if already counted in input/output.

If a provider omits a breakdown, record `not_reported` rather than guessing from prompt length.

### 6.3. Embedding Usage

RAG frequently generates embeddings for documents and queries. Embedding costs may be billed by input tokens, input/batch count, or a separate model/region; some integrations omit usage from responses. Looking only at ChatModel usage **misses part of RAG cost**. Measure embedding calls, text/chunk counts, batch size, model, and cost using effective rate cards.

### 6.4. Multimodal Input

If an app accepts images, audio, or other multimodal inputs, do not force everything into a `textTokens` field. Providers may bill modality-specific units or custom token equivalents. Store modality, raw usage, and corresponding pricing rules; never put raw media into traces just to explain usage numbers.

## 7. Streaming: Usage and Finish Reason May Appear Only at the End

A streaming response emits multiple chunks. Early chunks may contain text without usage; only terminal metadata carries usage/finish reason. If code increments a token counter by 0 on every chunk lacking metadata, dashboards break.

### 7.1. Three Distinct Timing Milestones

| Metric | Start/end | Question |
|---|---|---|
| **Time to first token (TTFT)** | Request sent → first chunk received. | How quickly does the user start seeing output? |
| **Stream completion time** | Request sent → terminal/complete chunk. | How long does the entire response take? |
| **End-to-end latency** | API request received → response completed per contract. | How long must the user wait for the task? |

An HTTP client span may measure up to the response stream or terminal signal depending on client/instrumentation. A ChatModel observation also has version-specific semantics. Never assume all durations share the same boundary.

### 7.2. Handling End-of-Stream Usage

1. Accumulate usage metadata if the provider emits multiple parts and the contract requires it.
2. Process the final chunk/terminal metadata exactly once.
3. Distinguish complete, error, and cancel.
4. If the client disconnects before terminal usage arrives, mark usage `incomplete` or `missing`.
5. Never record usage as 0 when a stream cancels before metadata arrives.

### 7.3. Hypothetical Code Pattern for Stream Usage

```java
public final class StreamUsageAccumulator {
    private Long inputTokens;
    private Long outputTokens;
    private boolean terminalMetadataReceived;

    public void accept(ProviderChunk chunk) {
        // ProviderChunk is an illustrative internal adapter type.
        if (chunk.usage() != null) {
            inputTokens = chunk.usage().inputTokens();
            outputTokens = chunk.usage().outputTokens();
        }
        if (chunk.isTerminal()) {
            terminalMetadataReceived = true;
        }
    }

    public UsageSnapshot snapshot() {
        String status = terminalMetadataReceived
            && inputTokens != null && outputTokens != null
            ? "reported" : "incomplete";
        return new UsageSnapshot(inputTokens, outputTokens, status);
    }

    public record UsageSnapshot(
        Long inputTokens, Long outputTokens, String status) {}
}
```

`ProviderChunk` is a **hypothetical adapter data type**, not a built-in Spring AI class. Some provider APIs send usage only on the terminal chunk; some omit it completely. If an adapter emits cumulative usage, clarify whether to replace or add so the same tokens are never counted twice.

## 8. Finish Reason, Tool Calls, and Response Status

Finish reason can distinguish natural stop, token limit reached, tool transfer, refusal, or other states depending on provider/API. Enum names and semantics vary.

### 8.1. Controlled Normalization

```text
STOP
LENGTH_LIMIT
TOOL_CALL
REFUSAL
OTHER
UNKNOWN
```

This is a **proposed internal taxonomy**. Adapters must map from raw finish reasons on a solid basis and keep the raw value (when permitted) in detailed metadata. Never map every unfamiliar value to `STOP`, as that hides truncated outputs.

### 8.2. Tool Call Is Not Tool Result

A model response may finish with `TOOL_CALL`. That only means the model asks the app to execute a tool. Flow:

```mermaid
sequenceDiagram
    participant APP as Spring AI application
    participant MODEL as ChatModel provider
    participant TOOL as Tool callback/backend
    APP->>MODEL: Send prompt
    MODEL-->>APP: finishReason=TOOL_CALL, tool arguments
    APP->>TOOL: Check permissions and execute tool
    TOOL-->>APP: Business status
    APP->>MODEL: Send tool result if workflow requires
    MODEL-->>APP: Final answer
```

Observability should separate model-requested tools, application-accepted/rejected tool calls per policy, callback executed/failed, backend returned `SUCCEEDED/FAILED/PENDING/UNKNOWN`, and final assistant claim consistency. Never equate finish reason `TOOL_CALL` with a tool having run; never equate callback completed with business success.

## 9. Error Taxonomy by Component and Provider

| Group | Example | Owning layer |
|---|---|---|
| **Configuration** | Missing API key, wrong model ID, invalid endpoint. | Application/provider adapter. |
| **Authentication/authorization** | 401/403 from provider or tool service. | HTTP/provider or business security. |
| **Rate limit/quota** | 429, quota exceeded, retry-after. | Provider/HTTP client. |
| **Transport** | Connect timeout, socket reset, DNS/TLS. | HTTP client/network. |
| **Provider service** | 5xx, unavailable, internal error. | Provider adapter/HTTP. |
| **Model output** | Truncated output, refusal, empty content, malformed structured output. | ChatModel/application validator. |
| **Tool execution** | Callback exception, tool schema mismatch. | Spring AI/application tool. |
| **Business rejection** | Order ineligible, insufficient permission. | Business backend. |
| **Evaluation** | Judge timeout, rubric parse error, missing gold data. | Evaluation pipeline. |

### 9.1. Never Equate Exceptions with Verdict FAIL

```text
Evaluator finishes, concludes claim is unsupported:
  technical execution = SUCCESS
  quality verdict = FAIL

Evaluator times out:
  technical execution = ERROR
  quality verdict = NOT_EVALUATED

Tool returns HTTP 200 with businessStatus=FAILED:
  HTTP technical outcome = SUCCESS
  business outcome = FAILED
```

These cases must be recorded separately. Lumping all of them into a single `success/failure` prevents operators from telling whether the failure came from the provider, tool, evaluator, or model content.

### 9.2. Retries and Logical Invocations

One ChatModel call may trigger multiple HTTP attempts due to SDK or application retries. Separate logical model invocation, HTTP attempt, retry count, and final outcome. If a provider returns 429 and the second retry succeeds, one logical invocation may have two HTTP spans yet one final outcome. Cost/usage may be billed per attempt depending on provider terms; never assume retries are free.

## 10. Normalizing Latency, Usage, and Cost to Compare Providers

### 10.1. Measuring Latency at Matching Boundaries

| Boundary | Definition to document |
|---|---|
| ChatModel invocation | From when the adapter calls the model until response/stream completion per chosen semantics. |
| HTTP attempt | From when the client sends an attempt until response/terminal/error. |
| ChatClient workflow | From when the client call starts until the full advisor/model/tool flow finishes. |
| Application request | From ingress to completed response. |
| Evaluation | From checker/judge start until verdict or evaluator error. |

Never sum per-layer p95s because spans can nest and p95s can come from different requests. When A/B comparing providers, use identical measurement boundaries, workloads, concurrency, and streaming handling rules.

### 10.2. Estimating Model Cost

When pricing is quoted per million tokens:

\[
\operatorname{ModelCost}
=\frac{T_{\mathrm{input}}P_{\mathrm{input}}
+T_{\mathrm{output}}P_{\mathrm{output}}}{10^6}
\]

This is only a baseline model. Account for cached input tokens or separately priced token tiers, reasoning tokens or modality-specific units, model/region/tier and rate-card effective dates, embedding/reranking/tool/evaluation judge charges, and retries. **Never compare provider costs by token count if token semantics are non-equivalent.**

### 10.3. Cost per Resolved Task

\[
\operatorname{CostPerResolvedTask}
=\frac{\text{total cost of related turns}}
{\text{number of validly resolved tasks}}
\]

If a provider is cheaper per invocation yet requires more model calls, tool retries, or evaluator corrections, cost per resolved task can be higher. The denominator must rest on **verified task success**, not HTTP 200 counts or self-reported model claims.

## 11. Designing a Shared Metrics Schema

```text
app.ai.model.invocations
  tags: provider, model.family, operation, outcome

app.ai.model.duration
  tags: provider, model.family, operation, outcome

app.ai.model.tokens
  distribution: token count
  tags: provider, model.family, direction, token.category

app.ai.model.usage.completeness
  tags: provider, model.family, usage.status

app.ai.tool.executions
  tags: tool, technical.outcome

app.ai.evaluation.verdicts
  tags: criterion, verdict, judge.family

app.ai.workflow.resolved
  tags: feature, outcome, pipeline.version
```

These are **custom-designed metric names**, not guaranteed Spring AI/Micrometer defaults. Before registering them, align on units, counter/timer/distribution types, denominators, and data sources.

### 11.1. Limiting Cardinality

Tags like `provider`, `model.family`, `operation`, `outcome`, and `criterion` fit when their catalogs are controlled. Do not put `requestId`, `traceId`, `userId`, `evaluationCaseId`, `rawQuestion`, `fullPrompt`, `providerRequestId`, or `operationId` into metric labels. Those are high-cardinality or sensitive fields. When per-invocation investigation is needed, use access-controlled traces/logs/evaluation stores.

### 11.2. Separating Provider-Specific Fields

| Metadata | Suggested storage |
|---|---|
| Provider name | Controlled metric tag and span attribute. |
| Model family | Bounded metric tag. |
| Full reported model revision | Trace/evaluation record or detailed metadata. |
| Raw finish reason | Detailed record; optionally mapped to common taxonomy. |
| Rate-limit remaining | Numeric metric/gauge if meaning and units are stable. |
| Provider request ID | Access-controlled log/trace, never a metric tag. |
| Usage breakdown | Numeric fields and cost calculator, not label values. |
| Raw provider response | Do not log by default; store only under strict control if required. |

## 12. Java Example: Normalizing Usage Without Assuming Every Provider Reports All Fields

The following example illustrates an internal adapter receiving usage extracted from response/provider metadata and normalizing it into a shared type. `ProviderUsage` and `NormalizedUsage` are **application-defined types**, not built-in Spring AI classes.

```java
import java.util.Objects;

public final class UsageNormalizer {

    public record ProviderUsage(
        Long inputTokens,
        Long outputTokens,
        Long totalTokens,
        Long cachedInputTokens,
        String rawSource
    ) {}

    public record NormalizedUsage(
        Long inputTokens,
        Long outputTokens,
        Long totalTokens,
        Long cachedInputTokens,
        String status,
        String source
    ) {}

    public NormalizedUsage normalize(ProviderUsage raw) {
        if (raw == null) {
            return new NormalizedUsage(
                null, null, null, null, "missing", "none");
        }

        Long input = nonNegative(raw.inputTokens());
        Long output = nonNegative(raw.outputTokens());
        Long total = nonNegative(raw.totalTokens());
        Long cached = nonNegative(raw.cachedInputTokens());

        boolean hasAny = input != null || output != null || total != null;
        boolean completeUsage = input != null && output != null;
        String status = !hasAny
            ? "missing"
            : completeUsage ? "reported" : "incomplete";

        return new NormalizedUsage(
            input, output, total, cached, status, raw.rawSource());
    }

    private Long nonNegative(Long value) {
        return value == null || value < 0 ? null : value;
    }
}
```

The code keeps `null` when data is absent rather than turning it into 0. The `completeUsage` rule here is merely an example for use cases needing both input and output; if a provider uses different usage semantics, the adapter must document it. Do not compute `total=input+output` on your own when the provider omits total if exact contract comparison is needed.

### 12.1. Extracting Usage from a Spring AI Response

Spring AI exposes metadata on its response abstraction; exact APIs and usage fields may vary by version/provider. In production code, inspect the response metadata API of your Spring AI version, read usage if mapped by the adapter, record data provenance, test with response fixtures, and avoid coupling shared business logic to provider-specific raw response classes when an adapter can normalize them.

Conceptual pseudo-code:

```java
// Pseudo-code: exact accessor names depend on the Spring AI version.
ChatResponse response = chatModel.call(prompt);
var providerMetadata = response.getMetadata();
var usage = providerMetadata.getUsage();
NormalizedUsage normalized = usageAdapter.from(usage);
usageMetrics.record(normalized);
```

This is **directional pseudo-code**, not a guarantee that every version has this exact accessor chain or that every provider returns usage. Use the real API in your pinned dependency with explicit fallbacks.

### 12.2. Metric for Completeness

```text
usage.status = reported
usage.status = incomplete
usage.status = missing
usage.status = unsupported
```

If 20% of requests lack usage, do not report average cost as though the entire traffic were fully measured. Publish coverage alongside it:

\[
\operatorname{UsageCoverage}
=\frac{\text{invocations with complete usage}}
{\text{total invocations in measurement scope}}
\]

If the denominator is 0, report `N/A`. If usage is systematically missing on one provider, that is a capability limitation that must be noted in comparisons.

## 13. Provider Adapters and Capability Contracts

To prevent business code from depending on vendor-specific response shapes, introduce a normalized adapter layer:

```mermaid
flowchart TD
    APP["Application / evaluation pipeline"] --> IFACE["Normalized provider telemetry interface"]
    IFACE --> A["Provider A adapter"]
    IFACE --> B["Provider B adapter"]
    IFACE --> C["Self-hosted gateway adapter"]
    A --> RAWA["Native response + usage"]
    B --> RAWB["Native response + metadata"]
    C --> RAWC["Gateway response"]
    RAWA --> N["Normalized record + raw provenance"]
    RAWB --> N
    RAWC --> N
    N --> MET["Metrics / traces / cost ledger"]
```

An adapter should normalize provider/model/endpoint identifiers; map usage and finish reason under explicit semantics; distinguish missing, unsupported, incomplete, and reported; standardize technical errors while keeping raw error codes in authorized detail records; record retry/attempt counts and provider request references when available; and preserve field provenance.

### 13.1. Do Not Turn the Adapter into a Fake Source of Truth

If a provider does not return token usage, the adapter must not estimate it from character counts and record it as official. If a provider omits finish reason, the adapter must not default to `STOP` simply because the response contains text. If an SDK retries without exposing attempt counts, measure at the client layer or mark unknown.

### 13.2. Versioning Adapters and Capabilities

When upgrading an SDK/provider adapter, rerun capability contract tests; diff response/metadata schemas; verify finish-reason/error mappings; check usage in both non-streaming and streaming; confirm trace propagation and HTTP spans are neither lost nor duplicated; and update capability records and dashboard mappings under change control.

## 14. Fair Provider Comparisons

To select a model/provider for RAG or tool calling, enforce a uniform testing protocol:

1. **Same dataset:** preserve questions, gold facts, expected tool outcomes, and difficulty buckets.
2. **Same corpus snapshot:** identical documents, permissions, metadata, and index version.
3. **Same pipeline semantics:** top-k, reranker, chunking, advisors, system policy, and tool schemas.
4. **Accurate model/provider recording:** configured model, reported model, endpoint/region, and adapter version.
5. **Same concurrency/workload:** avoid testing one provider under different load than another.
6. **Same latency definitions:** keep TTFT, stream completion, model invocation, and end-to-end separate.
7. **Same usage/cost definitions:** raw fields, currency, rate-card version, cached/reasoning tokens, and missing coverage.
8. **Same rubric/evaluator:** relevance, groundedness, factual correctness, schema, and tool-result consistency.
9. **Same business success definition:** only the authoritative backend confirms task completion.

### 14.1. Example Comparison Table (Hypothetical Figures)

| Metric | Provider A | Provider B | Notes to verify |
|---|---:|---:|---|
| Groundedness pass | 94% | 92% | Were corpus, rubric, and judge identical? |
| Tool-result consistency | 99% | 96% | Were PENDING/UNKNOWN handled properly? |
| p95 model invocation | 1.2 s | 0.9 s | Identical boundaries and stream completion? |
| p95 end-to-end | 2.1 s | 2.4 s | Were retrieval/tool/evaluator identical? |
| Usage coverage | 100% | 78% | On which request types does Provider B lack usage? |
| Estimated cost/resolved task | 0.8 | 0.9 | Matching rate card/currency/usage semantics? |

You cannot conclude Provider B is cheaper or faster from a single column. If usage coverage is low, cost estimates may miss invocations; if model latency is low yet end-to-end is high, the bottleneck may sit in tools/retrieval/evaluator.

### 14.2. Pareto Frontier and Quality Gates

Apply hard gates first: no permission violations or data leaks; no critical factual errors under the rubric; never claim tool success before backend confirmation; mandatory schema/contract compliance; and minimum required capabilities verified. Only then compare soft objectives such as relevance, latency, cost, TTFT, and throughput.

## 15. Dashboards and Alerts by Capability

| Dashboard | Metric group | Question |
|---|---|---|
| **Model reliability** | Errors, timeouts, rate limits, retries by provider/model family. | Which provider is failing or throttled? |
| **Model latency** | p50/p95 invocation, TTFT, stream completion. | Which provider/model is slower under the same semantics? |
| **Usage coverage** | Reported/incomplete/missing/unsupported. | Do we have enough data to compare cost? |
| **Cost** | Input/output usage, cached usage, cost per resolved task. | Which provider/model costs more for the same outcome? |
| **RAG** | Retrieval duration, empty rate, recall@k, groundedness. | Are documents or the model causing the regression? |
| **Tool correctness** | Callback errors, business outcomes, false-success claims. | Does the assistant accurately reflect the backend? |
| **Evaluation health** | Judge execution errors, rubric coverage, verdict distribution. | Did quality truly drop or did the evaluator fail to run? |

Alerts should separate rising provider 429/5xx, falling usage coverage after adapter upgrades, rising `LENGTH_LIMIT` finish reasons, rising tool business `FAILED/PENDING`, groundedness/factual correctness breaching quality gates, and end-to-end p95 rising while model latency stays flat.

## 16. Security of Provider Data and Telemetry

Response metadata can contain request IDs, model deployment IDs, quota headers, organization/project references, or internal details. Prompts and tool arguments can contain user data.

1. **Never log API keys, bearer tokens, authorization headers, or secrets.**
2. Do not log raw prompts/responses/tool arguments by default if they contain PII or internal data.
3. Store provider request IDs only in access-controlled logs/traces, never as metric labels.
4. Never turn user IDs, order IDs, trace IDs, or evaluation case IDs into metric tags.
5. Export only required metadata; redact before the exporter if risk exists.
6. Restrict access, retention, and storage regions for traces/logs/evaluation records.
7. Never inject provider headers/baggage into tool context or model prompts merely for tracing convenience.

**High-cardinality does not mean permitted to record.** Cardinality classification and sensitivity classification are two separate steps.

## 17. Troubleshooting by Component/Provider

| Symptom | Likely cause | Inspection step |
|---|---|---|
| Model span has duration yet usage is empty | Provider omits usage, adapter fails to map, or stream never reached terminal chunk. | Check raw response fixture, adapter version, usage coverage. |
| Token usage = 0 on every request | Code defaulted null to 0. | Distinguish missing from an actual zero. |
| Provider B has unusually low cost | Missing usage, different model alias, or wrong rate card. | Reported model, usage completeness, currency/rate card. |
| Model call count doubled | Real retries or duplicated instrumentation/Counter. | Compare logical invocations, HTTP attempts, spans, and SDK retries. |
| High HTTP latency yet low ChatModel latency | Different timer boundaries, async/streaming, or non-overlapping spans. | Check start/end semantics and parent-child spans. |
| Tool span OK yet task failed | Business status returned FAILED/PENDING or wrong assistant mapping. | Verified backend state and final answer. |
| Missing streaming usage | Provider sends usage only at end or client cancelled. | Terminal metadata and complete/cancel/error state. |
| Embedding cost missing | Measured ChatModel only, skipping embedding endpoint. | EmbeddingModel calls, provider usage/rate card. |
| Finish reason always STOP | Adapter mapped all unknown values to STOP. | Raw finish reasons and mapping contract tests. |
| Provider 429 yet error dashboard flat | SDK retries hid intermediate errors or recorded final outcome only. | HTTP attempts, retry counts, and final logical outcome. |
| Provider trace split from request | HTTP client instrumentation failed to propagate context. | Client builder, headers, tracer bridge, and downstream server. |
| Quality scores vanish after provider upgrade | Evaluator failed, response schema shifted, or usage/evidence missing. | Evaluation execution status, adapter version, fixture diffs. |

### 17.1. Investigation Order

1. Identify the failing component: model, embedding, vector store, tool, HTTP, or evaluator.
2. Pinpoint the exact provider/model/endpoint/adapter version.
3. Check built-in observations, HTTP spans, and custom application observations.
4. Check whether metadata is returned, extracted, and normalized.
5. Cross-check token usage, finish reason, attempts, and rate-limit metadata.
6. Open representative case traces/logs and inspect prompt/corpus/tool results per access rules.
7. Rerun capability contract tests and the evaluation dataset.
8. Compare cost/latency only after semantics and coverage are equivalent.

## 18. Capability Contract Tests per Provider

Do not merely test "API returns 200". A contract test suite should verify required metadata per model/endpoint.

| Test | Fixture/scenario | What to assert |
|---|---|---|
| **C01 — Non-streaming usage** | Response includes input/output/total usage. | Adapter maps accurately, preserving source provenance. |
| **C02 — Missing usage** | Response omits usage. | Status `missing/unsupported`, never defaulted to 0. |
| **C03 — Partial usage** | Only input or output present. | Status `incomplete` and excluded from complete-cost claims. |
| **C04 — Streaming final usage** | Usage appears only on terminal chunk. | Accumulated/recorded once with exact semantics. |
| **C05 — Stream cancellation** | Client cancels before terminal chunk. | Usage `incomplete`; duration/cancel recorded cleanly. |
| **C06 — Finish reason** | Stop, length limit, tool call, refusal, or unknown. | Taxonomy mapping preserves meaning. |
| **C07 — Tool calls** | Single and multiple tool calls, valid/invalid arguments. | Call IDs, counts, callbacks, and model continuation. |
| **C08 — Rate limit** | 429 with retry metadata if present. | Error class, retry-after, and attempts. |
| **C09 — Retry** | First attempt fails, subsequent attempt succeeds. | Logical invocations and HTTP attempts are not confused. |
| **C10 — Reported model** | Provider returns a model revision different from alias. | Preserves both configured and reported models. |
| **C11 — Embedding usage** | Embedding batch returns usage. | Input count, batch, model, and cost. |
| **C12 — Trace propagation** | Calls provider via instrumented HTTP client. | Client span sits in the right trace with no duplicates. |
| **C13 — Structured output** | Valid JSON and malformed JSON. | Provider response and application validation stay separate. |
| **C14 — Evaluator failure** | Judge timeout/parse error. | `evaluationExecution=ERROR`, verdict `NOT_EVALUATED`. |
| **C15 — Business mismatch** | Tool returns FAILED yet model claims SUCCEEDED. | Tool-result consistency FAIL. |

Tests should use response fixtures, mock servers, or suitable sandboxes—never trigger real transactions. A capability record moves to `verified` only after tests pass against that exact model/endpoint/version.

### 18.1. Test by Capability, Not Just Vendor

One vendor may offer multiple endpoints/model families with differing capabilities. Key the matrix by provider, model family/deployment, endpoint type/API version, Spring AI adapter version, SDK/HTTP client version, and region/feature flags where relevant.

## 19. Practice Exercise

A team compares two providers for a RAG application with tool calling. Hypothetical results on the same 200-case dataset:

```text
Provider A:
  p95 model invocation = 1.3 s
  p95 end-to-end = 2.2 s
  usage coverage = 100%
  groundedness pass = 94%
  tool-result consistency = 99%
  estimated cost/resolved task = 0.80 units

Provider B:
  p95 model invocation = 0.9 s
  p95 end-to-end = 2.5 s
  usage coverage = 72%
  groundedness pass = 91%
  tool-result consistency = 95%
  estimated cost/resolved task = 0.62 units

Provider B:
  usage absent in some streaming responses
  HTTP 429 with retries
  model finish reason occasionally = LENGTH_LIMIT
```

### Questions

1. Can you conclude Provider B is cheaper? Why or why not?
2. Why is B's model invocation faster while end-to-end is slower?
3. What must you check regarding 72% usage coverage and streaming?
4. How do 429 retries affect logical invocation count, HTTP attempt count, and cost?
5. How can `LENGTH_LIMIT` affect relevance/groundedness and how should it be tracked?
6. If tool HTTP is 200 yet business result is FAILED, which metrics must be updated?
7. Propose a capability record and at least five contract tests for B.
8. List fields that must not be used as metric labels.

### Suggested Answers

**1.** You cannot yet conclude B is cheaper because usage coverage is only 72%; cost estimates may omit invocations. Check whether missing usage concentrates in streaming or specific model families, and pair with coverage and contemporaneous rate cards/currency.

**2.** B's retrieval, advisors, tools, retries, evaluator, or response processing may be slower; compare identical boundaries and open representative traces. Model p95 alone does not determine end-to-end p95.

**3.** Verify whether the provider emits usage in the terminal chunk, whether clients cancel early, whether the adapter reads final metadata, and whether fields are lost during stream aggregation. Record `missing/incomplete/unsupported`, never 0.

**4.** One logical invocation can span multiple HTTP attempts. Count attempts and retries separately; providers may bill per attempt depending on contract, so never assume retries are free.

**5.** Truncated output can drop conclusions/citations or cut short before completing a tool flow. Map finish reason to a taxonomy, track length-limit rate, and check output completeness alongside evaluation verdicts.

**6.** Record HTTP technical outcome separately; business outcome FAILED; if the assistant claimed success, increment `tool-result consistency FAIL/false-success count`.

**7.** The capability record must pin provider, model family/deployment, endpoint/API version, adapter/SDK version, and verified capabilities. Contract tests should cover non-streaming usage, streaming final usage, missing usage, 429/retries, finish reason, reported model, trace propagation, or tool calls.

**8.** Never use `requestId`, `traceId`, `userId`, raw prompts, provider request IDs, or operation IDs as metric labels. Such data is high-cardinality or sensitive.

## 20. Key Takeaways

Observability must be viewed **by both component and provider**. Spring AI can provide observations for ChatClient, ChatModel, embeddings, vector stores, and tools depending on version; HTTP clients measure transport; application code must supply retrieval quality, fact checking, tool-result consistency, and verified business outcomes. Providers vary in token usage, streaming metadata, finish reasons, retries, rate limits, and model IDs. Maintain capability matrices and contract tests for exact model/endpoint/adapter versions, normalize shared fields while keeping provenance and permitted raw data, distinguish missing from zero, calculate cost using rate cards and coverage, and compare providers on identical datasets/rubrics/corpora. Only then can metrics and traces reliably explain shifts in quality, latency, and cost across prompt, model, and pipeline versions.

### References

- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observing Spring AI components by version.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): ChatClient and advisor chains.
- [Spring AI Reference — Chat Models](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): ChatModel and response abstractions.
- [Spring AI Reference — Embedding Models](https://docs.spring.io/spring-ai/reference/api/embeddings.html): embedding model API.
- [Spring AI Reference — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): vector store abstraction.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool callbacks and tool calling.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation API, handlers, and conventions.
- [Micrometer Tracing Reference](https://docs.micrometer.io/tracing/reference/index.html): tracers, bridges, and propagation.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): metrics/tracing integration in Spring Boot.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): standardizing telemetry attributes.
