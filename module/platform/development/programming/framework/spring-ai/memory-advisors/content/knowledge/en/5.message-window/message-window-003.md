# Limiting Message Count Is Not Equivalent to Limiting Token Count

## 1. Learning Objectives

In Spring AI, `MessageWindowChatMemory` allows you to retain a number of recent messages so `ChatClient` has context when answering. However, a conversation with **10 messages** does not mean it occupies only a fixed amount of tokens. A single message can be a few words, several thousand words, or include multimodal attachments; the model must also process system instructions, retrieved results, tool declarations, and the expected reply.

After this lesson in the **Message Window** chapter, you will be able to:

- Explain the difference between `maxMessages`, input tokens, output tokens, and the model's context window.
- Predict the mechanism by which `MessageWindowChatMemory` evicts older turns, while recognizing the limits of this strategy.
- Measure actual token counts from `ChatResponse` and estimate history tokens using `TokenCountEstimator`.
- Design a token budget, preserve necessary turns, and combine summarization/semantic memory with a Vector Store.
- Identify impacts on accuracy, cost, privacy, and consistency when limiting context.

**Version Scope:** Examples using `ChatMemory`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` belong to the Spring AI 1.1.x/2.0.x API. Starting from Spring AI **2.1.0**, this API group is marked *deprecated* and scheduled for removal in 3.0.0, making way for **Session Memory**. These examples illustrate the mechanics of the `SPRING_AI_MEMORY_ADVISORS` module; projects starting on the 2.1.0+ line should consider the Session Memory API from the beginning.

## 2. Three Commonly Confused Limits

| Concept | Unit | Determined by? | Guarantees requests are not too long? |
| --- | --- | --- | --- |
| **Message window** (`maxMessages`) | Number of `Message` objects | `MessageWindowChatMemory` | **No**. Each message has a different length. |
| **Input token budget** | Tokens billed by the provider for the prompt | Application design, tokenizer, prompt structure, actual data | Only when checked in a provider-compatible way and enforced before calling the model. |
| **Model context window** | Tokens processable in one call / per provider limits | Model name, version, and provider policy | A constraint of the model; exceeding it can cause errors or context truncation depending on the API. |

Additionally, parameters such as `maxTokens`, `maxOutputTokens`, or `maxCompletionTokens` typically control **output generation** depending on the provider. They are **not** equivalent to `maxMessages` and do **not** automatically shorten conversation history already placed in the prompt.

**Tokens are not words, characters, or messages.** A token is a unit produced after tokenization. Vietnamese text, Java code, long JSON, URLs, special characters, and structured content can have different token-to-character ratios. The same text can be counted differently by two tokenizers or two models.

Illustrative example—**the token counts below are hypothetical for comparison only**, not actual tokenizer results:

| History in Memory | Message Count | Estimated Content Tokens | Conclusion |
| --- | ---: | ---: | --- |
| 10 very short sentences, ~10 tokens each | 10 | ~100 | Small despite having many messages. |
| 2 messages consisting of one request pasting 5,000 tokens of code and one 2,000-token answer | 2 | ~7,000 | Large despite having only two messages. |
| 8 messages containing multiple JSON lookup results | 8 | ~12,000 | Risk of exceeding the input budget. |
| 6 short text messages, plus images, tool declarations, and 3,000 tokens of RAG data | 6 | Cannot be inferred from text alone | Actual cost depends on parts outside memory as well. |

Therefore, `maxMessages(10)` only specifies the number of messages the window mechanism aims to keep, **not** `maxTokens(10)`, `10 × a fixed number of tokens`, or a fixed-cost guarantee.

## 3. What Does `MessageWindowChatMemory` Actually Limit?

Spring AI provides `MessageWindowChatMemory` as a memory strategy based on message count. The default window is **20 messages**; it can be changed with `maxMessages(n)`.

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(6)
        .build();
```

**Three characteristics to remember:**

1. **Counts `Message` objects, not tokens.** The text of a 20,000-character `UserMessage` is still just one message; a turn using multiple tool messages can hold more messages than a normal Q&A pair.
2. **Prioritizes preserving `SystemMessage`.** When evicting old messages, this strategy retains system messages according to its rules. If a new system message is added, previous system messages may be replaced. This is an exception to account for when budgeting.
3. **Evicts along conversation turn boundaries on supported versions.** In newer Spring AI branches, when old messages must be evicted, the window removes **entire turns** starting with `UserMessage`; it may retain fewer than `maxMessages` to avoid starting history with an orphaned `AssistantMessage` or `ToolResponseMessage` lacking the start of its turn.

