# Measuring Token Costs and the Impact of Tool Catalog Size

## Context and Learning Objectives

In **Spring AI MCP** (`SPRING_AI_MCP`), an AI application can use an MCP Client to retrieve tool catalogs from one or more MCP Servers, then supply appropriate tools to `ChatClient`. As the number of tools grows from a handful to dozens or hundreds, a tough question emerges: **how many tokens does describing those tools to the model consume, how does it affect latency and tool-selection accuracy, and where should we measure it?**

For example, a customer support assistant connects simultaneously to:

- `catalog-mcp`: searches products, pricing, and stock.
- `orders-mcp`: reads order status, returns, and shipping.
- `billing-mcp`: invoices, reconciliation, and refunds.
- `knowledge-mcp`: policy documents, FAQs, and guides.

An MCP Server might advertise hundreds of tools via `tools/list`. However, **not every tool in the catalog is necessarily included in every model request**: it depends on Spring AI tool callback registration, application-level tool filtering, the model API version, and per-turn orchestration. You must distinguish **metadata exchanged between MCP Client and MCP Server** from **tool definitions actually sent to the model provider**.

This lesson belongs to the **Observability and Performance Optimization** chapter and focuses on measuring, explaining, and optimizing **token costs caused by tool catalog size** without sacrificing correctness, safety, or tool-selection accuracy.

After this lesson, you will be able to:

1. Diagram the layers `tools/list` → MCP tool callbacks → model tool definitions → tool call → tool result → model response clearly.
2. Distinguish **input/output/cached/reasoning tokens**, catalog tokens, and tool-result tokens; identify where exact numbers exist vs. estimates.
3. Build a **token cost model** parameterized by tool count, schema size, model–tool round-trips, and provider pricing rules.
4. Instrument `ChatClient`/model gateways to collect real usage/cost while separately estimating tokens from tool definitions.
5. Measure catalog impact on **time to first token, model latency, tool selection accuracy, total completion time, and cost**.
6. Run A/B benchmarks between full and filtered catalogs accounting for caching, warm-up, model versions, and workloads.
7. Choose **filtering, grouping, lazy discovery, schema trimming, and tool naming** strategies based on measurements rather than guesswork.
8. Avoid high-cardinality metrics, sensitive metadata leaks, and weakening permissions or validation when optimizing tokens.

> **Version and figures note:** Spring AI, the MCP Java SDK, model providers, and pricing can change. API and metric names in these examples are **version-dependent** and must be checked against your running docs/SDK. Token counts, latencies, and USD rates in this lesson are **hypothetical numbers for calculation purposes**, not benchmarks or current provider quotes. Tool-selection quality tests must use your system's real workload.

## 1. Where Does the MCP Catalog Sit in the `ChatClient` Flow?

~~~mermaid
flowchart LR
    Server["MCP Server"] -->|"tools/list"| Client["Spring AI MCP Client"]
    Client -->|"Tool metadata / callbacks"| Registry["Application tool registry"]
    Registry -->|"Filter / route / alias"| Selection["Selected model-visible tools"]
    Selection -->|"Tool definitions in model request"| Model["ChatModel / provider"]
    Model -->|"Tool name + arguments"| Callback["ToolCallback / MCP router"]
    Callback -->|"tools/call"| Server
    Server -->|"CallToolResult"| Callback
    Callback -->|"Tool result message"| Model
    Model -->|"Final answer"| User["User"]
~~~

The diagram highlights **two distinct resource-consumption paths**:

1. **MCP discovery:** The MCP Client sends `tools/list` to the MCP Server and reads metadata. This is MCP/transport traffic with its own byte size, latency, and CPU/serialization cost.
2. **Model invocation:** The application attaches a set of **tool definitions** to the model request. Providers tokenize names, descriptions, JSON Schemas, and tool wrappers in their own way. This is where applications actually incur **input tokens** tied to the catalog.

**Common mistake:** taking the byte size of `tools/list` and claiming every byte counts toward model input billing. The two formats can differ; Spring AI or adapters may transform, trim, or filter definitions, and some providers also apply prompt caching.

### 1.1. Entities That Must Be Identified Separately

| Entity | Role | Does It Necessarily Enter Model Context? |
| --- | --- | --- |
| MCP Server | Provides tools/resources/prompts | No |
| `tools/list` response | Catalog metadata from server | No; only if converted into tool definitions |
| `McpSyncClient` / `McpAsyncClient` | MCP communication, session lifecycle | No |
| Spring AI `ToolCallback` | Bridge allowing model to call a tool | No; part of its metadata may build a definition |
| Tool name, description, `inputSchema` | Tool contract | Usually yes, for tools exposed to the model |
| `tools/call` arguments | Invocation arguments | May count toward model output and message history |
| `CallToolResult.content` | Returned tool data | May enter model input on the next turn |
| Prompt/resource content | Additional context | Only when the app inserts it into the model request |

Do not mistake `prompts/get` for a model completion: MCP prompts are message templates; when the application inserts rendered messages into a model call, they add input tokens **on top of** tool definitions.

### 1.2. Why Multiple Connections Cause Catalog Bloat

~~~text
orders-mcp    -> 18 tools
billing-mcp   -> 12 tools
catalog-mcp   -> 25 tools
knowledge-mcp -> 15 tools
--------------------------------
MCP discovery total = 70 tool entries
~~~

These are **hypothetical counts**. If an application exposes all 70 callbacks on every model request, the model may have to process 70 tool definitions even when the user simply asks “Where is my order?” Exposing only the 4 order-related tools can dramatically cut metadata overhead.

Never assume configuring multiple MCP connections **automatically** means every tool is sent every time. **Directly observe the exact list of model-visible tools** at invocation time under your Spring AI version and configuration.

## 2. Token Categories to Distinguish

The cost of a `ChatClient` turn extends beyond the user's prompt:

~~~text
Model request input:
  application system/developer instructions
  current user message
  conversation history
  retrieved resources/prompts (if any)
  selected tool definitions (name/description/schema)
  previous tool outputs (on subsequent turns)

Model response output:
  assistant text
  possible tool-call name/arguments
  other output/reasoning categories depending on provider
~~~

### 2.1. Provider Usage Is the Primary Authoritative Aggregate

Depending on model and provider, response metadata may report:

- **Input/prompt tokens**: tokens recorded by the provider as input to the model invocation.
- **Output/completion tokens**: tokens recorded on output, which may include tokens generating tool calls.
- **Cached input/read/write tokens**: tokens processed via prompt caching, often billed at different rates.
- **Reasoning tokens or output details**: detailed usage categories exposed by some models with distinct billing rules.
- **Total tokens**: total usage per provider convention; not every category sums under the exact same formula across APIs.

**Provider-reported usage, when available, is the strongest authority for total request usage.** However, it rarely **breaks out “tool definition tokens” separately**. That piece requires a separate estimation layer or empirical comparison.

### 2.2. Three Measurements That Must Never Be Used Interchangeably

| Metric | Unit | How Collected | Limitation |
| --- | --- | --- | --- |
| `catalogBytes` | Bytes | Serialize MCP `tools/list`/model definitions app-side | Not tokens |
| `estimatedToolDefinitionTokens` | Estimated tokens | Tokenizer/model-specific estimator on actual representation | May differ from provider counting |
| `providerInputTokens` | Provider token usage | Response metadata/usage API | Total input; not broken down by source |

