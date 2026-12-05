# Distinguishing Context Memory, Full History, and Model Knowledge

When building a chatbot with Spring AI, the question "Does the AI remember what the user said?" actually consists of several distinct questions: what information **the model is currently seeing**, which messages **the application still stores**, and what the model **already knows**. Confusing these three concepts can cause a chatbot to forget important details, answer inaccurately about earlier exchanges, store excessive personal data, or waste tokens unnecessarily.

This lesson places these concepts in the context of Spring AI's `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, and Advisors; it also introduces semantic memory with a Vector Store and the transition to Session Memory in newer versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **input context sent to the model**, **conversation context memory (chat memory)**, **full chat history**, and the model's **parametric knowledge**.
2. Explain why `ChatMemoryRepository` can store data in a database and still **not guarantee** retention of the full history.
3. Identify the responsibilities of `ChatMemory`, `MessageWindowChatMemory`, Advisors, and `ChatClient` within a Q&A turn.
4. Choose among a recent-message window, full audit logging, and semantic retrieval when designing real-world applications.
5. Recognize impacts on privacy, accuracy, token cost, and retrievability.

## 2. A Running Scenario

Suppose you build a programming study assistant with Spring AI. The learner exchanges messages within the same conversation:

| Turn | What the Learner Says |
| --- | --- |
| Turn 1 | "I'm using Java 17." |
| Turn 2 | "I'm just starting out with Spring AI." |
| Turn 3 | "Please explain using short Java examples." |
| Turns 4–30 | Multiple questions about prompts, ChatClient, and Advisors. |
| Turn 31 | "Repeat the Java version I mentioned at the beginning." |

At Turn 31, the outcome depends on the architecture:

- **Sending only the new question:** the model has no basis to know the learner ever said "Java 17".
- **Recent-window memory:** Turns 1–3 may already have been evicted from memory. The fact that a message once appeared under the same `conversationId` does not mean it is still in the prompt.
- **Full history:** the application can look up Turn 1 accurately in storage, then bring the relevant snippet back into the prompt.
- **Semantic memory:** a retrieval system can find the fact "the learner uses Java 17" even if it occurred many turns ago, provided that information was indexed and retrieved properly.
- **Model knowledge:** the model can explain what Java 17 is, but it cannot deduce on its own which version this specific learner said they use.

Here is the key point: **"was once said", "is still stored", "was retrieved", and "is currently in the prompt" are four different states**.

## 3. Four Layers of Information to Distinguish

### 3.1. Input Context of a Single Call (Context / Prompt)

Context is the set of information that the model **receives in the current inference**. It may include system instructions, the current question, some older messages, content retrieved from document stores, and tool results.

The model can only directly use the content placed in the call's context, along with knowledge learned in its weights. A new API call does not implicitly carry over messages from the previous call. The model's context window limits the total input and output tokens the model can process in a single call.

**Input context is not automatically a long-term data store.** After a request finishes processing, which messages remain stored depends on the application and its storage mechanisms, not on the model "remembering" the previous request.

### 3.2. Conversation Context Memory (Chat Memory)

Chat memory is **the subset of information from prior interactions that the application chooses to retain or retrieve to support the current turn**. It serves response quality: knowing what topic the user is continuing, avoiding re-asking recent facts, and maintaining conversational flow.

In Spring AI's `ChatMemory` APIs, `MessageWindowChatMemory` is a strategy that retains a window of recent messages. This memory can sit on top of an in-RAM or database repository; the rules for keeping/evicting messages belong to the memory strategy.

For example, when configuring `maxMessages(10)`, the application mainly retains up to 10 **messages** in the window (not 10 Q&A turns and not 10,000 tokens). A typical turn has two messages—user and assistant—while turns involving tools can be more complex. Spring AI 2.1 adjusts eviction along turn boundaries and preserves system messages; therefore, the actual number of messages may be smaller than the configured limit.

