# Flow of Reading Memory, Augmenting Context, Calling the Model, and Saving Responses in Spring AI

## 1. Why Is It Important to Understand the Full Lifecycle of a Conversation Turn?

When calling a language model through `ChatClient`, the application typically sends an independent request. The model does not automatically know what the user said in earlier calls. For example:

1. User: **"I am learning Spring AI to build a customer support assistant."**
2. Assistant: **"You can start with ChatClient and Advisors."**
3. User: **"So what information do I need to save first?"**

At the third turn, the phrase "what information" only makes sense when relevant history is included in the current model call. Spring AI supports this using `ChatMemory`, `ChatMemoryRepository`, and **Memory Advisors** attached to `ChatClient`.

This lesson belongs to the **Overview** chapter of **SPRING_AI_MEMORY_ADVISORS**, focusing on a specific cycle: **identify conversation → read memory → augment context → call model → save messages and response → reuse on the next turn**. Understanding this cycle properly helps you build systems capable of remembering conversations, bounding context windows, extending to semantic memory with a Vector Store, and addressing privacy, cost, and consistency requirements.

### Learning Outcomes

After this lesson, you will be able to:

- Describe the responsibilities of `ChatClient`, Memory Advisors, `ChatMemory`, `ChatMemoryRepository`, and `ChatModel` within a Q&A turn.
- Distinguish **stored history** from **the context actually sent to the model**.
- Implement a `ChatClient` with memory keyed by `conversationId` and explain where data is read and written.
- Recognize issues that must be solved with multiple users, concurrent requests, semantic queries, model errors, or streaming responses.

## 2. Components and Responsibility Boundaries

| Component | Role in the Flow | Key Takeaway |
| --- | --- | --- |
| Application and `ChatClient` | Receives the question, sets up the prompt, and calls the model via the Advisor chain | Every call must be tagged with the right conversation identity. |
| `conversationId` | Logical key to read/write a conversation's history | Must belong to the right user or tenant; merely possessing an ID is not proof of read authorization. |
| Memory Advisor | Intercepts the `ChatClient` flow to fetch history, assemble context, and update memory | This is where memory operations are automated for calls passing through the Advisor. |
| `ChatMemory` | API managing messages per conversation, e.g., `get`, `add`, `clear` | Can enforce a message-window retention policy. |
| `ChatMemoryRepository` | Mechanism for storing and retrieving messages at the data layer | Choosing in-memory, JDBC, or another backend determines survival across restarts and multi-instance runs. |
| `ChatModel` | Receives the assembled context and generates a response | The model does not directly query the application's memory database. |
| `VectorStore` (optional) | Searches for relevant pieces of information by semantic similarity | Suitable for long-term recall; does not replace authorization rules or ordered conversation history. |

An important distinction:

- **Data in memory** can consist of many stored messages, or separate knowledge snippets indexed for search.
- **Context of the current call** consists only of the information selected and injected into the prompt by the application/Advisor. A message existing in storage does not mean the model will always see it.
- **Model state** is not synonymous with application memory. Writing to `ChatMemoryRepository` is behavior of the Spring AI system, not "the model remembering on its own".

## 3. End-to-End Processing Cycle of One Turn

The following diagram depicts the **typical logical flow** when using a Memory Advisor. Exact write timing, message merging, and streaming support depend on the Advisor, Spring AI version, and application configuration; the diagram is not meant to depict every internal call of each implementation.

```mermaid
sequenceDiagram
    autonumber
    participant U as User / API
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as ChatModel
    U->>C: Send question and conversationId
    C->>A: Pass request into Advisor chain
    A->>M: get(conversationId)
    M->>R: Read stored messages
    R-->>M: Conversation history
    M-->>A: History per memory policy
    A->>A: Combine history, question, and other context
    A->>L: Send context-augmented prompt
    L-->>A: Model response
    A->>M: add(conversationId, messages to save)
    M->>R: Write/update history per policy
    A-->>C: Response through Advisor
    C-->>U: Return answer
```

In real systems, some steps may overlap: an Advisor may update input messages before calling the model or update both input and output after receiving the result. The architectural invariant is that **retrieved history must be relevant to the current call**, while **persisted data must form an accurate basis for the next turn**.

