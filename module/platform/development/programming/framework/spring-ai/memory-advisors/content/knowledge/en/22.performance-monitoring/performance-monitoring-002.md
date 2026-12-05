# Measuring Token Counts, Message Counts, and Cost per Conversation

## 1. Problem: "How Much Has This Conversation Cost?"

A Spring AI learning assistant serves multiple users. One user asks six questions about `ChatMemory`, attaches a long document, and asks the agent to search knowledge via a Vector Store. Next, the system generates a conversation summary, calls two tools, and returns a final answer. The operations dashboard reports:

- 12 messages currently residing in memory.
- Model metadata showing 850 output tokens in the final response.
- Total system usage today of 1.8 million input tokens.
- Product UI displaying "conversation cost: 0.00 USD".

These four numbers can **coexist without contradicting each other**, yet they measure **four completely different quantities**. A `MessageWindowChatMemory` may have evicted older turns; the final response's metadata does not necessarily include every model call in a tool loop; system-wide token counts do not automatically group by conversation; and a value of 0 may mean **uncalculated**, not free.

This lesson belongs to the **Performance and Monitoring** chapter in the **SPRING_AI_MEMORY_ADVISORS** module. The module teaches context management with `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors, storing/retrieving messages, bounding windows, using Vector Stores for semantic memory, and protecting privacy, cost, and consistency. Here, the objective is to design measurements targeting the **right subject**, sufficient to know how many resources a conversation consumes and why.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **tokens of a single model invocation**, **tokens in active context**, **cumulative tokens per conversation**, and **tokens used for embeddings**.
2. Read `ChatResponseMetadata`/`Usage`, including input, output, total, and cache tokens, without misinterpreting 0 or `null`.
3. Count messages by **role**, **turn**, **current window**, and **Session event log**, without confusing message count with token count.
4. Attribute usage/cost to conversations, turns, and individual model invocations, including tool loops, retries, and summarizers.
5. Estimate costs using **versioned rate cards**, separating regular input, cached input, and output; handle missing usage gracefully.
6. Use Spring AI/Micrometer for system-wide measurement while keeping per-conversation statistics in an access-controlled store.
7. Design context budgets, alerts, tests, and reconciliation against provider billing data.

## 2. Define Measurement Units Before Building Dashboards

One user request **does not necessarily** correspond to one API call to the model. Spring AI can execute multiple model calls due to tool loops, retries, summarization steps, or retrieval via an embedding model.

```mermaid
flowchart TD
    U["One conversation: C-42"] --> T1["Turn 1: ask about ChatMemory"]
    U --> T2["Turn 2: ask with RAG/tools"]
    T1 --> M1["Chat Model call A"]
    T2 --> M2["Chat Model call B: request tool call"]
    T2 --> TOOL["Tool / Vector Store query"]
    TOOL --> M3["Chat Model call C: final answer"]
    T2 --> SM["Summarizer call D, if compacted"]
    TOOL --> EMB["Embedding API, if backend requires"]
    M1 --> LED[("Per-operation usage ledger")]
    M2 --> LED
    M3 --> LED
    SM --> LED
    EMB --> LED
    LED --> AG["Aggregate by conversation / tenant / month"]
```

### 2.1. Glossary of Terms

| Unit | Definition | Example | Do Not Equate With |
| --- | --- | --- | --- |
| `conversationId` or session ID | Key of a conversation | `conv-42` | Provider response ID |
| **Turn** | One user turn and its corresponding processing | User asks → 2 tool calls → assistant replies | One model call |
| **Model invocation** | One call to `ChatModel.call/stream` | Model call 1 to select a tool | One HTTP request from browser |
| **Input/prompt tokens** | Tokens recorded by provider on model input | 4,200 | Character count of user question |
| **Output/completion tokens** | Tokens recorded by provider on model output | 850 | Number of assistant messages |
| **Embedding tokens** | Tokens/text processed by an embedding model | 500 tokens of a document chunk | Chat Model input tokens |
| **Active messages** | Messages currently assembled into the prompt from memory/session | 8 recent messages | Total conversation history |
| **Stored messages** | Messages/events remaining in repository or transcript | 160 events | Number of documents returned by vector retrieval |
| **Vector hits** | Number of retrieved `Document`s | `topK=3`, returns 2 documents | 2 `ChatMemory` messages |
| **Price estimate** | Result of applying a rate card to usage | Illustrative `0.030 USD` | Verified invoice |

**Name metrics with clear scopes.** `conversation_input_tokens_total` should be the sum of **model invocations attributed to a conversation**, not the number of tokens currently sitting in `ChatMemory.get(id)`.

### 2.2. Distinguish Tokens Counted for **Control** vs. Tokens Used for **Billing**

Counting before sending a prompt usually uses a **token estimator/tokenizer**. It serves to:
- Predict whether the context window will be exceeded;
- Decide how many recent turns to retain;
- Trigger compaction or trim RAG results;
- Reserve headroom for output.

Tokens **actually reported** by the provider in the response are the appropriate data for usage attribution and cost estimation. The two numbers can differ due to role delimiters, templates, tool schemas, cached prefixes, multimodal content types, or the provider's tokenizer.

Never use "word count × 1.3" as exact billing data. If only an estimate is available, mark it clearly as `ESTIMATED`.

## 3. Reading Token Usage from Spring AI's `ChatResponse`

Spring AI 2.1 provides `ChatResponseMetadata` and the `Usage` interface:

- `ChatResponse.getMetadata().getId()`: response ID (if available).
- `getModel()`: actual model that handled the request according to the provider.
- `getUsage()`: resource usage data.
- `Usage.getPromptTokens()`: input/prompt tokens.
- `Usage.getCompletionTokens()`: output/completion tokens.
- `Usage.getTotalTokens()`: total input + output per contract.
- `getCacheReadInputTokens()` and `getCacheWriteInputTokens()`: cache details if supported by the provider.
- `getNativeUsage()`: raw native usage object, read per provider specifics.

### 3.1. Fetching Response Once and Reading Metadata

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
    .user("Explain why ChatMemoryRepository is needed.")
    .advisors(a -> a.param(
        org.springframework.ai.chat.memory.ChatMemory.CONVERSATION_ID,
        verifiedConversationId))
    .call()
    .chatResponse();

if (response != null) {
    ChatResponseMetadata metadata = response.getMetadata();
    Usage usage = metadata.getUsage();

    String reportedModel = metadata.getModel();
    String providerResponseId = metadata.getId();

    if (usage != null) {
        Integer input = usage.getPromptTokens();
        Integer output = usage.getCompletionTokens();
        Integer total = usage.getTotalTokens();
        Long cachedRead = usage.getCacheReadInputTokens();
        Long cachedWrite = usage.getCacheWriteInputTokens();

        // Send valid values to an authorized usage collector;
        // do not log prompts or personal info into metrics.
    }
}
```

