# Estimating Token Count Before Sending a Request to the Model

In the **SPRING_AI_MEMORY_ADVISORS** module, conversation memory helps a Spring AI assistant remember information across turns. However, the very context injected by `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` `Advisor`s also consumes tokens. If you only configure `MessageWindowChatMemory.maxMessages(20)` and assume the prompt is “not too long,” the application can exceed the model's context window, encounter provider errors, or incur unexpected costs.

This lesson belongs to the **Context Budget** chapter and focuses on the question: **how do you estimate the token count *before* sending a request to the LLM, decide what to keep, and reconcile it with the actual token count after the model responds?**

After this lesson, you will be able to:

- Distinguish *input tokens*, *output reserve tokens*, *context window*, and *actual billed tokens*.
- Calculate a budget by component: system prompt, new question, chat history, RAG, tool definitions, tool results, and protocol overhead.
- Use Spring AI's `TokenCountEstimator`/`JTokkitTokenCountEstimator` to estimate text before a request; recognize when estimation is insufficiently accurate.
- Design policies to drop old turns, condense retrieved documents, summarize, and reject a request if it still exceeds the limit.
- Measure usage via `ChatResponse`, calibrate safety margins, and plan for Session Memory when migrating to Spring AI 2.1.

> **Scope:** examples are based on Spring AI 1.x–2.1 APIs and the official documentation listed at the end. Starting in **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are deprecated and scheduled for removal in 3.0.0; `Session Memory` provides windowing/compaction mechanisms based on token estimation. Token limits, tokenization rules, pricing, and wire formats **depend on the specific model/provider**; there is no single number valid for all models.

## 1. Tokens and Context Window: What You Must Know First

A **token** is the unit a model's *tokenizer* uses to represent inputs and outputs. One token is not necessarily one word, one character, or a fixed number of bytes.

For example, the sentence:

```text
"Xin chào, tôi đang học Spring AI."
```

The token count depends on the **tokenizer** assigned to the model. In particular, accented Vietnamese text, JSON strings, emojis, Java method names, URLs, and source code do not follow a fixed “x characters equals 1 token” ratio. You should not take `String.length()` and divide by a constant to guarantee you will never exceed the limit.

The **context window** is the amount of context a single request or generation step of the model can process. For many chat APIs, the sum of input tokens and generated or reserved output tokens must stay within the limits published by the provider. Some providers also enforce **separate input limits, output limits, or reasoning token limits**.

Distinguish these quantities:

| Quantity | Meaning | Known before or after the call? |
| --- | --- | --- |
| `C` — Context capacity | Limit per model/version/provider and request type. | Must look up model config/docs before calling. |
| `I_est` — Estimated input | Predicted tokens of all input parts the model will receive. | Estimated before calling. |
| `O_reserve` — Output reserve | Portion reserved for the answer/tool call/reasoning as requested. | Set upfront by the server, not a guaranteed consumption count. |
| `S_margin` — Safety margin | Buffer for unforeseen overhead, tokenizer mismatch, and data variance. | Designed by the application. |
| `I_actual` — Actual prompt tokens | Input token count actually recorded by the provider. | Usually available only after model execution, when the provider returns usage. |
| `O_actual` — Actual output tokens | Actual output tokens; depending on the provider, includes reasoning or auxiliary tokens. | After calling, if usage metadata is present. |

**Do not confuse** the context window with tokens-per-minute limits, requests-per-minute limits, billing quotas, or cached token counts. A cached prompt may be billed differently, yet **it still occupies context window capacity**.

## 2. Budget Formula and Manual Calculation Example

Let:

\[
I_{\text{budget}} = C - O_{\text{reserve}} - S_{\text{margin}}
\]

For the current request, estimate:

\[
I_{\text{est}} = T_{\text{system}} + T_{\text{history}} + T_{\text{user}} + T_{\text{RAG}} + T_{\text{tool schemas}} + T_{\text{tool results}} + T_{\text{overhead}}
\]

The condition **expected** to be safe:

\[
I_{\text{est}} \le I_{\text{budget}}
\]

If this does not hold, **do not** send the request as-is: you must reduce the context or reject it. Even when it holds, it remains an *estimate*, not an official provider guarantee.

### Example: A Model with an Assumed 8,192-Token Limit

The following numbers **are only an exercise example** and do not claim every model has an 8,192-token context.

```text
Assumed context limit (C)                8,192 tokens
Response reserve (O_reserve)             1,024 tokens
Safety margin (S_margin)                   256 tokens
-----------------------------------------------
Input budget I_budget                    6,912 tokens

System / application policy                500
Current question                           700
Tool definitions                           400
RAG (selected snippets)                  2,100
Role/formatting overhead                   150
-----------------------------------------------
Provisional fixed parts                  3,850 tokens
Remaining for history                    3,062 tokens
```

