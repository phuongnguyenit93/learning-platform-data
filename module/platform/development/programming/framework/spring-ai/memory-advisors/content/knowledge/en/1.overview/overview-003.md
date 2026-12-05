# Distinguishing Short-Term Memory, Long-Term Memory, and RAG

When building a chatbot with Spring AI, three requirements often arise at the same time: **remembering what was just discussed**, **remembering useful information from previous sessions**, and **looking up external knowledge to answer accurately**. They correspond to *short-term memory*, *long-term memory*, and *Retrieval-Augmented Generation* (RAG). All three can inject additional context into a model call, but **their purpose, data sources, retrieval mechanisms, and lifecycles differ**.

In Spring AI, these concepts connect to `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, memory `Advisor`s, and `VectorStore`. Understanding these boundaries properly helps you design applications that continue conversations seamlessly without confusing a user's private data with reference documentation.

## 1. Foundation: Language Models Do Not Automatically Remember Previous Calls

An LLM call fundamentally processes only the messages, instructions, and data **sent in the current request**. If in the previous turn a user said "I am learning Spring AI" and in the next turn sends only "Give a Java example", the model does not inherently know that "Java" refers to a Spring AI example.

The application must actively maintain or retrieve context, then supply it back to the model. Putting data into a prompt **is not equivalent to retraining the model** and does not alter the model's weights.

Examples in a programming study assistant:

1. A user asks: "How does `ChatMemory` work?", then asks "Give an example." The system needs **recent conversation context** to know "example" refers to `ChatMemory`.
2. A user once chose "Prefer Java examples, explain in English" and wants the assistant to keep that preference in future sessions. The system needs **selectively remembered information**.
3. A user asks "How many seconds does the project documentation specify for AI call timeouts?". The system needs to **retrieve authoritative project documentation**, rather than guessing from conversation history.

These three scenarios suggest three distinct handling mechanisms.

## 2. Short-Term Memory: Maintaining the Flow of an Ongoing Conversation

**Short-term memory** stores and provides recent exchanges to interpret follow-up questions, pronouns, requests to revise an answer, or recently stated decisions.

- **Typical unit:** user and assistant messages, with roles and chronological order.
- **Retrieval key:** `conversationId`/`sessionId`, identifying the right conversation.
- **Selection method:** taking a window of the `N` most recent messages/turns, or summarizing/compacting history when exceeding the context budget.
- **Functional persistence:** old information may be pushed out of active context even though it still exists in a separate history store.
- **Goal:** understanding the next utterance, not serving as a globally searchable knowledge base.

Example:

```text
Turn 1 — User:   I am building a course management app with Spring Boot.
Turn 1 — AI:     Which part would you like to start with?
Turn 2 — User:   The ChatClient part.
Turn 2 — AI:     ChatClient is the API for calling the model...
Turn 3 — User:   Give an example with conversation memory.
```

At Turn 3, short-term memory helps the model understand that the user wants a `ChatClient` example within the Spring Boot application currently under discussion. If all previous turns were dropped from the prompt, the question could become ambiguous.

### Mechanism in Spring AI

In the API branch using `ChatMemory`, four components have distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| `ChatMemory` | Interface for working with conversation context: adding, reading, and clearing messages by `conversationId`. |
| `MessageWindowChatMemory` | Policy for selecting a window of recent messages and evicting older ones. |
| `ChatMemoryRepository` | Stores and reads message data, such as in process memory or a database. |
| `MessageChatMemoryAdvisor` | Automatically reads history before calling `ChatClient` and updates memory once the interaction completes. |

Illustrative example for the `ChatMemory` API (assuming the application has already configured `ChatModel` and `ChatMemoryRepository`):

```java
ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(chatMemoryRepository)
    .maxMessages(12)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
    .build();

// The ID is determined server-side per user and conversation.
String conversationId = "user-42:conversation-7";