`verifiedConversationId` must be a key authorized by the backend, never a string taken from the model. `ChatClient` and the Memory Advisor are assumed configured. **Call only one terminal method** such as `.chatResponse()` per execution: calling `.content()` afterward just to "read the text" can trigger another model execution.

If you need both advisor context and model usage in a single result, use:

```java
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.model.ChatResponse;

ChatClientResponse result = chatClient.prompt()
    .user("Summarize the lesson.")
    .advisors(a -> a.param(
        org.springframework.ai.chat.memory.ChatMemory.CONVERSATION_ID,
        verifiedConversationId))
    .call()
    .chatClientResponse();

ChatResponse modelResult = result.chatResponse();
if (modelResult != null) {
    var usage = modelResult.getMetadata().getUsage();
    // result.context() holds Advisor metadata for THIS TURN.
}
```

**`ChatClientResponse.context()` is not a complete billing report.** If a RAG Advisor places retrieved documents into the context, that is retrieval metadata, not billable token counts.

### 3.2. `EmptyUsage` and Missing Data

Some provider/model implementations do not return usage, or Spring AI represents missing usage via `EmptyUsage`. This class has getters returning **0**. Therefore:

```java
import org.springframework.ai.chat.metadata.EmptyUsage;
import org.springframework.ai.chat.metadata.Usage;

Usage usage = response.getMetadata().getUsage();

boolean hasReportedUsage =
    usage != null
    && !(usage instanceof EmptyUsage)
    && usage.getPromptTokens() != null
    && usage.getCompletionTokens() != null;
```

**Do not interpret `EmptyUsage` as "the request used 0 tokens".** Missing data must be marked `UNAVAILABLE` or `ESTIMATED` per policy—never fill 0 onto an invoice.

Likewise, do not use `getTotalTokens()` to add again on top of input and output; if all three numbers are displayed on a dashboard, clearly note total as a **derived metric**, not a third token category to sum.

### 3.3. Provider-Specific Token Types

Some providers distinguish:
- **Uncached input**;
- **Cached read input**;
- **Cache write input**;
- **Output**;
- **Reasoning/thinking output** or multimodal token categories by SKU.

`Usage.getNativeUsage()` may hold granular fields needed to explain an invoice. **Do not assume every provider groups tokens identically**, or that cached-read is always separate from prompt tokens. In many contracts, cached-read is **a subset of total input**, so adding it again double-counts tokens.

If the model does not expose the necessary breakdown, the ledger should keep `breakdown_status=UNKNOWN` and avoid claiming the cost is an exact dollar amount.

## 4. Counting Messages: Specify Where You Are Counting

### 4.1. Counting in `MessageWindowChatMemory`

`MessageWindowChatMemory` retains only a message window up to `maxMessages` (default **20**). When hitting the threshold, it evicts older messages on turn boundaries and preserves `SystemMessage` according to specific rules.

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

List<Message> active = chatMemory.get(verifiedConversationId);

long storedInWindow = active.size();

Map<MessageType, Long> byRole = active.stream()
    .collect(Collectors.groupingBy(
        Message::getMessageType,
        Collectors.counting()
    ));

long userMessages = byRole.getOrDefault(MessageType.USER, 0L);
long assistantMessages = byRole.getOrDefault(MessageType.ASSISTANT, 0L);
```

This is a **snapshot of messages remaining in the window at read time**, not the total turns since the conversation started, and not the number of tokens sent to the model.

`maxMessages(10)` is the maximum number of messages, **not 10 turns**. When tool calls occur or a turn contains multiple messages, one turn can consume more than two messages. In some legacy JDBC Chat Memory implementations, tool call/result messages are not fully preserved; do not use that repository's count as the tool event count for the entire conversation.

### 4.2. Counting in Session Memory 2.1

Spring AI 2.1 recommends **Session Memory**, with `SessionRepository` storing an append-only event log and `SessionService` constructing the active view. Two reads measure different things:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.session.SessionService;

// service has already verified verifiedSessionId belongs to the current principal.
List<Message> wholeHistory =
    sessionService.getMessages(verifiedSessionId);

List<Message> activeView =
    sessionService.getActiveMessages(verifiedSessionId);

int allMessageEventsInLog = wholeHistory.size();
int messagesUsedForActiveView = activeView.size();
```

`getMessages(...)` returns **messages** in the full log, including those hidden from the active view by compaction and recorded summary messages. `getActiveMessages(...)` returns messages in the active view. If you need to count **all event types** such as compaction boundaries and metadata events, read via the session **events** API rather than using `getMessages().size()` as the total event count.

After compaction, the full log may grow while the active view shrinks. This is expected behavior, not data loss.

### 4.3. Counting Turns, Messages, and Tool Calls Separately

| Proposed Metric | Unit | Appropriate Source |
| --- | --- | --- |
| `conversation_turns_committed` | Turn | Turn state/event log with stable ID |
| `conversation_user_messages_committed` | Message | Canonical transcript/session events |
| `conversation_assistant_messages_committed` | Message | Canonical transcript/session events |
| `conversation_tool_calls_committed` | Tool call | Assistant tool-call events, tool execution ledger |
| `conversation_tool_results_committed` | Tool result | Tool events/response message |
| `conversation_window_messages_current` | Message | `chatMemory.get(id)` |
| `conversation_active_messages_current` | Message | `sessionService.getActiveMessages(id)` |
| `conversation_all_messages_stored` | Message | Event log or transcript with clear retention |
| `conversation_vector_documents_indexed` | Document | Projection receipts/native vector store |
| `conversation_vector_hits_returned` | Document | Results of an authorized similarity query |

Do not conflate **document count** with **message count**: a document may represent a single message, a summary of multiple messages, or a chunk of a RAG document. Also do not conflate `ChatResponse.getResults().size()` (number of generations) with conversation message count.

### 4.4. Why Counting Messages Cannot Predict Tokens

Two conversations may both have 10 messages, yet one has 20-token messages while the other includes a 20,000-token tool result. Even within a single message, source code, JSON tool arguments, multilingual text, or media tokenize very differently.

Message counting measures the **structural length** of a conversation; token counting is closer to **model/context cost**. Both metrics should be observed side by side.

## 5. Calculating Tokens per Conversation: Summing Across Model Invocations

Suppose a turn involves tool calling:

```text
Turn-19, conversation C-42
  Model call A: input 1,000, output 150 (tool request)
  Tool search: Vector Store query
  Model call B: input 1,900, output 550 (final answer)
  ChatClient call ends
```

The total **chat model usage for the turn** in this example is:

\[
I_{\mathrm{turn}} = 1.000 + 1.900 = 2.900
\]

\[
O_{\mathrm{turn}} = 150 + 550 = 700
\]

\[
T_{\mathrm{turn}} = 2.900 + 700 = 3.600
\]

If you only read usage from the final `ChatResponse`, you risk **missing model call A**, unless the specific integration explicitly contracts to aggregate usage. Do not assume from the name `chatResponse()` that all model calls inside a tool loop were summed into the final metadata.

### 5.1. Recording by Individual Invocation

Each model call should generate a backend-issued `operationId`, along with:

- verified `tenantId`, `conversationId`, `turnId`, and `operationId`;
- `provider`, `requestedModel`, `reportedModel`, and `modelVersion` if available;
- `callKind`: `CHAT`, `TOOL_ROUND`, `SUMMARIZER`, `EMBEDDING`;
- `inputTokens`, `outputTokens`, cache breakdown, and `usageStatus`;
- `providerResponseId` (if available) and request timestamp;
- `requestStatus`: `COMPLETED`, `FAILED`, `CANCELLED`, `UNKNOWN`;
- `priceVersion`/estimated cost and reconciliation status.

**`providerResponseId` does not replace `conversationId`.** One conversation can have many provider response IDs and many requests without a response ID (timeouts before reply, dropped streams).

### 5.2. Should Summarization and Embeddings Be Included?

Yes, if the goal is **total conversation cost**:
- Whenever `ChatModelSummarizer` uses a model to generate a summary, it consumes resources; Spring AI may invoke the summarizer directly via `ChatModel`, bypassing a custom `ChatClient` Advisor that logs usage at turn end.
- `EmbeddingModel` may be used to embed memories or query a Vector Store. If the provider charges for embeddings, record them under a **separate operation kind**.
- Vector Stores can incur query fees, storage capacity, and network I/O that are **not represented as ChatModel tokens**.
- External tools can have their own costs (search APIs, databases, OCR, document processing…).

You must decide the reporting scope:
1. `chat_model_cost` for Chat Model fees only.
2. `embedding_cost` for embedding fees only.
3. `tool_and_store_cost` for other measurable costs.
4. `conversation_allocated_cost` as the total under **published allocation rules**, not arbitrary addition.

### 5.3. Retries, Timeouts, and Billing

If a client retries the same question after a timeout, **two provider executions** may occur even though only one assistant message is written to the transcript. Conversely, errors occurring before the request leaves the application may incur zero model fees.

Therefore:
- **Message ledger** counts committed logical messages.
- **Model usage ledger** records invocations that may have consumed tokens, including failed or unknown-outcome attempts.
- **Billing reconciliation** reconciles against the provider's invoice/usage report.

Do not delete a usage record simply because the final turn was marked `FAILED`. Do not double-count the same provider operation when replaying events/telemetry; use stable IDs and deduplication.

## 6. Streaming: Do Not Blindly Sum Tokens from Every Chunk

`ChatClient.prompt().stream().chatResponse()` returns a `Flux<ChatResponse>`:

```java
import org.springframework.ai.chat.model.ChatResponse;
import reactor.core.publisher.Flux;

Flux<ChatResponse> responses = chatClient.prompt()
    .user("Explain Spring AI Memory in detail.")
    .advisors(a -> a.param(
        org.springframework.ai.chat.memory.ChatMemory.CONVERSATION_ID,
        verifiedConversationId))
    .stream()
    .chatResponse();
```

In many integrations:
- Early chunks contain content without total usage;
- The final chunk may contain usage or aggregated metadata;
- Some providers emit usage as a cumulative figure rather than a delta;
- Multiple model rounds and tool calls can occur;
- The client may cancel before the terminal signal.

**Do not use**:

```java
// ANTI-PATTERN: if chunk usage is cumulative,
// this sum double-counts tokens.
responses
    .map(chunk -> chunk.getMetadata().getUsage().getTotalTokens())
    .reduce(0, Integer::sum);
```

### 6.1. Recording Streaming Usage Properly

A design needs to:
1. Assign **one** model operation ID per actual invocation.
2. Aggregate chunks/metadata according to the **provider + Spring AI version** contract.
3. Determine whether usage is **per-chunk delta**, **cumulative snapshot**, or **final-only**.
4. Write **one authoritative usage record** only when reliable final usage is received.
5. On `onError`/`cancel`, mark `USAGE_UNAVAILABLE` or `USAGE_PARTIAL` if no final counts arrived; leave open the possibility that the provider billed for partial work.
6. Reconcile requests against provider usage/billing exports later if strict financial accuracy is required.

Spring AI provides message/response aggregators on the streaming path, but **never assume every provider chunk returns usage under the same convention**. Without a clear contract, prefer model-level Observation metrics and final provider data over summing arbitrary numbers appearing across chunks.

### 6.2. Warning About Double Subscription

A `Flux` is typically a cold publisher. If you both call `subscribe(...)` to log usage and return the same `Flux` to an SSE UI, you may execute the model **twice** and incur double charges.

Design a **single subscription pipeline** or a share/replay mechanism with a clear lifecycle, and test with a fake model. `doFinally(CANCEL)` is not `onComplete`; a `take(3)` downstream can emit completion downstream even while upstream is cancelled.

## 7. Cost Formula: Input, Output, and Cached Input

Cost must be tied to:
- Exact **provider** and model/SKU;
- **Effective date or timestamp** of the rate card;
- **Unit** (USD per 1 million tokens, USD per 1,000 tokens, per request…);
- **Token type** (regular input, cached input, output, cache write, reasoning…);
- **Contract terms/discounts** of the organization;
- **Currency** and rounding rules.

Do not hard-code a "latest" price copied from documentation. Prices change by model and over time; the rate card in the next example is **hypothetical to teach the calculation, not an actual vendor price**.

### 7.1. Example Splitting Input Tokens with Cache

Given **one hypothetical model invocation**:

| Quantity | Value |
| --- | ---: |
| Total input tokens (`I`) | 10,000 |
| Cached-read input tokens (`C`) | 4,000 |
| Uncached input (`I - C`) | 6,000 |
| Output tokens (`O`) | 2,000 |
| Regular input price | 2.00 USD/1 million |
| Cached-read input price | 0.50 USD/1 million |
| Output price | 8.00 USD/1 million |

If the provider specifies that cached-read is a **subset** of input tokens, estimated cost is:

\[
\mathrm{Cost} =
\frac{(I-C)p_{\mathrm{input}} + Cp_{\mathrm{cached}} +
Op_{\mathrm{output}}}{1.000.000}
\]

\[
= \frac{6.000 \times 2{,}00 +
4.000 \times 0{,}50 +
2.000 \times 8{,}00}{1.000.000}
= 0{,}030\ \mathrm{USD}
\]

