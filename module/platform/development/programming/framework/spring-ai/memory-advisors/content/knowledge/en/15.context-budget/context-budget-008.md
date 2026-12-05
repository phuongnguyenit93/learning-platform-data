# Distinguishing Custom Policies from Version-Specific Built-In Features in Spring AI Context Budget Management

## 1. Why Distinguish “Memory Enabled” from “Context Budget Controlled”?

A Spring AI learning chatbot may use `MessageChatMemoryAdvisor` to inject conversation history into prompts. A few days later, the team adds `VectorStoreChatMemoryAdvisor` or a Vector Store document retrieval Advisor. At that point, a request sent to the model can include:

- System instructions and business rules.
- User/assistant history stored in `ChatMemory`.
- The user's new question.
- Retrieved semantic memories or RAG document passages.
- Tool definitions and tool messages if the model uses tool calling.
- Formatting overhead, metadata, or multimodal content.

The developer configured `maxMessages(20)` and `topK(5)`, yet the model still reports context-limit exceeded. There is no contradiction here: **20 messages do not equal 20 × a fixed token count**, and **five search hits do not equal five short paragraphs**.

The topic **“Distinguishing Custom Policies from Version-Specific Built-In Features”** belongs to the **Context Budget** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. This module explores managing context with `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`, practicing message storage/retrieval, window limits, semantic memory retrieval via Vector Store, and controlling privacy, cost, and consistency.

The goal of this lesson is not to produce one rigid token-cutting formula for every model. Instead, you will learn **which capabilities the framework/provider already supplies**, **which guarantees are absent**, and **which policies the application must design itself**.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `maxMessages`, `topK`, chunk size, output token limits, and the total context window.
2. Build a token allocation table across system, memory, new question, RAG, tools, output, and buffer.
3. Verify real capabilities on your active Spring AI/model/provider version.
4. Choose among window trimming, recent-turn selection, summarization, semantic retrieval, and task splitting.
5. Write an independent policy class to select context by budget **without assuming a built-in Advisor does everything automatically**.
6. Assess how context trimming affects correctness, privacy, cost, and reproducibility.
7. Design tests for long messages, tool calls, streaming, token-estimation errors, and model switches.

## 2. Which “Context” Is Being Counted?

In a ChatModel invocation, *context* is the actual input payload the provider receives and processes alongside the anticipated output. Providers may interpret limits differently, yet a safe design accounts for both sides:

```text
Usable context window for the call
    ├── Input (system, history, RAG, tool specs, question, ...)
    ├── Overhead and estimation error buffer
    └── Allocation reserved for maximum output
```

Never equate:

| Quantity | Unit | Meaning | What it does NOT mean |
| --- | --- | --- | --- |
| `maxMessages` | Message count | Limit enforced by a memory implementation | Token count limit |
| `topK` | Search result count | Maximum snippets retrieved in one step | Results are always small or always correct |
| Chunk size | Usually tokens/characters per splitter | Granularity of indexing splits | Full-prompt budget at inference time |
| Input tokens | Tokens | Content counted by the provider as input | Full context when output also takes space |
| Max output tokens | Tokens | Output cap per provider/model config | Automatic trimming of input history |
| Context window | Tokens or model-specific limit | Overall single-turn limit per provider docs | Repository or transcript storage capacity |
| Token cost | Per provider policy | Fee/compute to process a request | Always proportional to stored message count |

If a request contains images, audio, video, tool structures, or specialized formatting, reducing everything to `String.length()` will be wrong. Use a tokenizer or usage accounting appropriate to the **model and version**.

## 3. Two Limits That Must Be Verified with the Model Provider

### 3.1. Context Window Limit

Suppose a model is documented with an 8,192-token context window (an **assumed number for exercises**). A call also needs output. The application cannot fill input with all 8,192 tokens and hope room remains for an answer if the provider enforces a combined input + output limit.

Some APIs separate input and output limits explicitly; others add overhead, cache, or modality-specific tokens. Read the provider/model contract for the **exact version in use**, not merely headline figures on a marketing table.

### 3.2. Output Limit

For example, the application configures a response limit around 1,024 tokens. This is a **rule for model generation**, not a cleanup mechanism for `ChatMemory`.

Setting the output reserve too low can truncate model answers. Setting it too high shrinks the remaining input budget or causes request rejections under provider rules. Track finish reasons and actual token counts rather than treating an HTTP success response as proof the model finished completely.

### 3.3. Never Implicitly Hard-Code Limits by Model Name

Model aliases, deployments, versions, or configuration options can change. Maintain an application-controlled **model profile**:

```text
modelProfile:
  provider: example-provider
  modelId: example-model
  version: pinned-or-known-deployment
  contextLimit: model-specific-verified-value
  maxOutputLimit: provider-verified-value
  tokenizer: model-compatible-implementation
  multimodal: true-or-false
```