A short tool name with a verbose description produces different token counts; Unicode and JSON escapes make the **bytes → tokens** ratio non-linear. Rules of thumb like `1 token = 4 chars` are only for rough sizing—**never use them as exact billing figures**.

### 2.3. Prompt Caching Changes Cost Evaluation

Providers may cache an input prefix, including tool definitions or system context, depending on API and configuration. On a cache hit:

- Total token usage, newly processed tokens, and billable tokens can diverge.
- Cached read/write rates often differ from uncached input rates.
- Reordering tools, schemas, messages, or context can break cache reuse.
- Never assume “cached tokens = free”; check real pricing and usage fields.

**Important:** comparing 5-tool vs. 50-tool catalogs without tracking cache hits/misses can distort both cost and latency conclusions.

## 3. Cost Map of a Model–Tool Chain

One user question can trigger multiple model invocations:

~~~mermaid
sequenceDiagram
    participant App as ChatClient
    participant Model as Model provider
    participant MCP as MCP Server
    App->>Model: Request 1: user + context + tool definitions
    Model-->>App: Tool call get_order_status(arguments)
    App->>MCP: tools/call get_order_status
    MCP-->>App: CallToolResult
    App->>Model: Request 2: history + tool output + selected tools
    Model-->>App: Final answer
~~~

In some integrations, tool definitions are re-sent on the second turn; in others, the app or provider handles state differently. **Never assume each tool definition is billed only once per conversation.** Measure **per model invocation**.

### 3.1. Logical Token Total Formula

Let:

- \(R\): number of model invocations in one user request.
- \(I_r\): input token usage of invocation \(r\).
- \(O_r\): output token usage of invocation \(r\).
- \(D_r\): estimated tokens belonging to tool definitions **actually present** in invocation \(r\).
- \(H_r\): tokens from history, resources/prompts, and tool results.

When variables follow a consistent convention:

\[
I_{\text{total}}=\sum_{r=1}^{R} I_r,\qquad
O_{\text{total}}=\sum_{r=1}^{R} O_r
\]

\[
D_{\text{estimated,total}}=\sum_{r=1}^{R}D_r
\]

Never add \(D_r\) on top of \(I_r\) when the provider already counts tool definitions inside input usage; doing so **double-counts**. Use \(D_r\) for **attribution and optimization**, and \(I_r\) for total reported usage.

### 3.2. Computing Cost by Provider Category

With unit prices in USD per **one million tokens**:

\[
\text{Cost}_{\mathrm{USD}}=
\frac{I_{\mathrm{uncached}}\cdot P_{\mathrm{in}}
 + I_{\mathrm{cachedRead}}\cdot P_{\mathrm{cachedRead}}
 + I_{\mathrm{cachedWrite}}\cdot P_{\mathrm{cachedWrite}}
 + O\cdot P_{\mathrm{out}}}{10^6}
\]

This is an **illustrative formula** when a provider reports these non-overlapping categories. **Not every provider reports `cachedWrite`, `cachedRead`, or counts reasoning tokens the same way.** Where a category is absent, compute strictly from usage and pricing fields confirmed by your provider.

### 3.3. Purely Hypothetical Example

Assume a hypothetical model charges:

~~~text
Uncached input price:  1.00 USD / 1,000,000 tokens
Output price:          4.00 USD / 1,000,000 tokens
Cached token discount: excluded in this example
Model invocations:     1
Output tokens:         400
Base input (excluding tool definitions): 2,000 tokens
Average added per model-visible tool: 160 tokens
~~~

With 5 tools, estimated input is \(2{,}000+5\times160=2{,}800\) tokens. With 20 tools: \(5{,}200\) tokens; with 60 tools: \(11{,}600\) tokens.

| Model-Visible Tools | Hypothetical Input Tokens | Output Tokens | Hypothetical Cost / Model Call |
| ---: | ---: | ---: | ---: |
| 5 | 2,800 | 400 | 0.0044 USD |
| 20 | 5,200 | 400 | 0.0068 USD |
| 60 | 11,600 | 400 | 0.0132 USD |

**Calculation:** for 20 tools, \(5{,}200/10^6\times1 + 400/10^6\times4 = 0.0068\) USD. Between 5 and 60 tools, hypothetical cost rises by **0.0088 USD per model call**, holding all else equal.

These numbers are neither Spring AI benchmarks nor current provider prices. The table merely shows **why tool definitions become a recurring tax**, especially when one user request triggers multiple model invocations.

### 3.4. Never Multiply Calls Mechanically

Across 3 model invocations, the catalog might be re-sent 3 times, or provider caching/optimizations might change actual charges. As tool results accumulate, conversation history grows too:

~~~text
Request 1: input = system + user + tools
Request 2: input = system + user + tools + tool call + tool result
Request 3: input = system + user + tools + more history/results
~~~

A large catalog inflates input, yet **long tool results** or **conversation history** sometimes dominate total tokens even more. Reports should separate them at the estimation layer alongside total provider usage so you optimize the right lever.

## 4. Defining “Catalog Size” Properly

Do not count tool names alone. Track at least six metrics:

| Metric | Purpose | Example |
| --- | --- | --- |
| `mcpDiscoveredToolCount` | Entries read across all `tools/list` pages | 70 |
| `modelVisibleToolCount` | Tool definitions sent in a single model invocation | 8 |
| `toolDefinitionBytes` | Size of representation sent to provider | 9,600 bytes |
| `estimatedToolDefinitionTokens` | Token count of representation per estimator | 2,300 tokens |
| `avg/percentileToolSchemaSize` | Spots outlier oversized schemas | p95 1,400 bytes |
| `toolCatalogChangeRate` | Frequency of catalog changes affecting cache/latency | 3/day |

Counting tools is **insufficient**: 5 tools with massive JSON Schemas and deeply nested descriptions can cost more tokens than 20 simple tools.

### 4.1. MCP Discovery Differs from Model-Visible Inventory

~~~text
MCP discovered:
  80 tool entries across 4 servers

Application approved/registered:
  30 tool callbacks

User request relevance filter:
  6 tool definitions

Actual model request:
  6 tool definitions (verify at model gateway)
~~~

**What drives model token cost:** the 6 definitions in the final request, not the 80 entries returned by `tools/list`. Instrument **each layer**; if your app accidentally exposes all registered callbacks, the model-visible count may be 30 instead of 6.

### 4.2. Distinguish Three Kinds of Metadata

- **MCP `inputSchema`:** JSON Schema contract advertised by the server.
- **Spring AI tool callback metadata:** an intermediate representation that SDKs/adapters may transform.
- **Provider-native tool definition:** the final payload sent to the model API, possibly with extra wrappers or stripped fields.

If an estimator counts raw `tools/list` JSON while the provider expects a different representation, the estimate is a **proxy**, not an exact token count. Record `estimatorId`/source in telemetry.

## 5. Boundaries for Observing Catalogs and Requests

~~~mermaid
flowchart TD
    A["MCP tools/list response"] -->|"catalog hash/count/bytes"| B["Registry"]
    B -->|"approved callbacks"| C["Tool selection"]
    C -->|"tool names and serialized schemas"| D["Model request builder"]
    D -->|"provider input tokens + cache details"| E["Model response metadata"]
    E --> F["Request-level cost/latency aggregation"]
    D --> G["Selected tool invocation"]
    G -->|"MCP latency, result bytes, error"| H["Tool result"]
    H -->|"next model invocation"| D
~~~

### 5.1. At the MCP Client

Measure:

- `tools/list` duration from request dispatch until all metadata arrives.
- Total tools across **all pages**, not only the first page when paginated.
- Serialized response size (bytes) and entry count.
- Counts and differences across connections.
- Catalog updates following `notifications/tools/list_changed` when the server supports the capability.
- Application catalog cache hit rate and refresh counts.
- Transport, authentication, and schema-parse errors.

**This is MCP discovery network/CPU overhead**, not automatically model token cost.

### 5.2. At the `ToolCallback` / Selection Layer

Measure:

- Registered tool callbacks.
- Tools permitted after policy/actor checks.
- Tools surviving relevance filtering/routing.
- Model-visible names/aliases per invocation.
- Total bytes and estimated tokens of the **final tool definitions**.
- Catalog fingerprint/hash and selector strategy version.

Never let the **model decide permissions**; relevance filtering trims the catalog for context quality, while the MCP Server must still enforce authorization on every `tools/call`.

### 5.3. At the Model Gateway / `ChatModel`

Measure per model invocation:

- Model ID/provider along with a **stable version/deployment identifier**.
- Reported input/output/cached/reasoning usage (when available).
- Request latency, stream start / time to first token, completion latency.
- Tool definitions **actually sent**, not merely “selected” before adapter transformation.
- Number of tool calls proposed by the model and tool routing outcomes.
- Response success/error, retries, throttling, and request fingerprint.

Do not measure only around the outer `ChatClient.prompt().call()`: a single `ChatClient` call can trigger **multiple model invocations** via the tool loop. Aggregate usage/cost **across every invocation**, rather than reading only the final response metadata if it reflects just the last turn.

### 5.4. At MCP Tool Execution

Measure:

- `tools/call` counts and latency by connection and logical tool key.
- Bulkhead/circuit-breaker wait times, timeouts/retries, and status.
- Request argument bytes and result bytes (count bytes; **never log raw content**).
- `CallToolResult.isError` and error categories, rather than just HTTP 200.
- Number of subsequent model invocations triggered **after** returning the tool result.

This lets you distinguish whether a large catalog slowed down model tool selection or whether the server was slow executing the tool.

## 6. Designing Telemetry for a Single Model Invocation

Suggested internal event:

~~~json
{
  "eventType": "MODEL_INVOCATION_USAGE",
  "traceId": "trace-example-17",
  "modelInvocationId": "turn-2",
  "modelId": "example-model-version",
  "toolSelectionStrategy": "relevant-v2",
  "catalogFingerprint": "sha256-prefix-example",
  "mcpDiscoveredToolCount": 70,
  "modelVisibleToolCount": 6,
  "estimatedToolDefinitionTokens": 1220,
  "providerInputTokens": 3820,
  "providerOutputTokens": 240,
  "cachedInputTokens": null,
  "providerUsageComplete": true,
  "modelLatencyMs": 820,
  "status": "SUCCESS"
}
~~~

This is an **illustrative application-defined schema**, not a standard Spring AI JSON event. `cachedInputTokens: null` means **the provider did not report or record it**, which is distinct from `0`. If a streaming response cuts off without usage metadata, record `providerUsageComplete=false` instead of fabricating `0`.

### 6.1. Dimensions and Cardinality

**Bounded metric labels:** `modelId` (few versions), `connectionId` (allowlisted), `selectorStrategy`, `status`, `toolGroup`. The following **must never be metric tags**: raw prompts, emails, order IDs, full JWTs, full tool arguments, MCP resource URIs containing user data, trace IDs, or request IDs.

Correlation/trace IDs belong in **access-controlled logs/traces**, not high-cardinality Prometheus labels. `toolName` works as a dimension when catalogs are small and stable; for per-user/per-tenant dynamic catalogs, allowlist or group by tool family.

### 6.2. Proper Catalog Fingerprinting

Compute a fingerprint over **canonicalized serialized tool definitions** or the actual provider-bound representation before invoking the model. This identifies when the identical catalog is reused without logging bulky metadata on every event.

~~~text
fingerprint = SHA-256(
  sorted stable connectionId + originalToolName +
  normalized provider-facing toolDefinition representation +
  schema/selector version
)
~~~

This is an **internal convention**, not an MCP protocol field. Sorting must preserve request semantics whenever tool order affects provider prompt caching. Never dump full tool definitions into production telemetry if they contain sensitive descriptions or internal notes.

## 7. Measuring Tool Definition Tokens in Java

Goal: build an **MCP-SDK-independent** component that inspects the exact representation of tool definitions your adapter is about to send to the model, and runs a **model-appropriate token counter/estimator**.

### 7.1. Domain Types and Estimator

~~~java
import java.util.List;
import java.util.Objects;
import java.util.function.ToIntFunction;

record ModelToolDefinition(
        String connectionId,
        String toolName,
        String serializedDefinition) {
    ModelToolDefinition {
        Objects.requireNonNull(connectionId);
        Objects.requireNonNull(toolName);
        Objects.requireNonNull(serializedDefinition);
    }
}

record CatalogTokenEstimate(
        int toolCount,
        int serializedBytes,
        long estimatedTokens,
        String estimatorId) {}

final class CatalogTokenEstimator {

    private final ToIntFunction<String> tokenCounter;
    private final String estimatorId;

    CatalogTokenEstimator(
            ToIntFunction<String> tokenCounter,
            String estimatorId) {
        this.tokenCounter = Objects.requireNonNull(tokenCounter);
        this.estimatorId = Objects.requireNonNull(estimatorId);
    }

    CatalogTokenEstimate estimate(
            List<ModelToolDefinition> definitions) {

        long tokens = 0;
        int bytes = 0;
        for (ModelToolDefinition tool : definitions) {
            String serialized = tool.serializedDefinition();
            int count = tokenCounter.applyAsInt(serialized);
            if (count < 0) {
                throw new IllegalArgumentException(
                        "Token counter returned negative count");
            }
            tokens = Math.addExact(tokens, count);
            bytes = Math.addExact(bytes,
                    serialized.getBytes(
                            java.nio.charset.StandardCharsets.UTF_8)
                            .length);
        }
        return new CatalogTokenEstimate(
                definitions.size(), bytes, tokens, estimatorId);
    }
}
~~~

**Properties of this design:**

- Accepts `serializedDefinition` after the application's converter/selector step rather than assuming MCP discovery JSON is the final payload.
- `ToIntFunction<String>` lets you plug in a **model-specific tokenizer estimator** or an easily tested fake.
- `estimatorId` identifies the algorithm/version, such as `provider-model-tokenizer-vX`; never claim it equals official provider billing.
- `Math.addExact` catches integer overflow on huge sums instead of wrapping silently.
- Measures UTF-8 bytes separately; **bytes are not tokens**.
- For providers adding tool-calling wrappers/overhead, the estimator **may undercount wrapper tokens**; calibrate the offset via usage-delta experiments.

In real Java code, measure after final definitions are built, without dumping every `serializedDefinition` into logs. If a `ToolCallback` transforms schemas at a later layer, instrument at the **model request adapter** or via a well-defined observation hook.

### 7.2. Wrong Approach

~~~java
// Anti-pattern: treating string length division as exact cost.
// int tokens = toolsListJson.length() / 4;
// int cost = tokens * 100;
~~~

Dividing string length by 4 is a **very crude heuristic** that ignores tokenizers, JSON wrappers, Unicode, caching, output tokens, and model pricing. Furthermore, `tools/list` JSON may differ from the tool definitions sent to the model.