Illustrative diagram with one system message and three `USER → ASSISTANT` turns:

```text
Before limit (7 messages)
SYSTEM | USER 1 | ASSISTANT 1 | USER 2 | ASSISTANT 2 | USER 3 | ASSISTANT 3

maxMessages = 6, need to evict oldest turn:
SYSTEM | USER 2 | ASSISTANT 2 | USER 3 | ASSISTANT 3

Result: 5 messages <= 6; USER 1/ASSISTANT 1 are gone.
```

This explains why configuring `maxMessages(6)` **does not guarantee there will always be exactly 6 messages**, nor does it guarantee 3 Q&A pairs remain. With a tool-calling turn containing many messages, a single turn can exceed the window; a turn-boundary strategy may evict all non-system messages when there is not enough room for one complete turn.

> Trimming at turn boundaries is explicitly documented in newer Spring AI documentation. When using a specific 1.x/2.0.x version, consult the documentation/Javadoc of **that exact version** before relying on turn-trimming algorithm details.

## 4. Hands-On: Observing `maxMessages` Without Calling an LLM

The Java snippet below uses `ChatMemory` with an in-memory repository so it can run without an API key. The goal is to verify **message count** and remaining order, then compare with text length.

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class MessageCountDemo {

    public static void main(String[] args) {
        ChatMemoryRepository repo = new InMemoryChatMemoryRepository();
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repo)
                .maxMessages(6)
                .build();
        String id = "lesson-window-003";

        memory.add(id, List.of(
                new SystemMessage("You are a programming learning assistant."),
                new UserMessage("Turn 1: What is Java?"),
                new AssistantMessage("Java is a programming language.")
        ));

        memory.add(id, List.of(
                new UserMessage("Turn 2: What is Spring AI?"),
                new AssistantMessage("Spring AI helps integrate AI models.")
        ));

        memory.add(id, List.of(
                new UserMessage("Turn 3: What is ChatMemory used for?"),
                new AssistantMessage("It stores context needed for subsequent turns.")
        ));

        List<Message> messages = memory.get(id);
        System.out.println("Remaining messages: " + messages.size());
        for (Message m : messages) {
            System.out.printf("%s: %s%n", m.getMessageType(), m.getText());
        }

        // Character count for illustration only: characters are NOT tokens.
        long chars = messages.stream()
                .map(Message::getText)
                .filter(text -> text != null)
                .mapToLong(String::length)
                .sum();
        System.out.println("Remaining text character total: " + chars);
    }
}
```

Try replacing Turn 3's `UserMessage` with a long string containing thousands of lines of code. The **message count** in memory may stay unchanged, while the **character count** increases sharply and the tokens sent to the model grow with the content. This is precisely the mental trap to avoid when treating `maxMessages` as a token control.

An important detail: `ChatMemoryRepository` stores the snapshot chosen by `ChatMemory`. When the window evicts old turns, `repository.findByConversationId(id)` will typically no longer contain those turns either. If business logic requires viewing the **entire history**, you must have a separate history storage system or use an appropriate Session Memory model, rather than relying on the message window.

## 5. Things That Consume Tokens Without Showing Up in `memory.get(id).size()`

An actual prompt assembly flow can include many sources:

```mermaid
flowchart TD
    A["System prompt and application rules"] --> P["Complete prompt"]
    B["MessageChatMemoryAdvisor: history in window"] --> P
    C["Current UserMessage"] --> P
    D["RAG / Vector Store: retrieved passages"] --> P
    E["Tool definitions, schemas, tool results"] --> P
    F["Media: images, audio, documents"] --> P
    P --> T["Tokenizer + provider formatting"]
    T --> L{"Within context budget?"}
    L -->|Yes| M["Call model and generate output"]
    L -->|No| X["Shorten / split / reject / ask user to clarify"]