Therefore, the retained conversation history must be selected so that **its estimate does not exceed 3,062 tokens**. If `ChatMemory.get(conversationId)` currently holds 20 messages occupying 4,500 tokens, some must be dropped/trimmed/summarized; simply not exceeding `maxMessages(20)` does **not** make this request valid.

With another model that has a smaller output limit, or a request containing larger media/tool results, the formula and budget will change. Always read thresholds from the **model selected at runtime** or approved provider configuration—never hard-code one threshold for all models.

## 3. Components That Must Be Counted Before Calling ChatClient

A `ChatClient` request can change substantially after passing through the Advisor chain. Never estimate solely from `userQuestion` in the controller.

```mermaid
flowchart TD
    A["User question"] --> B["Authenticate + determine model/budget"]
    B --> C["Memory Advisor: add history"]
    C --> D["RAG Advisor: add documents"]
    D --> E["Tool definitions + system template"]
    E --> F["Estimate on near-final prompt"]
    F --> G{"Fits input budget?"}
    G -- "Yes" --> H["Send to ChatModel/provider"]
    G -- "No" --> I["Trim/compact/reduce RAG or reject"]
    I --> F
    H --> J["Read response usage, calibrate estimate"]
```

Common token sources:

| Source | Example | Common mistake |
| --- | --- | --- |
| **System prompt** | Assistant role, formatting policy, rendered templates. | Omitting it because system is configured in `defaultSystem` and absent from user input. |
| **Current question** | New `UserMessage`, attached files/text. | Counting only character length, ignoring special characters and metadata sent to the model. |
| **History from `ChatMemory`** | Messages injected into the prompt by `MessageChatMemoryAdvisor`. | Assuming `maxMessages` equals a token limit. |
| **Session active view** | History after window/compaction in Session Memory 2.1. | Counting the entire event log instead of the actual sent view, or ignoring pinned system/summary messages. |
| **RAG / semantic memory** | Documents inserted by `QuestionAnswerAdvisor` or `VectorStoreChatMemoryAdvisor`. | Counting only `topK` without measuring actual document/template lengths. |
| **Tool definitions** | Tool name, description, JSON schema parameters. | Counting only user text; forgetting tool definitions sent to the model. |
| **Tool results / tool rounds** | JSON from APIs, web page text, query results. | Estimating only the initial call; ignoring subsequent model calls after tools return. |
| **Media** | Images, audio, or multimodal content. | Using a text tokenizer to measure images/audio like text; large inaccuracy. |
| **Protocol overhead** | Role boundaries, chat formatting, function-call wrappers, structured output. | Estimating as the sum of individual message tokens without leaving a margin. |

**The final token count depends on the actual prompt after all Advisors.** A pre-Advisor check can serve as initial *admission control*, but it is not a hard limit if Advisors add substantial data afterward.

### Illustration of Undercounting Risk

```text
Controller sees:
  userQuestion                       ~100 tokens

Memory Advisor adds:
  12 history messages              ~2,400 tokens

RAG Advisor adds:
  5 document snippets              ~3,500 tokens

Tool definitions                     ~800 tokens
System prompt                        ~400 tokens
Overhead/formatting                  ~150 tokens

Final estimate:                    ~7,350 tokens
```

A request that “looked like only 100 tokens” in the controller became a prompt of over 7,000 tokens. In an environment with an 8,192 window and an output reserve, it can exceed the budget.

## 4. Three Accuracy Levels of Token Estimation

| Approach | Pros | Cons | Recommended role |
| --- | --- | --- | --- |
| **Character/word heuristic** | Fast, no library needed. | High error with Vietnamese, JSON, code, media, and newer tokenizers. | Only as an early signal or very coarse input size cap. |
| **Local tokenizer matching the model** | Low latency, no provider call; fits pre-request checks. | May differ from the provider's actual tokenizer; misses chat/tool/media overhead if encoding text only. | Common choice for estimating prompt text and making trimming decisions. |
| **Provider token-count endpoint / SDK (if supported)** | Closer to the model/payload format. | Not supported by every provider; may incur latency/quota and still have limits. | High-accuracy requirements or complex models needing measurement. |

Spring AI provides the `org.springframework.ai.tokenizer.TokenCountEstimator` interface and the `JTokkitTokenCountEstimator` implementation using the JTokkit tokenizer. The `estimate(String)` and `estimate(MediaContent)`/`estimate(Iterable<MediaContent>)` APIs offer ways to estimate.

**Important:** `JTokkitTokenCountEstimator()` uses the `CL100K_BASE` encoding by default. This is not the tokenizer of every model. If the target model uses a different encoding, estimates can diverge; choose a compatible encoding or use a custom estimator calibrated against actual usage.

Additionally, `TokenCountBatchingStrategy` used by Spring AI for **embeddings** may use the same estimator, but it limits tokens of **documents sent to an embedding model**, **not** the `ChatClient` context window. Do not treat embedding batching configuration as protection for chat context limits.

