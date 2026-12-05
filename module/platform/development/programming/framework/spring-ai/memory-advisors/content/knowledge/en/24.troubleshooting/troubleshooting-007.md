# Context Window Exceeded Even Though maxMessages Is Capped

You configured **MessageWindowChatMemory.maxMessages(10)**, yet your Spring AI application still intermittently hits “context length exceeded”, “request too large”, runs out of room for the answer, or has to resend a shorter prompt. This is not necessarily a bug in **ChatMemoryRepository**. **Ten messages do not mean ten short paragraphs, and certainly do not equal a token limit.** A single one of those ten messages can carry tens of thousands of tokens; beyond history, ChatClient also sends system instructions, the current question, RAG results, tool schemas, tool responses, and multimodal content.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. In this module, we learn how to manage context with **ChatMemory**, **ChatMemoryRepository**, and **ChatClient**-attached **Advisors**; practice message windows, semantic memory via **Vector Store**, and control privacy, cost, and consistency. This lesson covers **why the context window can still overflow when maxMessages is bounded**, how to identify token-consuming sources, distinguish pipeline limits, and design regression-tested safeguards.

> **Guiding conclusion:** `maxMessages` is a **message-count policy** for one memory mechanism; the `context window` is the **capacity limit enforced by the model/provider on the request**. You must inspect the **entire request reaching ChatModel**, including additions from Advisors and tools, rather than merely calling `chatMemory.get(conversationId).size()`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **message** count, **turn** count, **token** count, **context window** capacity, **output** limits, and **storage memory**.
2. Explain why **one very long message** can still overflow context even when `maxMessages=1` or `maxMessages=4`.
3. Identify every context contributor: **system prompt, ChatClient templates, memory, user input, RAG, semantic memory, tool definitions/results, media**, and provider overhead.
4. Pinpoint whether a failure occurs in **input request**, **output reservation**, **tool loop**, **retrieval**, or **model configuration**.
5. Use a fake **RecordingChatModel** to capture the `Prompt` at the ChatModel boundary without calling an LLM service.
6. Build a **token budget table** with safety margin and output reserve, distinguishing estimated tokens from provider-measured tokens.
7. Set caps on **RAG chunks, long documents, tool outputs, prompt templates**, and user content.
8. Apply **token/turn-aware trimming**, summarization/compaction, and selective retrieval without breaking Message or tool-event structure.
9. Explain the differences between **legacy MessageWindowChatMemory** and **Session Memory / TokenCountTrigger** in Spring AI 2.1.
10. Write tests reproducing overflow with huge messages, verifying conversation ID isolation, and validating fixes.
11. Set up metrics, **graceful degradation**, and data-protection rules when debugging prompts.

Prerequisites: Java, Spring Boot, ChatClient, ChatMemory, Message types, basics of tokenization, RAG/Vector Store, and tool calling.

### 1.1. Version Scope and Dependencies for Examples

Examples use Spring AI 2.0/2.1 ChatClient/ChatModel and legacy ChatMemory APIs. In Maven, you need the Spring AI BOM along with the ChatClient dependency (e.g., **spring-ai-client-chat**) and corresponding Memory modules; RAG sections add **spring-ai-rag**; Java tests use **JUnit Jupiter/AssertJ** or Spring Boot Starter Test. Session Memory 2.1 sections use **spring-ai-session-advisor** and the chosen session repository. Avoid mixing Spring AI artifacts from different release lines.

**No LLM provider or API key is needed** for tests using RecordingChatModel and InMemoryChatMemoryRepository; verifying real token usage and model context limits requires a sandbox provider or a token-counting tool supported by that model. On Spring AI 2.1+, prefer designing new features on **Session Memory** rather than building fresh on the deprecated ChatMemory API.

## 2. Message Window and Model Context Window Are Two Different Limits

Suppose:

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(4)
        .build();
~~~

Here **4** is the number of messages the memory policy tries to retain, **not** 4,000 tokens, 4 KB, or four conversation turns. One message can be a single line, a full documentation chapter, or a massive JSON payload.

| Limit | Unit | Effect | What it does not solve |
|---|---|---|---|
| `maxMessages(4)` | Message | Evicts older messages per window policy | Does not measure tokens inside each message |
| Session `lastTurns(4)` | Conversation turn | Retains complete turns | A single turn can contain huge token counts |
| Session `lastEvents(20)` | Session event | Retains a slice of the active view | May still exceed context if an event is huge |
| Session `tokenBudget(4000)` | **Estimated** tokens | Selects active view within budget | Does not automatically cover external RAG/tool context |
| Model context window | Tokens/provider-specific units | Caps total content the model can process | Does not automatically prune stored memory |
| Maximum output tokens | Output tokens | Caps how much the model may generate | Does not shrink history, RAG, or current question |
| Storage TTL/retention | Time | Manages data lifecycle in the store | Does not directly cap tokens in a single prompt |

### 2.1. Example: Four Messages of Very Different Lengths

~~~text
Message 1 — SYSTEM:  1,100 tokens
Message 2 — USER:       90 tokens
Message 3 — ASSISTANT: 120 tokens
Message 4 — USER:   13,000 tokens (pasted a large log file)

Estimated text total: 14,310 tokens
~~~

Even with only four Messages in the window, a model whose context limit is smaller than that sum will reject the request. Adding retrieved documents and output reserves increases the pressure further.

**Note:** these numbers are illustrative, not measurements from a specific provider. Tokens do not map to words, characters, or bytes by a fixed ratio. Each model/tokenizer, natural language, JSON, code, Unicode character, image, and tool follows its own rules.

### 2.2. “Messages Saved in DB” Is Not “Messages Sent to Model”

~~~mermaid
flowchart TD
    R[("ChatMemoryRepository")] --> W["MessageWindowChatMemory<br/>maxMessages = 4"]
    W --> A["MessageChatMemoryAdvisor"]
    S["ChatClient defaultSystem / .system"] --> P["Final Prompt"]
    U["Current User input"] --> P
    A --> P
    V["RAG + Vector memory"] --> P
    T["Tool definitions / responses"] --> P
    M["Media / template / formatting"] --> P
    P --> L["ChatModel + provider context limit"]
~~~

Do not read this diagram as a promise that every component becomes its own separate `Message`. RAG can append documents inside a USER or SYSTEM message; tool schemas can live inside **model options**, while images/audio have dedicated structures. Consequently, **merely counting final Messages is insufficient to estimate request size**.

## 3. Common Causes of Context Overflow Despite Low maxMessages

### 3.1. A Single Overly Long Current Question

Users can paste:

- a server log file with tens of thousands of lines;
- an entire PDF extracted into plain text;
- a stack trace plus source code across multiple classes;
- a multi-megabyte JSON response;
- a historical message containing a long reply previously generated by the model.

`MessageWindowChatMemory` cannot “split” one UserMessage into smaller pieces and drop half its content by tokens. **A single message alone can exceed the limit.** If the user input already exceeds the cap, raising or lowering `maxMessages` will not fix it.

### 3.2. SystemMessage Is Preserved With Priority

Per Spring AI docs, **MessageWindowChatMemory retains `SystemMessage`s** per its implementation policy while performing **turn-boundary** eviction. Beyond system messages saved in memory, `ChatClient.defaultSystem(...)` or `.system(...)` can also produce system prompts **outside the memory list**.

Example:

~~~text
Memory window:       3 short messages
ChatClient system:    2,000 tokens of role/policy rules
User input:           4,500 tokens
RAG:                  2,200 tokens
~~~

The overflow can stem from **system + user + RAG**, unrelated to memory message count. **Never blindly delete system instructions to save tokens**; first trim duplicates and non-essentials, and separate reference material from true policy instructions.

### 3.3. RAG Retrieves Few Documents, Yet Each Chunk Is Huge

With `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor`, `topK(3)` only states **at most three Documents** are returned by the retriever—not that each Document is capped at 300 tokens.

~~~text
topK = 3
Chunk A = 2,800 tokens
Chunk B = 3,600 tokens
Chunk C = 4,200 tokens
RAG total ≈ 10,600 tokens, before any other messages
~~~