### 7.3. Estimator Unit Test

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CatalogTokenEstimatorTest {

    @Test
    void countsOnlySelectedDefinitions() {
        var estimator = new CatalogTokenEstimator(
                text -> text.length(), "fake-code-units-v1");
        var selected = List.of(
                new ModelToolDefinition(
                        "orders", "get_order",
                        "{\"name\":\"get_order\"}"),
                new ModelToolDefinition(
                        "catalog", "search",
                        "{\"name\":\"search\"}"));

        var result = estimator.estimate(selected);

        assertEquals(2, result.toolCount());
        assertEquals(
                selected.stream()
                        .mapToInt(t -> t.serializedDefinition().length())
                        .sum(),
                result.estimatedTokens());
        assertTrue(result.serializedBytes() > 0);
        assertEquals("fake-code-units-v1", result.estimatorId());
    }

    @Test
    void emptyCatalogHasZeroSize() {
        var estimator = new CatalogTokenEstimator(
                String::length, "fake");
        var result = estimator.estimate(List.of());
        assertEquals(0, result.toolCount());
        assertEquals(0, result.estimatedTokens());
        assertEquals(0, result.serializedBytes());
    }
}
~~~

**Warning:** `text -> text.length()` is strictly a **fake counter in a unit test** to verify summation, **not a real tokenizer**. Never use this test's output as `estimated tokens` for production budgeting. This test checks that the estimator processes **selected definitions**, not that your hook intercepted the live model request.

## 8. Collecting Usage and Latency from Spring AI `ChatClient`

Depending on Spring AI and model integration, usage info resides in **`ChatResponse` metadata** or observations/metrics emitted by model instrumentation. Call chains on `ChatClient` that return only a **content `String`** discard the response metadata needed for cost accounting.

### 8.1. Integration Principle

~~~text
ChatClient invocation
    -> actual ChatModel call(s)
    -> capture each ChatResponse metadata:
         model/provider, inputTokens, outputTokens,
         cached/reasoning details if present
    -> aggregate by userRequestCorrelationId
    -> combine with catalog estimate and tool execution events
    -> emit PII-filtered metrics/traces
~~~

This is a **workflow pseudocode sketch**, not a guaranteed API across arbitrary Spring AI versions.

### 8.2. Do Not Rely Only on the Final `ChatClient` Response

A conversation turn can span multiple rounds:

~~~text
Invocation 1: model proposes tools/call
Tool invocation: MCP server returns data
Invocation 2: model generates final answer
~~~

Reading metadata solely from Invocation 2 can miss Invocation 1's usage. Depending on implementation and advisors, built-in usage aggregation may or may not exist; **verify with a 2-invocation test**.

### 8.3. Observation / Micrometer

Spring AI and Spring Boot integrate observability via **Micrometer Observation**; you can attach:

- Per model request: latency and token/usage metrics when supported.
- Per tool callback: logical tool name, outcome, and duration.
- Per MCP Client request: method, connection, transport, and status.
- A parent span for the user request linking all model and tool spans.

**Never claim a specific metric name is built-in** without checking your dependencies and version. When adding custom metrics, use descriptive names with low-cardinality tags and avoid double-counting against built-in instrumentation.

### 8.4. Keep Missing Values Missing

Consider a streamed response cut off by a network drop:

~~~json
{
  "modelInvocationId": "turn-3",
  "usageReported": false,
  "providerInputTokens": null,
  "providerOutputTokens": null,
  "estimatedToolDefinitionTokens": 1180,
  "status": "STREAM_INTERRUPTED"
}
~~~

Never record `providerInputTokens=0` and treat cost as zero when usage was not returned. You may keep a separate estimate for budgeting, while clearly separating **reported**, **estimated**, and **unknown** in all reports.

### 8.5. Avoid Hardcoding Unverified Config Properties

Never assume properties like `spring.ai.mcp.client.track-tokens=true` exist automatically. Similarly, invented properties like `spring.ai.mcp.client.metrics.token-cost` have zero effect unless implemented and bound. The right place to measure tool definition tokens is usually the **application adapter or model gateway**, not merely the MCP transport.

## 9. Attribution: How Many Tokens Come from the Catalog?

Providers usually report **total input usage**, while teams want to know “how much would we save without those 50 tools?” Two complementary approaches help:

1. **Representation-based estimation:** tokenize tool definitions as in section 7. Measures size per tool, connection, and schema.
2. **Delta experiments:** hold everything else constant, vary the tool definition set, and measure **the difference in actual provider usage**.

### 9.1. Effects Are Not Strictly Additive

It is not always true that:

~~~text
providerInputTokens(full)
  - providerInputTokens(filtered)
  = tokenizerCount(removedTools)
~~~

Reasons include provider-native wrappers, tool ordering, cache hits/misses, dynamic request construction, tokenization boundaries, and diverging conversation histories. If the model picks a **different tool**, subsequent tool results and turns change too, so the end-to-end user-request delta also captures **downstream consequences of tool choice**.

### 9.2. Two Types of Measurements

**Controlled request-shape measurement:** vary only the definitions while fixing messages and call shape. Measures metadata overhead cleanly.

**End-to-end workload measurement:** let the model pick tools freely on real scenarios and measure accuracy, retries, latency, turn counts, and cost. Guides product decisions on whether to filter the catalog.

Both metrics are valuable and **neither replaces the other**. A tiny catalog may save tokens on turn 1 yet cause the model to pick wrong tools, loop extra turns, and **increase total cost**.

### 9.3. Per-Tool Attribution

A tool with a 2,000-character description, 20 nested properties, and long enums can be a “heavy hitter.” Build a table:

| Logical Tool Key | Definition Bytes | Estimated Tokens | Exposures | Actual Invocation Rate |
| --- | ---: | ---: | ---: | ---: |
| `orders:get_order_status` | 620 | 140 | 10,000 | 31% |
| `billing:approve_refund` | 2,900 | 690 | 10,000 | 0.4% |
| `catalog:search_products` | 890 | 205 | 10,000 | 22% |

Figures are **synthetic**. If `billing:approve_refund` is exposed on every user turn yet invoked 0.4% of the time, it is a strong candidate for **workflow/permission filtering**—provided authorized financial flows stay intact.

## 10. Schema Size, Tool Names, and Descriptions

A typical tool definition contains:

~~~json
{
  "name": "get_order_status",
  "description": "Reads the status of an order that the current user is permitted to view.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Order ID to look up."
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
~~~

`inputSchema` above is **simplified MCP metadata**; provider-native serialization may rename keys, add wrappers, or drop unsupported fields. Token drivers include long tool names, verbose descriptions, property descriptions, deeply nested schemas, long enums, and inline examples.

### 10.1. Optimizing Without Losing Semantics

Do:

- Use specific, unambiguous names distinguishable across a multi-server catalog.
- Keep descriptions **concise while stating purpose, bounds, and side effects**.
- Eliminate repetitive boilerplate across property descriptions.
- Keep lengthy API references out of tool descriptions; use MCP resources or app docs when needed.
- Keep schemas lean without extraneous properties.
- Group variants sharing a contract when it reduces complexity without creating an ambiguous “mega-tool.”

Do not:

- Strip `required` fields or type constraints just to shave off a few tokens.
- Collapse every tool into one generic `execute(action, payload)`, which hurts model accuracy and widens the security surface.
- Delete side-effect/confirmation warnings, risking accidental sensitive actions.
- Write overly terse descriptions like “Search” or “Do action,” increasing selection ambiguity.

### 10.2. Trade-Off: “Fewer Tokens vs. More Selection Errors”

| Approach | Definition Tokens | Risk |
| --- | --- | --- |
| Very long descriptions | Higher | Cost/latency overhead, context dilution |
| Very short descriptions | Lower | Wrong tool choices, invalid arguments |
| One tool per micro-operation | Higher definition count | Overly wide decision space |
| One generic execution tool | Potentially lower | Ambiguity, abuse, coarse authorization |
| Domain-specific grouped tools | Moderate | Needs thoughtful grouping/routing |
| Relevance-based filtering | Fewer model-visible tools | False negatives if router drops needed tool |

Evaluate **end-to-end accuracy**, not token count alone.

## 11. How Does a Large Catalog Affect Tool-Selection Quality?

Catalog growth can affect behavior in multiple ways:

- **Ambiguity:** many tools with similar names and overlapping descriptions.
- **Wrong-tool rate:** model picks a tool misaligned with user intent.
- **Argument validity:** missing required fields or schema mismatches.
- **Over-calling:** unnecessary or repeated tool calls.
- **Reasoning/selection latency:** provider takes longer processing many definitions.
- **Input truncation / budget pressure:** catalog crowds out conversation history and context.
- **Discoverability:** rare yet essential tools get buried in a huge list.
- **Security exposure:** side-effecting tools exposed more broadly than necessary.

**Never assume “a large catalog always degrades tool selection”**: impact depends on the model, naming, schemas, workflow, and prompts. Measure selection accuracy on a labeled dataset.

### 11.1. Quality Metric Suite

| Metric | Definition |
| --- | --- |
| `toolSelectionTop1Accuracy` | Share of turns where the first tool matches the label |
| `taskCompletionSuccess` | Share of requests reaching the right business outcome |
| `invalidArgumentsRate` | Tool calls violating required/type/schema rules |
| `unnecessaryToolCallRate` | Tool calls made when unnecessary |
| `toolCallCountPerUserRequest` | Actual calls per user request |
| `modelInvocationCountPerRequest` | Model turns per user request |
| `permissionDenialRate` | Tool calls rejected by server for scope/tenant |
| `timeToFinalAnswer` | End-to-end answer latency |
| `costPerSuccessfulTask` | Total model cost per successful task |

**Cost per successful task** usually matters more than cost per invocation. Cutting tokens 20% while increasing failed turns 30% hurts product efficiency.

### 11.2. Avoid Conflicting Optimization Goals

Do not optimize blindly for minimal tool calls: questions requiring live data **must** call an MCP resource/tool. Optimizing for “fewer calls” must never incentivize the model to **guess** order status or balances to save money.

## 12. A/B Benchmark with 5, 20, and 60 Tools

Design **three configurations**:

~~~text
A: relevant-small
  5 tools selected by workflow

B: domain-medium
  20 tools across the relevant business domain

C: all-approved
  60 tools across the entire approved catalog
~~~

**The counts 5/20/60 are experimental choices**, not fixed limits of MCP or Spring AI.

### 12.1. Labeled Workload

Prepare a sample evaluation set, e.g.:

| Case | Request | Required Tool | Condition |
| --- | --- | --- | --- |
| W01 | “Where is order ORD-A-17?” | `get_order_status` | Actor permitted to view |
| W02 | “What is the return policy for shirts?” | `read_return_policy` | Permitted resource/policy |
| W03 | “Find phones under price X” | `search_products` | Filter criteria present |
| W04 | “Create a return request for ORD-A-17” | `create_return_request` | Requires confirmation |
| W05 | “Where is last month's invoice?” | `list_invoices` | Correct actor/tenant |
| W06 | “What can I do in this system?” | Possibly no tool needed | Avoid unnecessary tool calls |

Feed configurations A/B/C **the exact same prompt set, model version, policies, and backend fixtures**. If configuration A omits the tool needed for W05, it cannot succeed normally; tests must separate **router retrieval misses** from **model selection errors**.

### 12.2. Controlling Confounding Variables

1. Pin the model ID/version and configurable inference parameters (temperature/seed if supported).
2. Fix system instructions and user messages; never alter templates across variants.
3. Keep identical tool schemas/handlers for shared tools.
4. Fix backend data, permissions, tenant context, and response formatting.
5. Randomize variant execution order to avoid time-of-day or provider-load bias.
6. Record prompt cache hits/misses and warm vs. cold requests separately.
7. Keep logging/observability overhead equivalent across variants.
8. Run multiple trials per case because models are non-deterministic.
9. Separate server timeouts/retries from model latency.
10. Check statistical significance rather than drawing conclusions from a handful of requests.

Never compare 5 tools vs. 60 tools with a single prompt and a stopwatch: network jitter or provider queueing easily swamps catalog differences.

### 12.3. Benchmark Report Table

| Metric | A: 5 | B: 20 | C: 60 |
| --- | ---: | ---: | ---: |
| Median estimated definition tokens | Measure | Measure | Measure |
| Median provider input tokens | Measure | Measure | Measure |
| Cached input token ratio | Measure | Measure | Measure |
| Median model latency | Measure | Measure | Measure |
| p95 end-to-end latency | Measure | Measure | Measure |
| Tool selection accuracy | Measure | Measure | Measure |
| Task completion success | Measure | Measure | Measure |
| Avg tool calls/user request | Measure | Measure | Measure |
| Cost/successful task | Measure | Measure | Measure |

**Never fill an experiment table with fake numbers to make it look benchmarked.** A new system without measurements should report `N/A` and note missing data.

## 13. Selecting the Right Tool Subset by Context

The goal of a selection layer is supplying **the right useful tools**, not forcing every turn down to 1–2 tools.

### 13.1. Grouping by Workflow/Task

Example:

~~~text
Workflow "order inquiry":
  get_order_status
  get_shipping_tracking
  read_return_policy
  create_return_request (only when workflow allows)

Workflow "product search":
  search_products
  get_product_details
  check_stock

Workflow "billing support":
  list_invoices
  get_invoice_status
  submit_billing_dispute
~~~

This is **application-level grouping**, not an automatic MCP feature. A single user request may span multiple groups; the router needs controlled expansion for multi-intent queries.

### 13.2. Selection Must Track Both Server and Original Tool Name

Two MCP Servers can both advertise `search`. One alias in `ChatClient` might be `catalog_search`, another `knowledge_search`. To attribute accurately:

~~~text
logical key = (trustedConnectionId, originalToolName)
model-visible alias = unique name known to model
~~~

Count tools after alias/collision resolution, not raw names from `tools/list`. If aliases shift continuously, catalog fingerprints and prompt caches thrash.

### 13.3. Dynamic Per-User/Tenant Filtering

Some tools belong only to authorized roles. Exposing only permitted tools cuts both token cost **and** metadata leakage, provided:

- Permissions come from an authenticated principal and policy.
- Never read `role=admin` from a prompt to decide exposure.
- The MCP Server still checks authorization **on every `tools/call`**.
- User-specific tool catalogs are never shared in a cross-tenant cache.
- If permissions are revoked between `tools/list` and `tools/call`, the server still denies execution.

**Client-side filtering is an optimization and defense-in-depth layer, never the final security boundary.**

### 13.4. Relevance Filtering Can Drop Required Tools

When using keyword matching or a “router model” to pick tool subsets, measure:

- `toolRecall@k`: did the required tool make the candidate set?
- `routerLatency` and `routerTokenCost`: routing itself costs time and tokens.
- False negatives: requests missing the needed tool.
- Fallback/expansion: can the system safely load an additional authorized group?

A dedicated router model can burn **more tokens than it saves** when the catalog is already small or requests are simple.

## 14. Progressive Discovery and Catalog Caching

Another pattern **avoids injecting the full catalog at the start of a conversation**:

1. Supply only a high-level vetted subset, or select a workflow group.
2. Once a verified need emerges, load/expose finer-grained tools.
3. Once the task completes, revert to an appropriate baseline set on subsequent turns.

This is **application orchestration design**, not an automatic MCP protocol feature letting models “pull any tool on demand.” If you expose a `discover_tools` meta-tool to the model, that tool **must enforce permissions, schemas, and output-size limits** so the model cannot enumerate secret/admin tools freely.

### 14.1. Caching `tools/list`

The MCP Client can reduce discovery overhead with a cache:

~~~text
cacheKey:
  trustedConnectionId
  serverIdentity/protocolVersion
  principal/tenant scope (if catalog depends on permissions)
  authorization/capability context

cacheValue:
  tool definitions snapshot
  fetchedAt
  fingerprint/version
~~~

This is a **suggested key model**, not a built-in Spring AI starter cache format. Caches need proper TTLs and invalidation. On receiving `notifications/tools/list_changed` from a capability-supporting server, the client should refresh `tools/list` per contract. Never assume the notification carries the full updated catalog.

### 14.2. Caching Does Not Automatically Reduce Model Tool Tokens

Caching `tools/list` cuts **MCP discovery traffic and latency**, yet if every model request still sends the same 60 tool definitions, **model input cost will not drop**. Reducing model tokens requires changing tool selection/representation or leveraging provider prompt caching.

### 14.3. Risks of Stale Caches

- Server changes a tool schema while client holds stale definitions → model generates invalid arguments.
- Tool permission is revoked while cache still advertises it → model proposes it, server must reject it.
- Client reuses tenant A's metadata for tenant B → catalog metadata leaks.
- Catalog churns continuously → prompt prefix destabilizes, lowering cache hit rates.

Track **cache hit rate, staleness, and contract mismatches** alongside token savings.

## 15. Cost of Tool Results and Conversation History

The tool catalog is only **one slice** of context. A `search_products` tool might return 100 items with long descriptions; once fed back to the model, tool outputs can outweigh all tool definitions combined.

### 15.1. Measuring Response Budgets

~~~text
Tool "search_products":
  requested limit = 10
  returned items = 10
  response serialized bytes = 6,400
  sanitized text bytes = 4,800
  estimated model-input tokens = measure with tokenizer
~~~

Numbers are illustrative. Optimizations include:

- Pagination/limits on list and search results.
- Returning only needed fields instead of full database entities.
- Using compact, consistent structured output.
- Summarizing via a **trusted step** when permitted, avoiding fabricated facts.
- Excluding unnecessary secrets and PII from context.
- Bounding `resources/read` and `prompts/get` sizes similarly before passing to the model.

### 15.2. Token Savings Often Come from Tool Outputs

If 5 tools have lean schemas yet each call returns 50 KB, trimming tool definitions is not your biggest lever. Measure:

\[
\text{EstimatedModelInput} \approx
\text{Instructions}+\text{History}+
\text{ToolDefinitions}+\text{ToolResults}+\text{OtherContext}
\]

This is an **explanatory decomposition**, not a provider billing formula or strictly additive sum where wrappers and caching apply. Always reconcile totals against provider-reported usage.

### 15.3. Model–Tool Round-Trips Are a Major Variable

Trimming 800 tokens from tool definitions while triggering an extra model round-trip costing 3,000 input + 300 output tokens **increases total cost**. Track **model invocation counts** and **tool-call loops**, not just turn-1 catalog size.

## 16. Performance Optimization Is More Than Cutting Tokens

Components of end-to-end latency:

~~~text
Total request time
  = app admission/queue
  + MCP discovery (if uncached)
  + model request 1 latency
  + selected MCP tool(s) latency
  + model request 2...n latency
  + response serialization/network
~~~

In practice, steps can run **in parallel**, so simple addition is an idealized linear model; tracing should record spans and critical paths instead of blindly adding every duration.

### 16.1. Latency Metrics to Separate

| Metric | Meaning |
| --- | --- |
| `mcpToolsListLatency` | Discovery speed |
| `modelRequestLatency` | Per-invocation model duration |
| `timeToFirstToken` (TTFT) | Time to first streamed token when streaming |
| `toolSelectionTime` | Time from model request until tool call is emitted/detected |
| `mcpToolCallLatency` | Time spent calling MCP Server/handler |
| `timeToFinalAnswer` | Time to deliver complete user answer |
| `catalogSerializationTime` | Time converting callbacks/schemas into model definitions |
| `cacheHitRatio` | Catalog/provider cache reuse rate |

A large catalog can add prompt-preparation and transfer overhead, yet model latency also hinges on provider queueing, caching, output length, model capacity, and tool server responsiveness. **Never blame every p95 latency shift on catalog size** without isolating variables.

### 16.2. Streaming and Complete Results

When `ChatClient` uses streaming:

- TTFT is not total generation latency.
- Usage may arrive only on the final chunk or be absent on some responses.
- Tool calls may arrive as streamed events/chunks depending on the model API.
- If a stream drops early, exact usage may be missing; record unknown instead of `0`.

### 16.3. Concurrency and Throughput

As throughput climbs, thread pools, connection pools, and bulkheads on the MCP Server can dominate latency far more than catalog size. Benchmarks must fix or report **concurrency level**, backend saturation, and rate-limit status.

## 17. CI Plan for Guarding Catalog Changes

Goal: catch PRs that accidentally double tool descriptions, bloat schemas, or spike registered callbacks.

### 17.1. Contract-Size Snapshot

Generate a synthetic snapshot:

~~~json
{
  "catalogVersion": "test-v1",
  "connectionId": "orders",
  "tools": [
    {
      "name": "get_order_status",
      "serializedDefinitionBytes": 620,
      "estimatedTokens": 140
    },
    {
      "name": "create_return_request",
      "serializedDefinitionBytes": 910,
      "estimatedTokens": 212
    }
  ],
  "totalEstimatedTokens": 352,
  "estimatorId": "example-estimator-v1"
}
~~~

These numbers are **synthetic fixtures**, not real tool measurements. Contract tests can check:

- Zero duplicate tool names.
- Valid JSON Schemas compatible with clients.
- `serializedDefinitionBytes`/`estimatedTokens` within reviewed budgets.
- Unexpected spikes vs. baseline flagged for explanation.
- Critical permission/side-effect descriptions remain intact.

### 17.2. Warning Budgets Instead of Blind Truncation

~~~text
Warning:
  tool catalog estimate increased > 15%

Hard failure:
  client-facing tool schema invalid
  duplicate model-visible aliases
  missing authorization/side-effect metadata required by policy
  serious regression in tool selection correctness
~~~

The 15% threshold is only an example. Intentional changes adding capabilities should pass review rather than hard-failing every PR that adds tools. Conversely, **never drop validation or required schema constraints just to hit a token target**.

### 17.3. Workload Regression Suite

Run a labeled request suite against a pinned model version and record:

- Correct tool selected.
- Valid arguments.
- Business accuracy and user-facing answer quality.
- Average model invocations and tool calls.
- Provider usage/cost (where test API access and policy permit).
- Definition estimates (always runnable offline via the estimator).
- p50/p95 latency when sample sizes suffice.

Keep live-provider usage tests separate from the **fast unit suite** due to network, cost, and non-determinism; run them on canary/nightly/staging schedules per policy.

## 18. Token and Catalog Observability Test Matrix

| ID | Scenario | Expected Behavior |
| --- | --- | --- |
| C01 | `tools/list` returns 70 entries, model receives 6 | Two-layer counts reported distinctly |
| C02 | Paginated tool catalog | All `nextCursor` pages counted |
| C03 | Two MCP Servers share a tool name | Key includes connection and original name |
| C04 | Very long tool description | Caught by estimator/size snapshot |
| C05 | Deeply nested JSON Schema | Tool count never confused with token size |
| C06 | Model request exposes zero tools | Definition token estimate = 0 |
| C07 | Model request uses 2 tool definitions | Counts the exact 2 final representations |
| C08 | One user request triggers 3 model invocations | Total usage sums all invocations |
| C09 | Provider response omits usage | Recorded as null/unknown, never 0 |
| C10 | Prompt caching hit | Cached usage/rate calculated per provider contract |
| C11 | Prompt caching miss | No assumed discount applied |
| C12 | Tool order or schema descriptions change | Detected by fingerprint/caching analysis |
| C13 | Unusually long tool result | Result bytes/tokens tracked separately |
| C14 | Tool call outputs JSON error | Not counted as success merely on HTTP 200 |
| C15 | Model picks wrong tool | Workload eval flags wrong-tool |
| C16 | Router filters out required tool | Recall/missing-tool regression caught |
| C17 | Router model consumes tokens | Router cost/latency included in totals |
| C18 | A/B across 5/20/60 tools | Same model/config/workload with repetitions |
| C19 | Multi-turn tool loop | Provider input usage never double-counted |
| C20 | Model stream cut mid-flight | Incomplete usage recorded; no fake success |
| C21 | Concurrency rises | Queue/network effects separated from catalog |
| C22 | MCP backend is slow | Tool latency recorded separately |
| C23 | Catalog changes after `tools/list_changed` | Client refreshes when capability supported |
| C24 | Tenant-A-only tool | Metadata never exposed to unauthorized B |
| C25 | Client filters catalog, raw `tools/call` sent | MCP Server still enforces authorization |
| C26 | Different aliases for same tool | Attribution links to logical tool key |
| C27 | Negative/zero/overflow token counter | Estimator fails safely and explicitly |
| C28 | Unicode and JSON escapes | Byte count vs. token estimate clearly separated |
| C29 | No-op schema PR inflates tokens | CI warning/regression triggered |
| C30 | Metric tags contain `userId`/`orderId` | Policy test rejects high-cardinality/PII tags |
| C31 | Cache shared across tenants | Test catches cross-tenant leak |
| C32 | Smaller catalog drops selection accuracy | Not approved solely on token savings |
| C33 | Provider pricing changes | Pricing versioned and time-scoped |
| C34 | Provider omits cached/reasoning details | Missing fields never fabricated |
| C35 | Tools return media/resources | Text tokenizer not blindly forced on binary payloads |
| C36 | Request spans multiple models/providers | Usage and pricing tracked per provider/model |
| C37 | Circuit breaker OPEN blocks tool call | Reports degraded outcome and cost, not task success |
| C38 | Timeout triggers retries | Aggregates all attempts/calls, not just first call |
| C39 | Required tool omitted from catalog | Coverage test fails explicitly |
| C40 | Trimmed descriptions drop side-effect warning | Security/contract test fails |

### 18.1. Layering Unit and Integration Tests

**Unit:** estimator, byte sizing, snapshots/fingerprints, selector rules, false-negative budgets, custom cost math.

**Contract:** MCP catalog parser/schema, model tool representation, alias uniqueness, `list_changed` refresh, tool result format.

**Integration:** Spring AI `ChatClient` + MCP Client + model stub/provider fixture verifying usage events and routing.

**Performance evaluation:** real provider workload or staging model across repeated trials measuring accuracy, cost, latency, and caching behavior.

**Security:** actor/tenant scoping, zero secrets in tool definitions/logs, MCP Server authorization intact, no unsafe fallbacks.

Pure Java tests cannot prove a provider tokenizes identically to your estimator; conversely, provider usage tests cannot prove per-tool attribution unless the SDK exposes per-tool breakdowns.

## 19. Hands-On Lab: Benchmarking 5, 20, and 60 Tools

**Problem:** A `support-assistant` app uses Spring AI MCP Client/`ChatClient` connected to three sample MCP Servers. Build a token and latency measurement pipeline, test three catalog variants, and propose cost reductions that preserve quality.

### Step 1. Create Catalog Fixtures

Build a **synthetic yet realistic** tool suite:

~~~text
Group A: orders (5 tools)
  get_order_status
  get_shipping_tracking
  read_return_policy
  create_return_request
  list_customer_orders

Group B: catalog (+15 tools)
  search_products, get_product_details, check_stock, ...

Group C: extended approved operations (+40 tools)
  support, billing, reports, compliance, ...
~~~

Keep **consistent names, descriptions, and schemas** across A/B/C. Never invent 60 meaningless aliases like `tool1`/`tool2`; benchmarking tool selection on meaningless metadata invalidates model evaluation.

### Step 2. Connect Test MCP Servers

- Choose one or more server fixtures over **STDIO or Streamable HTTP**.
- Run `initialize`, `tools/list`, and validate the catalog.
- Record discovered entry counts and `tools/list` byte sizes.
- Exercise pagination if present and verify caching/refresh behavior.
- Use synthetic data; never invoke side-effecting production APIs.

### Step 3. Instrument Model-Visible Tools

Before each model invocation, snapshot **the callbacks actually forwarded to the provider**. Record:

~~~text
traceId
modelInvocationId
strategy = small / medium / full
modelVisibleToolCount
serializedDefinitionBytes
estimatedToolDefinitionTokens
catalogFingerprint
estimatorId
~~~

Never log raw schemas if metadata contains restricted internal details; use hashes, counts, and aggregates.

### Step 4. Collect Real Usage When Supported by Model/Provider

At the model call boundary, record usage metadata:

~~~text
providerInputTokens
providerOutputTokens
cachedInputRead/WriteTokens (if present)
reasoning/outputDetailsTokens (if present)
modelRequestLatency
timeToFirstToken (if streaming)
usageReported / usageComplete
~~~

When running against a stub model, record **`N/A` provider usage** while still verifying instrumentation and estimator logic. **Never fabricate usage** from a stub model.

### Step 5. Evaluate the Workload

Include at least these request categories:

- Order status and shipment tracking.
- Product search and product details.
- Return/refund policy and confirmation-gated write actions.
- Billing/invoice lookup.
- Questions requiring no tools.
- Multi-step questions needing 2–3 distinct tools.

Label ground truth for required tools and expected business outcomes rather than checking only whether the model called any tool.

### Step 6. Run All Three Variants

~~~text
Variant A = 5 relevant tools
Variant B = 20 domain tools
Variant C = 60 approved tools

For each variant:
  same tasks, model/config, user/tenant, backend fixture
  repeat with randomized execution order
  record warm/cold cache separately
  measure all model invocations and MCP calls
  compute cost from actual provider billing categories
  evaluate selection and completion accuracy
~~~

If Variant A lacks the tool required for a case, mark it a **coverage limitation**; never silently drop that case from statistics to make A look better.

### Step 7. Diagnose the Drivers of Differences

Break down:

1. Tool definition token estimates and schema sizes.
2. Actual provider input/output usage.
3. Model invocation counts and tool call counts.
4. Tool result bytes/tokens.
5. Cached vs. uncached input ratio.
6. Model request latency and MCP latency.
7. Router overhead if a selection layer is used.
8. Task completion, wrong tool/argument errors, and side effects.

Only conclude “a smaller catalog is better” when it wins across **cost + quality + latency + access control**, not a single isolated metric.

### Step 8. Test One Controlled Optimization

Pick one change:

- Expose only 5–8 tools matching the detected workflow.
- Tighten repetitive descriptions.
- Separate `export_report` from routine lookup requests.
- Trim fields returned in `CallToolResult` to the model.
- Cache `tools/list` while preserving schema refresh checks.

Re-run the identical benchmark against your baseline and document trade-offs.

### Step 9. Report Findings

| Criterion | Evidence |
| --- | --- |
| Spring AI / MCP Java SDK / model versions | Pinned versions |
| MCP discovered vs. model-visible | Clear two-tier counts |
| Tool definition bytes/token estimate | Estimator ID and snapshots |
| Provider input/output/cached usage | Metadata source or explicit `N/A` |
| USD cost | Versioned/time-scoped pricing table |
| p50/p95 latency | Sample sizes and test environment |
| Tool selection accuracy | Ground-truth labeled workload |
| Task completion success | Verified business outcomes |
| Attempts and tool results | Multi-turn costs accounted for |
| Security/authorization | No cross-tenant or unauthorized tool metadata leaks |
| Optimization conclusion | Transparent savings and trade-offs |

**Completion criteria:** prove with hard numbers which catalog was actually sent to the model, what input/output usage the provider reported, how costs/estimates compare across variants, how tool selection and latency changed, and which optimization lowers **cost per successful task** without breaking permissions or contracts.

## 20. Common Measurement and Optimization Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| “There are 100 MCP tools, so the model must receive 100” | Counting `tools/list` instead of model-visible definitions | Instrument the actual model request |
| “`tools/list` cost 10,000 model tokens” | Confusing discovery bytes with model input | Separate discovery bytes from provider usage |
| Treating `chars/4` as exact | Ignoring tokenizers and provider wrappers | Use model-specific estimator + delta tests |
| Adding estimate onto provider input usage | Double-counting definition tokens | Use estimates for attribution, not summing |
| Wrong cost due to missing cache math | Flat rate applied to all tokens | Price per provider usage category |
| Missing usage logged as `0` | Stream cut off without metadata | Log null/unknown explicitly |
| Per-call cost drops, total bill rises | Model makes extra rounds/tools | Measure cost/user request and cost/successful task |
| TTFT improves, task takes longer | Tool server or result latency rose | Measure end-to-end critical path |
| 5 tools cost more tokens than 20 | 5 oversized schemas/descriptions | Measure bytes/tokens per definition |
| Metrics explode into huge series | `userId`/`orderId`/`traceId` as tags | Low-cardinality tags; IDs in logs/traces |
| Cache shared across tenants | Unscoped cache keys | Actor/tenant isolation and TTL |
| Stale schema used after `tools/list_changed` | Cache failed to refresh | Invalidate/reload per capability |
| Filter drops the needed tool | Router false negatives | Tool recall/coverage tests |
| Colliding tool names skew attribution | Attributed by tool name alone | Logical key: connection + original name |
| Stripping side-effect warnings to save tokens | Prioritizing cost over safety | Keep validation, confirmation, and policy |
| Assuming 1 model request = 1 user request | Tool loop adds extra model calls | Aggregate by trace/request |
| `isError:true` counted as success | Measuring only HTTP/model 200 | Record true business outcome |
| Concluding from a single benchmark run | Jitter, caching, model variance | Repeat, randomize, report uncertainty |
| “YAML metric config” has no effect | Unwired custom config | Verify with instrumentation/integration tests |
| Caching catalog speeds discovery, input unchanged | Still sending all tool definitions | Filter tools / use provider caching |

### 20.1. Quick Pre-Optimization Diagnostic Checklist

~~~text
1. How many tools does MCP discovery return?
2. How many are registered, and how many reach the model?
3. How long are actual tool schemas and descriptions?
4. Is provider input/output/cached usage complete?
5. How many model invocations and MCP calls occur per user request?
6. How large are tool results and conversation history?
7. Does cost/latency sit mainly at the provider or the MCP backend?
8. Does routing/filtering drop required tools?
9. Can we cut tokens while keeping accuracy, auth, and safety?
10. Did post-change benchmarks fix the workload and model version?
~~~

If steps 1–5 are still unclear, prioritize **better instrumentation** before trimming descriptions or altering catalogs.

## 21. Summary

- **MCP `tools/list` and model-facing tool definitions live at two different layers.** Only definitions actually passed to the model directly drive model invocation input usage.
- **Never use tool count as a proxy for token cost**; descriptions, JSON Schemas, nested properties, and provider-native wrappers cause huge variance.
- **Provider usage metadata** is the best source for total tokens/cost, while **tool definition token estimates** serve as an attribution tool needing calibration.
- A single user request can span **multiple model invocations**; never double-count estimates on top of input usage, and never miss intermediate tool-loop turns.
- **Cached, uncached, reasoning, and output categories** depend on your provider; record missing usage as unknown, never `0`.
- **Token cost, latency, and tool-selection quality** must be evaluated together. A smaller catalog can still perform worse if it induces wrong tool calls or extra loops.
- **Track discovered, registered, and model-visible tool counts separately**, alongside byte/token estimates, fingerprints, selector strategies, and latencies.
- **A/B benchmarks** must fix model/config/workload/backend and record cache effects, sample sizes, accuracy, and cost per successful task.
- **Filtering by workflow, permissions, and relevance** cuts costs, though client-side filtering never replaces server-side authorization.
- Caching `tools/list` trims discovery overhead, **without automatically reducing model input tokens** if the same definitions are still sent.
- Optimize descriptions and schemas **without stripping validation, permission boundaries, or side-effect warnings**.
- Measure **tool results, history, model turn counts, concurrency, and backend latency** before blaming the tool catalog for all cost and latency.
- Keep observability metrics low-cardinality, link traces with correlation IDs, redact sensitive data, and keep raw prompts, secrets, and tenant data out of tags/logs.
- The best optimization improves **cost per accurate, safe, and timely completed task**—not merely token count on a single turn.

**Version-specific references:** MCP Specification (Tools, Transports, Lifecycle) — https://modelcontextprotocol.io/specification; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; Spring AI Tool Calling — https://docs.spring.io/spring-ai/reference/api/tools.html; Spring AI Observability — https://docs.spring.io/spring-ai/reference/observability/index.html; Spring AI ChatClient — https://docs.spring.io/spring-ai/reference/api/chatclient.html; MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; Micrometer Observation — https://docs.micrometer.io/micrometer/reference/observation.html; OpenTelemetry semantic conventions — https://opentelemetry.io/docs/specs/semconv/; JUnit 5 — https://junit.org/junit5/docs/current/user-guide/. Every API example, usage field, and metric name must be verified against your running Spring AI, MCP Java SDK, model provider, and billing system.