These values are an application-defined sample structure, **not standard Spring AI properties**. When switching models, re-evaluate budgets and tests rather than merely changing a model name in application configuration.

## 4. Built-In Capabilities vs. Custom Policies: Boundary Table

| Capability | Participating components | Usually provided out of the box | What the application must still decide |
| --- | --- | --- | --- |
| Keep recent messages | `MessageWindowChatMemory` | Limit by **message count** | Preserve whole turns/tool groups? Store full transcripts? |
| Read/write history by ID | `ChatMemory`, `ChatMemoryRepository` | Store/retrieve by `conversationId` | Access rights, retention, concurrency, and token budget |
| Inject history into prompt | `MessageChatMemoryAdvisor` | Read and bind memory with `ChatClient` | How many actual tokens enter the model? Any duplicate writes? |
| Semantic memory retrieval | `VectorStoreChatMemoryAdvisor` and Vector Store | Similarity retrieval with version-dependent result count | Permission filters, snippet lengths, relevance, recency, token budget |
| Document RAG | Retrieval Advisor / Vector Store | Find documents and augment context | Document allow/block, prompt-injection defense, token allocation |
| Document chunking | Appropriate text splitter | Split input for indexing, optionally by tokens | Chunking strategy and preventing total chunks from overflowing context |
| Output capping | Chat model/provider options | Specify max output when API supports it | Reserving output in total budget, handling truncated responses |
| Token estimation | Compatible tokenizer, counter, or usage API | Model/provider utilities may exist | Measuring whole prompts, overhead, tools/media, and error margins |
| History summarization | Model or app-orchestrated pipeline | Can invoke a model to generate summaries | When to summarize, verification, provenance, versions, storage/deletion |
| Full context allocation | **Application-layer policy** | Never assume one universal API handles every path | Ledger, priorities, fallbacks, post-assembly checks |

**Table takeaway:** building blocks exist for **individual operations**, yet never infer that combining them automatically forms a guarantee of “never exceeding the context window.”

## 5. Why Feature Names Depend on the Spring AI Version

Spring AI evolves across versions. An example in docs or a blog post may reference class/method names differing from your running release.

### 5.1. Milestones to Verify

- In common `ChatMemory` lines, `MessageWindowChatMemory` and `MessageChatMemoryAdvisor` store and inject history; `maxMessages` is not an API setting a total token budget.
- For Vector Store Advisors, `topK` or `defaultTopK` may be configurable in supported releases; verify exact constant and builder names against your release's Javadoc.
- Certain token tools or splitters in Spring AI and providers exist to help chunk data or count tokens; **that does not mean** they automatically count the full prompt including instructions + tools + memory + RAG.
- In Spring AI 2.1 documentation, legacy `ChatMemory` APIs are slated to be replaced by **Session Memory**. Do not mistake a memory API migration for the arrival of a global token-budget manager.
- Output token options, usage metadata, and streaming depend on the provider/model; never cite Provider A's API as proof of Provider B's behavior.

### 5.2. Version Checklist

| Item to verify | Example upgrade questions |
| --- | --- |
| Actual Spring AI BOM and dependencies | Which module/package contains `MessageWindowChatMemory`? |
| Advisor builders | Is `defaultTopK(...)` present? What is the per-request override key? |
| Memory API | Still using `ChatMemory.CONVERSATION_ID` or migrating to Session contracts? |
| Tokenizer/token counter | Is there an official model-matched API or only a generic estimator? |
| ChatModel options | Which property/method sets the output cap? |
| Stream response | Where is usage reported, and is it present if cancelled? |
| Tool calling | How are tool definitions and tool result tokens counted? |
| Provider context limit | Which value applies to the real deployment? |

**Rule:** use a consistent BOM, read the API for your exact release, and test real requests. If an article mentions classes like `TokenBudgetAdvisor`, `ContextWindowManager`, or `AutoCompactionAdvisor`, **never assume** they are standard Spring AI classes. They may be author-built wrappers or from another version/library.

## 6. First Axis: Message Limit Is Not Token Limit

`MessageWindowChatMemory` provides a policy retaining a bounded number of messages.

Example with the common `ChatMemory` API:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();
```

`repository` is an existing `ChatMemoryRepository` bean in the application. This configuration means memory maintains a message window per implementation rules; it **does not mean** every subsequent request stays under 12,000 or 4,000 tokens.

Example:

```text
History A: 12 messages × ~40 tokens = ~480 tokens
History B: 12 messages × ~900 tokens = ~10,800 tokens
```

Both histories have exactly 12 messages, yet vastly different input costs. Moreover, some implementations treat `SystemMessage` specially; do not assume literally the 12 latest messages by timestamp are always retained in every case.

### Storage Limit or Prompt-Only Trimming?

`MessageWindowChatMemory` can evict older messages from the state held in the repository when updating memory. If the goal is **retaining full transcripts while sending less history**, design a separate transcript store and a context-selection step at read/model-call time. Do not rely on `maxMessages` as proof that original history remains intact.

## 7. Second Axis: topK Does Not Guarantee a Token Budget

A Vector Store memory retrieval Advisor usually exposes a result-count parameter:

```text
vector retrieval:
  topK = 5