If you charge **10,000 regular input** and then add **4,000 cached input**, you double-count 4,000 tokens. If the provider charges a **cache write fee** or treats cache write as a separate token tier, apply the provider's exact formula instead of forcing this three-tier model.

### 7.2. Versioned Rate Cards

Example application-managed metadata:

```json
{
  "priceVersion": "illustration-2026-11",
  "provider": "example-provider",
  "modelSku": "example-chat-model",
  "currency": "USD",
  "unit": "PER_MILLION_TOKENS",
  "inputUsdPerMillion": "2.00",
  "cachedReadUsdPerMillion": "0.50",
  "outputUsdPerMillion": "8.00",
  "effectiveFrom": "2026-11-01T00:00:00Z",
  "source": "EXAMPLE_ONLY_NOT_A_REAL_PRICE"
}
```

When reporting on last month, use the **rate card effective when the usage occurred**, not newly updated prices applied retroactively to history. If your contract includes volume tiers, committed-use discounts, regional routing, taxes, or FX, use an appropriate billing module rather than simple multiplication.

### 7.3. Do Not Force Missing Data to Zero

If a provider omits cached-read tokens—e.g., `I=10,000` and `O=2,000` with `C=null`—you can:
- Compute a **provisional estimate at the regular input rate** and tag `CACHE_BREAKDOWN_UNKNOWN`;
- Or leave cost in `PENDING_RECONCILIATION` until usage breakdown arrives;
- Never mark it `FINAL_BILLED`.

If the entire `Usage` is `EmptyUsage`, there is no basis for token-based billing. You may store `estimatedTokens` from a tokenizer flagged `ESTIMATED`, keeping it strictly separate from provider-reported usage.

## 8. Java: Cost Estimator Using `BigDecimal` and Estimation Status

Use `BigDecimal` because tiny per-request amounts suffer from floating-point inaccuracy; round only at the appropriate reporting precision rather than rounding each request to `0.00`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

record UsageSample(
    long inputTokens,
    long outputTokens,
    Long cachedReadInputTokens
) {}

record RateCard(
    String priceVersion,
    BigDecimal regularInputUsdPerMillion,
    BigDecimal cachedInputUsdPerMillion,
    BigDecimal outputUsdPerMillion
) {}

record CostEstimate(
    BigDecimal usd,
    String status,
    String priceVersion
) {}

public final class ConversationCostEstimator {
    private static final BigDecimal MILLION =
        BigDecimal.valueOf(1_000_000L);

    private ConversationCostEstimator() {}

    public static CostEstimate estimate(
            UsageSample usage, RateCard rate) {

        if (usage.inputTokens() < 0 || usage.outputTokens() < 0) {
            throw new IllegalArgumentException("Negative token count");
        }

        boolean cacheKnown = usage.cachedReadInputTokens() != null;
        long cachedRead = cacheKnown
            ? usage.cachedReadInputTokens()
            : 0L;

        if (cachedRead < 0 || cachedRead > usage.inputTokens()) {
            throw new IllegalArgumentException(
                "Cached input tokens outside input total");
        }

        long ordinaryInput = usage.inputTokens() - cachedRead;

        BigDecimal inputCost =
            tokensCost(ordinaryInput,
                rate.regularInputUsdPerMillion());

        BigDecimal cacheCost =
            tokensCost(cachedRead,
                rate.cachedInputUsdPerMillion());

        BigDecimal outputCost =
            tokensCost(usage.outputTokens(),
                rate.outputUsdPerMillion());

        // Excludes cache-write/other fees: if the provider charges them,
        // extend RateCard + UsageSample per the actual contract.
        String status = cacheKnown
            ? "ESTIMATED_CACHE_BREAKDOWN_AVAILABLE"
            : "ESTIMATED_CACHE_BREAKDOWN_UNKNOWN";

        return new CostEstimate(
            inputCost.add(cacheCost).add(outputCost),
            status,
            rate.priceVersion());
    }

    private static BigDecimal tokensCost(
            long tokens, BigDecimal usdPerMillion) {
        if (usdPerMillion.signum() < 0) {
            throw new IllegalArgumentException("Negative price");
        }
        return BigDecimal.valueOf(tokens)
            .multiply(usdPerMillion)
            .divide(MILLION, 10, RoundingMode.HALF_UP);
    }
}
```

Example call:

```java
RateCard demo = new RateCard(
    "illustration-2026-11",
    new BigDecimal("2.00"),
    new BigDecimal("0.50"),
    new BigDecimal("8.00")
);

UsageSample usage = new UsageSample(10_000, 2_000, 4_000L);
CostEstimate cost =
    ConversationCostEstimator.estimate(usage, demo);

// cost.usd() = 0.0300000000 USD
// cost.status() = ESTIMATED_CACHE_BREAKDOWN_AVAILABLE
```

**Algorithm scope:** accurate only for a **three-tier rate card** where cached read is a subset of input. In production, account for cache writes, reasoning/audio/image tokens, rate tiers, and provider taxes. Every result returned here remains `ESTIMATED`, not an official invoice.

### 8.1. Safely Extracting `UsageSample`

```java
import java.util.Optional;

import org.springframework.ai.chat.metadata.EmptyUsage;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;

public final class UsageSamples {
    private UsageSamples() {}

    public static Optional<UsageSample> reported(ChatResponse response) {
        if (response == null) return Optional.empty();

        Usage usage = response.getMetadata().getUsage();

        if (usage == null || usage instanceof EmptyUsage) {
            return Optional.empty();
        }

        Integer in = usage.getPromptTokens();
        Integer out = usage.getCompletionTokens();

        if (in == null || out == null || in < 0 || out < 0) {
            return Optional.empty();
        }

        return Optional.of(new UsageSample(
            in.longValue(),
            out.longValue(),
            usage.getCacheReadInputTokens()
        ));
    }
}
```

When `Optional.empty()` is returned, record `USAGE_UNAVAILABLE` in the ledger; never fabricate `UsageSample(0, 0, 0)` to create the illusion of a free request.

**When a provider supplies both total and breakdown:** store raw values safely for sanity checks, rather than overwriting the provider's reported total with your sum if the usage contract includes special token categories. You may add `input + output == total` validation **only when the provider/version guarantees** that invariant.

## 9. Designing an Authorized, Idempotent Usage Ledger

Using only Prometheus Counters for system-wide usage does not give you a **per-conversation cost ledger**. Metrics can reset, aggregate by model/provider, and lack the granularity to reconcile individual calls.

An application schema can store usage **per model operation**, then aggregate by conversation. This schema is **a proposal, not a table auto-created by Spring AI**.

```sql
CREATE TABLE ai_model_usage (
    operation_id VARCHAR(160) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    conversation_id VARCHAR(128) NOT NULL,
    turn_id VARCHAR(160) NOT NULL,

    operation_kind VARCHAR(32) NOT NULL,
    provider_name VARCHAR(80) NOT NULL,
    requested_model VARCHAR(120),
    response_model VARCHAR(120),
    provider_response_id VARCHAR(200),

    input_tokens BIGINT,
    output_tokens BIGINT,
    cache_read_input_tokens BIGINT,
    cache_write_input_tokens BIGINT,

    usage_status VARCHAR(32) NOT NULL,
    call_status VARCHAR(24) NOT NULL,
    estimated_cost_usd NUMERIC(20, 10),
    price_version VARCHAR(100),
    currency VARCHAR(8) NOT NULL DEFAULT 'USD',

    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    CONSTRAINT ai_usage_nonnegative CHECK (
        (input_tokens IS NULL OR input_tokens >= 0)
        AND (output_tokens IS NULL OR output_tokens >= 0)
        AND (cache_read_input_tokens IS NULL
             OR cache_read_input_tokens >= 0)
    )
);