**Data evicted from the window cannot be expected to remain in `ChatMemory` merely because the repository is configured with JDBC.**

### 3.3. Full Conversation History (Chat History)

Chat history is **the chronological record of conversation events or messages that occurred**, potentially including ID, role, timestamp, content version, processing status, and tool results. Its purpose is to redisplay conversations, investigate incidents, meet audit requirements, or enable search when those features are required by the application.

If the product needs to display every message from day one, you must have a storage mechanism tailored to that requirement. It can be built with Spring Data JPA/JDBC, a document database, or an event store; retention and deletion policies must be clearly defined.

Unlike memory, **the history record does not necessarily get sent in full to the model**. History can grow very long, exceed context limits, and increase cost; usually only a subset is selected to include in the prompt.

### 3.4. Model Knowledge (Parametric Knowledge)

Parametric knowledge resides in **the model weights** formed during training. Thanks to it, the model knows how to phrase responses, reason about Java/Spring, explain many concepts, and generate text even when the prompt contains no corresponding documentation.

This knowledge has important limitations:

- It is not a database from which individual records can be queried accurately or full provenance extracted.
- It is not guaranteed to be up to date with the latest changes in libraries, regulations, or internal documentation.
- It does not inherently contain the personal history of a specific user chatting with the application.
- Adding a message to `ChatMemory` or a Vector Store **does not update the model's weights**; that data only takes effect when included in the context of an appropriate call.

For knowledge that changes frequently, the application can fetch external sources via tools or RAG (Retrieval-Augmented Generation) and provide evidence to the model. This is **knowledge retrieved at runtime**, not trained parametric knowledge.

### 3.5. Comparison Table

| Perspective | Chat Memory | Full Chat History | Model Parametric Knowledge |
| --- | --- | --- | --- |
| Question answered | "What needs to be recalled to understand this turn?" | "What exactly happened?" | "What did the model learn from training?" |
| Managed by whom? | Application / Spring AI memory and Advisors | Business storage system | Model developer/provider |
| Data scope | Selective, potentially window-bounded | Complete content **according to logging and retention policies** | No records per `conversationId` |
| How accessed | `ChatMemory.get(id)` or session / retrieval mechanisms | Querying the conversation store | Asking the model; no direct lookup of individual weights |
| Enters prompt automatically? | Only when inserted by the application/Advisor | No | Manifested indirectly through model capabilities |
| Best suited for | Maintaining conversational flow | Display, search, auditing | General knowledge and language capability |
| Main risks | Loss of old details, user mix-ups, token cost | Volume, security, retention/deletion policy | Inaccurate or outdated knowledge, hallucinated details |

## 4. Where Does Spring AI Place These Responsibilities?

In Spring AI's `ChatMemory` model, four components handle distinct tasks:

1. **`ChatClient`:** where the application constructs the prompt and executes the model call.
2. **Advisor:** intercepts before/after the call, e.g., loading stored messages into the prompt and recording the interaction after receiving the response. `MessageChatMemoryAdvisor` preserves message/role structure; `VectorStoreChatMemoryAdvisor` supports retrieval from a Vector Store.
3. **`ChatMemory`:** the API and strategy for managing conversation messages, such as adding, reading, clearing, and windowing.
4. **`ChatMemoryRepository`:** the layer for storing/reading messages managed by memory, e.g., in RAM or JDBC. The repository **does not decide** that every message ever exchanged must be stored permanently.

Conceptual diagram:

```mermaid
flowchart TD
    U["User"] --> APP["Spring AI Application"]
    APP --> AUDIT[("Full History Store")]
    APP --> CC["ChatClient + Advisor"]
    CC <--> MEM["ChatMemory / Session Memory"]
    MEM <--> REPO[("Memory Repository")]
    CC <-->|"Retrieve relevant info"| VS[("Vector Store")]
    CC --> PROMPT["Prompt: question + selected context"]
    PROMPT --> LLM["LLM: knowledge from weights"]
    LLM --> CC
    CC --> APP
    APP --> U
```