## 5. Java: Estimating Text with JTokkitTokenCountEstimator

Standalone example requiring no API key:

```java
import org.springframework.ai.tokenizer.TokenCountEstimator;
import org.springframework.ai.tokenizer.JTokkitTokenCountEstimator;

public class TextTokenEstimateDemo {

    public static void main(String[] args) {
        TokenCountEstimator estimator = new JTokkitTokenCountEstimator();

        String system = "You are a Spring AI study assistant; prioritize Java examples.";
        String user = "Explain how ChatMemory.add works in English.";

        int systemTokens = estimator.estimate(system);
        int userTokens = estimator.estimate(user);

        System.out.println("System (estimated): " + systemTokens);
        System.out.println("User (estimated): " + userTokens);
        System.out.println("Total text (excluding overhead): "
                + (systemTokens + userTokens));
    }
}
```

This is the token count of the **encoded text**, not the official billed token count for a complete `Prompt`. You must add role/format/tool overhead and leave an error margin.

When dealing with multiple content types, you can use the `estimate(MediaContent)` overload for a `UserMessage` or `Document` implementing that interface, but **do not assume every `Message` implements `MediaContent`**. Per the Spring AI API, both `Message` and `MediaContent` extend `Content`; for example, `UserMessage` implements both, whereas many other message types do not. For mixed transcripts, it is safer to estimate text via `Message.getText()` and handle special structures separately.

### Estimating a List of Typed Messages

An illustrative helper intended **only for USER/ASSISTANT/SYSTEM text messages**:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.tokenizer.TokenCountEstimator;

public final class TextMessageBudget {

    private static final int ILLUSTRATIVE_ROLE_OVERHEAD = 8;

    private TextMessageBudget() {}

    public static int estimate(List<Message> messages,
                               TokenCountEstimator estimator) {
        int total = 0;

        for (Message message : messages) {
            MessageType role = message.getMessageType();
            if (role != MessageType.USER
                    && role != MessageType.ASSISTANT
                    && role != MessageType.SYSTEM) {
                throw new IllegalArgumentException(
                        "Non-plain-text message: " + role);
            }
            if (message.getText() == null) {
                throw new IllegalArgumentException(
                        "Missing text; a separate tool/media counter is required.");
            }
            total += estimator.estimate(message.getText());
            total += ILLUSTRATIVE_ROLE_OVERHEAD;
        }

        return total;
    }
}
```

The `8` tokens/message in this helper is an **assumed overhead for exercise purposes**, **not** an official constant from Spring AI or any provider. For structured outputs, tool schemas, assistant tool calls, or media, this helper is **insufficient**; to use it as a production preflight guard, you must also inspect those components and build an appropriate safety margin.

The helper intentionally throws an error on `ToolResponseMessage` instead of silently counting 0 tokens, because tool responses can contain very large JSON payloads and are a major cause of prompt overflow.

## 6. Building a BudgetGuard to Decide Whether to Call the Model

A checker needs to know the **model limit**, **output reserve**, **safety margin**, and **estimated input prompt**. The following example lives entirely in the application layer:

```java
public record ContextBudget(
        int contextLimit,
        int reservedOutputTokens,
        int safetyMarginTokens) {

    public ContextBudget {
        if (contextLimit <= 0
                || reservedOutputTokens < 0
                || safetyMarginTokens < 0
                || reservedOutputTokens + safetyMarginTokens >= contextLimit) {
            throw new IllegalArgumentException("Invalid budget");
        }
    }

    public int allowedInputTokens() {
        return contextLimit - reservedOutputTokens - safetyMarginTokens;
    }

    public void requireFits(int estimatedInputTokens) {
        if (estimatedInputTokens < 0
                || estimatedInputTokens > allowedInputTokens()) {
            throw new IllegalStateException(
                    "Estimated input exceeds budget; prompt must be trimmed");
        }
    }
}
```

Applying it to the assumed `8,192`-token model example:

```java
ContextBudget budget = new ContextBudget(8192, 1024, 256);

System.out.println(budget.allowedInputTokens()); // 6912

int estimatedInput = 6350;
budget.requireFits(estimatedInput);               // PASS