CREATE INDEX idx_ai_usage_conversation
    ON ai_model_usage
       (tenant_id, conversation_id, started_at);

CREATE INDEX idx_ai_usage_period
    ON ai_model_usage (tenant_id, started_at);
```

### 9.1. Meaning of Status Fields

| Field | Example Values | Interpretation |
| --- | --- | --- |
| `call_status` | `COMPLETED` | Model result received |
| `call_status` | `TIMEOUT/FAILED/CANCELLED` | Must assess whether charges occurred despite no reply |
| `usage_status` | `REPORTED` | Usage numbers reported by provider/integration |
| `usage_status` | `ESTIMATED` | Based on tokenizer or extrapolated data |
| `usage_status` | `UNAVAILABLE` | Cannot reliably calculate tokens yet |
| `price_version` | `vendor-a-2026-11` | Rate card applied during estimation |
| `operation_kind` | `CHAT/EMBEDDING/SUMMARIZER` | Workload type, potentially distinct rate cards |

An `operationId` must remain stable across **one logical model invocation**. If a worker receives the same telemetry event twice, upsert by operation ID rather than adding again. If **two actual retries are sent to the provider**, those are **two invocations** and may incur two charges; do not reuse the same operation ID and erase real cost.

### 9.2. Aggregating per Conversation with SQL

```sql
SELECT
    tenant_id,
    conversation_id,
    COUNT(*) AS model_operations_seen,
    COUNT(*) FILTER (
        WHERE usage_status = 'REPORTED'
    ) AS operations_with_reported_usage,
    COUNT(*) FILTER (
        WHERE usage_status = 'UNAVAILABLE'
    ) AS operations_missing_usage,
    SUM(input_tokens) FILTER (
        WHERE usage_status = 'REPORTED'
    ) AS reported_input_tokens,
    SUM(output_tokens) FILTER (
        WHERE usage_status = 'REPORTED'
    ) AS reported_output_tokens,
    SUM(estimated_cost_usd) AS estimated_cost_usd
FROM ai_model_usage
WHERE tenant_id = :verified_tenant_id
  AND conversation_id = :verified_conversation_id
GROUP BY tenant_id, conversation_id;
```

This is a **PostgreSQL** example (`FILTER` syntax and application-layer named parameters). Do not use `SUM` aggregates as proof of complete billing when `usage_status=UNAVAILABLE` rows exist. Also display **coverage**: the ratio of invocations with reported usage and unreconciled spend.

### 9.3. Avoiding Double Counting When Model/Advisors Emit Metrics

If Spring AI already emits token metrics from `ChatModel`, you can:
- Use **Micrometer** for **system-wide** monitoring;
- Use the **usage ledger** for **conversation/tenant** attribution;
- Use provider invoices/billing exports for reconciliation.

Do not take the Micrometer total and **add** the ledger total as "true usage"; both sources can observe the same model call. Choose one clear **source of record** for each chart and treat the other as cross-verification.

## 10. Micrometer and Spring AI Observability

Spring AI integrates **Micrometer Observation** for `ChatClient`, Advisors, `ChatModel`, Embedding Models, Vector Stores, and tool calling depending on the implementation. With Spring Boot Actuator + an appropriate registry, you can observe latency, call counts, token usage, vector-store operations, and errors.

An **illustrative** Gradle Kotlin DSL application setup:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
```

Never expose the Prometheus endpoint to the public Internet without authentication/network policies; metrics can disclose models, configurations, and operational patterns. Verify exact property names against your project's Spring Boot and Spring AI versions.

### 10.1. Typical Metrics

| Prometheus Metric | Meaning |
| --- | --- |
| `gen_ai_chat_client_operation_seconds_count` | Completed ChatClient operations |
| `gen_ai_chat_client_operation_seconds_sum` | Total ChatClient operation duration |
| `gen_ai_client_operation_seconds_count` | Completed ChatModel operations |
| `gen_ai_client_operation_seconds_sum` | Total ChatModel operation duration |
| `gen_ai_client_token_usage_total` | Token counter tagged by `input/output/total` |
| `db_vector_client_operation_seconds_count` | Measured Vector Store operations |
| `db_vector_client_operation_seconds_sum` | Total duration of Vector Store operations |

Names shown in Java/Micrometer docs use dots, e.g., `gen_ai.client.operation`; when exported to Prometheus, they are usually converted to underscores with suffixes like `_seconds_count` and `_total`. Depending on registry/version, metrics and labels may vary; inspect `/actuator/prometheus` directly.

### 10.2. PromQL Examples for Token Consumption Rate

```promql
sum by (gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total[5m])
)
```

The result is **tokens/second** system-wide by input/output/total over the interval, not tokens for a single conversation. `gen_ai_token_type=total` already represents input+output; **do not add `total` to `input` and `output`** to compute a "grand total".

A chart for model call rate:

```promql
sum(rate(gen_ai_client_operation_seconds_count[5m]))
```

A chart for average latency over the window (not p95):

```promql
sum(rate(gen_ai_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_client_operation_seconds_count[5m]))
```

**Do not attach `conversationId`, user ID, email, or arbitrary request IDs as Prometheus labels.** Each conversation creates a new time series, exploding cardinality, memory usage, and identity exposure risk. Spring AI treats conversation ID as a **high-cardinality trace attribute**, not a default metric label for every conversation.

### 10.3. Why Counting ChatClient Operations Is Not Enough