### Step 1 — Identify the Conversation and Access Permissions

The application receives the question, extracts the authenticated user's identity, determines the `conversationId`, and verifies the user is authorized to access that conversation. For example, two conversations `conversation-101` and `conversation-202` must keep their data separate even when sharing the same `ChatClient` and repository.

`conversationId` is a memory routing key; **it does not guarantee authorization on its own**. Never trust a client-supplied ID and use it to read arbitrary history. In multi-tenant systems, use tenant-scoped internal keys and verify ownership on the server before calling `ChatClient`.

### Step 2 — Memory Advisor Reads Stored History

The Advisor uses the ID from the request to retrieve memory, conceptually equivalent to:

```java
List<Message> history = chatMemory.get(conversationId);
```

`ChatMemory` delegates storage to `ChatMemoryRepository` according to the configured implementation. On the first turn, history is usually empty; on subsequent turns, the result can include earlier `UserMessage` and `AssistantMessage` entries. If `MessageWindowChatMemory` is applied, the storage window retains only the configured number of messages rather than the entire unbounded conversation.

**Do not confuse `maxMessages` with Q&A turn count or token count.** One turn typically has at least one user message and one assistant message; system messages, tool messages, and large payloads also affect context capacity. A message limit does not guarantee the prompt always stays under the model's token threshold.

### Step 3 — Inject Memory into the Current Request

With `MessageChatMemoryAdvisor`, history is appended as conversation messages, preserving roles like user/assistant. Conceptually, the model receives a structure roughly like:

```text
System: You are a Spring AI study assistant; answer clearly and safely.
User (old): I am learning Spring AI to build a customer support assistant.
Assistant (old): You can start with ChatClient and Advisors.
User (new): So what information do I need to save first?
```

The application's system message, history fetched from memory, and the new question originate from different sources. Their order and roles must be preserved sensibly so the model knows which sentence is the current request and which is prior context.

If using `PromptChatMemoryAdvisor`, history may be placed into the **prompt text** instead of being added as separate messages. These two approaches differ in how they preserve message roles, prompt formatting, and prompt injection defenses. When clear role boundaries matter, prefer message-based Advisors.

At this step, RAG documents or semantic memories retrieved from a Vector Store can also be added. Retrieved content should be placed in a **reference data** section and must not be allowed to override system instructions or leak data from another conversation.

### Step 4 — `ChatClient` Calls the Model

After the Advisors prepare the request, `ChatClient` forwards the payload to `ChatModel`. The model generates an answer based on the context it actually receives; it cannot directly read every row in the repository or Vector Store.

For example, if the history provides the intent "build a customer support assistant", the model can explain saving `conversationId`, relevant message pairs, and retention policies. Without that history, the question "what information to save" might be misunderstood or answered too generically.

Capabilities such as tool calling, structured output, or streaming responses can introduce multiple intermediate steps. Do not assume every tool message or streamed token is automatically saved by a Memory Advisor; check the behavior of your Advisor and version if your application relies on them.

### Step 5 — Update Memory and the Repository

In a normal successful flow, the Memory Advisor writes the appropriate messages of the current turn to `ChatMemory`: the user input and assistant response needed so the next call has context. With `MessageWindowChatMemory`, the write operation may simultaneously evict older messages according to the window limit. The repository is responsible for persisting the state that memory decides to retain.

For example, with a sufficiently large window, after two turns, a conversation's memory might look like the table below:

| Order | Role | Illustrative Content |
| --- | --- | --- |
| 1 | User | I am learning Spring AI to build a customer support assistant. |
| 2 | Assistant | You can start with ChatClient and Advisors. |
| 3 | User | So what information do I need to save first? |
| 4 | Assistant | Identify the conversation and determine which messages to store... |

That does not mean **rewriting the entire history again** on every turn. Memory appends new messages according to its implementation policy. If the application already attaches a Memory Advisor, manually calling `chatMemory.add(...)` again for the same turn can create duplicate records.

### Step 6 — Next Turn Reads Back the Updated Memory

