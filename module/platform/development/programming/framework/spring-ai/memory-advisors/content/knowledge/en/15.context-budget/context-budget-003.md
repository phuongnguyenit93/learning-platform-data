# Trimming by Message Count, Token Count, or Turn Boundaries

## 1. Goal and Problem Statement

A Java learning assistant built with **Spring AI Memory Advisors** often needs to answer based on prior conversation turns. However, every model call has a **context window** limit, and resending too much history increases tokens, latency, and cost.

For example, a learner might chat for 50 turns about Spring Boot and then ask: “Summarize the three things I just decided.” If the application:

- Keeps only a few recent messages, it may lose the crucial decision sentence.
- Truncates text to an exact token count, it may sever a tool result from its tool call.
- Cuts entire Q&A turns on turn boundaries, it usually preserves conversation flow better, though the remaining message or token count is not fixed.

**No single limit fits every type of question.** This lesson places three policies side by side—**message count**, **token count**, and **turn boundaries**—and then explains how to combine them.

This lesson belongs to the **Context Budget** chapter in the **SPRING_AI_MEMORY_ADVISORS** module, working with `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, `ChatClient`, and semantic retrieval via Vector Store. After studying, you will be able to:

1. Distinguish **message**, **turn**, **request**, **token**, and **context window**.
2. Configure `MessageWindowChatMemory.maxMessages(...)` and understand its limits.
3. Explain why cutting in the middle of a turn with tool calling can corrupt context.
4. Design a token budget that leaves room for the system prompt, tool schemas, RAG, and output.
5. Choose a context-reduction policy that avoids leaking data, breaking order, or deleting history that must be preserved.
6. Observe actual tokens from `ChatResponse.getMetadata().getUsage()`.
7. Recognize the differences between short-term memory, full historical records, and Session Memory.

> **Version note:** Main examples use the `ChatMemory`/`MessageWindowChatMemory`/`MessageChatMemoryAdvisor` APIs from Spring AI 1.x and 2.x. In **Spring AI 2.1.0** documentation, the traditional Chat Memory API group is marked *deprecated* in favor of **Session Memory**; `VectorStoreChatMemoryAdvisor` is not deprecated. Verify exact API names and turn-trimming policies against your target version when implementing.

## 2. Frequently Confused Quantities

| Quantity | Meaning | Example | What not to infer |
|---|---|---|---|
| **Message** | A message object such as `UserMessage`, `AssistantMessage`, `SystemMessage`, `ToolResponseMessage` | One user question = 1 message | 1 message does not equal 1 turn |
| **Turn** | A conversational unit starting with a `UserMessage`, potentially including assistant replies and tool steps until the next user message | User asks → model calls tool → tool responds → final model answer | A turn is not required to have only 2 messages |
| **Model request/call** | A single exchange with the model | One turn with tool calling can invoke the model multiple times | One turn is not equal to one model call |
| **Token** | The unit used by the tokenizer/model to process content | Short vs. long paragraphs have different token counts | Not equal to character count or word count |
| **Context window** | The amount of context a model accepts for inference per provider/model rules | 8K, 32K, 128K tokens are reference sizes, not fixed Spring AI values | Not all tokens are available for history |
| **Output reserve** | Budget slice reserved for the answer and next generation steps | Reserving 600 tokens for the model to respond | Do not spend the entire window on input |
| **Context budget** | Budget the application allows into the prompt after accounting for mandatory parts | 2,000 tokens remaining for history/RAG | Do not equate directly with `maxMessages` |

### Example of a Multi-Message Turn

~~~text
UserMessage:      "What is the weather in Hanoi?"          ─┐
AssistantMessage: tool call: getWeather("Hanoi")          │ 1 turn
ToolResponseMessage: {"temp": 26, "condition":"rain"}     │
AssistantMessage: "Today it is around 26°C, with rain."  ─┘

UserMessage:      "Should I bring a raincoat?"           ─┐ 1 more turn
AssistantMessage: "You should bring one."                ─┘
~~~

If counting messages, the example has **6 messages**; if counting turns, there are only **2 turns**. An implementation flow can have extra intermediate messages, and not every repository preserves all tool calls/messages; that is a **storage** issue, distinct from **context trimming** rules.

## 3. Realistic Budget: Not the Entire Window Is for History

A `ChatClient` call can contain system instructions, messages from `ChatMemory`, the current user message, RAG documents, tool declarations, and wrappers used by the model/provider.

An intuitive budget model is:

~~~text
contextLimit
  >= systemAndPolicyTokens
   + currentUserTokens
   + historyTokens
   + retrievedDocumentsTokens
   + toolDefinitionsAndCallOverheadTokens
   + reservedOutputTokens
   + safetyMarginTokens
~~~

Therefore:

~~~text
historyBudget
  = contextLimit
  - reservedOutputTokens
  - safetyMarginTokens
  - systemAndPolicyTokens
  - currentUserTokens
  - retrievedDocumentsTokens
  - toolDefinitionsAndCallOverheadTokens
~~~

**This is a planning formula**, not a built-in Spring AI property. Each model's actual context limit, input/output accounting rules, and multimodal/tool calculations must be verified with the provider.

Example of a request on a model with an **assumed 2,048-token limit** (illustrative value):

| Component | Projected tokens |
|---|---:|
| History including system and old turns | 830 |
| Extra prompt/template and tool definitions | 160 |
| Retrieved RAG content | 650 |
| Current question | 120 |
| Output reserve | 400 |
| Buffer for error/overhead | 150 |
| **Projected total** | **2,310** |

**Over budget by 262 tokens**. Simply having few messages in history does not mean the request is valid.

In this table, **830 tokens already includes the 60-token system message** from the history example; **160 tokens** covers extra templates/tools and does not double-count those 60 tokens. When applying the general formula above, classify each prompt component **exactly once** to avoid double-counting the system message or current question.

One reduction approach is shrinking RAG from **650 to 350 tokens**, saving 300 tokens and bringing the projected total to **2,010 tokens**. The 150-token buffer is already factored into this figure. If RAG cannot be trimmed, the application must consider dropping **complete old turns** or summarizing history.

### Why Reserve a Buffer?

Token counts can vary when using a tokenizer mismatched to the model, when the system adds roles/tool schemas, when history includes images/audio, or when RAG content changes right before the call. Using 100% of the limit based on an imprecise estimate makes the app prone to “context length exceeded” errors, even when `maxMessages` is still valid.

**Never strip safety instructions or disable authorization checks to free up space.** If mandatory prompt sections already exceed the budget, choose a larger model/window, reduce non-essential documents, or reject the request in a controlled manner.

## 4. First Policy: Trimming by Message Count

`MessageWindowChatMemory` is Spring AI's built-in way to maintain a sliding message window. By default it keeps up to **20 messages**; a smaller or larger value can be configured.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(8)
    .build();
~~~

From here on, every add/read operation through `chatMemory` is subject to this implementation's window policy.

**Characteristics:**

- Easy to configure, easy to predict the **maximum Message count**.
- Requires no tokenizer to decide message limits.
- In current Spring AI 2.x, preserves `SystemMessage` when trimming and attempts to cut cleanly on turn boundaries.
- Does not directly limit tokens: one very long message still counts as **one**.
- Using a persistent repository does not automatically bring back evicted messages.

### 4.1. maxMessages Is Not maxTurns

With two user questions and two assistant answers, you have **4 messages but 2 turns**. With tool calling, a single turn can contain **4, 6, or more messages**.

`maxMessages(8)` does not mean “keep the last 8 turns.” The final count can even be under 8 because the algorithm does not keep half a turn.

### 4.2. When to Choose Message Limits?

Prefer it when:

- You need a simple policy to start implementing memory.
- Questions and answers have relatively uniform lengths.
- You do not yet have a pre-call token-measurement utility.
- You want to cap the amount of data managed by the memory repository.

However, **do not rely solely on `maxMessages` to prevent context overflow** if prompts include long documents, large tool outputs, or multimodal inputs.

## 5. Second Policy: Trimming by Turn Boundaries

In Spring AI 2.0/2.1, the official documentation describes **turn-boundary eviction** for `MessageWindowChatMemory`:

- A turn starts at a `UserMessage`.
- That turn includes subsequent assistant replies, tool calls, and tool responses up until the next `UserMessage`.
- When eviction is needed, if the raw cut point falls mid-turn (for instance right before a tool response), the policy **shifts the cut point to the next UserMessage**.
- `SystemMessage` entries are preserved per the memory's rules.
- Therefore, `maxMessages` is an **upper bound**, while the actual remaining message count can be lower.

### 5.1. Complete Example: 11 Messages with maxMessages(8)

The table below uses **illustrative data**; token counts are assumed for comparison, not output from a real tokenizer.

| Position | Message type | Abbreviated content | Turn | Assumed tokens |
|---:|---|---|---|---:|
| 1 | SYSTEM | “You are a Java teaching assistant” | — | 60 |
| 2 | USER | “Explain dependency injection” | T1 | 25 |
| 3 | ASSISTANT | “It is a way of providing dependencies…” | T1 | 45 |
| 4 | USER | “Create a Controller example” | T2 | 35 |
| 5 | ASSISTANT | “Here is an example…” | T2 | 90 |
| 6 | USER | “Run checks on this source code” | T3 | 30 |
| 7 | ASSISTANT | Tool call request | T3 | 45 |
| 8 | TOOL | Multi-line tool execution result | T3 | 300 |
| 9 | ASSISTANT | Final result analysis | T3 | 100 |
| 10 | USER | “Summarize the main errors” | T4 | 25 |
| 11 | ASSISTANT | “The error is in…” | T4 | 75 |
| **Total** | **11 messages** | | **4 turns + system** | **830** |

Keeping the system message at position 1 leaves **7 slots** in the 8-message limit for non-system messages.

A naive “keep the last 7 non-system messages” cut would start at **T2's ASSISTANT** (position 5). Starting from an answer without T2's question creates incomplete context.

A turn-boundary-respecting policy moves the starting point to **T3's USER** (position 6). Result:

~~~text
KEEP:
  SYSTEM (1)
  USER T3 (6)
  ASSISTANT calls tool T3 (7)
  TOOL response T3 (8)
  Final ASSISTANT T3 (9)
  USER T4 (10)
  ASSISTANT T4 (11)

DROP:
  All of T1 (2–3)
  All of T2 (4–5)

7 messages remaining, not 8.
~~~

Benefit: never keeping a tool response while losing the tool request or original question. In exchange, it may **drop additional messages** compared to pure count-based trimming.

### 5.2. What If One Turn Is Too Large?

Suppose one turn contains a UserMessage, multiple tool-calling AssistantMessages, and multiple ToolResponseMessages, totaling **12 non-system messages**, while `maxMessages=8`.

There is no way to keep that **entire** turn while still obeying the 8-message cap. Spring AI docs warn that this case can cause **all non-system messages to be evicted** until the next `UserMessage` arrives.

Mitigation approaches:

1. Choose `maxMessages` wide enough to hold **at least one representative turn** for your application.
2. Condense tool outputs before storing or re-injecting into the prompt, without losing task-critical data.
3. Use sourced summaries, preserve critical metadata, and retain appropriate continuity.
4. For complex tool-calling flows, consider a **Session Memory** architecture that stores all events and builds a separate context view.

**Never arbitrarily separate a tool-call request from its tool-response**: depending on the model/provider, an invalid message sequence may be rejected or lead to ungrounded outputs.

## 6. Third Policy: Trimming by Token Count

Counting tokens aligns much better with actual model limits than counting messages. However, **Spring AI's `MessageWindowChatMemory.maxMessages` does not automatically become a token limit**, and you should not assume a built-in `TokenWindowChatMemory` class exists with identical behavior if your version does not document it.

A token-budget strategy can be built at the **prompt-assembly layer or in a custom Advisor**:

1. Select the model and matching context limit.
2. Determine the output budget (e.g., 400 tokens) and safety margin.
3. Count tokens for **system instructions, user prompt, tool definitions, RAG, and mandatory content**.
4. Remaining tokens form the **history budget**.
5. Split history into **intact turns** (separating out system messages).
6. Iterate from **newest turn to oldest**, adding full turns while within budget.
7. When the next turn is too long, stop or apply a defined summarization/condensation policy; never accidentally keep half a turn.
8. Re-check the entire prompt after all Advisors add content, prior to sending to the model.
9. Record actual usage and calibrate estimates for subsequent calls.

### 6.1. Pseudocode (Not a Built-In Spring AI API)

~~~text
function selectRecentWholeTurns(
    systemMessages,
    turnsInChronologicalOrder,
    currentUserMessage,
    toolDefinitions,
    retrievedDocuments,
    contextLimit,
    reservedOutput,
    safetyMargin
):
    fixedTokens = estimateForModel(
        systemMessages + currentUserMessage
        + toolDefinitions + retrievedDocuments
    )

    remaining = contextLimit
                - reservedOutput
                - safetyMargin
                - fixedTokens

    if remaining < 0:
        return REJECT_OR_SHRINK_NONESSENTIAL_CONTEXT

    selected = empty deque

    for turn from newest to oldest:
        cost = estimateForModel(turn.messages)

        if cost > remaining:
            break // Keep a contiguous suffix; do not skip over to older turns.

        selected.addFirst(turn)
        remaining = remaining - cost

    finalPrompt = systemMessages + selected + currentUserMessage
                  + retrievedDocuments + toolDefinitions

    if estimateForModel(finalPrompt) + reservedOutput + safetyMargin
         > contextLimit:
        return RETRY_WITH_SMALLER_CONTEXT_OR_FAIL_SAFELY

    return finalPrompt
~~~

The `estimateForModel(...)` function in pseudocode is an **application-provided token counter** that must match the model and message format. It is not an actual `ChatMemory` method. For images, audio, structured tool calls, JSON schemas, and auxiliary tokens, counting must follow provider rules.

### 6.2. Token Estimation Differs from Character Counting

No fixed “1 token = 4 characters” ratio holds across every language or model. Accented Vietnamese, Java source code, URLs, JSON, UUIDs, or symbol-heavy text have vastly different token distributions.

Estimation methods:

| Method | Strength | Risk |
|---|---|---|
| Tokenizer matching exact model/version | Closest to reality | Needs updating when switching models; still must add overhead/tools |
| Provider-supplied counter | Can cover provider-specific request formatting | Not all providers offer a pre-call counting API |
| Text-length estimation model | Easy to implement as a coarse warning | Large error, especially on source code and multimodal inputs |
| Post-request returned usage | Reflects actual tokens billed by provider | Known **after** calling; cannot itself prevent window-exceeded errors |

Therefore, if no reliable tokenizer is available, use a sufficiently wide safety margin, **check the context budget before calling**, and learn from observed usage.

## 7. Combining Policies: Message Limit, Token Limit, and Turn Integrity

In practice, the three criteria play complementary roles:

~~~mermaid
flowchart TD
    A["History for verified conversationId"] --> B["Separate SystemMessage and turns"]
    B --> C["Filter access permissions and valid content"]
    C --> D["Coarse cap by message / turn count"]
    D --> E["Estimate tokens of prompt + RAG + tools"]
    E --> F{"Within context budget?"}
    F -->|Yes| G["Send to model, monitor usage"]
    F -->|No| H["Reduce RAG / summarize / drop whole old turns"]
    H --> E
    H -->|Cannot shrink safely| I["Return controlled error or pick another model"]
~~~

A coordinated policy might look like:

- **`maxMessages=20`** to cap resident memory size.
- **Cut on turn boundaries** to keep tool-calling chains intact.
- **Enforce token limits before the model call** at the prompt layer once final inputs are known.
- **Capped RAG top K** with per-Document size limits.
- **Reserve output reserve and safety margin**.
- **Write transcripts to a separate store** if full history is needed; use summaries or vector memory for long-term info.

**Do not build three disconnected trimming layers unaware of each other**. If ChatMemory has already deleted old messages, a downstream token checker cannot recover them from the repository. If a RAG Advisor adds documents **after** you measure tokens, your earlier measurement no longer represents the final prompt.

## 8. Integrating MessageWindowChatMemory and ChatClient

Classic Spring AI example:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryBudgetConfiguration {

    @Bean
    ChatMemory boundedChatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(20)
            .build();
    }

    @Bean
    ChatClient boundedChatClient(ChatModel model, ChatMemory boundedChatMemory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(boundedChatMemory).build()
            )
            .build();
    }
}
~~~

Each request must supply the corresponding conversation ID:

~~~java
String id = "study-session-001";

String first = chatClient.prompt()
    .user("I only have 35 minutes to study Java each evening.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .call()
    .content();

String next = chatClient.prompt()
    .user("Remind me how much time I can study each evening.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .call()
    .content();
~~~

This provides a **message-count window with turn-boundary handling in supported versions**. The code does **not** yet bound tokens for the entire prompt. If you need a hard limit, add token-checked budgeting/trimming into the appropriate pipeline rather than just tweaking `maxMessages`.

### When Using ChatModel Directly

At a lower level, you can fetch `chatMemory.get(id)` and construct a `Prompt` from messages after applying application-managed token/turn policies. When taking this route, **do not also attach MessageChatMemoryAdvisor and manually insert the same history into the prompt again**; otherwise messages can be duplicated, inflating tokens.

## 9. Testing Turn Boundaries with ChatMemory

You can test the message window policy **without an API key or calling ChatModel**.

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(5)
    .build();

String id = "demo-window";

memory.add(id, List.of(
    new UserMessage("Q1"),
    new AssistantMessage("A1"),
    new UserMessage("Q2"),
    new AssistantMessage("A2"),
    new UserMessage("Q3"),
    new AssistantMessage("A3")
));

List<Message> kept = memory.get(id);
System.out.println("Remaining message count: " + kept.size());
kept.forEach(m -> System.out.println(m.getMessageType()
    + ": " + m.getText()));
~~~

In versions with **turn-boundary eviction** as documented in current Spring AI 2.x:

- Input data has 6 messages = 3 complete turns.
- Dropping 1 old message just to leave exactly 5 would make history start with `AssistantMessage("A1")`, with no corresponding question.
- Therefore the implementation evicts **all of T1** and keeps `Q2, A2, Q3, A3`: **4 messages**.
- Do not assume this exact result applies to every older library version without inspecting the implementation.

If results differ, verify your Spring AI version, existing state for the ID, and active eviction rules. Do not mix test turns into a repository shared with production data.

### Testing SystemMessage Separately

Add a `SystemMessage` at the start and create enough turns to exceed the window. In current documented versions, `SystemMessage` is prioritized during eviction. However, **the system message still consumes tokens**: the application must include it in the input budget rather than treating it as free.

## 10. Tracking Actual Tokens with ChatResponse

Spring AI exposes usage metadata returned by the model/provider. In supported versions, you can obtain `ChatResponse` from `ChatClient`:

~~~java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
    .user("Summarize the three key recent decisions.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .chatResponse();

if (response != null
        && response.getMetadata() != null
        && response.getMetadata().getUsage() != null) {

    Usage usage = response.getMetadata().getUsage();

    System.out.println("Prompt tokens: " + usage.getPromptTokens());
    System.out.println("Completion tokens: " + usage.getCompletionTokens());
    System.out.println("Total tokens: " + usage.getTotalTokens());
}
~~~

Some models/providers do not populate all usage fields or report them differently. With tool calling, `ChatClient` response usage may aggregate across multiple model invocations. **Usage measures tokens consumed after a request**, not a pre-send token validator.

Measure at least:

| Metric | Value of observing |
|---|---|
| `promptTokens` | How much actual input grows with message/RAG counts |
| `completionTokens` | Amount of generated output |
| `totalTokens` | Total consumption linked to cost |
| Messages included in prompt | Verify applied trimming policy |
| Intact turns retained | Detect broken boundaries |
| RAG document count and total length | Assess budget outside history |
| Rate of requests exceeding context limit | Spot overly optimistic estimates |
| Accuracy on history-dependent questions | Identify overly aggressive trimming |

### What to Avoid Logging

Never print entire prompts, message contents, or tool responses into centralized logs if they may contain personal data or secrets. Log token counts, evicted turn counts, appropriately masked/hashed conversation IDs, and controlled trace IDs.

## 11. Trimming Context vs. Deleting Original Data

There are two completely different questions:

1. **What does the model need to see today?** → the call's context view/window.
2. **What does the application need to store for tomorrow's lookup, support, auditing, or deletion on request?** → transcript/session repository policy.

With `MessageWindowChatMemory`, eviction can persist the trimmed memory state to `ChatMemoryRepository`. If the repository only retains the current window, increasing `maxMessages` later **cannot restore** previously evicted messages.

If both capabilities are needed:

~~~text
        A conversation
                |
        +-------+---------+
        |                 |
        v                 v
  Store full transcript   Select context for LLM
  with permissions &      (window/turn/token)
  retention               |
        |                 +--> ChatMemory / Advisor
        |                 +--> Summary / RAG
        v
  Separate data store
~~~

In the Spring AI **2.1+** line, **Session Memory** is designed as an append-only event log where windowing/compaction creates a **view** for prompts without necessarily deleting the full original history. This fits systems that must keep transcripts while managing the context window flexibly.

### Note That Session Memory Does Not Solve Every Limit

- A view can still exceed the context limit if tokens are not measured.
- Summarization can still drop necessary details.
- Long-term transcript storage requires authorization, retention, and deletion policies.
- Tool outputs and complex events still require turn structure preservation.
- An answer must always be evaluated on actual quality, not merely total tokens.

## 12. Role of Summarization and Vector Store

Three approaches are commonly combined to save tokens while minimizing information loss:

| Approach | Content selection method | Best suited for |
|---|---|---|
| **Recent-window** | Keeps the latest turns | “What did I just say?” or immediate next task steps |
| **Summary/compaction** | Condenses history into decisions, requirements, state | Long conversations needing the main thread |
| **Vector retrieval** | Finds passages semantically related to current question | Older facts from many turns ago |

For example, in a month-long Java study session:

- The recent window keeps the last three Q&A turns on Spring Security.
- A summary records learning goals, progress, and active decisions.
- A Vector Store helps locate “the user studies on Tuesday nights” when relevant to the current question.

**VectorStoreChatMemoryAdvisor** retrieves memories by similarity, not necessarily by turn boundaries or recency. Vector retrieval's top K **does not replace token limits**: a small K can still pull very long passages.

When combining multiple Advisors, pay attention to **execution order** and measure the **final prompt** size. If RAG or semantic memory adds data after your trimming step, the prompt can exceed the budget again.

### What Meaning Can Summarization Lose?

Original sentence: “I am free 35 minutes every evening, except Friday when I only have 10 minutes.”

Inaccurate summary: “User is free 35 minutes every evening.”

This error drops the **Friday exception**, even though token count decreases. Therefore, test summarization to ensure it preserves exceptions, constraints, numbers, sources, and effective timestamps.

## 13. Privacy, Cost, and Consistency

**Privacy.** Only retrieve memory for a `conversationId` whose permissions were verified server-side. When fetching summaries, transcripts, or Vector Store items, check owner/tenant and allowed scope before placing data into a prompt. Token reduction **does not** render sensitive data harmless; summaries and embeddings can also contain protected information.

**Cost.** Sending extensive history or RAG increases input tokens; summarization/embedding incurs its own processing costs. Measure **total cost across the entire pipeline** rather than comparing only `promptTokens` of one call. For example, if a summarization step costs 2,000 tokens yet saves only 50 tokens on a single turn, net benefit depends on how many times that summary is reused.

**Consistency.** Two concurrent requests with the same conversation ID can both read the old view and update memory in different orders. Trimming and overwriting `saveAll` in traditional repositories can create lost-update conditions without synchronization. In multi-instance systems, consider locks/leases, versioning, or serializing per conversation ID.

**Prompt safety.** Tool outputs and RAG documents may contain untrusted data. Never remove instruction/data boundaries or merge tool outputs into system instructions just because tokens are scarce. Maintain authorization, tool execution principles, and safe role representations.

**Retention.** Context limits are not data deletion policies. Upon a conversation deletion request, identify and process the memory repository, transcripts, summaries, caches, vector embeddings, and replicas according to applicable policy.

## 14. Common Mistakes

| Symptom | Common cause | Resolution |
|---|---|---|
| `maxMessages=10` yet model still says too long | One or more long messages; RAG or tool schemas take many tokens | Measure final token budget, reduce RAG/tool output, or pick a suitable model |
| Only 7 messages left despite `maxMessages=8` | Shifted cut to next turn boundary | Likely expected behavior; check UserMessage positions |
| Model fails to understand tool response | Cut between tool call and tool response | Drop the entire turn or manage context by tool structure |
| One turn is huge, memory appears empty | Message limit smaller than messages in that turn | Increase maxMessages reasonably, trim tool output, use Session Memory |
| ChatMemoryRepository lacks old messages | Window eviction removed them | Store transcripts separately or use a session log architecture |
| Measured tokens yet still exceeded limit | Counted before RAG Advisor added docs or wrong tokenizer | Measure at the final point, with a safety margin |
| Model “forgets” important facts | Facts fell outside recent window | Use verified summaries or permission-filtered vector retrieval |
| Summary returns wrong facts | Omitted numbers, exceptions, or newer updates | Keep sources and timestamps, test summary quality |
| Request leaks another conversation's data | Wrong ID used or ownership unverified | Verify permissions before calling ChatClient/Advisors |
| Low usage yet high total cost | Ignored embedding/summarization costs and tool-triggered model calls | Observe the full pipeline |
| Fewer messages than UI shows | Context view differs from full transcript | Separate history storage from the prompt window |
| Wrong chat order under concurrency | Two requests writing same conversation ID | Synchronize or version by ID |

## 15. Hands-On Exercises

### Exercise A — Counting Messages and Turns

Create a history with 1 system message, 2 normal Q&A turns, 1 tool-calling turn with 4 messages, and 1 final Q&A turn. Separately count:

- Total messages.
- Number of turns.
- Assumed tokens if individual message sizes are known.
- Number of model calls that may occur during tool calling.

Then set `maxMessages(8)` and explain why boundary trimming can leave **7 messages** instead of exactly 8, as in Section 5's example.

**Pass criterion:** show that the first `AssistantMessage` in the raw cut region is not a valid turn start.

### Exercise B — Testing MessageWindowChatMemory Directly

Use the code in Section 9 to add 3 turns into memory with `maxMessages(5)`. Read `memory.get(id)` and confirm the remaining message count. Add a `SystemMessage`, add enough turns to trigger eviction, and observe how the system message is retained.

**Pass criterion:** do not assume “each added message equals one turn”; verify actual boundaries.

### Exercise C — Designing a Token Budget

Given contextLimit = 2,048, history = 830, other system/tools = 160, RAG = 650, user = 120, output reserve = 400, and buffer = 150.

1. Compute projected total tokens.
2. Determine the budget overrun.
3. Propose at least **two options**: reducing RAG or dropping complete older turns.
4. Evaluate the accuracy cost of each option.
5. Write pseudocode selecting a suffix of intact turns within budget.

**Pass criterion:** exact total **2,310 tokens**, overrun **262 tokens**, and solution never cuts mid-turn.

### Exercise D — Monitoring ChatClient Usage

Create a ChatClient with `MessageChatMemoryAdvisor` and a test repository. Using a stable conversation ID, run several requests with varying user prompt lengths and inspect `ChatResponse` with `getMetadata().getUsage()`.

Record: `promptTokens`, `completionTokens`, `totalTokens`, retained message count, presence of RAG documents, and latency. Do not log full user text.

**Pass criterion:** clearly demonstrate that `maxMessages` does not enforce a hard token cap and post-request usage does not replace pre-request checks.

### Exercise E — Important Information Outside the Window

The user says “Friday evening I only have 10 minutes” in an early turn. Several turns later, ask the model to plan Friday's schedule. Compare three options:

1. Pure recent window.
2. Recent window plus a summary retaining the Friday exception.
3. Recent window plus Vector Store retrieval.

**Pass criterion:** articulate pros/cons across accuracy, privacy, cost, and ability to retrieve older facts.

### Self-Check Questions

1. Why does `maxMessages(20)` not mean 20 conversation turns?
2. When a tool call creates multiple extra messages, what is the risk of cutting mid-turn?
3. In Spring AI 2.x, how does `MessageWindowChatMemory` eviction handle `SystemMessage` and turn boundaries?
4. If one turn has more messages than `maxMessages`, what can happen?
5. Which allocations must a token budget subtract before reserving room for history?
6. Why can character-based token counting be inaccurate on Vietnamese/JSON/code?
7. What does `ChatResponse.getMetadata().getUsage()` measure, and why is it insufficient to prevent pre-request failures?
8. Does Vector Store top K replace token control or preserve turn order?
9. Does persisting `ChatMemoryRepository` guarantee keeping the entire transcript?
10. How does Session Memory change the relationship between the event log and the context view?
11. If a summary drops a time exception, how should the application handle it?
12. Why does trimming not replace owner/tenant verification for a conversation ID?

## 16. Summary

**Trimming by message count** is simple and easy to configure via `MessageWindowChatMemory.maxMessages(...)`, yet **does not directly limit tokens**. **Trimming by token count** better reflects actual model capacity, but requires a suitable tokenizer/estimator and checking the entire request—including system prompt, tool schemas, RAG, current user input, output reserve, and safety margin. **Trimming by turn boundaries** keeps Q&A–tool chains intact and avoids starting history with a dangling reply.

In Spring AI 2.x, `MessageWindowChatMemory` combines a message-count ceiling with turn-boundary eviction and `SystemMessage` preservation; the resulting message count may be **lower** than `maxMessages`. In real systems, combine a **turn-bounded context view + final token budget + appropriate information selection**, while storing transcripts/events separately if the business requires full history.

**Context budgeting is both a technical and product decision**: reducing tokens must be balanced against accuracy, privacy, cost, latency, and consistency. New applications on Spring AI 2.1+ should consider **Session Memory** to decouple conversation logs from prompt views, while still implementing explicit token checks and authorization.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, 20-message default, system messages, turn-boundary eviction, and Session Memory.
- [Spring AI 2.0 Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html): whole-turn eviction and cases where a turn exceeds `maxMessages`.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, advisor context, and Memory Advisors.
- [Spring AI Reference — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `Usage.getPromptTokens()`, `getCompletionTokens()`, and `getTotalTokens()`.
- [Spring AI API — Usage](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/metadata/Usage.html): usage metadata contract.
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): Advisors and injecting Vector Store content into prompts.