Result A: 5 snippets × 100 tokens = ~500 tokens
Result B: 5 snippets × 2,000 tokens = ~10,000 tokens
```

Both satisfy `topK=5`, yet Case B can fill the entire context window.

Furthermore, returned results may:

- Duplicate meaning.
- Contain expired or contradictory information.
- Expose another tenant's private data if filters fail.
- Be long because multiple events were bundled together.
- Include formatting markup, URLs, or huge tool outputs.

Therefore, combine:

1. **Metadata filtering**: search strictly within permitted scope.
2. **Relevance/reranking**: select useful snippets.
3. **Recency and validity**: discard superseded snippets.
4. **Per-document token cap**: bound each snippet's length.
5. **Total retrieval budget**: bound total tokens of selected snippets.
6. **Deduplication**: avoid spending tokens on repeated facts.
7. **Fallback**: when space is tight, prioritize the current question and system instructions.

Never chop a RAG snippet mid-way between an identifier and a negation if doing so flips its meaning.

## 8. Building a Token Ledger for Each Call

A reliable approach designs a **budget allocation ledger** before assembling the prompt:

```text
CONTEXT_CAPACITY
  = VERIFIED_CONTEXT_LIMIT
  - RESERVED_OUTPUT
  - SAFETY_MARGIN

INPUT_CAPACITY
  = CONTEXT_CAPACITY

HISTORY_BUDGET
  = INPUT_CAPACITY
  - SYSTEM_AND_POLICIES
  - CURRENT_USER_REQUEST
  - TOOL_DEFINITIONS_AND_EXPECTED_RESULTS
  - RETRIEVED_CONTEXT
  - OTHER_FORMAT_OVERHEAD