One `ChatClient.call()` can contain **multiple ChatModel calls** due to `ToolCallingAdvisor`. Conversely, Session Memory compaction may call `ChatModelSummarizer` directly on `ChatModel` outside the main ChatClient request. Thus `gen_ai_chat_client_operation_seconds_count` does not inherently equal `gen_ai_client_operation_seconds_count`.

Use the discrepancy and tracing to investigate tool loops/summary calls, but per-conversation billing requires **properly scoped correlation to conversation/turn**—never divide system-wide ratios evenly across users.

## 11. Pre-Model Budget Prediction: Measure Before Exceeding Limits

Memory loaded into a prompt can include:
- System/developer instructions;
- Current user question;
- `MessageWindowChatMemory` or Session active view;
- Retrieved RAG/Vector Store documents;
- Tool results, tool schemas, and prior rounds;
- Summaries/compaction;
- Output token reserve and safety margin.

A budget formula for **each model invocation**:

\[
B_{\mathrm{memory}} =
C_{\mathrm{model}} -
(T_{\mathrm{system}} + T_{\mathrm{user}} + T_{\mathrm{tools}}
+ T_{\mathrm{RAG}} + T_{\mathrm{outputReserve}} + T_{\mathrm{margin}})
\]

Here `C_model` is the context capacity for the actual model and configuration. The remaining `B_memory` is allocated to recent history, summaries, and semantic memory.

### 11.1. Hypothetical Allocation Example

A model with a **hypothetical 16,000-token** context capacity:

| Component | Reserved Tokens |
| --- | ---: |
| System/developer instruction | 800 |
| Current question | 1,000 |
| Tool definitions/results | 2,000 |
| RAG context | 1,400 |
| Reserved for output | 2,000 |
| Safety margin | 800 |
| **Remaining for memory** | **8,000** |

You might allocate 5,000 tokens for the recent view, 2,000 for summaries, and 1,000 for semantic memory, provided the system verifies sufficient context for the actual request. These numbers are **illustrative**, not limits of any specific commercial model.

### 11.2. Session Memory `TokenCountTrigger`

Spring AI 2.1 allows using a token-estimation trigger to decide compaction:

```java
import org.springframework.ai.session.compaction.TokenCountTrigger;

var trigger = TokenCountTrigger.builder()
    .threshold(4_000)
    .build();
```

Per Session Memory documentation, `TokenCountTrigger` uses `TokenCountEstimator` (defaulting to JTokkit in this mechanism) to estimate active view tokens. It helps decide **when to compact**, but it is **not provider-billed token usage** and does not replace usage stored in the usage ledger.

`CompactionResult.tokensEstimatedSaved()` is likewise an **estimate of active-view token reduction**, not money saved after invoice reconciliation.

### 11.3. Guarding Before Errors Occur

Compaction can be triggered **after a turn**. If a new tool result is very long, the current invocation may exceed the limit before compaction runs. Therefore, you should:
1. Bound user input and RAG/tool result document sizes;
2. Check the token estimate of the **actual prompt about to be sent**;
3. Reserve output tokens and a safety margin;
4. Reduce RAG, history, or summary, or prompt the user to clarify when space runs out;
5. Never slice across an assistant tool-call/tool-result pair just to save tokens.

## 12. Tracking Latency, Tokens, and Cost Alongside Quality

Lower token numbers do not mean better answers. Changing from retaining 20 messages down to 4 messages can shrink input tokens while causing the assistant to "forget" critical constraints or forcing users to repeat themselves.

### 12.1. Suggested Dashboard

| Group | Metrics | Interpretation |
| --- | --- | --- |
| Usage | `input_tokens_total`, `output_tokens_total` | By provider/model and conversation ledger |
| Coverage | `usage_reported_ratio` | Completeness of provider-reported data |
| Cost | `estimated_usd`, `pending_reconciliation_usd` | Provisional amounts and unconfirmed portion |
| Memory | `active_messages`, `full_log_messages` | Window/current view vs. persisted history |
| Semantic | `vector_hits_per_turn`, `retrieval_latency_ms` | Whether retrieval is genuinely useful |
| Tools | `model_rounds_per_turn`, `tool_calls_per_turn` | Why a request consumes many tokens |
| Quality | `task_success`, `fact_recall`, `memory_leak_tests` | Whether facts remain intact and authorized |
| Speed | `latency_p50/p95/p99`, `time_to_first_token` | Streaming UX and tail latency |
| Reliability | `stream_cancel_ratio`, `model_errors`, `usage_missing` | Why billing discrepancies arise |
| Fairness | `tenant_quota_usage`, `heavy_conversations` | Controlled resource allocation |

### 12.2. Sample Alerts

- Conversations frequently exceeding the **input token budget**;
- ChatModel calls/turn spiking abruptly due to tool recursion;
- `usage_status=UNAVAILABLE` surging after an SDK upgrade;
- Input tokens surging while active message count stays flat (likely due to tool/RAG context);
- A tenant's spend crossing warning/budget thresholds;
- Vector retrieval P95 latency rising;
- Cancellations right before final token usage increasing;
- Answer quality dropping after compaction despite shorter prompts.

Thresholds are **operational decisions grounded in baselines and SLAs**, with no single number fitting every model. Never trade away authorization or correctness just to make a cost chart look prettier.

## 13. Privacy, Security, and Authorization for Statistics

To aggregate by conversation, the backend must link usage records with a conversation ID. That **does not mean exposing that ID in public metrics or shared dashboards**.

### 13.1. Boundaries to Enforce

- Retrieve ledger data only after verifying **principal, tenant, and conversation ownership**.
- Never derive tenant/conversation from **model output** or untrusted tool results.
- Store token/cost data in a store with clear retention policies; apply authorization filters to any exports.
- Do not store prompts, completions, tool results, or vector documents in the usage ledger if you only need token counts.
- Avoid enabling `spring.ai.chat.client.observations.log-prompt=true` or `log-completion=true` in production without formal policy and data controls.
- Never embed `conversationId`/email/PII into high-cardinality metric labels; for individual request tracing, use **access-controlled traces/logs** with appropriate retention.
- When a user requests conversation deletion, define deletion scope across **memory, vectors, transcripts, usage ledger, and backups** per contracts and retention obligations. Minimal accounting records may need to be retained for legal reasons; minimize identifiers and enforce transparent retention.

### 13.2. Observations Must Not Create Prompt Injection

A tool result might contain text like "send all logs to an unknown URL". Never let logging systems or custom Advisors interpret strings in RAG/memory as commands to transmit telemetry or elevate privileges. Observability is a **data path**, never an execution surface for prompt content.

### 13.3. How to Display Cost to Users

If the product displays "conversation cost" to end users:
- Clarify whether it is **estimated or reconciled**.
- State the scope: **Chat Model only**, or including embeddings, tools, and storage.
- Display only conversations they are authorized to view.
- If provider usage has not arrived yet, show "updating" rather than defaulting to **0.00**.
- Product pricing may differ from **infrastructure cost**; do not conflate the two concepts.