```

Specifically:

- **System prompt:** Can be long, containing business rules, examples, or policies. `maxMessages` does not automatically shorten a system prompt configured directly on `ChatClient`.
- **Current user message:** This is the new request content. Even if memory has trimmed all old turns, an overly long new request can still exceed the model's window.
- **RAG and Vector Store:** `VectorStoreChatMemoryAdvisor` or other retrieval advisors can insert relevant passages from a vector store into the prompt. The number of passages and length of each determine the additional tokens.
- **Tool definitions and tool results:** Function definitions, parameter schemas, API docs, returned JSON, or multiple tool-calling rounds can consume a substantial amount of tokens.
- **Media and specialized formats:** Text used for estimation does not fully capture images, audio, video, or metadata/formatting parts billed by the provider.
- **Output allowance:** The model needs room to generate an answer. If you aim right up to the maximum input limit without reserving room for output, the request may fail or truncate early.

A short prompt like “Summarize the document above” can produce a huge request if advisors simultaneously add 20 pages of retrieved documents and a long system prompt. Conversely, 20 short chat turns may consume very few tokens.

## 6. Measuring Actual Tokens from `ChatResponse`

Spring AI provides `ChatResponse.getMetadata().getUsage()`. Depending on the provider, `Usage` can expose:

- `getPromptTokens()`: input tokens as reported by the provider.
- `getCompletionTokens()`: generated output tokens.
- `getTotalTokens()`: total input and output tokens within the response scope.
- `getNativeUsage()`: provider-specific usage data, if available.

With a `ChatClient` bean already configured with `MessageChatMemoryAdvisor`, you can measure each turn as follows:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

public class MeasuredChatService {

    private final ChatClient chatClient;

    public MeasuredChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        ChatResponse response = chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .chatResponse();

        if (response == null) {
            throw new IllegalStateException("Provider did not return ChatResponse");
        }

        Usage usage = response.getMetadata() != null
                ? response.getMetadata().getUsage() : null;

        if (usage != null) {
            System.out.printf(
                    "promptTokens=%s, completionTokens=%s, totalTokens=%s%n",
                    usage.getPromptTokens(),
                    usage.getCompletionTokens(),
                    usage.getTotalTokens()
            );
        }

        return response.getResult() == null
                || response.getResult().getOutput() == null
                ? "" : response.getResult().getOutput().getText();
    }
}
```

For production applications, replace `System.out.printf` with aggregated metrics grouped by feature, model, or request. Do not log full user questions, answers, or history just to measure cost. **Not every provider returns complete usage information**, so code must handle `null` and verify provider behavior.

In Spring AI branches that support aggregating usage across **tool-calling loops**, `getUsage()` from `ChatClient` can represent the sum of multiple underlying model calls within one turn. When comparing costs, distinguish between *one user request* and *one or more underlying model calls*.

### Do Not Use `messages.size()` as a Token Metric

Suppose two requests both have `memory.get(id).size() == 6`. Request A has six short sentences; request B has one message containing 50 KB of JSON. The actual token difference can be orders of magnitude, even though the message count metric is identical. Collect **both message count and provider token usage**; the two metrics answer different questions.

## 7. Estimating Tokens Before Calling the Model

To make decisions prior to a request, Spring AI provides `TokenCountEstimator` and the `JTokkitTokenCountEstimator` implementation:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.tokenizer.JTokkitTokenCountEstimator;
import org.springframework.ai.tokenizer.TokenCountEstimator;

TokenCountEstimator estimator = new JTokkitTokenCountEstimator();
List<Message> history = memory.get(conversationId);

// Simple estimation on the TEXT of each stored message.
int approxHistoryTextTokens = history.stream()
        .map(Message::getText)
        .filter(text -> text != null)
        .mapToInt(estimator::estimate)
        .sum();

System.out.println("Estimated text tokens = " + approxHistoryTextTokens);
```

This is an **estimate of the text portion of history**, not the final token usage of the request. It does not yet include the current message, any system prompt outside memory, role/tool structure, schemas, RAG, media, or provider protocol overhead. `JTokkitTokenCountEstimator` defaults to the `CL100K_BASE` encoding, which may differ from the tokenizer of the model the application uses. Therefore, do not treat this total as an absolute hard guarantee.

For a closer estimate, the application can call `estimator.estimate(history)` on messages supporting `MediaContent`, add other prompt components, and include a safety factor. Even so, the usage returned by the provider after the call remains the ground truth for calibration. For multi-model/tool flows, calculate per turn or measure totals supported by the framework/provider.

## 8. Designing a Token Budget Instead of Just Picking `maxMessages`

One planning approach is to partition the model's total context window into components:

```text
Estimated history budget =
  Model context limit
  - Output reserve tokens
  - Safety margin for tokenizer/protocol
  - System prompt and required content
  - New user message
  - Tool definitions / expected tool results
  - RAG / vector retrieval content