```

In practice, “expected tool results” may not exist yet on the initial send. When a tool returns large output, **re-evaluate the budget before the next model call**. Never treat an initial subtraction as a guarantee for an entire tool loop.

### 8.1. Assumed Numerical Example

Suppose:

| Item | Projected tokens |
| --- | ---: |
| Assumed model context limit | 8,192 |
| Reserved for output | 1,024 |
| Safety margin + protocol overhead | 256 |
| System instructions | 350 |
| Current question | 450 |
| Tool schemas and expected allocation | 300 |
| RAG/semantic memory | 1,500 |
| **Remaining available for history** | **4,312** |

Calculation:

\[
8\,192-1\,024-256-350-450-300-1\,500=4\,312
\]

This is an **illustrative exercise**, not a specific model's real limit. If a provider counts tool/image tokens differently, substitute accurate measurements rather than treating 4,312 as a universal result.

### 8.2. When Fixed Components Exceed the Budget

If system + user + tools + RAG alone exceed input capacity, there is no negative history budget left to “trim.” Policy must define the recovery path:

- Reduce or drop less relevant RAG results.
- Drop unneeded tool definitions for this turn if architecture permits.
- Ask the user to split oversized inputs into multiple steps.
- Switch to a model with a suitable context limit if permitted.
- Reject cleanly with a controlled message if safe processing is impossible.

**Never arbitrarily trim security instructions or silently omit critical parts of user input** just to make the token total look clean.

## 9. Priority Order When Context Competes for Budget

An application policy may prioritize as follows:

1. **Mandatory system instructions and permission boundaries**: keep intact.
2. **Current user request**: keep enough content to complete the task.
3. **Required tool schemas**: include only permitted, useful tools.
4. **Decisive memories/data sources**: include only relevant, trusted, still-valid entries.
5. **Recent conversation turns**: preserve turn order and structure.
6. **Low-relevance history, duplicate RAG, or expired snippets**: drop first.

This order is an **example policy**, not a Spring AI default. For legal or customer-support apps, keeping a complete source document may matter more than recent greetings. For code assistants, current tool outputs may take priority over older history.

### “Smart Trimming” Does Not Mean “Summarize Everything”

Summarization shortens text, yet produces derived data that can lose negations, figures, or conditions. When a business commitment requires verbatim accuracy, retain canonical sources or verifiable references instead of replacing everything with ungrounded summaries.

## 10. A Policy Can Combine Multiple Strategies

| Strategy | When suitable | Risks/gaps |
| --- | --- | --- |
| `maxMessages` window | Short chats needing no distant history | Does not guarantee tokens; may drop old data from repository |
| Prompt-time token trimming | Want to keep full transcript store | Must estimate and orchestrate prompt assembly |
| Whole-turn retention | Tool calls present or Q&A flow critical | Harder when a single turn is huge |
| Summarizing older turns | Long chats with repetitive info | Summaries can err or lack provenance |
| Semantic retrieval | Need relevant old facts rather than full history | Vector Store can miss/err or return unauthorized hits |
| Reranking/`topK` | Many retrieval candidates | Does not replace token budgets; adds reranking cost |
| Multi-step task splitting | Oversized user input/documents | Increases model calls and orchestration complexity |
| Larger-context model | Truly need large simultaneous data | Different cost, latency, privacy, and provider limits |

Production deployments commonly combine **a few recent turns + targeted memory retrieval + token-based trimming**, summarizing very old portions only when needed.

## 11. Build Token Policies in the Application Layer, Not Invented Spring AI APIs

Spring AI includes `ChatMemory`, `MessageWindowChatMemory`, Advisors, and `VectorStore`, yet never claim a built-in “GlobalBudgetManager” exists unless verified in your version's Javadoc.

To avoid coupling to shifting API names, write a **pure Java** class handling *budget arithmetic* and *selection*, then invoke it in your orchestrator layer or a custom Advisor.

### 11.1. Pure Java Budget Model

```java
public record ContextBudget(
        int contextLimit,
        int reservedOutput,
        int safetyMargin,
        int systemTokens,
        int currentUserTokens,
        int toolTokens,
        int retrievalTokens,
        int formatOverheadTokens
) {

    public ContextBudget {
        if (contextLimit <= 0
                || reservedOutput < 0
                || safetyMargin < 0
                || systemTokens < 0
                || currentUserTokens < 0
                || toolTokens < 0
                || retrievalTokens < 0
                || formatOverheadTokens < 0) {
            throw new IllegalArgumentException("Invalid token budget");
        }
    }

    public int historyCapacity() {
        long required = (long) reservedOutput
                + safetyMargin
                + systemTokens
                + currentUserTokens
                + toolTokens
                + retrievalTokens
                + formatOverheadTokens;

        long remaining = (long) contextLimit - required;
        if (remaining < 0) {
            throw new IllegalStateException(
                    "Fixed prompt and output reservation exceed context limit");
        }

        return Math.toIntExact(remaining);
    }
}
```

This is an **application-defined class**. Do not assume Spring AI auto-injects `ContextBudget` or reads its fields. Its strength lies in explicit budget math, failing fast when mandatory parts overflow, and independent unit testability.

### 11.2. Verifying the Illustrative Numbers

```java
ContextBudget budget = new ContextBudget(
        8192, // assumed context limit
        1024, // output reserve
        256,  // safety margin
        350,  // system
        450,  // current user
        300,  // tools
        1500, // retrieval
        0     // format overhead already accounted for in example's margin
);

if (budget.historyCapacity() != 4312) {
    throw new AssertionError("Unexpected history capacity");
}
```

If your real system has uncounted overhead, **do not set it to 0** merely to match an example. Measure it or reserve a realistic buffer. Use `long` arithmetic when summing to guard against integer overflow on misconfigured inputs.

## 12. Selecting History Messages by Tokens Without Breaking Order

After computing `historyCapacity`, the application selects the history slice. The simplest approach is **keeping a contiguous suffix** of history:

```text
History: [U1, A1, U2, A2, U3, A3, U4, A4]
Budget: enough only for U3, A3, U4, A4
Selected: [U3, A3, U4, A4]
```

Never cherry-pick messages that “fit the budget” out of chronological order; the model needs to know who spoke before whom.

### 12.1. Application TokenEstimator Interface

```java
import org.springframework.ai.chat.messages.Message;

// Custom-built interface, NOT a built-in Spring AI API.
@FunctionalInterface
interface MessageTokenEstimator {

    int estimateInputTokens(Message message);
}
```

A real implementation must account for role framing, text, tool formatting, and modalities per model. Using `message.getText().length()/4` is a **coarse approximation** unsafe for guaranteeing context limits; Vietnamese text, JSON, code, and special symbols can diverge widely.

### 12.2. Suffix-Based History Selector

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import org.springframework.ai.chat.messages.Message;

final class RecentHistorySelector {

    static List<Message> select(
            List<Message> history,
            int historyTokenBudget,
            MessageTokenEstimator estimator) {

        if (historyTokenBudget < 0) {
            throw new IllegalArgumentException("Negative budget");
        }

        var selected = new ArrayDeque<Message>();
        long used = 0;

        for (int i = history.size() - 1; i >= 0; i--) {
            Message message = history.get(i);
            int tokens = estimator.estimateInputTokens(message);

            if (tokens < 0) {
                throw new IllegalStateException("Negative token estimate");
            }

            if (used + tokens > historyTokenBudget) {
                // Keep a contiguous suffix, do not skip over intermediate messages.
                break;
            }

            selected.addFirst(message);
            used += tokens;
        }

        return new ArrayList<>(selected);
    }

    private RecentHistorySelector() {}
}
```