Raising `similarityThreshold` or lowering `topK` limits Document count, **not per-chunk length**. You also need **chunk-size limits at ingestion**, **post-processing/compression**, a **RAG token budget**, and provenance-preserving policies.

### 3.4. Semantic Memory Injects Long Snippets

`VectorStoreChatMemoryAdvisor` retrieves similar conversation snippets and inserts them into a **text system message**. When combining **both MessageChatMemoryAdvisor and VectorStoreChatMemoryAdvisor**, an app can accidentally insert **duplicate content**: a passage both sits in the recent window and is retrieved as semantic memory.

Rule: define **which Advisor owns which source**, use metadata/source IDs to deduplicate where appropriate, and cap the semantic-memory budget. **Similarity search does not automatically keep total prompt size small.**

### 3.5. Tool Definitions and Tool Results

A single call may send to the model:

- names, descriptions, and **JSON schemas** of many tools;
- arguments and tool-call messages within a round;
- huge DB, HTTP, or file outputs;
- combined responses across multiple tools.

Application-supplied **ToolContext** for backend use is not shown to the model as arguments, yet **tool definitions/schemas and tool result contents** contribute to context. With `ToolCallingAdvisor`, multiple tool rounds grow data across internal requests; a single oversized tool output can push the next round over the limit even when the user's input was tiny.

### 3.6. Multimodal Content

Images, audio, video, and attachments may be tokenized/priced by providers differently from plain text. A Prompt with a few lines of text plus high-resolution images **cannot be sized by `getText().length()`**. Use estimators and provider docs covering those media types, plus a safety margin.

### 3.7. Duplicate History From Advisor Configuration

Several scenarios:

1. Memory Advisor was registered via `defaultAdvisors(memoryAdvisor)`.
2. Each `prompt()` call adds the **same Memory Advisor** a second time.
3. Or the caller concatenates history into `.user(...)` while the Memory Advisor also inserts history.
4. Or a custom Advisor duplicates USER/System text while forwarding the request.

In those cases, the **memory repository still has few messages**, yet the Prompt reaching the model holds the same history **two or more times**. Inspect the final Prompt rather than relying on repository size.

### 3.8. Model or Output Settings Differ From Expectations

Even when the prompt itself isn't huge, a request can overflow when factoring in **output reservation**, or fail due to a **provider-specific limit**:

- the selected model's context window is smaller than assumed from docs;
- input, output, and total context limits differ;
- output reserve/max tokens is set too high relative to remaining room;
- reasoning budget or model-specific caps apply;
- schema/role/formatting token overhead differs from offline tokenizers.

**Do not confuse** “max output tokens reached” with “input prompt too long”. The former may simply truncate the generated answer at the output cap; the latter rejects the request before the model generates tokens.

## 4. Read the Error Message Properly Before Changing Config

Not every HTTP 400, 413, or “too long” error shares the same root cause. Providers and Spring AI versions format errors differently; read the **error class, provider code, request ID, and limits reported in the response**.

| Symptom | Hypothesis to verify | First investigation step |
|---|---|---|
| “context length exceeded” / “maximum context length” | Input + output reserve exceeds model limit | Capture final Prompt size, model ID, output budget |
| “input tokens exceed limit” | Input alone exceeded the limit | Measure input with model/provider tokenizer |
| “maximum output tokens” / finish reason length | Model stopped at output cap | Inspect output cap and generated response |
| HTTP 413 “Payload Too Large” | HTTP body or gateway size too large | Inspect reverse proxy, upload limits, request bytes |
| Timeout after a long tool result | Slow tool/backend/model or long tool loop | Count tool rounds, measure result size and latency |
| Fails only with image/audio | Multimodal payload exceeded limit | Check media type, resolution, provider token accounting |
| Fails only with RAG | Retrieved context oversized or duplicated | Count chunks, sizes, sources, post-processing |
| Fails after 10–20 turns | Accumulated history or summary | Compare previous vs. failing Prompt; check real window |
| Fails only for one tenant/project | Huge documents or different permissions/retriever | Compare prompt stats by scope without printing raw data |

### 4.1. Never “Fix” Every Error by Increasing maxTokens

In several APIs, `maxTokens`/output limits specify the **maximum generated output tokens**, not extra room for input. **Raising the output cap increases the reserved budget**, making long prompts even harder to fit into context. Property names vary by provider and version, so check the exact `ChatOptions` API for your model.

### 4.2. Larger Context Does Not Automatically Mean Better Recall

Even when a provider permits huge prompts, stuffing all history in at once causes **high cost, high latency, noisy context, and worse evidence selection**. Selective reduction usually beats upgrading to a larger context window merely to keep low-value passages.

## 5. Layer-by-Layer Diagnostic Workflow

~~~mermaid
flowchart TD
    E["Provider reports context/input too large"] --> M["Confirm model + real limits"]
    M --> C["Capture final Prompt at ChatModel boundary"]
    C --> G["Break down system, history, user, RAG, tool, media"]
    G --> Q{"Which source dominates?"}
    Q -->|"Current user"| U["Cap input / chunk / workflow"]
    Q -->|"History"| H["Token-aware trim / summarize / compaction"]
    Q -->|"RAG"| R["Chunking, topK, post-process, dedup"]
    Q -->|"Tool"| T["Cap schemas, outputs, tool rounds"]
    Q -->|"System / template"| S["Deduplicate text, preserve policies"]
    Q -->|"Output reserve / model"| O["Adjust output cap or pick fitting model"]
    U --> B["Recalculate budget + regression test"]
    H --> B
    R --> B
    T --> B
    S --> B
    O --> B
~~~

### 5.1. Step 1 — Pin Down the Failing Pattern

Record **model ID**, Spring AI version, request mode (`call()` vs. `stream()`), Advisor names and `getOrder()`, tool call count, test conversation ID, and failure point. If the bug appeared in one real conversation, **never use a real conversation containing PII as a test fixture**. Build a synthetic test case matching size and structure.

### 5.2. Step 2 — Observe Right Before ChatModel

`chatMemory.get(id)` reflects only memory state, **not the full request**. A more reliable boundary:

~~~text
ChatClient + all Advisors
          ↓
    ChatModel interface
          ↓
    Provider adapter
~~~

Place a fake/spy at the **ChatModel interface** to capture **`Prompt.getInstructions()`** and relevant options. Never inspect before Memory/RAG Advisors and mistake that for the final Prompt.

### 5.3. Step 3 — Isolate Sources Instead of Guessing From the Total

In a test environment, run controlled comparisons:

1. User + system only, **no memory, no RAG, no tools**.
2. Add Memory Advisor.
3. Add RAG/semantic memory.
4. Add tool definitions and mock tool results.
5. Add equivalent media if applicable.

Size deltas across configurations expose the source of bloat. **Never test by disabling ACLs or system policies in production**, and never strip security controls just to squeeze a request past the provider.

### 5.4. Step 4 — Verify Which Model Actually Receives the Request

An app can route to different models by tenant, profile, fallback, or provider router. If a developer thinks a large-context model is active while runtime routes to a smaller-context model, reducing `maxMessages` is only a band-aid.

Verify the **actual model/deployment/region/API version**, input limit, output limit, and media/schema accounting for the invoked config. Never rely on model names in comments or READMEs.

## 6. Capturing the Final Prompt With a Fake ChatModel

To verify **without calling a real LLM**, keep the **real ChatClient and Advisors** while swapping ChatModel for a fake that records every Prompt. This reveals whether history was inserted, whether RAG injected documents into text, and whether a huge UserMessage reached the model intact.

### 6.1. Creating RecordingChatModel

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;

public final class RecordingChatModel implements ChatModel {

    private final CopyOnWriteArrayList<Prompt> prompts =
            new CopyOnWriteArrayList<>();

    @Override
    public ChatResponse call(Prompt prompt) {
        prompts.add(prompt);
        return fixedResponse();
    }

    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        return Flux.defer(() -> {
            prompts.add(prompt);
            return Flux.just(fixedResponse());
        });
    }

    public List<Prompt> recordedPrompts() {
        return List.copyOf(prompts);
    }

    private static ChatResponse fixedResponse() {
        return new ChatResponse(List.of(
                new Generation(new AssistantMessage("FAKE-OK"))));
    }
}
~~~