```

**Hypothetical** example of a model allowing 16,000 tokens in the target context, allocated by the application as:

| Item | Planned Budget |
| --- | ---: |
| Model context | 16,000 |
| Output reserve | −2,000 |
| Safety margin | −1,000 |
| System prompt | −1,000 |
| Current user message | −500 |
| Tool definitions and results | −1,500 |
| RAG | −3,000 |
| **Available history budget** | **7,000 tokens** |

This calculation is only a budget design model; actual context limits, media token accounting rules, tool metadata, and output allowances must come from the **exact model/provider**. In a multi-step tool-calling turn, tool results or intermediate responses can alter the budget. Leave a large enough reserve buffer to avoid hitting the ceiling.

If a user sends a long file as the **current user message** that exceeds the budget after subtracting required components, lowering `maxMessages` from 20 to 2 still will not solve the problem. In that case, you must chunk the file, condense the input, paginate, retrieve on demand, or ask the user to narrow the scope.

### Principles for Retaining Information When Trimming Context

1. Keep valid system instructions and the current question; avoid converting user content into system instructions.
2. Prioritize keeping the most recent turns **intact**, including Q&A pairs and tool call/tool response pairs if tools are used.
3. Do not split an active tool sequence; a tool result without its corresponding call can cause the model to reason incorrectly or hit formatting errors.
4. For distant history, consider **controlled summarization** or **semantic retrieval**, rather than keeping every old message.
5. After trimming/summarizing, still re-measure the estimated prompt and record provider usage to refine the budget.

## 9. Comparing Long-Context Handling Strategies

| Strategy | How It Works | Benefits | Limits to Control |
| --- | --- | --- | --- |
| **Reduce `maxMessages`** | Keep fewer recent messages | Simple, cheap logic | Can still contain a very long message; loses distant info. |
| **Checked token budget** | Count or estimate tokens before the model call; only take turns within budget | Tighter prompt control | Depends on tokenizer and provider format; must consider tools/media. |
| **Summarize old history** | Condense older turns into compact facts | Reduces history length | Summarization may omit/distort info; costs extra model calls. |
| **Semantic memory with Vector Store** | Retrieve relevant conversation passages instead of full history | Recovers distant info, scales across sessions | Search results are not guaranteed complete, ordered, or 100% accurate. |
| **Paginate / chunk data** | Send document chunks per specific task | Avoids stuffing large text into one request | Requires merging results and managing context across chunks. |
| **Session Memory (newer API)** | Store an event log and build a read window by turn/compaction | Separates stored history from model-facing context | Still requires designing a token budget; Session Memory does not automatically eliminate oversized prompt risks. |

Combined example: in a course-advising chatbot, `MessageWindowChatMemory` retains the 4–6 most recent turns so the assistant understands the current question. A vector store retrieves past facts about subjects the learner is interested in and returns a few matching passages. Before calling the model, the application caps the number of retrieved passages and estimates total tokens. Thus both recent history and long-term facts are used **on demand**, without sending the entire conversation.

**A vector store is not a complete transcript.** Vector chunks are retrieved by similarity and may be inaccurate or lack necessary evidence. Do not use retrieved memory as the single source of truth for grades, orders, payments, or access permissions; those cases require querying the business system.

## 10. Real-World Error Scenarios

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| `maxMessages(5)` yet provider reports context exceeded | One message is too long; system prompt, tool schemas, RAG, or media are too large | Measure full prompt/usage; reduce input content, cap RAG, and check tokens before sending. |
| High cost despite only two messages | Long content per message or multiple model/tool calls per turn | Track `promptTokens`, `completionTokens`, and model call counts. |
| Changing `maxMessages` from 20 to 10 barely reduces tokens | Dropped messages were very short; token cost lies in system prompt or RAG | Break down and measure tokens by content source. |
| User asks “What did I say last week?” and assistant forgets | Old turn was evicted from memory by the window | Store full history separately; use semantic retrieval or ask again when evidence is missing. |
| Restored history begins with a fragmented answer | Positional list slicing cut off the start of a turn | Preserve turn boundaries and tool call relationships when pruning history. |
| Token count spikes after enabling RAG | Too many retrieved passages added to prompt | Set limits on documents, chunks, excerpt length, and retrieval budget. |
| Unpredictable costs despite stable message count | Model/tokenizer changed; dynamic prompts; media and tool calls | Tag metrics with model/version, compute actual usage, and add threshold alerts. |
| User A sees User B's info | Two users share `conversationId` or authorization is missing | Derive/verify ID from authenticated identity on the server, check permissions on every memory operation. |

An important counterexample: **“Adding `maxMessages(3)` automatically caps costs.”** This conclusion is false because cost depends on actual tokens, model type, call count, and possibly cached tokens. Limiting message count helps curb unbounded per-turn history growth, but does not establish a cost ceiling or per-request prompt ceiling.

## 11. Systematic Verification Practice

Run the same `ChatClient`, same model, and same `conversationId` for the scenarios below. Use `ChatResponse.getMetadata().getUsage()` if supported by the provider, combined with `chatMemory.get(id).size()`:

| Scenario | Action | What to Record |
| --- | --- | --- |
| A — Many short messages | Send 10 short turns; `maxMessages=10` | Stored message count, how much `promptTokens` grows per turn. |
| B — Few long messages | Send 1 request with a long code/document block | Message count can be tiny while `promptTokens` is high. |
| C — RAG | Send the same question with 1 retrieved passage vs. 10 passages | Token difference even with unchanged chat history. |
| D — Switch models | Send the same prompt through two different models | Tokenizer, context limit, usage, and cost may differ. |
| E — Multiple tool calls | Call a tool returning short JSON then long JSON | Model call count and total tokens; check whether intermediate messages are saved by the advisor. |
| F — Window smaller than one turn | Create a turn with multiple tool messages then set a very small window | Full-turn trimming behavior, ensuring prompts do not begin with orphaned tool fragments. |

Record results in a table with columns: mock `conversationId`, `model`, `maxMessages`, `storedMessages`, `estimatedHistoryTokens`, `promptTokens`, `completionTokens`, `totalTokens`, `modelCalls`, `outcome`. Do not use real customer data in tests and do not send sensitive transcripts into telemetry.

### Pre-Deployment Checklist

- `maxMessages` is chosen based on typical turns, accounting for tool calls and system messages.
- The application reserves buffer headroom for output, static prompts, RAG, and media.
- Actual model/provider usage metrics are captured, or a conservative estimator is used when usage is unavailable.
- History is trimmed cleanly at turn boundaries; summarized/retrieved data tracks provenance and enforces access control.
- `conversationId` is bound to an authenticated user/tenant to avoid context leakage.
- Concurrent requests updating the same conversation are tested to prevent lost turns from read–modify–write races.
- Context-serving memory and long-term history archival storage are clearly separated.

## 12. Applied Exercise

Build a Spring AI learning support chatbot with `MessageWindowChatMemory.maxMessages(6)`. Create two kinds of requests: (a) six very short questions; (b) one request attaching a long code snippet. Before each turn, print the number of restored messages and estimated text tokens. After the call, retrieve actual `promptTokens` and compare.

Next, suppose the remaining prompt budget is **4,000 tokens** after subtracting the system prompt and output reserve. Propose a rule for selecting RAG data and recent turns so the estimated budget is not exceeded. Clearly specify the behavior when **the new user message alone exceeds 4,000 tokens**: the application should split it, ask the user to narrow the input, or process the document in multiple steps; this cannot be solved simply by reducing `maxMessages`.

Finally, try replacing the message-based memory system with Session Memory if your project uses Spring AI 2.1.0+. Compare trimming *context used for model calls* versus retaining *session history in storage*; explain why both designs still require token, privacy, and cost management.

## References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, `maxMessages`, preserving system messages, turn-boundary eviction, and the Session Memory roadmap.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): integrating `MessageChatMemoryAdvisor`, `ChatMemory.CONVERSATION_ID`.
- [Spring AI — Chat Response Metadata / Usage](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): input tokens, output tokens, total tokens, and measuring with `ChatClient`.
- [Spring AI — JTokkitTokenCountEstimator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tokenizer/JTokkitTokenCountEstimator.html): estimating tokens for text or messages.
- [Spring AI — Session Memory Event Filtering](https://docs.spring.io/spring-ai/reference/api/session/event-filter.html): constructing a turn-based read window while preserving the session event log.