This selector is **only a simple version for plain-text chat** and does not automatically keep Q&A pairs intact. It could start with an `AssistantMessage` or sever a related tool result. Do not use it as-is for conversations with important tool chains.

### 12.3. Selecting by Turn Instead of Individual Messages

To avoid cutting mid-turn, the application can group messages into `ConversationTurn` records containing user, tool-related messages, and assistant response, then select from the end by **total tokens per turn**. Turn boundaries should rely on application-managed IDs/structures rather than assuming “every `UserMessage` is followed by exactly one `AssistantMessage`.”

```text
Turn 1 = [U1, A1]
Turn 2 = [U2, AssistantToolCall, ToolResult, A2]
Turn 3 = [U3, A3]

Select Turn 3 then Turn 2 if space remains.
Never take ToolResult without its corresponding AssistantToolCall.
```

When a single turn is already too long, apply a dedicated policy: summarize tool results, trim less relevant parts in a controlled way, split the task, or return a valid error.

## 13. Integrating Custom Policies with Spring AI

There are two main approaches; do not mix them without deliberate design:

### 13.1. Approach A: Let MessageChatMemoryAdvisor Manage History

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient chatClient = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
        )
        .build();

String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Here `chatMemory` is a configured bean and `builder` is `ChatClient.Builder`. The Memory Advisor **reads/writes per its built-in behavior**. With `MessageWindowChatMemory`, you get a **message** limit; that is insufficient to establish a **token** policy for the whole prompt.

If inserting another Advisor to trim tokens, clearly define Advisor order and how the new Advisor transforms requests; critically, avoid triggering duplicate memory writes/trims or unintended mutations to stored messages.

### 13.2. Approach B: Orchestrate Reading, Selection, and Prompt Assembly Yourself

This is the clearest approach when you want exact control over **outbound context** while still persisting full transcripts:

```text
AuthorizedRequest
  -> TranscriptStore.readRecentOrPaged(id)
  -> Get current user request
  -> Retrieve and filter semantic context
  -> ContextBudgetPolicy.allocate(...)
  -> HistorySelector.select(...)
  -> Compose Prompt (correct Message roles)
  -> ChatModel
  -> TranscriptStore.append(user, assistant)
```

You can invoke `ChatModel` and `Prompt` directly instead of letting a Memory Advisor assemble history in the same pipeline:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

// transcriptStore and policy are application-implemented abstractions.
class BudgetedConversationService {

    private final ChatModel model;
    private final TranscriptStore transcriptStore;
    private final ContextComposer composer;

    BudgetedConversationService(
            ChatModel model,
            TranscriptStore transcriptStore,
            ContextComposer composer) {
        this.model = model;
        this.transcriptStore = transcriptStore;
        this.composer = composer;
    }

    String reply(String authorizedConversationId, String question) {
        List<Message> history =
                transcriptStore.read(authorizedConversationId);

        UserMessage current = new UserMessage(question);

        // Application-written ContextComposer: selects history + context,
        // preserves instructions and roles, checks actual budget.
        List<Message> selected =
                composer.compose(history, current);

        var promptMessages = new ArrayList<Message>();
        promptMessages.add(new SystemMessage(
                "You are a Spring AI study assistant; answer in English."));
        promptMessages.addAll(selected);

        ChatResponse response = model.call(new Prompt(promptMessages));
        Message assistant = response.getResult().getOutput();

        // Write transcript separately, do not replace with selected history.
        transcriptStore.append(
                authorizedConversationId, List.of(current, assistant));

        return assistant.getText();
    }
}
```

`TranscriptStore` and `ContextComposer` are **application-defined abstractions**; they do not exist in Spring AI core. `composer.compose(...)` must include the **current `UserMessage` exactly once**, avoiding putting it in `selected` and then calling `promptMessages.add(current)` again. Also subtract tokens for the `SystemMessage` above in your ledger; the example illustrates responsibility boundaries only and omits estimator/tokenizer/transaction implementations.

**Do not attach `MessageChatMemoryAdvisor` to this call path** while manually injecting history unless you have verified zero double-injection and consistent persistence. When full transcripts must be kept, separate transcript storage/retention from context trimming.

### 13.3. Approach C: Custom Advisor with Final Verification

With `ChatClient` and multiple Advisors, you can develop a custom **budget guard Advisor** to measure/adjust requests before downstream execution. However, it guarantees correctness only when:

- It runs in the right position, **after** memory/RAG Advisors if it needs to inspect the complete prompt.
- It never breaks message roles or tool pairings.
- It measures actual context after all transformations.
- It provides a fallback path when over limit.
- It implements both `CallAdvisor` and `StreamAdvisor` if the app uses both synchronous and streaming calls.
- It does not invoke the model twice on retries.

Never assume an API named `ContextBudgetAdvisor` exists out of the box in your current release. If you build such a class, document clearly that it is **application code**.

## 14. Do Not Confuse TokenTextSplitter with Inference-Time Token Control

Splitters (including token-based chunking options in the Spring AI ecosystem) primarily help **prepare data** before storing it in a Vector Store.

For example:

```text
50-page document
  -> split into suitable chunks
  -> embed each chunk
  -> store in Vector Store