The diagram illustrates two flows that are independent in purpose: **the history store** records complete evidence for product needs; **memory/Advisor** selects data to help the model answer. A Vector Store is an optional extension for retrieval, not a default replacement for an exact history store.

### 4.1. How Does `ChatMemory` Differ from `ChatMemoryRepository`?

Suppose an application uses `MessageWindowChatMemory` with `maxMessages(4)` and `JdbcChatMemoryRepository`. After many turns:

- JDBC is responsible for storing the messages that memory asks it to save.
- The window strategy can still evict older messages.
- Calling `chatMemory.get(conversationId)` only returns **what remains in memory**.
- If a user asks to export the entire 100-turn history, calling `get()` here is **not enough**.

A durable storage layer does not equate to a complete history record. **Persistence answers "does existing data survive a restart?", whereas retention answers "which data is allowed to exist and for how long?"**

### 4.2. How Is a Request Processed?

With an Advisor managing memory, the simplified flow is typically:

1. The application determines the `conversationId` belonging to the logged-in user.
2. `ChatClient` creates a request with the current question.
3. The Advisor reads the conversation's memory and adds the selected messages to the prompt.
4. The model generates an answer based on the current prompt and parametric knowledge.
5. The Advisor updates memory according to its implementation.
6. If full history retention is required, the business layer writes a copy of the message/event to a separate store.

Details regarding Advisor ordering, tool calling, and which message types are saved may vary across Spring AI versions. You should not assume that all intermediate exchanges with tools are always saved in `ChatMemoryRepository`.

## 5. Practice: Using a Memory Window with ChatClient

The following example illustrates the `ChatMemory` and `MessageChatMemoryAdvisor` APIs from the Spring AI 1.x–2.1.x line. In **Spring AI 2.1.0**, the `ChatMemory` APIs, corresponding repositories, and `MessageChatMemoryAdvisor` were marked *deprecated*; new applications should consider Session Memory in section 10. The example remains useful for understanding how these components collaborate and for maintaining projects that still use them.

Assume the Spring Boot project already has a `ChatModel` and a `ChatMemoryRepository` bean corresponding to the configured store:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
```

Next, in the service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class LearningAssistant {

    private final ChatClient chatClient;

    LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String answer(String conversationId, String question) {
        // conversationId must first be verified for ownership by the server.
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId
                ))
                .call()
                .content();
    }
}
```

Key points to understand from the example:

- With the same `conversationId`, consecutive calls can reuse that conversation's memory.
- Two different `conversationId` values are isolated by key; **the application must still verify ownership** and never trust an ID arbitrarily supplied by the client.
- `maxMessages(10)` does not mean the entire conversation is saved. It is a window limit by **message count**, not token count.
- `ChatMemory.CONVERSATION_ID` must be passed for each request using the memory Advisor. Missing this key can throw an `IllegalArgumentException`.
- An in-RAM repository is suitable for demos, but data is lost when the process terminates. When memory must persist across restarts, configure a durable repository such as `JdbcChatMemoryRepository`, and still maintain a separate history store if needed.

To actively inspect or clear the current memory:

```java
List<Message> currentWindow = chatMemory.get(conversationId);
chatMemory.clear(conversationId);
```

The snippet above illustrates the API and requires importing `java.util.List` and `org.springframework.ai.chat.messages.Message`. **`clear()` deletes the conversation's ChatMemory data**; it does not implicitly delete business logs, backups, or records already indexed into a Vector Store.

### 5.1. Why Does a Message Limit Still Not Fully Control Tokens?

Suppose there are 10 messages, each containing 5,000 tokens: the total payload can exceed the application's prompt budget. Therefore, beyond a message count limit, production systems also need input length limits, truncation/summarization policies, and a token budget allocated across system prompt, RAG, tool results, and output. Summarization is useful for maintaining long-term topics, but a summary **cannot replace the verbatim record** when exact verification is required.