budget.requireFits(7200); // Throws exception; do not call model as-is.
```

`ContextBudget` is a Java record defined by this lesson, **not a built-in Spring AI class**. The numbers 8,192, 1,024, and 256 are sample values that must be replaced with model/provider data and your application's operating policy.

**Do not catch the exception in the controller and echo the raw prompt in the error response.** If it cannot be trimmed, return a safe message such as “Request content is too long; please shorten or split it,” without exposing history or internal documents.

## 7. Estimating ChatMemory History Properly

`MessageWindowChatMemory` stores up to a number of **`Message` objects**, with a default window of **20**. `maxMessages(n)` controls message count, not token count. Even a single long `UserMessage` can consume the entire input budget.

Example using `ChatMemory.get(conversationId)`:

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.tokenizer.TokenCountEstimator;

List<Message> promptMessages = new ArrayList<>();

// System prompt from the application, never from user input.
promptMessages.add(
        new SystemMessage("You are a Java learning assistant; answer in English."));

// History currently in the memory window:
List<Message> history = memory.get(ownedConversationId);
promptMessages.addAll(history);

// Append the current question AFTER history to estimate the new call:
promptMessages.add(new UserMessage(currentUserQuestion));

int estimated = TextMessageBudget.estimate(
        promptMessages, tokenCountEstimator);

budget.requireFits(estimated);
```

`memory`, `ownedConversationId`, `currentUserQuestion`, `tokenCountEstimator`, and `budget` are supplied by the application (with an already verified ID). This snippet **handles plain text only** and assumes no other system messages in history and no RAG/tools/media. Do not call `memory.get(id)` and assume you have measured the entire request if `MessageChatMemoryAdvisor` or `QuestionAnswerAdvisor` will append new content afterward.

### Note on Message Persistence Lifecycle

If the application registers `MessageChatMemoryAdvisor` on `ChatClient`, that Advisor manages reading/writing memory for the call. External preflight code should **only read** `memory.get(id)` to estimate; **do not call `memory.add` for the current turn** and let the Advisor add it again, as this can cause duplicate entries.

If using `ChatModel` directly, the application manages history itself. A sound workflow is to build the prompt, estimate/check, call the model, and then persist user and assistant messages per policy when the call succeeds. If you choose to persist the user message before the model call to preserve failed calls too, you must have separate rules for retries and incomplete turns.

## 8. Why Counting Before Memory/RAG Advisors Can Still Be Wrong

Actual processing stack:

```text
Controller/service
  -> Initial ChatClient request
     -> MessageChatMemoryAdvisor adds message history
        -> QuestionAnswerAdvisor/VectorStoreChatMemoryAdvisor adds results
           -> ToolCallingAdvisor with tool definitions and tool results
              -> ChatModel/provider
```

Advisors have their own ordering. Lower `getOrder()` values generally execute earlier on the request path, though final order depends on the actual Advisors and version. **Do not assume declaration order in code is always execution order.**

If preflight only calls `memory.get(id)` and then sends the prompt through a `ChatClient` configured with Advisors, the estimate may miss:

- Rendered system prompt from `defaultSystem`.
- RAG documents or semantic memory retrieved by Advisors.
- Tool definitions/function schemas added to the call.
- Protocol structure, message roles, and output formatting.
- Subsequent model calls inside a tool loop.
- Content dynamically injected by a custom Advisor.

### Two-Layer Checking Strategy

**Layer 1 — admission control in the service:** read message history, estimate user + system text, enforce content quotas, and decide RAG/`topK`/model. This step is cheap and filters oversized requests before spending retrieval resources.

**Layer 2 — check near the model invocation:** once history, RAG, and tool definitions are assembled, re-estimate on the **near-final prompt/AdvisedRequest**; if over budget, apply controlled context reduction or block. When a tool loop exists, check **on every round** before the model call.

No single `MessageWindowChatMemory.maxMessages` or default `ChatClient` setting in this lesson replaces both layers across all backends and media types. If you must enforce a hard cap, build a custom Advisor/interceptor/model wrapper matching your version, order it properly, and test it with real requests.

### Pseudocode for a Near-Model Guard

```java
// Pseudocode: illustrates check placement, NOT a
// pre-compiled Advisor interface implementation.
//
// In a custom Advisor/model wrapper, once the near-final prompt is ready:
int estimatedInput = estimator.estimate(renderedTextPart)
        + estimateToolSchemas(toolDefinitions)
        + estimateMedia(mediaInputs)
        + protocolSafetyMargin;

if (estimatedInput > allowedInputBudget) {
    throw new ContextBudgetExceededException(
            "Input too long after adding memory/RAG/tools");
}

// Only proceed to ChatModel/provider after passing the guard.
```

An actual implementation must pick the `CallAdvisor`/`StreamAdvisor` APIs, `AdvisedRequest` chain, and tool loop corresponding to your **Spring AI version**. Copying pseudocode and assuming it compiles/runs is wrong; implement the interfaces and test at the exact interception point.

## 9. Reducing History Without Breaking Turn Boundaries

When over budget, the common approach is dropping the oldest turns. However, never cut arbitrarily so that the prompt starts with an `AssistantMessage` missing its `UserMessage`, or a `ToolResponseMessage` detached from its tool call.

Example:

```text
Original history:
[S, U1, A1, U2, A2, U3, A3]

Budget only fits the two most recent turns:
[S, U2, A2, U3, A3]

Do not keep:
[S, A1, U2, A2, U3, A3]
    ^
    reply from an earlier turn without its question
```