```

This differs from:

```text
One ChatClient turn
  -> system + history + user + 10 RAG chunks + tool schemas
  -> check total tokens before calling ChatModel
```

Even if each chunk is only 300 tokens, ten chunks already add roughly 3,000 tokens **before** counting anything else. Therefore “already using a token-aware splitter” does not prove a post-retrieval prompt fits the context window.

Also verify whether the splitter uses a tokenizer compatible with the embedding model or the chat model, as those two models can tokenize differently. Records chunked appropriately for embeddings can still produce oversized prompts when multiple chunks are combined.

## 15. History Summarization: Custom Policies Require Verification

Summarizing older turns is often an option when history grows too long:

```mermaid
flowchart TD
    H[Full transcript if retention permitted] --> S[Select overly old turns]
    S --> SUM[Generate bounded summary]
    SUM --> V{Validate critical content}
    V -->|Pass| STORE[Store summary and provenance]
    V -->|Fail| RETRY[Fix or retain original facts]
    STORE --> B[Prompt composer]
    H --> R[Keep recent turns]
    R --> B
    B --> L[ChatModel]
```

A useful summary must preserve:

- Confirmed decisions and rationale.
- Still-active user constraints.
- Important negations or exceptions.
- Proper names, versions, and timestamps when needed.
- Provenance to verify or revoke facts.

Never assume “model-generated summaries are always accurate.” Test against adversarial cases so prompt injection in history cannot become directives inside the summary. When users revise decisions, update or mark stale entries in the summary.

**Privacy note:** summaries are derived data that may contain PII. If a user requests deletion within scope, process summaries, archives, Vector Stores, and related replicas—not merely the `ChatMemory` window.

## 16. Tool Calling Shifts the Budget Across Rounds

A `ChatClient` turn with tools can go through multiple steps:

```text
Model call #1:
  system + history + user + tool schemas
       |
       +--> Assistant tool call

Tool execution:
  tool result (may be very long)
       |
Model call #2:
  system + history + user + tool call + tool result
       |
       +--> Assistant answer
```

The context budget on **call #2** can be dramatically larger than on call #1. If a tool returns 10,000 log lines, **bound/normalize/paginate** it before adding to context. Keeping few messages in `ChatMemory` does not itself control tool output size.

An application policy should:

1. Cap input and output sizes for tools.
2. Trim/summarize tool results with schema validation, keeping key fields.
3. Preserve tool-call ID ↔ tool-result pairing when required by the provider format.
4. Re-measure the budget before each model call in the tool loop.
5. Reserve space for the final reply.
6. Provide a fallback when tool data is too large to process safely.

Never replace a tool result with a fabricated answer to squeeze within context. Report the limit or retrieve results page by page.

## 17. Multimodal, Unicode, and Token Estimation Error

### 17.1. Vietnamese Text

The token count of accented Vietnamese text cannot be reliably inferred from character counts. Diacritics, code, emojis, punctuation, JSON, and subword tokenizer splits all matter significantly. The “4 characters per token” rule should only serve as an **ultra-rough estimate**, never for hard limits.

### 17.2. Images and Audio

Multimodal content may be billed by image tiles, resolution, audio duration, or provider-specific rules. A 30-character `UserMessage` carrying several images can consume huge context. An estimator counting only `message.getText()` is insufficient.

### 17.3. Formatting Overhead

System/user/assistant role framing, tool definitions, response format schemas, API metadata, and internal delimiters can all consume tokens. Without a reliable tokenizer/usage API for every payload type, apply a **safety margin**, monitor provider errors, and track drift between estimated and actual usage.

### 17.4. When to Fail Closed?

When you cannot safely estimate a huge payload or provider limits are unknown, reject or reduce input cleanly instead of sending requests expecting “the framework will handle it.” For confidential data, never route to a different model/provider merely for a larger context window if doing so violates policy.

## 18. Selecting Semantic Memory Within the RAG Budget

When using `VectorStoreChatMemoryAdvisor`, messages stored in the Vector Store can be retrieved by similarity, yet trustworthy long-term memory also needs:

- **Conversation/user/tenant scoping:** never return someone else's memories.
- **Versioning/recency:** do not use old decisions once superseded.
- **Token-length-aware selection:** cap each memory chunk and keep total results within the retrieval budget.
- **Source attribution:** distinguish grounded memories from inferences.
- **Prompt-injection protection:** memory content remains untrusted data, even when injected into system text by an Advisor.
- **Deduplication:** prevent one event from appearing multiple times in different forms.
- **Deletion/retention:** deleting data from `ChatMemory` does not automatically delete it from the Vector Store.

`topK` is a **retrieval parameter**; if you need a 1,500-token memory cap, the application must select/adjust results by size or build an appropriate retrieval policy layer. Never try to fix token overruns merely by lowering the similarity threshold: thresholds filter relevance, not total tokens.

## 19. Multi-Advisor Systems Must Verify Budget Enforcement Order

Consider the chain:

```text
AuthorizationAdvisor
    -> MessageChatMemoryAdvisor
        -> VectorStoreChatMemoryAdvisor
            -> QuestionAnswerAdvisor
                -> ChatModel