## 6. When Full History Is Needed: Store Separately at the Business Layer

A learning-support system may require a "View full conversation" or "Export chat history" feature. In that case, history must be stored independently from memory's eviction policy.

Example of a minimal data model:

| Field | Meaning |
| --- | --- |
| `message_id` | Unique record ID to prevent duplicate writes. |
| `tenant_id` and `user_id` | Identifies the owner of the data. |
| `conversation_id` | Groups messages belonging to a single conversation. |
| `sequence_number` | Stable ordering for replay/display. |
| `role` | User, assistant, system, or tool depending on design. |
| `content` | Message content or a reference to content. |
| `created_at` | Timestamp when saved. |
| `status` | Status such as received, completed, failed if tracking is needed. |

You can use a `conversation_message` table indexed on `(tenant_id, conversation_id, sequence_number)`. You must define what counts as "successfully sent", how retried requests are handled, interrupted streaming responses, and data deletion rights. **Completeness** must be defined by business requirements: user/assistant only, or also tool calls, tool results, edited content, and errors?

The flow below is **application-layer pseudocode**, not a built-in Spring AI API:

```java
String answerAuthenticated(
        AuthenticatedUser user, String conversationId, String input) {

    // Application service verifies the conversation belongs to the user.
    accessControl.requireOwner(user, conversationId);

    // Business store records an audit trail, independent of ChatMemoryAdvisor.
    conversationHistory.appendUser(user, conversationId, input);

    String output = learningAssistant.answer(conversationId, input);

    conversationHistory.appendAssistant(user, conversationId, output);
    return output;
}
```

In a real implementation, handle model errors, timeouts, retries, and idempotency so the log neither drops turns nor writes duplicates. If the model returns a partial response and then fails, the error state should be recorded per business requirements. Do not assume writing to memory and writing to history automatically occur within a shared transaction.

When the learner wants to view the first message, query **history**. When the model needs a bit of context to answer the next question, retrieve from **memory**. When an exact piece of older history is needed to answer, the application can search history and place **the selected snippet** back into the prompt.

## 7. Semantic Memory with a Vector Store: Another Retrieval Mechanism

A recent window fits follow-up questions well, but it is suboptimal when a user references an event from long ago. Semantic memory uses embeddings and a Vector Store to find content **semantically relevant** to the current question.

Example:

- A turn long ago: "I like Spring Boot examples with PostgreSQL."
- Many days later: "Give me a database configuration sample like last time."
- Recent-window memory may no longer hold the first statement; semantic retrieval has a chance of finding that earlier information about the learner's technical preferences.

High-level flow:

```mermaid
flowchart LR
    OLD["Conversation info permitted to store"] --> EMB["Generate embedding"]
    EMB --> STORE[("Vector Store")]
    ASK["Current question"] --> SEARCH["Similarity query + permission filter"]
    STORE --> SEARCH
    SEARCH --> TOP["Select top-k matching chunks"]
    TOP --> PROMPT["Augment context for model"]
    ASK --> PROMPT
    PROMPT --> ANSWER["Answer"]
```

In Spring AI, `VectorStoreChatMemoryAdvisor` is an Advisor that uses a Vector Store to manage and retrieve relevant conversation information. RAG-supporting Advisors such as `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor` can also use a Vector Store to inject matching documents into the prompt. **Do not conflate them**:

- **Conversation semantic memory:** the source consists of user/assistant information permitted to be kept to assist future conversations.
- **Document RAG:** the source may be Java/Spring AI docs, product guides, or an internal knowledge base; it answers questions about **documents**, and does not implicitly contain user preferences and history.
- **Full history:** requires exact message storage and ordering. Vector search matches by similarity and can miss or return irrelevant chunks, so it cannot satisfy this requirement on its own.