**In Spring AI 2.0+**, `MessageWindowChatMemory` already aligns eviction cutoffs on `UserMessage` boundaries when exceeding `maxMessages`. However, that rule still operates by **message count**, not token budget.

When implementing a token-based policy:

1. Keep the trusted system prompt for the request and count its tokens first.
2. Keep the current user question.
3. Reserve output tokens and safety room for tools/RAG.
4. Select **complete turns** from newest to oldest until the budget is filled.
5. If a single turn is huge, decide whether to summarize or reject; never cut a tool exchange in half.
6. If summarizing, clearly track source, version, and access permissions; never let summaries promote untrusted data into system policy.

You may need to keep additional recent messages to resolve references like “the code snippet just mentioned,” but that is a **semantic** choice; it cannot be guaranteed from total token counts alone.

### Illustrative Priority-Based Policy

| Priority | Component | Action when budget is tight |
| --- | --- | --- |
| Must not drop arbitrarily | System policy, ID/permissions, current user text | If too long, reject or ask user to shorten. |
| High | Most recent complete Q&A turn | Keep if it fits; if oversized, apply controlled summarization. |
| Medium | Older yet still relevant turns | Drop old turns on boundaries or use a summary. |
| Adjustable | RAG documents/semantic memory | Lower `topK`, trim excess snippets, rerank/select within permissions. |
| Must never be exposed | Secrets, other tenants' data, unauthorized tool results | **Never put in prompt**, not merely lowering K. |

Do not mutate/delete directly from `ChatMemoryRepository` just because one request is short on tokens, unless you deliberately choose that retention policy. You can build a smaller **ephemeral prompt view** while preserving original data in the repository/history, or use compaction backed by an event log.

## 10. RAG and VectorStore: topK Is Not tokenBudget

`QuestionAnswerAdvisor` and `VectorStoreChatMemoryAdvisor` retrieve a number of `Document` items governed by `topK`, yet **each document's length varies**.

Example:

```text
topK=4:
  Document A        120 tokens
  Document B        160 tokens
  Document C      2,400 tokens
  Document D        140 tokens

Total content     2,820 tokens
+ uncounted headers/metadata/templates
```

If you only check `topK = 4` and assume 200 tokens per document, your budget will be off by nearly 2,000 tokens.

Ways to control size before assembling the prompt:

- **Permission filtering:** retrieve only documents belonging to the authenticated tenant/user; prompts cannot fix data authorization.
- **Lowering `topK`:** fewer documents, though potentially missing required facts.
- **Proper chunking:** bound document length at ingestion time; very long content should be split semantically before embedding.
- **Token-aware selection:** count tokens of actual text and metadata in retrieved results and take the best-fitting passages until the budget is reached.
- **Reranking:** prioritize high-quality snippets when many results match; factor in reranker cost if using an external model.
- **Aware truncation:** if cutting a snippet, avoid dropping exception clauses, breaking code mid-block, or losing critical legal context.

`VectorStoreChatMemoryAdvisor` also requires isolating conversations via `conversationId` metadata; `TOP_K` governs **how many entries are retrieved**, not access rights or retention period. Never use a lower K to hide broken tenant filtering.

## 11. Tool Calling and Output Reserve

In Spring AI 2.0+, `ToolCallingAdvisor` orchestrates a loop consisting of **multiple model calls**. One turn:

```text
User asks → Model call #1 → Tool call
         → Tool result (long JSON)
         → Model call #2 → Final answer
```

Each model call has its **own input prompt**, and tool results from an earlier step are typically fed into the next step. Estimating only call #1 does not protect call #2.

For tool calling, you must:

- Cap the size and record count a tool is allowed to return.
- Count tokens of **tool schemas** before calling.
- Estimate tool results before injecting them back into the prompt for the next model turn.
- Enforce business limits on tool/call iterations to avoid infinite loops and unpredictable costs.
- Track **total tokens across all model calls in a turn**, not only what the end user sees last.
- Define behavior when a tool result is too large: controlled summarization, field filtering, or safe failure rather than sending a multi-megabyte JSON blob.

**Output reserve** is not “tokens already spent,” but capacity set aside upfront for the answer or tool/reasoning output per policy. For APIs with `maxTokens`, `maxOutputTokens`, or equivalent options, output limits must be configured **per model/provider**; naming and semantics differ across SDKs.

If a provider produces reasoning tokens, total output and internal generation can differ from the token count of the final text. Simply measuring the length of the returned assistant string **does not** reflect total provider resources consumed.

## 12. Reading Actual Tokens After a Model Call via ChatResponse

Spring AI provides `ChatResponseMetadata` and `Usage`. When supported by the provider, they let you read actual token consumption to calibrate predictions for future requests.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
        .user("Explain MessageWindowChatMemory.")
        .call()
        .chatResponse();