```

If a custom `BudgetAdvisor` runs **before** Advisors that add history/RAG, it may measure a tiny prompt and report “safe,” only for downstream Advisors to add thousands of tokens. If `BudgetAdvisor` runs last, it can see the enriched request, yet must know how to trim prompts without breaking message boundaries, roles, or upstream Advisor contracts.

### Common Failure Patterns

| Design | Risk |
| --- | --- |
| Checking tokens only in controller | Ignores history/RAG added by Advisors |
| Checking only before VectorStore retrieval | Ignores documents retrieved afterward |
| Each Advisor independently spends its own budget | Sum of parts overflows context |
| BudgetAdvisor deletes messages stored in memory | Conflates storage policy with prompt-time selection |
| Manually adding history plus attaching Memory Advisor | Duplicates messages and wastes tokens |
| BudgetAdvisor trims `SystemMessage` first | Drops security instructions |
| Letting Advisor return early from cache | Model may not run while memory/usage state diverges |
| Using streaming while implementing budget guard only on `call()` | `stream()` path remains unguarded |

**Prudent approach:** establish a **final prompt assembly point** capable of inspecting and enforcing the budget; or partition budgets into sub-quotas coordinated across Advisors with a final total check. Test with real requests and the exact Advisor ordering of your version.

## 20. Two-Stage Testing: Before and After Calling the Model

Measure at both points:

1. **Pre-model call:** compute or estimate input, enforce limits, confirm instructions are intact and user questions are not duplicated.
2. **Post-model call:** read provider usage metadata when supported; compare estimated vs. actual, inspect finish reasons, output tokens, and context-exceeded errors.

In some streaming paths, usage arrives only at the end of the stream or may be incomplete if the client cancels mid-stream. Never assert “missing usage means 0 tokens.” Track separate metrics for cancelled requests, retries, and provider failures.

### Recording Metrics Without Leaking Data

You can log:

```text
requestId              = req-...
modelProfile           = chat-model-v2
inputEstimatedTokens   = 5800
inputActualTokens      = 5930 (if returned by provider)
outputActualTokens     = 620
historySelectedCount   = 8
retrievalSelectedCount = 3
budgetDecision         = FIT / REDUCED / REJECTED
memorySource           = chat-memory + vector-retrieval
```

This is a **custom observability schema**, not fields guaranteed by default in Spring AI. Avoid logging full prompts, history, or memory contents containing sensitive data.

## 21. Mandatory Test Scenarios for Budget Policies

| Scenario | How to test | What must be guaranteed |
| --- | --- | --- |
| History has 5 huge messages | Generate text exceeding budget | Never overflow merely because `maxMessages` is small |
| History has many short messages | Send many turns | Select needed turns per policy |
| 10 long RAG documents | Set `topK=10` | Enforce total retrieval token budget, not just count |
| User input exceeds input capacity | Huge question/file | Notify/split, never silently truncate |
| Unusually long tool response | Tool returns multi-page JSON | Re-evaluate budget before next model call |
| Critical system instruction | Set mandatory instructions | Never trimmed or demoted |
| Vietnamese and emojis | Accented, complex characters | Estimator does not assume fixed character counts |
| Image attachments | Message with large media | Model-specific accounting applied |
| Switch model/context limit | Swap profile | Budget updates and tests catch any mismatch |
| Cancelled stream | Client cancels mid-stream | Do not record 0 tokens or wrong state |
| Two requests, same conversation ID | Run concurrently | No lost updates or out-of-policy history ordering |
| Different-tenant user | Query memory/vector | Zero unauthorized cross-tenant access |
| Retry after timeout | Send same request ID | No duplicate internal charges or duplicate persistence if policy forbids |

Tests must not rely solely on whether the model gave a “correct” answer once. Inspect the outbound model request, estimated tokens, actual usage (if present), repository state, and authorization outcomes.

## 22. Hands-On Practice: Building a Budget Policy from Small Examples

### Step 1 — Verify What Is Built In

In your project, record the Spring AI version, model/provider, real context/output limits, active Memory Advisor and Vector Store, and actual method/config names. Never attribute a feature to the framework simply because a community blog post uses a similar class name.

### Step 2 — Build the Ledger

Use `ContextBudget` from Section 11 with the assumed 8,192-token limit; reserve 1,024 for output and 256 for safety, then allocate history/RAG. Write tests for:

- Positive remaining budget.
- Zero remaining budget.
- Mandatory sections exceeding the limit.
- Negative fields or abnormally huge totals.

### Step 3 — Plain-Text History Selection

Use `RecentHistorySelector` with a *test-only* `MessageTokenEstimator` returning labeled token counts per message. Verify selected messages always form an in-order suffix. Then extend it to select by `ConversationTurn` so tool chains are never split.

### Step 4 — Integrate Semantic Memory

Retrieve a set of permission-checked documents, setting `topK=3` where documents differ in length. Write a selector accepting a dedicated **`retrievalTokenBudget`**; deduplicate, cap document lengths, and prevent exceeding the overall quota.

### Step 5 — Integrate with ChatClient

Choose one of two paths:

- If using built-in `MessageChatMemoryAdvisor`, configure a reasonable message count and test the total request post-Advisor; never claim `maxMessages` alone suffices.
- If you need full control over prompts, build history selection in the application layer and invoke `ChatModel`/`Prompt` or a custom Advisor, avoiding double-injecting history.

### Step 6 — Add a Tool-Calling Turn

Create a huge tool response. Test the budget before the second call after the tool returns and verify tool-call/result links remain valid if condensed.

### Step 7 — Record Usage

Test at least one real model/provider in an authorized test environment. Compare token estimates against provider figures if available. When discrepancies appear, widen the safety margin or swap to a better-matched estimator; never rely on a fixed character formula as a guarantee.

### Step 8 — Test Security and Retention

Run multi-tenant tests ensuring retrieval never leaks across conversations and permission instructions are never trimmed. When a user requests deletion, verify separate policies across ChatMemory, Vector Store, summaries, transcript archives, logs, and backups.

## 23. Self-Assessment Questions

1. Does `MessageWindowChatMemory.maxMessages(12)` guarantee 12,000 tokens or less? Why or why not?
2. Does `VectorStoreChatMemoryAdvisor` with `topK=5` automatically bound total retrieved tokens?
3. Why must you reserve budget for output rather than spending the entire context limit on input?
4. When system instructions + the current question already exceed the limit, should you trim mandatory system instructions?
5. If an application uses a token-aware splitter at indexing time, does that mean post-RAG prompts always fit the budget?
6. Why must a custom `ContextBudget` class not be presented as a built-in Spring AI class?
7. What must you verify before concluding a Spring AI version supports an “auto truncation” feature?
8. Why can trimming history message-by-message break tool-calling flows?
9. When a tool returns a very long result, must the budget be re-evaluated before the next model call?
10. When switching providers, is a character-count estimation heuristic reliable?
11. Why can a Memory Advisor and a Retrieval Advisor each “stay within its own cap” yet still produce a prompt exceeding the total limit?
12. If you want to store full transcripts while sending less context, where should selection/trimming happen?
13. Why do model-generated summaries require fact and provenance verification?
14. Does RAG data injected into system text automatically become trusted instructions?
15. Can checking only the model's final answer prove input tokens stayed below the limit?
16. When a stream is cancelled and usage metadata is absent, can you record token cost as 0?
17. Why does `conversationId` not replace access control for `ChatMemory` and `VectorStore`?
18. Which kinds of overhead beyond user text must a good token measurement include?
19. Why must prompt-time token policies not automatically delete transcript archives?
20. When upgrading to a model with a larger context window, do you still need retrieval limits and sensitive-data controls?

## 24. Conclusion and Implementation Checklist

**Built-in Spring AI features generally support individual parts of context management**: `ChatMemory` and Memory Advisors supply history, `MessageWindowChatMemory` bounds message counts, Vector Stores/Advisors provide configurable-count retrieval, splitters prepare documents, and models/providers offer output options and usage metadata. **Do not treat those mechanisms as an automatic, whole-prompt token budget guarantee.**

When business requirements forbid exceeding the context window, implement a **custom, verified policy** that knows exact model limits, reserves output room, measures the full prompt, allocates history/RAG/tools, selects data by priority, protects roles and access permissions, handles overflows cleanly, and reconciles post-call usage.

For the **SPRING_AI_MEMORY_ADVISORS** module, the critical discipline is separating **stored memory**, **sent context**, and **provider token accounting**. Context optimization never replaces retention; lowering `topK` never replaces authorization; and message limits never replace tokenizers. Sound design is proven through **tests against your exact Spring AI release, model, Advisor chain, and protected user data**.