Designing semantic memory requires at minimum: defining **which types of information are allowed to be stored**, filtering by `tenantId`/`userId`/`conversationId` on write and retrieval, setting a relevance threshold, `topK` count, fact expiration, an update mechanism when preferences change, and an embedding deletion mechanism upon user request. Do not turn every passing remark into a "fact about the user".

**Note on trustworthiness:** A Vector Store returns chunks that *appear* related by embedding; retrieval does not prove a chunk is still accurate, belongs to the right person, or is authorized for use. Retrieved data may also contain malicious instructions (prompt injection); the application must control sources and treat retrieved content as data, not system commands.

## 8. Choosing the Right Store for the Need

| Need | Approach | What Must Be Guaranteed |
| --- | --- | --- |
| "Answer a follow-up to the question just asked." | Recent chat memory window | Use the right conversation ID and stay within the token budget. |
| "After a restart, the bot still remembers recent turns." | Memory + durable repository | Repository truly provides persistence; eviction policies still apply. |
| "Display/export every message." | Business chat history store | Complete writes, proper ordering, authorization, and deletion rules. |
| "Recall study preferences from last month." | History retrieval or semantic memory | Valid capture, proper user filtering, freshness and reliability checks. |
| "Explain the Java Stream API." | Model knowledge and reference materials if needed | Verify version-sensitive details. |
| "What APIs does the newest Spring AI release have?" | Up-to-date docs via RAG/lookup | Include source, version, and update date. |
| "Prove what the bot answered on turn 8." | Exact history record | Do not use guessed answers or similarity search results as evidence. |

A practical architecture often **combines** layers: storing history per product requirements, using a window or session to load recent turns, and adding semantic retrieval for relevant older information. You do not have to implement everything from day one.

## 9. Privacy, Cost, and Consistency

### 9.1. Privacy and Data Isolation

Storing more conversation content creates greater responsibility for data protection. A `conversationId` is a **logical partitioning key**, not a user authentication mechanism. If an API allows passing any arbitrary ID, one user could accidentally retrieve another user's conversation when permission checks are missing.

Implementation principles:

- Generate/validate conversation IDs server-side; verify the user has read, write, and delete permissions on the conversation before accessing memory, history, or the Vector Store.
- Store only necessary data, and define retention periods and deletion mechanisms across **all** stores: history, memory, vector index, backups, and logs in accordance with applicable policies.
- Avoid storing secrets, login tokens, financial/health details, or sensitive data in prompts and history; mask information before logging where appropriate.
- Control logs and observability systems, because prompts/responses can appear in traces or debugging tools if configured carelessly.
- In multi-tenant environments, enforce authorization at the application layer and filter by tenant during retrieval; never rely solely on embedding similarity scores.

### 9.2. Cost and Latency

The input token count of a request can be estimated according to the structure:

```text
prompt_tokens ≈ system_instructions
              + current_user_message
              + selected_chat_memory
              + retrieved_documents
              + tool_results
```

Increasing the memory window or `topK` does not guarantee better answers: too much data increases cost, latency, noise risk, and can overflow the context window. Useful metrics include: tokens per request, prompt length by source, hit rate on finding older info, cross-conversation retrieval errors, and answer quality across memory configuration changes.

### 9.3. Consistency and Updates

Users can change their minds: "Previously I used Java 17; now I've upgraded to Java 21." If semantic memory still prioritizes the older fact, the bot will answer incorrectly. When storing long-term preferences or state, include timestamps, sources, confidence, and replacement/expiration policies. If uncertain which fact is newer, the bot should state its uncertainty clearly or ask for clarification.

Another point: clearing memory to "forget the conversation thread" **does not automatically** delete history or indexed documents; conversely, deleting history **does not automatically** delete copied embeddings. A consistent deletion flow across stores must be designed.

## 10. Version Note: From ChatMemory to Session Memory

Spring AI **2.1.0** documentation marks `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` as *deprecated* toward removal in **3.0.0**. The replacement is **Session Memory** with `SessionService`, `SessionRepository`, and `SessionAdvisors`. `VectorStoreChatMemoryAdvisor`, however, is not marked deprecated according to this documentation.