if (response != null && response.getMetadata() != null) {
    Usage usage = response.getMetadata().getUsage();

    if (usage != null) {
        System.out.println("Input tokens: " + usage.getPromptTokens());
        System.out.println("Output tokens: " + usage.getCompletionTokens());
        System.out.println("Total tokens: " + usage.getTotalTokens());
    }
}
```

Assume `chatClient` is a bean configured with an appropriate provider. **Never assume usage is always populated**: not every model/provider/streaming mode returns complete data; some models report usage differently.

`getPromptTokens()` and `getCompletionTokens()` represent input/output counts per returned metadata; `getNativeUsage()` can be inspected for provider-specific details. Never log sensitive data just to diagnose token counts.

Spring AI 2.1 docs also note that usage is **aggregated across tool-calling rounds** when invoked via `ChatClient`: if a turn triggers multiple model calls, `ChatResponse.getMetadata().getUsage()` may represent the sum across those calls. Therefore **never directly compare turn-wide aggregated usage** against a single `I_est` from call #1 and conclude the tokenizer is wrong. Distinguish tokens **per model call** from **totals per turn**.

### Measuring Error and Calibrating the Safety Margin

For a single model-call request, record:

\[
\text{error} = I_{\text{actual}} - I_{\text{est}}
\]

And relative error (when `I_est > 0`):

\[
\text{relative error} = \frac{I_{\text{actual}} - I_{\text{est}}}{I_{\text{est}}}
\]

For example, if 2,800 tokens were predicted and the provider reports 3,080: the difference is 280 tokens, roughly **10%**. If this trend persists across similar cases, increase `S_margin` or adjust your overhead/encoding counter. Never generalize an error factor from a single sample to all models, languages, or request types.

Metrics to store **without sensitive plaintext**: model ID, budget config, estimate, actual usage when present, history message count, RAG document count, tool step count, latency, and timeout/context-length error status.

## 13. Session Memory 2.1: Token-Based Compaction

Spring AI 2.1 introduces **Session Memory**, storing events in a `SessionRepository` and building an **active view** used for prompts. Compaction updates the view; it does not delete old events from the log.

With Session Memory, built-in components include:

- `TokenCountTrigger` to trigger compaction when the **estimated token count of the active view** reaches a threshold.
- `WindowCompactionStrategy.builder().tokenBudget(n)` to retain a window of events/turns **fitting within an estimated token budget**.
- Custom `TokenCountEstimator` when replacing the default JTokkit estimator.
- `lastTurns(n)` or `lastEvents(n)` strategies when prioritizing turn structure or event counts.

Example compaction configuration (code can reside in a method where `sessionService` is configured):

```java
import org.springframework.ai.session.compaction.TokenCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;
import org.springframework.ai.session.compaction.CompactionResult;

// Example compaction threshold for active view; not the model context limit.
TokenCountTrigger trigger = TokenCountTrigger.builder()
        .threshold(4000)
        .build();

WindowCompactionStrategy strategy =
        WindowCompactionStrategy.builder()
                .tokenBudget(3000)
                .build();

CompactionResult result =
        sessionService.compact(sessionId, trigger, strategy);