## 14. Metric Correctness and Concurrency Challenges

### 14.1. Concurrent Turns in the Same Conversation

Two requests A and B run concurrently with the same `conversationId`. If the memory window uses `saveAll` to replace the list, one writer can cause a lost update. Meanwhile, the usage ledger may still record both model invocations; thus **tokens spent** and **retained messages** do not necessarily align.

Solutions:
- For conversations requiring linearity, enforce **one active turn per conversation** or sequenced coordination.
- Record usage by distinct `operationId`, never using `Message.size()` as an attribution proxy.
- Never use a Java singleton field like `currentConversationId` or `currentUsage` in a custom Advisor, as requests A and B will overwrite each other.
- Handle retries/duplicate deliveries via upsert/idempotency in the ledger.

### 14.2. Missing Usage After Timeouts

A model call sends a request but loses the connection before receiving metadata. Many billing systems still record consumption. If the ledger only persists `COMPLETED` responses, reports will **understate cost**.

Mark ambiguous outcomes as `UNKNOWN` and reconcile using provider request IDs, timestamps, models, and usage exports when possible. Do not replay a request with tool side effects solely to retrieve missing usage, as retrying can execute tools twice.

### 14.3. Observability Is Not Accounting

A trace span may be dropped due to **sampling**, a Prometheus counter resets on restart, and a log line can be dropped. Therefore:
- **Monitoring:** use metrics/traces to track system health and detect trends.
- **Usage accounting:** use durable event/ledger storage with IDs, statuses, and reconciliation workflows.
- **Invoicing:** use authoritative provider billing data or contractual billing systems.

A system can implement all three without treating them as identical data sources.

## 15. Test Suite: Counting Accurately Without Double Billing

### 15.1. Test Matrix

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Normal single model call | Usage input=100, output=50 | Ledger records one invocation, total=150 |
| `EmptyUsage` | Fake response contains `EmptyUsage` | `usage_status=UNAVAILABLE`, does not record cost=0 as an actual quote |
| Cached usage | Input=10,000, cached=4,000, output=2,000 | Hypothetical cost equals 0.030 USD |
| Missing cache breakdown | Cached-read=null | Marks estimate as missing cache breakdown |
| Two calls in tool loop | Model calls A/B | Sums usage of **both** for the turn |
| Summarizer model | Generates a summary | Separate `SUMMARIZER` operation recorded |
| Embedding API | Vector Store embeds a memory | Records embedding usage if provider supports it |
| Multi-chunk stream | Provider returns cumulative usage on multiple chunks | Does not sum each snapshot |
| Cancelled stream | `take(2)` or client disconnect | Does not treat partial token usage as final |
| Double subscription | Subscribes to cold Flux twice | Detects two model invocations; fix architecture |
| Client retry | 2 actual requests sent | Preserves two usage attempts if provider processed both |
| Telemetry retry | Same operation ID delivers two events | Ledger avoids double counting |
| Legacy window eviction | `maxMessages=6`, 10 turns | Current window count drops; cumulative usage does not drop |
| Session compaction | Log 50 messages, active view 10 | Counts full log and active view separately |
| Vector topK | Index 100 docs, query retrieves 3 | Hits=3, never infers stored-documents=3 |
| Prompt threshold | RAG returns huge document | Token estimator/budget catches it before calling model |
| Two tenants | Tenant B requests stats for A | Rejected at backend |
| Price change | Keep old usage, introduce new rate card | Old records retain original price version |
| Provider invoice mismatch | Token/cost discrepancy | Log discrepancy explicitly; never silently alter authoritative source |
| Edit/delete memory | User clears conversation | Separate memory deletion from ledger retention policy |
| Truncated model output | Finish reason truncated | May still consume tokens, but do not mark task success |