**How it works:** the fake returns `FAKE-OK`, while capturing every Prompt passed into `ChatModel.call(Prompt)`. `stream(Prompt)` uses `Flux.defer` so capture happens when a subscriber actually runs the stream branch. The fake makes no network calls and generates no real tokens.

When testing a Memory/RAG pipeline, **never have the fake add history or shorten the Prompt itself**. Its job is observing *Advisor output*, not hiding bugs so tests pass.

### 6.2. Building ChatClient With a Low Window Yet Huge Input

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository repository =
        new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(2)
        .build();

RecordingChatModel fake = new RecordingChatModel();
ChatClient client = ChatClient.builder(fake)
        .defaultSystem("You are an assistant explaining Spring AI errors.")
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String hugeInput = "SYNTHETIC-DATA-".repeat(10_000);

client.prompt()
        .user(hugeInput)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, "conv-large-001"))
        .call()
        .content();
~~~

This setup snippet sits inside a test method, not a standalone Spring Boot app. **`hugeInput` is strictly synthetic data** forcing a large text payload; it carries no linguistic meaning or 1:1 token correspondence with any real provider.

### 6.3. Measuring Message Count and Text Length on the Prompt

~~~java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.Prompt;

Prompt captured = fake.recordedPrompts().get(0);

List<Message> instructions = captured.getInstructions();

long userMessageCount = instructions.stream()
        .filter(m -> m.getMessageType() == MessageType.USER)
        .count();

int textCharacters = instructions.stream()
        .map(Message::getText)
        .filter(Objects::nonNull)
        .mapToInt(String::length)
        .sum();

System.out.println("messageCount=" + instructions.size());
System.out.println("userMessageCount=" + userMessageCount);
System.out.println("textCharacters=" + textCharacters);
~~~

**Never print Prompt contents to the console**. This example logs only **counts and lengths**, containing zero user data. In CI/production, emit aggregate metrics and enforce a policy against logging raw prompts.

**Distinguish:**

- `instructions.size()`: Message count in the Prompt seen by the fake.
- `textCharacters`: total Java character length, **not tokens**.
- `captured.getOptions()`: holds request/model options; may include tool definitions or provider output caps.
- Media/audio/video or tool schemas **are not fully captured** by `Message.getText()`.

Thus this is a **structural analysis step**, not a final reliable measurement of context tokens.

### 6.4. Comparing Deltas Across Advisors

Create two test ChatClients using the same fake type:

~~~text
A: ChatClient + Memory Advisor
B: ChatClient + Memory Advisor + RAG Advisor
~~~

Given identical USER text and valid memory state, capture the Prompt for each option and compare total text length, Message types, and document markers. If B is far larger, **RAG is the delta source**. If A is already huge, check system, history, or user input.

**Never reuse one repository sequentially for A then B without resetting**: call A writes new messages, making B's baseline inconsistent and skewing conclusions.

## 7. Budgeting Tokens Instead of Only Counting Messages

A practical approach is allocating a budget before ChatModel sends a request. Given a model with context window `C`, plan for:

\[
T_\text{input} + T_\text{output-reserve} + T_\text{safety} \le C
\]

Where **input** may comprise:

\[
T_\text{input} \approx T_\text{system}
+ T_\text{history}
+ T_\text{user}
+ T_\text{RAG}
+ T_\text{semantic-memory}
+ T_\text{tools}
+ T_\text{media}
+ T_\text{provider-overhead}
\]

**This is a budgeting model**, not an exact formula every provider evaluates identically. Some providers enforce independent input and output caps, and reasoning/media types have special accounting. Check your actual model rather than using a generic formula to override provider limits.

### 7.1. Budget Example for an 8,192 Context

| Component | Assumed tokens | Notes |
|---|---:|---|
| System + prompt template | 1,200 | Fixed instructions |
| History (even just a few Messages) | 1,700 | Long messages |
| Current user input | 2,800 | Pasted log/source |
| RAG documents | 2,100 | Several chunks |
| Tool definitions + results | 500 | Schemas and tool text |
| Output reserve | 1,200 | Room for reply generation |
| Safety margin | 300 | Overhead / estimation error |
| **Projected total** | **9,800** | **Exceeds 8,192 by 1,608** |

Totals in this table are **illustrative arithmetic**, not specs for a specific Spring AI model. Even with `maxMessages=4`, the system must **trim at least ~1,608 estimated tokens**, and ideally more for safety headroom.

### 7.2. Allocating Budget by Priority

A revised plan:

| Component | Target budget |
|---|---:|
| System + mandatory policies | 1,200 |
| Selective/summarized history | 800 |
| Split/scoped user input | 1,200 |
| Truly relevant RAG snippets | 1,000 |
| Tool definitions/results | 400 |
| Output reserve | 1,200 |
| Safety margin | 300 |
| **Total** | **6,100** |

This leaves **2,092** tokens of headroom under an assumed 8,192 context, reducing risk when token estimators are imprecise or requests carry extra metadata.

**Safety priority:** never drop system policies, tenant filters, or tool confirmation checks to save tokens. First trim irrelevant RAG snippets, duplicated history, verbose tool outputs, and inputs that can be processed in chunks.

### 7.3. Java: A Pure Budget Calculator

~~~java
public record ContextBudget(
        int contextLimit,
        int outputReserve,
        int providerOverheadReserve,
        int safetyMargin) {

    public ContextBudget {
        if (contextLimit <= 0
                || outputReserve < 0
                || providerOverheadReserve < 0
                || safetyMargin < 0) {
            throw new IllegalArgumentException(
                    "Invalid context budget");
        }
        if ((long) outputReserve
                + providerOverheadReserve
                + safetyMargin >= contextLimit) {
            throw new IllegalArgumentException(
                    "No room for prompt input");
        }
    }

    public int availableInputTokens() {
        return contextLimit
                - outputReserve
                - providerOverheadReserve
                - safetyMargin;
    }

    public boolean fits(int estimatedInputTokens) {
        return estimatedInputTokens >= 0
                && estimatedInputTokens <= availableInputTokens();
    }
}
~~~

This record performs **pure arithmetic budgeting**. The hard part is obtaining reliable `estimatedInputTokens` matching the model/tokenizer and full request. Never rely on `text.length()/4` as a guaranteed check; character-to-token ratios swing wildly across Vietnamese, source code, emojis, JSON, and providers.

### 7.4. Budget Unit Test

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

class ContextBudgetTest {

    @Test
    void reservesOutputAndSafetyBeforeAdmittingInput() {
        ContextBudget budget =
                new ContextBudget(8192, 1200, 300, 300);

        assertThat(budget.availableInputTokens())
                .isEqualTo(6392);

        assertThat(budget.fits(6392)).isTrue();
        assertThat(budget.fits(6393)).isFalse();
    }
}
~~~

This tests the **allocation math**, not a guarantee that 6,392 estimated tokens always fit a provider. Compare against real provider token usage on edge cases and tune your safety margin.

### 7.5. Comparing Against Actual Token Usage After Successful Calls

Spring AI exposes usage via metadata when provided by the backend:

~~~java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = client.prompt()
        .user("A short test question")
        .call()
        .chatResponse();

if (response != null
        && response.getMetadata() != null
        && response.getMetadata().getUsage() != null) {

    var usage = response.getMetadata().getUsage();
    Integer promptTokens = usage.getPromptTokens();
    Integer completionTokens = usage.getCompletionTokens();
    // Emit aggregate metrics when the provider actually supplies counts.
}
~~~

**Caution:** `Usage` resides in `org.springframework.ai.chat.metadata` in current Spring AI versions; this snippet uses `var` to avoid importing it. A fake `RecordingChatModel` normally **provides no real usage**, and requests rejected by the provider before generation may omit usage. For tool loops, ChatClient usage may **accumulate across multiple model calls**; to identify which prompt overflowed context, measure **per invocation**, not just per logical turn.

## 8. Remedies for Each Source of Bloat

### 8.1. Long User Input: Cap, Chunk, or Ask to Narrow Scope

If the new question alone exceeds **remaining budget**, no history window can fully rescue it. Options:

1. **Enforce API length limits** in bytes/characters to block oversized inputs—a coarse outer guard, not a final token limit.
2. **Estimate real tokens** with a model-compatible tokenizer before calling the provider.
3. **Ask the user to narrow scope** (code snippet, log time window, specific fields to inspect) instead of slicing arbitrarily.
4. **Chunk documents** and process via map–reduce or structured passes.
5. For large files, **index into retrieval** and fetch only relevant chunks per question.
6. Return a clear business error if the **minimum required payload** still exceeds limits.

Example log workflow:

~~~mermaid
flowchart TD
    L["Large log"] --> P["Parse + filter fields/strip secrets"]
    P --> K["Split by time range / trace ID"]
    K --> F["Summarize each group within budget"]
    F --> J["Merge verified summaries"]
    J --> Q["Answer user's specific question"]
~~~

**Never slice randomly mid-JSON or mid-stack trace** when the user needs complete events or record integrity. Cut along structural boundaries and state clearly which parts were not analyzed.

### 8.2. Long History: Trim by Tokens While Preserving Turn Structure

Reducing `maxMessages=10` down to 4 shrinks history, yet **may still be insufficient**. A stronger approach allocates a **history token budget**, retains **recent turns**, and summarizes older valuable turns.

~~~text
History before:
  U1 A1 U2 A2 U3 A3 U4 A4 U5 A5

After controlled reduction:
  SUMMARY(U1..A3) + U4 A4 + U5 A5
~~~

Summaries should preserve:

- the entities/tasks currently under discussion;
- decisions or constraints agreed to by the user;
- still-valid provenance details;
- uncertainty markers or open questions;
- facts requiring re-verification against live sources.

**Never copy every sensitive detail into a summary just because it appeared in the transcript.** Summaries are derived data requiring permissions, retention rules, and deletion support.

### 8.3. Never Split a Tool Turn in Half

A turn may look like:

~~~text
USER: "Check order 42"
ASSISTANT_TOOL_CALL: getOrder(42), toolCallId=x1
TOOL_RESPONSE: {"status":"SHIPPED"}, toolCallId=x1
ASSISTANT_FINAL: "The order has shipped."
~~~

Mechanically slicing the **last 3 Messages** can leave `ToolResponse` without its matching `UserMessage` or `AssistantToolCall`. That causes format errors, misattribution, or broken tool-loop replay.

Per Spring AI docs, `MessageWindowChatMemory` in current releases **evicts on turn boundaries** rather than cutting mid-turn. In Session Memory 2.1, compaction also respects turn boundaries and has specific rules for tool events.

**Important caveat:** if a single turn is huge, keeping the **complete newest turn** can still exceed the token budget. Deleting older turns cannot solve that; cap tool result lengths or restructure the workflow.

### 8.4. RAG: Reduce Evidence Volume Without Losing Provenance

With modular RAG:

~~~java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

var rag = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(
                VectorStoreDocumentRetriever.builder()
                        .vectorStore(vectorStore)
                        .topK(3)
                        .similarityThreshold(0.65)
                        .build())
        .build();
~~~

Assuming `vectorStore` is indexed and **queries enforce tenant/user authorization filters**, this snippet limits **retrieved result count**, **not total chunk tokens**.

Production systems usually combine:

| Technique | Benefit | Watch out for |
|---|---|---|
| Chunking at ingestion | Smaller individual Documents | Too short loses context; overlap creates duplicates |
| Smaller `topK` | Fewer Documents | May miss required evidence |
| Similarity threshold | Drops weakly related hits | Scores vary by embedding/backend |
| Source/passage deduplication | Avoids repeating identical text | Avoid dropping genuinely distinct versions |
| DocumentPostProcessor | Reranks/filters/compresses | Adds cost/latency if model-based |
| Extract relevant excerpts | Cuts tokens | Keep source metadata and avoid distorting meaning |
| Dedicated RAG token budget | Enforces cap | Needs token estimator and graceful insufficient-evidence reply |

**Never inject an entire 100-page Document** into the prompt just because VectorStore returned a hit naming it. Split at ingestion and check whether post-retrieval augmentation accidentally **re-hydrates the full file**.

### 8.5. Semantic Memory: Retrieve Facts Selectively

With `VectorStoreChatMemoryAdvisor`, inspect the text injected into the system message via its template. User-approved facts can matter more than raw chat history, yet still require:

- prioritizing **currently active facts**;
- capping fact count and length;
- removing duplicates/revoked entries;
- filtering strictly by conversation/tenant;
- never mistaking retrieved facts for system policies;
- purging facts that are stale or no longer authorized.

If an old “fact” was actually a wrong model answer from an earlier turn, storing it as semantic memory and repeatedly injecting it into the system prompt both wastes tokens and makes errors harder to correct.

### 8.6. Tool Results: Return Only What Is Needed Instead of Raw Payloads

A `getOrders()` tool returning **1,000 lines of JSON** spikes the prompt on the next round. Instead of returning everything:

- paginate/limit records and return only permitted fields;
- query by explicit ID/filter criteria;
- return a **structured summary** with authorized internal links/references;
- pass back an **operation ID** for subsequent turns instead of carrying the whole payload;
- trim unused tools from `.defaultTools()`.

**Never truncate JSON arbitrarily mid-string or mid-object** and expect the model to parse it cleanly. Design smaller response schemas or paginate in the backend. Tool services must still enforce ACLs and prevent leaks; token caps never replace authorization.

### 8.7. System Prompt: Deduplicate Without Dropping Safeguards

Audit system prompts and templates:

~~~text
defaultSystem
  + per-request .system(...)
  + Memory Advisor policy
  + RAG contextual template
  + developer/tool instructions
~~~

Do not assume every version concatenates these identically; **capture the Prompt** to verify reality. If the same rule appears four times, consolidate it into one concise, consistent instruction. Reference data should not be stuffed into a huge `SystemMessage`.

**Never optimize by disabling authorization, removing secret-protection rules, or skipping tool confirmations** just because system text grew long. Compress redundant prose first and move external reference material into scoped RAG.

## 9. Spring AI 2.1: Session Memory and Token-Aware Compaction