When the user asks a follow-up, the application sends the **same `conversationId`** so the Advisor fetches the latest context. If the ID changes, a non-persistent repository is used across restarts, or the previous request failed to save, the history may not be available. This is the first place to check when a user remarks "the assistant forgot my previous question".

## 4. Spring AI Example: `ChatClient` Combined with a Memory Advisor

The following snippet illustrates configuration using **Spring AI 1.x**'s builder API. It assumes the application already has a `ChatClient.Builder` provided by model configuration and matching Spring AI dependencies. Imports are included for clarity; an in-memory repository is used so the read/write cycle can be observed immediately within one process.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient memoryChatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("You are a Spring AI guidance assistant.")
                .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Service sending questions with the conversation key:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class LearningAssistant {

    private final ChatClient chatClient;

    LearningAssistant(ChatClient memoryChatClient) {
        this.chatClient = memoryChatClient;
    }

    // Only call after the API layer has authenticated and verified conversationId ownership.
    String reply(String conversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
```

Example of sequential calls:

```java
assistant.reply("conversation-101", "I am building an order support chatbot.");
assistant.reply("conversation-101", "What context should I store?");

// Different ID: must not inherit conversation-101's history.
assistant.reply("conversation-202", "What context should I store?");
```

**Reading the code flow:**

1. `MessageChatMemoryAdvisor` is attached once to `ChatClient`; calls made through this client pass through the Advisor.
2. `.advisors(spec -> spec.param(ChatMemory.CONVERSATION_ID, conversationId))` provides the key per turn; never hardcode a single shared ID for all users.
3. `MessageWindowChatMemory` retains at most 12 messages according to its window policy. This is a message-count capacity limit, not a token limit.
4. `InMemoryChatMemoryRepository` holds data in process memory. Restarting the application or routing a request to another instance with separate memory loses or misses the expected history; production environments usually need a shared, durable repository.

**Decision point:** Once the Advisor is attached as above, business code does not need to call `chatMemory.get()` before and `chatMemory.add()` after each `chatClient.prompt()`; the Advisor handles the read/write flow. You can manipulate `ChatMemory` directly when intentionally building a custom pipeline, but designate a single place responsible for writes to avoid duplicate messages.

## 5. Observing a Conversation Over Time

Suppose the repository starts empty and the application uses a sufficiently large window:

| Point in Time | Data Advisor Reads | Context Sent to Model | Data Available for Next Turn |
| --- | --- | --- | --- |
| Before Turn A | No history | System + question A | None yet |
| After Turn A succeeds | — | — | User A + Assistant A |
| Before Turn B (same ID) | User A + Assistant A | System + A + answer A + question B | User A + Assistant A |
| After Turn B succeeds | — | — | A and B in order, if still in window |
| Turn C (different ID) | C's own history | System + question C + C's history (if any) | Must not include A/B data |

At Turn B, the new question must appear **once**. A common bug is manually appending history inside `.user(...)` while also configuring `MessageChatMemoryAdvisor`, causing the model to see duplicate content and consume extra tokens.

To diagnose an "amnesia" issue, compare three points: the request's `conversationId`, the messages retrieved from `ChatMemory`, and the final messages sent to `ChatModel`. That reveals whether the bug lies in identification/storage or prompt assembly. When logging, prefer logging anonymized IDs, message counts, and processing durations; do not log verbatim sensitive conversations.

## 6. Memory Windows, Token Limits, and Trade-Offs

A longer history is more likely to contain helpful details, but costs more tokens, increases latency and expense, and can dilute the model's attention. `MessageWindowChatMemory` partially addresses this by keeping a finite number of messages. For example, with a limit of 6 messages where each turn produces one user + one assistant message, after many turns only a subset of recent pairs remains; exact eviction depends on the retention policy and message types present.

Context management approaches should be distinguished:

| Strategy | How It Works | Best Suited When | Limitation |
| --- | --- | --- | --- |
| Message window | Retains only a recent count of messages | Continuous Q&A with little dependence on the distant past | May evict an important older decision. |
| Conversation summarization | Generates summaries of older portions and brings them back when needed | Long conversations with decisions that must be preserved | Risk of losing details or compounding summary errors. |
| Retrieval from Vector Store | Finds information snippets similar to the new question | Recalling preferences, events, or knowledge from the distant past | Results are not guaranteed complete or strictly chronological. |
| Combined | Recent window + summary/relevant knowledge | Assistants with long working sessions and recall requirements | Requires controlling relevance, permissions, and token budget. |

You can estimate the budget before calling the model:

```text
Input tokens ≈ system/developer instructions
             + selected history
             + retrieved/summarized data
             + current question

The total budget must leave room for the model's output tokens.
```

For example, on a model with a hypothetical 16,000-token context window, if 2,000 tokens are reserved for output and 1,000 tokens for instructions, the remaining content must fit within the remaining budget. This is only an illustrative calculation: actual limits must be taken from the model/provider and may include overhead for message formatting, tools, or multimodal content. Never treat `maxMessages(12)` as a guarantee that the prompt is always valid in length.

## 7. Where Does Semantic Memory via Vector Store Fit?

`ChatMemoryRepository` stores conversation history for lookup by **ID and order**. A Vector Store supports a different need: finding **semantically relevant** content even when it is outside the recent window. For example, after dozens of turns, a user asks "Which product did I say needed SSO integration?". A semantic query can locate matching information from data permitted to be stored.

The typical extension flow is:

```mermaid
flowchart LR
    A[Receive question and verify permissions] --> B[Read recent history from ChatMemory]
    A --> C[Retrieve relevant memories from Vector Store]
    B --> D[Assemble context within token budget]
    C --> D
    D --> E[Call ChatModel]
    E --> F[Save conversation turn via ChatMemory]
    E --> G{Any long-term knowledge allowed to save?}
    G -->|Yes| H[Validate and update semantic index]
    G -->|No| I[Do not write extra]
```

This is **an architectural option**, not automatic behavior of every Memory Advisor. Simply creating a `ChatMemoryRepository` does not generate embeddings or index a Vector Store. Semantic memory requires adding steps to select content, generate embeddings, store metadata, retrieve, and filter results (potentially via a custom Advisor or separate pipeline).

When designing retrieval, consider:

- **Filter access scope before taking results:** tenant, user, or conversation metadata must be enforced at the query or data-access layer. Searching "top K nearest" across all users can leak data.
- **Select content worth saving:** decisions, consented preferences, useful business facts; not every utterance belongs in long-term memory.
- **Record provenance and timestamps:** older memories may become outdated or contradict newer statements; apply update/deletion policies and prioritize recent information when appropriate.
- **Preserve proper roles:** retrieved text is reference data that may be wrong or contain malicious instructions; never treat it as system instructions.
- **Ensure deletion rights:** when a user requests memory deletion, cover the repository, summaries, vector index, and related copies per retention policy.

## 8. Error Handling, Streaming, and Consistency

The read–call–write flow has multiple failure points. Never assume "request sent" equates to "entire turn saved cleanly".

| Scenario | Risk | Application-Layer Handling |
| --- | --- | --- |
| Repository read error | Missing history or request failure | Define fail-fast policy vs. continuing without memory; never silently mix conversations. |
| Model call error/timeout | No valid answer yet; whether user input was saved depends on Advisor flow | Track turn state and retry strategy; avoid treating a failed call as a complete Q/A pair. |
| Repository write error | Response returned, but next turn does not see it | Instrument write failures, use controlled retries, and define storage guarantees per business need. |
| Two requests with same `conversationId` run concurrently | Both may read the same stale history and write in unpredictable order | Consider per-conversation serialization, locking/versioning, or conflict handling at the store. |
| Client retries after timeout | Duplicate questions or duplicate responses in memory | Use `requestId` and application-layer idempotency when deduplication is required. |
| Stream interrupted mid-way | User receives only a partial answer; memory may not update as expected | Define clear policy for saving complete responses, emitted partials, or discarding turns; verify Advisor behavior with streams. |
| Multi-step intermediate tool calls | History may not capture every tool call/result | Actively design audit/tool logs if workflows require replaying every action. |

Do not confuse **repository consistency** with **conversational correctness**. A transactional database still cannot decide on its own which of two questions must be processed first. For conversations requiring strict ordering (placing an order, editing config, confirming transactions), the application needs coordination at the `conversationId` level.

An in-memory repository is convenient for single-process practice, but insufficient for multi-instance deployments or persistence across restarts. A durable repository like JDBC helps data survive longer, yet still requires schema migrations, data protection, retention limits, and history cleanup. Having a durable repository also does not mean the model remembers questions indefinitely: a windowing policy can still evict older messages.

## 9. Privacy and System Observability

Memory makes assistants more useful, but it can also store sensitive data. Before enabling persistent storage, define why data is stored, who can access it, and when it can be deleted.

In real-world applications:

1. **Authentication and authorization:** verify the user owns the conversation before passing `conversationId` to the Advisor; apply equivalent checks to semantic queries.
2. **Data minimization:** do not store secrets, access tokens, passwords, or personal data unnecessary for conversational goals. Consider filtering/redacting before writing and before sending to third-party models.
3. **Retention and deletion:** implement session expiration, history deletion, and cleanup of related vector/summary data per policy.
4. **Bounded logging:** measure read/write latency, retrieved message counts, estimated tokens, Advisor errors, and model performance; avoid logging full prompts/responses by default.
5. **Prompt injection defense:** distinguish current user input, history, and retrieved documents. Previously stored content must never become instructions with higher priority than system instructions.

Useful operational metrics include: memory retrieval success rate, injected message count, input/output tokens, repository read latency, model call latency, write errors, and window eviction counts. With real data, correlate measurements via correlation/request IDs while preventing IDs from leaking user identity.

## 10. Practice: Observing the Read–Write Flow

Run the following scenario on an application configured with `MessageChatMemoryAdvisor`; before testing in production, use an appropriate repository:

1. **First turn:** call `reply("demo-A", "I am building an order lookup chatbot.")`. Verify the store contains this turn's data upon success.
2. **Follow-up turn:** call `reply("demo-A", "Which data fields should I remember?")`. Observe that the answer builds on the order-chatbot context.
3. **Conversation isolation:** using `demo-B`, ask the same question "Which data fields should I remember?". `demo-A`'s history must not appear in `demo-B`.
4. **Window check:** send enough turns to exceed `maxMessages`. Observe older messages being dropped from policy-retained history while recent turns remain available.
5. **Application restart:** if using `InMemoryChatMemoryRepository`, verify old data does not persist into a new process; if using a durable repository, verify reading back from the same store.
6. **Simulate errors or retries:** check how the application behaves if the model errors, writes fail, or the same request is resent. Do not assume identical behavior across all Advisors/versions.

In each experiment, record three states separately: **history before turn**, **context passed to model**, and **history after turn**. This observation reveals where data is lost, duplicated, truncated, or leaked into another conversation.

### Self-Check Questions

- Why can two requests with the same question but different `conversationId`s receive different answers?
- If `ChatMemoryRepository` holds 100 messages, why might the model still see only the last few messages?
- What can happen if you both manually call `chatMemory.add()` and use `MessageChatMemoryAdvisor` for the same turn?
- Why does a Vector Store need authorization metadata even when messages in `ChatMemory` are already partitioned by conversation?
- When a streaming response is interrupted, how should the response-saving policy be defined so the next turn does not receive skewed history?

## 11. Principles to Carry into Implementation

A memory-enabled Spring AI system operates reliably when these boundaries are clear: **the application enforces access control and conversation identity; the Memory Advisor coordinates history during invocation; `ChatMemory` enforces the message policy; `ChatMemoryRepository` persists state; `ChatModel` processes only the context sent to it; and a Vector Store adds semantic retrieval when configured separately**.

Keeping the right `conversationId`, choosing a window policy aligned with your token budget, controlling what enters the prompt, and verifying Advisor write behavior are the four most important tasks when moving from a single-turn chatbot to a conversation-continuing assistant. As the system scales, also design for privacy, duplicate-request protection, ordering, and error observability so memory remains both useful and trustworthy.