System.out.println("Unchanged? " + result.isUnchanged());
System.out.println("Estimated saved: " + result.tokensEstimatedSaved());
```

Assume `sessionService` and `sessionId` are validly created. The values `4,000/3,000` are illustrative only. Choose thresholds **suited to the actual remaining budget after subtracting system prompt, current question, RAG, tool schemas, output reserve, and safety margin**.

**One critical distinction:** per Spring AI docs, `SessionTurnAdvisor` typically invokes `compact` **after the call has returned**. Consequently, token-based compaction **does not automatically guarantee** every current request fits context—especially the first time a very long user message or large tool result enters the prompt. For mandatory request-time limits, run a preflight/guard check before sending to the model as covered earlier.

Session Memory may keep the latest turn intact even if that single turn exceeds the budget so as not to break conversation structure. Therefore, `tokenBudget(n)` is a turn-boundary active-view selection policy, **not an absolute guarantee that the provider prompt will always be ≤ n**.

## 14. Distinguishing Context Limits, Pricing, and Rate Limits

A production system should manage at least three separate limit categories:

| Limit type | Unit | Risk if exceeded | How to control |
| --- | --- | --- | --- |
| **Context/model input** | Tokens per model call. | Request rejected, lost context, length errors. | Estimate input, output reserve, safety margin, trim history/RAG. |
| **Cost** | Money per input/output token, cached tokens, embeddings/tools. | Bill exceeds budget. | Monitor Usage, per-user/tenant quotas, cost reporting. |
| **Rate limit** | RPM, TPM, concurrency per provider. | `429`, queuing/timeouts, SLA degradation. | Admission control, rate limiters, retries with backoff. |

Shrinking a prompt from 5,000 to 3,000 tokens helps all three, yet it does not mean a user can invoke the model an unlimited number of times. Conversely, a provider-cached prompt may cost less while still being long and possibly exceeding context limits.

Be careful with `ChatResponseMetadata.getRateLimit()`: data may not be populated by the provider. Never interpret a `0` value from an `EmptyRateLimit` implementation as “real quota exhausted.” Verify the source before applying throttling decisions.

## 15. Privacy, Security, and Consistency in Preflight

**The conversation ID must be authorized before `memory.get(id)`.** An estimator reads history content to count tokens; if the server allows reading another person's ID, that is already a data leak even if nothing is sent to the LLM.

**Never log text solely to count tokens.** A request containing source code, financial data, or private info can accidentally end up in logs of an estimator, custom Advisor, or trace. Log token counts, byte lengths, role counts, and hashed/redacted IDs—never raw prompts.

**RAG data may contain prompt injection.** Estimators only measure size, not trustworthiness. Retrieved documents must be permission-filtered and framed as reference data, not trusted SYSTEM instructions.

**Summarization can distort meaning.** When summarizing memory to save tokens, track key events, changed decisions, and source records; never treat a summary as permanent ground truth. High-accuracy requests may prefer verbatim retrieval with citations.

**Concurrency affects measurement.** Between `memory.get(id)` during budgeting and when the Advisor reads again, another request may append messages under the same ID; the initial estimate becomes stale. If strict limits are needed, check near the model call and coordinate requests per conversation/version.

**Streaming:** with `.stream()`, not every stream emits accurate usage in every chunk. When statistics are needed, aggregate end-of-request usage per provider capabilities rather than mechanically estimating output from summed chunk string lengths.

## 16. Hands-On Practice: Adding a Token Counter to the ChatClient Pipeline

**Scenario:** a Java learning chatbot uses `MessageChatMemoryAdvisor`, a RAG Advisor to search tutorial docs, and a mock data-reading tool. The test model has an assumed 8,192-token window, a 1,024-token output reserve, and a 256-token margin.

### Part A — Text Estimation Without Calling an API

1. Create a `TokenCountEstimator` using `new JTokkitTokenCountEstimator()`.
2. Prepare three Vietnamese system/user/assistant snippets and one long Java code snippet.
3. Measure `estimate(String)` for each snippet and compare with `String.length()`. Note that there is no fixed character-to-token ratio.
4. Create `ContextBudget(8192,1024,256)` and verify `allowedInputTokens() = 6912`.
5. Run `TextMessageBudget.estimate(...)` on a list of plain-text messages and verify the guard throws on overflow.

### Part B — ChatMemory and History Budget

1. Initialize `MessageWindowChatMemory.builder().maxMessages(10).build()`.
2. Add several `UserMessage`/`AssistantMessage` pairs of varying lengths. Call `get(id)` to estimate tokens.
3. Insert one very long message into history. Observe why `maxMessages(10)` still fails to guarantee the prompt fits context.
4. Design a way to retain the **entire latest turn** and drop older turns from the front without splitting user/assistant/tool sequences.
5. If using `MessageChatMemoryAdvisor`, only read memory in preflight; **do not manually re-add** the message already being recorded by the Advisor.

### Part C — RAG, Tool Calling, and Actual Usage

1. Prepare three short RAG documents and one long RAG document. With `topK=4`, measure actual total tokens of the selected passages.
2. Apply the remaining RAG budget after subtracting system/user/history/tool definitions. Lower `topK` or document length when needed.
3. Simulate a tool returning large JSON. Run the guard check before the **next model call** once the tool result is attached.
4. Send a request to the test model and read `ChatResponse.getMetadata().getUsage()` if returned by the provider.
5. Compare `I_est` against `I_actual` **on a single model call**, calculate the error, and propose a margin. When multiple tool calls occur, reconcile per-call usage against cumulative totals.

### Part D — Session Memory 2.1 (Extension)

1. Create an appropriate Session Memory and configure `TokenCountTrigger`.
2. Configure `WindowCompactionStrategy.tokenBudget(3000)`; use multi-turn history to trigger compaction.
3. Compare the active view before/after; verify old events remain in the log when only compaction runs.
4. Test the case where the newest turn is longer than the token budget; explain why preflight checks remain necessary.
5. Verify ownership of `conversationId`/`sessionId` and RAG data permissions before every request.

### Evaluation Matrix

| Case | Prediction | Verification |
| --- | --- | --- |
| Short user input, small history | Easily fits budget. | Estimator and `ChatResponse.Usage` are close within acceptable error. |
| 10 history messages but very long | May exceed budget. | Guard blocks or trims enough turns before provider. |
| RAG with one long document | Even small `topK` can be too long. | Select documents by tokens and permissions. |
| Long tool result | Next model turn may overflow. | Guard re-runs every round. |
| Prompt contains image/audio | Text estimator is insufficient. | Use provider-specific counting or reject when unknown. |
| Two requests sharing an ID concurrently | Initial estimate can become stale. | Coordinate and re-check pre-model. |
| Session compacts after call | Trigger alone does not protect current request. | Admission guard still runs. |
| Provider returns no Usage | Cannot determine `I_actual`. | Record “unknown”; never substitute 0 and report false error. |

**Pass criteria:** learners can explain the budget formula, measure tokens using Spring AI libraries, understand gaps between estimates and actual usage, avoid confusing `maxMessages`/`topK` with token limits, and prevent context overflow before a request reaches the LLM.

## 17. Common Errors and Diagnostics

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `context_length_exceeded` despite `maxMessages=5` | One or more messages are too long; plus system/RAG/tool definitions. | Measure **all** inputs, reduce context, and set a sensible output reserve. |
| Low character count yet model reports too long | Vietnamese/code/JSON encoding produces more tokens than coarse guesses. | Use an appropriate tokenizer, add margin, calibrate from Usage. |
| Controller count PASSES yet provider rejects | Advisors or tool loop injected more data after preflight. | Check near the model and on every tool-call round. |
| `ChatMemory.get(id)` has few messages yet prompt is large | Very long messages, large RAG, or tool schemas. | Measure tokens per source, not only message count. |
| `getPromptTokens()` differs from prediction | Different tokenizer/overhead or usage summed across multiple model calls. | Reconcile measurement scope, model, formatting, caching/tool loop. |
| `ChatResponseMetadata.getUsage()` is empty | Provider does not support/return it. | Record “unknown”; use client-side measurement and provider telemetry if available. |
| Lowering K still leaves high tokens | One document is much larger than others; tools/system unchanged. | Use token-aware document selection, not just `topK`. |
| Compaction tokenBudget still overflows | Compaction usually runs after call; newest turn too big; system/RAG outside active view. | Use preflight; leave room and handle oversized turns. |
| Trimming history makes answers off-topic | Cut mid-turn or dropped critical info. | Preserve turn boundaries, summarize with sources, use selective semantic retrieval. |
| Slow and costly with RAG | Embedding/search + many documents and model calls. | Measure latency, tune topK/chunks/reranking, and cache safely. |
| Accidentally reading someone else's memory to estimate | Did not validate conversationId before `get`. | Enforce ACL/tenant before retrieval and before model. |
| Daily total tokens exceed plan | Context managed per call, but turn/call count is uncapped. | Add per-user quotas, rate limiters, cost monitoring, and retry limits. |

## 18. Self-Check Questions

1. Why does a `maxMessages(10)` window not guarantee 10,000 tokens or fewer?
2. State the formula for `I_budget` from model context limit, output reserve, and safety margin.
3. Why can estimating tokens solely from the question in a controller be wrong when Advisors are enabled?
4. How does `TokenCountEstimator.estimate(String)` differ from `ChatResponse.getMetadata().getUsage()`?
5. Why is the default `JTokkitTokenCountEstimator` not exact for every model?
6. If RAG `topK=3` yet one document is 5,000 tokens long, what should change?
7. How many model calls can a single tool-calling turn trigger, and how does that affect usage?
8. Why must the budget be checked again after receiving a tool result?
9. How do the input-budget problem and the requests-per-minute quota problem differ?
10. When trimming history by tokens, why must turn boundaries be preserved?
11. What do `TokenCountTrigger` and `WindowCompactionStrategy.tokenBudget(n)` solve in Session Memory 2.1, and what is their limitation for the current request?
12. When a provider does not supply usage, how should `I_actual` be recorded?
13. How do you ensure the token counter does not leak another tenant's prompts into logs?
14. Why is reducing `TOP_K` or `maxMessages` not a fix for an authorization bug?
15. If prediction error spikes suddenly after switching models, which components should the system review?

## References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory` and distinguishing a message window from full history.
- [Spring AI — Chat Response Metadata / Usage](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `ChatResponse.getMetadata().getUsage()`, `getPromptTokens()`, `getCompletionTokens()`, and aggregated usage across tool calling.
- [Spring AI — TokenCountEstimator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tokenizer/TokenCountEstimator.html): interface and `estimate` overloads.
- [Spring AI — JTokkitTokenCountEstimator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tokenizer/JTokkitTokenCountEstimator.html): choosing encodings and default CL100K_BASE.
- [Spring AI — Session Memory Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html): `TokenCountTrigger`, `WindowCompactionStrategy.tokenBudget`, and turn boundaries.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, tool-calling loops, and history storage scope.
- [Spring AI — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest.topK` and embedding `TokenCountBatchingStrategy`, distinct from chat budgets.
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): document retrieval, `topK`, and metadata filters.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Advisor system and methods to obtain `ChatResponse`.