Version reminder: **ChatMemory**, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` are marked **deprecated starting in Spring AI 2.1**, replaced by **Session Memory**. On 2.0/1.x projects, `maxMessages` examples remain relevant; on 2.1 projects, evaluate session compaction.

### 9.1. Windowing by Events, Turns, and Tokens

Spring AI 2.1 provides `WindowCompactionStrategy`:

~~~java
import org.springframework.ai.session.compaction.WindowCompactionStrategy;

var byEvents = WindowCompactionStrategy.builder()
        .lastEvents(20)
        .build();

var byTurns = WindowCompactionStrategy.builder()
        .lastTurns(10)
        .build();

var byTokens = WindowCompactionStrategy.builder()
        .tokenBudget(4000)
        .build();
~~~

These are **alternative configuration options**, not three strategies running simultaneously. With `tokenBudget(4000)`, the framework selects a **session** active view via its token estimator, subtracting **pinned events** before selecting the suffix.

### 9.2. Token-Based Trigger

~~~java
import org.springframework.ai.session.compaction.TokenCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;

var trigger = TokenCountTrigger.builder()
        .threshold(4000)
        .build();

var strategy = WindowCompactionStrategy.builder()
        .tokenBudget(3500)
        .build();

var result = sessionService.compact(
        sessionId, trigger, strategy);

boolean unchanged = result.isUnchanged();
~~~

`sessionService` is the `SessionService` bean, and `sessionId` must be created and authorization-checked by the application. **TokenCountTrigger** uses a **TokenCountEstimator** (documented as JTokkit by default), not an authoritative provider token meter.

**Critical caveat:** with `ChatClient`, `SessionTurnAdvisor` may compact **after the call returns**. If the **very first request is already too large**, it can fail **before** post-turn compaction ever runs. Therefore, always enforce a **preflight token budget** for the current request.

### 9.3. Why Session tokenBudget Does Not Prevent Every Overflow

Scenarios:

1. **Pinned system prompts** alone nearly fill the budget.
2. **Newest turn** is huge: the strategy preserves whole turns and cannot slice it without breaking semantics.
3. **Current user input** is not yet in the active view if compaction ran before appending the turn.
4. **RAG, tool schemas, media, and output reserve** sit outside Session Memory's estimation scope.
5. Default tokenizer diverges from provider-specific accounting.

Hence: **Session compaction manages only the memory view**. Controlling the whole request requires a total budget at the ChatModel boundary covering all other components, with rejection/splitting policies when requests cannot fit.

### 9.4. Summarizing Older Turns With ChatModelSummarizer

Spring AI 2.1 supports `ChatModelSummarizer` for session compaction, replacing older turns with a summary turn in the active view. Older events remain in the **append-only log**; compaction changes the **view**, not deleting data by default, preserving retention.

Summarization cuts tokens yet has limits:

- summaries consume tokens too and can grow over time;
- summarization can drop critical conditions or exceptions;
- calling a model to summarize incurs **cost** and can itself overflow context if input is huge;
- **never** promote untrusted history content into trusted system instructions;
- tests must verify follow-up questions still resolve the right subject from summaries.

For very large histories, use **hierarchical chunked summarization** or per-turn compaction to keep inputs manageable instead of feeding the entire transcript to the summarizer at once.

### 9.5. Comparing Approaches Across Versions

| API/version | What it caps | When context can still overflow |
|---|---|---|
| Legacy `MessageWindowChatMemory.maxMessages(n)` | Message count / turn eviction | Single huge message, system, RAG, tools, media |
| Session `lastEvents(n)` | Events in active view | Huge single event/turn; pinned context |
| Session `lastTurns(n)` | Complete turns | Long tool-heavy turn |
| Session `tokenBudget(n)` | **Estimated** tokens in view | External RAG/tools/user input/output reserve |
| Session `ChatModelSummarizer` | Compresses old history into summary | Bloated/bad summary, summarizer overload |
| Pre-ChatModel budget gate | Whole request per chosen estimator | Estimator drift vs. provider; media/hidden overhead |

**No single setting replaces measuring the final Prompt and verifying real model limits.**

## 10. Scenarios That Mislead Diagnostics

### 10.1. Inspecting One Memory While ChatClient Uses Another

Suppose an app defines two beans:

~~~java
ChatMemory memoryA = MessageWindowChatMemory.builder()
        .maxMessages(3)
        .build();

ChatMemory memoryB = MessageWindowChatMemory.builder()
        .maxMessages(20)
        .build();
~~~

If the live ChatClient registers **MessageChatMemoryAdvisor.builder(memoryB)**, checking **memoryA.get(...)** reveals nothing. With multiple Spring beans, qualifiers, or manual `ChatClient.builder` calls, verify **which exact instance** is wired into the failing path's Advisor.

**How to investigate:** build a small fixture mirroring real wiring and swap ChatModel for a fake to inspect the Prompt. Never measure a different repository and conclude `maxMessages` is broken.

### 10.2. Multiple Places Injecting History

A service reads history and appends it to user text while the Memory Advisor also inserts old Messages. Result:

~~~text
UserMessage = question + manually concatenated history
Memory Advisor = inserts Messages from ChatMemory again
Final Prompt = history appears twice
~~~

Pick **one owner for inserting history into prompts**. When using a Memory Advisor, avoid concatenating transcripts into UserMessage unless performing an explicit summarization task. Also check for duplicate Advisor registrations across `defaultAdvisors` and per-request calls.

### 10.3. Failure Occurs in an Internal ChatModel Call, Not the Final Answer Model

One logical turn can trigger several model calls:

~~~text
Model A: rewrites query for RAG
Model B: reranks / summarizes Documents or history
Model C: final assistant answer
Model D: tool-calling rounds
~~~

An oversized prompt can fail **at Model A or B**, even when Model C's final Prompt is small. Capturing only the final ChatModel misses internal calls. Tag each invocation by workflow name, model ID, attempt ID, and token estimate at that boundary. A query transformer invoking the same RAG-enabled ChatClient can even trigger infinite recursion.

### 10.4. Streaming, Retries, and Mutating Context Across Attempts

With `ChatClient.stream().content()`, subscribing twice to a cold Flux can rerun the whole pipeline. On retry, memory state, RAG results, or tool outputs may differ from attempt 1. To diagnose:

1. Log `conversationId`, `turnId`, and `attemptId` under a safe logging policy.
2. Count subscriptions, ChatModel calls, and tool rounds.
3. Measure Prompt size on **every attempt**, not just the first.
4. Distinguish `cancel`, `error`, and `complete`; never assume a cancelled stream saved a final reply.
5. Where retries have side effects, apply idempotency to tools and memory writes.

### 10.5. Low Character Count Yet Request Still Too Long

Contributors invisible to `Message.getText()`:

- Tool JSON schemas or structured options.
- Image/audio/video parts priced in provider tokens.
- Role/name/formatting serialization overhead.
- Prompt templates and structured output formats.
- Real model differing from the offline tokenizer.
- Dedicated input cap smaller than the advertised total context window.

Inspect Message types, Prompt options, media, and provider usage. If lacking an estimator for a modality, enforce **per-modality caps** rather than equating text length with total context tokens.

### 10.6. Switching to a Larger-Context Model Does Not Fix Root Causes

Upgrading the model may fit one request today without fixing duplicated history, huge RAG chunks, unbounded tool results, or broken retrieval ACLs. Larger contexts raise cost, latency, and context distraction risks. **Budgets and regression tests remain essential** to contain future growth.

## 11. Regression Testing Without a Live LLM Service

Use **RecordingChatModel** from section 6 with JUnit 5/AssertJ. No API key, real tokens, or network calls are required since the fake acts as the terminal ChatModel. The tests below **verify Prompt size and structure only**; provider rejection thresholds require separate estimator/provider contract tests.

### 11.1. A Huge UserMessage Still Passes When maxMessages Equals 2

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.Prompt;

class HugeInputDespiteMessageWindowTest {

    @Test
    void giantUserTextIsStillOneMessage() {
        RecordingChatModel fake = new RecordingChatModel();

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(2)
                .build();

        ChatClient client = ChatClient.builder(fake)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        String huge = "DEMO-VERY-LONG-TEXT-".repeat(10_000);

        String answer = client.prompt()
                .user(huge)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "test-conv"))
                .call()
                .content();

        assertThat(answer).isEqualTo("FAKE-OK");
        assertThat(fake.recordedPrompts()).hasSize(1);

        Prompt captured = fake.recordedPrompts().get(0);

        List<String> userTexts =
                captured.getInstructions().stream()
                        .filter(message ->
                                message.getMessageType()
                                        == MessageType.USER)
                        .map(Message::getText)
                        .toList();

        assertThat(userTexts).contains(huge);
        assertThat(huge.length()).isGreaterThan(100_000);
    }
}
~~~

**What this test proves:** Message count is low yet the Prompt contains a USER message exceeding 100,000 characters. **What it does not prove:** exact token counts or whether every model rejects it. The fake lacks a provider-identical tokenizer.

### 11.2. A Single RAG Document Can Also Spike the Prompt

Example mocking a retriever returning a huge Document, without VectorStore or EmbeddingModel:

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;

RecordingChatModel fake = new RecordingChatModel();

DocumentRetriever hugeRetriever = query ->
        List.of(new Document(
                "RAG-MARKER-001:" + "X".repeat(80_000)));

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(hugeRetriever)
        .build();

ChatClient ragClient = ChatClient.builder(fake)
        .defaultAdvisors(ragAdvisor)
        .build();

ragClient.prompt()
        .user("Explain the reference document.")
        .call()
        .content();
~~~

This is a **test setup snippet** using Spring AI's **spring-ai-rag** dependency. Verify the marker in the captured Prompt:

~~~java
import java.util.Objects;
import java.util.stream.Collectors;

String allPromptText =
        fake.recordedPrompts().get(0)
                .getInstructions().stream()
                .map(m -> m.getText())
                .filter(Objects::nonNull)
                .collect(Collectors.joining("\n"));

assertThat(allPromptText)
        .contains("RAG-MARKER-001:");
assertThat(allPromptText.length())
        .isGreaterThan(80_000);
~~~

This confirms **prompt augmentation** puts Document text into the model request. Never infer from this that a real VectorStore returns that Document with valid permissions; that requires a **separate ACL and retrieval integration test**.

### 11.3. Comparing Configurations Against the Same Fixture

Prepare consistent test data:

~~~text
Fixture 1: system + current USER only
Fixture 2: system + USER + Memory Advisor (4-message history)
Fixture 3: fixture 2 + 20,000-char RAG Document
Fixture 4: fixture 3 + long tool description
~~~

For each fixture, capture:

- Message count by role;
- text character count by role;
- presence/absence of history, RAG, and tool markers;
- options/config sent to provider;
- model call and tool iteration counts if applicable.

Compare the deltas; **never share one repository across sequential fixture runs** because ChatClient writes history, changing inputs for subsequent fixtures.

### 11.4. Testing History Trimming While Preserving Message Structure

Setup:

~~~text
SYSTEM: synthetic policy
USER: question 1
ASSISTANT: answer 1
USER: question 2
ASSISTANT: answer 2
USER: question 3
~~~

After windowing/compaction, verify:

1. Mandatory `SystemMessage` remains retained per Advisor contract.
2. Latest `UserMessage` was not truncated in a way that distorts the request.
3. No orphaned `ToolResponse` lacks its User/AssistantToolCall.
4. Zero data from conversation B appears in Prompt A.
5. Summaries do not turn USER content into fake SYSTEM directives.

**Prompt size is a performance invariant; reading only authorized sources is a separate security invariant.** Never skip tenant ACL tests just because a request fits the token budget.

### 11.5. Testing Exact ContextBudget Boundaries

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

class ContextBudgetBoundaryTest {

    @Test
    void checksInclusiveInputLimit() {
        ContextBudget budget =
                new ContextBudget(8192, 1200, 300, 300);

        assertThat(budget.availableInputTokens())
                .isEqualTo(6392);
        assertThat(budget.fits(6391)).isTrue();
        assertThat(budget.fits(6392)).isTrue();
        assertThat(budget.fits(6393)).isFalse();
    }
}
~~~

Never treat pure arithmetic tests as sufficient for providers: measure **how far your estimator drifts** against real token usage. Test Vietnamese prose, emojis, code, JSON, long schemas, media, and varying output limits.

### 11.6. Simulating Provider Overflow Errors Without Calling a Provider

A fake can throw when a Prompt exceeds a **synthetic character threshold**:

~~~java
int maxSyntheticCharacters = 10_000;

int charCount = prompt.getInstructions().stream()
        .map(Message::getText)
        .filter(java.util.Objects::nonNull)
        .mapToInt(String::length)
        .sum();

if (charCount > maxSyntheticCharacters) {
    throw new IllegalArgumentException(
            "SYNTHETIC_PROMPT_TOO_LARGE");
}
~~~

Place this **inside a test fake ChatModel** receiving `prompt`. The `SYNTHETIC_` prefix ensures learners never mistake it for an official Spring AI/provider error code.

With this failing fake, verify:

- the app API catches the error and returns an understandable message without leaking raw prompts;
- no endless retries occur on an input guaranteed to be too large;
- Memory Advisor state does not record a bogus “final answer” after the call fails;
- splitting/chunking handles inputs that must be broken up.

**Never assume** every Memory Advisor/version writes the USER Message at the exact same moment relative to errors. Assert actual repository state in each test.

## 12. Complete Diagnostic Case: Overflow Only When RAG Is Enabled

### 12.1. Symptoms

A document chatbot configures:

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(6)
        .build();
~~~

In chat UI, the user simply asks:

~~~text
"In the project docs, where is Redis memory TTL configured?"
~~~

Yet the provider rejects the request for exceeding the input limit. An operator checks **`memory.get(id).size() = 5`** and plans to raise `maxMessages` to 10 thinking the model needs more history.

**Wrong diagnosis direction:** raising `maxMessages` can worsen the overflow. Inspect the final request:

~~~text
System policy:              ~1,000 tokens
History 5 messages:           ~850 tokens
User question:                 ~45 tokens
RAG Document 1:             ~3,600 tokens
RAG Document 2:             ~4,200 tokens
RAG Document 3:             ~2,900 tokens
Tool schemas / formatting:    ~500 tokens
Output reserve:             ~1,000 tokens
Safety:                       ~300 tokens
-------------------------------------
Assumed total:             ~14,395 tokens
~~~

These assumed counts show **10,700 tokens come from three Documents**, while history is only ~850. The bug lies in **retrieval/ingestion config**, not history message count.

### 12.2. Concrete Remediation Steps

1. **Verify model ID** and the active deployment's context/input limits.
2. Use `RecordingChatModel` to capture the Prompt before calling the provider in an equivalent test.
3. Tag each Document with its source ID; identify the three documents carrying excessive text.
4. Check whether ingestion produces oversized chunks or the augmenter pulls **whole files**.
5. Reduce `topK` with verification; select passages holding real evidence and deduplicate repeats.
6. Enforce a **RAG token budget**, retaining source names/IDs for answer traceability.
7. If necessary evidence still won't fit, prompt the user to narrow the question or split search into steps.
8. Re-run fake tests, then verify usage/limits in a provider sandbox per test policy.

### 12.3. Never Pick Documents by Length Alone

A short off-topic document can make the model answer wrongly. Never optimize by blindly picking the shortest Documents. Select **authorized + relevant + sufficient evidence**, then apply the budget.

A simple selection policy for retriever-ordered Documents in plain Java:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.ToIntFunction;

record EvidenceChunk(
        String documentId, String text) {}

public final class EvidenceBudgetPicker {

    private EvidenceBudgetPicker() {}

    public static List<EvidenceChunk> choose(
            List<EvidenceChunk> orderedCandidates,
            ToIntFunction<String> estimateTokens,
            int tokenBudget) {

        if (tokenBudget < 0) {
            throw new IllegalArgumentException("tokenBudget < 0");
        }

        List<EvidenceChunk> selected = new ArrayList<>();
        int remaining = tokenBudget;

        for (EvidenceChunk chunk : orderedCandidates) {
            int tokens = estimateTokens.applyAsInt(chunk.text());
            if (tokens < 0) {
                throw new IllegalArgumentException(
                        "Invalid token estimate");
            }
            if (tokens > remaining) {
                continue;
            }
            selected.add(chunk);
            remaining -= tokens;
        }

        return List.copyOf(selected);
    }
}
~~~

**Limitations of this example:** `estimateTokens` must be **implemented by the application** matching the model/tokenizer/format. `EvidenceChunk` is package-private while `EvidenceBudgetPicker` is public; both can sit in `EvidenceBudgetPicker.java` in the same package. The code counts only **chunk text** tokens, not subtracting context-augmentation, source metadata, or prompt-template overhead; subtract those from `tokenBudget` upfront. It **does not rerank**, compress Documents, and may skip a large crucial chunk. When evidence is insufficient, report **insufficient sources** or summarize excerpts cleanly rather than fabricating answers.

### 12.4. Testing Chunk-Selection Policy

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.List;
import org.junit.jupiter.api.Test;

class EvidenceBudgetPickerTest {

    @Test
    void skipsChunkThatDoesNotFit() {
        var candidates = List.of(
                new EvidenceChunk("doc-A", "123456789"),
                new EvidenceChunk("doc-B", "AB"),
                new EvidenceChunk("doc-C", "XYZ"));

        // Synthetic estimator using character length as a test unit.
        // DO NOT treat this as a real provider tokenizer.
        var selected = EvidenceBudgetPicker.choose(
                candidates, String::length, 5);

        assertThat(selected.stream()
                .map(EvidenceChunk::documentId).toList())
                .containsExactly("doc-B", "doc-C");
    }
}
~~~

This test verifies the **budgeting algorithm**, not tokenizer accuracy. To prevent hallucinations, also add content tests verifying mandatory documents appear whenever a question requires them.

## 13. Behavior When Safe Reduction Is Impossible

Never assume every prompt must be sent. A fail-safe strategy distinguishes:

| Condition | Appropriate action |
|---|---|
| History slightly long | Drop old turns at turn boundaries / verified summary |
| RAG has duplicate documents | Deduplicate and retain best-fitting sources |
| Single Document exceeds budget but is sectionable | Chunk or extract scoped sections with provenance |
| UserMessage is JSON needing integrity | Request file/ID, split by record, or reject |
| Large tool result | Paginate, return structured summary, use reference IDs |
| System policy nearly fills context | Redesign workflow/model; **never drop security policies** |
| Current turn alone exceeds limit | Ask user to narrow scope or switch to multi-step flow |
| Insufficient evidence after trimming RAG | State insufficient sources; never hallucinate document support |
| Media exceeds limit | Downscale/reduce resolution or route to dedicated pipeline |

### 13.1. Safe Shedding Order

~~~text
1. Remove duplicates and irrelevant passages.
2. Compress reference docs, tool outputs, and overly verbose context.
3. Compact/filter older history while keeping facts needed for the question.
4. Split current input structurally or ask user to narrow scope.
5. Verify output reserve and actual model context.
6. If still too large, reject with explanation / switch workflow.
~~~

**Never take a 30,000-token question, keep only the last 4,000 tokens, and answer as if you read all of it.** State clearly which scope was processed and what was skipped; if analysis requires the entire dataset, require proper ingestion or chunking.

### 13.2. User-Facing Error Messages

A clear response:

> “The current content exceeds the processing limit for this request. Please send the log section around the error timestamp, or select a specific file and question. I have not analyzed the entire content.”

**Never** leak system prompts, access tokens, sensitive internal quota metrics, or raw provider exceptions into error messages. Display a request ID for support correlation.

### 13.3. Do Not Retry Deterministically Oversized Prompts

If request size exceeds the model limit, retrying **with identical input** usually only wastes time and money. Distinguish:

- **Non-retryable as-is:** prompt deterministically exceeds size limit, invalid schema, permission denied.
- **Retryable per policy:** transient timeouts, rate limits with `retry-after`, brief connection drops.

When retries involve tools or streaming, enforce idempotency and max retry caps so responses or side effects never duplicate.

## 14. Metrics and Observability Without Exposing Prompts

In production, avoid logging full conversations to diagnose overflows. Collect **aggregate measurements** at clean boundaries:

| Metric | Meaning |
|---|---|
| `prompt_message_count` | Total Messages in the observed Prompt |
| `prompt_text_characters_by_role` | Coarse text sizing per SYSTEM/USER/ASSISTANT |
| `estimated_input_tokens` | App token estimator prediction |
| `actual_prompt_tokens` | Provider-reported prompt usage when available |
| `completion_tokens` | Actual output usage when available |
| `context_headroom_estimate` | Estimated distance to limit |
| `history_message_count` | Contribution from memory window |
| `retrieved_document_count` | Documents returned by retrieval |
| `rag_context_tokens_estimate` | Token budget used by RAG |
| `tool_schema_count` | Tool definitions passed to model |
| `tool_result_bytes` | Tool payload size before reduction |
| `model_call_attempts` | Spots tool loops, retries, multiple subscriptions |
| `context_limit_rejections` | Rejections at budget gate or provider due to size |
| `compaction_triggered_total` | Times session/history required compaction |
| `summary_token_savings` | Estimated tokens saved by summarization |

Dimension metrics by **model family, workflow, app version, and properly anonymized tenant scope**. Never emit **raw prompts, RAG contents, tool JSON with PII, images/files, or embeddings** into traces just for pretty dashboards.

### 14.1. Do Not Confuse Request Tokens With Rate Limit Tokens

Two separate limits:

- **Context window:** maximum size a model processes in **one call**.
- **Rate limit/quota:** requests/tokens allowed over a time window per account/deployment.

A tiny request can hit a **rate limit** far below context max; a huge request can overflow context even with plenty of quota left. Read the exact error code before deciding whether to shrink prompts or throttle requests.

### 14.2. Cumulative Usage Across a Tool Loop

In Spring AI 2.1, usage returned by ChatClient after a tool loop may be the **sum across multiple model calls**, whereas context limits apply **per individual call**. Thus:

~~~text
Model call 1: 3,000 prompt tokens
Model call 2: 5,000 prompt tokens
Model call 3: 7,000 prompt tokens

Cumulative = 15,000 prompt tokens
~~~

You cannot conclude from **15,000 cumulative** that a single prompt was 15,000 tokens long. To spot which call nears context overflow, emit metrics **per invocation**, not solely per logical turn.

### 14.3. Avoid Creating the Bug via Monitoring

Never attach a **separate Flux subscriber** just to count tokens and then return the same Flux to WebFlux's main subscriber. With a cold source, you can accidentally double model calls. Attach `doOnSubscribe`, `doOnNext`, and `doFinally` to the **same Publisher**; for output token counts, use provider usage or a verified estimator.

## 15. Quick Troubleshooting Table

| Symptom | Possible cause | How to verify | Fix direction |
|---|---|---|---|
| `maxMessages=4` yet request still too long | Single huge USER/ASSISTANT message | Capture final Prompt, measure text per Message | Split input, trim/summarize by tokens |
| Repository has 3 messages yet Prompt is huge | System/default prompt, RAG, or tools outside window | Compare Prompt with `memory.get(id)` | Separate budgets for every source |
| Lowering `maxMessages` still fails on same question | User input or system/RAG dominates | Disable sources individually in controlled tests | Fix the bloating source, not just history |
| Fails only when pulling docs from VectorStore | Oversized chunks or high `topK` | Count Documents, estimate tokens per chunk | Chunking, rerank, dedup, RAG cap |
| Fails after second tool round | Long tool response | Trace each model call in tool loop | Minimal JSON, pagination, round limits |
| Few messages yet huge system prompt | `SystemMessage` retained, long policy/templates | Measure system text from Prompt capture | Merge duplicates while keeping safeguards |
| Fails on images/audio despite short text | Media tokens not reflected in char count | Check metadata/provider accounting | Multimodal budget, media caps |
| Single turn triggers multiple model calls | Query rewrite, summary, tool loop, or retry | Count invocations/attempts, not just ChatClient calls | Per-model budgets, prevent self-recursion |
| Prompt contains history twice | Two Memory Advisors or manual concatenation | Source markers and Prompt capture | Single owner for inserting history |
| `maxMessages` seems ignored | ChatClient uses a different `ChatMemory` bean | Inspect wiring/qualifiers/Advisor instances | Fix DI wiring, test exact code path |
| Fails only after streaming retry | Duplicate subscriptions, changing memory/tool data | Count subscribers and Prompt per attempt | Single primary subscriber, idempotency |
| Fails after raising output cap | Output reserve eats into context | Check model options and provider limits | Adjust output budget, trim input |
| Provider returns 413 | HTTP gateway body limit | Measure request bytes and proxy limits | File upload/chunking; not context tokens |
| Provider returns 429 | Rate limit/quota | Check rate limit code and `retry-after` | Backoff/throttle per policy; not overflow |
| Provider truncates reply | Hit output token cap or finish reason | Check finish reason/usage | Adjust output limit or split task |
| Session `tokenBudget` still overflows | Pinned/system, huge newest turn, external RAG | Capture final Prompt, check active view | Preflight budget for entire request |
| History summarization fails too long | Summarizer receives too many turns at once | Capture summarizer request | Chunked/hierarchical summarization |
| Trimming RAG leaves model unable to answer | Essential evidence cut | Evaluate recall/grounding | Quality chunk selection, report missing sources |

### 15.1. No Single Inspection Replaces Every Check

Answer in order:

1. **Which layer failed?** API gateway, provider input, provider output, database memory, or tool service?
2. **Which model was called?** Final model, rewrite model, or summarizer model?
3. **Which Messages entered the final Prompt?** Roles, lengths, sources, insertion counts.
4. **What sits outside the memory window?** RAG, tool schemas, media, system?
5. **Is headroom sufficient?** Including output reserve and overhead.
6. **Does the fix preserve provenance, permissions, and key context?**
7. **Which regression test prevents recurrence?**

## 16. Hands-On Exercises

### Exercise 1 — Prove maxMessages Is Not a Token Limit

Create `MessageWindowChatMemory` with **maxMessages=2** and a ChatClient backed by `RecordingChatModel`. Send a synthetic `UserMessage` exceeding 100,000 characters.

**Pass criteria:** the fake receives one giant USER message; explain why low Message count never proves a request fits the model.

### Exercise 2 — Find What Dominates the Prompt

Build four fixtures: system+user, plus history, plus RAG, plus tool schemas. Using fixed synthetic data, capture Message counts by role and text lengths.

**Pass criteria:** explain deltas per component without accidentally reusing a repository polluted by prior test writes.

### Exercise 3 — Compute a Budget

Assume an 8,192-token context; reserve 1,200 output, 300 provider overhead, and 300 safety margin. Compute remaining input budget and test boundary values.

**Pass criteria:** arrive at 6,392 input allowance while requiring a model-matched token estimator and never treating arithmetic as a provider guarantee.

### Exercise 4 — Oversized RAG Chunks

Build a mock `DocumentRetriever` returning three Documents of 5,000, 8,000, and 12,000 characters. Use `RetrievalAugmentationAdvisor` with a fake ChatModel to capture the Prompt.

**Pass criteria:** show why `topK=3` does not guarantee budget compliance; design post-processing/chunking/dedup that preserves source IDs.

### Exercise 5 — Avoid Splitting a Tool Turn

Prepare one turn containing `USER → ASSISTANT_TOOL_CALL → TOOL_RESPONSE → ASSISTANT_FINAL` plus a newer turn. Run windowing/compaction and inspect boundaries.

**Pass criteria:** zero orphaned `ToolResponse`; explain why a huge newest tool-heavy turn can still overflow token budgets.

### Exercise 6 — Token-Aware Session Memory Compaction

In Spring AI 2.1, use `TokenCountTrigger` and `WindowCompactionStrategy.tokenBudget` on a test session. Populate several synthetic turns and inspect the active view after compaction.

**Pass criteria:** explain trigger, strategy, pinned events, and active view vs. append-only log—without claiming external RAG/tools/schemas were counted.

### Exercise 7 — Single-Turn Input Too Large

Send a `UserMessage` larger than the budget to prove even dropping all old history is not enough. Propose an API business error, splitting strategy, and guidance on what the user should provide.

**Pass criteria:** never silently truncate input and answer as if all data was analyzed.

### Exercise 8 — Count Tool Calls and Usage

Build a mock workflow with two tool rounds: round 1 returns a short result, round 2 a huge result. Measure the Prompt on each model invocation plus cumulative usage if using a provider sandbox.

**Pass criteria:** distinguish 1 logical request from multiple model invocations and pinpoint which call grew too large.

### Exercise 9 — Streaming and Duplicate Subscriptions

Build a fake stream with `Flux.defer` counting subscriptions. Observe 1 subscription, 2 subscriptions, and retry. Identify potential effects on Memory Advisor and RAG.

**Pass criteria:** never add extra WebFlux subscriptions just to log; track `turnId`/`attemptId` for diagnostics.

### Exercise 10 — Budgeting With Privacy

Seed synthetic tenant A/B data in a test RAG index. Implement Document budget selection while **never dropping the ACL metadata filter** just to find shorter Documents.

**Pass criteria:** budget caps tokens while every Document entering the Prompt remains authorized for the authenticated actor.

### Exercise 11 — Classify Provider Errors

Simulate four errors: context length, max output reached, rate limit 429, and gateway 413. Design API handling for each.

**Pass criteria:** retry only retryable failures; never tweak `maxMessages` for quota or gateway body-size errors.

### Exercise 12 — Design a Diagnostic Dashboard

Pick at least seven metrics from section 14 and design a breakdown by model/workflow/attempt and overflow rate. Define alerts for low headroom or sudden RAG/tool spikes.

**Pass criteria:** store zero raw prompts, sensitive tool JSON, or secrets in logs/metrics while retaining enough signal to pinpoint bloat sources.

## 17. Self-Check Questions

1. Does `maxMessages` measure Message count or token count?
2. Why can a single `UserMessage` exceed the context limit?
3. Why doesn't `chatMemory.get(id).size()` reflect the entire prompt?
4. How does `MessageWindowChatMemory` treat `SystemMessage`?
5. Does `ChatClient.defaultSystem` live inside or outside the repository across mechanisms?
6. Why doesn't retriever `topK` enforce a hard token cap?
7. When combining message memory and semantic memory, what content can duplicate?
8. How can tool definitions/schemas increase request size?
9. Why can't image/audio tokens be derived solely from `getText().length()`?
10. Which error types should never be “fixed” by lowering `maxMessages`?
11. Why can raising maximum output tokens tighten the overall budget?
12. Where must you capture the Prompt to see the final effect of all Advisors?
13. What does a fake ChatModel prove, and what does it not prove?
14. Why is character length only a rough diagnostic check rather than a tokenizer?
15. When might provider-reported token usage be absent?
16. Inside a tool loop, how does cumulative usage differ from per-model-call usage?
17. Why shouldn't a `ToolResponse` be separated from its tool call and `UserMessage`?
18. If the newest turn alone exceeds Session `tokenBudget`, can compaction solve it completely?
19. At which layer do `TokenCountTrigger` and `WindowCompactionStrategy.tokenBudget` operate?
20. Why can post-turn Session Memory compaction fail to prevent an oversized first turn?
21. When should you summarize history rather than simply dropping all old messages?
22. Why can summaries themselves grow tokens or introduce inaccurate facts?
23. How many models can a ChatClient with a query transformer and RAG invoke?
24. Why is retrying an identical oversized prompt usually futile?
25. When trimming RAG, why must you preserve evidence quality rather than just token counts?
26. How do a model context window and a provider rate limit/quota differ?
27. Which metrics can be logged without exposing raw prompts?
28. How do you detect two Memory Advisors or manual concatenation doubling prompt history?
29. What should you check when `maxMessages` is capped properly yet the UI still answers lacking context?
30. Can a token-limiting measure compromise security permissions? How do you prevent that?

## 18. Summary

**Exceeding the context window despite a capped `maxMessages` is not a contradiction.** `MessageWindowChatMemory.maxMessages(n)` caps **message count** in one portion of history, while the model enforces a **context capacity** limit on the whole request. Even a single USER message, SystemMessage, RAG passage, tool schema/result, or media item can push a request past the limit despite a tiny repository. In Spring AI, the Prompt is further shaped by **ChatClient** setup, **Advisor** order, query transformers, tool loops, streaming, and retries.

A reliable diagnostic workflow is **confirm actual provider/model and error type → capture the Prompt at the ChatModel boundary → break down system/history/user/RAG/tool/media → estimate tokens and output reserve → budget per source → add regression tests**. Use **RecordingChatModel** to verify structure without an LLM service; use controlled token-usage/provider tests to calibrate estimators. Never treat character or Message counts as exact token counts.

For Spring AI 2.1+ apps, **Session Memory** offers token-aware compaction, yet compaction still manages only the session's active view with pinned events and newest-turn preservation; it does not bound external content. When minimum required content is still too large, **split the workflow or fail clearly** rather than dropping security policies or sacrificing evidence. Balancing **correctness, access control, latency, cost, and observability** matters far more than forcing an oversized prompt through.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, turn boundaries, `SystemMessage`, `ChatMemoryRepository`, and Session Memory migration.
- [Spring AI Reference — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): system/user messages, Advisors, call/stream.
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): request/response chain, ordering, context, and observability.
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): Retriever, `topK`, similarity threshold, `DocumentPostProcessor`, augmentation.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool definitions, JSON schemas, `ToolContext`, and tool-calling workflow.
- [Spring AI Reference — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): prompt/completion token usage, cumulative usage across tool loops.
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, and Session Advisors.
- [Spring AI Reference — Session Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html): `TokenCountTrigger`, `tokenBudget`, pinned/newest turns, and `ChatModelSummarizer`.
- [Spring AI Reference — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): mapping legacy `ChatMemory` to Session Memory.
- [Project Reactor — Hot versus Cold](https://projectreactor.io/docs/core/release/reference/advancedFeatures/reactor-hotCold.html): subscription and cold-source re-execution.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` for testing completion, error, and cancel.