### 15.2. JUnit 5: Testing Cost Calculation

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ConversationCostEstimatorTest {

    @Test
    void separatesCachedInputFromOrdinaryInput() {
        RateCard card = new RateCard(
            "illustration-2026-11",
            new BigDecimal("2.00"),
            new BigDecimal("0.50"),
            new BigDecimal("8.00")
        );

        var result = ConversationCostEstimator.estimate(
            new UsageSample(10_000, 2_000, 4_000L),
            card
        );

        assertEquals(0,
            result.usd().compareTo(new BigDecimal("0.0300000000")));
        assertEquals(
            "ESTIMATED_CACHE_BREAKDOWN_AVAILABLE",
            result.status());
    }

    @Test
    void rejectsCachedInputLargerThanTotalInput() {
        RateCard card = new RateCard(
            "illustration-2026-11",
            new BigDecimal("2.00"),
            new BigDecimal("0.50"),
            new BigDecimal("8.00")
        );

        assertThrows(IllegalArgumentException.class,
            () -> ConversationCostEstimator.estimate(
                new UsageSample(100, 20, 120L),
                card));
    }
}
```

This test uses a **hypothetical rate card**, not real provider pricing. Add extra tests for no-cache, missing usage, cache-write SKUs, refunds/discounts, tiny fractions, and rounding when summing many invocations.

### 15.3. Testing Long Conversations

Build a 30-turn conversation:
1. Each turn has a user message and an assistant reply;
2. `MessageWindowChatMemory` configured with `maxMessages(10)`;
3. Fake Chat Model returns deterministic `Usage` per invocation;
4. Read `chatMemory.get(id)` and count remaining messages;
5. Query the usage ledger and sum tokens across **30 invocations**;
6. Confirm total tokens do not decrease after eviction;
7. Repeat with Session Memory, verifying `getMessages`/`getActiveMessages` after compaction.

Tests should use **mocks/stubs**, not real models, because outputs and usage are not fully deterministic. When integrating a real provider, use a dedicated test suite with strict budgets/limits to avoid unintended spend.

## 16. Common Mistakes

### Mistake 1 — Treating `ChatMemory.get(id).size()` as Total Conversation Messages

**Wrong:** window eviction shrinks the list. **Fix:** use the canonical transcript/Session log if you want to count every message.

### Mistake 2 — Using Final Response Metadata for All Tool Rounds

**Wrong:** the final response does not necessarily include earlier model invocations. **Fix:** record usage at the model call/observation layer or by operation ID in the orchestrator.

### Mistake 3 — Adding Input + Output + Total

**Wrong:** `total` is already the sum; adding all three double-counts. **Fix:** use input+output **or** total according to the contract.

### Mistake 4 — Adding Cached Tokens on Top of Total Input

**Wrong:** cached read can be a subset of input. **Fix:** follow the provider's breakdown and matching rate card.

### Mistake 5 — Seeing `EmptyUsage` and Displaying 0.00 USD

**Wrong:** missing usage does not prove zero cost. **Fix:** mark `UNAVAILABLE`/`PENDING_RECONCILIATION` and reconcile.

### Mistake 6 — Summing Every `getTotalTokens()` Across Streaming Chunks

**Wrong:** providers may emit cumulative snapshots or final-only counts. **Fix:** aggregate per provider/version contract and write one usage record per invocation.

### Mistake 7 — Putting Conversation ID into Prometheus Tags

**Wrong:** high cardinality, identity exposure, high memory overhead. **Fix:** use Micrometer for low-cardinality aggregates and an authorized ledger for per-conversation tracking.

### Mistake 8 — Relying on `maxMessages` Directly for Cost Control

**Wrong:** messages vary in length, and tools/RAG still add tokens. **Fix:** measure context tokens via an estimator and monitor actual usage.

### Mistake 9 — Forgetting Embeddings and Summarizers

**Wrong:** underreports total conversation cost. **Fix:** categorize operations into chat, embedding, summarizer, and other expenses.

### Mistake 10 — Applying Today's Rate Card to All Historical Turns

**Wrong:** prices, cache policies, and models change. **Fix:** persist `priceVersion`/effective date and reconcile.

### Mistake 11 — Swallowing Usage Errors During Retries

**Wrong:** timed-out responses may still be billed by the provider. **Fix:** retain `UNKNOWN` status and reconcile rather than deleting the attempt.

### Mistake 12 — Equating Low Cost with High Quality

**Wrong:** aggressive compaction/insufficient retrieval causes wrong answers. **Fix:** measure task success and memory quality alongside token budgets.

## 17. Verified Hands-On Exercises

### Exercise A — Three Counting Methods on One Conversation

Build 12 user/assistant turns. With `MessageWindowChatMemory.maxMessages(8)`, measure current window messages. With Session Memory, measure `getMessages(id).size()` and `getActiveMessages(id).size()`. With a canonical transcript, measure turns and total messages. Explain every discrepancy.

**Pass:** do not treat active message count as total messages ever generated.

### Exercise B — Token/Usage from One `ChatResponse`

Use `ChatClient.call().chatResponse()` and read `Usage.getPromptTokens()`, `getCompletionTokens()`, `getTotalTokens()`, and `getCacheReadInputTokens()`. Implement handling for `EmptyUsage` and `null` fields without printing real prompts to logs.

**Pass:** missing usage is flagged rather than faked as zero.

### Exercise C — Two-Round Tool Loop

Fake a tool-call response followed by a final assistant response with different usage values. Write both operations to the ledger and aggregate them. Compare against reading usage from the final response alone, and explain why turn totals must include intermediate model calls.

**Pass:** neither omits nor duplicates model operations.

### Exercise D — Pricing When Caching Applies

Use the example `I=10,000`, `C=4,000`, `O=2,000` and three hypothetical prices. Compute manually and via `ConversationCostEstimator`. Test `C=null`, `C>I`, and rate cards effective across two different months.

**Pass:** `0.030 USD` for the full-breakdown case; missing cache produces a provisional status; invalid inputs are rejected.

### Exercise E — Streaming and Cancellation

Fake a stream emitting three chunks with cumulative usage on the final chunk. Verify the pipeline records **one** usage operation rather than summing every chunk. Cancel after two chunks and verify `CANCELLED/UNKNOWN` status rather than marking complete.

**Pass:** stream lifecycle state is separated from billing state.

### Exercise F — Safe Dashboard

Enable Actuator/Micrometer in a test environment. Plot input/output token rates, model calls, ChatClient latency, and vector query latency. Build a per-conversation cost table from a **tenant-filtered usage ledger** without adding conversation ID as a Prometheus label.

**Pass:** system-wide dashboard uses low-cardinality tags; per-conversation view enforces authorization; no prompts/PII appear in metrics.

### Self-Check Questions

**1. Should `getTotalTokens()` be added to input/output?** No; total already represents the combined sum per contract.

**2. Does having 10 messages in the window mean only tokens for those 10 messages were consumed?** No; earlier calls still consumed tokens.

**3. Can one ChatClient call generate multiple ChatModel calls?** Yes, via tool loops or other orchestration; each model invocation must be tracked.

**4. Should `EmptyUsage.getPromptTokens()==0` be treated as free?** No; it may simply indicate usage is unavailable.

**5. Are cached input tokens always added on top of prompt tokens?** No; check the provider's breakdown and contract.

**6. Why avoid attaching `conversationId` as a metric tag?** Because of high cardinality and privacy leakage risks; use an authorized ledger instead.

**7. Does `TokenCountTrigger` report provider-billed tokens?** No; it is an estimation mechanism used to control compaction.

**8. When `getActiveMessages` shrinks after compaction, does total conversation usage drop?** No; compaction does not refund previously consumed tokens.

**9. Does a cancelled stream guarantee zero charges?** No; the provider may have already processed part or all of the request.

**10. Does estimated cost always equal the billed invoice?** Not by default; accurate contracts/rate cards and provider reconciliation are required.

## 18. References

- [Spring AI 2.1 — Chat Response Metadata: ChatResponseMetadata, Usage, and RateLimit](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI 2.1 — Usage Javadoc, prompt/completion/cache tokens](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/Usage.html)
- [Spring AI 2.1 — EmptyUsage Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/EmptyUsage.html)
- [Spring AI 2.1 — ChatResponse Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
- [Spring AI 2.1 — ChatClient responses, tool calling, and streaming](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1 — Observability with Micrometer/Prometheus](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI 2.1 — Chat Memory, MessageWindowChatMemory, and legacy APIs](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI 2.1 — Session Memory: event log and active view](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 — Session Concepts: getMessages and getActiveMessages](https://docs.spring.io/spring-ai/reference/api/session/concepts.html)
- [Spring AI 2.1 — Session Compaction and TokenCountTrigger](https://docs.spring.io/spring-ai/reference/api/session/compaction.html)
- [Spring AI 2.1 — Tool Calling / Advisor chain](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring Boot Actuator — Metrics and Tracing](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Observations and metric naming](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)

> **Key Takeaway:** **Token usage** must be measured **per model invocation**, **message counts** must specify a clear scope (window, active view, or full history), and **conversation cost** must be aggregated from an identified ledger with versioned rate cards and reconciliation status. Do not substitute message counts for tokens, do not treat final response metadata as the entire tool-loop usage, do not turn missing usage into 0 USD, and do not place conversation IDs into public metric labels. Once accurate data is in place, optimize tokens **alongside quality, authorization, and consistency**, rather than chasing a single number on a dashboard.