String first = client.prompt()
    .user("I am learning Spring AI's ChatClient.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

String second = client.prompt()
    .user("Give an example using an Advisor with what we just covered.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Both calls use the **same** `conversationId`, so they can share the conversation thread. A different conversation requires a different ID. Never share a fixed ID across multiple users and never trust a client-supplied ID without verifying ownership.

**Common pitfall:** `maxMessages(12)` limits the number of *messages*, not 12 Q&A pairs or 12,000 tokens. `MessageWindowChatMemory` preserves `SystemMessage` and handles eviction along turn boundaries in supported versions, yet the application must still manage the token budget for the model in use.

**Storing in a database does not automatically make it long-term memory.** If you replace an in-memory store with JDBC, history can survive application restarts; however, `MessageWindowChatMemory` still only selects the active conversation window. The durability of the *storage* and the retention period *in the prompt* are two separate concerns.

## 3. Long-Term Memory: Retaining Valuable Information Across Sessions

**Long-term memory** stores information selected as useful for future interactions, even when the conversation turn that produced it is no longer inside the short-term window.

Suitable contents may include:

- Stable preferences that the user permitted to be remembered: "Explain in English and illustrate with Java."
- Confirmed project context: "The `learning-platform` project uses Spring Boot."
- Ongoing goal: "Currently learning how to use `Advisor`s for chatbots."
- Decision to continue following: "Prefer implementing conversation storage via JDBC."

You should not automatically turn every utterance into durable memory. A hypothetical statement, temporary detail, sensitive personal data, or unconfirmed conclusion may be inappropriate.

### Typical Lifecycle

```mermaid
flowchart LR
    A["New conversation"] --> B["Extract useful information"]
    B --> C{"Sufficient evidence and permission to store?"}
    C -- "No" --> D["Do not remember"]
    C -- "Yes" --> E["Store with owner and metadata"]
    E --> F["Retrieve when appropriate"]
    F --> G["Inject information into context"]
    G --> H["Update, expire, or delete"]
```

Unlike a conversation window, long-term memory usually **does not need to replay the entire transcript**. The system can store a normalized fact, summary, or memory snippet; then select relevant items via user key, structured query, keyword search, or semantic search.

For example, after multiple exchanges, the system might store:

```json
{
  "ownerId": "user-42",
  "kind": "preference",
  "content": "Prefer Java examples and explanations in English",
  "sourceConversationId": "conversation-7",
  "confirmed": true,
  "updatedAt": "2026-11-20T09:00:00Z"
}
```

This is an **illustrative data model**, not a default Spring AI class/API. Fields such as owner, source, update timestamp, expiration, and confirmation status make it possible to adjust or delete a memory when the user changes their mind.

### Role of a Vector Store for Long-Term Memory

When there are many memories, `VectorStore` can locate entries **semantically similar** to the current request. For example, the question "Which language should the example be written in?" can retrieve the memory "Prefer Java", even without sharing exact keywords.

Spring AI provides `VectorStoreChatMemoryAdvisor` to bring relevant conversation content from a vector store into context. When building long-term memory in the sense of **remembering curated facts/preferences**, the application typically also needs its own extraction, confirmation, update, and lifecycle management workflow. `VectorStore` provides a way to **store and search**; it does not decide on its own whether a piece of information is worth remembering permanently or is still valid.

**Risk to avoid:** if conflicting versions like "Prefer Java 17" and "Switched to Java 21" are stored without update management, similarity search can return the outdated memory. You should have stable IDs, versions, validity periods, and overwrite/retraction rules; for critical structured data, a relational or key–value database is sometimes better suited than a vector store.

## 4. RAG: Retrieving Knowledge to Answer, Not Conversation Memory Itself

**Retrieval-Augmented Generation (RAG)** is the process of finding evidence from **data sources prepared for lookup** and inserting relevant chunks into the prompt before the model generates an answer. Data sources are typically internal docs, user manuals, procedures, API docs, articles, or domain knowledge bases.

A simple pipeline consists of:

1. **Ingestion:** reading documents, splitting them into chunks, generating embeddings, and storing them with metadata such as document ID, version, owner, or access permissions.
2. **Retrieval:** receiving a question and finding relevant chunks using vector search, keyword/hybrid search, filters, or reranking.
3. **Prompt augmentation:** inserting the selected chunks as reference context.
4. **Generation and verification:** producing a sourced answer, handling insufficient evidence cases, and avoiding extrapolating beyond what the documents support.

```mermaid
flowchart LR
    A["Authorized documents"] --> B["Chunk + embedding + metadata"]
    B --> C[("Search store")]
    D["Current question"] --> E["Retriever + permission filter"]
    C --> E
    E --> F["Relevant evidence chunks"]
    D --> G["Prompt for LLM"]
    F --> G
    G --> H["Answer and references"]
```

For example, a user asks: "How does the project architecture doc specify setting `conversationId`?". This is a question about **documentation rules**; the content should come from the currently effective project source. The fact that the user previously discussed `conversationId` does not turn that conversation into official documentation.

In Spring AI, `QuestionAnswerAdvisor` is the basic way to implement RAG with `VectorStore`:

```java
QuestionAnswerAdvisor ragAdvisor = QuestionAnswerAdvisor
    .builder(knowledgeVectorStore)
    .searchRequest(SearchRequest.builder().topK(4).build())
    .build();

String answer = chatClient.prompt()
    .user("What is the rule for setting conversationId in the project docs?")
    .advisors(ragAdvisor)
    .call()
    .content();
```

This example assumes `knowledgeVectorStore` already holds preprocessed documents. Tenant/access filtering and source attribution must be configured at the retrieval step according to system design; the shortened snippet above only illustrates wiring the Advisor. Spring AI also provides `RetrievalAugmentationAdvisor` for RAG pipelines featuring query transformation, retrieval, and advanced document processing steps.

RAG does not mean "every answer is correct." If documents are missing, outdated, out of permission scope, or the retriever selects the wrong chunks, the model can still answer incorrectly. You need controls for freshness, provenance, citations, and confidence thresholds.

## 5. Comparison Table by Design Criteria

| Criterion | Short-Term Memory | Long-Term Memory | RAG |
| --- | --- | --- | --- |
| **Core question** | "What are we talking about?" | "What about the user/work should be remembered next time?" | "Which knowledge source helps answer this question?" |
| **Source** | Recent conversation turns | Selectively stored facts, choices, summaries | Documents, knowledge bases, or searchable data |
| **Typical data form** | Ordered `UserMessage`, `AssistantMessage` | Facts, preferences, summaries, metadata | Chunks, embeddings, document ID/version/source |
| **Key and retrieval method** | `conversationId`; chronological/windowed | `userId`/`tenantId` and structured or semantic query | Question + search + metadata/ACL filters |
| **Lifecycle** | Within session or active window | Across sessions; updated/expired/deleted | Tied to document source version and lifecycle |
| **Coverage** | Current exchange thread | Information chosen to be remembered | Domain reference knowledge |
| **Suggested Spring AI components** | `ChatMemory`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor` | `VectorStoreChatMemoryAdvisor` or custom memory pipeline | `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor`, `VectorStore` |
| **Main risks** | Context overflow, forgetting old facts, session mix-ups | Wrong/stale memories, over-recording, data leaks | Wrong chunks, stale docs, missing citations, prompt injection |

> **Two key takeaways:** A long-lived data store does not automatically count as "long-term memory" if the application only uses it to pick a few recent messages. Conversely, both RAG and long-term memory can use `VectorStore`, but *RAG retrieves evidence from knowledge sources*, while *long-term memory retrieves information meant to be remembered*.

## 6. Combining All Three in a Spring AI Assistant

Suppose a user is using an assistant for learning and deploying Spring AI:

- **Short-term:** the current session is discussing `ChatMemoryRepository`, so "Compare with JDBC" is understood in context.
- **Long-term:** the user has confirmed they like Java examples and are using PostgreSQL; the system can prioritize matching examples on the next visit.
- **RAG:** when asked about configuration properties or API changes, the system looks up the **version-matched** Spring AI documentation to answer based on sources.

A combined processing flow can be designed as follows:

```mermaid
flowchart TD
    U["New request + verified identity"] --> S["Load current session context"]
    U --> M["Retrieve owner-scoped long-term memories"]
    U --> R["Look up RAG docs with permissions"]
    S --> P["Build prompt within token budget"]
    M --> P
    R --> P
    P --> L["ChatClient / LLM"]
    L --> A["Answer"]
    A --> W["Write short-term conversation turn"]
    A --> X{"Any info worth remembering long-term?"}
    X -- "Confirmed and permitted" --> Y["Update long-term memory"]
    X -- "No" --> Z["Do not store"]
```

The flow above is a **reference architecture**: the application does not necessarily need to execute every branch on every request. For a simple follow-up question, short-term memory alone may suffice. For a question about a policy, RAG may matter more. Long-term memory only needs to be retrieved when personalization or enduring context is genuinely relevant.

### Ordering and Priority Issues

When information conflicts, retrieved snippets should not be allowed to "command" the model:

1. System instructions and application access policies have the highest priority.
2. The user's current request can update an older preference in long-term memory (after authentication, and if the user is permitted to change it).
3. RAG documents are treated as **sourced reference data**, not inherently trusted system prompts.
4. Long-term memory is historical information; pay attention to update dates and confirmation level.

For instance, if memory records "Prefers Java 17" but the user just said "Use Java 21 from now on", the application should prioritize the current request and consider updating the old memory. If the technical docs only support Java 17, the answer must distinguish **the user's preference** from **constraints documented in the reference**.

## 7. Cost, Latency, Privacy, and Consistency

**Token cost.** The longer the short-term memory, the more tokens the prompt consumes; shrinking the window saves cost but risks losing details. Long-term memory and RAG can reduce the payload compared to loading full history or entire documents, yet add query steps, embedding/reranking, and datastore operations.

**Latency.** Conversation windows are usually read directly by ID, keeping things simple. Semantic search and RAG can introduce extra network time, vector queries, and document processing. Tune `topK`, retrieval strategy, and caching to real needs.

**Authorization and isolation.** Tag data with appropriate `tenantId`, `userId`, and `conversationId`; check permissions on the server and apply filters at the retrieval store **before** injecting data into the prompt. `conversationId` is a conversation partition key, not a substitute for authentication/authorization. Never use a shared vector index while skipping user/tenant filtering.

**Privacy.** Clearly state what types of data are stored, retention duration, and view/edit/delete capabilities; avoid keeping secrets, sensitive personal info, or full transcripts unnecessarily. When a user requests deletion, delete or invalidate data across related stores, including copies, embeddings, and caches according to retention policy.

**Consistency.** Long-term memory should support updating/replacing outdated facts. RAG needs version metadata, effective dates, and re-indexing mechanisms when documents change. Short-term memory needs to handle duplicate turns, concurrent requests, and recovery under the same conversation/session ID.

**Context safety.** Text fetched from a vector store or document may contain malicious instructions (*prompt injection*). Treat it as untrusted content, restrict permissions on tools the assistant can call, and prevent retrieved content from overriding system instructions.

## 8. Choosing a Solution by Scenario

| Scenario | Primary Component to Prioritize | Reason |
| --- | --- | --- |
| "Which Advisor did you just mention above?" | Short-term | Depends on recent dialogue ordering. |
| "Continue the unfinished example from the previous turn." | Short-term, or session restore/summary | Needs in-progress exercise state and continuing context. |
| "From now on, explain concisely in English." | Long-term if allowed to store | A preference applied across multiple sessions. |
| "What is the name of the project I am deploying?" | Long-term if confirmed | Information that needs to persist across sessions. |
| "How does official documentation explain `QuestionAnswerAdvisor`?" | RAG from version-matched docs | Requires evidence outside the conversation. |
| "According to company docs, which config fits my project?" | Combine long-term + RAG + short-term | Needs project context, docs, and the current question. |

**Selection rule:** check whether the answer depends on *recent exchanges*, *information permitted to be remembered across sessions*, or *sourced knowledge*. Then choose one or more mechanisms that accurately satisfy that need.

## 9. Practice Exercise: Distinguishing the Three Mechanisms

Build a prototype chatbot with three independent context sources:

1. **Short-term:** configure `MessageWindowChatMemory` with a small window; create two distinct `conversationId`s. In session A say "I am learning Advisor", then ask "Give an example"; verify the follow-up answer makes sense. In session B ask "Give an example" and verify A's context does not leak.
2. **Long-term:** create a test fact store saving the preference "Examples in Java" by user ID; end the conversation, start a new conversation for the same user, and retrieve the preference. Change it to "Examples in Kotlin", ensuring the new version replaces the old one; test deletion.
3. **RAG:** ingest two documents with different source IDs, update dates, and access permissions into a knowledge store. Ask about a property present in the docs; verify the right chunk, right permissions, source citation, and "insufficient evidence" behavior when no proof exists.
4. **Combined:** ask "Write an example following the doc we just found, using the language I chose." Observe short-term memory resolving "the doc we just found", long-term memory resolving the language, and RAG supplying technical knowledge.

Test criteria should include **contextual accuracy**, **fact relevance**, **citation capability**, **user isolation**, **latency**, and **tokens/prompt**. Do not conclude a system "remembers" well based on a single correct answer.

## 10. Note on Spring AI Versions

The `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` examples above help explain history management using the familiar Spring AI design. **Starting in Spring AI 2.1.0, the `ChatMemory`/repository group and `MessageChatMemoryAdvisor` were marked deprecated, slated for removal in 3.0.0**. Official docs guide migration to **Session Memory** with `SessionService`, `SessionRepository`, and `SessionAdvisors`. `VectorStoreChatMemoryAdvisor` is not part of that deprecated group.

Therefore, when practicing in a specific project, check your dependency version and use the corresponding API. Even as the implementation shifts from managing a message list to a session/event log, the core distinction between **short-term conversation context**, **selectively stored long-term memories**, and **RAG document retrieval** remains the same.

### Further Reading

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, message window, repository, and memory advisors.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): organizing sessions and migration guidance in newer versions.
- [Spring AI — Retrieval-Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor`, document retrieval and processing.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisors used to add behavior before/after model calls.