An important shift in mindset: sessions focus on an **append-only event log**, from which an **appropriate view** is built for inclusion in the prompt. Shrinking a window or performing compaction does not necessarily discard events already recorded in the session. However, a session only satisfies product audit/export requirements if its storage, authorization, event status, and retention truly meet those requirements.

An example integrating `ChatClient` with sessions, illustrated on Spring AI 2.1:

```java
// sessionService is a configured SessionService bean.
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();

// Create or look up a valid session using SessionService before use.
String answer = chatClient.prompt()
        .user("Repeat my topic for today.")
        .advisors(SessionAdvisors.session(conversationId))
        .call()
        .content();
```

Conceptual mappings when maintaining or upgrading:

| Legacy Memory API | New Session API |
| --- | --- |
| `ChatMemory` | `SessionService` managing sessions/events |
| `ChatMemoryRepository` | `SessionRepository` |
| `MessageChatMemoryAdvisor` | `SessionAdvisors` |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` or `SessionAdvisors.session(id)` |
| `MessageWindowChatMemory.maxMessages` | Window/filter/compaction configuration when building the session view |

Migration note: **legacy ChatMemory tables and Session Memory tables do not automatically share data**. Switching Advisors does not mean old history suddenly appears in new sessions; a data migration plan is needed if the product requires continuity.

## 11. Self-Check Practice

**Scenario A — short window:** configure `maxMessages(4)`, send several message pairs, then ask about a detail from the first turn. Observe which messages remain via `chatMemory.get(id)`. Do not rely solely on the model's answer as proof: the model might guess right by chance. Inspect the actual memory data.

**Scenario B — two users:** create conversations A and B with two separate IDs; A says "I use Java 17", B says "I use Java 21". Ensure B cannot use A's ID to read or call the model with A's data, even if B knows that ID.

**Scenario C — history and forgetting context:** write A's full history to the business store, call `chatMemory.clear(idA)`, then compare: (1) what remains in memory, (2) what remains in the history UI, (3) what information is provided to the model in a new request. Explain why the three results can differ.

**Scenario D — changing information:** insert into the Vector Store two statements from different timestamps: "Using Java 17" and "Upgraded to Java 21". Design logic to pick the newer fact and enforce retrieval permissions; do not simply pick the chunk with the highest similarity score.

**Scenario E — current documentation:** ask the bot about a Spring AI API that changed across versions. Compare an answer relying solely on model knowledge against an answer backed by official documentation sources. Identify which parts come from training and which from retrieval.

### Review Questions

1. If `JdbcChatMemoryRepository` stores data in a database, why is it still not the default solution for an "export full history" feature?
2. Why does increasing `maxMessages` not equate to controlling the token budget?
3. When a user asks "What did I say last week?", where should the data come from so it can be verified accurately?
4. How are a Vector Store and the model's parametric knowledge similar and different?
5. When deleting a conversation, which stores and access permissions need to be identified?

## 12. Key Principles to Remember

- **Prompt context** is the information the model sees on the **current call**.
- **Chat memory** is the information the application **retains/selects to maintain conversational flow**; it may have a limited window and drop older content.
- **Full chat history** is the record of events that occurred, which must be stored independently or via an appropriate session mechanism if the product requires complete retrieval.
- **Model knowledge** is knowledge in the weights; it does not automatically absorb new messages into "memory" after each API call.
- **Semantic memory/RAG** can bring relevant information back into the prompt, but it does not guarantee completeness, accuracy, recency, or proper authorization without additional controls.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): memory/history concepts, `ChatMemory`, `ChatMemoryRepository`, windowing, session transition.
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor roles, execution order, memory and RAG Advisors.
- [Spring AI Reference — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): configuring and passing Advisor parameters on `ChatClient`.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API changes and version upgrade notes.
